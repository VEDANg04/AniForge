"""Everything small that flies: snow, petals, sparks, flames, splinters, notes, breath in the cold, snow that boots kick up.

An effect is described with the words of effect.py. A Swarm draws it: one mesh with a few hundred copies of a small flat form. For every picture
each copy gets its place, its turn and its size from formulas of the time, so a stopped render goes on with the same picture. The seed of the shot
decides about everything else.
"""

import math

import bpy
import numpy as np

import look
from look import linear, mesh_object, move_points

TAU = 2 * math.pi
# Half the size of each form in metres, how fast it falls or rises, how much it is pulled down after a burst, how long it lives after that, whether it turns over like a sheet.
FORM = {
    "flake": (.012, .75, .6, 2.2, False), "petal": (.024, .62, .7, 2.6, True), "leaf": (.045, .85, 1.2, 2.4, True), "feather": (.060, .32, .4, 3.0, True), "paper": (.070, .70, 1.2, 2.6, True),
    "spark": (.030, .9, 5.0, .60, False), "ember": (.011, .42, -.3, 1.3, False), "star": (.062, .35, .3, 1.1, False), "drop": (.012, 4.5, 8.0, .75, False), "bubble": (.035, .30, -.2, 2.0, False),
    "shard": (.040, 2.2, 8.5, .95, True), "puff": (.120, .30, -.25, .95, False), "flame": (.115, .9, -1.9, .50, False), "bolt": (.340, .4, 0.0, .16, False), "note": (.065, .35, -.4, 1.9, False),
    "heart": (.050, .35, -.4, 1.8, False), "ring": (.420, 0.0, 0.0, .75, False), "ribbon": (.040, 0.0, 0.0, .34, False),
}
SIZE = {"small": .62, "normal": 1.0, "large": 1.7, "huge": 3.0}
SPEED = {"slow": .55, "normal": 1.0, "fast": 1.9}
IN_THE_AIR, IN_A_BURST, A_SECOND, WAVES = {"few": 80, "some": 230, "many": 620}, {"few": 10, "some": 22, "many": 46}, {"few": 9, "some": 22, "many": 52}, {"few": 2, "some": 4, "many": 7}
MOST = 620
THICK = ("flame", "puff")  # many of them grow together into one shape, so there have to be more


def _polygon(points):
    points = np.asarray(points, float)
    return points, [tuple(range(len(points)))]


def _round(n=10, wide=1.0, high=1.0):
    a = np.linspace(0, TAU, n, endpoint=False)
    return np.stack([np.cos(a) * wide, np.sin(a) * high], 1)


def _band(points, wide):
    """A line with a thickness, as (points, faces). It gets thin at both ends."""
    points = np.asarray(points, float)
    way = np.gradient(points, axis=0)
    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-6)
    side = np.stack([-way[:, 1], way[:, 0]], 1) * (np.asarray(wide, float) * np.ones(len(points)))[:, None]
    n = len(points)
    return np.concatenate([points - side, points + side]), [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]


def _hoop(n, inner):
    a = np.linspace(0, TAU, n, endpoint=False)
    out = np.stack([np.cos(a), np.sin(a)], 1)
    return np.concatenate([out, out * inner]), [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]


def _join(*parts):
    """(points, faces, tone of each point, how solid each point is). What has the second tone lies a little nearer to the camera."""
    points, faces, tones, first = [], [], [], 0
    for (p, f), tone in parts:
        points.append(p)
        faces += [tuple(i + first for i in face) for face in f]
        tones += [tone] * len(p)
        first += len(p)
    return np.concatenate(points), faces, np.array(tones, float), np.ones(first)


def _cloud(rings=((.52, .58), (1.0, 0.0)), n=14):
    """A soft spot without an edge. rings: (how far out, how solid it is there). Its upper side has the second colour."""
    points = np.concatenate([np.zeros((1, 2)), *(_round(n, far, far) for far, _ in rings)])
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for r in range(len(rings) - 1):
        a, b = 1 + r * n, 1 + (r + 1) * n
        faces += [(a + i, b + i, b + (i + 1) % n, a + (i + 1) % n) for i in range(n)]
    return points, faces, .5 + .5 * points[:, 1], np.concatenate([[1.0], *(np.full(n, solid) for _, solid in rings)])


def form(shape):
    """(points in a square from -1 to 1, faces, which of the two colours each point has: 0 the first, 1 the second, how solid it is)."""
    one = lambda points: _join((_polygon(points), 0.0))
    if shape == "petal":
        return one([(0, -1), (.42, -.45), (.62, .15), (.46, .70), (.10, .92), (0, .74), (-.10, .92), (-.46, .70), (-.62, .15), (-.42, -.45)])
    if shape == "leaf":
        return _join((_polygon([(0, -1), (.30, -.62), (.48, -.05), (.34, .48), (0, 1), (-.34, .48), (-.48, -.05), (-.30, -.62)]), 0.0), (_band([(0, -.95), (.02, 0), (0, .85)], [.030, .024, .004]), 1.0))
    if shape == "feather":
        return _join((_polygon([(0, -1), (.10, -.55), (.24, 0), (.20, .6), (.04, 1), (-.10, .62), (-.20, .05), (-.10, -.5)]), 0.0), (_band([(0, -1.25), (.03, 0), (.03, .9)], [.022, .018, .003]), 1.0))
    if shape == "paper":
        return one([(-.72, -.95), (.72, -.95), (.72, .95), (-.72, .95)])
    if shape in ("spark", "drop"):
        return one([(0, -1), (.16, -.25), (.12, .45), (0, 1), (-.12, .45), (-.16, -.25)] if shape == "spark" else [(0, 1.5), (.30, .55), (.62, -.10), (.55, -.70), (0, -1), (-.55, -.70), (-.62, -.10), (-.30, .55)])
    if shape == "star":
        a = np.linspace(0, TAU, 8, endpoint=False)
        return one(np.stack([np.cos(a), np.sin(a)], 1) * np.where(np.arange(8) % 2 == 0, 1.0, .20)[:, None])
    if shape == "bubble":
        return _join((_hoop(16, .88), 0.0), (_band([(-.62, .30), (-.46, .52), (-.24, .66)], [.02, .06, .02]), 1.0))
    if shape == "shard":
        return one([(-.55, -.80), (.35, -1), (.75, .10), (.10, 1), (-.70, .35)])
    if shape == "plume":
        # A scalloped leading edge and two bands of reflected light.
        points, faces, tones, solid = _cloud(((.58, 1.), (.68, .99), (.94, .93), (1., .02)), 36)
        angle = np.arctan2(points[:,1], points[:,0])
        points *= (1 + .10*np.sin(5*angle) + .055*np.cos(9*angle))[:,None]
        tones = np.where(tones > .62, .92, np.where(tones > .49, .38, .05))
        return points, faces, tones, solid
    if shape == "puff":  # smoke and dust: soft at the edge, lighter above than below, and never quite round
        points, faces, tones, solid = _cloud(((.45, .90), (.74, .48), (1.0, 0.0)), 18)
        a = np.arctan2(points[:, 1], points[:, 0])
        return points * (1 + .13 * np.sin(3 * a + .6) + .09 * np.sin(5 * a + 2.1))[:, None], faces, tones, solid
    if shape == "cloud":
        return _cloud()
    if shape == "flame":
        tongue = np.array([(0, -.80), (.46, -.62), (.66, -.12), (.46, .36), (.20, .74), (0, 1.35), (-.20, .74), (-.46, .36), (-.66, -.12), (-.46, -.62)])
        return _join((_polygon(tongue), 0.0), (_polygon(tongue * (.50, .52) - (0, .30)), 1.0))
    if shape == "bolt":
        line = [(-.10, 1), (.16, .55), (-.12, .30), (.20, -.10), (-.06, -.34), (.10, -.70), (0, -1)]
        return _join((_band(line, [.02, .085, .10, .10, .085, .06, .01]), 0.0), (_band(line, [.005, .032, .04, .04, .032, .02, .002]), 1.0))
    if shape == "note":
        head = _polygon(_round(12, .40, .29) @ np.array([(.94, .34), (-.34, .94)]) + (-.18, -.70))
        return _join((head, 0.0), (_polygon([(.13, -.66), (.22, -.66), (.22, .95), (.13, .95)]), 0.0), (_polygon([(.22, .95), (.60, .52), (.66, .10), (.50, .40), (.22, .52)]), 0.0))
    if shape == "heart":
        a = np.linspace(0, TAU, 22, endpoint=False)
        return one(np.stack([16 * np.sin(a) ** 3, 13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)], 1) / 16)
    if shape == "ring":
        return _join((_hoop(40, .90), 0.0))
    if shape == "pressure":
        return _join((_hoop(144, .90), 0.0))
    return one(_round(12))  # flake, ember


def _paint(name, clear):
    """The colour is stored in the corners. Nothing here takes light: it is as bright as the air of its place, or glows by itself."""
    material, nodes, end = look._material(name)
    colour = nodes.add("Attribute", attribute_name="tint").outputs["Color"]
    shine = nodes.add("Emission", colour, 1.0).outputs[0]
    if clear < 1:
        solid = nodes.math("MULTIPLY", nodes.add("Attribute", attribute_name="tint").outputs["Alpha"], clear)
        shine = nodes.add("MixShader", solid, nodes.add("BsdfTransparent").outputs[0], shine).outputs[0]
        material.surface_render_method = "BLENDED"
    nodes.set(end.inputs[0], shine)
    return material


def _soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Swarm:
    """One effect in one shot."""

    def __init__(self, plan, where, seed, length, start=0.0, track=None, hits=(), scale=1.0, bright=(1, 1, 1), dry=None, floor=None, clear=1.0, moments=None, push=None, stage=None):
        """plan: the words of the effect. length: seconds of the shot. start: when it begins. track(t): places from which it comes at a time of the film,
        as an array of points. hits: [(time, place)] for what bursts where a blow lands. scale: the size of the body it belongs to. bright: how the air of the place colours
        what does not glow. dry: the ground under a roof, where nothing falls. floor(x, y): the height of the ground. clear: 1 is solid. moments: the times at which each copy is born, instead of a steady stream. push(t): how fast and where to it is blown at first.
        stage: (the way of the camera on the ground, its widest field of view, how many degrees it turns during the shot)."""
        self.plan, self.length, self.start, self.track, self.dry, self.floor, self.scale = plan, length, start, track, dry, floor, scale
        shape, self.moves = plan["shape"], plan["moves"]
        self.half, self.fall, self.pull, self.life, self.sheet = FORM[shape]
        self.broken = shape == "ring" and plan.get("broken", False)
        self.plume = shape == "puff" and plan.get("plume", False)
        if self.broken:
            self.life = .34
        self.half *= SIZE[plan["size"]] * (scale if track or hits else 1.0)
        self.quick, self.airy = SPEED[plan["speed"]], plan["at"] in ("air", "ground")
        self.tears = shape == "drop" and plan["at"] == "eyes"
        if self.tears:  # they roll down a face, and rain falls
            self.half, self.pull, self.life = self.half * .85, 1.5, .95
        self.soft = shape == "puff" and (self.airy or clear < 1)  # mist and breath have no edge
        if self.airy and self.soft:
            clear = .17 if plan["at"] == "ground" else .12
        elif self.plume:
            clear = .85
            self.life = 1.16
        elif shape == "puff" and clear == 1:
            clear = {"bursts": .50, "hangs": .34, "swirls": .34}.get(self.moves, .50)
        self.stage, self.clear = stage or ((0.0, 1.0), 60.0, 90.0), clear
        rng = np.random.default_rng(seed)
        if self.airy:
            n, self.births = {"few": 40, "some": 90, "many": 190}[plan["amount"]] if self.soft else IN_THE_AIR[plan["amount"]], None
            if self.moves == "bursts":
                self.moves = "hangs"
        elif hits:
            each = WAVES[plan["amount"]] if self.moves == "waves" else IN_A_BURST[plan["amount"]] * (2 if shape == "puff" else 1)
            if shape == "puff" and len(hits) > 2:  # a body that falls on its whole length raises dust everywhere, but not three times as much
                each = max(4, each // 2)
            hits = list(hits)[:MOST // each]
            n = each * len(hits)
            self.births = np.repeat([t for t, _ in hits], each) + (np.tile(np.arange(each) * .11, len(hits)) if self.moves == "waves" else rng.uniform(0, .04, n))
            self.origins = np.repeat(np.array([spot for _, spot in hits], float).reshape(-1, 3), each, 0)
        elif self.moves in ("swirls", "hangs") or shape == "bolt" and self.moves == "bursts":  # lightning flickers for a moment
            n, self.births = {"few": 7, "some": 16, "many": 36}[plan["amount"]], None
        elif self.moves == "bursts":
            n = IN_A_BURST[plan["amount"]]
            self.births = start + rng.uniform(0, .05, n)
        elif shape == "ribbon":
            n, self.births = len(np.atleast_2d(track(start))), None
        elif moments is not None:
            n, self.births = len(moments), np.array(moments, float)
        else:  # waves, and all that is left behind
            every = (WAVES[plan["amount"]] / .9 if self.moves == "waves" else A_SECOND[plan["amount"]] * {"flame": 3.0, "puff": 1.6, "drop": .30 if self.tears else 1.0}.get(shape, 1.0))  # in a second
            begin = start if start > 0 else -min(self.life, 1.0)  # what is there from the first picture on has begun before it
            n = max(1, min(MOST, int((length - begin) * every)))
            self.births = begin + (np.arange(n) + (rng.uniform(0, 1, n) if self.moves != "waves" else 0)) / every
        self.n = n
        if self.births is not None and not hits:
            self.origins = self._origins(rng)
        self.push = np.array([push(float(t)) for t in self.births]) if push and self.births is not None and n else 0.0
        self.chance = rng.uniform(0, 1, (n, 8))
        if shape == "ribbon":
            self.steps, grow = 48, np.linspace(0, 1, 48)
            self.taper = (1 - grow) ** .7 * np.minimum(1, .22 + grow * 5)  # pointed at both ends
            points, faces = np.zeros((n * self.steps * 2, 3)), [(o + i * 2, o + i * 2 + 1, o + i * 2 + 3, o + i * 2 + 2) for o in range(0, n * self.steps * 2, self.steps * 2) for i in range(self.steps - 1)]
            share = np.tile(np.repeat(np.linspace(1, 0, self.steps), 2), n)
            alpha, clear = .92 * share ** 1.1, min(clear, .999)  # it fades away behind what moves
        else:
            form_name = "cloud" if self.soft else "pressure" if self.broken else shape
            self.points, own, tones, solid = form("plume" if self.plume else form_name)
            self.lift = tones if shape in ("flame", "bolt") else None
            k = len(self.points)
            points, faces = np.zeros((n * k, 3)), [tuple(i + o for i in face) for o in range(0, n * k, k) for face in own]
            share = np.repeat(self.chance[:, 7] < .32, k) * (tones.max() == 0) + np.tile(tones, n)
            if shape == "puff":
                share = share * .75 + np.repeat(self.chance[:, 7], k) * .25  # no two clouds have quite the same colour
            alpha = np.tile(solid, n)
        tone = lambda colour: np.array((linear(colour) if isinstance(colour, str) else colour)[:3])
        hot = lambda colour: 1.1 + .8 * colour[0] / max(.05, colour.max())  # brighter than white paper. Red may turn into yellow then, but blue would turn into green
        colour, second = (tone(plan[key]) * (hot(tone(plan[key])) if plan["glows"] else bright) for key in ("colour", "second"))
        tint = colour + (second - colour) * np.clip(share, 0, 1)[:, None]
        name = f"flying {plan['name']}"
        self.thing = mesh_object(name, points, faces, _paint(name, clear), smooth=False, where=where)
        self.thing.visible_shadow = False
        attribute = self.thing.data.attributes.new("tint", "FLOAT_COLOR", "POINT")
        attribute.data.foreach_set("color", np.concatenate([tint, alpha[:, None]], 1).astype(np.float32).ravel())

    def _origins(self, rng):
        """From where each copy starts: the hand, the mouth or the thing as it is at that moment."""
        out = np.zeros((self.n, 3))
        for i, t in enumerate(self.births):
            spots = np.atleast_2d(self.track(min(self.length, float(t))))
            out[i] = spots[rng.integers(len(spots))]
        return out

    # --- where everything is ---

    def _in_the_air(self, t, eye, ahead, deep, now):
        """The air around what the camera sees is a box, and what leaves it on one side comes back on the other. So a few hundred copies fill any place."""
        c, low = self.chance, self.plan["at"] == "ground"
        way, fov, turns = self.stage
        long = np.clip(2.3 * deep, 3.6, 19)
        wide = long if turns > 28 else np.clip(2.2 * math.tan(math.radians(fov) / 2) * long, 2.4, 24)  # a camera that turns needs air on all sides
        box = np.array([wide, long, 1.1 if low else np.clip(.72 * wide + .8, 2.8, 12)])
        if self.soft:  # banks of mist are as large as they are, also in a picture from near by
            box = np.array([18.0, 18.0, .9 if low else 7.0])
        along = np.array([(way[1], -way[0], 0), (way[0], way[1], 0), (0, 0, 1.0)])  # the box looks the way the camera looks in the middle of the shot
        middle = eye + ahead * box[1] * .46
        middle[2] = .5 if low else max(box[2] / 2 - .1, middle[2])
        wind = np.array({"falls": (.32, .06, -self.fall), "drifts": (2.1, .18, -.32 * self.fall), "rises": (.12, .05, .75 * self.fall + .1), "swirls": (.5, .1, -.4 * self.fall), "hangs": (.05, .02, .02)}[self.moves]) * self.quick * (.22 if self.soft else 1.0)
        speed = .72 + .56 * c[:, 3]
        at = c[:, :3] * box * 7 @ along + wind * (t + 40) * speed[:, None]
        w = (.7 + 1.1 * c[:, 4]) * self.quick
        far = {"falls": .20, "drifts": .28, "rises": .16, "swirls": .75, "hangs": .30}[self.moves]
        at[:, 0] += far * np.sin(w * 1.9 * t + c[:, 5] * TAU)
        at[:, 1] += far * .7 * np.cos(w * 1.5 * t + c[:, 6] * TAU)
        at[:, 2] += far * .3 * np.sin(w * 2.6 * t + c[:, 4] * TAU)
        aside = ((at - middle) @ along.T + box / 2) % box - box / 2
        at = middle + aside @ along
        size = 1 - _soft((np.abs(aside) / (box / 2) - .80) / .20).max(1)
        if self.soft:  # never between the camera and a face
            size = size * _soft(((at - eye) @ ahead / max(1.0, now) - (1.06 if deep < 5 else .55)) / .35)
        if self.moves == "hangs" and self.plan["shape"] in ("ember", "star", "flake"):
            size = size * (.25 + .75 * _soft(.5 + .9 * np.sin((1.1 + 1.6 * c[:, 4]) * t + c[:, 5] * TAU)))  # they glimmer
        ground = self.floor(at[:, 0], at[:, 1]) if self.floor else 0.0
        size = np.where(at[:, 2] < ground + .01, 0, size)
        if self.dry and self.moves in ("falls", "drifts") and self.plan["shape"] not in ("ember", "puff"):
            left, right, near, far_ = self.dry
            size = np.where((at[:, 0] > left) & (at[:, 0] < right) & (at[:, 1] > near) & (at[:, 1] < far_), 0, size)
        return at, size, None

    def _round_a_body(self, t):
        """Copies that stay with somebody: they circle, or float and glitter."""
        c, spots = self.chance, np.atleast_2d(self.track(t))
        base = spots[np.arange(self.n) % len(spots)]
        body = self.plan["at"] == "body"
        wide, high = (.55, 1.5) if body else (.24, .34)
        wide, high = wide * self.scale, high * self.scale
        shown = _soft((t - self.start) / .35)
        if self.moves == "swirls":
            angle = c[:, 0] * TAU + t * (2.3 + 1.4 * c[:, 1]) * self.quick
            rise = (c[:, 2] + t * .22 * self.quick) % 1
            at = base + np.stack([np.cos(angle) * wide * (.7 + .5 * c[:, 3]), np.sin(angle) * wide * (.7 + .5 * c[:, 3]), (rise - .5) * high], 1)
            size = np.sin(rise * math.pi) ** .5
        else:
            sway = np.stack([np.sin(1.3 * t + c[:, 4] * TAU), np.cos(1.1 * t + c[:, 5] * TAU), np.sin(1.7 * t + c[:, 6] * TAU)], 1) * .06 * self.scale
            at = base + (c[:, :3] - .5) * (2.2 * wide, 2.2 * wide, high * 1.1) + sway
            size = .2 + .8 * _soft(.5 + .9 * np.sin((2.0 + 2.4 * c[:, 3]) * t * self.quick + c[:, 0] * TAU))
        if self.plan["shape"] == "bolt":  # lightning is there for two pictures, then somewhere else
            beat = np.floor(t * 9 + c[:, 0] * 7)
            here = np.random.default_rng(int(beat.sum()) % 99991).uniform(0, 1, (self.n, 2))
            size = np.where(here[:, 0] < .34, .6 + .6 * here[:, 1], 0)
        if self.moves == "bursts":
            shown = float(self.start <= t < self.start + .75)
        return at, size * shown, None

    def _from_a_point(self, t):
        """Copies that are born somewhere and then fly on alone."""
        c, age = self.chance, t - self.births
        life = self.life * (.65 + .7 * c[:, 3])
        alive = (age >= 0) & (age < life) & (self.births <= self.length + .01)
        age = np.where(alive, age, 0)
        angle, up = c[:, 0] * TAU, c[:, 1]
        way = np.stack([np.cos(angle) * np.sqrt(1 - (up * .95) ** 2), np.sin(angle) * np.sqrt(1 - (up * .95) ** 2), up * (1.0 if self.moves == "bursts" else .5) - (0 if self.moves == "bursts" else .15)], 1)
        if self.moves == "bursts":
            begin, drag = (3.4 if self.pull > 2 else 2.0) * self.quick * (.45 + .75 * c[:, 4]), 3.0
        else:
            begin, drag = (.42 if self.moves == "streams" else .50) * self.quick * (.4 + .8 * c[:, 4]) * (.45 if self.plan["shape"] in THICK else 1.0), 2.2
        cloud = self.plan["shape"] == "puff" and self.moves == "bursts"
        if cloud:  # dust runs along the ground in a few heaps, and does not fly away as single balls
            heaps = max(3, len(c) // 5)
            angle = (np.floor(c[:, 0] * heaps) + .5 + .55 * (c[:, 5] - .5)) / heaps * TAU
            way, begin = np.stack([np.cos(angle), np.sin(angle), .10 + .30 * up], 1), 1.9 * self.quick ** .5 * (.25 + .85 * c[:, 4])
            if self.plume:
                # Roll out over the shattered rim, then curl up behind the fallen actor.
                begin = 4.6 + 3.2*c[:,4]
                way[:,2] = (.05+.27*up) * np.clip(.75 + way[:,1], .18, 1.)
        begin = begin * max(.45, self.scale) * (.12 if self.tears else 1)
        run = (1 - np.exp(-drag * age)) / drag
        at = self.origins + (way * begin[:, None] + self.push) * run[:, None]
        pull = {"rises": -.9, "falls": max(.5, self.pull), "drifts": .15}.get(self.moves, self.pull)
        if self.moves == "rises":
            at[:, 2] += .75 * self.quick * age * (.7 + .6 * c[:, 2])
        elif self.moves == "drifts":
            at[:, 0] += 1.3 * self.quick * age
        else:
            at[:, 2] -= pull * age ** 2 / 2
        if self.sheet or self.moves in ("rises", "streams") and self.pull < 1:
            sway = {"flame": .02, "puff": .03}.get(self.plan["shape"], .13)
            at[:, 0] += sway * np.sin(3.4 * age + c[:, 5] * TAU) * np.minimum(1, age * 2)
        ground = self.floor(at[:, 0], at[:, 1]) if self.floor else 0.0
        at[:, 2] = np.maximum(at[:, 2], ground + .015)
        share = age / life
        if self.plan["shape"] == "flame":  # largest at its root, then it burns away
            size = np.where(alive, np.minimum(1, age * 20 + .5) * (1 - share) ** .75 * 1.15, 0)
        elif cloud:  # it grows, and then dissolves from its edge
            size = np.where(alive, np.minimum(1, age * 14 + .35) * (.95 + 1.10 * share) * np.maximum(0, 1 - share ** 2.4), 0)
        elif self.plan["shape"] == "puff":
            size = np.where(alive, (.45 + .85 * share) * (np.sin(np.minimum(1, share * 1.02) * math.pi) ** .5 if self.soft else (1 - share ** 4)), 0)
        else:
            size = np.where(alive, np.minimum(1, age * 16 + .25) * (1 - share ** 3), 0)
        speed = way * (begin * np.exp(-drag * age))[:, None] - np.array((0, 0, 1.0)) * (pull * age)[:, None]
        if cloud:  # near the lens it would be a wall
            size = size * (.62 + .38 * c[:, 7])
            if self.plume:
                size *= np.clip(.85 + .74*way[:,1], .34, 1.26)
                at[:,2] += .23*share**2
        return at, size, speed

    def _waves(self, t):
        age = t - self.births
        share = np.clip(age / self.life, 0, 1)
        size = np.where((age >= 0) & (age < self.life), .10 + 1.5 * share ** .7, 0)
        self.wall = .16 * (1 - share) ** 1.3 + .004  # a wave gets thinner while it grows
        return self.origins, size, None

    def lamps(self, t):
        """[(place, reach, colour)] of what glows, so that it shines on the actors."""
        if not self.plan["glows"] or self.airy or t < self.start or self.plan["shape"] in ("drop", "note", "heart"):
            return []
        spots = np.atleast_2d(self.track(t)) if self.track else self.origins[(t >= self.births) & (t < self.births + .3)][:1] if self.births is not None else ()
        strong = {"few": .55, "some": .8, "many": 1.1}[self.plan["amount"]] * self.scale
        bright = .9 if self.plan["shape"] in ("flame", "bolt") else .5  # sparks and rings only shimmer on a face
        return [(tuple(spot), strong, tuple(c * bright for c in linear(self.plan["colour"])[:3])) for spot in list(spots)[:2]]

    # --- the picture ---

    def show(self, t, camera, faces=()):
        """camera: its world matrix, its field of view in degrees, how far away the actors are in the middle of the shot, and how far they are now.
        faces: (middle, radius) of faces in the world, in front of which nothing flies that belongs to the air of the place."""
        view, fov, deep, now = camera
        turn = np.array(view.to_3x3())
        right, up, back, eye = turn[:, 0], turn[:, 1], turn[:, 2], np.array(view.translation)
        if self.plan["shape"] == "ribbon":
            return self._ribbon(t, eye)
        if self.airy:
            at, size, speed = self._in_the_air(t, eye, -back, deep, now)
        elif self.births is None:
            at, size, speed = self._round_a_body(t)
        else:
            at, size, speed = self._waves(t) if self.moves == "waves" else self._from_a_point(t)
        away = np.linalg.norm(at - eye, axis=1)
        pixel = 2 * math.tan(math.radians(fov) / 2) / 640  # the same in a preview and in the final film
        half = self.half * (.72 + .56 * self.chance[:, 2])
        if self.airy and not self.soft:  # what is right in front of the lens is not a ball
            half = np.minimum(half, away * pixel * (4.6 * SIZE[self.plan["size"]] if self.plan["shape"] in ("flake", "ember", "bubble") else 20))
        half = np.maximum(half, away * pixel * {"flake": 1.5, "ember": 1.5, "star": 4.2, "drop": .9, "spark": 2.2, "petal": 3.0, "leaf": 3.2}.get(self.plan["shape"], .5)) * size * _soft((away - .30) / .45)  # never smaller than a pixel, never on the lens
        if self.airy and not self.soft:
            for middle, radius in faces:  # one scrap of paper over an eye, and nobody knows what somebody feels
                way = np.asarray(middle, float) - eye
                far = np.linalg.norm(way)
                beside = np.linalg.norm(at - eye - np.outer((at - eye) @ way / far ** 2, way), axis=1) / np.maximum(away, 1e-6) * far  # metres beside the line to the face, as seen where the face is
                half = half * np.where(away < far, _soft((beside - radius - half * far / np.maximum(away, 1e-6)) / (.35 * radius)), 1)
        elif self.soft and self.plan["at"] in ("mouth", "head"):
            for middle, radius in faces:  # breath leaves the mouth, but it does not hide the eyes
                way = np.asarray(middle, float) + (0, 0, .35 * radius) - eye
                far = np.linalg.norm(way)
                beside = np.linalg.norm(at - eye - np.outer((at - eye) @ way / far ** 2, way), axis=1) / np.maximum(away, 1e-6) * far
                half = half * np.where(away < far + radius, .22 + .78 * _soft((beside - .55 * radius) / (.7 * radius)), 1)
        c = self.chance
        if self.plan["shape"] == "ring":  # a wave that has just begun at the lens would only be a dot
            half = np.where(away < .85, 0, half)
        if self.sheet:  # it turns over while it flies
            spin, tip = c[:, 5] * TAU + t * (1.4 + 2.2 * c[:, 6]) * self.quick, c[:, 6] * TAU + t * (1.1 + 1.9 * c[:, 5]) * self.quick
            a = np.stack([np.cos(spin), np.sin(spin), np.zeros(self.n)], 1)
            b = np.stack([-np.sin(spin) * np.cos(tip), np.cos(spin) * np.cos(tip), np.sin(tip)], 1)
        elif self.plan["shape"] in ("spark", "drop") and speed is not None:  # along its flight, longer if it is fast
            flat = speed - np.outer(speed @ back, back)
            quick = np.linalg.norm(flat, axis=1, keepdims=True)
            b = np.where(quick > .05, flat / np.maximum(quick, 1e-6), up)
            a = np.cross(b, back)
            b = b * (.5 + np.minimum(1.6, quick * .5))
        elif self.plan["shape"] == "drop":
            a, b = np.tile(right, (self.n, 1)), np.tile(up, (self.n, 1)) * 1.6
        else:
            lean = {"flame": (c[:, 5] - .5) * .9 + .22 * np.sin(9 * t + c[:, 6] * TAU), "puff": (c[:, 5] - .5) * .9, "note": .30 * np.sin(2.2 * t + c[:, 5] * TAU), "heart": .25 * np.sin(2 * t + c[:, 5] * TAU), "bolt": (c[:, 5] - .5) * 2.4 + np.floor(t * 9) * 1.7, "star": c[:, 5] * .4 - .2,
                    "ring": np.zeros(self.n)}.get(self.plan["shape"], c[:, 5] * TAU + .5 * t * (c[:, 6] - .5))
            a = np.outer(np.cos(lean), right) + np.outer(np.sin(lean), up)
            b = np.outer(-np.sin(lean), right) + np.outer(np.cos(lean), up)
        if self.plan["shape"] == "ring":  # near the ground it spreads on it, or half of it would be hidden
            low = (at[:, 2] < .45 * self.scale)[:, None] | (self.plan["at"] == "feet")
            a, b = np.where(low, (1.0, 0, 0), a), np.where(low, (0, 1.0, 0), b)
            at = np.where(low, at * (1, 1, 0) + (0, 0, .03), at)
        if self.plan["shape"] == "puff" and not self.airy:  # wisps, wider than they are high
            if self.plume:
                a, b = a * (1.18+.26*c[:,6])[:,None], b * (1.11+.19*c[:,6])[:,None]
            else:
                a, b = a * (1.0 + .9 * c[:, 6])[:, None], b * (.95 - .30 * c[:, 6])[:, None]
        if self.airy and self.soft:  # banks of mist
            a, b = a * 9, b * (2.6 if self.plan["at"] == "ground" else 5)
            at = at + up * (half * (2.4 if self.plan["at"] == "ground" else 0))[:, None]  # it lies on the ground and does not stick in it
        points = np.repeat(self.points[None], self.n, 0)
        if self.plan["shape"] == "flame" and self.births is not None:  # the bright core burns out first
            core = np.clip(1.15 - 1.9 * np.clip((t - self.births) / self.life, 0, 1), 0, 1)
            points *= 1 - self.lift[None, :, None] * (1 - core[:, None, None])
        if self.plume:
            angle = np.arctan2(self.points[:,1], self.points[:,0])
            age = np.clip(t-self.births, 0, self.life)[:,None]
            points *= (1+.12*np.sin(4*angle+age*8+TAU*c[:,4:5]))[...,None]
        if self.broken:
            # Two staggered sweeps peel away from the contact. A gap at either
            # side keeps the line of the arm readable through the impact hold.
            n = len(self.points)//2
            angle = np.linspace(0, TAU, n, endpoint=False)
            phase = np.clip((t-self.births)/self.life, 0, 1)[:,None]
            turn = angle + .27*phase + .68*c[:, 2:3]
            radius = 1 + .045*np.sin(5*turn) + .016*np.cos(13*turn)
            taper = np.maximum(0, np.sin(4*turn+.82) + .38*np.sin(9*turn))
            taper *= np.sin(angle)**2
            width = self.wall[:,None]*taper*.67
            points[:, :n] *= radius[...,None]
            points[:, n:] *= ((radius-width)/.90)[...,None]
        elif self.plan["shape"] == "ring":
            points[:, len(self.points) // 2:] *= ((1 - self.wall) / .90)[:, None, None]
        where = at[:, None] + a[:, None] * (points[..., 0] * half[:, None])[..., None] + b[:, None] * (points[..., 1] * half[:, None])[..., None]
        if self.broken:
            # Keep the pressure wave behind the fighters, even when a long
            # lens brings the foreground cheek across its widening rim.
            where += (where-eye)*(.34/np.maximum(away,.1))[:,None,None]
        if self.plan["shape"] == "puff" and not self.airy:  # a cloud lies in front of a leg, and is not cut by it
            where = where + back * np.minimum(.36, away * .16)[:, None, None]
        if self.lift is not None:  # all bright cores lie in front of all dark edges
            where = where + back * (self.lift * (.02 if self.plan["shape"] == "bolt" else 1.5 * self.half))[None, :, None]
        move_points(self.thing, where.reshape(-1, 3))

    def _ribbon(self, t, eye):
        """A band behind what moves. It is only there while something moves."""
        rows, long = [], self.life * (1.4 if self.plan["speed"] == "slow" else 1.0)
        ages = np.linspace(0, long, self.steps)
        paths = np.stack([np.atleast_2d(self.track(max(self.start, t - age))) for age in ages], 1) if t >= self.start else np.zeros((self.n, self.steps, 3))
        for path in paths:
            way = np.gradient(path, axis=0)
            fast = np.linalg.norm(way, axis=1) / (long / (self.steps - 1))
            across = np.cross(way, eye - path)
            across /= np.maximum(np.linalg.norm(across, axis=1, keepdims=True), 1e-6)
            away = np.linalg.norm(path - eye, axis=1)
            size = np.minimum(self.half * 1.5, away * .022) * self.taper * _soft((fast.mean() - .35) / 1.2) * _soft((away - .55) / .7)  # never a bar across the picture
            rows.append(np.stack([path - across * size[:, None], path + across * size[:, None]], 1).reshape(-1, 3))
        move_points(self.thing, np.concatenate(rows))


class Slash:
    """The crescent that a blade, a fist or a foot leaves in the air for a moment, as in drawn fights: bright at its front, thin and clear at its end."""

    STEPS = 16

    def __init__(self, where):
        n, bands = self.STEPS, 2
        faces = [(o + i * 2, o + i * 2 + 1, o + i * 2 + 3, o + i * 2 + 2) for o in range(0, bands * n * 2, n * 2) for i in range(n - 1)]
        grow = np.linspace(0, 1, n)
        solid = np.concatenate([np.repeat(grow ** 1.4 * much, 2) for much in (.62, 1.0)])
        solid[: 2 * n: 2] *= .25  # its inner edge is clear
        self.thing = mesh_object("slash", np.zeros((bands * n * 2, 3)), faces, _paint("slash", .999), smooth=False, where=where)
        self.thing.visible_shadow = False
        attribute = self.thing.data.attributes.new("tint", "FLOAT_COLOR", "POINT")
        attribute.data.foreach_set("color", np.concatenate([np.tile((1.25, 1.33, 1.48), (len(solid), 1)), solid[:, None]], 1).astype(np.float32).ravel())

    def show(self, a, b, much, eye):
        """a, b: the path of the elbow or the hilt and of the tip, STEPS points each, the newest last. much: 0 is nothing."""
        grow = np.linspace(0, 1, self.STEPS)
        long, away = b - a, np.linalg.norm(b - eye, axis=1)
        much = much * _soft((away - .45) / .6) * _soft((away[-5:].min() - .45) / .6)  # nothing is left of it once its front has passed the lens
        deep = (.46 * np.sin(math.pi * np.minimum(1, grow ** 1.25 * .86)) ** .8 * much)[:, None]
        edge = (.075 * grow ** 1.5 * much)[:, None]
        rows = [np.stack([a + long * (1.02 - deep), a + long * 1.02], 1), np.stack([a + long * (1.045 - edge), a + long * 1.045], 1)]
        move_points(self.thing, np.concatenate(rows).reshape(-1, 3))

    def hide(self):
        move_points(self.thing, np.zeros((2 * self.STEPS * 2, 3)))


def step_moments(frames, first, count, name):
    """[(frame of the shot, place)] at which a foot comes down after it was in the air and moved fast."""
    spots = np.array([frames[n]["limbs"][name] for n in range(first, min(first + count, len(frames)))]) if frames and name in frames[first]["limbs"] else np.zeros((0, 3))
    if len(spots) < 5:
        return []
    low = spots[:, 2].min()
    out = []
    for n in range(2, len(spots)):
        run = np.linalg.norm(spots[n, :2] - spots[max(0, n - 6), :2]) * 24 / min(6, n)
        if spots[n, 2] < low + .045 <= spots[n - 1, 2] and run > 1.0 and (not out or n - out[-1][0] > 4):
            out.append((n, spots[n] * (1, 1, 0), run))
    return out
