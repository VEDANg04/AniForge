"""Sound-only shot controls. Shared by the editor, validator and offline renderer."""
import math

SOUND_VERSION = 3
MODES = {"anime":"Anime · automatic", "natural":"Natural · automatic", "manual":"Manual cues only", "off":"Off · keep dialogue"}
GROUPS = {
    "Movement": "cloth rush dash skid step wood gravel grass sand snow metal wet_step splash leap land tumble dust",
    "Contact": "punch kick finisher guard smack grip clap snap draw slash clash ricochet shatter",
    "Acting": "inhale sigh heartbeat surprise alarm sweat_drop doubt blush sparkle tear resolve gloom boing pop awkward",
    "Props": "paper stamp peel click rattle chime door lock glass bite swallow stir ball",
    "Power": "charge flash beam electric burst gunshot shockwave fire rumble vanish",
    "World": "wind traffic birds insects waves crowd rain thunder tick engine train siren",
    "Editing": "zoom transition reveal title notification confirm error",
    "Voice": "laugh cry gasp shout pant shiver cheer sniffle groan ouch cough",
}
CUES = tuple(key for names in GROUPS.values() for key in names.split())


def check_sfx(settings, frames):
    def level(value):
        return type(value) in (int, float) and 0 <= value <= 2 and math.isfinite(value)

    if (not isinstance(settings, dict) or settings.keys() - {"mode","level","cues"}
            or settings.get("mode","anime") not in tuple(MODES) or not level(settings.get("level",1))):
        raise ValueError("Choose a sound effects mode and a level between 0 and 2.")
    cues = settings.get("cues", [])
    if not isinstance(cues, list) or len(cues) > 64:
        raise ValueError("Use up to 64 sound cues in each shot.")
    for cue in cues:
        if (not isinstance(cue,dict) or cue.keys() - {"frame","sound","level","pan"}
                or cue.get("sound") not in CUES or type(cue.get("frame")) is not int
                or not 0 <= cue["frame"] < frames or not level(cue.get("level",1))
                or type(cue.get("pan",0)) not in (int,float) or not -1 <= cue.get("pan",0) <= 1):
            raise ValueError(f"Choose a sound, frame 0–{frames-1}, level 0–2 and pan from -1 to 1.")
