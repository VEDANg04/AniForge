"""The light, the mood of the colours and the focus of one shot, in words.

The place says how it is lit. A shot can say from where the light comes for its actors, change the colours of the whole picture, and let the
focus go from one thing to another. Without these words everything stays as the place has it.

Standard library only, because Blender uses this file too.
"""

FROM = {
    "natural": "the light of the place", "backlight": "from behind: bright edges, the face in soft shade", "side": "from one side: half of the face is dark",
    "from_below": "from below: a fire, a screen, something eerie", "front": "even and bright, nothing is hidden", "silhouette": "the actors are almost black in front of a bright place, outside with a huge sun or moon behind them: far or whole, low",
}
TONE = {
    "none": "the colours of the place", "warm": "", "cold": "", "pale": "washed out: a memory, exhaustion", "rich": "strong colours and deep shadows: triumph, joy", "dark": "danger, fear",
    "dream": "soft and glowing", "old": "faded brown, long ago", "black_white": "a shock, a memory of something terrible",
}
FOCUS = {
    "natural": "on whoever the picture is about", "deep": "everything is sharp", "soft": "all around is very blurred: alone with a feeling", "to_partner": "goes from the one to the other during the shot",
    "to_thing": "goes from the face to the object in the hands", "to_distance": "goes from the face to what is far behind",
}
FIELDS = {"from": tuple(FROM), "tone": tuple(TONE), "focus": tuple(FOCUS)}
PLAIN = {"from": "natural", "tone": "none", "focus": "natural"}


def check_light(light):
    """Plain sentences about everything that is wrong. An empty list means "fine"."""
    if not isinstance(light, dict) or set(light) - set(FIELDS):
        return ["the light has an unknown field."]
    return [f"check {name} of the light." for name, value in light.items() if not isinstance(value, str) or value not in FIELDS[name]]


def tidy(light):
    """Only what differs from the light of the place, or None."""
    out = {name: value for name, value in (light or {}).items() if value != PLAIN[name]}
    return out or None


# The words as the app shows them.
TITLES = {"from": "Light", "tone": "Colours", "focus": "Focus"}
MENU = {
    "from": {"natural": "as in the place", "backlight": "from behind", "side": "from one side", "from_below": "from below", "front": "even, from the front", "silhouette": "only a silhouette"},
    "tone": {"none": "as in the place", "warm": "warm", "cold": "cold", "pale": "washed out", "rich": "rich", "dark": "dark", "dream": "like a dream", "old": "old and faded", "black_white": "black and white"},
    "focus": {"natural": "on whoever is shown", "deep": "everything is sharp", "soft": "all around is very soft", "to_partner": "goes to the other one", "to_thing": "goes to the object", "to_distance": "goes into the distance"},
}


def sentence(light):
    """The light in words, for the screens of the app and for the director."""
    return ", ".join(f"{TITLES[name].lower()} {MENU[name][light[name]]}" for name in FIELDS if (light or {}).get(name, PLAIN[name]) != PLAIN[name]) or "the light of the place"
