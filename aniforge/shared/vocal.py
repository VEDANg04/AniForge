"""What a voice does without words: it laughs, cries, gasps, sighs, shouts, pants and so on. All of it is calculated, from a throat in numbers.

No recording is used, so nothing needs a licence. No model is asked, so nothing costs credits, and a film without spoken lines has these
sounds as well. The renderer uses them for everybody who laughs or cries in a picture (blender/foley.py), the app for a cue such as [laugh]
in a line (voice/effects.py).

Two sounds go through one throat, as in a real one: the tone of the vocal cords with its harmonics, and the noise of the breath. Throat and
mouth make some frequencies stronger, and that is what turns a buzz into a vowel. A performance, such as `_laugh`, only writes down when the
cords sound, how high and how loud, where breath is heard, and which vowel the mouth forms.
Plain numpy: the app, the tests and Blender all import this.
"""

import math
from typing import NamedTuple

import numpy as np

RATE, STEP = 48000, 240  # samples in a second, and in one step of 5 thousandths of a second in which everything is written down
PER_SECOND = RATE // STEP
SPEECH = .21  # loudness (root mean square) of the loud parts of a spoken line in the mix
PITCH = {"man": 118, "woman": 210, "boy": 265, "girl": 285}  # Hz, how high somebody usually speaks
# What throat and mouth of a grown man make stronger for each vowel, in Hz. For smaller people all of it is higher.
VOWELS = {"a": (780, 1300, 2520, 3500), "ae": (660, 1750, 2600, 3600), "e": (560, 1800, 2600, 3600), "uh": (623, 1200, 2550, 3500), "er": (500, 1450, 2500, 3500),
          "i": (320, 2250, 3000, 3700), "o": (500, 900, 2450, 3400), "u": (340, 900, 2300, 3300), "h": (640, 1500, 2600, 3550), "nose": (260, 1050, 2200, 3200)}
ABOVE = (4500, 5500, 6500, 7600, 8800)  # the same for every vowel
WIDTHS = (60, 95, 150, 230, 300, 380, 460, 560, 680)
_RAMP = np.arange(STEP) / STEP


class Voice(NamedTuple):
    pitch: float = PITCH["woman"]
    beast: bool = False  # an animal whimpers, yips and howls instead


def voice_of(source):
    """The voice that fits a character as it was made. Of an imported figure nothing is known, so it gets one between a woman and a man."""
    source = source or {}
    design, body = source.get("design") or {}, (source.get("parts") or {}).get("body")
    size = design.get("size", 1.0)
    if design.get("stance") in ("four_legs", "bird", "serpent", "swimmer") or source.get("assembly") == "theropod":  # the larger, the deeper
        return Voice(float(np.clip(430 / size ** 1.15, 70, 900)) if design else 80, True)
    known = PITCH.get(design.get("body") or {"female": "woman", "male": "man"}.get(body))
    if known and design.get("stance", "person") != "person":  # a giant or a small goblin who stands like a person
        known *= float(np.clip((1.7 / size) ** .4, .7, 1.4))
    return Voice(known or 165)


def heard_pitch(sound, rate):
    """How high somebody speaks in a recording, in Hz. None if there is no clear tone in it."""
    few = max(1, rate // 12000)
    sound, rate = sound[:len(sound) // few * few].reshape(-1, few).mean(1), rate / few
    size, step = round(.04 * rate), round(.02 * rate)
    if len(sound) < 2 * size:
        return None
    window = np.hanning(size)
    rows = sound[np.arange(0, len(sound) - size, step)[:, None] + np.arange(size)] * window
    power = (rows ** 2).sum(1)
    rows = rows[power > .05 * np.percentile(power, 95)]
    if not len(rows):
        return None
    alike = lambda part: np.fft.irfft(np.abs(np.fft.rfft(part, 2 * size)) ** 2)[..., :size]
    same, own = alike(rows), alike(window)
    same = same / same[:, :1] / np.maximum(own / own[0], .2)
    low, high = int(rate / 450), int(rate / 65)
    best = same[:, low:high].max(1)
    first = low + np.argmax(same[:, low:high] > .9 * best[:, None], axis=1)  # the first of several high ones, or the voice seems an octave too low
    period = np.array([at + int(np.argmax(row[at:at + 6])) for at, row in zip(first, same)])[best > .6]
    return float(np.median(rate / period)) if len(period) > 5 else None


def matched(voice, pitches):
    """The same voice, as high as it was heard in recordings. A line that was shouted, or measured wrongly, does not make a child of a man."""
    if voice.beast or not pitches:
        return voice
    return voice._replace(pitch=float(np.clip(np.median(pitches), max(85, .55 * voice.pitch), 1.45 * voice.pitch)))


def _smooth(values, steps):
    window = np.hanning(2 * steps + 3)[1:-1]
    return np.convolve(np.pad(values, steps, mode="edge"), window / window.sum(), "valid")


def _raised(values):
    """One value for every sample, on straight lines from one step to the next."""
    return (values[:, None] + np.diff(values, append=values[-1])[:, None] * _RAMP).ravel()


class Throat:
    """One performance, written down step by step, and then heard."""

    def __init__(self, seconds, pitch, rng):
        n = max(8, math.ceil(seconds * PER_SECOND))
        self.t, self.rng, self.pitch = np.arange(n) / PER_SECOND, rng, pitch
        self.size = float(np.interp(pitch, (60, 90, 118, 210, 285, 400), (.7, .96, 1.0, 1.17, 1.33, 1.5)))  # short throats go with high voices
        self.moved = (200 / pitch) ** .35  # a low voice rises further when somebody is moved
        self.hz, self.tense, self.rough = np.full(n, float(pitch)), np.full(n, .5), np.zeros(n)
        self.cords, self.breath = np.zeros(n), np.zeros(n)  # how loud each of them is
        self.vowels, self.bright = [(0, "h")], 0.0

    def tone(self, at, seconds, height, loud, bend, *, rise=.03, falls=.3, tense=.5, rough=0.0, airy=0.0):
        """One sound of the vocal cords. height: how much higher than speaking. bend: [(part of its time, change of the pitch)]. falls: the part of its time after which it gets quieter."""
        u = (self.t - at) / seconds
        near, inside = (u > -.25) & (u < 1.25), (u > 0) & (u < 1)
        self.hz[near] = self.pitch * height * np.interp(u[near], *zip(*bend))
        self.tense[near], self.rough[near] = tense, rough
        shape = np.clip(u * seconds / rise, 0, 1) ** 1.3 * np.clip((1 - u) / (1 - falls), 0, 1) ** 1.2 * inside
        self.cords = np.maximum(self.cords, loud * shape)
        self.breath += airy * loud * shape

    def air(self, at, seconds, loud, peak=.35, sharp=1.0):
        """Breath without a tone. peak: the part of its time at which it is loudest."""
        u = (self.t - at) / seconds
        self.breath += loud * np.where(u < peak, np.clip(u / peak, 0, 1), np.clip((1 - u) / (1 - peak), 0, 1)) ** sharp * ((u > 0) & (u < 1))

    def _shape(self):
        """The four lowest resonances at every step, gliding from one vowel to the next."""
        at, rows = [t for t, _ in self.vowels], np.log([VOWELS[name] for _, name in self.vowels])
        return self.size * np.exp(np.stack([_smooth(np.interp(self.t, at, rows[:, i]), 3) for i in range(4)], 1))

    def _tract(self, f, shape, wide):
        """What throat and mouth do to these frequencies. wide: more than 1 while the cords are open, because then the resonances are dull."""
        out = np.ones(np.broadcast_shapes(f.shape, (len(shape), 1)), complex)
        for i, width in enumerate(WIDTHS):
            hz = shape[:, i:i + 1] if i < 4 else ABOVE[i - 4] * self.size
            out = out * hz ** 2 / (hz ** 2 - f * f + 1j * f * width * (wide if i == 0 else (1 + wide) / 2) * (.7 + .3 * self.size))
        return out

    def _cords(self, shape):
        """(the tone, how far the cords are open at every sample). Every harmonic is one sine, so nothing false is heard above the voice."""
        n, rng = len(self.t), self.rng
        slow, quick, uneven = (_smooth(rng.standard_normal(n), steps) for steps in (8, 1, 2))  # no voice is steady
        f0 = np.clip(_smooth(self.hz, 2) * np.exp(.032 * slow + .008 * quick), 45, 1500)
        turn = math.tau * np.cumsum(_raised(f0)) / RATE
        if not (self.cords > .004).any():
            return np.zeros(n * STEP), np.ones(n * STEP)
        k = np.arange(1, 1 + min(110, int(11000 / f0[self.cords > .004].min())))
        f, low, high = f0[:, None] * k, f0[:, None] * (1 + .35 * self.tense[:, None]), 450 * 10 ** self.tense[:, None]  # a tense voice is brighter
        source = f / low / (1 + (f / low) ** 2) / np.sqrt(1 + (f / high) ** 2) * np.exp(-1j * (2 * np.arctan(f / low) + np.arctan(f / high))) * (f < 11500)
        rows = source * self._tract(f, shape, 1 + 1.5 * (self.breath / (self.cords + self.breath + .05))[:, None])
        rows *= (self.cords * np.exp(.12 * uneven))[:, None] / (np.sqrt((np.abs(rows) ** 2).sum(1, keepdims=True) / 2) + 1e-9)
        first, now, out = np.exp(1j * turn), 1.0, np.zeros(n * STEP)
        for row in rows.T:
            now = now * first
            out += _raised(row.real) * now.real - _raised(row.imag) * now.imag
        if self.rough.any():  # every second swing of the cords is weaker
            out *= 1 + _raised(self.rough) * (np.cos(turn / 2) + .5 * _raised(quick))
        return out, .67 + .33 * np.cos(turn + 2.4)

    def _breath(self, shape, open_):
        """Noise from the same throat, a short piece at a time, because the mouth moves."""
        n, size = len(self.t), 4 * STEP
        noise = np.pad(self.rng.standard_normal(n * STEP) * _raised(self.breath) * open_, size)
        starts, window = np.arange(0, len(noise) - size, size // 2), np.sqrt(np.hanning(size + 1)[:-1])
        f = np.maximum(1, np.fft.rfftfreq(2 * size, 1 / RATE))[None]
        rows = np.abs(self._tract(f, shape[np.clip((starts - size // 2) // STEP, 0, n - 1)], 2.4)) * (f / 1000) ** (.6 + self.bright) / np.sqrt((1 + (250 / f) ** 4) * (1 + (f / 9500) ** 6))
        rows /= np.sqrt((rows ** 2).mean(1, keepdims=True)) + 1e-9
        pieces = np.fft.irfft(np.fft.rfft(noise[starts[:, None] + np.arange(size)] * window, 2 * size) * rows, 2 * size)[:, :size] * window
        out = np.zeros(len(noise))
        for start, piece in zip(starts, pieces):
            out[start:start + size] += piece
        return out[size:-size]

    def heard(self):
        shape = self._shape()
        tone, open_ = self._cords(shape)
        out = tone + self._breath(shape, np.where(_raised(self.cords) > .02, 1.5 * open_, 1.0))
        out[:STEP] *= np.linspace(0, 1, STEP)
        out[-4 * STEP:] *= np.linspace(1, 0, 4 * STEP)
        return out


# --- the performances. long: how many seconds there are. how: the manner of the action, or None ---

FLUTTER, PANTING = 5.6, 1.4  # times in a second that a mouth opens in the picture while somebody laughs or is out of breath (`_face` in blender/shoot.py)
# Which laugh belongs to a manner: a call at every or at every second opening, height, loudness, tension, length of a call in openings, the breath after it.
LAUGHS = {"": (1, 1.55, .95, 1.4, 1.2, .85), "chuckle": (1, 1.35, .80, .5, .78, .60), "roar": (1, 1.85, 1.15, 1.1, .95, .90), "gloat": (2, 1.45, 1.10, 1.1, .90, .60)}
LAUGH = {"soft": "chuckle", "careful": "chuckle", "tired": "chuckle", "sad": "chuckle", "slow": "chuckle", "scared": "chuckle", "hard": "roar", "happy": "roar", "fast": "roar", "proud": "gloat", "angry": "gloat"}


def _laugh(throat, long, how):
    """Short calls, each a small arch of the pitch, which get lower and quieter until the breath is used up. They come when the mouth in the picture opens."""
    rng, kind = throat.rng, LAUGH.get(how, "")
    every, height, loud, tense, size, after = LAUGHS[kind]
    beats, most, beat, n, bout, wander = int((long - .12) * FLUTTER), 9 if every == 1 else 5, 1, 0, 0, 1.0
    throat.vowels = [(0, "h"), (.15, "ae" if kind in ("", "chuckle") else "a")]
    while beat <= beats:
        at, left = (beat + .25) / FLUTTER, beats - beat
        if n >= most + bout % 2 and left > 4:  # out of breath
            throat.air(at - .05, .32, .5 * loud, .6)
            throat.vowels += [(at, "e"), (at + .3, "ae")]
            beat, n, bout = beat + 2, 0, bout + 1
            continue
        used = n / most
        wander = float(np.clip(wander * np.exp(rng.normal(0, .07)), .85, 1.2))
        power, arch, seconds = loud * (1 - .5 * used) * rng.uniform(.75, 1.15) * (1 if left > 1 else .6), .20 * rng.uniform(.6, 1.4), every / FLUTTER * size * rng.uniform(.85, 1.15)
        start = at - .055 * every + rng.normal(0, .006)
        throat.tone(start, seconds, height * throat.moved * wander * (1.08 - .5 * used - .06 * min(bout, 2)), power,
                    ((0, 1 - .7 * arch), (rng.uniform(.25, .45), 1 + .35 * arch), (1, 1 - 1.3 * arch)), rise=.025, tense=tense, rough=.04, airy=.04)
        throat.air(start - .05, .06, .18 * power, .7)
        throat.air(start + min(.75 * seconds, .11 * every), .08, after * power, .25)
        beat, n = beat + every, n + 1
    throat.vowels += [(max(.2, .75 * long), "uh"), (max(.3, long), "er")]


def _cry(throat, long, how):
    """The breath comes in small pieces, then it goes in sobs, the last of them long and falling."""
    rng, t = throat.rng, .08
    throat.vowels = [(0, "er")]
    while t < long - .35:
        for piece in range(int(rng.integers(2, 4))):
            throat.air(t, .10, .12 + .04 * piece, .7)
            t += .115
        throat.vowels += [(t - .1, "e"), (t + .05, "uh")]
        t, height, sobs = t + .04, rng.uniform(2.4, 2.8) * throat.moved, int(rng.integers(3, 6))
        for sob in range(sobs):
            last = sob == sobs - 1
            seconds = min(rng.uniform(.8, 1.2) * (.46 if last else .21), long - t - .02)
            if seconds < .1:
                break
            bend = [(u, 1.05 - (.30 if last else .14) * u + .03 * math.sin(math.tau * 6.5 * u * seconds)) for u in np.linspace(0, 1, 9)]
            throat.tone(t, seconds, height * (1 - .055 * sob), (.8 - .07 * sob) * rng.uniform(.85, 1.1), bend, rise=.04, falls=.72, tense=.65, rough=.12, airy=.08)
            throat.air(t - .05, .07, .10, .6)
            t += seconds + rng.uniform(.03, .06)
        throat.vowels.append((t, "er"))
        throat.air(t, .2, .18, .2)
        t += rng.uniform(.14, .26)


def _gasp(throat, long, how):
    """Air rushes in through an open mouth, with a small squeak, and stops at once."""
    seconds = min(.36, long - .05)
    throat.vowels, throat.bright = [(0, "er"), (.12, "ae"), (.4, "e")], .3
    throat.air(.03, seconds, 1.0, .31, .58)
    throat.tone(.03 + .1 * seconds, .72 * seconds, 1.95, .23, ((0, .8), (1, 1.1)), rise=.05, falls=.6, tense=.18)


def _sigh(throat, long, how):
    """In through the nose while the shoulders rise, and out with a little voice while they sink."""
    turn = .32 * long
    throat.vowels, throat.bright = [(0, "e"), (turn, "h"), (turn + .15, "uh"), (long, "er")], -.3
    throat.air(.1, turn - .06, .14, .7)
    throat.air(turn + .02, long - turn - .1, .67, .12, 1.5)
    throat.tone(turn + .04, min(1.4, long - turn - .15), .85, .59, ((0, 1.05), (.2, 1.0), (1, .70)), rise=.07, falls=.2, tense=.13)


def _shout(throat, long, how):
    """One cry with the whole body. The body leans back first, and so the voice waits for it."""
    start = min(.38, .3 * long)
    seconds = max(.25, min(.95, long - start - .05))
    throat.vowels = [(0, "h"), (start, "ae"), (start + .1, "a"), (start + seconds, "uh")]
    throat.air(start - .22, .2, .4, .7)
    throat.tone(start, seconds, 2.1 * throat.moved, 1.0, ((0, .55), (.18, 1.0), (.6, 1.02), (1, .80)), rise=.03, falls=.65, tense=1.3, rough=.18, airy=.18)


def _pant(throat, long, how):
    """Out when the mouth in the picture opens, and in when it closes."""
    throat.vowels, n = [], 0
    while (at := (.25 + n) / PANTING) < long - .1:
        loud = throat.rng.uniform(.8, 1.05)
        throat.vowels += [(at - .1, "a"), (at + .1, "uh"), (at + .28, "e")]
        throat.air(at - .13, .27, loud, .3)
        throat.tone(at - .10, .17, 1.05, .16 * loud, ((0, 1.05), (1, .85)), falls=.4, tense=.15)
        throat.air(at + .19, .27, .62 * loud, .6)
        n += 1
    throat.vowels = throat.vowels or [(0, "a")]


def _shiver(throat, long, how):
    """A breath that trembles, in and out."""
    rng, t, out = throat.rng, .06, True
    throat.vowels, throat.bright = [], .25
    while t < long - .2:
        seconds, loud = min(rng.uniform(.40, .52), long - t), (.55 if out else .38) * rng.uniform(.85, 1.1)
        throat.vowels += [(t, "uh" if out else "e"), (t + .8 * seconds, "er" if out else "e")]
        throat.air(t, seconds, loud, .3)
        for n in range(int(seconds / .11)):
            throat.air(t + .11 * n + rng.normal(0, .006), .10, .6 * loud * (1 - .7 * n * .11 / seconds), .4)
        t, out = t + seconds + .05, not out


def _cheer(throat, long, how):
    """One long yeah."""
    top = throat.rng.uniform(1.02, 1.12)
    throat.vowels = [(0, "i"), (.07, "i"), (.2, "ae"), (.55, "e"), (.8, "i")]
    throat.tone(.03, min(.85, long - .05), 2.8 * throat.moved * throat.rng.uniform(.93, 1.05), 1.0, ((0, .65), (.25, top), (.6, 1.0), (1, .72)), rise=.05, falls=.6, tense=1.4, rough=.18, airy=.16)


def _sniffle(throat, long, how):
    """Twice up through the nose."""
    throat.vowels, throat.bright = [(0, "nose")], 1.2
    throat.air(.03, .16, .7, .6, .7)
    throat.air(.22, min(.36, long - .23), 1.0, .4, .7)


def _groan(throat, long, how):
    throat.vowels, seconds = [(0, "uh"), (.3, "er"), (max(.4, long), "u")], min(1.0, long - .1)
    throat.tone(.05, seconds, 1.02, .8, ((0, 1.08), (.25, 1.0), (1, .70)), rise=.06, falls=.55, tense=.55, rough=.35, airy=.18)


def _ouch(throat, long, how):
    """A short cry that a blow knocks out of somebody, and the breath after it."""
    throat.vowels = [(0, "a"), (.2, "uh")]
    throat.tone(0, .34, 2.0 * throat.moved, 1.0, ((0, 1.05), (.3, 1.0), (1, .52)), rise=.012, falls=.35, tense=.75, rough=.22, airy=.2)
    throat.air(.27, .18, .7, .15)


def _cough(throat, long, how):
    throat.vowels, throat.bright = [(0, "uh"), (.08, "a"), (.2, "er"), (.33, "uh"), (.43, "a"), (.61, "er")], -.3
    for at, loud in ((.02, 1.0), (.35, .75)):
        throat.air(at, .05, 3.3 * loud, .15, .7)
        throat.air(at + .03, .30, .54 * loud, .1, 1.5)
        throat.tone(at + .03, .09, 1.9, .43 * loud, ((0, 1.1), (1, .65)), rise=.01, falls=.2, tense=.8, rough=.9)


# --- animals: the same words, but no animal says ha-ha ---

def _whimper(throat, long, how):
    """Thin tones through the nose that rise a little and sink."""
    rng, t, thin = throat.rng, .05, (850 / throat.pitch) ** .4  # also a large animal whimpers high
    throat.vowels = [(0, "nose"), (long, "er")]
    while t < long - .25:
        seconds = min(rng.uniform(.22, .42), long - t - .02)
        throat.tone(t, seconds, thin * rng.uniform(1.0, 1.25), rng.uniform(.6, .9), ((0, .85), (.3, 1.18), (1, .78)), rise=.05, falls=.5, tense=.35, airy=.08)
        t += seconds + rng.uniform(.10, .30)


def _yips(throat, long, how):
    rng, t, thin = throat.rng, .03, (850 / throat.pitch) ** .4
    throat.vowels = [(0, "ae")]
    while t < min(long, 1.3) - .12:
        throat.tone(t, .13, thin * rng.uniform(1.0, 1.2), rng.uniform(.75, 1.0), ((0, .75), (.3, 1.25), (1, .65)), rise=.01, falls=.35, tense=1.0, rough=.3, airy=.25)
        t += rng.uniform(.20, .30)


def _yelp(throat, long, how):
    throat.vowels = [(0, "ae"), (.2, "er")]
    throat.tone(0, min(.30, long - .05), 1.2 * (850 / throat.pitch) ** .4, 1.0, ((0, .9), (.2, 1.5), (1, .8)), rise=.012, falls=.4, tense=.9, rough=.15, airy=.1)


def _roar(throat, long, how):
    """Two barks from somebody small, one long rough roar from somebody large."""
    if throat.pitch > 230:
        throat.vowels = [(0, "a"), (.5, "o")]
        for at in (.38, .72) if long > 1 else (.05,):
            throat.tone(at, .20, 1.0, 1.0, ((0, .8), (.25, 1.15), (1, .6)), rise=.01, falls=.3, tense=1.1, rough=.5, airy=.45)
        return
    start, seconds = min(.3, .2 * long), max(.4, min(1.6, .75 * long))
    throat.vowels = [(0, "o"), (start + .2 * seconds, "a"), (start + seconds, "u")]
    throat.tone(start, seconds, 1.5, 1.0, ((0, .7), (.3, 1.15), (.6, 1.0), (1, .6)), rise=.12, falls=.5, tense=.7, rough=1.1, airy=1.1)


BEASTS = {"laugh": _yips, "cheer": _yips, "cry": _whimper, "groan": _whimper, "shout": _roar, "ouch": _yelp}
# name: (performance, seconds if nobody says how long, how loud beside a spoken line)
SOUNDS = {"laugh": (_laugh, 1.8, 1.25), "cry": (_cry, 1.9, 1.1), "gasp": (_gasp, .5, .6), "sigh": (_sigh, 1.9, .7), "shout": (_shout, 1.3, 1.25), "pant": (_pant, 1.9, .75),
          "shiver": (_shiver, 1.6, .65), "cheer": (_cheer, 1.0, 1.0), "sniffle": (_sniffle, .6, .55), "groan": (_groan, 1.0, .8), "ouch": (_ouch, .5, 1.1), "cough": (_cough, .75, .8)}

LASTING = ("laugh", "cry", "pant", "shiver")  # these go on for as long as somebody acts them, the others are over when they are over


def perform(name, rng, voice=Voice(), seconds=None, how=None):
    """The sound of an emotion, as samples for the mix. It ends before `seconds` are over."""
    make, usual, loud = SOUNDS[name]
    seconds = seconds or usual
    throat = Throat(seconds, voice.pitch, rng)
    (BEASTS.get(name, make) if voice.beast else make)(throat, seconds, how)
    return .8 * np.tanh(throat.heard() * loud * SPEECH / .8)
