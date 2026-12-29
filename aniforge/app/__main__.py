"""python -m aniforge.app"""

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .scene import ART
from .window import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("AniForge")
    app.setStyle("Fusion")  # the same look on every system
    if sys.platform != "darwin":  # a Mac takes the picture from the installed app
        app.setWindowIcon(QIcon(str(ART / "icon.png")))
    window = Window()
    window.show()

    def unexpected(kind, error, trace):
        """Without this, Qt would only print the error and the click would seem to do nothing."""
        sys.__excepthook__(kind, error, trace)
        window.fail(f"This did not work. {error if isinstance(error, OSError) else f'Something went wrong inside the app ({kind.__name__}).'}")

    sys.excepthook = unexpected
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
