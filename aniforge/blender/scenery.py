"""Builds the place of a film from its description (shared/place.py), and makes room in it for every shot.

The place is built once and is the same in all shots. For each shot a stage hand walks through it: what stands between the camera and the actors, or
where they run, is carried away for this one picture, walls that the camera stands behind cannot be seen, and grass grows only where one looks.
"""

import math
import random
import zlib

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import buildings
import kit as forms
import layout
import plants
import props
import set_paint
import surroundings
from kit import Kit, put, rgb
from place import DARK, INDOORS, THINGS
from lighting import Light, calm, level
from set_paint import Mood

LIT = {"dusk": .55, "night": .62, "moonlight": .30, "storm": .25}  # the share of windows in which light burns
# Brightness of the light and of the shadow at each time. Colours come from the description, so a sunset can be red or violet.
BRIGHT = {"dawn": (.98, .56), "morning": (1.06, .64), "day": (1.10, .68), "afternoon": (1.08, .60), "sunset": (1.02, .54), "dusk": (.66, .38), "night": (.44, .25), "moonlight": (.58, .30), "storm": (.74, .46)}
SHINES = {"street_lamp": (0, -1.1, 4.8, 95), "old_lamp": (0, 0, 2.55, 34), "stone_lantern": (0, -.2, 1.06, 9), "floodlights": (0, -1.5, 9.5, 420), "vending_machine": (0, -.8, 1.2, 16), "stall": (0, -.4, 1.7, 16), "campfire": (0, 0, .7, 34), "torch": (0, 0, 1.5, 30), "lanterns": (0, 0, -.4, 48), "bulbs": (0, 0, -.3, 34),
          "wall_lamp": (0, -.35, .25, 12), "floor_lamp": (0, 0, 1.35, 16), "table_lamp": (0, -.05, .38, 8), "hanging_lamp": (0, 0, -.95, 24), "chandelier": (0, 0, -.9, 60), "candles": (0, -.05, .3, 5), "fireplace": (0, -.5, .5, 30), "screen": (0, -.5, .4, 9), "phone_box": (0, 0, 1.9, 9), "crystal": (0, -.5, .9, 30), "stage_lamp": (0, -.6, 1.5, 22), "console": (0, -.4, 1.1, 8)}
# What may stand near the camera at the edge of a wide picture, so that the place has a front, a middle and a distance.
FRONTS = ("rock", "crates", "barrels", "sacks", "basket", "pot", "bench", "school_desk", "stool", "stone_lantern", "hay", "stump", "crystal", "pumpkins", "gravestone", "firewood", "bricks", "broken_column", "snow_heap", "table", "drum", "low_table", "tyres", "oil_lamps", "bush", "fern", "herb", "grass", "cactus", "mushroom")  # nothing long: from close and from its end nobody knows what it is
FULL = {"preview": .62, "still": .8, "final": 1.0}  # how thick a field of grass is


def mood_of(setting, sun):
    """The light of the place. sun: degrees, as in the setting."""
    place, colour = setting["place"], lambda text: tuple(float(c) for c in rgb(text)[:3])
    light, shadow, top, low = colour(place["light"]), colour(place["shadow"]), colour(setting["sky"]), colour(setting["horizon"])
    bright, dim = BRIGHT[place["time"]]
    dark, indoors = place["time"] in DARK, place["space"] in INDOORS
    if dark:  # the moon is weak and has the colour of the sky, the described light is that of the lamps. No light may paint everything the same
        moon = level(calm(tuple(a + b for a, b in zip(shadow, low)), .45), bright)
        day, lamp = (tuple(.45 * a + .55 * b for a, b in zip(moon, level(calm(light, .35), .70))) if indoors else moon), level(calm(light, .18), 1.12)
        dim = dim * 1.45 if indoors else dim
        if place["space"] == "cave":  # nobody finds the way in a black hole
            day, dim, lamp = level(day, .60), dim * 1.15, level(lamp, 1.3)
    else:
        day, lamp = level(calm(light, .45), bright), level(calm(light, .1), 1.1)
    shade = level(calm(shadow, .22), dim)
    angle = math.radians(sun * .8)
    way = {"sunset": (.30, 1, .13), "dawn": (-.34, 1, .11), "dusk": (.3, 1, .1), "night": (-.42, 1, .42), "moonlight": (.36, 1, .40)}.get(place["time"], (math.sin(angle) * .8 or .1, .9, .62))
    glow = level(calm(light, .25), 1.0) if not dark else level(calm(low, .4), .85)
    return Mood(sun=day, shade=shade, air=tuple(.80 * a + .20 * b for a, b in zip(low, top)), thick=.0035 + .030 * place["haze"] ** 1.4 if not indoors else .002, start=11.0, corners=.60 if not dark else .55, lamp=lamp, top=top, low=low,
                clouds=place["clouds"], cloud=colour(place["cloud_colour"]), disc=place["disc"], stars=place["stars"], deep=any(row["what"] == "space" for row in place["far"]), way=way, glow=glow)


# How strong the bright line along the edge of an actor is, and how much of its colour the light keeps there.
RIMS = {"dawn": 1.0, "morning": .50, "day": .40, "afternoon": .60, "sunset": 1.0, "dusk": .75, "night": .80, "moonlight": .85, "storm": .45}


def light_of(setting, mood):
    """The same light for the actors. They are never as dark as their place at night, because one has to read their faces."""
    place, colour = setting["place"], lambda text: tuple(float(c) for c in rgb(text)[:3])
    bright, dim = BRIGHT[place["time"]]
    dark, indoors = place["time"] in DARK, place["space"] in INDOORS
    key = level(calm(mood.sun[:3], .42), .52 + .48 * min(1.0, bright) + (.10 if dark and indoors else 0))
    shade = level(calm(mood.shade[:3], .40), .60 + .40 * min(1.0, dim / .62))
    low, light = colour(setting["horizon"]), colour(place["light"])
    if place["time"] in ("dawn", "sunset"):
        rim = level(calm(light, .12), 1.25)
    elif dark:
        rim = level(calm(tuple(a + b for a, b in zip(low, mood.sun[:3])), .35), .85)
    else:
        rim = level(calm(light, .45), 1.10)
    return Light(key, shade, (.86, .84, .92) if not dark else (.80, .80, .92), rim, RIMS[place["time"]], level(calm(mood.lamp[:3], .10), 1.05))


class Item:
    """One thing that can be carried away for a shot: its objects and the box around them."""

    def __init__(self, things, low, high, what, wall=None, soft=False, fixed=False, instead=None):
        """wall: the wall that it belongs to, or on which it hangs. instead: it is only there while that wall has been carried away."""
        self.things, self.low, self.high, self.what, self.wall, self.soft, self.fixed, self.instead = things, np.asarray(low, float), np.asarray(high, float), what, wall, soft, fixed, instead

    def show(self, on):
        for thing in self.things:
            thing.hide_render = not on


class Place:
    """Everything around the actors. `where` is its collection."""

    def __init__(self, where, setting, mode="preview", wet=False):
        self.where, self.setting, self.plan, self.mode = where, setting, layout.whole(setting), mode
        self.frame, self.dark = layout.frame(self.plan), self.plan["time"] in DARK
        self.mood = mood_of(setting, setting["sun"])
        self.light, self.trains = light_of(setting, self.mood), []  # trains: (y, height) of long rows of lit windows
        self.paints = set_paint.paints(self.mood)
        self.items, self.lamps, self.fields, self.solid, self.meshes = [], [], [], [], {}
        self.wet, self.boxes, self.grass, self.fronts, self.extra = wet, None, None, {}, []
        self.carpets = [plan for plan in self.plan["plants"] if plan["amount"] == "carpet"]
        self.relief = surroundings.relief(self.plan, self.frame)
        self.spots = layout.arrange(self.plan)
        surroundings.build(self)
        for spot in self.spots:
            getattr(self, "_" + spot["group"])(spot)
        self._light_lamps()
        self.shell = self._tree(self.solid)

    # --- building ---

    def ground_at(self, x, y):
        return self.relief(x, y) if self.relief else 0.0

    def add(self, name, parts, at=(0, 0, 0), turn=0.0, size=1.0, what=None, wall=None, soft=False, solid=False, shadow=True, fixed=False, instead=None):
        """An item from a kit (or a mesh with its limits). Many items can share a mesh."""
        things = []
        low, high = np.full(3, 1e9), np.full(3, -1e9)
        for mesh, limits, throws in parts:
            thing = put(name, mesh, self.where, at, turn, size)
            thing.visible_shadow = throws and shadow
            things.append(thing)
            corners = np.array([(x, y, z) for x in (limits[0][0], limits[1][0]) for y in (limits[0][1], limits[1][1]) for z in (limits[0][2], limits[1][2])]) * (size if isinstance(size, tuple) else (size,) * 3)
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            spun = np.stack([corners[:, 0] * c - corners[:, 1] * s, corners[:, 0] * s + corners[:, 1] * c, corners[:, 2]], 1) + np.asarray(at, float)
            low, high = np.minimum(low, spun.min(0)), np.maximum(high, spun.max(0))
        item = Item(things, low, high, what or name, wall, soft, fixed, instead)
        self.items.append(item)
        if solid:
            self.solid += things
        return item

    def bake(self, key, make):
        """The meshes of a kit or a plant, made once for all copies."""
        if key not in self.meshes:
            made, name, parts = make(), str(key[0]), []
            if isinstance(made, Kit):
                if made.parts:
                    parts.append((made.mesh(name, self.paints), made.limits(), True))
                green = getattr(made, "green", None)
            else:
                green = made
            if green is not None and (green.parts or green.cores):
                a = green.arrays()
                parts.append((plants.green_mesh(name, a, self.paints["leaf"]), (a["points"].min(0), a["points"].max(0)), not green.cores))
                if green.cores:
                    core = Kit()
                    for at, r, colour in green.cores:
                        core.add(forms.ball(at, r, 12, 8), colour, "matte", True)
                    parts.append((core.mesh(name + " core", self.paints), core.limits(), True))
            self.meshes[key] = parts
        return self.meshes[key]

    def outside(self, x, y):
        """Whether a spot lies outside of the room. The walls of a room throw no shadow, so nothing outside may throw one into it."""
        f = self.frame
        return self.plan["space"] in INDOORS and (x < f["left"] or x > f["right"] or y < f["near"] or y > f["far"])

    def _buildings(self, spot):
        row = self.plan["buildings"][spot["n"]]
        detail, lit = spot["detail"], LIT.get(self.plan["time"], 0.0)
        parts = self.bake((f"house {spot['n']}", detail, spot["k"] % (4 if detail else 3)), lambda: buildings.raise_building(row, zlib.crc32(f"{self.plan['seed']} {row['name']} {spot['k'] % (4 if detail else 3)}".encode()), detail, lit))
        low = spot["z"] < -.5
        self.add("house", parts, (spot["x"], spot["y"], spot["z"] + (0 if low else self.ground_at(spot["x"], spot["y"]))), spot["turn"], 1.0, "house", solid=not low and detail == 2, shadow=detail > 0 and not self.outside(spot["x"], spot["y"]))

    def _things(self, spot):
        row = self.plan["things"][spot["n"]]
        name, lit = row["what"], self.dark or self.plan["space"] == "cave"
        many = 3 if name in ("books", "bookshelf", "shelf", "stall", "rock", "boulder", "bricks", "clothes_line", "pot", "vase", "papers", "crates", "barrels", "firewood", "school_desk", "bottles", "broken_column", "crystal", "wall_shelf", "poster", "picture", "sacks", "truck", "bus", "train") else 1
        more = {"w": spot["long"]} if spot.get("long") else {"ajar": True} if name == "door" and "open" in row["because"].lower() else {}
        parts = self.bake((name, spot["n"], spot["k"] % many, spot.get("long")), lambda: props.build(name, row["colour"], row["second"], f"{self.plan['seed']} {name} {spot['k'] % many}", lit, line=.0028 if THINGS[name][3] < 3 else .0045, **more))
        z = spot["z"] + (self.ground_at(spot["x"], spot["y"]) if spot["z"] < .1 and THINGS[name][4] != "w" else 0)
        size = spot["size"] if not spot.get("long") else 1.0
        hangs = THINGS[name][4] == "a"  # the shadow of a lamp or a cable on the ground is only a dark blot
        self.add(name, parts, (spot["x"], spot["y"], z), spot["turn"], size, name, spot.get("wall"), soft=hangs, shadow=not hangs or name == "canopy")
        if name in FRONTS and not spot.get("wall") and spot["z"] < .1:
            self.fronts[name, spot["n"]] = (name, parts, size)
        if name == "train" and lit:
            self.trains.append((spot["y"] - 1.45, spot["z"] + 2.3))
        if name in SHINES and lit:
            x, y, up, power = SHINES[name]
            c, s = math.cos(math.radians(spot["turn"])), math.sin(math.radians(spot["turn"]))
            for along in ((-.3, .3) if spot.get("long", 0) > 6 else (0,)):
                x_ = x + along * spot.get("long", 0) / size
                self.lamps.append((spot["x"] + (x_ * c - y * s) * size, spot["y"] + (x_ * s + y * c) * size, z + up * size, power * size ** 1.5))

    def _own(self, spot):
        row, made = self.plan["own"][spot["n"]], self.plan.get("made") or []
        if spot["n"] >= len(made):
            return
        parts = self.bake(("own", spot["n"]), lambda: surroundings.own(made[spot["n"]], row, self.mode))
        z = spot["z"] + (self.ground_at(spot["x"], spot["y"]) if spot["z"] < .1 else 0)
        self.add(row["name"], parts, (spot["x"], spot["y"], z), spot["turn"], spot["size"], "own", spot.get("wall"))

    def _plants(self, spot):
        plan = dict(self.plan["plants"][spot["n"]])
        far = spot.get("far") or math.hypot(spot["x"], spot["y"]) > 24
        if self.plan["snow"] > .3 and plan["form"] in ("tree", "conifer", "bush"):
            plan["snow"] = self.plan["snow"]
        detail = (.45 if far else 1.0 if plan["height"] > 2 else 1.3) * (1 if self.mode != "final" else 1.25)
        variant = spot["k"] % (3 if plan["height"] > 1 else 4)
        parts = self.bake((plan["name"], spot["n"], variant, far), lambda: plants.grow(plan, zlib.crc32(f"{self.plan['seed']} {plan['name']} {variant}".encode()), detail))
        z = spot["z"] if spot["z"] else self.ground_at(spot["x"], spot["y"])
        if spot.get("pot"):
            clay = self.bake(("clay pot", 0, 0), lambda: _pot())
            self.add("pot", clay, (spot["x"], spot["y"], 0), 0, .8 + .35 * plan["height"], "pot")
            z = .28 * (.8 + .35 * plan["height"])
        if plan["form"] in FRONTS and not spot.get("pot") and not far and plan["height"] < 2.2 and self.plan["floor"] not in layout.HARD:  # one tuft alone on stone only looks lost
            self.fronts[plan["name"], spot["n"]] = (plan["name"], parts, spot["size"])
        self.add(plan["name"], parts, (spot["x"], spot["y"], z), spot["turn"], spot["size"], plan["form"], soft=plan["height"] < 1.2, shadow=not self.outside(spot["x"], spot["y"]))

    def _light_lamps(self):
        """The nearest lamps really shine. Only the place takes their light, so that nobody's face changes from step to step."""
        for n, (x, y, z, power) in enumerate(sorted(self.lamps, key=lambda lamp: math.hypot(lamp[0], lamp[1] - 1.5))[:12]):
            data = bpy.data.lights.new("lamp", "POINT")
            data.energy, data.color, data.use_shadow, data.shadow_soft_size = power, set_paint.LAMP, False, .1
            lamp = bpy.data.objects.new("lamp", data)
            lamp.location = (x, y, z)
            self.where.objects.link(lamp)
            lamp.light_linking.receiver_collection = self.where

    # --- the light on the actors ---

    def glows(self, middle):
        """[(place, reach, None)] of the lamps that shine on somebody who stands here, the nearest first."""
        found = []
        for x, y, z, power in self.lamps:
            found.append((math.dist((x, y, z), middle), (x, y, z), 1.05 * math.sqrt(power / 12)))
        for y, z in self.trains:
            found.append((math.dist((middle[0], y, z), middle), (middle[0], y, z), 1.9))
        return [(at, reach, None) for far, at, reach in sorted(found) if far < 4.5 * reach][:3]

    def source(self, middle, ahead):
        """(the way to the strongest light behind the actors, how much it counts, its colour or None for that of the sky)."""
        best = (.55, self.mood.way, 1.0, None)
        if self.plan["space"] in INDOORS and not self.dark and getattr(self, "windows", None):  # by day a room has its light from the windows
            sides = [side for side, *_ in self.windows]
            side = max(set(sides), key=sides.count)
            best = (1.2, {"left": (-.96, .1, .26), "right": (.96, .1, .26), "back": (.1, .96, .26), "front": (.1, -.96, .26)}.get(side, self.mood.way), 1.5, None)
        for at, reach, _ in self.glows(middle):
            way = np.array(at) - middle
            far = max(.3, float(np.linalg.norm(way)))
            strong = (1.5 if self.dark else .5) * reach / far * (1.0 if float(way @ ahead) > -.3 * far else .5)
            if strong > best[0]:
                best = (strong, way / far, min(1.25, .7 + .3 * strong), self.light.lamp)
        return best[1:]

    # --- what the camera asks ---

    def _tree(self, things):
        points, faces, first = [], [], 0
        for thing in things:
            mesh, turn = thing.data, np.array(thing.matrix_basis)
            spots = np.empty(len(mesh.vertices) * 3, np.float32)
            mesh.vertices.foreach_get("co", spots)
            points.append(spots.reshape(-1, 3) @ turn[:3, :3].T + turn[:3, 3])
            faces += [[i + first for i in face.vertices] for face in mesh.polygons]
            first += len(mesh.vertices)
        return BVHTree.FromPolygons(np.concatenate(points).tolist(), faces) if faces else None

    def ray_cast(self, eye, way, far):
        """What a camera cannot look through: walls from inside, and houses. A wall that it stands behind is not in its picture."""
        if self.shell is None:
            return None, None, None, None
        eye, way, gone = Vector(eye), Vector(way), 0.0
        lines = {"front": (1, self.frame["near"]), "back": (1, self.frame["far"]), "left": (0, self.frame["left"]), "right": (0, self.frame["right"])}
        away = [line for side, line in lines.items() if self._behind_wall(side, np.array([eye]))]  # these are carried away for this camera
        while gone < far:
            at, normal, index, long = self.shell.ray_cast(eye, way, far - gone)
            if at is None:
                return None, None, None, None
            if normal.dot(way) < 0 and not any(abs(at[axis] - line) < .30 for axis, line in away):
                return at, normal, index, gone + long
            gone += long + .002
            eye = at + way * .002
        return None, None, None, None

    def seen(self, eye, way):
        """Whether something of the place can be seen in this direction, and not only ground and sky."""
        if self.boxes is None:
            chosen = [item for item in self.items if item.high[2] > .5 and not item.what.startswith("ground")]
            self.boxes = np.array([item.low for item in chosen]).reshape(-1, 3), np.array([item.high for item in chosen]).reshape(-1, 3)
        low, high = self.boxes
        if self.ray_cast(eye, way, 60)[0] is not None:
            return True
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (low - np.asarray(eye)) / np.asarray(way), (high - np.asarray(eye)) / np.asarray(way)
        enter, leave = np.nanmax(np.minimum(a, b), 1), np.nanmin(np.maximum(a, b), 1)
        return bool(np.any((leave > enter) & (leave > 0) & (enter > 1.0) & (enter < 60)))

    # --- one shot ---

    def dress(self, eyes, looks, spots, paths, fov, aspect, seed=0, moon=None, beams=True):
        """Makes room for one shot. moon: (way, degrees) if the actors are only shapes in front of a large moon or sun, which nothing may cover.
        eyes: places of the camera, looks: (right, up, ahead) for each, spots: for each the points of the actors that must be seen,
        paths: where bodies are during the shot (points), fov: degrees. Returns what has been carried away."""
        gone = []
        eyes = np.asarray(eyes, float)
        set_paint.move_disc(self.sky, self.mood, *(moon or ()))
        for item in self.items:
            if item.instead:
                item.show(self._behind_wall(item.instead, eyes) and not (item.wall and self._behind_wall(item.wall, eyes)))
                continue
            if item.fixed:
                for thing in item.things:
                    if item.what == "far":  # low hills below a large moon
                        thing.scale[2] = .34 if moon else 1.0
                    elif thing.name.startswith("beam"):
                        thing.hide_render = moon is not None or not beams
                continue
            away = self._in_the_way(item, eyes, spots, paths) or self._in_front(item, eyes, looks, spots, fov, aspect) or moon is not None and self._covers(item, eyes[len(eyes) // 2], *moon)
            item.show(not away)
            if away:
                gone.append(item.what)
        self._sow(eyes, looks, spots, paths, fov, aspect)
        self._in_the_front(eyes, looks, spots, paths, fov, aspect, random.Random(seed))
        return gone

    @staticmethod
    def _covers(item, eye, way, size):
        """Whether something stands in front of the moon."""
        corners = np.array([(x, y, z) for x in (item.low[0], item.high[0]) for y in (item.low[1], item.high[1]) for z in (item.low[2], item.high[2])]) - eye
        up = np.array((0, 0, 1.0))
        right = np.cross(way, up)
        right /= np.linalg.norm(right)
        deep = corners @ way
        if deep.max() < .5 or item.high[2] < 1.2:
            return False
        safe, wide = np.maximum(deep, .3), math.tan(math.radians(size)) * .92
        x, y = corners @ right / safe, corners @ np.cross(right, way) / safe
        return x.min() < wide and x.max() > -wide and y.min() < wide and y.max() > -.2 * wide

    @staticmethod
    def _flat(points, eye, look, fov, aspect):
        """Points as the camera sees them: (left to right from -1 to 1, up from -1 to 1, metres away)."""
        right, up, ahead = look
        way, tx = np.asarray(points) - eye, math.tan(math.radians(fov) / 2)
        deep = way @ ahead
        safe = np.maximum(deep, .12)
        return (way @ right) / (safe * tx), (way @ up) * aspect / (safe * tx), deep

    def _in_the_front(self, eyes, looks, spots, paths, fov, aspect, rng):
        """A wide picture gets something near the camera, low and at the edge: a bush, a crate, the corner of a desk. It is one of the things of this place."""
        if not self.fronts or self.grass:
            return
        middle = len(eyes) // 2
        _, y, deep = self._flat(spots[middle], eyes[middle], looks[middle], fov, aspect)
        nearest = min(float(self._flat(points, eye, look, fov, aspect)[2].min()) for eye, look, points in zip(eyes, looks, spots))
        if y.max() - y.min() > 1.45 or nearest < 1.9:
            return  # the actors fill the picture
        kinds = sorted(self.fronts.values(), key=lambda kind: kind[0])
        for side in rng.sample((-1, 1), 2):
            for _ in range(26):
                name, parts, size = rng.choice(kinds)
                share, x = rng.uniform(.30, .55) * nearest, side * rng.uniform(.74, 1.02)
                right, up, ahead = looks[middle]
                spot = eyes[middle] + ahead * share + right * (x * share * math.tan(math.radians(fov) / 2))
                item = self.add(name, parts, (float(spot[0]), float(spot[1]), self.ground_at(spot[0], spot[1])), rng.uniform(0, 360), size * rng.uniform(.8, 1.1), "front", shadow=False)
                corners = np.array([(a, b, c) for a in (item.low[0], item.high[0]) for b in (item.low[1], item.high[1]) for c in (item.low[2], item.high[2])])
                good = not self._in_the_way(item, eyes, spots, paths)
                for eye, look in zip(eyes, looks):
                    left, top, far = self._flat(corners, eye, look, fov, aspect)
                    inner = np.abs(np.where(np.sign(left) == side, left, 0)).min()
                    good = good and far.min() > .45 and inner > .42 and top.max() < -.12
                left, top, far = self._flat(corners, eyes[middle], looks[middle], fov, aspect)
                if good and top.max() > -.82 and np.abs(left).min() < .97:
                    self.extra.append(item)
                    return
                self._remove(item)

    def _remove(self, item):
        self.items.remove(item)
        for thing in item.things:
            bpy.data.objects.remove(thing)

    def _in_the_way(self, item, eyes, spots, paths):
        low, high = item.low, item.high
        if item.wall and self._behind_wall(item.wall, eyes):
            return True
        if np.any(np.all((eyes > low - .22) & (eyes < high + .22), 1)):
            return True  # the camera stands in it
        if high[2] > .22 and low[2] < 1.7 and len(paths):  # somebody goes through it
            near = np.all((paths[:, :2] > low[:2] - .16) & (paths[:, :2] < high[:2] + .16) & (paths[:, 2:] < high[2] + .05) & (paths[:, 2:] > low[2] - .1), 1)
            if near.any() and self._touches(item, paths[near]):
                return True
        hidden = total = 0
        for eye, points in zip(eyes, spots):
            ways = points - eye
            with np.errstate(divide="ignore", invalid="ignore"):
                a, b = (low - eye) / ways, (high - eye) / ways
            enter, leave = np.nanmax(np.minimum(a, b), 1), np.nanmin(np.maximum(a, b), 1)
            meets = (leave > np.maximum(enter, 0)) & (enter < .97)
            total += len(points)
            for n in np.flatnonzero(meets):
                if self._stops(item, eye, ways[n]):
                    hidden += 1 if n else 3  # the first point is the face
                    if not n:
                        return True
        return total > 0 and hidden > .12 * total

    def _in_front(self, item, eyes, looks, spots, fov, aspect):
        """Whether it stands large or in the middle between the camera and the actors. At the edge of the picture it may stay, and gives it depth."""
        if item.what in layout.STRINGS and min(np.linalg.norm(np.maximum(np.maximum(item.low - eye, eye - item.high), 0)) for eye in eyes) < 2.6:
            return True  # a cord close to the camera is a thick line through the picture
        if item.what in ("wall", "ceiling", "edge", "house", "far") or max(item.high[:2] - item.low[:2]) > 7:
            return False  # they reach from the camera past the actors, like a train
        tx, middle_ = math.tan(math.radians(fov) / 2), (item.low + item.high) / 2
        corners = np.array([(x, y, z) for x in (item.low[0], item.high[0]) for y in (item.low[1], item.high[1]) for z in (item.low[2], item.high[2])])
        if item.high[2] - item.low[2] > 2.6 * max(item.high[:2] - item.low[:2]):  # only the post counts, and not the arms at its top
            corners[:, :2] = middle_[:2] + (corners[:, :2] - middle_[:2]) * .22
        for eye, (right, up, ahead), points in zip(eyes, looks, spots):
            way = corners - eye
            deep, nearest = way @ ahead, float(((points - eye) @ ahead).min())
            if (middle_ - eye) @ ahead > nearest - .1 or deep.max() < .05:
                continue  # it stands beside or behind the actors, or behind the camera
            deep = np.maximum(deep, .12)
            x, y = (way @ right) / (deep * tx), (way @ up) * aspect / (deep * tx)
            left, high, low, far = x.min(), y.max(), y.min(), x.max()
            wide, tall = min(1, far) - max(-1, left), min(1, high) - max(-1, low)
            if wide <= 0 or tall <= 0:
                continue
            middle = max(0, min(.55, far) - max(-.55, left)) * max(0, min(1, high) - max(-.80, low))
            inner = 0 if left < 0 < far else min(abs(left), abs(far))
            across = high > .15 and low < -.15 and inner < .82  # a post in front of the actors cuts the picture in two
            close = deep.min() < .5 * nearest and high > -.30 and low < .45  # right in front of the camera only what lies low or hangs high is beautiful
            if across or middle > .04 or wide * tall / 4 > (.03 if close and not item.soft else .11):
                return True
        return False

    def _behind_wall(self, side, eyes):
        f = self.frame
        if side == "top":
            return f["high"] is not None and eyes[:, 2].max() > f["high"] - .1
        if side == "front":
            return f["near"] is not None and eyes[:, 1].min() < f["near"] + .1
        if side == "back":
            return f["far"] is not None and eyes[:, 1].max() > f["far"] - .1
        if side == "left":
            return f["left"] is not None and eyes[:, 0].min() < f["left"] + .1
        return f["right"] is not None and eyes[:, 0].max() > f["right"] - .1

    def _touches(self, item, points):
        """Whether a body really meets the thing, and not only its box: the crown of a tree is above everybody."""
        for thing in item.things:
            back = thing.matrix_basis.inverted()
            for point in points[:: max(1, len(points) // 24)]:
                found, at, *_ = thing.closest_point_on_mesh(back @ Vector(point[:3]), distance=.22 / max(.05, min(thing.scale)))
                if found:
                    return True
        return False

    def _stops(self, item, eye, way):
        for thing in item.things:
            back = thing.matrix_basis.inverted()
            start, end = back @ Vector(eye), back @ Vector(eye + way * .97)
            long = (end - start).length
            if long > 1e-6 and thing.ray_cast(start, (end - start) / long, distance=long)[0]:
                return True
        return False

    def _sow(self, eyes, looks, spots, paths, fov, aspect):
        """Grass and flowers, where the camera of this shot looks. The same blade always stands on the same spot."""
        if self.grass:
            mesh = self.grass.data
            bpy.data.objects.remove(self.grass)
            bpy.data.meshes.remove(mesh)
            self.grass = None
        if not self.carpets:
            return
        a = surroundings.sow(self, eyes, looks, spots, paths, fov, aspect, FULL[self.mode])
        if a is not None:
            self.grass = put("grass", plants.green_mesh("grass", a, self.paints["leaf"]), self.where)
            self.grass.visible_shadow = False

    def undress(self):
        for item in self.extra:
            self._remove(item)
        self.extra = []
        for item in self.items:
            item.show(True)


def _pot():
    kit = Kit(.003)
    kit.add(forms.lathe([(.12, 0), (.17, .26), (.19, .27), (.19, .32), (.165, .32), (.15, .29)], 18), "#b0653f", "gloss", True)
    return kit
