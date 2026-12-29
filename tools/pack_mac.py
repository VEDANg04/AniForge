"""Builds the Mac app and its disk image, out of what is on this computer already. Nothing is downloaded.

    python tools/pack_mac.py [FOLDER]      writes AniForge.app and AniForge-VERSION.dmg, into local/mac if no folder is given

The app holds the tracked files of the program, Python, the packages that pyproject.toml asks for, and of Qt only the
parts in use. Everybody installs Blender on their own. The app is for Apple silicon only, like Blender 5.3 itself.

Run this with the project's virtual environment. It has to be made with the Python from python.org, because the one from
Homebrew runs only on the macOS it was built for. The command line tools of Xcode have to be there too.

The app is signed without a certificate, so macOS asks once before it opens a downloaded copy. For an app that opens
straight away, put the name of a "Developer ID Application" certificate into SIGNER and have Apple notarize the image.
"""

import compileall
import hashlib
import plistlib
import py_compile
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT, MAC = Path(__file__).resolve().parents[1], Path(__file__).resolve().parent / "mac"
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(MAC)]

import finder_window  # noqa: E402
import secret_scan  # noqa: E402

PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
NAME, VERSION, SIGNER = "AniForge", PROJECT["version"], "-"
OLDEST = "14.4"  # Qt 6.12 supports no older macOS
PYTHON = Path(sys.base_prefix)
LIB = f"lib/python{sys.version_info.major}.{sys.version_info.minor}"
MACHO = {b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"}  # how a program or library starts, for one processor or for several

CODE_LEFT_OUT = ("aniforge/assets/", "aniforge/lab/")  # sample characters and listening trials, which no screen uses
PYTHON_LEFT_OUT = ("test", "idlelib", "tkinter", "turtledemo", "turtle.py", "ensurepip", "venv", "pydoc_data", "site-packages", "__pycache__", "config-*",
                   "_tkinter*", "_curses*", "_test*", "_ctypes_test*", "_xx*", "xx*")
PACKAGES_LEFT_OUT = ("tests", "include", "__pycache__", "..")
KINDS_LEFT_OUT = (".pyi", ".pyc", ".h", ".a", ".c")
QT_MODULES = ("QtCore", "QtGui", "QtWidgets", "QtMultimedia", "QtNetwork")
QT_PLUGINS = ("platforms/libqcocoa", "styles/libqmacstyle", "iconengines/libqsvgicon", "imageformats/libqsvg", "imageformats/libqjpeg", "imageformats/libqwebp",
              "multimedia/libffmpegmediaplugin", "multimedia/libdarwinmediaplugin")

INFO = {
    "CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleExecutable": NAME, "CFBundleIconFile": NAME,
    "CFBundleIdentifier": "io.github.byte-banditt.aniforge", "CFBundlePackageType": "APPL", "CFBundleInfoDictionaryVersion": "6.0",
    "CFBundleDevelopmentRegion": "en", "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION,
    "LSMinimumSystemVersion": OLDEST, "LSApplicationCategoryType": "public.app-category.video", "NSHighResolutionCapable": True,
    "NSPrincipalClass": "NSApplication",
    "NSMicrophoneUsageDescription": "AniForge writes down the scene that you speak. It listens only while you record.",
}

NOTICE = """AniForge {version} contains the following software of others. Every licence is in this folder.

Qt {qt} and Qt for Python (PySide6, Shiboken6): GNU Lesser General Public License, version 3.
  AniForge uses them as separate library files, in Contents/Resources/{lib}/site-packages/PySide6 and shiboken6.
  You may replace them with your own build. Sign the app again afterwards: codesign --force --deep --sign - AniForge.app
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
        return handle.read(4) in MACHO


def linked(file):
    """The libraries that a library asks for, without its own name."""
    lines = run("otool", "-arch", "arm64", "-L", file).splitlines()[1:]
    return [name for name in (line.split(" (")[0].strip() for line in lines) if Path(name).name != file.name]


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


def qt_files(names):
    """The chosen modules and plugins of Qt, and every library that they load."""
    chosen = [n for n in names if n.startswith("PySide6/support/") or n.count("/") == 1 and n.endswith(".py")]
    chosen += [f"PySide6/{module}.abi3.so" for module in QT_MODULES] + [f"PySide6/Qt/plugins/{plugin}.dylib" for plugin in QT_PLUGINS]
    for name in chosen:  # it grows while we read it
        if is_binary(names[name]):
            wanted = [n.removeprefix("@rpath/") for n in linked(names[name]) if n.startswith("@rpath/")]
            chosen += [file for lib in wanted for file in (f"PySide6/{lib}", f"PySide6/Qt/lib/{lib}") if file in names and file not in chosen]
    return chosen


def put(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def copy_everything(resources):
    """Returns the packages, for the list of licences."""
    site, everything = resources / LIB / "site-packages", packages()
    shutil.copytree(PYTHON / LIB, resources / LIB, ignore=shutil.ignore_patterns(*PYTHON_LEFT_OUT))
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
    for name in qt_files(qt):
        put(qt[name], site / name)
    return everything


def licences(folder, everything):
    folder.mkdir()
    put(PYTHON / LIB / "LICENSE.txt", folder / "Python.txt")
    for text in (MAC / "licences").iterdir():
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
    (folder / "READ ME.txt").write_text(NOTICE.format(version=VERSION, qt=everything["pyside6-addons"].version, python=sys.version.split()[0], lib=LIB, others="\n".join(others)), encoding="utf-8")


def move_in(app):
    """Python looks for its own libraries in /Library/Frameworks. They move into the app, and everything finds them there."""
    frameworks = app / "Contents/Frameworks"
    put(PYTHON / "Python", frameworks / "Python")
    waiting = [frameworks / "Python", *(app / "Contents/Resources" / LIB / "lib-dynload").glob("*.so")]
    for file in waiting:
        for name in linked(file):
            if name.startswith(str(PYTHON)):
                there = frameworks / Path(name).name
                if not there.exists():
                    put(name, there)
                    waiting.append(there)
                up = "../" * len(file.parent.relative_to(app / "Contents").parts)
                run("install_name_tool", "-change", name, f"@loader_path/{up}Frameworks/{there.name}", file)
        if file.parent == frameworks:
            run("install_name_tool", "-id", f"@executable_path/../Frameworks/{file.name}", file)


def thin_and_sign(file):
    """Half of a library for both kinds of Mac is never used. A changed library has to be signed again, or macOS stops the app."""
    with tempfile.TemporaryDirectory() as temporary:
        part = Path(temporary) / file.name
        if run("lipo", "-archs", file).split() == ["arm64"]:
            shutil.copyfile(file, part)
        else:
            run("lipo", file, "-thin", "arm64", "-output", part)
        run("codesign", "--force", "--sign", SIGNER, part)
        shutil.copyfile(part, file)
    file.chmod(0o755)


def check(app):
    """The app may need nothing from outside, and it may hold nothing private."""
    files = [file for file in app.rglob("*") if file.is_file() and not file.is_symlink()]
    outside = [f"{file.name}: {name}" for file in files if is_binary(file) for name in linked(file) if not name.startswith(("@", "/usr/lib/", "/System/"))]
    private, hits = secret_scan.private_strings(), []
    nowhere = {"the home folder of this computer": str(Path.home())} | {label: text for label, text in private.items() if label == "API key"}
    for file in files:
        name = file.relative_to(app).as_posix()
        ours = f"/{LIB}/" not in name or "/site-packages/aniforge/" in name  # a public package may use a word that we keep to ourselves
        hits += secret_scan.search(name, file.read_bytes(), nowhere | private if ours else nowhere)
    if outside or hits:
        sys.exit("The app is not fit to be given away:\n" + "\n".join(outside + hits))
    run("codesign", "--verify", "--deep", "--strict", app)
    return sorted(nowhere | private)


def build(folder):
    app = folder / f"{NAME}.app"
    contents, resources = app / "Contents", app / "Contents/Resources"
    shutil.rmtree(app, ignore_errors=True)
    (contents / "MacOS").mkdir(parents=True)
    licences(resources / "Licences", copy_everything(resources))
    put(MAC / f"{NAME}.icns", resources / f"{NAME}.icns")
    (contents / "Info.plist").write_bytes(plistlib.dumps(INFO))
    move_in(app)
    # The compiled files are made here, because the app may not write them itself. They name no folder of this computer.
    if not compileall.compile_dir(resources / LIB, quiet=1, workers=0, stripdir=resources, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH):
        sys.exit("A Python file could not be compiled.")
    program = contents / "MacOS" / NAME
    run("clang", "-O2", "-Wall", "-Werror", "-arch", "arm64", f"-mmacosx-version-min={OLDEST}", "-I", sysconfig.get_path("include"),
        MAC / "launcher.c", contents / "Frameworks/Python", "-o", program)
    with ThreadPoolExecutor() as pool:
        list(pool.map(thin_and_sign, [file for file in app.rglob("*") if is_binary(file) and file != program]))
    run("codesign", "--force", "--sign", SIGNER, app)
    return app


if __name__ == "__main__":
    if len(sys.argv) > 2 or sys.argv[1:2] == ["--help"]:
        sys.exit(__doc__)
    if sysconfig.get_platform().split("-")[-1] != "universal2":
        sys.exit("Make the virtual environment with the Python from python.org. This one runs only on this macOS.")
    out = Path(sys.argv[1] if len(sys.argv) == 2 else ROOT / "local/mac").resolve()
    out.mkdir(parents=True, exist_ok=True)
    made = build(out)
    searched = check(made)
    image = finder_window.disk_image(made, out / f"{NAME}-{VERSION}.dmg", MAC / "background.png")
    changed = " and changes that are not committed" if run("git", "status", "--porcelain", "aniforge") else ""
    print(f"{image}  {image.stat().st_size / 1e6:.1f} MB, of commit {run('git', 'rev-parse', '--short', 'HEAD').strip()}{changed}")
    print(f"SHA-256 {hashlib.sha256(image.read_bytes()).hexdigest()}")
    print(f"Nothing private inside. Searched for: {', '.join(searched)}.")
