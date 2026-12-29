"""The project format, the shot plan format and their checks.

Standard library only: the app, the tests and Blender's own Python all import this.
Every check returns a list of plain sentences. An empty list means "fine".
"""

import json
import math
import re
import wave
from pathlib import Path

try:
    from . import motion, world
    from . import place as places
    from .sfx import check_sfx
    from .cues import reading
    from .design import check_design
    from .effect import check_shown
    from .face import check_faces
    from .light import check_light
    from .tension import check_tension
    from .view import check_view
except ImportError:  # inside Blender these files are not a package
    import motion
    import place as places
    from sfx import check_sfx
    import world
    from cues import reading
    from design import check_design
    from effect import check_shown
    from face import check_faces
    from light import check_light
    from tension import check_tension
    from view import check_view

FPS = 24
MIN_SHOT, MAX_SHOT = 1.0, 8.0
# The planner proposes short shots. Dialogue can run on, within the renderer's
# four-digit frame numbering, when a recording needs more time.
MAX_DIALOGUE = 9999 / FPS
SHORTEST = .4  # seconds, for a shot in which nobody speaks
DEFAULT_MAX_SECONDS = None  # JSON null lets the story determine the running time.
LANGUAGES = {
    "hi-IN": "Hindi", "mr-IN": "Marathi", "bn-IN": "Bengali", "gu-IN": "Gujarati", "kn-IN": "Kannada",
    "ml-IN": "Malayalam", "od-IN": "Odia", "pa-IN": "Punjabi", "ta-IN": "Tamil", "te-IN": "Telugu", "en-IN": "English",
}
# Where each script starts in Unicode. Used to notice a line in the wrong script, or with no words at all.
SCRIPTS = {"hi-IN": 0x0900, "mr-IN": 0x0900, "bn-IN": 0x0980, "pa-IN": 0x0A00, "gu-IN": 0x0A80, "od-IN": 0x0B00,
           "ta-IN": 0x0B80, "te-IN": 0x0C00, "kn-IN": 0x0C80, "ml-IN": 0x0D00}
# IDs become file names, so they are kept to a safe alphabet.
ID = re.compile(r"[a-z][a-z0-9_]{0,31}")
COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
SAFE_FILE = re.compile(r"(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*")

CATALOGUE = json.loads(Path(__file__).with_name("catalogue.json").read_text(encoding="utf-8"))
DEFAULT_STYLE = "cel"  # a project without a style looks like this
SHOT_DEFAULTS = {"line": None, "line_start": 0.2, "strength": 0.6, "actions": [], "effects": []}


def is_id(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float("inf")


def in_script(text, language):
    """True if the text has letters, and most of them belong to the language's script."""
    letters = [c for c in text if c.isalpha()]
    start = SCRIPTS.get(language)
    own = letters if start is None else [c for c in letters if start <= ord(c) < start + 0x80]
    return bool(letters) and len(own) > len(letters) / 2


def shot_frames(shot):
    return round(shot["seconds"] * FPS)


def speech_frames(shot, seconds):
    """First free frame after the entire recording, using the mixer's start frame."""
    return round(shot.get("line_start", SHOT_DEFAULTS["line_start"]) * FPS) + math.ceil(seconds * FPS - 1e-10)


def voice_seconds(path, shot_id):
    """Check the actual PCM payload before drawing. A header alone can outlive a failed copy."""
    try:
        with wave.open(str(path), "rb") as audio:
            count, rate = audio.getnframes(), audio.getframerate()
            if not count or not rate or audio.getsampwidth() != 2 or audio.getnchannels() not in (1, 2):
                raise wave.Error("expected non-empty mono or stereo 16-bit PCM")
            audio.setpos(count - 1)
            if len(audio.readframes(1)) != 2 * audio.getnchannels():
                raise wave.Error("incomplete samples")
            return count / rate
    except (OSError, EOFError, wave.Error, ValueError) as error:
        raise ValueError(f"{shot_id}: cannot read the complete 16-bit WAV. Restore the file or choose another take in Shots.") from error


def full_shot(shot):
    """A shot with every optional field filled in."""
    return {**json.loads(json.dumps(SHOT_DEFAULTS)), **shot}


def menu():
    """Every action that a film can use: the moves of the catalogue, and the words of motion.py."""
    return {**{name: motion.about(name) for name in motion.ACTIONS}, **CATALOGUE["moves"]}


def _known(value, group, where, problems):
    if not isinstance(value, str) or value not in CATALOGUE[group]:
        problems.append(f"{where}: {value!r} is not in the catalogue. Use one of: {', '.join(CATALOGUE[group])}.")
        return False
    return True


def _unique(items, what, problems):
    seen = set()
    for item in items:
        name = item.get("id") if isinstance(item, dict) else None
        if not is_id(name):
            problems.append(f"{what} ID {name!r} must be lower-case letters, digits and _ and start with a letter.")
        elif name in seen:
            problems.append(f"{what} ID {name} is used twice.")
        seen.add(name if isinstance(name, str) else None)
    return seen


def _only(item, allowed, where, problems):
    extra = sorted(set(item) - set(allowed))
    if extra:
        problems.append(f"{where}: unknown field(s) {', '.join(extra)}.")


def check_lines(lines, characters):
    problems = []
    if not isinstance(lines, list) or not all(isinstance(line, dict) for line in lines):
        return ["lines must be a list of objects."]
    _unique(lines, "Line", problems)
    for line in lines:
        where = line.get("id")
        if line.get("who") not in characters:
            problems.append(f"{where}: speaker {line.get('who')!r} is not a character.")
        _known(line.get("direction"), "directions", f"{where} direction", problems)
        if line.get("sound") is not None:
            _known(line["sound"], "sounds", f"{where} sound", problems)
        if not isinstance(line.get("text"), str) or not any(c.isalpha() for c in line["text"]):
            problems.append(f"{where}: the line has no words.")
        elif len(line["text"]) > 300:
            problems.append(f"{where}: the line is longer than 300 characters.")
    return problems


def _check_action(action, where, seconds, characters, problems, known, room):
    """room: how long the action can be seen, also in the shots that go on with it."""
    if not isinstance(action, dict):
        problems.append(f"{where}: every action must be an object.")
        return
    _only(action, ("who", "move", "start", "target", "how"), where, problems)
    who, target = action.get("who"), action.get("target")
    if who not in characters:
        problems.append(f"{where}: {who!r} is not a character.")
    if target is not None and (target not in characters or target == who):
        problems.append(f"{where}: target {target!r} must be the other character.")
    start = action.get("start")
    if not is_number(start) or not 0 <= start < seconds:
        problems.append(f"{where}: start must be between 0 and the shot length.")
        start = None
    if not isinstance(action.get("move"), str) or action["move"] not in known:
        problems.append(f"{where} move: {action.get('move')!r} is not in the catalogue. Use one of: {', '.join(known)}.")
    else:
        move = known[action["move"]]
        if "how" in action:
            problems += [f"{where}: {problem}" for problem in motion.check_how(action["move"], action["how"])]
        elif action["move"] not in CATALOGUE["moves"]:
            problems.append(f"{where}: {action['move']} needs `how`, the wishes of the director. An empty one is fine.")
        if move["kind"] == "attack":
            if target is None:
                problems.append(f"{where}: {action['move']} is an attack and needs a target.")
            if start is not None and move["contact"] is not None and start + move["contact"] >= room:
                problems.append(f"{where}: {action['move']} would land after the shot has ended.")


SHOT_FIELDS = ("sfx", "visible", "marks", "focus_on", "story_time", "exchange", "expressions", "cinematic", "look", "holds", "goes_on", "begins", "view", "light", "shows", "tension", "faces", "shine")


def visible_ids(shot, characters):
    return shot.get("visible", [c["id"] for c in characters])


def _check_stage(shot, characters, problems, things=()):
    where = shot["id"] if "id" in shot else "Shot"
    cast = shot.get("visible", list(characters))
    if (not isinstance(cast, list) or not cast or any(not is_id(i) or i not in characters for i in cast)
            or len(set(cast)) != len(cast)):
        problems.append(f"{where}: choose distinct visible actors from the cast.")
        return characters
    focus = shot.get("focus_on")
    if focus is not None and focus not in cast and not (focus == "@letter" and shot.get("exchange")):
        problems.append(f"{where}: camera subject must be visible.")
    marks = shot.get("marks", {})
    if not isinstance(marks, dict):
        problems.append(f"{where}: positions must be keyed by actor.")
        return cast
    for actor, mark in marks.items():
        if (actor not in cast or not isinstance(mark, dict)
                or any(not is_number(mark.get(k)) or abs(mark[k]) > limit for k, limit in (("x", 50), ("y", 50), ("yaw", 360)))
                or mark.get("look") is not None and (mark["look"] not in cast or mark["look"] == actor)):
            problems.append(f"{where}: check position, facing and sightline for {actor}.")
    expressions = shot.get("expressions", {})
    if not isinstance(expressions, dict) or any(i not in cast or not isinstance(v, str) or v not in CATALOGUE["directions"]
                                                for i, v in expressions.items()):
        problems.append(f"{where}: choose expressions for visible actors.")
    if "look" in shot:
        _known(shot["look"], "styles", where, problems)
    if type(shot.get("cinematic", False)) is not bool:
        problems.append(f"{where}: depth of field must be on or off.")
    exchange = shot.get("exchange")
    if exchange is not None and (not isinstance(exchange, dict) or set(exchange) != {"giver", "receiver"}
                                 or any(i not in cast for i in exchange.values()) or exchange["giver"] == exchange["receiver"]):
        problems.append(f"{where}: select two visible actors for the letter switch.")
    if "story_time" in shot and not is_number(shot["story_time"]):
        problems.append(f"{where}: use a numeric story time.")
    holds = shot.get("holds", {})
    if not isinstance(holds, dict) or any(who not in cast or not isinstance(thing, str) or thing not in things for who, thing in holds.items()):
        problems.append(f"{where}: somebody who is not in the shot holds something, or it holds something that was not made for this film.")
    begins = shot.get("begins", {})
    if not isinstance(begins, dict) or any(who not in cast or posture not in motion.POSTURES for who, posture in begins.items()):
        problems.append(f"{where}: begins says how somebody in the picture is at the start: {', '.join(motion.POSTURES)}.")
    if "view" in shot:
        problems += [f"{where}: {problem}" for problem in check_view(shot["view"])]
        if "begins" not in shot:
            problems.append(f"{where}: a camera in words needs begins, how everybody is at the start.")
    if "light" in shot:
        problems += [f"{where}: {problem}" for problem in check_light(shot["light"])]
    if "shine" in shot and type(shot["shine"]) is not bool:
        problems.append(f"{where}: shine must be true or false.")
    if "shows" in shot:
        problems += [f"{where}: {problem}" for problem in check_shown(shot["shows"], cast)]
    if "faces" in shot:
        problems += [f"{where}: {problem}" for problem in check_faces(shot["faces"], cast)]
    if "tension" in shot:
        problems += [f"{where}: {problem}" for problem in check_tension(shot["tension"])]
    again = shot.get("goes_on")
    if again is not None and (not is_number(again) or not 0 <= again <= 1):
        problems.append(f"{where}: goes_on must be 0 to 1: how many seconds of the shot before are shown again.")
    return cast


def check_shots(shots, line_ids, characters, max_seconds=DEFAULT_MAX_SECONDS, things=()):
    """things: the objects that were made for this film. A shot that `goes_on` shows the action of the shot before from another place."""
    problems, known, things = [], menu(), {thing["id"] for thing in things}
    if not isinstance(shots, list) or not shots or not all(isinstance(shot, dict) for shot in shots):
        return ["There must be at least one shot, and every shot must be an object."]
    _unique(shots, "Shot", problems)
    total, used, before = 0.0, [], None
    for number, raw in enumerate(shots, 1):
        where, shot = raw.get("id"), full_shot(raw)
        _only(raw, ("id", "seconds", "camera", *SHOT_FIELDS, *SHOT_DEFAULTS), where, problems)
        visible = _check_stage(shot, characters, problems, things)
        if shot.get("goes_on") is not None and (before is None or set(before) != set(visible)):
            problems.append(f"{where}: it can only go on with the action of a shot before it that shows the same people.")
        before = visible
        seconds = shot.get("seconds")
        least, most = (MIN_SHOT, MAX_DIALOGUE) if shot["line"] else (SHORTEST, MAX_SHOT)
        if not is_number(seconds) or not least <= seconds <= most:
            problems.append(f"{where}: length must be {least:g} to {most:g} seconds, not {seconds!r}.")
            seconds = most
        try:
            check_sfx(shot.get("sfx", {}), round(seconds * FPS))
        except ValueError as error:
            problems.append(f"{where}: {error}")
        total += seconds
        _known(shot.get("camera"), "cameras", f"{where} camera", problems)
        if not is_number(shot["strength"]) or not 0 <= shot["strength"] <= 1:
            problems.append(f"{where}: strength must be 0 to 1.")
        if not is_number(shot["line_start"]) or not 0 <= shot["line_start"] < seconds:
            problems.append(f"{where}: line_start must be inside the shot.")
        if shot["line"] is not None:
            used.append(shot["line"])
            if shot["line"] not in line_ids:
                problems.append(f"{where}: line {shot['line']!r} does not exist.")
        if not isinstance(shot["effects"], list):
            problems.append(f"{where}: effects must be a list.")
        else:
            for effect in shot["effects"]:
                _known(effect, "effects", f"{where} effect", problems)
        room = seconds
        for later in shots[number:]:
            if not is_number(later.get("goes_on")) or not is_number(later.get("seconds")):
                break
            room += later["seconds"] - later["goes_on"]
        if not isinstance(shot["actions"], list):
            problems.append(f"{where}: actions must be a list.")
        else:
            for place, action in enumerate(shot["actions"], 1):
                _check_action(action, f"{where} action {place}", seconds, visible, problems, known, room)
    for line in line_ids:
        if used.count(line) != 1:
            problems.append(f"Line {line} is used {used.count(line)} times. Every line must be used exactly once.")
    if max_seconds is not None and (not is_number(max_seconds) or max_seconds <= 0):
        problems.append("Choose a positive film length or leave it unlimited.")
    elif max_seconds is not None and total > max_seconds + 1e-6:
        problems.append(f"The film is {total:g} seconds long. The limit is {max_seconds:g}.")
    return problems


ANCHORS = ("head", "neck", "chest", "hips", "leftUpperArm", "leftLowerArm", "leftLowerLeg", "leftFoot")
DETAIL = {"width": (.2, 8), "tip": (.1, 8), "thickness": (.12, 1)}


def check_sculpt(features):
    if not isinstance(features, list) or len(features) > 10:
        return ["Use at most 10 sculpted details."]
    for item in features:
        if (not isinstance(item, dict) or item.get("anchor") not in ANCHORS or type(item.get("mirror")) is not bool
                or not isinstance(item.get("colour"), str) or not COLOUR.fullmatch(item["colour"])
                or any(not is_number(item.get(k)) or not lo <= item[k] <= hi for k, (lo, hi) in DETAIL.items())):
            return ["Check the anchor, colour, mirror flag and width of the sculpted detail."]
        for key in ("start", "bend", "end"):
            point = item.get(key)
            if not isinstance(point, list) or len(point) != 3 or not all(is_number(v) and -45 <= v <= 45 for v in point):
                return ["Each detail needs three 3D control points in centimetres."]
        start = item["start"]
        if sum(v * v for v in start) > (14 if item["anchor"] == "head" else 25) ** 2:
            return ["Start details on the body."]
        for name in ("bend", "end"):
            distance = sum((v - w) ** 2 for v, w in zip(start, item[name]))
            if distance > 30 ** 2 or (name == "end" and distance < .5 ** 2):
                return ["Use a distinct tip and keep the curve within 30 cm of the anchor."]
    return []


PORTRAIT_LIMITS = {"width": (.86, 1.16), "mouth": (.012, .034), "level": (-.077, -.052),
                   "eyes_y": (-.021, .003)}
PORTRAIT_OPTIONS = ("glasses", "beard", "moustache", "tailored", "swept")


def valid_portrait(fit):
    return (isinstance(fit, dict) and set(fit) == {*PORTRAIT_LIMITS, *PORTRAIT_OPTIONS, "shirt"}
            and all(is_number(fit[k]) and lo <= fit[k] <= hi for k, (lo, hi) in PORTRAIT_LIMITS.items())
            and all(type(fit[k]) is bool for k in PORTRAIT_OPTIONS)
            and isinstance(fit["shirt"], str) and COLOUR.fullmatch(fit["shirt"]) is not None)


def check_parts(parts):
    """Choices for the character maker."""
    problems, menu = [], CATALOGUE["parts"]
    if not isinstance(parts, dict):
        return ["parts must be an object."]
    _only(parts, ("body", "hair", "outfit", "pieces", "sculpt", "portrait", *menu["sliders"], *menu["colours"]), "parts", problems)
    if "portrait" in parts and not valid_portrait(parts["portrait"]):
        problems.append("Check facial measurements and clothing colours.")
    problems += check_sculpt(parts.get("sculpt", []))
    for slot in ("body", "hair", "outfit"):
        if not isinstance(parts.get(slot), str) or parts[slot] not in menu[slot]:
            problems.append(f"{slot}: {parts.get(slot)!r} is not available. Use one of: {', '.join(menu[slot])}.")
    pieces = parts.get("pieces", [])
    if not isinstance(pieces, list) or any(not isinstance(p, str) or p not in menu["pieces"] for p in pieces):
        problems.append(f"pieces must be a list from: {', '.join(menu['pieces'])}.")
    elif len(set(pieces)) != len(pieces):
        problems.append("pieces must not repeat.")
    for name, limit in menu["sliders"].items():
        value = parts.get(name, limit["default"])
        if not is_number(value) or not limit["min"] <= value <= limit["max"]:
            problems.append(f"{name} must be {limit['min']} to {limit['max']}.")
    for name, colour in menu["colours"].items():
        value = parts.get(name, colour["default"])
        if not isinstance(value, str) or not COLOUR.fullmatch(value):
            problems.append(f"{name} must be a colour such as #a3262a.")
    return problems


def check_characters(characters):
    problems = []
    if not isinstance(characters, list) or not all(isinstance(c, dict) for c in characters):
        return ["characters must be a list of objects."]
    if not characters:
        problems.append("There must be at least one character.")
    _unique(characters, "Character", problems)
    for character in characters:
        where, source = character.get("id"), character.get("source")
        if not isinstance(character.get("name"), str) or not character["name"].strip():
            problems.append(f"{where}: the character needs a name.")
        if character.get("language") not in LANGUAGES:
            problems.append(f"{where}: language {character.get('language')!r} is not supported.")
        if source is None:
            continue  # not made yet
        kind = source.get("type") if isinstance(source, dict) else None
        if kind in ("maker", "build", "design"):
            problems += [f"{where} {p}" for p in check_generated(source)]
        elif kind == "vrm":
            name = source.get("file")
            if not isinstance(name, str) or not SAFE_FILE.fullmatch(name) or not name.lower().endswith(".vrm"):
                problems.append(f"{where}: the model file must be a .vrm inside the project folder.")
            if source.get("licence_confirmed") is not True:
                problems.append(f"{where}: confirm the licence of the imported model first.")
        else:
            problems.append(f"{where}: unknown character source {kind!r}.")
    return problems


def check_generated(source):
    """Use the same validation for workshop previews, saved actors and films."""
    if not isinstance(source, dict):
        return ["Invalid character source."]
    if "shape_seed" in source and (type(source["shape_seed"]) is not int or not 0 <= source["shape_seed"] < 2**32):
        return ["Invalid character variation."]
    if "contour" in source and source["contour"] not in ("oval", "round", "angular", "square"):
        return ["Invalid facial contour."]
    if "scabbard" in source and type(source["scabbard"]) is not bool:
        return ["Invalid costume accessory."]
    if "assembly" in source and (source.get("type") != "build" or
                                 source["assembly"] not in ("orbit", "theropod", "vessel")):
        return ["Unknown local assembly."]
    if "fitted_from" in source and (not isinstance(source["fitted_from"], str) or
                                    not re.fullmatch("[0-9a-f]{64}", source["fitted_from"])):
        return ["Invalid reusable component ID."]
    for kind, field, validate in (("maker", "parts", check_parts), ("design", "design", check_design),
                                  ("build", "plan", check_build)):
        if source.get("type") == kind:
            return validate(source.get(field))
    return ["Choose a generated character."]


def chosen_take(line):
    """The voice take in use, or None."""
    take = next((take for take in line.get("takes", []) if take["id"] == line.get("take")), None)
    # Older versions could record the literal cue. Keep the file for review
    # but don't export it in place of the intended performance.
    if take and isinstance(line.get("text"), str) and reading(line).effect != take.get("effect"):
        return None
    return take


def check_speech_fits(project):
    """Speech is never cut off. Returns (shot, line, seconds needed) for each shot that is too short."""
    lines = {line["id"]: line for line in project["lines"]}
    short = []
    for shot in map(full_shot, project["shots"]):
        take = chosen_take(lines[shot["line"]]) if shot["line"] in lines else None
        if take and is_number(take.get("seconds")) and 0 < take["seconds"] < 1e6:
            needed = speech_frames(shot, take["seconds"])
            if needed > shot_frames(shot):
                short.append((shot["id"], shot["line"], needed / FPS))
    return short


def check_project(project, *, check_timing=True):
    if not isinstance(project, dict) or project.get("format") != "aniforge.project":
        return ["This is not an AniForge project."]
    if project.get("version") != 1:
        return [f"Project version {project.get('version')!r} is not supported."]
    problems = check_characters(project.get("characters"))
    if problems and not isinstance(project.get("characters"), list):
        return problems
    people = {c.get("id") for c in project["characters"] if isinstance(c, dict)}
    problems += check_lines(project.get("lines"), people)
    if not isinstance(project.get("lines"), list):
        return problems
    line_ids = [line.get("id") for line in project["lines"] if isinstance(line, dict)]
    own = world.check_things(project.get("things", []))
    if own:
        return problems + own
    problems += check_shots(project.get("shots"), line_ids, people, project.get("max_seconds", DEFAULT_MAX_SECONDS), project.get("things", ()))
    if not problems:
        speakers = {line["id"]: line["who"] for line in project["lines"]}
        for shot in project["shots"]:
            if shot.get("line") and speakers[shot["line"]] not in visible_ids(shot, project["characters"]):
                problems.append(f"{shot['id']}: include the speaker in the visible cast.")
    _known(project.get("style", DEFAULT_STYLE), "styles", "Style", problems)
    if "setting" in project:
        problems += check_setting(project["setting"])
    if not isinstance(project.get("seed"), int):
        problems.append("The project needs a whole-number seed.")
    for line in project["lines"]:
        selected = chosen_take(line)
        if selected and (not is_number(selected.get("seconds")) or not 0 < selected["seconds"] < 1e6):
            problems.append(f"{line.get('id')}: invalid voice duration. Choose another take.")
        for take in line.get("takes", []):
            for field in ("file", "mouth"):
                if not isinstance(take.get(field), str) or not SAFE_FILE.fullmatch(take[field]):
                    problems.append(f"{line.get('id')}: take {take.get('id')} has an unsafe {field} path.")
    if not problems and check_timing:
        problems += [(f"{shot} is too short for {line}: it needs {need:g} seconds."
                      if need <= MAX_DIALOGUE else f"{shot}: split {line} or choose a shorter take. It needs {need:g} seconds.")
                     for shot, line, need in check_speech_fits(project)]
    return problems


def new_project(title="Untitled", seed=1):
    return {"format": "aniforge.project", "version": 1, "title": title, "seed": seed, "style": DEFAULT_STYLE,
            "max_seconds": DEFAULT_MAX_SECONDS, "idea": "", "characters": [], "lines": [], "shots": []}


# --- JSON schemas sent to Sarvam 105B as its fixed output format ---
# The model is only asked for what it has to decide. IDs, targets and order come from the app.
# Every list has a maximum, because an open list can run on until the answer is cut off.

_TEXT = {"type": "string", "minLength": 1}


def _object(**properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def _list(items, low, high):
    return {"type": "array", "items": items, "minItems": low, **({"maxItems": high} if high is not None else {})}


def _one_of(names):
    return {"type": "string", "enum": list(names)}


def _maybe(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def _number(low, high):
    return {"type": "number", "minimum": low, "maximum": high}


def _acting():
    return {"direction": _one_of(CATALOGUE["directions"]), "sound": _maybe(_one_of(CATALOGUE["sounds"]))}


LANDMARKS = ("viaduct", "platform", "tower", "house", "pagoda", "arch", "column", "wall", "beam", "pine", "tree", "bamboo", "peak",
             "crystal", "rock", "lantern", "cloud", "sun", "moon", "stars", "water", "sign", "sailboat", "lighthouse", "profile")
SURFACES = ("stone", "wood", "grass", "sand", "snow", "metal", "water")
LAYOUT = {"x": (-14, 14), "depth": (4, 24), "base": (-3, 14), "height": (.1, 18),
          "width": (.1, 20), "span": (0, 40), "count": (1, 24)}
LIGHT = {"sun": (-75, 75), "ink": (.55, 1.8), "shade": (.3, 1.3)}


ART = {"saturation": (.55, 1.3), "threshold": (.14, .62), "bloom": (0, .65), "hold": (1, 3)}


def setting_schema():
    colour = {"type": "string", "pattern": f"^{COLOUR.pattern}$"}
    dimensions = {name: _number(*limits) for name, limits in LAYOUT.items()}
    dimensions["count"]["type"] = "integer"
    layer = _object(kind=_one_of(LANDMARKS), colour=colour, **dimensions,
                    profile=_list(_number(.01, 1), 0, 12))
    art = _object(outline=colour, rim=colour, **{k: _number(*limits) for k, limits in ART.items()})
    art["properties"]["hold"]["type"] = "integer"
    return _object(name=_TEXT, art=art, sky=colour, horizon=colour, ground=colour, surface=_one_of(SURFACES),
                   **{name: _number(*limits) for name, limits in LIGHT.items()}, layers=_list(layer, 1, 12))


def check_setting(place):
    def colour(value):
        return isinstance(value, str) and COLOUR.fullmatch(value)

    def within(item, limits):
        return all(is_number(item.get(k)) and low <= item[k] <= high for k, (low, high) in limits.items())

    if not isinstance(place, dict) or not isinstance(place.get("name"), str) or not 1 <= len(place["name"].strip()) <= 160:
        return ["Give the location a short name."]
    if place.get("surface") not in (*SURFACES, *(places.GROUNDS if "place" in place else ())) or not within(place, LIGHT) or not all(colour(place.get(c)) for c in ("sky", "horizon", "ground")):
        return ["Check the surface, lighting and hex colours of the location."]
    if "art" in place:
        art = place["art"]
        if (not isinstance(art, dict) or not within(art, ART) or type(art.get("hold")) is not int
                or not colour(art.get("outline")) or not colour(art.get("rim"))):
            return ["Check ink and rim colours, shadow threshold, saturation, glow and held frames."]
    if "place" in place:  # described in words, and not as layers of simple shapes
        return places.check_place(place["place"]) + (["A place in words has no layers."] if "layers" in place else [])
    layers = place.get("layers")
    if not isinstance(layers, list) or not 1 <= len(layers) <= 12:
        return ["Use 1 to 12 layers of scenery."]
    for i, layer in enumerate(layers, 1):
        if (not isinstance(layer, dict) or layer.get("kind") not in LANDMARKS or not colour(layer.get("colour"))
                or type(layer.get("count")) is not int or not within(layer, LAYOUT)):
            return [f"Location layer {i} needs a supported shape, colour and dimensions within {LAYOUT}."]
        profile = layer.get("profile", [])
        if (not isinstance(profile, list) or len(profile) > 12
                or (layer["kind"] == "profile" and len(profile) < 2)
                or any(not is_number(v) or not .01 <= v <= 1 for v in profile)):
            return [f"Layer {i} needs 2 to 12 profile widths between .01 and 1 for a custom shape."]
    return []


def story_schema(people, low, high, separate_set=False):
    """`people` is how many characters, `low` and `high` how many lines.

    Choose the visual treatment and compose a location in the same pass as the story.
    """
    character = _object(name=_TEXT, description=_TEXT, voice_brief=_TEXT)
    line = _object(who=_number(1, people) | {"type": "integer"}, **_acting(), meaning=_TEXT)
    return _object(title=_TEXT, story=_TEXT, style=_one_of(CATALOGUE["styles"]), conflict=_one_of(["fight", "conversation"]),
                   **({} if separate_set else {"setting": setting_schema()}), characters=_list(character, people, people), lines=_list(line, low, high))


def words_schema(line_ids, language):
    """Each line is copied in English first. Asked for the translation alone, 105B often left it empty."""
    return _object(**{line: _object(english=_TEXT, **{language.lower(): _TEXT}) for line in line_ids})


def _shot(people):
    """Every shot has the same fields in the same order, and no list in it needs a minimum.

    When the format forbids what 105B wants to write next, it writes blank space until it is cut off.
    So the format stays easy to follow, and the app checks the rest afterwards.
    """
    # Alone on screen there is nobody to hit.
    moves = [name for name, move in CATALOGUE["moves"].items() if len(people) > 1 or move["kind"] != "attack"]
    action = _object(who=_one_of(people), move=_one_of(moves), start=_number(0, MAX_SHOT))
    stage = {}
    if len(people) > 2:
        action = _object(**action["properties"], target=_maybe(_one_of(people)))
        stage = dict(visible=_list(_one_of(people), 1, len(people)), focus_on=_maybe(_one_of(people)))
    return _object(**stage, seconds=_number(MIN_SHOT, MAX_SHOT), camera=_one_of(CATALOGUE["cameras"]), actions=_list(action, 0, max(4, len(people) * 2)),
                   effects=_list(_one_of(CATALOGUE["effects"]), 0, 4), strength=_number(0, 1))


def shots_schema(people, slots):
    """One shot for each named place in the film. The app decides the places and their order."""
    return _object(**{slot: _shot(people) for slot in slots})


def edit_schema(people, has_line):
    """The line is always sent back in full. Given the choice, 105B says "no change" even when there is one."""
    line = {"line": _object(**_acting(), meaning=_TEXT, text=_TEXT)} if has_line else {}
    return _object(summary=_TEXT, **line, shot=_shot(people))


def parts_schema():
    menu = CATALOGUE["parts"]
    slots = {slot: _one_of(menu[slot]) for slot in ("body", "hair", "outfit")}
    sliders = {n: _number(s["min"], s["max"]) for n, s in menu["sliders"].items()}
    colours = {name: {"type": "string", "pattern": f"^{COLOUR.pattern}$"} for name in menu["colours"]}
    pieces = _list(_one_of(menu["pieces"]), 0, len(menu["pieces"]))
    # Naming the slot for every single wish is what makes the model admit that some have none.
    point = _list(_number(-45, 45), 3, 3)
    feature = _object(anchor=_one_of(ANCHORS), start=point, bend=point, end=point,
                      **{k: _number(*limits) for k, limits in DETAIL.items()}, colour=colours["piece_colour"], mirror={"type": "boolean"})
    places = [*slots, "pieces", "sculpt", *sliders, *colours, "nothing"]
    wishes = _list(_object(wish=_TEXT, expressed_by=_one_of(places), nearest=_TEXT), 1, 10)
    return _object(wishes=wishes, parts=_object(**slots, pieces=pieces, sculpt=_list(feature, 0, 10), **sliders, **colours))


# Construction plans are data. These bounds also apply to jobs opened directly by Blender.
MOTIONS = ("body", "head", "jaw", "left_arm", "right_arm", "left_leg", "right_leg",
           "left_wing", "right_wing", "tail", "ear", "fixed", "focus", "orbit", "disk", "hinge",
           "left_thigh", "right_thigh", "left_shin", "right_shin", "left_paw", "right_paw")
SHAPES = world.SHAPES
FINISHES = ("cel", "facet", "light", "eye")
MAX_BONES, MAX_FORMS = 24, 48


def build_schema():
    name = {"type": "string", "maxLength": 32}
    xyz = _number(-300, 300)
    bone = _object(name=name, parent=name, pivot=_list(xyz, 3, 3), motion=_one_of(MOTIONS))
    form = _object(bone=name, mirror=name, shape=_one_of(SHAPES), finish=_one_of(FINISHES),
                   colour={"type": "string", "pattern": f"^{COLOUR.pattern}$"},
                   points=_list(_list(xyz, 3, 5), 2, 32),
                   triangles=_list(_list({"type": "integer", "minimum": 0, "maximum": 31}, 3, 3), 0, 48))
    return _object(bones=_list(bone, 2, MAX_BONES), forms=_list(form, 3, MAX_FORMS))


def check_build(plan):
    """Validate the entire hierarchy and geometry before making any Blender data."""
    if not isinstance(plan, dict) or set(plan) != {"bones", "forms"}:
        return ["Use bones and forms only."]
    bones, forms = plan["bones"], plan["forms"]
    if not isinstance(bones, list) or not 2 <= len(bones) <= MAX_BONES or not isinstance(forms, list) or not 3 <= len(forms) <= MAX_FORMS:
        return [f"Use 2 to {MAX_BONES} bones and 3 to {MAX_FORMS} forms."]
    parents = {}
    for i, b in enumerate(bones):
        if (not isinstance(b, dict) or set(b) != {"name", "parent", "pivot", "motion"}
                or not is_id(b["name"]) or b["name"] in parents or not world.is_vector(b["pivot"], 3)
                or not isinstance(b["parent"], str) or b["motion"] not in MOTIONS
                or (i == 0 and (b["parent"] or b["motion"] != "body"))
                or (i > 0 and (b["parent"] not in parents or b["motion"] == "body"))):
            return [f"Bone {i} needs a unique lowercase ID, an earlier parent and a valid pivot. First bone is body with an empty parent."]
        parents[b["name"]] = b["parent"]
    motions = {b["name"]: b["motion"] for b in bones}
    if sum(m in ("head", "focus") for m in motions.values()) != 1:
        return ["Give exactly one bone head motion or use a focus for a headless character."]
    for side in ("left", "right"):
        chain = [side + suffix for suffix in ("_thigh", "_shin", "_paw")]
        if any(m in chain for m in motions.values()):
            names = [key for key, m in motions.items() if m in chain]
            if ([motions[k] for k in names] != chain or parents[names[1]] != names[0]
                    or parents[names[2]] != names[1] or parents[names[0]] != bones[0]["name"]):
                return ["A stepping leg needs a thigh, shin and paw in order from the body."]
            pivots = [b["pivot"] for b in bones if b["name"] in names]
            if any(sum((a-b)**2 for a,b in zip(i,j)) < .01 for i,j in zip(pivots,pivots[1:])):
                return ["Give the stepping leg distinct joints."]
    if ("left_thigh" in motions.values()) != ("right_thigh" in motions.values()):
        return ["Give a biped both stepping legs."]
    used = set()
    for i, form in enumerate(forms):
        if (not isinstance(form, dict) or set(form) != {"bone", "mirror", "shape", "finish", "colour", "points", "triangles"}
                or not isinstance(form["bone"], str) or form["bone"] not in parents or not isinstance(form["mirror"], str)
                or (form["mirror"] and form["mirror"] not in parents) or form["shape"] not in SHAPES
                or form["finish"] not in FINISHES or not isinstance(form["colour"], str) or not COLOUR.fullmatch(form["colour"])):
            return [f"Check bone, mirror, shape, finish and hex colour of form {i}."]
        used.update([form["bone"], form["mirror"]])
        problems = world.check_shape(form, i)
        if problems:
            return problems
    for b in reversed(bones):
        if b["name"] in used:
            used.add(b["parent"])
        elif b["motion"] in ("head", "orbit", "disk", "hinge") or b["motion"].endswith(("_thigh", "_shin", "_paw")):
            return [f"Attach geometry to the {b['motion']}."]
    return []
