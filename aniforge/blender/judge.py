"""Looks at three quick drawings of a shot before the whole film is drawn, and says what is weak in them.

The camera (camera.py) looks for the best place that fits its words, but it only knows bodies as sticks and balls, and it has no eyes for colours.
Here a small picture is really drawn, and rays say to whom each spot of it belongs. So it can be measured whether the face is hidden, whether half
of somebody stands at the edge, whether the actor can be told from what is behind. If a shot is weak, other words for the camera and for the light
are tried in the same scene, and the best ones are proposed. Nothing is asked of a model, and no picture leaves this computer.
"""

import math

import bpy
import numpy as np
from mathutils import Vector

import motion
from camera import SIZES, NoPlace, View
from framing import FACE, WHOLE, axes
from face import COMIC, WEIGHT
from view import PARTS, WEAK, tidy

WIDE, HIGH = 64, 36  # spots of a picture for which a ray says what is there
WHEN = (.12, .88)  # the first and the last drawing, as shares of the shot. The one between them shows the moment that counts
COUNTS = (.25, .5, .25)
WORST = .65  # a fault that is only in one of the drawings still counts so much
BETTER = .60  # what is left of the faults in a new way to film it, at most
FINE = .12  # and with so little nobody has to look for anything better
DRAWN = 3  # how many of the ways to film a weak shot are drawn at most
# What a changed word costs, so that nothing is changed for nothing. The director has chosen the size with more care than the lens.
COSTS = {"show": .12, "size": .14, "side": .08, "height": .08, "lens": .05, "tilt": .04, "move": .08, "focus": .16, "light": .08, "shows": .08}
FLEETING = ("hit", "feet", "air", "ground")  # sparks, dust and snow are gone at once, so they hide nobody
SOFT = .7  # how solid a cloud without an edge is on average, compared with its middle
COLOUR = ("lost", "dark", "empty")  # what only a drawing can tell. Rays are enough for all other faults (`FAULTS` in shared/view.py)
# How large a head is in a picture, as a share of its height. Less than two thirds of it is too small to read.
HEADS = {"far": .036, "whole": .080, "half": .155, "face": .40, "detail": .60}
LAND = ("ground", "floor", "sky", "water", "grass", "edge", "wall", "ceiling")  # what may be near the camera without being in the way


def lab(rgb):
    """Colours as eyes compare them: (light, red against green, yellow against blue). rgb: from 0 to 1, as in a picture file."""
    c = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    xyz = c @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / (.9505, 1, 1.089)
    f = np.where(xyz > .008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def separation(colours, inside):
    """How different somebody is from what is around, all along the outline: the difference that two thirds of the outline have. Below 9 it is hard to see."""
    found, (high, wide) = [], inside.shape
    for dy, dx in ((0, 2), (2, 0)):  # two spots apart, because the spot between them has a bit of both
        a, b = inside[:high - dy, :wide - dx], inside[dy:, dx:]
        found.append(np.linalg.norm(colours[:high - dy, :wide - dx] - colours[dy:, dx:], axis=-1)[a != b])
    found = np.concatenate(found)
    return float(np.percentile(found, 35)) if len(found) > 5 else None


def rising(value, low, high):
    """0 up to `low`, 1 from `high` on."""
    return float(max(0.0, min(1.0, (value - low) / (high - low))))


def bodies(eye, ways, starts, ends, thick):
    """How far away the sticks and balls of a body are in many directions, or infinity. ways: one direction in each row, of length 1."""
    along, first = ends - starts, starts - eye
    b, c = ways @ along.T, np.maximum((along * along).sum(1), 1e-9)
    d, e = ways @ first.T, (first * along).sum(1)
    t = np.clip((d * b - e) / np.maximum(c - b * b, 1e-9), 0, 1)
    s = np.maximum(d + t * b, 0)
    gap = s * s - 2 * s * d - 2 * s * t * b + (first * first).sum(1) + 2 * t * e + t * t * c
    return np.where(gap < thick * thick, s, np.inf).min(1)


class Glance:
    """What can be seen in one picture: to whom every spot belongs, and how far away it is."""

    def __init__(self, play, look, frame, eye, axes, wide, step=1):
        """look: the camera. frame: of the shot. axes: right, up and ahead. wide: half the width of the picture at a distance of one metre. step: 2 for a rough look at every second spot."""
        self.play, self.look, self.frame, self.now = play, look, frame, look.first + frame
        self.eye, (self.right, self.up, self.ahead), self.wide, self.tall = np.asarray(eye, float), axes, wide, wide / look.aspect
        self.names, self.size, self.colours = list(play.actors), (HIGH // step, WIDE // step), None
        self.who, self.deep = np.full(self.size, -2, int), np.full(self.size, 99.0)  # whose spot it is: a number, -1 for something of the place, -2 for land and sky
        self.veil, self.veils = np.zeros(self.size), {}  # how much of a face is hidden behind what flies, from 0 to 1, and {name of an effect: its part in that}

    def _ways(self):
        high, wide = self.size
        x, y = np.meshgrid(2 * (np.arange(wide) + .5) / wide - 1, 1 - 2 * (np.arange(high) + .5) / high)
        ways = self.ahead + x[..., None] * self.right * self.wide + y[..., None] * self.up * self.tall
        return ways / np.linalg.norm(ways, axis=-1, keepdims=True)

    @classmethod
    def guessed(cls, play, look, frame):
        """What a camera would see, without moving anything in the scene: only the bodies, as sticks and balls."""
        turn, height, roll = look.place
        size = look.view["size"]
        eye, rise = look._look(look.shown[size][frame], turn, height, roll, size, k=frame)
        self = cls(play, look, frame, eye, axes(turn, rise, math.radians(roll)), math.tan(math.radians(look.fov) / 2), 2)
        ways = self._ways().reshape(-1, 3)
        for n, actor in enumerate(play.actors.values()):
            if actor is not look.through:
                far = bodies(self.eye, ways, *actor.frames[self.now]["bones"]).reshape(self.size)
                near = far < self.deep
                self.who[near], self.deep[near] = n, far[near]
        return self

    @classmethod
    def taken(cls, play, frame):
        """What the camera of the scene really sees."""
        play.frame(frame)
        scene, camera = play.studio.scene, play.studio.camera
        light = [swarm.thing for swarm in play.swarms if swarm.plan["at"] in FLEETING]  # hundreds of flakes in the way of every ray, and none of them hides anything
        for thing in light:
            thing.hide_viewport = True
        scene.view_layers[0].update()
        turned = camera.matrix_world.to_3x3()
        self = cls(play, play.look, frame, camera.matrix_world.translation, tuple(np.array(turned.col[i]) * (1 if i < 2 else -1) for i in range(3)), math.tan(camera.data.angle / 2))
        held = {n: actor.holder.thing.name for n, actor in enumerate(play.actors.values()) if actor.holder.thing}
        flying, layer, owners, eye = {thing.name for thing in play.around}, scene.view_layers[0].depsgraph, {}, Vector(self.eye)
        solid = {swarm.thing.name: (swarm.plan["name"], min(.98, swarm.clear * (SOFT if swarm.soft else 1))) for swarm in play.swarms if swarm.plan["at"] not in FLEETING}
        faces, ways = np.any([self.disc(actor.frames[self.now]["head"], .12 * actor.frames[self.now]["big"])[1] for actor in play.actors.values()], 0), self._ways()

        def ask(spot):
            way, start = Vector(ways[spot]), eye
            for _ in range(40):
                found, at, _, _, thing, _ = scene.ray_cast(layer, start, way)
                if not found or thing.name not in flying and not thing.hide_render and thing.visible_camera:
                    break
                if thing.name in solid and faces[spot]:  # one wisp hides nothing, and ten of them do
                    name, much = solid[thing.name]
                    self.veil[spot] += (1 - self.veil[spot]) * much
                    self.veils[name] = self.veils.get(name, 0) + much
                start = at + way * (.004 if thing.visible_camera else .02)  # it flies, was carried away for this shot, or lends the camera the eyes
            else:
                found = False
            if found and thing.name not in owners:
                owners[thing.name] = self._owner(thing, held)
            self.who[spot], self.deep[spot] = (owners[thing.name], (at - eye).length) if found else (-2, 99.0)
        rows, columns = np.indices(self.size)
        fourth = (rows % 2 == 0) & (columns % 2 == 0)
        for spot in zip(*np.nonzero(fourth)):  # every second spot in every second row, and its neighbours are the same
            ask(spot)
            block = tuple(slice(n, n + 2) for n in spot)
            self.who[block], self.deep[block] = self.who[spot], self.deep[spot]
        coarse, fine = self.who[::2, ::2], faces.reshape(HIGH // 2, 2, WIDE // 2, 2).any((1, 3))
        for a, b in (((slice(1, None),), (slice(None, -1),)), ((slice(None), slice(1, None)), (slice(None), slice(None, -1)))):  # but not at an outline and on a face
            other = coarse[a] != coarse[b]
            fine[a] |= other
            fine[b] |= other
        for spot in zip(*np.nonzero(np.kron(fine, np.ones((2, 2), bool)) & ~fourth)):
            ask(spot)
        for thing in light:
            thing.hide_viewport = False
        return self

    def _owner(self, thing, held):
        for n, name in enumerate(self.names):
            if thing.name.startswith(f"{name} ") or n in held and thing.name.startswith(held[n]) or thing.parent is not None and thing.parent == getattr(self.play.actors[name].person, "armature", None):
                return n
        return -2 if thing.name.startswith(LAND) else -1

    def draw(self, path):
        """Draws the picture, and keeps the colour of every spot."""
        self.play.studio.picture(path)
        image = bpy.data.images.load(str(path))
        wide, high = image.size
        pixels = np.empty(wide * high * 4, np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        k = wide // WIDE
        pixels = pixels.reshape(high, wide, 4)[::-1, :, :3][:HIGH * k, :WIDE * k].astype(float)
        self.colours = lab(pixels.reshape(HIGH, k, WIDE, k, 3).mean((1, 3)))

    def at(self, spot):
        """(x, y, how deep) of a place in the world, both from 0 to 1 inside the picture."""
        way = np.asarray(spot, float) - self.eye
        deep = float(way @ self.ahead)
        safe = max(.05, deep)
        return (float(way @ self.right) / (safe * self.wide) + 1) / 2, (1 - float(way @ self.up) / (safe * self.tall)) / 2, deep

    def disc(self, spot, radius):
        """(how much of a round spot in the world is inside the picture, the spots of the picture that it covers)."""
        x, y, deep = self.at(spot)
        high, wide = self.size
        r = max(.75, radius / (max(.05, deep) * self.wide) * wide / 2)
        rows, columns = np.mgrid[0:high, 0:wide]
        covered = (columns + .5 - x * wide) ** 2 + (rows + .5 - y * high) ** 2 <= r * r if deep > .05 else np.zeros((high, wide), bool)
        return min(1.0, float(covered.sum()) / max(1.0, math.pi * r * r)), covered

    def shares(self):
        """How much of the picture belongs to everybody who is there."""
        return {n: float((self.who == n).mean()) for n in range(len(self.names))}


class Judge:
    def __init__(self, play, before=None, after=None):
        """before, after: the `composition` at the end of the shot before and at the beginning of the next one, or None as long as nobody knows them."""
        self.play, self.before, self.after = play, before, after

    def _moments(self, look=None):
        """The first, the strongest and the last moment of a shot that are worth a drawing."""
        last, look = self.play.shot["frames"] - 1, look or self.play.look
        middle = min(last, max(0, round(look.moment * 24))) if isinstance(look, View) else last // 2
        first, late = (round(share * last) for share in WHEN)
        if middle <= first or middle >= late:
            middle = (first + late) // 2
        return first, middle, late

    # --- what is weak in one picture ---

    def faults(self, glance):
        """{fault: (how bad it is, whom it is about, who else)}"""
        play, look, view = self.play, glance.look, glance.look.view
        size, show, near = SIZES[view["size"]], view["show"], view["size"] in ("face", "detail")
        part, out, shares = show in PARTS, {}, glance.shares()
        name_of = {id(actor): name for name, actor in play.actors.items()}
        lead = glance.names.index(name_of[id(look.lead)])
        n = glance.now
        silent = (play.shot.get("light") or {}).get("from") == "silhouette"

        def add(fault, much, who=lead, other=None):
            if much > out.get(fault, (0,))[0]:
                out[fault] = round(much, 3), glance.names[who], None if other is None else glance.names[other]

        depth = {}
        for k, name in enumerate(glance.names):
            now, one = play.actors[name].frames[n], play.actors[name]
            if one is look.through:
                continue
            inside, disc = glance.disc(now["head"], .10 * now["big"])
            x, y, depth[k] = glance.at(now["head"])
            head = inside > .35 and float((glance.who[disc] == k).mean()) > .2 if disc.any() else False
            if shares[k] > .03 and inside <= .35:  # a body whose head is outside of the picture
                chest, hips = (glance.at(now[spot]) for spot in ("chest", "hips"))
                whole = all(0 < spot[0] < 1 and 0 < spot[1] < 1 for spot in (chest, hips))
                if k != lead:  # the hand that strokes somebody belongs into the picture, and so does its arm
                    add("cut", rising(shares[k], .02, .09) * (.35 if part or self._together(n) else 1.0), other=k)
                elif not (part and view["size"] == "detail" and not whole) and show != "eyes":
                    add("headless", rising(shares[k], .02, .09))
            if one not in look.seen or show == "eyes" or part or view["side"] == "behind":
                continue
            weight = 1.0 if k == lead else .7
            if inside > .35 and not head:
                front = np.bincount(glance.who[disc & (glance.who >= 0)], minlength=len(glance.names)) if (glance.who[disc] >= 0).any() else None
                other = int(front.argmax()) if front is not None and front.argmax() != k else None
                add("behind" if other is not None else "hidden", weight * (1.2 if size != WHOLE else .8), k, other)
            if head:
                add("veiled", weight * rising(float(glance.veil[disc].mean()), .25, .60), k)
                if one.part.person:  # the own arm, or what the hands hold. A hand on the face is nearer to it, and is meant
                    before = disc & (glance.who == k) & (glance.deep < depth[k] - .28 * now["big"])
                    add("hidden", weight * (1.2 if size != WHOLE else .8) * rising(float(before.sum()) / max(1, disc.sum()), *((.03, .18) if near else (.08, .35))), k)
            away, felt = View._away(glance.eye, now), WEIGHT.get(play.moods[name].feels(n - play.first), 0) if play.moods and size != WHOLE else 0
            if felt > 1:  # a feeling that matters, in a picture that is near enough to show it
                both = show == "all" and len(look.seen) > 1  # in a true profile eye and mouth can be read, and two who look at each other are seen like that
                add("unread", weight * (.5 + .2 * felt) * rising(away, *((92, 124) if both else (76, 110))), k)
            elif view["size"] != "far" and not self._hugs(name, n):  # who hugs somebody hides the face
                add("back", weight * .9 * rising(away, 98, 135) * (1.2 if size != WHOLE else .8), k)
            high = .25 * now["big"] / (max(.05, depth[k]) * 2 * glance.tall)
            add("small", .9 * rising(1 - high / HEADS[view["size"]], .34, .70), k)
        if part:  # the hand or the foot itself. Of feet that walk one is enough
            limbs = look.lead.frames[n]["limbs"]
            spots = [(limbs[limb], .10 * look.lead.size) for limb in ("lf", "rf") if limb in limbs] if show == "foot" and not look.strikes else None
            seen = False
            for spot, radius in spots or [look._part(n)]:
                inside, disc = glance.disc(spot, .6 * radius)
                share = lambda mine: float(mine[disc].mean()) if disc.any() else 0.0
                seen = seen or inside > .4 and (share(glance.who == lead) > .12 or look.strikes and share(glance.who >= 0) > .3)
            if not seen:
                add("hidden", .9)
        nearer = (glance.who == -1) & (glance.deep < .75 * depth.get(lead, 4.0))
        add("crowded", rising(float(nearer.mean()), .10, .30))
        for k in glance.names and range(len(glance.names)):  # somebody who fills the picture, although it is about somebody else
            if k != lead and play.actors[glance.names[k]] not in look.seen and play.actors[glance.names[k]] is not look.through:
                add("behind", rising(float(((glance.who == k) & (glance.deep < .8 * depth.get(lead, 4.0))).mean()), .14, .34), lead, k)
        if glance.colours is not None:
            self._colours(glance, add, lead, shares, near, part, silent)
        return out

    def _does(self, name, n):
        """The word for what somebody does at this frame."""
        act = self.play.actors[name].part.act_at(self.play.times[n])
        return motion.ACTIONS.get(act["move"], {}) if act else {}

    def _hugs(self, name, n):
        """Whether somebody holds somebody else in the arms at this frame."""
        return self._does(name, n).get("close", 9) < .4

    def _together(self, n):
        """Whether two people touch each other at this frame."""
        return any(self._does(name, n).get("kind") == "together" for name in self.play.actors)

    def _colours(self, glance, add, lead, shares, near, part, silent):
        """What only the drawing itself can tell."""
        play, look, n = self.play, glance.look, glance.now
        for k, name in enumerate(glance.names):
            if play.actors[name] in look.seen and shares[k] > .008:
                apart = separation(glance.colours, glance.who == k)
                if apart is not None:
                    add("lost", (1.0 if k == lead else .7) * rising(-apart, -10.0, -4.5), k)
        now = play.actors[glance.names[lead]].frames[n]
        inside, disc = glance.disc(now["head"] + now["face"] * .05 * now["big"], .09 * now["big"])
        mine = disc & (glance.who == lead)
        if SIZES[look.view["size"]] != WHOLE and not part and not silent and mine.any() and not self._hugs(glance.names[lead], n):
            add("dark", rising(-float(glance.colours[mine][:, 0].mean()), -19.0, -10.0))
        around = glance.colours[glance.who < 0]
        if len(around) > .25 * glance.who.size and not look.lies:  # whoever lies there has only the ground around
            long = max(.8, min(1.5, .6 + .2 * play.length))  # who looks at it for a long time wants to see something
            add("empty", long * (.55 if near else .8) * rising(-float(np.sqrt(((around - around.mean(0)) ** 2).sum(1).mean())), *((-9.0, -4.0) if near else (-11.5, -5.5))))

    def _like(self, glance, other):
        """Whether this picture is nearly the same as another one on the other side of a cut."""
        if other is None:
            return 0.0
        lead, place, way = self.composition(glance)
        name, was, then = other
        if name != lead or min(place[2], was[2]) <= 0:
            return 0.0
        size, moved = max(place[2], was[2]) / min(place[2], was[2]), math.hypot(place[0] - was[0], (place[1] - was[1]) * .6)
        angle = math.degrees(math.acos(max(-1, min(1, float(np.dot(way, then))))))
        return .9 * rising(-angle, -26, -12) * rising(-size, -1.65, -1.3) * rising(-moved, -.45, -.25)

    def composition(self, glance):
        """[whom the picture is about, where the head is and how large, which way the camera looks]"""
        look = glance.look
        name = next(name for name, actor in self.play.actors.items() if actor is look.lead)
        now = look.lead.frames[glance.now]
        x, y, deep = glance.at(now["head"])
        return [name, [round(float(v), 4) for v in (x, y, .25 * now["big"] / (max(.05, deep) * 2 * glance.tall))], [round(float(v), 4) for v in glance.ahead]]

    # --- the whole shot ---

    def weigh(self, glances):
        """(how weak the shot is, {fault: (how much, who, other)}). The moment that counts has the most weight."""
        total = {}
        if len(glances) > 1 and glances[1].look.daring:  # it waits for one moment, and before and after it somebody may leave the picture
            glances = glances[1:2]
        for fault, count, row in ((fault, count, row) for glance, count in zip(glances, COUNTS if len(glances) > 1 else (1.0,)) for fault, row in self.faults(glance).items()):
            total.setdefault(fault, []).append((count, *row))
        found = {fault: (round(max(sum(count * much for count, much, *_ in rows), WORST * max(rows, key=lambda row: row[1])[1]), 3), *max(rows, key=lambda row: row[1])[2:]) for fault, rows in total.items()}
        same = max(self._like(glances[0], self.before), self._like(glances[-1], self.after))
        if same:
            found["same"] = round(same, 3), self.composition(glances[0])[0], None
        return round(sum(much for much, *_ in found.values()), 3), {fault: row for fault, row in found.items() if row[0] > .05}

    def glances(self, folder, middle=False):
        """The three moments, or only the one in the middle. folder: where the drawings go."""
        out, names = [], getattr(self.play.effects, "names", set())
        flash = "impact_frame" in names
        names.discard("impact_frame")  # a black and white flash says nothing about the picture
        for number, frame in list(enumerate(self._moments(), 1))[1 if middle else 0:2 if middle else 3]:
            glance = Glance.taken(self.play, frame)
            glance.draw(folder / f"{number}.png")
            out.append(glance)
        if flash:
            names.add("impact_frame")
        return out

    def _ends(self, glances):
        return [self.composition(glance) for glance in (glances[0], glances[-1])]

    # --- other ways to film it ---

    def _ways(self, faults):
        """[(what it costs, {"view", "light", "focus"})]: other words that could help, without the words that stay as they are."""
        shot, look = self.play.shot, self.play.look
        view, light, out, two = tidy(shot["view"], len(self.play.actors)), shot.get("light") or {}, [], len(self.play.actors) > 1
        lead = next(name for name, actor in self.play.actors.items() if actor is look.lead)
        other = next((name for name in self.play.actors if name != lead), None)
        first, length = self.play.first / 24, shot["frames"] / 24
        large = any(motion.ACTIONS[act["move"]]["kind"] in ("attack", "air", "reaction", "travel") and first - .8 < act["start"] < first + length for act in shot["actions"])  # nobody understands these from a face

        def way(focus=None, light=None, dear=0.0, **words):
            new = tidy({**view, **words}, len(self.play.actors))
            changed = [key for key in new if new[key] != view[key]] + ["focus"] * (focus is not None) + ["light"] * (light is not None)
            if changed:
                out.append((dear + sum(COSTS[key] for key in changed), {**({"view": new} if new != view else {}), **({"focus": focus} if focus else {}), **({"light": light or None} if light is not None else {})}))
        part, size = view["show"] in PARTS or view["show"] == "eyes", view["size"]
        sides = [side for side in ("front", "quarter", "side") if not (side == "front" and view["show"] == "all" and two)] + ["partner"] * (view["side"] == "partner")
        heights = ("ground", "low", "level", "high")[size in ("face", "detail") and not part:]  # nobody looks good from right below the chin
        for side in sides:
            for height in heights:
                way(side=side, height=height)
        if {"cut", "behind"} & set(faults) and two and not part:
            for side in ("side", "quarter"):
                for height in ("low", "level", view["height"]):
                    way(show="all", side=side, height=height, size="whole" if size in ("whole", "far") else "half")
            for side in sides:
                way(side=side, lens="long")
                if not large:
                    way(side=side, size={"whole": "half", "half": "face"}.get(size, size))
        if "headless" in faults and part:
            way(size="half")
            way(size="half", side="side")
        moods, middle = self.play.moods, shot["frames"] // 2
        told = moods[lead].at(middle)[2] if moods else None  # somebody who winks is exchanged for somebody else only if nothing else helps
        if "behind" in faults and other and not shot["line"] and size in ("face", "half"):  # two who hold each other: one of the two faces can be seen
            for side in ("front", "quarter", "side"):
                way(focus=[other, lead], dear=.35 if told and {"one_eye", *COMIC} & set(told["more"]) else 0.0, side=side)
        if ("small" in faults or "same" in faults) and not large:
            for side in sides:
                way(side=side, size={"far": "whole", "whole": "half", "half": "face"}.get(size, size))
        if set(COLOUR) & set(faults) and self.play.studio.place:
            for word in ("backlight", "front", "natural"):
                if word != light.get("from", "natural"):
                    way(light={**{key: value for key, value in light.items() if key != "from"}, **({"from": word} if word != "natural" else {})})
            if light.get("tone") in ("dark", "cold", "pale"):
                way(light={key: value for key, value in light.items() if key != "tone"})
        return list({str(sorted(words.items(), key=str)): (cost, words) for cost, words in out}.values())

    def _guess(self, cost, words):
        """How weak the shot would be in other words, as far as the bodies tell. None if no place for the camera fits them."""
        play, shot = self.play, {**self.play.shot, **words}
        if "view" not in words and "focus" not in words:
            return cost
        try:
            look = View({**shot, "struck": play.hits, **({"seen_at": play.seen_at} if play.slow else {})}, play.actors, shot["focus"], play.jolts[0], play.studio.walls(), play.look.aspect, rough=True)
        except NoPlace:
            return None
        much, _ = self.weigh([Glance.guessed(play, look, frame) for frame in self._moments(look)])
        return cost + much + .3 * sum(look.terms.values()) + .25 * (look.place[1] != look.view["height"])  # it may say one thing and show another

    def _filmed(self, words, folder, middle=False):
        """Films the shot in these words: (how weak it is, its faults, what the shots beside it are compared with), or None if no place for the camera fits them. middle: a single drawing is enough."""
        self.play.refilm(bare=middle, **words)
        if not isinstance(self.play.look, View):
            return None
        glances = self.glances(folder, middle)
        return *self.weigh(glances), self._ends(glances)

    def improve(self, folder, may=True):
        """Judges the shot, and tries to film it better if it is weak. folder: where the drawings go. may: False if it has to stay as it is.

        Returns {"total", "faults", "words": what to change or None, "after": the total with these words, "ends": the `composition` of the first and of the last picture, with which the shots beside it are compared}."""
        play = self.play
        glances = self.glances(folder)
        total, faults = self.weigh(glances)
        out = {"total": total, "faults": faults, "words": None, "ends": self._ends(glances)}
        if total < WEAK or not may:
            return out
        old, trial, clear, best = {key: play.shot.get(key) for key in ("view", "light", "focus", "shows")}, folder / "try", {}, None
        trial.mkdir(exist_ok=True)

        def keep(cost, words, made):
            for picture in trial.glob("*.png"):
                picture.replace(folder / picture.name)
            return made[0] + cost, words, *made
        if "veiled" in faults:  # first of all the face has to be seen. What else is weak can be told only then
            thick = {name: sum(glance.veils.get(name, 0) for glance in glances) for glance in glances for name in glance.veils}
            clear = {"shows": [row for row in old["shows"] or () if thick.get(row["effect"]["name"], 0) < .3 * max(thick.values())]}
            made = self._filmed({**old, **clear}, trial)
            if made and made[0] + COSTS["shows"] < total:
                best, faults = keep(COSTS["shows"], clear, made), made[1]
            else:
                clear = {}
        if best is None or best[2] >= WEAK:
            extra, ways, camera = sum(COSTS[key] for key in clear), self._ways(faults), lambda words: "light" not in words
            likely = sorted(((guess, cost, words) for cost, words in ways if camera(words) and (guess := self._guess(cost, words)) is not None), key=lambda one: one[0])[:DRAWN]
            if set(COLOUR) & set(faults):  # only a drawing can tell whether other light helps, or another background
                likely = [(made[0] + cost, cost, words) for _, cost, words in [*((0, *one) for one in ways if not camera(one[1])), *likely] if (made := self._filmed({**old, **clear, **words}, trial, middle=True))]
                likely.sort(key=lambda one: one[0])
            for _, cost, words in likely[:DRAWN]:
                made = self._filmed({**old, **clear, **words}, trial)
                if made and made[0] + cost + extra <= BETTER * total and (best is None or made[0] + cost + extra < best[0]):
                    best = keep(cost + extra, {**clear, **words}, made)
                    if made[0] <= FINE:
                        break
        if best:
            _, out["words"], out["after"], _, out["ends"] = best
        for picture in trial.glob("*.png"):
            picture.unlink()
        trial.rmdir()
        return out
