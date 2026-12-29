"""How a directed shot is filmed, in words: what the picture shows, how large, from where, through which lens and how the camera moves.

A model or a user only chooses words. The renderer tries many places for the camera that fit them, measures what can be seen from each,
and keeps the best one (blender/camera.py). Nobody ever writes where a camera stands in metres.
Standard library only: the app, the tests and Blender all import this.
"""

SHOW = {
    "all": "everybody who acts", "one": "the one whom the shot is about", "partner": "the other one",
    "hand": "the hand that acts", "foot": "the foot that acts", "object": "what is in the hands", "eyes": "only the eyes",
}
SIZE = {
    "far": "small, with much of the place", "whole": "from head to foot", "half": "from the hips up", "face": "the face", "detail": "so near that it fills the picture",
}
SIDE = {
    "front": "from the front", "quarter": "half from the front", "side": "from the side", "behind": "from behind, past the shoulder", "partner": "through the eyes of the other one",
}
HEIGHT = {
    "ground": "from the ground", "low": "from below", "level": "at eye level", "high": "from above", "top": "straight from above",
}
LENS = {
    "extreme": "a very wide lens, near is huge", "wide": "a wide lens, deep and dynamic", "normal": "a normal lens", "long": "a long lens, calm and flat",
}
TILT = {"none": "level", "slight": "slightly tilted", "strong": "strongly tilted"}
MOVE = {
    "still": "stands still", "drift": "drifts a little", "push_in": "goes slowly nearer from this size", "crash_in": "rushes in at the strongest moment", "pull_out": "goes slowly away, from near to this size",
    "follow": "goes along", "whip": "whips over from the other side", "orbit": "circles around", "rise": "rises from below", "sink": "comes down from above", "hand_held": "is held in the hand and shakes a little",
}
FIELDS = {"show": SHOW, "size": SIZE, "side": SIDE, "height": HEIGHT, "lens": LENS, "tilt": TILT, "move": MOVE}
TITLES = {"show": "Shows", "size": "Size", "side": "From", "height": "Height", "lens": "Lens", "tilt": "Tilt", "move": "Movement"}
USUAL = {"show": "all", "size": "whole", "side": "side", "height": "level", "lens": "normal", "tilt": "none", "move": "still"}
PARTS = ("hand", "foot", "object")
NEARER = {"far": "whole", "whole": "half", "half": "face", "face": "detail", "detail": "detail"}
# What can be weak in a picture. blender/judge.py finds it in quick drawings, and the app says it: {who} is the one whom it is about, {other} somebody else.
FAULTS = {
    "cut": "{other} at the edge without a head", "headless": "the head of {who} outside of the picture", "hidden": "something in front of {who}", "veiled": "an effect in front of the face of {who}", "behind": "{other} in front of {who}",
    "crowded": "something large right in front of the camera", "lost": "{who} hardly different from what is behind", "dark": "the face of {who} too dark", "empty": "nothing to see around {who}",
    "small": "{who} too small", "back": "{who} only from behind", "unread": "the face of {who} turned away, so nobody sees the feeling in it", "same": "nearly the same picture as the one next to it",
}
WEAK = .40  # from here on, with all faults together, it is worth looking for a better picture


def check_view(view):
    """Plain sentences about everything that is wrong with a camera in words. An empty list means "fine"."""
    if not isinstance(view, dict):
        return ["the camera must be described with words in an object."]
    problems = [f"{key} says nothing about a camera. Use {', '.join(FIELDS)}." for key in view if key not in FIELDS]
    return problems + [f"{key} {view[key]!r} is not available. Use one of: {', '.join(words)}." for key, words in FIELDS.items() if key in view and (not isinstance(view[key], str) or view[key] not in words)]


def tidy(view, people=2):
    """The same wish with every field, and without contradictions: an eye is always a detail, and nobody can look through the eyes of somebody who is not there."""
    out = {**USUAL, **(view or {})}
    if people < 2:
        out["show"] = {"partner": "one", "all": "one"}.get(out["show"], out["show"])
        out["side"] = "front" if out["side"] == "partner" else out["side"]
        out["move"] = "crash_in" if out["move"] == "whip" else out["move"]
    if out["show"] == "eyes":
        out["size"] = "detail"
    if out["show"] in PARTS and out["size"] in ("far", "whole", "face"):
        out["size"] = "half"  # the hand, and whose it is
    if out["show"] == "all" and out["size"] == "detail":
        out["size"] = "face"
    if out["side"] == "partner" and out["show"] in ("all", "partner"):
        out["show"] = "one"
    if out["size"] == "far" and out["lens"] == "long":
        out["lens"] = "normal"
    return out


def possible(key, people):
    """The words of one field that make sense for so many people in the picture."""
    return {word: text for word, text in FIELDS[key].items() if tidy({"show": "one", key: word}, people)[key] == word}


def settle(view, key, people):
    """The view after somebody has chosen a new word for one field. That word counts, and the one that contradicts it gives way."""
    ways = [{}, *({name: word} for name in FIELDS if name != key for word in (USUAL[name], *FIELDS[name]))]
    return next((out for way in ways if (out := tidy({**view, **way}, people))[key] == view[key]), tidy(view, people))


def presentation(actions):
    """A stationary display of an object, without travel or a body turn."""
    return all(a["move"] in ("stay", "look", "nod", "admire", "show") for a in actions)


def front_to_quarter(previous, current):
    """A change of angle from a frontal medium shot to a three-quarter view."""
    before, after = tidy(previous, 1), tidy(current, 1)
    return (before["show"] == after["show"] == "one" and before["size"] == after["size"] == "half"
            and before["side"] == "front" and after["side"] == "quarter" and before["move"] in ("still", "push_in"))


def nearest(view):
    """The one of the twelve simple cameras that comes closest. It is used where words are not understood, and if no place fits them."""
    show, size, side, height, move = (view[key] for key in ("show", "size", "side", "height", "move"))
    if size in ("far", "whole"):
        return "orbit" if move == "orbit" else "low_side_track" if height in ("ground", "low") or move in ("follow", "hand_held") else "wide_two"
    if show in PARTS and size == "half":
        return "low_angle" if height in ("ground", "low") else "fixed"
    if move == "crash_in":
        return "snap_zoom"
    if move == "pull_out":
        return "pull_back_slow"
    if move == "push_in":
        return "push_in_gentle" if size == "half" else "push_in_slow"
    if side == "behind":
        return "over_shoulder"
    if height in ("ground", "low") and size == "half":
        return "low_angle"
    return "close_up" if size in ("face", "detail") else "drift_slight" if move in ("drift", "hand_held") else "fixed"


def in_words(view, one="the one", other="the other one"):
    """One sentence for people who read the storyboard."""
    view = tidy(view)
    whom = {"all": "Everybody", "one": one, "partner": other, "hand": f"The hand of {one}", "foot": f"The foot of {one}", "object": "The object in the hands", "eyes": f"The eyes of {one}"}[view["show"]]
    size = {"far": "small in the place", "whole": "from head to foot", "half": "from the hips up", "face": "the face", "detail": "very near"}[view["size"]] if view["show"] not in ("eyes",) else "very near"
    parts = [whom, size, SIDE[view["side"]].replace("the other one", other)]
    parts += [HEIGHT[view["height"]]] * (view["height"] != "level") + [{"extreme": "very wide lens", "wide": "wide lens", "long": "long lens"}.get(view["lens"], "")] * (view["lens"] != "normal")
    parts += [TILT[view["tilt"]]] * (view["tilt"] != "none") + [f"the camera {MOVE[view['move']]}"] * (view["move"] != "still")
    text = ", ".join(parts)
    return text[0].upper() + text[1:]
