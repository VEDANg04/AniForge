"""The camera of a directed shot that is described in words (shared/view.py).

The words say what the picture shows, how large, from where, how high, through which lens and how the camera moves. From them follow many
possible places. For each one it is measured what can be seen: whether somebody or a wall stands in between, whether the face is turned
away, whether arms and legs can be read, how much of the place is behind it. The best place is taken.

The bodies have moved before, so everything is known for every frame. Nobody is ever filmed from the feet upwards.
"""

import math

import numpy as np
from mathutils import Vector

from framing import FACE, FPS, HALF, WHOLE, axes, ease, landing_view, smooth, stand
from moves import tipped
from view import NEARER, PARTS, presentation, tidy

FOV = {"extreme": 90.0, "wide": 64.0, "normal": 40.0, "long": 21.0}
FILL = {"far": .50, "whole": .82, "half": .92, "face": .80, "detail": .66}  # the share of the picture that the subject may fill
ROOM = {"far": .10, "whole": .11, "half": .14, "face": .13}  # the share of the picture by which somebody stands aside, so that there is room in front of the eyes
CLOSER = 1.35  # how much larger a face, an eye or a hand gets when the camera goes nearer: there is no smaller size than these
NEAR = {"far": 2.2, "whole": 1.0, "half": .62, "face": .46, "detail": .30}  # metres that the camera stays away from it at least
LEVEL = {"ground": .16, "low": .42}  # height of the camera, for a grown-up
LOWEST = .13  # metres above the ground
RISE = {"high": -33.0, "top": -74.0}  # degrees that it looks up
UP_AT_A_FACE, UP_AT_A_PART = {"ground": 36.0, "low": 22.0}, {"ground": 20.0, "low": 12.0}  # a hand from straight below is only a hand in front of the sky
TILT = {"none": 0.0, "slight": 7.0, "strong": 16.0}
SIZES = {"far": WHOLE, "whole": WHOLE, "half": HALF, "face": FACE, "detail": FACE}
EDGE = {WHOLE: .9, HALF: .6, FACE: .3}  # how much it disturbs if a part of somebody else stands at the edge of the picture
LIMBS = {"hand": ("lh", "rh"), "foot": ("lf", "rf")}
COMES_FROM = {"rise": {"ground": "ground", "low": "ground", "level": "low", "high": "low", "top": "level"}, "sink": {"ground": "level", "low": "high", "level": "high", "high": "top", "top": "top"}}
# How much of a fault makes a place useless, and how the app says that.
USELESS = {"decent": (.5, "it would look at somebody from the feet upwards"), "hidden": (2.4, "somebody stands in front of it"), "wall": (2.0, "a wall is in the way"), "inside": (2.0, "it would be inside somebody")}


class NoPlace(Exception):
    """No place for the camera fits the words. A simple camera is used."""


def round_turn(angle):
    return (angle + 180) % 360 - 180


def worn(person):
    """The design of somebody who wears clothes. A fox has the same fields, but they mean nothing there."""
    design = getattr(person, "design", None) or {}
    return design if design.get("stance") in ("person", "upright") else {}


def skirted(person):
    """Whether no camera may look at somebody from below: in a dress, or an imported character, of whose clothes we know nothing."""
    return type(person).__module__ == "imported" or worn(person).get("outfit") == "dress"


def gaps(eye, spot, starts, ends):
    """How near the line from the eye to a spot comes to each of several bones: (metres, how far along the line, 0 to 1)."""
    d1, d2, r = spot - eye, ends - starts, eye - starts
    a, e, f = float(d1 @ d1), np.einsum("ij,ij->i", d2, d2), np.einsum("ij,ij->i", d2, r)
    b, c = d2 @ d1, r @ d1
    e = np.maximum(e, 1e-9)
    under = a * e - b * b
    s = np.where(under > 1e-9, np.clip((b * f - c * e) / np.maximum(under, 1e-9), 0, 1), 0.0)
    t = np.clip((b * s + f) / e, 0, 1)
    s = np.clip((b * t - c) / max(a, 1e-9), 0, 1)
    away = (eye + d1 * s[:, None]) - (starts + d2 * t[:, None])
    return np.linalg.norm(away, axis=1), s


def strike_obstruction(eye, spot, bones):
    """Estimated overlap with the defender, excluding the actual contact surface."""
    starts, ends, radius = bones
    eye, spot = np.asarray(eye), np.asarray(spot)
    distances, along = gaps(eye, spot, starts, ends)
    before = (1 - along) * np.linalg.norm(spot - eye) > .085
    return float(np.sum(np.maximum(0., 1.12 - distances[before] / radius[before])))


class View:
    def __init__(self, shot, actors, focus, moment, walls=None, aspect=16 / 9, rough=False):
        """actors: {name: Actor}, whose `points` and `frames` have been worked out for every frame. walls: a tree of the scenery for rays, or None.
        rough: only to compare words with each other. It finds a good place, but looks at fewer places and moments, and has no path."""
        self.shot, self.aspect, self.walls, self.roll, self.rough = shot, aspect, walls, 0.0, rough
        self.view = view = tidy(shot["view"], len(actors))
        self.first, self.count = (shot.get("take") or {"first": 0})["first"], shot["frames"]
        self.lead = actors[focus[0]]
        self.presentation = (shot.get("take") is not None and len(actors) == 1 and view["show"] == "one"
                             and self.lead.holder.thing is not None and self.lead.holder.thing.hold == "sheet"
                             and presentation(shot["actions"]))
        self.other = next((one for name, one in actors.items() if one is not self.lead and (len(focus) < 2 or name == focus[1])), None)
        if view["show"] == "partner" and self.other:
            self.lead, self.other = self.other, self.lead
        self.actors = list(actors.values())
        self.seen = self.actors if view["show"] == "all" else [self.lead]
        self.names = {id(one): name for name, one in actors.items()}
        self.frames = range(self.first, self.first + self.count)
        self.through = self.other if view["side"] == "partner" else None  # who lends the camera the eyes, and cannot be seen
        self.limb = self._limb()
        self.size, self.blows = self.lead.size, [act for act in self.lead.part.acts if act["entry"].get("limb") and self._during(act)]
        inside = lambda times: [time for time in times if 0 < time < self.count / FPS - .1]
        waited = inside((*(hit[0] for hit in shot.get("struck", ())), *self._peaks()))
        self.moment = (waited + inside([moment]) + [.45 * self.count / FPS])[0]
        # It stands still and waits for something that comes at the audience, or strikes. Before and after that moment this may leave the picture.
        self.daring = bool(waited) and (view["side"] == "partner" or view["move"] == "still" and (view["lens"] == "extreme" or self.strikes))
        self.reach = self._reach()
        self.gaze = np.mean([self.lead.frames[n]["face"] + self.lead.frames[n]["ahead"] for n in self.frames], 0) / 2
        if self.presentation:
            self.gaze = np.array(self.lead.ahead)
        self.lies = np.mean([tipped(self.lead.poses[n]) > 50 for n in self.frames]) > .6
        self.fov = FOV[view["lens"]]
        self.leaps = {id(one): self._leaps(one.poses) for one in self.seen} if SIZES[view["size"]] == WHOLE else {}
        self.touched = self._touched()
        self.room = 1.0
        self.shown = {size: [self._what(n, size) for n in self.frames] for size in {view["size"], NEARER[view["size"]]}}
        self.sample = sorted({round(f * (self.count - 1)) for f in ((0, .25, .5, .75, 1) if not rough else (.12, .88))} | {min(self.count - 1, round(self.moment * FPS))})
        self.place = self._best()
        if not rough:
            # Each shot can render on its own. Recreate the end of the
            # frontal shot from the same poses, without a previous render.
            start = None
            before = shot["take"].get("from_front") if self.presentation and view["move"] == "orbit" else None
            if before:
                prior = dict(shot, view=before["view"], frames=before["frames"],
                             take={"first": before["first"], "frames": shot["take"]["frames"]})
                try:
                    last = View(prior, actors, focus, 0, walls, aspect)
                    start = [part[-1] for part in last.path]
                except NoPlace:
                    pass  # The earlier shot used a fallback camera.
            self._plan(start)

    # --- what has to be in the picture ---

    def _peaks(self):
        """The moments of this picture for which somebody has waited, if nobody is hit: a blow misses, the foot meets the ball, a hand lets go, or somebody is highest in the air."""
        seen_at = self.shot.get("seen_at") or (lambda body: body - self.first / FPS)  # in slow motion the film is later than the bodies
        out = [seen_at(act["start"] + act["entry"][fact]) for act in self.lead.part.acts for fact in ("release", "contact") if act["entry"].get(fact) is not None and (fact == "release" or act in self.blows)]
        top = max(self.frames, key=lambda n: self.lead.poses[n]["up"])
        return sorted(out) + [(top - self.first) / FPS] * (self.lead.poses[top]["up"] > .12)

    def _during(self, act):
        """Whether an action is seen in this picture. Its time counts from the beginning of the whole action."""
        if self.shot.get("seen_at"):
            return self.shot["seen_at"](act["start"]) * FPS < self.count and self.shot["seen_at"](act["start"] + act["entry"]["seconds"]) > 0
        return act["start"] * FPS < self.first + self.count and (act["start"] + act["entry"]["seconds"]) * FPS > self.first

    def _reach(self):
        """How far a blow comes towards the one who lends the camera the eyes. The camera stays just out of it, so the blow comes at the audience and does not go through it."""
        if self.through is None or not self.blows:
            return 0.0
        far = 0.0
        for n in self.frames:
            now = self.lead.frames[n]
            way = self.through.frames[n]["head"] - now["chest"]
            tips = [*now["limbs"].values(), *(now["thing"] if now["thing"] is not None else ())]
            far = max([far, *(float((tip - now["chest"]) @ way) / max(1e-6, float(np.linalg.norm(way))) for tip in tips)])
        return min(far + .16, 1.9 * self.lead.size)

    def _limb(self):
        """The hand or foot that the picture is about: the one that strikes, that holds something, or that moves most."""
        self.strikes = False
        if self.view["show"] not in LIMBS:
            return None
        pair = LIMBS[self.view["show"]]
        for act in self.lead.part.acts:
            limb = act["entry"].get("limb") or (pair[1] if act["move"] in {"foot": ("kick_ball", "overhead_kick"), "hand": ("throw", "bat")}[self.view["show"]] else None)
            if limb in pair and self._during(act):
                self.strikes = True
                return limb
        thing = self.lead.holder.thing
        if self.view["show"] == "hand" and thing is not None and (thing.weapon or thing.hold in ("palm", "sheet", "body")):
            return "rh"  # the hand on the hilt or on the strings
        frames = [self.lead.frames[n] for n in self.frames]
        if pair[0] not in frames[0]["limbs"]:
            return pair[0]

        def busy(limb):  # it moves, or it is stretched out while the other one hangs down
            way = sum(float(np.linalg.norm(b["limbs"][limb] - a["limbs"][limb])) for a, b in zip(frames, frames[1:]))
            return way + (1.6 * float(np.mean([np.linalg.norm(one["limbs"][limb] - one["hips"]) for one in frames])) if limb in LIMBS["hand"] else 0)
        return max(pair, key=busy)

    def _touched(self):
        """The one whose head the hand of the picture comes near, or None."""
        if self.other is None or self.other is self.through or self.view["show"] not in ("hand", "object"):
            return None
        middle = self.first + self.count // 2
        return self.other if float(np.linalg.norm(self.other.frames[middle]["head"] - self._part(middle)[0])) < .62 * self.size else None

    def _part(self, n):
        """(middle, radius) of the hand, foot or object that the picture is about."""
        frame = self.lead.frames[n]
        if self.view["show"] == "object" and frame["thing"] is not None:
            low, high = frame["thing"].min(0), frame["thing"].max(0)
            return (low + high) / 2, max(.10, float(np.linalg.norm(high - low)) * .42)
        limb = self.limb or "rh"
        if limb in ("lf", "rf") and not self.strikes and "hips" in frame:  # feet that walk: both of them, and the ground below
            return np.array((frame["hips"][0], frame["hips"][1], .20 * self.size)), .36 * self.size
        return frame["limbs"].get(limb, frame["head"]), (.13 if limb in ("lh", "rh") else .17) * self.size

    def _what(self, n, size):
        """The points that have to be in the picture at this frame."""
        show, frame = self.view["show"], self.lead.frames[n]
        if show == "eyes":
            across = np.cross(frame["face"], (0, 0, 1))
            across = across / max(1e-6, np.linalg.norm(across)) * .088 * frame["big"]
            return np.array([frame["eyes"] + across, frame["eyes"] - across, frame["eyes"] + (0, 0, .03 * frame["big"]), frame["eyes"] - (0, 0, .03 * frame["big"])])
        if show in PARTS and size in ("half", "detail", "face"):
            middle, wide = self._part(n)
            points = [middle + wide * np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])]
            if size != "detail":
                points.append(self.lead.points[n][FACE])
            if self.touched is not None:
                points.append(self.touched.points[n][FACE])  # a hand that touches somebody says nothing without them
            return np.concatenate(points)
        rows = []
        for one in self.seen:
            for k in self.leaps.get(id(one), {}).get(n, (self._there(one, n),)):
                rows.append(one.points[k][SIZES[size]])
        return np.concatenate(rows)

    def _leaps(self, poses):
        """{frame: (take-off, highest point, landing)} for somebody in the air. The camera waits on the ground, or nobody would see a jump."""
        out, last, n = {}, self.first + self.count - 1, self.first
        while n <= last:
            end = n
            while end <= last and poses[end]["up"] > .03:
                end += 1
            if end > n:
                top = max(range(n, end), key=lambda k: poses[k]["up"])
                if poses[top]["up"] > .12:
                    out |= dict.fromkeys(range(n, end), (max(self.first, n - 1), top, min(last, end)))
            n = end + 1
        return out

    def _there(self, one, n):
        """The frame that counts for this body: the camera does not go along with whoever leaves the picture, and waits for whoever comes in."""
        for action in self.shot["actions"]:
            to, begin = (action.get("how") or {}).get("to"), round(action["start"] * FPS)
            if action["who"] == self.names[id(one)] and to == "out":
                n = min(n, max(self.first, begin + 8))
            elif action["who"] == self.names[id(one)] and to == "in":
                n = max(n, min(self.first + self.count - 1, begin + round((action["how"].get("seconds") or 1.6) * FPS) - 8))
        return n

    # --- where the camera could stand ---

    def _turns(self, anywhere=False):
        """Directions that fit the words, as (degrees round the stage, how far that is from the wish). anywhere: all others too, because none of these is good."""
        side, middle = self.view["side"], self.lead.frames[self.first + min(self.count - 1, round(self.moment * FPS))]
        if self.view["show"] == "all" and len(self.seen) > 1:
            ahead = 1 if self.lead.frames[self.first]["head"][0] < self.other.frames[self.first]["head"][0] else -1  # to which side the lead looks
            bases = {"front": (0,), "side": (0,), "quarter": (-38, 38), "behind": (-66 * ahead,), "partner": (66 * ahead,)}[side]
        elif side == "partner" and self.other:
            way = self.other.frames[self.first]["head"] - self.lead.frames[self.first]["head"]
            bases = (math.degrees(math.atan2(way[0], -way[1])),)
        else:
            # Use the standing direction across cuts. A shoulder turn while
            # lifting an object should not turn the camera along with it.
            ahead = self.lead.ahead if self.presentation else middle["ahead"]
            if self.blows and self.other:  # whoever strikes may spin round, but the blow goes to the other one
                ahead = self.other.frames[self.first]["hips"] - self.lead.frames[self.first]["hips"]
            facing = math.degrees(math.atan2(ahead[0], -ahead[1]))
            if self.lies:  # beside the body, never along it
                side = "quarter" if side in ("quarter", "behind") else "front"
            bases = {"front": (facing,), "quarter": (facing - 35, facing + 35)}[side] if self.lies else {"front": (facing,), "quarter": (facing - 42, facing + 42), "side": (facing - 84, facing + 84), "behind": (facing - 152, facing + 152)}[side]
        if anywhere:
            return [(turn, min(60, *(abs(round_turn(turn - base)) for base in bases))) for turn in range(-88, 89, 11)]
        out = []
        for base in bases:
            for off in (0, -10, 10, -20, 20, -32, 32) if not self.rough else (0, -20, 20):
                turn = round_turn(base + off)
                # With two people the camera stays on its side of the stage, so nobody changes from left to right at a cut.
                beyond = max(0.0, abs(turn) - (92 if len(self.actors) > 1 else 115))
                if beyond < 30:
                    limit = 92 if len(self.actors) > 1 else 115
                    out.append((max(-limit, min(limit, turn)), abs(off) + 1.5 * beyond))
        if not out:  # nothing on this side of the stage: as near as possible
            out = [(math.copysign(92, round_turn(base)), 40) for base in bases]
        return out

    def _heights(self):
        at = self.view["height"]
        if at == "ground" and any(worn(one.person).get("body") in ("girl", "boy") for one in self.seen):
            at = "low"
        if at in ("ground", "low") and any(skirted(one.person) for one in self.actors):
            at = "level"
        if self.lies and SIZES[self.view["size"]] != WHOLE and self.view["show"] not in PARTS:  # a face that looks at the sky
            return [("high", .1), ("top", 0.0), (at, .4)]
        if "faces" in self.shot and at == "level" and self.view["show"] == "one" and SIZES[self.view["size"]] != WHOLE and not any(skirted(one.person) for one in self.actors):
            if np.mean([self.lead.frames[n]["face"][2] for n in self.frames]) < -.55:  # from the level of the eyes nobody sees a face that looks at the ground, but only the top of a head
                return [("low", 0.0), (at, .5)]
        return [(at, 0.0), ({"ground": "low", "low": "level", "level": "high", "high": "level", "top": "high"}[at], .8)]

    def _comes_from(self, height):
        """The height at which a rising or sinking camera begins."""
        begin = COMES_FROM[self.view["move"]][height]
        return "low" if begin == "ground" and self._heights()[0][0] != "ground" else begin

    def _look(self, points, turn, height, roll, size, rise=None, k=None, closer=1.0):
        """(place, degrees that the camera looks up) for these points. height: a word. rise: the angle, if it is known already. k: the frame, if the points are those of one frame. closer: how much larger they are than usual."""
        fov, fill, least = self.fov, FILL[size] * closer, max(NEAR["detail" if closer > 1 else size] * (.5 + .5 * self.size), self.reach)
        turned, middle = math.radians(roll), (points.min(0) + points.max(0)) / 2

        def place(up):
            at = stand(points, turn, up, fov, fill, least, self.aspect, .5, turned)
            if len(self.seen) > 1 or self.view["show"] in PARTS or self.through or size not in ROOM or self.lies:
                return at
            right, _, ahead = axes(turn, up)
            wide = 2 * float((middle - at) @ ahead) * math.tan(math.radians(fov) / 2)
            return at + right * wide * self.room * ROOM[size] * max(-1.0, min(1.0, 1.5 * float(self.gaze @ right)))
        if rise is not None:
            return place(rise), rise
        rise = RISE.get(height) or SIZES[size] == FACE and (UP_AT_A_PART if self.view["show"] in PARTS else UP_AT_A_FACE).get(height)  # a face is seen from above or below by an angle, and a body from a height
        if not rise:
            level, rise = LEVEL.get(height, 0) * (.4 + .6 * self.size) or self._eyes(size, points, k), 0.0
            if self.reach and height in ("level", "low"):  # where the eyes are at which the blow is aimed, or a little below them
                now = self.first + min(self.count - 1, round(self.moment * FPS))
                level = max(LOWEST, float(self.through.frames[now]["head"][2]) - (.20 * self.size if height == "low" else 0))
            for _ in range(5):
                at = place(rise)
                flat = max(.12, math.hypot(*(middle - at)[:2]))
                rise = max(-60.0, min(46.0, math.degrees(math.atan2(middle[2] - level, flat))))
        at = place(rise)
        if at[2] < LOWEST:  # a foot on the ground: the camera stands beside it
            at[2] = LOWEST
            rise = math.degrees(math.atan2(middle[2] - LOWEST, max(.12, math.hypot(*(middle - at)[:2]))))
        return at, rise

    def _eyes(self, size, points, k):
        """How high eye level is: the eyes for a face, which may sink or rise, the middle of a hand, and the chest for a whole body."""
        if self.view["show"] in PARTS and size == "detail":
            return float(points[:, 2].mean()) + .04
        heads = [float(self.lead.frames[n]["head"][2]) for n in self.frames]
        if SIZES[size] != WHOLE:
            return (np.mean(heads) if k is None else heads[k]) + .02
        return max(.62 * np.mean(heads), np.mean(heads) - .45 * self.size)

    # --- what can be seen from there ---

    def _hidden(self, eye, frame, spot, owner, soft=1.0):
        """1 if a body stands between the camera and a spot, or the camera is inside a body. soft: how thick the own body counts, which is always near the spot."""
        for one in self.actors:
            if one is self.through:
                continue
            starts, ends, wide = one.frames[frame]["bones"]
            near, along = gaps(eye, spot, starts, ends)
            clear = (along > .97) if one is owner else (along > .985)  # the surface of the spot itself does not hide it
            if np.any((near < wide * (soft if one is owner else 1.0)) & ~clear):
                return 1.0
        return 0.0

    def _in_front(self, eye, frame, spot, turn, rise, roll):
        """The share of the picture that is covered by the bodies of others who stand nearer than the hand or the foot that it is about."""
        right, up, ahead = axes(turn, rise, math.radians(roll))
        wide, deep, covered = math.tan(math.radians(self.fov) / 2), .85 * float((spot - eye) @ ahead), 0
        others = [one.frames[frame]["bones"] for one in self.actors if one is not self.lead and one is not self.through]
        if not others or deep < .05:
            return 0.0
        spots = [(x, y) for x in (-.8, -.4, 0, .4, .8) for y in (-.75, -.25, .25, .75)]
        for x, y in spots:
            end = eye + (ahead + right * x * wide + up * y * wide / self.aspect) * deep
            covered += any(np.any(gaps(eye, end, starts, ends)[0] < thick) for starts, ends, thick in others)
        return covered / len(spots)

    def _wall(self, eye, spot):
        """Whether something of the place stands between the camera and a spot."""
        if self.walls is None:
            return 0.0
        way = spot - eye
        long = float(np.linalg.norm(way))
        found = self.walls.ray_cast(Vector(eye), Vector(way / long), long - .25)
        return float(found[0] is not None and found[0].z > .08)

    def _upright(self, turn, height):
        """How far the camera is turned about its own axis for somebody who lies there: half of the way, so that the body goes across the picture. Quite upright, it would seem to stand in front of a wall."""
        if not self.lies or height not in RISE or SIZES[self.view["size"]] == WHOLE:
            return 0.0
        now = self.lead.frames[self.first + self.count // 2]
        right, up, _ = axes(turn, RISE[height])
        along = now["head"] - now["hips"]
        return -.5 * math.degrees(math.atan2(float(along @ right), float(along @ up)))

    def _place_behind(self, eye, turn, rise, roll, fov):
        """The share of the picture in which something of the place can be seen, and not only ground and sky."""
        if self.walls is None:
            return .5
        right, up, ahead = axes(turn, rise, math.radians(roll))
        t, found = math.tan(math.radians(fov) / 2), 0
        spots = [(x, y) for x in (-.8, -.4, 0, .4, .8) for y in (-.3, .2, .7)]
        for x, y in spots:
            way = Vector(ahead + right * x * t + up * y * t / self.aspect).normalized()
            if hasattr(self.walls, "seen"):  # a place in words knows better what is a thing and what is only land
                found += self.walls.seen(eye, way)
                continue
            hit = self.walls.ray_cast(Vector(eye), way, 40)
            found += hit[0] is not None and hit[0].z > .25 and hit[3] > 1.2
        return found / len(spots)

    def _indecent(self, eye, frame):
        """Nobody is filmed from the feet upwards: neither lying nor sitting with the legs towards the camera, nor from below in a dress."""
        for one in self.actors:
            now = one.frames[frame]
            if one is self.through or "knees" not in now:
                continue
            hips, way, pose = now["hips"], eye - now["hips"], one.poses[frame]
            long = float(np.linalg.norm(way))
            above, legs = math.degrees(math.asin(max(-1, min(1, way[2] / long)))), now["knees"] - hips
            toward = math.degrees(math.acos(max(-1, min(1, float(legs @ way) / max(1e-6, long * float(np.linalg.norm(legs)))))))
            down = tipped(pose) > 50 or hips[2] < .4 * one.size and eye[2] < now["head"][2] - .3 * one.size and self.view["size"] != "detail"
            if down and above < 24 and toward < 46:
                return True
            if skirted(one.person) and eye[2] < .75 * hips[2]:
                return True
        return False

    def _cut_off(self, points, eye, turn, rise, roll):
        """How much a body disturbs of which only a part is in the picture, from 0 to 1: a large back in front is worse than a small foot far away."""
        right, up, ahead = axes(turn, rise, math.radians(roll))
        way, wide = points - eye, math.tan(math.radians(self.fov) / 2)
        deep = np.maximum(way @ ahead, .05)
        flat = np.stack([(way @ right) / (wide * deep), (way @ up) * self.aspect / (wide * deep)])
        low, high = np.maximum(flat.min(1), -1), np.minimum(flat.max(1), 1)
        if np.all(np.abs(flat) <= 1.02) or np.any(low >= high) or not np.any(way @ ahead > .05):
            return 0.0  # all of it or nothing
        return min(1.0, 2.5 * float(np.prod(high - low)) / 4)

    @staticmethod
    def _away(eye, now):
        """Degrees between where somebody looks and the way to the camera. 0: straight into it."""
        way = eye - now["head"]
        return math.degrees(math.acos(max(-1, min(1, float(now["face"] @ way) / max(1e-6, float(np.linalg.norm(way)))))))

    def _judge(self, turn, height, roll):
        """How bad a place is. 0 would be perfect."""
        view, size, terms = self.view, self.view["size"], {}

        def add(name, much):
            terms[name] = terms.get(name, 0.0) + much
        looks = []
        for k in self.sample:
            for turned in (turn,) if view["move"] != "orbit" else (turn - 22, turn + 22):
                eye, rise = self._look(self.shown[size][k], turned, height, roll, size, k=k)
                if view["move"] in COMES_FROM:  # nothing may be in front of it on the way either
                    begin = self._look(self.shown[size][k], turned, self._comes_from(height), roll, size, k=k)[1]
                    rise = begin + (rise - begin) * ease(1.08 * k / max(1, self.count - 1))
                    eye = self._look(self.shown[size][k], turned, height, roll, size, rise=rise)[0]
                looks.append((k, eye, rise, turned))
        share = 1 / len(looks)
        for k, eye, rise, turned in looks:
            n = self.first + k
            if self._indecent(eye, n):
                add("decent", 12 * share)
            if eye[2] < .10:
                add("ground", 3 * share)
            inside = min(float(np.min(gaps(eye, eye + 1e-3, *one.frames[n]["bones"][:2])[0] - one.frames[n]["bones"][2])) for one in self.actors if one is not self.through) if any(one is not self.through for one in self.actors) else 1
            if inside < .10:
                add("inside", 6 * share)
            for one in self.seen:
                now, weight = one.frames[n], 1.0 if one is self.lead else .7
                if view["show"] in PARTS:
                    spot, _ = self._part(n)
                    add("hidden", 3 * share * self._hidden(eye, n, spot, one, .7))
                    add("front", 2.0 * share * max(0.0, self._in_front(eye, n, spot, turned, rise, roll) - .10))
                    if size == "half":
                        add("hidden", 1.2 * share * self._hidden(eye, n, now["head"], one, .8))
                    if view["show"] != "foot" and self.lead.holder.thing is not None and self.lead.holder.thing.hold == "body":  # strings are seen from the front
                        way = (eye - now["chest"])[:2]
                        turned_away = math.degrees(math.acos(max(-1, min(1, float(now["ahead"][:2] @ way) / max(1e-6, float(np.linalg.norm(way)))))))
                        add("face", 1.6 * share * max(0.0, min(1.0, (turned_away - 40) / 40)))
                    if self.touched is not None:  # and not their back, which would hide the hand
                        them = self.touched.frames[n]
                        add("hidden", 1.2 * share * self._hidden(eye, n, them["head"] + them["face"] * .05, self.touched, .8))
                        add("face", 1.6 * share * max(0.0, min(1.0, (self._away(eye, them) - 70) / 45)))
                else:
                    add("hidden", 3 * share * weight * self._hidden(eye, n, now["head"] + now["face"] * .05, one, .9))
                    if SIZES[size] != FACE:
                        # The arms and the object intentionally cover the chest.
                        # Score the visibility of the presentation itself.
                        sheet = now["thing"] is not None and one.holder.thing.hold == "sheet"
                        spot = now["thing"].mean(0) if sheet else now["chest"]
                        add("hidden", 1.2 * share * weight * self._hidden(eye, n, spot, one, .8))
                add("wall", 4 * share * self._wall(eye, now["head"] if view["show"] not in PARTS else self._part(n)[0]))
                if view["side"] != "behind" and view["show"] not in PARTS:
                    whole = (.5 if "knees" in now else 1.0) * (1.6 if view["show"] == "one" else 1.0)  # whoever is alone in the picture is not shown from behind
                    add("face", (1.4 if SIZES[size] != WHOLE else whole) * share * weight * max(0.0, min(1.0, (self._away(eye, now) - 62) / 50)))
                    crown, way = now["head"] - now["chest"], eye - now["head"]
                    if one.part.person and abs(crown[2]) < .6 * np.linalg.norm(crown):  # somebody lies there: seen over the top of the head, hair hides the face
                        add("face", 1.2 * share * weight * max(0.0, float(way @ crown) / max(1e-6, float(np.linalg.norm(way) * np.linalg.norm(crown))) - .02))
                if SIZES[size] == WHOLE and "limbs" in now and len(now["limbs"]) == 4:  # arms and legs that stand out from the body can be read
                    right, up, _ = axes(turned, rise, math.radians(roll))
                    flat = lambda p: np.array((p @ right, p @ up))
                    a, b = flat(now["chest"]), flat(now["hips"])
                    out = np.mean([min(np.linalg.norm(flat(p) - a), np.linalg.norm(flat(p) - b)) for p in now["limbs"].values()]) / one.size
                    add("read", .9 * share * weight * max(0.0, 1 - out / .62))
            if view["show"] not in PARTS and view["side"] != "behind":
                for one in self.actors:
                    if one not in self.seen and one is not self.through:
                        add("edge", EDGE[SIZES[size]] * share * self._cut_off(one.points[n][WHOLE], eye, turned, rise, roll))
            if view["show"] == "all" and len(self.seen) > 1:
                right, up, _ = axes(turned, rise, math.radians(roll))
                one, two = self.lead.frames[n], self.other.frames[n]
                between = abs(float((one["chest"] - two["chest"]) @ right)) / self.size
                add("apart", (.9 if view["side"] in ("side", "front") else .4) * share * max(0.0, 1 - between / .55))
            if k == looks[len(looks) // 2][0]:
                there = self._place_behind(eye, turned, rise, roll, self.fov)
                add("place", (.3 if height in RISE else 1.1) * max(0.0, self.usual_place - there))  # from above there is mostly ground
        return sum(terms.values()), terms

    def _best(self):
        """The best place for the words: (turn, height, roll)."""
        points = self.shown[self.view["size"]][self.sample[len(self.sample) // 2]]
        eye, rise = self._look(points, 0, "level", 0, self.view["size"])
        self.usual_place = min(.75, self._place_behind(eye, 0, rise, 0, self.fov))
        tilt = TILT[self.view["tilt"]]
        for anywhere in (False, True):
            found = []
            for turn, off in dict.fromkeys(self._turns(anywhere)):
                for height, other in dict([("level", .8), ("high", 1.0)] * anywhere + self._heights()).items():
                    straight = self._upright(turn, height)
                    for roll in sorted({straight - tilt, straight + tilt}):
                        bad, terms = self._judge(turn, height, roll)
                        found.append((bad + .30 * (off / 20) ** 1.5 + other - .0005 * roll, turn, height, roll, terms))
            found.sort(key=lambda one: one[0])
            faults = lambda terms: [why for name, (much, why) in USELESS.items() if terms.get(name, 0) >= much]
            fine = [one for one in found if not faults(one[4])]
            _, turn, height, roll, self.terms = (fine or found)[0]
            if fine:
                if self.terms.get("edge", 0) > .08:  # the room in front of somebody can be where the other one stands, of whom only a part would be seen
                    self.room = 0.0
                    bad, terms = self._judge(turn, height, roll)
                    if bad + .1 < sum(self.terms.values()):
                        self.terms = terms
                    else:
                        self.room = 1.0
                return turn, height, roll
        raise NoPlace(faults(self.terms)[0])

    # --- how it moves ---

    def _plan(self, start=None):
        """Place, turn, rise, roll and field of view for every frame."""
        view, n = self.view, self.count
        turn, height, roll = self.place
        size, move, step = view["size"], view["move"], max(1, n // 40)
        keys = sorted({*range(0, n, step), n - 1})
        times = np.arange(n) / max(1, n - 1)
        turns = np.full(n, float(turn))
        if start is not None:
            turns = start[1] + round_turn(turn - start[1]) * np.array([ease(t) for t in times])
        elif move == "orbit":
            way = 26 if turn <= 0 else -26  # towards the front of the stage, never behind it
            turns = turn + way * (np.array([ease(f) for f in times]) * 1.6 - .6)
        elif move == "drift":
            drift = times - .5
            if self.presentation and view["side"] == "front":
                drift = np.array([ease(t) - 1 for t in times])
            turns = turn + 5 * drift * (1 if self.shot["seed"] % 2 else -1)
        turns = np.clip(turns, -96, 96) if len(self.actors) > 1 else turns

        def path(size, rises=None, closer=1.0):
            """(places, angles, everything that has to be seen from one place or None if the camera goes along). rises: the angles of a path that this one belongs to. Then the camera goes straight nearer, and nobody leaves the picture on the way."""
            points = self.shown[size]
            near = [k for k in range(n) if abs(k - self.moment * FPS) < 4] if self.daring else range(n)
            whole = np.concatenate([points[k] for k in near])
            each = [self._look(points[k], turns[k], height, roll, size, None if rises is None else float(rises[k]), k, closer) for k in keys]
            resting, up = self._look(whole, turn, height, roll, size, rise=None if rises is None else float(rises[n // 2]), closer=closer)
            far = lambda at, k: float(np.linalg.norm(points[k].mean(0) - at))
            away = [far(one[0], k) for one, k in zip(each, keys)]
            rests = (rises is None or np.ptp(rises) < .01) and move not in ("follow", "orbit", "drift") and (len(near) < n or np.median([far(resting, k) for k in keys]) < 1.5 * np.median(away))
            if rests:
                return self._in_sight(np.repeat(resting[None], n, 0), turns, np.full(n, up), roll, size), np.full(n, up), whole
            late = .16 if move == "follow" else .34
            at = smooth(np.array([np.interp(range(n), keys, [one[0][i] for one in each]) for i in range(3)]).T, late)
            rises = smooth(np.interp(range(n), keys, [one[1] for one in each])[:, None], late)[:, 0]
            return self._in_sight(at if closer > 1 else self._keep(points, at, turns, rises, roll), turns, rises, roll, size), rises, None
        at, rises, whole = path(size)
        rolls, fovs, now = np.full(n, float(roll)), np.full(n, self.fov), round(self.moment * FPS)
        if start is not None and start[4] == self.fov:
            # Keep the last composition as the hands begin to lower, then
            # let the orbit follow the action. Retain the framing limits.
            fade = np.array([1 - ease(k / (.65 * FPS)) for k in range(n)])
            at += (start[0] - at) * fade[:, None]
            rises += (start[2] - rises) * fade
            rolls += (start[3] - rolls[0]) * fade
            at = self._keep(self.shown[size], at, turns, rises, roll, 1 - fade)
        if move in ("push_in", "crash_in", "pull_out"):
            goal, *_ = path(size, rises, CLOSER) if size in ("face", "detail") else path(NEARER[size], rises)
            if move == "crash_in":
                f = np.array([ease((k - now + 3) / 6) for k in range(n)])
            else:
                f = np.array([ease(t) for t in (times if move == "push_in" else 1 - times)]) * (.72 if move == "push_in" else .9)
            at = at + (goal - at) * f[:, None]
            # A push towards the face must still show what is being presented.
            if size == "half" and view["show"] == "one" and self.lead.holder.thing is not None and self.lead.holder.thing.hold == "sheet":
                at = self._keep(self.shown[size], at, turns, rises, roll)
            if move == "crash_in":  # it goes a little too far and swings back
                over = np.array([math.exp(-max(0, k - now - 3) / 5) * math.sin(max(0, k - now - 3) * .9) if k > now + 3 else 0 for k in range(n)])
                fovs = fovs * (1 - .05 * over)
        elif move in ("rise", "sink"):
            begin = self._comes_from(height)
            subject = lambda k: self.shown[size][k] if whole is None else whole
            start = np.interp(range(n), keys, [self._look(subject(k), turns[k], begin, roll, size)[1] for k in keys])
            f = np.array([ease(t * 1.08) for t in times])
            rises = start + (rises - start) * f
            if whole is None:  # whoever jumps or falls must not make it nod
                rises = smooth(rises[:, None], .34)[:, 0]
            at = np.array([self._look(subject(k), turns[k], height, roll, size, rise=rises[k])[0] for k in range(n)])
            if whole is None:
                at = self._keep(self.shown[size], smooth(at, .34), turns, rises, roll)
        elif move == "whip" and self.other is not None:
            rises, turns, rolls = self._whip(at, turns, rises, rolls)
        if move == "hand_held":
            turns, rises, rolls, at = self._held(turns, rises, rolls, at)
        for time in [hit[0] for hit in self.shot.get("struck", ())]:  # a blow goes through the camera too
            age = np.arange(n) - time * FPS
            shake = np.where(age >= -.01, np.exp(-np.maximum(age, 0) / 3.2) * np.cos(np.maximum(age, 0) * 1.5), 0)
            rolls, rises = rolls + 1.5 * shake, rises - .8 * shake
        at, rises = self._above_ground(self.shown[size], at, rises)
        self.path = at, turns, rises, rolls, fovs
        # What is sharp: the eyes of a face, which are nearer than the middle of the head, the hand, or the middle of everybody.
        sharp = lambda k: self._part(self.first + k)[0] if view["show"] in PARTS else self.lead.frames[self.first + k]["eyes"] if SIZES[size] == FACE else self.shown[size][k].mean(0)
        self.deep = [max(.15, float((sharp(k) - self.path[0][k]) @ axes(turns[k], rises[k])[2])) for k in range(n)]

    def _in_sight(self, path, turns, rises, roll, size):
        """In a picture of nothing but a face the eyes stay away from the edge: the camera goes along with a head that heaves or bends down. A camera that has waited for a blow does so after it, or the picture ends with nobody in it."""
        if "faces" not in self.shot or self.through or not self.daring and (SIZES[size] != FACE or self.view["show"] != "one"):
            return path
        wide, more, begins, most = math.tan(math.radians(self.fov) / 2), np.zeros_like(path), self.moment * FPS + 3 if self.daring else 0, .8 if self.daring else .6
        for k, (at, turn, rise) in enumerate(zip(path, turns, rises)):
            if k < begins:
                continue
            right, up, ahead = axes(turn, rise, math.radians(roll))
            way = (self.shown[size][k].mean(0) if self.daring else self.lead.frames[self.first + k]["eyes"]) - at
            half = max(.1, float(way @ ahead)) * wide  # metres from the middle of the picture to its side
            for side, half in ((right, half), (up, half / self.aspect)):
                there = float(way @ side) / half
                more[k] += side * half * (there - max(-most, min(most, there)))
        return path + smooth(more, .10) if more.any() else path

    def _keep(self, points, path, turns, rises, roll, anticipate=1.0):
        """A camera that follows is a little late. Where something would leave the picture because of that, it stands farther back."""
        tx, back = math.tan(math.radians(self.fov) / 2) * .96, np.zeros((len(path), 1))
        for n, (at, turn, rise) in enumerate(zip(path, turns, rises)):
            right, up, ahead = axes(turn, rise, math.radians(roll))
            a, b, c = (points[n] - at) @ right, (points[n] - at) @ up, (points[n] - at) @ ahead
            back[n] = max(0.0, float(max(np.abs(a) / tx - c)), float(max(np.abs(b) * self.aspect / tx - c)))
        if not back.any():
            return path
        most = np.array([back[max(0, n - 11):n + 12].max(0) for n in range(len(back))])  # it goes back early enough to do so without a jerk
        # At a matched cut the earlier camera is fixed. Fade in the
        # look-ahead without relaxing any frame's actual clearance.
        back = np.maximum(smooth(most, .24) * np.asarray(anticipate).reshape(-1, 1), back)
        return np.array([at - axes(turn, rise)[2] * float(much) for at, turn, rise, much in zip(path, turns, rises, back)])

    def _above_ground(self, points, path, rises):
        """Nobody films from under the ground: there the camera stands on it, and looks up or down so far that the subject stays in the picture."""
        under = np.flatnonzero(path[:, 2] < LOWEST - .005)
        if not len(under):
            return path, rises
        path, rises, half = path.copy(), rises.copy(), .92 * math.degrees(math.atan(math.tan(math.radians(self.fov) / 2) / self.aspect))
        path[under, 2] = LOWEST
        for n in under:
            way = points[n] - path[n]
            up = np.degrees(np.arctan2(way[:, 2], np.hypot(way[:, 0], way[:, 1])))
            low, high = up.min(), up.max()
            rises[n] = (low + high) / 2 if high - low > 2 * half else max(high - half, min(low + half, rises[n]))
        return path, smooth(rises[:, None], .12)[:, 0]

    def _whip(self, at, turns, rises, rolls):
        """It looks at the other one first and swings over within five frames."""
        now = max(5, min(self.count - 8, round(self.moment * FPS) - 6 if self.shot.get("struck") else round(.36 * self.count)))
        out = [np.array(part, float) for part in (rises, turns, rolls)]
        for k in range(self.count):
            way = self.other.frames[self.first + k]["head"] - at[k]
            other_turn = math.degrees(math.atan2(-way[0], way[1]))
            other_rise = math.degrees(math.atan2(way[2] - .12, math.hypot(way[0], way[1])))
            f = ease((k - now + 2.5) / 5)
            swing = round_turn(turns[k] - other_turn)
            out[0][k] = other_rise + (rises[k] - other_rise) * f
            out[1][k] = other_turn + swing * f
            out[2][k] = rolls[k] + 5 * math.copysign(math.sin(math.pi * f), swing) * (0 < f < 1)
        return out

    def _held(self, turns, rises, rolls, at):
        t, own = np.arange(self.count) / FPS, self.shot["seed"] % 100
        wave = lambda a, b, c: np.sin(a * t + own) + .6 * np.sin(b * t + 2.1 * own) + .35 * np.sin(c * t + 3.7 * own)
        much = max(.45, min(1.0, self.fov / 50))
        return (turns + .55 * much * wave(5.1, 9.7, 17.3), rises + .50 * much * wave(6.3, 11.9, 19.1), rolls + .60 * wave(4.3, 8.9, 14.7),
                at + np.stack([.008 * wave(3.7, 8.1, 13), .004 * wave(3.1, 7, 12), .010 * wave(4.9, 9.1, 15)], 1))

    def landing(self, t, when, centre):
        return landing_view(t, when, centre, self.shown["whole"], self.aspect)

    def __call__(self, t):
        """(place of the camera, the point it looks at, field of view in degrees). `roll` is set as well, in radians."""
        k = min(self.count - 1.0001, max(0.0, t * FPS)) if self.count > 1 else 0
        i, f = int(k), k - int(k)
        at, turn, rise, roll, fov = (one[i] + (one[min(i + 1, self.count - 1)] - one[i]) * f for one in self.path)
        self.roll = math.radians(roll)
        return Vector(at), Vector(at + axes(turn, rise)[2] * self.deep[i]), float(fov)
