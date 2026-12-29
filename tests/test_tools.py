import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import secret_scan  # noqa: E402

from aniforge import config  # noqa: E402


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    for command in (["init", "-q"], ["config", "user.email", "test@example.com"], ["config", "user.name", "Test"]):
        subprocess.run(["git", *command], cwd=root, check=True)
    return root


def commit(root, message):
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", message, "--allow-empty"], cwd=root, check=True)


def test_scan_finds_secrets_everywhere(repo, tmp_path):
    private = {"preview model name": "hidden-model-x"}
    (repo / "ok.txt").write_text("fine")
    commit(repo, "first")
    assert secret_scan.scan(private, root=repo) == []
    (repo / "leak.txt").write_text("hidden-model-x")
    assert len(secret_scan.scan(private, root=repo)) == 1  # not committed yet
    commit(repo, "second")
    (repo / "leak.txt").unlink()
    commit(repo, "removed, but still in history")
    assert "history blob" in secret_scan.scan(private, root=repo)[0]
    commit(repo, "mentions hidden-model-x")
    assert any("history commit" in hit for hit in secret_scan.scan(private, root=repo))
    video = tmp_path / "film.mp4"
    video.write_bytes(b"\0\1meta hidden-model-x\0")
    assert any("film.mp4" in hit for hit in secret_scan.scan(private, [video], root=repo))


def test_scan_never_prints_the_secret(repo):
    key = "sk_" + "abcd1234" + "_" + "Z" * 24
    (repo / "a.py").write_text(key)
    hits = secret_scan.scan({}, root=repo)
    assert hits and key not in str(hits)


def test_windows_installer_files():
    from build_windows import resources

    files = {path.as_posix() for path in resources()}
    assert {"aniforge/blender/render_job.py", "aniforge/shared/formats.py", "aniforge/shared/catalogue.json",
            "aniforge/shared/afterglow/project.json", "aniforge/app/art/icon.png"} <= files
    assert all(name.startswith("aniforge/") and not name.startswith(("aniforge/lab/", "aniforge/assets/")) for name in files)


def test_installer_protects_secrets_even_on_a_shared_runner(tmp_path, monkeypatch):
    from app_files import check

    monkeypatch.setattr(secret_scan, "private_strings", lambda: {"API key": "example-private-value"})
    binary = tmp_path / "library.pyd"
    binary.write_bytes(str(Path.home()).encode())
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(SystemExit, match="home folder"):
        check(tmp_path)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert check(tmp_path) == ["API key"]
    binary.write_bytes(b"example-private-value")
    with pytest.raises(SystemExit, match="API key"):
        check(tmp_path)
    binary.write_bytes(b"")
    (tmp_path / "preview.local.json").write_text("{}")
    with pytest.raises(SystemExit, match="private file"):
        check(tmp_path)


def test_key_file(tmp_path, monkeypatch):
    monkeypatch.delenv(config.KEY_NAME, raising=False)
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / ".env")
    assert config.api_key() == ""
    (tmp_path / ".env").write_text("OTHER=1\nexport SARVAM_API_KEY='old'\n")
    assert config.api_key() == "old"
    config.save_api_key(" new ")
    assert config.api_key() == "new" and "OTHER=1" in (tmp_path / ".env").read_text()
    with pytest.raises(ValueError):
        config.save_api_key("two\nlines")


def test_the_package_for_windows(tmp_path, monkeypatch):
    import shutil
    import zipfile

    import pack_windows
    from aniforge.shared.job import build_job
    project, word = tmp_path / "project", "-".join(["secret", "of", "this", "test"])  # the package holds this file too
    shutil.copytree(ROOT / "aniforge/shared/sample_project", project)
    with pytest.raises(SystemExit, match="Render the preview first"):
        pack_windows.pack(project, tmp_path / "a.zip")
    job = build_job(project, project / "render", "preview")
    for shot in job["shots"]:
        place = project / "render/out/preview" / f"{shot['id']}-{shot['key'][:10]}"
        place.mkdir(parents=True)
        for number in range(1, shot["frames"] + 1):
            (place / f"{number:04d}.png").write_bytes(b"picture")
        (place / "done.json").write_text("{}")
    (project / "render/out/preview/film.mp4").write_bytes(b"a film with " + word.encode())
    monkeypatch.setattr(secret_scan, "private_strings", lambda: {"preview model name": word})
    with pytest.raises(SystemExit, match="mac/film.mp4: preview model name"):
        pack_windows.pack(project, tmp_path / "a.zip")
    assert not (tmp_path / "a.zip").exists()
    (project / "render/out/preview/film.mp4").write_bytes(b"film")
    pack_windows.pack(project, tmp_path / "a.zip")
    with zipfile.ZipFile(tmp_path / "a.zip") as archive:
        names = {name.removeprefix("AniForge_Windows/") for name in archive.namelist()}
        start = archive.read("AniForge_Windows/START.bat")
    assert {"START.bat", "job/job.json", "job/captions/index.json", "mac/film.mp4", "code/aniforge/blender/render_job.py", "code/tools/same_job.py"} <= names
    assert not [name for name in names if name.startswith("job/out") or ".env" in name or "Spec" in name or "local/" in name]
    assert not [name for name in names if name.endswith(".vrm") or "windows-handoff" in name]
    assert start.count(b"\n") == start.count(b"\r\n")  # cmd.exe loses its place in files with Mac line ends

    pack_windows.pack(project, tmp_path / "final.zip", "final")
    with zipfile.ZipFile(tmp_path / "final.zip") as archive:
        final = {name.removeprefix("AniForge_Final/") for name in archive.namelist()}
        job = json.loads(archive.read("AniForge_Final/job/job.json"))
        assert b"1920x1080" in archive.read("AniForge_Final/READ ME.txt")
    assert job["mode"] == "final" and job["resolution"] == [1920, 1080]
    assert {name.split("/")[1] for name in final if name.startswith("mac/shot_")} == {f"{shot['id']}-{shot['key'][:10]}" for shot in job["shots"]}
    assert {name for name in final if name.startswith("code/")} == {name for name in names if name.startswith("code/")}


def test_an_installed_app_writes_nothing_inside_itself(tmp_path):
    home = tmp_path / "Library" / "Application Support" / "AniForge"
    code = "from aniforge import config; config.save_api_key('test'); config.save_settings(voice_model='flash'); print(config.api_key())"
    env = {name: value for name, value in os.environ.items() if name not in ("ANIFORGE_LOCAL", config.KEY_NAME)}
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**env, "ANIFORGE_HOME": str(home)}, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "test"
    assert sorted(file.relative_to(home).as_posix() for file in home.rglob("*") if file.is_file()) == [".env", "local/settings.json"]
    assert os.name == "nt" or (home / ".env").stat().st_mode & 0o777 == 0o600


def test_blender_is_found_where_it_was_unpacked_also_after_the_app_was_set_up(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(config, "UNPACKED", [tmp_path, tmp_path / "Downloads"])
    monkeypatch.setitem(config.DEFAULT_BLENDER, "linux", "/usr/bin/blender")
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "settings.json")
    config.save_settings(voice_model="flash")
    assert config.settings()["blender"] == "/usr/bin/blender"
    for place in ("blender-4.5.18-linux-x64", "Downloads/blender-5.10.0-linux-x64", "blender-5.9.1-linux-x64", "Downloads/blender-5.3.1-linux-x64"):
        (tmp_path / place).mkdir(parents=True)
        (tmp_path / place / "blender").touch()
        assert "5.9" not in config.settings()["blender"] and Path(config.settings()["blender"]).is_file()
    assert config.settings()["blender"] == str(tmp_path / "Downloads/blender-5.3.1-linux-x64/blender")
    config.save_settings(blender="/somewhere/blender")
    assert config.settings()["blender"] == "/somewhere/blender"


def test_the_window_of_the_mac_installer():
    """Reads the file as the Finder does: the header, the list of blocks, the start of the tree and its page."""
    sys.path.insert(0, str(ROOT / "tools/installer"))
    import finder_window
    records = [(".", b"icvp", b"blob", b"look"), (".", b"vSrn", b"long", struct.pack(">I", 1)), ("AniForge.app", b"Iloc", b"blob", b"x" * 16)]
    data = finder_window.ds_store(records[::-1])[4:]
    magic, root, size, again = struct.unpack(">4sIII", data[:16])
    assert magic == b"Bud1" and root == again and root + size <= len(data)
    count, = struct.unpack(">I", data[root:root + 4])
    blocks = [(address & ~31, 1 << (address & 31)) for address in struct.unpack(f">{count}I", data[root + 8:root + 8 + 4 * count])]
    directory = root + 8 + 1024
    assert data[directory:directory + 9] == struct.pack(">I", 1) + b"\x04DSDB"
    tree, = struct.unpack(">I", data[directory + 9:directory + 13])
    page, levels, many, pages, room = struct.unpack(">5I", data[blocks[tree][0]:blocks[tree][0] + 20])
    assert (levels, many, pages, room) == (0, 3, 1, 4096)
    at, found = blocks[page][0] + 8, []
    for _ in range(many):
        length, = struct.unpack(">I", data[at:at + 4])
        name, code, kind = data[at + 4:at + 4 + 2 * length].decode("utf-16-be"), data[at + 4 + 2 * length:at + 8 + 2 * length], data[at + 8 + 2 * length:at + 12 + 2 * length]
        at += 12 + 2 * length
        if kind == b"blob":
            length, = struct.unpack(">I", data[at:at + 4])
            at += 4
        else:
            length = 4
        found.append((name, code, kind, data[at:at + length]))
        at += length
    assert found == records
    # the used and the free blocks fill everything behind the header exactly once
    at, free = directory + 13, []
    for power in range(32):
        length, = struct.unpack(">I", data[at:at + 4])
        free += [(offset, 1 << power) for offset in struct.unpack(f">{length}I", data[at + 4:at + 4 + 4 * length])]
        at += 4 + 4 * length
    end = 32
    for offset, length in sorted(blocks + free):
        assert offset == end and offset % length == 0
        end += length
    assert end == 2 ** 31
