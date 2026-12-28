"""Local nonverbal takes, in the same WAV and mouth format as speech."""

import wave

import numpy as np

from ..shared import vocal
from ..shared.formats import FPS

# What people do with their voice, by its name in shared/vocal.py, and its duration in frames.
PEOPLE = {"laugh": ("laugh", 36), "cough": ("cough", 18), "grunt": ("groan", 12), "cry": ("cry", 48), "gasp": ("gasp", 12), "sigh": ("sigh", 40), "scream": ("shout", 30),
           "pant": ("pant", 40), "shiver": ("shiver", 36), "sniffle": ("sniffle", 15), "groan": ("groan", 24), "cheer": ("cheer", 26)}
# Beasts. Duration in frames, fundamental frequency, first two resonances, breath level.
_SOUNDS = {
    "growl": (31, 68, 365, 1130, .82),
    "roar": (39, 101, 585, 1260, .97),
    "snarl": (20, 116, 480, 1940, .84),
}


def _performed(kind, rate, strength, seed, voice, brief):
    """Beside the words of the same take it is as loud as in the mix of a film. brief: before or after words nobody laughs or sobs for long."""
    name, frames = PEOPLE[kind]
    if brief and name in vocal.LASTING:
        frames = frames * 3 // 5
    sound = vocal.perform(name, np.random.default_rng(seed), voice, frames / FPS)
    count = round(frames * rate / FPS)
    if rate != vocal.RATE:
        sound = np.interp(np.arange(count) * vocal.RATE / rate, np.arange(len(sound)), sound)
    ends = np.arange(count) / rate
    return .95 * np.tanh(sound[:count] * (.9 + .5 * strength) / .95) * np.clip(np.minimum(ends, ends[-1] - ends) / .008, 0, 1)


def _sound(kind, rate, strength, seed):
    frames, pitch, first, second, breath = _SOUNDS[kind]
    rng = np.random.default_rng(seed)
    t = np.arange(round(frames * rate / FPS)) / rate
    u = t * FPS / frames
    pitch *= rng.uniform(.88, 1.1)
    # Uneven vocal-fold pulses, a subharmonic and turbulent air through the throat.
    drift = np.interp(u, np.linspace(0, 1, 85), rng.normal(0, .103, 85))
    contour = np.interp(u, [0, .13, .39, .58, .73, 1], [.66, .9, 1.24, .84, 1.08, .57])
    phase = np.cumsum(2 * np.pi * pitch / rate * (contour + drift))
    pulse = np.maximum(0, np.sin(phase)) ** 5 * (1 + .57 * np.sin(phase * .5))
    air = rng.standard_normal(len(t)) * (.5 + pulse + u ** 3)
    voice = pulse - pulse.mean() + breath * air
    hz = np.fft.rfftfreq(len(t), 1 / rate)
    response = sum(gain / (1 + ((hz - center) / width) ** 2)
                   for center, width, gain in [(pitch, 66, .53), (first, 150, 1), (second, 235, .63), (2690, 530, .28)])
    shaped = np.fft.irfft(np.fft.rfft(voice) * response, n=len(t))
    envelope = np.interp(u, [0, .08, .24, .48, .72, .94, 1], [0, .32, .9, 1, .72, .12, 0])
    envelope *= .75 + .25 * np.sin(.32 * phase + 3 * drift)
    rough = envelope * np.tanh(shaped * (2 + strength))
    # Remove the low-frequency bias introduced by the asymmetric pulses.
    clean = np.fft.irfft(np.fft.rfft(rough) * (1 - np.exp(-(hz / 30) ** 2)), n=len(t))
    clean *= np.clip(np.minimum(t, t[-1] - t) / .008, 0, 1)
    return (.4 + .43 * strength) * clean / max(.01, np.abs(clean).max())


def add_effect(path, reading, strength, seed, mouth, voice=vocal.Voice()):
    """Insert the cue on frame boundaries, as high as the voice that speaks. Keep speech PCM and its lip sync intact."""
    rate, channels, speech = 48000, 1, b""
    if reading.words:
        with wave.open(str(path), "rb") as source:
            rate, channels = source.getframerate(), source.getnchannels()
            speech = source.readframes(source.getnframes())
        pitch = vocal.heard_pitch(np.frombuffer(speech, "<i2").reshape(-1, channels).mean(1) / 32768, rate)
        voice = vocal.matched(voice, pitch and [pitch])
    sound = _performed(reading.effect, rate, strength, seed, voice, bool(speech)) if reading.effect in PEOPLE else _sound(reading.effect, rate, strength, seed)
    count = round(len(sound) * FPS / rate)
    levels = [round(float(np.max(np.abs(part))) ** .65, 3) for part in np.array_split(sound, count)]
    gap = 2 if speech else 0
    pad = np.zeros(round((count + gap) * rate / FPS) - len(sound))
    samples = np.concatenate((pad, sound) if reading.trailing else (sound, pad))
    effect = np.repeat(samples * 32767, channels).astype("<i2").tobytes()
    data = speech + effect if reading.trailing else effect + speech
    for shape, original in mouth["shapes"].items():
        opening = levels if shape == "aa" else [0.] * count
        pause = [0.] * gap
        mouth["shapes"][shape] = original + pause + opening if reading.trailing else opening + pause + original
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part.wav")
    with wave.open(str(temp), "wb") as out:
        out.setparams((channels, 2, rate, 0, "NONE", ""))
        out.writeframes(data)
    temp.replace(path)
    return len(data) / (2 * channels * rate)
