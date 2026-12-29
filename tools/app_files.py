"""What an installed AniForge holds on every system. Shared by the Mac, Linux and Windows builders.

That is the tracked files of the program, Python, the packages that pyproject.toml asks for, and of Qt only the parts in
use. Everybody installs Blender on their own.
"""

import compileall
import hashlib
import os
import py_compile
import shutil
import subprocess
import sys
import tomllib
from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT, PARTS = Path(__file__).resolve().parents[1], Path(__file__).resolve().parent / "installer"
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(PARTS)]

import secret_scan  # noqa: E402

PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
NAME, VERSION = "AniForge", PROJECT["version"]
PYTHON = Path(sys.base_prefix)
LIB = f"lib/python{sys.version_info.major}.{sys.version_info.minor}"
BINARY = {b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\x7fELF"}  # how a program or library starts: on a Mac for one processor or for several, and on Linux

CODE_LEFT_OUT = ("aniforge/assets/", "aniforge/lab/")  # sample characters and listening trials, which no screen uses
PYTHON_LEFT_OUT = ("test", "idlelib", "tkinter", "turtledemo", "turtle.py", "ensurepip", "venv", "pydoc_data", "site-packages", "__pycache__", "config-*",
                   "_tkinter*", "_curses*", "_test*", "_ctypes_test*", "_xx*", "xx*")
PACKAGES_LEFT_OUT = ("tests", "include", "__pycache__", "..")
KINDS_LEFT_OUT = (".pyi", ".pyc", ".h", ".a", ".c")
QT_MODULES = ("QtCore", "QtGui", "QtWidgets", "QtMultimedia", "QtNetwork")

NOTICE = """AniForge {version} contains the following software of others. Every licence is in this folder.

Qt {qt} and Qt for Python (PySide6, Shiboken6): GNU Lesser General Public License, version 3.
  {replace}
  Source code: https://download.qt.io/official_releases/qt/ and https://download.qt.io/official_releases/QtForPython/
FFmpeg, as delivered with Qt for Python: GNU Lesser General Public License, version 2.1 or later.
  Source code: https://ffmpeg.org/download.html
Python {python}: Python Software Foundation License. It contains OpenSSL (Apache License 2.0) and Zstandard (BSD).
{others}
Blender is not part of this app. It is a separate program under the GNU General Public License: https://www.blender.org
"""


def run(*command):
    done = subprocess.run([str(part) for part in command], cwd=ROOT, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"{command[0]} did not work:\n{' '.join(map(str, command))}\n{done.stdout}{done.stderr}")
    return done.stdout


def is_binary(file):
    if file.is_symlink() or not file.is_file():
        return False
    with file.open("rb") as handle:
        return handle.read(4) in BINARY


def packages():
    """Everything in pyproject.toml, and what these packages need themselves."""
    found, waiting = {}, list(PROJECT["dependencies"])
    while waiting:
        need = Requirement(waiting.pop())
        name = canonicalize_name(need.name)
        if name not in found and (not need.marker or need.marker.evaluate({"extra": ""})):
            found[name] = package = distribution(name)
            waiting += package.requires or []
    return found


def qt_files(names, plugins, linked):
    """The chosen modules and plugins of Qt, and every library of Qt that they load."""
    chosen = [n for n in names if n.startswith("PySide6/support/") or n.count("/") == 1 and n.endswith(".py")]
    chosen += [f"PySide6/{module}.abi3.so" for module in QT_MODULES] + [f"PySide6/Qt/plugins/{plugin}" for plugin in plugins]
    for name in chosen:  # it grows while we read it
        if is_binary(names[name]):
            wanted = [lib.removeprefix("@rpath/") for lib in linked(names[name])]
            chosen += [file for lib in wanted for file in (f"PySide6/{lib}", f"PySide6/Qt/lib/{lib}") if file in names and file not in chosen]
    return chosen


def put(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def copy_everything(home, plugins, linked):
    """`home` is where Python finds its lib folder. Returns the packages, for the list of licences."""
    site, everything = home / LIB / "site-packages", packages()
    shutil.copytree(PYTHON / LIB, home / LIB, ignore=shutil.ignore_patterns(*PYTHON_LEFT_OUT))
    for name in run("git", "ls-files", "-z", "aniforge").split("\0"):
        if name and not name.startswith(CODE_LEFT_OUT):
            put(ROOT / name, site / name)
    qt = {}
    for package in everything.values():
        files = {file.as_posix(): Path(file.locate()) for file in package.files if not set(file.parts) & set(PACKAGES_LEFT_OUT) and file.suffix not in KINDS_LEFT_OUT}
        if package.name.lower().startswith("pyside6"):
            qt |= {name: file for name, file in files.items() if name.startswith("PySide6/")}
            files = {}
        for name, file in files.items():
            put(file, site / name)
    for name in qt_files(qt, plugins, linked):
        put(qt[name], site / name)
    return everything


def licences(folder, everything, replace):
    """`replace` says where the libraries of Qt lie, and how somebody puts others in their place."""
    folder.mkdir()
    put((PYTHON if sys.platform == "win32" else PYTHON / LIB) / "LICENSE.txt", folder / "Python.txt")
    for text in (PARTS / "licences").iterdir():
        put(text, folder / text.name)
    others = []
    for name, package in sorted(everything.items()):
        if name.startswith(("pyside6", "shiboken6")):
            continue
        texts = [file for file in package.files if ".dist-info" in file.parts[0] and "licen" in file.as_posix().lower()]
        about = package.metadata
        kind = about.get("License-Expression") or about.get("License") or next((c.split(" :: ")[-1] for c in about.get_all("Classifier", []) if c.startswith("License")), "names no licence, see https://pypi.org/project/" + name)
        others.append(f"{package.name} {package.version}: {kind.splitlines()[0]}")
        for number, text in enumerate(texts):
            put(Path(text.locate()), folder / f"{package.name}{f'-{number + 1}' if number else ''}.txt")
    (folder / "READ ME.txt").write_text(NOTICE.format(version=VERSION, qt=everything["pyside6-addons"].version, python=sys.version.split()[0], replace=replace, others="\n".join(others)), encoding="utf-8")


def compile_all(home):
    """The compiled files are made here, because the app may not write them itself. They name no folder of this computer."""
    if not compileall.compile_dir(home / LIB, quiet=1, workers=0, stripdir=home, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH):
        sys.exit("A Python file could not be compiled.")


def check(app, linked=None, is_outside=None):
    """The app may need nothing that others do not have, and it may hold nothing private. Returns what was searched for."""
    files = [file for file in app.rglob("*") if file.is_file() and not file.is_symlink()]
    # PyInstaller resolves Windows DLLs. On Mac and Linux we check native dependencies here.
    outside = []
    if linked is not None:
        outside = [f"{file.name}: {name}" for file in files if is_binary(file) for name in linked(file) if is_outside(name)]
    private, hits = secret_scan.private_strings(), []
    nowhere = {label: text for label, text in private.items() if label == "API key"}
    if "GITHUB_ACTIONS" not in os.environ:  # there it is the same for everybody, and many public packages were built there
        nowhere["the home folder of this computer"] = str(Path.home())
    for file in files:
        name = file.relative_to(app).as_posix()
        if file.name.lower() in {".env", "preview.local.json", "ledger.jsonl", "settings.json"}:
            hits.append(f"{name}: private file")
        ours = f"/{LIB}/" not in name or "/site-packages/aniforge/" in name  # a public package may use a word that we keep to ourselves
        hits += secret_scan.search(name, file.read_bytes(), nowhere | private if ours else nowhere)
    if outside or hits:
        sys.exit("The app is not fit to be given away:\n" + "\n".join(outside + hits))
    return sorted(nowhere | private)


def report(installer, searched):
    changed = " and changes that are not committed" if run("git", "status", "--porcelain", "aniforge") else ""
    print(f"{installer}  {installer.stat().st_size / 1e6:.1f} MB, of commit {run('git', 'rev-parse', '--short', 'HEAD').strip()}{changed}")
    print(f"SHA-256 {hashlib.sha256(installer.read_bytes()).hexdigest()}")
    print(f"Nothing private inside. Searched for: {', '.join(searched) or 'nothing, because this computer knows nothing private'}.")
