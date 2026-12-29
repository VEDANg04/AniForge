"""Entry point for the installed Windows app. Keep settings independent of upgrades."""

import ctypes
import os
from pathlib import Path

os.environ.setdefault("ANIFORGE_HOME", str(Path(os.environ["LOCALAPPDATA"]) / "AniForge"))

from aniforge.app.__main__ import main  # noqa: E402

# PyInstaller sets a process-wide DLL search path. Blender must load its own DLLs.
ctypes.windll.kernel32.SetDllDirectoryW(None)
raise SystemExit(main())
