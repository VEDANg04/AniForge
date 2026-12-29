"""Runs inside the real Blender. Builds places from descriptions and asks what a viewer would ask, without drawing:

- every thing, every form of plant and every kind of house can be built, stands on the ground and has the size that place.py promises,
- a place is the same when it is built twice, and stays affordable,
- for a shot everything in front of the actors is carried away, and comes back for the next one,
- grass hides nobody, and grows only where the camera looks.

    blender --background --python tests/probe_place.py -- words | places PLACES.json
    blender --background --python tests/probe_place.py -- paint JOB_DIR
"""

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "aniforge" / "blender"), str(ROOT / "aniforge" / "shared")]
sys.dont_write_bytecode = True

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import buildings  # noqa: E402
import compat  # noqa: E402
import look  # noqa: E402
import place as words  # noqa: E402
import plants  # noqa: E402
import props  # noqa: E402
import scenery  # noqa: E402
import set_paint  # noqa: E402
from framing import axes  # noqa: E402

what, *more = sys.argv[sys.argv.index("--") + 1:]
problems, built = [], 0


def solid(name, mesh, most):
    """A mesh that Blender accepts as it is, with finite points and not too many faces."""
    spots = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", spots)
    if not len(mesh.polygons) or not np.isfinite(spots).all():
        problems.append(f"{name}: empty, or points without a place")
    if len(mesh.polygons) > most:
        problems.append(f"{name}: {len(mesh.polygons)} faces")


def every_word():
    global built
    look.use_style("cel", bpy.context.scene)
    paints = set_paint.paints(set_paint.Mood())
    for name, (_, w, d, h, stands) in words.THINGS.items():
        for lit in (False, True):
            kit = props.build(name, "#b8834e", "#5f6b76", 3, lit)
            low, high = kit.limits()
            size, built = high - low, built + 1
            if name in ("flags", "lanterns", "bulbs", "garlands", "cables", "canopy", "kites", "birds", "planet", "train", "ship", "icicles", "books", "papers", "vase", "pot", "candles", "barrels"):
                pass  # they hang, fly, or are longer or lower than their place needs
            elif size[0] > 1.45 * w + .12 or size[1] > 1.6 * d + .25 or size[2] > 1.25 * h + .25 or size[2] < .5 * h:
                problems.append(f"{name}: is {[round(float(v), 2) for v in size]}, but {w} x {d} x {h} is kept free for it")
            sunk = .5 if name in ("ship", "bricks", "treasure", "waterfall", "snow_heap") else .12
            if stands in ("g", "m", "t") and abs(low[2]) > sunk or stands == "a" and name not in ("kites", "birds", "planet") and high[2] > .55 or stands == "w" and high[1] > .06:
                problems.append(f"{name}: does not stand on the ground, hang from above or lie at the wall: {[round(float(v), 2) for v in (*low, *high)]}")
            solid(name, kit.mesh(name, paints), 26000)
    base = {"height": 2.0, "shape": "round", "leaf": "oval", "leaf_colour": "#4a7a3a", "leaf_second": "#86a850", "stem_colour": "#6b4a33", "flower_colour": "#e05060", "fullness": .7}
    for form in words.FORMS:
        for leaf, flower, shape in zip([*words.LEAVES], [*words.FLOWERS, "none"], [*words.SHAPES, *words.SHAPES]):
            for height in (.1, 2.0, 14.0):
                a = plants.grow({**base, "form": form, "leaf": leaf, "flower": flower, "shape": shape, "height": height, "snow": .5}, 4, .8).arrays()
                built += 1
                high = float(np.ptp(a["points"][:, 2]))
                if not np.isfinite(a["points"]).all() or form not in ("vine", "lily") and not .45 * height < high < 2.1 * height + .1:
                    problems.append(f"{form} of {height} m with {leaf} and {flower}: is {high:.2f} m high")
                if len(a["long"]) > 14000:
                    problems.append(f"{form}: {len(a['long'])} faces")
    house = {"name": "h", "storeys": 2, "width": 7.0, "walls": "plaster", "colour": "#e8d8b8", "trim": "#8a6a4a", "roof": "gable", "roof_colour": "#a8543a", "windows": "square", "extras": []}
    turns = max(map(len, (words.ROOFS, words.WINDOWS, words.WALLS, words.EXTRAS)))
    pick = lambda group, n: list(group)[n % len(group)]
    for n in range(turns):
        for detail in (0, 1, 2):
            kit = buildings.raise_building({**house, "roof": pick(words.ROOFS, n), "windows": pick(words.WINDOWS, n), "walls": pick(words.WALLS, n), "extras": [pick(words.EXTRAS, n), pick(words.EXTRAS, n + 5)], "storeys": 1 + n % 5}, n, detail, .5 * (n % 2))
            low, high = kit.limits()
            built += 1
            if low[2] < -.3 or high[2] < 2.4 or high[2] > 3 * (1 + n % 5) + 21:
                problems.append(f"house {n}: from {low[2]:.1f} to {high[2]:.1f} m")
            solid(f"house {n}", kit.mesh("house", paints), (900, 14000, 30000)[detail] + 9000 * (detail == 0))


def one_place(name, setting):
    """One place with two people in it, from many cameras."""
    global built
    look.use_style("cel", bpy.context.scene, setting["art"], toned=True, painted=setting["place"].get("painted", False))
    where = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(where)
    here = scenery.Place(where, setting)
    again = scenery.Place(bpy.data.collections.new("again"), setting)
    built += 1
    spots = lambda one: [(tuple(np.round(item.low, 3)), tuple(np.round(item.high, 3)), item.what) for item in one.items]
    if spots(here) != spots(again):
        problems.append(f"{name}: is not the same when it is built again")
    faces = sum(len(thing.data.polygons) for thing in where.all_objects if thing.type == "MESH")
    if faces > 900000 or len(here.items) > 900:
        problems.append(f"{name}: {faces} faces, {len(here.items)} things")
    rng, bodies = random.Random(3), np.array([(x, 0, z) for x in (-.8, .8) for z in (1.6, 1.25, .95, .5)])
    ways = np.array([(x, y, z, 0) for x in (-.8, .8) for y in (-.12, .12) for z in (.1, .9, 1.6)])
    for _ in range(7):
        turn, far, eye_z, fov = rng.uniform(-90, 90), rng.uniform(1.6, 7.0), rng.choice([.16, .42, 1.4, 1.6, 4.0]), rng.choice([21, 40, 64, 90])
        eye = np.array([math.sin(math.radians(turn)) * far, -math.cos(math.radians(turn)) * far, eye_z])
        way = np.array([0, 0, 1.0]) - eye
        looks = axes(turn, math.degrees(math.atan2(way[2], math.hypot(way[0], way[1]))))
        here.dress([eye] * 2, [looks] * 2, [bodies] * 2, ways, fov, 16 / 9, 5)
        bpy.context.view_layer.update()
        for spot in bodies[[0, 1, 4, 5]]:
            for item in here.items:
                if item.fixed or item.things[0].hide_render:
                    continue
                if here._stops(item, eye, spot - eye):
                    problems.append(f"{name}: {item.what} stands in front of somebody from {turn:.0f} degrees and {eye_z} m")
        if here.grass:
            mesh = here.grass.data
            points = np.empty(len(mesh.vertices) * 3, np.float32)
            mesh.vertices.foreach_get("co", points)
            points = points.reshape(-1, 3)
            if len(points) > 1200000:
                problems.append(f"{name}: {len(points)} points of grass")
            for spot in bodies[[0, 4]]:  # the faces
                line = spot - eye
                t = np.clip(((points - eye) @ line) / (line @ line), 0, .96)
                near = np.linalg.norm(points - (eye + t[:, None] * line), axis=1) < .05
                if np.count_nonzero(near & (t > .12)) > 6:
                    problems.append(f"{name}: grass in front of a face from {turn:.0f} degrees and {eye_z} m")
    here.undress()
    if any(thing.hide_render for item in here.items if not item.instead for thing in item.things):
        problems.append(f"{name}: something did not come back after the shot")


def paint(folder):
    """Draw one frame in a reused studio and measure the visible actor against the unfiltered render."""
    from render_job import Shot, read_job, save, studio_for, words_and_moves
    job, catalogue = read_job(folder), words_and_moves()
    shot = job["shots"][0]
    studio = studio_for(job, shot, catalogue, folder, None)
    tree = compat.finish(studio.scene)
    raw = next(n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers")
    wash = next(n for n in tree.nodes if n.bl_idname == "CompositorNodeKuwahara")
    output = next(n for n in tree.nodes if n.bl_idname in ("NodeGroupOutput", "CompositorNodeComposite"))
    beams = [o for o in studio.scenery.objects if o.name.startswith("beam")]
    assert beams

    def draw(name, shine=False):
        path = folder / (name + ".png")
        play = Shot(studio, dict(shot, shine=shine), catalogue)
        try:
            play.frame(0)
            assert all(beam.hide_render != shine for beam in beams)
            assert tree.nodes["tone glow"].mute != shine
            save(studio, path)
        finally:
            play.remove()
        image = bpy.data.images.load(str(path))
        pixels = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        return pixels.reshape(-1, 4)[:, :3]

    calm = draw("calm")
    bright = draw("bright", True)
    assert not np.array_equal(calm, bright)
    assert np.array_equal(calm, draw("reset"))
    wash.mute = True
    original = draw("original")
    tree.links.new(raw.outputs[look.SET_MASK], output.inputs[0])
    actor = draw("mask")[:, 0] < .01
    delta = np.abs(calm - original).max(axis=1)
    assert 1000 < actor.sum() < len(actor) // 2
    assert delta[actor].max() < .005 and (delta[~actor] > .01).sum() > 1000
    print("PAINT CHECKED", actor.sum(), "foreground pixels, max change", delta[actor].max())


if what == "words":
    every_word()
elif what == "paint":
    paint(Path(more[0]))
else:
    for name, setting in json.loads(Path(more[0]).read_text(encoding="utf-8")).items():
        one_place(name, setting)
for text in dict.fromkeys(problems):
    print("PROBLEM", text)
print("BUILT", built, "PROBLEMS", len(set(problems)))
