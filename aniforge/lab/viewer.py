"""The blind viewer: does somebody who has not read the script understand what happens?

    python -m aniforge.lab.viewer [--feelings] PROJECT_FOLDER...

Every action of a finished preview becomes a sheet of 9 pictures, or 12 if the film shows it from several places. The art model says what it sees, without a word of the script. Then
the storyboard model compares that with the scene as the user has described it, event by event. The measurements in tests/ can all be
perfect while nobody understands the film. This asks the other question. About 0.3 credits for a film, and the pictures go to Sarvam.

--feelings asks what the people in the film feel, and not what they do. For this every picture of the film is shown larger, because a face
is small. The two questions have separate answers: viewer.json and feelings.json.
"""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..sarvam.client import Sarvam
from ..sarvam.director import _ask
from ..shared.formats import _list, _object, _one_of
from ..shared.job import together

COLUMNS, WIDE = 3, 256  # pictures in a row, and pixels of one picture. The model takes no picture that is wider or higher than 768 pixels
WORTH = {"seen": 1.0, "partly": .5, "missing": 0.0, "wrong": 0.0}
LOOK = """You watch an animated film for the first time. You get the pictures of one part of the film, in the order in which they happen: left to right, then the next row. The camera may change its place in between and show the same people from another side or from very near.
Say only what the pictures show. Never guess a story, a relation or a feeling that you cannot see.
- seen: who is there, and what each of them does with the body from the first to the last picture, step by step. Name objects in the hands.
- strange: whatever a viewer would find broken, impossible or impossible to understand, such as a twisted body, somebody who floats without a jump, an object that passes through a body, or a head outside of the picture. Empty if there is nothing."""
COMPARE = """A film was made from the scene of a director. A viewer who does not know the scene has written down what every shot shows.
Split the scene into its visible events: what bodies do, in order. Leave out looks, the place, the weather, spoken words, feelings and camera words.
For every event give a verdict about the notes of the viewer, in the shot where it belongs or next to it.
- seen: the notes describe it, also in other words. partly: something like it, or only half of it. missing: the notes do not mention it. wrong: the notes describe something that contradicts it.
Only what bodies do counts. The viewer cannot know names, and may take a woman for a man, somebody for younger or older, or an object for a similar one. That makes nothing partly or wrong.
Be strict about the action itself, and quote the notes in why."""
FEEL = """You watch an animated film for the first time, without sound. You get four pictures of one shot, in the order in which they happen: left to right, then the next row.
Look at the faces first: eyes, brows, mouth. Then at the body. Say for everybody whose face can be seen what this person feels, as somebody in the audience would.
- feels: for each of them who it is (hair, clothes), the feeling in one to three plain words, what in the face or in the body says so, where the eyes look, and whether the feeling changes from the first to the last picture. If a face shows nothing, say that it is empty. Never guess from the story what somebody should feel.
- strange: whatever is wrong in a face, such as eyes that look nowhere, a mouth in a wrong place, or an expression that does not belong to what the body does. Empty if there is nothing."""
MOODS = """A film was made from the scene of a director. A viewer who does not know the scene has written down what the people seem to feel in every shot, without sound.
Write down what the people of this scene feel, moment by moment: whatever the scene says, and whatever everybody would feel there, such as fear before a fall. Leave out moments in which nobody feels anything special. 4 to 14 moments.
For every moment give a verdict about the notes of the viewer, in the shot where it belongs or next to it.
- seen: the notes name this feeling or one very near to it, for the right person. partly: the direction is right, such as sad for desperate, or tense for afraid. missing: the notes say that the face is empty or calm, or do not mention it. wrong: the notes name a feeling that contradicts it.
The viewer cannot know names, and may take a woman for a man. That makes nothing partly or wrong. Quote the notes in why."""
FACES_WIDE, FACES_COLUMNS = 384, 2  # the same page with four larger pictures


def chosen(parts):
    """Some frames of every part: at least two of each, and more of a longer one."""
    many, long = 9 if len(parts) == 1 else 12, [len(part) for part in parts]
    share = [2] * len(parts)
    while sum(share) < many:
        n = max(range(len(parts)), key=lambda n: long[n] / share[n])
        share[n] += 1
    return [part[round(n * (len(part) - 1) / (count - 1))] for part, count in zip(parts, share) for n in range(count)]


def sheet(parts):
    """The pictures of one action as one PNG. parts: the frames of each place from which the film shows it."""
    return page_of(chosen(parts), WIDE, COLUMNS)


def page_of(paths, wide, columns):
    """Pictures side by side as one PNG."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QImage, QPainter
    pictures = [QImage(str(path)).scaledToWidth(wide, Qt.TransformationMode.SmoothTransformation) for path in paths]
    high = pictures[0].height()
    page = QImage(wide * columns, high * -(-len(pictures) // columns), QImage.Format.Format_RGB888)
    page.fill(0)
    painter = QPainter(page)
    for n, picture in enumerate(pictures):
        painter.drawImage(n % columns * wide, n // columns * high, picture)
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

    def page(names):
        parts = [sorted((folder / "render" / "out" / "preview" / f"{shot['id']}-{shot['key'][:10]}").glob("[0-9]*.png")) for shot in job["shots"] if shot["id"] in names]
        if not all(parts):
            raise SystemExit(f"{folder}: draw the preview first.")
        return sheet(parts)

    def look(picture):
        return _ask(api, "inspect", _object(seen=text, strange=text), [{"role": "system", "content": LOOK}, {"role": "user", "content": "The pictures of one part of the film."}],
                    lambda answer: (answer, []), 900, picture=picture)
    pages = [page(names) for names in dict.fromkeys(tuple(together(project["shots"], shot["id"])) for shot in project["shots"])]
    with ThreadPoolExecutor(3) as pool:
        shots = list(pool.map(look, pages))
    notes = "\n".join(f"Shot {n}: {one['seen']}" for n, one in enumerate(shots, 1))
    event = _object(event=text, verdict=_one_of(WORTH), why=text)
    events = _ask(api, "scene", _object(events=_list(event, 1, 40)), [{"role": "system", "content": COMPARE}, {"role": "user", "content": f"The scene:\n{project['idea']}\n\nThe notes of the viewer:\n{notes}"}],
                  lambda answer: (answer["events"], []), 3600)
    return {"shots": shots, "events": events, "score": round(sum(WORTH[one["verdict"]] for one in events) / len(events), 2)}


def feel(api, folder):
    """The same question about feelings: {"shots": [what the faces say], "events": [verdicts], "score": 0 to 1}."""
    project = json.loads((folder / "project.json").read_text(encoding="utf-8"))
    job = json.loads((folder / "render" / "job.json").read_text(encoding="utf-8"))
    text, pages = {"type": "string", "maxLength": 900}, []
    for shot in job["shots"]:
        frames = sorted((folder / "render" / "out" / "preview" / f"{shot['id']}-{shot['key'][:10]}").glob("[0-9]*.png"))
        if not frames:
            raise SystemExit(f"{folder}: draw the preview first.")
        pages.append(page_of([frames[round(share * (len(frames) - 1))] for share in (.08, .38, .68, .98)], FACES_WIDE, FACES_COLUMNS))

    def look(picture):
        return _ask(api, "inspect", _object(feels=text, strange=text), [{"role": "system", "content": FEEL}, {"role": "user", "content": "Four pictures of one shot."}],
                    lambda answer: (answer, []), 900, picture=picture)
    with ThreadPoolExecutor(3) as pool:
        shots = list(pool.map(look, pages))
    return moods(api, project, shots)


def moods(api, project, shots):
    """Compares what the faces say, one note for each picture, with the scene. A shot of the scene is an action, and the film may show it in several pictures: they get its number."""
    text, runs = {"type": "string", "maxLength": 900}, list(dict.fromkeys(tuple(together(project["shots"], shot["id"])) for shot in project["shots"]))
    names = [f"Shot {n}, picture {k}" for n, run in enumerate(runs, 1) for k in range(1, len(run) + 1)]
    notes = "\n".join(f"{name}: {one['feels']}" for name, one in zip(names, shots))
    event = _object(event=text, verdict=_one_of(WORTH), why=text)
    events = _ask(api, "scene", _object(events=_list(event, 1, 20)), [{"role": "system", "content": MOODS}, {"role": "user", "content": f"The scene:\n{project['idea']}\n\nThe notes of the viewer:\n{notes}"}],
                  lambda answer: (answer["events"], []), 3600)
    return {"shots": shots, "events": events, "score": round(sum(WORTH[one["verdict"]] for one in events) / len(events), 2)}


def main():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    words = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    words.add_argument("folders", nargs="+", type=Path)
    words.add_argument("--feelings", action="store_true", help="ask what the people feel instead of what they do")
    api, asked = Sarvam(), words.parse_args()
    for folder in asked.folders:
        found = (feel if asked.feelings else watch)(api, folder)
        (folder / ("feelings.json" if asked.feelings else "viewer.json")).write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n{folder.name}: {found['score'] * 100:.0f} % of the {'feelings' if asked.feelings else 'events'} were understood")
        for one in found["events"]:
            print(f"  {one['verdict']:8} {one['event']}" + ("" if one["verdict"] == "seen" else f"  ({one['why']})"))
        for n, one in enumerate(found["shots"], 1):
            if one["strange"].strip():
                print(f"  strange in shot {n}: {one['strange']}")


if __name__ == "__main__":
    main()
