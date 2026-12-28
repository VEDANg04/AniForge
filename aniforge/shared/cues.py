"""Separate a vocal action from the words a character actually says."""

import re
import unicodedata
from typing import NamedTuple


class Reading(NamedTuple):
    words: str
    effect: str | None = None
    trailing: bool = False

    def translated(self, words):
        if not self.effect:
            return words
        tag = f"[{self.effect}]"
        return (f"{words} {tag}" if self.trailing else f"{tag} {words}").strip()


# Match a whole cue, never a substring of dialogue such as "I heard a growl".
LOCAL = {"growl", "roar", "snarl", "grunt"}
_HOW = (r"(?:\s+(?:sound(?: effect)?|softly|quietly|angrily|loudly|menacingly|fiercely|deeply|sadly|happily|heavily|nervously"
        r"|(?:in|of|with) (?:relief|joy|pain|fear|shock|despair)))?")
_CUE = re.compile(
    r"(?:(?:sfx|sound)\s*:\s*)?(?:(?:he|she|it|the (?:wolf|beast|dragon|monster))\s+)?"
    r"(?:(?:a|an|low|deep|angry|soft|loud|fierce|menacing|short|long|guttural|animal)\s+)*"
    r"(growl|roar|snarl|grunt|laugh|cough)(?:s|ing|ed)?" + _HOW
)
# These need the marks of a stage direction, because "Cheers!" and "Cry!" are also words that somebody says.
_FEELING = re.compile(
    r"(?:(?:he|she|it)\s+)?(?:(?:a|an|low|deep|soft|loud|long|short|small|quiet|heavy|nervous|sad|happy)\s+)*"
    r"(?:(?P<laugh>(?:giggl|chuckl)(?:e|es|ing|ed))|(?P<cry>cry(?:ing)?|cries|cried|sob(?:s|bing|bed)?|weep(?:s|ing)?|wept)|(?P<gasp>gasp(?:s|ing|ed)?)|(?P<sigh>sigh(?:s|ing|ed)?)"
    r"|(?P<scream>scream(?:s|ing|ed)?)|(?P<pant>pant(?:s|ing|ed)?|out of breath|breathless(?:ly)?)|(?P<shiver>shiver(?:s|ing|ed)?)|(?P<sniffle>sniff(?:s|ing|ed)?|sniffl(?:e|es|ing|ed))"
    r"|(?P<groan>(?:groan|moan)(?:s|ing|ed)?)|(?P<cheer>cheer(?:s|ing|ed)?))" + _HOW
)
_MARK = re.compile(r"\[([^\[\]]+)\]|\(([^()]+)\)|\*([^*]+)\*|<([^<>]+)>")
_NATIVE = {
    "growl": ("गुर्राना", "गुर्राता है", "गुर्राती है", "गुर्राहट", "गुर्राता", "गुरगुरणे", "गुरगुरतो", "गुरगुरते",
              "গরগর করা", "ઘૂરકવું", "ਗੁਰਰਾਉਣਾ", "உறுமல்", "గుర్రుమను", "ಗುರುಗುಟ್ಟು", "മുരൾച്ച"),
    "roar": ("दहाड़", "दहाड़ना", "दहाड़ता है", "गर्जना", "डरकाळी", "গর্জন", "ગર્જના", "ਗਰਜ", "கர்ஜனை",
             "గర్జన", "ಘರ್ಜನೆ", "ഗർജ്ജനം", "ଗର୍ଜନ"),
}


def _effect(value, marked=False):
    key = unicodedata.normalize("NFC", value.strip(" \t\n.!?,:…।-")).casefold()
    if match := _CUE.fullmatch(key):
        return match[1]
    if marked and (match := _FEELING.fullmatch(key)):
        return match.lastgroup
    if re.fullmatch(r"g+r{2,}h*", key):
        return "growl"
    return next((kind for kind, names in _NATIVE.items() if key in names), None)


def parse(text, sound=None):
    """A single unspoken cue can precede or follow dialogue. Quoted words stay literal."""
    text = text.strip()
    if effect := _effect(text):
        return Reading("", effect)
    for mark in _MARK.finditer(text):
        effect = _effect(mark[mark.lastindex], marked=True)
        if effect:
            before, after = text[:mark.start()].strip(), text[mark.end():].strip()
            words = " ".join(filter(None, (before, after))).strip()
            if not any(c.isalnum() for c in words):
                words = ""
            return Reading(words, effect, bool(before and not after))
    return Reading(text, sound if isinstance(sound, str) and sound in LOCAL else None)


def reading(line):
    return parse(line["text"], line.get("sound"))


def translation_source(line):
    """Dub the English meaning, retaining cues added in the editable words field."""
    source = parse(line["meaning"])
    current = parse(line.get("text", ""))
    if current.effect and not source.effect:
        return Reading(source.words if current.words else "", current.effect, current.trailing)
    return source
