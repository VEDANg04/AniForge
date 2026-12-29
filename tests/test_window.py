"""Drives the real window without a screen. Sarvam and Blender are stand-ins, and nothing is spent."""

import json
import os
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QMessageBox, QPushButton, QScrollArea, QSpinBox  # noqa: E402

from aniforge import config  # noqa: E402
from aniforge.app import blender as launcher  # noqa: E402
from aniforge.app import recorder  # noqa: E402
from aniforge.app.scene import ART  # noqa: E402
from aniforge.app.settings import PreviewSetup  # noqa: E402
from aniforge.app.store import Store  # noqa: E402
from aniforge.app.ui import choose  # noqa: E402
from aniforge.app.window import SAMPLES, Window  # noqa: E402
from aniforge.sarvam import designer, director  # noqa: E402
from aniforge.sarvam.voices import Flash, Preview, basic_preview  # noqa: E402
from aniforge.shared import design, formats  # noqa: E402

from test_app_logic import vrm_file  # noqa: E402

WAV = (SAMPLES / "sample_project/audio/line_04_test_tone.wav").read_bytes()


class FakeSarvam:
    voice = Flash()

    def write(self, messages, name, schema, max_tokens):
        assert name == "cast"
        return {"speaker": "1", "pitch": -.05, "pace": .92}

    def speak(self, text, language, speaker, direction, sound, strength, path, purpose, performance=None):
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(WAV)
        return {"model": self.voice.name, "speaker": speaker, "seconds": 1.9, "settings": {}}

    def listen(self, path, language="unknown", purpose="app"):
        return "तो देखिए मैंने क्या सीखा", language


@pytest.fixture(scope="session")
def qt():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qt, tmp_path, monkeypatch):
    (tmp_path / "private").mkdir()
    for name in ("LOCAL", "ENV_FILE", "SETTINGS_FILE", "LEDGER_FILE", "PREVIEW_FILE"):
        monkeypatch.setattr(config, name, tmp_path / "private" / name.lower())
    monkeypatch.delenv(config.KEY_NAME, raising=False)
    made = Window(Store.copy_of(SAMPLES / "sample_project", tmp_path / "home"), tmp_path / "home")
    made.failures = []
    monkeypatch.setattr(made, "fail", lambda error: made.failures.append(str(error)))
    made._sarvam = FakeSarvam()
    config.save_settings(blender=str(tmp_path / "no blender"))  # only one test draws for real
    made.show()
    yield made
    made.close()
    # close() hides the window. Without a running app.exec() the window,
    # its media players and timers can survive into subsequent test cases.
    made.deleteLater()
    qt.sendPostedEvents(made, QEvent.Type.DeferredDelete)


def wait(qt, window, seconds=20):
    end = time.time() + seconds
    while window.worker.busy and time.time() < end:
        qt.processEvents()
        time.sleep(0.005)
    assert not window.worker.busy
    qt.processEvents()


def shots(window, shot_id):
    window.show_page("Shots")
    page = window.pages["Shots"]
    page.list.setCurrentRow([s["id"] for s in window.store.project["shots"]].index(shot_id))
    return page


def test_every_screen_opens_with_and_without_a_project(qt, window):
    for _ in range(2):
        for name in window.pages:
            window.show_page(name)
            qt.processEvents()
        window.new_project()
    assert window.failures == [] and window.store.folder is None  # looking around creates no files


def test_whisper_to_shout_changes_voice_face_and_camera_of_one_shot(qt, window):
    before = {s["id"]: s["key"] for s in window.store.build("final")["shots"]}
    page = shots(window, "shot_03")
    choose(page.direction, "shout")
    page.push_direction()
    shot, line = window.store.shot("shot_03"), window.store.line("line_02")
    assert (line["direction"], line["take"], shot["camera"]) == ("shout", None, "snap_zoom") and "shake_strong" in shot["effects"]
    page.retake()
    wait(qt, window)
    assert window.failures == [] and window.store.line("line_02")["take"] and page.takes.count() == 1
    after = {s["id"]: s["key"] for s in window.store.build("final")["shots"]}
    assert [s for s in before if before[s] != after[s]] == ["shot_03"]
    window.undo_action.trigger()
    window.undo_action.trigger()
    assert {s["id"]: s["key"] for s in window.store.build("final")["shots"]} == before


def test_editing_the_picture(qt, window):
    page = shots(window, "shot_08")
    page.seconds.setValue(4)
    page.effects["dust"].click()
    page.add_action()
    page.change_action(1, who="rudra", move="punch_heavy")
    page.move_action(1, 1.5)
    shot = window.store.shot("shot_08")
    assert shot["seconds"] == 4 and "dust" in shot["effects"] and shot["actions"][1] == {"who": "rudra", "move": "punch_heavy", "start": 1.5, "target": "tara"}
    assert window.store.problems() == [] and page.line_panel.isHidden()
    page.move_action(1, 7)
    assert "start must be" in page.problems.text() and not page.problems.isHidden()
    page.remove_action(1)
    assert page.problems.isHidden()


def test_too_long_speech_offers_a_longer_shot(qt, window):
    page = shots(window, "shot_05")
    page.seconds.setValue(1.5)
    assert not page.lengthen.isHidden() and "too short" in page.problems.text()
    page.make_longer()
    assert page.lengthen.isHidden() and window.store.problems() == []


def test_auto_extend_is_project_wide_and_undoable_from_both_screens(qt, window):
    for name in ("shot_03", "shot_05"):
        window.store.change_shot(name, seconds=1.5)
    before = window.store.project
    window.show_page("Export")
    page = window.pages["Export"]
    assert not page.auto_lengthen.isChecked() and not page.final.isEnabled()
    page.auto_lengthen.click()
    assert not window.store.problems() and page.final.isEnabled()
    assert Store(window.store.folder).project["auto_lengthen"]
    edit = shots(window, "shot_03")
    assert edit.auto_lengthen.isChecked() and edit.lengthen.isHidden()
    window.undo_action.trigger()
    assert window.store.project == before and not edit.auto_lengthen.isChecked()
    edit.auto_lengthen.click()
    assert not window.store.problems() and edit.lengthen.isHidden()
    edit.auto_lengthen.click()
    edit.seconds.setValue(1)
    assert not edit.lengthen.isHidden()


def test_growl_can_be_made_and_exported_without_a_key(qt, window):
    window._sarvam = None
    store = window.store
    store.apply(director.change_line(store.project, "line_02", text="[growl]", meaning="[growl]"))
    page = shots(window, "shot_03")
    assert page.make.text() == "Make growl locally"
    assert window.next_step().name == "voices"
    window.next_button.click()
    wait(qt, window)
    assert not window.failures and not store.lines_without_voice() and window._sarvam is None
    assert store.build("final")["shots"][0]["caption"] is None
    assert formats.chosen_take(store.line("line_02"))["effect"] == "growl"


def test_export_detects_replaced_audio_before_start_and_can_recover(qt, window, monkeypatch):
    store = window.store
    store.change_shot("shot_03", seconds=2.09)
    window.show_page("Export")
    page = window.pages["Export"]
    assert page.final.isEnabled()
    (store.folder / formats.chosen_take(store.line("line_02"))["file"]).write_bytes(WAV)
    calls = []
    monkeypatch.setattr(launcher.Blender, "run", lambda *a, **kw: calls.append(True))
    page.final.click()
    assert "Auto-extend" in window.failures[0] and not calls and not page.final.isEnabled()
    page.auto_lengthen.click()
    assert page.final.isEnabled() and not store.problems()


@pytest.mark.blender
@pytest.mark.skipif(not os.path.isfile(config.settings()["blender"]), reason="Blender is not installed")
def test_auto_extend_renders_the_old_rounding_failure_from_export(qt, window):
    import wave
    config.save_settings(blender=config.find_blender())
    store = window.store
    line = store.line("line_02")
    take = formats.chosen_take(line)
    shot = dict(store.shot("shot_03"), seconds=2.019, line_start=.23, effects=[], actions=[])
    # Previously the editor accepted 2.06 s. Rounding left 1.75 s for 1.83 s
    # of speech, beyond even the old 1.5-frame fade allowance in the mixer.
    path = store.folder / take["file"]
    with wave.open(str(path), "rb") as source:
        params, data = source.getparams(), source.readframes(source.getnframes())
    with wave.open(str(path), "wb") as target:
        target.setparams(params)
        target.writeframes(data + data[:round(.03 * params.framerate) * params.nchannels * params.sampwidth])
    line = dict(line, takes=[dict(take, seconds=1.83)])
    store.apply(dict(store.project, lines=[line], shots=[shot]))
    window.show_page("Export")
    page = window.pages["Export"]
    assert not page.final.isEnabled()
    page.auto_lengthen.click()
    assert page.final.isEnabled() and formats.shot_frames(store.shot("shot_03")) == 56
    page.final.click()
    wait(qt, window, 180)
    assert not window.failures and store.film_is_current("final")
    assert b"mp4a" in store.film("final").read_bytes()


@pytest.mark.parametrize("reason, attempts", [("out of memory", 2), ("Stopped.", 1), ("bad input", 1)])
def test_final_retry_is_bounded_and_retains_the_last_video(qt, window, monkeypatch, reason, attempts):
    folder = window.store.job_folder
    original = folder / "out/final/film.mp4"
    original.parent.mkdir(parents=True)
    original.write_bytes(b"previous film")
    modes = []

    def fail(self, directory, **kw):
        modes.append(json.loads((directory / "job.json").read_text(encoding="utf-8"))["mode"])
        raise launcher.BlenderError(reason)

    monkeypatch.setattr(launcher.Blender, "run", fail)
    window.start_render("final", None, "Rendering", lambda: pytest.fail("failed render marked complete"))
    wait(qt, window)
    assert modes == ["final"] * attempts and original.read_bytes() == b"previous film"
    assert reason in window.failures[0] and "previous final" in window.failures[0]


def test_added_and_deleted_shots(qt, window):
    page = shots(window, "shot_03")
    page.add_shot()
    assert [s["id"] for s in window.store.project["shots"]] == ["shot_03", "shot_01", "shot_05", "shot_08"] and page.selected == "shot_01"
    assert window.store.problems() == []
    shots(window, "shot_05").delete_shot()
    assert window.store.line("line_04") is None and window.store.problems() == []


def test_proposed_change_waits_for_approval(qt, window, monkeypatch):
    page, project = shots(window, "shot_03"), window.store.project
    edit = {"summary": "Louder", "shot": {**formats.full_shot(window.store.shot("shot_03")), "strength": 1.0},
            "new_line": {"direction": "shout", "sound": None, "meaning": "m", "text": "नहीं!"}}
    monkeypatch.setattr(director, "propose_edit", lambda *a: edit)
    answers = iter([False, True])
    monkeypatch.setattr(page, "approve", lambda *a: next(answers))
    page.wish.setText("louder")
    page.ask()
    wait(qt, window)
    assert window.store.project is project
    page.ask()
    wait(qt, window)
    assert window.store.line("line_02")["text"] == "नहीं!" and window.store.shot("shot_03")["strength"] == 1.0


def test_idea_to_script(qt, window, monkeypatch):
    film = json.loads((SAMPLES / "last_gate/project.json").read_text(encoding="utf-8"))
    script = {k: film[k] for k in ("title", "characters", "lines", "shots")} | {"style": "retro"}
    monkeypatch.setattr(director, "write_script", lambda *a, **kw: script)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    window.show_page("Idea")
    page = window.pages["Idea"]
    page.length.setValue(45)
    page.heard("एक लड़ाई")
    page.start()
    wait(qt, window)
    assert window.store.project["title"] == "The Last Gate" and window.store.problems() == [] and "एक लड़ाई" in window.store.project["idea"]
    assert window.store.project["characters"][0]["source"]  # Tara keeps the look she already had
    assert window.store.project["style"] == "retro" and page.style.value() == "retro"
    page.style.cards["pastel"].click()
    assert window.store.project["style"] == "pastel" and window.store.problems() == []

    def fails(*a, **kw):
        raise director.PlanError(["Give each character a different name."], {k: script[k] for k in ("title", "characters", "lines")})
    monkeypatch.setattr(director, "write_script", fails)
    page.start()
    wait(qt, window)
    assert "could not turn this idea into a script" in str(window.failures[-1]) and window.store.project["shots"] == film["shots"]


def test_missing_voices_then_a_video(qt, window, monkeypatch, tmp_path):
    monkeypatch.setattr("aniforge.app.window.available_mb", lambda: 8000)  # Exercise movie output even on a busy host.
    window.store.apply({**window.store.project, "lines": [{**l, "take": None} for l in window.store.project["lines"]]})
    window.show_page("Export")
    page = window.pages["Export"]
    assert not page.preview.isEnabled()
    page.speak_all()
    wait(qt, window)
    assert window.store.lines_without_voice() == [] and page.preview.isEnabled()

    fake = tmp_path / "fake.py"
    fake.write_text("""
import json, sys
from pathlib import Path
folder = Path(sys.argv[-1]); job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
print("noise from Blender")
for shot in job["shots"]:
    place = folder / "out" / job["mode"] / f"{shot['id']}-{shot['key'][:10]}"
    place.mkdir(parents=True); (place / "done.json").write_text("{}")
    print("ANIFORGE " + json.dumps({"event": "shot_done", "shot": shot["id"], "reused": False}), flush=True)
(folder / "out" / job["mode"] / "film.mp4").write_bytes(b"x")
print("ANIFORGE " + json.dumps({"event": "film_done"}), flush=True)
""")
    config.save_settings(blender=sys.executable)
    monkeypatch.setattr(launcher, "command", lambda executable, script, *args: [str(executable), str(fake), *map(str, args)])
    page.render_film("preview")
    wait(qt, window)
    assert window.failures == [] and page.film.is_file() and window.store.film_is_current()
    assert window.message.text() == "" and not window.bar.isVisible()  # not "Rendering shot 3 of 3" for ever
    assert window.next_step().name == "watch" and not page.watch.isHidden() and page.old.isHidden()
    assert Store(window.store.folder).film_is_current()  # also after the app was closed
    window.store.apply({**window.store.project, "style": "manga"})
    window.refresh()
    assert window.next_step().name == "preview" and not page.old.isHidden()


def test_without_the_renderer_the_reason_is_shown(qt, window, monkeypatch, tmp_path):
    monkeypatch.setattr(launcher.Blender.__init__, "__defaults__", (tmp_path / "gone.py",))
    (tmp_path / "blender").write_text("")
    config.save_settings(blender=str(tmp_path / "blender"))
    window.show_page("Export")
    window.pages["Export"].render_film("preview")
    wait(qt, window)
    assert "missing from this copy" in window.failures[0]


@pytest.mark.blender
@pytest.mark.skipif(not os.path.isfile(config.settings()["blender"]), reason="Blender is not installed")
def test_the_real_renderer_from_the_real_window(qt, window, monkeypatch):
    config.save_settings(blender=config.find_blender())
    opened = []
    monkeypatch.setattr("aniforge.app.export.QDesktopServices.openUrl", lambda url: opened.append(url.toLocalFile()))
    page = shots(window, "shot_08")
    page.stills(["shot_08"])
    wait(qt, window, 40)
    assert not page.stage.picture.isNull() and page.stage.text == "" and window.store.picture("shot_08")[1] and page.draw_one.isHidden()
    window.show_page("Characters")
    card = window.pages["Characters"].cards["tara"]
    card.draw()
    wait(qt, window, 40)
    assert window.failures == []
    assert len(list(window.store.job_folder.glob("out/still/shot_08-*.png"))) == 1 and card.picture_path().is_file()
    window.pages["Export"].save_job()
    index = json.loads((window.store.job_folder / "captions/index.json").read_text(encoding="utf-8"))
    assert opened and index["resolution"] == [1920, 1080] and index["shot_05"]["text"] == "तो देखिए, मैंने क्या सीखा!"


def test_only_languages_with_a_voice_are_offered(qt, window, monkeypatch):
    """An English character was offered, but had no voice, so the film could not be finished."""
    monkeypatch.setitem(window.voice_model().voices, "ml-IN", [])  # which languages have voices depends on the version of sarvamai
    window.refresh()
    offered = dict(window.languages())
    assert "en-IN" in offered and "ml-IN" not in offered
    idea = window.pages["Idea"]
    for box in (idea.first, idea.second):
        assert {box.itemData(n) for n in range(box.count())} - {""} == set(offered)
    idea.second.setCurrentIndex(idea.second.findData("en-IN"))
    window.refresh()
    assert (idea.first.currentData(), idea.second.currentData()) == ("hi-IN", "en-IN")

    window.show_page("Characters")
    card = window.pages["Characters"].cards["tara"]
    for language in offered:
        card.change(language=language)
        assert card.language.currentData() == language and window.voice.voices[language] and "director" in card.casting.text()
    card.change(language="en-IN")
    card.voice.setText("Soft, slow and deliberate")
    card.direct_voice()
    assert card.character["voice_brief"] == "Soft, slow and deliberate"
    assert all(line.get("take") is None for line in window.store.project["lines"] if line["who"] == "tara")


def test_character_parts_and_import(qt, window, monkeypatch, tmp_path):
    window.show_page("Characters")
    card = window.pages["Characters"].cards["tara"]
    parts = {**window.store.project["characters"][0]["source"]["parts"], "hair_colour": "#112233"}
    monkeypatch.setattr(director, "choose_parts", lambda *a: {"parts": parts, "not_available": [{"asked": "wings", "nearest": "cape"}, {"asked": "sword", "nearest": "nothing"}]})
    card.description.setPlainText("wings")
    card.ask()
    wait(qt, window)
    assert card.character["source"]["parts"]["hair_colour"] == "#112233" and card.missing.text().endswith("wings (nearest: cape); sword")
    card.pieces["cape"].click()
    assert "cape" in card.character["source"]["parts"]["pieces"]

    good = {"VRMC_vrm": {"meta": {"name": "Mira"}, "humanoid": {"humanBones": {b: {} for b in __import__("aniforge.app.vrm", fromlist=["x"]).BONES}}}}
    model = vrm_file(tmp_path / "m.vrm", good)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.No)
    card.import_path(model)
    assert card.character["source"]["type"] == "maker"  # the licence was not confirmed
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Yes)
    card.import_path(model)
    assert card.character["source"]["type"] == "vrm" and window.store.problems() == [] and window.store.build("preview")
    card.import_path(tmp_path / "x.blend")
    assert "scripts" in window.failures[0]


def test_settings(qt, window):
    window.show_page("Settings")
    page = window.pages["Settings"]
    assert "No key yet" in page.key_state.text()
    page.key.setText("test-key")
    page.save_key()
    assert config.api_key() == "test-key" and page.key.text() == "" and "saved" in page.key_state.text()
    choose(page.voice, "preview")
    page.pick_voice()
    assert "preview.local.json" in window.failures[0] and page.voice.currentData() == "flash"


def test_create_preview_in_settings(qt, window, monkeypatch):
    window.show_page("Settings")
    page = window.pages["Settings"]
    option = page.voice.model().item(page.voice.findData("preview"))
    assert not option.isEnabled() and not page.save_rate.isEnabled()
    assert page.preview_path.toPlainText() == str(config.PREVIEW_FILE)
    opened = []
    monkeypatch.setattr("aniforge.app.settings.QDesktopServices.openUrl", lambda url: opened.append(url.toLocalFile()) or True)
    page.open_preview_folder()
    assert os.path.samefile(opened[0], config.PREVIEW_FILE.parent)
    dialog = PreviewSetup(page)
    dialog.model_id.setText("local-test-model")
    dialog.save()
    assert "price" in dialog.problem.text() and not config.PREVIEW_FILE.exists()
    dialog.rate.setText("4.2")
    dialog.save()
    assert "speaker" in dialog.problem.text() and not config.PREVIEW_FILE.exists()
    dialog.speakers["en-IN"].setText("one, two")
    dialog.speakers["hi-IN"].setText("three")
    dialog.save()
    assert dialog.result() and option.isEnabled() and page.voice.currentData() == "flash"
    assert config.settings()["voice_model"] == "flash" and not config.LEDGER_FILE.exists()
    choose(page.voice, "preview")
    page.pick_voice()
    model = window.voice
    assert isinstance(model, Preview) and model.credits == 4.2 and window._sarvam is None
    assert model.request("Hello", "en-IN", model.voices["en-IN"][1], "happy", None, 1)["speaker"] == "two"
    assert model.request("Hi", "hi-IN", model.voices["hi-IN"][0], "neutral", None, 1)["text"] == "Hi"


def test_import_preview_validates_before_replace_and_reloads(qt, window, tmp_path, monkeypatch):
    window.show_page("Settings")
    page = window.pages["Settings"]
    source = tmp_path / "from another pc.json"
    monkeypatch.setattr("aniforge.app.settings.QFileDialog.getOpenFileName", lambda *args: (str(source), ""))
    data = basic_preview("local-test-model", {"hi-IN": ["one"]}, None)
    data.update(display_name="Test preview", extra_parameters={"quality": "test"})
    data["directions"]["happy"] = "<bright>{text}"
    source.write_text(json.dumps(data), encoding="utf-8-sig")
    page.import_preview()
    assert not window.failures and not page.rate.text() and "cannot include" in page.billing.text()
    assert page.voice.itemText(page.voice.findData("preview")) == "Test preview"
    previous = config.PREVIEW_FILE.read_bytes()
    assert json.loads(previous) == data
    for broken in ("{", "[]", json.dumps({**data, "voices": {"hi-IN": "private-voice"}}),
                   json.dumps({**data, "directions": {}}), json.dumps({**data, "api_key": "private-key"})):
        source.write_text(broken)
        page.import_preview()
        assert config.PREVIEW_FILE.read_bytes() == previous
        assert "private-" not in window.failures.pop()
    source.write_text(json.dumps({**data, "display_name": "Updated"}))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    page.import_preview()
    assert config.PREVIEW_FILE.read_bytes() == previous
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    page.import_preview()
    assert Preview().display_name == "Updated" and not window.failures
    config.PREVIEW_FILE.write_text("null")
    page.reload_preview()
    assert "JSON" in page.preview_state.text() and not page.save_rate.isEnabled()
    config.PREVIEW_FILE.write_bytes(previous)
    page.reload_preview()
    assert page.voice.itemText(page.voice.findData("preview")) == "Test preview"


def test_preview_setup_requires_explicit_unpriced_choice(qt, window):
    window.show_page("Settings")
    page = window.pages["Settings"]
    config.save_api_key("test-private-key")
    dialog = PreviewSetup(page)
    dialog.unpriced.setChecked(True)
    dialog.speakers["hi-IN"].setText("speaker")
    for invalid in ("test-private-key", "bulbul:v4-flash"):
        dialog.model_id.setText(invalid)
        dialog.save()
        assert dialog.problem.text() and not config.PREVIEW_FILE.exists()
    dialog.model_id.setText("local-test-model")
    dialog.save()
    assert Preview().credits is None and "cannot include" in page.billing.text()
    assert "test-private-key" not in config.PREVIEW_FILE.read_text()


def test_one_task_at_a_time_and_errors_come_back(qt, window):
    def slow(tell):
        time.sleep(0.1)
        raise RuntimeError("no luck")
    assert window.run("Slow", slow, print) and not window.run("Second", slow, print)
    assert "Wait" in window.message.text()
    wait(qt, window)
    assert window.failures == ["no luck"]


def test_recording_checks(tmp_path):
    with pytest.raises(RuntimeError, match="too short"):
        recorder.save(b"\1\1" * 100, tmp_path / "a.wav")
    with pytest.raises(RuntimeError, match="microphone"):
        recorder.save(b"\0\0" * recorder.RATE, tmp_path / "a.wav")
    assert recorder.save(b"\0\x10" * recorder.RATE * 40, tmp_path / "a.wav").stat().st_size == recorder.MAX_SECONDS * recorder.RATE * 2 + 44


def test_change_location_without_replacing_the_cast(qt, window, monkeypatch):
    from test_direction import PLACE
    page = window.pages["Idea"].place
    project = window.store.project
    window.pages["Idea"].refresh()
    monkeypatch.setattr(window._sarvam, "write", lambda *args: PLACE)
    monkeypatch.setattr(window._sarvam, "studio", False, raising=False)  # without the studio models a place is made of simple shapes
    page.design_new()
    assert "Describe the new location first." in window.failures.pop()
    page.wish.show_text("Glass dunes")
    page.design_new()
    wait(qt, window)
    assert window.store.project == {**project, "setting": PLACE} and page.wish.toPlainText() == ""
    window.undo_action.trigger()
    assert window.store.project == project


def test_the_place_in_words_can_be_changed_with_a_sentence_and_by_hand(qt, window, monkeypatch):
    from test_place import answer, thing
    page, project = window.pages["Idea"].place, window.store.project
    answers, asked = [answer("yard", things=[thing("well"), thing("bench", count=3), thing("stall", "left")], named=[], edge="wall"), answer("yard", things=[thing("well"), thing("bench", count=3), thing("lanterns", "above")], named=[], edge="wall")], []

    def write(messages, name, *rest, **more):
        asked.append(messages[-1]["content"])
        return answers.pop(0)
    monkeypatch.setattr(window._sarvam, "write", write)
    monkeypatch.setattr(window._sarvam, "studio", True, raising=False)
    page.wish.show_text("The yard of an old inn")
    page.design_new()
    wait(qt, window)
    setting = window.store.project["setting"]
    assert setting["place"]["space"] == "yard" and len(setting["place"]["free"]) == 4 and not window.failures and window.store.problems() == []
    assert window.store.project["shots"] == project["shots"]
    texts = [one.text() for one in page.rows.findChildren(QLabel)]
    assert any("Stall, on the left" in text for text in texts) and page.change.isVisibleTo(page)
    page.wish.show_text("lanterns above, and no stall")
    page.change_it()
    wait(qt, window)
    assert [row["what"] for row in window.store.project["setting"]["place"]["things"]] == ["well", "bench", "lanterns"] and "no stall" in asked[-1]
    assert window.store.project["setting"]["place"]["free"] == setting["place"]["free"]  # nobody walks elsewhere because of it
    boxes = [box for box in page.rows.findChildren(QSpinBox)]
    boxes[1].setValue(5)
    boxes[1].editingFinished.emit()
    assert window.store.project["setting"]["place"]["things"][1]["count"] == 5
    remove = [one for one in page.rows.findChildren(QPushButton) if one.accessibleName() == "Remove Well"][0]
    remove.click()
    assert [row["what"] for row in window.store.project["setting"]["place"]["things"]] == ["bench", "lanterns"]
    for _ in range(4):
        window.undo_action.trigger()
    assert window.store.project == project


def test_switch_to_direct_account_billing_then_enter_a_rate(qt, window):
    data = json.loads((config.ROOT / "preview.local.example.json").read_text(encoding="utf-8"))
    data.update(account_billing=True, credits_per_1000_characters=None)
    config.write_json(config.PREVIEW_FILE, data)
    window.show_page("Settings")
    page = window.pages["Settings"]
    choose(page.voice, "preview")
    page.pick_voice()
    assert window.voice.credits is None and "cannot include" in page.billing.text()
    page.rate.setText("4.2")
    page.save_price()
    assert window.voice.credits == 4.2 and not page.billing.text()
    choose(page.voice, "flash")
    page.pick_voice()
    assert isinstance(window.voice, Flash)


def test_the_red_button_leads_from_an_idea_to_the_voices(qt, window, monkeypatch):
    film = json.loads((SAMPLES / "last_gate/project.json").read_text(encoding="utf-8"))
    script = {"title": film["title"], "shots": film["shots"], "lines": [{**line, "take": None, "takes": []} for line in film["lines"]],
              "characters": [{**c, "description": "A guard", "source": None} for c in film["characters"]]}
    monkeypatch.setattr(director, "write_script", lambda *a, **kw: script)
    monkeypatch.setattr(designer, "design_character", lambda *a, style: {"design": design.blank(stance="person", like="human", covering="skin"), "not_available": []})
    window.new_project()
    window.do_next()
    assert "Describe the scene" in window.message.text() and not window.worker.busy  # nothing written yet
    window.pages["Idea"].text.show_text("A guard and her teacher")
    window.pages["Idea"].length.setValue(60)
    seen = []
    for _ in range(4):
        seen.append(window.next_step().name)
        assert window.next_button.isVisible() or seen[-1] == "settings"
        if seen[-1] == "settings":
            break
        window.next_button.click()
        wait(qt, window)
    assert window.store.problems() == []
    assert seen == ["script", "voices", "lengthen", "settings"] and window.failures == []  # one line begins with a laugh, which needs room. Blender is missing here
    assert window.next_step().text.startswith("Blender") and window.store.lines_without_voice() == []
    assert window.store.folder.parent == window.home  # not the folder with the real films of this computer


def test_a_shot_that_is_too_short_is_said_in_words_and_fixed_by_the_button(qt, window):
    page = shots(window, "shot_05")
    page.seconds.setValue(1)
    page.list.setCurrentRow(0)
    window.show_page("Export")
    step = window.next_step()
    assert step.text.startswith("Shot 2 is too short for the line of Tara: it needs") and "shot_" not in window.pages["Export"].blocked.text()
    window.next_button.click()
    assert window.store.problems() == [] and page.selected == "shot_05" and window.stack.currentWidget() is page


def test_a_character_without_a_look_stops_the_video_with_a_reason(qt, window):
    window.store.change_character("tara", source=None)
    window.show_page("Export")
    page = window.pages["Export"]
    assert not page.preview.isEnabled() and "Tara has no look yet." in page.blocked.text() and window.next_step().name == "characters"


def test_a_voice_can_be_heard_and_is_made_once(qt, window):
    window.show_page("Characters")
    page, played = window.pages["Characters"], []
    page.play = played.append
    for _ in range(2):
        page.cards["tara"].listen()
        wait(qt, window)
    assert len(played) == 2 and played[0] == played[1] and played[0].is_file() and window.failures == []


def test_the_idea_of_one_film_never_lands_in_another(qt, window, tmp_path):
    films = []
    for idea in ("a storm", "a wedding"):
        store = Store.copy_of(SAMPLES / "sample_project", tmp_path / "home")
        store.apply({**store.project, "idea": idea})
        films.append(store.folder)
    window.open_store(lambda: Store(films[0]))
    window.show_page("Idea")
    window.show_page("Export")
    window.open_store(lambda: Store(films[1]))  # from another screen, so the Idea screen still shows the first film
    window.close()
    assert [Store(folder).project["idea"] for folder in films] == ["a storm", "a wedding"]
    window.show_page("Idea")
    page = window.pages["Idea"]
    page.text.setFocus()
    page.text.setPlainText("a wedding in the rain")
    window.open_store(lambda: Store(films[0]))  # while the user is still typing
    assert page.text.toPlainText() == "a storm" and [Store(folder).project["idea"] for folder in films] == ["a storm", "a wedding in the rain"]


def test_recent_films_and_the_title(qt, window, tmp_path):
    first = window.store.folder
    window.show_page("Idea")
    page = window.pages["Idea"]
    page.title.setText("Two Friends")
    page.rename()
    (tmp_path / "home/broken").mkdir()
    (tmp_path / "home/broken/project.json").write_text("{")
    window.new_project()
    assert window.recent() == [("Two Friends", first)] and not page.others.isHidden()
    window.fill_recent()
    window.recent_menu.actions()[0].trigger()
    assert window.store.folder == first and page.others.isHidden()


def test_nothing_is_cut_off_in_the_smallest_window(qt, window):
    window.resize(window.minimumSize())
    for name, page in window.pages.items():
        window.show_page(name)
        if name == "Characters":
            for card in page.cards.values():
                card.review_voice.show()  # the widest state: a voice sample waits for a decision
        for row in range(page.list.count() if name == "Shots" else 1):
            if name == "Shots":
                page.list.setCurrentRow(row)
            qt.processEvents()
            for area in page.findChildren(QScrollArea):
                assert area.widget().minimumSizeHint().width() <= area.viewport().width(), (name, row)


def test_the_film_strip_does_what_the_fields_do(qt, window):
    window.open_example()
    page = shots(window, "shot_01")
    strip, shown = page.list, window.store.project["shots"]
    window.show()
    qt.processEvents()
    QTest.keyClick(strip, Qt.Key.Key_Right)
    assert page.selected == "shot_02" and "Rudra" in strip.accessibleName()
    left, wide = strip.edges()[3]
    QTest.mouseClick(strip, Qt.MouseButton.LeftButton, pos=QPoint(round(left + wide / 2), 40))
    assert page.selected == "shot_04"
    end, scale = QPoint(round(left + wide), 40), wide / shown[3]["seconds"]
    QTest.mousePress(strip, Qt.MouseButton.LeftButton, pos=end)
    QTest.mouseMove(strip, end + QPoint(round(scale), 0))
    QTest.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=end + QPoint(round(scale), 0))
    assert window.store.project["shots"][3]["seconds"] == pytest.approx(shown[3]["seconds"] + 1, abs=0.13) and page.seconds.value() > shown[3]["seconds"]
    window.step(window.store.undo)
    assert window.store.project["shots"] == shown
    QTest.mousePress(strip, Qt.MouseButton.LeftButton, pos=end)
    QTest.mouseMove(strip, end - QPoint(5000, 0))
    QTest.mouseRelease(strip, Qt.MouseButton.LeftButton, pos=end - QPoint(5000, 0))
    assert window.store.project["shots"][3]["seconds"] == formats.MIN_SHOT  # never shorter than the renderer can draw


def test_the_film_strip_survives_a_broken_voice_and_a_missing_picture(qt, window):
    folder = window.store.place()
    line = next(l for l in window.store.project["lines"] if l.get("take"))
    for take in line["takes"]:
        (folder / take["file"]).write_bytes(b"this is not sound")
    page = shots(window, next(s["id"] for s in window.store.project["shots"] if s.get("line") == line["id"]))
    window.show()
    page.refresh()
    assert not page.list.grab().isNull() and len(page.list.clips) == len(window.store.project["shots"]) and window.failures == []


def test_a_picture_of_a_shot_comes_from_the_newest_drawing(window):
    store = window.store
    store.place()
    still = store.job_folder / "out/still/shot_03-aaaaaaaaaa.png"
    still.parent.mkdir(parents=True)
    still.write_bytes(b"")
    assert store.picture("shot_03") == (still, False) and store.picture("shot_08") == (None, False)
    frames = store.job_folder / "out/preview/shot_03-bbbbbbbbbb"
    frames.mkdir(parents=True)
    for number in (1, 2, 3):
        (frames / f"{number:04}.png").write_bytes(b"")
    store.remember_made(store.project, {"mode": "preview", "output": "out", "shots": [{"id": "shot_03", "key": "b" * 20, "frames": 3}]})
    assert store.picture("shot_03") == (frames / "0002.png", True)
    store.change_shot("shot_03", seconds=2.0)
    assert store.picture("shot_03") == (frames / "0002.png", False)


def test_nothing_moves_when_the_system_asks_for_less_motion(qt, window, monkeypatch):
    for name in ("scene", "window"):
        monkeypatch.setattr(f"aniforge.app.{name}.calm", lambda: True)
    window.open_store(lambda: Store(home=window.home))
    window.show()
    window.next_button.timer.stop()
    window.show_page("Characters")
    window.show_page("Idea")
    qt.processEvents()
    window.next_button.flare()
    assert window.wipe.isHidden() and not window.next_button.timer.isActive() and not window.pages["Idea"].hero.playing


@pytest.mark.parametrize("reduced", [False, True])
def test_a_finished_film_starts_and_a_refresh_does_not_stop_it(qt, window, monkeypatch, reduced):
    monkeypatch.setattr("aniforge.app.export.calm", lambda: reduced)
    window.store.place()
    film = window.store.job_folder / "out/preview/film.mp4"
    film.parent.mkdir(parents=True)
    film.write_bytes((ART / "trailer.mp4").read_bytes())
    page = window.pages["Export"]
    page.show_film("preview")
    if reduced:
        QTest.qWait(250)
        assert not page.stage.playing and not page.player.position()
        page.play_or_pause()
    window.refresh()  # comes right after a render, before the film is open
    end = time.time() + 10
    while page.player.position() < 200 and time.time() < end:
        qt.processEvents()
        time.sleep(0.005)
    assert page.stage.playing and page.player.position() >= 200 and page.strip.head > 0
    page.play_or_pause()
    assert not page.stage.playing and window.failures == []


def test_still_review_checks_pixels_permission_and_current_shot(qt, window, monkeypatch):
    from PySide6.QtGui import QImage
    from aniforge.app.shots import review_image
    store = window.store
    page = shots(window, store.project["shots"][0]["id"])
    job = store.build("still", [page.selected])
    shot = job["shots"][0]
    target = store.job_folder / "out/still" / f"{page.selected}-{shot['key'][:10]}.png"
    target.parent.mkdir(exist_ok=True, parents=True)
    image = QImage(1024, 512, QImage.Format.Format_RGB32)
    image.fill(0)
    image.setText("Author", "private metadata")
    assert image.save(str(target))
    store.remember_made(store.project, job)
    window.refresh()
    assert page.review.isEnabled()
    sent = []
    def review(api, data):
        sent.append(data)
        return {"observation": "Cropped", "suggestion": "Use a wide camera"}
    monkeypatch.setattr(director, "review_still", review)
    replies = iter([QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.Yes])
    monkeypatch.setattr(QMessageBox, "exec", lambda self: next(replies))
    project = store.project
    page.review.click()
    assert not sent
    page.review.click()
    wait(qt, window)
    picture = QImage.fromData(sent[0])
    assert picture.width() == 768 and picture.height() == 384 and not picture.textKeys()
    assert store.project is project and page.wish.text() == "Use a wide camera"
    for path, fresh in ((target, False), (store.folder / "project.json", True)):
        monkeypatch.setattr(store, "picture", lambda _: (path, fresh))
        with pytest.raises(ValueError):
            review_image(store, page.selected)
    assert len(sent) == 1


def test_interview_rehearsal_and_story_checks_are_advisory(qt, window, monkeypatch):
    from aniforge.app import story, consult
    from aniforge.shared import continuity
    from aniforge.app import series
    store = window.store
    event = dict(actor="tara", time=90, kind="belief", topic="letter", value="lost")
    project = continuity.propose(store.project, [event, dict(event, time=99, value="found")])
    for proposal in list(project["proposals"]):
        project = continuity.review(project, proposal, True)
    store.apply(project)
    series.approve(window.home, store)
    original = store.project
    calls = []
    monkeypatch.setattr(window._sarvam, "converse", lambda messages: calls.append(messages) or "How fast?", raising=False)
    dialog = consult.Conversation(window, window, idea="A chase")
    dialog.show()
    assert not calls
    dialog.send.click()
    wait(qt, window)
    assert dialog.input.toPlainText() == "" and "How fast?" in dialog.log.toPlainText()
    dialog.input.setPlainText("Slowly")
    dialog.send.click()
    wait(qt, window)
    assert [m["role"] for m in calls[1]] == ["system", "user", "assistant", "user"]
    dialog.reject()
    page = shots(window, "shot_03")
    scene = story.Story(page)
    scene.show()
    assert scene.known.count() == 1
    monkeypatch.setattr(consult, "confirm_text", lambda *a, **kw: "letter")
    monkeypatch.setattr(window._sarvam, "search", lambda query, docs: [1, 0], raising=False)
    scene.search()
    wait(qt, window)
    assert scene.known.count() == 2 and "found" in scene.known.item(0).text()
    role = consult.Conversation(scene, window, actor=json.dumps(scene.context()))
    role.show()
    role.input.setPlainText("Where is it?")
    role.send.click()
    wait(qt, window)
    role.reject()
    assert [m["role"] for m in calls[2]] == ["system", "user"]
    assert "found" in str(calls[2]) and "lost" not in str(calls[2]) and "test_tone" not in str(calls[2])
    results = []
    monkeypatch.setattr(window._sarvam, "decide", lambda state, questions: {"secret": .05}, raising=False)
    monkeypatch.setattr(story, "scores", lambda parent, title, result: results.append(result))
    monkeypatch.setattr(story, "confirm_text", lambda *args: False)
    scene.check()
    assert not results and not window.worker.busy
    monkeypatch.setattr(story, "confirm_text", lambda *args: True)
    scene.check()
    wait(qt, window)
    assert results == [{"secret": .05}] and store.project is original and not window.failures


def test_clef_compares_only_two_current_stills_in_order(qt, window, monkeypatch):
    from PySide6.QtGui import QImage
    from aniforge.app import shots as editor
    store = window.store
    page = shots(window, "shot_05")
    job = store.build("still", ["shot_03", "shot_05"])
    for color, shot in zip((0xff112233, 0xff667788), job["shots"]):
        target = store.job_folder / "out/still" / f"{shot['id']}-{shot['key'][:10]}.png"
        target.parent.mkdir(exist_ok=True, parents=True)
        image = QImage(32, 32, QImage.Format.Format_RGB32)
        image.fill(color)
        image.setText("author", "hidden")
        assert image.save(str(target))
    store.remember_made(store.project, job)
    window.refresh()
    choose(page.reviewer, "compare")
    answers = iter([QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Yes])
    monkeypatch.setattr(QMessageBox, "exec", lambda self: next(answers))
    pictures = []
    def check(state, questions, **kw):
        pictures.extend(kw["pictures"])
        return {"continuity": .4}
    monkeypatch.setattr(window._sarvam, "decide", check, raising=False)
    monkeypatch.setattr(editor, "scores", lambda *a: None)
    page.review.click()
    assert not window.worker.busy and not pictures
    page.review.click()
    wait(qt, window)
    frames = [QImage.fromData(pic) for pic in pictures]
    assert [f.pixel(0, 0) for f in frames] == [0xff112233, 0xff667788]
    assert all(not f.textKeys() for f in frames)
    assert not window.failures and not page.wish.text()


def test_kimi_uses_confirmed_bytes_and_only_with_studio_enabled(qt, window, monkeypatch, tmp_path):
    from aniforge.app import export
    video = b"\x00\x00\x00\x18ftypisom" + bytes(16)
    path = tmp_path / "film.mp4"
    path.write_bytes(video)
    window.show_page("Export")
    page = window.pages["Export"]
    monkeypatch.setattr(export.QFileDialog, "getOpenFileName", lambda *a: (str(path), ""))
    sent = []
    monkeypatch.setattr(window._sarvam, "review_video", lambda clip: sent.append(clip) or "Review", raising=False)
    monkeypatch.setattr(export, "report", lambda *a: None)
    def confirm(box):
        assert "audio and metadata" in box.text() and str(path) in box.text()
        path.write_bytes(b"new version")
        return QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "exec", lambda box: QMessageBox.StandardButton.Cancel)
    page.motion_review.click()
    assert not sent and not window.worker.busy
    monkeypatch.setattr(QMessageBox, "exec", confirm)
    page.motion_review.click()
    wait(qt, window)
    assert sent == [video] and not window.failures
    window.show_page("Settings")
    window.pages["Settings"].studio.click()
    window.show_page("Export")
    assert page.motion_review.isHidden()
    window.show_page("Idea")
    assert window.pages["Idea"].interview.isHidden()
    editor = shots(window, "shot_03")
    assert editor.reviewer.isHidden() and editor.search_moves.isHidden()


def test_technique_ranking_sends_only_generic_labels(qt, window, monkeypatch):
    from aniforge.app import techniques
    project = window.store.project
    page = shots(window, "shot_03")
    techniques.save(window.home, project, page.shot)
    shown = []
    monkeypatch.setattr(techniques, "search_library", lambda parent, app, entries, done: shown.extend(entries))
    page.search_moves.click()
    assert len(shown) == 1 and "tara" not in shown[0].lower() and "teacher" not in shown[0].lower()
    assert not window.failures and window.store.project is project


def test_silent_script_keeps_manual_look_and_resets_on_new_project(qt, window, monkeypatch):
    page = window.pages["Idea"]
    window.show_page("Idea")
    film = window.store.project
    def write(api, idea, seconds, languages, silent, roles, direct, scout):
        assert roles[0]['id'] == film['characters'][0]['id']
        assert silent and "Required visual style: pastel" in idea
        return {**film, "style": "manga", "lines": [], "shots": [{**film["shots"][0], "line": None}]}
    monkeypatch.setattr(director, "write_script", write)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    page.style.cards["pastel"].click()
    page.silent.setChecked(True)
    page.start()
    wait(qt, window)
    assert not window.failures and window.store.project["style"] == "pastel" and not window.store.project["lines"]
    assert window.store.lines_without_voice() == [] and window.next_step().name != "voices"
    window.new_project()
    assert not page.silent.isChecked() and page.auto_style.isChecked()
    window.show_page("Settings")
    window.pages["Settings"].studio.click()
    assert config.settings()["studio_models"] is False and window._sarvam is None


def test_words_become_a_creature_that_can_be_changed_by_hand(qt, window, monkeypatch):
    window.show_page("Characters")
    card = window.pages["Characters"].cards["tara"]
    dragon = design.blank(like="dragon", covering="scales", wings="leather")
    monkeypatch.setattr(designer, "design_character", lambda *a, style: {"design": dragon, "not_available": [{"asked": "a hat", "nearest": "horns"}]})
    card.description.setPlainText("A shy dragon with a hat")
    card.make.click()
    wait(qt, window)
    seed = card.character["source"]["shape_seed"]
    assert card.character["source"] == {"type": "design", "design": dragon, "shape_seed": seed}
    assert card.missing.text().endswith("a hat (nearest: horns)")
    assert card.character["description"] == "A shy dragon with a hat" and window.store.problems() == [] and window.store.build("preview")
    fields, rows = card.form.fields, card.form.rows
    assert not card.form.isHidden() and not rows.isRowVisible(fields["outfit"]) and rows.isRowVisible(fields["muzzle"])
    choose(fields["manner"], "shy")
    card.form.push()
    card.form.sliders["size"].setValue(220)
    choose(fields["stance"], "bird")  # the head of a dragon does not go with it, so the first bird is taken
    card.form.push()
    now = card.character["source"]["design"]
    assert card.character["source"]["shape_seed"] == seed
    assert (now["manner"], now["size"], now["stance"], now["like"]) == ("shy", 2.2, "bird", "eagle") and window.store.problems() == []
    choose(fields["stance"], "person")
    card.form.push()
    assert rows.isRowVisible(fields["outfit"]) and not rows.isRowVisible(fields["muzzle"])
    window.undo_action.trigger()
    assert card.character["source"]["design"]["stance"] == "bird"


def test_workshop_preview_cancel_apply_and_undo(qt, window, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QDialog, QFileDialog
    from PySide6.QtGui import QImage
    from aniforge.app import workshop
    from test_workshop import BRIEF, REVIEW, Renderer, client, plan
    window.new_project()
    window.show_page("Characters")
    page = window.pages["Characters"]
    source = tmp_path / "reference.png"
    image = QImage(64, 64, QImage.Format.Format_RGB32)
    image.fill(0x0099ee)
    image.save(str(source))
    dragon = design.blank(like="dragon", covering="scales")
    api = client(tmp_path, BRIEF, plan(), REVIEW, {"wishes": [{"wish": "hat", "expressed_by": "nothing", "nearest": "horns"}], "design": dragon})
    window._sarvam = api
    monkeypatch.setattr(window, "has_blender", lambda: True)
    monkeypatch.setattr(window, "blender", Renderer)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(source), ""))
    def fill(dialog):
        dialog.name.setText("Blue")
        dialog.choose()
        assert dialog.reference
        dialog.rounds.setCurrentIndex(0)
        dialog.builder.setCurrentIndex(next(builders))
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(workshop.Brief, "exec", lambda _: QDialog.DialogCode.Rejected)
    page.build.click()
    assert not api._sdk.sent and not window.store.project["characters"]
    monkeypatch.setattr(workshop.Brief, "exec", fill)
    builders = iter((1, 0))  # first free shapes, then a detailed body
    replies = iter((QDialog.DialogCode.Rejected, QDialog.DialogCode.Accepted))
    monkeypatch.setattr(workshop.Results, "exec", lambda _: next(replies))
    page.build.click()
    wait(qt, window)
    assert not window.store.project["characters"] and not window.failures
    page.build.click()
    wait(qt, window)
    assert not window.failures and not window.store.problems()
    assert page.cards["actor"].picture_path().is_file()
    assert page.cards["actor"].export.isVisible()
    assert "reference.png" not in (window.store.folder / "project.json").read_text(encoding="utf8")
    window.show_page("Idea")
    assert window.pages["Idea"].keep_builds.isChecked()
    window.undo_action.trigger()
    assert not window.store.project["characters"]


def test_cancel_and_reopen_workshop_draft_without_charges(window, monkeypatch, qt):
    from PySide6.QtWidgets import QDialog
    from aniforge.app import workshop
    from test_workshop import Renderer
    window.new_project()
    window.show_page("Characters")
    page = window.pages["Characters"]
    monkeypatch.setattr(window, "has_blender", lambda: True)
    monkeypatch.setattr(window, "blender", Renderer)
    monkeypatch.setattr(window, "sarvam", lambda: pytest.fail("Local mode opened a service"))
    def fill(dialog):
        dialog.name.setText("Koru")
        dialog.prompt.setPlainText("walking teapot")
        assert dialog.local() and not dialog.share.isChecked()
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(workshop.Brief, "exec", fill)
    replies = iter((QDialog.DialogCode.Rejected, QDialog.DialogCode.Accepted))
    monkeypatch.setattr(workshop.Results, "exec", lambda _: next(replies))
    page.build.click()
    wait(qt, window)
    assert not window.store.project["characters"]
    monkeypatch.setattr(workshop.Brief, "exec", lambda _: 2)
    page.build.click()
    assert not window.failures
    assert window.store.project["characters"][0]["source"]["assembly"] == "vessel"


def test_local_ensemble_and_blocking_ui(window, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    from aniforge.app.blocking import Blocking
    window.new_project()
    window.show_page("Characters")
    page = window.pages["Characters"]
    for name in ("Dawn", "Noon", "Dusk", "Night"):
        monkeypatch.setattr(QInputDialog, "getText", lambda *args: (name, True))
        page.add_local()
    cast = window.store.project["characters"]
    assert len(cast) == 4 and len(page.cards) == 4
    shot = window.store.project["shots"][0]
    assert shot["visible"] == ["actor"]
    stage = Blocking(page, window.store.project, shot)
    for fields in stage.fields.values():
        fields[0].setChecked(True)
    choose(stage.focus, cast[2]["id"])
    choose(stage.style, "manga")
    stage.accept()
    assert stage.result() and stage.project["shots"][0]["focus_on"] == cast[2]["id"]
    window.store.apply(stage.project)
    window.show_page("Idea")
    idea = window.pages["Idea"]
    idea.add_role("hi-IN")
    idea.reorder(cast[-1]["id"])
    assert len(idea.cast_inputs) == 5
    restored = Store(window.store.folder).project
    assert restored["characters"][-2]["id"] == cast[-1]["id"]
    assert restored["shots"][0]["visible"] == [a["id"] for a in cast]
    assert restored["shots"][0]["look"] == "manga"
    assert window.failures == []


def test_animation_looks_and_lens_overrides(window):
    from PySide6.QtGui import QImage
    from aniforge.app.blocking import Blocking

    project = Store.copy_of(SAMPLES / "afterglow", window.home).project
    for name in ("impact", "nocturne", "waterlight", "jewel"):
        assert not QImage(str(ART / f"{name}.jpg")).isNull()
        assert name in window.pages["Idea"].style.cards
        for lens in (True, False, None):
            stage = Blocking(window, project, project["shots"][0])
            choose(stage.style, name)
            choose(stage.cinematic, lens)
            stage.accept()
            assert stage.result(), stage.problem.text()
            project = stage.project
            shot = project["shots"][0]
            assert shot["look"] == name and shot.get("cinematic") is lens
            assert ("cinematic" in shot) == (lens is not None)


def test_afterglow_opens_as_an_editable_offline_copy(window):
    menu = window.menuBar().actions()[0].menu()
    next(action for action in menu.actions() if action.text() == "Open Afterglow").trigger()
    assert window.store.folder.parent == window.home
    assert window.store.project["title"] == "Afterglow"
    assert not window.store.project["lines"]
    job = window.store.build("final")
    assert [s["look"] for s in job["shots"]] == ["waterlight", "nocturne", "impact", "jewel"]
    assert job["frames"] == 144 and job["resolution"] == [1920, 1080]
    assert not window.failures


def test_unlimited_idea_and_explicit_long_duration(qt, window):
    window.new_project()
    window.show_page("Idea")
    page = window.pages["Idea"]
    assert page.automatic.isChecked() and not page.length.isEnabled()
    page.text.show_text("Rin turns. " * 65 + "Rin smiles.")
    review = page.begin_direction("OFFLINE TEST FIXTURE")
    assert review.data["interview"]["limit"] is None
    review.save_interview(dict(review.data["interview"], delegated=True))
    assert len(review.prepare()["shots"]) == 66
    page.automatic.setChecked(False)
    assert page.length.isEnabled()
    page.length.setValue(300)
    assert page.begin_direction("OFFLINE TEST FIXTURE").data["interview"]["limit"] == 300
    assert Store(window.store.folder).project["max_seconds"] is None


def test_local_director_keeps_idea_choices_without_services(qt, window, monkeypatch):
    from aniforge.app.review_dialog import DirectorDialog
    from aniforge.app.review import Review
    window.new_project()
    window.show_page("Idea")
    monkeypatch.setattr(window, "sarvam", lambda: pytest.fail("Local interview made a service call"))
    page = window.pages["Idea"]
    page.text.show_text("Mira meets her brother on a rainy bridge.")
    page.style.choose("waterlight")
    page.auto_style.setChecked(False)
    page.automatic.setChecked(False)
    page.length.setValue(20)
    review = page.begin_direction("OFFLINE TEST FIXTURE")
    assert review.data["interview"]["style"] == "waterlight"
    dlg = DirectorDialog(window,review)
    dlg.reply("feeling","Suspicion")
    dlg.reject()
    reopened = Review(window.home,window.store)
    assert reopened.data["interview"]["answers"]["feeling"] == "Suspicion"
    dlg = DirectorDialog(window,reopened)
    dlg.reply(None,"")
    assert reopened.data["plan"]["limit"] == 20
    assert reopened.data["plan"]["style"] == "waterlight"
    assert all("look" not in s for s in reopened.data["plan"]["shots"])
    assert not window.store.project["shots"]
    dlg.reject()


def test_prop_cache_clears_on_project_change(window):
    from aniforge.sculta import PropCache
    cache = window._sarvam.prop_cache = PropCache(2)
    assert cache.get("frame", lambda: (1, []))[0] == 1
    window.new_project()
    assert cache.get("frame", lambda: (2, []))[0] == 2


def test_prop_references_follow_swapped_ids_and_protect_approved_positions():
    from types import SimpleNamespace
    from aniforge.app.review_dialog import DirectorDialog
    objects = {"west": dict(at=[0,0,0], model="hall/east"), "east": dict(at=[1,0,0], model="hall/west")}
    draft = dict(places={"hall": dict(objects=objects)}, events=[],
                 shots=[dict(place="hall", local=dict(objects={"west": [3,0,0], "east": [4,0,0]}))])
    editor = SimpleNamespace(edit=SimpleNamespace(toPlainText=lambda: json.dumps(draft)),
                             models={"hall/east": (["a"], None), "hall/west": (["b"], None)},
                             review=SimpleNamespace(data=dict(past=[])))
    saved = DirectorDialog.edited_plan(editor)
    assert saved["places"]["hall"]["models"] == {"west": ["a"], "east": ["b"]}
    assert saved["shots"][0]["local"]["objects"] == {"west": [4,0,0], "east": [3,0,0]}
    editor.review.data["past"].append(dict(place="hall", change=dict(objects={"west": [5,0,0]})))
    with pytest.raises(ValueError, match="approved"):
        DirectorDialog.edited_plan(editor)


def test_build_local_prop_and_save_it_with_the_plan(qt, window, monkeypatch):
    from aniforge import sculta
    from aniforge.app.review_dialog import DirectorDialog, QInputDialog
    from aniforge.app.review import Review
    if not sculta.PROGRAM.is_file():
        pytest.skip("Sculta 0.6.0 not installed")
    window.new_project()
    window.show_page("Idea")
    page = window.pages["Idea"]
    page.text.show_text("Rei smiles on a bridge.")
    review = page.begin_direction("OFFLINE TEST FIXTURE")
    review.save_interview(dict(review.data["interview"], delegated=True))
    original = review.prepare()
    where = next(iter(original["places"]))
    dlg = DirectorDialog(window, review)
    monkeypatch.setattr(QInputDialog, "getMultiLineText", lambda *args: (args[-1], True))
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: window.failures.append(args[2]))
    monkeypatch.setattr(window, "sarvam", lambda: pytest.fail("Unexpected service call"))
    def click(title):
        next(b for b in dlg.body.findChildren(QPushButton) if b.text() == title).click()
    click("Build Sculta prop")
    wait(qt, window)
    assert not window.failures and dlg.dirty and not dlg.busy
    assert "triangles" not in dlg.edit.toPlainText() and "models" not in original["places"][where]
    prop = dlg.edited_plan()["places"][where]["models"]["clockwork"]
    assert all(part["shape"] == "sculta" for part in prop)
    click("Save revision")
    assert not review.plan_approved()
    assert Review(window.home, window.store).data["plan"]["places"][where]["models"]["clockwork"] == prop
    assert dlg.edited_plan() == review.data["plan"]
    # The hidden mesh and recipe follow the reference even if the visible ID changes.
    entered = json.loads(dlg.edit.toPlainText())
    objects = entered["places"][where]["objects"]
    objects["gauge"] = objects.pop("clockwork")
    objects["gauge"]["at"] = [1, 1, 0]
    entered["shots"][0]["local"]["objects"] = {"clockwork": [1, 2, 0]}
    dlg.edit.setPlainText(json.dumps(entered))
    click("Save revision")
    saved = Review(window.home, window.store).data["plan"]
    assert saved["places"][where]["models"] == {"gauge": prop}
    assert saved["shots"][0]["local"]["objects"] == {"gauge": [1,2,0]}
    assert saved["places"][where]["recipes"]["gauge"][0]["shape"] == "panel"
    from aniforge.app.direction import compile_cut
    world = next(iter(compile_cut(saved)[1].values()))["world"]
    assert "recipes" not in world and world["models"]["gauge"] == prop
    monkeypatch.setattr(QInputDialog, "getItem", lambda *args: (args[3][0], True))
    def edit(*args):
        recipe = json.loads(args[-1])
        assert recipe["id"] == "gauge" and recipe["at"] == [1,1,0]
        recipe["parts"][0]["colour"] = "#bcc330"
        return json.dumps(recipe), True
    monkeypatch.setattr(QInputDialog, "getMultiLineText", edit)
    click("Edit Sculta prop")
    wait(qt, window)
    assert dlg.edited_plan()["places"][where]["models"]["gauge"][0]["colour"] == "#bcc330"
    assert review.data["plan"] == saved
    click("Save revision")
    assert Review(window.home, window.store).data["plan"]["places"][where]["recipes"]["gauge"][0]["colour"] == "#bcc330"
    entered = json.loads(dlg.edit.toPlainText())
    del entered["places"][where]["objects"]["gauge"]
    dlg.edit.setPlainText(json.dumps(entered))
    assert not {"recipes", "models"}.intersection(dlg.edited_plan()["places"][where])
    assert "gauge" not in dlg.edited_plan()["shots"][0]["local"]["objects"]
    click("Save revision")
    assert not window.failures and not dlg.dirty
    dlg.reject()


def directed(window):
    """The sample's two people in one action that is shown in two pictures."""
    project = json.loads(json.dumps(window.store.project))
    first, second = (one["id"] for one in project["characters"][:2])
    picture = {"camera": "wide_two", "visible": [first, second], "begins": {first: "stand", second: "stand"}, "marks": {first: {"x": -.9, "y": 0, "yaw": 90}, second: {"x": .9, "y": 0, "yaw": -90}}, "focus_on": first}
    words = {"show": "all", "size": "far", "side": "side", "height": "low", "lens": "wide", "tilt": "none", "move": "still"}
    project["shots"] += [{**picture, "id": "shot_90", "seconds": 1.5, "view": words, "actions": [{"who": first, "move": "wave", "start": .2, "target": None, "how": {}}]},
                         {**picture, "id": "shot_91", "seconds": 2.0, "goes_on": 0, "view": {**words, "show": "eyes", "size": "detail"}, "actions": []}]
    window.store.apply({**project, "max_seconds": None})
    return first, second


def test_the_camera_of_a_directed_shot_is_shown_and_changed_in_words(qt, window):
    first, second = directed(window)
    names = {c["id"]: c["name"] for c in window.store.project["characters"]}
    page = shots(window, "shot_03")
    assert not page.camera_panel.isVisibleTo(page) and page.camera.isVisibleTo(page)  # an older shot keeps its simple camera
    page = shots(window, "shot_90")
    assert page.camera_panel.isVisibleTo(page) and not page.camera.isVisibleTo(page) and page.sentence.text().startswith("Everybody, small in the place")
    assert [page.view[key].currentData() for key in page.view] == ["all", "far", "side", "low", "wide", "none", "still"] and page.whom.currentData() == first

    choose(page.view["side"], "partner")  # nobody can look at everybody through somebody's eyes
    page.push_view("side")
    now = window.store.shot("shot_90")
    assert (now["view"]["side"], now["view"]["show"]) == ("partner", "one") and f"through the eyes of {names[second]}" in page.sentence.text()
    choose(page.whom, second)
    page.push_whom()
    assert window.store.shot("shot_90")["focus_on"] == second and page.sentence.text().startswith(names[second])
    window.undo_action.trigger()
    window.undo_action.trigger()
    assert window.store.shot("shot_90")["view"]["show"] == "all" and window.store.shot("shot_90")["focus_on"] == first and page.view["side"].currentData() == "side"

    page = shots(window, "shot_91")
    choose(page.view["size"], "whole")  # and eyes cannot be seen from head to foot
    page.push_view("size")
    now = window.store.shot("shot_91")
    assert (now["view"]["size"], now["view"]["show"]) == ("whole", "all") and formats.check_project(window.store.project) == [] and window.failures == []


def test_light_focus_and_own_effects_are_shown_in_words_and_changed(qt, window):
    from test_place import answer
    from aniforge.sarvam import set_designer
    from aniforge.shared import light
    first, second = directed(window)
    flames = {"name": "Blue flames", "shape": "flame", "moves": "streams", "at": "hands", "colour": "#60c0ff", "second": "#ffffff", "glows": True, "size": "normal", "amount": "some", "speed": "fast", "because": "magic"}
    mist = {**flames, "name": "Mist", "shape": "puff", "moves": "hangs", "at": "ground", "glows": False}
    page = shots(window, "shot_90")
    assert not page.light_panel.isVisibleTo(page) and not page.own_heading.isVisibleTo(page)  # only a place in words has a light of its own
    project = json.loads(json.dumps(window.store.project))
    for one in project["shots"]:
        if one["id"] in ("shot_90", "shot_91"):
            one["shows"] = [{"effect": flames, "who": first, "start": .5 if one["id"] == "shot_90" else -1.0}]
    window.store.apply({**project, "setting": set_designer.settle(answer("yard", air=[mist]), "a yard in the mist")})
    window.refresh()
    assert window.store.problems() == []

    page = shots(window, "shot_90")
    assert page.light_panel.isVisibleTo(page) and [page.light[key].currentData() for key in light.FIELDS] == ["natural", "none", "natural"]
    choose(page.light["tone"], "dream")
    page.push_light("tone")
    choose(page.light["from"], "backlight")
    page.push_light("from")
    assert window.store.shot("shot_90")["light"] == {"from": "backlight", "tone": "dream"} and "light" not in window.store.shot("shot_91")
    choose(page.light["from"], "natural")
    page.push_light("from")
    choose(page.light["tone"], "none")
    page.push_light("tone")
    assert "light" not in window.store.shot("shot_90")  # the light of the place is no word of its own

    qt.processEvents()
    words = [one.text() for one in page.findChildren(QLabel) if one.isVisibleTo(page)]
    assert "Blue flames: some, trailing behind, at the hands, glowing" in words
    page.stretch([one["id"] for one in window.store.project["shots"]].index("shot_90"), 1.0)  # the cut moves, and the flames begin at the same moment
    assert [window.store.shot(name)["shows"][0]["start"] for name in ("shot_90", "shot_91")] == [.5, -.5]
    page.stretch([one["id"] for one in window.store.project["shots"]].index("shot_90"), .5)  # now they begin after the cut
    assert not window.store.shot("shot_90")["shows"] and window.store.shot("shot_91")["shows"][0]["start"] == 0
    window.undo_action.trigger()
    page = shots(window, "shot_90")
    qt.processEvents()
    [one for one in page.findChildren(QPushButton) if one.accessibleName() == "Remove Blue flames" and one.isVisibleTo(page)][0].click()
    assert not window.store.shot("shot_90")["shows"] and not window.store.shot("shot_91")["shows"] and not page.own_heading.isVisibleTo(page)
    window.undo_action.trigger()
    page.delete_shot()
    assert window.store.shot("shot_91")["shows"][0]["start"] == .5 and window.store.problems() == []

    place = window.pages["Idea"].place
    place.refresh()
    assert any("Mist, over the ground" in one.text() for one in place.rows.findChildren(QLabel))
    amount = [box for box in place.rows.findChildren(QComboBox) if box.accessibleName() == "How many: Mist"][0]
    choose(amount, "few")
    place.count("air", 0)
    assert window.store.project["setting"]["place"]["air"][0]["amount"] == "few"
    [one for one in place.rows.findChildren(QPushButton) if one.accessibleName() == "Remove Mist"][0].click()
    assert window.store.project["setting"]["place"]["air"] == [] and window.store.problems() == [] and window.failures == []


def test_the_app_says_when_no_place_fits_the_words(qt, window):
    directed(window)
    store = window.store
    job = {"output": "out", "mode": "still", "render": ["shot_90"], "shots": [{"id": "shot_90", "key": "a" * 64, "frames": 36}], "notes": {"shot_90": "No place for the camera fits these words, because a wall is in the way. A simple camera is used."}}
    store.remember_made(store.project, job)
    page = shots(window, "shot_90")
    assert page.no_place.isVisibleTo(page) and "a wall is in the way" in page.no_place.text()
    store.remember_made(store.project, {**job, "notes": {}})  # nothing was drawn again
    assert "a wall is in the way" in store.camera_note("shot_90")
    choose(page.view["height"], "level")
    page.push_view("height")
    assert store.camera_note("shot_90") is None and not page.no_place.isVisibleTo(page)


def test_pictures_of_one_action_are_deleted_and_cut_without_breaking_it(qt, window):
    directed(window)
    page = shots(window, "shot_90")
    assert page.only_the_cut.isVisibleTo(page)
    page.add_shot()  # never between two pictures of one action
    ids = [one["id"] for one in window.store.project["shots"]]
    assert ids[ids.index("shot_90") + 1] == "shot_91"
    window.undo_action.trigger()
    page = shots(window, "shot_90")
    page.delete_shot()
    left = window.store.shot("shot_91")
    assert left["seconds"] == 3.5 and [a["move"] for a in left["actions"]] == ["wave"] and "goes_on" not in left and page.selected == "shot_91" and window.failures == []


def test_a_proposed_change_shows_only_the_pictures_that_change(qt, window):
    from aniforge.app.shots import _only_changed, describe
    directed(window)
    project = window.store.project
    run = [formats.full_shot(one) for one in project["shots"] if one["id"] in ("shot_90", "shot_91")]
    new = [run[0], {**run[1], "view": {**run[1]["view"], "show": "hand"}}]
    before, after = dict(describe(project, run, None)), dict(describe(project, new, None))
    assert before["Length"] == "3.5 s" and before["Camera"].count("\n") == 1 and "wave" in before["Action"].lower()
    was, becomes = _only_changed(before["Camera"], after["Camera"])
    assert was.startswith("2. The eyes of") and becomes.startswith("2. The hand of") and [name for name in before if before[name] != after[name]] == ["Camera"]
    assert _only_changed("a", "b") == ("a", "b") and _only_changed("a\nb", "a\nc\nd") == ("a\nb", "a\nc\nd")


def test_director_geometry_checks_use_the_units_of_the_correction():
    from aniforge.app.review_dialog import correction_text
    retry = dict(frame=12, attempt=1, issue="insufficient headroom")
    camera = correction_text(dict(retry, action="raise camera", correction_mm=32.5))
    assert "raise camera" in camera and "32.5 mm" in camera and "beyond reach" not in camera
    angle = correction_text(dict(retry, action="rotate camera", degrees=-14, excess_mm=0))
    assert "-14°" in angle and "beyond reach" not in angle
    locked = correction_text(dict(retry, action="hold", excess_mm=300))
    assert "hold" in locked and "300 mm beyond reach" in locked


def test_director_shows_estimated_wrist_intersections_when_the_socket_passes():
    from aniforge.app.review_dialog import review_issues
    contact = dict(frame=24, closure=1, socket_error_mm=8.15, thumb_gap_mm=-3.06, fingers_gap_mm=4.17)
    report = dict(issues=[], contact=[contact, dict(contact, closure=.2), dict(contact, thumb_gap_mm=None)])
    assert review_issues(report) == [dict(frame=24, issue="thumb inside estimated wrist by 3.06 mm")]
    assert not report["issues"]


def test_shot_sound_editor_reopen_cancel_undo_and_cache(qt, window, monkeypatch):
    from aniforge.app.sound_editor import SoundEditor

    store = window.store
    page = shots(window, "shot_08")
    before = store.build("preview")
    old_mark = store._mark(store.project)

    def stage(editor):
        choose(editor.mode, "manual")
        choose(editor.sound, "thunder")
        editor.pan.setValue(-37)
        editor.frame.setValue(editor.frames-1)
        editor.add()
        editor.gain.setValue(82)
        editor.replace()
        return 1

    monkeypatch.setattr(SoundEditor, "exec", stage)
    page.edit_effects()
    after = store.build("preview")
    assert [s["key"] for s in after["shots"]] == [s["key"] for s in before["shots"]]
    assert store._mark(store.project) != old_mark
    settings = Store(store.folder).shot("shot_08")["sfx"]
    assert settings == after["shots"][-1]["sfx"]
    assert settings["cues"] == [dict(sound="thunder", frame=59, level=.82, pan=-.37)]

    def cancel(editor):
        editor.list.setCurrentRow(0)
        editor.remove()
        return 0

    monkeypatch.setattr(SoundEditor, "exec", cancel)
    page.edit_effects()
    assert store.shot("shot_08")["sfx"] == settings
    store.change_shot("shot_08", seconds=1.5)
    assert store.shot("shot_08")["sfx"]["cues"][0]["frame"] == 35
    store.undo()
    assert store.shot("shot_08")["sfx"] == settings
    store.undo()
    assert store._mark(store.project) == old_mark


def test_sound_audition_stereo_and_accept_without_changes(qt, monkeypatch):
    from aniforge.app import sound_editor
    import numpy as np

    class Output:
        def isNull(self):
            return False

        def isFormatSupported(self, fmt):
            return fmt.channelCount() == 2 and fmt.sampleRate() == 48000

    class Sink:
        def __init__(self, device, fmt, parent):
            self.stopped = False

        def start(self, buffer):
            self.audio = np.frombuffer(bytes(buffer.readAll()), dtype="<i2").reshape(-1, 2)

        def stop(self):
            self.stopped = True

        def deleteLater(self):
            pass

    monkeypatch.setattr(sound_editor.QMediaDevices, "defaultAudioOutput", Output)
    monkeypatch.setattr(sound_editor, "QAudioSink", Sink)
    settings = {"cues":[{"sound":"clash","frame":7}]}
    editor = sound_editor.SoundEditor(None, 24, settings)
    editor.list.setCurrentRow(0)
    editor.pan.setValue(100)
    editor.listen()
    sink = editor.output
    assert not sink.audio[:,0].any() and sink.audio[:,1].any()
    assert editor.value() == settings
    editor.accept()
    assert sink.stopped and not editor.buffer.isOpen()

def test_mixed_workflow_keeps_dirty_edit_and_one_worker(qt, window, monkeypatch):
    import threading
    from copy import deepcopy
    from PySide6.QtWidgets import QListWidget
    from aniforge.app.review import Review
    from aniforge.app.direction import interview
    from test_local_director import Offline
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    monkeypatch.setattr("aniforge.app.review_dialog.calm", lambda: True)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Cancel)
    project = deepcopy(window.store.project)
    r = Review(window.home, window.store)
    r.start(dict(interview("Uma meets Aria. Aria waves.", ["en-IN"]), delegated=True), "OFFLINE TEST FIXTURE")
    r.prepare()
    r.approve_plan()
    r.render(Offline())
    window.refresh()
    window.pages["Idea"].resume.click()
    editor = window.director
    assert window.stack.currentWidget() is editor and window.next_step().name == "local"
    player = editor.player
    panels = editor.body.findChild(QListWidget)
    duration = editor.body.findChild(QSpinBox)
    duration.setValue(55)
    panels.setCurrentRow(1)
    assert panels.currentRow() == 0 and duration.value() == 55 and "Unsaved" in window.saved.text()
    window.show_page("Shots")
    window.step(window.store.undo)
    window.open_store(lambda: pytest.fail("made a new store before resolving unsaved changes"))
    window.close()
    assert editor is window.director and window.isVisible()
    stop = threading.Event()
    window.run("Preparation", lambda tell: stop.wait(5), lambda result: None, stop=stop.set)
    assert not window.worker.start("Second", None, None, None)
    assert window.stop_button.isVisible() and window.stop_button.isEnabled()
    window.new_project()
    window.refresh()
    window.stop_button.click()
    wait(qt, window)
    assert stop.is_set() and editor.player is player and duration.value() == 55
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Discard)
    window.screenplay.click()
    assert window.director is None and window.store.project == project
    assert window.next_step().name != "local"


def test_retimed_comparison_uses_visible_revision(qt, window, monkeypatch):
    from copy import deepcopy
    from PySide6.QtWidgets import QListWidget
    from aniforge.app.review import Review
    from aniforge.app.direction import interview
    from test_local_director import Offline
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    monkeypatch.setattr("aniforge.app.review_dialog.calm", lambda: True)
    r = Review(window.home, window.store)
    r.start(dict(interview("Ida nods. Leo smiles.", ["en-IN"]), delegated=True), "OFFLINE TEST FIXTURE")
    plan = r.prepare()
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    old = deepcopy(r.data)
    new = deepcopy(plan)
    new["shots"][0]["frames"] += 16
    r.render(Offline(), proposal=new)
    d = window.open_director(r)
    for title, view, index in (("Before", old, 1), ("After", r.data["proposal"], 0)):
        next(b for b in d.body.findChildren(QPushButton) if b.text() == title).click()
        d.position(round((plan["shots"][0]["frames"]+3)*1000/24))
        assert d.body.findChild(QListWidget).currentRow() == index
        assert d.body.findChild(QSpinBox).value() == view["plan"]["shots"][index]["frames"]
        assert d.scrub.maximum()+1 == view["board"]["frames"]
        assert d.theatre.film[0] == r.media(view["board"])
    window.screenplay.click()
    assert Review(window.home, window.store).data["proposal"]["plan"] == new
    window.pages["Idea"].resume.click()
    d = window.director
    next(b for b in d.body.findChildren(QPushButton) if b.text() == "Discard changes").click()
    assert d.review.data == old

def test_independent_effect_and_paid_take_survive_uncertain_word_check(qt, window, monkeypatch):
    from aniforge.sarvam.client import UncertainCharge
    store = window.store
    project = director.change_line(store.project, "line_04", text="[growl]", meaning="[growl]")
    store.apply(dict(project, lines=[dict(line, take=None) for line in project["lines"]]))
    checks = []

    def uncertain(*args, **kwargs):
        checks.append(True)
        raise UncertainCharge("Check account usage before retrying.")

    monkeypatch.setattr(window._sarvam, "listen", uncertain)
    window.pages["Export"].speak_all()
    wait(qt, window)
    assert checks == [True] and "recording kept" in window.failures[-1]
    assert formats.chosen_take(store.line("line_04"))["effect"] == "growl"
    take = formats.chosen_take(store.line("line_02"))
    assert take["check"]["ok"] is None
    original = store.folder / take["file"]
    backup = original.read_bytes()
    original.write_bytes(backup[:-2] + b"xx")
    with pytest.raises(ValueError, match="selected take changed"):
        store.build("final")
    original.write_bytes(backup)
    store.prepare_render()
    assert formats.chosen_take(store.line("line_02"))["id"] == take["id"]


def test_failed_save_keeps_existing_destination(qt, window, tmp_path, monkeypatch):
    from aniforge.app import export
    film = window.store.job_folder / "out/final/film.mp4"
    film.parent.mkdir(parents=True)
    film.write_bytes(b"current film")
    destination = tmp_path / "prior.mp4"
    destination.write_bytes(b"previous film")
    monkeypatch.setattr(export.QFileDialog, "getSaveFileName", lambda *args: (str(destination), ""))

    def full(source, part):
        part.write_bytes(b"partial")
        raise OSError(28, "disk full")

    monkeypatch.setattr(export.shutil, "copyfile", full)
    window.pages["Export"].save_film()
    assert window.failures and destination.read_bytes() == b"previous film"
    assert film.read_bytes() == b"current film"
