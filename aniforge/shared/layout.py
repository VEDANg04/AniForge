"""Finds a spot for everything that belongs to a place (place.py), from words such as "at the back wall" or "all round".

The ground on which the actors move stays free. Nothing stands inside something else, furniture has its back to a wall and its front to the actors,
small things lie on a table. The same description always gives the same place, on every computer. Metres: x to the right, y away from the audience,
z up. turn: degrees round z, 0 looks at the audience. Standard library only.
"""

import math
import random
import re

try:
    from .place import INDOORS, THINGS
except ImportError:  # inside Blender the files of this folder are plain modules
    from place import INDOORS, THINGS

USUAL = (-2.2, 2.2, -1.0, 1.0)  # the ground that stays free if nothing is known about the film
WIDEST = (-6.5, 6.5, -2.6, 2.6)
SCALE = {"small": .74, "normal": 1.0, "large": 1.4}
# How high something hangs on a wall: metres from the floor to its lower edge.
HANGS = {"window": .85, "porthole": .55, "door": 0, "curtains": .35, "blackboard": .85, "whiteboard": .85, "notice_board": 1.0, "picture": 1.35, "poster": 1.05, "scroll": 1.0, "clock": 2.05, "mirror": .65, "wall_shelf": 1.35, "wall_lamp": 1.55, "screen": 1.1}
# What small things can stand on: (metres to its top, how far its middle is from the middle of the thing, how much room there is to the left and right)
TOPS = {"table": (.75, 0, .5), "round_table": (.755, 0, .28), "low_table": (.36, 0, .38), "school_desk": (.728, -.28, .16), "office_desk": (.745, .22, .5), "counter": (.95, 0, .95), "chest": (.82, 0, .34), "cupboard": (1.93, 0, .3), "bookshelf": (2.0, 0, .3), "shelf": (1.92, 0, .3), "stool": (.46, 0, 0),
        "bench": (.46, -.03, .5), "piano": (1.24, .12, .5), "fireplace": (1.21, -.03, .6), "barrels": (.88, 0, .2), "crates": (.48, .06, .3), "wall_shelf": (1.39, -.12, .4), "stove": (.90, .05, .2)}
FLAT = ("rug", "papers", "pond")  # one can stand on them
NEAT = ("school_desk", "bench", "column", "chair", "table", "round_table", "low_table", "lockers", "bed", "gravestone", "machine", "console")  # they stand in lines, not anyhow
STRINGS = ("flags", "lanterns", "bulbs", "garlands", "cables")
HARD = ("stone", "tiles", "wood", "concrete", "asphalt", "metal", "carpet", "marble", "cobbles")  # here plants grow in pots, or at the edge
SKY = ("kites", "birds")
TRAFFIC = ("car", "bus", "truck", "rickshaw", "scooter", "bicycle", "cart")
WILD = ("rock", "boulder", "log", "stump", "waterfall", "pond", "campfire", "snow_heap", "well", "firewood", "hay", "tent")  # never on a roof, in a room or on a platform
OUTSIDE = ("clothes_line", "street_lamp", "power_pole", "traffic_light", "hydrant", "floodlights", "goal", "hoop", "swing", "slide", "windmill", "lighthouse", "car", "bus", "truck", "rickshaw", "boat", "ship", "water_tank", "dish", "chimney", "aircon", "torii", "stall", "fountain", "arch", "pavilion", "vending_machine", "phone_box", "fence", "stone_wall")
AT_THE_EDGE = ("street_lamp", "power_pole", "floodlights", "traffic_light", "signpost", "vending_machine", "phone_box", "bin", "hoop", "goal")  # nobody puts a lamp post in the middle of a yard
ANYHOW = ("rock", "boulder", "log", "stump", "crystal", "snow_heap", "bricks", "tyres", "firewood", "broken_column", "pond", "bones", "treasure", "own")  # they have no front
DROP = {"roof": 11.0, "bridge": 8.0}  # metres from the deck down to the land or the water


def free_ground(shots):
    """The ground that the actors of a film need, from the places where they start and the metres that they go."""
    xs, ys = [USUAL[0] + .6, USUAL[1] - .6], [USUAL[2] + .4, USUAL[3] - .4]
    for shot in shots:
        for who, mark in (shot.get("marks") or {}).items():
            xs.append(mark["x"]), ys.append(mark["y"])
            for act in shot.get("actions", ()):
                how = act.get("how") or {}
                if act["who"] == who and how.get("metres"):
                    to = how.get("to")
                    if to in ("up", "down", "camera", "back"):
                        ys += [mark["y"] - (how["metres"] if to == "camera" else 0), mark["y"] + (how["metres"] if to == "back" else 0)]
                    else:
                        side = 1 if math.sin(math.radians(mark.get("yaw", 0))) >= 0 else -1
                        xs.append(mark["x"] + side * (-1 if to in ("away", "out", "in") else 1) * how["metres"])  # whoever comes in starts behind the mark, and a wall there would be carried away
    low = (min(xs) - .6, max(xs) + .6, min(ys) - .5, max(ys) + .5)
    return [round(max(WIDEST[0], low[0]), 2), round(min(WIDEST[1], low[1]), 2), round(max(WIDEST[2], low[2]), 2), round(min(WIDEST[3], low[3]), 2)]


def without_things(place, things):
    """The place without what somebody in the film picks up or holds. A model lists the sweet on the kitchen floor once for the place and once for the boy who eats it, and then it still lies there afterwards."""
    word = lambda name: (re.findall(r"[^\W\d_]+", name.lower()) or [""])[-1]
    held, rows, made = {word(thing["name"]) for thing in things}, place["own"], place.get("made", [])
    keep = [n for n, row in enumerate(rows) if word(row["name"]) not in held or row["count"] > 1 or max(row["width"], row["depth"], row["height"]) > 1.5]
    return {**place, "own": [rows[n] for n in keep], **({"made": [made[n] for n in keep]} if made else {})}


def frame(place):
    """The measures of the space: {"left", "right", "near", "far": where its walls or edges are, "high", "drop", "along": which way a street or a deck runs}. None for a side that is open."""
    space, big = place["space"], SCALE[place["size"]]
    x0, x1, y0, y1 = place.get("free") or USUAL
    middle, wide, deep = (x0 + x1) / 2, x1 - x0, y1 - y0
    if space == "room":
        w, d = max(7.6 * big, wide + 2.7), max(6.6 * big, deep + 3.0)
        return {"left": middle - w / 2, "right": middle + w / 2, "near": min(y0 - .9, -d * .44), "far": max(y1 + 1.75, d * .56), "high": {"small": 2.7, "normal": 3.1, "large": 3.9}[place["size"]], "drop": 0, "along": "x"}
    if space == "hall":
        w, d = max(17 * big, wide + 8), 21 * big
        return {"left": middle - w / 2, "right": middle + w / 2, "near": -d * .42, "far": d * .58, "high": 7.5 * big, "drop": 0, "along": "y"}
    if space == "cave":
        w, d = max(13 * big, wide + 4), 13 * big
        return {"left": middle - w / 2, "right": middle + w / 2, "near": -d * .42, "far": d * .58, "high": 5.2 * big, "drop": 0, "along": "x"}
    if space == "yard":
        w, d = max(15 * big, wide + 5), max(12.5 * big, deep + 6)
        return {"left": middle - w / 2, "right": middle + w / 2, "near": -d * .44, "far": d * .56, "high": None, "drop": 0, "along": "x"}
    if space == "roof":
        w, d = max(12 * big, wide + 4), max(9.5 * big, deep + 4)
        return {"left": middle - w / 2, "right": middle + w / 2, "near": -d * .46, "far": d * .54, "high": None, "drop": DROP["roof"], "along": "x"}
    if space == "platform":
        return {"left": None, "right": None, "near": min(-4.6, y0 - 1.8), "far": max(2.7, y1 + 1.1), "high": 4.3, "drop": 1.0, "along": "x"}
    if space == "bridge":
        half = max(2.9 * big, deep / 2 + 1.2)
        return {"left": None, "right": None, "near": -half, "far": half, "high": None, "drop": DROP["bridge"], "along": "x"}
    if space == "street":
        half = max(3.6 * big, 2.9)
        if wide <= 2 * half + .4:  # nobody goes far, so one can look down the street
            return {"left": middle - half, "right": middle + half, "near": None, "far": None, "high": None, "drop": 0, "along": "y"}
        return {"left": None, "right": None, "near": min(-half - 1.2, y0 - 1.5), "far": max(half, y1 + 1.6), "high": None, "drop": 0, "along": "x"}
    return {"left": None, "right": None, "near": None, "far": None, "high": None, "drop": 0, "along": "x"}


def roof_edge(place):
    """How far the roof over a platform reaches toward the rails. In the rain the actors stand in front of it, or they would not get wet."""
    f, front = frame(place), (place.get("free") or USUAL)[2]
    return max(f["near"] + 2.3, front - .35) if place["wet"] else min(f["near"] + 4.9, f["far"] - .4)


def dry(place):
    """(left, right, near, far) of the ground on which no rain falls, or None."""
    f, far_off = frame(place), 1e6
    if place["space"] in INDOORS:
        return f["left"], f["right"], -far_off, f["far"]
    return (-far_off, far_off, -far_off, roof_edge(place)) if place["space"] == "platform" else None


def shore(place):
    """How far behind the actors the water of a sea or a river begins, or None."""
    row = next((row["what"] for row in place["far"] if row["what"] in ("sea", "river", "islands")), None)
    if row is None or place["space"] in ("bridge", *INDOORS):
        return None
    if place["space"] == "roof":
        return 70.0
    near = (place.get("free") or USUAL)[3] + 5.6
    return near if place["space"] == "open" and place.get("floor") in ("sand", "water") else max(near, {"sea": 17.0, "river": 13.0, "islands": 17.0}[row])


def _chance(place, group, n):
    """The chance of one row of the description. It does not know the number of the row, so everything stays where it is when the user takes something else away."""
    word = "what" if group == "things" else "name"
    name = place[group][n][word]
    return random.Random(f"{place.get('seed', '')}|{group}|{name}|{sum(row[word] == name for row in place[group][:n])}")


class Floor:
    """What is taken already: on the ground as boxes, on the walls as stretches."""

    def __init__(self, place):
        self.place, self.frame, self.free = place, frame(place), tuple(place.get("free") or USUAL)
        self.taken, self.walls = [], {side: [] for side in ("back", "left", "right", "front")}
        self.spots, self.sights = [], []  # sights: (direction, half its width, metres) of houses that one should see from the stage
        self.water = shore(place)

    def fits(self, x, y, rx, ry, gap=.12, stage=True):
        x0, x1, y0, y1 = self.free
        if stage and x + rx > x0 and x - rx < x1 and y + ry > y0 and y - ry < y1:
            return False
        return all(abs(x - a) >= rx + ra + gap or abs(y - b) >= ry + rb + gap for a, b, ra, rb in self.taken)

    def inside(self, x, y, rx, ry):
        f = self.frame
        return (self.water is None or y + ry < self.water - .3) and all((f["left"] is None or x - rx >= f["left"] + .04, f["right"] is None or x + rx <= f["right"] - .04, f["near"] is None or y - ry >= f["near"] + .04, f["far"] is None or y + ry <= f["far"] - .04))

    def take(self, x, y, rx, ry):
        self.taken.append((x, y, rx, ry))

    def wall(self, side):
        """(where the wall begins, how long it is, the turn of what hangs on it), or None if there is no such wall."""
        f = self.frame
        line = {"back": f["far"], "front": f["near"], "left": f["left"], "right": f["right"]}[side]
        if line is None:
            return None
        if side in ("back", "front"):
            low, high = (f["left"] if f["left"] is not None else -16.0), (f["right"] if f["right"] is not None else 16.0)
        else:
            low, high = (f["near"] if f["near"] is not None else -9.0), (f["far"] if f["far"] is not None else 22.0)
        return line, low, high, {"back": 0, "front": 180, "left": 90, "right": -90}[side]

    def at_wall(self, side, s, away=0.0):
        """The point that is `s` along a wall and `away` metres in front of it."""
        line = self.wall(side)[0]
        return {"back": (s, line - away), "front": (s, line + away), "left": (line + away, s), "right": (line - away, s)}[side]


def _half(w, d, turn):
    """Half the ground that something needs, from left to right and from front to back, after it has been turned."""
    c, s = abs(math.cos(math.radians(turn))), abs(math.sin(math.radians(turn)))
    return (w * c + d * s) / 2, (w * s + d * c) / 2


def _toward(x, y, to=(0.0, 0.0)):
    """The turn of something that looks at a point."""
    return math.degrees(math.atan2(to[0] - x, -(to[1] - y)))


def _sides(where):
    return {"wall_back": ("back",), "back": ("back",), "wall_left": ("left",), "left": ("left",), "wall_right": ("right",), "right": ("right",), "sides": ("left", "right"), "front": ("front",)}.get(where, ("back", "left", "right"))


def _on_wall(floor, rng, item, where, count, w, h, low, spread=True):
    """Things that hang on a wall, or stand with their back to it: evenly spread, and nothing in front of something else."""
    out, sides = [], [side for side in _sides(where) if floor.wall(side)]
    if not sides:
        return out
    share = {side: count // len(sides) + (n < count % len(sides)) for n, side in enumerate(sides)}
    for side, many in share.items():
        line, begin, end, turn = floor.wall(side)
        begin, end = begin + .12, end - .12
        if side in ("left", "right"):  # what is behind the audience is seldom seen
            begin = max(begin, -3.4)
            end = min(end, 9.0)
        else:
            begin, end = max(begin, -9.0), min(end, 9.0)
        for k in range(many):
            wish = begin + (end - begin) * (k + .5) / many if spread else (begin + end) / 2 + (k - (many - 1) / 2) * w * 1.04
            wish += rng.uniform(-.12, .12) * (many > 1) * spread
            tries = sorted((begin + w / 2 + step * .12 for step in range(int(max(0, end - begin - w) / .12) + 1)), key=lambda s: abs(s - wish))
            for s in tries:
                if all(s + w / 2 + .05 <= a or s - w / 2 - .05 >= b or low + h <= c + .02 or low >= d - .02 for a, b, c, d in floor.walls[side]):
                    floor.walls[side].append((s - w / 2, s + w / 2, low, low + h))
                    out.append((side, s, turn))
                    break
    return out


def _grid(floor, rng, w, d, count, turn, region, gap=(.55, .42), loose=0.0):
    """Neat rows in a part of the floor: (left, right, near, far). They fill it from the actors outwards."""
    rx, ry = _half(w, d, turn)
    a, b, c, e = region
    nx, ny = max(1, int((b - a + gap[0]) / (2 * rx + gap[0]))), max(1, int((e - c + gap[1]) / (2 * ry + gap[1])))
    spots = []
    for i in range(nx):
        for j in range(ny):
            x = (a + b) / 2 + (i - (nx - 1) / 2) * (2 * rx + gap[0])
            y = (c + e) / 2 + (j - (ny - 1) / 2) * (2 * ry + gap[1])
            spots.append((x, y))
    middle = ((floor.free[0] + floor.free[1]) / 2, floor.free[3])
    spots.sort(key=lambda p: math.hypot(p[0] - middle[0], (p[1] - middle[1]) * .8))
    out = []
    for x, y in spots:
        if len(out) >= count:
            break
        x, y = x + rng.uniform(-loose, loose), y + rng.uniform(-loose, loose)
        if floor.fits(x, y, rx, ry, .05) and floor.inside(x, y, rx, ry):
            floor.take(x, y, rx, ry)
            out.append((x, y, turn + rng.uniform(-60, 60) * loose))
    return out


def _region(floor, where, space, tall):
    """The part of the ground that a word means: (left, right, near, far)."""
    x0, x1, y0, y1 = floor.free
    f = floor.frame
    left, right = (f["left"] if f["left"] is not None else x0 - 8.5), (f["right"] if f["right"] is not None else x1 + 8.5)
    near, far = (f["near"] if f["near"] is not None else y0 - 6.5), (f["far"] if f["far"] is not None else y1 + 8.5)
    if where in ("back", "wall_back", "far", "rows"):
        close = max(y1 + .25, far - 2.4) if f["far"] is not None and where != "rows" and tall else y1 + .25
        return (max(left, x0 - 5.5), min(right, x1 + 5.5), close, far)
    if where in ("left", "wall_left"):
        return (left, x0 - .15, max(near, y0 - 2.6), min(far, y1 + 6.0))
    if where in ("right", "wall_right"):
        return (x1 + .15, right, max(near, y0 - 2.6), min(far, y1 + 6.0))
    if where == "front":
        return (left, right, max(near, y0 - 4.2), y0 - .5)
    return (left, right, near, far)


def _scatter(floor, rng, w, d, h, count, where, space, faces=True, gap=.25, region=None, turn=None):
    """Free spots on the ground, well apart from each other and from the middle of the picture."""
    out = []
    parts = [where] if where not in ("sides", "corners") else ["left", "right"]
    for n in range(count):
        part = parts[n % len(parts)]
        a, b, c, e = region or _region(floor, part, space, h)
        best = None
        for _ in range(70):
            x, y = rng.uniform(a, max(a + .01, b)), rng.uniform(c, max(c + .01, e))
            if where == "around" and region is None:  # a ring round the actors
                angle, far = rng.uniform(0, 2 * math.pi), rng.uniform(1.4, 8.5)
                x, y = (floor.free[0] + floor.free[1]) / 2 + math.cos(angle) * ((floor.free[1] - floor.free[0]) / 2 + far), math.sin(angle) * ((floor.free[3] - floor.free[2]) / 2 + far) + .8
            if where == "corners":
                x, y = (a if part == "left" else b) + rng.uniform(0, .8) * (1 if part == "left" else -1), rng.choice([c, e, e]) + rng.uniform(-.7, .7)
            t = turn if turn is not None else (_toward(x, y) + rng.uniform(-24, 24) if faces else rng.uniform(0, 360))
            if faces and turn is None and part == "back" and region is None:  # in a narrow strip a wide board stands along it, or it only fits behind the faces
                t *= min(1.0, (e - c) / (3 * max(w, d)))
            if space in INDOORS and turn is None and faces:
                t = round(_toward(x, y) / 90) * 90 + rng.uniform(-5, 5)
            rx, ry, luck = *_half(w, d, t), rng.random()  # drawn for every try, so the next tries are the same if this one is not free
            if not floor.fits(x, y, rx, ry, gap) or not floor.inside(x, y, rx, ry):
                continue
            apart = min([math.hypot(x - p[0], y - p[1]) for p in out] + [4.0])
            covers = max(0.0, 1.3 + .8 * rx - abs(x)) * (y > 0) * (h > 1.4) * .9  # a large thing right behind the faces makes them hard to see
            if h > 2.2 and any(abs(math.atan2(x, y) - way) < wide and math.hypot(x, y) < far for way, wide, far in floor.sights):
                covers += 1.4  # and a tree in front of the house hides the house
            edge = abs(x) / max(1.0, abs(a), abs(b)) * .3
            bad = -min(apart, 3.0) * .5 + covers + edge + .06 * max(0.0, y - floor.free[3]) + .15 * luck
            if best is None or bad < best[0]:
                best = (bad, x, y, t, rx, ry)
        if best:
            floor.take(*best[1:3], *best[4:])
            out.append(best[1:4])
    return out


def _above(floor, rng, name, count, w, place):
    """What hangs over the heads: cords from side to side, lamps in a line under the ceiling."""
    f, out = floor.frame, []
    middle = (floor.free[0] + floor.free[1]) / 2
    high = f["high"] - .10 if f["high"] else {"small": 3.3, "normal": 3.7, "large": 4.3}[place["size"]]
    if name in STRINGS or w > 3:
        if f["along"] == "y" and f["left"] is not None and place["space"] == "street":  # from house to house
            return [((f["left"] + f["right"]) / 2, -1.5 + 2.6 * k + rng.uniform(-.3, .3), high + rng.uniform(-.15, .5), rng.uniform(-7, 7), f["right"] - f["left"] + .3) for k in range(min(count, 9))]
        for k in range(min(count, 6)):
            y = [1.9, 3.8, -.4, 5.9, -2.4, 8.2][k] + rng.uniform(-.3, .3)
            if f["far"] is not None and y > f["far"] - .2:
                y = f["far"] - .4 - .5 * k
            long = min(18.0, f["right"] - f["left"]) if f["left"] is not None else 12.0
            out.append((middle, y, high + rng.uniform(-.1, .4) * (f["high"] is None), rng.uniform(-9, 9) * (f["left"] is None), long))
        return out
    if f["high"] is None:
        return []
    a, b, c, e = _region(floor, "everywhere", place["space"], 0)
    a, b, c, e = max(a, middle - 7), min(b, middle + 7), max(c, -4), min(e, 9)
    across = max(1, round(math.sqrt(count * (b - a) / max(1, e - c))))
    rows = max(1, math.ceil(count / across))
    for k in range(count):
        i, j = k % across, k // across
        out.append((a + (b - a) * (i + .5) / across, c + (e - c) * (j + .5) / rows, high, 0, None))
    return out


def belongs(name, space, edge):
    """Whether a thing can be in such a space at all."""
    if name in WILD and space in ("roof", "room", "hall", "platform", "bridge") or name == "ladder" and space in ("open", "platform", "bridge"):
        return False  # a pond on a roof, or a ladder with nothing to lean on
    if name in ("fence", "stone_wall") and edge != "none":
        return False  # one fence is enough
    hangs = name in THINGS and THINGS[name][4] == "w" and name != "neon_sign"
    return not hangs or space in ("room", "hall") or space in ("yard", "roof") and edge == "wall" or name == "clock" and space == "platform"


FIRST = ("throne", "altar", "porthole", "blackboard", "whiteboard", "fireplace", "window", "door")  # what gives a wall its order
BOARDS = ("blackboard", "whiteboard", "throne", "altar")  # to which a class or an audience looks


class _Things:
    """Every thing in its place: first what gives the walls their order, then furniture, then what hangs, and small things on top of others at last."""

    def __init__(self, floor, place):
        self.floor, self.place, self.space, self.frame = floor, place, place["space"], floor.frame
        self.last, self.tops, self.items = {}, [], []
        for n, row in enumerate(place["things"]):
            what, w, d, h, stands = THINGS[row["what"]]
            size = min(row["size"], 1.25) if h > 3 and row["what"] not in ("statue", "arch", "torii", "crystal", "planet") else row["size"]  # a lamp post twice as high as usual only looks wrong
            self.items.append(("things", n, row["what"], w * size, d * size, h * size, stands, {**row, "size": size}))
        for n, row in enumerate(place["own"]):
            wall = row["where"].startswith("wall")
            stands = "a" if row["where"] == "above" else "w" if wall and row["depth"] < .5 else "m" if wall else "t" if max(row["width"], row["height"]) < .45 and row["where"] == "on_last" else "g"
            self.items.append(("own", n, "own", row["width"], row["depth"], row["height"], stands, row))
        self.board = next((_sides(row["where"])[0] for name in BOARDS for _, _, what, *_, row in self.items if what == name), None)
        for item in sorted(self.items, key=self._order):
            self._put_all(*item)

    @staticmethod
    def _order(item):
        _, n, name, w, d, _, stands, _ = item
        return (0, FIRST.index(name), 0, n) if name in FIRST else ({"m": 1, "w": 2, "g": 3, "a": 4, "t": 5}[stands], name != "own", -w * d, n)  # what was built for this film goes first

    def put(self, group, n, k, x, y, z, turn, size, side=None):
        self.floor.spots.append({"group": group, "n": n, "k": k, "x": round(x, 3), "y": round(y, 3), "z": round(z, 3), "turn": round(turn, 1), "size": size, **({"wall": side} if side else {})})
        self.last.setdefault((group, n), []).append(self.floor.spots[-1])

    def named(self, *names):
        return [spot for spot in self.floor.spots if spot["group"] == "things" and self.place["things"][spot["n"]]["what"] in names]

    def _put_all(self, group, n, name, w, d, h, stands, row):
        space, f, rng = self.space, self.frame, _chance(self.place, group, n)
        where, count, size = row["where"], round(row["count"]), row.get("size", 1.0)
        put = lambda k, x, y, z, turn, scale=size, side=None: self.put(group, n, k, x, y, z, turn, scale, side)
        if where in ("above", "on_last") and stands in ("g", "m", "w") and name != "own" or where == "far" and stands == "w":
            where = "back"  # a mast with lamps stands on the ground, although its light is above
        if name == "column" and space == "platform" or name == "steps" and self.named("throne") or space == "room" and name in OUTSIDE and where != "far":
            return  # the place has them already, or they would be absurd
        if name == "planet":  # it fills a good part of the sky behind the actors
            return put(0, rng.uniform(-26, 26), 128, 46 if space not in INDOORS else 14, rng.uniform(-25, 25), max(.6, min(1.6, size)) * (.6 if space in INDOORS else 1))
        if name in SKY or where == "far" and stands == "a":
            for k in range(min(count, 2) if name in SKY else 1):
                put(k, rng.uniform(-8, 8), 20 + 14 * k, 3, rng.uniform(-20, 20))
            return
        if stands == "a" or where == "above":
            for k, (x, y, z, turn, long) in enumerate(_above(self.floor, rng, name, count, w, self.place)):
                put(k, x, y, z, turn)
                if long:
                    self.floor.spots[-1]["long"] = round(long, 2)
            return
        if name == "train":
            return put(0, 0, (f["far"] + 1.9) if space == "platform" else self.floor.free[3] + 6.5, -(f["drop"] - .18) if space == "platform" else .18, 0, 1.0)
        if name in ("boat", "ship") and (space == "bridge" or self.floor.water is not None):
            return self._afloat(name, count, d, put, rng)
        if where == "far" and stands != "t":
            return self._far_away(count, put, rng)
        if not belongs(name, space, self.place["edge"]):
            return
        if (name in ("aircon", "neon_sign") or name == "own" and stands == "w") and space in ("street", "yard", "roof"):
            return self._on_houses(name, count, put, rng)
        if stands == "w":
            return self._hang(name, where, count, w, h, put, rng)
        if (stands == "m" and where not in ("front", "rows") or name in AT_THE_EDGE and space in ("yard", "roof")) and self.floor.wall(_sides(where)[0]) and space not in ("street", "cave"):
            if any(self._at_walls(part, count, w, d, h, put, rng) for part in (where, "right", "left", "back", "front")):
                return
        if stands == "t":
            return self._on_top(n, where, count, w, d, h, put, rng)
        if name in FLAT and name != "pond":
            free = self.floor.free
            for k in range(count):
                x, y = ((free[0] + free[1]) / 2, .35) if k == 0 and name == "rug" else (rng.uniform(free[0] - 1.5, free[1] + 1.5), rng.uniform(free[2] - 1, free[3] + 2.5))
                if self.floor.inside(x, y, w / 2, d / 2):
                    put(k, x, y, .004 + .002 * k, 0 if name == "rug" else rng.uniform(0, 360))
            return
        if where == "rows" or name in NEAT and count > 2 and space in ("room", "hall", "yard", "platform"):
            return self._rows(name, where, count, w, d, h, put, rng)
        if space == "street":
            return self._along_the_street(name, where, count, w, d, h, put, rng)
        faces = name not in ANYHOW or name == "own" and where != "everywhere"
        turn = rng.choice([0, 180]) + rng.uniform(-4, 4) if name in TRAFFIC and space in ("bridge", "platform") else None
        # The set vocabulary has only one direction per item. A second
        # direction can survive in the quoted description of a custom prop.
        region = None
        if name == "own" and where == "back" and (side := re.search(r"\b(?:back|rear)[ -]+(left|right)\b", row["because"], re.I)):
            a, b, c, e = _region(self.floor, where, space, h)
            region = (a, min(b, -w / 2), c, e) if side[1].lower() == "left" else (max(a, w / 2), b, c, e)
        done = 0
        for smaller, part in ((1.0, where), (1.0, "around" if where != "front" else "front"), (.72, "around" if where != "front" else "front")):  # rather somewhere else or a little smaller than not at all
            if done and done >= .5 * count:
                break
            for x, y, t in _scatter(self.floor, rng, w * smaller, d * smaller, h * smaller, count - done, part, space, faces, gap=.25 if smaller == 1 and part == where else .08, turn=turn, region=region if part == where else None):
                put(done, x, y, 0, t, size * smaller if isinstance(size, float) or smaller < 1 else size)
                done += 1

    def _afloat(self, name, count, d, put, rng):
        """Boats lie on the water, and the first one on the beach if there is one."""
        if self.space == "bridge":
            for k in range(min(count, 6)):
                put(k, rng.uniform(-14, 14), self.frame["far"] + (rng.uniform(5, 18) if name == "boat" else rng.uniform(26, 44)), -self.frame["drop"] + .05, rng.uniform(-30, 30))
            return
        begin = self.floor.water
        for k in range(min(count, 6)):
            on_land = k == 0 and name == "boat" and self.place.get("floor") == "sand"
            x = rng.choice([-1, 1]) * rng.uniform(2.6, 5.5) if k < 2 else rng.uniform(-13, 13)
            y = begin - 1.0 if on_land else begin + (rng.uniform(2, 11) if name == "boat" else rng.uniform(30, 55))
            put(k, x, y, 0 if on_land else -.06, rng.uniform(-35, 35))
            if on_land:
                self.floor.take(x, y, 1.9, 1.2)

    def _far_away(self, count, put, rng):
        """Outside of the room, the yard or the platform, where one can still see it."""
        begin = max(self.floor.free[3] + 12, (self.frame["far"] or 0) + (5 if self.space in INDOORS else 12))
        low = -self.frame["drop"] if self.space in ("roof", "bridge") else 0
        for k in range(min(count, 6)):
            y = begin + rng.uniform(0, 9)
            put(k, rng.uniform(-.62, .62) * y, y, low, _toward(0, 1) + rng.uniform(-20, 20))

    def _on_houses(self, name, count, put, rng):
        """Boxes and signs on the fronts of the houses near by."""
        walls = [spot for spot in self.floor.spots if spot["group"] == "buildings" and spot["detail"] == 2]
        for k, spot in enumerate(rng.sample(walls, min(count, len(walls)))):
            wide = self.place["buildings"][spot["n"]]["width"]
            aside, c, q = rng.uniform(-.36, .36) * wide, math.cos(math.radians(spot["turn"])), math.sin(math.radians(spot["turn"]))
            put(k, spot["x"] + aside * c + .22 * q, spot["y"] + aside * q - .22 * c, rng.uniform(2.7, 3.4), spot["turn"])

    def _hang(self, name, where, count, w, h, put, rng):
        if name == "clock" and self.space == "platform":  # it hangs from the roof, with a face to either side
            x = self.floor.free[1] + 1.3 if rng.random() < .5 else self.floor.free[0] - 1.3
            for k, turn in enumerate((90, -90)):
                put(k, x, roof_edge(self.place) - .6, self.frame["high"] - .55 - .36 * 1.9, turn, 1.9)
            return
        if self.space not in ("room", "hall") and not (self.space in ("yard", "roof") and h <= 1.3 and self.place["edge"] == "wall"):
            return  # there is no wall to hang it on
        low, high = HANGS.get(name, 1.25), self.frame["high"] or 2.2
        if name == "own":
            low = max(0.0, 1.35 - h / 2) if h < 2.2 else 0.0
        if name == "curtains":  # they belong to the windows
            for k, spot in enumerate(self.named("window")):
                put(k, spot["x"], spot["y"], spot["z"] - .30 * spot["size"], spot["turn"], spot["size"], spot["wall"])
            return
        if low + h > high - .08:
            low = max(0.0, high - .08 - h)
        if name in ("poster", "picture", "scroll", "clock", "wall_lamp"):  # a wall is no gallery
            count = min(count, 3 * len(_sides(where)))
        found = _on_wall(self.floor, rng, name, where, count, w, h, low, name not in ("blackboard", "whiteboard", "porthole"))
        for other in ("left", "right", "back", "front"):  # its wall is full
            found = found or _on_wall(self.floor, rng, name, other, count, w, h, low)
        for k, (side, s, turn) in enumerate(found):
            put(k, *self.floor.at_wall(side, s), low, turn, side=side)
            if name == "door":  # nothing stands in front of a door
                self.floor.take(*self.floor.at_wall(side, s, .5), *_half(w, 1.0, turn))

    def _at_walls(self, where, count, w, d, h, put, rng):
        """Furniture with its back to the wall. Returns how many have found a place."""
        done = 0
        for side, s, turn in _on_wall(self.floor, rng, "", where, count, w, h, 0.0, count > 1):
            x, y = self.floor.at_wall(side, s, d / 2 + .04)
            rx, ry = _half(w, d, turn)
            if self.floor.fits(x, y, rx, ry, .02):
                self.floor.take(x, y, rx, ry)
                put(done, x, y, 0, turn)
                done += 1
        return done

    def _on_top(self, n, where, count, w, d, h, put, rng):
        """Small things stand on tables and shelves, best on the thing that was named right before."""
        before = max((key for key in self.last if key[0] == "things" and key[1] < n), key=lambda key: key[1], default=None) if where == "on_last" else None
        what = lambda spot: self.place["things"][spot["n"]]["what"]
        places = [spot for spot in self.last.get(before, ()) if what(spot) in TOPS] or self.named(*(name for name, (top, *_) in TOPS.items() if top < 1.5 or h > .15 and w < .3))
        rng.shuffle(places)
        for k in range(min(count, 2 * len(places) if places else 3)):
            if not places:
                for x, y, turn in _scatter(self.floor, rng, w, d, h, 1, "sides", self.space):
                    put(k, x, y, 0, turn)
                continue
            spot = places[k % len(places)]
            top, back, room = TOPS[what(spot)]
            s = spot["size"]
            aside = (rng.uniform(.25, 1) * rng.choice([-1, 1]) if self.tops else rng.uniform(-1, 1)) * max(0, room * s - w * .3)
            if any(abs(aside - other[1]) < w * .8 and other[0] is spot for other in self.tops):
                aside = -aside
            self.tops.append((spot, aside))
            c, q = math.cos(math.radians(spot["turn"])), math.sin(math.radians(spot["turn"]))
            put(k, spot["x"] + aside * c - back * s * q, spot["y"] + aside * q + back * s * c, spot["z"] + top * s, spot["turn"] + rng.uniform(-14, 14))

    def _rows(self, name, where, count, w, d, h, put, rng):
        """Desks, benches and columns in lines. A class looks at its board."""
        floor, k = self.floor, 0
        if name == "column":
            middle, half = (floor.free[0] + floor.free[1]) / 2, max((floor.free[1] - floor.free[0]) / 2 + .8, 3.4)
            for j in range(math.ceil(count / 2)):
                for side in (-1, 1):
                    x, y = middle + side * half, floor.free[3] + .8 + j * 3.4
                    if k < count and floor.inside(x, y, w / 2, d / 2) and floor.fits(x, y, w / 2, d / 2):
                        floor.take(x, y, w / 2, d / 2)
                        put(k, x, y, 0, 0)
                        k += 1
            return
        turn = {"back": 180, "left": -90, "right": 90, "front": 0}.get(self.board, 0) if name in ("school_desk", "bench", "chair") else 0
        parts = {"sides": ("left", "right"), "around": ("left", "right", "back"), "rows": ("back", "left", "right"), "everywhere": ("back", "left", "right")}.get(where, (where,))
        for i, part in enumerate(parts):
            for x, y, t in _grid(floor, rng, w, d, count // len(parts) + (i < count % len(parts)), turn, _region(floor, part, self.space, h), loose=.0 if name == "machine" else .04):
                put(k, x, y, 0, t)
                k += 1

    def _along_the_street(self, name, where, count, w, d, h, put, rng):
        """At the foot of the houses, one after the other along the street."""
        f, deep, away = self.frame, 2.2 if name in ("car", "bus", "truck") else 1.0, f_along(self.frame)
        for k in range(count):
            if away:
                side = where if where in ("left", "right") else ("left", "right")[(k + rng.randrange(2) * (count == 1)) % 2]
                x = (f["left"] + .1, f["left"] + deep + d) if side == "left" else (f["right"] - deep - d, f["right"] - .1)
                step = 15.5 / count
                region, turn = (*x, -1.5 + step * k, -1.5 + step * (k + 1)), {"left": 90, "right": -90}[side] + rng.uniform(-6, 6)
            else:
                y = (f["near"] + .1, f["near"] + deep + d) if where == "front" else (f["far"] - deep - d, f["far"] - .1)
                step = 18.0 / count
                region, turn = (-9 + step * k, -9 + step * (k + 1), *y), (180 if where == "front" else 0) + rng.uniform(-6, 6)
            if name in TRAFFIC:
                turn = (90 if away else 0) + rng.choice([0, 180]) + rng.uniform(-4, 4)
            whole = (*region[:2], -1.5, 14) if away else (-9, 9, *region[2:])
            for x, y, t in _scatter(self.floor, rng, w, d, h, 1, where, self.space, region=region, turn=turn) or _scatter(self.floor, rng, w, d, h, 1, where, self.space, region=whole, turn=turn, gap=.05):
                put(k, x, y, 0, t)


def f_along(frame):
    """Whether one looks down the street, and not at the houses on its other side."""
    return frame["along"] == "y"


def _houses(floor, place):
    """Houses along the street, round the yard, in the open country, or below the roof."""
    f, space, rows = floor.frame, place["space"], place["buildings"]
    if not rows or space == "cave":
        return
    rng = random.Random(f"{place.get('seed', '')}|houses")

    def put(n, k, x, y, z, turn, detail):
        floor.spots.append({"group": "buildings", "n": n, "k": k, "x": round(x, 2), "y": round(y, 2), "z": round(z, 2), "turn": round(turn, 1), "size": 1.0, "detail": detail})

    def choose(side, k):
        """Which kind of house stands on this side."""
        near = [n for n, row in enumerate(rows) if row["where"] in (side, "sides", "around", "rows", "everywhere", "back" if side == "back" else side)] or [n for n, row in enumerate(rows) if row["where"] != "far"] or list(range(len(rows)))
        return near[(k + rng.randrange(2) * (len(near) > 2)) % len(near)]
    k = 0
    if space in ("room", "hall"):  # one sees them through the windows
        sides = [side for row in place["things"] if row["what"] in ("window", "door", "porthole") for side in _sides(row["where"])] or ["back", "left", "right"]
        for n, row in enumerate(rows):
            for _ in range(min(3, round(row["count"]))):
                side, out = sides[k % len(sides)], rng.uniform(12, 22)
                x, y = {"back": (rng.uniform(-13, 13), f["far"] + out), "front": (rng.uniform(-13, 13), f["near"] - out), "left": (f["left"] - out, rng.uniform(-6, 12)), "right": (f["right"] + out, rng.uniform(-6, 12))}[side]
                put(n, k, x, y, 0, _toward(x, y) + rng.uniform(-12, 12), 1)
                k += 1
        return
    if space == "street":
        lines = (("left", f["left"], 90), ("right", f["right"], -90)) if f["along"] == "y" else (("back", f["far"] + 1.5, 0), ("front", f["near"] - 1.5, 180))
        for side, line, turn in lines:
            s, end = (-9.0, 34.0) if f["along"] == "y" else (-34.0, 34.0)
            if side == "front":
                s, end = -20.0, 20.0
            while s < end:
                n = choose(side if side != "front" else "right", k)
                w = rows[n]["width"] * 1.02
                if side in ("back", "left", "right") and rng.random() < .16 and s > -8:
                    s += rng.uniform(1.2, 2.4)  # a gap through which one looks into the distance
                at = s + w / 2
                x, y = (line, at) if f["along"] == "y" else (at, line)
                near = math.hypot(x, y - 2) < 17
                put(n, k, x + (-.05 if side == "left" else .05 if side == "right" else 0), y, 0, turn, 2 if near else 1)
                s += w + rng.uniform(.0, .25)
                k += 1
        if f["along"] == "y":  # what closes the end of the street
            n = next((n for n, row in enumerate(rows) if row["where"] in ("back", "far")), choose("back", k))
            put(n, k, 0, 37, 0, 0, 1)
        return
    if space == "roof":
        few = [n for n, row in enumerate(rows) if row["where"] == "far" or row["count"] <= 2]  # a palace, a tower: only as often as it says
        many = [n for n in range(len(rows)) if n not in few] or [max(range(len(rows)), key=lambda i: rows[i]["count"])]
        marks = [(n, rng.uniform(-1.0, 1.0), rng.uniform(24, 44)) for n in few if n not in many for _ in range(min(5, round(rows[n]["count"])))]
        for n, angle, far in marks:
            put(n, k, math.sin(angle) * far * 1.12, math.cos(angle) * far, -floor.frame["drop"], math.degrees(-angle), 1)
            k += 1
        for ring, (far, detail) in enumerate(((14, 1), (22, 0), (30, 0), (39, 0), (50, 0), (63, 0))):
            count = round(far * 1.02)
            for j in range(count):
                angle = math.radians(-118 + 236 * (j + .5 * (ring % 2)) / count) + rng.uniform(-.02, .02)
                if any(abs(angle - a) * far < 7.5 and abs(far - r) < 6 for _, a, r in marks):
                    continue
                n = many[rng.randrange(len(many))]
                high = rows[n]["storeys"] * 3.0
                down = -floor.frame["drop"] - max(0.0, high - (6.5 if ring < 2 else 9.0)) * .85 + rng.uniform(-1.2, .6)  # one looks over their roofs
                put(n, k, math.sin(angle) * far * 1.12, math.cos(angle) * far + 1.0, down, math.degrees(-angle) + rng.choice([0, 0, 90, -90]) + rng.uniform(-9, 9), detail)
                k += 1
        return
    for n, row in enumerate(rows):
        for j in range(round(row["count"])):
            where, w = row["where"], row["width"]
            if space == "platform" and not k and where != "far":  # the station stands where the platform ends, and looks along it
                side = {"left": -1, "right": 1}.get(where) or rng.choice([-1, 1])
                x, y = (floor.free[1] + 11.5) if side > 0 else (floor.free[0] - 11.5), f["far"] - .9 - w / 2
                floor.take(x + side * 4, y, 4, w / 2)
                put(n, k, x, y, 0, -90 * side, 2)
                k += 1
                continue
            if space in ("platform", "bridge"):
                x, y, detail = rng.uniform(-34, 34), f["far"] + (rng.uniform(15, 26) if space == "platform" else rng.uniform(36, 60)), 1 if space == "platform" else 0
                put(n, k, x, y, -f["drop"] * (space == "bridge"), rng.uniform(-8, 8), detail)
                k += 1
                continue
            best = None
            for _ in range(60):
                if where == "far":
                    x, y = rng.uniform(-34, 34), rng.uniform(32, 52)
                elif where in ("left", "right"):
                    x, y = (-1 if where == "left" else 1) * rng.uniform(9.5, 15), rng.uniform(1, 15)
                elif where in ("sides", "around"):
                    x, y = rng.choice([-1, 1]) * rng.uniform(9.5, 17), rng.uniform(-3, 18)
                else:
                    x, y = rng.uniform(-13, 13), rng.uniform(11, 19)
                if space == "yard":  # right behind the edge
                    side = {"back": "back", "far": "back", "left": "left", "right": "right"}.get(where, rng.choice(["left", "back", "right"]))
                    out = .5 if where != "far" else 14
                    x, y = {"back": (rng.uniform(f["left"], f["right"]) if j else (f["left"] + f["right"]) / 2, f["far"] + out), "left": (f["left"] - out, rng.uniform(f["near"] + 2, f["far"])), "right": (f["right"] + out, rng.uniform(f["near"] + 2, f["far"]))}[side]
                    turn = {"back": 0, "left": 90, "right": -90}[side]
                else:
                    turn = _toward(x, y) + rng.uniform(-14, 14)
                rx, ry = _half(w, min(9, w * .85), turn)
                shift = min(9, w * .85) / 2  # the front of a house stands on its spot
                mx, my = x - math.sin(math.radians(turn)) * shift, y + math.cos(math.radians(turn)) * shift
                if not floor.fits(mx, my, rx, ry, .3):
                    continue
                bad = abs(x) * .02 + rng.random() * .4 + (max(0, 3 - abs(x)) * .3 if space == "open" else 0)
                if best is None or bad < best[0]:
                    best = (bad, x, y, turn, mx, my, rx, ry)
            if best:
                floor.take(*best[4:])
                if where != "far" and best[2] > 0:
                    floor.sights.append((math.atan2(best[1], best[2]), .55 * w / max(4, math.hypot(*best[1:3])), math.hypot(*best[1:3])))
                put(n, k, *best[1:3], 0, best[3], 2 if math.hypot(*best[1:3]) < 19 else 1 if math.hypot(*best[1:3]) < 34 else 0)
                k += 1


AMOUNT = {"one": 1, "few": 4, "some": 9, "many": 20}


def _plants(floor, place):
    """Single plants with their places. A carpet has none: the renderer grows it where a camera looks."""
    f, space = floor.frame, place["space"]
    for n, plan in sorted(enumerate(place["plants"]), key=lambda one: AMOUNT.get(one[1]["amount"], 0)):  # the three birches first, or the forest has taken every spot
        if plan["amount"] == "carpet":
            continue
        rng = _chance(place, "plants", n)
        tall, where, count = plan["height"], plan["where"], AMOUNT[plan["amount"]]
        wide = {"tree": .62, "conifer": .5, "palm": .5, "bush": .9, "bamboo": .28, "cactus": .5}.get(plan["form"], .5) * tall
        trunk = min(wide, {"tree": .11, "palm": .12, "conifer": .30, "bamboo": .2}.get(plan["form"], .9) * tall)

        def put(k, x, y, z=0.0, **more):
            floor.spots.append({"group": "plants", "n": n, "k": k, "x": round(x, 2), "y": round(y, 2), "z": round(z, 2), "turn": round(rng.uniform(0, 360) if plan["form"] != "vine" else more.pop("turn", 0), 1), "size": round(rng.uniform(.84, 1.16), 3), **more})
        if plan["form"] == "vine":
            top = f["high"] or {"wall": 2.5, "wire_fence": 3.4, "arcade": 3.6, "columns": 3.6}.get(place["edge"])
            if space == "street":  # on the fronts of the houses
                walls = [spot for spot in floor.spots if spot["group"] == "buildings" and spot["detail"] == 2]
                for k, spot in enumerate(rng.sample(walls, min(count, len(walls), 6))):
                    aside, c, q = rng.uniform(-.38, .38) * place["buildings"][spot["n"]]["width"], math.cos(math.radians(spot["turn"])), math.sin(math.radians(spot["turn"]))
                    put(k, spot["x"] + aside * c + .08 * q, spot["y"] + aside * q - .08 * c, 3.0, turn=spot["turn"])
            elif top:
                for k, (side, s, turn) in enumerate(_on_wall(floor, rng, "vine", where, min(count, 8), 1.2, min(tall, top), max(0, top - tall))):
                    x, y = floor.at_wall(side, s, .06)
                    put(k, x, y, top, turn=turn)
            continue
        if space in ("room", "hall", "platform") and (tall > 1.9 or where == "far"):  # outside, seen through the windows or over the rails
            for k in range(min(count, 9)):
                side = rng.choice(["back", "left", "right"]) if space != "platform" else "back"
                out = rng.uniform(3, 11)
                x, y = {"back": (rng.uniform(-11, 11), f["far"] + out + (6 if space == "platform" else 0)), "left": ((f["left"] or -12) - out, rng.uniform(-3, 9)), "right": ((f["right"] or 12) + out, rng.uniform(-3, 9))}[side]
                put(k, x, y)
            continue
        if space in ("room", "hall", "platform") or place.get("floor") in HARD and space in ("yard", "street", "bridge") and tall < 2.4 and plan["form"] not in ("grass", "lily"):  # in a pot
            for k, (x, y, _) in enumerate(_scatter(floor, rng, .5, .5, tall, min(count, 6), "corners" if where in ("corners", "around") and space in ("room", "hall") else where, space)):
                put(k, x, y, .30, pot=True)
            continue
        if place.get("floor") in HARD and plan["form"] == "grass" and space in ("yard", "street", "bridge"):  # in the cracks at the edge
            for k in range(min(2 * count, 24)):
                side = rng.choice([side for side in ("back", "left", "right") if floor.wall(side)] or ["back"])
                if floor.wall(side):
                    _, low, high, _ = floor.wall(side)
                    x, y = floor.at_wall(side, rng.uniform(max(low, -10), min(high, 12)), rng.uniform(.08, .5))
                    put(k, x, y)
            continue
        if space == "roof":  # plants in pots on the roof, trees down between the houses
            if tall > 2.4 or where == "far":
                for k in range(count * 2):
                    angle, far = rng.uniform(-1.9, 1.9), rng.uniform(10, 40)
                    put(k, math.sin(angle) * far, math.cos(angle) * far, -f["drop"] + 1.5)
            else:
                for k, (x, y, _) in enumerate(_scatter(floor, rng, .5, .5, tall, min(count, 9), where, space)):
                    put(k, x, y, .30, pot=True)
            continue
        if where == "far":
            for k in range(count * 3):
                angle, far = rng.uniform(-1.35, 1.35), rng.uniform(24, 48)
                put(k, math.sin(angle) * far, math.cos(angle) * far, far=True)
            continue
        if space == "street":
            for k in range(min(count, 8)):
                region = (f["left"] + .2, f["left"] + 1.0, -2, 14) if f["along"] == "y" and k % 2 else (f["right"] - 1.0, f["right"] - .2, -2, 14) if f["along"] == "y" else (-12, 12, f["far"] + .2, f["far"] + 1.2)
                for x, y, _ in _scatter(floor, rng, trunk, trunk, tall, 1, where, space, region=region):
                    put(k, x, y, pot=tall < 2, **({} if tall >= 2 else {}))
            continue
        region = None
        if space == "open" and tall > 2.5:  # trees stand farther away than flowers
            x0, x1, y0, y1 = floor.free
            deep = min(15, floor.water - y1 - .8) if floor.water else 15
            region = {"back": (-13, 13, y1 + min(3.2, deep - 1), y1 + deep), "left": (-17, x0 - 2.6, -4, 15), "right": (x1 + 2.6, 17, -4, 15), "front": (-9, 9, y0 - 7, y0 - 4)}.get(where)
        if space == "yard" and tall > 4:  # behind the wall as well
            region = (f["left"] - 7, f["right"] + 7, f["far"] + .8, f["far"] + 9) if where in ("back", "around", "far") else None
        k = 0
        if region and space == "yard":
            for _ in range(count):
                put(k, rng.uniform(*region[:2]), rng.uniform(*region[2:]))
                k += 1
            continue
        if plan["amount"] == "one" and tall > 4 and where in ("back", "far", "around"):  # the one large tree stands where one sees it
            far = max(6.0, 1.05 * tall)  # so far away that one sees all of it
            x, y = rng.choice([-1, 1]) * rng.uniform(.30, .42) * far, floor.free[3] + far
            floor.take(x, y, trunk, trunk)
            put(0, x, y)
            floor.spots[-1]["size"] = 1.0
            continue
        if space == "street" and plan["form"] != "vine" and region is None:
            continue
        ring = where in ("around", "everywhere", "sides")
        for x, y, _ in _scatter(floor, rng, trunk, trunk, tall, count * (2 if ring and tall > 2.5 else 1), where if where in ("back", "left", "right", "front", "sides", "corners") else "around" if tall < 2.5 else "everywhere", space, region=region or ((-19, 19, -7, 24) if ring and tall > 2.5 and space == "open" else None), gap=max(.1, (wide - trunk) * .32)):
            put(k, x, y)
            k += 1


def whole(setting):
    """The place with everything that decides where things stand. The seed is the first name of the place, so a change of it moves nothing."""
    return {**setting["place"], "seed": setting["place"].get("seed", setting["name"]), "floor": setting["surface"]}


def placed(setting):
    """{(group, number): how many of it have found a spot} for a whole setting. What is missing here cannot be seen in the film."""
    plan, found = whole(setting), {}
    for spot in arrange(plan):
        found[spot["group"], spot["n"]] = found.get((spot["group"], spot["n"]), 0) + 1
    return found | {("plants", n): 1 for n, row in enumerate(plan["plants"]) if row["amount"] == "carpet"}


def arrange(place):
    """All spots of a place: [{"group", "n": the row in that group, "k": which copy, "x", "y", "z", "turn", "size"}], and some with "wall", "detail", "pot" or "far"."""
    floor = Floor(place)
    _houses(floor, place)
    _Things(floor, place)
    _plants(floor, place)
    return floor.spots
