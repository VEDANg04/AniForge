"""What somebody feels, in words, and what a drawn face shows of it.

A director says who feels what and from which moment on: "worried", then "relieved" when the door opens. The renderer has a face for every
word that was made by hand (blender/faces.py). A model never says where a brow or a corner of the mouth goes, because it cannot see it.

A shot with the field `faces`, even an empty one, also gets eyes that look at something. A film from before has no such field, and its
pictures stay as they are.

Standard library only: the app, the tests and Blender all import this.
"""

FEELS = {
    "calm": "at rest, nothing special", "happy": "a warm smile", "joyful": "beams with the whole face, the eyes nearly shut", "tender": "loving, a soft look and a small smile", "proud": "chin up, pleased with themselves",
    "smirk": "sure to win, one corner of the mouth goes up", "cheeky": "a grin, up to something", "curious": "wants to know more, brows up", "awe": "carried away by something great or beautiful", "relieved": "a weight falls off, brows still up, a small smile",
    "determined": "has decided, nothing will stop them", "focused": "attends to one thing only", "tense": "expects something bad", "cold": "a stare without any feeling", "stern": "disapproves",
    "angry": "", "furious": "beside themselves with rage, teeth bared", "disgusted": "nose up, one side of the mouth drawn up", "doubtful": "does not believe it, one brow up", "confused": "does not understand, uneven brows",
    "bored": "half shut eyes, could not care less", "surprised": "did not expect that", "shocked": "cannot believe what they see", "afraid": "", "terrified": "in fear for their life",
    "worried": "", "pleading": "begs with large wet eyes", "sad": "", "holding_tears": "smiles or presses the lips together, and nearly cries", "grief": "the face breaks apart, tears run", "embarrassed": "shy, looks away, red cheeks",
    "tired": "can hardly keep the eyes open", "pained": "something hurts, teeth together",
}
MORE = {
    "blush": "red cheeks", "sweat": "a drop of sweat at the temple", "wet_eyes": "the eyes fill with water and glitter", "tears": "tears run down the cheeks", "shaking_eyes": "the pupils tremble",
    "empty_eyes": "the light in the eyes is gone: despair, or somebody else is in control", "shadowed": "the fringe throws a shadow over the eyes, so that nobody can read them", "teeth": "the teeth are pressed together", "one_eye": "one eye shut, a wink or pain",
}
COMIC = {
    "dot_eyes": "two small dots: speechless", "blank_eyes": "round and white without pupils: scandalised", "squeezed_eyes": "pressed together like > <: ouch, or beside themselves with delight", "star_eyes": "they sparkle with delight",
    "huge_mouth": "shouts with a mouth as large as half of the face", "vein": "an angry cross on the forehead",
}
# How much an audience wants to see this in a face from near. What is not in here can be told from the body as well.
WEIGHT = {**dict.fromkeys(("grief", "joyful", "shocked", "terrified", "furious", "holding_tears", "pleading", "embarrassed", "awe", "disgusted"), 3),
          **dict.fromkeys(("relieved", "proud", "surprised", "afraid", "pained", "tender", "sad", "angry", "cheeky", "smirk", "worried", "happy", "doubtful"), 2)}
FIELDS = ("who", "feels", "start", "more")
MOST, MOST_MORE = 8, 3  # changes in one shot, and signs with one of them


def check_faces(rows, cast):
    """Plain sentences about everything that is wrong with the faces of one shot: [{"who", "feels", "start": seconds from the beginning of the shot, "more": [signs]}]. An empty list means "fine".
    A feeling can have begun before the shot, if the film has cut to another place since then."""
    if not isinstance(rows, list) or len(rows) > MOST:
        return [f"faces must be a list of at most {MOST}."]
    problems = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            problems.append(f"every face has exactly these fields: {', '.join(FIELDS)}.")
            continue
        if not isinstance(row["who"], str) or row["who"] not in cast:
            problems.append("a face belongs to nobody in this shot.")
        if not isinstance(row["feels"], str) or row["feels"] not in FEELS:
            problems.append(f"nobody can feel {row['feels']!r}. Use one of: {', '.join(FEELS)}.")
        if not isinstance(row["more"], list) or len(row["more"]) > MOST_MORE or any(not isinstance(sign, str) or sign not in MORE and sign not in COMIC for sign in row["more"]):
            problems.append(f"more takes at most {MOST_MORE} of: {', '.join((*MORE, *COMIC))}.")
        start = row["start"]
        if isinstance(start, bool) or not isinstance(start, (int, float)) or not -60 <= start <= 60:
            problems.append("a feeling begins outside of the shot.")
    return problems


def tidy(signs, comic=True):
    """The signs of a face without repetitions and without those that exclude each other. comic: False where a joke would spoil the moment."""
    out = []
    for sign in signs:
        if sign in out or sign not in MORE and (sign not in COMIC or not comic):
            continue
        eyes = [s for s in out if s.endswith("_eyes") and s in COMIC]
        if sign in COMIC and sign.endswith("_eyes") and eyes or sign == "teeth" and "huge_mouth" in out or sign == "huge_mouth" and "teeth" in out:
            continue  # nobody has two pairs of eyes, or two mouths
        out.append(sign)
    return out[:MOST_MORE]


def title(word):
    return word.replace("_", " ")


def sentence(row, name):
    """A face in words, for the screens of the app and for the director: "Zoya: holding tears, blush"."""
    return f"{name}: {', '.join(map(title, (row['feels'], *row['more'])))}"
