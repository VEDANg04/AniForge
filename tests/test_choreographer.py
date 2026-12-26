"""Moves and objects written for one film. The models are stand-ins here, nothing is spent."""

import copy
import json

import pytest

from aniforge.sarvam import choreographer, director, staging
from aniforge.sarvam.client import SarvamError
from aniforge.shared import formats, motion, world
from aniforge.shared.job import build_job, takes


def beat(time, **changes):
    return {"time": time, "what": "", "speed": "flow", "hips": 1, "forward": 0, "side": 0, "roll_over": 0, "spin": 0, "lean": 0, "bend": 0, "twist": 0, "look_up": 0, "look_side": 0,
            "left_hand": "at_side", "right_hand": "at_side", "left_foot": "under", "right_foot": "under", **changes}


CUT = [beat(0), beat(.3, right_hand="overhead", twist=-40), beat(.5, speed="snap", right_hand="forward", forward=.4, left_foot="far_forward"), beat(1.0, hips=.8)]
DUCK = [beat(0), beat(.25, hips=.5, lean=40), beat(.6, hips=.5, lean=30), beat(.9)]
FALL = [beat(0), beat(.3, hips=.6, roll_over=-50, left_foot="kick_low", right_foot="kick_middle"), beat(.7, hips=.12, roll_over=-90), beat(1.4, hips=.12, roll_over=-90, right_foot="forward")]
FLIP = [beat(0, hips=.7), beat(.3, hips=1.5, roll_over=-180, left_foot="tucked", right_foot="tucked"), beat(.6, hips=.7, roll_over=-360), beat(1.0, roll_over=-360)]
SWORD = {"two_hands": True, "second": [-10, 0, 0], "end": [80, 0, 0], "forms": [
    {"shape": "sweep", "finish": "metal", "colour": "#c8d0dc", "points": [[4, 0, 0, 2, .4], [80, 0, 1, .5, .1]], "triangles": [], "copies": 1, "step": [0, 0, 0]},
    {"shape": "sweep", "finish": "cel", "colour": "#402018", "points": [[-14, 0, 0, 1.5, 1.5], [3, 0, 0, 1.5, 1.5]], "triangles": [], "copies": 1, "step": [0, 0, 0]}]}


def planned(name, who, what="moves", **changes):
    return {"name": name, "who": who, "what": what, "partner": None, "attack": False, "timing": "own_moment", "line": 1, "when": "after", "big": False, "ends": "standing", "seconds": 1, "thing": None, "nearest": "guard", **changes}


PLAN = {"things": [{"name": "Long sword", "because": "a duel with a sword", "who": 1, "from_start": True, "hold": "fist", "look": "steel"},
                   {"name": "Trumpet", "because": "needs loud brass music", "who": 2, "from_start": True, "hold": "fist", "look": "brass"}],
        "moves": [planned("Wide cut", 1, "a wide cut", partner=2, attack=True, thing=1, big=True), planned("Low duck", 2, "ducks", partner=1, timing="evades_previous"),
                  planned("Nod slowly", 1, "nods", line=2, when="during"), planned("Fall down", 2, "falls", line=2, ends="lying_on_the_back", nearest="knockdown")]}
ANSWERS = {"Wide cut": {"beats": CUT, "hit_beat": 2, "hits_with": "right_hand", "hits_at": "head", "force": "heavy", "lets_go_beat": -1}, "Low duck": {"beats": DUCK}, "Nod slowly": {"beats": DUCK}, "Fall down": {"beats": FALL}}
STORY = {"title": "Two", "story": "A duel with a sword on a roof.", "style": "cel", "conflict": "fight",
         "characters": [{"name": "Asha", "description": "A woman, 25, dark coat.", "voice_brief": "calm"}, {"name": "Bela", "description": "A man, 50, grey robe.", "voice_brief": "deep"}],
         "lines": [{"who": 1, "direction": "neutral", "sound": None, "meaning": "Now."}, {"who": 2, "direction": "happy", "sound": None, "meaning": "You win."}]}


class Fake:
    studio = False

    def __init__(self, **answers):
        self.answers, self.asked = {"business": PLAN, "thing": SWORD, **answers}, []

    def write(self, messages, name, schema, max_tokens, picture=None):
        self.asked.append((name, messages[-1]["content"], schema))
        if name == "story":
            return copy.deepcopy({**STORY, "setting": SETTING})
        if name == "motion":
            answer = self.answers.get("motion", ANSWERS)
            found = next((v for k, v in answer.items() if messages[1]["content"].startswith(k)), None)
            if isinstance(found, Exception):
                raise found
            return copy.deepcopy(found)
        if name == "shots":
            return {slot: {"seconds": 2, "camera": "close_up", "actions": [{"who": "asha", "move": "punch_jab", "start": 0}, {"who": "bela", "move": "think", "start": .1}], "effects": ["rain", "dust"], "strength": .5} for slot in schema["properties"]}
        found = self.answers[name]
        if isinstance(found, Exception):
            raise found
        return copy.deepcopy(found)


SETTING = {"name": "Roof", "sky": "#384977", "horizon": "#ff9454", "ground": "#904133", "surface": "stone", "sun": -30, "ink": 1, "shade": 1,
           "layers": [{"kind": "tower", "colour": "#58eafe", "x": 2, "depth": 9, "base": 0, "height": 4, "width": 1, "span": 9, "count": 5, "profile": []}]}


def script(**answers):
    api = Fake(**answers)
    return api, director.write_script(api, "A duel with a sword on a roof, no rain", 30, ("en-IN", "en-IN"), invent=choreographer.invent)


def test_a_film_gets_its_own_moves_and_objects_in_the_right_places():
    api, film = script()
    assert [thing["name"] for thing in film["things"]] == ["Long sword"]  # nobody asked for a trumpet
    assert {move["id"] for move in film["moves"]} == {"own_wide_cut", "own_low_duck", "own_nod_slowly", "own_fall_down"}
    assert film["moves"][0]["strike"]["with"] == "thing"  # the hand that has the sword means the sword
    parts = [shot for shot in film["shots"] if any(a["move"] == "own_wide_cut" for a in shot["actions"])]
    number = film["shots"].index(parts[0])
    assert film["shots"][number + 1]["goes_on"] == .12 and not film["shots"][number + 1]["actions"]  # the big moment is seen from a second side
    cut, duck = (next(a for a in parts[0]["actions"] if a["move"] == move) for move in ("own_wide_cut", "own_low_duck"))
    assert cut["target"] == "bela" and duck["start"] + .25 <= cut["start"] + .5 <= duck["start"] + .6  # down when the blade passes
    spoken = [shot for shot in film["shots"] if shot["line"]]
    assert [a["move"] for a in spoken[1]["actions"] if a["who"] == "asha"][0] == "own_nod_slowly"
    assert all(shot["holds"] == {"asha": "own_long_sword"} for shot in film["shots"])
    assert not any("rain" in shot["effects"] or a["move"] == "punch_jab" for shot in film["shots"] for a in shot["actions"])
    assert [shot["id"] for shot in film["shots"]] == [f"shot_{n:02}" for n in range(1, len(film["shots"]) + 1)] and film["notes"] == []


def test_a_move_starts_in_the_posture_in_which_the_one_before_ended():
    plan = {**PLAN, "moves": [planned("Fall down", 1, ends="lying_on_the_back"), planned("Nod slowly", 1, ends="lying_on_the_back"), planned("Low duck", 1)]}
    api, film = script(business=plan)
    beats = {move["id"]: move["beats"] for move in film["moves"]}
    assert [(beats[name][0]["roll_over"], beats[name][-1]["roll_over"]) for name in ("own_fall_down", "own_nod_slowly", "own_low_duck")] == [(0, -90), (-90, -90), (-90, 0)]
    assert beats["own_nod_slowly"][0]["hips"] == .12 and all(motion.check_move(move) == [] for move in film["moves"])
    flip = choreographer._in_posture({"beats": copy.deepcopy(FLIP)}, "standing", "standing")
    assert flip["beats"][-1]["roll_over"] == -360  # a whole turn stays a whole turn


def test_what_cannot_be_written_is_replaced_and_said():
    bad = {**ANSWERS, "Fall down": {"beats": [beat(0), beat(.1, forward=5), beat(1)]}, "Nod slowly": SarvamError("Sarvam had a problem")}
    _, film = script(motion=bad, thing={**SWORD, "forms": []})
    assert {move["id"] for move in film["moves"]} == {"own_wide_cut", "own_low_duck"} and film["things"] == []
    assert any(a["move"] == "knockdown" for shot in film["shots"] for a in shot["actions"])
    assert len(film["notes"]) == 3 and any("'Fall down' could not be written" in note for note in film["notes"])
    assert film["moves"][0]["strike"]["with"] in motion.LIMBS


def test_a_character_is_never_an_object():
    plan = {**PLAN, "things": [{**PLAN["things"][0], "name": "Small tired man", "because": "a duel with a sword on a roof"}, PLAN["things"][0]]}
    _, film = script(business=plan)
    assert [thing["name"] for thing in film["things"]] == ["Long sword"]
    assert choreographer._what("A small fox with orange fur, two years old") == "fox" and choreographer._what("A man, 45, holding a sword") == "man" and choreographer._what("") == ""


def test_without_a_plan_the_old_way_is_used():
    api = Fake(business=SarvamError("The Sarvam credits are used up."))
    api.write = (lambda real: lambda messages, name, schema, tokens, picture=None: {slot: {**value, "actions": [{"who": "asha", "move": "punch_jab" if "fight" in slot else "guard", "start": 0}]} for slot, value in real(messages, name, schema, tokens).items()} if name == "shots" else real(messages, name, schema, tokens))(api.write)
    film = director.write_script(api, "A duel", 30, ("en-IN", "en-IN"), invent=choreographer.invent)
    assert "moves" not in film and "credits are used up" in film["notes"][0]


def test_moves_stay_in_story_order_around_the_lines():
    one = lambda name, line, when: {"id": name, "move": name, "who": "a", "partner": None, "timing": "own_moment", "line": line, "when": when, "big": False, "seconds": 1, "thing": None, "what": name}
    guide = [one("own_a", 2, "after"), one("own_b", 1, "before"), one("own_c", 1, "during"), one("own_d", 3, "during")]
    slots = staging.arrange(guide, [], [{"id": f"line_0{n}"} for n in (1, 2, 3)])
    assert [slot["line"] or slot["actions"][0]["move"] for slot in slots] == ["line_01", "line_02", "own_a", "own_b", "own_c", "line_03"]
    assert slots[-1]["actions"][0]["move"] == "own_d"


def test_a_big_moment_is_cut_into_parts_and_every_action_starts_in_one_of_them():
    cut = {"id": "own_cut", "name": "Cut", "beats": CUT, "loop": False, "strike": {"beat": 2, "with": "right_hand", "at": "head", "force": "heavy"}, "takes": None, "release": None}
    shot = {"line": None, "seconds": 3.2, "camera": "close_up", "effects": ["impact_frame"], "actions": [{"who": "a", "move": "own_cut", "start": .4, "target": "b"}, {"who": "b", "move": "knockdown", "start": .9, "target": None}, {"who": "a", "move": "wave", "start": 2.1, "target": None}]}
    parts = staging.cut_up(shot, [cut])
    assert len(parts) == 3 and [part.get("goes_on") for part in parts] == [None, .12, 0] and len({part["camera"] for part in parts}) == 3
    shots = [formats.full_shot({**part, "id": f"s{n}"}) for n, part in enumerate(parts)]
    whole = takes(shots)["s0"]
    assert [(a["move"], pytest.approx(a["start"], abs=.05)) for a in whole[2]] == [("own_cut", .4), ("knockdown", .9), ("wave", 2.1)]
    assert whole[0] == pytest.approx(3.2 * 24, abs=2) and formats.check_shots([{k: v for k, v in s.items() if k != "things"} for s in shots], [], ["a", "b"], None, [cut]) == []


def test_objects_change_hands_and_thrown_ones_are_gone():
    throw = {"id": "own_throw", "name": "Throw", "beats": CUT, "loop": False, "strike": None, "takes": None, "release": 2}
    shots = [{"actions": [], "things": {}}, {"actions": [{"who": "b", "move": "own_x"}], "things": {"b": "own_ball"}}, {"actions": [{"who": "b", "move": "own_throw"}], "things": {}}, {"actions": []}]
    staging.hand_out(shots, [throw], [{"id": "own_ball"}], {"own_ball": "a"})
    assert [shot.get("holds") for shot in shots] == [{"a": "own_ball"}, {"b": "own_ball"}, {"b": "own_ball"}, None]


def test_a_move_is_checked_and_small_slips_are_put_right():
    good = {"id": "own_flip", "name": "Flip", "beats": FLIP, "loop": False, "strike": None, "takes": None, "release": None}
    assert motion.check_move(good) == [] and motion.about(good)["seconds"] == 1.0
    for change, words in ((dict(beats=FLIP[:2]), "3 to 16"), (dict(id="flip"), "own_"), (dict(beats=[*FLIP[:3], beat(1, left_hand="moon")]), "moon"), (dict(beats=[*FLIP[:3], beat(1, hips="high")]), "hips"),
                          (dict(beats=[beat(0), beat(.1, forward=4), beat(1)]), "nobody gets that far"), (dict(beats=[beat(0), beat(.4, hips=1.5), beat(1, hips=1.5)]), "end on the ground"),
                          (dict(strike={"beat": 9, "with": "thing", "at": "head", "force": "heavy"}), "strike"), (dict(release=7), "release"), (dict(beats=[beat(0), beat(.5), beat(.4)]), "rise")):
        assert any(words in problem for problem in motion.check_move({**good, **change})), words
    messy = {**good, "beats": [beat(.2, hips=9), beat(.21, hips=.9), beat(.5), beat(.51, hips=.8), beat(1.2, left_foot="tucked", right_foot="hanging")], "strike": {"beat": 3, "with": "right_foot", "at": "head", "force": "light"}}
    fixed = motion.settle(copy.deepcopy(messy))
    assert motion.check_move(fixed) == [] and fixed["strike"]["beat"] == 1 and fixed["beats"][0]["time"] == 0
    for broken in (None, {}, {"beats": 3}, {"beats": [1]}, {"beats": [{}]}, {**good, "beats": [{**FLIP[0], "time": None}]}):
        assert motion.check_move(motion.settle(broken))


def test_an_object_is_checked():
    good = {"id": "own_sword", "name": "Sword", "because": "sword", "hold": "fist", "second": None, "end": [80, 0, 0], "forms": SWORD["forms"]}
    assert world.check_thing(good) == []
    form = SWORD["forms"][0]
    for change in (dict(id="../sword"), dict(hold="nose"), dict(end=[1, 2]), dict(forms=[]), dict(because=""), dict(forms=[{**form, "colour": "red; import os"}]), dict(forms=[{**form, "copies": 99}]), dict(forms=[{**form, "points": [[0, 0, 0]]}]),
                   dict(forms=[{**form, "shape": "file"}]), dict(second=[float("nan"), 0, 0]), dict(extra=1)):
        assert world.check_thing({**good, **change}), change
    assert world.check_things("x") and world.check_things([good, good])


def test_one_action_runs_through_several_shots(tmp_path):
    shots = [{"id": "a", "seconds": 1.0, "actions": [{"who": "x", "move": "guard", "start": 0}]}, {"id": "b", "seconds": .5, "goes_on": .125, "actions": [{"who": "x", "move": "wave", "start": .25}]}, {"id": "c", "seconds": 1.0, "actions": []}]
    played = takes([formats.full_shot(shot) for shot in shots])
    assert played["a"][:2] == (33, 0) and played["b"][:2] == (33, 21) and played["c"][:2] == (24, 0)
    assert played["a"][2] == played["b"][2] and [a["start"] for a in played["b"][2]] == [0, 1.125]
    people = [{"id": "x", "name": "X", "language": "en-IN", "description": "", "source": {"type": "design", "design": {}}}]
    problems = formats.check_shots([{**shots[1], "camera": "fixed"}], [], ["x"])
    assert any("only go on" in problem for problem in problems) and people
    assert formats.check_shots([{"id": "a", "camera": "fixed", "seconds": .3}], [], ["x"]) and not formats.check_shots([{"id": "a", "camera": "fixed", "seconds": .4}], [], ["x"])


def test_the_job_carries_what_was_written_and_notices_changes(tmp_path):
    _, film = script()
    from aniforge.shared.design import blank
    project = director.apply_script(formats.new_project(), film, "idea")
    for character in project["characters"]:
        character["source"] = {"type": "design", "design": blank(stance="person", like="human", covering="skin")}
    place = tmp_path / "project"
    place.mkdir()

    def build():
        (place / "project.json").write_text(json.dumps(project), encoding="utf-8")
        return build_job(place, tmp_path / "job", "still")
    first = build()
    assert first["moves"] == project["moves"] and first["things"] == project["things"]
    on = next(n for n, shot in enumerate(project["shots"]) if shot.get("goes_on") is not None)
    before, after = first["shots"][on - 1], first["shots"][on]
    assert before["take"]["frames"] == after["take"]["frames"] and after["take"]["first"] > 0 == before["take"]["first"] and before["seed"] == after["seed"] and before["actions"] == after["actions"]
    keys = {shot["id"]: shot["key"] for shot in first["shots"]}
    cut = next(move for move in project["moves"] if move["id"] == "own_wide_cut")
    cut["beats"][1]["twist"] = -55
    changed = {shot["id"] for shot in build()["shots"] if shot["key"] != keys[shot["id"]]}
    assert changed == {shot["id"] for shot in first["shots"] if any(a["move"] == "own_wide_cut" for a in shot["actions"])}
    project["shots"][1]["holds"] = {"asha": "own_gun"}
    assert any("not made for this film" in problem for problem in formats.check_project(project))


def test_plain_words_tell_what_kind_of_body_it_is():
    found = choreographer.bodies([{"id": "a", "description": "A tall woman, 30, holding a cat"}, {"id": "b", "description": "A green dragon. It hates every man."}, {"id": "c", "source": {"type": "design", "design": {"stance": "four_legs", "like": "dog"}}}])
    assert found == {"a": "person", "b": "A green dragon", "c": "dog, four legs"}


@pytest.mark.parametrize("wait", [True])
def test_too_many_requests_are_tried_again(monkeypatch, wait):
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


def test_the_app_opens_and_changes_a_film_with_its_own_moves(tmp_path):
    from aniforge.app.store import Store
    _, film = script()
    store = Store(home=tmp_path)
    assert store.apply(director.apply_script(store.project, film, "idea"))
    again = Store(store.folder)
    assert again.project["moves"] == film["moves"] and again.project["things"] == film["things"]
    mark = again._mark(again.project, "shot_01")
    renamed = json.loads(json.dumps(again.project))
    renamed["moves"][0]["beats"][1]["lean"] = 9
    assert again._mark(renamed) != again._mark(again.project) and again._mark(renamed, "shot_01") == mark
    renamed["moves"][0]["beats"][1]["left_hand"] = "../x"
    with pytest.raises(ValueError):
        again.apply(renamed)
    later = director.apply_script(again.project, {**film, "moves": [], "things": []}, "idea")
    assert "moves" not in later and "things" not in later


def test_an_animal_lies_down_without_standing_on_its_head():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aniforge/blender"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aniforge/shared"))
    import written
    for roll in (-90, 90):
        down = beat(1, hips=.12, roll_over=roll)
        fox, man = written.creature(down, "four_legs"), written.person(down)
        assert fox["pitch"] == 0 and fox["hips"][2] < -.4 and man["pitch"] == roll
    assert written.creature(beat(1, hips=1.4, roll_over=-180, left_foot="tucked", right_foot="tucked"), "four_legs")["pitch"] == -180  # but a flip is a flip


def test_who_falls_is_still_on_the_ground_in_the_next_shot():
    moves = [{"id": "own_fall", "name": "Fall", "beats": FALL, "loop": False, "strike": None, "takes": None, "release": None}, {"id": "own_duck", "name": "Duck", "beats": DUCK, "loop": False, "strike": None, "takes": None, "release": None}]
    act = lambda who, move, start=0, target=None: {"who": who, "move": move, "start": start, "target": target}
    shots = staging.lie_down([{"actions": [act("b", "own_fall")]}, {"actions": [act("b", "think"), act("a", "wave")]}, {"actions": [act("b", "own_duck", .5)]}, {"actions": []}], moves)
    assert [shot.get("rests") for shot in shots] == [None, {"b": "own_fall"}, {"b": "own_fall"}, None]
    assert [a["who"] for a in shots[1]["actions"]] == ["a"]  # nobody ponders on the back
    assert staging.show_speaker({"camera": "wide_two", "actions": [], "rests": {"b": "own_fall"}}, "b", moves)["camera"] == "push_in_gentle"
    assert staging.show_speaker({"camera": "wide_two", "actions": [], "rests": {"b": "own_fall"}}, "a", moves)["camera"] == "wide_two"
    throws = {"id": "own_cut", "name": "Cut", "beats": CUT, "loop": False, "strike": {"beat": 2, "with": "right_hand", "at": "head", "force": "throws"}, "takes": None, "release": None}
    shots = staging.lie_down([{"actions": [act("a", "own_cut", 0, "b")]}, {"actions": []}], [throws])
    assert shots[1]["rests"] == {"b": "thrown_back"}


THROW = [beat(0), beat(.35, right_hand="back_high", twist=-35, left_foot="forward"), beat(.6, speed="snap", right_hand="forward_high", twist=30, lean=20, left_foot="far_forward"), beat(1.1)]
GRAB = [beat(0), beat(.5, hips=.45, lean=45, right_hand="ground_front"), beat(1.0, right_hand="forward_high"), beat(1.4)]
PLAY = [beat(0, left_hand="thing_far", right_hand="thing"), beat(.3, left_hand="thing_farther", right_hand="thing_up", lean=-10), beat(.6, left_hand="thing_far", right_hand="thing_down", hips=.8), beat(1, left_hand="thing_far", right_hand="thing")]


@pytest.mark.blender
def test_written_moves_keep_their_promises_in_blender(tmp_path):
    import subprocess
    from pathlib import Path

    from aniforge import config
    from aniforge.app.blender import command
    blender = Path(config.settings()["blender"])
    if not blender.is_file():
        pytest.skip("Blender is not installed")
    own = lambda name, beats, **more: {"id": f"own_{name}", "name": name, "beats": beats, "loop": False, "strike": None, "takes": None, "release": None, **more}
    sword = {"id": "own_sword", "name": "Sword", "because": "sword", "hold": "fist", "second": [-10, 0, 0], "end": [80, 0, 0], "forms": SWORD["forms"]}
    guitar = {**sword, "id": "own_guitar", "hold": "body", "second": [40, 0, 0], "end": [70, 0, 0]}
    ball = {**sword, "id": "own_ball", "hold": "palm", "second": None, "end": [10, 0, 0], "forms": [{"shape": "ellipsoid", "finish": "cel", "colour": "#d04020", "points": [[0, 0, 0], [10, 10, 10]], "triangles": [], "copies": 1, "step": [0, 0, 0]}]}
    data = {"moves": [own("cut", CUT, strike={"beat": 2, "with": "thing", "at": "head", "force": "heavy"}), own("fist", CUT, strike={"beat": 2, "with": "right_hand", "at": "chest", "force": "light"}), own("fall", FALL), own("flip", FLIP), own("duck", DUCK), own("throw", THROW, release=2), own("grab", GRAB, takes=1), own("play", PLAY)],
            "things": [sword, guitar, ball], "holds": {"own_cut": "own_sword", "own_duck": "own_sword", "own_flip": "own_sword", "own_throw": "own_ball", "own_grab": "own_sword", "own_play": "own_guitar"}}
    from test_workshop import plan
    data["plan"] = plan()
    assert motion.check_moves(data["moves"]) == [] and world.check_things(data["things"]) == []
    (tmp_path / "written.json").write_text(json.dumps(data), encoding="utf-8")
    done = subprocess.run(command(blender, Path(__file__).with_name("probe_written.py"), tmp_path / "written.json"), capture_output=True, text=True, timeout=200)
    said = [line for line in done.stdout.splitlines() if line.startswith("WRITTEN ")]
    assert said, done.stdout[-1800:] + done.stderr[-1800:]
    found = json.loads(said[0][8:])
    assert {name: low for name, low in found["low"].items() if low < -.05 and "built" not in name} == {}  # metres
    assert {name: gap for name, gap in found["gap"].items() if gap > (.3 if "wolf" in name else .03) and "built" not in name} == {} and len(found["gap"]) == 12
    assert max(found["grip"].values()) < 1e-3 and max(found["cut"].values()) < 1e-3
    assert min(found["flew"].values()) > .8
    assert {name: round(angle) for name, angle in found["view"].items() if angle < 42} == {}  # degrees
