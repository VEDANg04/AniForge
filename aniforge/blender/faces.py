"""What every feeling looks like: numbers for brows, lids, iris and mouth, made by hand and checked by eye. Plain Python and numpy.

shared/face.py has the words that a director may use. Here each word gets its face, in the units of the drawings in detailed.py. Left and
right are separate, because a face that is the same on both sides looks like a mask. The faces of older films (`FACES`) are the same
numbers without a left and a right, so both can blend into each other.

`Mood` works out the face of one person for a whole shot before anything is drawn: what they feel, what an action does to the face, and how
one feeling goes over into the next. Every picture can then be drawn on its own, in any order.
"""

import numpy as np

# brows: turn (1 is angry, -1 is sad), high (metres), knit (how near they come to each other). lids: wide (1 is at rest), smile (the lower one comes up),
# seam (0: shut eyes look down, 1: they are arcs that look up). iris: its size, and down. mouth: corner (1 smiles), size, gap (how far it is open without
# speech), broad, teeth, wave (a trembling lip), skew (to the left). soft: jaw (drops) and puff (cheeks come up).
SIDED = ("turn", "high", "wide", "smile", "corner")
KEYS = tuple(f"{name}_{side}" for name in SIDED for side in "lr") + ("knit", "seam", "iris", "down", "size", "gap", "broad", "teeth", "wave", "skew", "jaw", "puff")
AT = {key: n for n, key in enumerate(KEYS)}
SIGNS = ("blush", "sweat", "wet_eyes", "tears", "shaking_eyes", "empty_eyes", "shadowed", "dot_eyes", "blank_eyes", "squeezed_eyes", "star_eyes", "vein")  # what is drawn on top of a face, from 0 to 1
SIGN = {name: n for n, name in enumerate(SIGNS)}
SNAPS = ("dot_eyes", "blank_eyes", "squeezed_eyes", "star_eyes", "vein", "shadowed")  # a joke does not fade in


def form(**told):
    """All numbers of a face. A part without _l or _r counts for both sides."""
    out = np.zeros(len(KEYS))
    for name in ("wide_l", "wide_r", "iris", "size", "broad"):
        out[AT[name]] = 1.0
    out[AT["corner_l"]] = out[AT["corner_r"]] = .1
    for name, value in told.items():
        for key in ((f"{name}_l", f"{name}_r") if name in SIDED else (name,)):
            out[AT[key]] = value
    return out


# The faces of films in which nobody says what people feel. brow turn, brow height, eye opening, iris size, mouth corners, mouth size, look down, eyes happily closed
FACES = {"calm": (0, 0, 1, 1, .1, 1, 0, 0), "narrow_eyes_small_mouth": (.25, -.001, .58, 1, -.1, .62, .1, 0), "hard_brows_tight_mouth": (1, -.005, .78, .92, -.7, .95, 0, 0),
         "wide_mouth_hard_brows": (1.1, -.004, 1.08, .80, -.2, 1.55, 0, 0), "low_brows_eyes_down": (-.95, .002, .62, 1, -.8, .8, .45, 0), "wide_eyes": (-.6, .007, 1.28, .68, -.5, .9, 0, 0),
         "raised_brows": (-.25, .008, 1.08, .95, -.25, .8, 0, 0), "smile_soft_eyes": (-.2, .003, .80, 1.02, 1, 1.1, 0, .55), "hurt": (.7, -.004, .16, 1, -.9, 1.2, .1, 0), "fight": (.85, -.004, .84, .92, -.35, .8, 0, 0)}
CALM = form()
FORMS = {
    "calm": form(),
    "happy": form(turn=-.22, high=.0035, wide=.86, smile=.42, corner=1.15, size=1.12, puff=.5),
    "joyful": form(turn=-.25, high=.0065, wide=0, seam=1, smile=.5, corner=1.25, size=1.45, gap=.62, puff=1),
    "tender": form(turn=-.35, high=.0025, wide=.68, smile=.30, down=.12, corner=.85, size=.92, puff=.35),
    "proud": form(turn=.12, high=.004, wide=.66, smile=.34, corner=1.05, size=1.05, puff=.4),
    "smirk": form(turn_l=.35, turn_r=.62, high_l=.0050, high_r=-.0028, wide_l=.80, wide_r=.68, smile=.22, corner_l=1.75, corner_r=.15, size=1.05, skew=.32, puff=.25),
    "cheeky": form(turn_l=.10, turn_r=.42, high_l=.0065, high_r=-.0008, wide_l=.98, wide_r=.76, smile_r=.38, smile_l=.15, corner_l=1.55, corner_r=1.0, size=1.35, gap=.24, teeth=1, puff=.6),
    "curious": form(turn=-.20, high_l=.0088, high_r=.0058, wide=1.13, iris=1.06, corner=.30, size=.72, gap=.06),
    "awe": form(turn=-.40, high=.0085, wide=1.24, iris=1.10, corner=.15, size=.80, gap=.34, jaw=.35),
    "relieved": form(turn=-.70, high=.0050, wide=.62, smile=.28, corner=.90, size=1.0, gap=.16, puff=.3),
    "determined": form(turn=.88, high=-.0045, wide=.88, iris=.98, corner=-.38, size=.88, knit=.5),
    "focused": form(turn=.52, high=-.0030, wide=.70, corner=-.12, size=.74, knit=.35),
    "tense": form(turn=.34, high=-.0010, wide=1.05, iris=.88, corner=-.50, size=.78, knit=.6),
    "cold": form(turn=.32, high=-.0038, wide=.60, iris=.94, corner=-.20, size=.74),
    "stern": form(turn=.70, high=-.0044, wide=.72, corner=-.85, size=.94, knit=.5),
    "angry": form(turn=1.12, high=-.0058, wide=.92, iris=.88, corner=-.95, size=1.05, gap=.12, teeth=.8, knit=.9),
    "furious": form(turn=1.42, high=-.0066, wide=1.16, iris=.70, corner=-1.05, size=1.55, gap=.52, teeth=1, knit=1, jaw=.3, broad=1.2),
    "disgusted": form(turn_l=.72, turn_r=.30, high_l=-.0050, high_r=.0030, wide_l=.50, wide_r=.66, smile_l=.30, corner_l=.30, corner_r=-1.35, size=1.05, gap=.12, teeth=.7, skew=-.30, knit=.5),
    "doubtful": form(turn_l=-.05, turn_r=.55, high_l=.0098, high_r=-.0038, wide_l=1.0, wide_r=.62, corner_l=-.10, corner_r=-.75, size=.84, skew=-.26),
    "confused": form(turn_l=-.75, turn_r=.15, high_l=.0085, high_r=.0012, wide_l=1.10, wide_r=.94, iris=.94, corner_l=-.55, corner_r=.05, size=.78, gap=.10, skew=.12),
    "bored": form(turn=-.10, high=.0010, wide=.40, down=.10, corner=-.40, size=.80),
    "surprised": form(turn=-.35, high=.0100, wide=1.26, iris=.86, corner=-.05, size=.72, gap=.42, jaw=.45, broad=.8),
    "shocked": form(turn=-.55, high=.0098, wide=1.38, iris=.58, corner=-.45, size=1.12, gap=.55, jaw=.8),
    "afraid": form(turn=-.98, high=.0062, wide=1.20, iris=.66, corner=-.80, size=.98, gap=.20, wave=.5, teeth=.5, knit=.5),
    "terrified": form(turn=-1.28, high=.0078, wide=1.40, iris=.46, corner=-1.10, size=1.42, gap=.60, wave=.8, jaw=.7, knit=.7),
    "worried": form(turn=-.95, high=.0040, wide=.94, iris=.94, corner=-.62, size=.80, knit=.6),
    "pleading": form(turn=-1.20, high=.0062, wide=1.16, iris=1.14, corner=-.55, size=.72, gap=.10, knit=.5),
    "sad": form(turn=-1.05, high=.0026, wide=.62, down=.34, corner=-.88, size=.82, knit=.4),
    "holding_tears": form(turn=-1.18, high=.0044, wide=.80, smile=.24, corner_l=.45, corner_r=-.05, size=.92, wave=1, knit=.6),
    "grief": form(turn=-1.42, high=.0036, wide=.30, smile=.45, seam=.15, corner=-1.35, size=1.40, gap=.50, wave=.9, teeth=.45, knit=.9, jaw=.4),
    "embarrassed": form(turn=-.82, high=.0050, wide=.80, down=.30, corner_l=.25, corner_r=-.20, size=.68, wave=.8),
    "tired": form(turn=-.62, high=-.0012, wide=.42, down=.22, corner=-.45, size=.82, gap=.06),
    "pained": form(turn_l=.62, turn_r=.95, high=-.0056, wide_l=.36, wide_r=0, smile=.30, corner=-1.05, size=1.22, gap=.24, teeth=1, knit=1),
}
# The signs that belong to a feeling even if nobody asks for them, and how strong.
OWN = {"embarrassed": {"blush": 1}, "tender": {"blush": .6}, "joyful": {"blush": .4}, "holding_tears": {"wet_eyes": 1}, "pleading": {"wet_eyes": 1}, "grief": {"wet_eyes": 1, "tears": 1},
       "terrified": {"shaking_eyes": 1}, "awe": {"wet_eyes": .5}}
# The nearest face of older characters: creatures, imported ones and those of the character maker.
OLD = {"calm": ("calm", 1), "happy": ("smile_soft_eyes", .9), "joyful": ("smile_soft_eyes", 1), "tender": ("smile_soft_eyes", .6), "proud": ("smile_soft_eyes", .5), "smirk": ("narrow_eyes_small_mouth", .6), "cheeky": ("smile_soft_eyes", .8),
       "curious": ("raised_brows", .8), "awe": ("wide_eyes", .7), "relieved": ("smile_soft_eyes", .7), "determined": ("fight", .9), "focused": ("narrow_eyes_small_mouth", .8), "tense": ("fight", .6), "cold": ("narrow_eyes_small_mouth", 1),
       "stern": ("hard_brows_tight_mouth", .6), "angry": ("hard_brows_tight_mouth", 1), "furious": ("wide_mouth_hard_brows", 1), "disgusted": ("hard_brows_tight_mouth", .7), "doubtful": ("raised_brows", .8), "confused": ("raised_brows", .9),
       "bored": ("narrow_eyes_small_mouth", .8), "surprised": ("wide_eyes", .8), "shocked": ("wide_eyes", 1), "afraid": ("wide_eyes", .9), "terrified": ("wide_eyes", 1), "worried": ("low_brows_eyes_down", .6), "pleading": ("low_brows_eyes_down", .7),
       "sad": ("low_brows_eyes_down", .9), "holding_tears": ("low_brows_eyes_down", .8), "grief": ("low_brows_eyes_down", 1), "embarrassed": ("low_brows_eyes_down", .4), "tired": ("low_brows_eyes_down", .6), "pained": ("hurt", .8)}
FISTS = ("angry", "furious")  # whose hands close
SUDDEN = ("surprised", "shocked", "terrified", "pained", "furious")  # these come at once, and without a blink before


def before(numbers):
    """A face of the older table (turn, high, wide, iris, corners, size, down, smile) in the numbers of today."""
    turn, high, wide, iris, corners, size, down, smile = numbers
    return form(turn=turn, high=high, wide=wide, iris=iris, corner=corners, size=size, down=down, smile=smile)


def mixed(one, two, much):
    return one + (two - one) * much


def signs(row):
    """What is drawn on top of a face for one line of the director, as numbers."""
    out = np.zeros(len(SIGNS))
    for name, much in OWN.get(row["feels"], {}).items():
        out[SIGN[name]] = much
    for name in row["more"]:
        if name in SIGN:
            out[SIGN[name]] = 1
    if "tears" in row["more"]:
        out[SIGN["wet_eyes"]] = 1
    return out


def sparkling(form):
    """Eyes in which stars shine are open, whatever the face does: nobody sees a star on a lid."""
    form[AT["wide_l"]], form[AT["wide_r"]], form[AT["iris"]], form[AT["seam"]] = max(form[AT["wide_l"]], 1.14), max(form[AT["wide_r"]], 1.14), max(form[AT["iris"]], 1.10), 0
    form[AT["smile_l"]], form[AT["smile_r"]] = min(form[AT["smile_l"]], .12), min(form[AT["smile_r"]], .12)
    return form


def numbers(row):
    """The face for one line of the director, with those signs that change its lids or its mouth."""
    out = FORMS[row["feels"]].copy()
    if "star_eyes" in row["more"]:
        sparkling(out)
    if "teeth" in row["more"]:
        out[AT["teeth"]], out[AT["gap"]] = 1, max(out[AT["gap"]], .20)
    if "one_eye" in row["more"]:
        out[AT["wide_r"]], out[AT["smile_r"]], out[AT["seam"]] = 0, .35, max(out[AT["seam"]], .8 if out[AT["corner_l"]] > .3 else 0)
    if "huge_mouth" in row["more"]:
        out[AT["size"]], out[AT["broad"]], out[AT["gap"]], out[AT["jaw"]], out[AT["teeth"]] = 2.1, 1.35, .95, 1.5, 0
    return out


def quicker(row):
    """How much of the way to a new face is done in one picture. A shock is there at once, sadness takes its time."""
    return .72 if row["feels"] in SUDDEN or "huge_mouth" in row["more"] else .26 if row["feels"] in ("sad", "tired", "tender", "relieved", "holding_tears", "worried", "grief") else .40


class Mood:
    """The face of one person in every picture of a shot."""

    def __init__(self, rows, frames, fps, acted, early=14):
        """rows: what the director says about this person: [{"feels", "start", "more"}]. acted(number): (numbers, how much of them) of what the body does in this picture, or None. early: pictures before the first one, in which nobody sees anything yet."""
        self.early, self.frames = early, frames
        rows = sorted(rows, key=lambda row: row["start"])
        size = frames + early
        self.form, self.signs, self.blinks, self.now = np.zeros((size, len(KEYS))), np.zeros((size, len(SIGNS))), [], []
        starts = [round(row["start"] * fps) for row in rows]
        face, drawn = None, None
        for place in range(size):
            number = place - early
            index = max((n for n, start in enumerate(starts) if start <= number), default=None)
            row = rows[index] if index is not None else None
            goal, wish, quick = (numbers(row), signs(row), quicker(row)) if row else (CALM, np.zeros(len(SIGNS)), .4)
            does = acted(number)
            if does is not None:
                goal, quick = mixed(goal, does[0], does[1]), max(quick, .5)
                goal = sparkling(goal) if row and "star_eyes" in row["more"] else goal
            face = goal.copy() if face is None else face + (goal - face) * quick
            drawn = wish.copy() if drawn is None else drawn + (wish - drawn) * .3
            for name in SNAPS:
                drawn[SIGN[name]] = wish[SIGN[name]]
            self.form[place], self.signs[place] = face, drawn
            self.now.append(index)
            if row and starts[index] == number > 0 and row["feels"] not in SUDDEN and index and rows[index - 1]["feels"] != row["feels"]:
                self.blinks.append(number / fps)  # a new thought begins with a blink
        self.rows, self.fps, self.starts = rows, fps, starts

    def _place(self, number):
        return max(0, min(len(self.form) - 1, number + self.early))

    def at(self, number):
        """(numbers, signs, the line of the director, seconds since it began or None) in one picture."""
        place = self._place(number)
        index = self.now[place]
        row = self.rows[index] if index is not None else None
        return self.form[place], self.signs[place], row, None if row is None else (number - self.starts[index]) / self.fps

    def startled(self, number):
        """Whether something has given this person a shock just now. Nobody blinks in that moment."""
        index = self.now[self._place(number)]
        return index is not None and self.rows[index]["feels"] in SUDDEN and 0 <= number - self.starts[index] < .8 * self.fps

    def feels(self, number):
        index = self.now[self._place(number)]
        return "calm" if index is None else self.rows[index]["feels"]
