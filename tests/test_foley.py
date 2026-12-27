"""Offline mixer and timing fixtures. No device, network or external sounds."""
import numpy as np
import pytest

import sounds
from foley import cues, shown_before
from moves import LIBRARY, MOVES, entry_of, fight
from sfx import CUES, check_sfx
from soundbank import RATE, effect
from test_sounds import REACTIONS, film, shot, silence

from aniforge.app.action import sound_events
from aniforge.shared.timing import wrist_sheet


def test_bank_is_original_pcm_repeatable_and_varied():
    assert len(set(CUES)) == len(CUES)
    waves = set()
    for name in CUES:
        samples = effect(name, np.random.default_rng(7))
        assert 0 < len(samples) <= 2*RATE
        assert np.isfinite(samples).all() and .01 < abs(samples).max() <= sounds.CEILING
        assert samples[-1] == 0
        assert np.array_equal(samples, effect(name, np.random.default_rng(7)))
        assert not np.array_equal(samples, effect(name, np.random.default_rng(8)))
        waves.add(samples.tobytes())
    assert len(waves) == len(CUES)


def test_every_active_move_has_foley_or_fight_contact():
    for table in (MOVES, LIBRARY):
        for name in table:
            s = shot(("a", name, 0, None))
            action = s["actions"][0]
            if table is LIBRARY:
                action["how"] = {}
            if entry_of(action).get("contact"):
                action["target"] = "b"
            plan = cues(s, REACTIONS)
            assert all(0 <= c.frame < s["frames"] and c.sound in CUES for c in plan)
            assert plan or fight(s, REACTIONS)[0] or name in ("stay","idle"), name


def test_hit_stops_advance_effects_and_misses_never_crack():
    s = shot(("a","punch_heavy",0,"b"), ("a","final_blow",1,"b"), effects=["shock_ring","impact_frame"])
    assert [c.frame for c in cues(s,REACTIONS) if c.sound=="flash"] == [12,43]
    s["take"] = {"first":30, "frames":102}
    assert [c.frame for c in cues(s,REACTIONS) if c.sound=="flash"] == [13]
    missed = shot(("a","punch_heavy",0,"b"), ("b","dodge",.24,None), effects=s["effects"])
    assert not {c.sound for c in cues(missed,REACTIONS)} & {"shockwave","flash","punch"}


def test_actual_stride_takes_precedence_and_tracks_the_floor():
    s = shot(("a","run",0,None))
    s["footsteps"] = [[7,"a","run",1],[19,"a","run",2]]
    for material, name in (("water","wet_step"),("stone","step"),("snow","snow"),("wood","wood"),("grass","grass")):
        assert [c.frame for c in cues(s,REACTIONS,{"surface":material}) if c.sound==name] == [7,19]
    s["effects"] = ["rain"]
    assert [c.frame for c in cues(s,REACTIONS,{"surface":"metal"}) if c.sound=="wet_step"] == [7,19]


def test_contact_retiming_inserts_and_natural_mode():
    s = shot()
    sheet = wrist_sheet(s["frames"])
    sheet["hands"]["touch"] = 21
    s["direction_notes"] = dict(timing=sheet, inserts=[dict(start=2,end=10,reaction="shock",subject="a")])
    plan = {(c.frame,c.sound) for c in cues(s,REACTIONS)}
    assert {(2,"surprise"),(21,"smack"),(sheet["hands"]["close"],"grip")} <= plan
    s["sfx"] = {"mode":"natural"}
    names = {c.sound for c in cues(s,REACTIONS)}
    assert {"grip","smack"} <= names and not names & {"heartbeat","surprise"}


def test_manual_isolation_pan_and_off_preserve_speech_without_tails():
    first = shot(frames=24,effects=["rain"])
    first["sfx"] = dict(cues=[dict(frame=23,sound="thunder")])
    manual = shot(("a","punch_jab",0,"b"),first=24,frames=24,effects=["rain"])
    manual["sfx"] = dict(mode="manual",cues=[dict(frame=6,sound="burst",pan=-1)])
    muted = shot(first=48,frames=12,effects=["rain"])
    muted["sfx"] = dict(mode="off")
    job = film(first,manual,muted,shot(first=60,frames=24))
    voice = silence(job)
    voice[2*RATE:] = .12
    audio = sounds.mix_down(job,voice,[(2*RATE,len(voice))],REACTIONS)
    assert not audio[RATE:RATE+12000].any()
    assert audio[RATE:2*RATE,0].any() and not audio[RATE:2*RATE,1].any()
    assert np.allclose(audio[2*RATE:],.12*sounds.VOICE)


def test_spoken_line_ducks_effects_and_level_scales_linearly():
    s = shot()
    s["sfx"] = dict(mode="manual",cues=[dict(frame=9,sound="chime")])
    job = film(s)
    voice = silence(job)
    audio = sounds.mix_down(job,voice,[],REACTIONS)
    assert np.allclose(sounds.mix_down(job,voice,[(0,len(voice))],REACTIONS),audio*.36)
    s["sfx"]["level"] = .5
    assert np.allclose(sounds.mix_down(job,voice,[],REACTIONS),audio*.5)


@pytest.mark.parametrize("settings", [None, {"mode":"extra"}, {"level":float("nan")}, {"level":True},
    {"cues":[{"sound":"paper","frame":24}]}, {"cues":[{"sound":"step","frame":True}]},
    {"cues":[{"sound":"step","frame":2,"pan":2}]}, {"cues":[{"sound":"../","frame":1}]},
    {"cues":[{"sound":"step","frame":0}]*65}])
def test_invalid_cues_are_rejected_before_rendering(settings):
    with pytest.raises(ValueError):
        check_sfx(settings,24)


def test_english_beat_spotting_avoids_dialogue_and_negation():
    events = sound_events('Uma opens the door. "A gunshot!" A window shatters, without thunder.',48)
    assert [e["sound"] for e in events] == ["door","shatter"]
    assert 0 < events[0]["frame"] < events[1]["frame"] < 48


@pytest.mark.parametrize("late", [0, 18])
def test_a_step_or_a_blow_that_is_shown_twice_is_heard_once(late):
    """Pictures of one action share their seed. A full replay starts at frame 0 as well."""
    act = shot(("a", "run", 0, None), ("a", "kick_high", 1.0, "b"), effects=["shock_ring"])
    whole = {**act, "frames": 48, "seed": 5, "take": {"frames": 48, "first": 0}, "footsteps": [[4, "a", "run", 1], [20, "a", "run", 2]]}
    again = {**whole, "first_frame": 48, "frames": 48 - late, "take": {"frames": 48, "first": late}, "footsteps": [[20 - late, "a", "run", 2]]}
    assert cues(again, REACTIONS) and shown_before([whole, again]) == [0, 48 - late]
    job, once = ({**film(*shots), "setting": None} for shots in ((whole, again), (whole,)))
    for track in (sounds.stereo, sounds.fight_track):
        assert np.allclose(track(job, REACTIONS, 4 * RATE), track(once, REACTIONS, 4 * RATE))
    again["sfx"] = {"cues": [{"frame": 40 - late, "sound": "chime"}]}
    assert not np.allclose(sounds.stereo(job, REACTIONS, 4 * RATE), sounds.stereo(once, REACTIONS, 4 * RATE))  # what somebody chose for the picture is heard
    assert shown_before([whole, {**again, "seed": 6}]) == [0, 0]
