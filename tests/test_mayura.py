"""No network. Exercise the real SDK serializer, project edits and Windows controls."""

from copy import deepcopy

import httpx
import pytest
from PySide6.QtWidgets import QMessageBox

from aniforge import config
from aniforge.app.store import Store
from aniforge.app.ui import choose
from aniforge.sarvam import client, director
from aniforge.sarvam.budget import BudgetError
from aniforge.shared import formats
from test_sarvam import STORY, raw_shots
from test_token_factory import wire  # noqa: F401
from test_window import qt, wait, window  # noqa: F401


def translated(text):
    return 200, dict(source_language_code="en-IN", translated_text=text)


def scene(*words, language="hi-IN"):
    return dict(characters=[dict(id="a", language=language, name="Ari", description="Secret design")],
                lines=[dict(id=f"l{i}", who="a", text=text, meaning=text, direction="fear",
                            sound=None, take="old", takes=[dict(id="old")]) for i, text in enumerate(words)],
                history=[dict(actor="a", kind="secret", topic="letter", value="Private switch", time=1)])


@pytest.mark.parametrize("language,reply", [
    ("hi-IN", "यहाँ रुको।"), ("mr-IN", "इथे थांब."), ("bn-IN", "এখানে থাকো।"),
    ("gu-IN", "અહીં રહો."), ("kn-IN", "ಇಲ್ಲೇ ಇರು."), ("ml-IN", "ഇവിടെ നിൽക്കൂ."),
    ("od-IN", "ଏଠାରେ ରୁହ।"), ("pa-IN", "ਇੱਥੇ ਰਹੋ।"), ("ta-IN", "இங்கே இரு."),
    ("te-IN", "ఇక్కడే ఉండు.")])
def test_translation_payload_cost_dedup_and_cues(wire, language, reply):
    api, requests, responses = wire
    api.translator = client.MAYURA
    responses.append(translated(reply))
    project = scene("[growl] Stay here.", "Stay here. [cough]", "[roar]", language=language)
    project["lines"].append(dict(project["lines"][0], id="other", who="b"))
    original = deepcopy(project)
    result = director.dub_actor(api, project, "a")
    assert project == original and result["lines"][-1] == original["lines"][-1]
    assert [line["text"] for line in result["lines"][:3]] == [f"[growl] {reply}", f"{reply} [cough]", "[roar]"]
    assert all(line["direction"] == "fear" and line["takes"] == [dict(id="old")] for line in result["lines"])
    assert result["lines"][0]["take"] is None and result["lines"][2]["take"] == "old"
    assert requests == [("POST", "/translate", dict(input="Stay here.", source_language_code="en-IN",
                        target_language_code=language, model="mayura:v1", mode="modern-colloquial",
                        output_script="spoken-form-in-native"))]
    assert api.ledger.summary()["spent"] == pytest.approx(.02)
    assert "Stay here" not in api.ledger.path.read_text(encoding="utf-8")


def test_local_and_invalid_inputs_never_sent(wire):
    api, requests, _ = wire
    api.translator = client.MAYURA
    assert director.dub_actor(api, scene("Wait!", language="en-IN"), "a")["lines"][0]["text"] == "Wait!"
    assert director.dub_actor(api, scene("[growl]"), "a")["lines"][0]["text"] == "[growl]"
    for invalid in ("", "x" * 1001, "[growl] Stay! [cough]", "[unknown] Wait!"):
        with pytest.raises(ValueError):
            director.dub_actor(api, scene("First.", invalid), "a")
    with pytest.raises(ValueError):
        api.translate("Stay here.", "xx-IN")
    api.ledger.limit = api.ledger.film_reserve
    with pytest.raises(BudgetError):
        director.dub_actor(api, scene("Stay here."), "a")
    assert requests == [] and not api.ledger.entries()


@pytest.mark.parametrize("bad", ["", "Stay here.", "[growl] यहाँ रुको।", "अ" * 301, "रुको।\nजाओ।"])
def test_failed_second_line_is_atomic(wire, bad):
    api, requests, responses = wire
    api.translator = client.MAYURA
    project = scene("Go.", "Stay here.")
    original = deepcopy(project)
    responses.extend([translated("जाओ।"), translated(bad)])
    with pytest.raises(client.SarvamError, match="Mayura"):
        director.dub_actor(api, project, "a")
    assert len(requests) == 2 and project == original
    assert api.ledger.summary()["spent"] == pytest.approx(.026)


@pytest.mark.parametrize("status,spent", [(408, .02), (429, 0), (503, .02)])
def test_no_automatic_retry_or_fallback(wire, status, spent):
    api, requests, responses = wire
    api.translator = client.MAYURA
    responses.append((status, {"error": {"message": "offline-test", "code": "error"}}))
    with pytest.raises(client.SarvamError) as caught:
        director.dub_actor(api, scene("Stay here."), "a")
    assert len(requests) == 1 and "offline-test" not in str(caught.value)
    assert api.ledger.summary()["spent"] == pytest.approx(spent)


def test_incomplete_reply_is_safe_and_not_retried(wire):
    api, requests, responses = wire
    responses.append((200, dict(source_language_code="en-IN", detail="private response body")))
    with pytest.raises(client.SarvamError) as error:
        api.translate("Stay here.", "hi-IN")
    assert len(requests) == 1 and "private response body" not in str(error.value)
    assert api.ledger.summary()["spent"] == pytest.approx(.02)


def test_timeout_is_reserved(wire, monkeypatch):
    api, _, _ = wire
    calls = []
    def disconnect(**kwargs):
        calls.append(kwargs)
        raise httpx.ReadTimeout("secret")
    monkeypatch.setattr(api._sdk.text, "translate", disconnect)
    with pytest.raises(client.UncertainCharge):
        api.translate("Stay here.", "hi-IN")
    assert len(calls) == 1 and calls[0]["request_options"]["max_retries"] == 0
    assert api.ledger.entries()[0]["state"] == "unknown"


def test_screenplay_mayura_order_and_quoted_native_dialogue(wire, monkeypatch):
    api, requests, responses = wire
    api.translator = client.MAYURA
    api.studio = False
    def write(messages, name, schema, max_tokens):
        return {"story": deepcopy(STORY), "shots": raw_shots()}[name]
    monkeypatch.setattr(api, "write", write)
    responses.extend(map(translated, ["रुको!", "अब बस।", "नाही!", "जा आता."]))
    script = director.write_script(api, "A fight.")
    assert [line["text"] for line in script["lines"]] == ["रुको!", "नाही!", "अब बस।", "जा आता."]
    assert not formats.check_project(director.apply_script(formats.new_project(), script, "A fight."))
    assert len(requests) == 4
    script = director.write_script(api, '"रुको!" "नाही!" "अब बस।" "जा आता."')
    assert [line["text"] for line in script["lines"]] == ["रुको!", "नाही!", "अब बस।", "जा आता."]
    assert len(requests) == 4


def test_settings_cancel_translate_undo_and_reopen(qt, window, wire, monkeypatch):
    api, requests, responses = wire
    window.show_page("Settings")
    settings = window.pages["Settings"]
    assert settings.translator.currentData() == client.MAYURA
    for model in (client.WRITER, client.MAYURA):
        choose(settings.translator, model)
        settings.pick_translator()
        assert client.translation_model() == model and window._sarvam is None
    api.translator = client.translation_model()
    window._sarvam = api
    window.show_page("Characters")
    card = window.pages["Characters"].cards["tara"]
    prompts = []
    def confirm(parent, title, text):
        prompts.append(text)
        return QMessageBox.StandardButton.Yes if len(prompts) > 1 else QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", confirm)
    before = deepcopy(window.store.project)
    card.dub.click()
    assert not requests and not window.worker.busy and "Mayura" in prompts[0] and "₹" in prompts[0]
    responses.extend([translated("नहीं, आज नहीं।"), translated("अब देखिए!")])
    card.dub.click()
    wait(qt, window)
    assert len(requests) == 2 and not window.failures
    assert Store(window.store.folder).line("line_02")["text"] == "नहीं, आज नहीं।"
    assert window.store.line("line_02")["take"] is None
    window.undo_action.trigger()
    assert window.store.project == before
