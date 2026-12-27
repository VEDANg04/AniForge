"""Runs inside the real Blender: the real renderer, but no place is ever good enough for a camera in words. It has to use a simple camera and to say so."""

import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "aniforge" / "blender"), str(ROOT / "aniforge" / "shared")]
sys.dont_write_bytecode = True

import camera  # noqa: E402

camera.USELESS["never"] = (0, "the test does not allow any")
runpy.run_path(str(ROOT / "aniforge" / "blender" / "render_job.py"), run_name="__main__")
