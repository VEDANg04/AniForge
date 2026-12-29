"""What voices do without words: the sounds themselves, whose voice it is, and when they are heard in a film. Plain numpy, no network and no Blender."""

import sys
import wave
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "aniforge/blender"))
sys.path.insert(0, str(ROOT / "aniforge/shared"))
import foley  # noqa: E402
import sounds  # noqa: E402
import vocal  # noqa: E402
from test_sounds import REACTIONS, film, shot  # noqa: E402

from aniforge.app.store import Store  # noqa: E402
from aniforge.sarvam import director  # noqa: E402
from aniforge.sarvam.voices import Flash  # noqa: E402
from aniforge.shared import cues  # noqa: E402
from aniforge.voice.effects import PEOPLE  # noqa: E402
from aniforge.voice.takes import make_take  # noqa: E402
from test_app_logic import FakeSarvam, SHARED  # noqa: E402

FPS, RATE = 24, vocal.RATE
VOICES = [vocal.Voice(85), vocal.Voice(210), vocal.Voice(285), vocal.Voice(850, True), vocal.Voice(80, True)]


def heard(name, seed=3, voice=vocal.Voice(), seconds=None, how=None):
    return vocal.perform(name, np.random.default_rng(seed), voice, seconds, how)


def acted(*actions, frames=72, first=0, **more):
    """A shot in which somebody acts, with the wishes that a director can have. actions: (who, move, start, wishes)."""
    made = shot(*((who, move, start, None) for who, move, start, _ in actions), first=first, frames=frames)
    for action, (*_, how) in zip(made["actions"], actions):
        action["how"] = how
    return {**made, **more}


def voices_in(plan):
    return [(cue.who, cue.sound, cue.frame, round(cue.seconds, 2)) for cue in plan if cue.sound in vocal.SOUNDS]


@pytest.mark.parametrize("name", vocal.SOUNDS)
def test_every_sound_fits_its_time_for_every_voice(name):
    for voice in VOICES:
        for seconds in (.5, None, 3.2):
            made = heard(name, voice=voice, seconds=seconds)
            assert np.isfinite(made).all() and .02 < np.abs(made).max() <= .8 and made[-1] == 0
            assert len(made) <= ((seconds or vocal.SOUNDS[name][1]) + .006) * RATE
    assert np.array_equal(heard(name), heard(name)) and not np.array_equal(heard(name), heard(name, seed=4))


@pytest.mark.parametrize("seconds", [1.0, 2.0, 6.0])
def test_a_laugh_has_the_beat_of_the_mouth(seconds):
    made = heard("laugh", seconds=seconds)
    loud = np.sqrt((made[:len(made) // 480 * 480].reshape(-1, 480) ** 2).mean(1))
    level = loud - loud.mean()
    beats, power = np.fft.rfftfreq(4096, .01), np.abs(np.fft.rfft(level * np.hanning(len(level)), 4096))
    inside = (beats > 2.5) & (beats < 10)
    assert beats[inside][np.argmax(power[inside])] == pytest.approx(vocal.FLUTTER, abs=.5)
    assert loud[-15:].max() < .5 * loud.max()  # nobody is cut off in the middle of a laugh


def test_the_manner_changes_a_laugh():
    power = {how: np.sqrt((heard("laugh", how=how) ** 2).mean()) for how in (None, "soft", "hard")}
    assert power["soft"] < .8 * power[None] and power[None] < 1.1 * power["hard"]


def test_a_voice_comes_from_the_body():
    from aniforge.shared.design import blank
    person = lambda body, **more: vocal.voice_of({"type": "design", "design": blank(stance="person", like="human", covering="skin", body=body, **more)})
    man, woman, boy, girl = map(person, ("man", "woman", "boy", "girl"))
    assert man.pitch < woman.pitch < boy.pitch < girl.pitch and not man.beast
    maker = lambda body: vocal.voice_of({"type": "maker", "parts": {"body": body}})
    assert (maker("female"), maker("male")) == (woman, man)
    fox, bear = (vocal.voice_of({"type": "design", "design": blank(stance="four_legs", like=like, size=size)}) for like, size in (("fox", .3), ("bear", 1.6)))
    assert fox.beast and bear.beast and bear.pitch < fox.pitch
    robot = vocal.voice_of({"type": "design", "design": blank(stance="upright", like="human", covering="metal", body="man", size=2.4)})
    assert not robot.beast and robot.pitch < man.pitch
    assert vocal.voice_of({"type": "vrm", "file": "x.vrm"}) == vocal.voice_of(None) == vocal.Voice(165)
    assert not np.array_equal(heard("cry", voice=fox), heard("cry", voice=vocal.Voice(fox.pitch)))


@pytest.mark.parametrize("pitch", [95, 140, 230, 310])
def test_pitch_of_a_recording(pitch):
    t = np.arange(RATE) / RATE
    line = sum(np.sin(2 * np.pi * pitch * k * t) / k for k in range(1, 9)) * (.6 + .4 * np.sin(2 * np.pi * 4 * t))
    assert vocal.heard_pitch(.2 * line, RATE) == pytest.approx(pitch, rel=.03)
    assert vocal.heard_pitch(.2 * line[::2], RATE // 2) == pytest.approx(pitch, rel=.03)
    assert vocal.heard_pitch(np.random.default_rng(1).standard_normal(RATE) * .1, RATE) is None and vocal.heard_pitch(np.zeros(RATE), RATE) is None


def test_recordings_move_a_voice_only_as_far_as_the_body_allows():
    man = vocal.Voice(118)
    assert vocal.matched(man, [100, 104, 330]).pitch == 104 and vocal.matched(man, [330]).pitch == pytest.approx(1.45 * 118) and vocal.matched(man, [66]).pitch == 85
    assert vocal.matched(man, None) == man and vocal.matched(vocal.Voice(600, True), [200]).pitch == 600


# --- when they are heard in a film ---

def test_emotions_last_as_long_as_they_are_acted():
    assert voices_in(foley.cues(acted(("a", "laugh", .5, {})), REACTIONS)) == [("a", "laugh", 12, 2.0)]
    assert voices_in(foley.cues(acted(("a", "laugh", .5, {"seconds": 1.25})), REACTIONS)) == [("a", "laugh", 12, 1.25)]
    assert voices_in(foley.cues(acted(("a", "laugh", 0, {}), ("a", "walk", 1.0, {})), REACTIONS)) == [("a", "laugh", 0, 1.0)]  # something else begins
    assert voices_in(foley.cues(acted(("a", "cry", 0, {})), REACTIONS)) == [("a", "cry", 6, 2.75)]  # it goes on until the end of the shot
    both = voices_in(foley.cues(acted(("a", "gasp", .5, {}), ("b", "gasp", .5, {})), REACTIONS))
    assert [who for who, *_ in both] == ["a", "b"] and len({row[1:] for row in both}) == 1
    assert not voices_in(foley.cues(acted(("a", "laugh", 2.7, {})), REACTIONS))  # too short to be a laugh


@pytest.mark.parametrize("move", foley.VOICED)
def test_no_acted_emotion_is_silent(move):
    from moves import LIBRARY
    made = acted(("a", move, 0, {} if move in LIBRARY else None), frames=96)
    if move not in LIBRARY:
        del made["actions"][0]["how"]
    heard_ = [row[:2] for row in voices_in(foley.cues(made, REACTIONS))]
    assert heard_ == [("a", foley.VOICED[move][0])] + ([("a", "laugh")] if move == "celebrate" and move in LIBRARY else [])  # after a cheer the mouth goes on laughing
    quiet = {**made, "sfx": {"mode": "off"}}
    track, silent = (sounds.stereo({**film(one), "setting": None}, REACTIONS, 4 * RATE) for one in (made, quiet))
    assert np.abs(track).max() > .02 and not silent.any()


def test_nobody_laughs_into_their_own_line():
    spoken = {"speaker": "a", "focus": ["b"], "line_start": 1.0, "audio": {"seconds": 1.0}}
    laughs = acted(("a", "laugh", 0, {"seconds": 4.0}), frames=96, **spoken)
    assert voices_in(foley.cues(laughs, REACTIONS)) == [("a", "laugh", 0, .92), ("a", "laugh", 50, 1.92)]
    assert voices_in(foley.cues({**laughs, "speaker": "b"}, REACTIONS)) == [("a", "laugh", 0, 4.0)]  # over the words of somebody else, but softer
    shouts = acted(("a", "shout", .7, {}), frames=96, **spoken)
    assert not voices_in(foley.cues(shouts, REACTIONS))  # the line is the shout
    # The line belongs to the next picture of the same action.
    one = acted(("a", "laugh", 0, {}), frames=36, seed=5, take={"frames": 72, "first": 0})
    two = acted(("a", "laugh", 0, {}), frames=36, first=36, seed=5, take={"frames": 72, "first": 36}, speaker="a", line_start=.25, audio={"seconds": 1.0})
    lines = foley.lines([one, two])
    assert lines == [("a", 42, 66)] and voices_in(foley.cues(one, REACTIONS, None, lines)) == [("a", "laugh", 0, 1.67)]


def test_a_laugh_is_the_same_in_two_batches_of_the_mix():
    """Batches overlap, so a laugh can be calculated twice. Its end depends on a line that only the second batch contains."""
    long = [shot(first=n * 72) for n in range(5)]  # the first batch ends after 16 seconds, with one more shot to look ahead
    run = [acted(("a", "laugh", 0, {"seconds": 6.0}), frames=24, first=360 + 24 * n, seed=5, take={"frames": 144, "first": 24 * n}, focus=["a"]) for n in range(5)]
    run[-1] |= {"line_start": .2, "audio": {"seconds": .6}}
    seen = {}
    for _, _, block in sounds.mix_windows(film(*long, *run, *(shot(first=480 + n * 72) for n in range(4)))):
        for one in block["shots"]:
            if one["seed"] == 5 and one["take"]["first"] == 0:
                seen[block["preroll"]] = voices_in(foley.cues(one, REACTIONS, None, one["spoken"]))
    assert len(seen) == 2 and set(map(str, seen.values())) == {str([("a", "laugh", 0, 4.12)])}


@pytest.mark.parametrize("cut", [24, 12])
def test_a_continuous_laugh_survives_the_mix_boundary(cut):
    # The laugh starts at 12s, four seconds before the batch changes. The
    # speaker talks in the last second, up to ten camera cuts after the start.
    lead = [shot(first=n * 72) for n in range(4)]
    run = [acted(("a", "laugh", 0, {"seconds": 6.0}), frames=cut, first=288 + at, seed=5,
                 take={"frames": 144, "first": at}, focus=["a"]) for at in range(0, 120, cut)]
    run.append({**run[0], "first_frame": 408, "frames": 24, "take": {"frames": 144, "first": 120},
                "line_start": 0, "audio": {"seconds": 1.0}})
    job = film(*lead, *run)
    samples = RATE // FPS
    whole = sounds.stereo(job, REACTIONS, job["frames"] * samples)
    assert np.abs(whole[16 * RATE:17 * RATE]).max() > .02
    for start, stop, block in sounds.mix_windows(job):
        track = sounds.stereo(block, REACTIONS, block["frames"] * samples)
        offset = block["preroll"] * samples
        assert np.allclose(track[offset:offset + (stop - start) * samples], whole[start * samples:stop * samples])


@pytest.mark.parametrize("late", [0, 24])
def test_a_laugh_that_is_shown_twice_is_heard_once(late):
    """The second picture shows the whole laugh once more, or begins in the middle of it."""
    whole = acted(("a", "laugh", .2, {}), frames=48, seed=5, take={"frames": 72, "first": 0})
    again = {**whole, "first_frame": 48, "take": {"frames": 72, "first": late}}
    job, once = ({**film(*shots), "setting": None} for shots in ((whole, again), (whole,)))
    assert np.allclose(sounds.stereo(job, REACTIONS, 4 * RATE), sounds.stereo(once, REACTIONS, 4 * RATE))


def test_blows_hurt_unless_they_are_blocked_or_miss():
    hit = shot(("a", "kick_high", .4, "b"))
    (who, sound, frame, _), = voices_in(foley.cues(hit, REACTIONS))
    (blow,), _ = foley.fight(hit, REACTIONS)
    assert (who, sound) == ("b", "ouch") and frame == round(blow["time"] * FPS) + 1
    for answer in (("b", "dodge", .6, None), ("b", "block", .4, None)):
        assert not voices_in(foley.cues(shot(("a", "kick_high", .4, "b"), answer), REACTIONS))


def test_everybody_has_an_own_voice_in_the_mix():
    laugh = {**film(acted(("a", "laugh", 0, {}))), "setting": None}
    high, low = (vocal.heard_pitch(sounds.stereo({**laugh, "voices": {"a": vocal.Voice(pitch)}}, REACTIONS, 3 * RATE).mean(1), RATE) for pitch in (285, 100))
    assert low < .75 * high
    chosen = {**acted(), "focus": ["a"], "sfx": {"mode": "manual", "cues": [{"frame": 10, "sound": "laugh"}]}}
    cue, = foley.cues(chosen, REACTIONS)
    assert (cue.who, cue.sound, cue.source) == ("a", "laugh", "manual")


def test_the_voice_follows_the_lines_of_a_finished_job(tmp_path):
    store = Store.copy_of(SHARED / "sample_project", tmp_path)
    job = store.build("preview")
    cast = sounds.voices(job, store.job_folder)
    assert set(cast) == {c["id"] for c in job["characters"]}
    tone = np.sin(np.arange(RATE) * 2 * np.pi * 170 / RATE) + .5 * np.sin(np.arange(RATE) * 2 * np.pi * 340 / RATE)
    spoken = next(s for s in job["shots"] if s["audio"])
    for other in job["shots"]:
        if other["audio"]:
            other["direction"] = "neutral" if other is spoken else "shout"  # a shout says nothing about the usual voice
    with wave.open(str(store.job_folder / spoken["audio"]["file"]), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes((tone * 9000).astype("<i2").tobytes())
    who = spoken.get("speaker") or spoken["focus"][0]
    assert sounds.voices(job, store.job_folder)[who].pitch == pytest.approx(170, rel=.02)


def test_the_offline_director_hears_a_laugh_in_a_beat():
    from aniforge.app.action import sound_events
    said = lambda beat: [event["sound"] for event in sound_events(beat, 72)]
    assert said("Ira laughs at the letter.") == ["laugh"] and said("Max coughs, then sighs.") == ["cough", "sigh"] and said("Uma gasps for air.") == ["pant"]
    assert not said('Bea says "He laughs at me."') and not said("Nobody laughs.") and not said("Kai puts on his pants.") and not said("Mira smiles.")


# --- cues in a line ---

@pytest.mark.parametrize("text, effect, words", [
    ("[gasp] What?", "gasp", "What?"), ("(sobbing) Do not go", "cry", "Do not go"), ("*sighs heavily* Fine.", "sigh", "Fine."), ("[giggles]", "laugh", ""), ("(out of breath) Wait", "pant", "Wait"),
    ("<screams>", "scream", ""), ("(moans in pain)", "groan", ""), ("We won! (cheers)", "cheer", "We won!"), ("[sniffles]", "sniffle", ""), ("(shivering) So cold", "shiver", "So cold")])
def test_feelings_between_marks_are_heard_and_not_read_aloud(text, effect, words):
    assert cues.parse(text)[:2] == (words, effect) and effect in PEOPLE


@pytest.mark.parametrize("text", ["Cheers!", "Cry!", "He sighs", "I heard a scream", "My pants are wet", "Sniff this."])
def test_the_same_words_without_marks_are_spoken(text):
    assert cues.parse(text) == (text, None, False)


@pytest.mark.parametrize("effect", PEOPLE)
def test_a_feeling_alone_is_made_on_this_computer(tmp_path, effect):
    store = Store.copy_of(SHARED / "sample_project", tmp_path)
    store.apply(director.change_line(store.project, "line_02", text=f"[{effect}]", meaning=f"[{effect}]"))
    take = make_take(None, store.folder, store.project, "line_02")
    with wave.open(str(store.folder / take["file"])) as sound:
        samples = np.frombuffer(sound.readframes(sound.getnframes()), "<i2")
    assert take["effect"] == effect and samples[0] == samples[-1] == 0 and 2500 < np.abs(samples).max() < 32000


def test_a_model_that_cannot_laugh_gets_a_laugh_before_the_words(tmp_path):
    class Laughs(Flash):
        sounds = {"laugh": "{text}", "cough": "{text}"}

    class Able(FakeSarvam):
        voice = Laughs()

    store = Store.copy_of(SHARED / "sample_project", tmp_path)
    store.set_auto_lengthen(True)
    store.apply(director.change_line(store.project, "line_04", sound="laugh"))
    plain, laughing = (make_take(api(), store.folder, store.project, "line_04") for api in (Able, FakeSarvam))
    assert laughing["seconds"] == pytest.approx(plain["seconds"] + (PEOPLE["laugh"][1] * 3 // 5 + 2) / FPS) and laughing["check"]["ok"]
    from aniforge.sarvam.staging import speaking_seconds
    assert speaking_seconds("Is that all?", "laugh") >= speaking_seconds("Is that all?") + PEOPLE["laugh"][1] * 3 / 5 / FPS  # a new script leaves room for it
    read = lambda take: (store.folder / take["file"]).read_bytes()[44:]
    assert read(laughing).endswith(read(plain)) and store.add_take("line_04", laughing) and not store.lines_without_voice()
