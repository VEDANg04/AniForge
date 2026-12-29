"""Runs inside the real Blender. Builds everything that can fly and sets every word for the light, without drawing:

- every shape with every way to move can be built, is there at some moment, and stays where it belongs,
- a render that was stopped goes on with the same picture,
- every word for the light, the colours and the focus finds the numbers that it has to change, in every style.

    blender --background --python tests/probe_light.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "aniforge" / "blender"), str(ROOT / "aniforge" / "shared")]
sys.dont_write_bytecode = True

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import compat  # noqa: E402
import effect  # noqa: E402
import flying  # noqa: E402
import light as words  # noqa: E402
import lighting  # noqa: E402
import look  # noqa: E402
import paint  # noqa: E402

problems, built = [], 0
LONG, HAND = 2.5, lambda t: np.array([(.4 * np.sin(3 * t), 0, 1.0 + .3 * np.cos(3 * t))])


def spots(swarm):
    points = np.empty(len(swarm.thing.data.vertices) * 3, np.float32)
    swarm.thing.data.vertices.foreach_get("co", points)
    return points.reshape(-1, 3)


def everything_that_flies():
    global built
    look.use_style("cel", bpy.context.scene)
    camera = (Matrix.Translation((0, -5, 1.4)) @ Matrix.Rotation(np.pi / 2, 4, "X"), 45.0, 5.0, 5.0)
    base = {"name": "it", "colour": "#ffb060", "second": "#60a0ff", "because": "a test"}
    for shape in effect.SHAPES:
        for moves in effect.MOVES:
            for at in effect.AT:
                n = built
                row = effect.settle({**base, "shape": shape, "moves": moves, "at": at, "glows": n % 2 == 0, "size": effect.SIZES[n % 4], "amount": effect.AMOUNTS[n % 3], "speed": effect.SPEEDS[n % 3]})
                if effect.check_effects([row]):
                    problems.append(f"{shape} {moves} {at}: {effect.check_effects([row])[0]}")
                more = {"hits": [(.4, Vector((0, 0, .8)))]} if row["at"] == "hit" else {} if row["at"] in effect.AIRY else {"track": HAND}
                swarm = flying.Swarm(row, bpy.context.scene.collection, 7, LONG, start=.2, floor=lambda x, y: np.zeros_like(x), dry=(-2, 2, 1, 4), **more)
                largest, pictures = 0.0, {}
                for t in (0.0, .21, .45, .5, 1.0, 1.7, 2.4):
                    swarm.show(t, camera)
                    points = pictures[t] = spots(swarm)
                    if not np.isfinite(points).all():
                        problems.append(f"{shape} {moves} {at}: points without a place")
                        break
                    if swarm.lamps(t) and not all(np.isfinite(np.concatenate([place, [reach], colour])).all() for place, reach, colour in swarm.lamps(t)):
                        problems.append(f"{shape} {moves} {at}: a lamp without a place")
                    k = max(1, len(points) // max(1, swarm.n))
                    each = points[: len(points) // k * k].reshape(-1, k, 3)
                    largest = max(largest, float(np.ptp(each, axis=1).max()))
                if largest < .004:
                    problems.append(f"{shape} {moves} {at}: is never there")
                if largest > {"puff": 9.0, "ring": 5.0, "bolt": 3.3, "ribbon": 3.2}.get(shape, 2.4):  # banks of mist, and what is huge
                    problems.append(f"{shape} {moves} {at}: {largest:.1f} m large")
                if len(swarm.thing.data.polygons) > 12000:
                    problems.append(f"{shape} {moves} {at}: {len(swarm.thing.data.polygons)} faces")
                swarm.show(1.0, camera)
                if 1.0 in pictures and not np.allclose(spots(swarm), pictures[1.0], atol=1e-5):
                    problems.append(f"{shape} {moves} {at}: another picture after a break")
                data = swarm.thing.data
                bpy.data.objects.remove(swarm.thing)
                bpy.data.meshes.remove(data)
                built += 1
        for material in list(bpy.data.materials):
            bpy.data.materials.remove(material)


def every_word_for_the_light():
    global built
    scene, camera = bpy.context.scene, (np.array((1.0, 0, 0)), np.array((0, 0, 1.0)), np.array((0, 1.0, 0)))
    for style in look.STYLES:
        for group in list(bpy.data.node_groups):
            bpy.data.node_groups.remove(group)
        look.use_style(style, scene, toned=True)
        look.STYLE.update(placed=True, directed=False, lamps=True, keyed=True, glint=(1, .9, .8))
        colour = (.6, .4, .3, 1)
        paint.paint("skin", colour, paint.SKIN_SHADE), paint.paint("cloth", colour), paint.paint("hair", colour, paint.HAIR_SHADE, hair=True), look.toon("toon", colour), look.toon("toon skin", colour, skin=True), look.flat("flat", colour)
        face = look.face_paint("face", colour, colour)
        trees = [bpy.data.node_groups[name] for name in (lighting.PAINT, lighting.SKIN, lighting.DRAWING, lighting.HAIR, *lighting.KEYED)] + [face.node_tree]
        for name, places in lighting.WHERE.items():
            for node, number in places:
                if not any(node in tree.nodes and number < len(tree.nodes[node].inputs) for tree in trees):
                    problems.append(f"{style}: nothing takes the number {name!r}")
        for word in words.FROM:
            for way in ((.5, .3, .8), (-.9, .1, .3), (0, 1, 0)):
                for looks in (None, np.array((0, -1.0, 0)), np.array((.8, .6, 0))):
                    values = lighting.shot_values(lighting.Light(), word, camera, 45, (np.array(way), 1.0), looks, (0, -.5, .8))
                    values |= lighting.lamp_values([((.5, 0, 1), 1.0, (1, .5, .2)), ((-.5, 0, 1), .8, None)], (1, .8, .5), word)
                    missing = set(values) - set(lighting.WHERE)
                    if missing or not all(np.isfinite(np.atleast_1d(value)).all() for value in values.values()):
                        problems.append(f"{style}, {word}: {sorted(missing) or 'a number that is none'}")
                    lighting.set_values(values, [face])
                    for name, value in values.items():  # and it has arrived
                        for node, number in lighting.WHERE.get(name, ()):
                            for tree in trees:
                                if node in tree.nodes:
                                    now = np.atleast_1d(np.array(tree.nodes[node].inputs[number].default_value, float))[:3]
                                    if not np.allclose(now, np.atleast_1d(np.array(value, float))[:3], atol=2e-3):
                                        problems.append(f"{style}, {word}: {name} is {now}, and not {value}")
                    built += 1
        if look.STYLE["toned"]:
            seen = set()
            for tone in words.TONE:
                look.set_tone(scene, tone)
                nodes = compat.finish(scene).nodes
                seen.add((nodes["tone strong"].inputs["Saturation"].default_value, *nodes["tone gain"].inputs[1].default_value, nodes["tone edges"].inputs[1].default_value))
            if len(seen) != len(words.TONE):
                problems.append(f"{style}: two words for the colours do the same")
        for material in list(bpy.data.materials):
            bpy.data.materials.remove(material)


everything_that_flies()
every_word_for_the_light()
for text in problems[:40]:
    print("PROBLEM", text)
print(f"BUILT {built} PROBLEMS {len(problems)}")
sys.exit(bool(problems))
