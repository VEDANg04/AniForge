"""The renderer. The app starts it inside Blender, on both systems:

    blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python render_job.py -- JOB_DIR
    ... --python render_job.py -- --check JOB_DIR
    ... --python render_job.py -- --character CHARACTER.json PICTURE.png

aniforge/shared/CONTRACT.md says what goes in and what comes out.
"""

import json
import re
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "shared"))
sys.dont_write_bytecode = True

import compat  # noqa: E402


def tell(**event):
    print("ANIFORGE " + json.dumps(event, ensure_ascii=False), flush=True)


if compat.TOO_OLD:  # before anything else, because the Python inside an old Blender may not understand the other files
    tell(event="error", message=compat.TOO_OLD)
    sys.exit(1)

from camera import View  # noqa: E402
from formats import FPS, check_setting, check_generated, menu, speech_frames, voice_seconds  # noqa: E402
from world import check_models, check_things  # noqa: E402
from film import make_film, pictures  # noqa: E402
from judge import Judge  # noqa: E402
from sfx import SOUND_VERSION, check_sfx  # noqa: E402
from timing import render_batches, rendered_frames, staging_sources  # noqa: E402
from render_cache import completed, fingerprint, finish_shot, verified_frames, write_record  # noqa: E402
from moves import VERSION  # noqa: E402
from shoot import Shot, Studio, featured  # noqa: E402


def read_job(folder):
    try:
        job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"There is no job.json in {folder}.") from None
    if job.get("format") != "aniforge.job" or job.get("version") != 1:
        raise ValueError("This job was made by another version of AniForge.")
    if job.get("mode") not in ("still", "preview", "final"):
        raise ValueError("Unknown render mode.")
    problems = check_setting(job["setting"]) if "setting" in job else []
    problems += check_things(job.get("things", []))
    for character in job["characters"]:
        if character["source"]["type"] == "vrm":
            path = (folder / character["source"]["file"]).resolve()
            if not path.is_relative_to(folder) or path.suffix.lower() != ".vrm" or not path.is_file():
                raise ValueError("A model is missing or outside the job.")
        else:
            problems.extend(check_generated(character["source"]))
    if problems:
        raise ValueError("\n".join(problems))
    if job.get("sound_version", SOUND_VERSION) != SOUND_VERSION:
        raise ValueError("This soundtrack needs another renderer version. Rebuild the job in AniForge.")
    if job["fps"] != FPS:
        raise ValueError("Rebuild the job in AniForge at 24 fps.")
    first = 0
    for shot in job["shots"]:  # these become names of folders
        problems = check_models(shot.get("direction_notes", {}).get("world", {}))
        if problems:
            raise ValueError(problems[0])
        if "shine" in shot and type(shot["shine"]) is not bool:
            raise ValueError("The shot's shine flag must be true or false.")
        if not re.fullmatch(r"[\w-]{1,64}", shot["id"]) or not re.fullmatch(r"[0-9a-f]{64}", shot["key"]):
            raise ValueError("The job file is damaged. Start the render again from the app.")
        for file in (shot["mouth"], shot["audio"] and shot["audio"]["file"]):
            if file and not ((folder / file).resolve().is_relative_to(folder) and (folder / file).is_file()):
                raise ValueError(f"{shot['id']}: the file {file} is missing from the job folder.")
        if shot["first_frame"] != first or type(shot["frames"]) is not int or shot["frames"] <= 0:
            raise ValueError(f"{shot['id']}: inconsistent shot timing. Rebuild the job in AniForge.")
        check_sfx(shot.get("sfx",{}),shot["frames"])
        first += shot["frames"]
        if shot["audio"] and job["mode"] != "still":
            seconds = voice_seconds(folder / shot["audio"]["file"], shot["id"])
            needed = speech_frames(shot, seconds)
            if shot["line_start"] < 0 or needed > shot["frames"]:
                raise ValueError(f"{shot['id']}: voice needs {needed} frames, shot has {shot['frames']}. "
                                 "In Export, enable Auto-extend shots for voices and rebuild the job.")
    if first != job["frames"]:
        raise ValueError("Film length differs from its shots. Rebuild the job in AniForge.")
    return job


def render_frames(studio, shot, catalogue, place):
    """Every finished frame is kept, so a stopped render goes on where it was."""
    place.mkdir(parents=True, exist_ok=True)
    images = verified_frames(place, shot, VERSION)
    index = place / "frames.json"
    (place / "done.json").unlink(missing_ok=True)
    scene, count = Shot(studio, shot, catalogue), shot["frames"]
    footsteps, positions = scene.footsteps(), scene.end_positions()
    performance = None
    if "direction_notes" in shot:
        from performance import Performance
        performance = Performance(scene)
    wanted = rendered_frames(shot)
    try:
        for number in range(count):
            if performance:
                studio.scene.frame_set(number + 1)
            scene.frame(number)  # also for finished frames, because hair and cloth depend on the frames before
            if performance:
                performance.frame(number)
            if number + 1 not in wanted:
                continue
            target = place / f"{number + 1:04d}.png"
            if target.name not in images:
                save(studio, target)
                images[target.name] = fingerprint(target)
                write_record(index, dict(key=shot["key"], moves=VERSION, images=images))
            if number % 4 == 3 or number + 1 == count:
                tell(event="shot", shot=shot["id"], frame=number + 1, frames=count)
        if performance:
            performance.save(place)
    finally:
        scene.remove()
    finish_shot(place, shot, VERSION, footsteps=footsteps, debris=scene.debris, positions=positions)
    return scene.note


def render_still(studio, shot, catalogue, target):
    scene = Shot(studio, shot, catalogue)
    try:
        frame = shot["frames"] // 2
        for action in shot["actions"]:
            move = catalogue["moves"][action["move"]]
            if "how" in action or move["kind"] == "gesture":
                # A short gesture may already have ended at the middle of the shot.
                late = shot["take"]["first"] if shot.get("take") else 0
                frame = min(shot["frames"] - 1, max(0, round((action["start"] + (move["seconds"] or 1) * .42) * studio.scene.render.fps) - late))
                break
        for number in range(frame + 1):
            scene.frame(number)
        save(studio, target)
    finally:
        scene.remove()
    return scene.note


def save(studio, target):
    """A picture gets its real name only when it is complete."""
    part = target.with_name("part.png")
    if not studio.warm:  # the very first picture of a fresh Blender can differ in a few pixels from the same picture drawn later, so it is drawn twice
        studio.picture(part)
        studio.warm = True
    studio.picture(part)
    part.replace(target)


def words_and_moves():
    """The catalogue, with every word of a directed shot among its moves."""
    catalogue = json.loads((HERE.parent / "shared" / "catalogue.json").read_text(encoding="utf-8"))
    return {**catalogue, "moves": menu()}


def needs(job, shot, catalogue):
    """What a scene has to have for this shot. Two shots with the same needs share one scene."""
    visible = shot.get("visible", [c["id"] for c in job["characters"]])
    gesture = "begins" in shot or any(catalogue["moves"][a["move"]]["kind"] == "gesture" for a in shot["actions"])
    rain, notes = bool({"rain", "rain_slow"}.intersection(shot["effects"])), shot.get("direction_notes")
    return (shot["id"] if notes else None, visible, rain, shot.get("cinematic"), shot.get("look"), shot.get("eye_patches"),
            gesture or bool(job.get("setting")), shot.get("detail"), featured(shot) if shot.get("detail") else None, "faces" in shot)


def studio_for(job, shot, catalogue, folder, studio, **more):
    """The scene in which this shot is drawn: the one that is there already, if it has what the shot needs. more: other fields for the job."""
    signature, notes, cast = needs(job, shot, catalogue), shot.get("direction_notes"), {c["id"]: c for c in job["characters"]}
    if studio is not None and studio.signature == signature:
        return studio
    if studio is not None:
        import bpy
        bpy.ops.wm.read_factory_settings(use_empty=False)
    setting = notes["world"]["set"] if notes else job.get("setting")
    if setting:
        issues = check_setting(setting)
        if issues:
            raise ValueError(issues[0])
    studio = Studio(dict(job, setting=setting, style=shot.get("look", job.get("style", "cel")), characters=[cast[i] for i in shot.get("visible", list(cast))], shots=[shot], film=job["shots"], **more), folder)
    studio.signature = signature
    return studio


SKETCH, SKETCHED = [320, 180], 2  # pixels and samples of a quick drawing


def check_job(folder):
    """Three quick drawings of every shot whose camera is described in words, and what is weak in them. A weak shot is filmed in other words, if that helps.

    Nothing of the job is changed. What was found stays in out/check, and the app decides. `leave`: shots that somebody has filmed by hand. They are judged and nothing else."""
    folder = folder.resolve()
    job, catalogue, studio, ends, scenes = read_job(folder), words_and_moves(), None, {}, []  # ends: {number of a shot in the film: its first and its last picture}
    shots = [(n, shot, needs(job, shot, catalogue)) for n, shot in enumerate(job["shots"]) if shot["id"] in job["render"] and "view" in shot]
    for *_, needed in shots:
        scenes += [needed] * (needed not in scenes)
    shots.sort(key=lambda one: scenes.index(one[2]))  # shots that share a scene come one after the other, because a new scene takes seconds
    for number, (n, shot, _) in enumerate(shots, 1):
        place = folder / "out" / "check" / f"{shot['id']}-{shot['key'][:10]}"
        kept = place / "found.json"
        if kept.exists():
            found = json.loads(kept.read_text(encoding="utf-8"))
        else:
            place.mkdir(parents=True, exist_ok=True)
            studio = studio_for(job, shot, catalogue, folder, studio, resolution=SKETCH)
            studio.scene.eevee.taa_render_samples = SKETCHED
            play = Shot(studio, shot, catalogue)
            try:
                judge = Judge(play, ends.get(n - 1, (None, None))[1], ends.get(n + 1, (None, None))[0]) if isinstance(play.look, View) else None
                found = judge.improve(place, shot["id"] not in job.get("leave", ())) if judge else {"total": 0, "faults": {}, "words": None, "ends": [None, None]}
            finally:
                play.remove()
            kept.write_text(json.dumps(found) + "\n", encoding="utf-8")
        ends[n] = found.pop("ends")
        if shot["id"] in job.get("leave", ()):  # the drawings may be older than the wish to leave it
            found["words"] = None
        tell(event="checked", shot=shot["id"], number=number, of=len(shots), place=place.relative_to(folder).as_posix(), **found)


def render_job(folder, batch=None):
    folder = folder.resolve()
    job = read_job(folder)
    catalogue = words_and_moves()
    out, still, studio = folder / "out" / job["mode"], job["mode"] == "still", None
    out.mkdir(parents=True, exist_ok=True)
    if not still:
        pictures(job, folder)  # tell the user about missing captions now, not after the last frame
    place = {shot["id"]: out / f"{shot['id']}-{shot['key'][:10]}" for shot in job["shots"]}
    # Include the earlier exchanges that determine a landing. Missing source
    # shots need only a pose solve, even for a flashback edited later.
    requested = set(job["render"])
    if batch is not None:
        groups = render_batches(job)
        if not 0 <= batch < len(groups):
            raise ValueError("Unknown render batch. Rebuild the job.")
        requested = groups[batch]
    needed, staged = set(), {}
    order = sorted(job["shots"], key=lambda s: s.get("story_time", 0))
    for shot in reversed(order):
        if shot["id"] in requested or shot["id"] in needed:
            needed.update(staging_sources(shot.get("direction_notes", {})))
    for shot in order if needed else job["shots"]:
        name = shot["id"]
        measure_only = name not in requested
        if measure_only and name not in needed:
            continue
        notes = shot.get("direction_notes", {})
        sources = notes.get("rubble_from", ())
        if sources:
            shot = dict(shot, settled_ground=[piece for source in sources for piece in staged[source]["debris"]])
        if notes.get("positions_from") and "marks" not in notes.get("locks", ()):
            positions = staged[notes["positions_from"]]["positions"]
            marks = {key: dict(mark, x=positions[key][0], y=positions[key][1]) if key in positions else mark
                     for key, mark in shot["marks"].items()}
            shot = dict(shot, marks=marks)
        target = place[shot["id"]].with_suffix(".png") if still else place[shot["id"]]
        record = None if still else completed(target, shot, VERSION)
        ready = record is not None
        if still and target.is_file():
            receipt = target.with_suffix(".json")
            try:
                ready = json.loads(receipt.read_text(encoding="utf-8")) == dict(
                    key=shot["key"], moves=VERSION, image=fingerprint(target))
            except (OSError, ValueError):
                ready = False
        if name in needed:
            if record:
                staged[name] = record
            else:
                ready = False
        if measure_only and ready:
            continue
        note = None  # what the app tells the user about this shot
        if not ready:
            studio = studio_for(job, shot, catalogue, folder, studio)
            if measure_only or (still and name in needed):
                scene = Shot(studio, shot, catalogue)
                staged[name] = dict(debris=scene.debris, positions=scene.end_positions())
                scene.remove()
                if measure_only:
                    continue
            note = (render_still if still else render_frames)(studio, shot, catalogue, target)
            if still:
                write_record(target.with_suffix(".json"), dict(key=shot["key"], moves=VERSION, image=fingerprint(target)))
            if name in needed and not still:
                staged[name] = json.loads((target / "done.json").read_text(encoding="utf-8"))
        tell(event="shot_done", shot=shot["id"], reused=ready, **({"note": note} if note else {}))
    if batch is not None and batch + 1 < len(groups):
        return
    if not still:
        for shot in job["shots"]:
            metadata = completed(place[shot["id"]], shot, VERSION)
            if metadata is None:
                if len(job["render"]) != len(job["shots"]):
                    return
                raise ValueError(f"{shot['id']}: incomplete or changed frames. Retry to rebuild this shot before assembly.")
            shot["footsteps"] = metadata["footsteps"]
        tell(event="assembly", frames=job["frames"])
        make_film(job, folder, place, out / "film.mp4")
        tell(event="film_done", file=f"out/{job['mode']}/film.mp4")


def render_character(order, target):
    character = json.loads(order.read_text(encoding="utf-8"))
    if character.get("setting") and check_setting(character["setting"]):
        raise ValueError("Invalid location.")
    if character["source"]["type"] != "vrm" and check_generated(character["source"]):
        raise ValueError("Invalid design.")
    studio = Studio({"setting": character.get("setting"), "mode": "final", "resolution": [720, 900], "fps": 24, "characters": [character], "style": character.get("style", "cel")}, order.resolve().parent)
    studio.portrait(character["id"])
    save(studio, target.resolve())


def build_views(order, folder):
    """Only a fresh plan can produce a rig. No scripts or files from model output are opened."""
    character = json.loads(order.read_text(encoding="utf-8"))
    maker = character["source"].get("type") == "maker"
    errors = check_generated(character["source"])
    if errors:
        raise ValueError(errors[0])
    folder.mkdir(parents=True, exist_ok=True)
    fitting = character.get("director_wardrobe") if maker else None
    model_sheet = character.get("model_sheet",False)
    notes = dict(wardrobe={character["id"]:fitting}, approach=character.get("approach"))
    shots = [dict(cinematic=True, actions=[], direction_notes=notes)] if fitting else []
    studio = Studio({"mode": "still", "resolution": [600, 600], "fps": 24, "turntable": True, "shots":shots,
                     "characters": [character], "style": character.get("style", "cel")}, folder)
    views = [("front", 0), ("side", 90), ("back", 180), ("angle", 32)]
    actor = studio.people[character["id"]]
    if fitting:
        from performance import wardrobe
        wardrobe(actor, fitting)
    if fitting or model_sheet:
        views.append(("reverse", -90))
    drawings = None
    if fitting and model_sheet and notes["approach"] in ("drawn", "hybrid"):
        from drawings import Drawings
        from performance import key_transform
        drawings = Drawings(actor, notes["approach"], studio.scene.collection)

    def expose(name):
        if drawings:
            scene = studio.scene
            frame = len(scene.timeline_markers) + 1
            scene.timeline_markers.new(name, frame=frame)
            drawings.frame(frame, studio.camera.location, None)
            for obj in (studio.camera, studio.sun, actor.armature, *actor.armature.pose.bones):
                key_transform(obj, frame)
            studio.camera.data.keyframe_insert("lens", frame=frame)
            scene.frame_end = frame
            scene.frame_set(frame)
        save(studio, folder / f"{name}.png")

    for name, angle in views:
        studio.portrait(character["id"], angle)
        expose(name)
    if character.get("motion_test") is True:
        motion = "walk" if getattr(actor, "stepping", False) else "wave"
        for i, t in enumerate((0., .27, .59, .94), 1):
            studio.portrait(character["id"], 28)
            pose = actor.moves.sample(motion, t, actor.manner)
            pose["fwd"] = 0.
            actor.stand(pose, (0, 0, 0), 28)
            actor.show(dict(face="calm", strength=1, mouth={}, blink=0, look=0, gap=0), t)
            if getattr(actor, "floating", False):
                studio.camera.data.ortho_scale *= 1.53
            expose(f"pose{i}")
    if fitting or model_sheet:
        close = [("face",0,.045,None),("turn",45,.045,None),("profile",80,.045,None)]
        if model_sheet:
            close.extend([("high",32,.44,None),("low",-35,-.38,None),("fear",27,.045,"wide_eyes"),
                          ("resolve",-27,.045,"hard_brows_tight_mouth"),("relief",18,.045,"smile_soft_eyes")])
        for name, angle, elevation, expression in close:
            studio.close_portrait(character["id"],angle,elevation=elevation,expression=expression)
            expose(name)
        studio.camera.data.dof.use_dof = False
    import bpy
    studio.portrait(character["id"], 0)
    studio.scene.render.filepath = "//renders/"
    if drawings:
        studio.scene.frame_set(1)
    if maker:
        actor.expression_keys()
    rig = actor.armature
    rig.show_in_front = not maker
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "character.blend"), compress=True)


def main(arguments):
    try:
        if len(arguments) == 3 and arguments[0] == "--build":
            build_views(Path(arguments[1]).resolve(), Path(arguments[2]).resolve())
        elif len(arguments) == 3 and arguments[0] == "--character":
            render_character(Path(arguments[1]), Path(arguments[2]))
        elif len(arguments) == 2 and arguments[0] == "--check":
            check_job(Path(arguments[1]))
        elif len(arguments) == 3 and arguments[0] == "--batch":
            render_job(Path(arguments[2]), int(arguments[1]))
        elif len(arguments) == 1:
            render_job(Path(arguments[0]))
        else:
            raise ValueError("Use: render_job.py -- JOB_DIR, -- --check JOB_DIR, or -- --character CHARACTER.json PICTURE.png")
    except (ValueError, OSError) as problem:
        traceback.print_exc()
        if isinstance(problem, OSError) and (problem.errno == 28 or getattr(problem, "winerror", None) == 112):
            tell(event="error", message="The render disk is full. Free space and resume. Completed frames are kept.")
        else:
            tell(event="error", message=str(problem))
        sys.exit(1)
    except Exception as problem:
        traceback.print_exc()
        tell(event="error", message=f"The renderer stopped because of a fault in its code: {type(problem).__name__}: {problem}")
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
