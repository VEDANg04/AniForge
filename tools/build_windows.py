"""Build the per-user x64 installer with PyInstaller and Inno Setup 6.

    python tools/build_windows.py OUTPUT_FOLDER PATH_TO_ISCC.EXE

Run from a clean checkout. See windows.yml for the build environment.
"""

import hashlib
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from app_files import CODE_LEFT_OUT, NAME, PARTS, ROOT, VERSION, licences, packages, put, report, run
import secret_scan


def resources():
    """Only tracked resources. Blender needs actual Python files outside the frozen interpreter."""
    for name in run("git", "ls-files", "-z", "--", "aniforge").split("\0"):
        if not name or name.startswith(CODE_LEFT_OUT):
            continue
        path = Path(name)
        if path.suffix != ".py" or path.parts[1] in ("blender", "shared"):
            yield path


def build(folder, compiler):
    from PIL import Image
    from PyInstaller.__main__ import run as freeze

    if run("git", "status", "--porcelain", "--", "aniforge", "tools", "pyproject.toml"):
        sys.exit("Build from a clean checkout.")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        build = Path(temp)
        icon = build / "AniForge.ico"
        with Image.open(ROOT / "aniforge/app/art/icon.png") as picture:
            picture.save(icon)
        freeze(["--name", NAME, "--windowed", "--onedir", "--noupx", "--icon", str(icon),
                "--paths", str(ROOT), "--distpath", temp, "--workpath", str(build / "work"),
                "--specpath", temp, "--collect-submodules", "sarvamai", "--copy-metadata", "sarvamai",
                str(PARTS / "windows.py")])
        app = build / NAME
        for path in resources():
            put(ROOT / path, app / "_internal" / path)
        licences(app / "Licences", packages(),
                 "The shared Qt, PySide6 and Shiboken6 libraries in _internal may be replaced by compatible builds.")
        private = secret_scan.private_strings()
        private["build user profile"] = str(Path.home())
        hits = []
        for path in app.rglob("*"):
            if path.is_file():
                if path.name.lower() in {".env", "preview.local.json", "ledger.jsonl", "settings.json"}:
                    sys.exit(f"Private file in build: {path.name}")
                hits.extend(secret_scan.search(str(path.relative_to(app)), path.read_bytes(), private))
        if hits:
            sys.exit("\n".join(hits))
        subprocess.run([compiler, "/Qp", f"/DVersion={VERSION}", f"/DBuild={build}", f"/O{folder}",
                        PARTS / "windows.iss"], check=True)
    target = folder / f"{NAME}-{VERSION}-windows-x64.exe"
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".exe.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    report(target, sorted(private))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.platform != "win32" or platform.machine() != "AMD64" or sys.maxsize < 2**32:
        sys.exit(__doc__)
    build(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(strict=True))
