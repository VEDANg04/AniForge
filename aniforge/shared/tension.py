"""How much is at stake in a shot, in one word: calm, rising, peak or release.

The director gives every shot one of these words, and sarvam/arc.py makes a wave of them that an audience can feel. A film from before has
none, and nothing about it changes. The word is a note for people: pictures are not drawn again because of it.

Standard library only: the app, the tests and Blender all import this.
"""

from itertools import accumulate, groupby

LEVELS = {
    "calm": "nothing is at stake yet: the place, the people, what they want",
    "rising": "something is coming: a threat, a wish, a decision",
    "peak": "the big moment for which the audience came",
    "release": "what is left of it: a look, a laugh, silence",
}
TITLES = {"calm": "Calm", "rising": "Rising tension", "peak": "The big moment", "release": "Release"}
LOW, TOP = {"calm": .16, "rising": .30, "release": .34}, {"calm": .20, "rising": .78, "release": .12}  # where a run of shots with this word begins and ends, from 0 to 1


def check_tension(word):
    """A plain sentence if this is no word for the tension. An empty list means "fine"."""
    return [] if isinstance(word, str) and word in LEVELS else [f"tension {word!r} is not available. Use one of: {', '.join(LEVELS)}."]


def curve(shots):
    """[(second of the film, height from 0 to 1)] in the middle of every shot, for the film strip. Empty if the film has no words for it.

    It climbs while the tension rises, and sinks after the big moment. All pictures of a big moment are at the top."""
    if not any(shot.get("tension") for shot in shots):
        return []
    ends, points = list(accumulate(shot["seconds"] for shot in shots)), []
    for word, run in groupby(range(len(shots)), key=lambda n: shots[n].get("tension") or "calm"):
        run = list(run)
        first, last = ends[run[0]] - shots[run[0]]["seconds"], ends[run[-1]]
        for n in run:
            middle = ends[n] - shots[n]["seconds"] / 2
            share = (middle - first) / max(.01, last - first)
            points.append((middle, 1.0 if word == "peak" else LOW[word] + (TOP[word] - LOW[word]) * share))
    return points
