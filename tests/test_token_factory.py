"""Exercise the real Sarvam chat serializer and intercept every request before it leaves the process."""

import base64
import json
from copy import deepcopy

import httpx
import pytest
from PySide6.QtGui import QImage
from sarvamai import SarvamAI

from aniforge.app.build import image_png
from aniforge.sarvam import client, consult, director
from aniforge.sarvam.budget import BudgetError, Ledger
from aniforge.sarvam.voices import Flash


CLIP = b"\x00\x00\x00\x18ftypisom" + bytes(16)
MESSAGES = [{"role": "user", "content": "A rainstorm."}]


@pytest.fixture
def picture():
    frame = QImage(24, 12, QImage.Format.Format_RGB32)
    frame.fill(0xff77aaff)
    return image_png(frame)


@pytest.fixture
def wire(tmp_path, monkeypatch):
    requests = []
    replies = []

    def respond(request):
        assert request.url.host == "api.sarvam.ai"
        assert request.headers["api-subscription-key"] == "offline-test"
        requests.append((request.method, request.url.path, json.loads(request.content) if request.content else None))
        status, data = replies.pop(0)
        return httpx.Response(status, json=data)

    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        monkeypatch.setattr(httpx, "request", transport.request)
        sdk = SarvamAI(api_subscription_key="offline-test", httpx_client=transport)
        api = client.Sarvam(key="offline-test", ledger=Ledger(tmp_path / "ledger.jsonl"),
                            voice_model=Flash(), sdk=sdk, studio=True)
        yield api, requests, replies


def completion(model, content):
    return 200, dict(model=model, id="example", created=1, object="chat.completion",
                     choices=[dict(index=0, finish_reason="stop", message=dict(role="assistant", content=content))],
                     usage=dict(prompt_tokens=1000, completion_tokens=100, total_tokens=1100))


@pytest.mark.parametrize("model,price", [("gemma4", .044), ("qwen38-27b", .041), ("deepseekv4.1-flash-1214", .0195)])
def test_multimodal_reviews_serialize_only_the_confirmed_picture(wire, picture, model, price):
    api, requests, replies = wire
    expected = {"observation": "Cropped.", "suggestion": "Pull back."}
    replies.append(completion(model, json.dumps(expected)))
    assert director.review_still(api, picture, model) == expected
    (method, path, body), = requests
    assert (method, path) == ("POST", "/v2/chat/completions")
    assert body["model"] == model and body["reasoning_effort"] == "none"
    assert body["response_format"]["json_schema"]["strict"]
    assert body["messages"][-1]["content"][1]["image_url"]["url"] == "data:image/png;base64," + base64.b64encode(picture).decode()
    assert api.ledger.summary()["spent"] == pytest.approx(price)


def test_reviewer_is_not_a_general_model_override(wire, picture):
    api, requests, _ = wire
    with pytest.raises(ValueError):
        director.review_still(api, picture, client.KIMI)
    with pytest.raises(ValueError):
        api.write(MESSAGES, "design", {}, 10, picture=picture, reviewer=client.GEMMA)
    assert not requests


def test_rehearsal_and_video_have_distinct_payloads_and_billing(wire):
    api, requests, replies = wire
    replies.extend([completion(client.CONVERSATIONS, "Which shot?"),
                    (200, {"data": [{"id": client.KIMI, "supports_video_input": True}]}),
                    completion(client.KIMI, "At 0:01, the hand slips.")])
    assert api.converse(MESSAGES) == "Which shot?"
    assert api.review_video(CLIP).startswith("At 0:01")
    chat = requests[0][2]
    assert chat["model"] == "sarvam-105b-conversations" and chat["messages"] == MESSAGES
    assert "reasoning_effort" not in chat and "response_format" not in chat
    assert requests[1] == ("GET", "/v2/models", None)
    film = requests[2][2]
    assert film["model"] == "kimi-k3.1-pro" and film["reasoning_effort"] == "low"
    assert film["messages"][-1]["content"][1] == {
        "type": "video_url", "video_url": {"url": "data:video/mp4;base64," + base64.b64encode(CLIP).decode()}}
    assert api.ledger.summary()["spent"] == pytest.approx(.0125 + .295)
    assert "rainstorm" not in api.ledger.path.read_text()


@pytest.mark.parametrize("reply", [(403, {}), (200, {"data": []}), (200, {"data": [{"id": client.KIMI}]})])
def test_video_fails_closed_without_access(wire, reply):
    api, requests, replies = wire
    replies.append(reply)
    with pytest.raises(ValueError):
        api.review_video(b"not video")
    with pytest.raises(client.SarvamError, match="No video sent"):
        api.review_video(CLIP)
    assert requests == [("GET", "/v2/models", None)] and not api.ledger.entries()


def decisions(model, checks):
    return (200, dict(model=model, answers={k: dict(type="noul", noul=.15) for k in checks},
                      usage={"input_tokens": 1000, "output_tokens": 0}))


def test_decisions_use_separate_scopes_and_charge_input_only(wire, picture):
    api, requests, replies = wire
    replies.extend([decisions(client.PRISM, consult.STORY_CHECKS),
                    decisions(client.CLEF, {**consult.FRAME_CHECKS, **consult.MATCH_CHECK})])
    result = api.decide({"actor": "Rin"}, consult.STORY_CHECKS)
    assert result["secret"] == .15
    assert consult.check_still(api, [picture, picture])["continuity"] == .15
    assert [r[:2] for r in requests] == [("POST", "/v2/systemone")] * 2
    prism, clef = [r[2] for r in requests]
    assert prism["model"] == "sarvam-prism" and "images" not in prism
    assert prism["questions"]["knowledge"] == {"type": "noul", "instructions": consult.STORY_CHECKS["knowledge"]}
    assert clef["model"] == "clef" and len(clef["images"]) == 2 and "Rin" not in str(clef)
    assert all(uri.endswith(base64.b64encode(picture).decode()) for uri in clef["images"])
    assert api.ledger.summary()["spent"] == pytest.approx(.024)


def test_approved_memory_scope_respects_time_owner_and_superseded_claims():
    event = dict(actor="rin", kind="belief", time=4, topic="letter", value="lost")
    shot = dict(id="shot", story_time=7, line="one", actions=[dict(who="rin", move="wave")])
    project = dict(characters=[dict(id="rin", name="Rin")], shots=[shot],
                   lines=[dict(id="one", who="kei", text="Other speaker")],
                   history=[event, dict(event, time=6, value="found"), dict(event, time=8, value="future"),
                            dict(event, actor="kei", value="private")],
                   proposals=[dict(event=dict(event, value="pending"), accepted=True)])
    original = deepcopy(project)
    state = consult.perspective(project, shot, "rin")
    assert state["perspective"] == [dict(kind="belief", time=6, topic="letter", value="found")]
    assert state["dialogue"] == {} and state["moves"] == ["wave"]
    assert consult.memories(project, shot, "rin") == ["4 · belief · letter — lost", "6 · belief · letter — found"]
    assert project == original


def test_search_uses_document_prefixes_and_indices(wire):
    api, requests, replies = wire
    a, b = [1, 0] + [0] * 766, [0, 1] + [0] * 766
    replies.append((200, dict(model=client.EMBED, data=[dict(index=i, embedding=v) for i, v in [(1, b), (2, a), (0, a)]],
                              usage={"prompt_tokens": 1000})))
    assert api.search("train", ["dog", "station"]) == [1, 0]
    assert requests == [("POST", "/v2/embeddings", dict(model="embeddinggemma-2", encoding_format="float",
                        input=["task: search result | query: train", "title: none | text: dog", "title: none | text: station"]))]
    assert api.ledger.summary()["spent"] == pytest.approx(.002)
    assert "station" not in api.ledger.path.read_text()


def test_reject_malformed_answers_without_retry_or_leaking_content(wire):
    api, requests, replies = wire
    replies.extend([(200, dict(model=client.PRISM, answers={"test": dict(type="noul", noul=1.5)}, usage={"input_tokens": 90})),
                    (200, dict(model=client.EMBED, data=[dict(index=0, embedding=[1]), dict(index=1, embedding=[2])], usage={"prompt_tokens": 10})),
                    (429, {"message": "offline-test"})])
    with pytest.raises(client.SarvamError, match="incomplete"):
        api.decide("x", {"test": "Is x true?"})
    with pytest.raises(client.SarvamError, match="invalid search"):
        api.search("x", ["y"])
    with pytest.raises(client.SarvamError, match="Too many requests") as error:
        api.search("x", ["y"])
    assert "offline-test" not in str(error.value) and len(requests) == 3
    assert api.ledger.entries()[-1]["state"] == "released"
    assert api.ledger.summary()["spent"] == pytest.approx(.00038)


def test_all_opt_in_tools_obey_setting_and_spend_guard(wire, picture):
    api, requests, replies = wire
    tools = [lambda: api.converse(MESSAGES), lambda: api.decide("x", consult.STORY_CHECKS),
             lambda: consult.check_still(api, [picture]), lambda: api.search("x", ["y"]),
             lambda: director.review_still(api, picture, client.GEMMA),
             lambda: director.review_still(api, picture, client.QWEN), lambda: api.review_video(CLIP)]
    api.studio = False
    for tool in tools:
        with pytest.raises(ValueError):
            tool()
    assert not requests
    api.studio, api.ledger.limit = True, 0
    replies.append((200, {"data": [{"id": client.KIMI, "supports_video_input": True}]}))
    for tool in tools:
        with pytest.raises(BudgetError):
            tool()
    assert requests == [("GET", "/v2/models", None)]
