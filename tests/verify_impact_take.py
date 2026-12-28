"""Run inside Blender on the generated five-second board, never on a user project."""
import json
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree


folder = Path(sys.argv[-1])
strike, = json.loads((folder / "checks.json").read_text(encoding="utf-8"))["strikes"]
bpy.ops.wm.open_mainfile(filepath=str(folder / "take.blend"), load_ui=False, use_scripts=False)
scene = bpy.context.scene
assert scene.view_layers[0].use_pass_z and scene.camera.data.animation_data
assert scene.frame_end == 90
for name in ("Broken ground", "speed lines", "contact sparks", "impact rays", "flying dust", "flying shock ring"):
    assert len(scene.objects[name].data.shape_keys.key_blocks) == scene.frame_end + 1, name

hand = scene.objects[strike["attacker"] + " right hand"]
body = scene.objects[strike["defender"] + " body"]
widths = []
at = strike["frame"]
nodes = bpy.data.node_groups["AniForge Toon"].nodes
for frame in (at + 2, at, at + 1, at - 1, 62):
    scene.frame_set(frame)
    flash = frame in (at, at + 1)
    assert scene.objects["impact"].hide_render == (not flash)
    assert scene.objects["impact rays"].hide_viewport == (not flash)
    assert nodes["impact"].inputs[0].default_value == float(flash)
    assert nodes["invert"].inputs[0].default_value == float(frame == at + 1)
    assert scene.objects["Broken ground"].hide_render == (frame != 62)
    widths.append(hand.modifiers["outline"].thickness)
assert widths[0] < widths[-1]  # The ink follows the change of lens on the cut to the wide.

# Measure real vertices independently of the rig target. Ink is a flipped
# solidify shell which would report spurious penetration at a tight contact.
for obj in (body, hand):
    obj.modifiers["outline"].show_viewport = False
scene.frame_set(at)
graph = bpy.context.evaluated_depsgraph_get()
torso = body.evaluated_get(graph)
glove = hand.evaluated_get(graph)
surface = BVHTree.FromPolygons([torso.matrix_world @ v.co for v in torso.data.vertices],
                               [p.vertices[:] for p in torso.data.polygons])


def clearance(vertex):
    point = glove.matrix_world @ vertex.co
    nearest, normal, _, distance = surface.find_nearest(point)
    return distance if (point - nearest).dot(normal) >= 0 else -distance


gap = min(map(clearance, glove.data.vertices))
assert -.006 <= gap <= .004, f"Closest finger to torso {gap * 1000:.1f} mm"
