import json
import shutil
import threading
import time
from pathlib import Path

import pytest

from aniforge import config
from aniforge.app.blender import Blender, BlenderError, command
from aniforge.shared.job import build_job
from aniforge.shared.timing import render_batches

HERE = Path(__file__).parent
SAMPLE = HERE.parent / "aniforge/shared/sample_project"
BLENDER = Path(config.settings()["blender"])
real = pytest.mark.skipif(not BLENDER.is_file(), reason="Blender is not installed")


def test_scripts_stay_disabled_and_nothing_goes_through_a_shell():
    parts = command("/b", "/s.py", "/a folder; rm -rf x")
    assert parts[-1] == "/a folder; rm -rf x" and "--disable-autoexec" in parts and parts.index("--") == len(parts) - 2


def test_missing_pieces_are_explained(tmp_path):
    with pytest.raises(BlenderError, match="Choose it in Settings"):
        Blender(tmp_path / "none").run()
    (tmp_path / "blender").write_text("")
    with pytest.raises(BlenderError, match="missing from this copy"):
        Blender(tmp_path / "blender", tmp_path / "none.py").run()


def hd_job():
    shots = [dict(id=f"s{i}", frames=n, story_time=i, direction_notes={})
             for i,n in enumerate((52, 120, 68, 84, 175, 50))]
    shots[2]["direction_notes"] = {"positions_from": "s1"}
    shots[4]["direction_notes"] = {"rubble_from": ["s3"]}
    return dict(shots=shots[::-1], render=[s["id"] for s in shots], mode="preview", resolution=[1920,1080])


def test_hd_director_batches_preserve_shot_boundaries_selection_and_story_order():
    job = hd_job()
    assert render_batches(job) == [{"s0","s1","s2"}, {"s3"}, {"s4","s5"}]
    assert render_batches(dict(job, render=["s4","s2"])) == [{"s2"}, {"s4"}]
    for changes in (dict(mode="still"), dict(resolution=[640,360])):
        assert render_batches(dict(job, **changes)) == [set(job["render"])]
    del job["shots"][0]["direction_notes"]
    assert render_batches(job) == [set(job["render"])]


@pytest.mark.parametrize("interruption", ["stop", "changed", "failed", None])
def test_batch_runner_keeps_one_manifest_and_honours_stop(tmp_path, monkeypatch, interruption):
    manifest = tmp_path / "job.json"
    manifest.write_text(json.dumps(hd_job()))
    runner = Blender(Path(__file__))
    calls = []

    def launch(args, on_event):
        calls.append(args)
        if interruption == "stop":
            runner.stop()
        elif interruption == "changed":
            manifest.write_text("{}")
        elif interruption == "failed":
            raise BlenderError("Failed.")

    monkeypatch.setattr(runner, "_run", launch)
    if interruption:
        with pytest.raises(BlenderError, match={"stop":"Stopped", "changed":"changed", "failed":"Failed"}[interruption]):
            runner.run(tmp_path)
        assert calls == [("--batch", 0, tmp_path)]
    else:
        runner.run(tmp_path)
        assert calls == [("--batch", i, tmp_path) for i in range(3)]
        assert json.loads(manifest.read_text()) == hd_job()


@real
@pytest.mark.blender
def test_real_blender_reads_a_job_and_renders(tmp_path):
    job = build_job(SAMPLE, tmp_path, "still", ["shot_03", "shot_08"])
    events = []
    Blender(BLENDER, HERE / "probe_render_job.py").run(tmp_path, on_event=events.append)
    assert [e["shot"] for e in events] == ["shot_03", "shot_08"]
    for shot in job["shots"]:
        picture = tmp_path / "out/still" / f"{shot['id']}-{shot['key'][:10]}.png"
        assert picture.exists() == (shot["id"] in job["render"])


@real
@pytest.mark.blender
def test_real_blender_failure_gives_the_reason(tmp_path):
    shutil.copytree(SAMPLE.parent / "sample_job", tmp_path / "job")
    data = json.loads((tmp_path / "job/job.json").read_text(encoding="utf-8")) | {"title": "break"}
    (tmp_path / "job/job.json").write_text(json.dumps(data))
    with pytest.raises(BlenderError, match="asked to fail"):
        Blender(BLENDER, HERE / "probe_render_job.py").run(tmp_path / "job")
    (tmp_path / "bad.py").write_text("raise RuntimeError('boom')")
    with pytest.raises(BlenderError, match="boom"):
        Blender(BLENDER, tmp_path / "bad.py").run(tmp_path)


@real
@pytest.mark.blender
def test_real_blender_can_be_stopped(tmp_path):
    (tmp_path / "slow.py").write_text("import time\nprint('ANIFORGE {\"event\": \"shot\"}', flush=True)\ntime.sleep(60)")
    blender = Blender(BLENDER, tmp_path / "slow.py")
    started = time.time()
    with pytest.raises(BlenderError, match="Stopped"):
        blender.run(on_event=lambda e: threading.Thread(target=blender.stop).start())
    assert time.time() - started < 30

def test_stop_survives_preparation(tmp_path, monkeypatch):
    runner = Blender(Path(__file__))
    runner.stop()
    monkeypatch.setattr(runner, "_run", lambda *args: pytest.fail("started after Stop"))
    with pytest.raises(BlenderError, match="Stopped"):
        runner.run(tmp_path)


@pytest.mark.parametrize("stop,expected", [(False, 2), (True, 1)])
def test_full_quality_restart_can_be_cancelled(tmp_path, monkeypatch, stop, expected):
    from aniforge.app.blender import render_movie
    runner = Blender(Path(__file__))
    calls = []
    manifest = tmp_path / "job.json"
    manifest.write_text('{"mode":"final"}')

    def fail(*args, **kwargs):
        calls.append(manifest.read_bytes())
        raise BlenderError("out of memory")

    monkeypatch.setattr(runner, "run", fail)
    with pytest.raises(BlenderError, match="Stopped" if stop else "Retry to resume"):
        render_movie(runner, tmp_path, {"mode":"final"}, lambda event: runner.stop() if stop else None)
    assert calls == [manifest.read_bytes()] * expected
