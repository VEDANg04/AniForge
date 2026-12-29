"""Starts Blender in the background with our fixed script and reads its progress."""

import json
import subprocess
import threading
from pathlib import Path

from ..shared.timing import render_batches

RENDER_SCRIPT = Path(__file__).resolve().parents[1] / "blender" / "render_job.py"
MARK = "ANIFORGE "


class BlenderError(RuntimeError):
    pass


def memory_error(error):
    return any(word in str(error).lower() for word in ("memory", "allocation", "vram"))


def render_movie(blender, folder, job, progress, *, previous=False):
    """Retry only a local memory failure, with the same manifest and quality."""
    manifest = folder / "job.json"
    schedule = manifest.read_bytes()
    movie = folder / "out" / job["mode"] / "film.mp4"
    stamp = movie.stat().st_mtime_ns if movie.exists() else None
    complete = False

    def heard(item):
        nonlocal complete
        complete |= item.get("event") == "film_done"
        progress(item)

    for attempt in range(2):
        if getattr(blender, "stopped", False):
            raise BlenderError("Stopped.")
        if manifest.read_bytes() != schedule:
            raise BlenderError("The job changed. Rebuild it before resuming.")
        try:
            blender.run(folder, on_event=heard)
            if getattr(blender, "stopped", False):
                raise BlenderError("Stopped.")
            if manifest.read_bytes() != schedule:
                raise BlenderError("The job changed during rendering. Rebuild the job before resuming.")
            if not complete or not movie.is_file() or not movie.stat().st_size or movie.stat().st_mtime_ns == stamp:
                raise ValueError("No complete movie was produced. Resume the render.")
            return
        except BlenderError as error:
            if getattr(blender, "stopped", False) or str(error) == "Stopped.":
                raise BlenderError("Stopped. Finished frames and the previous final are kept.") from error
            if not attempt and not complete and memory_error(error):
                progress(dict(event="retry", message="Restarting Blender once at the same quality"))
                continue
            saved = " The previous final is still available." if previous else ""
            raise BlenderError(f"{error}\nFinished frames are kept. Retry to resume.{saved}") from error


def command(blender, script, *arguments):
    """Always a list, never a shell string. Scripts inside opened files stay disabled."""
    return [str(blender), "--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
            "--python", str(script), "--", *map(str, arguments)]


class Blender:
    def __init__(self, blender, script=RENDER_SCRIPT):
        self.blender, self.script = Path(blender), Path(script)
        self._process, self._stopped = None, threading.Event()

    def run(self, *arguments, on_event=lambda event: None):
        """Blocks until Blender ends, so call it from a worker thread. Raises BlenderError with a clear reason."""
        self.check_stop()
        if not self.blender.is_file():
            raise BlenderError(f"Blender was not found at {self.blender}. Choose it in Settings.")
        if not self.script.is_file():
            raise BlenderError("The renderer (aniforge/blender/render_job.py) is missing from this copy of AniForge. Download the complete program again.")
        count = 1
        if self.script == RENDER_SCRIPT and len(arguments) == 1:
            manifest = Path(arguments[0]) / "job.json"
            try:
                contents = manifest.read_bytes()
                count = len(render_batches(json.loads(contents)))
            except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
                raise BlenderError(f"Could not read the render schedule from {manifest}. Rebuild the job.") from exc
        if count == 1:
            return self._run(arguments, on_event)
        for index in range(count):
            if self._stopped.is_set():
                raise BlenderError("Stopped.")
            try:
                if index and manifest.read_bytes() != contents:
                    raise BlenderError("The job changed between batches. Rebuild it before continuing.")
            except OSError as exc:
                raise BlenderError("The render schedule is no longer available.") from exc
            self._run(("--batch", index, *arguments), on_event)

    @property
    def stopped(self):
        return self._stopped.is_set()

    def check_stop(self):
        # A launcher belongs to a single worker job, including preparation and retries.
        if self._stopped.is_set():
            raise BlenderError("Stopped.")

    def _run(self, arguments, on_event):
        self.check_stop()
        self._process = subprocess.Popen(command(self.blender, self.script, *arguments), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        reason, recent = None, []
        with self._process as process:
            if self._stopped.is_set():
                process.terminate()
            for line in process.stdout:
                recent = [*recent[-19:], line.rstrip()]
                if not line.startswith(MARK):
                    continue
                try:
                    event = json.loads(line[len(MARK):])
                except ValueError:
                    continue
                if event.get("event") == "error":
                    reason = event.get("message")
                on_event(event)
        if self._stopped.is_set():
            raise BlenderError("Stopped.")
        if process.returncode or reason:
            raise BlenderError(reason or f"Blender stopped with code {process.returncode}. Its last lines were:\n" + "\n".join(recent))

    def stop(self):
        self._stopped.set()
        if self._process and self._process.poll() is None:
            self._process.terminate()
