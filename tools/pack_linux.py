"""Builds the Linux app: a single file, an AppImage, for Ubuntu 22.04 and everything of the same age or younger.

    python tools/pack_linux.py [FOLDER] [--try]      writes it into local/linux if no folder is given

--try also writes the program for tools/try_app.py. .github/workflows/installers.yml shows how to prepare the computer:
Ubuntu 22.04, because an app runs on no older system than the one it was built on, and a virtual environment made with
the Python of python-build-standalone, because Ubuntu's own does not run elsewhere. gcc, patchelf and squashfs-tools have
to be there too, and the libraries of Ubuntu that Qt needs.
"""

import hashlib
import re
import shutil
import sys
import sysconfig
import urllib.request
from pathlib import Path

from app_files import LIB, NAME, PARTS, PYTHON, ROOT, VERSION, check, compile_all, copy_everything, is_binary, licences, put, report, run

# It opens the file system inside the AppImage and starts AppRun. MIT, https://github.com/AppImage/type2-runtime
STARTER = "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64"
STARTER_SUM = "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"
QT_PLUGINS = [f"{name}.so" for name in ("platforms/libqxcb", "xcbglintegrations/libqxcb-egl-integration", "xcbglintegrations/libqxcb-glx-integration",
                                       "platforminputcontexts/libcomposeplatforminputcontextplugin", "platforminputcontexts/libibusplatforminputcontextplugin",
                                       "iconengines/libqsvgicon", "imageformats/libqsvg", "imageformats/libqjpeg", "imageformats/libqwebp", "multimedia/libffmpegmediaplugin")]
QT_LIBRARIES = f"usr/{LIB}/site-packages/PySide6/Qt/lib"
# Every desktop has these, and they have to be its own: they belong to its kernel, its graphics driver, its fonts and its message bus.
SYSTEM = re.compile(r"(ld-linux-x86-64|lib(c|m|dl|rt|util|pthread|resolv|stdc\+\+|gcc_s|z|expat|GL|GLX|EGL|OpenGL|GLdispatch|drm|gbm|X11|X11-xcb|xcb|fontconfig|freetype"
                    r"|glib-2\.0|gthread-2\.0|gobject-2\.0|gio-2\.0|gmodule-2\.0|dbus-1|systemd))\.so\.\d+$")
DESKTOP = f"""[Desktop Entry]
Type=Application
Name={NAME}
GenericName=Anime film maker
Comment=Describe a scene. AniForge plans it, and Blender draws the film.
Exec={NAME}
Icon={NAME}
Terminal=false
Categories=AudioVideo;Video;Graphics;
Keywords=anime;film;animation;Blender;
StartupWMClass={NAME}
X-AppImage-Version={VERSION}
"""
REPLACE = f"""AniForge uses them as separate library files, in usr/{LIB}/site-packages/PySide6 and shiboken6.
  You may replace them with your own build: AniForge.AppImage --appimage-extract unpacks everything, and squashfs-root/AppRun starts it."""


def linked(file):
    return run("patchelf", "--print-needed", file).split()


def bring_along(app):
    """The libraries of Ubuntu that Qt needs and that other desktops may not have. They go beside Qt's own, where Qt looks first."""
    place, inside, brought = app / QT_LIBRARIES, {file.name for file in app.rglob("*")}, []
    waiting = [file for file in app.rglob("*") if is_binary(file)]
    for file in waiting:
        missing = [name for name in linked(file) if name not in inside and not SYSTEM.match(name)]
        if missing:
            found = dict(re.findall(r"^\s*(\S+) => (/\S+)", run("ldd", file), re.MULTILINE))
            for name in missing:
                if name not in found:
                    sys.exit(f"{file.name} needs {name}. Install the package of Ubuntu that has it.")
                put(found[name], place / name)
                waiting.append(place / name)
                inside.add(name)
                brought.append(found[name])
    for path in brought:
        package = run("dpkg", "-S", f"*/{Path(path).resolve().name}").split(":")[0]
        put(f"/usr/share/doc/{package}/copyright", app / "usr/Licences" / f"Ubuntu, {package}.txt")
        run("patchelf", "--set-rpath", "$ORIGIN", place / Path(path).name)
    print("Brought along from Ubuntu:", ", ".join(sorted(Path(path).name for path in brought)))


def launcher(app, program, *more):
    run("gcc", "-O2", "-Wall", "-Werror", "-I", sysconfig.get_path("include"), *more, PARTS / "launcher.c", "-L", app / "usr/lib", f"-l:{library().name}",
        "-Wl,-rpath,$ORIGIN/usr/lib", "-o", program)


def library():
    return next((PYTHON / "lib").glob("libpython3.*.so.1.0"))


def build(folder):
    app = folder / f"{NAME}.AppDir"
    shutil.rmtree(app, ignore_errors=True)
    app.mkdir()
    everything = copy_everything(app / "usr", QT_PLUGINS, linked)
    put(library(), app / "usr/lib" / library().name)
    run("strip", "--strip-unneeded", app / "usr/lib" / library().name)
    licences(app / "usr/Licences", everything, REPLACE)
    for text in (PYTHON.parent / "licenses").glob("*.txt"):  # of what is inside this Python: OpenSSL, SQLite, libffi and others
        put(text, app / "usr/Licences" / f"Python, {text.name}")
    bring_along(app)
    (app / f"{NAME}.desktop").write_text(DESKTOP, encoding="utf-8")
    put(ROOT / "aniforge/app/art/icon.png", app / f"{NAME}.png")
    (app / ".DirIcon").symlink_to(f"{NAME}.png")
    compile_all(app / "usr")
    launcher(app, app / "AppRun")
    for file in app.rglob("*"):
        if is_binary(file):
            file.chmod(0o755)
    return app


def app_image(app, target):
    with urllib.request.urlopen(STARTER, timeout=60) as answer:
        starter = answer.read()
    if hashlib.sha256(starter).hexdigest() != STARTER_SUM:
        sys.exit("The starter of the AppImage is not the one that was checked.")
    packed = target.with_suffix(".squashfs")
    run("mksquashfs", app, packed, "-noappend", "-all-root", "-no-progress", "-comp", "zstd", "-Xcompression-level", "19", "-b", "1M")
    target.write_bytes(starter + packed.read_bytes())
    target.chmod(0o755)
    packed.unlink()
    return target


if __name__ == "__main__":
    given = [argument for argument in sys.argv[1:] if argument != "--try"]
    if len(given) > 1 or given[:1] == ["--help"]:
        sys.exit(__doc__)
    out = Path(given[0] if given else ROOT / "local/linux").resolve()
    out.mkdir(parents=True, exist_ok=True)
    made = build(out)
    inside = {file.name for file in made.rglob("*")}
    searched = check(made, linked, lambda name: name not in inside and not SYSTEM.match(name))
    if "--try" in sys.argv:
        launcher(made, out / "try", "-DTRY")
    report(app_image(made, out / f"{NAME}-{VERSION}-linux-x86_64.AppImage"), searched)
