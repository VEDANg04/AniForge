"""Reproducible private Blender samples. Run from the app root with python -m tools.cast_review."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from threading import Event, Thread

from PySide6.QtGui import QGuiApplication

from aniforge import config
from aniforge.app import direction
from aniforge.app.blender import Blender
from aniforge.app.captions import draw_captions
from aniforge.shared.formats import voice_seconds
from aniforge.shared.job import build_job, digest
from aniforge.voice.mouth import mouth_track

CASES = {
    "hero": (
        "Ren",
        "male swordsman in a red coat",
        "turns and recognizes a friend",
        'smiles and says "Hello"',
    ),
    "robot": ("Piko", "mechanical cat companion with pointed ears", "waves", "turns"),
    "rex": ("Ember", "T. rex dinosaur with tiny forearms and a long tail", "runs", "turns"),
    "ring": ("Sora", "a floating open ring of separate raindrops", "scatters", "regroups"),
    "pot": ("Koru", "a walking teapot with a hinged lid", "walks", "recoils"),
}


def sample(tag, variation):
    name, description, first, last = CASES[tag]
    data = direction.interview(f"{name} {first}. {name} {last}.", ["en-IN"], "jewel")
    data.update(
        delegated=True,
        variation=variation,
        answers=dict(
            cast=name, design=description, place="Hill shrine", feeling="wonder", ending=f"{name} {last}"
        ),
    )
    plan = direction.plan(data)
    for shot in plan["shots"]:
        shot["frames"] = 24
    return plan


def measure_gpu(stop, samples):
    # Device-wide samples, including desktop use. Optional on machines without NVIDIA drivers.
    exe = shutil.which("nvidia-smi")
    while exe and not stop.wait(0.7):
        try:
            output = subprocess.check_output(
                [exe, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            samples.append(int(output.splitlines()[0]))
        except (ValueError, OSError, IndexError, subprocess.SubprocessError):
            return


def render(root, plan, voice=None):
    root.mkdir(parents=True, exist_ok=False)
    if voice and plan["shots"][-1]["dialogue"]:
        shot = plan["shots"][-1]
        seconds = voice_seconds(voice, shot["id"])
        if seconds > 1:
            raise ValueError("Choose a local reading of Hello under one second.")
        shot["voice"] = dict(
            digest=digest(voice.read_bytes()), actor=shot["focus_on"], frame=0, seconds=seconds
        )
    config.write_json(root / "plan.json", plan)
    project, notes = direction.compile_cut(plan)
    for line in project["lines"]:
        take = line["takes"][0]
        (root / "audio").mkdir(exist_ok=True)
        shutil.copyfile(voice, root / take["file"])
        config.write_json(root / take["mouth"], mouth_track(voice, line["text"]))
    config.write_json(root / "project.json", project)
    job = build_job(root, root / "job", mode="final", directions=notes)
    assert job["resolution"] == [1920, 1080] and job["fps"] == 24
    draw_captions(job, root / "job")
    stop, samples = Event(), []
    monitor = Thread(target=measure_gpu, args=(stop, samples), daemon=True)
    start = time.monotonic()
    monitor.start()
    try:
        Blender(config.settings()["blender"]).run(root / "job")
        assert (root / "job/out/final/film.mp4").stat().st_size > 0
    finally:
        stop.set()
        monitor.join()
        stats = dict(seconds=round(time.monotonic() - start, 2), peak_device_mib=max(samples, default=None))
        config.write_json(root / "metrics.json", stats)
        print(root, stats, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New sample folder. Each case must be absent.")
    parser.add_argument("--variation", type=int, default=0)
    parser.add_argument("--voice", type=Path, help="Optional short local 16-bit WAV saying Hello.")
    parser.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    parser.add_argument("--recolour", type=Path, help="Reopen a saved hero plan and change only the coat.")
    options = parser.parse_args()
    if os.name == "nt":
        os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))
    _app = QGuiApplication(["review", "-platform", "offscreen"])
    if options.recolour:
        plan = json.loads(options.recolour.read_text(encoding="utf8"))
        plan["cast"][0]["source"]["parts"]["outfit_colour"] = "#1e5884"
        render(options.output / "hero", plan, options.voice)
    else:
        for tag in options.cases:
            render(options.output / tag, sample(tag, options.variation), options.voice)


if __name__ == "__main__":
    main()
