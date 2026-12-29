"""Build the baked geometry without loading the application or native generator."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "aniforge"
sys.path[:0] = [str(root / "blender"), str(root / "shared")]
import bpy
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
paints = scenery.set_paint.paints(scenery.mood_of(setting, setting["sun"]))
mesh = kit.mesh("plate", paints)
assert not mesh.validate() and mesh.attributes.get("tint")
gear = Thing(held, scene.collection)
assert abs(gear.high[2] - .18) < .001 and gear.root.children
details(scene.collection, dict(kind="bridge", set=setting, objects={"gauge": [1, 2, .1]}, models={"gauge": held["forms"]}))
assert bpy.data.objects["gauge"].children and bpy.data.objects["gauge"].location.x == 1
print("SCULTA_OK")
