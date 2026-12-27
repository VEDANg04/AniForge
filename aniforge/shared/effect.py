"""Effects that are made for one film: what flies, falls, glows or bursts, described in words.

A model writes what it is (a petal, a spark, a flame, a music note), how it moves, where it comes from and which colours it has. The renderer
builds it from that. Nobody writes a number of a particle. The same words describe the air of a place, such as falling snow.

Standard library only, because Blender uses this file too.
"""

import re

SHAPES = {
    "flake": "a soft round dot: snow, ash, pollen", "petal": "it turns over while it flies", "leaf": "", "feather": "", "paper": "a sheet, a ticket, confetti",
    "spark": "a short bright streak", "ember": "a small glowing point, also a firefly", "star": "four points, it twinkles", "drop": "water, sweat, tears", "bubble": "a thin ring",
    "shard": "a splinter of stone, glass, ice or wood", "puff": "a round cloud of smoke, steam or dust", "flame": "a tongue of fire, in any colour", "bolt": "a jagged flash of lightning",
    "note": "a music note", "heart": "", "ring": "a circle that grows, a wave of sound or power", "ribbon": "a band of light that follows what moves",
}
MOVES = {
    "falls": "", "drifts": "flies past with the wind", "rises": "", "bursts": "flies apart once, from one point", "streams": "is left behind by what moves",
    "swirls": "circles round it", "hangs": "floats and glitters around it", "waves": "one after the other, outwards: only for ring",
}
AT = {
    "air": "everywhere in the picture", "ground": "low over the ground", "hands": "", "feet": "", "body": "", "head": "", "mouth": "", "eyes": "",
    "thing": "what somebody holds", "hit": "where a blow or a fall lands",
}
SIZES, AMOUNTS, SPEEDS = ("small", "normal", "large", "huge"), ("few", "some", "many"), ("slow", "normal", "fast")
COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
LONGEST = 160
FIELDS = {"name": None, "shape": tuple(SHAPES), "moves": tuple(MOVES), "at": tuple(AT), "colour": COLOUR, "second": COLOUR, "glows": bool, "size": SIZES, "amount": AMOUNTS, "speed": SPEEDS, "because": None}
MOST, MOST_AIR, MOST_SHOWN = 4, 2, 3  # kinds in a film, in the air of a place, and in one shot
AIRY = ("air", "ground")


def _fits(value, rule):
    if rule is None:
        return isinstance(value, str) and 0 < len(value.strip()) and len(value) <= LONGEST
    if rule is bool:
        return isinstance(value, bool)
    if isinstance(rule, tuple):
        return isinstance(value, str) and value in rule
    return isinstance(value, str) and bool(rule.fullmatch(value))


def check_effects(rows, what="Effects", most=MOST):
    """Plain sentences about everything that is wrong. An empty list means "fine"."""
    if not isinstance(rows, list) or len(rows) > most:
        return [f"{what} must be a list of at most {most}."]
    problems = []
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            problems.append(f"{what}: number {number} does not have the right fields.")
            continue
        problems += [f"{what}: check {name} of number {number}." for name, rule in FIELDS.items() if not _fits(row[name], rule)]
    return problems


def check_shown(rows, cast):
    """What one shot shows of them: [{"effect": its description, "who": a character or None, "start": seconds from the beginning of the shot}].
    It can have begun before the shot, if the film has cut to another place since then."""
    if not isinstance(rows, list) or len(rows) > MOST_SHOWN:
        return [f"a shot shows at most {MOST_SHOWN} effects of its own."]
    problems = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"effect", "who", "start"}:
            problems.append("an effect of its own does not have the right fields.")
            continue
        problems += check_effects([row["effect"]], "its own effects")
        if row["who"] is not None and (not isinstance(row["who"], str) or row["who"] not in cast):
            problems.append("an effect of its own belongs to nobody in this shot.")
        start = row["start"]
        if isinstance(start, bool) or not isinstance(start, (int, float)) or not -60 <= start <= 60:
            problems.append("an effect of its own begins outside of the shot.")
    return problems


def is_rain(row):
    """Rain has words of its own, in the place and in the shots. A model likes to describe it here once more."""
    return bool(re.search(r"\brain|drizzl|downpour", row["name"], re.I))


def settle(row):
    """Puts right what makes no sense together, so that the renderer knows how everything moves."""
    shape, moves, at = row["shape"], row["moves"], row["at"]
    if shape == "ring":  # a wave comes from somebody or something
        moves, at = "waves", "body" if at in AIRY else at
    elif shape == "ribbon":  # it follows what moves
        moves, at = "streams", at if at in ("hands", "feet", "thing", "body", "head") else "hands"
    elif moves == "waves":
        moves = "bursts"
    if at in AIRY and moves == "bursts":
        at = "hit"
    if at in AIRY and moves == "streams":
        moves = "drifts"
    if at == "hit" and moves != "waves":
        moves = "bursts"
    if shape == "bolt" and moves in ("falls", "drifts"):
        moves = "hangs"
    return {**row, "name": row["name"].strip()[:LONGEST], "because": row["because"].strip()[:LONGEST], "moves": moves, "at": at}


MOVING = {"falls": "falling", "drifts": "drifting past", "rises": "rising", "bursts": "bursting", "streams": "trailing behind", "swirls": "circling", "hangs": "floating", "waves": "in waves"}
PLACED = {"air": "in the air", "ground": "over the ground", "hands": "at the hands", "feet": "at the feet", "body": "around the body", "head": "around the head", "mouth": "from the mouth", "eyes": "from the eyes", "thing": "at the object", "hit": "where a blow lands"}


def sentence(row):
    """An effect in words, for the screens of the app and for the director."""
    return f"{row['name'].strip()}: {row['amount']}, {MOVING[row['moves']]}, {PLACED[row['at']]}" + (", glowing" if row["glows"] else "")
