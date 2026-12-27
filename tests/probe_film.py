"""Runs inside the real Blender. Looks at every shot of a job the way a viewer does, without drawing it:

- whoever the shot is about is in the picture, with the head all the time, and from head to foot while they fall, run or fight,
- nothing covers the face of somebody who speaks, and nobody is cut off at the edge while something happens to them,
- every action ends before the cut, every blow lands in the picture, and whoever is hit reacts,
- no hand, elbow, foot, knee or head jumps from one frame to the next,
- two people do not stand in each other, and nobody is filmed from the feet upwards.

And for a camera in words:

- what the words name is in the picture, and neither a body nor a wall is in front of it,
- every blow is seen in at least one picture of its action, and whoever speaks is seen while speaking,
- the camera does not jump, is not in the ground or inside somebody, and stays on its side of the stage,
- no cut goes to nearly the same picture.

    blender --background --python tests/probe_film.py -- JOB_DIR [SHOT...]
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "aniforge" / "blender"), str(ROOT / "aniforge" / "shared")]
sys.dont_write_bytecode = True

from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

import motion  # noqa: E402
from camera import View  # noqa: E402
from framing import FACE, needed  # noqa: E402
from holding import has_hands  # noqa: E402
from moves import tipped  # noqa: E402
from shoot import Shot, Studio  # noqa: E402
from view import NEARER, PARTS  # noqa: E402

folder, *only = [one for one in sys.argv[sys.argv.index("--") + 1:] if one != "-v"]
folder = Path(folder)
job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
job["shots"] = [shot for shot in job["shots"] if not only or shot["id"] in only]
catalogue = json.loads((ROOT / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
cast = {c["id"]: c for c in job["characters"]}
problems, studio, shown = [], None, None
kind = lambda move: motion.ACTIONS[move]["kind"]
runs, before = [], None  # what all pictures of one action show together, and the last picture


def in_front(eye, spot, owner):
    """The name of whatever is between the camera and a spot of somebody, or None. The real surfaces are asked, not the measure of the camera itself."""
    way = spot - eye
    while True:
        found, at, _, _, thing, _ = studio.scene.ray_cast(studio.scene.view_layers[0].depsgraph, eye, way.normalized(), distance=max(.01, way.length - .02))
        if not found or not thing.hide_render and not thing.name.startswith("flying "):
            break  # snow, dust and sparks are small, or one sees through them
        eye = at + way.normalized() * .002  # the stage hands have carried this away for the shot, or it flies
        way = spot - eye
    held = scene.actors[owner].holder.thing
    if not found or thing.name.startswith(f"{owner} ") or held and thing.name.startswith(held.name) or (at - spot).length < .13:
        return None  # the own hand or the own sword belongs to the picture
    hidden = scene.unseen and next(name for name, one in scene.actors.items() if one is scene.unseen)
    return None if hidden and thing.name.startswith(f"{hidden} ") or not thing.visible_camera else thing.name


def words(look, shot, frame, eye, seen):
    """What a camera in words has to show at this frame: (share of the subject that is in the picture or None if that does not matter now, what is in front of it)."""
    view, now = look.view, look.lead.frames[look.first + frame]
    if look.daring and abs(frame - look.moment * 24) >= 4 or view["move"] == "whip" and frame < look.moment * 24 + 8:
        return None, None  # it comes at the audience, or the camera still looks at the other one
    near = view["move"] in ("push_in", "crash_in", "pull_out")
    if near and view["size"] in ("face", "detail"):  # the face may be larger than the picture, but not the eyes
        spots = seen([look._part(frame + look.first)[0]] if view["show"] in PARTS else [now["eyes"], now["head"]])
    else:
        spots = seen(look.shown[NEARER[view["size"]] if near else view["size"]][frame])
    share = sum(-.03 <= p.x <= 1.03 and -.03 <= p.y <= 1.03 and p.z > 0 for p in spots) / len(spots)
    part = Vector(look._part(frame + look.first)[0]) if view["show"] in PARTS else Vector(now["head"] + now["face"] * .08 * now["big"])
    front = None if view["show"] in PARTS and not look.strikes else in_front(eye, part, look.names[id(look.lead)])
    if front and view["show"] in PARTS and look.other and front.startswith(f"{look.names[id(look.other)]} "):
        front = None  # a foot that hits a leg may be behind this leg
    return share, front


for shot in job["shots"]:
    visible = shot.get("visible", list(cast))
    if visible != shown:
        studio, shown = Studio(dict(job, resolution=[64, 36], characters=[cast[i] for i in visible], shots=[shot]), folder), visible
        for person in studio.people.values() if "view" not in shot else ():  # hair and cloth that move can stand in front of a camera in words
            person.show = lambda face, t, wind=.35, person=person: person.apply()
    scene, name = Shot(studio, {**shot, "mouth": None}, catalogue), shot["id"]
    lead, frames = shot["focus"][0], shot["frames"]
    look, filmed, path = scene.look, isinstance(scene.look, View), []
    if not runs or not (shot.get("take") or {}).get("first"):
        runs.append({"name": name, "hits": {}})
    run, missing, hidden = runs[-1], [], {}
    if "view" in shot and not filmed:
        problems.append(f"{name}: {scene.note}")
    out = {who: [0, 0] for who in scene.actors}  # frames without the head, and frames in which a part that matters is cut off
    near, feet, covered, ways, jumps, sunk = 9.0, {}, 0, {}, {}, 0
    for n in range(frames):
        scene.frame(n)
        for who, actor in scene.actors.items():
            person = actor.person
            for part in ("head", "chest", *(f"{side}{end}" for side in ("left", "right") for end in ("Hand", "LowerArm", "Foot", "LowerLeg"))):
                if part in person.places:
                    way = ways.setdefault((who, part), [])
                    way.append(person.point(part).copy())
                    if len(way) > 2 and not any(abs(n - 1 - time * 24) < 2.6 for time, _ in scene.hits):  # at a hit both stop, and that is meant
                        jumps[who] = max(jumps.get(who, (0,)), ((way[-1] - 2 * way[-2] + way[-3]).length * 24 / actor.size, part, n - 1))
        blows = [at for at in scene.hits if abs(n - at[0] * 24) < .51]
        if filmed:
            path.append((studio.camera.location.copy(), (studio.camera.matrix_basis.to_quaternion() @ Vector((0, 0, -1)))))
        if n % 2 and not blows:
            continue
        studio.scene.view_layers[0].update()
        eye = studio.camera.matrix_world.translation.copy()
        sunk += eye.z < (.1 if filmed else .2)
        for time, spot in blows:
            place = world_to_camera_view(studio.scene, studio.camera, Vector(spot))
            key = round(time * 24) + scene.first
            run["hits"][key] = run["hits"].get(key) or 0 <= place.x <= 1 and 0 <= place.y <= 1 and place.z > 0
        if filmed:
            share, front = words(look, shot, n, eye, lambda spots: [world_to_camera_view(studio.scene, studio.camera, Vector(spot)) for spot in spots])
            if share is not None:
                missing.append(share < .8)
                hidden[front] = hidden.get(front, 0) + 1
            for who, actor in scene.actors.items():
                if actor is not scene.unseen and min((Vector(a) - eye).length for a in actor.frames[n + scene.first]["bones"][0]) < .09:
                    problems.append(f"{name}: the camera is inside {who}")
        if n % 2:
            continue
        for who, actor in scene.actors.items():
            seen = lambda spots: [world_to_camera_view(studio.scene, studio.camera, Vector(spot)) for spot in spots]
            face, half, whole = actor.outline(scene.times[n + scene.first])
            inside = lambda spots, slack: all(-slack <= p.x <= 1 + slack and -slack <= p.y <= 1 + slack and p.z > 0 for p in seen(spots))
            now = actor.frames[n + scene.first] if filmed else None
            out[who][0] += not inside([now["eyes"], now["head"]] if filmed else face, .02)  # words may ask for a face that is larger than the picture
            if filmed:
                if shot["line"] and who == shot.get("speaker", lead):
                    out[who][1] += in_front(eye, actor.person.head_point() + Vector(actor.frames[n + scene.first]["face"]) * .08 * actor.size, who) is not None
                continue
            part = (face, half, whole)[(scene.look.needs[n] if scene.look.varies else needed(shot, who, kind)) if who == lead or shot["camera"] in ("wide_two", "low_side_track", "orbit") else FACE]
            out[who][1] += not inside(part, .06)
            if "-v" in sys.argv and not inside(part, .06):
                print("CUT", name, n, who, [(round(p.x, 2), round(p.y, 2)) for p in seen(part) if not (-.06 <= p.x <= 1.06 and -.06 <= p.y <= 1.06)])
            if has_hands(actor.person):
                person, pose = actor.person, actor.poses[n + scene.first]
                knees = (person.point("leftLowerLeg") + person.point("rightLowerLeg")) / 2
                hips = person.point("hips")
                above = math.degrees(math.asin(max(-1, min(1, (eye - hips).normalized().z))))
                # Somebody who sits there upright may look into the camera, as long as it is at the height of the eyes.
                lies = tipped(pose) > 50 or hips.z < .4 * actor.size and eye.z < person.head_point().z - .3 * actor.size
                if lies and above < 24 and math.degrees((knees - hips).angle(eye - hips)) < 42:
                    feet[who] = feet.get(who, 0) + 1
        actors = list(scene.actors.values())
        for a in range(len(actors)):
            for b in range(a + 1, len(actors)):
                one, two = actors[a].person.point("chest"), actors[b].person.point("chest")
                near = min(near, (one - two).length)
                if shot.get("speaker", lead) in scene.actors and shot["line"]:  # somebody stands between the camera and the speaker
                    speaker, other = (actors[a], actors[b]) if scene.actors[shot.get("speaker", lead)] is actors[a] else (actors[b], actors[a])
                    way, rest = speaker.person.head_point() - eye, other.person.head_point() - eye
                    along = rest.dot(way.normalized())
                    covered += 0 < along < way.length - .2 and (rest - way.normalized() * along).length < .12
    seen_frames = max(1, len(range(0, frames, 2)))
    if filmed:
        if missing and sum(missing) / len(missing) > .15:
            problems.append(f"{name}: what the camera should show is outside of the picture in {100 * sum(missing) / len(missing):.0f} % of the time")
        for front, count in hidden.items():
            if front and look.view["side"] != "behind" and count / len(missing) > .4:
                problems.append(f"{name}: {front} is in front of what the camera should show in {100 * count / len(missing):.0f} % of the time")
        gone = next(out[name_][0] for name_, one in scene.actors.items() if one is look.lead) / seen_frames
        if look.view["show"] in ("one", "partner") and look.view["move"] != "whip" and gone > (.5 if look.daring else .2):  # whatever the camera itself believes: a person has a head
            problems.append(f"{name}: the head of the one whom it shows is outside of the picture in {100 * gone:.0f} % of the time")
        if shot["line"] and out[shot.get("speaker", lead)][0] / seen_frames > .1:
            problems.append(f"{name}: whoever speaks is outside of the picture")
        if shot["line"] and out[shot.get("speaker", lead)][1] / seen_frames > .25:
            problems.append(f"{name}: something is in front of the face of whoever speaks")
        quick, calm = look.view["move"] in ("crash_in", "whip"), lambda k: all(abs(k - at[0] * 24) > 7 for at in scene.hits)
        for k in range(1, len(path) - 1):
            (a, x), (b, y), (c, z) = path[k - 1:k + 2]
            far = max(.6, look.deep[k])
            if calm(k) and ((c - 2 * b + a).length > (.30 if quick else .05) * far or (z - 2 * y + x).length > (.6 if quick else .05)):
                problems.append(f"{name}: the camera jumps at frame {k} ({(c - 2 * b + a).length / far:.2f} of its distance, {(z - 2 * y + x).length:.2f} in its direction)")
                break
        people = list(scene.actors.values())
        if len(people) == 2 and any(at.y > .35 * look.lead.size + max(one.frames[scene.first]["hips"][1] for one in people) for at, _ in path):
            problems.append(f"{name}: the camera has gone behind the stage, and left and right change places")
        way = path[0][1]
        if before and shot.get("take") and shot["take"]["first"] and before[:3] == (look.view["show"], look.view["size"], lead) and way.angle(before[3]) < math.radians(14):
            problems.append(f"{name}: the cut goes to nearly the same picture")
        before = (look.view["show"], look.view["size"], lead, path[-1][1])
    else:
        before = None
    for who, (head, part) in ({} if filmed else out).items():
        leaves = any(a["who"] == who and a.get("how", {}).get("to") in ("out", "in", "away") for a in shot["actions"])
        about = who == lead or shot["camera"] in ("wide_two", "low_side_track", "orbit") or who in shot["focus"]
        if about and not leaves:
            if head / seen_frames > .06:
                problems.append(f"{name}: the head of {who} is outside of the picture in {100 * head / seen_frames:.0f} % of the time")
            if part / seen_frames > (.25 if scene.look.varies and who == lead else .10):  # a camera that goes nearer and back again needs a moment
                problems.append(f"{name}: {who} is cut off in {100 * part / seen_frames:.0f} % of the time")
    for who, (much, part, n) in jumps.items():
        if much > 18:  # the foot of the hardest kick reaches 16
            problems.append(f"{name}: the {part} of {who} jumps at frame {n} ({much:.0f} m/s from one frame to the next)")
    for who, count in feet.items():  # trousers may whirl past the camera, a dress may not
        design = getattr(scene.actors[who].person, "design", {})
        if count > (1 if design.get("outfit") == "dress" else 5):
            problems.append(f"{name}: {who} is filmed from the feet upwards for {count / 12:.1f} seconds")
    if sunk:
        problems.append(f"{name}: the camera is in the ground in {sunk} pictures")
    if not filmed and covered / seen_frames > .25:
        problems.append(f"{name}: somebody stands in front of the speaker")
    close = any(motion.ACTIONS[a["move"]].get("close", 9) < .5 for a in shot["actions"])
    if near < (.16 if close else .22):
        problems.append(f"{name}: two people stand in each other ({near:.2f} m)")
    first, whole = scene.first / 24, scene.whole / 24
    for action in shot["actions"]:
        word, how, begin = motion.ACTIONS[action["move"]], action.get("how", {}), action["start"] - first
        if not first <= action["start"] < first + frames / 24 or filmed and how.get("moving"):
            continue  # it belongs to another picture of the same action, or goes on from the shot before
        if word["kind"] in ("reaction", "posture", "air", "together", "defence") and action["start"] + .75 * motion.seconds(action["move"], how) > whole + .05:
            problems.append(f"{name}: the cut comes before {action['who']} has finished to {action['move']}")
        if word["kind"] == "attack":
            safe = any(a["who"] == action["target"] and motion.ACTIONS[a["move"]].get("safe") and a["move"] not in ("block", "parry") and abs(a["start"] + motion.ACTIONS[a["move"]]["safe"] - action["start"] - word["contact"]) < .2 for a in shot["actions"])
            hits = [time for time, _ in scene.hits if abs(time - begin - word["contact"]) < .35]
            if not hits and not safe:
                problems.append(f"{name}: {action['move']} neither hits nor is avoided")
    scene.remove()
for run in runs:
    for frame, shown in run["hits"].items():
        if not shown:
            problems.append(f"{run['name']}: nobody sees the blow at frame {frame} of the action")
for text in problems:
    print("PROBLEM", text)
print(f"FILM {len(job['shots'])} shots, {len(problems)} problems")
sys.exit(bool(problems))
