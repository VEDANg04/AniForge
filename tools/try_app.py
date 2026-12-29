"""Does an installed AniForge work? This runs inside it: it opens every screen, draws the sample film with Blender and plays it.

    try tools/try_app.py FOLDER_FOR_PICTURES [BLENDER [SHOTS]]

`try` comes from pack_mac.py or pack_linux.py with --try, and has to lie beside the program of the app. Without BLENDER no
film is drawn. SHOTS makes the film shorter, for a computer without a graphics card.
"""

import importlib
import pkgutil
import sys
import time
from pathlib import Path

import httpx
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

import aniforge
from aniforge import config
from aniforge.app.store import Store
from aniforge.app.window import SAMPLES, Window

MINUTES = 30


def sample(home, shots):
    store = Store.copy_of(SAMPLES / "afterglow", home)
    del store.project["shots"][shots:]
    store.save()
    return store


def main(pictures, blender=None, shots=4):
    print("AniForge in", Path(aniforge.__file__).parent, "with Python", sys.version.split()[0], "on", sys.platform)
    for part in ("app", "sarvam", "shared", "voice"):  # nothing was forgotten when the app was packed
        for module in pkgutil.iter_modules([str(Path(aniforge.__file__).parent / part)]):
            if module.name != "__main__":
                importlib.import_module(f"aniforge.{part}.{module.name}")
    print("Sarvam answers with", httpx.get("https://api.sarvam.ai", timeout=30).status_code)  # its certificates are there too

    pictures.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("AniForge")
    app.setStyle("Fusion")
    problems = []
    window = Window()
    window.fail = lambda error: problems.append(str(error))
    window.open_store(lambda: sample(window.home, int(shots)))
    window.resize(1360, 860)
    window.show()
    for name in window.pages:
        window.show_page(name)
        until(app, seconds=1.2)
        window.grab().save(str(pictures / f"{name}.png"))
    if blender:
        config.save_settings(blender=blender)
        window.refresh()
        started = time.time()
        window.do_next()
        until(app, lambda: problems or not window.worker.busy and window.store.film("preview"), MINUTES * 60)
        film = not problems and window.store.film("preview")
        if not film:
            sys.exit(f"No film. {problems or window.message.text()}")
        print(f"The film has {Path(film).stat().st_size} bytes, after {time.time() - started:.0f} seconds")
        window.show_page("Export")
        window.pages["Export"].play()
        until(app, seconds=2.5)
        window.grab().save(str(pictures / "Film.png"))
    if problems:
        sys.exit("\n".join(problems))
    print("It works.")


def until(app, happened=lambda: False, seconds=1.0):
    """Let the app go on until something has happened, or the time is over."""
    clock, end = QTimer(), time.time() + seconds
    clock.timeout.connect(lambda: app.exit() if happened() or time.time() > end else None)
    clock.start(100)
    app.exec()


if __name__ == "__main__":
    if not 2 <= len(sys.argv) <= 4:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).resolve(), *sys.argv[2:])
