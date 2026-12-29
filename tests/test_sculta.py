"""No network. The real CLI tests run when the optional local release is present."""
import json
import subprocess
from copy import deepcopy

import pytest

from aniforge import sculta
from aniforge.app.direction import compile_cut
from aniforge.config import write_json
from aniforge.sarvam import choreographer, set_designer
from aniforge.shared import formats, place, world
from aniforge.shared.job import build_job
from test_choreographer import Fake, _in_blender
from test_local_director import start, reopen
from test_place import answer, FORMS, OWN

native = pytest.mark.skipif(not sculta.PROGRAM.is_file(), reason="Install Sculta 0.6.0 for native tests")
ORDER = dict(id="own_sundial", name="Brass tide dial", look="An open rim with a gear", because="tide dial", hold="palm")
GEAR = dict(shape="gear", points=[[0, 0, 9], [9, 1, 16]], colour="#e5aa44")
PANEL = dict(shape="panel", points=[[0, 0, 12], [16, 3, 12], [-8, 0, 3], [8, 0, 3]])
SET = dict(OWN, name="Tide gauge", look="A plate with two openings", width=.32, height=.24, depth=.06)
PLATE = {**FORMS["forms"][0], **PANEL}
ANSWER = dict(two_hands=False, second=[0, 0, 0], end=[0, 0, 18],
              forms=[dict(GEAR, finish="metal", copies=1, step=[0, 0, 0], triangles=[])])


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
    assert not notes
    write_json(tmp_path / "parts.json", [setting, held])
    done, _ = _in_blender("probe_sculta.py", tmp_path / "parts.json")
    assert done.returncode == 0 and "SCULTA_OK" in done.stdout, done.stdout + done.stderr
