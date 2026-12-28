"""Local two-person combat uses the renderer's own clock, including held poses."""
import numpy as np
import pytest

from aniforge.app.direction import changes, compile_cut, identity, interview, plan
from aniforge.shared.formats import CATALOGUE
from aniforge.shared.job import JobError, build_job
from aniforge.config import write_json
from foley import cues
from fracture import Fracture
from moves import GUARD, MOVES, Part, fight, fight_face, fight_pose, flight_height, freeze, sample

REACTIONS = {name: move.get("reaction") for name, move in CATALOGUE["moves"].items()}


def draft(*beats):
    data = interview(". ".join(beats), ["en-IN"], "impact")
    data.update(delegated=True, answers=dict(cast="Kira, Rook", ending=beats[-1]))
    return plan(data)


def test_standalone_fight_needs_no_extra_beats_or_style_prompt():
    data = interview("Kira lands a spinning kick on Rook and the ground splits.", ["en-IN"])
    cut = plan(dict(data, delegated=True))
    assert cut["style"] == "impact"
    assert len(cut["shots"]) == 1
    assert cut["shots"][0]["actions"][0]["move"] == "kick_spin"
    assert compile_cut(cut)[0]["shots"][0]["effects"][-1] == "ground_break"


def test_script_to_job_block_miss_and_landing(tmp_path):
    cut = draft("Rook punches Kira, who blocks", "Kira jabs Rook, but Rook dodges",
                "Kira spin-kicks Rook and the stone floor shatters")
    project, notes = compile_cut(cut)
    write_json(tmp_path / "project.json", project)
    job = build_job(tmp_path, tmp_path / "job", directions=notes, board=True)
    block, dodge, finish = job["shots"]
    assert block["marks"] == dodge["marks"] == finish["marks"]
    assert block["actions"][0]["who"] == identity("Rook")
    assert block["actions"][0]["target"] == identity("Kira")
    assert fight(block, REACTIONS)[0][0]["answer"] == "block"
    assert not fight(dodge, REACTIONS)[0][0]["hit"]
    assert not {"shock_ring", "shake_light", "ground_break"} & set(dodge["effects"])
    assert {"contact_cut", "ground_break"} <= set(finish["effects"])
    blows, falls = fight(finish, REACTIONS)
    assert blows[0]["reaction"] == "thrown_back"
    assert len(falls) == 1
    assert [c.frame for c in cues(finish, REACTIONS) if c.sound == "gravel"] == [45, 50, 58]
    # Starting a shot inside the take changes only the local clock.
    continuation = dict(finish, take=dict(first=42, frames=finish["frames"]), frames=30)
    assert [c.frame for c in cues(continuation, REACTIONS) if c.sound == "gravel"] == [3, 8, 16]
    assert not cues(dict(finish, sfx={"mode":"off"}), REACTIONS)


@pytest.mark.parametrize("text", [
    'Kira says "Rook punches Kira"', "Kira never punches Rook", "Kira punches Kira",
    "Rook dodges a kick from Kira", "Kira kicks the ball to Rook",
])
def test_no_invented_attacks(text):
    first = draft(text)["shots"][0]
    assert not any("target" in a for a in first["actions"])
    assert "contact_cut" not in first["effects"]


def test_no_break_for_block_dodge_or_interrupted_fall():
    finish = draft("Kira lands a final punch on Rook and the ground cracks")["shots"][-1]
    assert finish["actions"][0]["move"] == "final_blow"
    for move, start in (("block", .35), ("dodge", .45), ("guard", 1.48)):
        shot = dict(finish, actions=finish["actions"] + [dict(who=identity("Rook"), move=move, start=start)])
        assert fight(shot, REACTIONS)[1] == []
        assert not [c for c in cues(shot, REACTIONS) if c.sound == "gravel"]


def test_fracture_geometry_is_seekable_and_settles():
    stone = Fracture(72)
    assert len(stone.shades) == len(stone.faces)
    assert min(map(min, stone.faces)) == 0 and max(map(max, stone.faces)) == stone.count-1
    airborne = stone.points(.35)
    assert airborne.shape == (stone.count, 3) and np.isfinite(airborne).all()
    assert airborne[:, 2].max() > 1
    assert np.allclose(stone.points(2), stone.points(4))
    assert np.array_equal(airborne, Fracture(72).points(.35))
    assert not np.allclose(stone.points(0), stone.points(2))


def test_fight_schedules_block_counter_and_evasion_on_body_clock():
    cut = draft("Rook punches Kira, who blocks, then Kira jabs Rook then Rook punches Kira, who dodges")
    shot = compile_cut(cut)[0]["shots"][0]
    blows, falls = fight(dict(shot, frames=cut["shots"][0]["frames"]), REACTIONS)
    assert [b["hit"] for b in blows] == [True, True, False]
    assert [b["reaction"] for b in blows] == [None, "hit_light", None]
    assert blows[1]["time"] > blows[1]["moment"] and not falls
    assert set(shot["begins"].values()) == {"guard"}
    assert shot["view"]["move"] == "orbit" and shot["light"]["focus"] == "deep"
    assert shot["marks"][identity("Kira")]["x"] < 0


def test_unsupported_combos_and_timing_fail_before_render():
    with pytest.raises(ValueError, match="knockdown"):
        draft("Rook sweeps Kira then Kira punches Rook")
    with pytest.raises(ValueError, match="midair"):
        draft("Rook punches Kira in midair then Kira jabs Rook")
    with pytest.raises(ValueError, match="four attacks"):
        draft(" then ".join(["Rook jabs Kira"]*5))
    for seconds in (1, 9):
        with pytest.raises(ValueError, match="duration"):
            draft(f"[{seconds}s] Rook jabs Kira")


def test_held_airborne_contact_and_stagger():
    cut = draft("[3s] Kira punches Rook in midair")
    project, notes = compile_cut(cut)
    assert project["shots"][0]["seconds"] == 3
    assert notes["s01"]["aerial"]
    t = .62
    ages = [freeze(t+i/24, [(t,3/24)])-t for i in range(4)]
    assert all(abs(flight_height(age)-flight_height(0)) < 1e-6 for age in ages)
    assert flight_height(-.44) == flight_height(.44) == 0
    assert .9 < flight_height(0) < .91
    pose = dict(GUARD)
    fight_pose(pose, 0, True, False, True, "lf")
    assert pose["lf"] == GUARD["lf"] and pose["rf"][2] > GUARD["rf"][2]
    pain, guard = dict(blink=0), dict(blink=0)
    fight_face(pain, 0, False, False, 1)
    fight_face(guard, 0, False, True, 1)
    assert pain["face"] == "hurt" and pain["blink"] == 1 and guard["blink"] < .2
    assert pain["compress"] > guard["compress"]
    quiet = dict(blink=0)
    fight_face(quiet, .8, False, False, 1)
    assert quiet == dict(blink=0)
    cut["shots"][0]["frames"] = 24
    with pytest.raises(ValueError, match="takeoff"):
        compile_cut(cut)


def test_aftermath_tracks_location_and_time_including_flashbacks(tmp_path):
    from copy import deepcopy
    cut = draft("Kira spin kicks Rook and the ground cracks", "Rook gets up", "Kira glances away",
                "Kira guards the repaired floor", "Rook looks on")
    first, rise, earlier, repaired, away = cut["shots"]
    earlier["story_time"] = 0
    cut["places"]["elsewhere"] = deepcopy(cut["places"][first["place"]])
    away.update(place="elsewhere", story_time=2)
    cut["shots"] = [rise, earlier, first, repaired, away]

    def keys(plan):
        project, notes = compile_cut(plan)
        assert notes["s02"]["rubble_from"] == ["s01"]
        assert all("rubble_from" not in notes[s] for s in ("s01","s03","s04","s05"))
        write_json(tmp_path / "project.json", project)
        job = build_job(tmp_path, tmp_path / "job", directions=notes, board=True, shots=["s02"])
        assert job["render"] == ["s02"]
        return {s["id"]:s["key"] for s in job["shots"]}

    other = deepcopy(cut)
    other["shots"][2]["marks"][identity("Kira")]["x"] -= .2
    before, after = keys(cut), keys(other)
    assert {k for k in before if before[k] != after[k]} == {"s01", "s02"}
    assert set(changes(cut, other)) == {"s01", "s02"}


def test_full_length_automatic_review_is_offline(tmp_path):
    from tools.duel_review import study
    cut = study()
    project, notes = compile_cut(cut)
    write_json(tmp_path / "project.json", project)
    job = build_job(tmp_path, tmp_path / "job", directions=notes, board=True)
    assert job["frames"] == 45*24 and not project["lines"]
    assert all(s["motion"] and s["board"] for s in job["shots"])
    assert len([a for s in job["shots"] for a in s["actions"] if a.get("target")]) >= 16
    assert notes["s12"]["rubble_from"] == ["s11"] and notes["s08"]["aerial"]
    assert "impact_frame" in job["shots"][10]["effects"]


@pytest.mark.parametrize("alternate", [False, True])
def test_punch_board_clock_cast_and_resolution(tmp_path, alternate):
    from tools.duel_review import knockout
    project, notes = compile_cut(knockout(alternate))
    write_json(tmp_path / "project.json", project)
    def make(**options):
        return build_job(tmp_path, tmp_path/"job", directions=notes, **options)
    low = make(board=True)
    high = make(board=True, hd_board=True)
    assert high["resolution"] == [1920, 1080] and low["resolution"] == [640, 360]
    assert high["mode"] == "preview" and high["frames"] == 120
    assert all(a["key"] != b["key"] and b["board"] for a,b in zip(low["shots"], high["shots"]))
    assert high["shots"][1]["actions"][0]["who"] == identity("Aki" if alternate else "Kira")
    assert notes["s02"]["world"]["kind"] == ("woods" if alternate else "ridge")
    blows, falls = fight(high["shots"][1], REACTIONS)
    assert len(blows) == len(falls) == 1 and blows[0]["reaction"] == "knockdown"
    moment = blows[0]["moment"]
    stop = MOVES["final_blow"]["stop"]/24
    assert falls[0] == pytest.approx(moment + stop + MOVES["knockdown"]["lands"])
    with pytest.raises(JobError, match="preview board"):
        make(hd_board=True)
    with pytest.raises(JobError, match="preview board"):
        make(board=True, hd_board=True, mode="final")


def test_chest_parry_preserves_blocks_and_releases_after_contact():
    for blocked, target in ((True, "chest"), (False, "head"), (True, "guard")):
        pose = dict(GUARD)
        fight_pose(pose, 0., False, blocked, False, "rh", target)
        assert pose == GUARD
    pose = dict(GUARD)
    fight_pose(pose, 0., False, False, False, "rh", "chest")
    assert pose["lh"][2] > .3 and pose["rh"][2] < -.15
    strike = MOVES["final_blow"]
    assert sample("final_blow", strike["contact"])["rh"][1] > .96
    assert sample("final_blow", strike["contact"]+.46)["rh"][1] < .5
    fall = MOVES["knockdown"]
    assert fall["flight"][1] == fall["lands"]
    apex = sample("knockdown", .46)
    assert apex["up"] > .2 and apex["lf"][2] > apex["rf"][2]+.3
    assert sample("knockdown", 1.13)["up"] > sample("knockdown", fall["lands"])["up"]
    pain = dict(blink=0)
    fight_face(pain, fall["lands"], False, False, 1, fall["lands"])
    assert pain["blink"] == 1 and pain["open_hand"] > .7


def test_retargeting_a_strike_rebuilds_the_following_pose_join():
    actor = Part("guard", .9, 2.)
    punch = actor.add("punch_cross", 0.)
    actor.add("punch_jab", .34)
    before = actor.at(.34)["rh"]
    punch["across"] = .16
    joined = actor.at(.34)["rh"]
    assert joined[0] > before[0]+.05
    assert joined == pytest.approx(actor.at(.34, 1)["rh"])


def test_review_reports_crop_occlusion_and_large_residuals():
    from aniforge.app.review_dialog import review_issues
    hit = dict(frame=20, in_frame=True, axial_gap_mm=-1.2, vertical_gap_mm=1.)
    report = dict(strikes=[hit, dict(hit, frame=22, in_frame=False), dict(hit, frame=34, axial_gap_mm=-11),
                           dict(hit, frame=37, occluded=True), dict(hit, frame=42, lateral_gap_mm=-14)])
    assert [item["frame"] for item in review_issues(report)] == [22,34,37,42]


@pytest.mark.blender
@pytest.mark.parametrize("index,targets", [(1, ["chest"]), (9, ["guard", "head"])])
def test_directed_strikes_are_aligned_in_blender(tmp_path, index, targets):
    from pathlib import Path
    from aniforge import config
    from aniforge.app.blender import Blender
    from aniforge.app.review import read
    from aniforge.app.review_dialog import review_issues
    from tools.duel_review import knockout, study
    executable = Path(config.settings()["blender"])
    if not executable.is_file():
        pytest.skip("Blender is not installed")
    project, notes = compile_cut(knockout() if index == 1 else study())
    write_json(tmp_path / "project.json", project)
    folder = tmp_path / "job"
    name = project["shots"][index]["id"]
    job = build_job(tmp_path, folder, directions=notes, board=True, shots=[name])
    Blender(executable).run(folder)
    shot = job["shots"][index]
    out = folder / "out/preview" / (name + "-" + shot["key"][:10])
    checks = read(out / "checks.json")
    assert [hit["target"] for hit in checks["strikes"]] == targets
    for hit in checks["strikes"]:
        if hit["target"] == "chest":
            assert hit["frame"] == 24 and not hit["occluded"]
        assert max(abs(hit[key]) for key in ("axial_gap_mm", "vertical_gap_mm", "lateral_gap_mm")) <= 4
    assert not review_issues(checks)
    assert (out / "take.blend").is_file() and checks["drawings"] == shot["frames"]


@pytest.mark.blender
def test_selected_aftermath_stages_missing_source_and_exports_rig(tmp_path):
    """A second cast and location. No rendered source frames or approval state required."""
    import json
    from pathlib import Path
    from aniforge import config
    from aniforge.app.blender import Blender
    from aniforge.app.direction import designs
    executable = Path(config.settings()["blender"])
    if not executable.is_file():
        pytest.skip("Blender is not installed")
    data = interview("Aki lands a flying kick on Noor and the stone breaks. Noor turns in fear.", ["en-IN"])
    data.update(delegated=True, answers=dict(cast="Aki, Noor", design="male short hair blue; auburn curls oval face yellow",
                                           place="Forest", ending="Noor turns in fear"))
    cut = plan(data)
    project, notes = compile_cut(cut)
    actor = project["characters"][1]
    order = dict(id=actor["id"], source=actor["source"], style=project["style"], approach="drawn",
                 director_wardrobe=designs([actor])[actor["id"]], model_sheet=True)
    write_json(tmp_path / "order.json", order)
    blender = Blender(executable)
    blender.run("--build", tmp_path / "order.json", tmp_path / "views")
    assert (tmp_path / "views/character.blend").is_file()
    assert (tmp_path / "views/resolve.png").is_file()
    write_json(tmp_path / "project.json", project)
    folder = tmp_path / "job"
    job = build_job(tmp_path, folder, directions=notes, board=True, shots=["s02"])
    assert job["shots"][1]["direction_notes"]["rubble_from"] == ["s01"]
    events = []
    blender.run(folder, on_event=events.append)
    out = folder / "out/preview"
    assert not list(out.glob("s01-*"))
    assert [event["shot"] for event in events if event["event"]=="shot_done"] == ["s02"]
    checks = json.loads(next(out.glob("s02-*/checks.json")).read_text())
    assert checks["drawings"] == job["shots"][1]["frames"]
    assert checks["settled_impacts"] == 1
