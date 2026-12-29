"""No network. The real CLI tests run when the optional local release is present."""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Event

import numpy as np
import pytest

from aniforge import sculta
from aniforge.app.direction import compile_cut
from aniforge.config import write_json
from aniforge.sarvam import choreographer, director, set_designer
from aniforge.sarvam.client import UncertainCharge
from aniforge.shared import formats, layout, place, world
from aniforge.shared.design import blank
from aniforge.shared.job import build_job, design_inputs
from test_choreographer import Fake, _in_blender, SCENE, STORY
from test_local_director import start, reopen
from test_place import answer, FORMS, OWN

native = pytest.mark.skipif(not sculta.PROGRAM.is_file(), reason="Install Sculta 0.6.0 for native tests")
ORDER = dict(id="own_sundial", name="Brass tide dial", look="An open rim with a gear", because="tide dial", hold="palm")
GEAR = dict(shape="gear", points=[[0, 0, 9], [9, 1, 16]], colour="#e5aa44")
PANEL = dict(shape="panel", points=[[0, 0, 12], [16, 3, 12], [-8, 0, 3], [8, 0, 3]])
SET = dict(OWN, name="Tide gauge", look="A plate with two openings", width=.32, height=.24, depth=.06)
PLATE = {**FORMS["forms"][0], **PANEL}
FRAME = dict(shape="frame", points=[[2, 3, 4], [16, 1, 21], [14, 0, 19]])
RIM = dict(shape="ring", points=[[0, 0, 10], [9, 2, 6.5]])
ANSWER = dict(two_hands=False, second=[0, 0, 0], end=[0, 0, 18],
              forms=[dict(GEAR, finish="metal", copies=1, step=[0, 0, 0], triangles=[])])


@native
def test_matched_trim_recovers_two_bores_without_filling_them():
    panel = dict(PLATE, points=[[0,0,12], [7,1,12], [-1,0,-6,4], [1,0,-6,4], [-1,0,6,4], [1,0,6,4]])
    backing = dict(panel, shape="box", points=panel["points"][:2])
    trim = [dict(PLATE, shape="ring", points=[[0,0,z], [4,1,3]]) for z in (6,18)]
    source = [backing, panel, *trim]
    before = deepcopy(source)
    # Missing or ambiguous trim must not silently change a malformed design.
    for invalid in (source[:-1], [*source, trim[0]]):
        with pytest.raises(ValueError):
            sculta.bake(sculta.set_parts(invalid))
    api = Fake(own={"forms":source})
    forms = set_designer.build_own(api, SET, "Lookout")
    assert source == before and len(api.asked) == 1 and not place.check_forms(forms)
    assert len(forms) == 3 and world.valid_part(forms[0], 4000, holes=2)
    assert all(world.valid_part(rim, 4000, holes=1) for rim in forms[1:])


def test_radial_repeat_and_triangular_fin():
    single = dict(PLATE, shape="tube", points=[[0,-8,7,.4], [0,8,7,.4]])
    array = dict(single, copies=6, ring=True)
    fin = dict(PLATE, shape="plate", points=[[0,-4,7], [0,4,7], [0,0,12]])
    made = sculta.set_parts([single, array, fin])
    assert made == [dict(array, points=[[0,0,7,.4], [0,8,7,.4]]), fin]
    assert not place.check_forms(made)
    assert place.check_forms([dict(fin, points=[*fin["points"][:2], [0,0,7]])])
    assert sculta.set_parts([dict(array, copies=5)]) == [dict(array, copies=5)]
    for untouched in (dict(array, step=[0,0,1]), dict(array, points=[[0,-8,7,.4], [0,"8",7,.4]])):
        assert sculta.set_parts([untouched]) == [untouched]
    assert array["points"][0][1] == -8


def test_named_back_props_keep_the_requested_side_and_sheet_grips_change_cache_keys():
    for side, sign in (("left", -1), ("right", 1)):
        row = dict(SET, where="back", because=f"An instrument at the rear {side}")
        setting = set_designer.settle(answer("roof", things=[], own=[row]), row["because"])
        spot, = [s for s in layout.arrange(layout.whole(setting)) if s["group"] == "own"]
        assert spot["x"] * sign > 0 and spot["y"] > 0
    project = dict(things=[dict(id="own_map", hold="sheet")], shots=[dict(holds={"a":"own_map"})])
    assert design_inputs(project) != design_inputs(dict(project, shots=[{}]))
    assert design_inputs(dict(shots=[dict(actions=[dict(move="catch", how=dict(loose=True))])])) != design_inputs({})


def test_presentation_orbit_cache_depends_on_the_previous_camera(tmp_path):
    board = dict(shape="box", points=[[0, 0, 0], [20, 15, 1]], colour="#996633",
                 finish="cel", copies=1, step=[0, 0, 0], triangles=[])
    sheet = dict(id="own_board", name="Board", because="show the board", hold="sheet",
                 second=[20, 0, 0], end=[-20, 0, 0], forms=[board])
    design = blank(stance="person", like="human", covering="skin")
    actor = dict(id="a", name="Asha", language="en-IN", source=dict(type="design", design=design))
    front = dict(show="one", size="half", side="front", height="level", lens="normal", tilt="none", move="push_in")
    show = dict(who="a", move="show", start=.1, target=None, how=dict(to="camera"))
    first = dict(id="first", seconds=2, actions=[show], camera="push_in_gentle", view=front,
                 marks={"a": dict(x=0, y=0, yaw=0)}, begins={"a": "stand"}, holds={"a": sheet["id"]})
    second = dict(first, id="second", goes_on=0, actions=[dict(show, move="stay", how={})],
                  view=dict(front, side="quarter", move="orbit"), camera="orbit")
    project = dict(formats.new_project(), things=[sheet], characters=[actor], shots=[first, second])

    def orbit():
        write_json(tmp_path / "source/project.json", project)
        return build_job(tmp_path / "source", tmp_path / "job", "still")["shots"][1]

    joined = orbit()
    assert joined["take"]["from_front"] == dict(first=0, frames=48, view=front)
    first["view"] = dict(front, lens="long")
    assert orbit()["key"] != joined["key"]
    first["view"] = dict(front, side="quarter")
    changed = orbit()
    assert "from_front" not in changed["take"] and changed["key"] != joined["key"]


def test_no_program_uses_original_vocabulary(tmp_path, monkeypatch):
    monkeypatch.setattr(sculta, "PROGRAM", tmp_path / "missing")
    api = Fake(own=FORMS)
    assert set_designer.build_own(api, OWN, "Kitchen") == FORMS["forms"]
    choreographer.build_thing(api, ORDER)
    for (_, _, schema), shapes in zip(api.asked, (place.FORMED, world.SHAPES)):
        assert schema["properties"]["forms"]["items"]["properties"]["shape"]["enum"] == list(shapes)


def test_failure_preserves_object_without_another_request(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("sculta", 5)
    monkeypatch.setattr(sculta, "_bake", timeout)
    api = Fake(set=answer(own=[SET]), own={"forms": [PLATE]}, thing=ANSWER)
    setting, notes = set_designer.design(api, "A tide gauge")
    held = choreographer.build_thing(api, ORDER, notes)
    assert setting["place"]["made"][0][0]["shape"] == "box"
    assert held["forms"][0]["shape"] == "ellipsoid"
    assert [k for k, *_ in api.asked] == ["set", "own", "thing"]
    assert len(notes) == 2 and all("simpler solid" in n for n in notes)
    with pytest.raises(ValueError, match="Sculta failed"):
        sculta.build_model([GEAR])


@pytest.mark.parametrize("part", [
    dict(shape="load", points=[[0, 0, 0], [1, 1, 1]]),
    dict(GEAR, points=[[0, 0, 0], [1, 1, 1000000]]),
    dict(GEAR, points=[[0, 0, 0], [1, "2) | load('x')", 16]]),
    dict(GEAR, points=[[0, float("nan"), 0], [1, 1, 16]]),
    dict(PANEL, points=[[0, 0, 0], [2, 2, 2], [0, 3, 1]]),
    dict(GEAR, path="../file"), dict(GEAR, shape="sculta"),
])
def test_no_expressions_paths_or_invalid_geometry_from_input(part, monkeypatch):
    monkeypatch.setattr(sculta, "_bake", lambda *_: pytest.fail("Invoked native code on bad input"))
    with pytest.raises(ValueError):
        sculta.build_model([part])


def test_corrupt_or_incorrect_output_is_rejected(tmp_path):
    path = tmp_path / "part.stl"
    path.write_bytes(b"truncated")
    report = dict(ok=True, boolean_approximate=False, parts=dict(part=dict(watertight=True, consistent_winding=True,
                  genus=0, components=1, degenerate_faces=0, tris=4)))
    with pytest.raises(ValueError, match="openings"):
        sculta._mesh(path, report, 1)
    with pytest.raises(ValueError, match="incomplete"):
        sculta._mesh(path, report, 0)


def test_reject_crossed_outline_overlapping_holes_and_bad_metadata_before_cli(monkeypatch):
    monkeypatch.setattr(sculta, "_bake", lambda *_: pytest.fail("Invalid numeric recipe reached Sculta"))
    for part in [dict(PANEL, points=[*PANEL["points"][:3], [-6,0,4]]),
                 dict(shape="profile", points=[[0,0,0],[0,1,0],[0,0,0],[5,0,5],[5,0,0],[0,0,5]]),
                 dict(GEAR, copies=0), dict(GEAR, step=[0,0,float("nan")]), dict(GEAR, colour="bad")]:
        with pytest.raises(ValueError):
            sculta.build_model([part])


def test_shell_must_be_connected_wound_outward_and_have_expected_holes():
    points = [[0,0,0], [1,0,0], [0,1,0], [0,0,1]]
    faces = [[0,2,1], [0,1,3], [1,2,3], [2,0,3]]
    valid = dict(points=points, triangles=faces)
    assert world.valid_part(valid, 5, 0)
    assert not world.valid_part(valid, 5, 1)
    assert not world.valid_part(dict(valid, triangles=[f[::-1] for f in faces]), 5)
    assert not world.valid_part(dict(valid, points=points[:3]+[[1,1,0]]), 5)
    assert not world.valid_part(dict(valid, points=points[:3]+[points[0]]), 5)


def test_concurrent_cache_reuses_success_and_evicts_without_aliasing():
    cache = sculta.PropCache(1)
    started, release = Event(), Event()
    calls = []
    def slow():
        calls.append(True)
        started.set()
        assert release.wait(5)
        return [42], []
    with ThreadPoolExecutor(2) as pool:
        one = pool.submit(cache.get, "one", slow)
        assert started.wait(5)
        two = pool.submit(cache.get, "one", slow)
        release.set()
        one.result()[0].clear()
        assert two.result()[0] == [42] and len(calls) == 1
    cache.get("two", slow)
    cache.get("one", slow)
    assert len(calls) == 3
    cache.clear()
    with pytest.raises(UncertainCharge):
        cache.get("one", lambda: (_ for _ in ()).throw(UncertainCharge("timeout")))
    assert cache.get("one", slow) == ([42], [])


def test_only_completed_prop_requests_are_reused(monkeypatch):
    api = Fake(own=FORMS)
    api.prop_cache = sculta.PropCache(4)
    one = set_designer.build_own(api, OWN, "Kitchen")
    one[0]["points"].clear()
    assert set_designer.build_own(api, OWN, "Kitchen") == FORMS["forms"]
    set_designer.build_own(api, dict(OWN, height=1.2), "Kitchen")
    set_designer.build_own(api, OWN, "Roof")
    assert len(api.asked) == 3
    def timeout(*args):
        raise subprocess.TimeoutExpired("sculta", 5)
    monkeypatch.setattr(sculta, "_bake", timeout)
    for _ in range(2):
        api.answers["own"] = {"forms": [PLATE]}
        assert set_designer.build_own(api, SET, "Room")[0]["shape"] == "box"
    assert len(api.asked) == 5


@native
@pytest.mark.parametrize("hold", ["body", "sheet", "palm"])
def test_hand_axes_preserve_anchors_and_current_identity(hold):
    part = {**ANSWER["forms"][0], **FRAME, "step": [0,4,1]}
    api = Fake(thing=dict(ANSWER, forms=[part], two_hands=True, second=[16,3,4], end=[18,3,4]))
    api.prop_cache = sculta.PropCache(4)
    order = dict(ORDER, hold=hold, name="Picture frame")
    held = choreographer.build_thing(api, order)
    points = np.array(held["forms"][0]["points"])
    assert np.allclose(np.ptp(points, axis=0), [32,2,42] if hold == "palm" else [32,42,2])
    assert np.allclose((points.min(0)+points.max(0))/2, [2,3,4])
    assert held["forms"][0]["step"] == [0,4,1] and held["second"] == [16,3,4]
    assert not world.check_thing(held)
    held["forms"].clear()
    second = choreographer.build_thing(api, dict(order, id="own_photo", because="new request"))
    assert len(api.asked) == 1 and second["forms"] and second["id"] == "own_photo" and second["because"] == "new request"


@native
def test_native_cache_reuses_local_geometry_and_preserves_openings_on_repair(monkeypatch):
    original, calls = sculta._bake, []
    def bake(expression, holes):
        calls.append(expression)
        if "bevel(" in expression:
            raise sculta._BuildFailed("edge failed")
        return original(expression, holes)
    monkeypatch.setattr(sculta, "_bake", bake)
    a = sculta.build_model([RIM])[0]
    assert 256 < len(a["triangles"]) <= world.PART_TRIANGLES
    a["triangles"][0].clear()
    b = sculta.build_model([dict(RIM, points=[[1,2,3], RIM["points"][1]])])[0]
    assert len(calls) == 1 and world.valid_part(b, 300, 1)
    assert np.allclose(np.array(b["points"]) - a["points"], [1,2,-7])
    notes = []
    made = sculta.bake([PLATE], warnings=notes)
    assert len(calls) == 3 and len(notes) == 1 and world.valid_part(made[0], 300, 2)
    array = sculta.bake([dict(PLATE, **RIM, copies=40, mirror=True, step=[0,5,0])])
    assert not place.check_forms(array) and len(array[0]["triangles"]) == 256
    assert not world.valid_part(dict(points=b["points"]+[[x+30,y,z] for x,y,z in b["points"]],
        triangles=b["triangles"]+[[i+len(b["points"]) for i in face] for face in b["triangles"]]), 300)


@native
def test_unfamiliar_prop_from_script_to_saved_setting_with_seated_glass(tmp_path):
    rim = {**PLATE, **RIM}
    pane = dict(PLATE, shape="wheel", paint="glass", points=[[.1,-1,10],[6.2,.5,0]])
    glint = dict(PLATE, shape="ball", paint="light", points=[[1,-2.8,11],[1,1,1]])
    row = dict(SET, name="Signal magnifier", look="An inset glass magnifier with a brass rim. " * 8)
    api = Fake(story=STORY, set=answer(own=[row]), own={"forms": [rim, pane, glint]})
    api.studio = True
    api.prop_cache = sculta.PropCache(4)
    prompt = SCENE + " A signal magnifier stands here."
    script = director.write_script(api, prompt, 40, ("en-IN","en-IN"),
                                   direct=choreographer.direct, scout=set_designer.design)
    project = director.apply_script(formats.new_project(), script, prompt)
    for person in project["characters"]:
        person["source"] = dict(type="design", design=blank(stance="person", like="human", covering="skin"))
    write_json(tmp_path / "source/project.json", project)
    job = build_job(tmp_path / "source", tmp_path / "job", "still")
    setting = job["setting"]
    assert setting == script["setting"] and len(design_inputs(project)) == 3
    assert not formats.check_setting(setting)
    assert setting["place"]["own"][0]["look"] == row["look"]
    assert sum(name == "own" for name, *_ in api.asked) == 1
    solid, glass, light = setting["place"]["made"][0]
    assert world.valid_part(solid, 4000, 1) and glass["points"][1][0] >= 6.5
    assert glass["points"][0][0] == 0 and light["points"][0][1] > -2.5
    assert pane["points"][1][0] == 6.2
    assert not sculta.assembly_notes([solid,glass,light])
    assert "disconnected" in sculta.assembly_notes([solid,dict(glass, points=[[40,0,0],[6,1,0]])])[0]
    assert "overlapping" in sculta.assembly_notes([solid,solid])[0]
    block = dict(PLATE, shape="box", points=[[0,0,0],[5,5,5]])
    assert "overlap substantially" in sculta.assembly_notes([solid,block,dict(block, points=[[.5,0,0],[5,5,5]])])[0]


@native
def test_saved_design_reuse_is_sensitive_to_dimensions_and_mounting():
    api = Fake(set=answer(own=[SET]), own={"forms": [PLATE]})
    setting, _ = set_designer.design(api, "A workshop with a gauge")
    for changed in (dict(SET, width=.55), dict(SET, where="wall_back")):
        again = Fake(set=answer(own=[changed]), own={"forms": [PLATE]})
        new, notes = set_designer.change(again, setting, "Adjust the gauge", "A workshop")
        assert not notes and new["place"]["own"] == [changed]
        assert [name for name, *_ in again.asked] == ["set", "own"]


def test_fallback_uses_same_local_frame_as_held_mesh(monkeypatch):
    def missing(*_):
        raise OSError("unavailable")
    monkeypatch.setattr(sculta, "_bake", missing)
    part = {**ANSWER["forms"][0], **FRAME}
    notes = []
    made = sculta.bake([part], held=True, front_z=True, warnings=notes)
    assert len(notes) == 1 and made[0]["points"] == [[2,3,4],[16,21,1]]


def test_bad_native_mesh_falls_back_once_for_identical_parts(monkeypatch):
    calls = []
    def broken(*args):
        calls.append(args)
        return dict(shape="sculta", points=[], triangles=[])
    monkeypatch.setattr(sculta, "_bake", broken)
    notes = []
    forms = sculta.bake([PLATE, dict(PLATE, colour="#663300")], warnings=notes)
    assert not place.check_forms(forms) and len(notes) == len(calls) == 1
    assert forms[1]["colour"] == "#663300" and forms[1]["shape"] == "box"


def test_deferred_triangle_budget_and_identifier_checks(monkeypatch):
    tetra = dict(shape="sculta", points=[[0,0,0], [1,0,0], [0,1,0], [0,0,1]],
                 triangles=[[0,2,1], [0,1,3], [1,2,3], [2,0,3]])
    held = {**ANSWER["forms"][0], **tetra}
    assert not world.check_object_forms([held], "gauge")
    assert world.check_models(dict(models={"gauge": [held]}, objects={}))
    mirrored = {**PLATE, **tetra, "mirror": True}
    monkeypatch.setattr(place, "OBJECT_TRIANGLES", 7)
    assert place.check_forms([mirrored])
    monkeypatch.setattr(world, "OBJECT_TRIANGLES", 7)
    assert world.check_object_forms([dict(held, copies=2)], "gauge")


@native
def test_new_set_and_carried_objects_from_numeric_plans(monkeypatch, tmp_path):
    api = Fake(set=answer(own=[SET]), own={"forms": [PLATE]}, thing=ANSWER)
    setting, notes = set_designer.design(api, "A tide gauge")
    held = choreographer.build_thing(api, ORDER, notes)
    assert not notes and not formats.check_setting(setting) and not world.check_thing(held)
    assert "tide_gauge" not in place.THINGS
    panel = setting["place"]["made"][0][0]
    gear = held["forms"][0]
    assert panel["shape"] == gear["shape"] == "sculta"
    assert len(panel["points"]) - len(panel["triangles"]) / 2 == -2  # two through holes
    assert len(gear["points"]) > 100 and gear["finish"] == "metal" and gear["colour"] == GEAR["colour"]
    assert held["end"] == ANSWER["end"] and held["hold"] == ORDER["hold"]
    for _, _, schema in api.asked[1:]:
        assert "gear" in schema["properties"]["forms"]["items"]["properties"]["shape"]["enum"]
    monkeypatch.setattr(sculta, "PROGRAM", tmp_path / "missing")
    same, notes = set_designer.change(Fake(set=answer(own=[SET], wall_colour="#aabbaa")), setting, "change the wall", "A tide gauge")
    assert not notes and same["place"]["made"] == setting["place"]["made"]
    assert not world.check_thing(json.loads(json.dumps(held)))
    gear["triangles"][0][0] = -1
    assert world.check_thing(held)
    panel["triangles"].pop()
    assert formats.check_setting(setting)


@native
def test_local_prop_survives_save_move_and_rebuild(tmp_path, monkeypatch):
    review = start(tmp_path)
    plan = review.prepare()
    first = plan["shots"][0]
    location = plan["places"][first["place"]]
    parts = [GEAR, PANEL, dict(shape="ring", points=[[0, 0, 9], [12, 1, 10]]),
             dict(shape="frame", points=[[0, 0, 12], [16, 2, 12], [14, 0, 10]]),
             dict(shape="profile", points=[[0, 0, 24], [0, 1, 0], [-16, 0, 0], [16, 0, 0], [0, 0, 7]])]
    location["objects"]["gauge"] = [1, 1, 0]
    location["models"] = {"gauge": sculta.build_model(parts)}
    review.revise(plan)
    monkeypatch.setattr(sculta, "PROGRAM", tmp_path / "missing")
    saved = reopen(review).data["plan"]
    assert saved == plan
    def job(draft):
        project, directions = compile_cut(draft)
        write_json(tmp_path / "source/project.json", project)
        return build_job(tmp_path / "source", tmp_path / "job", directions=directions, board=True)
    one = job(saved)["shots"][0]
    assert one["direction_notes"]["world"]["models"] == location["models"]
    moved = deepcopy(saved)
    moved["shots"][0]["local"]["objects"] = {"gauge": [-1, 1, 0]}
    two = job(moved)["shots"][0]
    assert two["key"] != one["key"] and two["direction_notes"]["world"]["models"] == location["models"]
    location["models"]["gauge"][0]["points"][0][1] = float("inf")
    with pytest.raises(ValueError, match="solid mesh"):
        compile_cut(plan)


@native
@pytest.mark.blender
def test_real_blender_builds_both_types_without_executable(tmp_path):
    setting, notes = set_designer.design(Fake(set=answer(own=[SET]), own={"forms": [PLATE]}), "A tide gauge")
    held = choreographer.build_thing(Fake(thing=ANSWER), ORDER, notes)
    rim = dict(ANSWER["forms"][0], shape="ring", points=[[0,0,0], [22,1,19]])
    upright = dict(ANSWER, forms=[rim], second=[21,0,0], end=[-21,0,0], two_hands=True)
    sheet = choreographer.build_thing(Fake(thing=upright), dict(ORDER, hold="sheet"), notes)
    assert not notes
    write_json(tmp_path / "parts.json", [setting, held, sheet])
    done, _ = _in_blender("probe_sculta.py", tmp_path / "parts.json")
    assert done.returncode == 0 and "SCULTA_OK" in done.stdout, done.stdout + done.stderr
