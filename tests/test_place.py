"""The place of a film: words that a model picks, checked data, and a spot for everything. No model is asked here, and nothing is spent."""

import copy
import colorsys
import json
import random
import re

import pytest

from aniforge.app.place import with_count, without
from aniforge.sarvam import choreographer, director, set_designer
from aniforge.sarvam.client import SarvamError
from aniforge.shared import effect, formats, layout, place
from test_choreographer import SCENE, SETTING, STORY, Fake

ART = {"outline": "#202030", "rim": "#ffd9a0", "saturation": 1.0, "threshold": .34, "bloom": .1, "hold": 1}


def plant(name="Neem tree", form="tree", where="back", amount="few", **more):
    return {"name": name, "form": form, "height": 6.0, "shape": "round", "leaf": "oval", "leaf_colour": "#4a7a3a", "leaf_second": "#86a850", "stem_colour": "#6b4a33", "flower": "none", "flower_colour": "#ffffff", "fullness": .7, "where": where, "amount": amount, "because": "a yard with trees", **more}


def house(name="House", where="back", **more):
    return {"name": name, "storeys": 2, "width": 7.0, "walls": "plaster", "colour": "#e8d8b8", "trim": "#8a6a4a", "roof": "gable", "roof_colour": "#a8543a", "windows": "square", "extras": [], "where": where, "count": 2, "because": "a village", **more}


def thing(what, where="back", count=1, **more):
    return {"what": what, "where": where, "count": count, "size": 1.0, "colour": "#b8834e", "second": "#5f6b76", "because": "such a place has it", **more}


def answer(space="room", **more):
    """What the set designer of a classroom might write."""
    return {"picture": "A classroom in the afternoon.", "named": ["three tall windows", "a green blackboard"], "name": "Old classroom", "space": space, "size": "normal", "age": "modern", "time": "afternoon", "light": "#ffe0b0", "shadow": "#5a6090", "top": "#6fa0d8", "low": "#f0d0a0",
            "haze": .1, "clouds": "wisps", "cloud_colour": "#ffffff", "disc": "sun", "stars": False, "floor": "wood", "ground": "#b98a55", "second": "#8a6238", "relief": "flat", "marks": "none", "snow": 0, "wet": False, "edge": "none", "edge_colour": "#b98a55", "wall": "plaster", "wall_colour": "#e6e1d4",
            "wall_low": "#c9c2b0", "trim": "#8a6a45", "ceiling": "flat", "sun": 10, "art": dict(ART), "plants": [plant(where="far")], "buildings": [], "own": [], "far": [],
            "things": [thing("window", "wall_left", 3), thing("blackboard", "wall_back"), thing("school_desk", "sides", 6), thing("curtains", "wall_left", 3), thing("clock", "wall_back"), thing("books", "on_last", 2)], **more}


OWN = {"name": "Clay stove", "look": "a low clay stove with a pot", "width": .8, "depth": .6, "height": .5, "where": "back", "count": 1, "because": "a clay stove"}
FORMS = {"construction": "a body and a pot", "forms": [{"shape": "box", "paint": "matte", "colour": "#a85a3a", "points": [[0, 0, 15], [40, 30, 15]], "copies": 1, "step": [0, 0, 0], "ring": False, "mirror": False},
                                                       {"shape": "turned", "paint": "gloss", "colour": "#3a2a24", "points": [[10, 30, 0], [18, 40, 0], [12, 52, 0]], "copies": 1, "step": [0, 0, 0], "ring": False, "mirror": False},
                                                       {"shape": "wheel", "paint": "metal", "colour": "#8a8a8a", "points": [[10, -30, 15], [6, 1, 0]], "copies": 1, "step": [0, 0, 0], "ring": False, "mirror": True}]}


def any_answer(rng):
    """An answer that keeps to the format and has no sense at all."""
    colour = lambda: "#" + "".join(rng.choice("0123456789abcdef") for _ in range(6))

    def value(rule, name=""):
        if rule is None:
            return rng.choice(["a thing", "by the sea", "x"])
        if rule is bool:
            return rng.random() < .5
        if callable(rule):
            return colour()
        if isinstance(rule, tuple) and rule and rule[0] is list:
            return [rng.choice(list(rule[1])) for _ in range(rng.randrange(6))]
        if isinstance(rule, tuple) and rule and place.is_number(rule[0]):
            return rng.randint(max(1, round(rule[0])), round(rule[1])) if name in ("count", "storeys") else rng.uniform(*rule)
        return rng.choice(list(rule))
    rows = {group: [{name: value(rule, name) for name, rule in fields.items()} for _ in range(rng.randint(0, place.MOST[group]))] for group, fields in place.FIELDS.items()}
    rows["air"] = [{name: colour() if rule is effect.COLOUR else value(rule) for name, rule in {**effect.FIELDS, "at": effect.AIRY, "shape": set_designer.AIR_SHAPES}.items()} for _ in range(rng.randint(0, effect.MOST_AIR))]
    return {"picture": "p", "named": rng.sample(["a red train", "two lamps", "the goal", "something"], rng.randrange(4)), "name": f"Place {rng.random():.4f}", **{name: value(rule) for name, rule in place.WHOLE.items()}, "top": colour(), "low": colour(), "floor": rng.choice(list(place.GROUNDS)), "ground": colour(), "sun": rng.uniform(-70, 70), "art": dict(ART), **rows}


def test_answers_without_any_sense_still_become_places():
    rng = random.Random(4)
    for _ in range(300):
        setting = set_designer.settle(any_answer(rng), "a scene by the sea with a train and a king in the snow")
        assert formats.check_setting(setting) == [], setting["name"]
        assert len(json.dumps(setting)) < 60000


def test_the_air_of_a_place_is_alive():
    petals = {"name": "Petals", "shape": "petal", "moves": "drifts", "at": "air", "colour": "#ff90b0", "second": "#ffffff", "glows": False, "size": "small", "amount": "few", "speed": "slow", "because": "spring"}
    setting = set_designer.settle(answer("yard", air=[petals, {**petals, "name": "Mist", "shape": "puff", "at": "ground", "moves": "hangs"}]), "a yard in spring")
    assert [row["name"] for row in setting["place"]["air"]] == ["Petals", "Mist"] and formats.check_setting(setting) == []
    assert "air" not in set_designer.settle(answer("yard", air=[]), "a yard")["place"]  # nothing is stored where nothing is
    assert set_designer.settle(answer("yard", air=[petals]), "a yard")["place"]["air"] == set_designer.as_answer(setting)["air"][:1] and set_designer.as_answer(set_designer.settle(answer(), "a room"))["air"] == []
    assert "air" not in set_designer.settle(answer("yard", air=[{**petals, "name": "Steady rain", "shape": "flake"}]), "a yard in the rain")["place"]  # rain has a word of its own
    for wrong in ([petals] * 3, [{**petals, "at": "hands"}], [{**petals, "shape": "cow"}], [{**petals, "colour": "pink"}], {"petals": 1}, [{**petals, "more": 1}]):
        assert formats.check_setting({**setting, "place": {**setting["place"], "air": wrong}}), wrong


def spots_of(setting, **more):
    return layout.arrange({**setting["place"], "seed": setting["name"], "floor": setting["surface"], **more})


def test_everything_finds_a_spot_beside_the_actors_and_not_inside_something_else():
    rng = random.Random(9)
    for round_ in range(120):
        setting = set_designer.settle(any_answer(rng), "a scene by the sea with a train and a king in the snow")
        free = [-rng.uniform(1.5, 4), rng.uniform(1.5, 4), -1.2, 1.2]
        spots = spots_of(setting, free=free)
        assert spots == spots_of(setting, free=free)  # the same place every time, on every computer
        rows, frame, boxes = setting["place"], layout.frame({**setting["place"], "free": free}), []
        for spot in spots:
            if spot["group"] != "things" or spot["z"] > .05 or spot.get("wall"):
                continue
            name = rows["things"][spot["n"]]["what"]
            what, w, d, h, stands = place.THINGS[name]
            if stands not in ("g", "m") or name in (*layout.FLAT, "train", "boat", "ship") or rows["things"][spot["n"]]["where"] == "far":
                continue  # one can stand on it, or it is outside
            rx, ry = layout._half(w * spot["size"], d * spot["size"], spot["turn"])
            x, y = spot["x"], spot["y"]
            assert x + rx <= free[0] + .3 or x - rx >= free[1] - .3 or y + ry <= free[2] + .3 or y - ry >= free[3] - .3, (name, spot)  # nobody runs into it
            for key, sign, value in (("left", -1, x - rx), ("right", 1, x + rx), ("near", -1, y - ry), ("far", 1, y + ry)):
                assert frame[key] is None or sign * value <= sign * frame[key] + .35, (name, key, spot, rows["space"])
            boxes.append((name, x, y, rx, ry))
        for n, (one, x, y, rx, ry) in enumerate(boxes):
            for two, a, b, ra, rb in boxes[n + 1:]:
                assert abs(x - a) > .8 * (rx + ra) or abs(y - b) > .8 * (ry + rb), (one, two)


def test_a_classroom_looks_like_one():
    setting = set_designer.settle(answer(), "An empty classroom with three tall windows and a green blackboard.")
    assert formats.check_setting(setting) == [] and setting["sun"] <= -48  # the light falls in through the windows on the left
    spots, rows = spots_of(setting), setting["place"]["things"]
    of = lambda name: [spot for spot in spots if spot["group"] == "things" and rows[spot["n"]]["what"] == name]
    assert [spot["wall"] for spot in of("door")] == ["front"], "every room has a door"
    windows, desks = of("window"), of("school_desk")
    assert len(windows) == 3 and {spot["wall"] for spot in windows} == {"left"} and len({round(spot["y"], 1) for spot in windows}) == 3
    assert [(spot["x"], spot["y"]) for spot in of("curtains")] == [(spot["x"], spot["y"]) for spot in windows]
    assert len(desks) == 6 and all(abs(abs(spot["turn"]) - 180) < 12 for spot in desks), "the class looks at the blackboard"
    board, clock = of("blackboard")[0], of("clock")[0]
    assert board["wall"] == clock["wall"] == "back" and (abs(board["x"] - clock["x"]) > 1.6 or clock["z"] > board["z"] + 1.1)
    assert all(.6 < spot["z"] < .8 for spot in of("books")), "books lie on the desks"


def test_nothing_that_contradicts_the_scene():
    odd = answer("yard", age="old", named=["a long dark blue train", "an old well"], things=[thing("scooter"), thing("throne"), thing("train"), thing("bench"), thing("power_pole")], buildings=[house(windows="grid", walls="glass", storeys=30, extras=["aircon", "balcony"])], time="day", stars=True)
    made = set_designer.settle(odd, "A monk sweeps the courtyard of a monastery with an old well. He steps back.")["place"]
    assert [row["what"] for row in made["things"]] == ["well", "bench"]  # no scooter in old times, no throne without a king, and the well that the scene names
    assert made["buildings"][0]["windows"] == "square" and made["buildings"][0]["extras"] == ["balcony"] and made["buildings"][0]["storeys"] == 7 and made["stars"] is False
    station = set_designer.settle(answer("platform", named=["a long dark blue train"], things=[thing("bench")]), "A platform with a long dark blue train.")["place"]["things"]
    train = next(row for row in station if row["what"] == "train")
    red, green, blue = (int(train["colour"][i:i + 2], 16) for i in (1, 3, 5))
    assert blue > 1.5 * red and max(red, green, blue) < 110, "forgotten by the model, added in the colour of the scene"
    railway = set_designer.settle(answer("platform", age="old", named=[], things=[thing("train"), thing("car")]), "An old railway platform. Three yellow lamps, and behind them stands a train.")["place"]["things"]
    assert {row["what"]: row["count"] for row in railway} == {"train": 1, "old_lamp": 3}, "an old place has a train if the scene says so, but no car"
    kings = set_designer.settle(answer("hall", named=[], things=[thing("throne")]), "The old king sits on his throne.")
    assert [row["what"] for row in kings["place"]["things"]] == ["throne"] and kings["surface"] == "wood"
    assert set_designer.settle(answer("open", snow=.9, floor="grass"), "deep snow")["surface"] == "snow"
    names = ["green moon", "tangled power cables", "moonlight", "two stars", "paper star", "fishing net on a pole"]
    assert [row["name"] for row in set_designer.settle(answer("open", own=[{**OWN, "name": name} for name in names]), "a swamp")["place"]["own"]] == names[4:], "the sky is no object"


def test_a_large_surface_never_shouts():
    made = set_designer.settle(answer("roof", ground="#e02010", wall_colour="#d8d0c0", buildings=[{**house(), "colour": "#ff2000"}]), "a roof in the evening sun")
    for colour, was in ((made["ground"], "#e02010"), (made["place"]["buildings"][0]["colour"], "#ff2000")):
        new, old = (colorsys.rgb_to_hsv(*(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))) for text in (colour, was))
        assert new[1] * new[2] < .38 and abs(new[0] - old[0]) < .02 and abs(new[2] - old[2]) < .02
    assert made["place"]["wall_colour"] == "#d8d0c0", "a calm colour stays as it is"


def test_a_platform_ends_at_its_station():
    made = set_designer.settle(answer("platform", age="old", named=[], buildings=[house()], things=[thing("train"), thing("clock", "wall_back"), thing("ladder", "wall_back"), thing("bench", "back", 3)]), "A platform with a train and a station clock.")["place"]
    made["free"] = [-3, 2, -1, 1]
    spots, frame = layout.arrange(made), layout.frame(made)
    named = lambda name: [spot for spot in spots if spot["group"] == "things" and made["things"][spot["n"]]["what"] == name]
    station = next(spot for spot in spots if spot["group"] == "buildings")
    assert abs(station["x"]) > 10 and frame["near"] - 6 < station["y"] < frame["far"] and abs(station["turn"]) == 90, "one looks along the platform at its front"
    assert [spot["turn"] for spot in named("clock")] == [90, -90] and all(spot["z"] > 2.6 for spot in named("clock")), "the clock hangs from the roof, with a face to either side"
    assert not named("ladder") and named("train") and named("bench"), "a ladder cannot lean on a train"


def test_damaged_places_are_refused():
    good = set_designer.settle(answer(own=[OWN]), "classroom with a clay stove")
    good["place"]["made"] = [FORMS["forms"]]
    assert formats.check_setting(good) == []
    broken = [("space", "moon"), ("light", "red"), ("haze", 2), ("stars", 1), ("snow", float("nan")), ("things", "none"), ("things", [thing("spaceship")]), ("things", [{**thing("chair"), "count": 0}]), ("things", [{**thing("chair"), "extra": 1}]), ("things", [thing("chair")] * 40),
              ("plants", [{**plant(), "leaf_colour": "#12345"}]), ("buildings", [{**house(), "extras": ["dungeon"]}]), ("free", [2, -2, 0, 1]), ("free", [1, 2, 3]), ("made", [[]]), ("made", [[{**FORMS["forms"][0], "points": [[0, 0, 1e9], [1, 1, 1]]}]]), ("made", [[{**FORMS["forms"][1], "points": [[1, 2, 0]]}]]), ("picture", 5), ("password", "x")]
    for key, value in broken:
        assert formats.check_setting({**good, "place": {**good["place"], key: value}}), (key, value)
    assert formats.check_setting({**good, "place": None}) and formats.check_setting({**good, "layers": SETTING["layers"]}) and formats.check_setting({**good, "surface": "lava"})
    assert formats.check_setting({**SETTING, "surface": "cobbles"}), "the new grounds need the new places"


def test_taking_one_thing_away_moves_hardly_anything_else():
    """Somebody who removes a bin wants the same place without the bin."""
    things = [thing(name, where, count) for name, where, count in (("bench", "back", 2), ("crates", "sides", 3), ("bin", "right", 1), ("bicycle", "left", 1), ("pot", "sides", 3), ("statue", "back", 1), ("barrels", "around", 2), ("signpost", "left", 1))]
    made = set_designer.settle(answer("yard", named=[], things=things, plants=[plant(), plant("Bush", "bush", "around", height=1.4)], buildings=[house()]), "a yard with a statue")
    where = lambda setting: {(spot["group"], setting["place"][spot["group"]][spot["n"]].get("what") or setting["place"][spot["group"]][spot["n"]]["name"], spot["k"]): (spot["x"], spot["y"]) for spot in layout.arrange(layout.whole(setting))}
    before, shares = where(made), []
    for n, row in enumerate(made["place"]["things"]):
        after = where(without(made, "things", n))
        rest = [key for key in before if key[1] != row["what"]]
        shares.append(sum(before[key] == after.get(key) for key in rest) / len(rest))
    assert sorted(shares)[len(shares) // 2] > .9 and sum(shares) / len(shares) > .75, shares
    renamed = {**made, "name": "The same yard in autumn", "place": {**made["place"], "seed": made["name"]}}
    assert formats.check_setting(renamed) == [] and where(renamed) == before, "another name moves nothing"


def test_the_ground_where_somebody_goes_stays_free():
    shots = [{"marks": {"a": {"x": -.7, "y": 0, "yaw": 90}, "b": {"x": .7, "y": 0, "yaw": -90}}, "actions": [{"who": "a", "how": {"to": "partner", "metres": 4}}, {"who": "b", "how": {"to": "out", "metres": 3}}]}]
    left, right, near, far = layout.free_ground(shots)
    assert left <= -1.2 and right >= 3.8 and near < -.4 and far > .4
    assert layout.free_ground([]) == [-2.2, 2.2, -1.1, 1.1]
    assert layout.free_ground([{"marks": {"a": {"x": 0, "y": 0, "yaw": 90}}, "actions": [{"who": "a", "how": {"metres": 12}}]}])[1] == layout.WIDEST[1]
    comes = layout.free_ground([{"marks": {"b": {"x": .9, "y": 0, "yaw": -90}}, "actions": [{"who": "b", "how": {"to": "in", "metres": 3}}]}])
    assert layout.frame({**answer("room"), "free": comes})["right"] > 4.2  # somebody comes in from the right, and not through the wall


def test_what_somebody_takes_does_not_lie_there_as_well():
    sweet, sweets, monument = {**OWN, "name": "big golden jalebi"}, {**OWN, "name": "Plate with jalebi", "count": 3}, {**OWN, "name": "Stone jalebi", "height": 4.0}
    made = {"own": [OWN, sweet, sweets, monument], "made": [1, 2, 3, 4], "space": "room"}
    assert layout.without_things(made, [{"name": "Golden Jalebi"}, {"name": "Raghav's sword"}]) == {"own": [OWN, sweets, monument], "made": [1, 3, 4], "space": "room"}
    assert layout.without_things(made, []) == made and layout.without_things({"own": [sweet]}, [{"name": "jalebi"}]) == {"own": []}


def test_own_things_are_built_and_a_failed_one_is_left_out():
    second = {**OWN, "name": "Brass bird", "look": "a bird of brass"}
    # Both are built at the same time, so the answer depends on what is asked and not on who asks first.
    api = Fake(set=answer(own=[OWN, second]), own=lambda text: FORMS if text.startswith("Clay stove") else {**FORMS, "forms": []})
    api.studio = True
    setting, notes = set_designer.design(api, "A classroom with a clay stove and a brass bird")
    assert formats.check_setting(setting) == [] and [row["name"] for row in setting["place"]["own"]] == ["Clay stove"] and setting["place"]["made"] == [FORMS["forms"]]
    assert len(notes) == 1 and "Brass bird" in notes[0]
    # A wish of the user: only what is new is built, and the free ground stays.
    setting["place"]["free"] = [-3.0, 3.0, -1.0, 1.0]
    changed = answer(own=[OWN], things=[thing("window", "wall_left", 3), thing("chair")])
    again = Fake(set=changed)
    new, notes = set_designer.change(again, setting, "no blackboard", "A classroom with a clay stove")
    assert [name for name, *_ in again.asked] == ["set"] and not notes and new["place"]["made"] == setting["place"]["made"] and new["place"]["free"] == [-3.0, 3.0, -1.0, 1.0]
    assert "no blackboard" in again.asked[0][1] and "Clay stove" in again.asked[0][1]


def test_a_script_gets_its_place_in_words_or_a_simple_one():
    people = [{**person, "source": None} for person in STORY["characters"]]
    assert people
    api = Fake(set=answer("roof", edge="parapet", things=[thing("chimney")], named=[]), story=STORY)
    api.studio = True
    script = director.write_script(api, SCENE, 40, ("en-IN", "en-IN"), direct=choreographer.direct, scout=set_designer.design)
    assert script["setting"]["place"]["space"] == "roof" and len(script["setting"]["place"]["free"]) == 4 and formats.check_setting(script["setting"]) == []
    asked = next(text for name, text, _ in api.asked if name == "set")
    assert "sunset" in asked and "dark red coat" in asked  # the actors have to stand out against it
    failing = Fake(set=SarvamError("The Sarvam credits are used up."), story=STORY, location=SETTING)
    failing.studio = True
    script = director.write_script(failing, SCENE, 40, ("en-IN", "en-IN"), direct=choreographer.direct, scout=set_designer.design)
    assert script["setting"]["layers"] and any("simple" in note for note in script["notes"])


def test_the_place_stands_out_from_a_creature():
    setting = set_designer.settle(answer("open", ground="#8e1f2a", wall_colour="#902028", things=[], named=[], buildings=[house(colour="#8a2430")]), "a red dragon in a valley")
    new = director.stand_out(setting, ["#8e1f2a"])
    assert formats.check_setting(new) == [] and new["ground"] != setting["ground"] and new["place"]["buildings"][0]["colour"] != "#8a2430" and new["sky"] == setting["sky"]


def test_words_for_the_app_and_changes_without_a_request():
    setting = set_designer.settle(answer(own=[OWN]), "classroom with a clay stove")
    setting["place"]["made"] = [FORMS["forms"]]
    words = place.words(setting["place"])
    assert ("things", 0, "Window: 3 × at the left wall", "such a place has it") in words and any(group == "own" and "Clay stove" in text for group, _, text, _ in words)
    fewer = with_count(setting, "things", 2, 1)
    assert fewer["place"]["things"][2]["count"] == 1 and setting["place"]["things"][2]["count"] == 6 and formats.check_setting(fewer) == []
    empty = without(setting, "own", 0)
    assert empty["place"]["own"] == [] and empty["place"]["made"] == [] and formats.check_setting(empty) == []


def test_the_formats_for_the_models_are_closed():
    """Every object names all its fields, or the service refuses the request."""
    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False and node["required"] == list(node["properties"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(set_designer.schema()), walk(set_designer.own_schema())
    assert set(place.THINGS) >= set(set_designer.ONLY_FOR) and all(re.compile(rule) for rule in set_designer.ONLY_FOR.values())
    assert all(name in set_designer.RULES for name in (*place.THINGS, *place.SPACES, *place.FORMS, *place.ROOFS, *place.FAR))
    assert copy.deepcopy(place.MODERN) <= set(place.THINGS)


@pytest.mark.parametrize("space", [space for space in place.SPACES])
def test_every_space_has_room_for_the_actors(space):
    for size in place.SIZES:
        frame = layout.frame({"space": space, "size": size, "free": [-3.4, 3.4, -1.2, 1.2]})
        assert frame["left"] is None or frame["left"] <= -3.5 or frame["along"] == "y" and space == "street"
        assert frame["far"] is None or frame["far"] >= 1.5
        assert frame["near"] is None or frame["near"] <= -1.5


# --- with the real Blender ---

@pytest.mark.blender
def test_every_word_can_be_built():
    from test_choreographer import _in_blender
    done, _ = _in_blender("probe_place.py", "words")
    last = [line for line in done.stdout.splitlines() if line.startswith(("PROBLEM", "BUILT"))]
    assert last and last[-1].endswith("PROBLEMS 0"), "\n".join(last[-30:]) + done.stderr[-2000:]
    assert int(last[-1].split()[1]) > 600


@pytest.mark.blender
@pytest.mark.parametrize("part", range(3))
def test_places_keep_the_view_of_the_actors_free(tmp_path, part):
    """All nine kinds of space, with things that make no sense together. What stands in front of somebody goes away for that shot."""
    from test_choreographer import _in_blender
    rng, made = random.Random(20 + part), {}
    for n, space in enumerate(list(place.SPACES)[part::3]):
        raw = {**any_answer(rng), "space": space, "size": place.SIZES[n % 3], "relief": ("hilly", "steep", "gentle")[part]}
        raw["plants"] = [{**plant("Meadow", "grass", "everywhere", "carpet"), "height": (.4, 1.6, .2)[n % 3], "leaf": "blade"}, *raw["plants"][:4]]
        made[space] = set_designer.settle(raw, "a scene by the sea with a train and a king in the snow")
        made[space]["place"]["own"], made[space]["place"]["made"] = [OWN], [FORMS["forms"]]
        made[space]["place"]["free"] = [-2.6, 2.6, -1.1, 1.1]
        assert formats.check_setting(made[space]) == []
    (tmp_path / "places.json").write_text(json.dumps(made), encoding="utf-8")
    done, _ = _in_blender("probe_place.py", "places", str(tmp_path / "places.json"))
    last = [line for line in done.stdout.splitlines() if line.startswith(("PROBLEM", "BUILT"))]
    assert last and last[-1] == "BUILT 3 PROBLEMS 0", "\n".join(last[-30:]) + done.stderr[-2000:]
