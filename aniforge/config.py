"""Paths, the API key and local settings. Nothing here is ever committed."""

import json
import os
import platform
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("ANIFORGE_HOME", ROOT))  # an installed app sets this, because it may not write inside itself
LOCAL = Path(os.environ.get("ANIFORGE_LOCAL", HOME / "local"))
ENV_FILE = HOME / ".env"
PREVIEW_FILE = HOME / "preview.local.json"
SETTINGS_FILE = LOCAL / "settings.json"
LEDGER_FILE = LOCAL / "ledger.jsonl"
KEY_NAME = "SARVAM_API_KEY"

DEFAULT_BLENDER = {
    "darwin": "/Applications/Blender.app/Contents/MacOS/Blender",
    "win32": r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe",
    "linux": shutil.which("blender") or "/usr/bin/blender",
}
BLENDER_VERSION = "4.5 LTS" if sys.platform == "darwin" and platform.machine() == "x86_64" else "5.3"  # there is no newer one for a Mac with an Intel processor
UNPACKED = [Path.home(), Path.home() / "Downloads", Path.home() / "Applications", Path("/opt")]  # on Linux, Blender from blender.org is a folder that lies where somebody unpacked it


def find_blender():
    """On Linux a Blender from blender.org goes before the one of the system, which is often too old: 5.3, or else the newest."""
    usual = DEFAULT_BLENDER.get(sys.platform, "blender")
    if sys.platform != "linux":
        return usual
    found = {file: [int(n) for n in re.findall(r"\d+", file.parent.name)[:3]] for folder in UNPACKED for file in folder.glob("blender-[0-9]*/blender")}
    return str(max(found, key=lambda file: (found[file][:2] == [5, 3], found[file]))) if found else usual


def write_json(path, data):
    """Write through a temporary file, so a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _env_lines():
    return ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []


def api_key():
    """The environment wins over .env. Returns "" when there is no key."""
    if os.environ.get(KEY_NAME):
        return os.environ[KEY_NAME].strip()
    for line in _env_lines():
        name, _, value = line.partition("=")
        if name.replace("export ", "").strip() == KEY_NAME:
            return value.strip().strip("\"'")
    return ""


def save_api_key(key):
    key = key.strip()
    if any(c.isspace() for c in key):
        raise ValueError("The API key must not contain spaces or line breaks.")
    kept = [l for l in _env_lines() if l.partition("=")[0].replace("export ", "").strip() != KEY_NAME]
    ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write("\n".join([*kept, f"{KEY_NAME}={key}"]) + "\n")


def _saved():
    return json.loads(SETTINGS_FILE.read_text(encoding="utf-8")) if SETTINGS_FILE.exists() else {}


def settings():
    return {"blender": find_blender(), "voice_model": "flash", **_saved()}


def save_settings(**changes):
    """Only what somebody chose is kept. So a Blender that is installed later is still found."""
    write_json(SETTINGS_FILE, {**_saved(), **changes})
