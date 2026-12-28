"""Offline, unapproved action board. All staging comes from Direct locally."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aniforge import config
from aniforge.app import direction
from aniforge.app.blender import Blender
from aniforge.shared.job import build_job


def study():
    beats = [
        "Kira and Rook guard the terrace",
        "Kira turns in anger",
        "Rook punches Kira, who blocks, then Kira jabs Rook then Kira punches Rook, who dodges",
        "Rook glares in anger",
        "Kira jabs Rook, who dodges, then Rook punches Kira, who blocks then Kira jabs Rook then Rook punches Kira",
        "Rook jabs Kira then Rook punches Kira then Kira jabs Rook then Kira throws a front kick at Rook",
        "Kira glances away in fear",
        "Rook punches Kira in midair",
        "Rook turns in anger",
        "Kira kicks Rook, who blocks, then Rook jabs Kira, who dodges then Kira punches Rook",
        "Kira jabs Rook then Rook punches Kira, who blocks then Kira lands a spinning kick on Rook and the stone floor shatters",
        "Rook gets up",
        "Rook turns in surprise",
        "Kira and Rook smile",
    ]
    brief = direction.interview("[45s] " + ". ".join(beats) + ".", ["en-IN"]*2, "impact", 45)
    brief.update(delegated=True, answers=dict(
        cast="Kira, Rook", place="Mountain terrace", feeling="angry", ending=beats[-1],
        design="topknot silver hair angular face scarf gloves green; male broad short black hair square jaw shoulder armour belt red"))
    return direction.plan(brief)


def knockout(alternate=False):
    """A five second regression scene, repeated with different proportions and screen direction."""
    cast, design, place = (
        ("Noor, Aki", "tall male short black hair square jaw red belt; auburn curls oval face blue scarf", "Forest")
        if alternate else
        ("Kira, Rook", "topknot silver hair angular face scarf gloves green; male broad short black hair square jaw shoulder armour belt red", "Mountain terrace"))
    a, b = cast.split(", ")
    if alternate:
        a, b = b, a
    last = f"{a} lands a final punch on {b} and the stone floor shatters"
    brief = direction.interview(f"[5s] {a} glares. {last}.", ["en-IN"]*2, "impact", 5)
    brief.update(delegated=True, answers=dict(cast=cast, design=design, place=place, feeling="angry", ending=last))
    return direction.plan(brief)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Dedicated output folder, separate from your projects")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--hd", action="store_true", help="Render a 1080p review board")
    parser.add_argument("--shots", nargs="+")
    parser.add_argument("--scene", choices=("summit","punch","reverse"), default="summit")
    args = parser.parse_args()
    root = args.folder.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()) and not (root / ".duel-board").is_file():
        parser.error("Choose a dedicated folder for the review board.")
    plan = study() if args.scene == "summit" else knockout(args.scene == "reverse")
    project, notes = direction.compile_cut(plan)
    (root / ".duel-board").touch()
    config.write_json(root / "plan.json", plan)
    config.write_json(root / "project.json", project)
    folder = root / "job"
    job = build_job(root, folder, mode="preview", directions=notes, board=True, hd_board=args.hd, shots=args.shots)
    for shot in job["shots"]:
        print(shot["id"], shot["frames"], shot.get("view"), [a["move"] for a in shot["actions"]], flush=True)
    if args.render:
        def progress(event):
            if event["event"] != "shot" or event["frame"] % 12 == 0:
                print(event, flush=True)
        Blender(config.settings()["blender"]).run(folder, on_event=progress)


if __name__ == "__main__":
    main()
