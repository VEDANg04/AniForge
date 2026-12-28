"""Original casting and workshop approval. All service calls are simulated."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from PySide6.QtGui import QImage

from aniforge.app import build, casting, direction, workshop
from aniforge.app.store import Store
from aniforge.shared import formats
from aniforge.sarvam import construction
from aniforge.sarvam.client import STORYBOARD
from test_local_director import Offline, reopen, start
from test_workshop import BRIEF, REVIEW, Renderer, client, plan


def test_look_survives_reload_and_only_the_requested_colour_changes(tmp_path):
    words = "male swordsman in a red coat"
    actors = [direction.actor("Ren", words, "en-IN", 0, variation=i, style="jewel") for i in (0, 1, 8)]
    parts = [a["source"]["parts"] for a in actors]
    assert len({p["hair"] for p in parts}) == 3
    assert all(p["outfit_colour"] == "#c84136" and not formats.check_parts(p) for p in parts)
    store = Store(home=tmp_path)
    store.apply(workshop.with_character(store.project, None, "Ren", words, actors[0]["source"]))
    saved = Store(store.folder).project["characters"][0]
    data = direction.interview("Ren turns.", ["en-IN"], "jewel", cast=[saved])
    data.update(delegated=True, answers=dict(design="blue coat"))
    after = direction.plan(data)["cast"][0]
    expected = deepcopy(saved["source"])
    expected["parts"]["outfit_colour"] = "#1e5884"
    assert after["source"] == expected and after["id"] == saved["id"]
    assert data["variation"] == direction.interview("Ren smiles.", ["en-IN"], previous=data)["variation"]


def test_mixed_cast_and_offline_subjects():
    data = direction.interview(
        "Ren the swordsman in a red coat meets Piko the mechanical cat and Ember the T. rex.", ["en-IN"]
    )
    data.update(delegated=True, answers=dict(cast="Ren,Piko,Ember"))
    result = direction.plan(data)
    assert result["shots"][0]["beat"].endswith("the T rex")
    a, b, c = [person["source"] for person in result["cast"]]
    assert a["type"] == "maker" and a["parts"]["outfit_colour"] == "#c84136"
    assert b["design"]["like"] == "cat" and b["design"]["covering"] == "metal"
    assert c["assembly"] == "theropod"
    assert direction.plan(data)["cast"] == result["cast"]
    for prompt in ("fox girl", "a man walking a dog", "a robot pilot", "a woman with a cat mask"):
        assert casting.special(prompt, 12, offline=True) is None
    for subject in ("Doraemon", "dinosaur", "a floating open ring of 9 separate drops"):
        source, missing = casting.from_brief(None, subject, "cel")
        assert not missing and not formats.check_generated(source)
        assert "doraemon" not in json.dumps(source).lower()
    with pytest.raises(ValueError, match="Free shapes"):
        casting.special("a headless abstract being", 1, offline=True)


def test_custom_forms_and_locked_counts(tmp_path):
    api = client(tmp_path, plan())
    source, missing = casting.from_brief(api, "a sentient plume of steam with a face", "jewel")
    assert source["type"] == "build" and not missing and len(api._sdk.sent) == 1
    assert api._sdk.sent[0]["model"] == STORYBOARD
    assert casting.recipe("orbit", source) is None
    prompt = "an open ring of 8 separate raindrops"
    right = casting.special(prompt, 0)["plan"]
    api = client(tmp_path, casting.special("a ring of six drops", 0)["plan"], right)
    result = construction.construct(api, dict(request=prompt))
    assert result == right and len(api._sdk.sent) == 2
    assert "Keep all 8" in str(api._sdk.sent[1])
    filled = deepcopy(right)
    filled["forms"].append(dict(filled["forms"][1], bone="core", points=[[0, 0, 82], [26, 26, 26]]))
    api = client(tmp_path, filled, right)
    assert construction.construct(api, dict(request=prompt)) == right
    assert "covers the focus" in str(api._sdk.sent[1])
    with pytest.raises(ValueError, match="Keeping 24"):
        construction.design(api, "open ring of twenty-four separate raindrops")
    assert len(api._sdk.sent) == 2


def test_no_spillover_or_change_to_selected_creatures():
    data = direction.interview("Aya wears a scarf. Rei turns. Piko the mechanical cat waves.", ["en-IN"])
    data.update(delegated=True, answers=dict(cast="Aya,Rei,Piko"))
    one, two, three = direction.plan(data)["cast"]
    assert one["source"]["parts"]["pieces"] == ["scarf"] and not two["source"]["parts"]["pieces"]
    assert three["source"]["type"] == "design"
    second = direction.interview("Piko waves his tail.", ["en-IN"], cast=[three])
    second["delegated"] = True
    assert direction.plan(second)["cast"] == [three]


def test_variations_are_checked_across_seeds():
    for seed in range(60):
        for brief in (
            "a male swordsman in a red coat",
            "girl with silver hair in a blue robe",
            "mechanical cat",
            "T. rex",
            "a ring of 22 droplets",
            "a walking teapot",
        ):
            actor = direction.actor("Rei", brief, "en-IN", 0, variation=seed, style="jewel")
            assert not formats.check_generated(actor["source"])


@pytest.mark.parametrize(
    "brief",
    [
        "sauropod",
        "triceratops",
        "eagle",
        "eastern dragon",
        "mechanical rabbit",
        "black hole",
        "a walking cube with wings and a hinged lid",
        "a ring of six separate raindrops",
        "T. rex",
        "dinosaur",
    ],
)
def test_body_choices_validate(brief):
    source = casting.special(brief, 40, offline=True)
    assert not formats.check_generated(source)
    if source["type"] == "build":
        motions = [b["motion"] for b in source["plan"]["bones"]]
        if "six" in brief:
            assert motions.count("orbit") == 6 and "focus" in motions and "head" not in motions
        if "walking" in brief:
            assert {"hinge", "left_wing", "right_wing", "left_paw", "right_paw"} <= set(motions)


def test_locked_counts_and_invalid_geometry_never_enter_the_project():
    source = casting.special("ring of twenty-two tiny green drops", 4)
    assert sum(b["motion"] == "orbit" for b in source["plan"]["bones"]) == 22
    for count in ("twenty four", "twenty-four"):
        with pytest.raises(ValueError, match="requested 24"):
            casting.special(f"ring of {count} floating water drops", 8)
    for n in (1, 2, 23, 500):
        with pytest.raises(ValueError, match="3 to 22"):
            casting.special(f"ring of {n} separate drops", 8)
    source = casting.special("T. rex", 1)
    for change in ("missing_joint", "same_point", "invalid_coordinate", "bad_seed"):
        broken = deepcopy(source)
        bones = {b["motion"]: b for b in broken["plan"]["bones"]}
        if change == "missing_joint":
            bones["left_shin"]["motion"] = "fixed"
        elif change == "same_point":
            bones["right_paw"]["pivot"] = bones["right_shin"]["pivot"]
        elif change == "invalid_coordinate":
            bones["left_thigh"]["pivot"][0] = float("nan")
        else:
            broken["shape_seed"] = True
        with pytest.raises(ValueError):
            workshop.with_character(formats.new_project(), None, "Rex", "test", broken)
    assert construction.pair_eyes(casting.special("ring of stars", 0)["plan"])


def test_recipe_is_an_approved_local_component(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    review = start(tmp_path, "Ember the dinosaur runs.")
    initial = review.prepare()
    review.revise(initial)
    source = initial["cast"][0]["source"]
    assert not casting.recipe("theropod", dict(type="build", plan=source["plan"]))
    with pytest.raises(ValueError):
        review.record(assets=True)
    review.approve_plan()
    review.render(Offline())
    review.record(assets=True)
    review = reopen(review)
    original = casting.recipe("theropod", source)
    assert all(
        word not in json.dumps(original) for word in ("Ember", "runs", "colour", "shape_seed", "description")
    )
    sequel = start(tmp_path, "Iris the dinosaur runs.", folder="sequel", series=review.series)
    other = sequel.prepare()["cast"][0]["source"]
    assert other["fitted_from"] == original["digest"] and other["shape_seed"] != source["shape_seed"]
    for key in ("version", "digest", "bones", "family"):
        damaged = dict(original, **{key: None})
        assert "fitted_from" not in casting.special("dinosaur", 5, library={"rig/theropod": damaged})


def test_repeated_draft_redesign_and_opt_in_pixels(tmp_path):
    image = QImage(64, 64, QImage.Format.Format_RGB32)
    image.fill(0x33CCFF)
    picture = build.image_png(image)
    api = client(tmp_path, BRIEF, plan(), REVIEW, plan(), plan("#ff6600"), dict(REVIEW, approved=True))
    versions, warning = build.Workshop(Renderer()).run(
        api,
        "keep both lenses",
        picture,
        "cel",
        1,
        lambda _: None,
        free=True,
        share_picture=True,
        redesign=True,
    )
    assert len(versions) == 2 and not warning
    requests = [m for m in api._sdk.sent if m["model"] == STORYBOARD]
    assert len(requests) == 3 and all("data:image/png" in str(r) for r in requests)
    assert "cel" in api._sdk.sent[0]["messages"][0]["content"] and "cel" in str(requests[0]["messages"][-1])
    assert "keep both lenses" in str(requests[-1]) and "redesign" in str(requests[-1])
    assert "previous" not in str(requests[-1]["messages"][-1])
    assert api.ledger.summary()["requests"] == 6


def test_offline_workshop_requires_no_api_and_keeps_draft(tmp_path):
    versions, warning = build.Workshop(Renderer()).run(
        None, "walking teapot", None, "cel", 0, lambda _: None, local_name="Pip"
    )
    assert len(versions) == 1 and not warning
    assert versions[0].source["assembly"] == "vessel"
    edited, _ = build.Workshop(Renderer()).run(
        None,
        "green walking teapot",
        None,
        "cel",
        0,
        lambda _: None,
        local_name="Pip",
        variation=versions[0].variation,
    )
    before, after = [v.source["plan"] for v in (versions[0], edited[0])]
    assert before["bones"] == after["bones"]
    assert [p["points"] for p in before["forms"]] == [p["points"] for p in after["forms"]]
    assert after["forms"][0]["colour"] == "#469047"
    assert not list(tmp_path.iterdir())


@pytest.mark.blender
@pytest.mark.parametrize(
    "brief",
    ["walking teapot", "ring of nine raindrops", "T. rex", "mechanical fox", "male swordsman in a red coat"],
)
def test_real_rig_and_motion_inspection(tmp_path, brief):
    from aniforge import config
    from aniforge.app.blender import Blender

    exe = Path(config.settings()["blender"])
    if not exe.is_file():
        pytest.skip("Blender is not installed")
    source = direction.actor("Kora", brief, "en-IN", 0, variation=7)["source"]
    build.render_source(Blender(exe), tmp_path, source, "jewel", motion=True)
    assert (tmp_path / "character.blend").stat().st_size > 1000
    assert len({(tmp_path / f"pose{i}.png").read_bytes() for i in range(1, 5)}) >= 3
    assert not QImage.fromData(build.contact_sheet(tmp_path)).isNull()
