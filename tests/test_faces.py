"""What people feel, and what their faces and eyes show of it. Nothing is spent here, and only the tests with the mark blender start Blender."""

import copy
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
import pytest

from aniforge.app import store
from aniforge.sarvam import choreographer, cutting, staging
from aniforge.shared import face, formats, view
from aniforge.shared.design import blank
from aniforge.shared.job import build_job
from test_choreographer import ANSWER, SCENE, act, script, seen, shot

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "aniforge" / part) for part in ("blender", "shared")]
import faces  # noqa: E402
import gaze  # noqa: E402

CAST = ["asha", "bela"]
NUMBER = {name: n for n, name in enumerate(CAST, 1)}


def feeling(who, feels, from_act=0, *more):
    return {"who": who, "feels": feels, "from_act": from_act, "more": list(more)}


def felt(one, *feelings):
    """A shot of the director in which people feel something."""
    return {**one, "feelings": list(feelings)}


def row(who="asha", feels="happy", start=0.0, *more):
    return {"who": who, "feels": feels, "start": start, "more": list(more)}


# --- the words ---

def test_damaged_faces_are_refused():
    good = row("asha", "holding_tears", -1.0, "blush")
    assert face.check_faces([], CAST) == [] and face.check_faces([good] * face.MOST, CAST) == []
    for wrong in (None, "sad", {}, [good] * (face.MOST + 1), [{}], [None], [{**good, "who": "nobody"}], [{**good, "who": ["asha"]}], [{**good, "feels": "hungry"}], [{**good, "feels": ["sad"]}], [{**good, "start": True}],
                  [{**good, "start": float("nan")}], [{**good, "start": 1e9}], [{**good, "start": "0"}], [{**good, "more": "blush"}], [{**good, "more": ["a hat"]}], [{**good, "more": ["blush"] * 4}], [{**good, "size": 2}]):
        assert face.check_faces(wrong, CAST), wrong
    assert set(face.WEIGHT) <= set(face.FEELS) and not set(face.MORE) & set(face.COMIC)


def test_signs_that_exclude_each_other_are_left_out():
    assert face.tidy(["blush", "blush", "sweat"]) == ["blush", "sweat"]
    assert face.tidy(["dot_eyes", "blank_eyes", "vein"]) == ["dot_eyes", "vein"]  # nobody has two pairs of eyes
    assert face.tidy(["huge_mouth", "teeth"]) == ["huge_mouth"] and face.tidy(["teeth", "huge_mouth"]) == ["teeth"]
    assert face.tidy(["squeezed_eyes", "tears"], comic=False) == ["tears"]
    assert face.sentence(row("asha", "holding_tears", 0, "blush"), "Asha") == "Asha: holding tears, blush"


# --- the faces ---

def test_every_word_has_a_face_of_its_own():
    assert set(faces.FORMS) == set(faces.OLD) == set(face.FEELS)
    assert {name for name, _ in faces.OLD.values()} <= set(faces.FACES)
    for one, a in faces.FORMS.items():
        assert np.isfinite(a).all() and a.shape == (len(faces.KEYS),)
        for other, b in faces.FORMS.items():
            assert one == other or np.abs(a - b).sum() > .35, f"{one} and {other} look the same"
    get = lambda word, key: faces.FORMS[word][faces.AT[key]]
    assert get("smirk", "corner_l") > get("smirk", "corner_r") + 1 and get("doubtful", "high_l") > get("doubtful", "high_r") + .008  # not the same on both sides
    assert get("angry", "turn_l") > .8 > 0 > get("sad", "turn_l") and get("terrified", "iris") < .6 < get("awe", "iris") and get("joyful", "seam") == 1


def test_every_sign_changes_the_face():
    for sign in (*face.MORE, *face.COMIC):
        plain, more = row("asha", "calm", 0), row("asha", "calm", 0, sign)
        assert (faces.signs(plain) != faces.signs(more)).any() or (faces.numbers(plain) != faces.numbers(more)).any(), sign
    assert faces.signs(row("asha", "sad", 0, "tears"))[faces.SIGN["wet_eyes"]] == 1  # no tears from dry eyes


def test_stars_shine_only_in_open_eyes():
    laughs = faces.Mood([row("asha", "joyful", 0, "star_eyes")], 48, 24, lambda number: (faces.FORMS["joyful"], .95)).at(40)[0]  # the body laughs with shut eyes
    for form in (laughs, *(faces.numbers(row("asha", feels, 0, "star_eyes")) for feels in face.FEELS)):
        assert min(form[faces.AT["wide_l"]], form[faces.AT["wide_r"]]) > 1.1 and form[faces.AT["iris"]] > 1 and form[faces.AT["seam"]] < .01


def test_an_older_face_is_the_same_in_new_numbers():
    new = faces.before(faces.FACES["wide_mouth_hard_brows"])
    assert new[faces.AT["turn_l"]] == new[faces.AT["turn_r"]] == 1.1 and new[faces.AT["size"]] == 1.55 and new[faces.AT["wide_l"]] == 1.08


def test_one_feeling_goes_over_into_the_next():
    mood = faces.Mood([row("asha", "calm", -1.0), row("asha", "sad", 1.0)], 72, 24, lambda number: None)
    brow = np.array([mood.at(n)[0][faces.AT["turn_l"]] for n in range(72)])
    goal = faces.FORMS["sad"][faces.AT["turn_l"]]
    assert (brow[:24] == 0).all() and brow[24] < 0 and abs(brow[60] - goal) < .02
    assert 0 < np.abs(np.diff(brow)).max() < .35 * abs(goal)  # it does not jump
    assert mood.blinks == [1.0] and [mood.feels(n) for n in (0, 23, 24)] == ["calm", "calm", "sad"]
    shock = faces.Mood([row("asha", "calm", -1.0), row("asha", "shocked", 1.0)], 72, 24, lambda number: None)
    wide = [shock.at(n)[0][faces.AT["wide_l"]] for n in range(72)]
    assert wide[25] > 1.3 and shock.blinks == [] and shock.startled(26) and not shock.startled(20) and not shock.startled(60)  # and a shock is there at once
    joke = faces.Mood([row("asha", "bored", 1.0, "dot_eyes")], 48, 24, lambda number: None)
    assert [joke.at(n)[1][faces.SIGN["dot_eyes"]] for n in (23, 24)] == [0, 1]


def test_what_the_body_does_shows_in_the_face_as_well():
    laughs = faces.Mood([row("asha", "sad", -1.0)], 48, 24, lambda number: (faces.FORMS["joyful"], .95) if 12 <= number < 30 else None)
    smile = [laughs.at(n)[0][faces.AT["corner_l"]] for n in range(48)]
    assert smile[5] < -.5 and smile[25] > .9 and smile[47] < -.5  # sad, laughs in between, and is sad again
    nobody = faces.Mood([], 24, 24, lambda number: None)
    assert (nobody.at(10)[0] == faces.CALM).all() and nobody.at(10)[2:] == (None, None) and nobody.feels(3) == "calm"
    assert (laughs.at(-99)[0] == laughs.at(-14)[0]).all() and (laughs.at(99)[0] == laughs.at(47)[0]).all()


# --- the eyes ---

def moment(speaker=None, flying=None, holds=(), **acts):
    """acts: what somebody does, as (move, kind, seconds since it began, wishes)."""
    return {"speaker": speaker, "flying": flying, "holds": {name: name in holds for name in CAST},
            "acts": {name: (acts[name][0], acts[name][3] if len(acts[name]) > 3 else {}, acts[name][2], acts[name][1]) if name in acts else None for name in CAST}}


def looked(moments, me="asha", feels="calm", others=("bela",), seed=3):
    return gaze.plan(me, moments, {"others": list(others)}, lambda number: feels, 24, random.Random(seed))


def test_eyes_go_where_something_happens():
    want = lambda now, me="asha", others=("bela",): gaze.interest(me, now, {"others": list(others)})[0]
    assert want(moment("bela")) == ("face", "bela") and want(moment(), others=()) == ("way", 0, 0)
    assert want(moment("carl"), others=("bela", "carl")) == ("face", "carl")  # who speaks, and not who is nearest
    assert want(moment(asha=("slash", "attack", .1, {"at": "legs"}))) == ("spot", "bela", "legs")
    assert want(moment(asha=("play", "object", 1.0), holds=["asha"])) == ("thing", "asha") and want(moment(asha=("work", "object", 1.0))) == ("hands", "asha")
    assert want(moment(asha=("look", "acting", .3, {"to": "up"}))) == ("way", 0, 22) and want(moment(asha=("pray", "acting", .3))) == ("shut",)
    assert want(moment(asha=("hug", "together", .3))) == ("face", "bela") and want(moment(asha=("hug", "together", 1.4))) == ("shut",)
    assert want({**moment(asha=("hug", "together", 1.4)), "winks": ["asha"]}) == ("face", "bela")  # with both eyes shut nobody sees a wink
    assert want(moment(flying="bela")) == ("thing", "bela") and want(moment(asha=("run", "travel", .5), flying="asha")) == ("thing", "asha")
    assert want(moment(bela=("run", "travel", .5))) == ("face", "bela") and want(moment(bela=("play", "object", .5), holds=["bela"])) == ("thing", "bela")
    assert want(moment(asha=("cry", "acting", .5)))[2] < 0 and want(moment(asha=("duck", "defence", .1))) == ("hands", "bela")


def test_eyes_rest_and_jump_and_come_back():
    for feels in face.FEELS:
        fixes = looked([moment("bela")] * 24 * 14, feels=feels)
        starts = [start for start, _ in fixes]
        assert starts[0] == 0 and starts == sorted(set(starts)) and starts[-1] < 24 * 14
        assert all(b - a >= round(gaze.LEAST * 24) for a, b in zip(starts[1:], starts[2:])), feels  # nobody can see anything in less time
        on_face = sum((b - a) for (a, target), b in zip(fixes, [*starts[1:], 24 * 14]) if target == ("face", "bela")) / (24 * 14)
        assert on_face > (.30 if feels in (*gaze.SHY, *gaze.LOW, *gaze.RESTLESS) else .55), (feels, on_face)
        assert (len(fixes) == 1) == (feels in gaze.FIXED), feels
    face_, hand, thing = ("face", "bela"), ("hands", "asha"), ("thing", "asha")
    assert gaze.settled([(0, face_), (20, hand), (24, thing), (50, thing), (60, face_)], 10) == [(0, face_), (24, thing), (60, face_)]  # two jumps right after each other are one
    assert looked([moment("bela")] * 200) == looked([moment("bela")] * 200) != looked([moment("bela")] * 200, seed=4)
    lively = [len(looked([moment("bela")] * 24 * 14, feels=feels, seed=seed)) for feels in ("terrified", "calm") for seed in range(6)]
    assert sum(lively[:6]) > sum(lively[6:])  # fear looks everywhere


def test_eyes_change_with_what_happens():
    fixes = looked([moment("bela")] * 30 + [moment(asha=("admire", "object", 0.0), holds=["asha"])] * 40)
    late = next(start for start, target in fixes if target == ("thing", "asha"))
    assert 30 <= late <= 36
    around = looked([moment(asha=("look", "acting", n / 24, {"to": "around"})) for n in range(60)])
    assert all(target[0] == "way" for _, target in around) and len(around) >= 4 and max(target[1] for _, target in around) > 20 > -20 > min(target[1] for _, target in around)
    shut = looked([moment(asha=("hug", "together", n / 24)) for n in range(72)])
    assert shut[-1][1] == ("shut",)


def test_the_iris_stays_in_the_eye():
    for aside in range(-180, 181, 5):
        for up in range(-90, 91, 10):
            x, z = gaze.eyes(aside, up)
            assert -1 <= x <= 1 and -1 <= z <= 1 and x * aside >= 0 and z * up >= 0
    assert gaze.eyes(26, 0)[0] < .9 < gaze.eyes(60, 0)[0]  # the farther, the less: an iris at the very edge looks like a mask
    assert gaze.eyes(0, 0) == (0, 0) and gaze.eyes(12, 0)[0] > .35 and gaze.angles((0, -1, 0)) == (0, 0) and gaze.angles((1, -1, 0))[0] == pytest.approx(45) and gaze.angles((0, -1, 1))[1] == pytest.approx(45)
    fixes = [(0, ("face", "bela")), (30, ("way", 20, 0))]
    assert gaze.now(fixes, 29)[:3] == (("face", "bela"), ("face", "bela"), 1.0) and gaze.now(fixes, 30)[2] == .5 and gaze.now(fixes, 31) == (("way", 20, 0), ("face", "bela"), 1.0, 1, 30)
    assert gaze.lid(1, 40, 5, 30) == 0 and gaze.lid(1, 5, 40, 30) == 0 and max(gaze.lid(1, 40, 40, start) for start in range(10)) == 1 and 0 < sum(gaze.lid(1, 40, 40, start) for start in range(10)) < 10


# --- from the director to the shots ---

FELT = {**ANSWER, "shots": [
    felt(ANSWER["shots"][0], feeling(1, "tense"), feeling(2, "calm")), felt(ANSWER["shots"][1], feeling(1, "determined")),
    felt(ANSWER["shots"][2], feeling(1, "focused"), feeling(2, "angry"), feeling(2, "shocked", 4), feeling(1, "smirk", 3, "dot_eyes")),
    felt(ANSWER["shots"][3], feeling(1, "cold", 0, "shadowed"), feeling(2, "afraid")), felt(ANSWER["shots"][4], feeling(2, "relieved"), feeling(2, "joyful", 1, "squeezed_eyes")),
    felt(ANSWER["shots"][5], feeling(1, "tender"), feeling(2, "embarrassed", 3, "blush"))]}


def test_feelings_become_moments_of_the_film():
    api, film = script(scene=FELT)
    assert formats.check_shots(film["shots"], [line["id"] for line in film["lines"]], [c["id"] for c in film["characters"]], None, film["things"]) == []
    assert all("faces" in one for one in film["shots"])
    for one in film["shots"]:
        for who in {r["who"] for r in one["faces"]}:
            mine = [r for r in one["faces"] if r["who"] == who]
            assert sum(r["start"] <= 0 for r in mine) == 1, one["faces"]  # exactly one feeling is there from the first picture on
            assert mine == sorted(mine, key=lambda r: r["start"]) and all(r["start"] < one["seconds"] for r in mine)
    fight = [r for one in film["scenes"][2]["pictures"] for r in one["faces"]]
    assert {"focused", "angry", "shocked", "smirk"} <= {r["feels"] for r in fight}
    assert all("dot_eyes" not in r["more"] for one in film["shots"] if one["tension"] == "peak" for r in one["faces"])  # no joke in the big moment
    laugh = film["scenes"][4]["pictures"][0]["faces"]
    assert [r["feels"] for r in laugh if r["who"] == "bela"][:2] == ["relieved", "joyful"] and next(r["start"] for r in laugh if r["feels"] == "joyful") >= staging.SEEN  # the first one could be seen
    asked = next(content for name, content, _ in api.asked if name == "scene")
    assert "Asha" in asked and "feelings" in choreographer.SCENE_RULES and all(word in choreographer.SCENE_RULES for word in (*face.FEELS, *face.MORE, *face.COMIC))


def test_a_shock_comes_when_the_blow_lands():
    _, film = script(scene=FELT)
    first = film["scenes"][2]["pictures"][0]
    swept = next(a for a in film["scenes"][2]["actions"] if a["move"] == "swept")
    clock, starts = 0.0, []
    for one in film["scenes"][2]["pictures"]:
        begin = clock - (one.get("goes_on") or 0)
        starts += [begin + r["start"] for r in one["faces"] if r["feels"] == "shocked" and r["start"] > 0]
        clock = begin + one["seconds"]
    assert first["goes_on" if "goes_on" in first else "faces"] is not None and (not starts or abs(min(starts) - swept["start"]) < .5)


def test_a_feeling_goes_on_into_the_next_shot():
    quiet = {**ANSWER, "shots": [felt(ANSWER["shots"][0], feeling(1, "grief", 0, "tears"), feeling(2, "worried")), felt(ANSWER["shots"][1], feeling(2, "calm")), *ANSWER["shots"][2:]]}
    _, film = script(scene=quiet)
    after = {r["who"]: r["feels"] for r in film["scenes"][1]["pictures"][0]["faces"]}
    assert after["asha"] == "sad"  # what is left of it
    later = {r["who"]: r["feels"] for r in film["scenes"][3]["pictures"][0]["faces"]}
    assert later["asha"] == "sad" and later["bela"] == "worried"  # he was not in the second shot, so nothing has changed for him


def test_a_film_without_feelings_has_empty_faces_but_eyes():
    _, film = script()
    assert all(one["faces"] == [] for one in film["shots"])


def test_a_feeling_that_matters_is_seen_from_near():
    one = lambda *feelings, views, acts=(act(1, "stay"), act(1, "sink_down")), **more: {**choreographer._shot(felt(shot("x", *acts, views=views), *feelings), CAST, [], {}, []), "tension": "release", **more}
    near = lambda made, who: [v for v in made["views"] if cutting._near(v, who)]
    lonely = one(feeling(1, "grief", 1, "tears"), views=[seen(1, "all", "far", "front", "high")])
    made = cutting.read_faces([lonely, copy.deepcopy(lonely)], {})
    assert len(made[0]["views"]) == 2 and near(made[0], "asha")[0]["felt"] and made[0]["views"][-1]["from_act"] == 3  # after everything that happens
    has = one(feeling(1, "sad", 1), views=[seen(1, "all", "far"), seen(1, "one", "face", "quarter", from_act=2)])
    made = cutting.read_faces([has, has], {})
    assert len(made[0]["views"]) == 2 and made[0]["views"][1]["felt"]  # the director has one already, and it gets its time
    calm = one(feeling(1, "calm"), views=[seen(1, "all", "far")])
    talks = one(feeling(2, "grief"), views=[seen(1, "all", "far")], line="line_01")
    full = one(feeling(1, "grief", 1), views=[seen(1, "all", "whole", from_act=n) for n in (1, 1, 2, 2)])
    made = cutting.read_faces(copy.deepcopy([calm, talks, full, calm]), {"line_01": "asha"})
    assert [len(m["views"]) for m in made] == [1, 1, 4, 1]
    ends = one(feeling(1, "grief", 1), views=[seen(1, "one", "whole"), seen(1, "all", "far", "front", "high", move="pull_out", from_act=2)])
    assert [v["size"] for v in cutting.read_faces([calm, ends], {})[-1]["views"]] == ["whole", "face", "far"]  # the last picture stays the last one
    hug = one(feeling(1, "sad", 1, "tears"), feeling(2, "tender"), views=[seen(1, "all", "whole")], acts=(act(1, "hug", to="partner"), act(2, "hug", "with", to="partner")))
    assert [cutting.read_faces([hug, calm], {})[0]["views"][-1][word] for word in ("show", "size", "side")] == ["one", "face", "side"]
    helps = one(feeling(1, "relieved"), feeling(2, "happy"), views=[seen(1, "all", "whole")], acts=(act(1, "help_up", to="partner"), act(2, "rise", "with")))
    assert cutting.read_faces([helps, calm], {})[0]["views"][-1]["show"] == "all"  # both faces


def test_a_near_picture_of_a_feeling_is_in_the_film():
    """Not only wished for: the cuts leave it in, and long enough."""
    said = {**ANSWER, "shots": [ANSWER["shots"][0], ANSWER["shots"][1], ANSWER["shots"][2], felt(shot("He lies there", act(2, "sigh"), act(1, "aim", to="down"), views=[seen(1, "all", "whole", "side", "low")]), feeling(2, "terrified", 1)), *ANSWER["shots"][4:]]}
    _, film = script(scene=said)
    pictures = [one for one in film["scenes"][3]["pictures"] if one.get("focus_on") == "bela" and one["view"]["size"] in ("face", "half")]
    assert pictures and max(one["seconds"] for one in pictures) >= 1.2
    quiet = felt(shot("She thinks", act(1, "sigh"), act(1, "heart"), act(1, "nod"), visible=[1], views=[seen(1, "one", "whole"), seen(1, "hand", "detail", from_act=2), seen(1, "one", "face", "front", from_act=3)]), feeling(1, "holding_tears", 2))
    _, film = script(scene={**ANSWER, "shots": [ANSWER["shots"][0], quiet, *ANSWER["shots"][1:]]})
    assert [one["view"]["size"] for one in film["scenes"][1]["pictures"]] == ["whole", "face"]  # a calm shot has two pictures at most, and one of them is the face


@pytest.mark.parametrize("seed", range(4))
def test_any_feelings_of_the_director_become_a_film(seed):
    rng = random.Random(seed)
    for _ in range(12):
        shots = [felt(one, *(feeling(rng.randint(1, 2), rng.choice(list(face.FEELS)), rng.randint(0, 7), *rng.sample((*face.MORE, *face.COMIC), rng.randint(0, 2))) for _ in range(rng.randint(0, 6)))) for one in ANSWER["shots"]]
        _, film = script(scene={**ANSWER, "shots": shots})
        assert formats.check_shots(film["shots"], [line["id"] for line in film["lines"]], [c["id"] for c in film["characters"]], None, film["things"]) == []


# --- in the app ---

def _project(tmp_path):
    from aniforge.sarvam import director
    _, film = script(scene=FELT)
    project = director.apply_script(formats.new_project(), film, SCENE)
    for character, body in zip(project["characters"], ("woman", "man")):
        character["source"] = {"type": "design", "design": blank(stance="person", like="human", covering="skin", body=body, outfit="jacket", hair="bob" if body == "woman" else "short")}
    return project


def test_a_feeling_keeps_its_moment_when_a_cut_moves():
    one = {"id": "shot_01", "seconds": 2.0, "camera": "fixed", "actions": [], "faces": [row("asha", "calm", -1.0), row("asha", "shocked", 1.5)]}
    two = {"id": "shot_02", "seconds": 2.0, "camera": "fixed", "actions": [], "goes_on": 0.0, "faces": [row("asha", "shocked", -.5), row("asha", "relieved", 1.0)]}
    shorter, longer = store._move_cut(one, two, 1.0)
    assert [r["feels"] for r in shorter["faces"]] == ["calm"] and [(r["feels"], r["start"]) for r in longer["faces"]] == [("calm", -2.0), ("shocked", .5), ("relieved", 2.0)]
    more, less = store._move_cut(one, two, 3.5)
    assert [(r["feels"], r["start"]) for r in more["faces"]] == [("calm", -1.0), ("shocked", 1.5), ("relieved", 3.0)] and [(r["feels"], r["start"]) for r in less["faces"]] == [("relieved", -.5)]
    old = store._move_cut({k: v for k, v in one.items() if k != "faces"}, {k: v for k, v in two.items() if k != "faces"}, 1.0)
    assert all("faces" not in shot_ for shot_ in old)  # and an older film gets none


def test_moving_a_cut_keeps_feelings_that_ended_before_the_old_cut():
    one = {"seconds": 4.0, "faces": [row("asha", "calm", -1), row("asha", "shocked", 1.5, "sweat"), row("asha", "sad", 3)]}
    two = {"seconds": 2.0, "goes_on": 0.0, "faces": [row("asha", "sad", -1)]}
    first, second = store._move_cut(one, two, 1.0)
    assert first["faces"] == [row("asha", "calm", -1)]
    assert second["faces"] == [row("asha", "calm", -2), row("asha", "shocked", .5, "sweat"), row("asha", "sad", 2)]
    restored = store._move_cut(first, second, 4.0)
    assert [shot["faces"] for shot in restored] == [one["faces"], two["faces"]]


def test_adding_an_initial_feeling_keeps_later_changes(tmp_path):
    film = store.Store(home=tmp_path)
    film.apply_shots([
        {"id": "shot_01", "seconds": 2.0, "camera": "fixed", "faces": []},
        {"id": "shot_02", "seconds": 2.0, "camera": "fixed", "goes_on": .5, "faces": [row("asha", "sad", 1, "tears")]},
        {"id": "shot_03", "seconds": 2.0, "camera": "fixed", "goes_on": 0.0, "faces": [row("asha", "sad", -1, "tears")]},
    ])
    film.feel("shot_01", "asha", "calm")
    assert film.shot("shot_01")["faces"] == [row("asha", "calm", -1)]
    assert film.shot("shot_02")["faces"] == [row("asha", "calm", -2.5), row("asha", "sad", 1, "tears")]
    assert film.shot("shot_03")["faces"] == [row("asha", "sad", -1, "tears")]


def test_a_project_with_feelings_is_opened_and_a_damaged_one_is_not(tmp_path):
    project = _project(tmp_path)
    folder = tmp_path / "film"
    folder.mkdir()
    (folder / "project.json").write_text(json.dumps(project), encoding="utf-8")
    assert store.Store(folder).project["shots"][2]["faces"] and formats.check_project(project) == []
    for wrong in ("sad", [{"who": "../asha", "feels": "sad", "start": 0, "more": []}], [row("asha", "hungry")], [row("asha", "sad", float("inf"))]):
        damaged = copy.deepcopy(project)
        damaged["shots"][0]["faces"] = wrong
        (folder / "project.json").write_text(json.dumps(damaged), encoding="utf-8")
        with pytest.raises(ValueError):
            store.Store(folder)


def test_pictures_are_drawn_again_when_a_feeling_changes(tmp_path):
    project = _project(tmp_path)
    (tmp_path / "project").mkdir()
    keys = []
    for feels in ("sad", "sad", "happy"):
        project["shots"][0]["faces"] = [row("asha", feels, -1.0)]
        (tmp_path / "project/project.json").write_text(json.dumps(project), encoding="utf-8")
        keys.append(build_job(tmp_path / "project", tmp_path / "job", "still")["shots"][0]["key"])
    assert keys[0] == keys[1] != keys[2]


def test_the_judge_has_words_for_a_feeling_that_nobody_can_see():
    assert "{who}" in view.FAULTS["unread"]


@pytest.mark.blender
def test_every_face_can_be_drawn_and_every_eye_meets_its_target(tmp_path):
    """All feelings and signs on five different heads, and the eyes of a whole film in the real Blender."""
    from test_choreographer import _in_blender
    project = _project(tmp_path)
    (tmp_path / "project").mkdir()
    (tmp_path / "project/project.json").write_text(json.dumps(project), encoding="utf-8")
    build_job(tmp_path / "project", tmp_path / "job", "still")
    done, _ = _in_blender("probe_faces.py", tmp_path / "job")
    last = [line for line in done.stdout.splitlines() if line.startswith(("PROBLEM", "FACES"))]
    assert last and last[-1].endswith("PROBLEMS 0"), "\n".join(last[-30:]) + done.stdout[-600:] + done.stderr[-2000:]
    assert int(last[-1].split()[1]) == len(face.FEELS) * (1 + len(face.MORE) + len(face.COMIC)) and int(last[-1].split()[3]) > 200


from test_window import directed, qt, shots, window  # noqa: E402, F401


def test_a_feeling_is_changed_on_the_shots_screen(qt, window):  # noqa: F811
    from PySide6.QtWidgets import QComboBox
    from aniforge.app.ui import choose
    first, second = directed(window)
    page = shots(window, "shot_90")
    assert not page.faces_panel.isVisibleTo(page)  # an older film has no words for it
    project = json.loads(json.dumps(window.store.project))
    for one in project["shots"]:
        one["faces"] = {"shot_90": [row(first, "calm", -1.0), row(first, "shocked", .6)], "shot_91": [row(first, "shocked", -.9)]}.get(one["id"], [])
    window.store.apply(project)
    window.refresh()
    page = shots(window, "shot_90")
    qt.processEvents()
    boxes = {one.accessibleName(): one for one in page.findChildren(QComboBox) if one.isVisibleTo(page.faces_panel)}
    names = {c["id"]: c["name"] for c in project["characters"]}
    listed = [one for one in page.findChildren(QComboBox) if one.accessibleName() == f"What {names[first]} feels" and one.isVisibleTo(page.faces_panel)]
    assert page.faces_panel.isVisibleTo(page) and [box.currentData() for box in listed] == ["calm", "shocked"] and boxes[f"What {names[second]} feels"].currentData() == ""

    choose(listed[1], "relieved")
    listed[1].activated.emit(listed[1].currentIndex())
    feels = lambda shot_id, who=first: [r["feels"] for r in window.store.shot(shot_id)["faces"] if r["who"] == who]
    assert feels("shot_90") == ["calm", "relieved"] and feels("shot_91") == ["relieved"]  # the next picture of the same action knows it, too
    window.undo_action.trigger()
    assert feels("shot_91") == ["shocked"]

    page = shots(window, "shot_91")
    qt.processEvents()
    more = [one for one in page.findChildren(QComboBox) if one.accessibleName() == f"What else the face of {names[first]} shows" and one.isVisibleTo(page.faces_panel)][0]
    choose(more, "tears")
    more.activated.emit(more.currentIndex())
    assert [r["more"] for r in window.store.shot("shot_90")["faces"] if r["feels"] == "shocked"] == [["tears"]] == [r["more"] for r in window.store.shot("shot_91")["faces"]]
    page = shots(window, "shot_90")
    qt.processEvents()
    box = [one for one in page.findChildren(QComboBox) if one.accessibleName() == f"What {names[second]} feels" and one.isVisibleTo(page.faces_panel)][0]
    choose(box, "afraid")
    box.activated.emit(box.currentIndex())
    assert feels("shot_90", second) == ["afraid"] == feels("shot_91", second) and window.store.problems() == [] and window.failures == []


def test_an_older_film_keeps_its_faces_when_a_shot_is_directed_again():
    from aniforge.sarvam import director
    from test_choreographer import Fake
    _, film = script(scene=FELT)
    project = director.apply_script(formats.new_project(), film, SCENE)
    fight = [one["id"] for one in film["scenes"][2]["pictures"]]
    new = felt(shot("She laughs at him", act(1, "laugh"), views=[seen(1, "one", "half", "quarter")]), feeling(1, "cheeky"))
    answer = {"summary": "She laughs.", "view": [], "light": [], "own_effects": [], "shot": [new]}
    wish = Fake(scene=answer)
    after = director.apply_edit(project, director.propose_edit(wish, project, fight[0], "She should laugh at him"))
    mine = next(one for one in after["shots"] if one["id"] == fight[0])
    assert [r["feels"] for r in mine["faces"] if r["who"] == "asha"] == ["cheeky"] and "What they feel now: " in wish.asked[0][1] and "Bela: angry" in wish.asked[0][1]
    old = {**project, "shots": [{key: value for key, value in one.items() if key != "faces"} for one in project["shots"]]}
    after = director.apply_edit(old, director.propose_edit(Fake(scene=answer), old, fight[0], "She should laugh at him"))
    assert all("faces" not in one for one in after["shots"])
