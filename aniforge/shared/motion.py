"""What bodies can do in a film: the words that a director puts together into a scene.

An action is one word, such as "duck" or "slash", and a few wishes about it: where to, in which manner, with which hand, how high, how
far. The renderer has a movement for every word that was made by hand and checked by eye (blender/acting.py). A model chooses the words,
their order and the wishes. It never says where an arm or a leg goes, because it cannot see the result.
Standard library only: the app, the tests and Blender all import this.
"""

TO = ("partner", "away", "camera", "left", "right", "up", "down", "around", "in", "out", "back")
MANNERS = ("slow", "fast", "soft", "hard", "careful", "proud", "tired", "sad", "angry", "happy", "scared")
SIDES = ("left", "right")
HEIGHTS = ("head", "chest", "legs")
HANDS = ("up", "forward", "out", "behind_head", "hip", "heart", "belly", "mouth", "chin", "eyes", "forehead", "ear")
WISHES = {"to": TO, "manner": MANNERS, "side": SIDES, "at": HEIGHTS, "left_hand": HANDS, "right_hand": HANDS, "mirror": (True, False), "moving": (True, False), "slow": (True, False), "loose": (True, False)}
NUMBERS = {"metres": (.2, 15), "seconds": (.3, 8)}
PACE = {"slow": 1.35, "careful": 1.25, "tired": 1.3, "sad": 1.25, "soft": 1.1, "proud": 1.1, "fast": .78, "hard": .9, "angry": .88, "scared": .85, "happy": .92}
SPEED = {"walk": 1.12, "run": 3.5, "sneak": .62, "stagger": .58, "back_off": 1.0, "crawl": .5}  # metres in each second for a grown-up
FASTER = {"slow": .72, "careful": .66, "tired": .59, "sad": .61, "soft": .86, "proud": .98, "fast": 1.25, "angry": 1.2, "scared": .88, "happy": 1.06}  # how a manner changes that
LOW = ("crouch", "kneel", "knees", "sit", "long_sit", "fours", "lie_back", "lie_front", "curl")
POSTURES = ("stand", "guard", *LOW)
RISE = {"crouch": .95, "kneel": 1.4, "knees": 2.2, "sit": 2.0, "long_sit": 2.0, "fours": 2.6, "lie_back": 2.75, "lie_front": 2.6, "curl": 2.75}  # seconds to get up
# The same for whoever goes from the ground only as far as sitting or kneeling.
HALFWAY = {("sit", "lie_back"): 1.4, ("sit", "curl"): 1.4, ("sit", "lie_front"): 2.1, ("sit", "fours"): 1.6, ("kneel", "lie_back"): 1.9, ("kneel", "curl"): 1.9, ("kneel", "lie_front"): 1.8, ("kneel", "fours"): 1.1, ("kneel", "sit"): 1.15, ("kneel", "long_sit"): 1.15,
           ("sink_down", "lie_back"): 1.9, ("sink_down", "curl"): 1.9, ("sink_down", "lie_front"): 1.7, ("sink_down", "fours"): .9, ("sink_down", "sit"): 1.1, ("sink_down", "long_sit"): 1.1}
PULLED = {"lie_back": 2.45, "curl": 2.45, "sit": 1.65, "long_sit": 1.65, "knees": 1.65}  # seconds to get up at somebody's hand
# What somebody can still act on the belly, on all fours or on the side. For anything else they sit up first.
FLAT = {"lie_front": ("stay", "look", "nod", "shake_head", "sigh", "shiver", "reach"), "fours": ("stay", "look", "nod", "shake_head", "sigh", "shiver", "pant"), "curl": ("stay", "look", "nod", "shake_head", "sigh", "shiver", "cry", "wipe_tears", "gasp")}


def _word(kind, seconds, label, **more):
    return {"kind": kind, "seconds": seconds, "label": label, **more}


# kind: acting moves the upper body in any posture. needs="up": who is on the ground gets up first. ends: the posture afterwards.
# contact: when it touches. reach, close: how many metres apart two grown-ups are then. near: the same for whoever walks up to do it, but nobody has to.
# stays: it goes on until the next action.
ACTIONS = {
    # to wait, to look, to feel
    "stay": _word("acting", 1.5, "stays as they are, breathes and watches"),
    "look": _word("acting", 1.4, "turns the head: to partner, up, down, left, right, around, away or camera", stays=True),
    "nod": _word("acting", 1.05, "nods"), "shake_head": _word("acting", 1.15, "shakes the head, no"), "shrug": _word("acting", 1.25, "lifts the shoulders and turns up the palms, who knows"),
    "sigh": _word("acting", 2.1, "breathes in deeply, then the shoulders sink"), "laugh": _word("acting", 2.0, "laughs with a hand on the belly. Manner happy or hard: until they bend over"),
    "cry": _word("acting", 2.4, "cries into both hands, the shoulders shake", stays=True), "wipe_tears": _word("acting", 1.75, "wipes tears off the face"), "gasp": _word("acting", 1.6, "is shocked, both hands fly to the mouth"),
    "shout": _word("acting", 1.6, "throws the whole upper body into a shout"), "shiver": _word("acting", 2.0, "hugs themselves and trembles with cold or fear", stays=True),
    "think": _word("acting", 2.2, "ponders with a hand at the chin"), "facepalm": _word("acting", 1.75, "puts a hand over the face in despair"), "heart": _word("acting", 1.5, "lays a hand on the heart, moved or grateful", stays=True),
    "listen": _word("acting", 1.9, "leans in with a hand behind the ear"), "shade_eyes": _word("acting", 2.4, "looks into the distance with a hand above the eyes"),
    "sniff": _word("acting", 1.9, "leans forward and sniffs or smells", near=.62), "cross_arms": _word("acting", 1.2, "crosses the arms", stays=True), "hands_on_hips": _word("acting", 1.2, "puts both hands on the hips", stays=True),
    "stretch": _word("whole", 2.4, "stretches both arms high, just awake or relieved", needs="up"), "pant": _word("whole", 2.4, "is out of breath, hands on the knees", needs="up"),
    # to say something without words
    "point": _word("acting", 1.55, "points with a stretched arm: to partner, up or down"), "wave": _word("acting", 1.9, "waves. Manner happy: high above the head"), "beckon": _word("acting", 1.45, "waves somebody closer"),
    "clap": _word("acting", 1.8, "claps"), "pray": _word("acting", 2.3, "palms together and a small bow, namaste or a prayer"), "bow": _word("whole", 2.0, "bows deeply", needs="up"), "salute": _word("acting", 1.4, "salutes"),
    "fist_pump": _word("acting", 1.4, "pulls down a fist, yes!"), "celebrate": _word("whole", 2.1, "jumps for joy with both arms up", needs="up", ends="stand"),
    "dance": _word("whole", 2.5, "dances", needs="up", stays=True), "spin": _word("whole", 1.5, "twirls once on one foot, for a dance", needs="up"), "reach": _word("acting", 1.5, "stretches an arm out as far as it goes: to partner, up or down", stays=True, near=.90),
    # with somebody else
    "hug": _word("together", 2.2, "steps up and hugs the partner. Give it to both of them", contact=.85, close=.27, stays=True), "pat": _word("together", 2.0, "pats the partner on the head, with at=chest on the shoulder", contact=.55, close=.58),
    "hold_hands": _word("together", 1.6, "takes the hands of the partner", contact=.6, close=.66, stays=True), "help_up": _word("together", 2.3, "takes the hand of a partner on the ground and pulls. The partner does rise at the same time", contact=.75, close=.80, needs="up"),
    "give": _word("together", 1.8, "hands the object over. The partner does take at the same time", contact=.75, close=.92, needs="up", thing=True, gives=True), "take": _word("together", 1.9, "receives an object with both hands", needs="up", stays=True),
    # with an object
    "pick_up": _word("object", 1.9, "bends down and picks the object up from the ground", needs="up", thing=True, takes=True), "put_down": _word("object", 1.6, "lays the object on the ground", needs="up", thing=True, loses=True),
    "show": _word("object", 1.7, "holds the object up high, proudly", thing=True, stays=True), "admire": _word("object", 1.9, "holds the object in front of the eyes and looks at it closely", thing=True, stays=True),
    "throw": _word("object", 1.45, "throws the object, to the partner or away", needs="up", thing=True, loses=True), "catch": _word("object", 1.5, "catches with both hands what the partner throws, or what comes flying", needs="up", takes=True),
    "lose": _word("object", 1.4, "loses the object: it slips out of the hands and falls. With to=up or to=away the wind or somebody tears it out of the hands, and it flies off", thing=True, loses=True),
    "eat": _word("object", 2.5, "eats the object in the hand", thing=True), "drink": _word("object", 2.4, "drinks from the cup in the hand", thing=True),
    "play": _word("object", 2.08, "plays the instrument. Manner careful: shyly. Manner hard: wildly, with the whole body", thing=True, stays=True), "work": _word("object", 1.44, "works with both hands on what is in front: rolls dough, kneads, scrubs, drums", stays=True),
    "hammer": _word("object", .95, "strikes with the tool again and again", thing=True, stays=True), "stir": _word("object", 1.28, "stirs with the tool", thing=True, stays=True),
    "kick_ball": _word("object", 1.4, "kicks the ball with full force", needs="up", thing=True, loses=True), "overhead_kick": _word("object", 1.8, "throws the body back into the air and kicks the ball over the head, lands on the back", needs="up", ends="lie_back", thing=True, loses=True),
    "bat": _word("object", 1.6, "swings the bat at a ball", needs="up", armed=True),
    # to go
    "walk": _word("travel", 2.0, "walks", needs="up"), "run": _word("travel", 1.6, "runs", needs="up"), "sneak": _word("travel", 2.4, "sneaks, bent low", needs="up"), "stagger": _word("travel", 2.2, "staggers, wounded or exhausted", needs="up"),
    "crawl": _word("travel", 2.4, "crawls on all fours", ends="fours"), "back_off": _word("travel", 1.4, "walks backwards, eyes on the partner", needs="up"), "turn": _word("travel", .8, "turns round on the spot: to partner, away, camera", needs="up"),
    # down and up
    "crouch": _word("posture", .75, "crouches", needs="up", ends="crouch"), "kneel": _word("posture", 1.15, "goes down on one knee, also from lying or sitting", ends="kneel"), "sink_down": _word("posture", 1.8, "sinks onto both knees, or gets up onto the knees from lying", ends="knees"),
    "sit": _word("posture", 1.7, "sits down on the ground, or sits up from lying", ends="sit"), "lie_down": _word("posture", 2.6, "lies down on the back", ends="lie_back"), "curl_up": _word("posture", 2.65, "curls up on the side", ends="curl"),
    "rise": _word("posture", .95, "gets up from wherever they are", ends="up"), "relax": _word("posture", .9, "lowers fists or weapon and stands at ease", needs="up", ends="stand"), "guard": _word("posture", .55, "takes a fighting stance", needs="up", ends="guard"),
    # through the air
    "jump": _word("air", 1.4, "jumps up", needs="up"), "jump_catch": _word("air", 1.5, "jumps up high with stretched arms and catches out of the air what flies there", needs="up", takes=True), "spring_up": _word("air", 1.35, "springs from lying on the back onto the feet in one jump, for a fighter or somebody full of joy", ends="stand"), "leap": _word("air", 1.7, "leaps far forward, over a gap or over somebody who dives, slides or rolls", needs="up"), "hop_back": _word("defence", 1.05, "leaps back out of reach", needs="up", safe=.38), "flip_back": _word("air", 1.65, "backflip", needs="up"),
    "flip_front": _word("air", 1.6, "somersault forward", needs="up"), "cartwheel": _word("air", 1.65, "cartwheel", needs="up"), "roll": _word("defence", 1.5, "rolls forward over the shoulder", needs="up", safe=.45),
    "slide": _word("defence", 1.45, "slides forward over the ground, one leg stretched, and ends in a crouch", needs="up", ends="crouch", safe=.45), "dive": _word("air", 1.6, "throws themselves forward and lands on the belly", needs="up", ends="lie_front"),
    # to fight without a weapon
    "punch_jab": _word("attack", .75, "quick punch with the front hand", contact=.24, reach=.92, reaction="hit_light"), "punch_cross": _word("attack", .85, "straight punch", contact=.30, reach=.95, reaction="hit_light"),
    "punch_heavy": _word("attack", 1.2, "heavy punch with a wide wind-up", contact=.46, reach=.95, reaction="hit_heavy"), "uppercut": _word("attack", 1.2, "punch from below to the chin", contact=.42, reach=.80, reaction="knockdown", needs="up"),
    "kick_low": _word("attack", .9, "low kick to the leg", contact=.32, reach=1.0, reaction="hit_light"), "kick_high": _word("attack", 1.1, "high round kick to the head", contact=.42, reach=1.05, reaction="hit_heavy"),
    "kick_front": _word("attack", 1.2, "front kick to the chest", contact=.42, reach=1.05, reaction="hit_heavy", needs="up"), "kick_spin": _word("attack", 1.3, "spinning kick, throws the other one back", contact=.56, reach=1.15, reaction="thrown_back"),
    "kick_jump": _word("attack", 1.6, "flying kick", contact=.66, reach=1.10, reaction="thrown_back", needs="up"), "sweep": _word("attack", 1.5, "drops low, whirls round once and kicks the legs away. The turn is already part of it. Works from a crouch", contact=.72, reach=.92, reaction="swept", ends="crouch"),
    "push": _word("attack", 1.15, "pushes with both hands", contact=.36, reach=.72, reaction="stumble", needs="up", ends="stand"), "final_blow": _word("attack", 1.7, "the biggest punch, for the end of a fight", contact=.62, reach=.95, reaction="knockdown"),
    # to fight with a weapon in the hand
    "slash": _word("attack", 1.35, "wide cut from the side, at head, chest or legs", contact=.46, reach=1.45, reaction="hit_heavy", needs="up", armed=True), "chop": _word("attack", 1.4, "cut straight down from above", contact=.50, reach=1.40, reaction="knockdown", needs="up", armed=True),
    "rising_cut": _word("attack", 1.4, "cut upwards from below", contact=.46, reach=1.40, reaction="thrown_back", needs="up", armed=True), "thrust": _word("attack", 1.25, "stab with a long lunge", contact=.42, reach=1.60, reaction="hit_heavy", needs="up", armed=True),
    "spin_slash": _word("attack", 1.6, "whirls round once and cuts", contact=.72, reach=1.40, reaction="thrown_back", needs="up", armed=True), "aim": _word("whole", 1.3, "points the weapon at the partner and holds it there. To down: at somebody on the ground", needs="up", ends="guard", armed=True, stays=True),
    # to defend
    "duck": _word("defence", .95, "ducks under a blow and stays low", needs="up", ends="crouch", safe=.36), "dodge": _word("defence", .8, "dodges to the side", needs="up", safe=.24),
    "block": _word("defence", 1.0, "blocks with both arms", needs="up", safe=.20), "parry": _word("defence", 1.05, "stops a blade with the own weapon", needs="up", ends="guard", armed=True, safe=.18),
    # to be hit and to fall
    "stumble": _word("reaction", 1.35, "staggers back and stays on the feet"), "hit_light": _word("reaction", .7, "is hit, the head snaps back"), "hit_heavy": _word("reaction", 1.1, "is hit hard and doubles up"),
    "knockdown": _word("reaction", 1.3, "is knocked onto the back", ends="lie_back"), "thrown_back": _word("reaction", 1.0, "flies back and lands on the back", ends="lie_back"), "swept": _word("reaction", 1.2, "loses both feet and lands on the back", ends="lie_back"),
    "trip": _word("reaction", 1.4, "trips and falls forward onto the belly", needs="up", ends="lie_front"), "collapse": _word("reaction", 2.0, "sinks onto the knees and falls on the face", ends="lie_front"),
    "power_up": _word("whole", 1.1, "gathers strength with a roar, for heroes with powers and for creatures", needs="up"),
}
# What a body without hands can do, or on four legs. Everything else is played by the nearest of these.
ANIMAL = ("stay", "sniff", "look", "nod", "shake_head", "shiver", "cry", "listen", "walk", "run", "sneak", "stagger", "turn", "crouch", "sit", "lie_down", "curl_up", "rise", "jump", "leap", "hop_back", "roll", "celebrate", "hug", "admire", "eat", "drink", "shout",
          "bow", "punch_jab", "punch_cross", "punch_heavy", "kick_low", "kick_high", "kick_spin", "final_blow", "dodge", "duck", "block", "stumble", "hit_light", "hit_heavy", "knockdown", "thrown_back", "trip", "collapse", "power_up", "guard", "relax")
NEAREST = {"laugh": "celebrate", "clap": "celebrate", "wave": "celebrate", "fist_pump": "celebrate", "dance": "celebrate", "spin": "celebrate", "salute": "nod", "shrug": "shake_head", "sigh": "look", "gasp": "hop_back", "think": "listen", "facepalm": "shake_head", "heart": "nod",
           "shade_eyes": "look", "cross_arms": "stay", "hands_on_hips": "stay", "stretch": "bow", "pant": "stay", "point": "look", "beckon": "nod", "pray": "bow", "reach": "look", "wipe_tears": "cry", "pat": "hug", "hold_hands": "hug", "help_up": "hug", "give": "admire", "take": "admire",
           "pick_up": "admire", "put_down": "admire", "show": "look", "throw": "shake_head", "lose": "shake_head", "catch": "jump", "jump_catch": "jump", "play": "stay", "work": "admire", "hammer": "stay", "stir": "stay", "kick_ball": "kick_low", "overhead_kick": "jump", "bat": "kick_low", "crawl": "sneak", "back_off": "walk",
           "kneel": "sit", "sink_down": "lie_down", "spring_up": "jump", "flip_back": "hop_back", "flip_front": "leap", "cartwheel": "leap", "slide": "leap", "dive": "leap", "uppercut": "punch_heavy", "kick_front": "kick_high", "kick_jump": "final_blow", "sweep": "kick_low", "push": "punch_heavy",
           "slash": "punch_cross", "chop": "punch_heavy", "rising_cut": "kick_high", "thrust": "punch_heavy", "spin_slash": "kick_spin", "aim": "guard", "parry": "block", "swept": "knockdown", "wipe": "stay"}
FORCE = {"soft": "hit_light", "hard": "thrown_back", "angry": "knockdown"}  # a cut or a front kick in this manner


# Seconds until the moment that counts, for actions that hit nobody: the foot meets the ball, or somebody is highest in the air.
PEAK = {"overhead_kick": .66, "kick_ball": .44, "throw": .60, "bat": .52, "jump": .58, "jump_catch": .58, "leap": .62, "hop_back": .36, "flip_back": .72, "flip_front": .71, "cartwheel": .74, "dive": .62, "spring_up": .52}
SLOW = .36  # how fast the whole world goes on while a big moment is drawn out (`slow`)
FALLING = {"thrown_back": (.10, .52), "knockdown": (.16, .62), "swept": (.05, .36), "trip": (.10, .45), "collapse": (.35, .85)}  # seconds after a blow in which somebody hangs in the air

HEAD = ("look", "nod", "shake_head")  # only moves the head, so arms that are crossed stay crossed
KEEPS = ("reach", "aim", "cross_arms", "hands_on_hips", "cry", "shiver", "heart", "hug", "hold_hands")  # goes on in the next shot, too, until that body does something else


def apart(name):
    """Metres between two grown-ups when one of them has come near enough for this action."""
    word = ACTIONS.get(name, {})
    return word.get("reach") or word.get("close") or word.get("near")


def reaction(name, how=None):
    """What an attack does to somebody who does not get out of the way."""
    word = ACTIONS[name]
    if word["kind"] != "attack":
        return None
    if word.get("armed") or name == "kick_front":
        return FORCE.get((how or {}).get("manner"), word["reaction"])
    return word["reaction"]


def natural(name, posture="stand", to=None):
    """How long an action takes if nobody wants anything else."""
    return (PULLED if to == "partner" and posture in PULLED else RISE).get(posture, .95) if name == "rise" else HALFWAY.get((name, posture), ACTIONS[name]["seconds"])


def pace(name, how=None, posture="stand"):
    """How much longer an action takes than it naturally does."""
    word, how = ACTIONS[name], how or {}
    if word["kind"] in ("attack", "defence", "reaction") or name == "power_up":  # a blow keeps its force, whoever ducks has to be in time, and things fall as fast as they fall
        return 1.0
    if how.get("seconds") and word["kind"] != "travel" and not word.get("stays"):
        return max(.55, min(2.6, how["seconds"] / natural(name, posture, how.get("to"))))
    return PACE.get(how.get("manner"), 1.0)


def seconds(name, how=None, posture="stand"):
    """How long an action takes."""
    how, word = how or {}, ACTIONS[name]
    if how.get("seconds") and (word.get("stays") or name == "rise" or name in SPEED or name in ("stay", "laugh", "think", "wave", "clap", "pant")):  # these go on for as long as it takes
        return how["seconds"]
    if name in SPEED:
        if how.get("metres"):
            return round(max(.6, how["metres"] / (SPEED[name] * FASTER.get(how.get("manner"), 1.0)) + .45), 2)
        return ACTIONS[name]["seconds"]
    return natural(name, posture, how.get("to")) * pace(name, how, posture)


def ends(name, posture):
    """The posture after an action that began in this one."""
    after = ACTIONS[name].get("ends")
    if after == "up" or after is None and ACTIONS[name].get("needs") == "up" and posture in LOW:
        return "stand"
    if after is None and ACTIONS[name]["kind"] == "attack":
        return "guard"
    return after or posture


def check_how(name, how):
    """Plain sentences about everything that is wrong with the wishes for an action. An empty list means "fine"."""
    if not isinstance(how, dict):
        return [f"{name}: the wishes must be an object."]
    problems = [f"{name}: {key} is not a wish. Use {', '.join([*WISHES, *NUMBERS])}." for key in how if key not in WISHES and key not in NUMBERS]
    for key, values in WISHES.items():
        if key in how and (how[key] not in values or isinstance(how[key], bool) != (key in ("mirror", "moving", "slow", "loose"))):
            problems.append(f"{name}: {key} {how[key]!r} is not available. Use one of: {', '.join(map(str, values))}.")
    for key, (low, high) in NUMBERS.items():
        value = how.get(key)
        if key in how and (not isinstance(value, (int, float)) or isinstance(value, bool) or not low <= value <= high):
            problems.append(f"{name}: {key} must be {low} to {high}.")
    return problems


def drawn_out(name, how=None, hurt=None):
    """(begin, end) in seconds after the start of an action: the part that is seen in slow motion if the director wants it (`slow`). None if nothing in it is worth that.

    hurt: what a blow does to the other one, or None if it misses or is blocked. Whoever is thrown down is seen falling, otherwise it is the moment right before the blow."""
    if ACTIONS[name]["kind"] == "attack":
        contact = ACTIONS[name]["contact"]
        return tuple(contact + t for t in FALLING[hurt]) if hurt in FALLING else (contact - .17, contact - .01)
    if name not in PEAK:
        return None
    top = PEAK[name] * pace(name, how)
    return (top - .17, top + .16) if ACTIONS[name]["kind"] in ("air", "defence") else (top - .19, top - .01)  # a ball hangs in the air until the foot meets it


def quick(t, slow):
    """Turns film time into the time of the world, which goes on more slowly where a big moment is drawn out. slow: [(begin, end)] in the time of the world."""
    for begin, end in slow:
        if t <= begin:
            break
        long = (end - begin) / SLOW
        if t < begin + long:
            return begin + (t - begin) * SLOW
        t -= long - (end - begin)
    return t


def drawn(t, slow):
    """The film time at which the world has reached second t."""
    return t + sum((min(t, end) - begin) * (1 / SLOW - 1) for begin, end in slow if t > begin)


def about(name):
    """The entry that the catalogue would have for this word."""
    word = ACTIONS[name]
    kind = {"acting": "gesture", "whole": "gesture", "together": "gesture", "object": "gesture", "posture": "stance", "air": "travel"}.get(word["kind"], word["kind"])
    return {"label": name.replace("_", " ").capitalize(), "kind": kind, "seconds": word["seconds"], "contact": word.get("contact"), "reaction": word.get("reaction"), "partner": word["kind"] == "together"}
