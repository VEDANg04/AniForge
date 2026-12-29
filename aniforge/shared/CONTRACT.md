# The contract between the two laptops

Status: **draft, waiting for the Windows side to review.** After that, both people agree before anything in `shared/` changes.

## What the Mac side delivers

A job folder, built by `python -m aniforge.shared.job PROJECT_DIR JOB_DIR --mode still|preview|final`.

```text
job/
  job.json
  characters/   imported .vrm files
  audio/        one WAV for each spoken line
  mouth/        one JSON for each spoken line
  out/          made by the renderer, kept between runs
```

`job.json` has already passed every check in `formats.py`. The important fields:

| Field | Meaning |
|---|---|
| `mode`, `resolution`, `fps` | `still` is one picture per shot, `preview` is small, `final` is 1920×1080 |
| `style` | One name from `styles` in `catalogue.json`: how the whole film is drawn. Without it: `cel` |
| `setting` | Optional location plan with `layers` or with `place`, and optional `art`. Validate with `check_setting` |
| `setting.place.painted` | Optional boolean. New word-based places opt in to painted scenery. False or absent keeps the earlier set, beams and bloom. Editing an existing place preserves its choice. |
| `render` | The shot IDs to render in this run. Other shots are only listed for timing |
| `characters[].source` | `{"type": "maker", "parts": {...}}`, `{"type": "design", "design": {...}}`, `{"type": "build", "plan": {...}}` or `{"type": "vrm", "file": "characters/..."}` |
| `shots[].frames`, `first_frame` | Shot length, and its place in the film |
| `shots[].visible` | Optional ordered actor IDs for this shot. Omission preserves the original cast and order |
| `shots[].marks` | Position per actor with x, y, yaw and optional look target |
| `shots[].focus`, `focus_on`, `speaker` | Camera subject IDs, optional override including `@letter`, and the speaker when focus is independent |
| `shots[].exchange`, `expressions` | Optional giver and receiver IDs and direction per actor |
| `shots[].look`, `cinematic` | Optional style override and boolean lens override. An omitted lens setting follows the effective style. Impact, Nocturne, Waterlight and Jewel enable it by default. |
| `shots[].detail` | Optional light or storyboard setting for previews and stills. Finals use full detail |
| `shots[].eye_patches` | Visible changes resolved at story time. The job excludes the separate history and voice library |
| `shots[].direction`, `strength` | Acting for the speaker. Look up face and body in `catalogue.json` |
| `shots[].actions` | `who`, `move`, `start` in seconds from the start of the shot, `target`, and in a directed shot `how` |
| `shots[].begins` | Only in a directed shot, see below: the posture in which everybody in the picture starts |
| `shots[].view` | Optional, only with `begins`: how the shot is filmed, in words, see below. It counts instead of `camera`, which stays the nearest of the 12 simple cameras |
| `shots[].light` | Optional: from where the light comes, the mood of the colours and what the focus does, in words, see below. Only what differs from the light of the place |
| `shots[].shine` | Optional boolean. In a painted place, true permits beams where the set supports them and enables background bloom. False or absent leaves them off. The director picks at most one wider view per peak after cutting. The flag is part of the shot key. |
| `shots[].shows` | Optional: up to 3 effects that were made for this film, each with its whole description, the character it belongs to and when it begins, see below |
| `shots[].tension` | Optional: how much is at stake, `calm`, `rising`, `peak` or `release`. The pictures do not depend on it, so it is not part of `key`. The sound has two heartbeats and hardly any noise of the place at the start of a `peak` |
| `shots[].faces` | Optional: what everybody in the picture feels, and from when on, see below. A shot without it keeps the faces and eyes of earlier versions |
| `leave` | Optional, only read by `--check`, see below: shot IDs that somebody has filmed by hand |
| `shots[].holds` | Which character has which own object in this shot |
| `things` | Optional. Objects written for this film, see below |
| `shots[].take` | The action spans several shots. `frames` gives its total length and `first` gives the starting frame for this shot. `actions` covers the whole action and all shots share a seed. The project's `goes_on` gives the number of seconds replayed from the preceding shot. Optional `from_front` carries the preceding frontal view, first frame and frame count so a presentation orbit can reproduce the opening camera position independently. |
| `shots[].audio` | `file` and `seconds`. It starts `line_start` seconds into the shot |
| `shots[].mouth` | Starts at the same moment as the audio |
| `shots[].seed` | The only source of randomness allowed in this shot |
| `shots[].key` | Changes when anything that affects the pictures changes |

A mouth file is `{"fps": 24, "shapes": {"aa": [...], "ih": [...], "ou": [...], "ee": [...], "oh": [...]}}`.
Each list has one value from 0 to 1 per frame. All zero means closed.

Projects without a setting retain the original courtyard. With a setting, the renderer builds the location from validated layers, lighting, ground and sky. Each shot key includes the complete setting. A solo actor faces toward the camera on a directed set.

Both flags are local renderer decisions, outside the model's answer schema. The renderer reads the saved flags directly. Changing `tension` on a finished shot does not change its lighting. The manga halftone style keeps its own finish without the paint filter or bloom. Both computers need a version that understands the new fields before exchanging painted jobs.

A `platform` landmark builds a train, platform edge and overhead lines. A location can have 1 to 12 layers. A `profile` landmark stores 2 to 12 width fractions from 0.01 to 1, sampled from its base to its top. Peaks and crystals may also use these widths. Optional `art` specifies outline and rim colours, saturation, shadow threshold, bloom and an integer pose hold of 1 to 3 frames. Combat retains its two-frame hold. The camera updates at 24 fps.

Silent films have an empty `lines` list. Their shots have null line, audio, mouth and caption fields. Gesture stills sample the action so shorter movements remain visible. No audio take is required for these shots.

A maker can carry a local `portrait` fit with bounded facial proportions, a shirt swatch and feature flags. Maker designs store the final slider values and optional sculpted details in the project. An optional `trouser_colour` separates trousers from the upper garment. Each detail has three control points in centimetres relative to its bone, a width, tip radius, thickness ratio, colour and mirror flag. The renderer never executes code from a design. Use the same renderer revision on both computers for these jobs.

### Directed shots and own objects

Both are optional. Files without them are read and drawn as before.

A shot with `begins` is directed: its actions come from the vocabulary of [motion.py](motion.py), about 110 words such as `duck`, `help_up` or `cry`, and not from the 28 moves of the catalogue. `begins` maps every visible character to a posture: `stand`, `guard`, `crouch`, `kneel`, `knees`, `sit`, `long_sit`, `fours`, `lie_back`, `lie_front` or `curl`. Every action has `how`, an object with only the wishes that matter: `to`, `manner`, `side`, `at`, `left_hand`, `right_hand`, `metres`, `seconds`, `mirror`, `slow`, and `moving` for something that is already going on when the shot starts. With `slow` the moment that counts is drawn out: `motion.quick` turns seconds of the film into seconds of the action, and `motion.drawn` goes the other way. `start` counts in the time of the action, and `frames`, `first` and `line_start` in the time of the film. The voice is never slowed. With `loose` the object that `holds` gives to somebody is not in the hands: it flies in front of them, for example while they run after it, until their `catch` or `jump_catch` has it. `{}` is allowed. `check_how` refuses everything else. An action without `how` is one of the 28 old moves.

`ACTIONS` in `motion.py` holds what script, sound and pictures have to agree on: how long a word takes, when it touches, how far apart two people are then, and in which posture it ends. `aniforge/blender/acting.py` has the movement for every word, made by hand. **A model picks the words. It never says where an arm or a leg goes**, because it cannot see the result.

`view` describes the picture with up to seven words from [view.py](view.py): `show` (`all`, `one`, `partner`, `hand`, `foot`, `object`, `eyes`), `size` (`far`, `whole`, `half`, `face`, `detail`), `side` (`front`, `quarter`, `side`, `behind`, `partner`, which looks through the eyes of the other one), `height` (`ground`, `low`, `level`, `high`, `top`), `lens` (`extreme`, `wide`, `normal`, `long`), `tilt` (`none`, `slight`, `strong`) and `move`, for example `push_in`, `whip` or `orbit`. A missing word means the usual one, and `tidy` puts contradictions right. `focus_on` says whom `one` means. **Nobody writes where a camera stands**: `aniforge/blender/camera.py` tries many places that fit the words, measures what can be seen from each and takes the best. If none is good, the simple camera is used, and the event `shot_done` carries a `note` with the reason. The shots of one action (`goes_on`) usually differ only in their `view`.

`light` has up to three words from [light.py](light.py): `from` (`natural`, `backlight`, `side`, `from_below`, `front`, `silhouette`), `tone` for the colours of the whole picture (`none`, `warm`, `cold`, `pale`, `rich`, `dark`, `dream`, `old`, `black_white`) and `focus` (`natural`, `deep`, `soft`, `to_partner`, `to_thing`, `to_distance`). A missing word means the light of the place. Only a film with a `place` has these. An older renderer may leave the field out of account: the film is then lit as before.

`shows` lists what flies, glows or bursts: `{"effect": {...}, "who": ID or null, "start": seconds}`. `start` counts from the beginning of this shot and is negative if the effect has begun before the cut. An `effect` is described in the words of [effect.py](effect.py): a `name`, a `shape` (18, from `flake` and `petal` to `flame`, `bolt` and `ribbon`), how it `moves` (`falls`, `drifts`, `rises`, `bursts`, `streams`, `swirls`, `hangs`, `waves`), where it is (`at`: `air`, `ground`, `hands`, `feet`, `body`, `head`, `mouth`, `eyes`, `thing`, `hit`), two colours, `glows`, `size`, `amount`, `speed`, and in `because` the words of the scene that ask for it. `settle` puts right what makes no sense together. **Nobody writes a number of a particle.** `aniforge/blender/flying.py` calculates where each one is from the time and the seed of the shot, so a render that was stopped goes on with the same picture.

`faces` says what people feel: `[{"who": ID, "feels": word, "start": seconds, "more": [signs]}]`, at most 8 for a shot. `feels` is one of 33 words from [face.py](face.py), for example `smirk`, `holding_tears` or `terrified`. `start` counts from the beginning of this shot and is negative if the feeling has begun before the cut. `more` has up to three signs: `blush`, `sweat`, `wet_eyes`, `tears`, `shaking_eyes`, `empty_eyes`, `shadowed`, `teeth`, `one_eye`, or those of a comic such as `dot_eyes`, `squeezed_eyes` or `huge_mouth`. **Nobody writes where a brow goes**: `aniforge/blender/faces.py` has a face for every word, made by hand. The field also switches on eyes that look at something (`aniforge/blender/gaze.py`), so an empty list means "eyes, but no feeling that differs from what the body does". Creatures, imported characters and those of the character maker show the nearest of their older faces.

An own object is checked by `check_thing` in `world.py`. It has `hold` (`weapon`, `fist`, `hang`, `palm`, `sheet`, `body` or `ground`), the words of the idea it comes from in `because`, and 1 to 40 `forms` in centimetres around the place where it is held. `second` is the place of the other hand, `end` its far end.

### Baked Sculta props

For custom set and hand props, `shape="sculta"` carries welded XYZ `points` in centimetres and zero-based `triangles` with outward winding. Each closed part has at most 1,536 triangles. An object has at most 32,000 baked triangles including copies and mirrors. Other fields keep the parent form's normal colour, finish or paint, and placement rules. The small character mesh limits remain unchanged.

Local director shots can include `direction_notes.world.models`, mapping up to eight IDs from `world.objects` to lists of object forms. The object's position in metres moves the whole model. A position without a model retains the simple box. These fields travel in the job and participate in shot cache keys. Build Sculta geometry only during authoring. A renderer never runs a recipe, follows external model paths or needs Sculta installed.

The production plan can store numeric `recipes` alongside `models`, keyed by matching object IDs. Compilation removes recipes from the rendered world. The editor temporarily pairs each position with a model reference so an ID change retains the mesh. The saved position remains a three-number array.

Each baked part is one closed, connected, outward-oriented shell with up to six through holes. Its input outline must be simple and panel openings must be separate. Authoring uses local XZ faces with Y thickness. For `sheet` and `body` holds, the builder maps local offsets to `[x,z,-y]` before translation. Object centres, repeated steps and grip anchors remain in the supplied coordinates.

An `own` object's `look` accepts up to 640 characters. A set object containing a Sculta solid fits its full width, depth and height after repetition and mirroring, before ink outlines. Floor objects sit at Z=0, hanging objects meet the ceiling at Z=0, and thin wall objects end at Y=0.

### A place in words

Optional. A setting has either `layers` of simple shapes, as before, or a `place`, never both. `check_place` in [place.py](place.py) refuses everything that it does not know.

`place` says what kind of `space` it is (`open`, `street`, `yard`, `roof`, `platform`, `bridge`, `room`, `hall` or `cave`), its `size`, `age` and `time`, the colours of light and shadow, sky, ground, edges and walls, and lists what belongs to it: `plants`, `buildings`, `things` (one of about 150 words such as `school_desk` or `stall`), `own` things and what is `far` away. Every entry has a colour, a number, a word for where it is (`back`, `sides`, `wall_left`, `rows`, `on_last`, ...) and in `because` the words of the scene that ask for it. **Nobody writes a coordinate.** `layout.py` arranges everything from these words, the same way on every computer, and keeps the ground `free` that the actors of this film need (left, right, near and far in metres). For `own` things there is no word. They are built from the forms in `made`, one list for each of them: `box`, `ball`, `tube`, `turned`, `wheel` and `plate` in centimetres, with a `paint`, copies in a row or in a ring, and a mirrored twin. `air` is optional: up to 2 effects, in the same words as above, that are in the air of this place in every shot, such as falling snow, petals in the wind or dust in the light. They can only be `at` `air` or `ground`. `seed` is the first name of the place. It decides where things stand, so a place keeps its order when its name or one of its things changes.

With a place, `surface` may also be one of the grounds in `place.py`, such as `cobbles`, `tiles` or `leaves`.

No part of a project is ever run as code.

### Constructed actors

A `design` source contains every field of `design.py`: choices from fixed lists, numbers with limits, `wear`, `whiskers` and eight colours. `check_design` refuses anything missing, unknown or out of range. `like` must go with `stance`. `design_schema` is the same list as the answer format for a Sarvam model, and `settle` corrects small slips before the check. The file uses the standard library only, so the app and Blender share it. Both owners agreed to this type on 26 December 2026.

A `build` source contains a `plan` with `bones` and `forms`, validated by `check_build`. Bone names are unique local IDs. The root has body motion, an empty parent, and exactly one descendant has head motion. Each later parent precedes its children. Pivots and geometry share centimetre rest coordinates with +Z up, -Y forward and +X toward the actor's left. The renderer fits this volume to the stage.

Each form attaches to one bone. A second bone name in `mirror` reflects the geometry across X=0 with reversed winding. Box and ellipsoid points are centre and half-extents. Sweep points add two radii to each XYZ centre. A mesh carries XYZ vertices and zero-based triangles. Motion channels drive the joints. No executable text or file references belong in a plan. The source contributes to the normal shot cache key.

The standalone `--build ORDER.json OUTPUT_FOLDER` command takes a character with a design, build or maker source and writes `front.png`, `side.png`, `back.png`, `angle.png` and `character.blend`. The app uses a fresh temporary directory and saves only the approved character and locally requested exports.

## What the Windows side delivers

`aniforge/blender/render_job.py`. The app starts it like this, on both systems:

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
        --python aniforge/blender/render_job.py -- JOB_DIR
```

`--factory-startup` ignores personal settings, so the script must enable the VRM add-on itself.

**Files it writes**

| Mode | Files |
|---|---|
| `still` | `out/still/SHOT-KEY10.png`, the middle frame of the shot |
| `preview`, `final` | `out/MODE/SHOT-KEY10/0001.png` and so on, then `done.json` when the shot is complete |
| `preview`, `final` | `out/MODE/film.mp4`: H.264, AAC, captions. Only when every shot in the film is complete |

`KEY10` is the first 10 characters of the shot key. If `done.json` is there, skip the shot. This is what keeps the other shots identical after a change.
A shot with its own `look` ignores changes to the project style. Keep prior renders when changing shader code. Use a fresh job folder to compare a new renderer with a previous build.

**Progress.** Print one line for each event, starting with `ANIFORGE ` and followed by JSON. The app ignores every other line.

```text
ANIFORGE {"event": "shot", "shot": "shot_01", "frame": 12, "frames": 60}
ANIFORGE {"event": "shot_done", "shot": "shot_01", "reused": false}
ANIFORGE {"event": "film_done", "file": "out/preview/film.mp4"}
ANIFORGE {"event": "error", "message": "One clear sentence for the user."}
```

Exit code 0 means everything asked for is on disk.

**Quick drawings before the film.** The same job, but only to look at it:

```text
... --python aniforge/blender/render_job.py -- --check JOB_DIR
```

It makes three small drawings of every shot in `render` that has a `view`: near its start, at its strongest moment and near its end. It measures in them what is weak, and tries other words for the camera, the light or the effects if that is much. Nothing in the job changes. The drawings and `found.json` stay in `out/check/SHOT-KEY10/`, and one event for each shot says what was found:

```text
ANIFORGE {"event": "checked", "shot": "shot_05", "number": 2, "of": 14, "place": "out/check/shot_05-0123456789", "total": 0.8, "faults": {"back": [0.8, "asha", null]}, "words": {"view": {...}}, "after": 0.1}
```

`faults` uses the names in `FAULTS` of [view.py](view.py), each with a number from 0 to 1, whom it is about and who else. `words` has the new `view`, `focus`, `light` and `shows`, only those that should change, or it is `null`. For a shot in `leave` it is always `null`. The app decides what to do with it, and the film can be drawn without this step.

**One character on its own.** The character screen needs a picture of one character:

```text
... --python aniforge/blender/render_job.py -- --character CHARACTER.json PICTURE.png
```

`CHARACTER.json` is one entry of `characters`, and may have a `style`. For an imported file, `source.file` is relative to the folder of `CHARACTER.json`.

## Values the Windows side fills in

`catalogue.json` has `null` where something must be measured: `clip` and `seconds` for the original 20 moves, and `contact` and `reach` for the 7 attacks. Eight additional procedural gestures have durations in the catalogue and need no external clip. In `parts`, set `verified` to `true` once an item has been loaded and its licence page is saved.

## Shot sound

An optional shot field `sfx` carries sound direction. The default is `{"mode":"anime","level":1,"cues":[]}`. Modes are `anime`, `natural`, `manual` and `off`. Each of up to 64 cues supplies a `sound` from `sfx.CUES` and a zero-based integer `frame` within this shot. Cue and shot `level` are linear factors from 0 to 2, default 1. Optional `pan` ranges from -1 (left) to 1 (right), default 0. The mixer uses stereo 48 kHz PCM. At 24 fps each picture covers 2,000 samples per channel.

The renderer gives acted emotions a voice by itself. `VOICED` in `foley.py` says which action makes which sound of [vocal.py](vocal.py), for example `laugh`, `cry` or `gasp`. The sound lasts as long as the action and leaves a gap for the speaker's own line. Its pitch follows from `source` and from the calm lines of this character in the job, so the job needs no field for it. An older job has to be built again, because the sound version is 3.

The film and review keys include sound settings and the sound version. Picture keys exclude them. Increment `SOUND_VERSION` for incompatible changes to the mix. New renders keep staged footsteps in the shot's `done.json` as [frame, actor, move, half-cycle] records. Older caches use an estimate from the movement path. A full preview or final export assembles sound after rendering the images.
