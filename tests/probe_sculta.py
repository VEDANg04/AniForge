"""Build the baked geometry without loading the application or native generator."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "aniforge"
sys.path[:0] = [str(root / "blender"), str(root / "shared")]
import bpy
import numpy as np
import look
import scenery
import surroundings
from holding import Thing
from performance import details
from world import check_thing
from formats import check_setting

setting, held = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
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
paints = scenery.set_paint.paints(scenery.mood_of(setting, setting["sun"]))
mesh = kit.mesh("plate", paints)
assert not mesh.validate() and mesh.attributes.get("tint")
gear = Thing(held, scene.collection)
assert abs(gear.high[2] - .18) < .001 and gear.root.children
details(scene.collection, dict(kind="bridge", set=setting, objects={"gauge": [1, 2, .1]}, models={"gauge": held["forms"]}))
assert bpy.data.objects["gauge"].children and bpy.data.objects["gauge"].location.x == 1
print("SCULTA_OK")
