"""Original articulated parts. The result is plain, validated construction data."""

import math
import re

from . import formats

INK, BONE, GOLD = "#17223d", "#fff2cc", "#ffb637"


class Assembly:
    def __init__(self, pivot):
        self.bones, self.forms = [], []
        self.joint("core", "", pivot, "body")

    def joint(self, name, parent, pivot, motion):
        self.bones.append(dict(name=name, parent=parent, motion=motion, pivot=list(pivot)))

    def form(self, bone, colour, *points, shape="ellipsoid", finish="cel", mirror=""):
        self.forms.append(
            dict(
                bone=bone,
                mirror=mirror,
                colour=colour,
                shape=shape,
                finish=finish,
                points=[list(p) for p in points],
                triangles=[],
            )
        )

    def sweep(self, bone, colour, *points, **kwargs):
        self.form(bone, colour, *points, shape="sweep", **kwargs)

    def finish(self):
        plan = dict(bones=self.bones, forms=self.forms)
        errors = formats.check_build(plan)
        if errors:
            raise ValueError(errors[0])
        return {"type": "build", "plan": plan}


def requested_count(text):
    quantities = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    units = "|".join(quantities[1:10])
    count = re.search(
        r"\b(\d+|(?:" + "|".join(tens) + r")(?:[ -](?:" + units + r"))?|" + "|".join(quantities) + r")\s+"
        r"(?:(?:separate|orbiting|floating|blue|red|green|silver|gold|glowing|tiny|large|small|water) )*"
        r"(?:drops?|droplets?|rain\s*drops?|lights?|stars?|shards?|orbs?|particles?)\b",
        text.casefold(),
    )
    if not count:
        return None
    if count[1].isdecimal():
        return int(count[1])
    words = count[1].replace("-", " ").split()
    if words[0] in tens:
        return 10 * (2 + tens.index(words[0])) + (quantities.index(words[1]) if len(words) == 2 else 0)
    return quantities.index(words[0])


def orbit(text, rng, colour):
    # A camera target is not a skull. The empty space between components matters.
    requested = requested_count(text)
    n = requested if requested is not None else rng.choice([11, 13, 15])
    if not 3 <= n <= 22:
        raise ValueError(
            f"You requested {n} pieces. This rig supports 3 to 22 separate moving pieces. "
            "Edit the count only if you agree, or keep the brief and cancel."
        )
    a = Assembly((0, 0, 82))
    a.joint("focus", "core", (0, 0, 82), "focus")
    dark = "black hole" in text and "open" not in text
    if dark:
        a.form("core", "#100d21", (0, 0, 82), (34, 34, 34))
    for i in range(n):
        angle = i * math.tau / n
        x, y, z = 62 * math.cos(angle), 12 * math.sin(2 * angle), 82 + 62 * math.sin(angle)
        if dark:
            y, z = 52 * math.sin(angle), 82 + 13 * math.sin(angle)
        r = min(10, 112 / n) * rng.uniform(0.72, 1.05)
        name = f"piece_{i}"
        a.joint(name, "focus", (x, y, z), "disk" if dark else "orbit")
        if re.search(r"rain|water|tear|drop|flame", text):
            a.sweep(
                name,
                colour,
                (x, y, z - r, 0.4, 0.4),
                (x, y, z - 0.45 * r, r, r),
                (x, y, z + 0.28 * r, 0.86 * r, 0.86 * r),
                (x + r * 0.28, y, z + r * 1.8, 0.22, 0.22),
            )
        else:
            a.form(
                name,
                colour if i % 3 else GOLD,
                (x, y, z),
                (r, r, r),
                shape="box" if re.search("cube|shard|square", text) else "ellipsoid",
            )
        a.form(
            name,
            "#fff6d2" if dark else "#ccffff",
            (x - 0.23 * r, y - 0.85 * r, z + 0.1 * r),
            (0.31 * r, 0.21 * r, 0.44 * r),
            finish="light",
        )
    return a.finish()


def legs(a, colour, foot, width, hip, knee, ankle, radius):
    for side, sign in (("left", 1), ("right", -1)):
        x = width * sign
        thigh, shin, paw = side + "_thigh", side + "_shin", side + "_paw"
        a.joint(thigh, "core", (x, 0, hip), thigh)
        a.joint(shin, thigh, (x, -knee, hip * 0.54), shin)
        a.joint(paw, shin, (x, 0, ankle), paw)
        a.sweep(
            thigh,
            colour,
            (x, 0, hip + radius, radius * 0.5, radius * 0.5),
            (x, 0, hip, radius, radius),
            (x, -knee, hip * 0.54, radius * 0.52, radius * 0.52),
        )
        a.form(shin, foot, (x, -knee, hip * 0.54), (radius * 0.56,) * 3)
        a.sweep(
            shin,
            colour,
            (x, -knee, hip * 0.54, radius * 0.5, radius * 0.5),
            (x, 0, ankle, radius * 0.38, radius * 0.38),
        )
        a.form(paw, foot, (x, -ankle * 0.65, ankle * 0.63), (ankle * 1.12, ankle * 1.85, ankle * 0.63))


def theropod(rng, colour):
    a = Assembly((0, 0, 86))
    a.joint("skull", "core", (0, -62, 120), "head")
    a.joint("jaw", "skull", (0, -75, 116), "jaw")
    a.joint("tail", "core", (0, 28, 87), "tail")
    accent = rng.choice([GOLD, "#f47753", "#67ceb0"])
    a.form("core", colour, (0, -9, 91), (30, 54, 32))
    a.form("core", BONE, (0, -21, 78), (24, 41, 21))
    a.sweep("core", colour, (0, -22, 87, 27, 26), (0, -46, 99, 23, 22), (0, -66, 125, 19, 19))
    lift, sweep = rng.uniform(-15, 21), rng.uniform(-21, 21)
    a.sweep(
        "tail",
        colour,
        (0, 19, 89, 24, 24),
        (0, 57, 88, 19, 18),
        (sweep * 0.23, 103, 82, 10, 10),
        (sweep * 0.55, 135, 94 + lift * 0.5, 4, 4),
        (sweep, 155, 110 + lift, 0.6, 0.6),
    )
    a.form("skull", colour, (0, -80, 130), (24, 33, rng.uniform(24, 29)))
    a.form("skull", colour, (0, -105, 126), (20, 28, 16))
    a.form("jaw", INK, (0, -99, 112), (18, 31, 6))
    a.form("jaw", BONE, (0, -99, 108), (18, 31, 7))
    a.form("skull", INK, (13, -125, 130), (3, 4, 2), mirror="skull")
    a.form("skull", accent, (21, -90, 136), (4, 8, 7), mirror="skull", finish="eye")
    a.form("skull", INK, (24, -92, 136), (2, 3, 6), mirror="skull", finish="eye")
    a.form("skull", BONE, (25, -94, 138), (1.2, 1.5, 1.6), mirror="skull", finish="eye")
    a.sweep(
        "skull", colour, (23, -80, 145, 5, 5), (24, -93, 141, 4, 4), (18, -105, 137, 1, 1), mirror="skull"
    )
    for y in (-93, -102, -110, -118):
        a.sweep("skull", BONE, (16, y, 119, 3, 3), (16, y, 110, 0.3, 0.3), mirror="skull")
    for y, z in [(-48, 118), (-30, 121), (-10, 120), (12, 117), (28, 111)]:
        a.sweep("core", accent, (0, y, z - 4, 5, 8), (0, y + 6, z + rng.uniform(8, 17), 0.5, 0.5))
    for side, sign in (("left", 1), ("right", -1)):
        arm = side + "_arm"
        a.joint(arm, "core", (20 * sign, -39, 91), arm)
        a.sweep(
            arm, colour, (20 * sign, -39, 91, 7, 7), (29 * sign, -44, 74, 5, 5), (24 * sign, -58, 74, 2, 2)
        )
    legs(a, colour, INK, 22, 86, 25, 11, 19)
    for x in (15, 22, 29):
        a.sweep("left_paw", BONE, (x, -14, 6, 4, 4), (x, -31, 2, 0.55, 0.55), mirror="right_paw")
    return a.finish()


def vessel(text, rng, colour):
    # Select body, appendages and moving joints independently.
    a = Assembly((0, 0, 78))
    a.joint("focus", "core", (0, 0, 92), "focus")
    kettle = bool(re.search(r"teapot|kettle|tea pot", text))
    square = bool(re.search("box|cube|radio|clock|chest", text))
    radius = rng.uniform(39, 52)
    a.form("core", colour, (0, 0, 86), (radius, 38, 38), shape="box" if square else "ellipsoid")
    a.form("core", INK, (0, 0, 57), (32, 29, 9))
    if kettle or "spout" in text:
        a.sweep(
            "core", colour, (27, 0, 75, 18, 16), (57, 0, 81, 14, 13), (69, 0, 110, 9, 9), (82, 0, 124, 12, 11)
        )
        a.sweep("core", GOLD, (79, 0, 121, 12, 11), (82, 0, 124, 13, 12))
    if kettle or "handle" in text or "cup" in text:
        a.sweep(
            "core",
            GOLD,
            (-29, 0, 100, 6, 6),
            (-60, 0, 112, 6, 6),
            (-76, 0, 93, 6, 6),
            (-61, 0, 65, 6, 6),
            (-29, 0, 66, 6, 6),
        )
    if kettle or "lid" in text:
        a.joint("lid", "core", (0, 20, 116), "hinge")
        a.form("core", GOLD, (0, 20, 114), (9, 6, 7))
        a.form("lid", GOLD, (0, 0, 117), (31, 29, 4))
        a.form("lid", colour, (0, 0, 122), (24, 21, 8))
        a.form("lid", GOLD, (0, 0, 133), (8, 8, 7))
    if not re.search("faceless|no (?:eyes|face)", text):
        a.form("core", INK, (15, -36, 88), (6, 4, 10), mirror="core", finish="eye")
        a.form("core", BONE, (14, -40, 91), (2, 1, 3), mirror="core", finish="eye")
        a.sweep("core", INK, (-7, -37, 79, 1.4, 1.4), (0, -38, 76, 1.4, 1.4), (7, -37, 79, 1.4, 1.4))
    if "wing" in text:
        for side, sign in (("left", 1), ("right", -1)):
            name = side + "_wing"
            a.joint(name, "core", (sign * 35, 0, 90), name)
            for i in range(3):
                a.sweep(
                    name,
                    BONE,
                    (sign * 32, 0, 90, 5, 5),
                    (sign * 58, 0, 88 + 13 * i, 10, 5),
                    (sign * (77 + 6 * i), 0, 87 + 20 * i, 0.5, 0.5),
                )
    if re.search(r"walk|run|hopping|feet|legs|legged|teapot", text) and not re.search(
        r"no legs|legless|without legs", text
    ):
        legs(a, INK, GOLD, 18, 56, 15, 10, 8)
    return a.finish()
