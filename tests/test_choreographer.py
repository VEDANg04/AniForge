"""A scene that somebody describes like a director becomes a film in which everybody can see what happens. The models are stand-ins here, nothing is spent."""

import copy
import json
import subprocess
from pathlib import Path

import pytest

from aniforge.sarvam import choreographer, director, staging
from aniforge.sarvam.client import SarvamError
from aniforge.shared import formats, motion, world
from aniforge.shared.design import blank
from aniforge.shared.job import build_job, takes

SCENE = """The tiled roof of an old house at sunset. Asha, 25, a woman in a dark red coat, and Bela, 50, a man with white hair in a grey robe. Each of them holds a sword.
Shot 1. Wide. They face each other and take their stance.
Shot 2. Close on Asha. She says: "Now."
Shot 3. He swings at her head, she ducks, spins and kicks his legs away. He falls onto his back.
Shot 4. She gets up and points the sword down at him.
Shot 5. He lies there and laughs. He says: "You win."
Shot 6. She pulls him up. No rain."""


def act(who, do, when="then", **more):
    return {"who": who, "do": do, "when": when, "to": "none", "manner": "none", "at": "none", "side": "none", "free_hand": "none", "metres": 0, "thing": 0, **more}


def shot(shows, *acts, line=0, visible=(1, 2), on=0, stand="facing", apart="normal", first=0, camera="wide_two", effects=(), start=("as_before", "as_before")):
    return {"shows": shows, "start": list(start), "line": line, "visible": list(visible), "on": on, "stand": stand, "apart": apart, "first": first, "camera": camera, "effects": list(effects), "strength": .7, "acts": list(acts)}


ANSWER = {"scene": "Two fighters on a roof.",
          "things": [{"name": "Sword of Asha", "because": "holds a sword", "who": 1, "from_start": True, "hold": "weapon", "look": "steel"}, {"name": "Sword of Bela", "because": "holds a sword", "who": 2, "from_start": True, "hold": "weapon", "look": "steel"},
                     {"name": "Trumpet", "because": "needs loud brass music", "who": 2, "from_start": True, "hold": "fist", "look": "brass"}],
          "shots": [shot("They take their stance", act(1, "guard"), act(2, "guard", "with")), shot("Asha speaks", act(1, "nod"), line=1, visible=[1], on=1, camera="close_up"),
                    shot("He cuts, she ducks and sweeps", act(2, "slash", at="head", to="partner"), act(1, "duck", "with"), act(1, "sweep", to="partner"), act(2, "swept", "with"), camera="low_side_track", effects=["dust", "rain"]),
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
        found = found.pop(0) if isinstance(found, list) else found
        if isinstance(found, Exception):
            raise found
        return copy.deepcopy(found)


def script(limit=40, **answers):
    api = Fake(**answers)
    return api, director.write_script(api, SCENE, limit, ("en-IN", "en-IN"), direct=choreographer.direct)


def goes_on(action):
    """Whether it only continues what the shot before has shown."""
    return bool(action["how"].get("moving")) and action["move"] not in motion.SPEED


def moves(one, who=None):
    return [a["move"] for a in one["actions"] if who in (None, a["who"]) and not goes_on(a)]


def test_every_shot_of_the_director_is_in_the_film_and_in_its_order():
    api, film = script()
    assert len(film["shots"]) == 6 and [one["line"] for one in film["shots"]] == [None, "line_01", None, None, "line_02", None]
    assert [moves(one, "asha") for one in film["shots"]] == [["guard"], ["nod"], ["duck", "sweep"], ["rise", "aim"], [], ["relax", "help_up"]]
    assert film["shots"][1]["visible"] == ["asha"] and film["shots"][4]["visible"] == ["bela"] and film["shots"][4]["focus_on"] == "bela"
    assert SCENE in api.asked[-3][1] and "Make 6 to 8 shots" in api.asked[-3][1]  # the model gets every word of the scene, and as many shots as were written
    assert "rain" not in film["shots"][2]["effects"] and "dust" in film["shots"][2]["effects"]  # no rain, the user said
    assert [thing["name"] for thing in film["things"]] == ["Sword of Asha", "Sword of Bela"]  # nobody asked for a trumpet
    assert film["notes"] == [] and formats.check_shots(film["shots"], ["line_01", "line_02"], ["asha", "bela"], 40, film["things"]) == []


def test_whoever_ducks_is_down_when_the_blade_passes_and_whoever_is_kicked_falls_at_that_moment():
    _, film = script()
    cut, duck, sweep, fall = (next(a for a in film["shots"][2]["actions"] if a["move"] == name) for name in ("slash", "duck", "sweep", "swept"))
    assert cut["start"] + motion.ACTIONS["slash"]["contact"] == pytest.approx(duck["start"] + motion.ACTIONS["duck"]["safe"], abs=.02)
    assert fall["start"] == pytest.approx(sweep["start"] + motion.ACTIONS["sweep"]["contact"], abs=.02) and sweep["start"] > cut["start"] + motion.ACTIONS["slash"]["contact"]
    assert film["shots"][2]["seconds"] > fall["start"] + motion.ACTIONS["swept"]["seconds"]  # the audience sees how it ends
    assert cut["target"] == "asha" and sweep["target"] == "bela" and film["shots"][2]["actions"][0]["start"] >= .3  # a moment to see who is where


def test_bodies_go_on_from_shot_to_shot():
    _, film = script()
    assert [one["begins"].get("bela") for one in film["shots"]] == ["stand", None, "guard", "lie_back", "lie_back", "lie_back"]
    assert [one["begins"].get("asha") for one in film["shots"]] == ["stand", "guard", "guard", "crouch", None, "guard"]
    # A model that forgets to let somebody get up: the app does it.
    late = copy.deepcopy(ANSWER)
    late["shots"][5]["acts"] = [act(2, "run", to="away"), act(1, "wave")]
    _, film = script(scene=late)
    last = [a for a in film["shots"][5]["actions"] if not goes_on(a)]
    assert [(a["who"], a["move"]) for a in last][:2] == [("bela", "rise"), ("bela", "run")] and last[1]["start"] >= motion.RISE["lie_back"]


def test_a_gesture_lasts_over_the_cut_until_the_body_does_something_else():
    _, film = script()
    kept = [[(a["who"], a["move"]) for a in one["actions"] if goes_on(a)] for one in film["shots"]]
    assert kept == [[], [], [], [], [], [("asha", "aim")]]  # the sword still points at him while he laughs, then she lowers it
    shots = [*ANSWER["shots"][:2], shot("They hug", act(1, "hug", to="partner")), shot("For a long time", act(1, "stay"), line=2, camera="fixed"), shot("He goes", act(2, "walk", to="out"), act(1, "reach", to="partner")), shot("Alone", act(1, "sigh"), visible=[1], on=1)]
    _, film = script(scene={**ANSWER, "shots": shots})
    assert {(a["who"], a["move"]) for a in film["shots"][3]["actions"]} == {("asha", "hug"), ("bela", "hug")} and film["shots"][3]["seconds"] > 1.5
    assert [a["move"] for a in film["shots"][4]["actions"] if a["who"] == "bela"] == ["hug", "walk"] and moves(film["shots"][5]) == ["sigh"]
    alone = [(a["move"], a["start"]) for a in film["shots"][4]["actions"] if a["who"] == "asha"]
    walks = next(a["start"] for a in film["shots"][4]["actions"] if a["move"] == "walk")
    assert [move for move, _ in alone] == ["hug", "stay", "reach"] and walks < alone[1][1] < walks + .5  # nobody goes on hugging the air


def test_a_hug_is_not_let_go_only_to_stay():
    bodies = {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}
    one = lambda do, who, when="then": {"do": do, "who": who, "target": "b" if who == "a" else "a", "when": when}
    made, long = staging.timeline([one("hug", "a"), one("stay", "a"), one("stay", "b", "with")], bodies, .9)
    assert [a["move"] for a in made] == ["hug", "hug"] and long > motion.ACTIONS["hug"]["seconds"] + 1


def test_the_line_waits_until_the_laughter_is_over():
    shots = [ANSWER["shots"][0], shot("She pants and shouts", act(1, "pant"), act(1, "shout"), line=1, visible=[1], on=1), shot("He laughs, then speaks", act(2, "laugh", manner="happy"), line=2, visible=[2], on=2)]
    _, film = script(scene={**ANSWER, "shots": shots})
    shout = next(a for a in film["shots"][1]["actions"] if a["move"] == "shout")
    assert film["shots"][1]["line_start"] == pytest.approx(shout["start"] + .32, abs=.02) and film["shots"][2]["line_start"] > 1.5
    assert all(one["seconds"] >= one["line_start"] + staging.speaking_seconds(line["text"]) for one, line in zip(film["shots"][1:], film["lines"]))


def test_whoever_is_pulled_up_and_whoever_pulls_hold_on_until_both_stand():
    _, film = script()
    pull, rise = (next(a for a in film["shots"][5]["actions"] if a["move"] == name) for name in ("help_up", "rise"))
    assert rise["how"]["to"] == "partner" and rise["start"] > pull["start"] + motion.ACTIONS["help_up"]["contact"]
    assert pull["start"] + pull["how"]["seconds"] > rise["start"] + rise["how"]["seconds"]


def test_the_two_stand_where_the_first_action_can_reach():
    _, film = script()
    marks = film["shots"][2]["marks"]
    assert marks["asha"]["yaw"] == 90 and marks["bela"]["yaw"] == -90 and marks["asha"]["x"] < 0 < marks["bela"]["x"]
    assert marks["bela"]["x"] - marks["asha"]["x"] == pytest.approx(motion.ACTIONS["slash"]["reach"] + .35, abs=.02)
    chase = [{**shot("The chase", act(1, "run"), act(2, "run", "with"), stand="one_behind_the_other", first=2)}, {**shot("He turns left", act(1, "run"), act(2, "run", "with"), stand="one_behind_the_other", first=1)}]
    _, film = script(scene={**ANSWER, "shots": [*ANSWER["shots"][:2], *chase, ANSWER["shots"][4]]})
    right, left = (film["shots"][n]["marks"] for n in (2, 3))
    assert {m["yaw"] for m in right.values()} == {90} and right["bela"]["x"] > right["asha"]["x"]  # both run to the right, she is behind
    assert {m["yaw"] for m in left.values()} == {-90} and left["asha"]["x"] < left["bela"]["x"]  # nobody jumps to the other side of the picture
    assert all(a["how"]["moving"] and a["start"] == 0 for a in film["shots"][2]["actions"])


def test_somebody_far_away_comes_near_first():
    bodies = {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}
    one = lambda do, who="a", **more: {"do": do, "who": who, "target": "b" if who == "a" else "a", "when": "then", **more}
    made, _ = staging.timeline([one("hug")], bodies, 4.4)
    assert [a["move"] for a in made] == ["walk", "hug", "hug"] and made[0]["how"]["to"] == "partner" and {a["who"] for a in made[1:]} == {"a", "b"}  # it takes two
    made, _ = staging.timeline([one("punch_heavy")], {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}, 4.4)
    assert [a["move"] for a in made] == ["run", "punch_heavy"] and made[1]["start"] >= made[0]["start"] + made[0]["how"]["seconds"]
    made, _ = staging.timeline([one("walk", to="partner")], {"a": staging.Body("a", 0), "b": staging.Body("b", 1)}, 1.1)
    assert made == []  # already there


def test_the_goalkeeper_dives_the_girl_leaps_over_him_and_nobody_claps_on_the_belly():
    shots = [*ANSWER["shots"][:2], shot("He dives, she leaps", act(2, "dive", to="partner"), act(1, "leap", "with", to="away")), shot("On his knees", act(2, "facepalm"), visible=[2], on=2, start=("as_before", "knees")),
             shot("He claps for her", act(2, "clap"), act(1, "celebrate"), line=2), shot("Again on the belly", act(2, "trip"), act(2, "wave"))]
    _, film = script(scene={**ANSWER, "shots": shots})
    dive, leap = film["shots"][2]["actions"]
    assert (dive["move"], leap["move"]) == ("dive", "leap") and leap["start"] > dive["start"] and leap["how"]["to"] == "partner"
    marks = film["shots"][2]["marks"]
    assert marks["bela"]["x"] - marks["asha"]["x"] > 3  # room for a man who lies there, and she lands behind him
    assert film["shots"][3]["begins"]["bela"] == "knees" and moves(film["shots"][3]) == ["facepalm"] and moves(film["shots"][4], "bela") == ["clap"]
    assert moves(film["shots"][5], "bela") == ["rise", "trip", "sink_down", "wave"]


def test_what_makes_no_sense_is_sent_back_once_and_then_left_out():
    wrong = copy.deepcopy(ANSWER)
    wrong["things"] = []
    api, film = script(scene=[wrong, copy.deepcopy(ANSWER)])
    assert "no weapon in the hand for slash" in api.asked[2][1] and moves(film["shots"][2], "bela")[0] == "slash"
    _, film = script(scene=wrong)
    assert "slash" not in moves(film["shots"][2]) and any("no weapon" in note for note in film["notes"]) and moves(film["shots"][2], "asha") == ["duck", "sweep"]


def test_a_film_that_is_too_long_gets_quicker_before_it_loses_a_shot():
    _, long = script(limit=60)
    whole = sum(one["seconds"] for one in long["shots"])
    _, film = script(limit=whole * .9)
    assert len(film["shots"]) == 6 and sum(one["seconds"] for one in film["shots"]) <= whole * .9 and film["notes"] == []
    blow = next(a for a in film["shots"][2]["actions"] if a["move"] == "slash")
    assert "seconds" not in blow["how"]  # a blow keeps its force
    _, film = script(limit=whole * .55)
    assert len(film["shots"]) < 6 and any("left out" in note for note in film["notes"]) and [one["line"] for one in film["shots"] if one["line"]] == ["line_01", "line_02"]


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
    gap = [one["marks"]["bela"]["x"] - one["marks"]["asha"]["x"] for one in film["shots"] if len(one["marks"]) == 2]
    assert gap[1] > 1.5 and gap[2] == pytest.approx(motion.apart("sniff"), abs=.25) and gap[-1] > 4


def test_objects_change_hands():
    bread = {"name": "Bread", "because": "the bread", "who": 1, "from_start": False, "hold": "palm", "look": "flat"}
    answer = {**ANSWER, "things": [bread], "shots": [shot("Up", act(1, "pick_up", thing=1), line=1), shot("Give", act(1, "give", to="partner", thing=1), act(2, "take", "with")), shot("Eat", act(2, "eat", thing=1), line=2), shot("Throw", act(2, "throw", thing=1)), shot("Gone", act(2, "wave"))]}
    api = Fake(scene=answer)
    film = director.write_script(api, "Asha picks up the bread and gives it to Bela.", 40, ("en-IN", "en-IN"), direct=choreographer.direct)
    bread = film["things"][0]["id"]
    assert [one.get("holds") for one in film["shots"]] == [{"asha": bread}, {"asha": bread}, {"bela": bread}, {"bela": bread}, None]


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
    for change, words in ((dict(move="own_flip"), "not in the catalogue"), (dict(how={"to": "moon"}), "moon"), (dict(how={"metres": 900}), "metres"), (dict(how={"exec": "x"}), "not a wish"), (dict(how=None), "must be an object"), (dict(how={"mirror": 1}), "mirror")):
        shots = copy.deepcopy(film["shots"])
        shots[2]["actions"][0].update(change)
        assert any(words in problem for problem in formats.check_shots(shots, ids, people, None, film["things"])), change
    shots = copy.deepcopy(film["shots"])
    del shots[2]["actions"][0]["how"]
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
    project["shots"][3]["actions"][1]["how"]["manner"] = "proud"
    assert {one["id"] for one in build()["shots"] if one["key"] != keys[one["id"]]} == {"shot_04"}
    project["things"][0]["forms"][0]["colour"] = "#ffcc00"
    assert len({one["id"] for one in build()["shots"] if one["key"] != keys[one["id"]]}) == 5  # every shot that shows her sword


def test_the_app_opens_and_changes_a_directed_film(tmp_path):
    from aniforge.app.store import Store
    _, film = script()
    store = Store(home=tmp_path)
    assert store.apply(director.apply_script(store.project, film, SCENE))
    again = Store(store.folder)
    assert again.project["shots"] == film["shots"] and again.project["things"] == film["things"]
    changed = json.loads(json.dumps(again.project))
    changed["shots"][2]["actions"][0]["how"]["to"] = "../x"
    with pytest.raises(ValueError):
        again.apply(changed)
    assert "things" not in director.apply_script(again.project, {**film, "things": []}, "idea")


def test_one_shot_is_directed_again_with_a_sentence():
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    wish = Fake(scene={"summary": "She leaps back instead.", "shot": shot("She leaps back", act(2, "slash", to="partner"), act(1, "hop_back", "with"), camera="orbit")})
    edit = director.propose_edit(wish, project, "shot_03", "She should leap back instead of ducking")
    assert moves(edit["shot"], "asha") == ["hop_back"] and edit["shot"]["begins"] == {"asha": "guard", "bela": "guard"} and edit["shot"]["holds"] == film["shots"][2]["holds"] and edit["new_line"] is None
    assert "leap back" in wish.asked[0][1] and "slash at" in wish.asked[0][1]


def test_plain_words_tell_what_kind_of_body_it_is():
    found = choreographer.bodies([{"id": "a", "description": "A tall woman, 30, holding a cat"}, {"id": "b", "description": "A green dragon. It hates every man."}, {"id": "c", "source": {"type": "design", "design": {"stance": "four_legs", "like": "dog"}}}])
    assert found == {"a": "person", "b": "A green dragon", "c": "dog, four legs"}
    assert choreographer._what("A small fox with orange fur, two years old") == "fox" and choreographer._what("A man, 45, holding a sword") == "man" and choreographer._what("") == ""


def test_too_many_requests_are_tried_again(monkeypatch):
    monkeypatch.setattr(choreographer.time, "sleep", lambda seconds: None)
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
def test_a_viewer_can_see_what_happens(tmp_path):
    """The whole scene as it will be drawn: the action is in the picture from its beginning to its end, and nobody is filmed from the feet."""
    _, film = script()
    project = director.apply_script(formats.new_project(), film, SCENE)
    for character, body in zip(project["characters"], ("woman", "man")):
        character["source"] = {"type": "design", "design": blank(stance="person", like="human", covering="skin", body=body, outfit="dress" if body == "woman" else "robe", size=1.65 if body == "woman" else 1.8)}
    place = tmp_path / "project"
    place.mkdir()
    (place / "project.json").write_text(json.dumps(project), encoding="utf-8")
    build_job(place, tmp_path / "job", "still")
    done, said = _in_blender("probe_film.py", tmp_path / "job")
    assert done.returncode == 0 and said[-1].startswith("FILM"), "\n".join(said) or done.stdout[-1500:] + done.stderr[-1500:]
