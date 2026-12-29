"""Rain, swings, hits and falls, who has which voice, and the final mix with the lines. Everything is calculated here, so no sound file needs a licence.

Plain Python and numpy, no Blender in here. The times come from `fight` in moves.py, which also moves the bodies.
"""

import wave
from bisect import bisect_right
from itertools import groupby

import numpy as np

import acting  # noqa: F401  it adds the actions that a director can ask for
from formats import MAX_SHOT
from moves import FPS, entry_of, fight
from foley import BLADE, lines, shown_before, stereo
from sfx import check_sfx
from soundbank import RATE, effect, noise as _band
from vocal import heard_pitch, matched, voice_of

CEILING = .89  # maximum level for individual effects
AAC_CEILING = .75  # dense impact transients can overshoot a -1 dB mix after AAC encoding
VOICE = .85
RAIN, UNDER_SPEECH = .035, .5  # loudness of the rain, and how much of it stays while somebody speaks
POWER = {"punch_jab": .45, "punch_cross": .55, "kick_low": .5, "punch_heavy": .75, "kick_high": .75, "kick_spin": .85, "final_blow": 1.0}


def _clock(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def _thump(t, high, low, decay):
    """A drum: the pitch drops quickly while the sound fades."""
    pitch = low + (high - low) * np.exp(-t / .03)
    return np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.exp(-t / decay)


def _peak(sound, top):
    fade = min(len(sound), round(.02 * RATE))
    sound[-fade:] *= np.linspace(1, 0, fade)
    return sound * top / np.abs(sound).max()


def swing(random, power):
    """Air, for .22 seconds. Loudest just before the blow lands, and higher at the end."""
    t, sound = _clock(.22), 0
    for low, high, when in ((300, 800, .10), (800, 1800, .14), (1800, 3800, .17)):
        sound = sound + _band(random, len(t), low, high) * np.exp(-((t - when) / .035) ** 2)
    return _peak(sound, .10 + .12 * power)


def strike(random, power, blocked):
    t = _clock(.25 + .45 * power)
    body = _thump(t, 230, 110, .05) * .5 if blocked else _thump(t, 190, 80 - 38 * power, .06 + .12 * power)
    slap = _band(random, len(t), *((500, 2600) if blocked else (250, 1800))) * np.exp(-t / (.025 + .035 * power))
    crack = _band(random, len(t), 1500, 8000) * np.exp(-t / (.006 + .012 * power))
    return _peak(np.tanh(1.8 * (body + .35 * slap + .30 * crack)), (.18 if blocked else .26) + .52 * power)


def fall(random, wet):
    t = _clock(.6)
    sound = _thump(t, 120, 46, .12) + .30 * _band(random, len(t), 120, 900) * np.exp(-t / .07)
    if wet:  # a splash
        sound = sound + .16 * _band(random, len(t), 1800, 9000) * np.minimum(1, t / .012) * np.exp(-t / .11)
    return _peak(np.tanh(1.4 * sound), .55)


def _put(track, sound, second):
    """Adds a sound that starts at this second. What lies outside the film is cut."""
    start = round(second * RATE)
    first, last = max(0, start), min(len(track), start + len(sound))
    if first < last:
        track[first:last] += sound[first - start:last - start]


def fight_track(job, reactions, count):
    """All swings, hits and falls, with a short echo from the walls of the courtyard.

    One action can be shown by several pictures (`take`). A picture that shows a blow once more makes no second sound."""
    track = np.zeros(count)
    for shot, again in zip(job["shots"], shown_before(job["shots"])):
        random, begin, length, new = np.random.default_rng(shot["seed"]), shot["first_frame"] / FPS, shot["frames"] / FPS, again / FPS
        settings = shot.get("sfx",{})
        if settings.get("mode") in ("manual","off"):
            continue
        gain = settings.get("level",1)*(.72 if settings.get("mode")=="natural" else 1)
        blows, falls = fight(shot, reactions)
        for blow in blows:
            power = POWER.get(blow["action"]["move"]) or {"hit_light": .5, "stumble": .5, "hit_heavy": .8, "swept": .8}.get(entry_of(blow["action"])["reaction"], 1.0)
            if new <= blow["time"] < length:
                move = blow["action"]["move"]
                blade = move in BLADE
                at = begin + blow["time"]
                air = effect("slash",random)*.6 if blade else swing(random,power)
                _put(track, air*gain, at - (.14 if blade else .19))
                if blow["hit"]:
                    blocked = blow["answer"] == "block"
                    kind = ("clash" if blade and blocked else "slash" if blade else "guard" if blocked else
                            "finisher" if move=="final_blow" else "kick" if "kick" in move else "punch")
                    body = strike(random,power,blocked)
                    crack = effect(kind,random)
                    combined = np.zeros(max(len(body),len(crack)))
                    combined[:len(body)] += body*.68
                    combined[:len(crack)] += crack
                    target = (.18 if blocked else .26)+.52*power
                    _put(track, _peak(combined,target)*gain, at)
        for time in falls:
            if new <= time < length:
                _put(track, fall(random, bool({"rain", "rain_slow"} & set(shot["effects"])))*gain, begin + time)
                _put(track, effect("tumble",random)*.48*gain, begin + time)
    if track.any():
        t = _clock(.8)
        echo = _band(np.random.default_rng(1), len(t), 200, 3500) * np.exp(-t / .13) * (t > .012)
        size = count + len(echo)
        track += np.fft.irfft(np.fft.rfft(track, size) * np.fft.rfft(echo / np.sqrt((echo ** 2).sum()) * .09, size), size)[:count]
    return track


def rain_track(job, spoken, count):
    """Rain from two sides. It is heard only in shots with rain, sinks under speech, and in `rain_slow` it sinks away with the drops."""
    level, slow = np.zeros(count), np.zeros(count)
    for shot in job["shots"]:
        part = slice(round(shot["first_frame"] / FPS * RATE), round((shot["first_frame"] + shot["frames"]) / FPS * RATE))
        if {"rain", "rain_slow"} & set(shot["effects"]):
            settings = shot.get("sfx",{})
            if settings.get("mode") not in ("off","manual"):
                level[part] = settings.get("level",1)
                timing = shot.get("direction_notes",{}).get("timing")
                if timing and settings.get("mode","anime")=="anime":
                    # Narrow the rain around the catch so the hand and sleeve read separately.
                    hand = timing["hands"]
                    frame = np.arange(len(level[part])) * FPS / RATE
                    level[part] *= np.interp(frame, [hand["reach"],hand["touch"],hand["close"],hand["release"]],
                                             [1,.24,.24,1])
        if "rain_slow" in shot["effects"]:
            slow[part] = np.linspace(0, 1, len(slow[part]))
    if not level.any():
        return np.zeros((count, 2))
    for start, end in spoken:
        level[max(0, start - round(.12 * RATE)):end + round(.12 * RATE)] *= UNDER_SPEECH
    wide = round(.2 * RATE)  # nothing jumps, not even at a cut or at the ends of the film
    total = np.cumsum(np.concatenate([np.zeros(wide), level, np.zeros(wide)]))
    level = (total[wide:] - total[:-wide])[wide // 2:wide // 2 + count] / wide
    last = min(count, round(.8 * RATE))
    level[-last:] *= np.linspace(1, 0, last)
    sides = []
    for side in range(2):
        random = np.random.default_rng([job["shots"][0]["seed"], side])
        bright, dark = _band(random, count, 350, 9000, -.5), _band(random, count, 120, 700, -.5)
        for start, pitch, loud in zip(random.integers(0, count, count * 40 // RATE), random.uniform(1800, 6500, count * 40 // RATE), random.lognormal(0, .5, count * 40 // RATE)):
            t = _clock(.012)  # single drops close by
            _put(bright, 1.6 * loud * np.sin(2 * np.pi * pitch * t) * np.exp(-t / .0025), start / RATE)
        sides.append(RAIN * level * (bright * (1 - slow) + .6 * dark * slow))
    return np.stack(sides, 1)


def _limit(sound):
    """Turns down only the moments that are too loud, 10 thousandths of a second at a time."""
    size = RATE // 100
    blocks = -(-len(sound) // size)
    top = np.pad(np.abs(sound).max(1), (0, blocks * size - len(sound))).reshape(blocks, size).max(1)
    gain = np.pad(np.minimum(1, AAC_CEILING / np.maximum(top, 1e-9)), 1, mode="edge")
    gain = np.minimum(np.minimum(gain[:-2], gain[1:-1]), gain[2:])
    return sound * np.interp(np.arange(len(sound)), (np.arange(blocks) + .5) * size, gain)[:, None]


def read_voice(path, room, shot_id):
    """Read the exact WAV payload. Never fade out speech to hide a timing mismatch."""
    try:
        with wave.open(str(path), "rb") as source:
            count, rate, channels = source.getnframes(), source.getframerate(), source.getnchannels()
            if source.getsampwidth() != 2 or channels not in (1, 2) or not count or not rate:
                raise wave.Error("invalid PCM format")
            length = (count * RATE + rate - 1) // rate
            if length > room:
                raise ValueError(f"{shot_id}: voice exceeds the available frames. Rebuild with Auto-extend shots for voices.")
            data = source.readframes(count)
            if len(data) != count * channels * 2:
                raise wave.Error("incomplete samples")
    except (OSError, EOFError, wave.Error) as error:
        raise ValueError(f"{shot_id}: cannot read the voice. Restore the WAV or choose a different take.") from error
    samples = np.frombuffer(data, "<i2").reshape(-1, channels).mean(axis=1) / 32768
    if rate == RATE:
        return samples
    # Older recordings may use another rate. Keep Blender's high quality
    # resampler when it returns the intended duration, otherwise use PCM.
    try:
        import aud
        voice = aud.Sound.file(str(path)).resample(RATE, 3).data().mean(1)
        if len(voice) == length and np.isfinite(voice).all():
            return voice
    except (ImportError, RuntimeError, ValueError, OSError):
        pass
    return np.interp(np.arange(length) * (rate / RATE), np.arange(count), samples)


def voices(job, folder):
    """{who: the voice for whatever somebody does without words}. It is as high as they speak in their own lines, or it fits the body if they never speak."""
    cast, heard = {one["id"]: voice_of(one["source"]) for one in job["characters"]}, {}
    calm = [shot for shot in job["shots"] if shot["audio"] and shot["direction"] in ("neutral", "sad", "confused", "happy")]
    for shot in calm or [shot for shot in job["shots"] if shot["audio"]]:
        pitch = heard_pitch(read_voice(folder / shot["audio"]["file"], 10 ** 9, shot["id"]), RATE)
        if pitch:
            heard.setdefault(shot.get("speaker") or shot["focus"][0], []).append(pitch)
    return {who: matched(voice, heard.get(who)) for who, voice in cast.items()}


def mix_windows(job):
    """Mix whole shots in batches. Keep two seconds of decay and one shot of lookahead."""
    shots = job["shots"]
    starts = [s["first_frame"] for s in shots]
    begin = 0
    while begin < len(shots):
        start = shots[begin]["first_frame"]
        end = begin + 1
        while end < len(shots) and shots[end]["first_frame"] - start < 16 * FPS:
            end += 1
        stop = shots[end]["first_frame"] if end < len(shots) else job["frames"]
        left = begin
        while left and start - shots[left]["first_frame"] < 2 * FPS:
            left -= 1
        # A sustained voice is emitted only by the cut where it begins. Rewind
        # through the take, bounded by the longest action plus its decay.
        while left and shots[left].get("take", {}).get("first") and start - starts[left] < (MAX_SHOT + 2) * FPS:
            left -= 1
        origin = shots[left]["first_frame"]
        # A laugh ends before the own line, also if that line belongs to a shot of the next batch. So it is the same in both batches.
        window = []
        for n, shot in enumerate(shots[left:end + 1], left):
            first, take = starts[n], shot.get("take")
            # Count frames, not cuts. Several short views can share one action.
            span = take["frames"] - take["first"] if take else shot["frames"]
            right = bisect_right(starts, first + span + 2 * FPS, lo=n)
            spoken = lines(shots[max(0, n - 1):right], first)
            window.append(dict(shot, first_frame=first - origin, spoken=spoken))
        yield start, stop, dict(job, shots=window, frames=window[-1]["first_frame"] + window[-1]["frames"],
                                preroll=start - origin)
        begin = end


def _mix_group(shot):
    settings = shot.get("sfx", {})
    check_sfx(settings, shot["frames"])
    if settings.get("mode") == "off" or not settings.get("level", 1):
        return "off"
    if settings.get("mode") == "manual":
        return shot["first_frame"]
    return "automatic"


def mix_down(job, voices, spoken, reactions):
    """voices: one track as long as the film. spoken: (first, last) sample of each line. Returns left and right, from -1 to 1."""
    count = len(voices)
    # Keep words clear with a short pre-duck and slower recovery. Never fade speech.
    gain = np.ones(count)
    for a,b in spoken:
        lo,hi = max(0,a-RATE//13),min(count,b+RATE//5)
        gain[lo:a] = np.minimum(gain[lo:a],np.linspace(1,.36,a-lo))
        gain[a:b] = .36
        gain[b:hi] = np.minimum(gain[b:hi],np.linspace(.36,1,hi-b))
    effects = np.zeros((count, 2))
    # Isolate manual and silent shots on both sides. Even a very short mute
    # must stop a long echo from reappearing two cuts later.
    for mode, group in groupby(job["shots"], _mix_group):
        if mode == "off":
            continue
        shots = list(group)
        origin = shots[0]["first_frame"]
        first = origin * RATE // FPS
        last = (shots[-1]["first_frame"] + shots[-1]["frames"]) * RATE // FPS
        block = dict(job, shots=[dict(s, first_frame=s["first_frame"]-origin) for s in shots])
        track = stereo(block, reactions, last-first)
        if mode == "automatic":
            track += fight_track(block, reactions, last-first)[:, None]
        track *= gain[first:last,None]
        if mode == "automatic":
            lines = [(a-first, b-first) for a,b in spoken if first <= a < last]
            track += rain_track(block, lines, last-first)
        # Cut decays before muted shots, with a five millisecond anti-click ramp.
        edge = min(last-first, RATE//200)
        track[-edge:] *= np.linspace(1, 0, edge)[:, None]
        effects[first:last] = track
    return _limit(voices[:,None]*VOICE+effects)
