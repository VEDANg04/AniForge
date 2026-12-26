"""Runs inside the real Blender. Looks at every shot of a job the way a viewer does, without drawing it:

- whoever the shot is about is in the picture, with the head all the time, and from head to foot while they fall, run or fight,
- nothing covers the face of somebody who speaks, and nobody is cut off at the edge while something happens to them,
- every action ends before the cut, every blow lands in the picture, and whoever is hit reacts,
- no hand, elbow, foot, knee or head jumps from one frame to the next,
- two people do not stand in each other, and nobody is filmed from the feet upwards.

    blender --background --python tests/probe_film.py -- JOB_DIR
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
from framing import FACE, HALF, WHOLE, needed  # noqa: E402
from holding import has_hands  # noqa: E402
from moves import tipped  # noqa: E402
from shoot import Shot, Studio  # noqa: E402

folder = Path(sys.argv[-1])
job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
catalogue = json.loads((ROOT / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
cast = {c["id"]: c for c in job["characters"]}
problems, studio, shown = [], None, None
kind = lambda move: motion.ACTIONS[move]["kind"]

for shot in job["shots"]:
    visible = shot.get("visible", list(cast))
    if visible != shown:
        studio, shown = Studio(dict(job, resolution=[64, 36], characters=[cast[i] for i in visible], shots=[shot]), folder), visible
        for person in studio.people.values():
            person.show = lambda face, t, wind=.35, person=person: person.apply()
    scene, name = Shot(studio, {**shot, "mouth": None}, catalogue), shot["id"]
    lead, frames = shot["focus"][0], shot["frames"]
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
        if n % 2:
            continue
        studio.scene.view_layers[0].update()
        eye = studio.camera.matrix_world.translation
        sunk += eye.z < .2
        for who, actor in scene.actors.items():
            seen = lambda spots: [world_to_camera_view(studio.scene, studio.camera, Vector(spot)) for spot in spots]
            face, half, whole = actor.outline(scene.times[n + scene.first])
            inside = lambda spots, slack: all(-slack <= p.x <= 1 + slack and -slack <= p.y <= 1 + slack and p.z > 0 for p in seen(spots))
            out[who][0] += not inside(face, .02)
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
    for who, (head, part) in out.items():
        leaves = any(a["who"] == who and a.get("how", {}).get("to") in ("out", "in", "away") for a in shot["actions"])
        about = who == lead or shot["camera"] in ("wide_two", "low_side_track", "orbit") or who in shot["focus"]
        if about and not leaves:
            if head / seen_frames > .06:
                problems.append(f"{name}: the head of {who} is outside of the picture in {100 * head / seen_frames:.0f} % of the time")
            if part / seen_frames > (.25 if scene.look.varies and who == lead else .10):  # a camera that goes nearer and back again needs a moment
                problems.append(f"{name}: {who} is cut off in {100 * part / seen_frames:.0f} % of the time")
    for who, (much, part, n) in jumps.items():
        if much > 16:
            problems.append(f"{name}: the {part} of {who} jumps at frame {n} ({much:.0f} m/s from one frame to the next)")
    for who, count in feet.items():  # trousers may whirl past the camera, a dress may not
        design = getattr(scene.actors[who].person, "design", {})
        if count > (1 if design.get("outfit") == "dress" else 5):
            problems.append(f"{name}: {who} is filmed from the feet upwards for {count / 12:.1f} seconds")
    if sunk:
        problems.append(f"{name}: the camera is in the ground in {sunk} pictures")
    if covered / seen_frames > .25:
        problems.append(f"{name}: somebody stands in front of the speaker")
    close = any(motion.ACTIONS[a["move"]].get("close", 9) < .5 for a in shot["actions"])
    if near < (.16 if close else .22):
        problems.append(f"{name}: two people stand in each other ({near:.2f} m)")
    for action in shot["actions"]:
        word, how, begin = motion.ACTIONS[action["move"]], action.get("how", {}), action["start"]
        if word["kind"] in ("reaction", "posture", "air", "together", "defence") and begin + .75 * motion.seconds(action["move"], how) > frames / 24 + .05:
            problems.append(f"{name}: the cut comes before {action['who']} has finished to {action['move']}")
        if word["kind"] == "attack":
            safe = any(a["who"] == action["target"] and motion.ACTIONS[a["move"]].get("safe") and a["move"] not in ("block", "parry") and abs(a["start"] + motion.ACTIONS[a["move"]]["safe"] - begin - word["contact"]) < .2 for a in shot["actions"])
            hits = [time for time, _ in scene.hits if abs(time - begin - word["contact"]) < .35]
            if not hits and not safe:
                problems.append(f"{name}: {action['move']} neither hits nor is avoided")
    scene.remove()
for text in problems:
    print("PROBLEM", text)
print(f"FILM {len(job['shots'])} shots, {len(problems)} problems")
sys.exit(bool(problems))
