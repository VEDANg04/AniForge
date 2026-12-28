"""The actions that a director can ask for, as poses made by hand and checked by eye. Plain Python, no Blender in here.

shared/motion.py is the list of words and wishes that a script may use. Here every word gets its movement. A model never says where an arm
or a leg goes: it says "duck", "slash" or "kneel", in which order, how, and where to. The poses are those of moves.py.

An acting action, such as laughing, only moves the upper body, so it works while somebody stands, kneels, sits or lies. All other actions
move the whole body, begin in the posture in which the body is, and say in which posture they end.
"""

import math

import motion
import moves
from moves import GUARD, HURT, LIBRARY, POSTURES, REST, ease, pose

# --- postures: in what somebody stays until the next action ---

CROUCH = pose(hips=(0, -.07, -.40), lean=30, nod=0, lh=(.02, .42, -.56), rh=(.06, .36, -.62), lf=(.15, .20, 0), rf=(.17, -.16, 0), rt=30, ly=8, ry=10)
KNEEL = pose(hips=(0, -.03, -.455), lean=7, nod=4, lh=(.02, .52, -.60), rh=(.13, .16, -.90), lf=(.12, .38, 0), rf=(.12, -.44, 0), rt=66)
KNEES = pose(hips=(0, -.22, -.66), lean=5, nod=6, lh=(-.04, .44, -.72), rh=(-.04, .44, -.72), lf=(.10, -.50, -.03), rf=(.10, -.50, -.03), lt=88, rt=88)
SIT = pose(hips=(0, 0, -.84), lean=12, nod=2, lh=(.10, .48, -.66), rh=(.10, .48, -.66), lf=(-.08, .36, -.02), rf=(-.05, .50, -.03), lk=(1.25, .45, .30), rk=(1.25, .45, .30), lt=34, rt=30, ly=40, ry=40)
LONG_SIT = pose(hips=(0, 0, -.84), lean=-14, nod=2, lh=(.30, -.40, -.80), rh=(.30, -.44, -.80), lf=(.14, .74, 0), rf=(.15, .62, 0), lk=(.22, .5, 1), rk=(.22, .5, 1), lt=-12, rt=0)
ON_BACK = pose(pitch=-88, up=-.79, lean=-2, nod=8, lh=(.40, .02, -.84), rh=(.62, .04, -.62), lf=(.12, .0, .02), rf=(.17, .02, .30), rk=(.25, 1, .15), lt=22, rt=0)
ON_FRONT = pose(pitch=88, up=-.79, lean=2, nod=-14, look=58, lh=(.52, .10, .40), rh=(.60, .08, .10), lf=(.13, .0, .0), rf=(.22, .02, .16), rk=(.9, .5, 0), lt=60, rt=55)
CURLED = pose(pitch=-88, roll=-84, up=-.76, lean=40, nod=40, lh=(-.16, .46, .06), rh=(-.10, .50, -.10), lf=(.06, .44, .38), rf=(.04, .50, .42), lk=(.0, 1, .1), rk=(.0, 1, .1), lt=36, rt=36)
FOURS = pose(pitch=76, up=-.42, lean=2, nod=-44, lh=(.12, .95, -.10), rh=(.12, .95, -.14), lf=(.12, .42, .52), rf=(.12, .36, .52), lt=70, rt=70)
# With a long weapon in the right hand: the right foot is in front, the point looks at the other one's throat.
ARMED = pose(hips=(0, .02, -.12), hip_yaw=20, twist=12, lean=8, nod=4, rh=(-.10, .50, -.46), lh=(-.18, .36, -.52), blade=(-.06, .80, .52), lf=(.15, -.30, 0), rf=(.11, .32, 0), lt=20, ly=12)
POSTURES.update(crouch=CROUCH, kneel=KNEEL, knees=KNEES, sit=SIT, long_sit=LONG_SIT, lie_back=ON_BACK, lie_front=ON_FRONT, curl=CURLED, fours=FOURS, armed=ARMED)
DOWN = ("lie_back", "lie_front", "curl")
LOW = {"stand": 0, "guard": 0, "armed": 0, "crouch": 0, "kneel": .2, "knees": 1, "sit": 1, "long_sit": 1, "fours": 1, "lie_back": 1, "lie_front": 1, "curl": 1}  # how much of the body rests on the ground


def base(posture, armed=None):
    return POSTURES["armed" if posture == "guard" and weapon(armed) else posture]


def weapon(armed):
    """armed: "one" or "two" for a weapon, "full" if the right hand holds something else, None if it is free."""
    return armed in ("one", "two")


def lowness(part, act, local):
    """How much of the body has to rest on the ground at this moment: 0 for somebody who stands, 1 for somebody who sits or lies."""
    if act is None:
        return LOW.get(part.posture, 0)
    entry = act["entry"]
    before, after = LOW.get(act["from"], 0), LOW.get(part._ends(act), 0)
    if not entry.get("library"):
        return after if entry.get("stay") and local > entry["seconds"] else 0
    if before == after:
        return before
    a, b = entry.get("sinks", (.45, 1.0) if after > before else (0.0, .4))
    return before + (after - before) * ease((local / entry["seconds"] - a) / (b - a))


def flies(entry, local):
    return any(start < local < end for _, start, end, *_ in entry.get("flights", ()))


# --- how a movement is written down ---

_ANGLES = ("lean", "twist", "bend", "nod", "look", "tilt", "hip_yaw", "hip_roll", "shrug")


def layer(under, **change):
    """A pose for the upper body on top of a posture: angles and hips are added, hands are where they are."""
    out = dict(under)
    for name, value in change.items():
        if name in _ANGLES:
            out[name] = under[name] + value
        elif name == "hips":
            out[name] = tuple(a + b for a, b in zip(under[name], value))
        else:
            out[name] = value
    return out


def mirror(one):
    """The same pose with left and right exchanged."""
    out = dict(one)
    for a, b in (("lh", "rh"), ("lf", "rf"), ("lt", "rt"), ("lk", "rk"), ("ly", "ry")):
        out[a], out[b] = one[b], one[a]
    for name in ("turn", "side", "hip_yaw", "twist", "bend", "look", "tilt", "hip_roll", "roll", "tip"):
        out[name] = -one[name]
    out["hips"] = (-one["hips"][0], *one["hips"][1:])
    return out


def action(name, **told):
    """Registers the function below as the movement for this word. told: what the engine needs to know, see `entry`."""
    def keep(make):
        LIBRARY[name] = lambda how, posture, armed: entry(make, how, posture, armed, told, name)
        return make
    return keep


# Where a hand is that the director asks for: roughly, for the elbow. The hand itself then goes to the exact place on the body.
SPOTS = {"up": (.06, .10, .98), "forward": (-.04, .99, .06), "out": (.96, .15, .04), "behind_head": (.26, -.10, .40), "hip": (.12, .02, -.60), "heart": (-.24, .36, -.24), "belly": (-.26, .36, -.50), "mouth": (-.22, .40, .02), "chin": (-.20, .40, -.04),
         "eyes": (-.20, .42, .06), "forehead": (.12, .36, .34), "ear": (.20, .20, .28)}
FREE = ("up", "forward", "out", "behind_head")


def entry(make, how, posture, armed, told, name):
    """make(how, start, armed) returns the poses as [(second, pose)], starting with the posture, and may return more facts in a dictionary."""
    under, flip = base(posture, armed), bool(how.get("mirror"))
    keys, more = make(how, mirror(under) if flip else under, armed), {}
    if isinstance(keys, tuple):
        keys, more = keys
    if flip:
        keys = [(t, mirror(one)) for t, one in keys]
        if "places" in more:
            more["places"] = [(t, b, a) for t, a, b in more["places"]]
    out = {"library": True, "own": True, "seconds": keys[-1][0], **{k: v for k, v in told.items() if v is not None}, **more, "keys": keys}
    wanted = {hand: how.get(f"{side}_hand") for hand, side in (("lh", "left"), ("rh", "right"))}
    if any(wanted.values()) and "contact" not in out and not out.get("face"):
        out["keys"] = keys = [(t, {**one, **{hand: SPOTS[place] for hand, place in wanted.items() if place}} if t > .15 else one) for t, one in keys]
        held = [None if place is None or place in FREE else place for place in wanted.values()]
        places = {t: rest for t, *rest in out.get("places", ())}
        asked = [place is not None for place in wanted.values()]
        out["places"] = [(t, *[(held[i] if asked[i] else places.get(t, (None, None))[i]) if t > .15 else None for i in (0, 1)]) for t, _ in keys]
    if how.get("moving") and out.get("stay"):  # the shot before has shown how it began, so the body is in the middle of it
        t0 = .8 if out.get("exact") else keys[-1][0]
        settled = [(t - t0, one) for t, one in keys if t >= t0 - 1e-6]
        out["keys"] = keys = settled if len(settled) > 1 else [(0, settled[0][1]), (1.0, settled[0][1])]
        if out.get("places"):
            held = out["places"][-1][1:]
            out["places"] = [(0, *held), (keys[-1][0], *held)]
        for fact in ("snaps", "contact", "flights"):
            out.pop(fact, None)
        out["seconds"] = keys[-1][0]
    pace = 1.0 if out.get("exact") and how.get("seconds") or how.get("moving") else motion.pace(name, how, posture)
    if pace != 1.0:
        out["keys"] = keys = [(round(t * pace, 4), one) for t, one in keys]
        for fact in ("seconds", "contact", "takes", "release", "lands"):
            if out.get(fact) is not None:
                out[fact] = out[fact] * pace
        if "snaps" in out:
            out["snaps"] = tuple(round(t * pace, 4) for t in out["snaps"])
        if "flights" in out:
            out["flights"] = [(a * pace, b * pace, c * pace, d * pace, *rest) for a, b, c, d, *rest in out["flights"]]
        if "places" in out:
            out["places"] = [(t * pace, *rest) for t, *rest in out["places"]]
    out["seconds"] = keys[-1][0]
    if "ends" not in out or out["ends"] == "same":
        out["ends"] = posture
    if out["ends"] == "up":
        out["ends"] = "guard" if posture == "guard" else "stand"
    return out


def hand(how, armed, start, spot, other=None, place=None):
    """What one hand does: the right one, unless it holds a weapon or the director wants the left one. Returns pose changes and the places for `places`."""
    left = how.get("side") == "left" or bool(armed) and how.get("side") != "right"
    change = {"lh" if left else "rh": spot}
    if other is not None and not armed:
        change["rh" if left else "lh"] = other
    return change, ((place, None) if left else (None, place))


def heaves(first, last, every, low, high):
    """Poses that go back and forth between two others."""
    count = max(1, round((last - first) / every))
    return [(round(first + (last - first) * n / count, 4), (low, high)[n % 2]) for n in range(count + 1)]


# --- acting: the upper body, in any posture ---

@action("stay", calm=True)
def _stay(how, s, armed):
    long = how.get("seconds") or 1.5
    return [(0, s), (long * .5, layer(s, lean=1)), (long, s)], {"exact": True}


@action("look", calm=True)
def _look(how, s, armed):
    long = how.get("seconds") or 1.4
    turn = {"left": 10, "right": -10}.get(how.get("to"), 0)
    return [(0, s), (min(.4, long * .3), layer(s, twist=turn, lean=-3 if how.get("to") == "up" else 2)), (long, layer(s, twist=turn * .8, lean=-2 if how.get("to") == "up" else 1))], {"exact": True, "stay": True}


@action("nod")
def _nod(how, s, armed):
    return [(0, s), (.16, layer(s, nod=-5)), (.38, layer(s, nod=18, lean=3)), (.58, layer(s, nod=-1)), (.78, layer(s, nod=12, lean=2)), (1.05, s)]


@action("shake_head")
def _shake_head(how, s, armed):
    return [(0, s), (.18, layer(s, look=22, nod=4)), (.42, layer(s, look=-24, nod=5, twist=-3)), (.66, layer(s, look=20, nod=4, twist=2)), (.88, layer(s, look=-13, nod=2)), (1.15, s)]


@action("shrug")
def _shrug(how, s, armed):
    free = {} if armed else {"rh": (.44, .36, -.46)}
    up = layer(s, shrug=1.3, tilt=10, lean=-5, nod=-3, lh=(.44, .36, -.46), **free)
    return [(0, s), (.14, layer(s, shrug=-.3, lean=2)), (.38, up), (.85, layer(up, tilt=2)), (1.25, s)], {"places": [(0, None, None), (.38, "palm_up", None if armed else "palm_up"), (.85, "palm_up", None if armed else "palm_up"), (1.25, None, None)]}


@action("sigh", gaze=0, mood=("low_brows_eyes_down", .5))
def _sigh(how, s, armed):
    return [(0, s), (.60, layer(s, lean=-6, nod=-9, shrug=.9)), (1.15, layer(s, lean=9, nod=17, shrug=-.7, hips=(0, 0, -.012))), (1.65, layer(s, lean=8, nod=15, shrug=-.6, hips=(0, 0, -.012))), (2.1, s)]


@action("laugh", mood=("smile_soft_eyes", 1.0), mouth="laugh")
def _laugh(how, s, armed):
    long = how.get("seconds") or 2.0
    change, place = hand(how, armed, s, (-.26, .36, -.50), place="belly")
    back, down = layer(s, lean=-10, nod=-15, shrug=.9, tilt=4, **change), layer(s, lean=-5, nod=-6, shrug=.1, tilt=3, hips=(0, 0, -.012), **change)
    keys = [(0, s), (.24, back), *heaves(.42, long - .5, .17, down, back)]
    if abs(s["pitch"]) > 45:  # who lies there throws the head back, and the belly shakes
        back, down = layer(s, lean=-6, nod=-20, shrug=.6, tilt=5, **change), layer(s, lean=5, nod=-8, shrug=.1, tilt=-3, **change)
        keys = [(0, s), (.24, back), *heaves(.42, long - .5, .17, down, back)]
    elif how.get("manner") in ("hard", "happy", "fast"):  # it bends them over
        half = len(keys) // 2 + 1
        keys = keys[:half] + [(t, layer(one, lean=30, nod=22)) for t, one in keys[half:]]
    return keys + [(long, s)], {"exact": True, "places": [(0, None, None), (.35, *place), (long - .4, *place), (long, None, None)]}


@action("cry", gaze=0, mood=("low_brows_eyes_down", 1.0), stay=True)
def _cry(how, s, armed):
    long = how.get("seconds") or 2.4
    free = {} if armed else {"rh": (-.20, .42, .06)}
    down, up = (layer(s, lean=lean, nod=nod, shrug=shrug, hips=(0, 0, -.02), lh=(-.20, .42, .06), **free) for lean, nod, shrug in ((15, 27, .2), (11, 22, 1.0)))
    return [(0, s), (.55, down), *heaves(.80, long, .34, up, down)], {"exact": True, "places": [(0, None, None), (.5, "eyes", None if armed else "eyes"), (long, "eyes", None if armed else "eyes")]}


@action("gasp", mood=("wide_eyes", 1.0), mouth="open", begin=.12)
def _gasp(how, s, armed):
    free = {} if armed else {"rh": (-.22, .40, .06)}
    shock = layer(s, lean=-10, nod=-5, shrug=1.0, hips=(0, -.07, -.03), lh=(-.22, .40, .02), **free)
    return [(0, s), (.20, shock), (.34, layer(shock, lean=2)), (1.15, layer(shock, lean=4, shrug=-.5)), (1.6, s)], {"places": [(0, None, None), (.22, "mouth", None if armed else "mouth"), (1.2, "mouth", None if armed else "mouth"), (1.6, None, None)]}


@action("shout", mood=("wide_mouth_hard_brows", 1.0), mouth="open", tremble=.004)
def _shout(how, s, armed):
    free = {} if armed else {"rh": (.40, -.32, -.72)}
    out = layer(s, lean=16, nod=-9, shrug=.4, hips=(0, .06, -.03), lh=(.40, -.32, -.72), **free)
    return [(0, s), (.32, layer(s, lean=-9, nod=-4, shrug=.8, hips=(0, -.03, 0))), (.46, out), (1.10, layer(out, lean=2)), (1.6, s)], {"snaps": (.46,)}


@action("shiver", gaze=0, mood=("low_brows_eyes_down", .8), stay=True, tremble=.007)
def _shiver(how, s, armed):
    long = how.get("seconds") or 2.0
    free = {} if armed else {"rh": (-.46, .40, -.30)}
    cold = layer(s, lean=11, nod=13, shrug=1.2, hips=(0, 0, -.035), lh=(-.46, .40, -.22), **free)
    return [(0, s), (.5, cold), *heaves(.8, long, .42, layer(cold, shrug=-.3, twist=3), layer(cold, twist=-3))], {"exact": True, "places": [(0, None, None), (.5, "other_arm", None if armed else "other_arm_low"), (long, "other_arm", None if armed else "other_arm_low")]}


@action("think", mood=("narrow_eyes_small_mouth", .8))
def _think(how, s, armed):
    long = how.get("seconds") or 2.2
    change, place = hand(how, armed, s, (-.20, .40, -.04), (-.44, .40, -.40), "chin")
    deep = layer(s, lean=3, nod=11, tilt=9, **change)
    return [(0, s), (.45, deep), (long * .6, layer(deep, tilt=-5, look=9)), (long - .4, layer(deep, tilt=-3, look=6)), (long, s)], {"exact": True, "places": [(0, None, None), (.45, *place), (long - .4, *place), (long, None, None)]}


@action("point", fingers="point")
def _point(how, s, armed):
    to = how.get("to")
    spot, lean, nod = {"up": ((.02, .58, .80), -4, -20), "down": ((.0, .80, -.55), 12, 16)}.get(to, ((-.05, .985, .05), 6, 0))
    sign = -1 if how.get("side") == "left" or armed else 1
    ready, _ = hand(how, armed, s, (.12, .22, -.24))
    out, _ = hand(how, armed, s, spot)
    far = layer(s, twist=15 * sign, lean=lean, nod=nod, hips=(0, .05, -.015), **out)
    return [(0, s), (.17, layer(s, twist=-10 * sign, lean=-2, **ready)), (.36, far), (.46, layer(far, twist=2 * sign)), (1.15, far), (1.55, s)], {"snaps": (.36,)}


@action("wave", mood=("smile_soft_eyes", .9), fingers="open")
def _wave(how, s, armed):
    high = how.get("manner") in ("happy", "hard", "fast")
    a, b = ((.16, .10, .92), (.52, .06, .78)) if high else ((.10, .30, .52), (.42, .26, .42))
    (one, _), (two, _) = hand(how, armed, s, a), hand(how, armed, s, b)
    inner, outer = layer(s, tilt=-5, lean=-2, **one), layer(s, tilt=6, lean=-2, **two)
    long = how.get("seconds") or 1.9
    return [(0, s), (.36, outer), *heaves(.58, long - .42, .20, inner, outer), (long, s)], {"exact": True}


@action("beckon", fingers="open")
def _beckon(how, s, armed):
    (one, place), (two, _) = hand(how, armed, s, (.06, .72, -.14), place="palm_up"), hand(how, armed, s, (.08, .42, .10), place="palm_up")
    out, back = layer(s, lean=4, nod=2, **one), layer(s, lean=0, nod=-4, **two)
    return [(0, s), (.32, out), (.55, back), (.78, out), (1.01, back), (1.45, s)], {"places": [(0, None, None), (.32, *place), (1.01, *place), (1.45, None, None)]}


@action("clap", mood=("smile_soft_eyes", .9), fingers="open")
def _clap(how, s, armed):
    long = how.get("seconds") or 1.8
    apart, shut = (layer(s, lean=2, nod=-2, shrug=.2, lh=(x, .60, -.22), rh=(x, .60, -.22)) for x in (.12, -.24))
    keys = [(0, s), (.30, apart), *heaves(.42, long - .4, .13, shut, apart), (long, s)]
    return keys, {"exact": True, "snaps": tuple(t for t, one in keys if one is shut)}


@action("pray", gaze=0, mood=("low_brows_eyes_down", .3))
def _pray(how, s, armed):
    free = {} if armed else {"rh": (-.24, .52, -.22)}
    palms, low = (layer(s, lean=lean, nod=nod, lh=(-.24, .52, -.22), **free) for lean, nod in ((2, 2), (15, 24)))
    place = ("other_hand", None if armed else "other_hand")
    return [(0, s), (.50, palms), (1.05, low), (1.45, low), (1.85, palms), (2.3, s)], {"places": [(0, None, None), (.50, *place), (1.85, *place), (2.3, None, None)]}


@action("salute", fingers="open")
def _salute(how, s, armed):
    change, place = hand(how, armed, s, (.14, .34, .34), place="forehead")
    up = layer(s, lean=-4, nod=-3, **change)
    return [(0, s), (.30, up), (1.05, up), (1.4, s)], {"snaps": (.30,), "places": [(0, None, None), (.30, *place), (1.05, *place), (1.35, None, None)]}


@action("fist_pump", mood=("smile_soft_eyes", 1.0), fingers="fist")
def _fist_pump(how, s, armed):
    (one, _), (two, _) = hand(how, armed, s, (.20, .34, .46)), hand(how, armed, s, (.14, .30, -.38))
    up, down = layer(s, lean=-6, nod=-10, hips=(0, 0, .0), **one), layer(s, lean=13, nod=4, twist=-12, hips=(0, 0, -.08), **two)
    return [(0, s), (.22, up), (.36, down), (.52, layer(down, lean=-5, hips=(0, 0, .03))), (.66, down), (.95, layer(down, lean=-4, hips=(0, 0, .02))), (1.4, s)], {"snaps": (.36, .66)}


@action("facepalm", gaze=0, mood=("low_brows_eyes_down", .7), fingers="open")
def _facepalm(how, s, armed):
    change, place = hand(how, armed, s, (-.22, .40, .16), place="eyes")
    down = layer(s, lean=6, nod=24, **change)
    return [(0, s), (.18, layer(s, nod=-4)), (.36, down), (.70, layer(down, look=6)), (1.0, layer(down, look=-6)), (1.3, down), (1.75, s)], {"snaps": (.36,), "places": [(0, None, None), (.36, *place), (1.3, *place), (1.75, None, None)]}


@action("cross_arms", stay=True)
def _cross_arms(how, s, armed):
    folded = layer(s, lean=-4, nod=-1, lh=(-.42, .42, -.36), rh=(-.42, .46, -.30))
    return [(0, s), (.30, layer(s, lh=(-.10, .56, -.44), rh=(.0, .50, -.40))), (.70, folded), (1.2, layer(folded, tilt=3))], {"places": [(0, None, None), (.30, None, None), (.66, "other_elbow", "other_arm"), (1.2, "other_elbow", "other_arm")]}


@action("hands_on_hips", stay=True, fingers="open")
def _hands_on_hips(how, s, armed):
    free = {} if armed else {"rh": (.12, .02, -.60)}
    proud = layer(s, lean=-5, nod=-4, lh=(.12, .02, -.60), **free)
    if s["hips"][2] > -.2 and not armed:
        proud.update(lf=(.19, .04, 0), rf=(.19, -.03, 0), ly=10, ry=10)
    return [(0, s), (.42, proud), (1.2, layer(proud, tilt=3))], {"places": [(0, None, None), (.42, "hip", None if armed else "hip"), (1.2, "hip", None if armed else "hip")]}


@action("heart", gaze=0, stay=True, mood=("smile_soft_eyes", .5), fingers="open")
def _heart(how, s, armed):
    change, place = hand(how, armed, s, (-.24, .36, -.24), place="heart")
    felt = layer(s, lean=4, nod=11, tilt=5, shrug=.2, **change)
    return [(0, s), (.45, felt), (1.5, layer(felt, nod=2))], {"places": [(0, None, None), (.45, *place), (1.5, *place)]}


@action("wipe_tears", gaze=0, mood=("low_brows_eyes_down", .7))
def _wipe_tears(how, s, armed):
    change, place = hand(how, armed, s, (-.18, .40, .16), place="eye")
    wipe = layer(s, lean=5, nod=15, shrug=.3, **change)
    side = (place[0] and "cheek", place[1] and "cheek")
    return [(0, s), (.40, wipe), (1.3, layer(wipe, nod=-4)), (1.75, s)], {"places": [(0, None, None), (.40, *place), (.68, *side), (.92, *place), (1.22, *side), (1.7, None, None)]}


@action("listen", gaze=0, mood=("narrow_eyes_small_mouth", .6), fingers="open")
def _listen(how, s, armed):
    change, place = hand(how, armed, s, (.20, .20, .28), place="ear")
    lean = layer(s, lean=9, twist=16, tilt=-9, nod=4, look=-26, **change)
    return [(0, s), (.42, lean), (1.45, layer(lean, tilt=-2)), (1.9, s)], {"places": [(0, None, None), (.42, *place), (1.45, *place), (1.9, None, None)]}


@action("sniff", gaze=0)
def _sniff(how, s, armed):
    near = layer(s, lean=20, nod=8, shrug=.2, hips=(0, .05, -.03))
    return [(0, s), (.45, near), (.70, layer(near, nod=-6, shrug=.5)), (.95, near), (1.20, layer(near, nod=-6, shrug=.5)), (1.45, near), (1.9, s)]


@action("shade_eyes", gaze=0, mood=("narrow_eyes_small_mouth", .6), fingers="open")
def _shade_eyes(how, s, armed):
    change, place = hand(how, armed, s, (.10, .38, .34), place="forehead")
    far = layer(s, lean=6, nod=-3, **change)
    return [(0, s), (.42, layer(far, look=16)), (1.6, layer(far, look=-18)), (2.0, layer(far, look=-16)), (2.4, s)], {"places": [(0, None, None), (.42, *place), (2.0, *place), (2.4, None, None)]}


@action("stretch", gaze=0, needs="up")
def _stretch(how, s, armed):
    high = layer(s, lean=-13, nod=-20, shrug=.8, lh=(.05, -.06, .99), rh=(.05, -.02, .99), hips=(0, .05, .0), lt=20, rt=20)
    return [(0, s), (.30, layer(s, lean=5, hips=(0, 0, -.05))), (.85, high), (1.25, layer(high, bend=9)), (1.65, layer(high, bend=-9)), (2.4, s)]


@action("reach", stay=True, fingers="open")
def _reach(how, s, armed):
    left = how.get("side") == "left" or bool(armed)
    up, down = how.get("to") == "up", how.get("to") == "down"
    spot = (.02, .34, .94) if up else (.02, .80, -.62) if down else (-.05, 1.0, .06)
    change, _ = hand(how, armed, s, spot, (.30, -.24, -.70))
    far = layer(s, lean=-3 if up else 40 if down else 19, nod=-26 if up else 14 if down else -2, twist=(-15 if left else 15), **change)
    if s["hips"][2] > -.25:  # who stands goes along with the whole body
        far.update(hips=(0, .13, -.05) if not up else (0, .05, 0), lf=(.12, .38, 0) if not up else s["lf"], rf=(.13, -.32, 0) if not up else s["rf"], rt=34, lt=18 if up else 0)
    return [(0, s), (.22, layer(s, lean=-3, twist=8 if left else -8)), (.75, far), (1.5, layer(far, lean=2))]


@action("bow", gaze=0, needs="up", mood=("low_brows_eyes_down", .3))
def _bow(how, s, armed):
    free = {} if armed else {"rh": (.02, .30, -.90)}
    low = layer(s, lean=64, nod=62, hips=(0, -.17, -.05), lh=(.02, .30, -.90), **free)
    return [(0, s), (.75, low), (1.25, layer(low, lean=2)), (2.0, s)]


# --- with the whole body, on the spot ---

@action("pant", gaze=0, needs="up", mood=("low_brows_eyes_down", .7), mouth="pant", hard=True)
def _pant(how, s, armed):
    long = how.get("seconds") or 2.4
    down, up = (pose(hips=(0, -.20, -.17), lean=lean, nod=nod, shrug=shrug, lh=(.0, .40, -.74), rh=(.0, .40, -.74), lf=(.18, .05, 0), rf=(.18, -.05, 0), ly=10, ry=10) for lean, nod, shrug in ((55, 34, -.2), (48, 24, .9)))
    return [(0, s), (.50, down), *heaves(.85, long - .6, .36, up, down), (long, s)], {"exact": True, "places": [(0, None, None), (.5, "knee", "knee"), (long - .6, "knee", "knee"), (long, None, None)]}


@action("celebrate", gaze=0, needs="up", mood=("smile_soft_eyes", 1.0), mouth="laugh", ends="up")
def _celebrate(how, s, armed):
    s = POSTURES["stand"] if s is GUARD else s
    up = pose(lean=-8, nod=-16, lh=(.34, .12, .92), rh=(.34, .12, .92), lf=(.16, .03, 0), rf=(.16, -.05, 0), shrug=.4)
    low = pose(hips=(0, -.03, -.22), lean=22, nod=6, lh=(.22, -.30, -.76), rh=(.22, -.30, -.76), lf=(.15, .05, 0), rf=(.15, -.06, 0))
    air = pose(up, up=.24, lf=(.15, -.16, .20), rf=(.15, -.28, .26), lt=45, rt=45)
    return [(0, s), (.24, low), (.40, pose(up, lt=40, rt=40)), (.56, air), (.72, pose(up, lt=16, rt=16)), (.86, pose(up, hips=(0, 0, -.14), lean=6)), (1.10, up), (1.36, pose(up, bend=8, hips=(.03, 0, -.03))), (1.62, pose(up, bend=-8, hips=(-.03, 0, -.03))), (2.1, POSTURES["stand"])], \
        {"flights": [(.40, .40, .72, .72, 0, 0, .22)]}


@action("dance", gaze=0, needs="up", mood=("smile_soft_eyes", .9), loop=True, ends="up")
def _dance(how, s, armed):
    a = pose(hips=(-.060, 0, -.07), hip_roll=8, bend=10, twist=-16, look=12, tilt=-6, lh=(.42, .28, .62), rh=(.36, .30, -.42), lf=(.20, .10, 0), rf=(.12, -.04, 0), lt=0, rt=0)
    b = pose(hips=(0, .02, -.015), lean=2, lh=(.10, .52, .16), rh=(.10, .52, .10), lf=(.12, .06, .06), rf=(.12, -.04, 0), lt=26, rt=14)
    c, d = mirror(a), mirror(b)
    e = pose(hips=(0, .06, -.12), lean=-6, nod=-8, shrug=.3, lh=(.50, .10, .78), rh=(.50, .10, .78), lf=(.17, .12, 0), rf=(.16, -.16, 0), rt=30)
    f = pose(hips=(0, -.05, -.16), lean=20, nod=10, lh=(.30, .46, -.52), rh=(.30, .46, -.52), lf=(.17, .12, 0), rf=(.16, -.16, 0), rt=30)
    return [(0, a), (.25, b), (.50, c), (.75, d), (1.0, a), (1.25, b), (1.50, e), (1.75, f), (2.0, e), (2.25, d), (2.5, a)]


@action("spin", gaze=0, needs="up", mood=("smile_soft_eyes", .7), ends="up")
def _spin(how, s, armed):
    e = POSTURES["stand"]
    return [(0, s), (.28, pose(hips=(0, 0, -.12), hip_yaw=14, twist=26, lean=6, lh=(.60, .30, -.20), rh=(-.30, .55, -.20), lf=(.10, .08, 0), rf=(.16, -.12, 0), rt=20)),
            (.46, pose(turn=-80, hips=(0, 0, .0), twist=-18, lean=-2, look=30, lh=(.72, .30, .10), rh=(.80, .10, .08), lf=(.03, .02, 0), lt=34, rf=(.10, .10, .34), rk=(.6, 1, .3), rt=34)),
            (.66, pose(turn=-215, hips=(0, 0, .01), twist=-10, lean=-2, look=-24, lh=(-.10, .56, -.10), rh=(-.10, .56, -.14), lf=(.02, .02, 0), lt=38, rf=(.08, .06, .40), rk=(.6, 1, .3), rt=38)),
            (.86, pose(turn=-330, hips=(0, 0, -.02), twist=6, lean=0, lh=(.74, .24, .02), rh=(.74, .24, .02), lf=(.05, .02, 0), lt=26, rf=(.14, -.06, .12), rt=30)),
            (1.04, pose(turn=-360, hips=(0, 0, -.09), lean=7, lh=(.60, .30, -.20), rh=(.60, .26, -.24), lf=(.11, .06, 0), rf=(.15, -.12, 0), rt=14)), (1.5, {**e, "turn": -360})]


# --- with somebody else ---

def touch(keys, contact):
    """The way to the other one is part of the movement: 0 at the start, all of it at the touch."""
    out = []
    for t, one, done in keys:
        out.append((t, {**one, "step": done}))
    return out


@action("hug", close=.27, contact=.85, touch=True, stay=True, mood=("smile_soft_eyes", .6), fingers="open", partner=True)
def _hug(how, s, armed):
    e = POSTURES["stand"]
    wide = pose(e, lean=7, nod=-2, lh=(.42, .66, .04), rh=(.36, .68, -.24), lf=(.12, .22, 0), rf=(.13, -.20, 0), rt=20)
    held = pose(e, lean=8, nod=14, tilt=13, look=-24, shrug=.5, hips=(0, .03, -.03), lh=(-.34, .62, .02), rh=(-.36, .60, -.34), lf=(.12, .10, 0), rf=(.13, -.14, 0), rt=16)
    keys = [(0, s, 0), (.42, wide, .45), (.85, held, 1), (1.3, pose(held, lean=10, nod=18, hips=(.012, .03, -.035)), 1), (2.2, pose(held, lean=9, nod=17, hips=(-.012, .03, -.03)), 1)]
    return touch(keys, .85), {"places": [(0, None, None), (.42, None, None), (.85, "partner_back", "partner_waist"), (2.2, "partner_back", "partner_waist")]}


@action("pat", close=.58, contact=.55, touch=True, ends="same", mood=("smile_soft_eyes", .7), fingers="open", partner=True)
def _pat(how, s, armed):
    place = {"legs": "partner_back", "chest": "partner_shoulder"}.get(how.get("at"), "partner_head")
    small = how.get("to") == "down"  # an animal or a child that is much lower
    up, on = (layer(s, lean=lean, nod=12 + 14 * small, twist=8, rh=(.0, .84 - .06 * small, high - .84 * small)) for lean, high in ((11, .42), (13, .30)))
    if s["hips"][2] > -.2:
        up, on = ({**one, "lf": (.12, .30, 0), "rf": (.13, -.24, 0), "rt": 24} for one in (up, on))
    return touch([(0, s, 0), (.35, up, .8), (.55, on, 1), (.70, up, 1), (.88, on, 1), (1.03, up, 1), (1.21, on, 1), (1.45, on, 1), (2.0, s, .7)], .55), \
        {"places": [(0, None, None), (.35, None, None), (.55, None, place), (.70, None, None), (.88, None, place), (1.03, None, None), (1.21, None, place), (1.45, None, place), (1.8, None, None)]}


@action("hold_hands", close=.66, contact=.6, touch=True, stay=True, mood=("smile_soft_eyes", .5), fingers="open", partner=True)
def _hold_hands(how, s, armed):
    out = layer(s, lean=5, nod=7, tilt=4, rh=(-.02, .74, -.44), lh=(-.02, .74, -.44))
    return touch([(0, s, 0), (.60, out, 1), (1.6, layer(out, nod=-3), 1)], .6), {"places": [(0, None, None), (.60, "partner_hand", "partner_hand"), (1.6, "partner_hand", "partner_hand")]}


@action("help_up", close=.80, contact=.75, touch=True, ends="up", needs="up", mood=("smile_soft_eyes", .5), partner=True, exact=True)
def _help_up(how, s, armed):
    """The hand is held until the other one stands, however long that takes."""
    e, long = POSTURES["stand"], max(2.0, how.get("seconds") or 2.3)
    down = pose(e, lean=44, nod=26, hips=(0, -.10, -.20), rh=(-.02, .84, -.52), lh=(.10, .20, -.80), lf=(.13, .30, 0), rf=(.14, -.30, 0), rt=22)
    back = pose(e, lean=-12, nod=8, hips=(0, -.16, -.14), rh=(-.02, .62, -.30), lh=(.26, -.10, -.74), lf=(.13, .30, 0), rf=(.14, -.34, 0), lt=-8)
    return touch([(0, s, 0), (.75, down, 1), (1.05, pose(down, lean=40), 1), (long - .6, back, 1), (long, e, 1)], .75), {"places": [(0, None, None), (.75, None, "partner_hand"), (long - .5, None, "partner_hand"), (long - .15, None, None)]}


# --- with an object ---

@action("give", close=.92, contact=.75, touch=True, needs="up", ends="up", release=1.0, partner=True, fingers="open")
def _give(how, s, armed):
    e = POSTURES["stand"]
    out = pose(e, lean=11, nod=7, hips=(0, .05, -.03), rh=(-.10, .92, -.26), lh=(-.10, .90, -.28), lf=(.11, .28, 0), rf=(.13, -.24, 0), rt=22)
    near = pose(e, lean=2, nod=8, rh=(-.10, .48, -.42), lh=(-.10, .48, -.42))
    return touch([(0, s, 0), (.32, near, .3), (.75, out, 1), (1.05, out, 1), (1.4, pose(near, lean=0), .9), (1.8, e, .8)], .75)


@action("take", gaze=0, needs="up", ends="up", stay=True, partner=True, fingers="open")
def _take(how, s, armed):
    e = POSTURES["stand"]
    out = pose(e, lean=8, nod=10, hips=(0, .02, -.03), rh=(-.10, .74, -.34), lh=(-.10, .74, -.34), lf=(.11, .20, 0), rf=(.13, -.16, 0), rt=14)
    near = pose(e, lean=2, nod=17, rh=(-.14, .50, -.40), lh=(-.14, .50, -.40))
    return [(0, s), (.60, out), (.95, pose(out, lean=9)), (1.45, near), (1.9, near)], {"places": [(0, None, None), (.60, "palm_up", "palm_up"), (1.9, "palm_up", "palm_up")]}


@action("pick_up", gaze=0, needs="up", ends="up", takes=.72)
def _pick_up(how, s, armed):
    e = POSTURES["stand"]
    bend = pose(e, hips=(0, -.16, -.34), lean=50, nod=40, rh=(.02, .66, -.62), lh=(.10, .30, -.72), lf=(.13, .26, 0), rf=(.14, -.22, 0), rt=26)
    low = pose(bend, hips=(0, -.16, -.50), lean=62, nod=44, rh=(.02, .66, -.80), lh=(.0, .46, -.70))
    up = pose(e, lean=4, nod=16, hips=(0, 0, -.04), rh=(-.06, .56, -.36), lh=(.0, .44, -.46), lf=(.12, .14, 0), rf=(.13, -.10, 0))
    return [(0, s), (.38, bend), (.70, low), (.86, low), (1.45, up), (1.9, up)], {"places": [(0, None, None), (.38, None, None), (.70, None, "ground_front"), (.86, None, "ground_front"), (1.1, None, None)]}


@action("put_down", gaze=0, needs="up", ends="up", release=.80)
def _put_down(how, s, armed):
    e = POSTURES["stand"]
    bend = pose(e, hips=(0, -.16, -.30), lean=46, nod=38, rh=(.02, .66, -.58), lh=(.02, .60, -.58), lf=(.13, .26, 0), rf=(.14, -.22, 0), rt=26)
    low = pose(bend, hips=(0, -.16, -.50), lean=62, nod=44, rh=(.02, .66, -.80), lh=(.02, .62, -.78))
    return [(0, s), (.40, bend), (.78, low), (.95, low), (1.6, e)]


@action("show", gaze=0, stay=True, mood=("smile_soft_eyes", .9))
def _show(how, s, armed):
    down = layer(s, lean=7, nod=8, hips=(0, 0, -.06), rh=(-.10, .50, -.44), lh=(-.10, .50, -.44))
    high = layer(s, lean=-8, nod=-26, shrug=.4, rh=(-.08, .30, .88), lh=(-.08, .30, .88), blade=(-.1, .1, 1))
    return [(0, s), (.30, down), (.72, high), (1.7, layer(high, lean=-2))]


@action("admire", gaze=0, stay=True, mood=("smile_soft_eyes", .5))
def _admire(how, s, armed):
    near = layer(s, lean=5, nod=18, tilt=7, rh=(-.16, .58, -.18), lh=(-.16, .58, -.20), blade=(-.55, .25, .8))
    return [(0, s), (.50, near), (1.2, layer(near, tilt=-13, rh=(-.10, .60, -.12), lh=(-.20, .60, -.16))), (1.9, near)]


@action("aim", stay=True, needs="up", mood=("hard_brows_tight_mouth", .8), ends="guard")
def _aim(how, s, armed):
    low = how.get("at") == "legs" or how.get("to") == "down"
    far = pose(ARMED, hips=(0, .08, -.10), hip_yaw=24, twist=20, lean=7, nod=12 if low else 3, rh=(.10, .42, -.68) if low else (-.04, .92, -.04), lh=(.22, -.18, -.66), blade=(.0, .84, -.55) if low else (.0, 1, .0))  # seen from the ground, a hand farther out would be in front of the face
    return [(0, s), (.24, pose(ARMED, twist=-14, hip_yaw=4, rh=(.16, .20, -.30), blade=(.1, .9, .3))), (.55, far), (1.3, pose(far, lean=8))]


@action("throw", needs="up", ends="up", release=.60, reach=4.0)
def _throw(how, s, armed):
    e = POSTURES["stand"]
    back = pose(e, hips=(0, -.12, -.07), hip_yaw=-24, twist=-44, lean=-10, nod=-4, look=20, rh=(.46, -.46, .36), lh=(-.06, .90, .24), lf=(.12, .36, .20), rf=(.16, -.30, 0), lt=10, rt=8, ry=30)
    drive = pose(e, hips=(0, .16, -.12), hip_yaw=8, twist=-14, lean=10, rh=(.44, -.16, .58), lh=(.12, .46, -.10), lf=(.12, .60, 0), rf=(.15, -.36, 0), rt=36)
    out = pose(e, hips=(0, .26, -.14), hip_yaw=26, twist=30, lean=24, nod=4, rh=(-.04, .90, .40), lh=(.34, -.10, -.56), lf=(.12, .60, 0), rf=(.14, -.44, 0), rt=54)
    over = pose(out, twist=46, lean=38, nod=10, rh=(-.44, .56, -.56), lh=(.42, -.34, -.40), rf=(.15, -.40, .06))
    return [(0, s), (.20, pose(e, hips=(0, -.03, -.06), twist=-16, lean=2, rh=(.22, .10, -.40), lh=(-.04, .60, -.20))), (.38, back), (.52, drive), (.60, out), (.76, over), (1.05, pose(e, lean=14, hips=(0, .06, -.06), lf=(.12, .30, 0), rf=(.14, -.14, 0))), (1.45, e)], {"snaps": (.60,)}


@action("catch", gaze=0, needs="up", ends="up", takes=.45, fingers="open")
def _catch(how, s, armed):
    e = POSTURES["stand"]
    ready = pose(e, hips=(0, -.02, -.12), lean=12, nod=2, lh=(-.18, .80, -.08), rh=(-.18, .80, -.08), lf=(.15, .16, 0), rf=(.15, -.14, 0), rt=14)
    into = pose(ready, hips=(0, -.10, -.14), lean=2, lh=(-.20, .46, -.24), rh=(-.20, .46, -.24))
    return [(0, s), (.34, ready), (.45, ready), (.62, into), (1.0, pose(e, lean=5, nod=14, lh=(-.16, .50, -.36), rh=(-.16, .50, -.36))), (1.5, pose(e, nod=10, lh=(-.14, .48, -.42), rh=(-.14, .48, -.42)))]


@action("lose", gaze=0, turns=False, release=.34, fingers="open", mood=("wide_eyes", .9), mouth="open", begin=.30)
def _lose(how, s, armed):
    if how.get("to") in (None, "down", "partner"):  # it slips out of the hands
        slips = layer(s, lean=3, nod=12, shrug=.5, rh=(.02, .52, -.38), lh=(.02, .52, -.38))
        looks = layer(s, lean=11, nod=31, rh=(.14, .52, -.50), lh=(.14, .52, -.50))
        return [(0, s), (.24, layer(slips, shrug=-.5)), (.34, slips), (.60, looks), (1.05, layer(looks, lean=2)), (1.4, layer(s, lean=5, nod=20))]
    pulled = layer(s, lean=9, nod=-6, hips=(0, .05, -.02), rh=(-.12, .86, .10), lh=(-.12, .84, .06))  # it is torn away, and a hand goes after it
    after = layer(s, lean=15, nod=-20, twist=12, hips=(0, .10, -.05), rh=(-.02, .82, .56), lh=(.26, -.06, -.68))
    return [(0, s), (.20, layer(s, lean=-4, rh=(-.14, .46, -.30), lh=(-.14, .46, -.30))), (.34, pulled), (.66, after), (1.05, layer(after, lean=3)), (1.4, layer(s, lean=5, nod=-14, rh=(.10, .46, -.30)))]


@action("eat", gaze=0, mouth="chew", mood=("smile_soft_eyes", .5))
def _eat(how, s, armed):
    near, off = layer(s, lean=4, nod=8, rh=(-.24, .42, -.06), blade=(-.6, -.3, .75)), layer(s, lean=2, nod=5, rh=(-.10, .52, -.34), blade=(-.3, .3, .9))
    return [(0, s), (.30, off), (.62, near), (.90, near), (1.15, off), (1.55, near), (1.80, near), (2.1, off), (2.5, s)], {"places": [(0, None, None), (.30, None, None), (.62, None, "mouth"), (.90, None, "mouth"), (1.15, None, None), (1.55, None, "mouth"), (1.80, None, "mouth"), (2.1, None, None)]}


@action("drink", gaze=0)
def _drink(how, s, armed):
    near = layer(s, lean=0, nod=2, rh=(-.20, .44, -.02), blade=(-.1, .1, 1))
    back = layer(near, lean=-9, nod=-30, rh=(-.20, .44, .12), blade=(-.1, -.75, .66))
    return [(0, s), (.45, near), (.80, back), (1.55, layer(back, nod=-4)), (1.85, near), (2.4, s)], {"places": [(0, None, None), (.45, None, "mouth"), (1.85, None, "mouth"), (2.2, None, None)]}


@action("play", gaze=0, loop=True, mood=("smile_soft_eyes", .6))
def _play(how, s, armed):
    wild, soft = how.get("manner") in ("hard", "fast", "happy", "angry"), how.get("manner") in ("careful", "soft", "slow", "sad", "tired")
    much = 1.0 if wild else .25 if soft else .5
    stands = s["hips"][2] > -.2

    def beat(side, down):
        change = dict(lean=(26 if down else -12) * much, nod=(40 if down else -14) * much + (12 if soft else 0), twist=10 * side * much, bend=9 * side * much, tilt=8 * side * much, look=(-16 if soft else 8 * side * much),
                      hips=(.05 * side * much, 0, (-.13 if down else -.02) * much), rh=(-.12, .42, -.40), lh=(.30, .56, -.18))
        one = layer(s, **change)
        if stands:
            one.update(lf=(.17, .16 * much + .03, 0), rf=(.17, -.18 * much - .03, 0), rt=30 * much if down else 0, lt=-14 * much if not down else 0)
        return one
    if wild:  # big strokes from far above, with the whole body, the head and the feet
        feet = dict(lf=(.27, .22, 0), rf=(.27, -.24, 0), rt=30, ly=14, ry=14) if stands else {}
        down = lambda side: layer(s, lean=30, nod=46, twist=14 * side, bend=9 * side, tilt=8 * side, hips=(.05 * side, 0, -.17 if stands else -.02), rh=(-.12, .42, -.44), lh=(.30, .56, -.18), shrug=-.3, **feet)
        high = lambda side: layer(s, lean=-17, nod=-26, twist=-12 * side, bend=-8 * side, tilt=-8 * side, hips=(-.03 * side, .06 if stands else 0, -.03), rh=(.40, .16, .84), lh=(.36, .50, -.02), shrug=.5, **{**feet, "lt": 10 if stands else 0})
        kick = {**high(-1), **(dict(rf=(.20, .34, .34), rk=(.5, 1, .3), rt=20) if stands else {})}
        up = layer(s, lean=8, nod=12, twist=6, rh=(-.10, .44, -.34), lh=(.32, .54, -.12), hips=(0, 0, -.08 if stands else 0), **feet)
        q = .21
        keys = [(0, down(1)), (q, high(1)), (2 * q, down(-1)), (3 * q, up), (4 * q, down(1)), (5 * q, kick), (6 * q, down(-1)), (7 * q, up), (8 * q, down(1))]
        hand = ("thing_down", None, "thing_down", "thing_up", "thing_down", None, "thing_down", "thing_up", "thing_down")
        far = ("thing_far", "thing_farther", "thing_farther", "thing_far", "thing_far", "thing_farther", "thing_farther", "thing_far", "thing_far")
        return keys, {"places": [(t, l, r) for (t, _), l, r in zip(keys, far, hand)], "snaps": (2 * q, 6 * q)}
    a, b, c, d = beat(1, True), beat(1, False), beat(-1, True), beat(-1, False)
    q = .20 if wild else .34 if soft else .26
    keys = [(0, a), (q, b), (2 * q, a), (3 * q, d), (4 * q, c), (5 * q, d), (6 * q, c), (7 * q, b), (8 * q, a)]
    hands = ("thing_up", "thing_down", "thing_up", "thing", "thing_up", "thing_down", "thing_up", "thing", "thing_up")
    far = ("thing_far", "thing_far", "thing_far", "thing_farther", "thing_farther", "thing_farther", "thing_far", "thing_far", "thing_far")
    return keys, {"places": [(t, l, r) for (t, _), l, r in zip(keys, far, hands)]}


@action("work", gaze=0, loop=True)
def _work(how, s, armed):
    down = s["hips"][2] < -.3
    out = layer(s, lean=34 if down else 30, nod=34, hips=(0, .05, -.04), lh=(-.08, .72, -.66), rh=(-.08, .72, -.66))
    back = layer(s, lean=18 if down else 16, nod=30, hips=(0, -.03, -.02), lh=(-.08, .44, -.70), rh=(-.08, .44, -.70))
    return [(0, back), (.36, out), (.72, back), (1.08, layer(out, bend=5)), (1.44, back)], {"places": [(0, "thing_down", "thing_down"), (.36, "thing_up", "thing_up"), (.72, "thing_down", "thing_down"), (1.08, "thing_up", "thing_up"), (1.44, "thing_down", "thing_down")]}


@action("hammer", gaze=0, loop=True, mood=("hard_brows_tight_mouth", .4))
def _hammer(how, s, armed):
    up = layer(s, lean=2, nod=16, twist=-12, rh=(.16, .26, .40), blade=(.1, -.35, .95), lh=(-.02, .56, -.62))
    hit = layer(s, lean=24, nod=30, twist=6, hips=(0, .02, -.05), rh=(-.02, .72, -.48), blade=(0, .95, -.10), lh=(-.02, .56, -.62))
    return [(0, up), (.34, hit), (.44, layer(hit, lean=-2)), (.95, up)], {"snaps": (.34,)}


@action("stir", gaze=0, loop=True)
def _stir(how, s, armed):
    keys = []
    for n in range(9):
        a = 2 * math.pi * n / 8
        keys.append((round(.16 * n, 3), layer(s, lean=15 + 2 * math.sin(a), nod=26, twist=4 * math.cos(a), rh=(-.10 + .14 * math.cos(a), .60 + .14 * math.sin(a), -.46), blade=(.10 * math.cos(a), .25 + .10 * math.sin(a), -1), lh=(.02, .52, -.60))))
    return keys


# --- going ---

MOODS = {"tired": "weary", "sad": "sad", "angry": "fierce", "happy": "playful", "proud": "proud", "scared": "scared", "careful": "shy", "slow": "heavy", "soft": "graceful"}
moves.MANNERS.setdefault("sad", dict(tempo=.80, gait=(.76, .55, .7, .8, .35), big=.7, face=("low_brows_eyes_down", .7), add=dict(lean=8, nod=22)))
moves.MANNERS.setdefault("scared", dict(tempo=1.22, gait=(.72, .9, 1.3, .8, .45), big=.8, face=("wide_eyes", .6), add=dict(lean=8, nod=4)))


FACES = {"happy": ("smile_soft_eyes", .9), "sad": ("low_brows_eyes_down", .9), "angry": ("hard_brows_tight_mouth", 1.0), "scared": ("wide_eyes", 1.0), "tired": ("low_brows_eyes_down", .5), "proud": ("narrow_eyes_small_mouth", .4)}


def _hands(changes):
    """A shape for a walk: the hands do something else meanwhile."""
    def shape(now, phase, pace):
        for name, value in changes.items():
            now[name] = value if isinstance(value, tuple) else now[name] + value
        return now
    return shape


def _gait(name, gait, natural, **more):
    def make(how, posture, armed):
        kind = gait
        out = {"library": True, "own": True, "gait": True, "gait_of": kind, "seconds": moves.GAITS[kind]["seconds"], "natural": natural, "ends": "guard" if posture == "guard" else "stand",
               "manner": MOODS.get(how.get("manner")), **more}
        changes = {}
        if weapon(armed):  # it stays beside the body, its point behind
            changes = {"rh": (.20, -.10, -.82) if kind == "run" else (.17, .06, -.90), "blade": (.12, -.80, -.35) if kind == "run" else (.08, .66, -.72)}
        wanted = {hand: how.get(f"{side}_hand") for hand, side in (("lh", "left"), ("rh", "right"))}
        changes |= {hand: SPOTS[place] for hand, place in wanted.items() if place}
        if changes:
            out["shape"] = _hands(changes)
        held = [None if place is None or place in FREE else place for place in wanted.values()]
        if any(held):
            out["places"], out["stay_places"] = [(0, None, None), (.35, *held), (99, *held)], True
        return out
    LIBRARY[name] = make


_gait("walk", "walk", 2.0)
_gait("run", "run", 1.6)
_gait("sneak", "sneak", 2.4)
_gait("stagger", "stagger", 2.2, gaze=0, mood=("low_brows_eyes_down", .8), hard=True)
_gait("back_off", "walk", 1.4, backwards=True, turns=True)
moves.MOVES["walk"]["natural"], moves.MOVES["run"]["natural"] = 2.0, 1.6


@action("turn", begin=.55)
def _turn(how, s, armed):  # the way itself comes from the direction in which the action looks
    return [(0, s), (.30, layer(s, lean=4, hips=(0, 0, -.045))), (.55, layer(s, lean=1, hips=(0, 0, -.015))), (.8, s)]


@action("crawl", gaze=0, needs="any", ends="fours", ground="touch")
def _crawl(how, s, armed):
    long, far = how.get("seconds") or 2.4, how.get("metres") or 1.2
    keys = [(0, s), (.6, pose(FOURS, fwd=.10))]
    n, t = 0, .6
    while t < long - .2:
        t, n = t + .42, n + 1
        side = 1 if n % 2 else -1
        a = pose(FOURS, fwd=.10 + (far - .10) * min(1, (t - .6) / max(.4, long - .6)), bend=6 * side, hip_roll=5 * side, lh=(.12, .86, .10 + .26 * side), rh=(.12, .86, .10 - .26 * side), lf=(.12, .47 - .05 * side, .50 - .08 * side), rf=(.12, .47 + .05 * side, .50 + .08 * side))
        keys.append((round(t, 3), a))
    return keys, {"exact": True}


# --- into another posture ---

@action("guard", ends="guard", mood=("fight", .8))
def _guard(how, s, armed):
    end = ARMED if weapon(armed) else GUARD
    return [(0, s), (.22, layer(end, hips=(0, 0, -.06), lean=4)), (.55, end)]


@action("relax", ends="stand")
def _relax(how, s, armed):
    return [(0, s), (.45, layer(REST, lean=4, nod=4)), (.9, REST)]


@action("crouch", needs="up", ends="crouch")
def _crouch(how, s, armed):
    return [(0, s), (.14, layer(s, hips=(0, 0, .015), lean=-2)), (.48, pose(CROUCH, hips=(0, -.07, -.44))), (.75, CROUCH)]


@action("duck", needs="up", ends="crouch", ducks=True)
def _duck(how, s, armed):
    low = pose(CROUCH, hips=(0, -.12, -.56), lean=50, nod=26, bend=7, lh=(-.04, .44, .10), rh=(.0, .40, .06), lf=(.17, .26, 0), rf=(.18, -.22, 0), rt=44)
    if armed:
        low = {**low, "rh": (.26, .10, -.62), "blade": (.35, .60, -.45)}
    return [(0, s), (.10, layer(s, hips=(0, 0, -.12), lean=12, nod=6)), (.28, low), (.62, {**low, "hips": (0, -.10, -.53)}), (.95, {**CROUCH, "blade": (.10, .80, .10)})]


def _halfway(s, end):
    """From lying, sitting or all fours only as far as sitting or kneeling, or None for somebody who stands or crouches."""
    pitch, down = (s["pitch"] + 180) % 360 - 180, s["hips"][2] < -.6
    over = pose(hips=(0, -.06, -.64), lean=40, nod=22, rh=(.36, .26, -.84), lh=(.0, .60, -.56), lf=(.13, .28, 0), rf=(.10, -.16, 0), rt=56, rk=(1.2, .8, .5))  # over one hand, a knee swings round at the side
    if pitch < -45:
        first = [(0, s), *_sits_up(s)]
        return first + ([(1.4, end)] if end is SIT else [(1.25, over), (1.9, end)])
    if pitch > 45:
        first = [(0, s), *([] if s["hips"][2] < -.3 or s["up"] > -.6 else [(.45, _pushes_up())]), (.88 if s["up"] < -.6 else .30, FOURS)]
        t = first[-1][0]
        knees = pose(KNEES, hips=(0, -.06, -.50), lean=40, nod=18, lh=(.0, .56, -.74), rh=(.12, .52, -.84), lt=74, rt=74)
        return first + ([(t + .35, knees), (t + .82, end)] if end is KNEES else [(t + .35, knees), (t + .92, end)] if end is KNEEL else [(t + .35, knees), (t + .60, pose(knees, hips=(.10, -.10, -.56), lk=(1.1, .5, .9), rk=(1.1, .5, .9), rh=(.36, .2, -.84), lf=(.10, -.20, .03), rf=(.08, -.16, .03), lt=40, rt=40)), (t + .86, pose(SIT, hips=(.06, -.10, -.72), lean=24, nod=12, rh=(.36, .0, -.84))), (t + 1.22, end)])
    if down and end is not SIT and max(s["lf"][1], s["rf"][1]) > 0:
        round_ = pose(over, hips=(-.03, -.03, -.68), rf=(.36, .06, .03), rk=(1.2, .6, .9), rt=30)  # the foot goes round at the side, not through the hips
        return [(0, s), (.18, pose(round_, hips=(-.02, -.02, -.74), rf=(.24, .30, .02), lean=30, rt=20)), (.32, round_), (.50, over), (1.1 if end is KNEES else 1.15, end)]
    return None


@action("kneel", needs="any", ends="kneel", sinks=(.45, .9), ground=True)
def _kneel(how, s, armed):
    return _halfway(s, KNEEL) or [(0, s), (.32, pose(hips=(0, -.02, -.14), lean=16, nod=12, lh=(.10, .30, -.80), rh=(.14, .10, -.90), lf=(.12, .34, 0), rf=(.13, -.20, 0), rt=30)), (.78, pose(KNEEL, lean=15, nod=12, hips=(0, -.03, -.47))), (1.15, KNEEL)]


@action("sink_down", gaze=0, needs="any", ends="knees", sinks=(.3, .8), ground=True, mood=("low_brows_eyes_down", .8))
def _sink_down(how, s, armed):
    return _halfway(s, KNEES) or [(0, s), (.45, pose(hips=(0, -.04, -.24), lean=14, nod=20, lh=(.10, .20, -.88), rh=(.10, .20, -.88), lf=(.12, .06, 0), rf=(.13, -.10, 0), rt=34, lt=24)), (.95, pose(KNEES, hips=(0, -.10, -.50), lean=16, nod=26, lt=80, rt=80)), (1.5, pose(KNEES, lean=14, nod=24)), (1.8, pose(KNEES, lean=11, nod=20))]


@action("sit", gaze=0, needs="any", ends="sit", sinks=(.4, .95), ground=True)
def _sit(how, s, armed):
    return _halfway(s, SIT) or [(0, s), (.42, pose(hips=(0, -.16, -.34), lean=42, nod=24, lh=(.06, .50, -.62), rh=(.06, .50, -.62), lf=(.10, .14, 0), rf=(.02, .02, 0), rt=24)),
            (.90, pose(SIT, hips=(0, -.10, -.74), lean=26, nod=12, lh=(.10, .56, -.60), rh=(.34, -.16, -.84), lf=(-.02, .34, 0), rf=(-.02, .44, 0))), (1.35, pose(SIT, lean=8)), (1.7, SIT)]


@action("lie_down", gaze=0, needs="any", ends="lie_back", sinks=(.2, .6), ground="touch")
def _lie_down(how, s, armed):
    keys = [(0, s)]
    if s["hips"][2] > -.6 and abs(s["pitch"]) < 40:
        keys += [(.45, pose(hips=(0, -.18, -.40), lean=40, nod=20, lh=(.10, .46, -.64), rh=(.30, -.20, -.86), lf=(.13, .16, 0), rf=(.13, .02, 0), rt=20))]
    return keys + [(1.05, pose(LONG_SIT, lean=6, nod=10)), (1.55, pose(ON_BACK, pitch=-42, up=-.42, hips=(0, 0, -.40), lean=20, nod=30, lh=(.40, -.30, -.76), rh=(.44, -.34, -.76), lf=(.13, .36, .06), rf=(.15, .30, .12))),
                   (2.1, pose(ON_BACK, lean=4, nod=16)), (2.6, ON_BACK)]


@action("curl_up", gaze=0, needs="any", ends="curl", sinks=(.2, .6), ground="touch", opens=True, mood=("low_brows_eyes_down", .6))
def _curl_up(how, s, armed):
    keys = [(0, s)]
    if s["hips"][2] > -.6 and abs(s["pitch"]) < 40:
        keys = _sit(how, s, armed)[:2] + [(.95, pose(SIT, lean=34, nod=30, lh=(.50, .10, -.80)))]
    t = keys[-1][0]
    return keys + [(t + .65, pose(CURLED, pitch=-60, roll=-50, up=-.58, lean=30)), (t + 1.2, pose(CURLED, lean=30, nod=30)), (t + 1.7, CURLED)]


def _sits_up(s):
    """From the back or the side to sitting, with the hands behind."""
    return [(.40, pose(ON_BACK, pitch=-66, roll=s["roll"] * .4, up=-.62, lean=26, nod=40, lh=(.40, -.10, -.80), rh=(.44, -.20, -.80), lf=(.13, .10, .06), rf=(.16, .30, .24))),
            (.80, pose(LONG_SIT, lean=20, nod=14, rh=(.44, -.10, -.82), lh=(.10, .56, -.50), lf=(.13, .56, 0), rf=(.10, .30, .02)))]


def _pushes_up():
    return pose(ON_FRONT, pitch=84, up=-.66, lean=-22, nod=-36, look=0, lh=(.20, .74, .02), rh=(.20, .74, .02), lf=(.13, .10, .06), rf=(.13, .10, .08), lt=60, rt=60)


@action("rise", needs="any", ends="up", sinks=(.25, .7), ground="touch")
def _rise(how, s, armed):
    """From wherever the body is: over the hands, one knee and one foot, as people really get up."""
    end = POSTURES["stand"]
    lean_on = pose(hips=(0, -.02, -.26), lean=38, nod=18, lh=(-.02, .50, -.62), rh=(.10, .20, -.86), lf=(.13, .24, 0), rf=(.14, -.24, 0), rt=40)
    knee = pose(KNEEL, lean=26, nod=14, lh=(-.02, .56, -.52), rh=(.20, .30, -.86))
    last = lambda t: [(t, knee), (t + .42, lean_on), (t + .80, pose(end, lean=9, nod=6, hips=(0, 0, -.06))), (t + 1.15, end)]
    pitch = (s["pitch"] + 180) % 360 - 180
    if how.get("to") == "partner" and (pitch < -45 or s["hips"][2] < -.60):  # somebody pulls: up over both feet, with a hand in theirs
        near = dict(lh=(-.04, .86, -.06), rh=(.26, .10, -.84))
        first = [(0, s), (.40, pose(_sits_up(s)[0][1], lh=(.10, .70, .30))), (.80, pose(_sits_up(s)[1][1], lean=30, **near))] if pitch < -45 else [(0, s)]
        t = first[-1][0]
        keys = first + [(t + .42, pose(hips=(0, -.10, -.58), lean=40, nod=2, lf=(.13, .34, 0), rf=(.14, .22, 0), **near)), (t + .85, pose(hips=(0, -.02, -.30), lean=30, nod=4, lf=(.13, .22, 0), rf=(.14, -.02, 0), rt=12, **{**near, "lh": (-.04, .82, -.22)})), (t + 1.25, pose(end, lean=8, nod=6, hips=(0, 0, -.05), lh=(-.04, .72, -.42))), (t + 1.65, end)]
        return keys, {"places": [(0, None, None), (t + .05, "partner_hand", None), (t + 1.25, "partner_hand", None), (t + 1.6, None, None)]}
    if pitch < -45:  # on the back or on the side
        first = [(0, s), *_sits_up(s),
                 (1.20, pose(hips=(0, -.06, -.66), lean=42, nod=22, rh=(.36, .26, -.84), lh=(.0, .60, -.56), lf=(.13, .28, 0), rf=(.10, -.16, 0), rt=56, rk=(1.2, .8, .5)))]  # the knee swings round at the side
        return first + last(1.60)
    if pitch > 45:  # on the front or on all fours: push up, one foot under the body
        return [(0, s), (.45, _pushes_up()), (.88, FOURS), (1.16, pose(hips=(0, -.06, -.50), lean=52, nod=24, lh=(.0, .56, -.74), rh=(.12, .52, -.84), lf=(.13, .30, 0), rf=(.12, -.34, 0), rt=66))] + last(1.45)
    if max(s["lf"][1], s["rf"][1]) < -.3:  # on both knees: up from the heels, then one foot goes forward
        return [(0, s), (.40, pose(KNEES, hips=(0, -.05, -.49), lean=12, nod=10, lt=70, rt=70)), (.75, pose(KNEEL, hips=(0, -.04, -.45), lean=20, nod=12, lf=(.13, .10, .16), lt=10))] + last(1.05)
    if s["hips"][2] < -.60:  # sitting
        return [(0, s), (.45, pose(hips=(0, -.02, -.64), lean=42, nod=20, rh=(.36, .26, -.84), lh=(.0, .60, -.56), lf=(.13, .30, 0), rf=(.10, -.20, 0), rt=56, rk=(1.2, .8, .5)))] + last(.85)
    if s["hips"][2] < -.42 and s["rf"][1] < -.3:  # on one knee
        return [(0, s)] + last(.25)
    return [(0, s), (.25, layer(s, lean=8, hips=(0, .02, .04))), (.62, pose(end, lean=9, nod=5, hips=(0, 0, -.05))), (.95, end)]


# --- in the air and over the ground ---

def flight(off, land, top, low=0.0, last=0.0, before=.06, after=.06):
    """(from, take-off, landing, until, height at both ends, highest point above the start)"""
    return (off - before, off, land, land + after, low, last, top)


@action("jump", needs="up", ends="up")
def _jump(how, s, armed):
    e = POSTURES["stand"]
    arms = {} if armed else dict(lh=(.24, -.50, -.62), rh=(.24, -.54, -.62))
    high = {} if armed else dict(lh=(.36, .34, .72), rh=(.36, .28, .74))
    down = {} if armed else dict(lh=(.44, .34, .0), rh=(.44, .24, .0))
    low = pose(e, hips=(0, -.04, -.36), lean=32, nod=4, lf=(.13, .10, 0), rf=(.14, -.08, 0), lt=10, rt=16, **arms)
    top = .46 if how.get("manner") in ("happy", "hard", "fast") else .34
    return [(0, s), (.26, low), (.38, pose(e, lean=6, nod=-8, lt=50, rt=52, **high)), (.56, pose(e, up=top, lean=2, nod=-6, shrug=.3, lf=(.13, -.06, .24), rf=(.14, -.22, .34), lt=50, rt=54, **high)), (.74, pose(e, up=top * .2, lean=8, nod=8, lf=(.13, .08, .03), rf=(.14, -.06, .05), lt=26, rt=28, **down)),
            (.86, pose(e, hips=(0, -.03, -.20), lean=20, nod=8, lf=(.14, .10, 0), rf=(.15, -.06, 0), rt=8, **down)), (.99, pose(low, hips=(0, -.05, -.34), lean=28, **({} if armed else dict(lh=(.30, .30, -.52), rh=(.30, .26, -.54))))), (1.4, {**e} if s is not GUARD else s)], {"flights": [flight(.39, .80, top)]}


@action("jump_catch", gaze=0, needs="up", ends="up", takes=.58, fingers="open")
def _jump_catch(how, s, armed):
    """The arms are up before the feet leave the ground, and come down with what they have caught."""
    e = POSTURES["stand"]
    low = pose(e, hips=(0, -.04, -.36), lean=26, nod=-16, lh=(.08, .50, -.52), rh=(.08, .48, -.54), lf=(.13, .10, 0), rf=(.14, -.08, 0), lt=10, rt=16)
    high = dict(lh=(-.10, .26, .92), rh=(-.10, .26, .95))
    top = pose(e, up=.42, lean=-3, nod=-26, shrug=.8, lf=(.12, -.10, .10), rf=(.13, .10, .36), lt=56, rt=30, **high)
    held = dict(lh=(-.14, .50, -.10), rh=(-.14, .50, -.10))
    return [(0, s), (.25, low), (.38, pose(e, lean=2, nod=-24, shrug=.5, lt=50, rt=52, lh=(-.04, .66, .42), rh=(-.04, .66, .44))), (.47, pose(e, up=.27, nod=-26, shrug=.7, lt=54, rt=44, lf=(.12, -.06, .06), rf=(.13, .04, .20), **high)), (.58, top), (.76, pose(e, up=.10, lean=4, nod=-10, lf=(.13, .06, .03), rf=(.14, -.06, .06), lt=28, rt=28, lh=(-.12, .36, .62), rh=(-.12, .36, .64))),
            (.87, pose(e, hips=(0, -.03, -.20), lean=16, nod=4, lf=(.14, .10, 0), rf=(.15, -.06, 0), rt=8, **held)), (1.0, pose(low, hips=(0, -.05, -.34), lean=22, nod=12, **held)), (1.5, pose(e, nod=10, lh=(-.14, .48, -.42), rh=(-.14, .48, -.42)))], {"flights": [flight(.39, .82, .42)]}


@action("spring_up", ends="stand", ground=True, sinks=(.45, .6), hard=True, mood=("hard_brows_tight_mouth", .5))
def _spring_up(how, s, armed):
    """From the back: the legs swing over the head, the hands push beside the ears, and the kick pulls the body onto the feet."""
    back = pose(ON_BACK, pitch=-112, up=-.66, lean=34, nod=36, lh=(.26, .16, .52), rh=(.26, .16, .52), lf=(.11, .52, .84), rf=(.12, .48, .82), lk=(.2, 1, .2), rk=(.2, 1, .2), lt=10, rt=10)
    kick = pose(pitch=-88, up=-.34, hips=(0, .06, 0), lean=-18, nod=-10, lh=(.20, .10, .94), rh=(.20, .10, .94), lf=(.12, .24, .24), rf=(.13, .20, .22), lt=24, rt=24, fwd=.18)
    arch = pose(pitch=-48, up=.04, hips=(0, .08, 0), lean=-20, nod=2, shrug=.3, lh=(.34, .24, .84), rh=(.34, .24, .84), lf=(.13, -.10, .12), rf=(.14, -.14, .14), lt=30, rt=30, fwd=.44)
    land = pose(hips=(0, .02, -.40), lean=34, nod=4, lh=(.40, .40, -.34), rh=(.40, .36, -.38), lf=(.16, .06, 0), rf=(.17, -.08, 0), rt=18, lt=8, fwd=.62)
    return [(0, s), (.26, back), (.36, pose(back, pitch=-116, up=-.62)), (.52, kick), (.66, arch), (.82, pose(land, pitch=-12, hips=(0, .06, -.28), lean=22)), (.95, land), (1.35, {**POSTURES["stand"], "fwd": .62})], \
        {"flights": [flight(.48, .82, .53, low=-.50, before=.12)]}


@action("leap", needs="up", ends="up", hard=True)
def _leap(how, s, armed):
    far = max(.8, min(4.0, how.get("metres") or 2.0))
    top = .24 + .05 * far
    dip = pose(hips=(0, .06, -.32), lean=36, nod=4, lh=(.26, -.52, -.62), rh=(.26, -.56, -.62), lf=(.12, .26, 0), rf=(.14, -.26, 0), rt=34, fwd=.10)
    off = pose(hips=(0, .10, .0), lean=20, nod=-4, lh=(.20, .60, .28), rh=(.30, .20, .10), lf=(.10, -.34, 0), lt=52, rf=(.12, .44, .52), rt=16, fwd=.42)
    high = pose(up=top, hips=(0, .02, 0), lean=14, nod=-2, shrug=.3, lh=(.46, .56, .46), rh=(.56, -.34, .30), rf=(.12, .74, .56), rt=6, lf=(.12, -.74, .52), lt=60, fwd=.42 + (far - .42) * .48)
    down = pose(up=.06, hips=(0, -.02, -.04), lean=8, nod=8, lh=(.60, .24, .20), rh=(.60, .06, .14), rf=(.12, .40, .04), rt=-6, lf=(.13, -.36, .34), lt=46, fwd=far - .22)
    land = pose(hips=(0, .08, -.34), lean=32, nod=8, lh=(.34, .10, -.62), rh=(.34, -.02, -.66), rf=(.12, .30, 0), lf=(.14, -.30, .02), lt=40, fwd=far - .06)
    return [(0, s), (.24, dip), (.40, off), (.66, high), (.92, down), (1.06, land), (1.35, pose(hips=(0, .02, -.10), lean=12, lf=(.12, .02, 0), rf=(.13, .10, 0), fwd=far)), (1.7, {**POSTURES["stand"], "fwd": far})], \
        {"flights": [flight(.42, .95, top)]}


@action("hop_back", needs="up", ends="up")
def _hop_back(how, s, armed):
    far = max(.5, min(2.2, how.get("metres") or 1.2))
    low = layer(s, hips=(0, .02, -.20), lean=10, nod=4)
    arms = {} if armed else dict(lh=(.24, .62, -.06), rh=(.30, .52, -.16))
    air = {**layer(s, lean=14, shrug=.3, **arms), "up": .20, "lf": (.14, .34, .20), "rf": (.16, -.02, .30), "lt": 34, "rt": 40, "fwd": -far * .55, "hips": (0, -.06, -.06)}
    land = {**layer(s, hips=(0, -.10, -.30), lean=26, nod=8, **({} if armed else dict(lh=(.20, .52, -.40), rh=(.26, .40, -.46)))), "lf": (.14, .40, 0), "rf": (.17, -.24, 0), "rt": 34, "fwd": -far * .96}
    return [(0, s), (.14, low), (.24, {**layer(s, hips=(0, -.08, .0)), "lt": 44, "rt": 44, "fwd": -far * .12}), (.38, air), (.54, land), (.72, {**land, "fwd": -far}), (1.05, {**layer(s), "fwd": -far})], {"flights": [flight(.25, .52, .20)]}


@action("flip_back", needs="up", ends="up", hard=True)
def _flip_back(how, s, armed):
    far = how.get("metres") or .9
    low = pose(hips=(0, -.06, -.36), lean=32, nod=2, lh=(.24, -.36, -.70), rh=(.24, -.36, -.70), lf=(.13, .06, 0), rf=(.13, -.04, 0), rt=14, lt=8)
    off = pose(pitch=-14, hips=(0, .06, .02), lean=-14, nod=-26, lh=(.10, .32, .90), rh=(.10, .32, .90), lf=(.12, -.04, 0), rf=(.12, -.08, 0), lt=48, rt=48, fwd=-far * .06)
    tuck = lambda pitch, up, f, **more: pose(**{**dict(pitch=pitch, up=up, lean=26, nod=10, lh=(.02, .66, -.42), rh=(.02, .66, -.42), lf=(.11, .40, .52), rf=(.11, .36, .50), lt=30, rt=30, fwd=-far * f), **more})
    opened = pose(pitch=-318, up=.24, lean=8, nod=-6, lh=(.50, .50, .10), rh=(.50, .50, .10), lf=(.13, .30, .14), rf=(.13, .24, .16), lt=14, rt=14, fwd=-far * .84)
    land = pose(pitch=-360, hips=(0, -.04, -.40), lean=36, nod=8, lh=(.30, .46, -.42), rh=(.30, .46, -.42), lf=(.15, .10, 0), rf=(.15, -.02, 0), rt=12, fwd=-far * .98)
    halfway = dict(lean=8, nod=-8, lh=(.10, .62, .64), rh=(.10, .62, .64), lf=(.12, .22, .26), rf=(.12, .18, .24))
    return [(0, s), (.30, low), (.43, off), (.54, tuck(-62, .40, .20, **halfway)), (.66, tuck(-138, .62, .40)), (.79, tuck(-226, .62, .62)), (.94, opened), (1.07, {**land, "hips": (0, -.02, -.18), "lean": 22}), (1.20, land), (1.65, {**POSTURES["stand"], "pitch": -360, "fwd": -far})], \
        {"flights": [flight(.44, 1.05, .66)]}


@action("flip_front", needs="up", ends="up", hard=True)
def _flip_front(how, s, armed):
    far = how.get("metres") or 1.4
    low = pose(hips=(0, .02, -.32), lean=30, nod=6, lh=(.24, -.30, -.72), rh=(.24, -.30, -.72), lf=(.13, .10, 0), rf=(.13, -.10, 0), rt=20, fwd=.05)
    off = pose(pitch=12, hips=(0, .04, .02), lean=16, nod=18, lh=(.10, .72, .50), rh=(.10, .72, .50), lf=(.12, -.10, 0), rf=(.12, -.16, 0), lt=50, rt=50, fwd=far * .12)
    tuck = lambda pitch, up, f, **more: pose(**{**dict(pitch=pitch, up=up, lean=58, nod=58, lh=(.02, .60, -.56), rh=(.02, .60, -.56), lf=(.11, .40, .54), rf=(.11, .36, .52), lt=30, rt=30, fwd=far * f), **more})
    opened = pose(pitch=322, up=.22, lean=22, nod=16, lh=(.50, .40, .10), rh=(.50, .40, .10), lf=(.13, .34, .12), rf=(.13, .28, .14), lt=10, rt=10, fwd=far * .84)
    land = pose(pitch=360, hips=(0, -.06, -.40), lean=34, nod=8, lh=(.34, .34, -.46), rh=(.34, .34, -.46), lf=(.15, .14, 0), rf=(.15, .02, 0), rt=10, fwd=far * .98)
    halfway = dict(lean=40, nod=40, lh=(.08, .78, .10), rh=(.08, .78, .10), lf=(.12, .16, .28), rf=(.12, .10, .26))
    return [(0, s), (.28, low), (.41, off), (.52, tuck(56, .40, .26, **halfway)), (.65, tuck(140, .62, .44)), (.78, tuck(226, .60, .64)), (.93, opened), (1.06, {**land, "hips": (0, -.04, -.18)}), (1.19, land), (1.6, {**POSTURES["stand"], "pitch": 360, "fwd": far})], \
        {"flights": [flight(.42, 1.04, .62)]}


@action("cartwheel", needs="up", ends="up", ground="above", hard=True)
def _cartwheel(how, s, armed):
    far, wide = how.get("metres") or 1.9, .60
    way = lambda f: dict(fwd=far * f)
    star = pose(lh=(.42, .0, .92), rh=(.42, .0, .92), lf=(wide, 0, .16), rf=(wide, 0, .16), lt=30, rt=30, lk=(1, .4, .1), rk=(1, .4, .1))
    # The body turns to the side, and goes over its own left hand, like a wheel.
    return [(0, s), (.26, pose(turn=-30, lean=8, lh=(.30, .20, .92), rh=(.30, .20, .92), lf=(.12, .40, .20), rf=(.13, -.10, 0), rt=10, **way(.04))),
            (.46, pose(star, turn=-88, tip=42, up=-.10, lf=(.44, 0, .06), rf=(.60, 0, .20), **way(.26))), (.62, pose(star, turn=-90, tip=112, up=.02, **way(.44))), (.76, pose(star, turn=-90, tip=184, up=.08, **way(.56))),
            (.90, pose(star, turn=-90, tip=254, up=.0, **way(.70))), (1.06, pose(star, turn=-92, tip=322, up=-.10, lf=(.56, 0, .10), rf=(.40, 0, .04), **way(.88))),
            (1.24, pose(turn=-60, tip=358, hips=(0, 0, -.12), lh=(.70, .20, .30), rh=(.70, .20, .30), lf=(.20, .0, 0), rf=(.20, -.10, 0), **way(.98))), (1.65, pose(POSTURES["stand"], tip=360, **way(1)))], \
        {"places": [(0, None, None), (.46, None, None), (.60, "ground", None), (.70, "ground", "ground"), (.84, None, "ground"), (.96, None, None)]}


@action("roll", needs="up", ends="up", ground=True, ducks=True, hard=True)
def _roll(how, s, armed):
    far = max(1.0, min(2.6, how.get("metres") or 1.6))
    ball = lambda pitch, f, **more: pose(**{**dict(pitch=pitch, up=-.52, lean=64, nod=62, lh=(-.04, .62, -.50), rh=(-.04, .62, -.50), lf=(.11, .46, .50), rf=(.11, .40, .46), lt=20, rt=20, fwd=far * f), **more})
    return [(0, s), (.24, pose(hips=(0, .06, -.44), lean=62, nod=50, lh=(.10, .74, -.44), rh=(.10, .74, -.44), lf=(.12, .16, 0), rf=(.13, -.14, 0), rt=40, lt=16, fwd=far * .10)),
            (.36, ball(34, .20, lh=(.14, .80, -.05), rh=(.14, .80, -.05), up=-.22, hips=(0, .02, -.20), lf=(.12, .10, .10), rf=(.12, .06, .06))), (.47, ball(82, .34, lh=(.14, .80, .0), rh=(.14, .80, .0), up=-.40, lf=(.12, .16, .30), rf=(.12, .12, .26))), (.60, ball(152, .52)), (.73, ball(226, .70)), (.87, ball(298, .86)),
            (1.03, pose(CROUCH, pitch=360, hips=(0, -.10, -.56), lean=46, nod=20, fwd=far * .97)), (1.16, pose(CROUCH, pitch=360, fwd=far)), (1.5, {**(ARMED if weapon(armed) else POSTURES["stand"]), "pitch": 360, "fwd": far})]


@action("slide", needs="up", ends="crouch", ground=True, ducks=True, sinks=(0.0, .01), hard=True)
def _slide(how, s, armed):
    far = max(1.0, min(4.0, how.get("metres") or 2.2))
    free = {"lh": (.34, -.44, -.80)}
    down = pose(hips=(0, 0, -.80), lean=-32, nod=2, rf=(.10, .86, .0), rt=-10, lf=(.12, .30, .02), lk=(.35, .6, 1), lt=10, rh=(.36, .30, .10), blade=(.4, .6, .5), **free)
    return [(0, s), (.16, pose(hips=(0, .02, -.18), lean=16, lh=(.20, -.30, -.70), rh=(.10, .40, -.40), lf=(.12, .30, 0), rf=(.13, -.36, .06), rt=40, fwd=far * .14)),
            (.36, pose(down, hips=(0, -.02, -.58), lean=-16, fwd=far * .42)), (.52, pose(down, fwd=far * .62)), (.90, pose(down, lean=-24, fwd=far * .92)),
            (1.14, pose(hips=(0, .02, -.62), lean=26, nod=8, lh=(.26, -.10, -.82), rh=(.10, .44, -.40), rf=(.12, .52, 0), lf=(.12, -.10, 0), lt=50, fwd=far * .99)), (1.45, pose(CROUCH, fwd=far))], \
        {"places": [(0, None, None), (.36, None, None), (.52, "ground_back", None), (.90, "ground_back", None), (1.14, None, None)], "low_until": 1.14}


@action("dive", needs="up", ends="lie_front", ground=True, sinks=(.58, .78), lands=.90, hard=True)
def _dive(how, s, armed):
    far = max(1.0, min(3.0, how.get("metres") or 2.0))
    # At somebody's feet it is low, like that of a goalkeeper, and the hands go for the ground.
    top, down, out = (.03, -.30, (.04, .62, .70)) if how.get("at") == "legs" or how.get("to") == "partner" else (.16, 0, (.04, .14, .99))
    return [(0, s), (.27, pose(hips=(0, .08, -.34 + down * .4), lean=40, nod=0, lh=(.24, -.40, -.66), rh=(.24, -.40, -.66), lf=(.12, .24, 0), rf=(.14, -.28, 0), rt=36, fwd=far * .06)),
            (.43, pose(pitch=34, up=.02, hips=(0, 0, down), lean=8 - down * 60, nod=-26, lh=(.04, .56, .78 + down), rh=(.04, .56, .78 + down), lf=(.11, -.10, .02), rf=(.13, -.20, .04), lt=54, rt=54, fwd=far * .28)),
            (.65, pose(pitch=74, up=-.06, hips=(0, 0, down), lean=-4, nod=-34, lh=out, rh=out, lf=(.12, -.10, .04), rf=(.14, -.16, .08), lt=60, rt=60, fwd=far * .62)),
            (.90, pose(ON_FRONT, up=-.74, look=0, nod=-40, lh=(.10, .16, .96), rh=(.10, .16, .96), lf=(.12, -.06, .16), rf=(.15, -.04, .22), fwd=far * .90)),
            (1.17, pose(ON_FRONT, look=0, nod=-30, lh=(.12, .12, .96), rh=(.14, .12, .90), fwd=far)), (1.6, pose(ON_FRONT, fwd=far))], {"flights": [flight(.44, .84, top, last=-.74)]}


# --- attacks ---

HEIGHTS = {"head": "head", "chest": "chest", "legs": "knee"}


def blow(contact, limb, target, reaction, *keys, stop=3, **more):
    """keys: (second, pose, how much of the way to the other one is done). The pose at `contact` is the blow. It arrives at full speed."""
    out = [(t, {**one, "step": done, "aim": max(0.0, 1 - abs(t - contact) * 6)}) for t, one, done in keys]
    return out, {"contact": contact, "limb": limb, "target": target, "reaction": reaction, "stop": stop, **more}


def fighter(s, armed=None):
    return ARMED if weapon(armed) else GUARD


@action("push", needs="up", ends="up", reach=.72, partner=True, attack=True, fingers="open")
def _push(how, s, armed):
    back = pose(GUARD, hips=(0, -.10, -.14), hip_yaw=0, twist=0, lean=0, lh=(-.06, .26, -.14), rh=(-.06, .26, -.14), lf=(.12, .22, 0), rf=(.15, -.24, 0), rt=10)
    hit = pose(GUARD, hips=(0, .22, -.14), hip_yaw=0, twist=0, lean=24, nod=2, lh=(-.14, .99, -.02), rh=(-.14, .99, -.02), lf=(.12, .50, 0), rf=(.15, -.40, 0), rt=48)
    return blow(.36, "rh", "chest", "stumble", (0, s, 0), (.18, back, .1), (.36, hit, 1), (.48, pose(hit, lean=27), 1), (.75, pose(GUARD, hips=(0, .06, -.10), hip_yaw=0, twist=0, lean=12, lh=(.04, .60, -.30), rh=(.04, .60, -.30)), .9), (1.15, s, .6), stop=2)


@action("uppercut", needs="up", ends="guard", reach=.80, partner=True, attack=True)
def _uppercut(how, s, armed):
    g = GUARD
    low = pose(g, hips=(0, .04, -.40), hip_yaw=-40, twist=-36, lean=26, bend=-8, nod=10, rh=(.14, .14, -.70), lh=(-.06, .46, .12), lf=(.12, .46, 0), rf=(.16, -.30, 0), rt=30)
    hit = pose(g, hips=(0, .20, .02), hip_yaw=30, twist=30, lean=-8, bend=8, nod=-10, rh=(-.18, .60, .50), lh=(.14, .20, -.24), lf=(.12, .46, 0), rf=(.12, -.10, 0), lt=16, rt=54)
    return blow(.42, "rh", "head", "knockdown", (0, s, 0), (.16, pose(g, hips=(0, .0, -.22), twist=-24, lean=18, rh=(.10, .20, -.36)), .2), (.28, low, .75), (.42, hit, 1), (.56, pose(hit, rh=(-.16, .44, .74), lean=-12, nod=-18), 1),
                (.80, pose(g, hips=(0, .08, -.06), lean=2, rh=(.0, .40, .10)), .95), (1.2, g, .6), stop=4)


@action("kick_front", needs="up", ends="guard", reach=1.05, partner=True, attack=True)
def _kick_front(how, s, armed):
    g, at = GUARD, HEIGHTS.get(how.get("at"), "chest")
    high = {"head": 1.36, "chest": .98, "knee": .50}[at]
    chamber = pose(g, hips=(0, .10, -.02), hip_yaw=10, twist=-8, lean=-6, nod=6, lf=(.09, .16, 0), ly=30, lt=10, rf=(.10, .34, .74), rt=26, rk=(.2, 1, .9), lh=(-.02, .50, .06), rh=(.14, .10, -.34))
    hit = pose(g, hips=(0, .24, .02), hip_yaw=26, hip_roll=8, twist=-16, lean=-22, nod=2, lf=(.08, .10, 0), ly=44, lt=24, rf=(.0, 1.02, high), rt=-10, rk=(.2, .6, 1), lh=(-.04, .40, .08), rh=(.36, -.36, -.56))
    return blow(.42, "rf", at, motion.reaction("kick_front", how), (0, s, 0), (.16, pose(g, hips=(0, .14, -.12), hip_yaw=-14, lean=14, lf=(.11, .34, 0), rt=50), .35), (.29, chamber, .8), (.42, hit, 1),
                (.52, pose(hit, lean=-24), 1), (.68, chamber, 1), (.90, pose(g, hips=(0, .06, -.12), rf=(.18, -.12, .06), rt=30), .9), (1.2, g, .8), stop=4)


@action("kick_jump", needs="up", ends="guard", reach=1.10, partner=True, attack=True, hard=True)
def _kick_jump(how, s, armed):
    g = GUARD
    low = pose(g, hips=(0, .04, -.34), hip_yaw=-10, lean=34, nod=2, lh=(.20, -.44, -.64), rh=(.22, -.48, -.64), lf=(.12, .30, 0), rf=(.15, -.26, 0), rt=36)
    off = pose(g, hips=(0, .10, .0), hip_yaw=6, lean=10, nod=0, lh=(.10, .56, .30), rh=(.26, .10, .20), lf=(.11, -.18, 0), lt=52, rf=(.12, .36, .56), rt=30)
    hit = pose(g, up=.50, hips=(0, .06, 0), hip_yaw=62, hip_roll=20, twist=-28, lean=-34, nod=2, lh=(-.10, .40, .14), rh=(.44, -.40, -.36), lf=(.10, .16, .52), lk=(.6, 1, .4), lt=36, rf=(-.02, 1.08, 1.02), rt=-14, rk=(.6, .5, .9))
    down = pose(g, up=.10, hip_yaw=14, lean=6, lh=(.44, .40, .10), rh=(.50, .0, .06), lf=(.13, .10, .12), rf=(.16, .30, .16), lt=20, rt=10)
    land = pose(g, hips=(0, .02, -.38), lean=34, nod=8, lh=(.24, .30, -.44), rh=(.30, .16, -.50), lf=(.14, -.20, 0), lt=30, rf=(.15, .36, 0), rt=0)
    return blow(.66, "rf", "chest" if how.get("at") != "head" else "head", "thrown_back", (0, s, 0), (.26, low, .12), (.40, off, .40), (.55, pose(hit, up=.44, rf=(.10, .50, .80), lean=-14, rk=(.5, 1, .8)), .82), (.66, hit, 1), (.78, pose(hit, up=.40, rf=(.02, .96, .92)), 1),
                (.96, down, 1), (1.08, land, 1), (1.6, g, .9), stop=4, flights=[flight(.42, 1.02, .50)])


@action("sweep", needs="any", ends="crouch", reach=.92, partner=True, attack=True, hard=True)
def _sweep(how, s, armed):
    low = lambda turn, **more: pose(**{**dict(turn=turn, hips=(-.06, 0, -.60), lean=34, nod=16, lf=(.08, .06, 0), lt=46, ly=20, rk=(.7, .7, .3), rh=(.50, -.20, -.10), lh=(.44, .36, -.84), blade=(.7, -.5, .3)), **more})
    # The leg is out for a long time before and after it hits, or nobody would see what has happened.
    round_ = [(0, s, 0), (.24, pose(CROUCH, hips=(0, -.04, -.52), lean=38, twist=30, hip_yaw=12, rh=(-.20, .50, -.40), lh=(.40, .30, -.72)), .2), (.42, low(-100, rf=(.52, .40, .06), rt=10), .5), (.58, low(-225, rf=(.40, .82, .05), rt=10), .85),
              (.72, low(-345, rf=(.02, 1.06, .05), rt=4), 1), (.86, low(-386, rf=(-.20, 1.0, .04), rt=8), 1), (1.04, low(-394, rf=(-.24, .92, .04), rt=8), 1), (1.24, pose(CROUCH, turn=-374, hips=(0, -.06, -.52), rf=(.22, .16, .04), rt=20), .95), (1.5, pose(CROUCH, turn=-360), .9)]
    return blow(.72, "rf", "ankle", "swept", *round_, stop=3, places=[(0, None, None), (.24, None, None), (.42, "ground_side", None), (1.04, "ground_side", None), (1.24, None, None)])


# --- attacks with a blade, a staff or a bat in the right hand ---

def _cut(how, s, contact, hit_reaction, *keys, **more):
    at = HEIGHTS.get(how.get("at"), "chest")
    low = {"head": 0, "chest": 0, "knee": -.20}[at]
    keys = [(t, {**one, "hips": (*one["hips"][:2], one["hips"][2] + low * min(1, t / contact) * (1 if t < contact + .3 else .4)), "lean": one["lean"] + (14 if low else 0) * min(1, t / contact)}, done) for t, one, done in keys]
    reaction = motion.FORCE.get(how.get("manner"), hit_reaction)
    return blow(contact, "rh", at, reaction, (0, s, 0), *keys, with_thing=True, **more)


@action("slash", needs="up", ends="guard", reach=1.45, partner=True, attack=True, armed=True)
def _slash(how, s, armed):
    a = ARMED
    if how.get("side") == "left":  # backhand, from its left to its right
        return _cut(how, s, .46, "hit_heavy", (.24, pose(a, hips=(0, -.06, -.18), hip_yaw=34, twist=40, lean=4, look=-24, rh=(-.62, .26, .12), blade=(-.80, -.55, .35), rf=(.11, .26, 0), lf=(.15, -.36, 0)), .05),
                    (.37, pose(a, hips=(0, .08, -.20), hip_yaw=20, twist=22, lean=12, look=-8, rh=(-.46, .66, .12), blade=(-.95, .25, .14), rf=(.11, .56, 0), lf=(.15, -.44, 0), lt=34), .7),
                    (.46, pose(a, hips=(0, .18, -.20), hip_yaw=6, twist=-2, lean=16, rh=(.04, .95, .06), blade=(.05, 1, .02), rf=(.11, .60, 0), lf=(.15, -.50, 0), lt=44, lh=(.40, -.30, -.50)), 1),
                    (.56, pose(a, hips=(0, .20, -.20), hip_yaw=-10, twist=-26, lean=15, rh=(.60, .68, .0), blade=(.96, .20, -.05), rf=(.11, .60, 0), lf=(.15, -.50, 0), lt=46, lh=(.46, -.40, -.40)), 1),
                    (.72, pose(a, hips=(0, .16, -.18), hip_yaw=-16, twist=-34, lean=12, rh=(.72, .24, -.12), blade=(.72, -.66, -.16), rf=(.11, .58, 0), lf=(.15, -.46, 0), lt=40, lh=(.44, -.30, -.44)), 1), (.92, pose(a, hips=(0, .08, -.15), hip_yaw=0, twist=-8, rh=(.36, .46, -.36), blade=(.40, .70, .35)), .95), (1.3, a, .75), two=False)
    return _cut(how, s, .46, "hit_heavy", (.24, pose(a, hips=(0, -.08, -.18), hip_yaw=-24, twist=-44, lean=2, look=30, rh=(.44, -.14, .26), blade=(.45, -.75, .50), lf=(.15, -.36, 0), rf=(.11, .30, .04)), .05),
                (.37, pose(a, hips=(0, .06, -.21), hip_yaw=8, twist=-26, lean=12, look=10, rh=(.56, .40, .14), blade=(.94, -.20, .20), rf=(.11, .58, 0), lf=(.15, -.44, 0), lt=30), .7),
                (.46, pose(a, hips=(0, .18, -.21), hip_yaw=26, twist=12, lean=18, rh=(.06, .95, .08), blade=(.10, 1, .02), rf=(.11, .62, 0), lf=(.15, -.50, 0), lt=44, ly=-20), 1),
                (.56, pose(a, hips=(0, .20, -.21), hip_yaw=36, twist=36, lean=18, look=-10, rh=(-.52, .66, -.06), blade=(-.94, .30, -.08), rf=(.11, .62, 0), lf=(.15, -.50, 0), lt=48, ly=-24), 1),
                (.72, pose(a, hips=(0, .18, -.20), hip_yaw=38, twist=46, lean=16, look=-16, rh=(-.66, .24, -.26), blade=(-.74, -.60, -.24), rf=(.11, .62, 0), lf=(.15, -.46, 0), lt=44, ly=-20), 1), (.95, pose(a, hips=(0, .08, -.16), hip_yaw=26, twist=24, rh=(-.34, .48, -.44), blade=(-.40, .70, .20)), .95), (1.35, a, .75))


@action("chop", needs="up", ends="guard", reach=1.40, partner=True, attack=True, armed=True)
def _chop(how, s, armed):
    a = ARMED
    return _cut(how, s, .50, "knockdown", (.28, pose(a, hips=(0, -.10, -.02), hip_yaw=8, twist=2, lean=-14, nod=-6, rh=(-.06, .10, .92), blade=(.02, -.80, .55), rf=(.11, .30, .12), lf=(.15, -.28, 0), lt=8), .05),
                (.41, pose(a, hips=(0, .08, -.10), lean=6, nod=0, rh=(-.10, .56, .82), blade=(.0, .30, .95), rf=(.11, .60, .02), lf=(.15, -.40, 0), lt=34), .7),
                (.50, pose(a, hips=(0, .20, -.24), hip_yaw=22, twist=14, lean=26, nod=8, rh=(-.12, .92, .16), blade=(.0, .98, .10), rf=(.11, .64, 0), lf=(.15, -.50, 0), lt=46), 1),
                (.62, pose(a, hips=(0, .22, -.32), hip_yaw=22, twist=16, lean=40, nod=16, rh=(-.12, .74, -.52), blade=(.0, .86, -.50), rf=(.11, .64, 0), lf=(.15, -.50, 0), lt=50), 1), (.85, pose(a, hips=(0, .20, -.30), lean=36, nod=12, rh=(-.12, .70, -.54), blade=(.0, .90, -.44), rf=(.11, .62, 0), lf=(.15, -.46, 0), lt=46), 1),
                (1.4, a, .75), stop=4)


@action("rising_cut", needs="up", ends="guard", reach=1.40, partner=True, attack=True, armed=True)
def _rising_cut(how, s, armed):
    a = ARMED
    return _cut(how, s, .46, "thrown_back", (.24, pose(a, hips=(0, -.04, -.36), hip_yaw=-18, twist=-38, lean=30, nod=8, rh=(.36, -.10, -.82), blade=(.30, -.80, -.45), rf=(.11, .34, 0), lf=(.15, -.36, 0), lt=30), .1),
                (.37, pose(a, hips=(0, .10, -.30), hip_yaw=6, twist=-16, lean=22, rh=(.26, .46, -.72), blade=(.35, .62, -.68), rf=(.11, .58, 0), lf=(.15, -.44, 0), lt=38), .7),
                (.46, pose(a, hips=(0, .20, -.14), hip_yaw=24, twist=12, lean=6, nod=0, rh=(.02, .94, .02), blade=(.0, 1, .10), rf=(.11, .60, 0), lf=(.15, -.50, 0), lt=48), 1),
                (.57, pose(a, hips=(0, .20, -.04), hip_yaw=34, twist=26, lean=-8, nod=-12, rh=(-.24, .52, .78), blade=(-.20, .30, .93), rf=(.11, .58, 0), lf=(.15, -.46, 0), lt=52), 1), (.76, pose(a, hips=(0, .16, -.04), hip_yaw=34, twist=30, lean=-10, nod=-12, rh=(-.28, .34, .84), blade=(-.25, -.10, .95), rf=(.11, .56, 0), lf=(.15, -.42, 0), lt=46), 1),
                (1.4, a, .75))


@action("thrust", needs="up", ends="guard", reach=1.60, partner=True, attack=True, armed=True)
def _thrust(how, s, armed):
    a = ARMED
    return _cut(how, s, .42, "hit_heavy", (.22, pose(a, hips=(0, -.14, -.20), hip_yaw=-10, twist=-34, lean=2, look=20, rh=(.16, -.22, -.18), blade=(-.02, 1, .08), rf=(.11, .30, .06), lf=(.15, -.36, 0)), .05),
                (.42, pose(a, hips=(0, .32, -.30), hip_yaw=34, twist=28, lean=20, nod=0, rh=(-.06, .99, .0), blade=(.0, 1, .0), rf=(.11, .82, 0), lf=(.14, -.56, 0), lt=52, ly=-26, lh=(.48, -.62, -.10)), 1),
                (.56, pose(a, hips=(0, .34, -.31), hip_yaw=36, twist=30, lean=21, rh=(-.06, .99, -.02), blade=(.0, 1, .0), rf=(.11, .82, 0), lf=(.14, -.56, 0), lt=54, ly=-26, lh=(.50, -.66, -.06)), 1),
                (.85, pose(a, hips=(0, .10, -.18), hip_yaw=20, twist=4, lean=10, rh=(-.02, .50, -.36), blade=(.0, .95, .25), rf=(.11, .46, 0), lf=(.15, -.36, 0)), .9), (1.25, a, .7), two=False)


@action("spin_slash", needs="up", ends="guard", reach=1.40, partner=True, attack=True, armed=True, hard=True)
def _spin_slash(how, s, armed):
    a = ARMED
    return _cut(how, s, .72, "thrown_back", (.20, pose(a, hips=(0, -.02, -.22), hip_yaw=20, twist=34, lean=12, rh=(-.50, .40, -.10), blade=(-.80, .30, .30)), 0),
                (.40, pose(a, turn=130, hips=(0, .04, -.18), look=40, twist=-10, lean=10, rh=(.40, .40, .0), blade=(.85, -.30, .15), rf=(.12, .10, .10), lf=(.10, .04, 0), lt=30, rt=30), .35),
                (.58, pose(a, turn=268, hips=(0, .06, -.18), look=40, twist=-30, lean=12, rh=(.56, .30, .08), blade=(.90, -.35, .15), rf=(.13, .40, .06), lf=(.13, -.20, 0), lt=36), .75),
                (.72, pose(a, turn=360, hips=(0, .20, -.22), hip_yaw=22, twist=10, lean=18, rh=(.06, .95, .06), blade=(.10, 1, .02), rf=(.11, .62, 0), lf=(.15, -.50, 0), lt=46), 1),
                (.84, pose(a, turn=360, hips=(0, .20, -.22), hip_yaw=34, twist=38, lean=18, rh=(-.54, .62, -.06), blade=(-.94, .28, -.08), rf=(.11, .62, 0), lf=(.15, -.50, 0), lt=48), 1),
                (1.02, pose(a, turn=360, hips=(0, .18, -.20), hip_yaw=36, twist=46, lean=16, rh=(-.66, .24, -.24), blade=(-.74, -.60, -.24), rf=(.11, .60, 0), lf=(.15, -.46, 0), lt=44), 1), (1.6, pose(a, turn=360), .75), stop=4)


@action("parry", needs="up", ends="guard", armed=True)
def _parry(how, s, armed):
    up = pose(ARMED, hips=(0, -.12, -.20), hip_yaw=10, twist=-6, lean=0, nod=12, rh=(.10, .58, .20), blade=(-.92, .18, .42), rf=(.11, .24, 0), lf=(.15, -.40, 0), lt=28)
    return [(0, s), (.16, up), (.34, pose(up, hips=(0, -.18, -.23), lean=-4, rh=(.10, .46, .20))), (.62, up), (1.05, ARMED)], {"snaps": (.16,)}


# --- being hit, falling ---

@action("stumble", face="hurt", ends="up", begin=.08)
def _stumble(how, s, armed):
    g = GUARD
    return [(0, s), (.08, pose(HURT, lean=-16, nod=-18, shrug=.4)), (.26, pose(HURT, fwd=-.32, hips=(0, -.14, -.10), lean=-22, nod=-14, lh=(.62, .50, .16), rh=(.66, .36, .06), rf=(.16, -.42, .08), lf=(.13, .26, 0), rt=20)),
            (.46, pose(HURT, fwd=-.62, hips=(0, -.10, -.14), lean=-10, nod=-4, look=0, lh=(.70, .26, .24), rh=(.70, .30, -.06), lf=(.14, -.22, .06), rf=(.16, -.10, 0))), (.68, pose(g, fwd=-.86, hips=(0, -.08, -.20), lean=22, nod=12, lh=(.40, .40, -.36), rh=(.40, .30, -.40), rf=(.17, -.40, 0), lf=(.14, .22, 0), rt=26)),
            (.95, pose(g, fwd=-.90, hips=(0, -.02, -.14), lean=16, nod=8)), (1.35, {**layer(s), "fwd": -.90})]


@action("swept", face="hurt", stay=True, ends="lie_back", lands=.44, ground=True, begin=.07)
def _swept(how, s, armed):
    """The feet are kicked away: they fly up, and the back comes down where the body stood."""
    return [(0, s), (.09, pose(hips=(0, -.06, -.02), lean=16, nod=16, shrug=.6, lh=(.50, .50, .10), rh=(.56, .40, .0), lf=(.12, .50, .10), rf=(.16, .20, .06), lt=-10, rt=0)),
            (.20, pose(pitch=-34, up=-.03, lean=20, nod=30, shrug=.6, lh=(.70, .44, .46), rh=(.74, .36, .30), lf=(.13, .56, .46), rf=(.18, .40, .36), lt=10, rt=16, fwd=-.10)),
            (.32, pose(pitch=-68, up=-.26, lean=14, nod=34, lh=(.80, .30, .50), rh=(.84, .20, .36), lf=(.15, .46, .56), rf=(.20, .34, .42), lt=20, rt=24, fwd=-.22)),
            (.44, pose(ON_BACK, lean=0, nod=20, lh=(.84, .04, .24), rh=(.86, .02, .10), lf=(.16, .34, .54), rf=(.20, .24, .40), fwd=-.30)), (.54, pose(ON_BACK, up=-.70, lean=8, nod=26, lh=(.80, .12, .10), rh=(.82, .10, .0), lf=(.16, .24, .40), rf=(.21, .18, .34), fwd=-.32)),
            (.68, pose(ON_BACK, nod=2, lh=(.80, .02, .0), rh=(.84, .02, -.10), lf=(.15, .04, .10), rf=(.20, .08, .24), fwd=-.34)), (1.2, pose(ON_BACK, lh=(.74, .04, -.14), rh=(.80, .04, -.22), fwd=-.34))], {"flights": [flight(.10, .43, .015, last=-.79)]}


@action("trip", gaze=0, needs="up", face="hurt", stay=True, ends="lie_front", lands=.62, ground=True, begin=.10)
def _trip(how, s, armed):
    far = how.get("metres") or 1.0
    return [(0, s), (.14, pose(hips=(0, .10, -.04), lean=30, nod=-6, shrug=.5, lh=(.30, .66, .10), rh=(.40, .40, -.10), lf=(.12, .10, 0), rf=(.13, -.40, .16), rt=50, fwd=far * .14)),
            (.32, pose(pitch=24, hips=(0, .10, -.10), lean=34, nod=-20, shrug=.5, lh=(.30, .90, .30), rh=(.36, .86, .14), lf=(.12, -.10, .02), rf=(.13, -.30, .16), lt=46, rt=54, fwd=far * .42)),
            (.48, pose(pitch=56, up=-.24, lean=14, nod=-34, lh=(.26, .90, .20), rh=(.30, .90, .10), lf=(.12, -.02, .04), rf=(.14, -.06, .12), lt=60, rt=60, fwd=far * .70)),
            (.62, pose(ON_FRONT, pitch=78, up=-.66, lean=-6, nod=-36, look=0, lh=(.34, .62, .30), rh=(.38, .58, .20), lf=(.13, .02, .10), rf=(.16, .06, .26), fwd=far * .92)), (.78, pose(ON_FRONT, nod=-24, look=16, lh=(.46, .20, .50), rh=(.52, .16, .40), lf=(.13, .04, .16), rf=(.18, .08, .30), fwd=far * .98)),
            (1.1, pose(ON_FRONT, fwd=far)), (1.4, pose(ON_FRONT, fwd=far))]


@action("collapse", gaze=0, face="hurt", stay=True, ends="lie_front", lands=1.42, ground=True, begin=.30)
def _collapse(how, s, armed):
    return [(0, s), (.34, pose(hips=(0, -.03, -.18), lean=16, nod=30, lh=(.12, .12, -.92), rh=(.12, .12, -.92), lf=(.12, .08, 0), rf=(.13, -.10, 0), rt=26)), (.62, pose(KNEES, hips=(0, -.06, -.50), lean=8, nod=16, lt=80, rt=80, lh=(.14, .10, -.92), rh=(.14, .10, -.92))),
            (1.0, pose(KNEES, hips=(0, -.10, -.52), lean=18, nod=34, bend=5, lt=80, rt=80, lh=(.12, .20, -.90), rh=(.12, .20, -.90))), (1.24, pose(pitch=40, up=-.42, hips=(0, 0, -.10), lean=18, nod=20, lh=(.20, .30, -.80), rh=(.20, .30, -.80), lf=(.11, .10, .30), rf=(.11, .10, .30), lt=66, rt=66, fwd=.26)),
            (1.42, pose(ON_FRONT, pitch=80, lh=(.30, .20, -.60), rh=(.50, .20, .20), lf=(.12, .02, .06), fwd=.52)), (1.56, pose(ON_FRONT, up=-.75, lh=(.30, .14, -.70), rh=(.56, .14, .30), fwd=.56)), (2.0, pose(ON_FRONT, lh=(.30, .06, -.80), fwd=.58))]


# --- ball games ---

@action("kick_ball", needs="up", ends="up", release=.44, reach=6.0)
def _kick_ball(how, s, armed):
    e = POSTURES["stand"]
    back = pose(e, hips=(0, .06, -.10), hip_yaw=-26, twist=30, lean=10, nod=16, lh=(.66, .36, .20), rh=(.40, -.44, -.50), lf=(.13, .30, 0), ly=16, rf=(.18, -.66, .52), rk=(.4, 1, .3), rt=56)
    hit = pose(e, hips=(0, .16, -.10), hip_yaw=10, twist=-8, lean=2, nod=20, lh=(.72, .10, .10), rh=(.36, .10, -.60), lf=(.13, .28, 0), ly=22, rf=(.05, .50, .10), rt=44)
    through = pose(e, hips=(0, .22, .0), hip_yaw=30, twist=-30, lean=-14, nod=6, lh=(.10, .72, -.10), rh=(.56, -.40, -.30), lf=(.12, .24, 0), lt=26, rf=(-.08, .90, .86), rt=40)
    return [(0, s), (.16, pose(e, hips=(0, .04, -.06), lean=8, nod=14, lf=(.13, .30, .06), rf=(.14, -.26, 0), rt=30, lh=(.36, .30, -.60), rh=(.30, -.10, -.80))), (.32, back), (.44, hit), (.58, through), (.72, pose(through, rf=(-.06, .86, .96), lean=-16)),
            (1.0, pose(e, hips=(0, .10, -.06), lean=6, rf=(.12, .30, .10), lf=(.13, .04, 0))), (1.4, e)], {"snaps": (.44,)}


@action("overhead_kick", needs="up", ends="lie_back", release=.66, lands=1.02, stay=True, ground=True, hard=True, sinks=(.6, .8), reach=6.0)
def _overhead_kick(how, s, armed):
    return [(0, s), (.28, pose(hips=(0, -.06, -.34), lean=20, nod=-16, lh=(.24, -.40, -.66), rh=(.24, -.40, -.66), lf=(.13, .10, 0), rf=(.14, -.08, 0), rt=20)),
            (.42, pose(pitch=-26, hips=(0, .0, .02), lean=-10, nod=-20, lh=(.40, .40, .70), rh=(.40, .40, .70), lf=(.11, .56, .56), rf=(.12, -.06, .02), rt=50, lt=20, fwd=-.10)),
            (.55, pose(pitch=-66, up=.34, lean=14, nod=14, lh=(.76, -.10, .20), rh=(.76, -.10, .20), lf=(.10, .60, .96), rf=(.12, .20, .30), lt=20, rt=40, fwd=-.24)),
            (.66, pose(pitch=-92, up=.40, lean=26, nod=30, lh=(.80, -.30, .0), rh=(.80, -.30, .0), lf=(.12, .30, .40), rf=(.03, .62, 1.40), lt=30, rt=30, rk=(.2, 1, .3), fwd=-.34)),
            (.80, pose(pitch=-100, up=.16, lean=20, nod=34, lh=(.70, -.44, .0), rh=(.70, -.44, .0), lf=(.12, .24, .30), rf=(.06, .70, 1.10), rt=40, fwd=-.42)),
            (1.02, pose(ON_BACK, lean=10, nod=28, lh=(.70, -.10, .0), rh=(.70, -.10, .0), lf=(.13, .30, .36), rf=(.14, .40, .62), fwd=-.50)), (1.16, pose(ON_BACK, up=-.72, lean=8, nod=26, lf=(.13, .24, .30), rf=(.15, .28, .44), fwd=-.52)), (1.5, pose(ON_BACK, fwd=-.52)), (1.8, pose(ON_BACK, fwd=-.52))], \
        {"flights": [flight(.43, .98, .44, last=-.79)], "snaps": (.66,)}


@action("bat", needs="up", ends="up", armed=True, release=.52, reach=6.0)
def _bat(how, s, armed):
    """A swing at a ball, with a bat in both hands."""
    side = pose(hips=(0, 0, -.16), hip_yaw=-58, twist=-18, look=62, lean=16, nod=8, rh=(-.02, .40, -.62), lh=(-.26, .36, -.50), blade=(.10, -.35, -.92), lf=(.12, .22, 0), rf=(.14, -.20, 0))
    return [(0, s), (.16, side), (.34, pose(side, hips=(0, -.06, -.18), twist=-36, rh=(.10, -.20, .10), lh=(-.30, .10, .16), blade=(.2, -.45, .85), lf=(.12, .34, .10))), (.52, pose(side, hips=(0, .14, -.24), hip_yaw=-20, twist=0, look=30, lean=24, nod=24, rh=(-.04, .66, -.64), lh=(-.20, .60, -.50), blade=(.0, .42, -.90), lf=(.12, .52, 0), rf=(.14, -.30, 0), rt=30)),
            (.66, pose(side, hips=(0, .18, -.16), hip_yaw=6, twist=26, look=0, lean=6, nod=0, rh=(-.20, .80, .30), lh=(-.30, .60, .36), blade=(-.10, .70, .70), lf=(.12, .52, 0), rf=(.14, -.34, 0), rt=46)), (.86, pose(side, hips=(0, .14, -.10), hip_yaw=16, twist=40, look=-10, lean=-6, nod=-8, rh=(-.40, .40, .74), lh=(-.20, .20, .70), blade=(-.55, -.50, .66), lf=(.12, .46, 0), rf=(.14, -.24, 0), rt=40)),
            (1.6, ARMED)], {"snaps": (.52,)}


# --- animals ---

def _animals():
    """The same words for a body on four legs, for birds and for bodies without legs. What is missing here is played by the nearest word."""
    import beasts
    p, rest = beasts.pose, beasts.REST

    def words(table):
        def word(name, **told):
            def keep(make):
                def build(how, posture, armed):
                    s = table.postures.get(posture, rest)
                    keys, more = make(how, s), {}
                    if isinstance(keys, tuple):
                        keys, more = keys
                    pace = how["seconds"] / keys[-1][0] if name == "rise" and how.get("seconds") else 1.0 if told.get("exact") and how.get("seconds") else motion.pace(name, how, posture)
                    keys = [(round(t * pace, 4), one) for t, one in keys]
                    out = {"library": True, "own": True, **told, **more, "keys": keys, "seconds": keys[-1][0]}
                    for fact in ("contact",):
                        if fact in out:
                            out[fact] *= pace
                    if out.get("ends") in (None, "same"):
                        out["ends"] = posture
                    if out["ends"] == "up":
                        out["ends"] = "guard" if posture == "guard" else "stand"
                    return out
                table.LIBRARY[name] = build
                return make
            return keep
        return word

    def on(under, **change):
        """Head, ears and tail on top of a posture."""
        out = dict(under)
        for name, value in change.items():
            out[name] = under[name] + value if name in ("crane", "nod", "look", "tilt", "bend", "lean", "arch", "hip_roll", "twist") else tuple(a + b for a, b in zip(under[name], value)) if name == "hips" else value
        return out

    for table in {id(one): one for one in beasts.REPERTOIRES.values()}.values():
        table.LIBRARY["sneak"] = lambda how, posture, armed, table=table: {**table.MOVES["walk"], "low": True, "natural": 2.4, "ends": "stand"}
        table.LIBRARY["stagger"] = lambda how, posture, armed, table=table: {**table.MOVES["walk"], "weak": True, "natural": 2.2, "hard": True, "ends": "stand"}
    four = beasts.REPERTOIRES["four_legs"]
    low = four.postures["guard"]
    crouch = p(hips=(0, -.02, -.34), lean=4, arch=8, crane=-22, nod=6, lh=(.04, .14, 0), rh=(.04, .04, 0), lf=(.07, .10, 0), rf=(.07, .16, 0), lt=-30, rt=-30, ears=-.4, tail=-4)
    # lt and rt lay the hind foot down with its heel, so the knee stays beside the belly.
    sit = p(hips=(0, -.10, -.56), lean=-36, arch=16, lf=(.12, .34, 0), rf=(.12, .34, 0), lt=-150, rt=-150, lh=(0, -.10, 0), rh=(0, -.10, 0), crane=6, tail=-6, ears=.5)
    belly = p(hips=(0, -.02, -.70), lean=-2, arch=6, crane=8, nod=6, lh=(.04, .46, 0), rh=(.04, .40, 0), lf=(.16, .36, 0), rf=(.16, .40, 0), lt=-160, rt=-160, ears=.2, tail=-14)
    curl = p(hips=(.02, 0, -.72), lean=2, arch=16, bend=70, crane=-26, nod=34, look=62, tilt=18, lh=(.02, .24, 0), rh=(.10, .12, 0), lf=(.10, .46, 0), rf=(.22, .34, 0), lt=-160, rt=-160, ears=-.5, tail=-20, wag=78)
    four.postures |= {"crouch": crouch, "kneel": sit, "knees": belly, "sit": sit, "long_sit": sit, "fours": rest, "lie_front": belly, "curl": curl}
    word = words(four)

    word("stay")(lambda how, s: [(0, s), (.7, on(s, look=8, crane=2, ears=.6)), (1.5, s)])
    word("look", stay=True)(lambda how, s: [(0, s), (.35, on(s, crane=14 if how.get("to") == "up" else -10 if how.get("to") == "down" else 5, ears=1)), (1.4, on(s, crane=12 if how.get("to") == "up" else -8 if how.get("to") == "down" else 4, ears=.8))])
    word("nod")(lambda how, s: [(0, s), (.2, on(s, crane=6, nod=-8)), (.45, on(s, crane=-10, nod=14)), (.7, on(s, crane=3)), (1.05, s)])
    word("shake_head")(lambda how, s: [(0, s), *((.12 + .12 * n, on(s, crane=-4, tilt=(-30, 30)[n % 2], look=(-14, 14)[n % 2], ears=(-1, 1)[n % 2])) for n in range(6)), (1.15, s)])

    @word("shiver", stay=True, exact=True, tremble=.012)
    def _(how, s):
        long, cold = how.get("seconds") or 2.0, on(s, arch=12, crane=-14, nod=12, ears=-1, tail=-20, hips=(0, 0, -.05))
        return [(0, s), (.4, cold), *((.7 + .35 * n, on(cold, crane=(-3, 3)[n % 2])) for n in range(int((long - .7) / .35) + 1))]
    word("cry", stay=True)(lambda how, s: [(0, s), (.4, on(s, crane=-20, nod=20, ears=-1, tail=-20)), (.9, on(s, crane=-10, nod=2, ears=-1, tail=-20, jaw=.3)), (1.5, on(s, crane=-20, nod=20, ears=-1, tail=-20)), (2.4, on(s, crane=-18, nod=18, ears=-1, tail=-20))])
    word("listen")(lambda how, s: [(0, s), (.25, on(s, crane=12, tilt=18, ears=1)), (.9, on(s, crane=12, tilt=20, ears=1)), (1.1, on(s, crane=12, tilt=-16, ears=1)), (1.6, on(s, crane=10, tilt=-16, ears=1)), (1.9, s)])
    word("sniff")(lambda how, s: [(0, s), (.35, on(s, lean=4, crane=-26, nod=14, ears=.7)), *((.5 + .13 * n, on(s, lean=4, crane=(-23, -28)[n % 2], nod=(12, 17)[n % 2], ears=.7)) for n in range(8)), (1.9, on(s, crane=2, ears=.8))])
    word("admire", stay=True)(lambda how, s: [(0, s), (.4, on(s, lean=5, crane=-34, nod=26, ears=.7)), (.75, on(s, lean=5, crane=-30, nod=22, ears=.7)), (1.05, on(s, lean=5, crane=-36, nod=28, look=8, ears=.7)), (1.9, on(s, lean=5, crane=-32, nod=24, ears=.7))])
    word("eat")(lambda how, s: [(0, s), (.4, on(s, lean=7, crane=-42, nod=36)), *((.6 + .22 * n, on(s, lean=7, crane=(-38, -42)[n % 2], nod=36, jaw=(.5, .1)[n % 2])) for n in range(7)), (2.5, s)])
    word("drink")(lambda how, s: [(0, s), (.4, on(s, lean=7, crane=-42, nod=36)), *((.6 + .2 * n, on(s, lean=7, crane=-42, nod=36, jaw=(.3, .05)[n % 2])) for n in range(7)), (2.4, s)])
    word("shout")(lambda how, s: [(0, s), (.35, on(s, crane=-8, nod=12, ears=-1)), (.6, on(s, lean=-6, crane=26, nod=-52, jaw=.9, ears=-1, tail=20)), (1.3, on(s, lean=-6, crane=28, nod=-54, jaw=.8, ears=-1, tail=20)), (1.6, s)])
    word("hug", close=.62, contact=.8, touch=True, stay=True, partner=True)(lambda how, s: [(0, s), (.8, {**on(s, crane=-4, nod=4, look=16, tilt=16, ears=-.4, tail=20, wag=16), "step": 1}), (1.1, {**on(s, crane=2, nod=0, look=22, tilt=22, ears=-.4, tail=20, wag=-16), "step": 1}), (1.4, {**on(s, crane=-6, nod=6, look=14, tilt=12, ears=-.4, tail=20, wag=16), "step": 1}), (2.2, {**on(s, crane=0, look=20, tilt=20, ears=-.4, tail=20, wag=-10), "step": 1})])
    word("crouch", ends="crouch")(lambda how, s: [(0, s), (.45, crouch), (.75, crouch)])
    word("duck", ends="crouch")(lambda how, s: [(0, s), (.20, p(crouch, hips=(0, -.06, -.46), crane=-34, nod=14, ears=-1)), (.62, p(crouch, hips=(0, -.06, -.46), crane=-34, nod=14, ears=-1)), (.95, crouch)])
    word("sit", ends="sit")(lambda how, s: [(0, s), (.4, p(hips=(0, -.06, -.24), lean=-12, arch=10, lf=(.08, .12, 0), rf=(.08, .12, 0), lt=-40, rt=-40)), (.95, p(sit, hips=(0, -.10, -.59))), (1.7, sit)])
    word("lie_down", ends="lie_front")(lambda how, s: [(0, s), (.55, crouch if s is not sit else sit), (1.2, p(belly, hips=(0, -.02, -.62), crane=0)), (1.8, belly), (2.6, belly)])
    word("curl_up", ends="curl")(lambda how, s: [(0, s), (.5, p(hips=(0, 0, -.16), bend=30, look=30, crane=-12, nod=16, lh=(.02, .10, .06), lf=(.05, .10, 0), tail=0, wag=30)), (1.0, p(crouch, hips=(.01, 0, -.40), bend=42, look=38, crane=-20, lf=(.09, .28, 0), rf=(.16, .22, 0), lt=-90, rt=-90)), (1.7, p(curl, crane=-20)), (2.65, curl)])
    word("rise", ends="up")(lambda how, s: [(0, s), (.35, on(s, crane=14, nod=-6, ears=.6)), (.62, p(crouch, hips=(0, 0, -.44), lf=(.09, .26, 0), rf=(.12, .22, 0), lt=-90, rt=-90)), (.9, p(hips=(0, .02, -.26), lean=10, arch=6, crane=2, lh=(.02, .10, 0))), (1.3, p(hips=(0, -.03, -.04), lean=-6, crane=8, tail=10)), (1.6, rest)])
    word("relax", ends="stand")(lambda how, s: [(0, s), (.9, rest)])
    word("guard", ends="guard")(lambda how, s: [(0, s), (.55, low)])
    word("roll")(lambda how, s: [(0, s), (.3, crouch), (.6, p(hips=(0, 0, -.55), hip_roll=80, crane=-20)), (.8, p(hips=(0, 0, -.5), hip_roll=190, crane=-20)), (1.0, p(hips=(0, 0, -.5), hip_roll=300, crane=-20)), (1.5, p(hip_roll=360))])

    @word("leap", ends="up", hard=True)
    def _(how, s):
        far = max(.8, min(5.0, how.get("metres") or 2.2))
        air = dict(crane=2, ears=-1, tail=26, curl=.1)
        return [(0, s), (.28, p(hips=(0, -.10, -.32), arch=18, crane=-12, tail=-6, ears=.5)), (.42, p(up=.18, lean=-22, arch=-10, lh=(.03, .60, .60), rh=(.03, .66, .66), lf=(.04, -.52, .02), rf=(.04, -.60, .02), lt=60, rt=60, fwd=far * .14, **air)),
                (.70, p(up=.52, lean=0, arch=-14, lh=(.03, .70, .60), rh=(.03, .78, .60), lf=(.05, -.66, .44), rf=(.05, -.72, .48), lt=60, rt=60, fwd=far * .52, **air)), (.96, p(up=.10, lean=16, arch=4, lh=(.02, .34, .02), rh=(.02, .26, .04), lf=(.05, -.10, .44), rf=(.05, -.16, .50), fwd=far * .88, **air)),
                (1.12, p(hips=(0, .04, -.22), lean=6, arch=14, crane=4, fwd=far * .98)), (1.7, p(fwd=far))], {"flights": [(.36, .42, .98, 1.04, 0, 0, .52)]}

    @word("hop_back", ends="same")
    def _(how, s):
        far = how.get("metres") or 1.0
        return [(0, s), (.14, on(s, hips=(0, .04, -.16), arch=10)), (.34, {**p(up=.20, lean=-10, arch=14, crane=10, ears=-1, tail=-10, lh=(.02, .20, .30), rh=(.02, .14, .34), lf=(.04, .10, .16), rf=(.04, .06, .20)), "fwd": -far * .55}), (.52, {**on(crouch), "fwd": -far * .95}), (1.05, {**on(s), "fwd": -far})]
    word("trip", face="hurt", ends="lie_front", stay=True, lands=.62)(lambda how, s: [(0, s), (.2, p(lean=16, crane=-10, lh=(.02, -.10, .10), rh=(.02, .10, .0), fwd=.2)), (.5, p(belly, hips=(0, 0, -.45), lean=12, crane=-20, fwd=.7)), (.62, p(belly, crane=-26, nod=10, fwd=.85)), (1.4, p(belly, crane=-20, nod=14, fwd=.9))])
    word("collapse", face="hurt", ends="lie_front", stay=True, lands=1.42)(lambda how, s: [(0, s), (.6, on(s, hips=(.02, 0, -.14), crane=-24, nod=20, ears=-1)), (1.1, p(crouch, hips=(0, 0, -.45), crane=-34, nod=24)), (1.42, p(belly, crane=-38, nod=24, tilt=10, ears=-1)), (2.0, p(belly, crane=-40, nod=26, tilt=12, ears=-1))])
    word("stumble", face="hurt")(lambda how, s: [(0, s), (.1, on(low, crane=6, look=20, ears=-1)), (.4, {**p(low, bend=14, hips=(.06, -.10, -.18)), "fwd": -.45}), (.8, {**p(low, bend=-6, hips=(-.03, -.04, -.2)), "fwd": -.75}), (1.35, {**on(s), "fwd": -.8})])

    for key in ("bird", "serpent"):
        table = beasts.REPERTOIRES[key]
        down, ready = table.postures["lie_back"], table.postures["guard"]
        table.postures |= dict.fromkeys(("crouch", "kneel", "knees", "sit", "long_sit", "fours", "lie_front", "curl"), p(ready, hips=(0, 0, -.34)) if key == "bird" else p(hips=(0, 0, -.45), crane=-10))
        word = words(table)
        word("stay")(lambda how, s: [(0, s), (1.5, s)])
        word("look", stay=True)(lambda how, s: [(0, s), (.35, on(s, crane=10 if how.get("to") == "up" else -8 if how.get("to") == "down" else 3)), (1.4, on(s, crane=8 if how.get("to") == "up" else -6 if how.get("to") == "down" else 2))])
        for name in ("crouch", "sit", "lie_down", "curl_up"):
            word(name, ends={"crouch": "crouch", "sit": "sit", "lie_down": "lie_front", "curl_up": "curl"}[name])(lambda how, s, table=table: [(0, s), (.8, table.postures["sit"]), (1.4, table.postures["sit"])])
        word("rise", ends="up")(lambda how, s: [(0, s), (1.0, rest), (1.6, rest)])
        word("relax", ends="stand")(lambda how, s: [(0, s), (.9, rest)])
        word("guard", ends="guard")(lambda how, s, ready=ready: [(0, s), (.55, ready)])
        word("shiver", stay=True, tremble=.012)(lambda how, s: [(0, s), (.5, on(s, crane=-12, nod=12)), (2.0, on(s, crane=-14, nod=14))])


_animals()
