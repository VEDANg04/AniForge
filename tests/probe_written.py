"""Runs inside the real Blender. Plays a film's own moves without drawing and measures what they promise:
nobody sinks into the ground, blows and cuts touch, objects stay in the hand until they are let go, and a cut in the middle of an action
finds everybody in the same place."""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "aniforge" / "blender"), str(ROOT / "aniforge" / "shared")]
sys.dont_write_bytecode = True

from mathutils import Vector  # noqa: E402

from design import blank  # noqa: E402
from formats import menu  # noqa: E402
from moves import MOVES  # noqa: E402
from shoot import Shot, Studio  # noqa: E402
from written import learn  # noqa: E402

data = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
learn(data["moves"])
catalogue = json.loads((ROOT / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
catalogue["moves"] = menu(data["moves"])


def who(name, **design):
    return {"id": name, "name": name, "source": {"type": "design", "design": blank(**design)}}


PERSON = dict(stance="person", like="human", covering="skin", outfit="jacket")
CASTS = {"people": [who("a", **PERSON, body="woman", size=1.65), who("b", **PERSON, body="man", size=1.8)], "child": [who("a", **PERSON, body="girl", size=1.2), who("b", **PERSON, body="man", size=1.9)],
         "wolf": [who("a", stance="four_legs", like="dog", covering="fur", size=.9), who("b", **PERSON, body="man", size=1.8)], "robot": [who("a", stance="upright", like="human", covering="metal", size=1.9), who("b", **PERSON, body="boy", size=1.1)]}
MAKER = {"body": "female", "hair": "hair_female", "outfit": "outfit_1", "pieces": [], "height": 1.0, "build": 1.0, "hair_length": 1.0, "hair_colour": "#222222", "eye_colour": "#884422",
         "skin_colour": "#e3b591", "outfit_colour": "#2d3a55", "piece_colour": "#b3202c"}
CASTS["maker"] = [{"id": "a", "name": "a", "source": {"type": "maker", "parts": MAKER}}, CASTS["people"][1]]
CASTS["built"] = [{"id": "a", "name": "a", "source": {"type": "build", "plan": data["plan"]}}, CASTS["people"][1]]  # from the workshop: no hands, no knees
found = {"low": {}, "gap": {}, "grip": {}, "cut": {}, "flew": {}}
for cast, people in CASTS.items():
    studio = Studio({"mode": "still", "style": "cel", "resolution": [64, 36], "fps": 24, "characters": people, "things": data["things"]}, ROOT)
    for move in data["moves"]:
        name, held = f"{cast} {move['id']}", data["holds"].get(move["id"])
        long = round((move["beats"][-1]["time"] + .8) * 24)
        shot = {"id": "s", "frames": long, "actions": [{"who": "a", "move": move["id"], "start": 0, "target": "b" if move["strike"] else None}], "camera": "fixed", "effects": [], "line": None, "line_start": .2,
                "direction": None, "strength": 1, "mouth": None, "seed": 7, "focus": ["a"], "holds": {"a": held} if held else {}}
        scene = Shot(studio, shot, catalogue)
        actor = scene.actors["a"]
        lowest, grip, places, flew = 9, 0, [], 0
        for n in range(long):
            scene.frame(n)
            body = actor.person
            lowest = min(lowest, *(body.point(bone).z for bone in body.places if not bone.startswith("tail")))
            places.append([body.point("chest").copy(), body.head_point().copy()])
            thing = actor.holder.thing
            if thing:
                gone = move["release"] is not None and scene.times[n] >= move["beats"][move["release"]]["time"]
                if gone:
                    flew = max(flew, (thing.point() - actor.holder.carried().translation).length)
                    lowest = min(lowest, thing.matrix.translation.z)
                elif thing.hold == "fist" and not actor.holder.mouth and (move["takes"] is None or scene.times[n] > move["beats"][move["takes"]]["time"] + .17):
                    grip = max(grip, (thing.point() - actor.holder.grip()).length)
        found["low"][name], found["grip"][name] = lowest, grip
        if move["release"] is not None:
            found["flew"][name] = flew
        for frame, attacker, defender, aimed, limb, blunt, act, _, armed in scene.aimed:
            scene.frame(frame)
            spot, deep = defender.target(aimed)
            miss = spot - attacker.tip(limb, armed)
            found["gap"][name] = max(abs(miss.dot(attacker.ahead) - deep - blunt), 0 if armed else abs(miss.z))
        scene.remove()
        if cast != "people":
            continue
        # The same action, cut in the middle. The second shot repeats two frames.
        half = long // 2
        both = [{**shot, "frames": half, "take": {"frames": long, "first": 0}}, {**shot, "frames": long - half + 2, "take": {"frames": long, "first": half - 2}}]
        worst = 0
        for part in both:
            scene = Shot(studio, part, catalogue)
            for n in (0, part["frames"] - 1):
                scene.frame(n)
                body = scene.actors["a"].person
                worst = max(worst, *((a - b).length for a, b in zip([body.point("chest"), body.head_point()], places[part["take"]["first"] + n])))
            scene.remove()
        found["cut"][name] = worst
# No camera looks up along the legs. The angle between the legs and the way to the camera, seen from the hips, in degrees.
found["view"] = {}
alone = Studio({"mode": "still", "style": "cel", "resolution": [64, 36], "fps": 24, "characters": [who("a", **{**PERSON, "outfit": "dress"}, body="woman", size=1.65)], "things": data["things"]}, ROOT)
for move, rests in [(m["id"], None) for m in data["moves"] if not m["strike"]] + [("kick_high", None), ("knockdown", None), ("idle", "own_fall"), ("idle", "thrown_back")]:
    for camera in catalogue["cameras"]:
        shot = {"id": "s", "frames": 40, "actions": [{"who": "a", "move": move, "start": 0, "target": None}] if move != "idle" else [], "camera": camera, "effects": [], "line": None, "line_start": .2, "direction": None,
                "strength": 1, "mouth": None, "seed": 7, "focus": ["a"], **({"rests": {"a": rests}} if rests else {})}
        scene, worst = Shot(alone, shot, catalogue), 180
        for n in range(0, 40, 3):
            scene.frame(n)
            body, eye = scene.actors["a"].person, alone.camera.matrix_world.translation
            hips, knees = body.point("hips"), (body.point("leftLowerLeg") + body.point("rightLowerLeg")) / 2
            worst = min(worst, math.degrees((knees - hips).angle(eye - hips)))
        found["view"][f"{move} {rests or ''} {camera}"] = worst
        scene.remove()
print("WRITTEN " + json.dumps(found))
