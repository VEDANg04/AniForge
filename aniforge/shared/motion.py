"""A film's own moves: key poses in named places, written by a Sarvam model for this one film.

A move is only ever data. The model says where hands and feet are ("the right foot kicks high, the hips are low"), and the
renderer turns that into motion: balance, joints, contact with the ground, flight. Standard library only: the app, the tests
and Blender all import this.
"""

import re

# Where a hand can be: (outwards, forwards, up) from its shoulder, in arm lengths. "across" is the other side of the body.
HANDS = {
    "at_side": (.16, .05, -.93), "on_hip": (.10, .08, -.52), "belly": (-.22, .36, -.52), "chest": (-.14, .45, -.22), "chin": (-.12, .36, .02), "face": (-.24, .34, .22),
    "behind_head": (.22, -.10, .34), "forward": (-.05, .97, .0), "forward_low": (.0, .72, -.62), "forward_high": (-.02, .72, .62), "overhead": (.05, .10, .98),
    "side": (.96, .10, .02), "side_low": (.66, .08, -.68), "side_high": (.68, .10, .68), "back_low": (.18, -.62, -.66), "back_high": (.45, -.60, .45),
    "across_chest": (-.58, .42, -.12), "across_hip": (-.62, .34, -.55), "across_high": (-.55, .45, .50), "knee": (.02, .55, -.78),
}
# These are found while the film is drawn: the floor, the other person, or what this person holds.
FLOOR = {"ground_front": (.05, .60, -.80), "ground_side": (.55, .15, -.82), "ground_back": (.20, -.50, -.82)}
PARTNER = {"partner_hand": (-.05, .90, -.25), "partner_shoulder": (-.05, .92, .05), "partner_face": (-.05, .90, .25), "partner_chest": (-.10, .92, -.08), "partner_back": (-.25, .85, -.05)}
THING = {"thing": (-.20, .40, -.50), "thing_up": (-.20, .42, -.38), "thing_down": (-.20, .38, -.62), "thing_far": (.25, .52, -.25), "thing_farther": (.38, .52, -.15)}
HAND_PLACES = {**HANDS, **FLOOR, **PARTNER, **THING}
# Where a foot can be: (outwards, forwards, up) from the ground below the hips, in leg lengths.
STANDING = {"under": (.11, .02, 0), "forward": (.12, .34, 0), "far_forward": (.13, .66, 0), "back": (.13, -.32, 0), "far_back": (.14, -.64, 0), "wide": (.36, .02, 0), "crossed": (-.10, .10, 0)}
LIFTED = {"knee_up": (.10, .30, .58), "tucked": (.12, .26, .62), "kick_low": (.02, .85, .34), "kick_middle": (.0, .92, .92), "kick_high": (-.02, .74, 1.42), "kick_side": (.92, .10, .92),
          "kick_back": (.08, -.85, .75), "straight_ahead": (.10, .97, .92), "trailing": (.14, -.55, .42), "hanging": (.13, .02, .04)}
FEET = {**STANDING, **LIFTED}
SPEEDS = ("flow", "snap", "hold")
# lowest and highest of every number in a beat
LIMITS = {"time": (0, 6), "hips": (.05, 1.7), "forward": (-4, 5), "side": (-3, 3), "roll_over": (-760, 760), "spin": (-1100, 1100),
          "lean": (-60, 80), "bend": (-45, 45), "twist": (-80, 80), "look_up": (-50, 50), "look_side": (-70, 70)}
BEAT = ("time", "what", "speed", *list(LIMITS)[1:], "left_hand", "right_hand", "left_foot", "right_foot")
LIMBS = {"right_hand": "rh", "left_hand": "lh", "right_foot": "rf", "left_foot": "lf", "thing": "thing"}
TARGETS = ("head", "chest", "knee")
FORCES = {"light": "hit_light", "heavy": "hit_heavy", "throws": "thrown_back"}
BEATS = 3, 16
FASTEST = 9.0  # metres in each second: nobody runs or falls faster than this here
OWN = re.compile(r"own_[a-z0-9_]{1,27}")


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float("inf")


def in_air(beat):
    """Nothing carries the body in this beat: it is higher than it can stand, or both feet are up although it does not sit or lie."""
    return beat["hips"] > 1.04 or beat["left_foot"] in LIFTED and beat["right_foot"] in LIFTED and beat["hips"] > .45


def check_move(move):
    """Plain sentences about everything that is wrong. An empty list means "fine"."""
    if not isinstance(move, dict) or set(move) != {"id", "name", "beats", "loop", "strike", "takes", "release"}:
        return ["An own move needs id, name, beats, loop, strike, takes and release."]
    if not isinstance(move["id"], str) or not OWN.fullmatch(move["id"]):
        return ["The ID of an own move starts with own_ and has only lower-case letters, digits and _."]
    if not isinstance(move["name"], str) or not 1 <= len(move["name"].strip()) <= 80 or type(move["loop"]) is not bool:
        return [f"{move['id']}: give the move a short name, and say if it repeats."]
    beats = move["beats"]
    if not isinstance(beats, list) or not BEATS[0] <= len(beats) <= BEATS[1]:
        return [f"{move['id']}: use {BEATS[0]} to {BEATS[1]} beats."]
    problems = []
    for n, beat in enumerate(beats, 1):
        if not isinstance(beat, dict) or set(beat) != set(BEAT):
            return [f"{move['id']}, beat {n}: it must have exactly these fields: {', '.join(BEAT)}."]
        for name, (low, high) in LIMITS.items():
            if not _number(beat[name]) or not low <= beat[name] <= high:
                problems.append(f"{move['id']}, beat {n}: {name} must be {low} to {high}.")
        for name, places in (("left_hand", HAND_PLACES), ("right_hand", HAND_PLACES), ("left_foot", FEET), ("right_foot", FEET), ("speed", SPEEDS)):
            if not isinstance(beat[name], str) or beat[name] not in places:
                problems.append(f"{move['id']}, beat {n}: {name} {beat[name]!r} is not available. Use one of: {', '.join(places)}.")
        if not isinstance(beat["what"], str) or len(beat["what"]) > 160:
            problems.append(f"{move['id']}, beat {n}: say in a few words what happens.")
    if problems:
        return problems
    if beats[0]["time"] != 0:
        problems.append(f"{move['id']}: the first beat is at time 0.")
    for n, (a, b) in enumerate(zip(beats, beats[1:]), 2):
        long = b["time"] - a["time"]
        if long < .04:
            problems.append(f"{move['id']}, beat {n}: the times must rise by at least 0.05 seconds.")
        elif abs(b["forward"] - a["forward"]) / long > FASTEST or abs(b["side"] - a["side"]) / long > FASTEST:
            problems.append(f"{move['id']}, beat {n}: nobody gets that far in {long:.2f} seconds. Give it more time or less way.")
        elif abs(b["roll_over"] - a["roll_over"]) / long > 1500 or abs(b["spin"] - a["spin"]) / long > 1500:
            problems.append(f"{move['id']}, beat {n}: this turn is too fast. Give it more time.")
    if in_air(beats[0]) or in_air(beats[-1]):
        problems.append(f"{move['id']}: it must start and end on the ground, with one foot down, or sitting or lying.")
    if beats[-1]["time"] < .5:
        problems.append(f"{move['id']}: it needs at least half a second.")
    strike = move["strike"]
    if strike is not None:
        if (not isinstance(strike, dict) or set(strike) != {"beat", "with", "at", "force"} or type(strike["beat"]) is not int or not 1 <= strike["beat"] < len(beats)
                or strike["with"] not in LIMBS or strike["at"] not in TARGETS or strike["force"] not in FORCES):
            problems.append(f"{move['id']}: a strike needs the number of its beat, counted from 0 and not the first, and what hits where with which force.")
        elif beats[strike["beat"]]["time"] < .12:
            problems.append(f"{move['id']}: nobody can hit earlier than 0.12 seconds after the start.")
    for name, words in (("takes", "takes is the number of the beat in which the thing is picked up"), ("release", "release is the number of the beat in which the thing leaves the hand")):
        if move[name] is not None and (type(move[name]) is not int or not 0 < move[name] < len(beats)):
            problems.append(f"{move['id']}: {words}, or null.")
    if not problems and None not in (move["takes"], move["release"]) and move["takes"] >= move["release"]:
        problems.append(f"{move['id']}: a thing can only be let go after it was picked up.")
    return problems


def check_moves(moves):
    if not isinstance(moves, list) or len(moves) > 40:
        return ["Own moves must be a list of at most 40."]
    problems = [problem for move in moves for problem in check_move(move)]
    names = [move["id"] for move in moves if isinstance(move, dict) and isinstance(move.get("id"), str)]
    return problems + (["Two own moves have the same ID."] if len(set(names)) < len(names) else [])


def settle(move):
    """Small slips of a model are put right instead of paying for a second answer."""
    if not isinstance(move, dict) or not isinstance(move.get("beats"), list):
        return move
    beats = []
    for beat in move["beats"]:
        if not isinstance(beat, dict):
            return move
        beat = {name: beat.get(name) for name in BEAT}
        for name, (low, high) in LIMITS.items():
            if _number(beat[name]):
                beat[name] = round(min(high, max(low, beat[name])), 3)
        if isinstance(beat["what"], str):
            beat["what"] = beat["what"][:160]
        beats.append(beat)
    if not all(_number(b["time"]) for b in beats) or not beats:
        return {**move, "beats": beats}
    first = beats[0]["time"]
    for beat in beats:
        beat["time"] = round(beat["time"] - first, 3)
    kept, place = [beats[0]], {0: 0}
    for n, beat in enumerate(beats[1:], 1):  # two poses at the same moment: the later one counts
        if beat["time"] - kept[-1]["time"] < .04:
            kept[-1] = {**beat, "time": max(beat["time"], kept[-1]["time"]) if len(kept) > 1 else 0}
        else:
            kept.append(beat)
        place[n] = len(kept) - 1
    for end in (kept[0], kept[-1]):  # a move that starts in the middle of a run still has one foot on the ground
        if _number(end["hips"]) and end["left_foot"] in FEET and end["right_foot"] in FEET and in_air(end):
            end["hips"] = min(1, end["hips"])
            if end["left_foot"] in LIFTED and end["right_foot"] in LIFTED:
                end["left_foot" if FEET[end["left_foot"]][2] <= FEET[end["right_foot"]][2] else "right_foot"] = "under"
    last = kept[-1]
    if all(_number(last[name]) for name in ("hips", "roll_over")) and last["hips"] < .4 and abs((last["roll_over"] + 180) % 360 - 180) > 55:
        for foot, down in (("left_foot", "under"), ("right_foot", "forward")):  # who lies there does not keep the legs in the air
            if last[foot] in LIFTED:
                last[foot] = down
    strike = move.get("strike")
    if isinstance(strike, dict) and strike.get("beat") in place:
        strike = {**strike, "beat": place[strike["beat"]]}
    return {**move, "beats": kept, "strike": strike, **{name: place.get(move.get(name), move.get(name)) if move.get(name) is not None else None for name in ("takes", "release")}}


def about(move):
    """The entry that the catalogue would have for this move."""
    beats, strike = move["beats"], move["strike"]
    found = {"label": move["name"], "kind": "attack" if strike else "own", "seconds": beats[-1]["time"], "contact": None, "reaction": None}
    if any(beat[hand] in PARTNER for beat in beats for hand in ("left_hand", "right_hand")):
        found["partner"] = True  # it needs somebody to be touched
    if strike:
        found |= {"contact": beats[strike["beat"]]["time"], "reaction": FORCES[strike["force"]]}
    return found


def beats_schema(strikes=False, thing=False, partner=False, takes=False):
    """The fixed answer format for the model that writes one move. Places that make no sense here are not offered."""
    def number(low, high):
        return {"type": "number", "minimum": low, "maximum": high}

    def one_of(names):
        return {"type": "string", "enum": list(names)}

    def closed(properties):
        return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    hands = {**HANDS, **FLOOR, **(PARTNER if partner else {}), **(THING if thing else {})}
    beat = closed({"time": number(*LIMITS["time"]), "what": {"type": "string", "maxLength": 100}, "speed": one_of(SPEEDS), **{name: number(*LIMITS[name]) for name in list(LIMITS)[1:]},
                   "left_hand": one_of(hands), "right_hand": one_of(hands), "left_foot": one_of(FEET), "right_foot": one_of(FEET)})
    answer = {"beats": {"type": "array", "items": beat, "minItems": BEATS[0], "maxItems": BEATS[1]}}
    if strikes:
        answer |= {"hit_beat": {"type": "integer", "minimum": 1, "maximum": BEATS[1] - 1}, "hits_with": one_of([limb for limb in LIMBS if thing or limb != "thing"]),
                   "hits_at": one_of(TARGETS), "force": one_of(FORCES)}
    if thing:
        answer |= {"lets_go_beat": {"type": "integer", "minimum": -1, "maximum": BEATS[1] - 1}}
    if takes:
        answer |= {"takes_beat": {"type": "integer", "minimum": 1, "maximum": BEATS[1] - 1}}
    return closed(answer)
