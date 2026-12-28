"""What happens in a shot, as sentences for people: "Raghav walks to Ananya, then cuts at her from the side. Ananya ducks under the blow." No window code in here."""

import re

from ..shared import formats, motion
from ..shared.job import takes

# Every action that a director can ask for (shared/motion.py), as somebody would tell it. {other} is the one whom it is about, and {to} the direction.
SAID = {
    "stay": "waits", "look": "looks {to}", "nod": "nods", "shake_head": "shakes the head", "shrug": "shrugs", "sigh": "takes a deep breath", "laugh": "laughs", "cry": "cries", "wipe_tears": "wipes away the tears",
    "gasp": "is shocked", "shout": "shouts", "shiver": "shivers", "think": "thinks", "facepalm": "puts a hand over the face", "heart": "lays a hand on the heart", "listen": "listens", "shade_eyes": "looks into the distance",
    "sniff": "leans forward and sniffs", "cross_arms": "crosses the arms", "hands_on_hips": "puts both hands on the hips", "stretch": "stretches", "pant": "is out of breath", "point": "points {to}", "wave": "waves", "beckon": "waves {other} closer",
    "clap": "claps", "pray": "puts the palms together", "bow": "bows", "salute": "salutes", "fist_pump": "pulls down a fist", "celebrate": "jumps for joy", "dance": "dances", "spin": "twirls round", "reach": "stretches out a hand {to}",
    "hug": "hugs {other}", "pat": "strokes {other}", "hold_hands": "takes the hands of {other}", "help_up": "pulls {other} up", "give": "gives it to {other}", "take": "takes it", "pick_up": "picks it up", "put_down": "puts it down", "show": "holds it up high",
    "admire": "looks at it closely", "throw": "throws it", "lose": "loses it {to}", "catch": "catches it", "eat": "eats", "drink": "drinks", "play": "plays", "work": "works with both hands", "hammer": "hammers", "stir": "stirs", "kick_ball": "kicks the ball",
    "overhead_kick": "kicks the ball over the head", "bat": "swings the bat", "walk": "walks {to}", "run": "runs {to}", "sneak": "sneaks {to}", "stagger": "staggers {to}", "crawl": "crawls {to}", "back_off": "walks backwards", "turn": "turns {to}",
    "crouch": "crouches", "kneel": "goes down on one knee", "sink_down": "sinks onto both knees", "sit": "sits down", "lie_down": "lies down", "curl_up": "curls up", "rise": "gets up", "relax": "lowers the hands", "guard": "takes a fighting stance",
    "jump": "jumps up", "jump_catch": "jumps up and catches it", "spring_up": "springs onto the feet", "leap": "leaps", "hop_back": "leaps back", "flip_back": "does a backflip", "flip_front": "does a somersault", "cartwheel": "does a cartwheel", "roll": "rolls over the shoulder",
    "slide": "slides over the ground", "dive": "dives forward", "punch_jab": "throws a quick punch at {other}", "punch_cross": "punches {other}", "punch_heavy": "swings a heavy punch at {other}", "uppercut": "hits {other} from below",
    "kick_low": "kicks at the leg of {other}", "kick_high": "kicks at the head of {other}", "kick_front": "kicks {other} in the chest", "kick_spin": "whirls round and kicks {other}", "kick_jump": "flies at {other} with a kick",
    "sweep": "whirls round and kicks the legs of {other} away", "push": "pushes {other}", "final_blow": "strikes {other} with all force", "slash": "cuts at {other} from the side", "chop": "strikes down at {other}", "rising_cut": "cuts at {other} from below",
    "thrust": "stabs at {other}", "spin_slash": "whirls round and cuts at {other}", "aim": "points the weapon {to}", "duck": "ducks under the blow", "dodge": "dodges", "block": "blocks", "parry": "stops the blade", "stumble": "staggers back",
    "hit_light": "is hit", "hit_heavy": "is hit hard", "knockdown": "is knocked down", "thrown_back": "is thrown back", "swept": "loses the ground under the feet", "trip": "trips and falls", "collapse": "collapses", "power_up": "gathers strength",
}
WAYS = {"partner": "to {other}", "away": "away", "camera": "to the camera", "left": "to the left", "right": "to the right", "up": "up", "down": "down", "around": "around", "in": "into the picture", "out": "out of the picture", "back": "back"}
AT = {"look": {"partner": "at {other}"}, "point": {"partner": "at {other}"}, "aim": {"partner": "at {other}", "down": "at {other}"},
      "lose": {**dict.fromkeys(WAYS, "and it flies off"), "down": "and it falls down", "partner": ""}}
MANNERS = {"slow": "slowly", "fast": "fast", "soft": "gently", "hard": "with full force", "careful": "carefully", "proud": "proudly", "tired": "tiredly", "sad": "sadly", "angry": "angrily", "happy": "happily", "scared": "fearfully"}


def told(action, other):
    """One action without the name: "walks to Ananya slowly". other: the name of whoever it is about."""
    how, move = action.get("how") or {}, action["move"]
    way = {**WAYS, **AT.get(move, {})}.get(how.get("to"), "")
    words = SAID[move].format(other=other, to=way.format(other=other)) if move in SAID else formats.menu().get(move, {}).get("label", move).lower()
    return " ".join([*words.split(), *(["after it"] if how.get("loose") and move in motion.SPEED else []), *([MANNERS[how["manner"]]] if how.get("manner") and move != "lose" else []), *(["in slow motion"] if how.get("slow") else [])])


def happens(project, shot_id):
    """What everybody does while this picture is seen, in the order in which it begins. Who does several things in a row gets one sentence."""
    shots = [formats.full_shot(shot) for shot in project["shots"]]
    shot, names = next(shot for shot in shots if shot["id"] == shot_id), {c["id"]: c["name"] for c in project["characters"]}
    _, first, actions, _ = takes(shots)[shot_id]
    begin, end, there, rows = first / formats.FPS, first / formats.FPS + shot["seconds"], formats.visible_ids(shot, project["characters"]), []
    things, named = {thing["id"]: thing["name"] for thing in project.get("things", [])}, set()
    for action in actions:
        long = motion.seconds(action["move"], action["how"]) if "how" in action else 1.0
        if action["start"] >= end - .1 or action["start"] + long <= begin + .1:
            continue  # another picture shows it
        others = [who for who in there if who != action["who"]] or [who for who in names if who != action["who"]]
        other = names.get(action.get("target")) or (names[others[0]] if len(others) == 1 else "the other one")
        words, thing = told(action, other), things.get(shot.get("holds", {}).get(action["who"]))
        if thing and thing not in named and re.search(r"\bit\b", words):  # the first time it is called by its name
            named.add(thing)
            words = re.sub(r"\bit\b", f"the {thing[:1].lower()}{thing[1:]}", words, count=1)
        if rows and rows[-1][0] == action["who"]:
            rows[-1][1].append(words)
        else:
            rows.append((action["who"], [words]))
    return " ".join(f"{names.get(who, who)} {', then '.join(dict.fromkeys(words))}." for who, words in rows) or ("Everybody holds their breath." if shot.get("tension") == "peak" else "Nobody moves.")
