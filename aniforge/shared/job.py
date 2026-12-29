"""Turns a project folder into a job folder: the line between the two laptops.

    python -m aniforge.shared.job PROJECT_DIR JOB_DIR [--mode final] [--shots shot_01 shot_02]

The job folder is complete on its own, so it can be copied to the other laptop.
Rebuilding a job keeps JOB_DIR/out, so finished shots are reused.
CONTRACT.md describes what the renderer must do with it.
"""

import argparse
import ctypes
import os
import hashlib
import json
import shutil
import wave
from pathlib import Path

from . import continuity
from .sfx import SOUND_VERSION
from .timing import staging_sources
from .view import front_to_quarter, presentation
from .cues import reading
from .formats import CATALOGUE, DEFAULT_STYLE, FPS, check_project, chosen_take, full_shot, shot_frames, visible_ids, voice_seconds

MODES = {"still": (640, 360), "preview": (640, 360), "final": (1920, 1080)}
RENDER_VERSION = 22


class JobError(ValueError):
    """The project cannot be rendered yet. The message lists every reason."""


def load_project(folder):
    return json.loads((Path(folder) / "project.json").read_text(encoding="utf-8"))


def design_inputs(project):
    """The app's freshness check and the renderer cache share the same design revision."""
    inputs = [RENDER_VERSION, project.get("setting")]
    shots = project.get("shots", ())
    if any(thing["hold"] == "sheet" for shot in shots for thing in made_for(project, shot)):
        inputs.append("sheet-presentation-2")
    if any(a.get("how", {}).get("loose") for shot in shots for a in shot.get("actions", ())):
        inputs.append("catch-grip-2")
    place = (project.get("setting") or {}).get("place", {})
    if any(f["shape"] == "sculta" for forms in place.get("made", []) for f in forms):
        inputs.append("sculta-fit-3")
    elif place.get("own"):
        inputs.append("custom-placement-2")
    if any((c.get("source") or {}).get("assembly") == "theropod" for c in project.get("characters", [])):
        inputs.append("theropod-stride-2")
    return inputs


def made_for(project, shot):
    """The film's own objects that a shot shows. If one of them changes, the shot is drawn again."""
    held = set(shot.get("holds", {}).values())
    return [one for one in project.get("things", []) if one["id"] in held]


def takes(shots):
    """What is played in one go. A shot that `goes_on` shows the same action as the one before it, from the moment of the cut or a little earlier.

    Returns {shot ID: (frames of the whole action, the frame at which this shot starts, every action in it, original shot ID)}. All shots of one action get
    the same list, so everybody is in the same place on both sides of a cut.
    """
    runs = []
    for shot in shots:
        long = shot_frames(shot)
        if shot.get("goes_on") is None or not runs:
            runs.append({"frames": 0, "parts": [], "actions": []})
        run = runs[-1]
        first = max(0, run["frames"] - round((shot.get("goes_on") or 0) * FPS))
        run["parts"].append((shot["id"], first))
        run["actions"] += [{**a, "start": round(a["start"] + first / FPS, 4)} for a in shot["actions"]]
        run["frames"] = max(run["frames"], first + long)
    played = {}
    for run in runs:
        actions = sorted(run["actions"], key=lambda a: a["start"])
        origin = run["parts"][0][0] if len(run["parts"]) > 1 else None
        for name, first in run["parts"]:
            played[name] = (run["frames"], first, actions, origin)
    return played


def together(shots, shot_id):
    """IDs of all shots that show the same action as this one, because each of them goes on with the one before."""
    runs = []
    for shot in shots:
        if shot.get("goes_on") is None or not runs:
            runs.append([])
        runs[-1].append(shot["id"])
    return next(run for run in runs if shot_id in run)


def digest(data):
    if not isinstance(data, bytes):
        data = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def wav_seconds(path):
    with wave.open(str(path), "rb") as audio:
        return audio.getnframes() / audio.getframerate()


def _inside(folder, name):
    """A file named in project.json, refused if it points outside the project folder."""
    path = (Path(folder) / name).resolve()
    if not path.is_relative_to(Path(folder).resolve()) or not path.is_file():
        raise JobError(f"Missing file: {name}")
    return path


def measured_voices(folder, project):
    """Refresh selected takes only. Check every line before changing a project or replacing job inputs."""
    shots = {s["line"]: s["id"] for s in project["shots"] if s.get("line")}
    lines = []
    for line in project["lines"]:
        take = chosen_take(line)
        if take and line["id"] in shots:
            shot_id = shots[line["id"]]
            try:
                audio = _inside(folder, take["file"])
                mouth = _inside(folder, take["mouth"])
                for path, field in ((audio, "audio_digest"), (mouth, "mouth_digest")):
                    if field in take and digest(path.read_bytes()) != take[field]:
                        raise JobError(f"The selected take changed ({path.name})")
            except JobError as error:
                raise JobError(f"{shot_id}: {error}. Restore the file or choose another take in Shots.") from error
            try:
                seconds = voice_seconds(audio, shot_id)
            except ValueError as error:
                raise JobError(str(error)) from error
            if seconds != take["seconds"]:
                line = dict(line, takes=[dict(t, seconds=seconds) if t is take else t for t in line["takes"]])
        lines.append(line)
    return dict(project, lines=lines)


def _copy_in(source, job_dir, kind):
    """Copy under a name made from the content, so a changed file never hides behind an old name."""
    data = source.read_bytes()
    name = f"{kind}/{source.stem}-{digest(data)[:10]}{source.suffix.lower()}"
    target = job_dir / name
    if not target.is_file() or digest(target.read_bytes()) != digest(data):
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        part.write_bytes(data)
        part.replace(target)
    return name


def focus(shot, line, characters):
    """Who the camera looks at: the speaker, else whoever acts first, else everyone."""
    if shot.get("focus_on"):
        return [shot["exchange"]["giver"] if shot["focus_on"] == "@letter" else shot["focus_on"]]
    if line:
        return [line["who"]]
    if shot["camera"] == "pull_back_slow" and "visible" in shot:
        return [c["id"] for c in characters]
    if shot["actions"]:
        first = min(shot["actions"], key=lambda action: action["start"])
        return [first["who"]] + ([first["target"]] if first.get("target") else [])
    return [character["id"] for character in characters]


def available_mb():
    if os.name == "nt":
        class Memory(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                        ("total", ctypes.c_uint64), ("available", ctypes.c_uint64), ("unused", ctypes.c_uint64 * 5)]
        status = Memory()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.available // 1048576
    elif hasattr(os, "sysconf") and "SC_AVPHYS_PAGES" in os.sysconf_names:
        return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 1048576
    return 4096


def preview_detail(count, memory):
    if memory < 384 + 60 * count:
        return "storyboard"
    if count >= 8 or memory < 1024 + 250 * count:
        return "light"
    return "full"


def build_job(project_dir, job_dir, mode="preview", shots=None, *, memory=None, directions=None, board=False, hd_board=False, leave=()):
    """leave: shots that somebody has filmed by hand. The quick drawings before the film may say what is weak in them, but change nothing."""
    project_dir, job_dir = Path(project_dir), Path(job_dir)
    project = load_project(project_dir)
    problems = check_project(project, check_timing=False)
    if not problems:
        project = measured_voices(project_dir, project)
        problems = check_project(project)
    if problems:
        raise JobError("\n".join(problems))
    if mode not in MODES:
        raise JobError(f"Unknown mode {mode!r}.")
    if hd_board and (mode != "preview" or not board):
        raise JobError("HD review requires a preview board.")
    resolution = MODES["final"] if hd_board else MODES[mode]
    wanted = [shot["id"] for shot in project["shots"]] if shots is None else list(shots)
    unknown = set(wanted) - {shot["id"] for shot in project["shots"]}
    if unknown:
        raise JobError(f"Unknown shot(s): {', '.join(sorted(unknown))}")

    required = {i for shot in project["shots"] for i in visible_ids(shot, project["characters"])}
    missing = [c["id"] for c in project["characters"] if c["id"] in required and not c.get("source")]
    if missing:
        raise JobError(f"{', '.join(missing)} has not been made or imported yet.")
    detail = {}
    if mode in ("preview", "still"):
        memory = 4096 if memory is None else memory
        detail = {s["id"]: preview_detail(len(visible_ids(s, project["characters"])), memory) for s in project["shots"]}
        if board:
            # A timed board needs a movie even at the lowest preview budget.
            detail = {key: "light" if value == "storyboard" else value for key, value in detail.items()}
        elif mode == "preview" and any(detail[i] == "storyboard" for i in wanted):
            mode = "still"
    # Inputs are rebuilt each time. Only out/ holds finished work, and it is kept.
    for kind in ("audio", "mouth", "characters"):
        shutil.rmtree(job_dir / kind, ignore_errors=True)

    characters = []
    for character in project["characters"]:
        if character["id"] not in required:
            continue
        source = dict(character["source"])
        if source["type"] == "vrm":
            source["file"] = _copy_in(_inside(project_dir, source["file"]), job_dir, "characters")
        characters.append({"id": character["id"], "name": character["name"], "source": source})

    lines = {line["id"]: line for line in project["lines"]}
    style = project.get("style", DEFAULT_STYLE)
    cast = {c["id"]: c for c in characters}
    job_shots, first_frame = [], 0
    played = takes(list(map(full_shot, project["shots"])))
    for shot in map(full_shot, project["shots"]):
        line = lines.get(shot["line"])
        take = chosen_take(line) if line else None
        if line and not take and mode != "still":
            raise JobError(f"{line['id']} has no voice yet.")
        visible = [continuity.actor_for_shot(project, shot, cast[i]) for i in visible_ids(shot, characters)]
        whole, first, actions, origin = played[shot["id"]]
        entry = {**shot, "frames": shot_frames(shot), "focus": focus(shot, line, visible),
                 "direction": line["direction"] if line else None,
                 # Each shot has its own seed, so changing one never moves the rain in another.
                 "seed": int(digest([project["seed"], origin or shot["id"]])[:8], 16)}
        # Sound is assembled after image rendering. A remix preserves the frame key. The word for the tension is a note for people and for the sound.
        effects_mix, tension = entry.pop("sfx", None), entry.pop("tension", None)
        # A full replay can start at zero and occupy the entire take.
        if origin is not None:
            entry |= {"actions": actions, "take": {"frames": whole, "first": first}}
            if (first and shot.get("goes_on") == 0 and shot.get("view", {}).get("move") == "orbit"
                    and len(visible) == 1 and front_to_quarter(job_shots[-1].get("view"), shot["view"])
                    and presentation(actions) and any(t["hold"] == "sheet" for t in made_for(project, shot))):
                before = job_shots[-1]
                entry["take"]["from_front"] = {"view": before["view"], "first": before["take"]["first"], "frames": before["frames"]}
        if directions is not None:
            entry["direction_notes"] = directions[shot["id"]]
            entry["board"] = board
            if board and "approach" in entry["direction_notes"]:
                entry["motion"] = True
                detail[shot["id"]] = "light"
        patches = {c["id"]: c["eye_patch"] for c in visible if "eye_patch" in c}
        if patches:
            entry["eye_patches"] = patches
        if shot.get("cinematic") and {"rain", "rain_slow"}.intersection(shot["effects"]):
            entry["wet_surface_version"] = 1
        if shot.get("exchange"):
            entry["exchange_version"] = 3 if shot.get("cinematic") else 2
        if line and shot.get("focus_on"):
            entry["speaker"] = line["who"]
        if take:
            audio, mouth = _inside(project_dir, take["file"]), _inside(project_dir, take["mouth"])
            entry["mouth"] = _copy_in(mouth, job_dir, "mouth")
            sound = {"file": _copy_in(audio, job_dir, "audio"), "seconds": round(take["seconds"], 4)}
        else:
            entry["mouth"] = sound = None
        # The key covers everything that changes the pictures. Same key: the finished frames are reused.
        if detail.get(shot["id"], "full") != "full":
            entry["detail"] = detail[shot["id"]]
        inputs = design_inputs({**project, "shots": [shot]}) + made_for(project, shot)
        # An explicit shot look already lives in the entry and overrides the project look.
        styled = [] if "look" in shot or style == DEFAULT_STYLE else [style]
        def frame_key(candidate):
            return digest([1, mode, resolution, CATALOGUE["version"], visible, candidate, *styled, *inputs])

        # A change in free RAM alone should not discard finished previews. Prefer full
        # detail when both exist. A new shot still gets the current hardware budget.
        if mode == "preview":
            for level in ("full", "light"):
                candidate = dict(entry)
                candidate.pop("detail", None)
                if level == "light":
                    candidate["detail"] = level
                cached = job_dir / "out" / mode / f"{shot['id']}-{frame_key(candidate)[:10]}"
                if (cached / "done.json").is_file():
                    entry = candidate
                    break
        entry["key"] = frame_key(entry)
        if effects_mix is not None:
            entry["sfx"] = effects_mix
        if tension:
            entry["tension"] = tension
        caption = reading(line).words if line else entry.get("direction_notes", {}).get("dialogue")
        entry.update(first_frame=first_frame, audio=sound, caption=caption or None)
        first_frame += entry["frames"]
        job_shots.append(entry)

    # Solve chains in story order. A moved lunge can change a later landing.
    source_keys = {}
    for entry in sorted(job_shots, key=lambda s: s.get("story_time", 0)):
        sources = staging_sources(entry.get("direction_notes", {}))
        if sources:
            entry["key"] = digest([entry["key"], *(source_keys[name] for name in sources)])
        source_keys[entry["id"]] = entry["key"]

    job = {"format": "aniforge.job", "sound_version": SOUND_VERSION, "version": 1, "title": project["title"], "mode": mode, "style": style, "fps": FPS,
           "resolution": list(resolution), "frames": first_frame, "characters": characters,
           "shots": job_shots, "render": wanted, "output": "out", **({"leave": sorted(leave)} if leave else {})}
    for part in ("setting", "things"):
        if project.get(part):
            job[part] = project[part]
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return job


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build a job folder from a project folder.")
    parser.add_argument("project_dir")
    parser.add_argument("job_dir")
    parser.add_argument("--mode", choices=MODES, default="preview")
    parser.add_argument("--shots", nargs="+")
    options = parser.parse_args()
    try:
        built = build_job(options.project_dir, options.job_dir, options.mode, options.shots)
    except JobError as error:
        raise SystemExit(f"Cannot build the job:\n{error}")
    print(f"{len(built['render'])} shot(s), {built['frames']} frames in the film, mode {built['mode']}.")
