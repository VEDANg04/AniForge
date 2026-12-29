"""What closes a place and what lies around it: the sky, the ground, walls, edges, rails and water, and the land at the horizon. And fields of grass.

scenery.py calls this. Each part is an item of the place, so that a wall can be left out while the camera stands behind it.
"""

import math
import random
import zlib

import numpy as np

import buildings
import kit as forms
import layout
import plants
import set_paint
from kit import Kit, arc, blend, box, lathe, lump, many_boxes, outline, pierced, placed, plain_box, put, rgb, sheet, tube
from look import STYLE
from place import DARK, DENSITIES, INDOORS

ROUND = 170.0  # metres to the sky
TURN = {"back": 0, "front": 180, "left": 90, "right": -90}


def _chance(place, what):
    return np.random.default_rng(zlib.crc32(f"{place.plan['seed']}|{what}".encode()))


def relief(plan, frame):
    """The height of the land at a spot. The stage and everything near it is flat."""
    water = layout.shore(plan)
    if plan["space"] != "open" or plan["relief"] == "flat" and water is None:
        return None
    rng = np.random.default_rng(zlib.crc32(f"{plan.get('seed')}|relief".encode()))
    x0, x1, y0, y1 = plan.get("free") or layout.USUAL
    kind = plan["relief"]
    high, long = {"flat": (.02, 30.0), "gentle": (1.0, 26.0), "hilly": (3.0, 34.0), "steep": (2.2, 30.0)}[kind]
    waves = [(math.cos(a) * 2 * math.pi / l, math.sin(a) * 2 * math.pi / l, rng.uniform(0, 6.28), high / n) for n in (1.4, 2.2, 3.6) for a, l in ((rng.uniform(0, 6.28), long / n * rng.uniform(.9, 1.3)),)]

    def at(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        # The cameras stand on flat land too, and behind the actors one can look into the distance.
        away = np.hypot(np.maximum(np.maximum(x0 - 5.5 - x, x - x1 - 5.5), 0), np.maximum(np.maximum(y0 - 9 - y, y - y1 - 2.2), 0))
        f = np.clip(away / 15, 0, 1)
        f = f * f * (3 - 2 * f)
        f = f * (.42 + .58 * np.clip(np.abs(np.arctan2(x - (x0 + x1) / 2, np.maximum(y, .1))) / .75, 0, 1)) if kind != "gentle" else f
        h = sum(much * (1 + np.sin(a * x + b * y + c)) for a, b, c, much in waves)
        if kind == "steep":
            side = np.clip((np.abs(x - (x0 + x1) / 2) - (x1 - x0) / 2 - 3.5) / 13, 0, 1.6)
            h = h * .6 + 11 * side ** 1.4
        h = h * f
        if water is not None:  # the land goes down under the water
            deep = np.clip((y - water + 3.0) / 4.0, 0, 1)
            h = h * (1 - deep) - .9 * deep ** 2
        return float(h) if h.ndim == 0 else h
    return at


# --- the ground and the sky ---

def _disc(radii, steps, height, middle=(0.0, 0.0)):
    """A round piece of land, finer near the actors."""
    angle = np.linspace(0, 2 * np.pi, steps, endpoint=False)
    x, y = middle[0] + np.outer(radii, np.cos(angle)), middle[1] + np.outer(radii, np.sin(angle))
    z = height(x, y) if callable(height) else np.full(x.shape, float(height))
    points = np.stack([x, y, z], 2).reshape(-1, 3)
    faces = forms._grid(len(radii), steps, True)[:, ::-1]
    centre = np.array([[middle[0], middle[1], height(*middle) if callable(height) else height]])
    return np.concatenate([points, centre]), [*map(tuple, faces), *((k, (k + 1) % steps, len(points)) for k in range(steps))]


def _floor(place, name, shape, kind, colour, second, smooth=True, wet=False, slope=False, snow=None):
    points, faces = shape
    corners, _, long = forms._corners(faces)
    mesh = forms.raw_mesh(name, points, corners, long, np.full(len(long), smooth))
    if kind == "water":  # shallow water in which people stand
        mesh.attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.tile(rgb(colour), (len(points), 1)).astype(np.float32).ravel())
        mesh.materials.append(place.paints["water"])
    else:
        mesh.materials.append(set_paint.ground(kind, rgb(colour), rgb(second), place.mood, place.plan["snow"] if snow is None else snow, wet, slope))
    return place.add(name, [(mesh, (points.min(0), points.max(0)), False)], what="ground", fixed=True)


def _rect(x0, x1, y0, y1, z=0.0):
    return np.array([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], float), [(0, 1, 2, 3)]


def _land(place, z=-.06, hole=None):
    """The land outside of a house or below a roof."""
    plan = place.plan
    green = next((p for p in plan["plants"] if p["form"] in ("grass", "tree", "bush", "palm", "conifer")), None)
    if plan["space"] == "roof" and plan["buildings"]:
        kind, colour, second = "asphalt", blend(plan["buildings"][0]["colour"], "#6a625c", .7), "#5a5450"
    elif green and plan["snow"] < .5:
        kind, colour, second = "grass", blend(green["leaf_colour"], "#8a9a60", .3), "#8a7a58"
    else:
        kind, colour, second = ("snow", "#e8eef8", "#c8d4e8") if plan["snow"] >= .5 else ("earth", blend(place.setting["ground"], "#8a7f6c", .6), "#6f6656")
    _floor(place, "ground outside", _disc([3, 8, 16, 30, 60, 110, ROUND], 40, z), kind, colour, second)


def _water(place, z, y=None, colour=None, name="ground water"):
    """A sheet of water to the horizon. y: where it begins."""
    row = next((row for row in place.plan["far"] if row["what"] in ("sea", "river", "islands")), None)
    colour = colour or (row["colour"] if row else "#3f7f9f")
    points, faces = _rect(-ROUND, ROUND, y if y is not None else -ROUND, ROUND, z)
    kit = Kit()
    kit.add((points, faces), colour, "water")
    return place.add(name, [(kit.mesh(name, place.paints), kit.limits(), False)], what="ground", fixed=True)


def _sky(place):
    points, faces = forms.ball((0, 0, 0), ROUND, 48, 25)
    kit = Kit()
    kit.add((points, [face[::-1] for face in faces]), "#ffffff", "sky", True)
    mesh = kit.mesh("sky", {"sky": set_paint.sky(place.mood)})
    thing = put("sky", mesh, place.where)
    thing.visible_shadow = False
    place.sky = thing


# --- walls of rooms ---

def _openings(place, side, middle):
    """Where the wall is open for windows and doors: (x, z, width, height) as seen from inside."""
    out = []
    for spot in place.spots:
        if spot["group"] == "things" and spot.get("wall") == side:
            row = place.plan["things"][spot["n"]]
            if row["what"] in ("window", "door", "porthole"):
                w, h = {"window": (1.3, 1.5), "door": (1.0, 2.1), "porthole": (2.0, 2.0)}[row["what"]]
                if row["what"] == "door" and "open" not in row["because"].lower():
                    continue
                s = (spot["y"] if side in ("left", "right") else spot["x"]) - middle
                x = s if side in ("back", "left") else -s
                out.append((x - w * row["size"] / 2, spot["z"], w * row["size"], h * row["size"]))
    return out


def _room(place):
    plan, f = place.plan, place.frame
    rng, high = _chance(place, "room"), f["high"]
    x, y = (f["left"] + f["right"]) / 2, (f["near"] + f["far"]) / 2
    colour, low, trim = plan["wall_colour"], plan["wall_low"], plan["trim"]
    place.windows = []
    for side, long, at in (("back", f["right"] - f["left"], (x, f["far"], 0)), ("front", f["right"] - f["left"], (x, f["near"], 0)), ("left", f["far"] - f["near"], (f["left"], y, 0)), ("right", f["far"] - f["near"], (f["right"], y, 0))):
        kit, holes = Kit(), _openings(place, side, y if side in ("left", "right") else x)
        for hole in holes:
            place.windows.append((side, at, long, hole))
        kit.add(pierced(long, high, .16, holes), colour)
        skirt = min(1.0, high * .34)
        if low.lower() != colour.lower():
            cut = [(a, b, w, min(h, skirt - b)) for a, b, w, h in holes if b < skirt - .02]
            kit.add(placed(pierced(long, skirt, .014, cut), (0, -.014, 0)), low)
        parts = [(-long / 2, long / 2)]
        for a, b, w, h in holes:
            if b < .12:  # no board across a door
                parts = [p for c, d in parts for p in ((c, min(d, a)), (max(c, a + w), d)) if p[1] - p[0] > .05]
        for a, b in parts:
            kit.add(box(((a + b) / 2, -.03, .055), (b - a, .035, .11)), trim)
        if low.lower() != colour.lower():
            clear = [(-long / 2, long / 2)]
            for a, b, w, h in holes:
                if b < skirt < b + h:
                    clear = [p for c, d in clear for p in ((c, min(d, a)), (max(c, a + w), d)) if p[1] - p[0] > .05]
            for a, b in clear:
                kit.add(box(((a + b) / 2, -.028, skirt), (b - a, .035, .045)), trim, line=0)
        kit.add(box((0, -.035, high - .05), (long, .05, .10)), trim if plan["ceiling"] in ("beams", "none") else blend(colour, "#ffffff", .3), line=0)
        free = sorted([(-long / 2, -long / 2), *((a, a + w) for a, _, w, _ in holes), (long / 2, long / 2)])
        for (_, a), (b, _) in zip(free, free[1:]):  # bricks and boards between the windows
            if b - a > .4:
                buildings.texture(kit, plan["wall"], a + .05, b - .05, skirt + .08 if low.lower() != colour.lower() else .14, high - .14, -.002, colour, rng, 2, .8)
        if plan["space"] == "hall" and plan["wall"] != "glass":
            n = max(2, round(long / 4.2))
            for k in range(n + 1):
                px = -long / 2 + long * k / n
                if not any(a - .3 < px < a + w + .3 for a, _, w, _ in holes):
                    kit.add(box((px, -.14, high / 2), (.52, .26, high)), blend(colour, trim, .35))
                    kit.add(box((px, -.17, .25), (.68, .36, .5)), trim)
                    kit.add(box((px, -.17, high - .35), (.68, .36, .3)), trim)
        place.add(f"wall {side}", [(kit.mesh(f"wall {side}", place.paints), kit.limits(), False)], at, TURN[side], what="wall", wall=side, solid=True)
    _ceiling(place, rng)
    _annex(place)
    _floor(place, "ground", _rect(f["left"], f["right"], f["near"], f["far"]), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet, snow=0)
    if not any(row["what"] == "space" for row in plan["far"]):
        _land(place)
    _sunlight(place)


def _annex(place, more=6.5):
    """Where a wall has been carried away for a camera that stands behind it, the room goes on: floor, ceiling and the walls at the sides."""
    plan, f = place.plan, place.frame
    left, right, near, far, high = (f[key] for key in ("left", "right", "near", "far", "high"))
    colour, low, trim, skirt = plan["wall_colour"], plan["wall_low"], plan["trim"], min(1.0, high * .34)
    material = set_paint.ground(plan["floor"], rgb(place.setting["ground"]), rgb(plan["second"]), place.mood, 0, place.wet)
    for side, (a, b, c, d), walls in (("front", (left, right, near - more, near), (("left", (left, near - more / 2)), ("right", (right, near - more / 2)))),
                                      ("left", (left - more, left, near - more, far), (("back", (left - more / 2, far)), ("front", (left - more / 2, near - more)))),
                                      ("right", (right, right + more, near - more, far), (("back", (right + more / 2, far)), ("front", (right + more / 2, near - more))))):
        points, faces = _rect(a, b, c, d, -.001)
        mesh = forms.raw_mesh("ground annex", points, np.array(faces).ravel(), np.array([4]))
        mesh.materials.append(material)
        place.add("ground annex", [(mesh, (points.min(0), points.max(0)), False)], what="ground", instead=side)
        if plan["ceiling"] != "none":
            kit = Kit()
            kit.add(plain_box(((a + b) / 2, (c + d) / 2, high + .05), (b - a, d - c, .1)), blend(colour, "#ffffff", .35) if plan["ceiling"] != "glass" else blend("#8fb8d8", place.setting["horizon"], .4))
            place.add("ceiling annex", [(kit.mesh("ceiling annex", place.paints), kit.limits(), False)], what="ceiling", wall="top", instead=side)
        for wall, (x, y) in walls:
            long = more if wall in ("left", "right") or side in ("left", "right") else b - a
            kit = Kit()
            kit.add(plain_box((0, .08, high / 2), (long, .16, high)), colour)
            if low.lower() != colour.lower():
                kit.add(plain_box((0, -.007, skirt / 2), (long, .014, skirt)), low)
                kit.add(box((0, -.028, skirt), (long, .035, .045)), trim, line=0)
            kit.add(box((0, -.03, .055), (long, .035, .11)), trim)
            place.add("wall annex", [(kit.mesh("wall annex", place.paints), kit.limits(), False)], (x, y, 0), TURN[wall], what="wall", wall=wall if side in ("left", "right") and wall == "back" or side == "front" else None, instead=side)


def _ceiling(place, rng):
    plan, f = place.plan, place.frame
    kind, high = plan["ceiling"], f["high"]
    if kind == "none":
        return
    w, d, x, y = f["right"] - f["left"], f["far"] - f["near"], (f["left"] + f["right"]) / 2, (f["near"] + f["far"]) / 2
    kit, tone = Kit(), blend(plan["wall_colour"], "#ffffff", .35)
    if kind == "glass":
        kit.add(plain_box((0, 0, .03), (w, d, .02)), blend("#8fb8d8", place.setting["horizon"], .4), "glass")
        for k in range(int(w / 1.4) + 1):
            kit.add(plain_box((-w / 2 + k * 1.4, 0, -.04), (.07, d, .10)), plan["trim"])
        for k in range(int(d / 2.2) + 1):
            kit.add(plain_box((0, -d / 2 + k * 2.2, -.05), (w, .07, .10)), plan["trim"])
    elif kind == "vault":
        rise, n = min(w * .28, high * .5), 15
        t = np.linspace(0, math.pi, n)
        rows = [np.stack([-np.cos(t) * w / 2, np.full(n, yy), np.sin(t) * rise], 1) for yy in np.linspace(-d / 2, d / 2, 9)]
        points, faces = sheet(rows)
        kit.add((points, faces[:, ::-1]), tone, smooth=True)
        for yy in np.linspace(-d / 2 + .3, d / 2 - .3, max(3, round(d / 3.6))):
            kit.add(tube(np.stack([-np.cos(t) * w / 2 * .985, np.full(n, yy), np.sin(t) * rise * .97], 1), .13, 6), plan["trim"], smooth=True)
        for yy, turn in ((-d / 2, 1), (d / 2, -1)):
            shape = np.stack([-np.cos(t) * w / 2, np.sin(t) * rise], 1)
            kit.add(placed(outline(shape, .1), (0, yy, 0)), plan["wall_colour"])
    else:
        kit.add(plain_box((0, 0, .05), (w, d, .10)), tone)
        if kind == "beams":
            for k in range(max(2, round(d / 1.25))):
                kit.add(box((0, -d / 2 + d * (k + .5) / max(2, round(d / 1.25)), -.10), (w, .16, .22)), plan["trim"])
            kit.add(box((0, 0, -.26), (.22, d, .20)), blend(plan["trim"], "#1a1410", .15))
        if kind == "tubes":
            for side in (-1, 1):
                for k in range(max(1, round(d / 2.6))):
                    yy = -d / 2 + d * (k + .5) / max(1, round(d / 2.6))
                    kit.add(box((side * w * .22, yy, -.06), (.20, 1.35, .07)), "#e8eaea")
                    lamp = rgb("#f4faff")
                    lamp[3] = .95 if place.dark else .6
                    kit.add(plain_box((side * w * .22, yy, -.11), (.10, 1.25, .03)), lamp)
            for px, r in ((-w * .42, .09), (-w * .37, .05), (w * .43, .07)):
                kit.add(tube([(px, -d / 2, -.22), (px, d / 2, -.22)], r, 8), blend(plan["trim"], "#8c949c", .6), "metal", True)
    place.add("ceiling", [(kit.mesh("ceiling", place.paints), kit.limits(), False)], (x, y, high), 0, what="ceiling", wall="top", solid=True)


def _sunlight(place):
    """The light that falls through the windows: bright shapes on the floor, and a pale beam above each."""
    plan, f = place.plan, place.frame
    if not place.windows or plan["time"] in DARK or plan["clouds"] in ("storm", "cover"):
        return
    angle = math.radians(place.setting["sun"])
    sun = np.array([math.sin(-angle), math.cos(angle), 0]) * .766 + (0, 0, -.643)
    steep = {"day": 1.25, "morning": .85, "afternoon": .66, "dawn": .5, "sunset": .45}.get(plan["time"], .8)
    light, beam = Kit(), Kit()
    for side, at, long, (x, z, w, h) in place.windows:
        turn = math.radians(TURN[side])
        along, inward = np.array([math.cos(turn), math.sin(turn), 0]), np.array([math.sin(turn), -math.cos(turn), 0])
        way = np.array([*sun[:2], 0])
        if way @ inward < .25:  # the sun stands on the other side of the house, so the light only comes in from the sky
            way = inward * .9 + along * .28
        way = way / np.linalg.norm(way) + np.array([0, 0, -steep])
        corners = [np.array(at) + along * a + np.array([0, 0, b]) for a, b in ((x + .06, z + .06), (x + w - .06, z + .06), (x + w - .06, z + h - .06), (x + .06, z + h - .06))]
        ground = []
        for corner in corners:
            spot = corner + way * (corner[2] / steep)
            ground.append(np.array([min(f["right"] - .02, max(f["left"] + .02, spot[0])), min(f["far"] - .02, max(f["near"] + .02, spot[1])), .012]))
        for a, b in (((0, .47)), ((.53, 1))):  # the bar in the middle of the window
            for c, d in ((0, .34), (.38, .67), (.71, 1)):
                mix = lambda u, v: (ground[0] * (1 - u) + ground[1] * u) * (1 - v) + (ground[3] * (1 - u) + ground[2] * u) * v
                light.add((np.array([mix(a, c), mix(b, c), mix(b, d), mix(a, d)]), [(0, 1, 2, 3)]), "#ffffff", "patch")
        for u in (.10, .36, .62, .88) if z > .1 else ():  # a few planes, so that the beam has some body
            top, foot = corners[3] * (1 - u) + corners[2] * u, ground[3] * (1 - u) + ground[2] * u
            low, near = corners[0] * (1 - u) + corners[1] * u, ground[0] * (1 - u) + ground[1] * u
            beam.add((np.array([low, near, foot, top]), [(0, 1, 2, 3)]), np.array([(1, 1, 1, 0), (.15, .15, .15, 0), (.15, .15, .15, 0), (1, 1, 1, 0)], np.float32), "beam")
    if light.parts:
        place.paints["patch"], place.paints["beam"] = set_paint.sunbeams(place.mood)
        for kit, name in ((light, "ground light"), (beam, "beam")):
            if not kit.parts:  # windows down to the floor have no beam above it
                continue
            place.add(name, [(kit.mesh(name, place.paints), kit.limits(), False)], what="ground light", fixed=True)


def _shafts(place):
    """Outside: sunbeams that fall through the crowns of trees, or through thick haze. They stand behind the actors."""
    plan, f = place.plan, place.frame
    trees = sum(DENSITIES[row["amount"]] for row in plan["plants"] if row["form"] in ("tree", "conifer", "palm", "bamboo") and row["height"] > 2.5)
    much = {"dawn": 1.0, "morning": 1.0, "afternoon": .8, "sunset": .9, "day": .55, "moonlight": 1.25}.get(plan["time"], 0) * min(1.0, .35 + 1.3 * plan["haze"])
    if not much or plan["clouds"] in ("storm", "cover") or not trees and plan["haze"] < .5:
        return
    rng, kit = _chance(place, "shafts"), Kit()
    x, y, z = place.mood.way
    side = math.copysign(max(.30, abs(x)), x) * .9
    way = np.array([side, .18 * y, 1.0]) / math.sqrt(side ** 2 + (.18 * y) ** 2 + 1)
    first = plan["free"][3] + 1.0 if plan.get("free") else 1.8
    for n in range(9):  # broad and narrow ones, in small groups
        foot = np.array([-9.5 + 19 * (n + rng.uniform(.1, .9)) / 9, first + rng.uniform(0, 5.5), 0.0])
        wide, long, strong = rng.uniform(.22, .75), rng.uniform(8, 12), rng.uniform(.7, 1.5) * much * 2.7
        rows, tones = [], []
        for share, light in ((0, .25), (.12, .55), (.55, 1.0), (1.0, 0.0)):
            for aside, solid in ((-1, 0.0), (-.4, 1.0), (.4, 1.0), (1, 0.0)):
                rows.append(foot + way * long * share + np.array([aside * wide * (1.15 - .45 * share), 0, .02]))
                tones.append((strong * light * solid,) * 3 + (0,))
        kit.add((np.array(rows), [(r * 4 + c, r * 4 + c + 1, r * 4 + c + 5, r * 4 + c + 4) for r in range(3) for c in range(3)]), np.array(tones, np.float32), "beam")
    place.paints["beam"] = set_paint.sunbeams(place.mood)[1]
    place.add("beam", [(kit.mesh("beam", place.paints), kit.limits(), False)], what="ground light", fixed=True)


def _cave(place):
    plan, f = place.plan, place.frame
    rng = _chance(place, "cave")
    x, y = (f["left"] + f["right"]) / 2, (f["near"] + f["far"]) / 2
    w, d, high = (f["right"] - f["left"]) / 2, (f["far"] - f["near"]) / 2, f["high"]
    points, faces = forms.ball((0, 0, 0), 1.0, 46, 25)
    waves = rng.normal(size=(9, 3)) * np.array([1.6, 1.6, 2.2]) * np.linspace(1, 3.4, 9)[:, None]
    much = sum(np.abs(np.sin(points @ wave + rng.uniform(0, 6))) / (1 + .45 * k) for k, wave in enumerate(waves)) / 5
    shape = points * (.86 + .34 * much)[:, None] * (w * 1.10, d * 1.10, high * 1.02) + (0, 0, .05)
    tones = [rng.uniform(.84, 1.10) for _ in faces]
    kit = Kit()
    kit.add((shape, [face[::-1] for face in faces], tones), plan["wall_colour"], "shell")
    place.paints.setdefault("shell", set_paint.shell(place.mood))
    place.add("cave", [(kit.mesh("cave", place.paints), kit.limits(), False)], (x, y, 0), 0, what="wall", solid=True, fixed=True)
    for k in range(13):  # stones that grow from the floor and from the roof
        a, r = rng.uniform(0, 6.28), rng.uniform(.62, .90)
        px, py = math.cos(a) * w * r, math.sin(a) * d * r
        tall = rng.uniform(.5, 1.9)
        part = Kit(.004)
        part.add(lathe([(.30 * tall ** .5, 0), (.20 * tall ** .5, tall * .3), (.10, tall * .7), (.01, tall)], 8), blend(plan["wall_colour"], plan["wall_low"], rng.uniform(0, 1)))
        place.add("stone", [(part.mesh("stone", place.paints), part.limits(), True)], (x + px, y + py, 0), rng.uniform(0, 360), what="rock")
    _floor(place, "ground", _disc([1.5, 3, 5, max(w, d) * 1.25], 30, 0, (x, y)), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet, snow=0)


# --- edges ---

def _edge(place, kind, long, side):
    """What closes a yard, a roof or a bridge on one side, as long as it is. It looks to -y."""
    plan = place.plan
    rng, kit = _chance(place, f"edge {side}"), Kit(.0035)
    colour, trim = plan["edge_colour"], plan["trim"]
    old = plan["age"] == "old"
    if kind == "wall":
        high = 2.5
        kit.add(box((0, .12, high / 2), (long, .24, high)), colour)
        buildings.texture(kit, plan["wall"], -long / 2 + .1, long / 2 - .1, .3, high - .1, 0, colour, rng, 2, 1.0)
        kit.add(box((0, .12, .14), (long, .34, .28)), blend(colour, trim, .5))
        kit.add(box((0, .12, high + .05), (long, .38, .13)), trim)
        for k in range(int(long / 4) + 1):
            kit.add(box((-long / 2 + k * long / max(1, int(long / 4)), .10, high / 2 + .08), (.36, .36, high + .16)), blend(colour, trim, .3))
    elif kind == "parapet":
        high = .95
        kit.add(box((0, .12, high / 2), (long, .22, high)), colour)
        kit.add(box((0, .12, high + .04), (long, .36, .10)), trim)
        kit.add(box((0, .10, .09), (long, .30, .18)), blend(colour, trim, .5))
        n = max(1, round(long / 2.4))
        for k in range(n + 1):
            x = -long / 2 + k * long / n
            kit.add(box((x, .10, high / 2 + .07), (.32, .32, high + .14)), blend(colour, trim, .25))
            kit.add(box((x, .10, high + .18), (.40, .40, .08)), trim)
            if old:
                kit.add(lathe([(.13, high + .22), (.17, high + .30), (.10, high + .44), (.02, high + .54)], 10, (x, .10, 0)), trim, "matte", True)
        if old:  # small niches between the posts
            for k in range(n):
                for j in range(4):
                    x = -long / 2 + (k + .20 + .20 * j) * long / n
                    curve = arc(.24, .16, "bows")
                    kit.add(placed(outline(np.concatenate([[(-.12, 0)], curve + (0, .28), [(.12, 0)]]), .02), (x, .005, .30)), blend(colour, "#3a2a28", .45), line=0)
        else:
            buildings.texture(kit, plan["wall"], -long / 2 + .1, long / 2 - .1, .2, high - .05, .01, colour, rng, 2, .8)
    elif kind == "railing":
        for z, r in ((1.05, .030), (.12, .018)):
            kit.add(tube([(-long / 2, .05, z), (long / 2, .05, z)], r, 8), colour, "metal", True)
        kit.add(many_boxes([(-long / 2 + .13 * k, .05, .58) for k in range(int(long / .13) + 1)], (.018, .018, .92)), colour, "metal", line=0)
        n = max(1, round(long / 1.9))
        for k in range(n + 1):
            kit.add(box((-long / 2 + k * long / n, .05, .56), (.06, .06, 1.12)), colour, "metal")
    elif kind == "fence":
        n = int(long / .155)
        for k in range(n):
            tall = 1.25 + rng.uniform(-.05, .05)
            kit.add(placed(box((0, 0, tall / 2), (.115, .024, tall)), (-long / 2 + (k + .5) * long / n, .02, 0), roll=rng.uniform(-1.6, 1.6)), rgb(colour) * np.array([*(rng.uniform(.84, 1.10),) * 3, 1]))
        for z in (.35, .95):
            kit.add(box((0, .06, z), (long, .04, .09)), blend(colour, trim, .5))
        for k in range(int(long / 2) + 1):
            kit.add(box((-long / 2 + k * long / max(1, int(long / 2)), .10, .70), (.10, .10, 1.4)), blend(colour, trim, .5))
    elif kind == "wire_fence":
        high = 3.4
        n = max(1, round(long / 2.6))
        for k in range(n + 1):
            kit.add(tube([(-long / 2 + k * long / n, .05, 0), (-long / 2 + k * long / n, .05, high)], .035, 7), colour, "metal", True)
        for z in (.08, high * .5, high):
            kit.add(tube([(-long / 2, .05, z), (long / 2, .05, z)], .020, 6), colour, "metal", True, line=0)
        step, ends = .17, []
        for k in range(int((long + high) / step)):  # two sets of slanting wires
            a = -long / 2 - high + k * step
            for way in (1, -1):
                x0, x1, z0, z1 = a, a + high, 0.0, high
                if x0 < -long / 2:
                    z0, x0 = -long / 2 - x0, -long / 2
                if x1 > long / 2:
                    z1, x1 = high - (x1 - long / 2), long / 2
                if x1 > x0:
                    ends.append(((x0, z0), (x1, z1)) if way > 0 else ((-x0, z0), (-x1, z1)))
        points = np.array([[(a[0] - .005, .05, a[1]), (a[0] + .005, .05, a[1]), (b[0] + .005, .05, b[1]), (b[0] - .005, .05, b[1])] for a, b in ends]).reshape(-1, 3)
        one = np.arange(len(ends))[:, None] * 4
        kit.add((points, np.concatenate([one + (0, 1, 2, 3), one + (3, 2, 1, 0)])), rgb(colour) * 1.2, "metal", line=0)
    elif kind == "hedge":
        green, high = plants.Green(), 1.35
        kit.add(plain_box((0, .35, high * .45), (long - .1, .55, high * .84)), rgb(colour) * (.40, .42, .46, 1), line=0)
        n = int(long * 260 * (.7 if place.mode == "preview" else 1))
        face = rng.random(n)
        x, u = rng.uniform(-long / 2, long / 2, n), rng.random(n)
        spots = np.where((face < .55)[:, None], np.stack([x, np.full(n, .05), u * high], 1), np.where((face < .85)[:, None], np.stack([x, .05 + .62 * u, np.full(n, high)], 1), np.stack([x, np.full(n, .68), u * high], 1)))
        out = np.where((face < .55)[:, None], (0, -1, .35), np.where((face < .85)[:, None], (0, -.1, 1), (0, 1, .35)))
        plan_ = {"leaf_colour": _hex(rgb(colour)), "leaf_second": _hex(blend(colour, "#a8c860", .45)), "leaf": "oval"}
        paint = plants._tones(rng, plan_, n, .25 + .6 * spots[:, 2] / high)
        along = np.stack([rng.uniform(-1, 1, n), rng.uniform(-.5, .1, n), rng.uniform(-.6, .8, n)], 1)
        green.leaves(spots + rng.normal(0, .03, (n, 3)), along, out, .13, .055, paint, "oval", .1, plants.unit(out + rng.normal(0, .25, (n, 3))), .008, True)
        kit.green = green
    elif kind in ("columns", "arcade"):
        high = 3.6
        shape = {**plan, "colour": colour, "trim": trim}
        curve = next((row["windows"] for row in plan["buildings"] if row["windows"] in ("bows", "pointed")), "round")
        if kind == "arcade":
            kit.add(box((0, .10, (high + 1.2) / 2), (long, .20, high + 1.2)), blend(colour, "#2a2028", .30))
            buildings._arcade(kit, long, -.0, high, 1.9, shape, 2, curve)
            kit.add(box((0, -.95, high + .75), (long, 1.9, .66)), colour)
            kit.add(box((0, -.95, high + 1.12), (long + .1, 2.1, .14)), trim)
            n = max(2, round(long / 2.6))
            for k in range(n):  # doors and dark niches behind the arches
                x = -long / 2 + (k + .5) * long / n
                if k % 2:
                    buildings.door(kit, x, 1.1, 2.3, blend(trim, "#6a452c", .5), trim, rng, 0, "arch" if curve == "round" else curve)
                else:
                    buildings.window(kit, "arch" if curve == "round" else curve, x, .95, 1.0, 1.5, colour, trim, place.dark and rng.random() < .7, rng, 2)
        else:
            n = max(2, round(long / 3.0))
            for k in range(n + 1):
                x = -long / 2 + k * long / n
                kit.add(lathe([(.30, 0), (.30, .18), (.22, .24), (.20, high - .35), (.30, high - .20), (.32, high)], 14, (x, 0, 0)), colour, "matte", True)
            kit.add(box((0, 0, high + .16), (long + .4, .62, .32)), trim)
            kit.add(box((0, 0, high + .38), (long + .7, .86, .12)), blend(trim, colour, .5))
    elif kind == "rocks":
        x = -long / 2
        while x < long / 2:
            r = rng.uniform(.8, 1.9)
            points, faces = lump(rng, (x + r * .6, .6 + rng.uniform(-.3, .8), r * .35), (r, r * .8, r * rng.uniform(.7, 1.2)), .18, 10, 7)
            kit.add((points, faces, [rng.uniform(.86, 1.10) for _ in faces]), blend(colour, trim, rng.uniform(0, .3)))
            x += r * 1.15
    return kit


def _hex(colour):
    """A linear colour as #rrggbb."""
    return "#" + "".join(f"{round(255 * min(1, max(0, c * 12.92 if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055))):02x}" for c in colour[:3])


def _around(place, sides=("back", "left", "right", "front")):
    """The edge on every side."""
    plan, f = place.plan, place.frame
    kind = plan["edge"]
    if kind == "none":
        return
    x, y = ((f["left"] or -45) + (f["right"] or 45)) / 2, ((f["near"] or 0) + (f["far"] or 0)) / 2
    for side in sides:
        line = {"back": f["far"], "front": f["near"], "left": f["left"], "right": f["right"]}[side]
        if line is None:
            continue
        long = (f["right"] or 45) - (f["left"] or -45) if side in ("back", "front") else f["far"] - f["near"]
        at = {"back": (x, line, 0), "front": (x, line, 0), "left": (line, y, 0), "right": (line, y, 0)}[side]
        if kind in ("houses", "trees"):
            _row(place, kind, side, at, long)
            continue
        parts = place.bake(("edge", side, 0), lambda: _edge(place, kind, long, side))
        place.add("edge", parts, at, TURN[side], what="edge", wall=side, solid=kind in ("wall", "arcade"), shadow=side != "front")  # the light comes from there


def _row(place, kind, side, at, long):
    """Houses or trees as the edge of a yard."""
    plan = place.plan
    rng, turn = _chance(place, f"row {side}"), math.radians(TURN[side])
    along, out = np.array([math.cos(turn), math.sin(turn), 0]), np.array([-math.sin(turn), math.cos(turn), 0])
    s = -long / 2
    k = 0
    if kind == "trees":
        tree = next((row for row in plan["plants"] if row["form"] in ("tree", "conifer", "palm", "bamboo")), {"form": "tree", "height": 6.0, "shape": "round", "leaf": "oval", "leaf_colour": "#4f7f3f", "leaf_second": "#86a850", "flower": "none", "flower_colour": "#ffffff", "fullness": .8, "name": "tree"})
        while s < long / 2 + 1:
            parts = place.bake(("edge tree", k % 3, 0), lambda: plants.grow(tree, 100 + k % 3, 1.0))
            spot = np.array(at) + along * s + out * rng.uniform(.3, 2.2)
            place.add("tree", parts, tuple(spot), rng.uniform(0, 360), rng.uniform(.85, 1.15), tree["form"], side)
            s += tree["height"] * rng.uniform(.36, .52)
            k += 1
        return
    rows = plan["buildings"] or [{"storeys": 2, "width": 6.5, "walls": "plaster", "colour": plan["edge_colour"], "trim": plan["trim"], "roof": "gable", "roof_colour": "#8a4a38", "windows": "square", "extras": [], "count": 3, "name": "house", "where": "around"}]
    while s < long / 2:
        row = rows[int(rng.integers(len(rows)))]
        parts = place.bake((f"row house {rows.index(row)}", k % 3, 0), lambda: buildings.raise_building(row, 200 + k % 3, 2, .6 if place.dark else 0))
        w = row["width"]
        spot = np.array(at) + along * (s + w / 2) + out * .1
        place.add("house", parts, tuple(spot), TURN[side], 1.0, "house", side, solid=True)
        s += w * 1.04
        k += 1


# --- the kinds of space ---

def _street(place):
    plan, f = place.plan, place.frame
    kit = Kit(.002)
    stone = blend(plan["second"], "#9a968e", .5)
    if f["along"] == "y":
        _floor(place, "ground", _rect(f["left"], f["right"], -14, 45), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet)
        for side in ("left", "right"):  # a drain and a low step at the foot of the houses
            s = -1 if side == "left" else 1
            x = f[side]
            kit.add(plain_box((x - s * .32, 15, .004), (.16, 58, .008)), blend(plan["second"], "#1a1a1e", .5), line=0)
            for y in range(-13, 44, 3):
                kit.add(box((x - s * .10, y + 1.5, .05), (.24, 2.97, .10)), stone)
    else:
        near, far = f["near"], f["far"]
        _floor(place, "ground", _rect(-60, 60, near, far), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet)
        for y, w in ((near - .9, 1.9), (far + .7, 1.7)):
            _floor(place, f"ground pavement {y:.0f}", _rect(-60, 60, y - w / 2, y + w / 2, .10), "stone", blend(stone, "#c0bab0", .4), stone, wet=place.wet)
        for y in (near + .02, far - .10):
            for x in range(-40, 40, 2):
                kit.add(box((x + 1, y, .05), (1.97, .22, .12)), stone)
    place.add("kerb", [(kit.mesh("kerb", place.paints), kit.limits(), False)], what="ground kerb", fixed=True)
    _land(place, -.05)
    if not plan["buildings"]:
        _fallback_houses(place)


def _fallback_houses(place):
    """A street without a description of its houses still has houses."""
    plan = place.plan
    plan["buildings"] = [{"name": "house", "storeys": 2, "width": 6.5, "walls": plan["wall"] if plan["wall"] in ("plaster", "brick", "wood", "stone") else "plaster", "colour": plan["wall_colour"], "trim": plan["trim"], "roof": "gable", "roof_colour": "#7a4a3a", "windows": "square", "extras": [], "where": "sides", "count": 6, "because": "street"}]
    place.spots += [spot for spot in layout.arrange({**plan, "things": [], "own": [], "plants": []}) if spot["group"] == "buildings"]


def _yard(place):
    plan, f = place.plan, place.frame
    _floor(place, "ground", _rect(f["left"], f["right"], f["near"], f["far"], .0), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet)
    _land(place, -.05)
    _around(place)


def _roof(place):
    plan, f = place.plan, place.frame
    _floor(place, "ground", _rect(f["left"], f["right"], f["near"], f["far"]), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet)
    kit = Kit(.004)  # the house below
    w, d = f["right"] - f["left"], f["far"] - f["near"]
    kit.add(plain_box((0, 0, -f["drop"] / 2 - .02), (w - .02, d - .02, f["drop"])), blend(plan["edge_colour"], plan["wall_colour"], .5), line=0)
    kit.add(box((0, 0, -.35), (w + .3, d + .3, .3)), plan["trim"])
    place.add("house below", [(kit.mesh("house below", place.paints), kit.limits(), False)], ((f["left"] + f["right"]) / 2, (f["near"] + f["far"]) / 2, 0), what="ground house", fixed=True)
    _land(place, -f["drop"])
    _around(place)


def _platform(place):
    plan, f = place.plan, place.frame
    near, far, rng = f["near"], f["far"], _chance(place, "platform")
    _floor(place, "ground", _rect(-70, 70, near, far), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet)
    kit = Kit(.003)
    kit.add(plain_box((0, far - .12, -.5), (140, .24, 1.0)), blend(plan["second"], "#6a665e", .5), line=0)
    kit.add(plain_box((0, far - .10, .004), (140, .20, .012)), "#e8e4d8", line=0)
    kit.add(plain_box((0, far - .72, .005), (140, .16, .010)), "#e8b830", line=0)
    for y, wide in ((far + 1.05, 0), (far + 2.75, 0)):  # the rails
        kit.add(plain_box((0, y, -.78), (140, .07, .14)), "#8a8f96", "metal", line=0)
    for y in (far + 5.4, far + 7.1):
        kit.add(plain_box((0, y, -.78), (140, .07, .14)), "#8a8f96", "metal", line=0)
    kit.add(many_boxes([(-48 + .62 * k, y, -.88) for k in range(156) for y in (far + 1.9, far + 6.25)], (.24, 2.4, .12)), "#5a4c40", line=0)
    place.add("rails", [(kit.mesh("rails", place.paints), kit.limits(), False)], what="ground rails", fixed=True)
    _floor(place, "ground gravel", _rect(-90, 90, far, far + 9.2, -.95), "gravel", "#6f6a64", "#4f4a46")
    _floor(place, "ground outside", _rect(-ROUND, ROUND, far + 9.2, ROUND, -.55), "grass" if plan["plants"] else "earth", blend(plan["plants"][0]["leaf_colour"], "#8a9a60", .4) if plan["plants"] else "#6f6656", "#6f6656")
    _floor(place, "ground street", _rect(-ROUND, ROUND, -ROUND, near, -.02), "asphalt", "#5a5a5e", "#46464a", wet=place.wet)
    steel, high = plan["trim"], f["high"]
    for k in range(-8, 9):  # iron columns with brackets, and the roof that they carry
        x = k * 4.6 + 2.3
        part = Kit(.004)
        part.add(lathe([(.20, 0), (.20, .22), (.10, .34), (.085, 1.4), (.11, 1.45), (.075, 1.52), (.070, high - .9), (.13, high - .75)], 12), steel, "metal", True)
        for side in (-1, 1):
            curve = [(0, side * .05, high - 1.15), (0, side * .45, high - .72), (0, side * 1.05, high - .30), (0, side * 1.5, high - .16)]
            part.add(tube(curve, .045, 7), steel, "metal", True)
            part.add(tube([(0, side * .08, high - .62), (0, side * .52, high - .30)], .025, 6), steel, "metal", True, line=0)
        place.add("column", [(part.mesh("column", place.paints), part.limits(), True)], (x, near + 1.05, 0), what="column")
    roof = Kit(.004)
    edge = layout.roof_edge(plan)
    deep = edge - near - .5
    for s in range(24):
        roof.add(plain_box((-46 + 4 * s, 0, .10), (3.98, deep, .05)), blend(plan["edge_colour"], plan["trim"], .3 + .1 * (s % 2)), line=0)
    for y in np.linspace(-deep / 2, deep / 2, 5):
        roof.add(box((0, y, 0), (96, .12, .16)), steel)
    for side in (-1, 1):  # a border of wooden points, as at old stations
        for k in range(320):
            roof.add((np.array([(-48 + .3 * k, side * deep / 2, .02), (-48 + .3 * k + .28, side * deep / 2, .02), (-48 + .3 * k + .28, side * deep / 2, -.20), (-48 + .3 * k + .14, side * deep / 2, -.32), (-48 + .3 * k, side * deep / 2, -.20)]), [(0, 1, 2, 3, 4), (4, 3, 2, 1, 0)]), blend(plan["edge_colour"], "#ffffff", .15), line=0)
    for spot in place.spots:
        if spot["group"] == "things" and plan["things"][spot["n"]]["what"] == "clock":  # it hangs on a rod
            roof.add(plain_box((spot["x"], spot["y"] - near - .5 - deep / 2, -.28), (.05, .05, .56)), steel, "metal")
    place.add("roof", [(roof.mesh("roof", place.paints), roof.limits(), False)], (0, near + .5 + deep / 2, high), what="ceiling", wall="top")
    if not any(row["what"] == "train" for row in plan["things"]):
        fence = Kit(.003)
        for k in range(60):
            fence.add(box((-45 + 1.5 * k, 0, .5), (.08, .08, 1.6)), steel, "metal", line=0)
        for z in (.6, 1.1):
            fence.add(plain_box((0, 0, z), (90, .04, .07)), steel, "metal", line=0)
        place.add("fence", [(fence.mesh("fence", place.paints), fence.limits(), False)], (0, far + 9.6, -.5), what="fence")


def _bridge(place):
    plan, f = place.plan, place.frame
    near, far, drop = f["near"], f["far"], f["drop"]
    _floor(place, "ground", _rect(-60, 60, near, far), plan["floor"], place.setting["ground"], plan["second"], wet=place.wet)
    kit = Kit(.004)
    kit.add(plain_box((0, (near + far) / 2, -.38), (120, far - near + .3, .72)), blend(plan["edge_colour"], plan["trim"], .5), line=0)
    for k in range(-4, 5):
        kit.add(box((k * 13.0, (near + far) / 2, -drop / 2 - .6), (1.7, far - near - .8, drop)), blend(plan["edge_colour"], "#5a564f", .4))
    place.add("bridge", [(kit.mesh("bridge", place.paints), kit.limits(), False)], what="ground bridge", fixed=True)
    if any(row["what"] in ("sea", "river", "islands") for row in plan["far"]) or not plan["far"]:
        _water(place, -drop)
    else:
        _land(place, -drop)
    _around(place, ("back", "front"))


def _open(place):
    plan = place.plan
    radii = np.concatenate([np.linspace(1.2, 14, 12), np.geomspace(16, ROUND, 15)])
    shape = _disc(radii, 72, place.relief or 0.0)
    _floor(place, "ground", shape, plan["floor"], place.setting["ground"], plan["second"], wet=place.wet, slope=plan["relief"] == "steep")


def _marks(place):
    """Lines on the ground: of a football pitch, a road, a path, a circle."""
    plan, f = place.plan, place.frame
    kind = plan["marks"]
    if kind == "none" or plan["space"] in INDOORS and kind != "circle" or plan["space"] in ("street", "platform", "bridge", "roof") and kind == "path":
        return
    kit, white = Kit(), blend("#f2f2ec", place.setting["ground"], .12)
    x0, x1, y0, y1 = plan.get("free") or layout.USUAL
    x, y = (x0 + x1) / 2, .3
    left, right = (f["left"] or x0 - 6) + .8, (f["right"] or x1 + 6) - .8
    near, far = (f["near"] or -6) + .7, (f["far"] or 8) - .9

    def line(a, b, w=.09):
        a, b = np.array(a, float), np.array(b, float)
        side = np.array([-(b - a)[1], (b - a)[0]]) / max(1e-6, np.linalg.norm(b - a)) * w / 2
        kit.add((np.array([(*(a - side), .006), (*(b - side), .006), (*(b + side), .006), (*(a + side), .006)]), [(0, 1, 2, 3)]), white)

    def ring(r, w=.09, at=(x, y), n=44):
        a = np.linspace(0, 2 * np.pi, n + 1)
        rows = [np.stack([at[0] + np.cos(a) * q, at[1] + np.sin(a) * q, np.full(n + 1, .006)], 1) for q in (r + w / 2, r - w / 2)]
        points, faces = sheet(rows)
        kit.add((points, faces), white)
    if kind in ("football", "court"):
        for a, b in (((left, near), (right, near)), ((right, near), (right, far)), ((right, far), (left, far)), ((left, far), (left, near)), ((x, near), (x, far))):
            line(a, b)
        ring(1.9 if kind == "football" else 1.3)
        for side, end in ((1, left), (-1, right)):
            line((end + side * 2.6, y - 2.4), (end + side * 2.6, y + 2.4))
            line((end, y - 2.4), (end + side * 2.6, y - 2.4))
            line((end, y + 2.4), (end + side * 2.6, y + 2.4))
    elif kind == "road":
        if f["along"] == "y":
            for k in range(-4, 14):
                line((x, k * 3.0), (x, k * 3.0 + 1.6), .12)
        else:
            for k in range(-14, 14):
                line((k * 3.0, y), (k * 3.0 + 1.6, y), .12)
    elif kind == "crossing":
        for k in range(-5, 6):
            line((x + k * .95, y - 1.6), (x + k * .95, y + 1.6), .48)
    elif kind == "circle":
        for r, w in ((2.6, .10), (2.35, .05), (1.2, .06)):
            ring(r, w)
        for k in range(12):
            a = k * math.pi / 6
            line((x + math.cos(a) * 1.23, y + math.sin(a) * 1.23), (x + math.cos(a) * 2.33, y + math.sin(a) * 2.33), .05)
    if kind == "path":
        n, rng = 40, _chance(place, "path")
        t = np.linspace(-30, 60, n)
        middle = 1.6 * np.sin(t * .10 + 1) * np.clip(np.abs(t) / 8, 0, 1)
        wide = .85 + .16 * np.sin(t * 1.7)
        z = np.array([place.ground_at(a, b) for a, b in zip(middle, t)]) + .012
        rows = [np.stack([middle + wide, t, z], 1), np.stack([middle - wide, t, z], 1)]
        points, faces = sheet(rows)
        mesh = forms.raw_mesh("path", points, faces.ravel(), np.full(len(faces), 4))
        mesh.materials.append(set_paint.ground("earth", rgb(plan["second"]), blend(plan["second"], "#c8b898", .4), place.mood, plan["snow"]))
        place.add("ground path", [(mesh, (points.min(0), points.max(0)), False)], what="ground", fixed=True)
        return
    if kit.parts:
        place.add("ground marks", [(kit.mesh("marks", place.paints), kit.limits(), False)], what="ground", fixed=True)


# --- the horizon ---

def _far(place):
    plan, f = place.plan, place.frame
    if plan["space"] == "cave":
        return
    base = -f["drop"] if plan["space"] in ("roof", "bridge") else -.3
    order = {"space": 9, "mountains": 0, "hills": 1, "dunes": 1, "cliffs": 1, "forest": 2, "fields": 2, "city": 3, "village": 3, "islands": 3, "sea": 4, "river": 4}
    for n, row in enumerate(sorted(plan["far"], key=lambda row: order[row["what"]])):
        rng, kit = _chance(place, f"far {row['what']}"), Kit()
        what, big, tone = row["what"], {"low": .6, "middle": 1.0, "high": 1.6}[row["height"]], rgb(row["colour"])
        green = None
        if what in ("mountains", "cliffs"):
            for layer in range(3 if what == "mountains" else 2):
                far, high = (125, 100, 82)[layer], big * (34, 24, 14)[layer] * (1 if what == "mountains" else .62)
                steps = (74 - 8 * layer) * (7 if what == "mountains" else 1)
                angle = np.linspace(-2.2, 2.2, steps)
                jag = sum(np.abs(np.sin(angle * k + rng.uniform(0, 6))) * m for k, m in ((2.3, .42), (5.1, .27), (11.3, .15), (23, .08))) + rng.uniform(-.03, .05, steps)
                if what == "cliffs":
                    jag = np.round(jag * 4) / 4 + rng.uniform(-.02, .02, steps)
                else:
                    jag += .019*np.sin(59*angle+layer) + .009*np.sin(112*angle)
                    jag = np.convolve(np.pad(jag, 1, mode="edge"), [.2,.6,.2], mode="valid")
                high = high * (.35 + jag)
                if what == "mountains":
                    high *= .64
                rows = []
                for share, out in ((1.0, 0), (.66, -5), (.30, -13), (0, -24)):
                    z = base + high * share * (1 + (rng.uniform(-.12, .12, steps) if 0 < share < 1 else 0))
                    r = far + out + (rng.uniform(-2.5, 2.5, steps) if 0 < share < 1 else 0)
                    fold = angle
                    if what == "mountains":
                        fold = angle + (1-share)*(.084*np.sin(5*angle+layer) + .027*np.cos(13*angle))
                    rows.append(np.stack([np.sin(fold) * r, np.cos(fold) * r, z], 1))
                points, faces = sheet(rows)
                tones = rng.uniform(.88, 1.08, len(faces))
                if what == "mountains":
                    # Group the crags into broad planes of light rather than colouring
                    # individual triangles all the way from summit to base.
                    slope = np.gradient(jag)
                    groups = np.hanning(23)
                    ridge = np.convolve(slope, groups/groups.sum(), mode="same")
                    sun = np.clip(.93 + 2.6*ridge[:-1], .83, 1.04)
                    tones = np.concatenate([sun, .53*sun+.45, .12*sun+.91])
                air = np.array([*place.mood.air[:3], 0]) * (.50 - .15 * layer)
                paint = tone * (.50 + .15 * layer) + air
                tris = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
                surface = "ridge" if what == "mountains" else "matte"
                if what == "mountains":
                    mist = .34*np.clip(1-points[:,2:3]/(high.mean()*.83), 0, 1)**2
                    paint = paint*(1-mist) + np.array([*place.mood.air[:3],0])*mist
                kit.add((points, tris[:, ::-1], np.concatenate([tones, tones * (.98 if what=="mountains" else .90)])), paint, surface)
                if row["snow"]:
                    snow = rng.uniform(.08, .62, (steps,1))
                    snow *= np.clip((jag[:,None]-.47)*2, .04, 1.)
                    if what == "mountains":
                        snow *= np.clip(.48 + 12*ridge[:,None] + .28*np.sin(43*angle[:,None]), .03, 1.36)
                    cap = [rows[0] + (0, 0, .05), rows[0]*(1-snow) + rows[1]*snow + (0, 0, .12)]
                    cap = [c * (.996, .996, 1) for c in cap]
                    p, q = sheet(cap)
                    kit.add((p, q[:, ::-1]), blend("#f4f8ff", place.mood.air[:3] + (0,), .22 - .05 * layer), surface)
        elif what in ("hills", "dunes", "fields"):
            for layer in range(3):
                far, high = (96, 72, 52)[layer], big * (13, 9, 5)[layer] * (.7 if what != "hills" else 1)
                angle = np.linspace(-2.3, 2.3, 60)
                wave = sum(np.sin(angle * k + rng.uniform(0, 6)) * m for k, m in ((2.1, .30), (4.3, .16), (8.0, .06)))
                top = np.maximum(.2, high * (.55 + wave))
                rows = [np.stack([np.sin(angle) * (far - 26 * u), np.cos(angle) * (far - 26 * u), base + top * (1 - u ** 1.6)], 1) for u in np.linspace(0, 1, 6)]
                points, faces = sheet(rows)
                air = np.array([*place.mood.air[:3], 0]) * (.34 - .12 * layer)
                paint = tone * (.66 + .12 * layer) + air
                tones = np.tile(np.where(np.arange(59) // 3 % 2, .90, 1.06), 5) if what == "fields" else None
                kit.add((points, faces[:, ::-1], tones), paint, smooth=what != "fields")
        if what in ("forest", "hills") and plan["relief"] != "steep" or what == "village":
            row_ = next((p for p in plan["plants"] if p["form"] in ("tree", "conifer", "palm")), None)
            made = {"form": row_["form"] if row_ else "tree", "height": 7.0, "shape": (row_ or {}).get("shape", "round"), "leaf": "oval", "leaf_colour": row["colour"] if what != "village" else "#5a7a44", "leaf_second": _hex(blend(row["colour"], "#a8b060", .3)), "flower": "none", "fullness": .6, "name": "far tree", "snow": plan["snow"], "stem_colour": "#5a4636"}
            count = {"forest": 130, "hills": 26, "village": 22}[what]
            for k in range(count):
                parts = place.bake(("far tree", n, k % 3), lambda: plants.grow(made, 40 + k % 3, .26))
                angle = rng.uniform(-1.9, 1.9)
                far = rng.uniform(40, 62) if what == "forest" else rng.uniform(46, 66)
                x, y = math.sin(angle) * far, math.cos(angle) * far
                place.add("far tree", parts, (x, y, base + (0 if what != "hills" else 1.5)), rng.uniform(0, 360), rng.uniform(.8, 1.5) * big ** .5, "far", fixed=True, shadow=False)
        if what in ("city", "village"):
            style = [b for b in plan["buildings"] if b["storeys"] <= 14] or [{"name": "block", "storeys": 6 if what == "city" else 1, "width": 8, "walls": "concrete" if what == "city" else "plaster", "colour": row["colour"], "trim": _hex(blend(row["colour"], "#5a5a60", .4)), "roof": "flat" if what == "city" else "gable", "roof_colour": "#8a5a48", "windows": "square", "extras": ["tank"] if what == "city" else []}]
            if what == "city" and plan["age"] != "old":
                style = [*style, *({"name": "tower", "storeys": s, "width": w, "walls": "glass" if s > 14 else "concrete", "colour": _hex(blend(row["colour"], "#a8b0b8", .4)), "trim": _hex(blend(row["colour"], "#5a5a60", .5)), "roof": "flat", "roof_colour": "#6a6a70", "windows": "grid" if s > 14 else "strip", "extras": ["antenna"]} for s, w in ((9, 9), (14, 11), (21, 10)))]
            count = 84 if what == "city" else 16
            if plan["space"] == "roof":
                count //= 3  # its own houses are there already
            for k in range(count):
                plan_ = style[int(rng.integers(len(style)))]
                variant = k % 4
                house = {**plan_, "extras": [e for e in plan_["extras"] if e in ("towers", "tank", "chimney")]}
                if STYLE.get("painted") and what == "city":
                    # Leave gaps between the towers for the sky. Reuse the
                    # four silhouettes without disturbing the placement RNG.
                    house["storeys"] = max(1, round(plan_["storeys"] * (.40, .62, .85, .53)[variant]))
                    house["colour"] = _hex(blend(plan_["colour"], place.mood.top, (.24, .15, .04, .12)[variant]))
                parts = place.bake((f"far house {n} {style.index(plan_)}", variant, 0), lambda: buildings.raise_building(house, 300 + variant, 0, .55 if place.dark else 0))
                angle = rng.uniform(-1.9, 1.9)
                far = rng.uniform(58, 100) if what == "city" else rng.uniform(42, 62)
                place.add("far house", parts, (math.sin(angle) * far, math.cos(angle) * far, base), math.degrees(-angle) + rng.choice([0, 0, 90]) + rng.uniform(-8, 8), rng.uniform(.9, 1.25) * big ** .4, "far", fixed=True, shadow=False)
        if what in ("sea", "river", "islands") and plan["space"] != "bridge":
            _shore(place, row, what, base)
        if what == "islands":
            for k in range(6):
                angle, far, r = rng.uniform(-1.2, 1.2), rng.uniform(50, 100), rng.uniform(3, 9) * big
                p, q = lump(rng, (math.sin(angle) * far, math.cos(angle) * far, base + r * .15), (r, r * .8, r * rng.uniform(.6, 1.3)), .2, 11, 8)
                kit.add((p, q, [rng.uniform(.86, 1.08) for _ in q]), tone * .7 + np.array([*place.mood.air[:3], 0]) * .25)
        if kit.parts:
            place.add("far " + what, [(kit.mesh("far " + what, place.paints), kit.limits(), False)], what="far", fixed=True)


def _shore(place, row, what, base):
    """Water that begins some way behind the actors, with a line of foam."""
    begin = layout.shore(place.plan)
    if begin is None:
        return
    z = .03 if base > -1 else base + .05
    _water(place, z, begin, row["colour"])
    kit, rng = Kit(), _chance(place, "foam")
    x = np.linspace(-70, 70, 120)
    for k in range(3):
        y = begin + .15 + .55 * k + .22 * np.sin(x * .35 + k * 2) + .12 * np.sin(x * 1.1 + k)
        w = .16 - .04 * k
        points, faces = sheet([np.stack([x, y + w, np.full(120, z + .012)], 1), np.stack([x, y - w, np.full(120, z + .012)], 1)])
        kit.add((points, faces), "#f4faff")
    place.add("foam", [(kit.mesh("foam", place.paints), kit.limits(), False)], what="ground", fixed=True)
    if what == "river":  # its other bank
        far = begin + 24
        points, faces = _rect(-ROUND, ROUND, far, ROUND, z + .25)
        _floor(place, "ground bank", (points, faces), "grass" if place.plan["snow"] < .5 else "snow", blend(row["colour"], "#6a8a4a", .75), "#7a7058")


def build(place):
    _sky(place)
    space = place.plan["space"]
    {"open": _open, "street": _street, "yard": _yard, "roof": _roof, "platform": _platform, "bridge": _bridge, "room": _room, "hall": _room, "cave": _cave}[space](place)
    _marks(place)
    _far(place)
    if space not in INDOORS:
        _shafts(place)


# --- own things ---

def own(shapes, row, mode="final"):
    """A thing that a model has built from forms, in centimetres, brought to the size that it should have."""
    kit = Kit(.003)
    solid = any(form["shape"] == "sculta" for form in shapes)
    hard = []
    # Match the curved parts around the baked rims. Limit detail on repeated arrays.
    repeats = sum(f["copies"] * (1 + f["mirror"]) for f in shapes)
    sides = min({"preview": 20, "still": 32, "final": 48}[mode], 24 if repeats > 64 else 48)
    for form in shapes:
        p, shape = np.asarray(form["points"], float) / 100, form["shape"]
        if shape == "sculta":
            made = p, np.asarray(form["triangles"], np.int32)
        elif shape == "box":
            made = box(p[0], p[1] * 2)
        elif shape == "ball":
            made = forms.ball(p[0], p[1], sides, sides//2 + 1) if solid else forms.ball(p[0], p[1], 16, 10)
        elif shape == "tube":
            made = tube(p[:, :3], p[:, 3], sides if solid else 10)
        elif shape == "wheel":
            r, thick = p[1][:2]
            made = placed(lathe([(r * .96, -thick), (r, -thick * .7), (r, thick * .7), (r * .96, thick)], max(26, sides) if solid else 26), p[0], tip=90)
        elif shape == "turned":  # radius, height, and how deep it is compared with its width
            made = lathe([(max(.0005, a), b) for a, b, _ in p], sides if solid else 20)
        elif shape == "plate" and len(p) == 3:
            # A triangular fin can face any direction. Projecting onto XZ
            # collapses an edge-on triangle to a line.
            x = p[1] - p[0]
            z = np.cross(x, p[2] - p[0])
            x /= np.linalg.norm(x)
            z /= np.linalg.norm(z)
            axes = np.stack((x, np.cross(z, x), z))
            vertices, faces = outline((p - p[0]) @ axes[:2].T, .03, plane="xy")
            made = vertices @ axes + p[0], faces
        else:
            made = outline(p[:, [0, 2]], .03)
            made = (made[0] + (0, float(p[:, 1].mean()), 0), made[1])
        step = np.asarray(form["step"], float) / 100
        for k in range(form["copies"]):
            if form["ring"]:
                one = placed(made, turn=360 * k / form["copies"])
            else:
                one = (made[0] + step * k, *made[1:])
            soft = shape in ("ball", "tube", "turned", "wheel")
            colour = rgb(form["colour"])
            paint = form["paint"]
            if paint == "light":
                colour[3], paint = 1.0, "matte"
            for mirrored in (False, True) if form["mirror"] else (False,):
                points = one[0] * (-1, 1, 1) if mirrored else one[0]
                faces = [tuple(face)[::-1] for face in one[1]] if mirrored else one[1]
                kit.add((points, faces, *one[2:]), colour, paint, soft)
                if shape == "sculta":
                    hard.append(points)
    low, high = kit.limits()
    size, want = np.maximum(high - low, 1e-3), np.array([row["width"], row["depth"], row["height"]])
    if solid:
        # Fit the assembled object once, including all mirrors, feet and overhangs.
        # Match the placement anchor used by layout for floor, ceiling and wall props.
        origin = (high + low) / 2
        origin[2] = high[2] if row["where"] == "above" else low[2]
        if row["where"].startswith("wall") and row["depth"] < .5:
            origin[1] = high[1]
        scale = want / (high - low)
        fitted = Kit(kit.line).join(kit, at=-origin * scale, size=scale)
        # Where there is room, let the supports take up the change in aspect
        # ratio. One continuous map for the whole assembly keeps matching rims,
        # barrels and glass round and seated together.
        hard = np.concatenate(hard)
        start, stop = hard.min(0), hard.max(0)
        fraction = (stop - start) / (high - low)
        axis = 0 if fraction[0] < fraction[2] else 2
        span = stop[axis] - start[axis]
        free = want[axis] - span * scale[2 - axis]
        if fraction[axis] < .8 and free > .1 * want[axis]:
            outer = free / (high[axis] - low[axis] - span)
            for (p, *_), (q, *_) in zip(kit.parts, fitted.parts):
                u = p[:, axis] - low[axis]
                inside = np.clip(p[:, axis] - start[axis], 0, span)
                q[:, axis] = (u - inside) * outer + inside * scale[2 - axis] + (low[axis] - origin[axis]) * scale[axis]
        return fitted
    long = int(np.argmax(want))  # its longest side is right, whatever centimetres the model had in mind
    scale = float(want[long] / size[long])
    if not .8 < scale < 1.25:  # a model often mixes up its own centimetres
        kit = Kit(kit.line).join(kit, size=scale)
        kit.parts = [(*part[:-1], .003 if part[-1] else 0) for part in kit.parts]
        low, high = low * scale, high * scale
    if row["where"] != "above" and abs(low[2]) > .02:
        kit = Kit(kit.line).join(kit, (0, 0, -float(low[2])))
    elif row["where"] == "above" and high[2] > .02:
        kit = Kit(kit.line).join(kit, (0, 0, -float(high[2])))
    return kit


# --- fields of grass and flowers ---

RINGS = ((.19, 0.0, 4.6, 1.0), (.31, 4.6, 10.5, 1.25), (.62, 10.5, 24.0, 1.9), (1.25, 24.0, 52.0, 3.1))  # (metres between two plants, from, to, how much larger each is)


def _hash(i, j, salt):
    """The same number for the same spot of the ground, from 0 to 1."""
    n = (i.astype(np.int64) * 73856093) ^ (j.astype(np.int64) * 19349663) ^ (salt * 83492791)
    n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 0xFFFFFF


def _patches(x, y, salt):
    """Soft patches over the land, from 0 to 1."""
    rng = np.random.default_rng(salt)
    out = np.zeros_like(x)
    for long in (3.1, 5.7, 11.0):
        a = rng.uniform(0, 6.28, 2)
        out += np.sin((x * math.cos(a[0]) + y * math.sin(a[0])) * 6.28 / long + a[1]) * np.sin((x * math.sin(a[0]) - y * math.cos(a[0])) * 6.28 / long * .8 + a[0])
    return .5 + out / 4.2


HARD = ("stone", "tiles", "wood", "concrete", "asphalt", "metal", "carpet", "marble", "ice")


def _allowed(place, plan, x, y):
    """Where this field grows."""
    f, x0, x1, y0, y1 = place.frame, *(place.plan.get("free") or layout.USUAL)
    space, where = place.plan["space"], plan["where"]
    ok = np.ones(x.shape, bool)
    if space in INDOORS or space in ("platform",):
        return (y > f["far"] + (9.4 if space == "platform" else .5)) | ((x < (f["left"] or -999) - .5) | (x > (f["right"] or 999) + .5))
    if space in ("yard", "roof", "bridge"):
        for key, sign, value in (("left", 1, x), ("right", -1, x), ("near", 1, y), ("far", -1, y)):
            if f[key] is not None:
                ok &= sign * (value - f[key]) > .12
    if space == "street":
        return (np.abs(x - f["left"]) < .32) | (np.abs(x - f["right"]) < .32) if f["along"] == "y" else (np.abs(y - f["far"] - 1.5) < .3)
    if where in ("back", "wall_back"):
        ok &= y > y1 + .4
    elif where == "left":
        ok &= x < x0 + .5
    elif where == "right":
        ok &= x > x1 - .5
    elif where == "sides":
        ok &= (x < x0 + .5) | (x > x1 - .5)
    elif where == "far":
        ok &= y > y1 + 9
    elif where == "around":
        ok &= (x < x0) | (x > x1) | (y < y0) | (y > y1)
    if place.plan["marks"] == "path":
        ok &= np.abs(x - 1.6 * np.sin(y * .10 + 1) * np.clip(np.abs(y) / 8, 0, 1)) > .95
    water = next((item for item in place.items if item.things and item.things[0].name.startswith("ground water")), None)
    if water:
        ok &= y < water.low[1] - .3
    return ok


def sow(place, eyes, looks, spots, paths, fov, aspect, full):
    """The arrays of all plants of the fields that the camera of a shot sees."""
    tx, out = math.tan(math.radians(fov) / 2), []
    ty = tx / aspect
    free = place.plan.get("free") or layout.USUAL
    few = [0, len(eyes) // 2, len(eyes) - 1] if len(eyes) > 2 else list(range(len(eyes)))
    lying = _lying(paths)
    flowers = any(plan["form"] != "grass" and plan.get("flower", "none") != "none" for plan in place.carpets)
    blades = min([plan["height"] for plan in place.carpets if plan["form"] == "grass"] or [0.0])
    blades = min(blades, .42) if flowers else blades
    for n, plan in enumerate(place.carpets):
        salt = zlib.crc32(f"{place.plan['seed']}|field|{plan['name']}".encode()) & 0xFFFF
        thick = full * (.30 + .85 * plan["fullness"]) * (1.0 if plan["amount"] == "carpet" else .28)
        small = plan["form"] == "grass"
        thick *= 1.0 if small else .62
        if not small and plan.get("flower", "none") != "none":  # flowers look out of the grass
            plan = {**plan, "height": max(plan["height"], 1.12 * blades)}
        elif small and flowers:
            plan = {**plan, "height": blades}
        shapes = [plants.grow({**plan, "fullness": plan["fullness"] * (1 if small else .4)}, salt + k, .55 if small else .45).arrays() for k in range(5)]
        for level, (cell, begin, end, larger) in enumerate(RINGS):
            if not small:
                cell, larger = cell * 1.25, larger ** .75
            reach = end + 1
            middle = eyes[few].mean(0)
            i, j = np.meshgrid(np.arange(int((middle[0] - reach) / cell) - 1, int((middle[0] + reach) / cell) + 2), np.arange(int((middle[1] - reach) / cell) - 1, int((middle[1] + reach) / cell) + 2), indexing="ij")
            i, j = i.ravel(), j.ravel()
            keep = _hash(i, j, salt + level) < thick
            i, j = i[keep], j[keep]
            x, y = (i + .5 + .9 * (_hash(i, j, salt + 11 + level) - .5)) * cell, (j + .5 + .9 * (_hash(i, j, salt + 23 + level) - .5)) * cell
            seen, away = np.zeros(len(x), bool), np.full(len(x), 1e9)
            z = place.relief(x, y) if place.relief else np.zeros(len(x))
            for k in few:
                way = np.stack([x, y, z + plan["height"] * .5], 1) - eyes[k]
                right, up, ahead = looks[k]
                deep = way @ ahead
                seen |= (deep > .05) & (np.abs(way @ right) < deep * tx * 1.06 + .5) & (np.abs(way @ up) < deep * ty * 1.06 + .6 + plan["height"])
                away = np.minimum(away, np.linalg.norm(way, axis=1))
            seen &= (away >= begin) & (away < end) & (away > .42 + .5 * min(1.6, plan["height"]))
            seen[seen] &= _allowed(place, plan, x[seen], y[seen])
            if not small:  # flowers stand in groups
                seen[seen] &= _patches(x[seen], y[seen], salt) > .62 - .34 * plan["fullness"]
            x, y, z, i, j, away = (v[seen] for v in (x, y, z, i, j, away))
            if not len(x):
                continue
            size = (.72 + .5 * _hash(i, j, salt + 37)) * (.80 + .36 * _patches(x, y, salt + 5)) * (1 + (larger - 1) * .55)
            high = plan["height"] * size
            inside = np.maximum(np.maximum(free[0] - x, x - free[1]), np.maximum(free[2] - y, y - free[3]))
            most = .30 + np.clip(inside, 0, 3) * .30  # low where the actors go
            most = np.minimum(most, _headroom(eyes[few], looks, few, [spots[k] for k in few], x, y, z, tx, ty))
            size = size * np.minimum(1, most / np.maximum(high, 1e-3))
            good = size * plan["height"] > .25 * plan["height"] * .72
            if len(lying):
                good &= np.array([np.min(np.hypot(lying[:, 0] - a, lying[:, 1] - b)) > .17 for a, b in zip(x, y)])
            x, y, z, size, i, j = (v[good] for v in (x, y, z, size, i, j))
            tone = .84 + .26 * _patches(x, y, salt + 9)
            which = (_hash(i, j, salt + 41) * len(shapes)).astype(int) % len(shapes)
            turn = _hash(i, j, salt + 53) * 2 * np.pi
            for k, a in enumerate(shapes):
                mine = np.flatnonzero(which == k)
                if len(mine):
                    out.append(_copies(a, x[mine], y[mine], z[mine], size[mine], turn[mine], tone[mine], larger if small else 1.0))
    if not out:
        return None
    first, corners = 0, []
    for a in out:
        corners.append(a["corners"] + first)
        first += len(a["points"])
    return {**{key: np.concatenate([a[key] for a in out]) for key in ("points", "long", "colour", "normals", "sway")}, "corners": np.concatenate(corners)}


def _copies(a, x, y, z, size, turn, tone, wide):
    """Many copies of one plant."""
    n, m = len(x), len(a["points"])
    c, s = np.cos(turn)[:, None], np.sin(turn)[:, None]
    p, q = a["points"], a["normals"]
    grown = size[:, None]
    flat = grown * wide  # a tuft far away stands for many, so it is wider but not higher
    points = np.stack([(p[None, :, 0] * c - p[None, :, 1] * s) * flat + x[:, None], (p[None, :, 0] * s + p[None, :, 1] * c) * flat + y[:, None], p[None, :, 2] * grown + z[:, None]], 2)
    normals = np.stack([q[None, :, 0] * c - q[None, :, 1] * s, q[None, :, 0] * s + q[None, :, 1] * c, np.broadcast_to(q[None, :, 2], (n, m))], 2)
    colour = np.broadcast_to(a["colour"][None], (n, m, 4)).copy()
    colour[:, :, :3] *= tone[:, None, None]
    return {"points": points.reshape(-1, 3), "normals": normals.reshape(-1, 3), "colour": colour.reshape(-1, 4), "sway": (a["sway"][None] * grown).ravel(), "corners": (a["corners"][None] + m * np.arange(n)[:, None]).ravel(), "long": np.tile(a["long"], n)}


def _headroom(eyes, looks, few, spots, x, y, z, tx, ty):
    """How high a plant may be, so that it hides nobody and does not fill the picture right in front of the camera."""
    most = np.full(len(x), 9.0)
    for eye, k, points in zip(eyes, few, spots):
        right, up, ahead = looks[k]
        here = np.stack([x, y, z], 1) - eye
        deep, side = here @ ahead, here @ right
        flat = np.hypot(x - eye[0], y - eye[1])
        for spot in points:
            way = spot - eye
            long = math.hypot(way[0], way[1])
            if long < .3:
                continue
            t = ((x - eye[0]) * way[0] + (y - eye[1]) * way[1]) / long ** 2
            beside = np.abs((x - eye[0]) * way[1] - (y - eye[1]) * way[0]) / long
            line = eye[2] + way[2] * t
            # High blades lean, so one that stands a little beside the line can still reach into it.
            blocks = (t > 0) & (t < .97) & (beside < 1.3)
            most = np.where(blocks, np.minimum(most, np.maximum(np.maximum(line - z - .03, .02), (beside - .12) / .5)), most)
        near = (deep > .05) & (flat < 2.6) & (np.abs(side) < deep * tx + .5)
        lift = eye[2] - .30 * ty * flat  # the lower third of the picture, and a little more at its edges
        lift = lift + 1.1 * ty * flat * np.clip((np.abs(side) / np.maximum(deep * tx, .05) - .62) / .4, 0, 1)
        most = np.where(near, np.minimum(most, np.maximum(lift - z, .05)), most)
    return most


def _lying(paths):
    """The spots under somebody who lies there."""
    return paths[paths[:, 3] > 0][:, :2][::3] if len(paths) and paths.shape[1] > 3 else np.zeros((0, 2))
