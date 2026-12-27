"""Offline voice regressions. The stand-in supplies a test tone only for spoken words."""

import json
import wave

import numpy as np
import pytest

from aniforge.app.store import Store
from aniforge.sarvam import director
from aniforge.shared import cues, formats
from aniforge.voice.takes import make_take
from test_app_logic import FakeSarvam, SHARED, WAV


@pytest.fixture
def store(tmp_path):
    return Store.copy_of(SHARED / "sample_project", tmp_path)


@pytest.mark.parametrize("text,effect", [
    ("growl", "growl"), ("(Growls)", "growl"), ("*deep growl*", "growl"),
    ("Grrrr!", "growl"), ("[growls fiercely]", "growl"), ("गुर्राहट", "growl"),
    ("गुरगुरतो", "growl"), ("दहाड़", "roar"), ("[ROAR!]", "roar"),
    ("<snarl>", "snarl"), ("Grunts.", "grunt"), ("*laughs*", "laugh"), ("[cough]", "cough"),
])
def test_effect_alone_needs_no_cast_translation_or_voice_service(store, text, effect):
    store.apply(director.change_line(store.project, "line_02", text=text, meaning=text))
    line = store.line("line_02")
    translated = director._translate(None, store.project, store.project["characters"][0], [line])
    assert translated == {"line_02": f"[{effect}]"}
    take = make_take(None, store.folder, store.project, "line_02")
    assert take["effect"] == effect and "cast" not in take
    with wave.open(str(store.folder / take["file"])) as sound:
        assert sound.getframerate() == 48000
        samples = np.frombuffer(sound.readframes(sound.getnframes()), "<i2")
        assert samples[0] == samples[-1] == 0 and 5000 < np.abs(samples).max() < 32000
        assert abs(samples.mean()) < 30
        assert take["seconds"] == len(samples) / 48000
    track = json.loads((store.folder / take["mouth"]).read_text())["shapes"]
    assert max(track["aa"]) > .25 and all(len(values) == round(take["seconds"] * 24) for values in track.values())
    assert store.add_take("line_02", take)
    shot = store.build("final")["shots"][0]
    assert shot["caption"] is None and shot["audio"] and shot["mouth"]


@pytest.mark.parametrize("text", ["I heard a growl.", "Don't growl at me!", "Did he roar?", "“Growl”", "वह क्यों गुर्राता है?"])
def test_dialogue_about_sounds_stays_literal(text):
    assert cues.parse(text) == (text, None, False)


@pytest.mark.parametrize("source,target", [("[growl] Wait!", "[growl] रुको!"), ("Wait! (growls)", "रुको! [growl]")])
def test_mixed_line_translates_checks_and_captions_only_speech(store, source, target):
    class Speech(FakeSarvam):
        def write(self, messages, name, schema, max_tokens):
            if name == "words":
                assert "growl" not in messages[-1]["content"] and "Wait!" in messages[-1]["content"]
                return {"line_02": {"hindi": "Tara: रुको!"}}
            return super().write(messages, name, schema, max_tokens)

        def speak(self, text, language, speaker, direction, sound, *args, **kwargs):
            assert text == "रुको!" and sound is None
            return super().speak(text, language, speaker, direction, sound, *args, **kwargs)

        def listen(self, path, *args, **kwargs):
            assert path.read_bytes() == WAV
            return "रुको!", "hi-IN"

    api = Speech()
    line = dict(store.line("line_02"), meaning=source)
    text = director._translate(api, store.project, store.project["characters"][0], [line])["line_02"]
    assert text == target
    store.set_auto_lengthen(True)
    store.apply(director.change_line(store.project, line["id"], text=text, meaning=source))
    take = make_take(api, store.folder, store.project, line["id"])
    assert take["check"]["ok"] and take["seconds"] == pytest.approx(1.9 + 33 / 24)
    store.add_take(line["id"], take)
    shot = store.build("final")["shots"][0]
    assert shot["caption"] == "रुको!" and shot["seconds"] > take["seconds"] + shot["line_start"]
    with wave.open(str(store.folder / take["file"])) as audio:
        mixed = audio.readframes(audio.getnframes())
    with wave.open(str(SHARED / "sample_project/audio/line_04_test_tone.wav")) as audio:
        speech = audio.readframes(audio.getnframes())
    assert mixed.startswith(speech) if target.endswith("]") else mixed.endswith(speech)


def test_old_literal_recording_is_preserved_but_not_exported(store):
    line = store.line("line_02")
    original = store.folder / formats.chosen_take(line)["file"]
    before = original.read_bytes()
    store.apply(dict(store.project, lines=[dict(line, text="growl"), store.line("line_04")]))
    assert store.lines_without_voice() == ["line_02"]
    store.add_take("line_02", make_take(None, store.folder, store.project, "line_02"))
    assert not store.lines_without_voice() and original.read_bytes() == before
    assert store.line("line_02")["previous_takes"][0]["file"] == line["takes"][0]["file"]


def test_multiple_effects_never_go_to_a_speech_model(store):
    store.apply(director.change_line(store.project, "line_02", text="[growl] [roar]"))
    with pytest.raises(ValueError, match="one vocal effect"):
        make_take(None, store.folder, store.project, "line_02")


def test_manual_cue_in_words_survives_a_dub_back_to_english(store):
    project = director.change_line(store.project, "line_02", text="रुको! [snarl]", meaning="Wait!")
    project = director.change_line(project, "line_04", text="[growl]", meaning="An old line.")
    people = [dict(c, language="en-IN") for c in project["characters"]]
    dubbed = director.dub_actor(None, dict(project, characters=people), "tara")
    assert [line["text"] for line in dubbed["lines"]] == ["Wait! [snarl]", "[growl]"]


def test_sound_menu_keeps_dialogue_intact(store):
    store.apply(director.change_line(store.project, "line_04", sound="growl"))
    store.set_auto_lengthen(True)
    take = make_take(FakeSarvam(), store.folder, store.project, "line_04")
    assert take["effect"] == "growl" and take["check"]["ok"]
    store.add_take("line_04", take)
    assert store.build("final")["shots"][1]["caption"] == store.line("line_04")["text"]
