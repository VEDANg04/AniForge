"""The open project: changes, undo and saving. No window code in here."""

import json
import math
import re
import shutil
import uuid
from copy import deepcopy
from pathlib import Path

from ..config import write_json
from ..blender.moves import VERSION as MOVES_VERSION
from ..shared.render_cache import completed, fingerprint
from ..shared import continuity, formats, light, motion, tension, world
from ..shared.effect import MOST_SHOWN, check_shown
from ..shared.face import MOST as MOST_FACES, check_faces
from ..shared.formats import COLOUR, FPS, SAFE_FILE, is_id, is_number
from ..shared.view import FAULTS, WEAK, check_view, nearest
from ..shared.sfx import SOUND_VERSION, check_sfx
from ..shared.timing import retime_tracks
from ..shared.job import build_job, design_inputs, digest, made_for, measured_voices, takes, together
from ..voice.takes import MAX_TAKES, casting_key, saved_voice, said

HOME = Path.home() / "AniForge"
KEEP_UNDO = 100


def _text(value):
    return isinstance(value, str)


def _number(value):
    return is_number(value) and abs(value) < 1e6


def _file(value):
    return _text(value) and SAFE_FILE.fullmatch(value) is not None


def _colour(value):
    return _text(value) and COLOUR.fullmatch(value) is not None


def _effects(rows):
    return isinstance(rows, list) and not check_shown(rows, [row["who"] for row in rows if isinstance(row, dict) and is_id(row.get("who"))])


def _faces(rows):
    return isinstance(rows, list) and not check_faces(rows, [row["who"] for row in rows if isinstance(row, dict) and is_id(row.get("who"))])


# What a project file must look like before any screen shows it. "?" marks a field that may be missing,
# and (shape,) one that may be null.
# IDs become file names, so a project from somebody else must not smuggle a path in here.
# Everything else, such as an unknown move or a shot that is too long, opens and is listed for the user to correct.
_MENU = formats.CATALOGUE["parts"]
_PARTS = {"portrait?": formats.valid_portrait, "sculpt?": lambda value: not formats.check_sculpt(value), "body?": _text, "hair?": _text, "outfit?": _text, "pieces?": [_text],
          **{f"{name}?": _number for name in _MENU["sliders"]}, **{f"{name}?": _colour for name in _MENU["colours"]}}
_SOURCE = {"type": _text, "plan?": lambda p: not formats.check_build(p), "parts?": _PARTS, "file?": _file, "name?": (_text,), "licence?": [[_text]], "missing_faces?": [_text]}
_TAKE = {"id": _text, "file": _file, "mouth": _file, "seconds": _number, "check?": ({},)}
_ACTION = {"who": is_id, "move": _text, "start": _number, "target?": (is_id,), "how?": lambda how: isinstance(how, dict) and not motion.check_how("", how)}
_CAST = {"key": _text, "speaker": _text, "pitch": lambda n: _number(n) and -.25 <= n <= .25,
         "pace": lambda n: _number(n) and .75 <= n <= 1.25, "language?": _text, "model?": _text}
PROJECT = {
    "auto_lengthen?": lambda value: type(value) is bool,
    "history?": [continuity.valid],
    "proposals?": [{"event": continuity.valid, "basis": _text, "accepted": lambda b: type(b) is bool}],
    "series_cast?": [is_id],
    "series?": lambda value: _text(value) and bool(re.fullmatch("[0-9a-f]{32}", value)),
    "episode?": lambda value: type(value) is int and value > 0,
    "revision?": lambda value: type(value) is int and value >= 0,
    "title": _text, "seed": lambda value: type(value) is int, "max_seconds": (is_number,), "idea": _text, "style?": _text, "setting?": lambda s: not formats.check_setting(s),
    "characters": [{"id": is_id, "name": _text, "language": _text, "description?": _text, "voices?": {}, "voice_brief?": _text,
                    "cast?": _CAST, "casts?": lambda d: isinstance(d, dict) and all(_wrong(v, _CAST) is None for v in d.values()),
                    "audition?": {"file": _file, "cast": _CAST, "brief": _text},
                    "rejected_voices?": lambda d: isinstance(d, dict) and all(_wrong(v, [_text]) is None for v in d.values()), "source?": (_SOURCE,)}],
    "lines": [{"id": is_id, "who": is_id, "direction": _text, "sound": (_text,), "text": _text, "meaning": _text,
               "takes?": [_TAKE], "previous_takes?": [_TAKE], "take?": (_text,)}],
    "shots": [{"id": is_id, "seconds": _number, "camera": _text, "line?": (is_id,), "line_start?": _number, "strength?": _number,
               "visible?": [is_id], "marks?": lambda marks: isinstance(marks, dict) and all(
                   is_id(i) and _wrong(m, {"x": _number, "y": _number, "yaw": _number, "look?": (is_id,)}) is None
                   for i, m in marks.items()),
               "cinematic?": lambda value: type(value) is bool, "shine?": lambda value: type(value) is bool, "look?": _text, "expressions?": {},
               "exchange?": ({"giver": is_id, "receiver": is_id},), "focus_on?": (_text,), "story_time?": _number,
               "actions?": [_ACTION], "effects?": [_text], "goes_on?": (_number,), "view?": lambda view: not check_view(view), "light?": lambda words: not light.check_light(words), "faces?": _faces, "shows?": lambda rows: _effects(rows), "tension?": lambda word: not tension.check_tension(word), **dict.fromkeys(("holds?", "begins?"), lambda h: isinstance(h, dict) and all(is_id(a) and is_id(b) for a, b in h.items()))}],
    "things?": lambda things: not world.check_things(things),
}


def _wrong(value, shape):
    """The place of the first thing that does not fit the shape, or None if everything fits."""
    if isinstance(shape, tuple):
        return None if value is None else _wrong(value, shape[0])
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            return ()
        missing = next((name for name in shape if not name.endswith("?") and name not in value), None)
        if missing:
            return (missing,)
        parts = [(name.rstrip("?"), value[name.rstrip("?")], inner) for name, inner in shape.items() if name.rstrip("?") in value]
    elif isinstance(shape, list):
        if not isinstance(value, list):
            return ()
        parts = [(number, item, shape[0]) for number, item in enumerate(value, 1)]
    else:
        return None if shape(value) else ()
    return next(((name, *place) for name, item, inner in parts if (place := _wrong(item, inner)) is not None), None)


def _read(folder):
    try:
        project = json.loads((folder / "project.json").read_text(encoding="utf-8"))
    except (ValueError, RecursionError):
        raise ValueError("Its project.json is damaged.") from None
    if not isinstance(project, dict) or project.get("format") != "aniforge.project" or project.get("version") != 1:
        raise ValueError("This folder does not hold an AniForge project.")
    place = _wrong(project, PROJECT)
    if place is not None:
        raise ValueError(f"Its project.json is damaged at: {', '.join(map(str, place))}.")
    for shot in project["shots"]:
        if "sfx" in shot:
            check_sfx(shot["sfx"], formats.shot_frames(shot))
    return project


def recent(home=None, most=6):
    """The user's projects, the latest first, as (title, folder). A damaged one is left out."""
    found = []
    for file in (home or HOME).glob("*/project.json"):
        try:
            found.append((file.stat().st_mtime, json.loads(file.read_text(encoding="utf-8"))["title"], file.parent))
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            continue
    return [(str(title), folder) for _, title, folder in sorted(found, key=lambda item: item[0], reverse=True)[:most]]


def _with_shots(project, shots):
    """An approved extension can raise the script limit. An unlimited film stays unlimited."""
    limit = project["max_seconds"]
    if limit is not None:
        limit = max(limit, sum(s["seconds"] for s in shots))
    return {**project, "shots": shots, "max_seconds": limit}


def _fit_voices(project, needs):
    """Only extend affected shots. Leave six frames for a breath where possible."""
    if not needs:
        return project
    shots = []
    for shot in project["shots"]:
        needed = needs.get(shot["id"])
        if needed is not None and shot["seconds"] < needed <= formats.MAX_DIALOGUE:
            seconds = min(formats.MAX_DIALOGUE, (math.ceil(needed * FPS - 1e-10) + 6) / FPS)
            shot = dict(shot, seconds=round(seconds, 4))
        shots.append(shot)
    return _with_shots(project, shots)


def _later(shot, seconds):
    """The same shot, in which everything happens so many seconds later."""
    out = {**shot, "actions": [{**action, "start": round(action["start"] + seconds, 4)} for action in shot.get("actions", [])]}
    if shot.get("line") and "line_start" in shot:
        out["line_start"] = round(shot["line_start"] + seconds, 4)
    if shot.get("shows"):
        out["shows"] = [{**row, "start": round(row["start"] + seconds, 4)} for row in shot["shows"]]
    if shot.get("faces"):
        out["faces"] = [{**row, "start": round(row["start"] + seconds, 4)} for row in shot["faces"]]
    return out


def _flies_too(shot, rows):
    """The shot with these effects as well, as far as they begin before it ends."""
    has = shot.get("shows", [])
    known = [(row["effect"], row["who"]) for row in has]
    more = [row for row in [*has, *(row for row in rows if (row["effect"], row["who"]) not in known)] if row["start"] < shot["seconds"]]
    return {**shot, "shows": more[:MOST_SHOWN]} if has or more else shot


def _feels_too(shot, rows):
    """The shot with these feelings as well, as far as they begin before it ends. A feeling that has begun before the picture stays only if no later one has taken its place by then."""
    if "faces" not in shot:
        return shot
    every = []
    for row in sorted([*shot["faces"], *rows], key=lambda row: row["start"]):
        if row["start"] < shot["seconds"] and not any(row["who"] == one["who"] and row["feels"] == one["feels"] and abs(row["start"] - one["start"]) < .06 for one in every):
            every.append(row)
    kept = [row for row in every if row["start"] > 0 or not any(one["who"] == row["who"] and row["start"] < one["start"] <= 0 for one in every)]
    return {**shot, "faces": kept[-MOST_FACES:]}


def _cued(shot, rows):
    """The shot with these sound cues, as (frame, cue) pairs. What lies outside it is left out."""
    if not rows and "sfx" not in shot:
        return shot
    cues = [{**cue, "frame": frame} for frame, cue in rows if 0 <= frame < formats.shot_frames(shot)]
    return {**shot, "sfx": {**shot.get("sfx", {}), "cues": cues[:64]}}


def _cues(shot, later=0):
    return [(cue["frame"] + later, cue) for cue in shot.get("sfx", {}).get("cues", [])]


def _move_cut(one, two, seconds):
    """The first of two shots that show one action gets another length. Only the cut moves: what happens stays at its moment, and belongs to the picture in which it starts."""
    least = formats.MIN_SHOT if two.get("line") else formats.SHORTEST
    more = min(seconds, one["seconds"] + max(0, two["seconds"] - least), one["seconds"] + two["line_start"] if two.get("line") and "line_start" in two else seconds)
    more = round(more * FPS) / FPS - one["seconds"]  # a cut is between two frames
    shift = one["seconds"] - two["goes_on"]
    cues = [*_cues(one), *_cues(two, formats.shot_frames(one))]
    following = _later(two, shift)
    acts = [*one.get("actions", []), *following["actions"]]
    one = {**one, "seconds": round(one["seconds"] + more, 4), "actions": [a for a in acts if a["start"] < one["seconds"] + more]}
    mine = [a for a in acts if a not in one["actions"]]
    felt = [*one.get("faces", []), *following.get("faces", [])]  # on the clock of the first picture
    one = _feels_too(_flies_too(one, following.get("shows", [])), following.get("faces", []))
    two = {**_later({**two, "actions": mine}, -shift - more), "seconds": round(two["seconds"] - more, 4)}
    if two.get("line") and "line_start" in two:
        two["line_start"] = round(two["line_start"] + shift, 4)
    if two.get("shows"):
        two["shows"] = [{**row, "start": round(row["start"] + shift, 4)} for row in two["shows"]]
    if "faces" in two:  # what somebody feels keeps its moment, and the first picture may know a feeling that was over before the second one
        two = _feels_too({**two, "faces": []}, _later({"faces": felt}, -shift - more)["faces"])
    cut = formats.shot_frames(one)  # a cue keeps its moment in the film as well
    return _cued(one, [row for row in cues if row[0] < cut]), _cued(two, [(frame - cut, cue) for frame, cue in cues if frame >= cut])


class Store:
    def __init__(self, folder=None, home=None):
        """A new project gets its folder in `home` when there is something to save."""
        self.folder, self.home = Path(folder) if folder else None, home
        self.project = _read(self.folder) if folder else formats.new_project(seed=uuid.uuid4().int % 2**31)
        self._undo, self._redo = [], []

    @classmethod
    def copy_of(cls, source, home=None):
        """Samples are opened as a copy, so the originals never change."""
        target = _free_folder(home or HOME, Path(source).name)
        shutil.copytree(source, target)
        return cls(target)

    def place(self, home=None):
        """The project folder. A new project gets one with its first change."""
        if self.folder is None:
            self.folder = _free_folder(home or self.home or HOME, self.project["title"])
            self.folder.mkdir(parents=True)
        return self.folder

    def name_folder(self):
        """The folder of a new project is made before the project has a title. This gives it the title's name later."""
        if self.folder and re.fullmatch(r"untitled(-\d+)?", self.folder.name):
            try:
                self.folder = self.folder.rename(_free_folder(self.folder.parent, self.project["title"]))
            except OSError:
                pass  # Windows does not rename a folder that is in use. The old name works as well.

    def save(self):
        write_json(self.place() / "project.json", self.project)

    def apply(self, project):
        """Replace the project with a changed copy, save it, and remember the old one."""
        invalid = _wrong(project, PROJECT)
        if invalid is not None:
            raise ValueError(f"Cannot save invalid project data at {', '.join(map(str, invalid))}.")
        if project.get("auto_lengthen"):
            project = _fit_voices(project, {s: need for s, _, need in formats.check_speech_fits(project)})
        if project.get("proposals") and any(p["basis"] != continuity.basis(project) for p in project["proposals"]):
            project = {**project, "proposals": []}
        if project == self.project:
            return False
        write_json(self.place() / "project.json", project)
        self._undo = [*self._undo[-KEEP_UNDO:], self.project]
        self._redo.clear()
        self.project = project
        return True

    def _step(self, source, target):
        if source:
            target.append(self.project)
            self.project = source.pop()
            self.save()

    def undo(self):
        self._step(self._undo, self._redo)

    def redo(self):
        self._step(self._redo, self._undo)

    can_undo = property(lambda self: bool(self._undo))
    can_redo = property(lambda self: bool(self._redo))

    # --- reading ---

    def shot(self, shot_id):
        return next((s for s in self.project["shots"] if s["id"] == shot_id), None)

    def line(self, line_id):
        return next((l for l in self.project["lines"] if l["id"] == line_id), None)

    def problems(self):
        return formats.check_project(self.project) if self.project["shots"] else []

    def lines_without_voice(self):
        return [line["id"] for line in self.project["lines"] if not formats.chosen_take(line)]

    # --- changes ---

    def apply_shots(self, shots):
        return self.apply(_with_shots(self.project, shots))

    def next_picture(self, shot_id):
        """The shot after this one, if it shows the same action from another place, or None."""
        shots = self.project["shots"]
        after = shots[[s["id"] for s in shots].index(shot_id) + 1:][:1]
        return after[0] if after and after[0].get("goes_on") is not None else None

    def change_shot(self, shot_id, **values):
        shots, later = [{**s, **values} if s["id"] == shot_id else s for s in self.project["shots"]], self.next_picture(shot_id)
        if later and "seconds" in values:
            n = shots.index(later)
            shots[n - 1:n + 1] = _move_cut({**shots[n - 1], "seconds": self.shot(shot_id)["seconds"]}, later, values["seconds"])
            return self.apply_shots(shots)
        if "seconds" in values:
            original = self.shot(shot_id)
            if original and "sfx" in original and "sfx" not in values:
                revised = next(s for s in shots if s["id"] == shot_id)
                revised["sfx"] = deepcopy(original["sfx"])
                retime_tracks(revised, formats.shot_frames(original), formats.shot_frames(revised))
            return self.apply_shots(shots)
        return self.apply({**self.project, "shots": shots})

    def light_shot(self, shot_id, words):
        """words: what differs from the light of the place, or None."""
        return self.apply({**self.project, "shots": [{**{key: value for key, value in s.items() if key != "light"}, **({"light": words} if words else {})} if s["id"] == shot_id else s for s in self.project["shots"]]})

    def feel(self, shot_id, who, feels, more=(), since=None):
        """Somebody feels something else from now on, in every picture of the same action. since: when the feeling that changes begins, on the clock of this picture, or None for whoever has none yet."""
        same, clock, begins = together(self.project["shots"], shot_id), 0.0, {}
        for shot in self.project["shots"]:
            if shot["id"] in same:
                begins[shot["id"]] = clock - (shot.get("goes_on") or 0)
                clock = begins[shot["id"]] + shot["seconds"]
        moment = begins[shot_id] + since if since is not None else -1.0

        def felt(shot):
            if "faces" not in shot:
                return shot
            begin = begins[shot["id"]]
            if since is None:
                new = {"who": who, "feels": feels, "start": round(moment - begin, 3), "more": list(more)}
                return _feels_too(shot, [new])
            rows = [{**row, "feels": feels, "more": list(more)} if row["who"] == who and abs(row["start"] + begin - moment) <= .06 else row for row in shot["faces"]]
            return {**shot, "faces": rows}
        return self.apply({**self.project, "shots": [felt(shot) if shot["id"] in same else shot for shot in self.project["shots"]]})

    def without_effect(self, shot_id, number):
        """Takes away an effect that was made for this film, from every picture of the same action."""
        gone, same = self.shot(shot_id)["shows"][number]["effect"], together(self.project["shots"], shot_id)
        return self.apply({**self.project, "shots": [{**s, "shows": [row for row in s["shows"] if row["effect"] != gone]} if s["id"] in same and s.get("shows") else s for s in self.project["shots"]]})

    def delete_shot(self, shot_id):
        """Takes a shot out together with its line. If the next one shows the same action, it takes over this part of it, or a kick would be missing."""
        gone, later = self.shot(shot_id), self.next_picture(shot_id)
        shots = [s for s in self.project["shots"] if s["id"] != shot_id]
        if later:
            shift, before = gone["seconds"] - later["goes_on"], gone.get("goes_on")
            moved = round(shift * FPS)
            cues = [*_cues(gone, max(0, -moved)), *_cues(later, max(0, moved) if shift >= 0 or before is None else 0)]
            if shift >= 0 or before is None:  # it begins where the other one began
                shift = max(0, shift)
                whole = {**_later(later, shift), "seconds": round(later["seconds"] + shift, 4)}
                whole["actions"] = [*gone.get("actions", []), *whole["actions"]]
                whole = _feels_too(_flies_too(whole, gone.get("shows", [])), gone.get("faces", []))
                whole = {**{key: value for key, value in whole.items() if key != "goes_on"}, **({"goes_on": before} if before is not None else {})}
            else:  # it shows the whole part once more already
                whole = {**later, "actions": [*_later(gone, -shift)["actions"], *later.get("actions", [])], "goes_on": round(min(1, before - shift), 4)}
            shots = [_cued(whole, cues) if s is later else s for s in shots]
        return self.apply({**self.project, "shots": shots, "lines": [l for l in self.project["lines"] if l["id"] != gone.get("line")]})

    def change_character(self, character_id, **values):
        people = [{**c, **values} if c["id"] == character_id else c for c in self.project["characters"]]
        old = next(c for c in self.project["characters"] if c["id"] == character_id)
        project = {**self.project, "characters": people}
        if any(k in values and old.get(k, "") != values[k] for k in ("language", "voice_brief")):
            for person in people:
                if person["id"] == character_id:
                    person.pop("audition", None)
            def switch(line):
                if line["who"] != character_id:
                    return line
                archived = [*line.get("previous_takes", []), *line.get("takes", [])]
                return {**line, "take": None, "takes": [], "previous_takes": archived}
            project["lines"] = [switch(line) for line in project["lines"]]
        return self.apply(project)

    def add_take(self, line_id, take):
        """The new version is used at once. Only the last three are listed. Files stay, so undo always works."""
        def update(line):
            if line["id"] != line_id:
                return line
            current = [t for t in line.get("takes", []) if t.get("said") == said(line)]
            fits = take["said"] == said(line)  # the words may have changed while the voice was being made
            if not fits:
                return line
            keep = current[-(MAX_TAKES - 1):]
            archive = [*line.get("previous_takes", []), *(t for t in line.get("takes", []) if t not in keep)]
            return {**line, "takes": [*keep, take], "take": take["id"], "previous_takes": archive}
        people = self.project["characters"]
        if "cast" in take:
            line = self.line(line_id)
            if not line or take["said"] != said(line):
                return False
            person = next(c for c in people if c["id"] == line["who"])
            if casting_key(person, take["model"]) != take["cast"]["key"]:
                return False
            saved = saved_voice(person, take["model"])
            if take.get("voice_brief", "") != person.get("voice_brief", "") or saved and saved["speaker"] != take["cast"]["speaker"]:
                return False
            casts = {**person.get("casts", {}), take["cast"]["key"]: take["cast"]}
            people = [{**c, "cast": take["cast"], "casts": casts} if c == person else c for c in people]
        return self.apply({**self.project, "characters": people, "lines": [update(line) for line in self.project["lines"]]})

    def use_take(self, line_id, take_id):
        lines = [{**l, "take": take_id} if l["id"] == line_id else l for l in self.project["lines"]]
        return self.apply({**self.project, "lines": lines})

    def lengthen_shot(self, shot_id, needed):
        return self.apply(_fit_voices(self.project, {shot_id: needed}))

    def set_auto_lengthen(self, enabled):
        project = measured_voices(self.folder, self.project) if enabled and self.folder else self.project
        return self.apply(dict(project, auto_lengthen=enabled))

    def prepare_render(self):
        """Reconcile old or replaced recordings on the UI thread, before taking a render snapshot."""
        if self.folder and self.project["lines"]:
            return self.apply(measured_voices(self.folder, self.project))
        return False

    # --- rendering ---

    @property
    def job_folder(self):
        return self.place() / "render"

    def build(self, mode, shots=None, *, memory=None, leave=()):
        return build_job(self.place(), self.job_folder, mode, shots, memory=memory, leave=leave)

    def finished(self, job):
        """IDs of the shots whose pictures for exactly this version are already on disk."""
        out = self.job_folder / job["output"] / job["mode"]
        def done(shot):
            place = out / f"{shot['id']}-{shot['key'][:10]}"
            if job["mode"] != "still":
                return completed(place, shot, MOVES_VERSION) is not None
            try:
                record = json.loads(place.with_suffix(".json").read_text(encoding="utf-8"))
                return record == dict(key=shot["key"], moves=MOVES_VERSION, image=fingerprint(place.with_suffix(".png")))
            except (ValueError, OSError):
                return False

        return {shot["id"] for shot in job["shots"] if done(shot)}

    # What was drawn from which version of the project, so that the app can tell when a picture or the film is old.

    def _marks(self):
        try:
            marks = json.loads((self.folder / "render/made.json").read_text(encoding="utf-8"))
            return {"film": dict(marks["film"]), "shots": {shot: {key: str(m[key]) for key in ("mark", "file", "note") if key != "note" or key in m} for shot, m in marks.get("shots", {}).items()}}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {"film": {}, "shots": {}}

    @staticmethod
    def _mark(project, shot_id=None):
        """A short name for everything that changes the film, or one shot of it."""
        shots = [s for s in project["shots"] if shot_id in (None, s["id"])]
        lines = [l for l in project["lines"] if shot_id is None or any(s.get("line") == l["id"] for s in shots)]
        cast = {c["id"]: c for c in project["characters"]}
        design = [[continuity.actor_for_shot(project, shot, {"id": i, "source": cast.get(i, {}).get("source")})
                   for i in formats.visible_ids(shot, project["characters"])] for shot in shots]
        style = project.get("style", formats.DEFAULT_STYLE) if any("look" not in s for s in shots) else formats.DEFAULT_STYLE
        made = [made_for(project, shot) for shot in shots]
        if any(shot.get("goes_on") is not None for shot in project["shots"]):  # one action over several shots
            played = takes([formats.full_shot(shot) for shot in project["shots"]])
            made.append([played[shot["id"]] for shot in shots])
        if shot_id is not None:
            shots = [{k:v for k,v in shot.items() if k not in ("sfx", "tension")} for shot in shots]
        return digest([[project["title"], SOUND_VERSION] if shot_id is None else "", style, project["seed"],
                       shots, lines, design, *design_inputs({**project, "shots": shots}), *([made] if any(made) else [])])[:16]

    def remember_made(self, project, job):
        """`project` is what Blender was given. The user may have gone on changing it since then. The job has `notes`, {shot: sentence}, if a camera could not do what the words say."""
        marks, out = self._marks(), f"{job['output']}/{job['mode']}"
        for shot in job["shots"]:
            if "render" in job and shot["id"] not in job["render"]:
                continue
            place, before = f"{out}/{shot['id']}-{shot['key'][:10]}", marks["shots"].get(shot["id"], {})
            marks["shots"][shot["id"]] = made = {"mark": self._mark(project, shot["id"]), "file": f"{place}.png" if job["mode"] == "still" else f"{place}/{shot['frames'] // 2 + 1:04}.png"}
            note = job.get("notes", {}).get(shot["id"]) or (before.get("note") if before.get("mark") == made["mark"] else None)  # nothing was drawn again, so nothing was said again
            if note:
                made["note"] = note
        if job["mode"] != "still" and ("render" not in job or job.get("assembled")):
            marks["film"][job["mode"]] = self._mark(project)
        write_json(self.job_folder / "made.json", marks)
        if job["mode"] != "still":  # somebody has seen the film now, so nothing in it changes by itself any more
            self.leave(*(shot["id"] for shot in job["shots"] if shot["id"] in job.get("render", [shot["id"]])), seen=project)

    # --- quick drawings: what is weak in a shot is put right before the film is drawn ---

    FILMED = ("view", "camera", "light", "focus_on", "shows")  # how a shot is filmed

    def _looks(self):
        """{shot ID: {"words": how the shot was filmed when it was judged, "before": the same before a correction, "was": what the correction has changed, "faults", "left": it stays as it is}}"""
        try:
            looks = json.loads((self.folder / "render/looks.json").read_text(encoding="utf-8"))
            return {shot: {"words": str(one["words"]), "before": str(one["before"]), "left": one["left"] is True, "was": {key: value for key, value in one["was"].items() if key in self.FILMED},
                           "faults": [(name, str(who), str(other)) for name, who, other in one["faults"] if name in FAULTS]} for shot, one in looks.items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {}

    @staticmethod
    def _words(project):
        """{shot ID: a short name for how a shot is filmed and what happens in it}. Its length and its voice do not count."""
        shots, looks = [formats.full_shot(shot) for shot in project["shots"]], {c["id"]: c.get("source") for c in project["characters"]}
        played, place = takes(shots), design_inputs(project)
        def framing(shot):
            words = {key: shot.get(key) for key in (*Store.FILMED, "begins", "marks", "visible", "holds", "effects")}
            if shot.get("shine"):  # keep the review records of older films valid
                words["shine"] = True
            return words
        return {shot["id"]: digest([framing(shot), played[shot["id"]][2],
                                    [looks.get(i) for i in formats.visible_ids(shot, project["characters"])], place, made_for(project, shot)])[:16] for shot in shots}

    def to_check(self):
        """The shots of the director that nobody has looked at yet in the way in which they are filmed now. A film from before there was a word for the tension stays as it is."""
        looks, words = self._looks() if self.folder else {}, self._words(self.project)
        known = lambda shot: (looks[shot]["words"], looks[shot]["before"]) if shot in looks else ()
        return [shot["id"] for shot in self.project["shots"] if "view" in shot and shot.get("tension") and words[shot["id"]] not in known(shot["id"])]

    def left(self):
        """The shots that somebody has filmed by hand, or that somebody has seen in a film. They are judged, but they stay as they are."""
        return [shot for shot, one in self._looks().items() if one["left"]]

    def leave(self, *shots, seen=None):
        """These shots stay as they are. seen: the project whose film somebody has seen, so nobody needs quick drawings of them any more."""
        looks, words = self._looks(), self._words(seen) if seen else {}
        for shot in shots:
            known = looks.get(shot, {"words": "", "before": "", "was": {}, "faults": []})
            if shot in words and words[shot] not in (known["words"], known["before"]):
                known = {"words": words[shot], "before": "", "was": {}, "faults": []}
            looks[shot] = {**known, "left": True}
        write_json(self.job_folder / "looks.json", looks)

    def forget_looks(self):
        """A new script has new shots, also where they have the same number."""
        if self.folder:
            (self.folder / "render/looks.json").unlink(missing_ok=True)

    def take_advice(self, found, asked=None):
        """Weak shots get the words that help, all in one step for undo. Returns the IDs of these shots.

        found: what the renderer says about its quick drawings, one dict for each shot. asked: the project that it has drawn. Whatever somebody has changed since then stays."""
        project, looks, marks = self.project, self._looks(), self._marks()
        before, drawn = self._words(project), self._words(asked or project)
        found = [one for one in found if one["shot"] in before and before[one["shot"]] == drawn.get(one["shot"])]
        problems, was = set(formats.check_project(project)), {}
        for one in found:
            shot, words = next(shot for shot in project["shots"] if shot["id"] == one["shot"]), one.get("words") or {}
            new = {**shot, **({"view": words["view"], "camera": nearest(words["view"])} if "view" in words else {}), **({"focus_on": words["focus"][0]} if "focus" in words else {}), **{key: words[key] for key in ("light", "shows") if words.get(key)}}
            new = {key: value for key, value in new.items() if words.get(key, True)}
            after = {**project, "shots": [new if s is shot else s for s in project["shots"]]}
            if new != shot and _wrong(after, PROJECT) is None and not set(formats.check_project(after)) - problems:
                project, was[shot["id"]] = after, {key: shot.get(key) for key in self.FILMED}
        self.apply(project)
        after = self._words(self.project)
        for one in found:
            name, faults = one["shot"], sorted(one["faults"].items(), key=lambda pair: -pair[1][0]) if one["total"] >= WEAK else ()
            looks[name] = {"words": after[name], "before": before[name], "was": was.get(name, {}), "left": looks.get(name, {}).get("left", False), "faults": [[fault, *row[1:]] for fault, row in faults if row[0] >= .2]}
            marks["shots"][name] = {"mark": self._mark(self.project, name), "file": f"{one['place']}/2.png"}  # until the film is drawn, these are its pictures
        write_json(self.job_folder / "made.json", marks)
        write_json(self.job_folder / "looks.json", looks)
        return list(was)

    def advice(self):
        """{shot ID: (what is or was weak in it, in words, whether it was corrected)}, as long as a shot is still filmed in the same way."""
        looks = self._looks() if self.folder else {}
        words, names = self._words(self.project) if looks else {}, {c["id"]: c["name"] for c in self.project["characters"]}
        name = lambda who: names.get(who, "somebody")
        return {shot: (", ".join(FAULTS[fault].format(who=name(who), other=name(other)) for fault, who, other in one["faults"]), bool(one["was"]))
                for shot, one in looks.items() if one["faults"] and one["words"] == words.get(shot)}

    def without_advice(self, shot_id):
        """Films a shot again as the director wanted it, and leaves it like that."""
        was = self._looks().get(shot_id, {}).get("was")
        if not was:
            return False
        self.leave(shot_id)
        return self.apply({**self.project, "shots": [{**{key: value for key, value in shot.items() if key not in self.FILMED}, **{key: value for key, value in was.items() if value is not None}} if shot["id"] == shot_id else shot for shot in self.project["shots"]]})

    def camera_note(self, shot_id):
        """What the renderer had to change about the camera of a shot as it is now, or None."""
        made = self._marks()["shots"].get(shot_id, {}) if self.folder else {}
        return made.get("note") if made and made["mark"] == self._mark(self.project, shot_id) else None

    def film(self, mode=None):
        """The newest finished film, also from an earlier day, or None."""
        films = [self.folder / "render/out" / mode / "film.mp4" for mode in ([mode] if mode else ("preview", "final"))] if self.folder else []
        return max((f for f in films if f.is_file()), key=lambda f: f.stat().st_mtime, default=None)

    def film_is_current(self, mode=None):
        film = self.film(mode)
        return film is not None and not self.lines_without_voice() and self._marks()["film"].get(film.parent.name) == self._mark(self.project)

    def picture(self, shot_id):
        """(the last picture that was drawn of a shot or None, it shows the shot as it is now). The film counts too: its middle picture is taken."""
        render = self.folder / "render" if self.folder else None
        made = self._marks()["shots"].get(shot_id) if render else None
        if made and (render / made["file"]).is_file() and (render / made["file"]).resolve().is_relative_to(render.resolve()):
            return render / made["file"], made["mark"] == self._mark(self.project, shot_id)
        if not render:
            return None, False
        films = [frames[len(frames) // 2] for frames in (sorted(f.glob("*.png")) for f in render.glob(f"out/*/{shot_id}-*/")) if frames]
        return max([*render.glob(f"out/still/{shot_id}-*.png"), *films], key=lambda p: p.stat().st_mtime, default=None), self.film_is_current()


def poster(folder):
    """A picture for a film in a list, or None."""
    folder = Path(folder)
    found = [*folder.glob("render/out/still/*.png"), *folder.glob("render/out/*/*/0024.png"), *folder.glob("characters/*.png")]
    return found[0] if found else None


def _free_folder(home, title):
    plain = "".join(c if c.isascii() and c.isalnum() else "-" for c in title.lower()).strip("-")
    plain = "-".join(filter(None, plain.split("-")))[:40] or "film"
    number, folder = 1, Path(home) / plain
    while folder.exists():
        number += 1
        folder = Path(home) / f"{plain}-{number}"
    return folder
