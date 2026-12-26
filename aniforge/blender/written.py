"""Turns a film's own moves into motion. shared/motion.py says what a model may write, this file knows what a body needs.

Every beat becomes a pose of moves.py, and for creatures one of beasts.py. What the model does not think about is added here:
the weight goes over the standing foot, a leaning body balances, heels lift, a body in the air falls as things fall.
Plain Python, no Blender in here.
"""

import beasts
import moves
from motion import FEET, FLOOR, FORCES, HAND_PLACES, LIFTED, LIMBS, PARTNER, STANDING, THING, in_air

FADE = .22  # seconds in which a hand lets go of a place after a move


def _whole(angle):
    """The part of a rotation that can be seen: a full turn is none."""
    return (angle + 180) % 360 - 180


# Where the standing places are for somebody who lies: legs along the ground, or a knee up with the sole on the ground.
LYING = {"under": (.11, .03, 0), "forward": (.13, -.01, .42), "far_forward": (.13, .02, .14), "back": (.12, .02, .02), "far_back": (.13, .03, 0), "wide": (.34, .03, .02), "crossed": (-.04, .05, 0)}


def _toes(place, hips):
    """How far the foot points down."""
    if place in ("back", "far_back"):
        return 26 + 60 * max(0, .85 - hips)
    return {"kick_low": 40, "kick_middle": 38, "kick_high": 42, "kick_side": -12, "kick_back": 40, "straight_ahead": 34, "trailing": 46, "tucked": 34, "knee_up": 28, "hanging": 42}.get(place, 14 * max(0, .75 - hips))


def _knee(place, sign):
    if place == "wide":
        return (.75, 1, .12)
    if place == "kick_side":
        return (.7, .3, .9)
    if place == "crossed":
        return (.05, 1, .15)
    return (.18, 1, .55 if place in LIFTED else .15)


def person(beat):
    """One beat as a pose of a person."""
    left, right, high = beat["left_foot"], beat["right_foot"], beat["hips"]
    turned = abs(_whole(beat["roll_over"])) > 25
    flies = in_air(beat)
    feet = {**FEET, **LYING} if abs(_whole(beat["roll_over"])) > 55 and high < .4 else FEET
    x = y = 0.0
    standing = [(sign * FEET[place][0], FEET[place][1]) for sign, place in ((1, left), (-1, right)) if place in STANDING]
    if standing and not turned and not flies:
        # Over the feet, and the other way than the chest leans. On one foot almost exactly above it.
        share = .55 if len(standing) == 2 else .85
        x, y = (sum(foot[i] for foot in standing) / len(standing) * share for i in (0, 1))
        far = min(1, max(0, (high - .30) / .4))  # who kneels or sits does not need it
        y = y * far - .0030 * beat["lean"] * far
        x -= .0022 * beat["bend"] * far
        if high < .3:  # sitting: the feet are in front of the hips, not below them
            x = y = 0.0
    pose = moves.pose(
        turn=beat["spin"], pitch=beat["roll_over"], fwd=beat["forward"], side=beat["side"], lean=beat["lean"], bend=beat["bend"], twist=beat["twist"] * .75, hip_yaw=beat["twist"] * .35,
        nod=beat["lean"] * .35 - beat["look_up"], look=beat["look_side"] + beat["twist"] * .2, tilt=beat["bend"] * .3,
        lh=HAND_PLACES[beat["left_hand"]], rh=HAND_PLACES[beat["right_hand"]], lf=feet[left], rf=feet[right],
        lt=_toes(left, high), rt=_toes(right, high), lk=_knee(left, 1), rk=_knee(right, -1), ly=22 if left == "wide" else 0, ry=22 if right == "wide" else 0)
    if len(standing) == 1 and not turned and not flies:
        pose["hip_roll"] = 7 if right in LIFTED else -7  # the hip of the free leg comes up
    pose.update({"up": high - 1} if turned or flies else {"hips": (x, y, min(0, high - 1))})
    return pose


def creature(beat, body):
    """The same beat for a body on four legs, a bird, or one without legs. A hand is a front paw or a wing."""
    high, flies = beat["hips"], in_air(beat)
    pose = beasts.pose(turn=beat["spin"], pitch=beat["roll_over"], fwd=beat["forward"], side=beat["side"], lean=beat["lean"] * .55, bend=beat["bend"], twist=beat["twist"] * .5,
                       crane=beat["look_up"] * .7 - beat["lean"] * .3, nod=-beat["look_up"] * .6, look=beat["look_side"] + beat["twist"] * .3, tilt=beat["bend"] * .4, tail=10 + 14 * (high < .8), ears=.3)
    tipped = abs(_whole(beat["roll_over"]))
    lies = not flies and (high < .4 or tipped > 25 and high < .5)
    pose.update({"up": high - 1} if flies or tipped > 25 else {"hips": (0, 0, max(-.55, min(0, (high - 1) * .75)))})
    if lies:
        # A person tips over to lie down. An animal lets itself down on the belly, or rolls onto its side.
        side = 62 if _whole(beat["roll_over"]) < -25 else 0
        pose.update(pitch=beat["roll_over"] - _whole(beat["roll_over"]), up=0, hips=(0, 0, -.52), hip_roll=side, lean=0, crane=-14 if high < .3 else 4, nod=8)
    hands = {slot: HAND_PLACES[beat[name]] for slot, name in (("lh", "left_hand"), ("rh", "right_hand"))}
    if body == "four_legs":
        for slot, (out, ahead, up) in hands.items():
            lifted = up > -.60 and beat["left_hand" if slot == "lh" else "right_hand"] not in FLOOR
            pose[slot] = (out * .35, max(.1, ahead) * .75, (up + .95) * .55) if lifted else (0, ahead * .25, 0)
        if min(hands["lh"][2], hands["rh"][2]) > -.60:  # both front paws are up: it rears
            pose["lean"] -= 24
        pose["curl"] = .3 if max(v[1] for v in hands.values()) > .6 else 1
        if lies:
            pose.update(lh=(.05, .30, .02), rh=(.05, .34, .02), lean=0)
    else:
        wide = max(max(0, out) + max(0, up) * .5 for out, _, up in hands.values())
        pose["spread"], pose["flap"] = min(1, .08 + wide), 40 * max(-.6, min(1, (hands["lh"][2] + hands["rh"][2]) / 2 + .3))
        pose["wave"] = .5 if beat["forward"] else 0
    for slot, name in (("lf", "left_foot"), ("rf", "right_foot")):
        out, ahead, up = FEET[beat[name]]
        pose[slot] = (out * .2, ahead * (.45 if up else .30), up * .45)
    if lies:
        pose.update(lf=(.10, .22, .02), rf=(.10, .26, .02))
    return pose


def _flights(beats, poses):
    """(from, take-off, landing, until, height at both ends, highest point) of every stretch in the air."""
    found, n = [], 0
    while n < len(beats):
        if not in_air(beats[n]):
            n += 1
            continue
        first = n
        while n < len(beats) and in_air(beats[n]):
            n += 1
        before, after = beats[first - 1], beats[min(n, len(beats) - 1)]
        start = before["time"] + (beats[first]["time"] - before["time"]) * .30
        end = beats[n - 1]["time"] + (after["time"] - beats[n - 1]["time"]) * .72
        low, last = poses[first - 1]["up"], poses[min(n, len(beats) - 1)]["up"]
        top = max(max(pose["up"] for pose in poses[first:n]) - low, .06, last - low + .03)
        found.append((before["time"], start, end, after["time"], low, last, top))
    return found


def _entry(move, poses):
    beats, strike = move["beats"], move["strike"]
    contact = beats[strike["beat"]]["time"] if strike else None
    keys = []
    for n, (beat, pose) in enumerate(zip(beats, poses)):
        pose = dict(pose)
        if strike:  # the step to the target starts with the last beat before the blow
            pose["step"] = 1.0 if n >= strike["beat"] else .35 if n == strike["beat"] - 1 and n else 0.0
            pose["aim"] = 1.0 if n == strike["beat"] else 0.0
        keys.append((beat["time"], pose))
    end = beats[-1]
    entry = {"own": True, "seconds": end["time"], "keys": keys, "loop": move["loop"], "snaps": tuple(b["time"] for b in beats[1:] if b["speed"] == "snap"), "flights": _flights(beats, [pose for _, pose in keys]),
             "places": [(b["time"], b["left_hand"], b["right_hand"]) for b in beats], "low": [(b["time"], b["hips"]) for b in beats]}
    if not move["loop"] and (end["hips"] < .72 or abs(_whole(end["roll_over"])) > 30):
        entry["stay"] = True  # sitting, kneeling or lying is where it ends, until something else is asked
    for name in ("takes", "release"):
        if move[name] is not None:
            entry[name] = beats[move[name]]["time"]
    if strike:
        limb = LIMBS[strike["with"]]
        entry |= {"contact": contact, "limb": "rh" if limb == "thing" else limb, "with_thing": limb == "thing", "target": strike["at"], "stop": 2 if strike["force"] == "light" else 4, "reaction": FORCES[strike["force"]]}
    return entry


def learn(written):
    """Adds the film's own moves to the lists that everything else reads."""
    moves._track.cache_clear()
    for move in written:
        name = move["id"]
        moves.MOVES[name] = _entry(move, [person(beat) for beat in move["beats"]])
        if move["strike"] and name not in moves.ATTACKS:
            moves.ATTACKS.append(name)
        elif not move["strike"] and name in moves.ATTACKS:
            moves.ATTACKS.remove(name)
        for table in {id(t): t for t in beasts.REPERTOIRES.values()}.values():
            entry = _entry(move, [creature(beat, table.body) for beat in move["beats"]])
            if move["strike"] and move["strike"]["with"] == "thing":
                entry["limb"] = "jaw"  # that is where it has it
            elif move["strike"]:
                entry["limb"] = {"four_legs": {"rh": "rh", "lh": "lh"}.get(entry["limb"], "jaw"), "bird": "rf" if entry["limb"] in ("rf", "lf") else "jaw"}.get(table.body, "jaw" if entry["limb"] in ("rh", "lh") else "tail")
            table.MOVES[name] = entry
    beasts.Repertoire.track.cache_clear()


def reach_for(move, local):
    """{"lh": [(place, how much)], "rh": ...}: which places outside of the body the hands go to at this moment of an own move."""
    out = {}
    if "places" not in move:
        return out
    beats, end = move["places"], move["seconds"]
    for column, slot in ((1, "lh"), (2, "rh")):
        for n, beat in enumerate(beats):
            place = beat[column]
            if place not in FLOOR and place not in PARTNER and place not in THING:
                continue
            here = beat[0]
            if local <= here:
                before = beats[n - 1][0] if n else here - FADE
                much = moves.ease((local - before) / max(.01, here - before)) if local > before else 0.0
            else:
                after = beats[n + 1][0] if n + 1 < len(beats) else end + FADE
                much = 1 - moves.ease((local - here) / max(.01, after - here)) if local < after else 1.0 if n + 1 == len(beats) and move.get("stay") else 0.0
            if much > 0:
                out.setdefault(slot, []).append((place, much))
    return out


def in_flight(move, local):
    return any(start < local < end for _, start, end, *_ in move.get("flights", ()))


def lowness(move, local):
    """How much of the body has to rest on the ground at this moment: 0 for somebody who stands, 1 for somebody who sits or lies."""
    beats = move.get("low")
    if not beats:
        return 0.0
    high = beats[-1][1]
    for (a, one), (b, two) in zip(beats, beats[1:]):
        if local <= b:
            high = one + (two - one) * min(1, max(0, (local - a) / (b - a)))
            break
    return moves.ease((.55 - high) / .20)
