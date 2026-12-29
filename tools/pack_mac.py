"""Builds the Mac app and its disk image, out of what is on this computer already. Nothing is downloaded.

    python tools/pack_mac.py [FOLDER] [--try]      writes AniForge.app and the disk image, into local/mac if no folder is given

It is made for the kind of Mac that builds it: Apple silicon or Intel. --try also writes the program for tools/try_app.py.

Run this with the project's virtual environment. It has to be made with the Python from python.org, because the one from
Homebrew runs only on the macOS it was built for. The command line tools of Xcode have to be there too.

The app is signed without a certificate, so macOS asks once before it opens a downloaded copy. For an app that opens
straight away, put the name of a "Developer ID Application" certificate into SIGNER and have Apple notarize the image.
"""

import platform
import plistlib
import shutil
import sys
import sysconfig
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app_files import LIB, NAME, PARTS, PYTHON, ROOT, VERSION, check, compile_all, copy_everything, is_binary, licences, put, report, run

import finder_window  # noqa: E402  # it lies in the folder installer

SIGNER = "-"
OLDEST = "14.4"  # Qt 6.12 supports no older macOS
CHIP, CALLED = platform.machine(), {"arm64": "apple-silicon", "x86_64": "intel"}[platform.machine()]
QT_PLUGINS = [f"{name}.dylib" for name in ("platforms/libqcocoa", "styles/libqmacstyle", "iconengines/libqsvgicon", "imageformats/libqsvg", "imageformats/libqjpeg",
                                          "imageformats/libqwebp", "multimedia/libffmpegmediaplugin", "multimedia/libdarwinmediaplugin")]
INFO = {
    "CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleExecutable": NAME, "CFBundleIconFile": NAME,
    "CFBundleIdentifier": "io.github.byte-banditt.aniforge", "CFBundlePackageType": "APPL", "CFBundleInfoDictionaryVersion": "6.0",
    "CFBundleDevelopmentRegion": "en", "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION,
    "LSMinimumSystemVersion": OLDEST, "LSApplicationCategoryType": "public.app-category.video", "NSHighResolutionCapable": True,
    "NSPrincipalClass": "NSApplication",
    "NSMicrophoneUsageDescription": "AniForge writes down the scene that you speak. It listens only while you record.",
}
REPLACE = f"""AniForge uses them as separate library files, in Contents/Resources/{LIB}/site-packages/PySide6 and shiboken6.
  You may replace them with your own build. Sign the app again afterwards: codesign --force --deep --sign - AniForge.app"""


def linked(file):
    """The libraries that a library asks for, without its own name."""
    lines = run("otool", "-arch", CHIP, "-L", file).splitlines()[1:]
    return [name for name in (line.split(" (")[0].strip() for line in lines) if Path(name).name != file.name]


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
        if run("lipo", "-archs", file).split() == [CHIP]:
            shutil.copyfile(file, part)
        else:
            run("lipo", file, "-thin", CHIP, "-output", part)
        run("codesign", "--force", "--sign", SIGNER, part)
        shutil.copyfile(part, file)
    file.chmod(0o755)


def launcher(app, program, *more):
    run("clang", "-O2", "-Wall", "-Werror", "-arch", CHIP, f"-mmacosx-version-min={OLDEST}", "-I", sysconfig.get_path("include"), *more,
        PARTS / "launcher.c", app / "Contents/Frameworks/Python", "-o", program)


def build(folder):
    app = folder / f"{NAME}.app"
    contents, resources = app / "Contents", app / "Contents/Resources"
    shutil.rmtree(app, ignore_errors=True)
    (contents / "MacOS").mkdir(parents=True)
    licences(resources / "Licences", copy_everything(resources, QT_PLUGINS, linked), REPLACE)
    put(PARTS / f"{NAME}.icns", resources / f"{NAME}.icns")
    (contents / "Info.plist").write_bytes(plistlib.dumps(INFO))
    move_in(app)
    compile_all(resources)
    program = contents / "MacOS" / NAME
    launcher(app, program)
    with ThreadPoolExecutor() as pool:
        list(pool.map(thin_and_sign, [file for file in app.rglob("*") if is_binary(file) and file != program]))
    run("codesign", "--force", "--sign", SIGNER, app)
    return app


if __name__ == "__main__":
    given = [argument for argument in sys.argv[1:] if argument != "--try"]
    if len(given) > 1 or given[:1] == ["--help"]:
        sys.exit(__doc__)
    if sysconfig.get_platform().split("-")[-1] != "universal2":
        sys.exit("Make the virtual environment with the Python from python.org. This one runs only on this macOS.")
    out = Path(given[0] if given else ROOT / "local/mac").resolve()
    out.mkdir(parents=True, exist_ok=True)
    made = build(out)
    searched = check(made, linked, lambda name: not name.startswith(("@", "/usr/lib/", "/System/")))
    run("codesign", "--verify", "--deep", "--strict", made)
    if "--try" in sys.argv:
        launcher(made, out / "try", "-DTRY")
    report(finder_window.disk_image(made, out / f"{NAME}-{VERSION}-mac-{CALLED}.dmg", PARTS / f"background-{CALLED}.png"), searched)
