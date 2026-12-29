"""Runs inside the real Blender. Plays every action that a director can ask for, with several bodies, and asks whether it is what its name says:
who cries has the hands on the face, who kneels has a knee on the ground, who is swept lies on the back, and a ball that was kicked is gone.
Geometry that is merely possible is not enough. And no hand, elbow, foot or knee ever jumps from one frame to the next, also when one action
follows another and with an object in the hand. Nothing is drawn.

    blender --background --python tests/probe_acting.py -- BODY      woman, child, robot, maker or fox
"""

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "aniforge" / "blender"), str(ROOT / "aniforge" / "shared")]
sys.dont_write_bytecode = True

from mathutils import Vector  # noqa: E402

import motion  # noqa: E402
from design import blank  # noqa: E402
from holding import hand_axes, has_hands  # noqa: E402
from moves import tipped  # noqa: E402
from shoot import Shot, Studio  # noqa: E402

catalogue = json.loads((ROOT / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
BODY = sys.argv[-1]


def who(name, **design):
    return {"id": name, "name": name, "source": {"type": "design", "design": blank(**{**dict(stance="person", like="human", covering="skin", outfit="jacket"), **design})}}


MAKER = {"body": "female", "hair": "hair_female", "outfit": "outfit_1", "pieces": [], "height": 1.0, "build": 1.0, "hair_length": 1.0, "hair_colour": "#222222", "eye_colour": "#884422", "skin_colour": "#e3b591", "outfit_colour": "#2d3a55", "piece_colour": "#b3202c"}
FIRST = {"woman": who("a", body="woman", size=1.65), "child": who("a", body="girl", size=1.2), "robot": who("a", stance="upright", covering="metal", size=1.9), "maker": {"id": "a", "name": "a", "source": {"type": "maker", "parts": MAKER}},
         "fox": who("a", stance="four_legs", like="fox", covering="fur", size=.45)}
rod = lambda a, b, r: {"shape": "sweep", "finish": "cel", "colour": "#808890", "points": [[*a, r, r], [*b, r, r]], "triangles": [], "copies": 1, "step": [0, 0, 0]}
ball = lambda at, r: {"shape": "ellipsoid", "finish": "cel", "colour": "#d0d0d0", "points": [at, [r, r, r]], "triangles": [], "copies": 1, "step": [0, 0, 0]}
thing = lambda name, hold, second, end, *forms: {"id": name, "name": name, "because": name, "hold": hold, "second": second, "end": end, "forms": list(forms)}
THINGS = [thing("sword", "weapon", [-11, 0, 0], [82, 0, 0], rod([-16, 0, 0], [82, 0, 0], 1.5)), thing("guitar", "body", [42, 0, 0], [70, 0, 0], ball([-6, 0, -4], 14), rod([5, 0, 0], [70, 0, 0], 2)), thing("ball", "ground", None, [11, 0, 0], ball([0, 0, 11], 11)),
          thing("bread", "palm", None, [9, 0, 0], ball([0, 0, 4], 4)), thing("cup", "fist", None, [6, 0, 0], rod([-4, 0, 0], [6, 0, 0], 3)),
          thing("kite", "sheet", [25, 0, 0], [25, 0, 0], {**ball([0, 0, 0], 1), "shape": "box", "points": [[0, 0, 0], [25, 30, .5]]}, rod([0, -30, 0], [0, -110, 0], 1)),
          thing("case", "hang", None, [0, 0, -45], rod([-7, 0, 0], [7, 0, 0], 1.2), {**ball([0, 0, -25], 1), "shape": "box", "points": [[0, 0, -26], [24, 9, 18]]})]
NEEDS = {**dict.fromkeys(("give", "pick_up", "put_down", "show", "admire", "throw", "lose", "catch", "jump_catch", "eat"), "bread"), "drink": "cup", "play": "guitar", "hammer": "sword", "stir": "cup", "kick_ball": "ball", "overhead_kick": "ball"}
studio = Studio({"mode": "still", "style": "cel", "resolution": [64, 36], "fps": 24, "characters": [FIRST[BODY], who("b", body="man", size=1.8)], "things": THINGS}, ROOT)
for person in studio.people.values():  # hair, cloth and faces do not matter here
    person.show = lambda face, t, wind=.35, person=person: person.apply()
problems, played = [], 0
LIMBS = [f"{side}{part}" for side in ("left", "right") for part in ("Hand", "LowerArm", "Foot", "LowerLeg")]
ALONE = {"a": {"x": -.8, "y": 0, "yaw": 90}, "b": {"x": 7, "y": 0, "yaw": -90}}


def play(actions, seconds, begins=None, holds=None, marks=None, camera="wide_two"):
    """Every frame as places of the body, in metres of a grown-up of 1.65 m."""
    global played
    shot = {"id": "s", "frames": round(seconds * 24), "actions": [{"who": w, "move": move, "start": start, "how": how, "target": to} for w, move, start, how, to in actions], "camera": camera, "effects": [], "line": None, "line_start": .2, "direction": None, "strength": 1,
            "mouth": None, "seed": 7, "focus": ["a"], "begins": begins or {}, "holds": holds or {}, "marks": marks or {"a": {"x": -.8, "y": 0, "yaw": 90}, "b": {"x": .8, "y": 0, "yaw": -90}}}
    scene, frames = Shot(studio, shot, catalogue), []
    for n in range(shot["frames"]):
        scene.frame(n)
        row = {"t": n / 24}
        for name, actor in scene.actors.items():
            person, size = actor.person, actor.size
            hands = {}
            if has_hands(person):
                for side in ("left", "right"):
                    ahead, _, palm = hand_axes(person, side)
                    hands[side[0] + "h"], hands[side[0] + "palm"] = person.point(f"{side}Hand") + ahead * .07 * size, palm.copy()
                    hands[side[0] + "shoulder"], hands[side[0] + "f"], hands[side[0] + "knee"] = person.point(f"{side}UpperArm"), person.point(f"{side}Foot"), person.point(f"{side}LowerLeg")
                thing = actor.holder.thing
                if thing and thing.hold == "sheet":
                    # Both grips are on the edges, even when the holder is small.
                    hands["grip_error"] = max((actor.holder.grip(side) - thing.matrix @ (thing.second * sign)).length
                                              for side, sign in (("left", 1), ("right", -1)))
            pose = actor.poses[n]
            limbs = {part: person.point(part).copy() for part in LIMBS if part in person.places}
            row[name] = {"limbs": {"head": person.head_point().copy(), "chest": person.point("chest").copy(), **limbs}, "head": person.head_point().copy(), "chest": person.point("chest").copy(), "hips": person.point("hips").copy(), "low": min(actor._heights(pose, person.turns, person.places, max(0, min(1, (tipped(pose) - 14) / 26)))) * person.scale, "pose": pose, "size": size, "ahead": actor.heading(n / 24),
                         "root": actor.ground(pose), "knees": max((person.point(part).z for part in person.places if part.endswith("LowerLeg")), default=0), "tip": tipped(pose), **hands, "thing": actor.holder.thing and actor.holder.thing.matrix.translation.copy(), "thing_end": actor.holder.thing and actor.holder.thing.point("end").copy()}
        frames.append(row)
    played += len(frames)
    scene.remove()
    return frames, scene


def check(ok, text):
    if not ok:
        problems.append(f"{BODY}: {text}")


def jolt(frames, name="a", hits=()):
    """The most sudden change of speed of any part of the body: (metres in each second from one frame to the next, the part, when). At a hit everything stops, and that is meant."""
    size = frames[0][name]["size"]
    return max(((b[name]["limbs"][part] - 2 * a[name]["limbs"][part] + z[name]["limbs"][part]).length * 24 / size, part, a["t"])
               for z, a, b in zip(frames, frames[1:], frames[2:]) if not any(abs(a["t"] - hit) < .11 for hit in hits) for part in a[name]["limbs"])


def smooth(frames, most, what, name="a", hits=()):
    much, part, when = jolt(frames, name, hits)
    check(much < most, f"{what}: the {part} jumps at {when:.2f} s ({much:.1f} m/s from one frame to the next)")


def face(row, spot="head"):
    """A place on the head: towards the face, and up."""
    one = row
    big = getattr(studio.people["a"], "big", 1.0) * one["size"]
    turn = studio.people["a"].world.to_quaternion()
    return one["head"] + Vector((0, 0, {"head": 0, "mouth": -.085, "chin": -.14, "forehead": .06}[spot])) * big + one["ahead"] * .11 * big


def closest(frames, *pairs):
    """The smallest distance of all pairs together at one moment, for the size of the body."""
    return min(max((first(row["a"]) - second(row["a"])).length / row["a"]["size"] for first, second in pairs) for row in frames)


height = play([], .2)[0][0]["a"]["head"].z
hand = lambda side: (lambda one: one[side])
at = lambda spot: (lambda one: face(one, spot))
RELAXED = ("sweep", "overhead_kick", "crawl", "roll", "slide", "dive", "flip_back", "flip_front", "cartwheel", "leap", "duck", "spring_up")
LYING, SITTING = ("lie_back", "lie_front", "curl"), ("sit", "knees")

if BODY != "fox":
    results = {}
    for name, word in motion.ACTIONS.items():
        if word["kind"] in ("attack", "reaction"):
            continue
        thing_ = "sword" if word.get("armed") else NEEDS.get(name)
        partner = "b" if word["kind"] == "together" or name == "take" else None
        how = {"metres": 2.0} if name in motion.SPEED else {"to": "away"} if name == "turn" else {"loose": True} if name in ("catch", "jump_catch") else {}
        long = motion.seconds(name, how)
        if name in motion.SPEED:
            how["seconds"] = long
        actions = [("a", name, .2, how, partner)]
        actions += {"give": [("b", "take", .35, {}, "a")], "hug": [("b", "hug", .2, {}, "a")], "hold_hands": [("b", "hold_hands", .2, {}, "a")], "help_up": [("b", "rise", 1.1, {}, None)], "take": []}.get(name, [])
        lies = name in ("rise", "spring_up")
        begins = {"b": "sit"} if name == "help_up" else {"a": "lie_back"} if lies else {}
        long = motion.RISE["lie_back"] if name == "rise" else long
        near = {"a": {"x": 0, "y": 0, "yaw": 90}, "b": {"x": (word.get("close") or .9) * (height / 1.5 + 1.1) / 2 + .55, "y": 0, "yaw": -90}}
        frames, scene = play(actions, .2 + long + (1.2 if name in ("help_up", "give") else .6), begins, {"a": thing_} if thing_ else {}, near if partner else ALONE)
        results[name] = frames
        ends = motion.ends(name, "lie_back" if lies else "stand")
        last = frames[-1]["a"]
        high = last["head"].z / height
        check({"stand": high > .90, "guard": high > .84, "crouch": .50 < high < .86, "kneel": .55 < high < .85, "knees": .45 < high < .80, "sit": .35 < high < .62, "fours": .2 < high < .62, "lie_back": high < .25, "lie_front": high < .25, "curl": high < .28}[ends], f"{name} should end in {ends}, but the head is at {high:.2f} of its height")
        if name not in RELAXED and word["kind"] != "posture" and ends not in LYING:
            low = min(min((row["a"]["head"] - row["a"]["hips"]).z for row in frames), 9) / last["size"]
            check(low > (.12 if name in ("bow", "pant", "pick_up", "put_down", "help_up") else .34), f"{name}: the head comes down to the hips ({low:.2f} m)")
        air = [row for row in frames if row["a"]["low"] > .07 * last["size"]]
        check((len(air) > 3) == (name in ("jump", "jump_catch", "leap", "hop_back", "flip_back", "flip_front", "celebrate", "run", "overhead_kick", "dive", "cartwheel", "spring_up")) or name in ("cartwheel", "dive", "roll", "run", "catch", "spin", "crawl") or BODY == "child" and name == "pat", f"{name}: {len(air)} frames in the air")
        check(min(row["a"]["low"] for row in frames) > -.06 * last["size"], f"{name}: a joint is {-100 * min(row['a']['low'] for row in frames):.0f} cm below the ground")
        jumps, when, part = max((((b["a"][part] - a["a"][part]) - (a["a"][part] - z["a"][part])).length, a["t"], part) for z, a, b in zip(frames, frames[1:], frames[2:]) for part in ("head", "chest", "hips"))
        check(jumps < (.28 if word["kind"] in ("air", "reaction", "object") else .20) * last["size"], f"{name}: the {part} jumps by {jumps * 100:.0f} cm at {when - .2:.2f} s")
        smooth(frames, 12 if word["kind"] in ("air", "defence", "object") else 8, name)
    # What everybody would check with their eyes.
    one = lambda name: [row["a"] for row in results[name]]
    for name, side, spot, most in (("facepalm", "rh", "head", .16), ("wipe_tears", "rh", "head", .16), ("think", "rh", "chin", .17), ("listen", "rh", "head", .22), ("salute", "rh", "forehead", .20), ("shade_eyes", "rh", "forehead", .20), ("eat", "rh", "mouth", .19), ("drink", "rh", "mouth", .19)):
        check(closest(results[name], (hand(side), at(spot))) < most, f"{name}: the hand stays {closest(results[name], (hand(side), at(spot))):.2f} m away from the {spot}")
    for name, spot, most in (("cry", "head", .17), ("gasp", "mouth", .16)):
        check(closest(results[name], (hand("lh"), at(spot)), (hand("rh"), at(spot))) < most, f"{name}: both hands stay {closest(results[name], (hand('lh'), at(spot)), (hand('rh'), at(spot))):.2f} m away from the {spot}")
    check(closest(results["pray"], (hand("lh"), hand("rh"))) < .09 and closest(results["clap"], (hand("lh"), hand("rh"))) < .13, "pray or clap: the palms do not meet")
    check(closest(results["hands_on_hips"], (hand("lh"), lambda a: a["hips"]), (hand("rh"), lambda a: a["hips"])) < .24, "hands_on_hips: the hands are not on the hips")
    check(closest(results["pant"], (hand("lh"), hand("lknee")), (hand("rh"), hand("rknee"))) < .16, "pant: the hands are not on the knees")
    check(closest(results["heart"], (hand("rh"), lambda a: a["chest"] + a["ahead"] * .13 * a["size"])) < .16, "heart: the hand is not on the chest")
    check(closest(results["laugh"], (hand("rh"), lambda a: a["hips"].lerp(a["chest"], .45) + a["ahead"] * .13 * a["size"])) < .17, "laugh: the hand is not on the belly")
    for name in ("cross_arms", "shiver"):
        crossed = lambda a: (a["lh"] - a["rh"]).dot(a["lshoulder"] - a["rshoulder"]) < 0
        check(any(crossed(row) for row in one(name)), f"{name}: the arms are not crossed")
    for name in ("point", "reach"):
        far = max((a["rh"] - a["rshoulder"]).dot(a["ahead"]) / a["size"] for a in one(name))
        check(far > .41, f"{name}: the arm is not stretched out ({far:.2f} m)")
    for name, hands in (("celebrate", ("lh", "rh")), ("stretch", ("lh", "rh")), ("show", ("rh",))):
        check(any(all(a[side].z > a["head"].z + .10 * a["size"] for side in hands) for a in one(name)), f"{name}: the hands are not above the head")
    check(min(a["head"].z for a in one("bow")) < .84 * height, "bow: the head hardly comes down")
    for name in ("flip_back", "flip_front", "cartwheel", "roll"):
        check(any(a["head"].z < a["hips"].z for a in one(name)), f"{name}: the body never turns over")
    for name in ("leap", "walk", "run", "sneak", "back_off", "stagger"):
        a = one(name)
        gone, asked = (a[-1]["root"] - a[0]["root"]).length, 2.0
        check(abs(gone - asked) < .12, f"{name}: goes {gone:.2f} m and not {asked} m")
    check(one("spin")[-1]["pose"]["turn"] < -300 and abs((one("turn")[-1]["pose"]["turn"]) % 360 - 180) < 12, "spin or turn: the body does not turn")
    check(min(a["head"].z for a in one("duck")) < .72 * height, "duck: hardly ducks")
    row = results["hug"][-1]
    check((row["a"]["chest"] - row["b"]["chest"]).length < .52 and all((row[x][side] - row[y]["chest"]).dot(row[x]["ahead"]) > -.02 for x, y in (("a", "b"), ("b", "a")) for side in ("lh", "rh")), f"hug: they are {(row['a']['chest'] - row['b']['chest']).length:.2f} m apart or do not hold each other")
    check(min((row["a"]["rh"] - row["b"][goal]).length for row in results["pat"] for goal in ("head", "lh", "rh", "chest")) < .36, "pat: the hand does not reach the other one")
    check(min((row["a"][m] - row["b"][n]).length for row in results["hold_hands"] for m in ("lh", "rh") for n in ("lh", "rh")) < .10, "hold_hands: the hands do not meet")
    check(results["help_up"][-1]["b"]["head"].z > 1.5, "help_up: the other one does not stand in the end")
    row = results["give"][-1]
    check((row["a"]["thing"] - row["b"]["rh"]).length < .25, "give: the other one does not have the object")
    check(one("pick_up")[0]["thing"].z < .12 < .5 < one("pick_up")[-1]["thing"].z / one("pick_up")[-1]["size"], "pick_up: the object does not come from the ground into the hand")
    check(one("put_down")[-1]["thing"].z < .15, "put_down: the object is not on the ground")
    for name in ("throw", "kick_ball", "overhead_kick"):
        a = one(name)
        check((a[-1]["thing"] - a[-1]["root"]).length > 2, f"{name}: the object stays")
    check(max((a["rh"] - a["thing"]).length for a in one("play")[12:]) < .24, "play: the right hand is not at the strings")

    # What is lost falls down, or the wind has it. It flies in front of whoever runs after it, and ends in the hands that catch it. It never jumps.
    check(one("lose")[0]["thing"].z > .5 * last["size"] and one("lose")[-1]["thing"].z < .2, "lose: the object does not fall to the ground")
    for name in ("catch", "jump_catch"):
        a = one(name)
        check((a[0]["rh"] - a[0]["thing"]).length > .45 * a[0]["size"] and (a[-1]["rh"] - a[-1]["thing"]).length < .22 * a[0]["size"], f"{name}: the object does not come out of the air into the hand")
    run = {"metres": 4.0, "seconds": motion.seconds("run", {"metres": 4.0}), "loose": True}
    for thing_ in ("bread", "cup", "case", "kite"):
        for what, chain, long in (("lost to the wind, chased and caught", [("a", "lose", .3, {"to": "up"}, None), ("a", "run", 1.6, run, None), ("a", "jump_catch", 3.3, {"loose": True}, None)], 5.0),
                                  ("thrown up and caught again", [("a", "throw", .3, {"to": "up"}, None), ("a", "catch", 1.7, {"loose": True}, None)], 3.3)):
            frames, _ = play(chain, long, {}, {"a": thing_}, ALONE)
            a = [row["a"] for row in frames]
            fast = max((y["thing"] - x["thing"]).length * 24 for x, y in zip(a, a[1:]))
            check(fast < 13 * max(1, a[0]["size"]), f"{thing_} {what}: it jumps ({fast:.1f} m/s)")
            smooth(frames, 14, f"{thing_} {what}")
            distance = lambda row: min((row[side] - row["thing"]).length for side in ("lh", "rh")) / row["size"]
            check(max(map(distance, a)) > .7, f"{thing_} {what}: it never leaves the hands")
            if thing_ == "kite":
                check(max(a[0]["grip_error"], a[-1]["grip_error"]) < .01, f"kite {what}: a hand missed its edge grip")
            else:
                check(max(distance(a[0]), distance(a[-1])) < .30, f"{thing_} {what}: it starts {distance(a[0]):.2f} m from the hands and ends {distance(a[-1]):.2f} m away")
            check(min(row["thing"].z for row in a) > .15 * a[0]["size"], f"{thing_} {what}: it touches the ground")
    for thing_ in ("bread", "cup", "kite"):
        frames, _ = play([("a", "show", .2, {}, None), ("a", "look", 2.0, {"to": "up"}, None)], 3.6, {}, {"a": thing_}, ALONE)
        if thing_ == "kite":
            error = max(row["a"]["grip_error"] for row in frames)
            check(error < .01, f"show and look with kite: a hand missed its edge grip by {error:.3f} m")
        check(frames[-1]["a"]["thing"].z > .95 * height, f"show and look with {thing_}: it comes down to {frames[-1]['a']['thing'].z:.2f} m")
    frames, _ = play([("a", "lose", .3, {"to": "away"}, None), ("b", "catch", .85, {}, "a")], 2.6, {}, {"a": "bread"})
    check((frames[-1]["a"]["thing"] - frames[-1]["b"]["rh"]).length < .3, "lose: the other one does not catch it")

    # Fights: a blow touches, does what it promises, and whoever gets out of the way in time is not hit.
    for name, word in motion.ACTIONS.items():
        if word["kind"] != "attack":
            continue
        holds = {"a": "sword", "b": "sword"} if word.get("armed") else {}
        far = word["reach"] * (studio.people["a"].leg * studio.people["a"].scale / .895 + 1.1) / 2 + .3
        marks = {"a": {"x": 0, "y": 0, "yaw": 90}, "b": {"x": far, "y": 0, "yaw": -90}}
        frames, scene = play([("a", name, .4, {"at": "chest"} if word.get("armed") else {}, "b")], .4 + word["contact"] + 2.2, {"a": "guard", "b": "guard"}, holds, marks)
        check(len(scene.hits) == 1, f"{name}: does not hit")
        for person in "ab":
            smooth(frames, 16, f"{name}, {'who strikes' if person == 'a' else 'who is hit'}", person, [hit[0] for hit in scene.hits])
        for frame, attacker, defender, aimed, limb, blunt, act, _, armed in scene.aimed:
            scene.actors["a"], scene.actors["b"] = attacker, defender
        after, wanted = frames[-1]["b"], motion.ends(motion.reaction(name), "guard")
        check((after["head"].z < .5) == (wanted == "lie_back"), f"{name}: the other one should end in {wanted}, the head is at {after['head'].z:.2f} m")
        moment = scene.hits[0][0] if scene.hits else 0
        tip = [min((row["a"][part] - row["b"][goal]).length for part in (("thing_end",) if word.get("armed") else ("lh", "rh", "lf", "rf")) for goal in ("head", "chest", "hips", "lknee", "rknee", "lf", "rf")) for row in frames if abs(row["t"] - moment) < .09]
        check(min(tip) < (.75 if word.get("armed") else .34), f"{name}: nothing comes near the other one ({min(tip):.2f} m)")
    for blow, answer in (("slash", "duck"), ("slash", "hop_back"), ("chop", "parry"), ("punch_heavy", "dodge"), ("kick_high", "duck")):
        word = motion.ACTIONS[blow]
        start = .5 + word["contact"] - motion.ACTIONS[answer]["safe"]
        frames, scene = play([("b", blow, .5, {"at": "head"} if word.get("armed") else {}, "a"), ("a", answer, start, {}, "b")], 2.4, {"a": "guard", "b": "guard"}, {"a": "sword", "b": "sword"} if word.get("armed") else {}, {"a": {"x": 0, "y": 0, "yaw": 90}, "b": {"x": word["reach"] + .2, "y": 0, "yaw": -90}})
        check(bool(scene.hits) == (answer == "parry"), f"{answer} against {blow}: {len(scene.hits)} hits")
        check(frames[-1]["a"]["head"].z > .45 * height, f"{answer} against {blow}: lies on the ground in the end")
    for name in ("stumble", "swept", "trip", "collapse"):
        frames, _ = play([("a", name, .2, {}, None)], .2 + motion.ACTIONS[name]["seconds"] + .6)
        low = frames[-1]["a"]["head"].z / height
        check(low < .28 if name != "stumble" else low > .85, f"{name}: the head ends at {low:.2f} of its height")
    # From every posture up onto the feet.
    for posture in motion.LOW:
        frames, _ = play([("a", "rise", .2, {"seconds": motion.RISE[posture]}, None)], .2 + motion.RISE[posture] + .5, {"a": posture})
        check(frames[-1]["a"]["head"].z > .90 * height, f"rise from {posture}: does not stand")
        check(min(row["a"]["low"] for row in frames) > -.07 * last["size"], f"rise from {posture}: sinks into the ground by {-100 * min(row['a']['low'] for row in frames):.0f} cm")
    # And only halfway: from lying to sitting or kneeling, without standing up in between.
    for name, posture in motion.HALFWAY:
        long = motion.HALFWAY[name, posture]
        frames, _ = play([("a", name, .2, {}, None)], .2 + long + .4, {"a": posture})
        high, last = max(row["a"]["head"].z for row in frames) / height, frames[-1]["a"]
        check(.35 < last["head"].z / height < .85 and high < .86, f"{name} from {posture}: the head ends at {last['head'].z / height:.2f} of its height and was at {high:.2f}")
        check(min(row["a"]["low"] for row in frames) > -.07 * last["size"], f"{name} from {posture}: sinks into the ground by {-100 * min(row['a']['low'] for row in frames):.0f} cm")
    # Somebody throws themselves at another one, who leaps over them and not through them.
    for name, (gap, far, late) in {"dive": (3.4, 3.0, .30), "slide": (3.3, 3.0, 0.0), "roll": (2.7, 2.7, 0.0)}.items():
        frames, _ = play([("b", name, .4, {"to": "partner"}, "a"), ("a", "leap", .4 + late, {"to": "partner", "metres": far}, "b")], 2.8, {}, {}, {"a": {"x": -gap / 2, "y": 0, "yaw": 90}, "b": {"x": gap / 2, "y": 0, "yaw": -90}})
        over = [row for row in frames if abs(row["a"]["hips"].x - row["b"]["hips"].x) < .30]
        clear = min((min(row["a"]["hips"].z, row["a"]["lf"].z + .25, row["a"]["rf"].z + .25) - row["b"]["hips"].z for row in over), default=9)
        check(over and clear > .15 * last["size"], f"leap over {name}: only {clear:.2f} m of room")
        check(frames[-1]["a"]["root"].x > frames[-1]["b"]["root"].x, f"leap over {name}: does not land behind the other one")
    # A hand that carries something is busy, so the other one waves, and one arm is enough for a hug.
    for name in ("wave", "walk", "sigh", "laugh", "sit", "hug", "think"):
        partner = "b" if name == "hug" else None
        frames, _ = play([("a", name, .2, {"metres": 2.0, "seconds": 2.2} if name == "walk" else {}, partner)] + ([("b", "hug", .2, {}, "a")] if partner else []), 2.6, {}, {"a": "case"}, {"a": {"x": 0, "y": 0, "yaw": 90}, "b": {"x": .9, "y": 0, "yaw": -90}} if partner else ALONE)
        away = max((row["a"]["rh"] - row["a"]["thing"]).length for row in frames) / last["size"]
        check(away < .12 and min(row["a"]["thing"].z for row in frames) > .43, f"{name} with a suitcase: it is {away:.2f} m away from the hand, or in the ground")
        if name in ("wave", "think"):
            check(max(row["a"]["lh"].z for row in frames) > .62 * height, f"{name} with a suitcase: the free hand does nothing")
    # One action after the other, in any order and with anything in the hands: nothing jumps in between.
    chance, words = random.Random(4), [name for name, word in motion.ACTIONS.items() if word["kind"] not in ("reaction", "attack", "together", "object") and name not in ("take", "catch", "spring_up")]
    for thing_ in (None, "sword", "case", "guitar", "bread", "cup"):
        for number in range(5):
            t, chain, posture = .3, [], "stand"
            for name in [*(chance.choice(words) for _ in range(2)), *(["play"] if thing_ == "guitar" else []), *(chance.choice(words) for _ in range(2))]:
                if posture in motion.LOW and (name == "rise" or motion.ACTIONS[name].get("needs") == "up"):
                    chain.append(("a", "rise", round(t, 2), {"seconds": motion.RISE[posture]}, None))
                    t, posture = t + motion.RISE[posture] + .1, "stand"
                if name == "rise":
                    continue
                how = {"metres": 1.4} if name in motion.SPEED else {"to": "away"} if name == "turn" else {}
                if name in motion.SPEED:
                    how["seconds"] = motion.seconds(name, how)
                chain.append(("a", name, round(t, 2), how, None))
                t, posture = t + motion.seconds(name, how) * chance.choice((1.0, 1.0, .8)) + .05, motion.ends(name, posture)
            frames, _ = play(chain, t + .4, {}, {"a": thing_} if thing_ else {}, ALONE)
            when = jolt(frames)[2]
            smooth(frames, 12, f"{' > '.join(name for _, name, start, *_ in chain if start <= when)} with {thing_ or 'nothing'}")
    # Acting goes on in every posture.
    for posture in ("kneel", "knees", "sit", "lie_back"):
        for name in ("laugh", "cry", "point", "nod"):
            frames, _ = play([("a", name, .2, {}, None)], 1.6, {"a": posture})
            heads = [row["a"]["head"].z / height for row in frames]
            check(max(heads) - min(heads) < .22, f"{name} while in {posture}: the body leaves its posture")
else:
    back = play([], .2)[0][0]["a"]["chest"].z
    for name in motion.ANIMAL:
        word = motion.ACTIONS[name]
        how = {"metres": 1.5, "seconds": 1.6} if name in motion.SPEED else {}
        target = "b" if word["kind"] in ("attack", "together") else None
        frames, scene = play([("a", name, .2, how, target)], .2 + motion.seconds(name, how) + .6, {"a": "curl"} if name == "rise" else {})
        smooth(frames, 12, name, hits=[hit[0] for hit in scene.hits])
        ends, last = motion.ends(name, "curl" if name == "rise" else "stand"), frames[-1]["a"]
        check(min(row["a"]["low"] for row in frames) > -.06, f"{name}: a joint is {-100 * min(row['a']['low'] for row in frames):.0f} cm below the ground")
        high = last["chest"].z / back
        check(high < .72 if ends in ("lie_back", "lie_front", "curl") else high > .55, f"{name} should end in {ends}, but the chest is at {high:.2f} of its height")
        if name in motion.SPEED:
            gone = (last["root"] - frames[0]["a"]["root"]).length
            check(abs(gone - how["metres"]) < .12, f"{name}: goes {gone:.2f} m and not {how['metres']} m")
        if word["kind"] == "attack":
            check(len(scene.hits) == 1, f"{name}: does not hit")
        if word["kind"] == "posture":  # the legs of an animal that lies or sits are folded below it, and never come out through the back
            high = max((row["a"]["knees"] - row["a"]["hips"].z) / back for row in frames)
            check(high < .10, f"{name}: a knee is {high:.2f} above the back")
    a = play([("a", "sit", .1, {}, None)], 2.4)[0][-1]["a"]
    check((a["chest"] - a["hips"]).z > .3 * back, "sit: the front is not higher than the back")

for text in problems[:60]:
    print("PROBLEM", text)
print(f"PLAYED {played} frames with {BODY}, {len(problems)} problems")
sys.exit(bool(problems))
