"""A scene that somebody describes like a director becomes a film in which everybody can see what happens. The models are stand-ins here, nothing is spent."""

import copy
import json
import random
import subprocess
from pathlib import Path

import pytest

from aniforge.sarvam import choreographer, director, set_designer, staging
from aniforge.sarvam.client import SarvamError
from aniforge.shared import effect, formats, light, motion, view, world
from aniforge.shared.design import blank
from aniforge.shared.job import build_job, takes, together

SCENE = """The tiled roof of an old house at sunset. Asha, 25, a woman in a dark red coat, and Bela, 50, a man with white hair in a grey robe. Each of them holds a sword.
Shot 1. Wide. They face each other and take their stance.
Shot 2. Close on Asha. She says: "Now."
Shot 3. He swings at her head, she ducks, spins and kicks his legs away. He falls onto his back.
Shot 4. She gets up and points the sword down at him.
Shot 5. He lies there and laughs. He says: "You win."
Shot 6. She pulls him up. No rain."""


def act(who, do, when="then", **more):
    return {"who": who, "do": do, "when": when, "to": "none", "manner": "none", "at": "none", "side": "none", "free_hand": "none", "metres": 0, "thing": 0, **more}


def seen(on=1, show="all", size="whole", side="side", height="level", lens="normal", tilt="none", move="still", from_act=1, on_hit=False):
    return dict(on=on, show=show, size=size, side=side, height=height, lens=lens, tilt=tilt, move=move, from_act=from_act, on_hit=on_hit)


# How the simple cameras of these scenes are written in words.
WORDS = {"wide_two": dict(size="far", lens="wide"), "low_side_track": dict(height="low", move="follow"), "orbit": dict(move="orbit"), "low_angle": dict(show="one", size="half", height="low"), "close_up": dict(show="one", size="face", side="quarter"),
         "push_in_gentle": dict(show="one", size="half", side="quarter", move="push_in"), "fixed": dict(show="one", size="half", side="quarter")}


def shot(shows, *acts, line=0, visible=(1, 2), on=0, stand="facing", apart="normal", first=0, camera="wide_two", effects=(), start=("as_before", "as_before"), views=None, light=None, flies=()):
    views = views or [seen(on or (acts[0]["who"] if acts else visible[0]), **WORDS[camera])]
    return {"shows": shows, "start": list(start), "line": line, "visible": list(visible), "stand": stand, "apart": apart, "first": first, "views": views, "effects": list(effects), "strength": .7,
            "light": {"from": "natural", "tone": "none", "focus": "natural", **(light or {})}, "flies": [dict(zip(("effect", "who", "from_act"), one)) for one in flies], "acts": list(acts)}


def flying(name="Sparks", shape="spark", moves="bursts", at="hit", **more):
    """An effect that the director has invented."""
    return {"name": name, "shape": shape, "moves": moves, "at": at, "colour": "#ffe9a0", "second": "#ff8a3a", "glows": True, "size": "normal", "amount": "some", "speed": "normal", "because": "swords", **more}


ANSWER = {"scene": "Two fighters on a roof.",
          "things": [{"name": "Sword of Asha", "because": "holds a sword", "who": 1, "from_start": True, "hold": "weapon", "look": "steel"}, {"name": "Sword of Bela", "because": "holds a sword", "who": 2, "from_start": True, "hold": "weapon", "look": "steel"},
                     {"name": "Trumpet", "because": "needs loud brass music", "who": 2, "from_start": True, "hold": "fist", "look": "brass"}],
          "own_effects": [flying(), flying("Ribbon of light", "ribbon", "falls", "thing", glows=False)],
          "shots": [shot("They take their stance", act(1, "guard"), act(2, "guard", "with")), shot("Asha speaks", act(1, "nod"), line=1, visible=[1], on=1, camera="close_up"),
                    shot("He cuts, she ducks and sweeps", act(2, "slash", at="head", to="partner"), act(1, "duck", "with"), act(1, "sweep", to="partner"), act(2, "swept", "with"), camera="low_side_track", effects=["dust", "rain"], light={"from": "backlight", "focus": "to_partner"}, flies=[(1, 1, 3), (2, 2, 1)]),
                    shot("The point of the sword", act(1, "rise"), act(1, "aim", to="down"), on=1, camera="low_angle"), shot("He laughs", act(2, "laugh", manner="happy"), line=2, visible=[2], on=2, camera="push_in_gentle"),
                    shot("She helps him up", act(1, "relax"), act(1, "help_up", to="partner"), act(2, "rise", "with"), camera="wide_two")]}
SWORD = {"two_hands": True, "second": [-10, 0, 0], "end": [80, 0, 0], "forms": [
    {"shape": "sweep", "finish": "metal", "colour": "#c8d0dc", "points": [[4, 0, 0, 2, .4], [80, 0, 1, .5, .1]], "triangles": [], "copies": 1, "step": [0, 0, 0]},
    {"shape": "sweep", "finish": "cel", "colour": "#402018", "points": [[-14, 0, 0, 1.5, 1.5], [3, 0, 0, 1.5, 1.5]], "triangles": [], "copies": 1, "step": [0, 0, 0]}]}
STORY = {"title": "Two", "story": "A duel with swords on a roof.", "style": "cel", "conflict": "fight",
         "characters": [{"name": "Asha", "description": "A woman, 25, dark red coat.", "voice_brief": "calm"}, {"name": "Bela", "description": "A man, 50, grey robe.", "voice_brief": "deep"}],
         "lines": [{"who": 1, "direction": "neutral", "sound": None, "meaning": "Now."}, {"who": 2, "direction": "happy", "sound": None, "meaning": "You win."}]}
SETTING = {"name": "Roof", "sky": "#384977", "horizon": "#ff9454", "ground": "#904133", "surface": "stone", "sun": -30, "ink": 1, "shade": 1,
           "layers": [{"kind": "wall", "colour": "#58eafe", "x": 2, "depth": 9, "base": 0, "height": 4, "width": 1, "span": 9, "count": 5, "profile": []}]}


class Fake:
    studio = False

    def __init__(self, **answers):
        self.answers, self.asked = {"scene": ANSWER, "thing": SWORD, "story": {**STORY, "setting": SETTING}, **answers}, []

    def write(self, messages, name, schema, max_tokens, picture=None):
        self.asked.append((name, messages[-1]["content"], schema))
        if name == "shots":
            return {slot: {"seconds": 2, "camera": "close_up", "actions": [{"who": "asha", "move": "punch_jab" if "fight" in slot else "guard", "start": 0}], "effects": [], "strength": .5} for slot in schema["properties"]}
        found = self.answers[name]
        found = found.pop(0) if isinstance(found, list) else found(messages[-1]["content"]) if callable(found) else found
        if isinstance(found, Exception):
            raise found
        return copy.deepcopy(found)


def scenes(shots):
    """The shots as the director wrote them: all pictures of one action are put together again."""
    played, out = takes([formats.full_shot(one) for one in shots]), []
    for one in shots:
        frames, first, acts, _ = played[one["id"]]
        if one.get("goes_on") is None:
            out.append({**one, "actions": acts, "seconds": frames / 24, "pictures": []})
        out[-1]["pictures"].append(one)
        if one["line"]:
            out[-1] |= {"line": one["line"], "line_start": one.get("line_start", .2) + first / 24}
    return out


def script(limit=40, idea=SCENE, **answers):
    api = Fake(**answers)
    film = director.write_script(api, idea, limit, ("en-IN", "en-IN"), direct=choreographer.direct)
    return api, {**film, "scenes": scenes(film["shots"])}


def goes_on(action):
    """Whether it only continues what the shot before has shown."""
    return bool(action["how"].get("moving")) and action["move"] not in motion.SPEED


def moves(one, who=None):
    return [a["move"] for a in one["actions"] if who in (None, a["who"]) and not goes_on(a)]


def test_an_ordinary_prop_does_not_emit_power_waves_without_a_cue():
    wave = flying("Reflection", "ring", "waves", "thing")
    answer = {**ANSWER, "own_effects": [wave, flying("Sparks", "spark", "bursts", "thing")]}
    def shown(idea):
        _, film = script(idea=idea, scene=answer)
        return {e["effect"]["shape"] for s in film["shots"] for e in s.get("shows", [])}
    assert shown(SCENE) == {"spark"}
    assert shown(SCENE + " The sword emits waves of light.") == {"ring", "spark"}
    assert shown(SCENE + " The sword emits rings of light.") == {"ring", "spark"}


def test_every_shot_of_the_director_is_in_the_film_and_in_its_order():
    api, film = script()
    assert len(film["scenes"]) == 6 and [one["line"] for one in film["scenes"]] == [None, "line_01", None, None, "line_02", None]
    assert [moves(one, "asha") for one in film["scenes"]] == [["guard"], ["nod"], ["duck", "sweep"], ["rise", "aim"], [], ["relax", "help_up"]]
    assert film["scenes"][1]["visible"] == ["asha"] and film["scenes"][4]["visible"] == ["bela"] and film["scenes"][4]["focus_on"] == "bela"
    assert SCENE in api.asked[-3][1] and "Make 6 to 8 shots" in api.asked[-3][1]  # the model gets every word of the scene, and as many shots as were written
    assert "rain" not in film["scenes"][2]["effects"] and "dust" in film["scenes"][2]["effects"]  # no rain, the user said
    assert [thing["name"] for thing in film["things"]] == ["Sword of Asha", "Sword of Bela"]  # nobody asked for a trumpet
    assert film["notes"] == [] and formats.check_shots(film["shots"], ["line_01", "line_02"], ["asha", "bela"], 40, film["things"]) == []


def test_whoever_ducks_is_down_when_the_blade_passes_and_whoever_is_kicked_falls_at_that_moment():
    _, film = script()
    cut, duck, sweep, fall = (next(a for a in film["scenes"][2]["actions"] if a["move"] == name) for name in ("slash", "duck", "sweep", "swept"))
    assert cut["start"] + motion.ACTIONS["slash"]["contact"] == pytest.approx(duck["start"] + motion.ACTIONS["duck"]["safe"], abs=.02)
    assert fall["start"] == pytest.approx(sweep["start"] + motion.ACTIONS["sweep"]["contact"], abs=.02) and sweep["start"] > cut["start"] + motion.ACTIONS["slash"]["contact"]
    assert film["scenes"][2]["seconds"] > fall["start"] + motion.ACTIONS["swept"]["seconds"]  # the audience sees how it ends
    assert cut["target"] == "asha" and sweep["target"] == "bela" and film["scenes"][2]["actions"][0]["start"] >= .3  # a moment to see who is where


def test_bodies_go_on_from_shot_to_shot():
    _, film = script()
    assert [one["begins"].get("bela") for one in film["scenes"]] == ["stand", None, "guard", "lie_back", "lie_back", "lie_back"]
    assert [one["begins"].get("asha") for one in film["scenes"]] == ["stand", "guard", "guard", "crouch", None, "guard"]
    # A model that forgets to let somebody get up: the app does it.
    late = copy.deepcopy(ANSWER)
    late["shots"][5]["acts"] = [act(2, "run", to="away"), act(1, "wave")]
    _, film = script(scene=late)
    last = [a for a in film["scenes"][5]["actions"] if not goes_on(a)]
    assert [(a["who"], a["move"]) for a in last][:2] == [("bela", "rise"), ("bela", "run")] and last[1]["start"] >= motion.RISE["lie_back"]


def test_a_gesture_lasts_over_the_cut_until_the_body_does_something_else():
    _, film = script()
    kept = [[(a["who"], a["move"]) for a in one["actions"] if goes_on(a)] for one in film["scenes"]]
    assert kept == [[], [], [], [], [], [("asha", "aim")]]  # the sword still points at him while he laughs, then she lowers it
    shots = [*ANSWER["shots"][:2], shot("They hug", act(1, "hug", to="partner")), shot("For a long time", act(1, "stay"), line=2, camera="fixed"), shot("He goes", act(2, "walk", to="out"), act(1, "reach", to="partner")), shot("Alone", act(1, "sigh"), visible=[1], on=1)]
    _, film = script(scene={**ANSWER, "shots": shots})
    assert {(a["who"], a["move"]) for a in film["scenes"][3]["actions"]} == {("asha", "hug"), ("bela", "hug")} and film["scenes"][3]["seconds"] > 1.5
    assert [a["move"] for a in film["scenes"][4]["actions"] if a["who"] == "bela"] == ["hug", "walk"] and moves(film["scenes"][5]) == ["sigh"]
    alone = [(a["move"], a["start"]) for a in film["scenes"][4]["actions"] if a["who"] == "asha"]
    walks = next(a["start"] for a in film["scenes"][4]["actions"] if a["move"] == "walk")
    assert [move for move, _ in alone] == ["hug", "stay", "reach"] and walks < alone[1][1] < walks + .5  # nobody goes on hugging the air


def test_a_hug_is_not_let_go_only_to_stay():
    bodies = {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}
    one = lambda do, who, when="then": {"do": do, "who": who, "target": "b" if who == "a" else "a", "when": when}
    made, long = staging.timeline([one("hug", "a"), one("stay", "a"), one("stay", "b", "with")], bodies, .9)
    assert [a["move"] for a in made] == ["hug", "hug"] and long > motion.ACTIONS["hug"]["seconds"] + 1


def test_the_line_waits_until_the_laughter_is_over():
    shots = [ANSWER["shots"][0], shot("She pants and shouts", act(1, "pant"), act(1, "shout"), line=1, visible=[1], on=1), shot("He laughs, then speaks", act(2, "laugh", manner="happy"), line=2, visible=[2], on=2)]
    _, film = script(scene={**ANSWER, "shots": shots})
    shout = next(a for a in film["scenes"][1]["actions"] if a["move"] == "shout")
    assert film["scenes"][1]["line_start"] == pytest.approx(shout["start"] + .32, abs=.02) and film["scenes"][2]["line_start"] > 1.5
    assert all(one["seconds"] >= one["line_start"] + staging.speaking_seconds(line["text"]) for one, line in zip(film["scenes"][1:], film["lines"]))


def test_whoever_is_pulled_up_and_whoever_pulls_hold_on_until_both_stand():
    _, film = script()
    pull, rise = (next(a for a in film["scenes"][5]["actions"] if a["move"] == name) for name in ("help_up", "rise"))
    assert rise["how"]["to"] == "partner" and rise["start"] > pull["start"] + motion.ACTIONS["help_up"]["contact"]
    assert pull["start"] + pull["how"]["seconds"] > rise["start"] + rise["how"]["seconds"]


def test_the_two_stand_where_the_first_action_can_reach():
    _, film = script()
    marks = film["scenes"][2]["marks"]
    assert marks["asha"]["yaw"] == 90 and marks["bela"]["yaw"] == -90 and marks["asha"]["x"] < 0 < marks["bela"]["x"]
    assert marks["bela"]["x"] - marks["asha"]["x"] == pytest.approx(motion.ACTIONS["slash"]["reach"] + .35, abs=.02)
    chase = [{**shot("The chase", act(1, "run"), act(2, "run", "with"), stand="one_behind_the_other", first=2)}, {**shot("He turns left", act(1, "run"), act(2, "run", "with"), stand="one_behind_the_other", first=1)}]
    _, film = script(scene={**ANSWER, "shots": [*ANSWER["shots"][:2], *chase, ANSWER["shots"][4]]})
    right, left = (film["scenes"][n]["marks"] for n in (2, 3))
    assert {m["yaw"] for m in right.values()} == {90} and right["bela"]["x"] > right["asha"]["x"]  # both run to the right, she is behind
    assert {m["yaw"] for m in left.values()} == {-90} and left["asha"]["x"] < left["bela"]["x"]  # nobody jumps to the other side of the picture
    assert all(a["how"]["moving"] and a["start"] == 0 for a in film["scenes"][2]["actions"])


def test_somebody_far_away_comes_near_first():
    bodies = {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}
    one = lambda do, who="a", **more: {"do": do, "who": who, "target": "b" if who == "a" else "a", "when": "then", **more}
    made, _ = staging.timeline([one("hug")], bodies, 4.4)
    assert [a["move"] for a in made] == ["walk", "hug", "hug"] and made[0]["how"]["to"] == "partner" and {a["who"] for a in made[1:]} == {"a", "b"}  # it takes two
    made, _ = staging.timeline([one("punch_heavy")], {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}, 4.4)
    assert [a["move"] for a in made] == ["run", "punch_heavy"] and made[1]["start"] >= made[0]["start"] + made[0]["how"]["seconds"]
    made, _ = staging.timeline([one("walk", to="partner")], {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}, 1.1)
    assert made == []  # already there


def test_nobody_falls_twice():
    """A model likes to write the fall once as what the kick does and once more as a word of its own. He would fly up from the ground."""
    one = lambda who, do, when="then", to="none": {"who": who, "do": do, "when": when, "target": "b" if who == "a" else "a", "to": to, "manner": "none", "at": "none", "side": "none", "free_hand": "none", "metres": 0, "thing": 0}
    for falls in (["swept", "knockdown"], ["knockdown", "thrown_back"], ["swept"]):
        bodies = {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}
        made, _ = staging.timeline([one("a", "sweep", to="partner"), one("b", falls[0], "with"), *(one("b", word) for word in falls[1:])], bodies, 1.2)
        assert [row["move"] for row in made if row["who"] == "b"] == falls[:1] and bodies["b"].posture in staging.LYING


def test_the_goalkeeper_dives_the_girl_leaps_over_him_and_nobody_claps_on_the_belly():
    shots = [*ANSWER["shots"][:2], shot("He dives, she leaps", act(2, "dive", to="partner"), act(1, "leap", "with", to="away")), shot("On his knees", act(2, "facepalm"), visible=[2], on=2, start=("as_before", "knees")),
             shot("He claps for her", act(2, "clap"), act(1, "celebrate"), line=2), shot("Again on the belly", act(2, "trip"), act(2, "wave"))]
    _, film = script(scene={**ANSWER, "shots": shots})
    dive, leap = film["scenes"][2]["actions"]
    assert (dive["move"], leap["move"]) == ("dive", "leap") and leap["start"] > dive["start"] and leap["how"]["to"] == "partner"
    marks = film["scenes"][2]["marks"]
    assert marks["bela"]["x"] - marks["asha"]["x"] > 3  # room for a man who lies there, and she lands behind him
    assert film["scenes"][3]["begins"]["bela"] == "knees" and moves(film["scenes"][3]) == ["facepalm"] and moves(film["scenes"][4], "bela") == ["clap"]
    assert moves(film["scenes"][5], "bela") == ["rise", "trip", "sink_down", "wave"]


def test_what_makes_no_sense_is_sent_back_once_and_then_left_out():
    wrong = copy.deepcopy(ANSWER)
    wrong["things"] = []
    api, film = script(scene=[wrong, copy.deepcopy(ANSWER)])
    assert "no weapon in the hand for slash" in api.asked[2][1] and moves(film["scenes"][2], "bela")[0] == "slash"
    _, film = script(scene=wrong)
    assert "slash" not in moves(film["scenes"][2]) and any("no weapon" in note for note in film["notes"]) and moves(film["scenes"][2], "asha") == ["duck", "sweep"]


def test_a_film_that_is_too_long_gets_quicker_before_it_loses_a_shot():
    _, long = script(limit=60)
    whole = sum(one["seconds"] for one in long["scenes"])
    _, film = script(limit=whole * .9)
    assert len(film["scenes"]) == 6 and sum(one["seconds"] for one in film["scenes"]) <= whole * .9 and film["notes"] == []
    blow = next(a for a in film["scenes"][2]["actions"] if a["move"] == "slash")
    assert "seconds" not in blow["how"]  # a blow keeps its force
    _, film = script(limit=whole * .55)
    assert len(film["scenes"]) < 6 and any("left out" in note for note in film["notes"]) and [one["line"] for one in film["scenes"] if one["line"]] == ["line_01", "line_02"]


@pytest.mark.parametrize("seed", range(4))
def test_any_answer_of_the_director_becomes_a_film(seed):
    """Whatever is written in the right form is put right here, or left out. Nobody loses the whole direction because of one blow that comes too late."""
    r = random.Random(seed)
    any_of, maybe = lambda key: r.choice(list(view.FIELDS[key])), lambda names: r.choice(("none", *names))
    for _ in range(25):
        shots = []
        for n in range(r.randint(3, 8)):
            acts = [act(r.randint(1, 2), r.choice(list(motion.ACTIONS)), r.choice(("then", "then", "with")), to=maybe(motion.TO), manner=maybe(motion.MANNERS), at=maybe(motion.HEIGHTS), side=maybe(motion.SIDES), metres=r.choice((0, 2, 9)), thing=r.randint(0, 2)) for _ in range(r.randint(1, 6))]
            views = [seen(r.randint(1, 2), r.choice(choreographer.SHOWS), *map(any_of, ("size", "side", "height", "lens", "tilt", "move")), r.randint(1, len(acts) + 1), r.random() < .3) for _ in range(r.randint(1, 4))]
            for one in acts:
                one["slow"] = r.random() < .2
            shots.append({**shot(f"Shot {n}", *acts, visible=r.choice(([1, 2], [1], [2])), stand=r.choice(choreographer.STANDS), apart=r.choice(list(staging.APART)), first=r.randint(0, 2), start=(r.choice(choreographer.STARTS), r.choice(choreographer.STARTS)), views=views), "tension": r.choice(("calm", "rising", "peak", "release"))})
        for number, n in enumerate(sorted(r.sample(range(len(shots)), 2)), 1):
            shots[n]["line"] = number
        _, film = script(limit=r.choice((25, 40, 60)), scene={**ANSWER, "shots": shots})
        assert not any("simple moves" in note for note in film["notes"]) and formats.check_shots(film["shots"], ["line_01", "line_02"], ["asha", "bela"], None, film["things"]) == []
        for one, speaker in ((next(one for one in film["shots"] if one["line"] == line), who) for line, who in (("line_01", "asha"), ("line_02", "bela"))):
            assert one["view"]["show"] == "all" or one["view"]["show"] == "one" and one["focus_on"] == speaker
            assert together(film["shots"], one["id"])[-1] == one["id"]  # nothing cuts into a voice
        assert 1 <= sum(one["tension"] == "peak" for one in film["scenes"]) <= 2


def test_animals_do_what_they_can_and_start_as_the_scene_says():
    animals = {**STORY, "characters": [{"name": "Tara", "description": "A robot, old and rusty.", "voice_brief": ""}, {"name": "Chiku", "description": "A fox, small and orange.", "voice_brief": ""}], "lines": []}
    answer = {**ANSWER, "things": [], "shots": [shot("The fox freezes", act(2, "shiver"), visible=[2], on=2, start=("stand", "curl")), shot("It comes", act(1, "kneel"), act(1, "reach", to="partner"), act(2, "walk", to="partner"), act(2, "clap")), shot("Warm", act(1, "pat", to="partner"), act(2, "curl_up"))]}
    api = Fake(story={**animals, "setting": SETTING}, scene=answer)
    film = director.write_script(api, "A robot finds a small orange fox in the snow.", 40, ("en-IN", "en-IN"), silent=True, direct=choreographer.direct)
    assert film["shots"][0]["begins"] == {"chiku": "curl"} and moves(film["shots"][0]) == ["shiver"]
    assert moves(film["shots"][1], "chiku") == ["rise", "walk", "celebrate"]  # a fox has no hands to clap
    assert "This body is no person (A fox)" in next(text for name, text, _ in api.asked if name == "scene") and "(A robot)" not in str(api.asked)


def test_whoever_came_near_is_still_near_in_the_next_shot():
    shots = [*ANSWER["shots"][:2], shot("She comes nearer", act(1, "sneak", to="partner"), act(1, "sniff", to="partner")), shot("She looks closely", act(1, "sniff", to="partner"), line=2), shot("He runs away", act(2, "run", to="away")), shot("Far apart", act(1, "wave"), apart="far")]
    _, film = script(scene={**ANSWER, "things": [], "shots": shots})
    gap = [one["marks"]["bela"]["x"] - one["marks"]["asha"]["x"] for one in film["scenes"] if len(one["marks"]) == 2]
    assert gap[1] > 1.5 and gap[2] == pytest.approx(motion.apart("sniff"), abs=.25) and gap[-1] > 4


def test_objects_change_hands():
    bread = {"name": "Bread", "because": "the bread", "who": 1, "from_start": False, "hold": "palm", "look": "flat"}
    answer = {**ANSWER, "things": [bread], "shots": [shot("Up", act(1, "pick_up", thing=1), line=1), shot("Give", act(1, "give", to="partner", thing=1), act(2, "take", "with")), shot("Eat", act(2, "eat", thing=1), line=2), shot("Throw", act(2, "throw", thing=1)), shot("Gone", act(2, "wave"))]}
    api = Fake(scene=answer)
    film = director.write_script(api, "Asha picks up the bread and gives it to Bela.", 40, ("en-IN", "en-IN"), direct=choreographer.direct)
    bread = film["things"][0]["id"]
    assert [one.get("holds") for one in scenes(film["shots"])] == [{"asha": bread}, {"asha": bread}, {"bela": bread}, {"bela": bread}, None]


def test_what_somebody_does_with_an_object_says_how_it_is_held():
    """The guitar lies on the ground first, so the model called that its place, and the boy played the air."""
    thing = {"name": "Red electric guitar", "because": "a red guitar", "who": 1, "from_start": True, "hold": "ground", "look": "red"}
    shots = [shot("In", act(1, "sneak"), line=1), shot("Up", act(1, "pick_up", thing=1)), shot("He plays", act(1, "play", thing=1)), shot("She bows", act(2, "bow"), line=2)]
    idea = "Asha finds a red guitar on the ground and plays it."
    make = lambda one, acts: director.write_script(Fake(scene={**ANSWER, "things": [one], "shots": acts}), idea, 40, ("en-IN", "en-IN"), direct=choreographer.direct)
    film = make(thing, shots)
    assert film["things"][0]["hold"] == "body" and [bool(one.get("holds")) for one in scenes(film["shots"])] == [False, True, True, True]
    ball = {**thing, "name": "Football", "because": "a red guitar"}
    kicks = [shot("In", act(1, "sneak"), line=1), shot("Kick", act(1, "kick_ball", thing=1)), shot("She bows", act(2, "bow"), line=2)]
    assert make(ball, kicks)["things"][0]["hold"] == "ground"  # and a ball that is kicked stays there


def test_without_the_director_the_simple_moves_are_used():
    api = Fake(scene=SarvamError("The Sarvam credits are used up."))
    film = director.write_script(api, "A duel", 30, ("en-IN", "en-IN"), direct=choreographer.direct)
    assert "things" not in film and "credits are used up" in film["notes"][0] and film["shots"]


def test_an_object_that_cannot_be_built_is_plain_but_there():
    _, film = script(thing=[SarvamError("Sarvam had a problem"), copy.deepcopy(SWORD)])
    assert len(film["things"]) == 2 and world.check_things(film["things"]) == [] and any("A plain one is used" in note for note in film["notes"])
    for hold, plain in choreographer.PLAIN.items():
        assert world.check_thing({"id": "own_x", "name": "x", "because": "x", "hold": hold, **plain}) == [], hold


def test_the_width_of_a_sweep_goes_where_the_model_was_told():
    """The renderer measures the first radius of a sweep along X from back to front. That is the edge of a sword, but it would show a guitar from its side."""
    sweep = {"shape": "sweep", "finish": "cel", "colour": "#a01818", "points": [[-22, 0, 0, 16, 3.5], [18, 0, 0, 14, 3.5]], "triangles": [], "copies": 1, "step": [0, 0, 0]}
    answer = {"two_hands": True, "second": [45, 0, 2], "end": [100, 0, 2], "forms": [sweep, {**sweep, "points": [[0, -8, 4, 1, 2], [0, 8, 4, 1, 2]]}]}
    make = lambda hold: choreographer.build_thing(Fake(thing=answer), {"id": "own_x", "name": "Thing", "because": "x", "hold": hold, "look": "x"})["forms"]
    assert make("body")[0]["points"][0] == [-22, 0, 0, 3.5, 16] and make("body")[1]["points"][0] == [0, -8, 4, 1, 2]
    assert make("weapon")[0]["points"][0] == [-22, 0, 0, 16, 3.5]


def test_small_slips_do_not_cost_the_object():
    """A good kite was replaced by a brown box, because its tail was long and a form had two numbers too many."""
    form = lambda shape, points, **more: {"shape": shape, "finish": "cel", "colour": "#d42a1e", "points": points, "triangles": [], "copies": 1, "step": [0, 0, 0], **more}
    kite = {"two_hands": False, "second": [0, 0, 0], "end": [30, 0, 0], "forms": [form("mesh", [[0, 25, 0], [30, 5, 0], [0, -35, 0], [-30, 5, 0]], triangles=[[0, 1, 2], [0, 2, 3]]), form("sweep", [[0, -35, .6, 1.2, .2], [0, -295, .6, .5, .2]]), form("ellipsoid", [[0, -50, 1.2, 3, 2.5], [3, 2.5, .4]], copies=8, step=[0, -25, 0])]}
    order = {"id": "own_kite", "name": "Kite", "because": "a red kite", "hold": "sheet", "look": "red"}
    made = choreographer.build_thing(Fake(thing=kite), order)
    assert world.check_thing(made) == [] and made["second"] is not None
    heights = [p[1] for one in made["forms"][:2] for p in one["points"]]
    assert max(heights) - min(heights) == pytest.approx(choreographer.LARGEST, abs=.1) and made["forms"][0]["points"][1][0] == made["end"][0] == pytest.approx(22.5, abs=.1) and len(made["forms"][2]["points"][0]) == 3 and made["forms"][2]["step"][1] == pytest.approx(-18.75, abs=.1)
    metres = {**kite, "forms": [form("box", [[0, 0, 0], [280, 280, 3]]), form("box", [[0, 280, 0], [280, 280, 3]])]}
    with pytest.raises(director.PlanError):
        choreographer.build_thing(Fake(thing=metres), order)


def test_a_guitar_that_was_built_on_its_back_faces_the_audience():
    form = lambda shape, points: {"shape": shape, "finish": "cel", "colour": "#c02020", "points": points, "triangles": [], "copies": 1, "step": [0, 0, 0]}
    flat = {"id": "own_guitar", "name": "Red electric guitar", "because": "guitar", "hold": "body", "second": [45, 2, 0], "end": [70, 2, 0], "forms": [form("ellipsoid", [[-6, 0, 0], [20, 2, 16]]), form("sweep", [[10, 2, 0, 2.5, 1], [68, 2, 0, 2.5, 1]])]}
    right = choreographer.face_forward(flat)
    assert right["forms"][0]["points"][1] == [20, 16, 2] and right["second"] == [45, 0, 2] and right["forms"][1]["points"][0] == [10, 0, 2, 1, 2.5]
    aside = choreographer.face_forward({**right, "forms": [{**right["forms"][0], "points": [[-26, 9, 0], [20, 16, 2]]}, right["forms"][1]]})
    assert aside["forms"][0]["points"][0] == [-6, 0, 0] and aside["second"] == [65, -9, 2]  # the hand is over the strings and not beside them
    solid = {**right, "forms": [form("sweep", [[-24, 0, 0, 2.4, 12], [-14, 0, 0, 2.4, 17], [14, 0, 0, 2.4, 7]]), form("box", [[38, 0, 1], [25, 2.5, 1.2]])]}
    assert choreographer.face_forward(solid) == solid  # the long neck is not taken for the body
    assert choreographer.face_forward(right) == right and choreographer.face_forward({**flat, "name": "Tray"})["forms"] == flat["forms"] and world.check_thing(right) == []


def test_an_object_is_checked():
    good = {"id": "own_sword", "name": "Sword", "because": "sword", "hold": "weapon", "second": None, "end": [80, 0, 0], "forms": SWORD["forms"]}
    assert world.check_thing(good) == []
    form = SWORD["forms"][0]
    for change in (dict(id="../sword"), dict(hold="nose"), dict(end=[1, 2]), dict(forms=[]), dict(because=""), dict(forms=[{**form, "colour": "red; import os"}]), dict(forms=[{**form, "copies": 99}]), dict(forms=[{**form, "points": [[0, 0, 0]]}]),
                   dict(forms=[{**form, "shape": "file"}]), dict(second=[float("nan"), 0, 0]), dict(extra=1)):
        assert world.check_thing({**good, **change}), change
    assert world.check_things("x") and world.check_things([good, good])


def test_damaged_actions_are_refused():
    _, film = script()
    ids, people = ["line_01", "line_02"], ["asha", "bela"]
    acts = next(n for n, one in enumerate(film["shots"]) if any(a["move"] == "slash" for a in one["actions"]))
    for change, words in ((dict(move="own_flip"), "not in the catalogue"), (dict(how={"to": "moon"}), "moon"), (dict(how={"metres": 900}), "metres"), (dict(how={"exec": "x"}), "not a wish"), (dict(how=None), "must be an object"), (dict(how={"mirror": 1}), "mirror")):
        shots = copy.deepcopy(film["shots"])
        shots[acts]["actions"][0].update(change)
        assert any(words in problem for problem in formats.check_shots(shots, ids, people, None, film["things"])), change
    shots = copy.deepcopy(film["shots"])
    del shots[acts]["actions"][0]["how"]
    assert any("needs `how`" in problem for problem in formats.check_shots(shots, ids, people, None, film["things"]))
    shots = copy.deepcopy(film["shots"])
    shots[0]["begins"]["asha"] = "upside_down"
    assert any("begins says" in problem for problem in formats.check_shots(shots, ids, people, None, film["things"]))
    shots = copy.deepcopy(film["shots"])
    shots[1]["holds"] = {"asha": "own_gun"}
    assert any("not made for this film" in problem for problem in formats.check_shots(shots, ids, people, None, film["things"]))


def test_the_words_in_quotation_marks_are_the_lines():
    api, _ = script()
    lines = next(schema for name, _, schema in api.asked if name == "story")["properties"]["lines"]
    assert (lines["minItems"], lines["maxItems"]) == (2, 2) and "word for word" in director.WRITER_RULES


def test_words_in_the_language_of_the_speaker_are_said_as_they_are_written():
    """A model once wrote "[growl]" for a grandmother who asks for her sweet in Hindi, and nobody said a word."""
    said, answered = "कबीर! मेरी जलेबी कहाँ गई?", "मुझे नहीं पता।"
    idea = f'The tiled roof of an old house. Asha, 25, a woman, and Bela, 50, a man. Asha shouts: "{said}" Bela says: "{answered}"'
    lines = lambda *words: {**STORY, "setting": SETTING, "lines": [{"who": 1, "direction": "angry", "sound": sound, "meaning": meaning} for meaning, sound in words]}
    story = lines(("[growl]", "growl"), ("I do not know.", None))
    film = director.write_script(Fake(story=story), idea, 40, ("hi-IN", "hi-IN"), direct=choreographer.direct)  # nothing is translated: this stand-in has no answer for it
    assert [(line["text"], line["meaning"], line["sound"], line["who"]) for line in film["lines"]] == [(said, said, None, "asha"), (answered, "I do not know.", None, "bela")]
    asked = Fake(story={**story, "lines": [{"who": 2, "direction": "angry", "sound": None, "meaning": "Where is it?"}, {"who": 1, "direction": "confused", "sound": None, "meaning": "I do not know."}]})
    film = director.write_script(asked, idea, 40, ("hi-IN", "hi-IN"), direct=choreographer.direct)  # it has given both lines to the wrong person
    assert [(line["text"], line["meaning"], line["direction"], line["who"]) for line in film["lines"]] == [(said, "Where is it?", "angry", "asha"), (answered, "I do not know.", "confused", "bela")]
    assert f"1. {said}\n2. {answered}" in asked.asked[0][1]  # so that it keeps the order
    words = {"words": {"line_02": {"english": "I do not know.", "marathi": "मला माहीत नाही."}}}
    film = director.write_script(Fake(story=lines(("Where is it?", None), ("I do not know.", None)), **words), idea.replace(answered, "I do not know."), 40, ("hi-IN", "mr-IN"), direct=choreographer.direct)
    assert [line["text"] for line in film["lines"]] == [said, "मला माहीत नाही."] and film["lines"][0]["meaning"] == "Where is it?"


def test_a_place_only_has_what_belongs_there():
    train = {"kind": "platform", "colour": "#445566", "x": 0, "depth": 6, "base": 0, "height": 3, "width": 14, "span": 0, "count": 1, "profile": []}
    api = Fake(location=[{**SETTING, "layers": [*SETTING["layers"], train]}, copy.deepcopy(SETTING)])
    assert director.redesign_location(api, "A roof at sunset")["layers"] == SETTING["layers"] and "There is no platform in this place" in api.asked[1][1]
    stubborn = Fake(location={**SETTING, "layers": [*SETTING["layers"], train]})
    assert [layer["kind"] for layer in director.redesign_location(stubborn, "A roof at sunset")["layers"]] == ["wall"]
    assert len(director.redesign_location(Fake(location={**SETTING, "layers": [*SETTING["layers"], train]}), "A railway station at night")["layers"]) == 2


def test_directing_long_films_keeps_the_scene_schema_possible():
    class Inspect:
        def write(self, messages, name, schema, max_tokens):
            shots = schema["properties"]["shots"]
            assert 1 <= shots["minItems"] <= shots["maxItems"] <= choreographer.MOST_SHOTS
            raise StopIteration
    with pytest.raises(StopIteration):
        choreographer.direct(Inspect(), "A long walk.", "A walk.", [dict(id="a", name="Ali")], [], 120)


def test_short_full_replay_keeps_the_original_action_and_seed(tmp_path):
    project = json.loads((Path(formats.__file__).parent / "sample_project/project.json").read_text(encoding="utf-8"))
    who = project["characters"][0]["id"]
    project.update(lines=[], shots=[
        dict(id="s01", camera="fixed", seconds=.5, actions=[dict(who=who,move="guard",start=0)]),
        dict(id="s02", camera="close_up", seconds=.5, goes_on=.5, actions=[])])
    (tmp_path/"project.json").write_text(json.dumps(project),encoding="utf-8")
    first, replay = build_job(tmp_path,tmp_path/"job")["shots"]
    assert first["actions"] == replay["actions"] and first["seed"] == replay["seed"]
    assert replay["take"] == {"frames":12,"first":0}


def test_one_action_runs_through_several_shots():
    shots = [{"id": "a", "seconds": 1.0, "actions": [{"who": "x", "move": "guard", "start": 0}]}, {"id": "b", "seconds": .5, "goes_on": .125, "actions": [{"who": "x", "move": "wave", "start": .25}]}, {"id": "c", "seconds": 1.0, "actions": []}]
    played = takes([formats.full_shot(one) for one in shots])
    assert played["a"][:2] == (33, 0) and played["b"][:2] == (33, 21) and played["c"][:2] == (24, 0)
    assert played["a"][2] == played["b"][2] and [a["start"] for a in played["b"][2]] == [0, 1.125]
    assert any("only go on" in problem for problem in formats.check_shots([{**shots[1], "camera": "fixed"}], [], ["x"]))
    assert formats.check_shots([{"id": "a", "camera": "fixed", "seconds": .3}], [], ["x"]) and not formats.check_shots([{"id": "a", "camera": "fixed", "seconds": .4}], [], ["x"])


def test_the_job_carries_the_scene_and_notices_changes(tmp_path):
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    for character in project["characters"]:
        character["source"] = {"type": "design", "design": blank(stance="person", like="human", covering="skin")}
    place = tmp_path / "project"
    place.mkdir()

    def build():
        (place / "project.json").write_text(json.dumps(project), encoding="utf-8")
        return build_job(place, tmp_path / "job", "still")
    first = build()
    assert first["things"] == project["things"] and first["shots"][2]["begins"] == {"asha": "guard", "bela": "guard"}
    keys = {one["id"]: one["key"] for one in first["shots"]}
    changed = lambda: {one["id"] for one in build()["shots"] if one["key"] != keys[one["id"]]}
    aims = next(one for one in project["shots"] if any(a["move"] == "aim" for a in one["actions"]))
    aims["actions"][1]["how"]["manner"] = "proud"
    assert changed() == {aims["id"]}
    fight = together(project["shots"], "shot_03")
    next(one for one in project["shots"] if one["id"] == fight[-1])["view"]["tilt"] = "strong"
    assert changed() == {aims["id"], fight[-1]}  # another picture of the same action stays as it is
    next(a for one in project["shots"] for a in one["actions"] if a["move"] == "slash")["how"]["at"] = "chest"
    assert changed() == {aims["id"], *fight}  # and what happens is in all of them
    project["things"][0]["forms"][0]["colour"] = "#ffcc00"
    assert changed() == {one["id"] for one in project["shots"] if project["things"][0]["id"] in one.get("holds", {}).values()} | {aims["id"], *fight}  # every shot that shows her sword


def test_the_app_opens_and_changes_a_directed_film(tmp_path):
    from aniforge.app.store import Store
    _, film = script()
    store = Store(home=tmp_path)
    assert store.apply(director.apply_script(store.project, film, SCENE))
    again = Store(store.folder)
    assert again.project["shots"] == film["shots"] and again.project["things"] == film["things"]
    changed = json.loads(json.dumps(again.project))
    next(one for one in changed["shots"] if one["actions"])["actions"][0]["how"]["to"] = "../x"
    with pytest.raises(ValueError):
        again.apply(changed)
    assert "things" not in director.apply_script(again.project, {**film, "things": []}, "idea")


def test_one_shot_is_directed_again_with_a_sentence():
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    fight = together(project["shots"], "shot_03")
    assert len(fight) > 2
    new = shot("She leaps back", act(2, "slash", to="partner"), act(1, "hop_back", "with"), views=[seen(2, size="far", lens="wide"), seen(2, "one", "half", "partner", "low", "extreme", "strong", from_act=1, on_hit=True)])
    wish = Fake(scene={"summary": "She leaps back instead.", "view": [], "light": [], "own_effects": [], "shot": [new]})
    edit = director.propose_edit(wish, project, fight[1], "She should leap back instead of ducking")
    after = director.apply_edit(project, edit)
    whole = scenes(after["shots"])[2]
    assert moves(whole, "asha") == ["hop_back"] and whole["begins"] == {"asha": "guard", "bela": "guard"} and whole["holds"] == film["scenes"][2]["holds"] and edit["new_line"] is None
    assert [one["view"]["side"] for one in whole["pictures"]][1] == "partner" and len({one["id"] for one in after["shots"]}) == len(after["shots"])
    assert [one["id"] for one in after["shots"] if one["id"] not in fight] == [one["id"] for one in project["shots"] if one["id"] not in fight]  # the rest of the film stays where it is
    assert "leap back" in wish.asked[0][1] and "slash at" in wish.asked[0][1] and wish.asked[0][1].count("(chosen)") == 1
    # Only another picture of the same action: nobody does anything else.
    wish = Fake(scene={"summary": "From above.", "view": [seen(1, "all", "whole", "side", "top")], "light": [], "own_effects": [], "shot": []})
    after = director.apply_edit(project, director.propose_edit(wish, project, fight[1], "Film this from above"))
    assert [one["id"] for one, was in zip(after["shots"], project["shots"]) if one["view"] != was["view"]] == [fight[1]] and scenes(after["shots"])[2]["actions"] == film["scenes"][2]["actions"]


def test_light_and_what_flies_go_on_over_every_cut():
    """The words belong to the action. Every picture of it knows when an effect has begun, also if that was before the cut."""
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    assert formats.check_project(project) == []
    whole = film["scenes"][2]
    run, begins = [formats.full_shot(one) for one in whole["pictures"]], 0.0
    starts = {name: [] for name in ("Sparks", "Ribbon of light")}
    for one in run:
        begins -= one.get("goes_on", 0)
        for row in one.get("shows", ()):
            starts[row["effect"]["name"]].append(round(begins + row["start"], 2))
        begins += one["seconds"]
    cut = next(a["start"] for a in whole["actions"] if a["move"] == "slash")
    assert len(run) > 2 and len(starts["Ribbon of light"]) >= len(run) - 1 and max(starts["Ribbon of light"]) - min(starts["Ribbon of light"]) < .1 and abs(starts["Ribbon of light"][0] - cut) < .1
    assert starts["Sparks"] and max(starts["Sparks"]) - min(starts["Sparks"]) < .1 and starts["Sparks"][0] > cut
    ribbon = next(row["effect"] for one in run for row in one.get("shows", ()) if row["effect"]["shape"] == "ribbon")
    assert ribbon["moves"] == "streams" and ribbon["at"] == "thing"  # a ribbon follows what moves, whatever the model has written
    assert all(one["light"]["from"] == "backlight" for one in run) and sum("focus" in one["light"] for one in run) == 1  # only one picture has the time to change its focus
    assert all("light" not in one and "shows" not in one for n, other in enumerate(film["scenes"]) if n != 2 for one in other["pictures"])


def test_the_shot_at_the_goal_is_a_whole_picture_and_then_the_foot():
    """A model films the overhead kick of a film from the belly upwards, and nobody sees the ball."""
    kick = shot("She kicks", act(1, "overhead_kick", to="partner", thing=1), views=[seen(1, "one", "half", "front", "low")], flies=[(1, 1, 1)])
    ball = {"name": "Ball", "because": "a ball", "who": 1, "from_start": True, "hold": "ground", "look": "white leather"}
    _, film = script(idea=SCENE + " She kicks a ball.", scene={**ANSWER, "things": [ball], "shots": [*ANSWER["shots"][:2], kick, *ANSWER["shots"][4:]]})
    views = [one["view"] for one in film["scenes"][2]["pictures"]]
    assert views[0]["size"] == "detail" and views[1]["size"] == "whole" and views[1]["side"] in ("side", "quarter") and any(one["show"] == "foot" for one in views[2:]), views  # a held breath first


def test_whoever_lies_there_and_is_out_of_breath_stays_there():
    _, film = script(scene={**ANSWER, "shots": [*ANSWER["shots"][:3], shot("He breathes hard", act(2, "pant", manner="tired"), line=2, visible=[2], on=2, camera="close_up")]})
    assert moves(film["scenes"][3], "bela") == ["sigh"] and film["scenes"][3]["begins"]["bela"] == "lie_back"


def test_whoever_speaks_is_seen_from_near():
    """A model lets somebody call from the end of the platform, and nobody sees the mouth."""
    calls = shot("She pants and calls", act(1, "pant"), act(1, "shout"), line=1, views=[seen(1, "all", "whole", "front")])
    says = shot("He only says it", act(2, "nod"), line=2, views=[seen(2, "one", "whole", "side")])
    _, film = script(scene={**ANSWER, "shots": [ANSWER["shots"][0], calls, says]})
    first, last = film["scenes"][1]["pictures"], film["scenes"][2]["pictures"]
    assert [one["view"]["size"] for one in first] == ["whole", "face"] and first[1]["line"] == "line_01" and not first[0]["line"] and first[1]["focus_on"] == "asha"
    assert [one["view"]["size"] for one in last] == ["half"] and last[0]["line"] == "line_02"


def test_an_audience_sees_who_kneels_and_who_crosses_the_arms():
    # The scene says that he kneels, and nobody has seen him kneel down: first of all from head to foot.
    knees = shot("On his knees", act(2, "sigh"), act(2, "facepalm"), visible=[2], start=("as_before", "knees"), views=[seen(2, "one", "half", "quarter")])
    # She sinks onto her knees: the cut to her face waits until half of it has been seen.
    sinks = shot("She sinks down", act(1, "sigh"), act(1, "sink_down"), act(1, "cry"), visible=[1], views=[seen(1, "one", "far", "front", "high"), seen(1, "one", "half", from_act=2)])
    # Only he does something, so the camera shows him from the front, whomever the model has named.
    arms = shot("He crosses his arms", act(1, "stay"), act(2, "cross_arms", "with"), views=[seen(1, "all", "far", "quarter")])
    _, film = script(scene={**ANSWER, "shots": [ANSWER["shots"][0], ANSWER["shots"][1], arms, knees, sinks, ANSWER["shots"][4]]})
    assert film["scenes"][2]["pictures"][0]["focus_on"] == "bela" and film["scenes"][3]["pictures"][0]["view"]["size"] == "whole"
    down = next(a["start"] for a in film["scenes"][4]["actions"] if a["move"] == "sink_down")
    first = film["scenes"][4]["pictures"][0]
    assert first["view"]["size"] in ("far", "whole") and first["seconds"] > down + .4
    # Whoever has fallen before the eyes of the audience may be seen from near at once.
    fallen = shot("He sighs", act(2, "sigh"), visible=[2], start=("as_before", "lie_back"), views=[seen(2, "one", "half", "quarter")])
    _, film = script(scene={**ANSWER, "shots": [*ANSWER["shots"][:3], fallen, ANSWER["shots"][4]]})
    assert film["scenes"][3]["begins"]["bela"] == "lie_back" and film["scenes"][3]["pictures"][0]["view"]["size"] == "half"


def test_a_mood_that_the_place_has_already_is_nothing_special():
    shots = [{"id": n, "light": {"tone": "warm", "from": "side"}} if n < 3 else {"id": n, "light": {"tone": "cold"}} if n == 3 else {"id": n} for n in range(6)]
    calm = staging.plain_light(shots, {"place": {"light": "#ffb060"}})
    assert [one.get("light") for one in calm] == [{"from": "side"}] * 3 + [{"tone": "cold"}, None, None]
    assert staging.plain_light(shots, {"place": {"light": "#ffffff"}}) == shots and staging.plain_light(shots, {"layers": []}) == shots
    assert staging.plain_light(shots[2:], {"place": {"light": "#ffb060"}})[0].get("light") == {"from": "side"}
    once = [{"id": n, **({"light": {"tone": "warm"}} if n == 0 else {})} for n in range(8)]
    assert staging.plain_light(once, {"place": {"light": "#ffb060"}}) == once  # one warm moment is meant


def test_what_was_invented_for_this_film_is_seen_at_least_once():
    """A model lets flames run up a blade, and films only the face of the girl who holds it."""
    flames = flying("Blue flames", "flame", "rises", "thing", colour="#3fa8ff")
    face = shot("Her eyes open", act(1, "stay"), act(1, "nod"), line=1, visible=[1], views=[seen(1, "one", "face", "quarter")], flies=[(1, 1, 2)])
    fight = {**ANSWER["shots"][2], "flies": []}
    _, film = script(scene={**ANSWER, "own_effects": [flames], "shots": [ANSWER["shots"][0], face, fight, *ANSWER["shots"][3:]]})
    one, two = film["scenes"][1]["pictures"]
    assert (one["view"]["show"], one["view"]["size"], one["focus_on"]) == ("object", "detail", "asha") and one["shows"][0]["start"] < .3 and one["seconds"] > .9
    assert two["view"]["size"] == "face" and two["line"] == "line_01" and two["shows"][0]["start"] < 0  # they go on to burn
    # Another shot shows her from head to foot with it, so nothing is added.
    whole = {**ANSWER["shots"][3], "flies": [{"effect": 1, "who": 1, "from_act": 1}], "views": [seen(1, "one", "whole")]}
    _, film = script(scene={**ANSWER, "own_effects": [flames], "shots": [ANSWER["shots"][0], face, fight, whole, *ANSWER["shots"][4:]]})
    assert [one["view"]["size"] for one in film["scenes"][1]["pictures"]] == ["face"]


def test_rain_has_words_of_its_own():
    rainy = [flying("Heavy rain", "drop", "falls", "air"), flying("Sparks")]
    _, film = script(scene={**ANSWER, "own_effects": rainy, "shots": [*ANSWER["shots"][:2], {**ANSWER["shots"][2], "flies": [{"effect": 1, "who": 1, "from_act": 0}, {"effect": 2, "who": 1, "from_act": 1}]}, *ANSWER["shots"][3:]]})
    assert {row["effect"]["name"] for one in film["shots"] for row in one.get("shows", ())} == {"Sparks"}


def test_only_the_light_of_one_picture_changes():
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    fight = together(project["shots"], "shot_03")
    wish = Fake(scene={"summary": "In the colours of a dream.", "view": [], "light": [{"from": "natural", "tone": "dream", "focus": "soft"}], "own_effects": [], "shot": []})
    after = director.apply_edit(project, director.propose_edit(wish, project, fight[0], "like a dream"))
    changed = [new for new, old in zip(after["shots"], project["shots"]) if formats.full_shot(new) != formats.full_shot(old)]
    assert [one["id"] for one in changed] == [fight[0]] and changed[0]["light"] == {"tone": "dream", "focus": "soft"} and formats.check_project(after) == []
    assert "Sparks" in wish.asked[0][1] and "light from behind" in wish.asked[0][1]
    # Something new flies in this picture, and everybody does the same as before.
    wish = Fake(scene={"summary": "Embers rise.", "view": [], "light": [], "own_effects": [flying("Embers", "ember", "rises", "body"), flying("More rain", "drop", "falls", "body")], "shot": []})
    warm = director.apply_edit(after, director.propose_edit(wish, after, fight[-1], "embers rise around them"))
    last = formats.full_shot(next(one for one in warm["shots"] if one["id"] == fight[-1]))
    assert last["shows"][-1]["effect"]["name"] == "Embers" and last["shows"][-1]["who"] in ("asha", "bela") and formats.check_project(warm) == []
    assert not any(row["effect"]["name"] == "Embers" for one in warm["shots"] if one["id"] != fight[-1] for row in one.get("shows", ()))
    # Back to the light of the place: nothing is left of the words.
    wish = Fake(scene={"summary": "Plain light.", "view": [], "light": [{"from": "natural", "tone": "none", "focus": "natural"}], "own_effects": [], "shot": []})
    again = director.apply_edit(after, director.propose_edit(wish, after, fight[0], "plain light"))
    assert "light" not in formats.full_shot(next(one for one in again["shots"] if one["id"] == fight[0]))


def test_a_new_effect_can_be_asked_for_with_a_sentence():
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    fight = together(project["shots"], "shot_03")
    new = shot("He cuts, she ducks", act(2, "slash", at="head", to="partner"), act(1, "duck", "with"), flies=[(3, 2, 1), (9, 1, 1)])
    wish = Fake(scene={"summary": "Blue flames on the blade.", "view": [], "light": [], "own_effects": [flying("Blue flames", "flame", "streams", "thing", colour="#60c0ff")], "shot": [new]})
    after = director.apply_edit(project, director.propose_edit(wish, project, fight[0], "blue flames on his blade"))
    shown = {row["effect"]["name"] for one in after["shots"] for row in one.get("shows", ())}
    assert "Blue flames" in shown and formats.check_project(after) == []  # the shot had two effects already, so the new one is number 3, and there is no number 9


@pytest.mark.parametrize("seed", range(6))
def test_effects_without_any_sense_still_can_be_drawn(seed):
    rng = random.Random(seed)
    for _ in range(300):
        raw = {name: rng.choice(rule) if isinstance(rule, tuple) else rng.random() < .5 if rule is bool else "#%06x" % rng.randrange(1 << 24) if rule is effect.COLOUR else " a word " for name, rule in effect.FIELDS.items()}
        row = effect.settle(raw)
        assert effect.check_effects([row]) == [] and effect.settle(row) == row and effect.sentence(row)
        assert (row["shape"] == "ring") == (row["moves"] == "waves") and (row["shape"] != "ribbon" or row["moves"] == "streams" and row["at"] not in ("air", "ground", "hit"))
        assert row["at"] != "hit" or row["moves"] in ("bursts", "waves")
        assert row["at"] not in effect.AIRY or row["moves"] in ("falls", "drifts", "rises", "swirls", "hangs")


def test_damaged_light_and_effects_are_refused():
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    at = next(n for n, one in enumerate(project["shots"]) if one.get("shows"))
    row = project["shots"][at]["shows"][0]
    for name, wrong in (("light", {"from": "above"}), ("light", {"glow": "warm"}), ("light", "warm"), ("light", {"tone": ["warm"]}), ("shows", [row] * 4), ("shows", [{**row, "who": "nobody"}]), ("shows", [{**row, "who": ["asha"]}]),
                        ("shows", [{**row, "start": float("nan")}]), ("shows", [{**row, "start": True}]), ("shows", [{**row, "start": 1e9}]), ("shows", [{**row, "effect": {**row["effect"], "shape": "dragon"}}]),
                        ("shows", [{**row, "effect": {**row["effect"], "colour": "red"}}]), ("shows", [{**row, "effect": {**row["effect"], "name": "x" * 400}}]), ("shows", [{**row, "effect": {**row["effect"], "glows": 1}}]), ("shows", {"effect": row}),
                        ("shows", [{**row, "effect": {key: value for key, value in row["effect"].items() if key != "size"}}])):
        bad = copy.deepcopy(project)
        bad["shots"][at][name] = wrong
        assert formats.check_project(bad), (name, wrong)
    assert light.sentence(None) == "the light of the place" and light.tidy(dict(light.PLAIN)) is None and all(light.sentence({"from": a, "tone": b, "focus": c}) for a in light.FROM for b in light.TONE for c in light.FOCUS)


def test_plain_words_tell_what_kind_of_body_it_is():
    found = choreographer.bodies([{"id": "a", "description": "A tall woman, 30, holding a cat"}, {"id": "b", "description": "A green dragon. It hates every man."}, {"id": "c", "source": {"type": "design", "design": {"stance": "four_legs", "like": "dog"}}}])
    assert found == {"a": "person", "b": "A green dragon", "c": "dog, four legs"}
    assert choreographer._what("A small fox with orange fur, two years old") == "fox" and choreographer._what("A man, 45, holding a sword") == "man" and choreographer._what("") == ""


def test_too_many_requests_are_tried_again(monkeypatch):
    monkeypatch.setattr(set_designer.time, "sleep", lambda seconds: None)
    calls = []

    def task():
        calls.append(1)
        if len(calls) < 3:
            raise SarvamError("Too many requests. Wait a minute and try again.")
        return "fine"
    assert choreographer._patient(task) == "fine" and len(calls) == 3
    with pytest.raises(SarvamError, match="used up"):
        choreographer._patient(lambda: (_ for _ in ()).throw(SarvamError("The Sarvam credits are used up.")))


def _in_blender(probe, *arguments):
    from aniforge import config
    from aniforge.app.blender import command
    blender = Path(config.settings()["blender"])
    if not blender.is_file():
        pytest.skip("Blender is not installed")
    done = subprocess.run(command(blender, Path(__file__).with_name(probe), *arguments), capture_output=True, text=True, timeout=200)
    return done, [line for line in done.stdout.splitlines() if line.startswith(("PROBLEM", "PLAYED", "FILM"))]


@pytest.mark.blender
@pytest.mark.parametrize("body", ["woman", "child", "robot", "maker", "fox"])
def test_every_action_is_what_its_name_says(body):
    """Who cries has the hands on the face, who is swept lies on the back, and a ball that was kicked is gone."""
    done, said = _in_blender("probe_acting.py", body)
    assert done.returncode == 0 and said[-1].startswith("PLAYED"), "\n".join(said) or done.stdout[-1500:] + done.stderr[-1500:]


@pytest.mark.blender
@pytest.mark.parametrize("cameras", ["words", "simple"])
def test_a_viewer_can_see_what_happens(tmp_path, cameras):
    """The whole scene as it will be drawn: the action is in the picture from its beginning to its end, and nobody is filmed from the feet."""
    _, film = script()
    if cameras == "simple":  # a film from before there were words: one picture for each shot
        film["shots"] = [{**{key: value for key, value in one.items() if key not in ("view", "pictures", "focus_on")}, "camera": camera} for one, camera in zip(film["scenes"], ("wide_two", "close_up", "low_side_track", "low_angle", "push_in_gentle", "wide_two"))]
        film["shots"][3]["focus_on"] = "asha"
    project = director.apply_script(formats.new_project(), film, SCENE)
    for character, body in zip(project["characters"], ("woman", "man")):
        character["source"] = {"type": "design", "design": blank(stance="person", like="human", covering="skin", body=body, outfit="dress" if body == "woman" else "robe", size=1.65 if body == "woman" else 1.8)}
    place = tmp_path / "project"
    place.mkdir()
    (place / "project.json").write_text(json.dumps(project), encoding="utf-8")
    build_job(place, tmp_path / "job", "still")
    done, said = _in_blender("probe_film.py", tmp_path / "job")
    assert done.returncode == 0 and said[-1].startswith("FILM"), "\n".join(said) or done.stdout[-1500:] + done.stderr[-1500:]


def test_whoever_the_scene_names_says_the_words():
    cast = [{"id": "kavya", "name": "Kavya", "description": "A woman. Kavya, 20, his sister"}, {"id": "dev", "name": "Dev", "description": "A man. Dev, 27, her older brother"}]
    who = lambda before, people=cast: director.who_says(f'Shot 1. Wide. Rain.\n{before} "Do not cry." She waves.', "Do not cry.", people)
    assert who("Close on Dev. He tries to smile. He says:") == "dev" and who("Close on Dev. She shouts after him:") == "kavya" and who("Kavya cries. Dev whispers:") == "dev"
    assert who("Dev looks at Kavya and says:") is None and who("A sign:") is None and who("They say:") is None  # not certain, so the model decides
    assert who("She says:", [cast[0], {**cast[0], "id": "asha", "name": "Asha"}]) is None and director.who_says("No quotation", "Do not cry.", cast) is None
    turned = {**STORY, "lines": [{**line, "who": 3 - line["who"]} for line in STORY["lines"]]}  # a model that gives the words to the wrong one
    invents = {**STORY, "lines": [{**STORY["lines"][0], "meaning": "[growl]"}, {**STORY["lines"][0], "meaning": "Now!"}]}  # and one that writes something else
    for story in (turned, invents):
        _, film = script(story={**story, "setting": SETTING})
        assert [(line["who"], line["text"]) for line in film["lines"]] == [("asha", "Now."), ("bela", "You win.")]
