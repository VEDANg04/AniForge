"""Weight for a whole shot of poses: feet that stay where they were set down, and a head and arms that arrive late.

It runs once over all poses of one character in one shot, before anything is drawn. Plain Python, no Blender in here.
Poses are those of moves.py and beasts.py. Distances are metres, times are body time, which stands still at a hit.
"""

import math

from moves import ease, tipped

STILL = .16   # metres in each second. A foot that is slower than this stands
SHORT = .045  # metres. A smaller shift is not worth a step, so the foot stays
SETTLE = .13  # seconds a foot in the air has to get rid of the difference to its planned place
LIFT = .02    # leg lengths above the ground from which a foot is in the air


def _spot(pose, foot, sign, leg, wide):
    """Where a foot is on the ground, sideways and forwards, seen from the character's place."""
    out, ahead = pose[foot][0] * sign * leg, pose[foot][1] * leg
    turn = math.radians(pose["turn"])
    return pose["side"] * wide + out * math.cos(turn) + ahead * math.sin(turn), pose["fwd"] - out * math.sin(turn) + ahead * math.cos(turn)


def _put(pose, foot, sign, leg, wide, spot, height=None):
    """The opposite: changes the pose so that the foot is on that spot."""
    x, y = spot[0] - pose["side"] * wide, spot[1] - pose["fwd"]
    turn = math.radians(pose["turn"])
    out, ahead = x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)
    pose[foot] = (out * sign / leg, ahead / leg, pose[foot][2] if height is None else height)


def _runs(flags):
    """[(first, last)] of every stretch of True."""
    out, start = [], None
    for n, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = n
        elif not flag and start is not None:
            out.append((start, n - 1))
            start = None
    return out


def plant(poses, times, leg, wide=1.0, feet=("lf", "rf")):
    """Changes the poses so that a foot on the ground does not slide. If it has to be somewhere else, it takes a step there.

    leg: length of a leg in metres. wide: what one unit of `side` is in metres.
    """
    count = len(poses)
    signs = {foot: 1 if foot[0] == "l" else -1 for foot in feet}
    spots = {foot: [_spot(pose, foot, signs[foot], leg, wide) for pose in poses] for foot in feet}
    ground = {foot: [pose[foot][2] <= LIFT and pose["up"] < .02 and tipped(pose) < 20 for pose in poses] for foot in feet}
    moving = {}
    for foot, at in spots.items():
        flags = [False] * count
        for n in range(1, count):
            long = times[n] - times[n - 1]
            if long > 1e-6 and ground[foot][n] and ground[foot][n - 1]:
                flags[n] = math.dist(at[n], at[n - 1]) / long > STILL
        for a, b in _runs([not f for f in flags]):  # a pause of a frame or two, also the still frames of a hit, does not end a shift
            if 0 < a and b < count - 1 and times[b] - times[a - 1] < .09:
                flags[a:b + 1] = [True] * (b - a + 1)
        moving[foot] = [(a - 1, b) for a, b in _runs(flags)]

    steps = {foot: [] for foot in feet}
    for foot in feet:
        for a, b in moving[foot]:
            pieces = max(1, round((times[b] - times[a]) / .42))  # a long shift is several steps
            edges = [a + round((b - a) * i / pieces) for i in range(pieces + 1)]
            for first, last in zip(edges, edges[1:]):
                partner = [other for other in feet if other != foot and any(c < last and first < d for c, d in moving[other])]
                start, end = times[first], times[last]
                if partner:  # both feet have to go: the one in front starts, the other one follows
                    way = (spots[foot][last][0] - spots[foot][first][0], spots[foot][last][1] - spots[foot][first][1])
                    lead = sum(w * (p - q) for w, p, q in zip(way, spots[foot][first], spots[partner[0]][first]))
                    if lead > 0 or lead == 0 and foot == feet[0]:
                        end = start + (end - start) * .60
                    else:
                        start = start + (end - start) * .42
                steps[foot].append((start, end, last))

    for foot, sign in signs.items():
        at, down = spots[foot], ground[foot]
        shift = [(0.0, 0.0)] * count  # how far the foot is from its planned place
        for a, b in _runs(down):
            here = at[a]
            mine = [step for step in steps[foot] if a <= step[2] <= b]
            plan = []
            for start, end, last in mine:
                goal = at[last]
                if math.dist(here, goal) >= SHORT:
                    plan.append((start, end, here, goal))
                    here = goal
            here, k = at[a], 0
            for n in range(a, b + 1):
                while k < len(plan) and times[n] >= plan[k][1]:
                    here, k = plan[k][3], k + 1
                height = 0.0
                spot = here
                if k < len(plan) and times[n] > plan[k][0]:
                    start, end, old, goal = plan[k]
                    f = (times[n] - start) / (end - start)
                    g = ease(f)
                    spot = tuple(x + (y - x) * g for x, y in zip(old, goal))
                    height = min(.13, .03 + .16 * math.dist(old, goal)) * math.sin(math.pi * f) ** .8
                    toes = "lt" if foot in ("lf", "lh") else "rt"
                    if foot in ("lf", "rf"):
                        poses[n][toes] += 22 * math.sin(math.pi * f) * (1 - f)
                shift[n] = (spot[0] - at[n][0], spot[1] - at[n][1])
                _put(poses[n], foot, sign, leg, wide, spot, max(height, poses[n][foot][2] if height else 0.0))
        for a, b in _runs([not d for d in down]):  # in the air the difference fades, and the foot comes down where it will stand
            for n in range(a, b + 1):
                x = y = 0.0
                if a > 0:
                    part = 1 - ease((times[n] - times[a - 1]) / SETTLE)
                    x, y = x + shift[a - 1][0] * part, y + shift[a - 1][1] * part
                if b < count - 1:
                    part = 1 - ease((times[b + 1] - times[n]) / SETTLE)
                    x, y = x + shift[b + 1][0] * part, y + shift[b + 1][1] * part
                if x or y:
                    _put(poses[n], foot, sign, leg, wide, (at[n][0] + x, at[n][1] + y))


def apart(one, two, times, distances, least, blows=()):
    """Two bodies cannot be in the same place. How many metres both together have to give way in every frame, already before they would meet and until a little after.

    one, two: the poses of two people. distances: how far apart they are in every frame. least: how far they have to be, one number or one for every frame.
    times: the body time of every frame. blows: the moments at which one of them hits the other. There they are exactly as close as the blow needs.
    """
    least = least if isinstance(least, (list, tuple)) else [least] * len(times)
    missing = [max(0.0, room - far) if tipped(a) < 40 and tipped(b) < 40 else 0.0 for a, b, far, room in zip(one, two, distances, least)]
    if not any(missing):
        return [0.0] * len(times)
    out = []
    for n in range(len(times)):
        way = max((gap * math.exp(-((n - m) / 5) ** 2) for m, gap in enumerate(missing) if abs(n - m) < 16), default=0.0)
        out.append(way * min((ease(abs(times[n] - moment) / .3) for moment in blows), default=1.0))
    return out


def drag(poses, times, leg, blows=(), arms=True):
    """Head, chest and hanging arms follow the body late and swing past. Around a blow everything is where the move wants it.

    blows: the moments of body time at which something touches.
    """
    forward = side = height = 0.0           # how far the loose parts hang behind, in metres
    vf = vs = vh = 0.0
    speeds = None
    for n, pose in enumerate(poses):
        if n and times[n] - times[n - 1] > 1e-6:
            long = times[n] - times[n - 1]
            last = poses[n - 1]
            now = tuple((pose[k] - last[k]) * m / long for k, m in (("fwd", 1), ("side", 1), ("up", leg)))
            now = tuple(v + (pose["hips"][i] - last["hips"][i]) * leg / long for v, i in zip(now, (1, 0, 2)))
            push = [max(-40, min(40, (v - w) / long)) for v, w in zip(now, speeds)] if speeds else (0, 0, 0)
            speeds = now
            pieces = max(1, math.ceil(long * 120))
            for _ in range(pieces):  # a damped spring, 2 swings a second
                d = long / pieces
                vf += (-160 * forward - 15 * vf - push[0]) * d
                vs += (-160 * side - 15 * vs - push[1]) * d
                vh += (-160 * height - 15 * vh - push[2]) * d
                forward, side, height = forward + vf * d, side + vs * d, height + vh * d
        free = min((min(1, abs(times[n] - moment) / .14) for moment in blows), default=1)
        free = free * free * (1 - min(1, tipped(pose) / 60))
        f, s, h = (max(-.16, min(.16, value)) * free for value in (forward, side, height))
        pose["nod"] += 62 * f + 40 * h
        pose["lean"] += 20 * f
        pose["bend"] += 22 * s
        pose["tilt"] += 34 * s
        if arms:
            for hand, sign in (("lh", 1), ("rh", -1)):
                x, y, z = pose[hand]
                low = max(0.0, min(1.0, -z))  # a hanging arm swings, a raised one is held
                pose[hand] = (x + sign * s * low * .7, y + f * low * 1.3, z + h * .55)
