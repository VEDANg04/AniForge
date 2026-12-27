"""The blind viewer: does somebody who has not read the script understand what happens?

    python -m aniforge.lab.viewer PROJECT_FOLDER...

Every shot of a finished preview becomes a sheet of nine pictures. The art model says what it sees, without a word of the script. Then
the storyboard model compares that with the scene as the user has described it, event by event. The measurements in tests/ can all be
perfect while nobody understands the film. This asks the other question. About 0.3 credits for a film, and the pictures go to Sarvam.
"""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..sarvam.client import Sarvam
from ..sarvam.director import _ask
from ..shared.formats import _list, _object, _one_of

COLUMNS, WIDE = 3, 256  # pictures in a row, and pixels of one picture
WORTH = {"seen": 1.0, "partly": .5, "missing": 0.0, "wrong": 0.0}
LOOK = """You watch an animated film for the first time. You get nine pictures from one shot, in the order in which they happen: left to right, then the next row.
Say only what the pictures show. Never guess a story, a relation or a feeling that you cannot see.
- seen: who is there, and what each of them does with the body from the first to the last picture, step by step. Name objects in the hands.
- strange: whatever a viewer would find broken, impossible or impossible to understand, such as a twisted body, somebody who floats without a jump, an object that passes through a body, or a head outside of the picture. Empty if there is nothing."""
COMPARE = """A film was made from the scene of a director. A viewer who does not know the scene has written down what every shot shows.
Split the scene into its visible events: what bodies do, in order. Leave out looks, the place, the weather, spoken words, feelings and camera words.
For every event give a verdict about the notes of the viewer, in the shot where it belongs or next to it.
- seen: the notes describe it, also in other words. partly: something like it, or only half of it. missing: the notes do not mention it. wrong: the notes describe something that contradicts it.
Only what bodies do counts. The viewer cannot know names, and may take a woman for a man, somebody for younger or older, or an object for a similar one. That makes nothing partly or wrong.
Be strict about the action itself, and quote the notes in why."""


def sheet(frames):
    """Nine pictures of one shot as one PNG."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QImage, QPainter
    chosen = [frames[round(n * (len(frames) - 1) / (COLUMNS ** 2 - 1))] for n in range(COLUMNS ** 2)]
    pictures = [QImage(str(path)).scaledToWidth(WIDE, Qt.TransformationMode.SmoothTransformation) for path in chosen]
    high = pictures[0].height()
    page = QImage(WIDE * COLUMNS, high * COLUMNS, QImage.Format.Format_RGB888)
    painter = QPainter(page)
    for n, picture in enumerate(pictures):
        painter.drawImage(n % COLUMNS * WIDE, n // COLUMNS * high, picture)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    page.save(buffer, "PNG")
    return bytes(buffer.data())


def watch(api, folder):
    """{"shots": [what was seen], "events": [verdicts], "score": 0 to 1} for the finished preview of one project."""
    project = json.loads((folder / "project.json").read_text(encoding="utf-8"))
    job = json.loads((folder / "render" / "job.json").read_text(encoding="utf-8"))
    text = {"type": "string", "maxLength": 900}

    def look(shot):
        frames = sorted((folder / "render" / "out" / "preview" / f"{shot['id']}-{shot['key'][:10]}").glob("[0-9]*.png"))
        if not frames:
            raise SystemExit(f"{folder}: draw the preview first.")
        return _ask(api, "inspect", _object(seen=text, strange=text), [{"role": "system", "content": LOOK}, {"role": "user", "content": "The nine pictures of one shot."}],
                    lambda answer: (answer, []), 900, picture=sheet(frames))
    with ThreadPoolExecutor(3) as pool:
        shots = list(pool.map(look, job["shots"]))
    notes = "\n".join(f"Shot {n}: {one['seen']}" for n, one in enumerate(shots, 1))
    event = _object(event=text, verdict=_one_of(WORTH), why=text)
    events = _ask(api, "scene", _object(events=_list(event, 1, 40)), [{"role": "system", "content": COMPARE}, {"role": "user", "content": f"The scene:\n{project['idea']}\n\nThe notes of the viewer:\n{notes}"}],
                  lambda answer: (answer["events"], []), 3600)
    return {"shots": shots, "events": events, "score": round(sum(WORTH[one["verdict"]] for one in events) / len(events), 2)}


def main():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    words = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    words.add_argument("folders", nargs="+", type=Path)
    api = Sarvam()
    for folder in words.parse_args().folders:
        found = watch(api, folder)
        (folder / "viewer.json").write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n{folder.name}: {found['score'] * 100:.0f} % of the events were understood")
        for one in found["events"]:
            print(f"  {one['verdict']:8} {one['event']}" + ("" if one["verdict"] == "seen" else f"  ({one['why']})"))
        for n, one in enumerate(found["shots"], 1):
            if one["strange"].strip():
                print(f"  strange in shot {n}: {one['strange']}")


if __name__ == "__main__":
    main()
