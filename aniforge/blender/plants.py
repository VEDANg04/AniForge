"""Plants grow from a description: the form, the height, the leaf, the flower and their colours (shared/place.py says which words there are).

Nothing here knows a kind by its name. A mango tree, a cherry in blossom, a blue flower that does not exist and a palm are the same few rules with
other numbers. Every plant is one mesh of small leaves. How far each point moves in the wind is stored in it, and the graphics card does the rest.
"""

import math

import numpy as np

from kit import _corners, ball, blend, lathe, raw_mesh, rgb, tube

LEAVES = {  # half the width along the leaf, from its foot to its tip
    "blade": ((0, .5), (.45, .42), (1, .02)), "long": ((0, .15), (.4, .9), (1, .02)), "oval": ((0, .12), (.35, 1), (.72, .82), (1, .03)),
    "round": ((0, .3), (.3, 1), (.75, .95), (1, .3)), "heart": ((0, .75), (.22, 1), (.6, .7), (1, .02)), "needle": ((0, .5), (1, .1)),
    "lobed": ((0, .1), (.18, .85), (.34, .42), (.5, 1), (.66, .45), (.8, .62), (1, .03)), "feather": ((0, .2), (.3, .9), (.7, .8), (1, .05)),
}
WIDTH = {"blade": .07, "long": .16, "oval": .30, "round": .46, "heart": .42, "needle": .05, "lobed": .44, "feather": .24}
UP = np.array((0.0, 0.0, 1.0))


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Green:
    """Leaves, petals and stems on their way to one mesh: points, colours, the way they look for the light, and how much they move."""

    def __init__(self):
        self.parts, self.cores = [], []  # cores: (centre, radii, colour) of the dark middle of a crown, which nobody can look through and which throws the shadow

    def add(self, points, faces, colour, normals=None, sway=0.0, tones=None):
        """colour: one for all points or one each. normals: None for those of the form itself."""
        points = np.asarray(points, float)
        colour = np.asarray(colour, float)
        colour = np.broadcast_to(colour, (len(points), 4)).copy() if colour.ndim == 1 else colour.copy()
        if tones is not None:
            colour[:, :3] *= np.asarray(tones, float)[:, None]
        corners, starts, long = _corners(faces)
        if normals is None:
            a, b, c = points[corners[starts]], points[corners[starts + 1]], points[corners[starts + 2]]
            normals = np.zeros_like(points)
            np.add.at(normals, corners, np.repeat(np.cross(b - a, c - a), long, 0))
        self.parts.append((points, corners, long, colour, unit(np.broadcast_to(normals, points.shape)), np.broadcast_to(np.asarray(sway, float), (len(points),))))
        return self

    def stem(self, path, radii, colour, sides=6, sway=0.0, foot=.62):
        """A stalk or a trunk, darker at its foot."""
        points, faces = tube(path, radii, sides)
        rows = np.repeat(np.linspace(0, 1, len(path)), sides)
        sway = np.interp(rows, np.linspace(0, 1, len(path)), np.broadcast_to(sway, (len(path),))) if np.ndim(sway) else rows ** 1.5 * sway
        return self.add(points, faces, colour, sway=sway, tones=foot + (1 - foot) * np.minimum(1, rows * 2.2))

    def leaves(self, at, along, out, long, wide, colour, shape="oval", curl=.25, normals=None, sway=0.0, simple=False):
        """Many leaves at once. at: their feet, along: where they point, out: the upper side, long and wide: metres, curl: how far the tip hangs down."""
        at, n = np.asarray(at, float).reshape(-1, 3), len(np.asarray(at).reshape(-1, 3))
        along, out = unit(np.broadcast_to(along, (n, 3))), np.broadcast_to(out, (n, 3))
        across = unit(np.cross(along, out))
        out = unit(np.cross(across, along))
        long, wide = (np.broadcast_to(np.asarray(v, float), (n,))[:, None] for v in (long, wide))
        spots = LEAVES[shape]
        if simple:  # four points: a leaf of which nobody sees more than its size
            spots = ((0, 0), (.45, 1), (1, 0))
        rows = []
        for t, w in spots:
            middle = at + along * long * t - UP * long * curl * t * t + out * long * .10 * math.sin(math.pi * t)
            rows.append((middle, across * wide * w))
        colour = np.broadcast_to(np.asarray(colour, float), (n, 4))
        points, faces, tones, moves = [], [], [], []
        if simple:
            points = np.stack([rows[0][0], rows[1][0] + rows[1][1], rows[2][0], rows[1][0] - rows[1][1]], 1)
            faces = np.array([(0, 3, 2, 1)])
            tones, moves = np.array([.84, 1, 1.1, 1]), np.array([0, .5, 1, .5])
        else:
            points = np.stack([p for middle, side in rows for p in (middle + side, middle - side)], 1)
            faces = np.array([(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(rows) - 1)])
            tones = np.repeat([.78 + .34 * t for t, _ in spots], 2)
            moves = np.repeat([t for t, _ in spots], 2)
        size = points.shape[1]
        flat = (faces[None] + size * np.arange(n)[:, None, None]).reshape(-1, 4)
        shown = np.repeat(out if normals is None else np.broadcast_to(normals, (n, 3)), size, 0)
        own = np.broadcast_to(np.asarray(sway, float), (n,))
        return self.add(points.reshape(-1, 3), flat, np.repeat(colour, size, 0), shown, (own[:, None] + .10 * long * moves[None]).ravel(), np.tile(tones, n))

    def join(self, other, at=(0, 0, 0), turn=0.0, size=1.0):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        spin = np.array([(c, s, 0), (-s, c, 0), (0, 0, 1)])
        for points, corners, long, colour, normals, sway in other.parts:
            self.parts.append((points @ spin * size + np.asarray(at, float), corners, long, colour, normals @ spin, sway * size))
        self.cores += [(np.asarray(c) @ spin * size + np.asarray(at, float), np.asarray(r) * size, colour) for c, r, colour in other.cores]
        return self

    def arrays(self):
        """Everything as one set of arrays, to be copied many times over a field."""
        first, corners = 0, []
        for part in self.parts:
            corners.append(part[1] + first)
            first += len(part[0])
        return {"points": np.concatenate([p[0] for p in self.parts]), "corners": np.concatenate(corners), "long": np.concatenate([p[2] for p in self.parts]),
                "colour": np.concatenate([p[3] for p in self.parts]), "normals": np.concatenate([p[4] for p in self.parts]), "sway": np.concatenate([p[5] for p in self.parts])}

    def mesh(self, name, material):
        return green_mesh(name, self.arrays(), material)


def green_mesh(name, a, material):
    mesh = raw_mesh(name, a["points"], a["corners"], a["long"], np.ones(len(a["long"]), bool))
    mesh.attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", a["colour"].astype(np.float32).ravel())
    mesh.attributes.new("sway", "FLOAT", "POINT").data.foreach_set("value", a["sway"].astype(np.float32))
    mesh.attributes.new("way", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", a["normals"].astype(np.float32).ravel())
    mesh.materials.append(material)
    return mesh


def _ways(rng, n, up=(-1, 1)):
    """Directions all round. up: between which heights."""
    z, a = rng.uniform(*up, n), rng.uniform(0, 2 * math.pi, n)
    flat = np.sqrt(np.maximum(0, 1 - z * z))
    return np.stack([flat * np.cos(a), flat * np.sin(a), z], 1)


def _tones(rng, plan, n, light=None):
    """The colour of every leaf: the two colours of the plant, some lighter and some darker. light: 0 (deep inside) to 1 (outside and above)."""
    one, two = rgb(plan["leaf_colour"]), rgb(plan.get("leaf_second") or plan["leaf_colour"])
    much = np.where(rng.random(n) < .24, rng.uniform(.6, 1, n), rng.uniform(0, .22, n))[:, None]
    colour = one * (1 - much) + two * much
    level = rng.uniform(.86, 1.10, n) if light is None else (.62 + .56 * np.asarray(light)) * rng.uniform(.90, 1.10, n)
    colour[:, :3] *= level[:, None]
    colour[:, 3] = 0
    return colour


def _snow(plan, colour, normals, rng):
    """Snow lies on what looks upwards."""
    much = plan.get("snow", 0)
    if much:
        white = (normals[:, 2] > 1 - 1.5 * much) & (rng.random(len(colour)) < .55 + .45 * much)
        colour[white, :3] = rgb("#eef4ff")[:3] * rng.uniform(.86, 1.0, (int(white.sum()), 1))
    return colour


# --- flowers ---

def flower(green, at, way, size, plan, rng, sway=0.0, simple=False):
    """One flower at the end of a stalk. size: its radius in metres."""
    kind, colour = plan["flower"], rgb(plan["flower_colour"])
    heart = rgb(plan.get("heart_colour") or "#e8b830")
    at, way = np.asarray(at, float), unit(way)
    side = unit(np.cross(way, (1, .2, .1) if abs(way[0]) < .8 else (0, 1, .1)))
    front = np.cross(way, side)

    def ring(n, lift, long, wide, shape, curl, tone=1.0, spin=0.0):
        a = np.linspace(0, 2 * np.pi, n, endpoint=False) + spin
        out = np.outer(np.cos(a), side) + np.outer(np.sin(a), front)
        paint = np.tile(colour, (n, 1))
        paint[:, :3] *= (tone * rng.uniform(.93, 1.07, n))[:, None]
        green.leaves(np.tile(at, (n, 1)), out * math.cos(lift) + way * math.sin(lift), way * math.cos(lift) - out * math.sin(lift), long, wide, paint, shape, curl, sway=sway, simple=simple, normals=unit(way * .75 + out * .35 + UP * .3))
    if kind in ("daisy", "star"):
        n = 5 if kind == "star" else 9 if simple else 13
        ring(n, .28, size, size * (.34 if kind == "star" else .17), "long" if kind == "star" else "oval", .06)
        green.add(*ball(at + way * size * .06, (size * .26, size * .26, size * .16), 6, 4), heart, sway=sway, normals=way)
    elif kind == "cup":
        ring(3, 1.12, size * 1.25, size * .52, "oval", 0, .9)
        ring(3, 1.22, size * 1.3, size * .50, "oval", 0, 1.05, math.pi / 3)
    elif kind == "lotus":
        for n, lift, tone in ((8, .35, .86), (7, .75, .97), (5, 1.15, 1.08)):
            ring(n, lift, size, size * .26, "long", -.05, tone, lift)
        green.add(*ball(at + way * size * .15, size * .16, 6, 4), heart, sway=sway, normals=way)
    elif kind == "bell":
        ring(5, -1.15, size * 1.2, size * .44, "round", -.12)
    elif kind == "ball":
        n = 10 if simple else 26
        ways = unit(_ways(rng, n, (-.5, 1)) @ np.stack([side, front, way]))
        paint = np.tile(colour, (n, 1))
        paint[:, :3] *= rng.uniform(.74, 1.12, (n, 1))
        green.leaves(at + ways * size * .25, ways, way, size * .8, size * .34, paint, "round", .0, sway=sway, simple=simple, normals=unit(ways + UP * .4))
    elif kind == "umbrella":
        n = 7 if simple else 16
        a, r = rng.uniform(0, 6.28, n), np.sqrt(rng.random(n)) * size
        spots = at + np.outer(np.cos(a) * r, side) + np.outer(np.sin(a) * r, front) + np.outer(-(r / size) ** 2 * size * .3, way)
        green.leaves(spots, unit(_ways(rng, n, (.1, .5))), way, size * .5, size * .22, np.tile(colour, (n, 1)), "round", .1, sway=sway, simple=True, normals=way)


def spike(green, foot, top, size, plan, rng, sway=0.0, n=26, simple=False):
    """Many small flowers or grains along the upper part of a stalk, as with lavender, foxglove, wheat or reed."""
    foot, top = np.asarray(foot, float), np.asarray(top, float)
    t = np.linspace(0, 1, n)
    a = t * n * 2.4
    out = np.stack([np.cos(a), np.sin(a), np.full(n, .55)], 1)
    paint = np.tile(rgb(plan["flower_colour"]), (n, 1))
    paint[:, :3] *= (.78 + .34 * t)[:, None] * rng.uniform(.9, 1.1, (n, 1))
    wide = size * (1 - .72 * t)
    green.leaves(foot + np.outer(t, top - foot), out, UP, wide, wide * .42, paint, "oval", .05, sway=sway, simple=simple, normals=unit(out + UP * .2))


# --- the forms of plants. All return a Green that stands on z=0 ---

def _crown(green, plan, rng, centres, radii, n, size, sway, simple):
    """Leaves on the outside of several balls that make up a crown. Each looks for the light like the crown, so it seems soft and full."""
    centres, radii = np.asarray(centres, float), np.asarray(radii, float)
    green.cores += [(c, r * .80, blend(plan["leaf_colour"], plan["flower_colour"] if plan.get("flower", "none") != "none" else plan["leaf_colour"], .5) * (.34, .38, .42, 0)) for c, r in zip(centres, radii)]
    middle, share = centres.mean(0), radii[:, 0] * radii[:, 2]
    which = rng.choice(len(centres), n, p=share / share.sum())
    ways = _ways(rng, n, (-.62, 1))
    spots = centres[which] + ways * radii[which] * (rng.uniform(.62, 1.0, n) ** .6)[:, None]
    inside = np.min([np.linalg.norm((spots - c) / r, axis=1) for c, r in zip(centres, radii)], 0) < .60
    spots, ways, which = spots[~inside], ways[~inside], which[~inside]
    n = len(spots)
    whole = unit((spots - middle) / np.maximum(np.ptp(centres, 0) / 2 + radii.max(0), 1e-6))
    normals = unit(.75 * ways + .55 * whole + UP * .18)
    low, high = spots[:, 2].min(), spots[:, 2].max()
    light = np.clip(.30 + .45 * (spots[:, 2] - low) / max(high - low, 1e-6) + .28 * ways[:, 2], 0, 1)
    colour = _snow(plan, _tones(rng, plan, n, light), normals, rng)
    along = unit(np.cross(normals, _ways(rng, n)) + normals * .25 - UP * .25)
    long = size * rng.uniform(.75, 1.25, n)
    wide = {"needle": .30, "blade": .22, "long": .26}.get(plan["leaf"], .44)
    green.leaves(spots - along * long[:, None] * .5, along, normals, long, long * wide, colour, "oval" if plan["leaf"] not in LEAVES or plan["leaf"] == "needle" else plan["leaf"], .12, normals, sway * (spots[:, 2] / max(high, .1)) ** 1.5, simple)
    if plan.get("flower", "none") != "none":  # blossom or fruit among the leaves
        m = int(n * (.20 + .55 * plan.get("fullness", .5)))
        chosen = rng.choice(n, m, replace=m > n)
        paint = np.tile(rgb(plan["flower_colour"]), (m, 1))
        paint[:, :3] *= (rng.uniform(.84, 1.08, m) * (.80 + .26 * light[chosen]))[:, None]
        at, out = spots[chosen] + normals[chosen] * size * .22, normals[chosen]
        turn = unit(np.cross(out, _ways(rng, m)))
        petal = size * .52
        for k in range(1 if simple else 2):
            green.leaves(at - turn * petal * .5, turn, out, petal, petal * .42, paint, "round", 0, out, sway * (at[:, 2] / max(high, .1)) ** 1.5, True)
            turn = np.cross(turn, out)
    return green


def tree(plan, rng, detail=1.0):
    """A tree with a trunk, branches and a crown of leaves. Its shape: broad, round, tall, umbrella or weeping."""
    green, high, shape = Green(), plan["height"], plan.get("shape", "round")
    bark = rgb(plan.get("stem_colour") or "#6b4a33")
    bare = {"broad": .30, "round": .30, "tall": .16, "umbrella": .58, "weeping": .34}[shape]
    spread = {"broad": .60, "round": .40, "tall": .20, "umbrella": .66, "weeping": .46}[shape] * high * rng.uniform(.92, 1.08)
    thick = .028 * high + .03
    lean = rng.normal(size=2) * .035 * high
    fork = np.array([*lean, high * (bare + .10)])
    path = np.array([(0, 0, -.05), (lean[0] * .1, lean[1] * .1, fork[2] * .35), (lean[0] * .6, lean[1] * .5, fork[2] * .7), tuple(fork)])
    green.stem(path, [thick * 1.75, thick * 1.02, thick * .86, thick * .72], bark, 9, .0)
    for a in rng.uniform(0, 6.28, 5):  # roots
        green.stem([(math.cos(a) * thick * .6, math.sin(a) * thick * .6, thick * 1.5), (math.cos(a) * thick * 2.1, math.sin(a) * thick * 2.1, .03), (math.cos(a) * thick * 3.4, math.sin(a) * thick * 3.4, -.04)], [thick * .55, thick * .36, thick * .12], bark, 6, 0, .9)
    n = {"tall": 9, "umbrella": 10}.get(shape, 8)
    centres, radii = [], []
    for k in range(n):
        a = 2.4 * k + rng.uniform(-.3, .3)
        if shape == "tall":
            z, r = high * (bare + .10 + (.82 - bare) * k / (n - 1)), spread * (.55 - .32 * k / n)
        elif shape == "umbrella":
            z, r = high * rng.uniform(.80, .90), spread * (0 if k == 0 else rng.uniform(.45, .80))
        else:
            z, r = high * (.52 + .32 * ((k * .618) % 1)), spread * (0 if k == 0 else rng.uniform(.42, .68))
            z = high * .80 if k == 0 else z
        c = np.array([lean[0] + math.cos(a) * r, lean[1] + math.sin(a) * r, z])
        big = spread * {"tall": .62 - .30 * k / n, "umbrella": .42}.get(shape, rng.uniform(.46, .60))
        flat = {"umbrella": .34, "tall": 1.25}.get(shape, .80)
        centres.append(c), radii.append((big, big, big * flat))
        way = c - fork
        bow = fork + way * .5 + np.array([0, 0, -.06 * high if shape != "umbrella" else .02 * high])
        green.stem([fork - np.array([0, 0, thick]), bow, c], [thick * .52, thick * .30, thick * .10], bark, 6, [0, .01, .02], .85)
    leaf = plan.get("leaf_size") or .030 * high + .07
    dense = plan.get("fullness", .7)
    if plan["leaf"] != "none":
        _crown(green, plan, rng, centres, radii, int(2300 * detail * (.35 + .85 * dense)), leaf * 1.45, .055 * high ** .5, detail < 1.4)
    else:  # a bare tree shows its twigs
        for c in centres:
            for _ in range(6):
                begin = fork + (c - fork) * rng.uniform(.55, 1.0)
                way = unit((c - fork) / np.linalg.norm(c - fork) + rng.normal(size=3) * .55 + (UP * .35 if shape != "weeping" else -UP * .5)) * spread * rng.uniform(.30, .62)
                green.stem([begin, begin + way * .5 + rng.normal(size=3) * .05 * spread, begin + way], [thick * .13, thick * .08, .004], bark, 4, [0, .01, .03], .85)
    if shape == "weeping" and plan["leaf"] != "none":
        m = int(70 * detail)
        a, r = rng.uniform(0, 6.28, m), spread * rng.uniform(.55, 1.05, m)
        top = np.stack([lean[0] + np.cos(a) * r, lean[1] + np.sin(a) * r, high * rng.uniform(.55, .80, m)], 1)
        for spot in top:
            long = spot[2] * rng.uniform(.45, .82)
            k = np.linspace(0, 1, 9)
            strand = spot + np.stack([math.copysign(.10, spot[0]) * k, 0 * k, -k * long], 1)
            colour = _tones(rng, plan, 9, .5 + .5 * k)
            green.leaves(strand, np.stack([rng.uniform(-.4, .4, 9), rng.uniform(-.4, .4, 9), np.full(9, -1)], 1), unit(spot - np.array([0, 0, spot[2]])) + UP * .3, long / 6, long / 34, colour, "long", .0, unit([spot[0], spot[1], .5 * high]), .03 + .16 * k, False)
    return green


def conifer(plan, rng, detail=1.0):
    """A tree of tiers: fir, spruce, cypress."""
    green, high = Green(), plan["height"]
    slim = {"tall": .16, "broad": .36}.get(plan.get("shape"), .27)
    green.stem([(0, 0, -.05), (0, 0, high * .5), (0, 0, high * .97)], [.030 * high, .018 * high, .004], rgb(plan.get("stem_colour") or "#5a4130"), 8, .03)
    tiers = max(7, int(11 * min(1.3, .7 + .3 * detail)))
    for k in range(tiers):
        t = k / (tiers - 1)
        z, r = high * (.13 + .85 * t ** .88), high * slim * (1 - t) ** .80 + .012 * high
        n = max(7, int((26 - 15 * t) * (.55 + .45 * detail)))
        a = np.linspace(0, 6.28, n, endpoint=False) + k * 1.3 + rng.uniform(-.10, .10, n)
        out = np.stack([np.cos(a), np.sin(a), np.zeros(n)], 1)
        for tone, lift, share in ((.62, .30, .94), (1.0, .0, 1.0)):  # a dark layer below, a light one above
            far = r * share * rng.uniform(.84, 1.12, n)
            normals = unit(out + UP * .85)
            colour = _tones(rng, plan, n, np.full(n, .30 + .55 * t if tone == 1 else .05))
            colour = _snow(plan, colour, unit(out * .3 + UP), rng) if tone == 1 else colour
            green.leaves(np.tile((0, 0, z - lift * high / tiers * .55), (n, 1)) + out * .02, out - UP * .30, UP, far, far * .30 + .02 * high, colour, "lobed", .28, normals, .012 * high * t, False)
    return green


def palm(plan, rng, detail=1.0):
    green, high = Green(), plan["height"]
    lean = rng.uniform(-.16, .16, 2) * high
    t = np.linspace(0, 1, 9)
    path = np.stack([lean[0] * t ** 2, lean[1] * t ** 2, high * .86 * t], 1)
    thick = .017 * high + .05
    green.stem(path, thick * (1.35 - .55 * t + .04 * np.cos(np.arange(9) * np.pi)), rgb(plan.get("stem_colour") or "#8d7355"), 9, .10 * t ** 2, .75)
    top, n = path[-1], int(11 + 5 * plan.get("fullness", .6))
    for k in range(n):
        a, lift = 2.4 * k, 1.05 - 1.35 * k / n
        long = high * .44 * rng.uniform(.85, 1.1) if high > 2.5 else high * .7
        out = np.array([math.cos(a), math.sin(a), 0])
        s = np.linspace(0, 1, 11)
        rib = top + np.outer(s * long * (math.cos(lift) * .5 + .5), out) + np.outer(long * (math.sin(lift) * s * .8 - .78 * s ** 2.1), UP)
        green.stem(rib, .012 * long * (1 - .85 * s) + .003, blend(plan["leaf_colour"], "#b8a860", .4), 4, .10 + .22 * s ** 1.5, 1)
        m = int(17 * (.6 + .4 * detail))
        u = np.linspace(.12, .99, m)
        spots = np.stack([np.interp(u, s, rib[:, i]) for i in range(3)], 1)
        ways = np.stack([np.interp(u, s, np.gradient(rib[:, i])) for i in range(3)], 1)
        ways, across = unit(ways), unit(np.cross(unit(ways), UP))
        for side in (-1, 1):
            length = long * .30 * np.sin(np.pi * (.14 + .80 * u)) + .02
            colour = _tones(rng, plan, m, .45 + .5 * np.full(m, .5 + .5 * math.sin(lift)))
            green.leaves(spots, ways * .62 + side * across - UP * .18, UP, length, length * .085 + .006, colour, "long", .34, unit(UP * .8 + out * .4 + side * across * .3), .10 + .22 * u ** 1.5, detail < .8)
    if plan.get("flower", "none") != "none":  # coconuts or dates
        for k in range(6):
            green.add(*ball(top + np.array([math.cos(k) * thick * 1.6, math.sin(k) * thick * 1.6, -thick * 1.2]), thick * 1.05, 8, 6), rgb(plan["flower_colour"]), sway=.10)
    return green


def bush(plan, rng, detail=1.0):
    green, high = Green(), plan["height"]
    wide = {"tall": .34, "broad": .95}.get(plan.get("shape"), .60) * high
    n = 6
    centres = [(math.cos(2.4 * k) * wide * .55 * (k > 0), math.sin(2.4 * k) * wide * .55 * (k > 0), high * (.60 if k == 0 else rng.uniform(.34, .50))) for k in range(n)]
    radii = [(wide * rng.uniform(.46, .60),) * 2 + (high * rng.uniform(.34, .42),) for _ in range(n)]
    for c in centres:
        green.stem([(c[0] * .1, c[1] * .1, 0), tuple(c)], [.018 * high + .006, .004], rgb(plan.get("stem_colour") or "#5b4632"), 5, [0, .02])
    if plan["leaf"] != "none":
        _crown(green, plan, rng, centres, radii, int(900 * detail * (.4 + .8 * plan.get("fullness", .7))), plan.get("leaf_size") or .055 * high + .075, .035, detail < 1.4)
    return green


def bamboo(plan, rng, detail=1.0):
    green, high = Green(), plan["height"]
    for k in range(5):
        a, r = 2.4 * k, .10 + .13 * math.sqrt(k) * high ** .3
        foot, tall = np.array([math.cos(a) * r, math.sin(a) * r, 0]), high * rng.uniform(.78, 1.06)
        lean = rng.uniform(-.10, .10, 2) * tall
        t = np.linspace(0, 1, 13)
        path = foot + np.stack([lean[0] * t ** 2, lean[1] * t ** 2, tall * t], 1)
        thick = .0065 * high + .012
        green.stem(path, thick * (1 - .72 * t) + .003, rgb(plan.get("stem_colour") or "#7fa050"), 7, .16 * t ** 2, .85)
        for j in range(1, 12):
            green.add(*lathe([(thick * (1.18 - .72 * t[j]), -.006), (thick * (1.22 - .72 * t[j]), .008)], 7, path[j]), blend(plan.get("stem_colour") or "#7fa050", "#e8e4b0", .45), sway=.16 * t[j] ** 2)
        for j in range(5, 13):
            m = int(9 * (.6 + .4 * detail))
            ways = _ways(rng, m, (-.35, .45))
            green.leaves(path[j] + ways * rng.uniform(.05, .28, m)[:, None] * high ** .5 * .5, ways - UP * .25, UP, .10 + .05 * high ** .5, .013 + .003 * high ** .5, _tones(rng, plan, m, np.full(m, t[j])), "long", .35, unit(ways * .5 + UP * .7), .16 * t[j] ** 2, detail < .8)
    return green


def grass(plan, rng, detail=1.0):
    """A tuft of blades: grass, reed, corn, wheat. A flower of the kind `spike` becomes the ears."""
    green, high = Green(), plan["height"]
    n = int((9 + 13 * plan.get("fullness", .6)) * (.6 + .4 * detail))
    a, far = rng.uniform(0, 6.28, n), np.sqrt(rng.random(n)) * (.05 + .16 * high)
    foot = np.stack([np.cos(a) * far, np.sin(a) * far, np.zeros(n)], 1)
    tall, lean = high * rng.uniform(.62, 1.05, n), rng.uniform(.10, .55, n)
    out = np.stack([np.cos(a), np.sin(a), np.zeros(n)], 1)
    wide = {"long": .034, "round": .06}.get(plan["leaf"], .021) * high ** .7 + .0025
    colour = _tones(rng, plan, n)
    t = np.array([0, .4, .75, 1.0])
    across = np.stack([-np.sin(a + 1.3), np.cos(a + 1.3), np.zeros(n)], 1)
    points = np.stack([p for s, w in zip(t, (1, .9, .55, .04)) for mid in [foot + out * (tall * lean * s ** 2)[:, None] + UP * (tall * s * (1 - .18 * lean * s))[:, None]] for p in (mid + across * wide * w, mid - across * wide * w)], 1)
    faces = np.array([(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6)])
    flat = (faces[None] + 8 * np.arange(n)[:, None, None]).reshape(-1, 4)
    green.add(points.reshape(-1, 3), flat, np.repeat(colour, 8, 0), unit(UP + .22 * np.repeat(out, 8, 0)), np.tile(np.repeat(t ** 2, 2), n) * .22 * high, np.tile(np.repeat((.50, .82, 1.06, 1.22), 2), n))
    if plan.get("flower", "none") != "none":
        for k in range(max(1, int(3 * plan.get("fullness", .6) + .5))):
            top = foot[k] + out[k] * tall[k] * .16 + UP * high * rng.uniform(.98, 1.18)
            green.stem([foot[k], (foot[k] + top) / 2 + out[k] * .01, top], [.0035 + .002 * high] * 2 + [.002], blend(plan["leaf_colour"], "#c8b878", .35), 4, .22 * high)
            if plan["flower"] == "spike":
                spike(green, top - UP * high * .26, top + UP * .02, .05 * high ** .6 + .012, plan, rng, .22 * high, int(9 + 12 * detail), detail < 1.2)
            else:
                flower(green, top, out[k] * .3 + UP, .045 * high ** .5 + .012, plan, rng, .22 * high, detail < 1.2)
    return green


def herb(plan, rng, detail=1.0):
    """A plant with a stalk, some leaves and a flower: tulip, sunflower, daisy, lavender, foxglove."""
    green, high = Green(), plan["height"]
    stalks = 1 if high > .9 else 1 + int(3 * plan.get("fullness", .5))
    for k in range(stalks):
        a = rng.uniform(0, 6.28)
        foot = np.array([math.cos(a), math.sin(a), 0]) * (.05 * k * high ** .5)
        lean, tall = rng.uniform(-.14, .14, 2) * high, high * rng.uniform(.80, 1.08)
        path = np.array([foot, foot + (lean[0] * .3, lean[1] * .3, tall * .5), foot + (lean[0], lean[1], tall)])
        green.stem(path, [.007 * high ** .6 + .002, .006 * high ** .6 + .0015, .004 * high ** .6 + .0015], rgb(plan.get("stem_colour") or plan["leaf_colour"]), 5, .16 * high, .7)
        if plan["leaf"] != "none":
            m = 3 + int(5 * plan.get("fullness", .5) * (1.6 if high > .9 else 1))
            u, b = np.linspace(.04, .74, m), 2.4 * np.arange(m) + a
            spots = np.stack([np.interp(u, (0, .5, 1), path[:, i]) for i in range(3)], 1)
            out = np.stack([np.cos(b), np.sin(b), np.full(m, .55)], 1)
            long = (.34 * high ** .8 * (1 - .45 * u)) * rng.uniform(.85, 1.15, m)
            green.leaves(spots, out, UP, long, long * WIDTH.get(plan["leaf"], .3) * .62, _tones(rng, plan, m, .35 + .5 * u), plan["leaf"], .32, unit(UP * .8 + out * .4), .16 * high * u ** 1.5, detail < .7)
        way = np.array([lean[0] * .8 + rng.uniform(-.3, .3), lean[1] * .8 - .62, .78])  # flowers look at the audience a little
        if plan.get("flower") == "spike":
            spike(green, path[1] + (path[2] - path[1]) * .25, path[2] + UP * .02, .075 * high ** .6, plan, rng, .16 * high, int(14 + 16 * detail), detail < 1.2)
        elif plan.get("flower", "none") != "none":
            flower(green, path[2], way, (plan.get("flower_size") or .10 * high ** .55 + .016), plan, rng, .16 * high, detail < .7)
    return green


def fern(plan, rng, detail=1.0):
    green, high = Green(), plan["height"]
    n = int(7 + 6 * plan.get("fullness", .6))
    for k in range(n):
        a, long = 2.4 * k + rng.uniform(-.2, .2), high * rng.uniform(1.0, 1.35)
        out = np.array([math.cos(a), math.sin(a), 0])
        s = np.linspace(0, 1, 8)
        rib = np.outer(s * long * .72, out) + np.outer(long * (.95 * s - .62 * s ** 2.3), UP)
        green.stem(rib, .010 * high * (1 - .8 * s) + .0015, blend(plan["leaf_colour"], "#8a7a40", .4), 4, .14 * high * s ** 1.5, 1)
        m = int(11 * (.7 + .3 * detail))
        u = np.linspace(.12, .98, m)
        spots = np.stack([np.interp(u, s, rib[:, i]) for i in range(3)], 1)
        across = np.array([-out[1], out[0], 0])
        for side in (-1, 1):
            length = long * .26 * np.sin(np.pi * (.22 + .74 * u)) + .01
            green.leaves(spots, out * .45 + side * across, UP, length, length * .20, _tones(rng, plan, m, .35 + .5 * u), "long", .22, unit(UP + out * .3), .14 * high * u ** 1.5, detail < 1)
    return green


def vine(plan, rng, detail=1.0):
    """Strands that hang down from z=0: ivy, creepers, garlands of leaves."""
    green, long = Green(), plan["height"]
    for k in range(int(5 + 6 * plan.get("fullness", .6))):
        x, y, deep = rng.uniform(-.6, .6), rng.uniform(-.05, .05), long * rng.uniform(.45, 1.05)
        s = np.linspace(0, 1, 8)
        strand = np.stack([x + .06 * np.sin(5 * s + k), y + .03 * np.cos(4 * s + k), -deep * s], 1)
        green.stem(strand, .006, rgb(plan.get("stem_colour") or "#5b4a30"), 4, .13 * long ** .5 * s, 1)
        m = int(deep / .075 * (.6 + .4 * detail)) + 2
        u, size = rng.random(m), plan.get("leaf_size") or .11
        spots = np.stack([np.interp(u, s, strand[:, i]) for i in range(3)], 1)
        ways = _ways(rng, m, (-.8, -.1)) * (1, .6, 1) + (0, -.25, 0)
        green.leaves(spots, ways, (0, -1, .5), size, size * WIDTH.get(plan["leaf"], .4), _tones(rng, plan, m, 1 - .6 * u), plan["leaf"] if plan["leaf"] in LEAVES else "heart", .2, unit(np.array([0, -.8, .5]) + .5 * ways), .13 * long ** .5 * u, detail < .8)
        if plan.get("flower", "none") != "none":
            for v in rng.random(int(2 + 3 * plan.get("fullness", .6))):
                at = np.array([np.interp(v, s, strand[:, i]) for i in range(3)])
                flower(green, at + (0, -.05, 0), (0, -.9, .2), .055, plan, rng, .13 * long ** .5 * v, True)
    return green


def cactus(plan, rng, detail=1.0):
    green, high = Green(), plan["height"]

    def column(path, r):
        n, sides = len(path), 14
        points, faces = tube(path, r, sides)
        ribs = np.tile(1 + .10 * np.cos(np.arange(sides) * np.pi), n)
        middle = np.repeat(np.asarray(path, float), sides, 0)
        green.add(middle + (points - middle) * ribs[:, None], faces, rgb(plan["leaf_colour"]), tones=np.tile(np.where(np.arange(sides) % 2, .80, 1.08), n))
    r = .085 * high + .03
    column([(0, 0, 0), (0, 0, high * .5), (0, 0, high * .92), (0, 0, high)], [r * .9, r, r * .86, r * .3])
    if plan.get("shape") != "round":
        for side in (-1, 1):
            z = high * rng.uniform(.34, .55)
            x, up = side * high * .24, high * rng.uniform(.24, .36)
            column([(side * r * .6, 0, z), (x * .8, 0, z + .02 * high), (x, 0, z + .10 * high), (x, 0, z + up), (x, 0, z + up + .05 * high)], [r * .56, r * .62, r * .62, r * .55, r * .2])
    if plan.get("flower", "none") != "none":
        flower(green, (0, 0, high), (0, -.3, 1), .06 + .02 * high, plan, rng)
    return green


def mushroom(plan, rng, detail=1.0):
    green, high = Green(), plan["height"]
    for k in range(1 + int(3 * plan.get("fullness", .5))):
        tall = high * (1 if k == 0 else rng.uniform(.35, .7))
        foot = np.array([0, 0, 0.0]) if k == 0 else np.array([math.cos(2.4 * k), math.sin(2.4 * k), 0]) * high * .42
        r = tall * .44
        green.add(*lathe([(r * .26, 0), (r * .20, tall * .4), (r * .24, tall * .72)], 9, foot), rgb(plan.get("stem_colour") or "#efe3cc"))
        green.add(*lathe([(r * .22, tall * .70), (r * .98, tall * .66), (r, tall * .72), (r * .80, tall * .88), (r * .42, tall * .98), (.001, tall)], 16, foot), rgb(plan["leaf_colour"]))
        for a, u in ((.3, .35), (1.6, .62), (2.9, .5), (4.1, .66), (5.3, .42), (.9, .8)):
            z = tall * (1 - .30 * u ** 2.2)
            green.add(*ball(foot + (math.cos(a) * r * u, math.sin(a) * r * u, z), (r * .13, r * .13, r * .05), 7, 4), rgb(plan.get("leaf_second") or "#fff4e0"), normals=UP)
    return green


def lily(plan, rng, detail=1.0):
    """Round leaves that lie on the water, and a flower above them."""
    green, size = Green(), plan["height"]
    for k in range(3 + int(3 * plan.get("fullness", .5))):
        a, r = 2.4 * k, size * .62 * math.sqrt(k)
        angle = np.linspace(.18, 6.10, 14) + a
        big = size * rng.uniform(.34, .52)
        middle = np.array([math.cos(a) * r, math.sin(a) * r, .012 + .004 * k])
        rim = middle + np.stack([np.cos(angle) * big, np.sin(angle) * big, .012 + 0 * angle], 1)
        green.add(np.vstack([middle, rim]), [(0, i, i + 1) for i in range(1, 14)], _tones(rng, plan, 15, .5 + .3 * np.r_[0, np.ones(14)]), UP)
    if plan.get("flower", "none") != "none":
        flower(green, (0, 0, size * .22), (0, -.15, 1), size * .30, {**plan, "flower": "lotus"}, rng)
    return green


FORMS = {"tree": tree, "conifer": conifer, "palm": palm, "bush": bush, "bamboo": bamboo, "grass": grass, "herb": herb, "fern": fern, "vine": vine, "cactus": cactus, "mushroom": mushroom, "lily": lily}


def grow(plan, seed, detail=1.0):
    """One plant of this description. detail: 1 for the middle of the picture, more for what is near, less for what is far away or repeated a thousand times."""
    return FORMS[plan["form"]](plan, np.random.default_rng(seed), detail)
