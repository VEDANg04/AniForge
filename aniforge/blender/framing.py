"""Where the camera of a directed shot stands, so that everything that matters is in the picture from the first frame to the last.

The director names one of the twelve cameras. Each of them has a direction, a height, a way to move, and a part of the body that it shows.
The bodies have been moved before, so the place of the camera follows from them: no head, foot or sword is cut off, and a close camera
goes back far enough when somebody falls, kneels or jumps. Nobody is ever filmed from the feet upwards.
"""

import math

import numpy as np
from mathutils import Vector

import motion

FPS = 24
FACE, HALF, WHOLE = 0, 1, 2
# How much of a body an action needs: with a close camera nobody would understand a kick or a fall.
NEEDS = {"acting": HALF, "together": HALF, "object": HALF}
SMALL = ("stay", "look", "nod", "shake_head", "sigh", "wipe_tears", "gasp", "listen", "facepalm", "laugh", "cry", "think", "shout", "sniff", "shade_eyes", "eat", "drink")
UPPER = ("pant",)
LARGE = ("kick_ball", "overhead_kick", "throw", "catch", "pick_up", "put_down", "bat", "help_up")
# part of the body at the start and at the end, angle from the side towards the face, height of the camera above the eyes (metres), field of view,
# share of the picture that the body may fill, how fast the camera follows (seconds), and beyond: how much farther away it is in the end
CAMERAS = {
    "wide_two": dict(show=(WHOLE, WHOLE), turn=0, high=.10, fov=38, fill=.72, follow=.9, everybody=True, least=3.7),
    "low_side_track": dict(show=(WHOLE, WHOLE), turn=12, low=.50, fov=44, fill=.84, follow=.35, everybody=True, least=2.7),
    "orbit": dict(show=(WHOLE, WHOLE), turn=0, swing=(-26, 24), high=.0, fov=42, fill=.80, follow=.5, everybody=True, least=3.0),
    "low_angle": dict(show=(HALF, HALF), turn=34, low=.55, fov=46, fill=.88, follow=.4, least=1.5),
    "close_up": dict(show=(FACE, FACE), turn=46, high=.02, fov=32, fill=.78, follow=.35, least=1.05),
    "push_in_gentle": dict(show=(HALF, FACE), ends=.55, turn=44, high=.02, fov=36, fill=.86, follow=.4, least=1.1),
    "push_in_slow": dict(show=(HALF, FACE), ends=1.0, turn=44, high=.02, fov=36, fill=.86, follow=.4, least=1.05),
    "pull_back_slow": dict(show=(HALF, WHOLE), ends=1.0, beyond=.55, turn=30, high=.06, fov=40, fill=.84, follow=.5, least=1.4),
    "snap_zoom": dict(show=(HALF, FACE), snap=True, turn=42, high=-.04, fov=40, fill=.88, follow=.4, least=1.05),
    "drift_slight": dict(show=(HALF, HALF), swing=(-5, 6), turn=42, high=.02, fov=36, fill=.86, follow=.4, least=1.1),
    "fixed": dict(show=(HALF, HALF), turn=44, high=.02, fov=36, fill=.86, follow=.5, least=1.1),
    "over_shoulder": dict(show=(HALF, HALF), turn=40, high=.05, fov=36, fill=.86, follow=.4, least=1.1),
}


def ease(f):
    f = min(1.0, max(0.0, f))
    return f * f * (3 - 2 * f)


def smooth(track, seconds):
    """Averages a path over time. At the ends it goes on as it was, so a camera that follows a runner is there from the first frame."""
    n, wide = len(track), max(1e-3, seconds * FPS)
    more = min(n - 1, math.ceil(2.5 * wide))
    if more > 0:
        track = np.concatenate([2 * track[0] - track[more:0:-1], track, 2 * track[-1] - track[-2:-2 - more:-1]])
    away = np.arange(more, more + n)[:, None] - np.arange(len(track))[None]
    weight = np.exp(-(away / wide) ** 2)
    return weight @ track / weight.sum(1, keepdims=True)


def axes(turn, rise, roll=0.0):
    """Directions of a camera that stands `turn` degrees round from the front of the stage (towards +X) and looks up by `rise` degrees: right, up, ahead.
    roll: how far it is turned about its own axis, in radians."""
    a, b = math.radians(turn), math.radians(rise)
    ahead = np.array((-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)))
    right = np.array((math.cos(a), math.sin(a), 0.0))
    up = np.cross(right, ahead)
    return right * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - right * math.sin(roll), ahead


def stand(points, turn, rise, fov, fill, least, aspect, up_share=.52, roll=0.0):
    """The nearest place from which all points are in the picture. fill: the share of the picture that they may fill."""
    right, up, ahead = axes(turn, rise, roll)
    a, b, c = points @ right, points @ up, points @ ahead
    tx = math.tan(math.radians(fov) / 2) * min(.94, fill + .06)
    tz = math.tan(math.radians(fov) / 2) / aspect
    top, low = tz * fill * 2 * (1 - up_share), tz * fill * 2 * up_share
    side = -(max(a - tx * c) + max(-a - tx * c)) / (2 * tx)
    high = -(max(b - top * c) + max(-b - low * c)) / (top + low)
    depth = min(side, high, float(np.median(c)) - least)
    x = ((max(a - tx * c) + tx * depth) + (-max(-a - tx * c) - tx * depth)) / 2
    z = ((max(b - top * c) + top * depth) + (-max(-b - low * c) - low * depth)) / 2
    return right * x + up * z + ahead * depth


def needed(shot, name, look_up, at=None):
    """How much of this body the camera has to show, in the whole shot or at this second."""
    much, mine = FACE, [action for action in shot["actions"] if action["who"] == name]
    for n, action in enumerate(mine):
        if action["start"] * FPS >= shot["frames"] + (shot.get("take") or {"first": 0})["first"]:
            continue
        if at is not None:
            word, after = motion.ACTIONS.get(action["move"], {}), mine[n + 1]["start"] + .1 if n + 1 < len(mine) else 99
            until = after if not word or word.get("stays") or word.get("ends") else min(after, action["start"] + motion.seconds(action["move"], action.get("how")) - .5)
            if not action["start"] - .3 <= at <= until:
                continue
        kind = look_up(action["move"])
        much = max(much, FACE if action["move"] in SMALL else HALF if action["move"] in UPPER else WHOLE if action["move"] in LARGE else NEEDS.get(kind, WHOLE))
    return much


def calm(needs, least=FPS):
    """Whoever needs less room for less than a second keeps the room that comes before or after it. The camera would only twitch in and out."""
    needs, n = list(needs), 0
    while n < len(needs):
        end = next((k for k in range(n, len(needs)) if needs[k] != needs[n]), len(needs))
        around = [needs[k] for k in (n - 1, end) if 0 <= k < len(needs) and needs[k] > needs[n]]
        if end - n < least and around:
            needs[n:end] = [min(around)] * (end - n)
            n = 0
        else:
            n = end
    return needs


def landing_view(t, when, centre, outlines, aspect):
    """Reveal the landing site while keeping the cast and broken rim in view."""
    f = ease((t - when + .25) / 1.8)
    turn, rise = 13 - 20*f, -17 - 18*f
    rim = np.array([(centre.x + x, centre.y + y, 0.) for x in (-1.8, 1.8) for y in (-1.6, 1.6)])
    i = min(len(outlines) - 1, max(0, round(t * FPS)))
    # The whole fall sets the composition. Do not chase each bounce.
    first = max(0, round(when * FPS) - 6)
    stop = min(len(outlines), max(first + 1, round(when * FPS) + 12))
    points = np.concatenate([rim, *outlines[first:stop], outlines[i]])
    at = stand(points, turn, rise, 44, .79, 4.2, aspect)
    _, _, ahead = axes(turn, rise)
    return Vector(at), Vector(at + ahead * np.linalg.norm(points.mean(0) - at)), 44, 0.


class Framing:
    def __init__(self, shot, actors, focus, moment, aspect, kinds):
        """actors: {name: Actor}, whose `points` have been worked out for every frame. kinds: {action: kind}, from shared/motion.py."""
        self.shot, self.aspect, self.moment, self.kinds, self.roll, self.above = shot, aspect, moment, kinds, 0.0, False
        self.wish = dict(CAMERAS[shot["camera"]])
        self.first, self.count = (shot.get("take") or {"first": 0})["first"], shot["frames"]
        frames = range(self.first, self.first + self.count)
        lead = actors[focus[0]]
        other = next((one for name, one in actors.items() if one is not lead and (len(focus) < 2 or name == focus[1])), None)
        busy = [name for name in actors if any(a["who"] == name or a.get("target") == name for a in shot["actions"])]
        if self.wish.get("everybody"):
            seen = [actors[name] for name in (actors if shot["camera"] == "wide_two" or len(actors) < 3 else {*focus, *busy})]
        else:
            seen = [lead]
        both = any(a["who"] in (focus[0], next((n for n, one in actors.items() if one is other), None)) and (kinds(a["move"]) in ("together", "attack") or a["move"] == "aim" or (a.get("how") or {}).get("to") == "partner" and (kinds(a["move"]) == "travel" or a["move"] in ("reach", "sniff"))) for a in shot["actions"])
        if other is not None and not shot.get("focus_on") and any(actors.get(a["who"]) is other and a["move"] not in ("stay", "look") for a in shot["actions"]):
            both = both or other not in seen  # the shot is about both of them, and both of them do something
        if both and other is not None and other not in seen:
            seen.append(other)  # a hug, a gift, a blow or the way to somebody needs both of them in the picture
        if any(kinds(a["move"]) == "attack" for a in shot["actions"]):  # a blow is no blow when it is small
            self.wish |= {"fill": max(.82, self.wish["fill"]), "least": min(2.8, self.wish["least"])}
        need = max([needed(shot, name, kinds) for name, one in actors.items() if one in seen], default=FACE)
        start, end = (max(part, need) for part in self.wish["show"])
        if both and need < WHOLE:
            start, end = max(start, HALF), max(end, HALF)
        # A close camera goes back only for as long as an action needs the room: first out of breath, then laughing, is two sizes.
        self.needs = calm([max(needed(shot, name, kinds, n / FPS) for name, one in actors.items() if one in seen) for n in frames])
        self.varies = not self.wish.get("everybody") and not both and len(set(self.needs)) > 1
        if self.varies:
            self.wish["follow"] = max(.6, self.wish["follow"])

        leaps = {name: self._leaps(one.poses) for name, one in actors.items()}

        def outlines(show):
            rows = [np.concatenate([one.points[k][max(show, self.needs[n - self.first]) if self.varies else show] for name, one in actors.items() if one in seen for k in leaps[name].get(n, (self._there(shot, name, n),))]) for n in frames]
            most = max(map(len, rows))
            return np.stack([np.concatenate([row, np.repeat(row[:1], most - len(row), 0)]) for row in rows])
        self.start, self.end = (outlines(self.wish["show"][n] if self.varies else (start, end)[n]) for n in (0, 1))
        self.lead, self.other, self.seen = lead, other, seen
        # How somebody lies, kneels or lifts a leg decides from where they may be seen.
        poses = [lead.poses[n] for n in frames]
        self.down = max(max(0.0, min(1.0, (lead.tilted[n][0]))) for n in frames)
        self.lifted = max(lead.tilted[n][1] for n in frames)
        # Whoever wears a dress, while they crouch, sit, kick or whirl round: then the camera is high enough.
        self.covered = 0.0
        for one in seen:
            design = getattr(one.person, "design", {})
            if one.part.person and design.get("outfit") == "dress":
                low = min(one.tracks["head"][n][2] for n in frames)
                self.covered = max(self.covered, max(one.tilted[n][1] for n in frames), min(1.0, max(0.0, (1.40 * one.size - low) / (.35 * one.size))))
        heads = np.array([lead.tracks["head"][n] for n in frames])
        self.heads = smooth(heads, .5)
        # A grown-up in trousers may crouch or kneel in front of a low camera. Nobody may sit there with the legs towards it.
        standing = 1.05 * lead.size
        self.sunk = max(0.0, min(1.0, (standing - heads[:, 2].min()) / (.5 * lead.size))) if lead.part.person else 0.0
        facing = [math.radians(lead.facing + pose["turn"] if abs(pose["turn"]) < 200 else lead.facing) for pose in poses]
        self.facing = math.degrees(math.atan2(np.mean(np.sin(facing)), np.mean(np.cos(facing))))
        nods = [pose["nod"] for pose in poses]
        self.nod = max(-30.0, min(36.0, float(np.mean(nods)))) if lead.part.person else 0.0
        self.free = 1.0
        if other is not None and not self.wish.get("everybody"):
            self.free = next((share for share in (1.0, .8, .6, .45, .3) if not self._hidden(other, share)), .15)
        # A face that lies there is read best like a portrait: from above, with the top of the head at the top of the picture.
        self.roll, close = 0.0, not self.wish.get("everybody") and not both and max(self.needs) < WHOLE
        self.above = close and lead.part.person and self.down > .5
        if self.above:
            _, turn, rise = self._solve(self.start[len(self.start) // 2], .5)
            right, up, _ = axes(turn, rise)
            along = np.mean([np.array(lead.tracks["head"][n]) - np.array(lead.ground(lead.poses[n])) for n in frames], axis=0)
            along[2] = 0
            self.roll = -.86 * math.atan2(float(along @ right), float(along @ up))
        self.path = self._plan()
        at, turn, rise = self.path
        sunk = np.maximum(0, .25 - at[:, 2])  # a low camera that goes back must not sink into the ground. It stays above it and looks up less
        self.path = at + sunk[:, None] * np.array((0, 0, 1)), turn, rise - np.degrees(np.arctan2(sunk, np.linalg.norm(self.heads - at, axis=1)))

    def _leaps(self, poses):
        """{frame: (take-off, highest point, landing)} for everybody who is in the air. The camera shows all three and waits. If it went up with them, nobody would see a jump."""
        out, last = {}, self.first + self.count - 1
        n = self.first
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

    def _hidden(self, other, share):
        """Whether the other one stands in front of the lens when the camera goes that far round towards the face."""
        self.free = share
        for f in (0.0, .5, 1.0):
            k = round(f * (self.count - 1))
            at, turn, rise = self._solve(self.start[k], f)
            right, up, ahead = axes(turn, rise)
            face = (self.heads[k] - at) @ ahead
            for spot in other.points[k + self.first][HALF]:
                way = spot - at
                deep = way @ ahead
                if .05 < deep < face - .15 and abs(way @ right) < deep * math.tan(math.radians(self.wish["fov"]) / 2) + .12 and abs(way @ up) < deep * math.tan(math.radians(self.wish["fov"]) / 2) / self.aspect + .10:
                    return True
        return False

    def _there(self, shot, name, n):
        """The frame that counts for this body: the camera does not go along with whoever leaves the picture, and waits for whoever comes in."""
        for action in shot["actions"]:
            to, begin = (action.get("how") or {}).get("to"), round(action["start"] * FPS)
            if action["who"] == name and to == "out":
                n = min(n, max(self.first, begin + 8))
            elif action["who"] == name and to == "in":
                n = max(n, min(self.first + self.count - 1, begin + round((action["how"].get("seconds") or 1.6) * FPS) - 8))
        return n

    def _direction(self, f):
        """(turn around the stage, height above or below the eyes) at this share of the shot."""
        wish = self.wish
        # `facing` is 0 towards the camera, 90 to the right. The camera goes from the side of the stage towards the face, never behind it.
        front = max(-75, min(75, (self.facing + 180) % 360 - 180))
        if abs((self.facing + 180) % 360 - 180) > 120:  # somebody who shows the back is seen from the side
            front = math.copysign(30, front)
        turn = wish["turn"] * front / 75 * self.free
        if "swing" in wish:
            a, b = wish["swing"]
            turn += a + (b - a) * ease(f)
        if self.down > .3 and self.lead.part.person:  # beside the body and above it, a little nearer to the head than to the feet
            away = -math.copysign(12, front) if abs(front) > 5 else 0
            turn = turn * (1 - self.down) + away * self.down
        return turn

    def _height(self, middle, far):
        wish = self.wish
        eyes = self.heads[:, 2].mean()
        level = wish["low"] * self.lead.size if "low" in wish else eyes + wish["high"]
        whole = needed(self.shot, self.shot["focus"][0], self.kinds) == WHOLE or wish.get("everybody")
        if not whole and self.down < .3:  # a face that looks down is seen from a little below, and one that looks up from above
            level -= .0085 * self.nod * self.lead.size
        if self.lifted > .2:  # from the side a kick may be seen from below, but not from the front
            level = max(level, (.80 if whole else 1.12) * self.lead.size)
        if self.sunk > .15 and not wish.get("everybody"):  # who sits or kneels is seen from the height of the eyes or from above
            level = max(level, eyes + (.05 if whole else .30 - .0085 * max(0.0, self.nod)) * self.sunk * self.lead.size)
        if self.down > .3:
            level = max(level, middle[2] + far * (.16 if whole else .93 if self.above else .78) * self.down)
        if self.covered > .1:
            level = max(level, (.35 * self.lead.size + .47 * far) * self.covered)
        return max(.28, level)

    def _solve(self, points, f):
        fov, fill, least = self.wish["fov"], self.wish["fill"], self.wish["least"] * (.55 + .45 * self.lead.size)
        turn, rise, middle = self._direction(f), 0.0, points.mean(0)
        for _ in range(4):
            at = stand(points, turn, rise, fov, fill, least, self.aspect, roll=self.roll)
            far = float(np.linalg.norm(middle - at))
            rise = max(-76.0 if self.above else -52.0, min(30.0, math.degrees(math.atan2(middle[2] - self._height(middle, far), max(.3, math.hypot(*(middle - at)[:2]))))))
        return stand(points, turn, rise, fov, fill, least, self.aspect, roll=self.roll), turn, rise

    def _plan(self):
        """(place, turn, rise) for every frame."""
        n = self.count
        step = max(1, n // 40)
        keys = sorted({*range(0, n, step), n - 1})

        def way(points):
            whole = points.reshape(-1, 3)
            still, turn, rise = self._solve(whole, .5)
            each = [self._solve(points[k], k / max(1, n - 1)) for k in keys]
            far = lambda at, k: np.linalg.norm(points[k].mean(0) - at)
            away = [far(one[0], k) for one, k in zip(each, keys)]
            if "swing" not in self.wish and not self.varies and far(still, keys[len(keys) // 2]) < max(1.45 * np.median(away), 1.25 * max(away)):  # nothing moves far, so the camera rests
                return np.repeat(still[None], n, 0), np.full(n, turn), np.full(n, rise)
            steady = smooth(np.array([np.interp(range(n), keys, [one[0][i] for one in each]) for i in range(3)]).T, self.wish["follow"])
            turns = smooth(np.interp(range(n), keys, [one[1] for one in each])[:, None], self.wish["follow"])[:, 0]
            rises = smooth(np.interp(range(n), keys, [one[2] for one in each])[:, None], self.wish["follow"])[:, 0]
            return self._keep(points, steady, turns, rises), turns, rises
        a = way(self.start)
        beyond = self.wish.get("beyond", 0)
        if self.start.shape == self.end.shape and np.allclose(self.start, self.end) and not beyond:
            return a
        b, out = way(self.end), []
        if beyond:
            middle = self.end.mean(1)
            b = np.array([at + (at - spot) * beyond for at, spot in zip(b[0], middle)]), b[1], b[2]
        for k in range(n):
            f = k / max(1, n - 1)
            if self.wish.get("snap"):
                f = ease((k / FPS - self.moment) * FPS / 5)
            else:
                f = ease(f) * self.wish.get("ends", 1.0)
            out.append([a[i][k] + (b[i][k] - a[i][k]) * f for i in range(3)])
        return tuple(np.array([row[i] for row in out]) for i in range(3))

    def _keep(self, points, path, turns, rises):
        """A camera that follows is a little late. Where a head or a foot would leave the picture because of that, it stands farther back."""
        if self.varies:  # while it moves in, only the face has to stay. Hands may leave the picture
            points = np.stack([self.lead.points[n][FACE] for n in range(self.first, self.first + self.count)])
        tx = math.tan(math.radians(self.wish["fov"]) / 2) * .97
        back = np.zeros((len(path), 1))
        for n, (at, turn, rise) in enumerate(zip(path, turns, rises)):
            right, up, ahead = axes(turn, rise, self.roll)
            a, b, c = (points[n] - at) @ right, (points[n] - at) @ up, (points[n] - at) @ ahead
            back[n] = max(0.0, float(max(np.abs(a) / tx - c)), float(max(np.abs(b) * self.aspect / tx - c)))
        if not back.any():
            return path
        wide = 8
        most = np.array([back[max(0, n - wide):n + wide + 1].max(0) for n in range(len(back))])
        back = np.maximum(smooth(most, .20), back)
        return np.array([at - axes(turn, rise)[2] * float(much) for at, turn, rise, much in zip(path, turns, rises, back)])

    def shoulder(self, t):
        """Past the shoulder of the other one onto the face, or None if that cannot be: nobody is there, or somebody is on the ground."""
        if self.other is None or not self.lead.part.person or not self.other.part.person or self.sunk > .4 or self.down > .2 or needed(self.shot, self.shot["focus"][0], lambda move: "acting") > HALF:
            return None
        n = min(self.count - 1, max(0, round(t * FPS))) + self.first
        a, b = Vector(self.lead.tracks["still"][n]), Vector(self.other.tracks["still"][n])
        gap = (b - a).length
        if gap < .7 or gap > 5 or b.z < .8 * self.other.size:
            return None
        beside = Vector((0, -1, 0))
        return b + (b - a).normalized() * .95 + beside * .52 + Vector((0, 0, .10)), a - Vector((0, 0, .16)) + beside * .08, math.degrees(2 * math.atan(.86 / (gap + .95)))

    def landing(self, t, when, centre):
        return landing_view(t, when, centre, self.start, self.aspect)

    def __call__(self, t):
        """(place of the camera, the point it looks at, field of view in degrees)"""
        if self.shot["camera"] == "over_shoulder":
            found = self.shoulder(t)
            if found:
                return found
        k = min(self.count - 1.0001, max(0.0, t * FPS)) if self.count > 1 else 0
        i, f = int(k), k - int(k)
        at, turn, rise = (one[i] + (one[min(i + 1, self.count - 1)] - one[i]) * f for one in self.path)
        _, _, ahead = axes(turn, rise)
        depth = max(.4, float((self.heads[i] - at) @ ahead))
        return Vector(at), Vector(at + ahead * depth), self.wish["fov"]
