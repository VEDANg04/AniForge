"""Offline, unapproved action board. All staging comes from Direct locally."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aniforge import config
from aniforge.app import direction
from aniforge.app.blender import Blender
from aniforge.shared.job import build_job


TERRACE = ("Kira, Rook", "topknot silver hair angular face scarf gloves green; male broad short black hair square jaw shoulder armour belt red", "Mountain terrace")
WOODS = ("Noor, Aki", "tall male short black hair square jaw red belt; auburn curls oval face blue scarf", "Forest")


def board(seconds, beats, setting):
    cast, design, place = setting
    brief = direction.interview(f"[{seconds}s] " + ". ".join(beats) + ".", ["en-IN"]*2, "impact", seconds)
    # Keep the original name-seeded cast across revisions and review sizes.
    # Fresh interviews in the app still get their own variations.
    brief.pop("variation", None)
    brief.update(delegated=True, answers=dict(cast=cast, place=place, feeling="angry", ending=beats[-1], design=design))
    return direction.plan(brief)


def resolve():
    """A single performance from the first glance through the closed fist."""
    return board(3, ["Kira turns in anger and raises her guard"], TERRACE)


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
    return board(45, beats, TERRACE)


def knockout(alternate=False):
    """A five second regression scene, repeated with different proportions and screen direction."""
    cast, design, place = WOODS if alternate else TERRACE
    a, b = cast.split(", ")
    if alternate:
        a, b = b, a
    last = f"{a} lands a final punch on {b} and the stone floor shatters"
    return board(5, [f"{a} glares", last], (cast, design, place))


def exchange():
    """Ten seconds of counters with a taller opponent and reversed screen direction."""
    beats = [
        "Noor punches Aki, who blocks then Aki jabs Noor then Noor jabs Aki, who dodges",
        "Aki throws a front kick at Noor, who blocks then Noor punches Aki then Aki lands a final punch on Noor and the ground breaks",
    ]
    cast, design, place = WOODS
    return board(10, beats, (cast, design+" gloves", place))


def fracture():
    """Street fight with a change of scale and a return to the damaged set."""
    return board(20, [
        "Mira turns in anger",
        "Dev jabs Mira, who dodges then Mira lands a heavy punch on Dev then Dev jabs Mira",
        "Dev punches Mira in midair",
        "Mira glares in anger",
        "Dev throws a front kick at Mira, who blocks then Mira jabs Dev then Mira lands a final punch on Dev and the pavement breaks",
        "Dev gets up",
    ], ("Mira, Dev", "twin buns black hair round face yellow scarf gloves; tall male short silver hair angular face blue belt", "City street"))


SCENES = {"summit": study, "exchange": exchange, "punch": knockout, "reverse": lambda: knockout(True),
          "resolve": resolve, "fracture": fracture}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Dedicated output folder, separate from your projects")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--hd", action="store_true", help="Render a 1080p review board")
    parser.add_argument("--shots", nargs="+")
    parser.add_argument("--scene", choices=SCENES, default="summit")
    args = parser.parse_args()
    root = args.folder.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()) and not (root / ".duel-board").is_file():
        parser.error("Choose a dedicated folder for the review board.")
    plan = SCENES[args.scene]()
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
