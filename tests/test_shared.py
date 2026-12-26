import copy
import filecmp
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from aniforge.shared import formats
from aniforge.shared.job import JobError, build_job, load_project

SHARED = Path(formats.__file__).parent
FILM = load_project(SHARED / "last_gate")


def problems(change):
    project = copy.deepcopy(FILM)
    change(project)
    return "\n".join(formats.check_project(project))


def test_film_draft_matches_the_spec():
    assert formats.check_project(FILM) == []
    assert len(FILM["shots"]) == 15 and len(FILM["lines"]) == 8
    assert sum(map(formats.shot_frames, FILM["shots"])) == 1080


def test_catalogue_ids_agree_with_each_other():
    c = formats.CATALOGUE
    assert len(c["moves"]) == 28 and len(c["directions"]) == 8
    for d in c["directions"].values():
        assert d["camera"] in c["cameras"] and set(d["effects"]) <= set(c["effects"])
    for m in c["moves"].values():
        assert m["kind"] != "attack" or c["moves"][m["reaction"]]["kind"] == "reaction"


@pytest.mark.parametrize("change, expected", [
    (lambda p: p["shots"][0].update(camera="drone"), "not in the catalogue"),
    (lambda p: p["shots"][0].update(seconds=9), "length must be"),
    (lambda p: p["shots"][0].update(seconds=float("nan")), "length must be"),
    (lambda p: p["shots"][0].update(seconds=True), "length must be"),
    (lambda p: p["shots"][0].update(id="../evil"), "Shot ID"),
    (lambda p: p["shots"][1].update(id="shot_01"), "used twice"),
    (lambda p: p["shots"][1].update(line=None), "used 0 times"),
    (lambda p: p["shots"][0].update(line="line_01"), "used 2 times"),
    (lambda p: p["shots"][0].update(line="line_99"), "does not exist"),
    (lambda p: p["shots"][0].update(script="import os"), "unknown field"),
    (lambda p: p["shots"][0].update(effects=["lasers"]), "not in the catalogue"),
    (lambda p: p["shots"][5]["actions"][1].update(target=None), "needs a target"),
    (lambda p: p["shots"][5]["actions"][1].update(target="tara"), "must be the other character"),
    (lambda p: p["shots"][5]["actions"][1].update(start=2.5), "start must be"),
    (lambda p: p["shots"][5]["actions"][1].update(move=["punch_jab"]), "not in the catalogue"),
    (lambda p: p.update(max_seconds=30), "The limit is 30"),
    (lambda p: p.update(characters=[]), "at least one character"),
    (lambda p: p["characters"][0]["source"]["parts"].update(height=3), "height must be"),
    (lambda p: p["characters"][0].update(source={"type": "vrm", "file": "../x.vrm", "licence_confirmed": True}), "inside the project"),
    (lambda p: p["characters"][0].update(source={"type": "vrm", "file": "x.blend", "licence_confirmed": True}), ".vrm"),
    (lambda p: p["characters"][0].update(source={"type": "vrm", "file": "x.vrm"}), "licence"),
    (lambda p: p["lines"][0].update(text="  "), "no words"),
])
def test_bad_projects_are_refused(change, expected):
    assert expected in problems(change)


def test_an_attack_that_lands_after_the_shot_is_refused(monkeypatch):
    monkeypatch.setitem(formats.CATALOGUE["moves"], "punch_jab", {**formats.CATALOGUE["moves"]["punch_jab"], "contact": 2.0})
    assert "after the shot has ended" in "\n".join(formats.check_project(FILM))


def sample(tmp_path):
    shutil.copytree(SHARED / "sample_project", tmp_path / "project")
    return tmp_path / "project", tmp_path / "job"


def edit(folder, change):
    project = load_project(folder)
    change(project)
    (folder / "project.json").write_text(json.dumps(project), encoding="utf-8")


def keys(job):
    return {shot["id"]: shot["key"] for shot in job["shots"]}


def test_committed_sample_job_is_up_to_date(tmp_path):
    build_job(SHARED / "sample_project", tmp_path / "job", "preview")
    names = [str(p.relative_to(SHARED / "sample_job")) for p in (SHARED / "sample_job").rglob("*") if p.is_file()]
    assert sorted(names) == sorted(str(p.relative_to(tmp_path / "job")) for p in (tmp_path / "job").rglob("*") if p.is_file())
    assert filecmp.cmpfiles(SHARED / "sample_job", tmp_path / "job", names, shallow=False)[0] == names


def test_renderer_revision_separates_caches_without_removing_previous_frames(tmp_path, monkeypatch):
    from aniforge.app.store import Store
    from aniforge.shared import job as jobs

    folder, job = sample(tmp_path)
    project = load_project(folder)
    before = keys(build_job(folder, job, "final"))
    shot = next(iter(before))
    mark = Store._mark(project, shot)
    previous = job / "out" / "final" / f"{shot}-{before[shot][:10]}" / "0001.png"
    previous.parent.mkdir(parents=True)
    previous.write_bytes(b"approved frame")
    monkeypatch.setattr(jobs, "RENDER_VERSION", jobs.RENDER_VERSION + 1)
    after = keys(build_job(folder, job, "final"))
    assert all(after[key] != value for key, value in before.items())
    assert Store._mark(project, shot) != mark
    assert previous.read_bytes() == b"approved frame"


def test_a_style_changes_every_shot_and_no_style_is_the_first_look(tmp_path):
    folder, _ = sample(tmp_path)
    made = {}
    for style in ("cel", None, "manga"):
        edit(folder, lambda p: p.update(style=style) if style else p.pop("style"))
        made[style] = build_job(folder, tmp_path / "styled", "preview")
    assert made[None] == made["cel"] and made["manga"]["style"] == "manga"
    assert not set(keys(made["manga"]).values()) & set(keys(made["cel"]).values())
    assert "Style: 'oil painting'" in problems(lambda p: p.update(style="oil painting"))


def test_shot_look_overrides_project_in_renderer_and_freshness_check(tmp_path):
    from aniforge.app.store import Store

    folder, job = sample(tmp_path)
    edit(folder, lambda p: p["shots"][0].update(look="waterlight", effects=["rain"]))
    before = load_project(folder)
    first, second = (s["id"] for s in before["shots"][:2])
    original = keys(build_job(folder, job))
    edit(folder, lambda p: p.update(style="jewel"))
    after = load_project(folder)
    changed = keys(build_job(folder, job))
    assert original[first] == changed[first] and original[second] != changed[second]
    assert Store._mark(before, first) == Store._mark(after, first)
    assert Store._mark(before, second) != Store._mark(after, second)
    edit(folder, lambda p: p["shots"][0].update(cinematic=False))
    flat = keys(build_job(folder, job))
    assert flat[first] != changed[first] and flat[second] == changed[second]


def test_changing_one_line_changes_only_its_own_shot(tmp_path):
    folder, job = sample(tmp_path)
    before = keys(build_job(folder, job))
    edit(folder, lambda p: p["lines"][1].update(direction="whisper"))
    after = keys(build_job(folder, job))
    assert [s for s in before if before[s] != after[s]] == ["shot_05"]


def test_new_mouth_changes_the_key_but_a_caption_does_not(tmp_path):
    folder, job = sample(tmp_path)
    before = keys(build_job(folder, job))
    edit(folder, lambda p: p["lines"][0].update(text="नहीं!"))
    assert keys(build_job(folder, job)) == before
    (folder / "mouth/line_02_test_tone.json").write_text('{"fps": 24, "shapes": {}}')
    assert keys(build_job(folder, job))["shot_03"] != before["shot_03"]


def test_longer_shot_leaves_later_shots_alone(tmp_path):
    folder, job = sample(tmp_path)
    before = keys(build_job(folder, job))
    edit(folder, lambda p: p["shots"][0].update(seconds=4.0))
    built = build_job(folder, job)
    assert [s for s in before if before[s] != keys(built)[s]] == ["shot_03"]
    assert built["shots"][1]["first_frame"] == 96


def test_finished_shots_survive_a_rebuild(tmp_path):
    folder, job = sample(tmp_path)
    build_job(folder, job)
    (job / "out").mkdir()
    (job / "out/keep.txt").write_text("x")
    build_job(folder, job)
    assert (job / "out/keep.txt").exists()


def test_speech_is_never_cut_off(tmp_path):
    folder, job = sample(tmp_path)
    edit(folder, lambda p: p["shots"][0].update(seconds=1.5))
    with pytest.raises(JobError, match="too short"):
        build_job(folder, job)


def test_speech_uses_rounded_start_and_shot_frames_and_includes_the_last_sample():
    shot = {"id": "s", "line": "l", "line_start": .23, "seconds": 2.02}
    take = {"id": "v", "seconds": 1.75}
    project = {"shots": [shot], "lines": [{"id": "l", "takes": [take], "take": "v"}]}
    assert not formats.check_speech_fits(project)  # 6 frames of lead, 42 of speech
    take["seconds"] += 1 / 48000
    assert formats.check_speech_fits(project) == [("s", "l", 49 / 24)]
    shot["seconds"] = 2.03
    assert not formats.check_speech_fits(project)


def test_a_path_out_of_the_project_is_refused(tmp_path):
    folder, job = sample(tmp_path)
    (tmp_path / "secret.wav").write_bytes(b"x")
    edit(folder, lambda p: p["lines"][0]["takes"][0].update(file="../secret.wav"))
    with pytest.raises(JobError, match="unsafe"):
        build_job(folder, job)
    edit(folder, lambda p: p["lines"][0]["takes"][0].update(file="audio/link.wav"))
    try:
        (folder / "audio/link.wav").symlink_to(tmp_path / "secret.wav")
    except OSError:
        pytest.skip("Windows makes links only for administrators and in developer mode")
    with pytest.raises(JobError, match="Missing file"):
        build_job(folder, job)


def test_job_can_be_built_without_the_app_packages(tmp_path):
    """The Windows side and Blender's own Python have no PySide6, SDK or numpy need here."""
    code = ("import sys\nfor n in ('numpy','PySide6','sarvamai'): sys.modules[n]=None\n"
            f"from aniforge.shared.job import build_job\nbuild_job({str(SHARED / 'sample_project')!r}, {str(tmp_path / 'j')!r}, 'final', ['shot_05'])")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=SHARED.parents[1])
    assert json.loads((tmp_path / "j/job.json").read_text(encoding="utf-8"))["render"] == ["shot_05"]
