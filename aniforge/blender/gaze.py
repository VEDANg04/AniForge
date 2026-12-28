"""Where the eyes go. Plain Python, no Blender in here.

Real eyes jump, rest, and jump again. They arrive before the head, they go to whoever speaks, to the hand that does something and to what is
dangerous, and they leave a face again after a second or two. Eyes that only look straight ahead are what makes a 3D face look dead.

`plan` decides for a whole shot at what somebody looks and from which picture on. The renderer then turns every target into an angle, when the
heads and the hands are where they are drawn, so the eyes meet their target exactly.

A target is one of: ("face", who), ("hands", who), ("thing", who), ("spot", who, "head" or "chest" or "legs"), ("way", degrees to the left, degrees up), ("shut",).
"""

import math

JUMP = 2  # pictures that a jump of the eyes takes
LEAST = .42  # seconds that they rest at least
WIDE, HIGH = 38.0, 24.0  # degrees that eyes can turn aside, and up or down
FULL = 27.0  # degrees for which the iris goes as far as it may
WAYS = {"up": (0, 22), "down": (0, -22), "left": (34, 0), "right": (-34, 0), "forward": (0, 0), "camera": (0, 0), "around": (0, 0)}
AT_WORK = ("play", "work", "hammer", "stir", "eat", "drink", "admire", "pick_up", "put_down", "take", "give", "catch", "jump_catch", "lose", "kick_ball", "overhead_kick", "bat", "show", "throw")
SHUT = ("pray", "facepalm", "wipe_tears", "sniff")
DOWN = ("cry", "shiver", "sigh", "bow", "sink_down", "crawl", "curl_up", "pant", "stagger")
SHY, LOW = ("embarrassed", "holding_tears"), ("sad", "grief", "tired", "bored")  # who looks aside, and who looks down
RESTLESS = ("afraid", "terrified", "worried", "tense", "confused")  # their eyes jump more often
FIXED = ("cold", "furious", "angry", "shocked", "focused", "determined", "awe")  # and theirs hardly


def interest(me, moment, shot):
    """What somebody wants to see at a moment, without the small jumps in between: (target, how firmly from 0 to 1).

    moment: {"acts": {who: (move, wishes, seconds since it began, kind) or None}, "holds": {who: whether something is in the hands}, "speaker": who speaks now or None, "flying": who has lost a thing that is in the air, or None, "winks": everybody who winks and needs the other eye}.
    shot: {"others": the other people, the nearest first}."""
    others, mine, speaker = shot["others"], moment["acts"].get(me), moment["speaker"]
    other = others[0] if others else None
    if mine:
        move, how, since, kind = mine
        to = how.get("to")
        if move in ("look", "point", "reach", "turn", "shade_eyes") and to in WAYS and to not in ("forward",):
            if to == "around":
                return ("way", 34 * math.sin(2 * math.pi * .45 * since), 0), 1
            return ("way", *WAYS[to]), 1
        if moment["flying"] and kind in ("travel", "air", "object"):
            return ("thing", moment["flying"]), 1
        if (move in SHUT or move == "hug" and since > 1.0) and me not in moment.get("winks", ()):
            return ("shut",), 1
        if kind == "attack" and other:
            return ("spot", other, how.get("at") or "chest"), 1
        if move in AT_WORK:
            if move in ("give", "take", "show", "throw") and other and since > .9:
                return ("face", other), .8
            return ("thing" if moment["holds"].get(me) else "hands", me), .8
        if move in DOWN and to != "partner":
            return ("way", 0, -20), .8
        if move == "think":
            return ("way", 20, 14), .7
        if move == "listen":
            return ("way", 24, 2), .6
        if move in ("stretch", "celebrate", "fist_pump"):
            return ("way", 0, 12), .6
        if kind == "travel" and to != "partner":
            return ("way", 0, -3), .7
        if kind == "together" and other:
            return ("face", other), .7
        if kind in ("defence", "reaction") and other:
            return ("hands", other), 1
    if moment["flying"]:
        return ("thing", moment["flying"]), .9
    if speaker and speaker != me and speaker in others:
        return ("face", speaker), .8
    for one in others:  # whatever somebody else does with force draws the eyes
        does = moment["acts"].get(one)
        if does and does[2] > .18 and does[3] in ("attack", "air", "travel", "reaction", "together", "object"):
            return ("thing", one) if does[0] in AT_WORK and moment["holds"].get(one) else ("face", one), .7
    if other:
        return ("face", other), .45
    return ("way", 0, 0), .2


def plan(me, moments, shot, feels, fps, chance):
    """[(first picture, target)] for a whole shot, sorted. moments: one for each picture, see `interest`. feels(number): the word for what this person feels. chance: a random.Random of this person."""
    out, wanted, until, away = [], None, -1, False
    for number, moment in enumerate(moments):
        target, firm = interest(me, moment, shot)
        word, talks = feels(number), moment["speaker"] == me
        rests = (.5, 1.1) if word in RESTLESS else (.9, 2.4)  # seconds that they stay with what they want to see
        if target != wanted and not (target[0] == "way" and wanted and wanted[0] == "way" and target[1:] != wanted[1:] and firm == 1 and out and out[-1][1][0] == "way"):
            late = 0 if number == 0 or firm == 1 else round(chance.uniform(.04, .14) * fps)  # nobody looks up at the very same moment
            if number + late < len(moments):
                out.append((number + late, target))
            wanted, until, away = target, number + late + round(chance.uniform(*rests) * fps), False
            continue
        if target[0] == "way" and firm == 1:  # somebody who looks around: the eyes go along
            if out and number - out[-1][0] > LEAST * fps and target != out[-1][1]:
                out.append((number, target))
            wanted = target
            continue
        if number < until or firm >= 1 or word in FIXED and not away:
            continue
        if away:  # and back again
            out.append((number, target))
            until, away = number + round(chance.uniform(*rests) * fps), False
            continue
        side = chance.choice((-1, 1))
        if word in SHY:
            glance, long = ("way", side * chance.uniform(18, 32), -chance.uniform(10, 18)), chance.uniform(.9, 1.8)
        elif word in LOW:
            glance, long = ("way", side * chance.uniform(0, 12), -chance.uniform(14, 22)), chance.uniform(.9, 2.0)
        elif word in RESTLESS:
            glance, long = ("way", side * chance.uniform(14, 30), chance.uniform(-6, 6)), chance.uniform(LEAST, .7)
        elif talks:  # whoever looks for words looks away, and comes back with them
            glance, long = ("way", side * chance.uniform(12, 24), chance.uniform(2, 14)), chance.uniform(LEAST, .8)
        elif target[0] == "face":
            glance, long = ("way", side * chance.uniform(10, 22), chance.uniform(-10, 5)), chance.uniform(LEAST, .7)
        else:
            glance, long = ("way", side * chance.uniform(8, 26), chance.uniform(-7, 9)), chance.uniform(LEAST, 1.3)
        out.append((number, glance))
        until, away = number + math.ceil(long * fps), True
    return settled(out, round(LEAST * fps))


def settled(fixes, least):
    """Two jumps that come too soon after each other are one: the later one counts."""
    out = []
    for number, target in fixes:
        if out and number - out[-1][0] < least and out[-1][0] > 0:
            out.pop()
        if out and out[-1][1] == target:
            continue
        out.append((number, target))
    return out


def now(fixes, number):
    """(target, the one before it, how much of the jump is done from 0 to 1, pictures since it began, pictures that the eyes had rested before) in one picture."""
    at = max((n for n, (start, _) in enumerate(fixes) if start <= number), default=0)
    start, target = fixes[at]
    if at == 0:
        return target, target, 1.0, 999, 0
    return target, fixes[at - 1][1], min(1.0, (number - start + 1) / JUMP), number - start, start - fixes[at - 1][0]


def lid(since, rested, wide, start):
    """How far the eyes are shut while they jump: many people blink when they look at something else, but not at every glance. wide: degrees of the jump."""
    if wide < 17 or rested < 16 or (start * 7919) % 10 > 5:
        return 0.0
    return {0: .55, 1: 1.0, 2: .5}.get(since, 0.0)


def angles(way):
    """(degrees to the left, degrees up) of a direction seen from a head that looks along -Y, with X to its left and Z up."""
    x, y, z = way
    return math.degrees(math.atan2(x, -y)), math.degrees(math.atan2(z, math.hypot(x, y)))


def eyes(aside, up):
    """Where the iris is for two angles, each from -1 to 1. Behind the head there is nothing to see: the eyes go as far as they can."""
    held = lambda angle, most: most * math.tanh(angle / most)
    return max(-1.0, min(1.0, held(aside, WIDE) / FULL)), max(-1.0, min(1.0, held(up, HIGH) / 20.0))
