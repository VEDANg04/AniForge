"""The tension of a film: calm, build-up, one or two big moments, release. Nothing is drawn and nothing is spent here."""

import copy
import random
import sys
from pathlib import Path

import pytest

from aniforge.app import told
from aniforge.sarvam import arc, choreographer, cutting, staging
from aniforge.shared import formats, motion, tension, view
from test_choreographer import ANSWER, SCENE, act, flying, script, seen, shot

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "aniforge" / part) for part in ("blender", "shared")]
import acting  # noqa: E402, F401
import foley  # noqa: E402
import moves  # noqa: E402

REACTIONS = {name: move.get("reaction") for name, move in formats.CATALOGUE["moves"].items()}


def score(*shots, words=()):
    """Shots as `arc` gets them: with IDs in place of numbers."""
    out = []
    for n, raw in enumerate(shots):
        one = choreographer._shot(raw, ["asha", "bela"], [], {}, [])
        out.append({**one, **({"tension": words[n]} if n < len(words) and words[n] else {})})
    return out


TALK, WALK, BLOW, THROW, HUG = (shot("x", *acts) for acts in ([act(1, "nod")], [act(1, "walk", to="partner")], [act(1, "punch_jab", to="partner")], [act(1, "kick_spin", to="partner"), act(2, "thrown_back", "with")], [act(1, "walk", to="partner"), act(1, "hug", to="partner")]))


# --- the words ---

def test_the_words_of_the_director_become_one_wave():
    wave = lambda *words, shots=None: arc.settle(score(*(shots or [TALK] * len(words)), words=words))
    assert wave("calm", "rising", "peak", "release") == ["calm", "rising", "peak", "release"]
    assert wave("calm", "calm", "peak", "calm") == ["calm", "rising", "peak", "release"]  # nothing big comes out of nowhere, and nothing is as calm afterwards as it was before
    assert wave("calm", "rising", "calm", "peak") == ["calm", "rising", "rising", "peak"]
    assert wave("calm", "rising", "peak", "rising", "release") == ["calm", "rising", "peak", "rising", "release"]  # it may rise once more
    everything = arc.settle(score(TALK, BLOW, BLOW, THROW, BLOW, TALK, words=["peak"] * 6))
    assert everything.count("peak") <= 2 and everything[3] == "peak" and everything[-1] in ("release", "peak")  # if everything is loud, nothing is


def test_without_words_the_strongest_moment_is_the_big_one():
    assert arc.settle(score(TALK, WALK, BLOW, THROW, TALK)) == ["calm", "rising", "rising", "peak", "release"]
    assert arc.settle(score(TALK, TALK, HUG, TALK)) == ["calm", "rising", "peak", "release"]
    assert arc.settle(score(THROW)) == ["peak"] and arc.settle(score(TALK, THROW)) == ["calm", "peak"]  # first of all the place
    missed = score(TALK, shot("x", act(1, "kick_spin", to="partner"), act(2, "duck", "with")), THROW, TALK)
    assert arc.settle(missed)[2] == "peak"  # whoever ducks takes the force out of a blow


@pytest.mark.parametrize("seed", range(5))
def test_any_words_make_a_wave(seed):
    rng = random.Random(seed)
    for _ in range(200):
        shots = [rng.choice((TALK, WALK, BLOW, THROW, HUG)) for _ in range(rng.randint(1, 14))]
        made = arc.settle(score(*shots, words=[rng.choice((None, *tension.LEVELS)) for _ in shots]))
        peaks = [n for n, word in enumerate(made) if word == "peak"]
        assert 1 <= len(peaks) <= 2 and all(b - a > 1 for a, b in zip(peaks, peaks[1:])) and len(made) == len(shots)
        assert all(made[n - 1] == "rising" for n in peaks if n > 1) and made[-1] in ("peak", "release") and "calm" not in made[peaks[0]:]
        assert "release" not in made[:peaks[0]]


def test_the_curve_climbs_to_the_big_moment_and_sinks_after_it():
    shots = [{"seconds": s, "tension": word} for s, word in ((3, "calm"), (2, "rising"), (2, "rising"), (.5, "peak"), (1, "peak"), (4, "release"), (3, "release"))]
    points = tension.curve(shots)
    heights = [height for _, height in points]
    assert [at for at, _ in points][:3] == [1.5, 4.0, 6.0] and heights[:4] == sorted(heights[:4]) and heights[3] == heights[4] == 1.0 and heights[4] > heights[5] > heights[6] > 0
    assert tension.curve([{"seconds": 2}]) == [] and tension.check_tension("peak") == [] and tension.check_tension("loud") and tension.check_tension(None) and tension.check_tension(["peak"])
    assert set(tension.TITLES) == set(tension.LEVELS) == {"peak", *tension.LOW}


# --- how it is filmed ---

def test_what_is_strongest_is_kept_for_the_big_moment():
    loud = dict(views=[seen(1, "one", "half", "front", "low", "extreme", "strong", "whip")], effects=["impact_frame", "shake_strong"])
    made = arc.shape(score(shot("x", act(1, "nod"), **loud), shot("x", act(1, "slash", to="partner"), act(2, "duck", "with"), **loud), THROW, shot("x", act(1, "bow"), **loud), words=["calm", "rising", "peak", "release"]))
    calm, rising, peak, release = made
    for quiet in (calm, release):
        assert (quiet["views"][0]["lens"], quiet["views"][0]["tilt"], quiet["views"][0]["move"]) == ("wide", "none", "push_in") and quiet["effects"] == []
    assert rising["views"][0]["lens"] == "wide" and rising["views"][0]["tilt"] == "slight" and rising["effects"] == ["shake_light"]
    assert peak["views"][0]["show"] == "eyes" and peak["views"][1]["size"] == "whole" and any(one["on_hit"] and one["side"] == "partner" and one["lens"] == "extreme" for one in peak["views"])
    assert [one["slow"] for one in peak["acts"]] == [True, False] and not any(one["slow"] for other in (calm, rising, release) for one in other["acts"])


def test_the_one_blow_that_comes_at_the_audience_is_a_blow_that_can():
    """Nobody sees his own legs being kicked away. So the sword before it comes at the audience, and the sweep is seen from the ground, with the one who does it."""
    made = arc.shape(score(TALK, shot("x", act(2, "slash", at="head", to="partner"), act(1, "duck", "with")), shot("x", act(1, "sweep", to="partner"), act(2, "swept", "with"), views=[seen(1, "all", "whole", "side", "low"), seen(1, "foot", "detail", "side", "ground", from_act=1, on_hit=True)]), TALK, words=["calm", "rising", "peak", "release"]))
    assert any(one["side"] == "partner" and one["on_hit"] and one["on"] == "bela" for one in made[1]["views"])
    hit = next(one for one in made[2]["views"] if one["on_hit"])
    assert (hit["show"], hit["size"], hit["side"], hit["height"]) == ("foot", "half", "side", "ground")


def test_a_big_moment_without_a_fight_goes_to_the_hand_and_stays_with_a_face():
    pats = shot("x", act(2, "hug", to="partner"), act(1, "pat", to="partner"), views=[seen(1, "all", "far", "quarter"), seen(1, "one", "half", from_act=2)])
    made = arc.shape(score(TALK, WALK, pats, TALK, words=["calm", "rising", "peak", "release"]))[2]
    assert [(one["show"], one["size"], one["on"]) for one in made["views"]] == [("all", "whole", made["views"][0]["on"]), ("hand", "detail", "asha"), ("one", "face", "bela")] and not any(one["slow"] for one in made["acts"])
    calls = arc.shape(score(TALK, TALK, shot("x", act(1, "pant"), act(1, "shout"), visible=[1]), TALK, words=["calm", "rising", "peak", "release"]))[2]
    assert calls["views"][-1]["size"] == "face" and calls["views"][-1]["on"] == "asha" and calls["views"][-1]["move"] == "crash_in"


def test_there_is_time_for_the_face_after_an_embrace():
    hugs = shot("x", act(2, "hug", to="partner"), act(1, "pat", to="partner"))
    shots, problems = staging.stage(arc.shape(score(TALK, WALK, hugs, TALK, words=["calm", "rising", "peak", "release"])), [], [{"id": "asha"}, {"id": "bela"}], [])
    top = [one for one in shots if one["tension"] == "peak"]
    assert problems == [] and [one["view"]["size"] for one in top] == ["whole", "detail", "face"] and top[-1]["focus_on"] == "bela" and top[-1]["seconds"] > 1.5


def test_an_instrument_is_never_seen_from_its_edge():
    plays = shot("x", act(1, "jump"), act(1, "play", manner="hard"), visible=[1], views=[seen(1, "one", "whole", "side", "low"), seen(1, "one", "whole", "side", "level", from_act=2)])
    acts, spans = [{**one, "n": n, "who": "asha", "target": None} for n, one in enumerate(plays["acts"], 1)], {1: (.2, .7, 1.2), 2: (1.2, None, 5.0)}
    cuts = cutting.pictures([{**one, "on": "asha"} for one in plays["views"]], acts, spans, 5.0, ["asha"])
    assert len(cuts) == 2 and {view["side"] for _, _, view in cuts} <= {"quarter", "front"}
    walks = [{**one, "do": "walk"} for one in acts[1:]]
    assert cutting.pictures([{**plays["views"][0], "on": "asha", "from_act": 2}], walks, {2: spans[2]}, 5.0, ["asha"])[0][2]["side"] == "side"


KITE = {"id": "own_kite", "name": "Kite", "who": "asha", "from_start": True, "hold": "sheet"}


def test_short_presentation_keeps_action_and_both_grips_in_view():
    def view(size, side="front"):
        return [seen(1, "one", size, side)]
    asked = score(shot("Opening", act(1, "stay"), act(1, "admire"), visible=[1], views=[seen(1, "all", "far", "front", "low", move="rise")]),
                  shot("Raise it", act(1, "show", to="camera"), visible=[1], views=view("half")),
                  shot("Smile", act(1, "stay", thing=1), act(1, "nod"), visible=[1], views=[seen(1, "one", "half", "quarter", lens="long")]),
                  words=["calm","rising","release"])
    asked[0]["feelings"] = [dict(who="asha", from_act=2, feels="tender", more=[])]
    before = copy.deepcopy(asked)
    shots, issues, left = staging.fit(asked, [], [dict(id="asha")], [KITE], (), 7)
    assert not issues and not left and before == asked
    assert [s["view"]["size"] for s in shots] == ["far","half","half"]
    assert shots[0]["view"]["height"] == "level" and shots[0]["view"]["move"] != "rise"
    assert [s["marks"]["asha"]["yaw"] for s in shots] == [0,0,0]
    assert all(s["holds"] == {"asha": "own_kite"} for s in shots)
    assert [a["move"] for s in shots for a in s["actions"] if a["move"] != "stay"] == ["admire","show","nod"]
    assert shots[0]["faces"][0]["start"] < .2
    assert [s.get("goes_on") for s in shots] == [None, 0, 0]
    assert shots[2]["view"]["move"] == "orbit"
    assert shots[2]["view"]["lens"] == shots[1]["view"]["lens"]
    asked[2]["start"] = {"asha": "stand"}
    separate, issues, _ = staging.fit(asked, [], [dict(id="asha")], [KITE], (), 7)
    assert not issues and "goes_on" not in separate[2]


def staged(*shots, words=()):
    made = arc.shape(score(*shots, words=words))
    for raw in made:
        for one in raw["acts"]:
            one["thing"] = None
    shots, problems = staging.stage(made, [], [{"id": "asha"}, {"id": "bela"}], [KITE])
    assert problems == []
    first = [next(one for one in shots if one["tension"] == word and "goes_on" not in one) for word in words]
    return [(one.get("holds", {}), {a["move"]: a["how"].get("loose", False) for a in one["actions"]} | {a["move"]: a["how"].get("loose", False) for other in shots[shots.index(one) + 1:] if "goes_on" in other and other["tension"] == one["tension"] for a in other["actions"]}) for one in first]


def test_what_the_wind_has_taken_is_chased_and_caught():
    """The kite is seen in the air as long as somebody runs after it, and afterwards it is in the hands that have caught it."""
    lost, chased, caught, shown = staged(shot("x", act(1, "stay"), act(1, "lose", to="away")), shot("x", act(1, "run", to="away"), visible=[1]), shot("x", act(1, "jump_catch"), act(2, "gasp", "with")), shot("x", act(1, "show")), words=["calm", "rising", "peak", "release"])
    assert lost == ({"asha": "own_kite"}, {"stay": False, "lose": False}) and chased == ({"asha": "own_kite"}, {"run": True})
    assert caught[0] == {"asha": "own_kite"} and caught[1]["jump_catch"] is True and shown == ({"asha": "own_kite"}, {"show": False})


def test_the_other_one_catches_it_or_nobody():
    lost, falls, takes = staged(shot("x", act(1, "throw", to="partner")), shot("x", act(1, "nod"), visible=[1]), shot("x", act(2, "catch"), visible=[2]), words=["calm", "rising", "peak"])
    assert lost[0] == {"asha": "own_kite"} and falls[0] == {} and takes == ({"bela": "own_kite"}, {"catch": True})
    gone, runs = staged(shot("x", act(1, "lose", to="up")), shot("x", act(1, "run", to="away"), visible=[1]), words=["rising", "peak"])
    assert gone[0] == {"asha": "own_kite"} and runs == ({}, {"run": False})  # nobody will catch it, so it is gone
    nothing = staged(shot("x", act(1, "put_down")), shot("x", act(2, "jump_catch"), visible=[2]), words=["rising", "peak"])[1]
    assert nothing == ({}, {"jump": False})  # there is nothing in the air


def test_whoever_has_run_away_is_still_far_off():
    shots, _ = staging.stage(arc.shape(score(TALK, shot("x", act(1, "run", to="away")), shot("x", act(1, "jump"), act(2, "gasp", "with")), shot("x", act(2, "run", to="partner"), act(2, "pant"), apart="near"), TALK, words=["calm", "rising", "peak", "release", "release"])), [], [{"id": "asha"}, {"id": "bela"}], [])
    gaps = [one["marks"]["bela"]["x"] - one["marks"]["asha"]["x"] for one in shots if "goes_on" not in one]
    assert gaps[0] < 2 and gaps[2] > 4 and gaps[4] < 2.2


def test_a_colour_of_the_whole_film_is_no_mood():
    cold = dict(light={"tone": "cold"})
    made = arc.shape(score(*(shot("x", act(1, "nod"), **cold) for _ in range(3)), THROW | {"light": {"from": "side", "tone": "cold", "focus": "natural"}}, TALK, words=["calm", "calm", "rising", "peak", "release"]))
    assert [one["light"]["tone"] for one in made] == ["none", "none", "none", "cold", "none"] and made[3]["light"]["from"] == "side"
    few = arc.shape(score(shot("x", act(1, "nod"), **cold), TALK, TALK, THROW, TALK))
    assert few[0]["light"]["tone"] == "cold"


def test_a_film_holds_its_breath_and_then_everything_goes_fast():
    _, film = script()
    words = [one["tension"] for one in film["scenes"]]
    assert words == ["calm", "rising", "peak", "release", "release", "release"]
    pictures = film["scenes"][2]["pictures"]
    lasts = {word: [one["seconds"] for one in film["shots"] if one["tension"] == word] for word in tension.LEVELS}
    assert min(lasts["peak"]) < 1 < min(lasts["release"]) and len(pictures) >= 4
    assert pictures[0]["view"]["size"] == "detail" and .8 <= pictures[0]["seconds"] <= 1.3 and [a["move"] for a in pictures[0]["actions"]] == []  # eyes, and nothing moves
    assert film["shots"][-1]["seconds"] > 3  # and at the end nobody is in a hurry
    asked = copy.deepcopy(ANSWER)
    for one, word in zip(asked["shots"], ("calm", "calm", "rising", "rising", "peak", "release")):
        one["tension"] = word
    _, film = script(scene=asked)
    assert [one["tension"] for one in film["scenes"]] == ["calm", "calm", "rising", "rising", "peak", "release"]


def test_the_director_is_asked_for_the_wave():
    schema = choreographer.scene_schema(2, 1, 3, 5)
    fields = schema["properties"]["shots"]["items"]["properties"]
    assert fields["tension"]["enum"] == list(tension.LEVELS) and "big_moment" in schema["properties"] and fields["acts"]["items"]["properties"]["slow"] == {"type": "boolean"}
    assert all(what in choreographer.SCENE_RULES for what in tension.LEVELS.values())


def test_after_a_walk_the_film_goes_back_to_what_the_director_wanted():
    """A long hug of which the director wanted a near picture: the way there is seen as a whole, and then the two of them."""
    acts = [dict(who="a", do="walk", target="b", to="partner", n=1), dict(who="a", do="hug", target="b", n=2)]
    one = {"on": "a", "from_act": 1, "on_hit": False, **view.USUAL, "size": "half", "lens": "long"}
    cuts = cutting.pictures([one], acts, {1: (0, None, 2.0), 2: (2.0, None, 4.2)}, 4.8, ["a", "b"])
    assert [cut["size"] for _, _, cut in cuts] == ["whole", "half"] and cuts[1][0] == pytest.approx(2.0 + cutting.STEP, abs=1 / 24)
    assert len(cutting.pictures([one], acts, {1: (0, None, 2.0), 2: (2.0, None, 4.2)}, 4.8, ["a", "b"], "a", .2)) == 1  # nothing cuts into a voice


# --- slow motion ---

def test_the_time_of_the_world_and_of_the_film():
    slow = [(1.0, 1.36), (3.0, 3.18)]
    times = [n / 24 for n in range(140)]
    world = [motion.quick(t, slow) for t in times]
    assert world == sorted(world) and all(motion.drawn(w, slow) == pytest.approx(t) for w, t in zip(world, times))
    assert motion.quick(.9, slow) == .9 and motion.quick(1.5, slow) == pytest.approx(1 + .5 * motion.SLOW) and motion.quick(2.5, slow) == pytest.approx(2.5 - .36 * (1 / motion.SLOW - 1))
    assert [motion.quick(t, []) for t in times] == times == [motion.drawn(t, []) for t in times]  # without it nothing changes, not even by rounding
    assert motion.check_how("jump", {"slow": True}) == [] and motion.check_how("jump", {"slow": 1}) and motion.check_how("jump", {"slow": "yes"})


def test_every_action_that_can_be_drawn_out_has_its_moment():
    for name, word in motion.ACTIONS.items():
        part = motion.drawn_out(name)
        assert (part is not None) == (word["kind"] == "attack" or name in motion.PEAK), name
        if part:
            assert 0 < part[1] - part[0] < .5 and part[0] > 0 and part[1] <= word["seconds"], name
    fall = motion.drawn_out("sweep", None, "swept")
    assert fall[0] > motion.ACTIONS["sweep"]["contact"] > motion.drawn_out("sweep")[1]  # he hangs in the air, or time stands still right before it


def blow(*actions, slow=True, seconds=5.0, first=0, **more):
    return {"seed": 1, "frames": round(seconds * 24) - first, "take": {"frames": round(seconds * 24), "first": first}, "effects": [], "begins": {"a": "stand", "b": "stand"},
            "actions": [{"who": who, "move": move, "start": start, "target": "b" if who == "a" else "a", "how": {"slow": True} if slow and n == 0 else {}} for n, (who, move, start) in enumerate(actions)], **more}


def test_picture_and_sound_agree_on_slow_motion():
    kick = ("a", "sweep", .5), ("b", "swept", .5 + motion.ACTIONS["sweep"]["contact"])
    (fast,), (lands,) = moves.fight(blow(*kick, slow=False), REACTIONS)
    (slow,), (late,) = moves.fight(blow(*kick), REACTIONS)
    extra = (motion.FALLING["swept"][1] - motion.FALLING["swept"][0]) * (1 / motion.SLOW - 1)
    assert slow["time"] == fast["time"] and late - lands == pytest.approx(extra, abs=1e-6)  # the blow is as fast as ever, and then he hangs in the air
    parts = moves.slowed(blow(*kick)["actions"], moves.fight(blow(*kick), REACTIONS)[0])
    assert len(parts) == 1 and parts[0][0] > slow["moment"]
    body = [moves.freeze(motion.quick(n / 24, parts), [(slow["moment"], 3 / 24)]) for n in range(120)]
    assert body == sorted(body) and body[round(late * 24)] == pytest.approx(.5 + motion.ACTIONS["sweep"]["contact"] + .44, abs=.05)
    heard = {name: [cue.frame for cue in foley.cues(blow(*kick, slow=how, effects=["dust"]), REACTIONS) if cue.sound == "dust"] for name, how in (("slow", True), ("fast", False))}
    assert heard["slow"][0] - heard["fast"][0] == pytest.approx(extra * 24, abs=1.1)
    (cut,), _ = moves.fight(blow(*kick, first=24), REACTIONS)
    assert cut["time"] == pytest.approx(slow["time"] - 1)  # the same moment, counted from a later picture


def test_a_jump_is_slow_at_its_top_and_the_shot_is_long_enough():
    leap = lambda word: script(scene={**ANSWER, "things": [], "shots": [{**one, "tension": level} for one, level in zip((ANSWER["shots"][0], ANSWER["shots"][1], shot("She jumps", act(1, "jump"), visible=[1], views=[seen(1, "one", "whole", "side", "low")]), shot("He laughs", act(2, "laugh"), line=2, visible=[2])), ("calm", "rising", word, "release"))]})[1]
    big, small = leap("peak"), leap("rising")
    jump = next(a for a in big["scenes"][2]["actions"] if a["move"] == "jump")
    assert jump["how"]["slow"] is True and not any(a["how"].get("slow") for one in small["scenes"][2:] for a in one["actions"] if one["tension"] != "peak")
    top = jump["start"] + motion.PEAK["jump"]
    part = [(jump["start"] + t) for t in motion.drawn_out("jump", jump["how"])]
    begins = sum(one["seconds"] - one.get("goes_on", 0) for one in big["scenes"][2]["pictures"][:2])
    daring = big["scenes"][2]["pictures"][2]
    assert daring["view"]["height"] == "ground" and daring["view"]["lens"] == "extreme" and begins <= part[0] + .1 and begins + daring["seconds"] > motion.drawn(top, [part]) + .3  # from below, and as long as the time stands still


def test_two_beats_of_a_heart_before_the_big_moment():
    eyes = blow(("a", "sweep", 1.3), seconds=4, tension="peak", view={"show": "eyes", "size": "detail"})
    eyes["frames"] = 24
    beats = [cue.frame for cue in foley.cues(eyes, REACTIONS) if cue.sound == "heartbeat"]
    assert len(beats) == 2 and foley.breath(eyes)
    for other in ({**eyes, "tension": "rising"}, {**eyes, "view": {"show": "all", "size": "whole"}}, {**eyes, "take": {"frames": 96, "first": 24}}, {key: value for key, value in eyes.items() if key != "tension"}):
        assert not foley.breath(other) and not [cue for cue in foley.cues(other, REACTIONS) if cue.sound == "heartbeat"]


# --- in words ---

def test_every_action_can_be_told():
    assert set(told.SAID) == set(motion.ACTIONS) and set(told.WAYS) == set(motion.TO) and set(told.MANNERS) == set(motion.MANNERS)
    for name in motion.ACTIONS:
        for to in (None, *motion.TO):
            words = told.told({"move": name, "how": {"to": to, "manner": "slow", "slow": True} if to else {}}, "Bela")
            assert "{" not in words and "  " not in words and words == words.strip() and (not to or words.endswith("in slow motion" if name == "lose" else "slowly in slow motion")), (name, to)


def test_a_shot_is_told_as_a_sentence():
    from aniforge.sarvam import director
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    said = [told.happens(project, one["id"]) for one in project["shots"]]
    assert "Asha takes a fighting stance" in said[0] and any("Everybody holds their breath." == one for one in said)
    assert any("Asha whirls round and kicks the legs of Bela away in slow motion" in one for one in said) and any("then lowers the hands, then pulls Bela up. Bela gets up." in one for one in said)
    assert told.told({"move": "lose", "how": {"to": "up", "manner": "scared"}}, "Bela") == "loses it and it flies off" and told.told({"move": "run", "how": {"to": "away", "loose": True, "manner": "fast"}}, "Bela") == "runs away after it fast"
