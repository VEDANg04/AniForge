import os
import sys
from pathlib import Path

import pytest

# Qt's offscreen plugin on Windows otherwise measures every glyph as an empty square.
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))

# Inside Blender the renderer and the shared files are plain modules, not a package. The tests read them in the same way.
for part in ("blender", "shared"):
    sys.path.append(str(Path(__file__).resolve().parents[1] / "aniforge" / part))

from aniforge.app import store


@pytest.fixture(autouse=True)
def no_test_touches_the_real_films(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "HOME", tmp_path / "real_home")
    yield
    assert not (tmp_path / "real_home").exists(), "This test saved into the folder with the user's films."
