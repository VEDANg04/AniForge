"""Runs inside the real Blender. Plays every shot of a finished job without drawing it and measures how the bodies move:
    blender --background --factory-startup --python tests/probe_motion.py -- JOB_DIR [OLD_CODE_DIR]

slide: how far feet drag over the ground, in cm for each second. still: share of the frames in which nothing on a body moves.
jolt: the largest sudden change of speed of head, chest and hands in metres per second, away from blows and falls.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
job_dir, *code = [Path(a) for a in sys.argv[sys.argv.index("--") + 1:]]
SOURCE = code[0] if code else ROOT
sys.path[:0] = [str(SOURCE / "aniforge" / "blender"), str(SOURCE / "aniforge" / "shared")]
sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

from shoot import Shot, Studio  # noqa: E402

job = json.loads((job_dir / "job.json").read_text(encoding="utf-8"))
catalogue = json.loads((SOURCE / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
if job.get("moves"):
    from formats import menu
    from written import learn
    learn(job["moves"])
    catalogue["moves"] = menu(job["moves"])
cast = {c["id"]: c for c in job["characters"]}
studios, report = {}, []
for shot in job["shots"]:
    visible = tuple(shot.get("visible", cast))
    if studios.get("who") != visible:
        studios = {"who": visible, "studio": Studio(dict(job, resolution=[64, 36], characters=[cast[i] for i in visible], shots=[shot]), job_dir)}
    scene = Shot(studios["studio"], shot, catalogue)
    seen = {name: [] for name in scene.actors}
    for n in range(shot["frames"]):
        scene.frame(n)
        for name, actor in scene.actors.items():
            person = actor.person
            names = [b for b in ("head", "chest", "leftHand", "rightHand", "leftFoot", "rightFoot") if b in person.places]
            seen[name].append([list(person.point(b)) for b in names])
    calm = np.ones(shot["frames"], bool)
    for time, _ in scene.hits:
        calm[max(0, round(time * 24) - 4):round(time * 24) + 26] = False
    for name, frames in seen.items():
        at, scale = np.array(frames), scene.actors[name].person.scale
        step = np.linalg.norm(np.diff(at, axis=0), axis=2)
        jolt = np.linalg.norm(np.diff(at, n=2, axis=0), axis=2)[:, :4].max(1) * 24 if len(at) > 2 else np.zeros(1)
        row = {"shot": shot["id"], "who": name, "moves": [a["move"] for a in shot["actions"] if a["who"] == name],
               "still": round(float((step.max(1) < .0004).mean()), 2), "jolt": round(float(np.where(calm[1:-1], jolt, 0).max()), 2)}
        if at.shape[1] == 6:
            feet, floor = at[:, 4:], scene.actors[name].person.rest["leftFoot"].z * scale + .012
            down = (feet[1:, :, 2] < floor) & (feet[:-1, :, 2] < floor)
            row["slide"] = round(float((np.linalg.norm(np.diff(feet[:, :, :2], axis=0), axis=2) * down).sum() * 100 / (shot["frames"] / 24)), 1)
        report.append(row)
    scene.remove()
print("MOTION " + json.dumps(report))
