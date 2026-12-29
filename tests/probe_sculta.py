"""Build the baked geometry without loading the application or native generator."""
import json
import sys
from itertools import product
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "aniforge"
sys.path[:0] = [str(root / "blender"), str(root / "shared")]
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from design import blank
from render_job import words_and_moves
from shoot import Shot, Studio
import look
import scenery
import surroundings
from holding import Thing, hand_axes
from performance import details
from world import check_thing
from formats import check_setting

setting, held, sheet = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
assert not check_setting(setting) and not check_thing(held)
scene = bpy.context.scene
look.use_style("cel", scene, setting["art"])
data = setting["place"]
kit = surroundings.own(data["made"][0], data["own"][0])
low, high = kit.limits()
assert abs(high[2] - .24) < .001 and abs(low[2]) < .001
for anchor in ("above", "wall_back", "back"):
    row = dict(data["own"][0], where=anchor, width=.27, depth=.055, height=.21)
    obj = surroundings.own(data["made"][0], row)
    bottom, top = obj.limits()
    assert np.allclose(top-bottom, [.27,.055,.21])
    assert abs(top[2] if anchor == "above" else bottom[2]) < 1e-6
    if anchor == "wall_back":
        assert abs(top[1]) < 1e-6
parts = [*data["made"][0], dict(shape="tube", points=[[0,0,0,2],[0,0,-120,2]], copies=1,
                                 step=[0,0,0], mirror=False, ring=False, paint="metal", colour="#000000")]
row = dict(data["own"][0], width=.28, height=1.7)
fine = surroundings.own(parts, row)
assert fine.count() > surroundings.own(parts, row, "preview").count()
assert np.allclose(np.subtract(*fine.limits()[::-1]), [.28,.06,1.7])
hard = np.ptp(fine.parts[0][0], axis=0)
assert np.isclose(hard[0] / hard[2], 32/24)
fin = dict(shape="plate", points=[[0,-4,7], [0,4,7], [0,0,12]], copies=1, step=[0,0,0],
           ring=False, mirror=False, paint="metal", colour="#805020")
assert np.allclose(np.ptp(surroundings.own([fin], dict(row, width=.03, depth=.08, height=.05)).parts[0][0], axis=0), [.03,.08,.05])
paints = scenery.set_paint.paints(scenery.mood_of(setting, setting["sun"]))
mesh = kit.mesh("plate", paints)
assert not mesh.validate() and mesh.attributes.get("tint")
gear = Thing(held, scene.collection)
assert abs(gear.high[2] - .18) < .001 and gear.root.children
details(scene.collection, dict(kind="bridge", set=setting, objects={"gauge": [1, 2, .1]}, models={"gauge": held["forms"]}))
assert bpy.data.objects["gauge"].children and bpy.data.objects["gauge"].location.x == 1

# A push towards the face must still frame the raised object, both hands on the rim.
design = blank(stance="person", like="human", covering="skin", outfit="jacket", body="woman", size=1.65)
actor = dict(id="a", name="A", source=dict(type="design", design=design))
studio = Studio(dict(mode="still", resolution=[640,360], fps=24, characters=[actor], things=[sheet]), root)
view = dict(show="one", size="half", side="front", height="level", lens="normal", tilt="none", move="push_in")
action = dict(who="a", move="show", target=None, start=.11, how=dict(to="camera", manner="proud", seconds=1.35))
shot = dict(id="show", frames=43, actions=[action], camera="push_in_gentle", view=view, focus=["a"],
            marks={"a": dict(x=0, y=0, yaw=0)}, begins={"a": "stand"}, holds={"a": sheet["id"]},
            effects=[], seed=7, strength=.7, line=None, line_start=.2, mouth=None, direction=None)
take = Shot(studio, shot, words_and_moves())
holder = take.actors["a"].holder
rim = holder.thing
assert not rim.handles
for n in range(shot["frames"]):
    take.frame(n)
    for side, sign in (("left", 1), ("right", -1)):
        assert (holder.grip(side) - rim.matrix @ (rim.second * sign)).length < .01
    for p in product(*zip(rim.low, rim.high)):
        x, y, z = world_to_camera_view(studio.scene, studio.camera, rim.matrix @ Vector(p))
        assert z > 0 and 0 < x < 1 and 0 < y < 1, (n, x, y, z)
take.remove()

admire = dict(action, move="admire", how=dict(to="down", manner="soft", seconds=1.5))
wide = dict(view, size="far", lens="wide", move="drift")
take = Shot(studio, dict(shot, view=wide, actions=[admire]), words_and_moves())
actor = take.actors["a"]
for n in range(shot["frames"]):
    take.frame(n)
    rim = actor.holder.thing
    head = world_to_camera_view(studio.scene, studio.camera, actor.person.head_point())
    top = world_to_camera_view(studio.scene, studio.camera, rim.matrix @ Vector((0, rim.high[1], 0)))
    assert head.y > top.y + .02, (n, head.y, top.y)
    assert studio.camera.location.z < actor.person.head_point().z, "A chest hidden by a held rim should not force an overhead shot."
take.remove()

# A pair of transverse handles calls for an opposed thumb. Keep the same
# take across the cut, then lower the prop while easing around the actor.
bars = dict(shape="box", finish="metal", colour="#805020", points=[[-24, 0, 0], [3, 1.6, 1.6]],
            copies=2, step=[48, 0, 0], triangles=[])
studio.things[sheet["id"]] = dict(sheet, forms=sheet["forms"] + [bars], second=[24, 0, 0])
stay = dict(action, move="stay", start=1.9, how=dict(seconds=1.1))
joined = dict(shot, actions=[action, stay], take=dict(first=0, frames=103))
take = Shot(studio, joined, words_and_moves())
take.frame(42)
last = take.actors["a"].holder.thing.matrix.translation.copy()
front = take.look.path[1][-1]
eye = take.look.path[0][-1].copy()
take.remove()
quarter = dict(view, side="quarter", move="orbit")
before = dict(view=view, first=0, frames=43)
take = Shot(studio, dict(joined, frames=60, view=quarter, take=dict(first=43, frames=103, from_front=before)), words_and_moves())
actor = take.actors["a"]
rim = actor.holder.thing
assert rim.handles
turns = take.look.path[1]
assert abs(turns[0] - front) < .1 and abs(turns[-1] - front) >= 30
assert np.linalg.norm(take.look.path[0][0] - eye) < .01
assert np.max(np.abs(np.diff(turns))) < 1.5 and np.max(np.abs(np.diff(turns, n=2))) < .15
for n in range(60):
    take.frame(n)
    here = rim.matrix.translation.copy()
    assert (here - last).length < (.01 if n == 0 else .09), (n, here, last)
    last = here
    for side, sign in (("left", 1), ("right", -1)):
        assert (actor.holder.grip(side) - rim.matrix @ (rim.second * sign)).length < .001
        # The thumb stays opposite the fingertips as the wrist rolls.
        along, _, palm = hand_axes(actor.person, side)
        grip = actor.holder.grip(side)
        arm = actor.person.point(side + "Hand") - actor.person.point(side + "LowerArm")
        assert arm.angle(along) < np.radians(50), (n, side, np.degrees(arm.angle(along)))
        assert (actor.person.point(side + "ThumbIntermediate") - grip).dot(along) < -.023
        assert (actor.person.point(side + "ThumbDistal") - grip).dot(palm) > .020
        assert len(set(actor.person.curls[side].values())) == 5
    for p in product(*zip(rim.low, rim.high)):
        x, y, z = world_to_camera_view(studio.scene, studio.camera, rim.matrix @ Vector(p))
        assert z > 0 and 0 < x < 1 and 0 < y < 1, (n, x, y, z)
take.remove()
print("SCULTA_OK")
