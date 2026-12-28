"""The 28 moves as poses, and who does what at which moment of a shot. Plain Python, no Blender in here.

A pose says where the hands and feet are, not how each joint bends, so it fits a body of any size.
Hands: (outwards, forwards, up) from the shoulder, in arm lengths. Feet: (outwards, forwards, up) from the ground
below the hips, in leg lengths. Hips: the same, as an offset. Angles are degrees. Whole-body offsets are metres.

A blow is a chain, and each link starts the next one: weight goes onto one foot, the hips turn, the chest follows,
the limb snaps out last and comes back the way it went. So hips lead and head and free hand arrive late.
"""

import math
from functools import lru_cache

FPS = 24
VERSION = 11  # one more whenever the moves look different, so drafts are drawn again
REST = {
    "turn": 0, "pitch": 0, "fwd": 0, "up": 0, "side": 0,  # the whole body
    "hips": (0, 0, 0), "hip_yaw": 0, "lean": 2, "twist": 0, "bend": 0, "nod": 0, "look": 0, "tilt": 0,
    "hip_roll": 0,  # lifts the right side of the hips
    "lh": (.16, .10, -.93), "rh": (.16, .04, -.93), "lf": (.12, .03, 0), "rf": (.13, -.05, 0), "lt": 0, "rt": 0,  # lt, rt: toes down
    "lk": (.18, 1, .15), "rk": (.18, 1, .15), "ly": 0, "ry": 0,  # where the knee points, seen from the foot, and how far the foot is turned out
    "step": 0,  # how much of the way to the target is done
    "aim": 0,   # how strongly the striking hand or foot goes for its target's height
    "roll": 0, "tip": 0,  # the whole body about its own long axis, and over to its left side as in a cartwheel
    "shrug": 0,  # 1: both shoulders are pulled up
    "blade": (.02, .62, .55),  # where a long thing in the right fist points
}


def exposure_frame(number, count, cue):
    """Hold anticipation and settles, drawing fast changes on ones at 24 fps."""
    if number == count - 1 or count < 12:
        return number
    if cue == "catch":
        # Two frames of weight at first contact. Keep the reach and recoil exact.
        contact = math.ceil(.47 * (count - 1))
        if contact <= number <= contact + 1:
            return contact
        return number if number >= contact - 6 else number // 2 * 2
    if cue == "pin":
        return number if number >= .32 * (count - 1) else number // 2 * 2
    if cue == "turn":
        start, end = int(.13 * count), math.ceil(.65 * count)
        if start <= number <= end:
            return number
        anchor = end if number > end else 0
        return anchor + (number - anchor) // 3 * 3
    return number // 2 * 2


def pose(base=REST, **changes):
    return {**base, **changes}


GUARD = pose(hips=(0, .01, -.11), hip_yaw=-26, twist=-14, lean=11, nod=7, lh=(-.02, .62, .00), rh=(-.12, .36, -.02), lf=(.11, .34, 0), rf=(.17, -.32, 0), rt=22, lt=2)
BLOCK = pose(GUARD, hips=(0, -.07, -.17), hip_yaw=-14, lean=9, twist=-4, nod=17, lh=(-.20, .40, .24), rh=(-.22, .46, .16), rt=30)
LYING = pose(pitch=-84, up=-.72, lean=-4, nod=14, lh=(.75, .1, -.35), rh=(.8, .0, -.1), lf=(.16, .02, .06), rf=(.22, .1, .22))
KNEEL = pose(hips=(0, .02, -.47), hip_yaw=-10, lean=34, nod=18, lh=(.05, .55, -.52), rh=(.05, .62, -.78), lf=(.13, .36, 0), rf=(.14, -.42, .02), rt=62)
HURT = pose(GUARD, hips=(0, -.10, -.10), lean=-12, nod=-20, twist=14, look=12, lh=(.30, .30, -.25), rh=(.34, .20, -.30))


def _attack(contact, seconds, limb, target, *keys, stop=2):
    """keys: (time, pose, how much of the step is done). The pose at `contact` is the blow. It arrives at full speed and stops dead.

    `stop` is how many frames both bodies freeze when it lands."""
    path = [(0, GUARD)] + [(t, {**one, "step": done, "aim": max(0.0, 1 - abs(t - contact) * 6)}) for t, one, done in keys]
    return {"seconds": seconds, "keys": path, "contact": contact, "limb": limb, "target": target, "stop": stop}


# The kicks. The support foot turns away from the target, the hips roll over, and only then the knee opens.
CHAMBER = pose(GUARD, hips=(0, .10, .0), hip_yaw=36, hip_roll=18, twist=-16, lean=-15, nod=6, lf=(.09, .22, 0), ly=70, lt=14, rf=(.40, .02, .84), rk=(1, .75, .75), rt=46,
               lh=(-.08, .42, .10), rh=(.12, .22, -.20))
HIGH = pose(GUARD, hips=(0, .05, .03), hip_yaw=82, hip_roll=34, twist=-30, lean=-40, nod=0, tilt=-6, lf=(.08, .20, 0), ly=98, lt=26, rf=(-.04, .80, 1.42), rk=(.9, .3, .7), rt=44,
            lh=(-.12, .34, .12), rh=(.44, -.34, -.60))
LOW = pose(GUARD, hips=(0, .13, -.08), hip_yaw=64, hip_roll=8, twist=-34, lean=-14, bend=-8, nod=8, lf=(.12, .30, 0), ly=82, lt=16, rf=(-.08, .88, .34), rk=(.8, .7, .1), rt=40,
           lh=(-.12, .36, .12), rh=(.46, -.34, -.60))
SIDE = pose(GUARD, turn=-360, hips=(0, .05, .0), hip_yaw=88, hip_roll=30, twist=-34, lean=-42, nod=2, lf=(.06, .10, 0), ly=112, lt=24, rf=(-.02, 1.2, 1.06), rk=(.8, .2, .9), rt=-16,
            lh=(-.10, .34, .06), rh=(.34, .10, -.45))
CROUCH = pose(GUARD, hips=(0, -.05, -.32), hip_yaw=-34, twist=-24, lean=30, nod=20, lh=(.02, .42, -.42), rh=(.22, .02, -.62), lf=(.13, .40, 0), rf=(.18, -.38, 0), rt=34)


WAVE = pose(lh=(.35, .43, .55), tilt=-7, twist=9)
BOW = pose(lean=33, nod=36, hips=(0, -.08, -.035), lh=(-.29, .48, -.68), rh=(-.32, .49, -.62))
WONDER = pose(nod=-25, tilt=6, look=18, lean=-6, lh=(.32, .16, -.85), rh=(.28, .51, -.18))
OFFER = pose(lean=9, nod=7, lh=(-.16, .85, -.27), rh=(-.16, .85, -.27))
CHEER = pose(lh=(.44, .18, .84), rh=(.44, .18, .84), nod=-12, lean=-6)
PONDER = pose(tilt=12, nod=14, look=-13, rh=(-.29, .35, .11), lh=(-.48, .41, -.36))
DANCE = pose(bend=13, tilt=-13, twist=18, hips=(-.065, 0, -.06), lh=(.81, .33, .24), rh=(.32, .36, .72))
FLINCH = pose(lean=-17, nod=-11, hips=(0, -.1, -.12), lh=(.06, .64, .07), rh=(.14, .59, .19))


def gesture(seconds, *beats, loop=False):
    return {"seconds": seconds, "keys": [(0, REST), *beats, (seconds, REST)], "loop": loop, "gesture": True}


MOVES = {
    "wave": gesture(1.95, (.38, WAVE), (.67, pose(WAVE, lh=(.05, .46, .63))), (.94, WAVE),
                    (1.2, pose(WAVE, lh=(.01, .46, .63))), (1.48, WAVE)),
    "bow": gesture(2.1, (.78, BOW), (1.3, pose(BOW, nod=41))),
    "wonder": gesture(2.4, (.7, WONDER), (1.9, pose(WONDER, look=-18, tilt=-4))),
    "offer": gesture(2.05, (.4, pose(lh=(-.15, .51, -.43), rh=(-.15, .51, -.43))), (.88, OFFER), (1.65, OFFER)),
    "celebrate": gesture(1.95, (.28, pose(hips=(0, 0, -.14), lean=13)), (.66, CHEER), (1.04, pose(CHEER, bend=7)), (1.36, CHEER)),
    "think": gesture(2.4, (.55, PONDER), (1.92, pose(PONDER, tilt=3, look=12))),
    "sway": gesture(2.4, (.54, DANCE), (1.2, pose(hips=(0, 0, -.11), lh=(.5, .4, -.4), rh=(.5, .4, -.4))),
                    (1.82, pose(DANCE, bend=-13, tilt=13, twist=-18, hips=(.065, 0, -.06), lh=DANCE["rh"], rh=DANCE["lh"])), loop=True),
    "recoil": gesture(1.85, (.28, FLINCH), (.94, pose(FLINCH, tilt=-9, look=15))),
    "idle": {"seconds": 2.6, "keys": [(0, REST), (1.3, pose(hips=(0, 0, -.006), lean=3)), (2.6, REST)], "loop": True},
    "guard": {"seconds": 1.2, "keys": [(0, GUARD), (.34, pose(GUARD, hips=(0, .05, -.135), lean=13, twist=-11, lh=(-.02, .60, -.04), rh=(-.12, .38, .01), rt=27)),
                                       (.76, pose(GUARD, hips=(0, -.03, -.115), lean=10, twist=-17, lh=(-.02, .63, .03), rh=(-.12, .34, -.05), rt=18)), (1.2, GUARD)], "loop": True},
    "walk": {"seconds": 1.04, "gait": True},  # see GAITS
    "run": {"seconds": .66, "gait": True},
    "jump": {"seconds": 1.1, "keys": [(0, GUARD), (.22, pose(GUARD, hips=(0, -.02, -.34), lean=32, nod=2, lh=(.24, -.50, -.62), rh=(.24, -.54, -.62), lt=16, rt=26)),
                                      (.36, pose(GUARD, up=.42, lean=8, hip_yaw=-10, lh=(.30, .52, .40), rh=(.30, .44, .44), lf=(.10, .06, .02), rf=(.12, -.10, .02), lt=52, rt=52)),
                                      (.56, pose(GUARD, up=.78, lean=16, nod=8, lh=(.52, .20, .30), rh=(.52, .10, .30), lf=(.12, .30, .46), rf=(.15, -.02, .40), lt=30, rt=40)),
                                      (.76, pose(GUARD, up=.26, lean=12, nod=16, lh=(.50, .30, .10), rh=(.50, .20, .10), lf=(.13, .26, .06), rf=(.16, -.22, .10), lt=18, rt=26)),
                                      (.88, pose(GUARD, hips=(0, .02, -.36), lean=34, nod=12, lh=(.34, .34, -.46), rh=(.34, .24, -.50), rt=30)), (1.1, GUARD)], "flight": (.27, .87, 0, 0, .78)},
    "dodge": {"seconds": .8, "keys": [(0, GUARD), (.08, pose(GUARD, hips=(0, -.02, -.16), bend=-6)),
                                      (.22, pose(GUARD, side=.34, fwd=-.16, hips=(.03, -.05, -.31), bend=30, twist=12, lean=10, nod=10, tilt=10, lf=(.24, .20, 0), rf=(.10, -.30, 0), rt=36)),
                                      (.46, pose(GUARD, side=.32, fwd=-.18, hips=(0, -.02, -.24), bend=14, lean=16, lf=(.18, .28, 0))), (.8, pose(GUARD, fwd=-.10))]},
    "block": {"seconds": 1.0, "keys": [(0, GUARD), (.12, BLOCK), (.30, pose(BLOCK, hips=(0, -.12, -.20), lean=13)), (.72, BLOCK), (1.0, GUARD)]},
    "punch_jab": _attack(.24, .75, "lh", "head",
                         (.10, pose(GUARD, hips=(0, -.02, -.14), twist=2, lean=9, lh=(-.02, .42, -.02), lf=(.11, .36, .04)), .1),
                         (.24, pose(GUARD, hips=(0, .18, -.14), hip_yaw=-42, twist=-32, lean=15, nod=12, tilt=-5, lh=(-.16, .99, .08), rh=(-.18, .27, .10), lf=(.11, .54, 0), rf=(.15, -.34, 0), rt=38), 1),
                         (.30, pose(GUARD, hips=(0, .18, -.14), hip_yaw=-42, twist=-32, lean=15, nod=12, tilt=-5, lh=(-.16, .99, .08), rh=(-.18, .27, .10), lf=(.11, .54, 0), rf=(.15, -.34, 0), rt=38), 1),
                         (.43, pose(GUARD, hips=(0, .09, -.13), hip_yaw=-30, twist=-14, lh=(-.02, .50, .06), rh=(-.14, .34, .04)), .95), (.75, GUARD, .5)),
    "punch_cross": _attack(.30, .85, "rh", "head",
                           (.14, pose(GUARD, hips=(0, -.03, -.17), hip_yaw=-44, twist=-26, lean=9, bend=-5, rh=(-.02, .08, .02), lh=(-.04, .68, .06), rt=8), .1),
                           (.30, pose(GUARD, hips=(0, .24, -.16), hip_yaw=34, twist=30, lean=20, bend=7, nod=12, tilt=5, rh=(-.18, .99, .06), lh=(-.12, .26, .08), lf=(.14, .52, 0), rf=(.11, -.42, 0), rt=56, ry=-34), 1),
                           (.37, pose(GUARD, hips=(0, .25, -.16), hip_yaw=36, twist=33, lean=21, bend=7, nod=12, tilt=5, rh=(-.18, .99, .06), lh=(-.12, .26, .08), lf=(.14, .52, 0), rf=(.11, -.42, 0), rt=56, ry=-34), 1),
                           (.54, pose(GUARD, hips=(0, .12, -.14), hip_yaw=0, twist=4, rh=(-.06, .46, -.02), rt=34), .95), (.85, GUARD, .55)),
    "punch_heavy": _attack(.46, 1.2, "rh", "chest",
                           (.14, pose(GUARD, hips=(0, -.06, -.19), hip_yaw=-40, twist=-30, lean=12, rh=(.18, -.10, -.22)), 0),
                           (.29, pose(GUARD, hips=(0, -.17, -.25), hip_yaw=-58, twist=-58, lean=0, bend=-12, look=16, rh=(.42, -.58, .04), lh=(-.04, .88, .14), lf=(.12, .40, .16), lt=-12, rt=4), .1),
                           (.39, pose(GUARD, hips=(0, .12, -.29), hip_yaw=-6, twist=-52, lean=14, bend=-6, rh=(.44, -.40, -.04), lh=(.06, .66, .02), lf=(.13, .66, 0), rf=(.14, -.48, 0), rt=40), .7),
                           (.46, pose(GUARD, hips=(0, .32, -.24), hip_yaw=38, twist=44, lean=30, bend=12, nod=6, rh=(-.16, 1.0, .0), lh=(.40, -.44, -.30), lf=(.14, .68, 0), rf=(.11, -.58, 0), rt=60, ry=-30), 1),
                           (.63, pose(GUARD, hips=(0, .35, -.25), hip_yaw=42, twist=50, lean=33, bend=13, nod=4, rh=(-.20, .99, -.02), lh=(.42, -.50, -.26), lf=(.14, .68, 0), rf=(.11, -.58, 0), rt=62, ry=-30), 1),
                           (.88, pose(GUARD, hips=(0, .16, -.20), hip_yaw=4, twist=10, lean=20, rh=(.02, .48, -.18), lh=(.14, .30, -.18), rt=40), 1), (1.2, GUARD, 1), stop=4),
    "kick_low": _attack(.32, .9, "rf", "knee",
                        (.12, pose(GUARD, hips=(0, .12, -.13), hip_yaw=-20, twist=-6, lean=9, lf=(.15, .38, 0), ly=36, rt=52), .15),
                        (.22, pose(GUARD, hips=(0, .15, -.08), hip_yaw=20, hip_roll=6, twist=-14, lean=0, lf=(.14, .34, 0), ly=62, lt=8, rf=(.42, -.10, .34), rk=(1, .8, .2), rt=44, lh=(-.06, .46, .10), rh=(.10, .10, -.30)), .6),
                        (.32, LOW, 1), (.42, pose(LOW, rf=(-.18, .84, .32), hip_yaw=72), 1),
                        (.56, pose(GUARD, hips=(0, .12, -.07), hip_yaw=34, hip_roll=8, twist=-16, lean=-4, lf=(.13, .30, 0), ly=66, rf=(.24, .30, .44), rk=(.8, 1, .3), rt=40, rh=(.12, .16, -.24)), 1),
                        (.74, pose(GUARD, hips=(0, .06, -.11), hip_yaw=-6, ly=24, rf=(.18, -.14, .08), rt=34), 1), (.9, GUARD, 1)),
    "kick_high": _attack(.42, 1.1, "rf", "head",
                         (.10, pose(GUARD, hips=(0, -.03, -.19), lean=19, twist=-22, nod=9, rh=(-.06, .26, -.08)), 0),
                         (.20, pose(GUARD, hips=(0, .15, -.09), hip_yaw=-6, twist=-10, lean=8, lf=(.11, .28, 0), ly=38, rf=(.24, -.26, .16), rk=(.6, 1, .2), rt=56, lh=(-.06, .50, .08), rh=(.06, .24, -.12)), .3),
                         (.32, CHAMBER, .8), (.42, HIGH, 1), (.53, pose(HIGH, rf=(-.20, .76, 1.36), hip_yaw=90, lean=-38), 1),
                         (.68, pose(CHAMBER, hip_yaw=48, lean=-20, rf=(.30, .26, .86)), 1), (.88, pose(GUARD, hips=(0, .08, -.10), hip_yaw=2, lean=10, ly=26, rf=(.20, -.10, .12), rk=(.4, 1, .2), rt=36), 1), (1.1, GUARD, 1), stop=4),
    "kick_spin": _attack(.56, 1.3, "rf", "chest",
                         (.12, pose(GUARD, hips=(0, .02, -.20), hip_yaw=-8, twist=22, lean=14, ly=-24, rt=30), 0),
                         (.27, pose(GUARD, turn=-140, hips=(0, .08, -.15), look=-60, lean=14, twist=-26, lf=(.07, .10, 0), ly=10, lt=16, rf=(.14, .10, .10), rt=40, lh=(-.14, .30, -.02), rh=(-.14, .30, -.02)), .2),
                         (.42, pose(GUARD, turn=-300, hips=(0, .07, -.04), hip_yaw=34, hip_roll=16, look=-24, lean=-10, twist=-24, lf=(.06, .06, 0), ly=70, lt=20, rf=(.16, .34, .80), rk=(.5, .8, 1), rt=0,
                                    lh=(-.12, .32, .02), rh=(-.08, .30, -.08)), .7),
                         (.56, SIDE, 1), (.68, pose(SIDE, rf=(-.02, 1.2, 1.04)), 1),
                         (.86, pose(GUARD, turn=-360, hips=(0, .06, -.02), hip_yaw=50, hip_roll=16, lean=-16, twist=-20, lf=(.07, .12, 0), ly=74, lt=8, rf=(.14, .36, .72), rk=(.6, .9, .8), rt=10), 1),
                         (1.08, pose(GUARD, turn=-360, hips=(0, .06, -.14), hip_yaw=2, lean=14, ly=20, rf=(.18, -.12, .06), rt=36), 1), (1.3, pose(GUARD, turn=-360), 1), stop=4),
    "final_blow": _attack(.62, 1.7, "rh", "chest",
                          (.15, CROUCH, 0), (.33, pose(GUARD, hips=(0, -.20, -.35), hip_yaw=-62, twist=-62, lean=6, bend=-14, nod=-2, look=20, rh=(.40, -.66, -.02), lh=(-.04, .92, .10), lf=(.12, .52, 0), rf=(.17, -.50, 0), rt=10), 0),
                          (.44, pose(GUARD, hips=(0, -.23, -.37), hip_yaw=-66, twist=-66, lean=4, bend=-15, nod=-4, look=22, rh=(.40, -.70, .02), lh=(-.04, .93, .12), lf=(.12, .52, .02), rf=(.17, -.50, 0), rt=6), .05),
                          (.55, pose(GUARD, hips=(0, .16, -.33), hip_yaw=-4, twist=-58, lean=20, bend=-6, rh=(.44, -.44, -.06), lh=(.10, .62, .0), lf=(.15, .84, .05), rf=(.14, -.60, 0), rt=48), .7),
                          (.58, pose(GUARD, hips=(0, .29, -.31), hip_yaw=19, twist=8, lean=29, bend=4, nod=-5, rh=(.19, .60, -.08), lh=(.31, -.26, -.32), lf=(.15, .84, .01), rf=(.13, -.68, 0), rt=59, ry=-19), .91),
                          (.62, pose(GUARD, hips=(0, .38, -.29), hip_yaw=42, twist=48, lean=36, bend=14, nod=-10, rh=(-.16, 1.0, .02), lh=(.33, -.48, -.42), lf=(.15, .84, 0), rf=(.11, -.72, 0), rt=64, ry=-30), 1),
                          (.73, pose(GUARD, hips=(0, .46, -.33), hip_yaw=48, twist=57, lean=41, bend=16, nod=-13, rh=(-.20, 1.0, .08), lh=(.37, -.56, -.39), lf=(.15, .84, 0), rf=(.11, -.72, 0), rt=66, ry=-30), 1),
                          (.90, pose(GUARD, hips=(.04, .46, -.38), hip_yaw=42, twist=35, lean=32, bend=11, nod=-8, rh=(-.06, .84, -.20), lh=(.46, -.34, -.20), lf=(.15, .84, 0), rf=(.19, -.54, .10), rt=56, ry=-23), 1),
                          (1.08, pose(GUARD, hips=(.03, .34, -.29), hip_yaw=16, twist=2, lean=25, bend=4, nod=-2, rh=(.14, .32, -.46), lh=(.23, .36, -.26), lf=(.15, .84, 0), rf=(.20, -.20, 0), rt=26), 1),
                          (1.36, pose(GUARD, hips=(0, .14, -.17), hip_yaw=-20, twist=-20, lean=15, nod=12, rh=(.05, .26, -.26), lh=(.04, .56, -.08), lf=(.12, .55, .07), rf=(.20, -.20, 0)), 1),
                          (1.7, GUARD, 1), stop=4),
    "hit_light": {"seconds": .7, "keys": [(0, GUARD), (.06, pose(HURT, nod=-28, look=26, lean=-4, twist=8)), (.17, pose(HURT, fwd=-.07)), (.36, pose(GUARD, fwd=-.12, hips=(0, -.06, -.15), lean=18, nod=16, lh=(.10, .48, -.20), rh=(.06, .34, -.20))), (.7, pose(GUARD, fwd=-.12))], "face": "hurt"},
    "hit_heavy": {"seconds": 1.1, "keys": [(0, GUARD), (.07, pose(HURT, lean=-18, nod=-36, twist=30, look=20, lh=(.44, .52, .06), rh=(.50, .40, .02))),
                                           (.20, pose(HURT, fwd=-.20, hips=(0, -.16, -.10), lean=-30, bend=10, nod=-30, twist=42, lh=(.70, .34, .10), rh=(.72, .10, .06), rf=(.18, -.44, .12), rt=36)),
                                           (.36, pose(HURT, fwd=-.40, hips=(0, -.14, -.20), lean=-8, nod=6, twist=20, look=0, lh=(.44, .40, -.30), rh=(.36, .20, -.50), rf=(.18, -.46, 0), rt=20)),
                                           (.56, pose(HURT, fwd=-.48, hips=(0, -.08, -.30), lean=36, nod=30, twist=6, look=0, lh=(.06, .38, -.66), rh=(-.20, .30, -.52), rf=(.18, -.40, 0), rt=30)),
                                           (.80, pose(GUARD, fwd=-.50, hips=(0, -.02, -.20), lean=26, nod=12, rh=(-.10, .32, -.30))), (1.1, pose(GUARD, fwd=-.5))], "face": "hurt"},
    "thrown_back": {"seconds": 1.0, "keys": [(0, GUARD), (.07, pose(HURT, lean=40, nod=30, look=0, hips=(0, -.34, -.02), lh=(.16, .96, .10), rh=(.18, .96, .02), lf=(.13, .30, 0), rf=(.18, -.24, .02), rt=40)),
                                             (.22, pose(LYING, pitch=-10, up=.20, fwd=-.60, lean=38, nod=30, hips=(0, -.12, 0), lh=(.20, .96, .30), rh=(.24, .94, .18), lf=(.13, .72, .30), rf=(.20, .58, .40), lt=30, rt=40)),
                                             (.42, pose(LYING, pitch=-42, up=.22, fwd=-1.12, lean=22, lh=(.34, .82, .50), rh=(.40, .78, .36), lf=(.14, .46, .28), rf=(.22, .34, .46), lt=30, rt=20)),
                                             (.60, pose(LYING, pitch=-70, up=-.24, fwd=-1.52, lean=6, nod=30, lh=(.60, .50, .60), rh=(.66, .44, .44), lf=(.15, .24, .24), rf=(.22, .16, .40))),
                                             (.72, pose(LYING, fwd=-1.75)), (.80, pose(LYING, fwd=-1.84, up=-.64, lean=6, nod=26, lf=(.18, .14, .24), rf=(.24, .14, .36))), (.90, pose(LYING, fwd=-1.92)), (1.0, pose(LYING, fwd=-1.95))], "face": "hurt", "stay": True, "lands": .82, "flight": (.07, .72, 0, -.72, .22)},
    "knockdown": {"seconds": 1.3, "keys": [(0, GUARD), (.08, pose(HURT, lean=42, nod=34, look=0, hips=(0, -.36, -.06), lh=(.12, .96, .02), rh=(.14, .96, -.08), fwd=-.10, rf=(.18, -.36, 0), rt=30)),
                                           (.22, pose(HURT, pitch=-12, lean=25, twist=-21, nod=19, hips=(0, -.21, -.06), fwd=-.42, lh=(.48, .63, .24), rh=(.74, .37, -.16), lf=(.14, .54, .18), lt=-14, rf=(.20, -.19, .04), rt=28)),
                                           (.46, pose(LYING, pitch=-38, lean=4, twist=-29, nod=-21, hip_yaw=14, fwd=-.86, lh=(.65, .58, .12), rh=(.78, .42, -.32), lf=(.09, .62, .51), lt=14, rf=(.24, .08, .05), rt=41)),
                                           (.73, pose(LYING, pitch=-66, lean=-8, twist=-15, nod=-6, fwd=-1.15, lh=(.51, .38, .71), rh=(.80, .21, -.36), lf=(.16, .41, .46), rf=(.24, .17, .10), rt=27)),
                                           (1.05, pose(LYING, fwd=-1.34, nod=6, lh=(.79, .06, .32), lf=(.16, .28, .18), rf=(.24, .09, .12))),
                                           (1.13, pose(LYING, fwd=-1.38, up=-.61, lean=7, nod=25, lh=(.72, .28, .08), lf=(.18, .30, .28), rf=(.24, .14, .32))),
                                           (1.24, pose(LYING, fwd=-1.40, nod=9)), (1.3, pose(LYING, fwd=-1.4))],
                  "face": "hurt", "stay": True, "lands": 1.05, "flight": (.08, 1.05, 0, -.72, .34)},
    "get_up": {"seconds": 3.2, "keys": [(0, pose(KNEEL, lean=52, nod=30, hips=(0, .02, -.50))), (.9, KNEEL), (1.7, pose(KNEEL, lean=26, nod=2)),
                                        (2.4, pose(GUARD, hips=(0, .04, -.24), lean=26, nod=6)), (3.2, GUARD)]},
    "power_up": {"seconds": 1.1, "keys": [(0, GUARD), (.35, pose(hips=(0, 0, -.24), lean=26, nod=22, lh=(.10, .30, -.52), rh=(.10, .30, -.52), lf=(.26, .10, 0), rf=(.26, -.14, 0))),
                                          (.62, pose(hips=(0, 0, -.16), lean=-9, nod=-9, lh=(.42, -.18, -.62), rh=(.42, -.18, -.62), lf=(.27, .12, 0), rf=(.27, -.16, 0))),
                                          (1.1, pose(hips=(0, 0, -.15), lean=-7, nod=-6, lh=(.40, -.16, -.62), rh=(.40, -.16, -.62), lf=(.27, .12, 0), rf=(.27, -.16, 0)))], "stay": True, "tremble": .006},
}
ATTACKS = [name for name, move in MOVES.items() if "contact" in move]
for _name, _move in MOVES.items():
    _move["name"] = _name
    if _name in ATTACKS:
        _move["ends"] = "guard"

# What the voice direction adds to the body of the speaker, at full strength.
BODIES = {
    "still": {}, "relaxed": {"lean": -3, "nod": -3, "tilt": 3},
    "lean_in": {"lean": 12, "nod": 4}, "forward_tense": {"lean": 10, "nod": 5},
    "chest_out_arms_back": {"lean": -9, "nod": -8, "lh": (.46, -.30, -.60), "rh": (.46, -.30, -.60)},
    "shoulders_drop": {"lean": 10, "nod": 16, "hips": (0, 0, -.02)},
    "lean_away": {"lean": -12, "nod": -2, "hips": (0, -.06, -.04)}, "head_tilt": {"tilt": 13, "nod": 2},
}


# --- temperament: how somebody stands, walks and gestures ---

def _acts(seconds, *beats):
    """Standing still as acting: a weight shift, a look, a small habit. Never the same breath for ever."""
    first = beats[0][1]
    return {"seconds": seconds, "keys": [*beats, (seconds, first)], "loop": True}


_PROUD = pose(hips=(.035, 0, -.008), hip_roll=-5, lean=-5, nod=-7, bend=-3, lh=(.13, .06, -.62), rh=(.13, .04, -.62), lf=(.20, .08, 0), ly=16, rf=(.10, -.04, 0))
_FIERCE = pose(hips=(0, .02, -.045), lean=11, nod=10, lh=(.28, .20, -.82), rh=(.28, .16, -.82), lf=(.17, .12, 0), rf=(.18, -.12, 0), ly=10, ry=10, rt=6)
_PLAYFUL = pose(hips=(.03, 0, -.012), hip_roll=-7, tilt=9, lean=2, twist=6, lh=(-.12, -.26, -.74), rh=(-.12, -.26, -.74), lf=(.08, .02, 0), rf=(.10, .12, .0), rt=-12)
_SHY = pose(hips=(0, -.02, -.02), lean=7, nod=13, look=-16, tilt=6, lh=(-.26, .32, -.70), rh=(-.27, .31, -.70), lf=(.05, .03, 0), rf=(.06, -.02, 0), ly=-22, ry=-18)
_HEAVY = pose(hips=(0, 0, -.045), lean=8, nod=3, lh=(.42, .14, -.80), rh=(.42, .10, -.80), lf=(.24, .06, 0), rf=(.25, -.06, 0), ly=16, ry=18)
_SLY = pose(hips=(-.045, 0, -.014), hip_roll=8, bend=5, lean=-2, tilt=-8, nod=5, look=8, lh=(-.10, .34, -.22), rh=(.14, .02, -.60), lf=(.17, .14, 0), ly=20, rf=(.08, -.03, 0))
_GRACEFUL = pose(hips=(.02, 0, -.004), hip_roll=-4, lean=-2, nod=-2, tilt=3, lh=(-.22, .34, -.60), rh=(-.22, .33, -.64), lf=(.07, .08, 0), ly=14, rf=(.07, -.04, 0), ry=8)
_WEARY = pose(hips=(0, .02, -.05), lean=17, nod=24, tilt=5, twist=5, lh=(.12, .26, -.92), rh=(.12, .24, -.92), lf=(.12, .05, 0), rf=(.14, -.05, 0))
_MACHINE = pose(lean=0, nod=0, lh=(.24, .10, -.90), rh=(.24, .10, -.90), lf=(.15, .02, 0), rf=(.15, .02, 0))
# tempo: speed of everything except blows. gait: stride, foot lift, bounce, roll of the hips, swing of the arms. big: size of gestures.
# face: what the face does when nothing else happens. add: what stays of the posture while walking, gesturing or on guard.
MANNERS = {
    "steady": {},
    # Internal locomotion profile of the long-bodied two-legged rig.
    "theropod": dict(tempo=.82, gait=(.78, 1, 1, 1, 1), big=1),
    "proud": dict(tempo=.88, gait=(1.12, 1.0, .8, 1.1, 1.15), big=1.05, face=("narrow_eyes_small_mouth", .30), add=dict(lean=-6, nod=-7), idle=_acts(
        5.2, (0, _PROUD), (1.6, pose(_PROUD, look=-26, nod=-9, twist=-6)), (2.7, pose(_PROUD, look=-24, nod=-6)), (3.5, pose(_PROUD, hips=(-.02, 0, -.01), hip_roll=4, look=8, nod=-10)))),
    "fierce": dict(tempo=1.12, gait=(1.08, .9, 1.2, 1.2, 1.1), big=1.12, face=("hard_brows_tight_mouth", .55), add=dict(lean=8, nod=5), idle=_acts(
        4.0, (0, _FIERCE), (.9, pose(_FIERCE, tilt=17, nod=6, twist=6)), (1.25, pose(_FIERCE, tilt=-17, nod=6, twist=-6)), (1.7, _FIERCE), (2.8, pose(_FIERCE, hips=(0, .05, -.09), lean=16, lh=(.24, .30, -.70), rh=(.24, .26, -.70))))),
    "playful": dict(tempo=1.16, gait=(.92, 1.5, 2.0, 1.3, 1.2), big=1.15, face=("smile_soft_eyes", .60), add=dict(tilt=5, lean=-2), idle=_acts(
        3.6, (0, _PLAYFUL), (.5, pose(_PLAYFUL, hips=(.0, 0, .0), lt=22, rt=22, rf=(.10, .04, 0), tilt=0)), (.95, pose(_PLAYFUL, hips=(-.03, 0, -.014), hip_roll=7, tilt=-10, twist=-6, rf=(.09, .02, 0), lf=(.10, .12, 0), rt=0, lt=-12)),
        (2.2, pose(_PLAYFUL, hips=(-.03, 0, -.014), hip_roll=7, tilt=-12, look=20, rf=(.09, .02, 0), lf=(.10, .12, 0), rt=0, lt=-12)), (2.8, pose(_PLAYFUL, hips=(0, 0, -.05), lean=8, rf=(.10, .04, 0), rt=0)))),
    "shy": dict(tempo=.92, gait=(.72, .8, .7, .6, .45), big=.72, face=("low_brows_eyes_down", .30), add=dict(lean=5, nod=10), idle=_acts(
        5.0, (0, _SHY), (1.5, pose(_SHY, look=10, nod=4, tilt=2)), (2.0, pose(_SHY, look=12, nod=6)), (2.5, pose(_SHY, look=-22, nod=18, lh=(-.30, .36, -.60), rh=(-.20, .30, -.74))), (3.8, pose(_SHY, look=-20, nod=15, hips=(.02, -.02, -.02))))),
    "heavy": dict(tempo=.78, gait=(.95, .8, 1.5, 2.4, .7), big=.9, face=("calm", 1), add=dict(lean=5, bend=0), idle=_acts(
        5.6, (0, _HEAVY), (1.6, pose(_HEAVY, hips=(.05, 0, -.055), hip_roll=-4, bend=-5, look=14)), (2.8, pose(_HEAVY, hips=(.05, 0, -.05), hip_roll=-4, bend=-4, look=12)), (4.2, pose(_HEAVY, hips=(-.05, 0, -.055), hip_roll=4, bend=5, look=-10)))),
    "sly": dict(tempo=.96, gait=(1.0, .9, .6, 2.0, .8), big=.95, face=("narrow_eyes_small_mouth", .60), add=dict(tilt=-6, nod=4, twist=8), idle=_acts(
        4.6, (0, _SLY), (1.3, pose(_SLY, lh=(-.16, .30, .02), tilt=-12, look=-14)), (2.4, pose(_SLY, lh=(-.16, .30, .04), tilt=-10, look=-18, nod=8)), (3.3, pose(_SLY, lh=(.02, .44, -.30), look=22, tilt=-4)))),
    "graceful": dict(tempo=.90, gait=(.96, 1.0, .5, 1.5, .8), big=1.0, face=("smile_soft_eyes", .28), add=dict(lean=-3, nod=-2), idle=_acts(
        5.4, (0, _GRACEFUL), (1.8, pose(_GRACEFUL, look=18, tilt=-3, nod=2)), (3.4, pose(_GRACEFUL, hips=(-.02, 0, -.006), hip_roll=4, look=-6, tilt=5)))),
    "weary": dict(tempo=.80, gait=(.74, .55, .9, 1.0, .5), big=.75, face=("low_brows_eyes_down", .50), add=dict(lean=11, nod=14), idle=_acts(
        5.0, (0, _WEARY), (1.4, pose(_WEARY, lean=10, nod=10, hips=(0, 0, -.03))), (2.3, pose(_WEARY, lean=21, nod=30, hips=(0, .02, -.065))), (3.6, pose(_WEARY, look=12)))),
    "mechanical": dict(tempo=1.0, gait=(.94, .9, .3, .3, .5), big=.95, face=("calm", 1), add={}, idle=_acts(
        4.0, (0, _MACHINE), (.16, pose(_MACHINE, look=-34)), (1.2, pose(_MACHINE, look=-34)), (1.36, pose(_MACHINE, look=30, twist=8)), (2.4, pose(_MACHINE, look=30, twist=8)), (2.56, pose(_MACHINE, look=0, nod=8)), (3.0, pose(_MACHINE, nod=8)), (3.16, _MACHINE))),
}


def mix(a, b, f):
    out = {}
    for name, value in a.items():
        other = b[name]
        out[name] = tuple(x + (y - x) * f for x, y in zip(value, other)) if isinstance(value, tuple) else value + (other - value) * f
    return out


def ease(f):
    f = min(1.0, max(0.0, f))
    return f * f * (3 - 2 * f)


# Seconds by which a part of the body is ahead of the limb in a blow or a fall. The hips start, the head comes last.
AHEAD = {"hips": .040, "hip_yaw": .045, "hip_roll": .030, "ly": .045, "twist": .012, "lean": .015, "nod": -.030, "look": -.030, "tilt": -.045}


def _flat(one):
    return [x for value in one.values() for x in (value if isinstance(value, tuple) else (value,))]


def line_up(keys, contact=None, snaps=()):
    """snaps: the times at which a pose is reached at full speed without hitting anything.

    Times, numbers and speeds at every key. Between two keys that go the same way the body flows through. It rests only where it turns back."""
    times, rows = [key[0] for key in keys], [_flat(key[1]) for key in keys]
    speeds_in, speeds_out = [], []
    for i in range(len(times)):
        if i in (0, len(times) - 1):
            speeds_in.append([0.0] * len(rows[0]))
            speeds_out.append([0.0] * len(rows[0]))
            continue
        before, after = times[i] - times[i - 1], times[i + 1] - times[i]
        arrive, leave = [], []
        for a, b, c in zip(rows[i - 1], rows[i], rows[i + 1]):
            u, v = (b - a) / before, (c - b) / after
            through = 0.0 if u * v <= 0 else 3 * (before + after) / ((2 * after + before) / u + (after + 2 * before) / v)
            hit, snap = times[i] == contact, times[i] in snaps
            arrive.append(2.4 * u if hit else 1.4 * u if snap else through)  # a blow is fastest where it lands
            leave.append(0.0 if hit else .55 * u if snap else through)  # without anything to hit, the body swings on a little
        speeds_in.append(arrive)
        speeds_out.append(leave)
    return times, rows, speeds_in, speeds_out


def swings(move):
    """The way of each hand that does not strike. Two places far apart around the shoulder are joined by a third one between them, past the front of
    the body, as an arm swings. The straight way would lead through the shoulder: the arm would fold and turn over within one frame."""
    contact, snaps, out = move.get("contact"), move.get("snaps", ()), {}
    for hand in {"lh", "rh"} - {move.get("limb")}:
        keys = []
        for t, one in move["keys"]:
            if keys:
                (begin, before), here = (keys[-1][0], keys[-1][1][hand]), one[hand]
                a, b = math.hypot(*before), math.hypot(*here)
                between = [p / max(a, .01) + q / max(b, .01) for p, q in zip(before, here)]
                size = math.hypot(*between)  # 2 for the same direction, 0 for opposite ones
                if min(a, b) > .15 and size < 1.5:
                    opposite = max(0.0, 1 - size)
                    between = [v + more * opposite for v, more in zip(between, (.35, .50, -.70))]
                    far = (a + b) * .43 / math.hypot(*between)
                    late = .66 if t == contact else .60 if t in snaps else .5  # where the hand is halfway
                    keys.append((begin + (t - begin) * late, {hand: tuple(v * far for v in between)}))
            keys.append((t, {hand: one[hand]}))
        out[hand] = line_up(keys, contact, snaps)
    return out


@lru_cache(maxsize=None)
def _track(name, manner=None):
    move = MANNERS[manner]["idle"] if manner else MOVES[name]
    return line_up(move["keys"], move.get("contact"), move.get("snaps", ())), swings(move)


def _between(track, t, column):
    times, rows, arrive, leave = track
    if t <= times[0]:
        return rows[0][column]
    i = next((n for n in range(1, len(times)) if t <= times[n]), None)
    if i is None:
        return rows[-1][column]
    long = times[i] - times[i - 1]
    f = (t - times[i - 1]) / long
    a, b, u, v = rows[i - 1][column], rows[i][column], leave[i - 1][column] * long, arrive[i][column] * long
    return a + f * f * (3 - 2 * f) * (b - a) + f * (1 - f) * ((1 - f) * u - f * v)


def _round(now, before, after, f):
    """A hand between two places keeps its distance from the shoulder. before, after: both places. f: how much of the way is done."""
    a, b = math.hypot(*before), math.hypot(*after)
    far = (a + (b - a) * f) * (1 - .30 * math.sin(math.pi * f))  # the elbow bends a little on the way
    short = far - math.hypot(*now)
    if short <= 0:
        return now
    now = (now[0] + .25 * short, now[1], now[2] - .5 * short)  # past the hips, as an arm swings
    size = math.hypot(*now)
    return tuple(v * far / size for v in now) if size > 1e-6 else now


def flying(flight, t):
    """The height of a body in the air, which nothing holds: (start, end, height at the start, at the end, highest above the start)."""
    begin, end, low, last, top = flight
    long, fall = end - begin, last - low
    rise = 2 * top * (1 + math.sqrt(1 - fall / top)) / long  # the speed at the start that reaches `top` and lands at `last` in time
    t -= begin
    return low + rise * t - rise * rise / (4 * top) * t * t


# How people go: seconds for two steps, the share of it for which a foot is on the ground, and how far that foot reaches ahead and behind, in leg lengths.
GAITS = {"walk": dict(seconds=1.04, duty=.61, ahead=.37, behind=.43), "run": dict(seconds=.66, duty=.37, ahead=.36, behind=.60),
         "sneak": dict(seconds=1.70, duty=.66, ahead=.36, behind=.34), "stagger": dict(seconds=1.24, duty=.64, ahead=.26, behind=.28)}
_WALK_ARM = (.15, .05, -.93), (.06, .36, -.83), (.19, -.25, -.90)  # the hand beside the body, in front of it, behind it
_RUN_ARM = (.13, .12, -.64), (-.05, .58, -.16), (.22, -.32, -.52)


def _hermite(a, b, u, v, f):
    """From a to b with the speeds u and v at the ends."""
    return a * (1 + 2 * f) * (1 - f) ** 2 + b * f * f * (3 - 2 * f) + u * f * (1 - f) ** 2 - v * f * f * (1 - f)


def _swung(places, s):
    """A hand that swings through three places. s: 1 in front, -1 behind."""
    middle, front, back = places
    return tuple(m + (f - b) / 2 * s + ((f + b) / 2 - m) * s * s for m, f, b in zip(middle, front, back))


def _theropod_stride(name, phase, much):
    """Keep the supporting toes fixed, recover low and let the hips lead the head."""
    running = name == "run"
    duty = .40 if running else GAITS[name]["duty"]
    distance = cycle(name, 1., "theropod", much)
    reach = distance * duty * .5

    def foot(p):
        p %= 1
        if p <= duty:
            return (.0, reach - p * distance, .0), 0.
        u = (p - duty) / (1 - duty)
        # Match ground velocity at toe-off and touchdown. The claws clear the
        # ground before pitching down, then flatten ahead of the next plant.
        velocity = -distance * (1 - duty)
        forward = _hermite(-reach, reach, velocity, velocity, u)
        lift = math.sin(math.pi * u) ** 1.35 * (.3 + .7 * much)
        return (0., forward, (.215 if running else .12) * lift), (14 - 10 * u) * lift

    lf, lt = foot(phase)
    rf, rt = foot(phase + .5)
    angle = math.tau * (phase - duty / 2)
    load = math.cos(angle) * much
    swing = math.sin(angle) * much
    sink = (.036 if running else .021) * much * math.cos(2 * angle)
    return pose(hips=(.044 * load, 0, -.068 - sink), hip_yaw=4 * swing,
                lean=3 + 1.4 * load, look=-3 * swing, nod=-1.4 * load, bend=-1.6 * load,
                lf=lf, rf=rf, lt=lt, rt=rt)


def stride(name, phase, manner=None, much=1.0):
    """One moment of a walk or a run. phase: 0 to 1 for two steps. A foot on the ground moves back exactly as fast as the body goes on.

    much: how fast somebody is compared with full speed. Who starts or stops takes small steps."""
    if manner == "theropod" and name in ("walk", "run"):
        return _theropod_stride(name, phase, much)
    kind, own = GAITS[name], MANNERS[manner or "steady"]
    longer, higher, bounce, roll, arms = own.get("gait", (1, 1, 1, 1, 1))
    size = longer * (.30 + .70 * much)
    duty, ahead, behind, run = kind["duty"], kind["ahead"] * size, kind["behind"] * size, name == "run"
    pull = -(ahead + behind) / duty * (1 - duty)  # the speed of a standing foot, for the time that a foot is in the air
    way = min(1.05, higher) * (.25 + .75 * much) if run else higher * (.25 + .75 * much)  # who runs has the heel high already, and it never goes through the hips

    def foot(p):
        """(forwards, up, toes down)"""
        p %= 1
        if p < duty:  # the heel or the ball lands, the sole rolls over, the ball pushes off
            f = p / duty
            heel = (-17 if not run else -4) * max(0, 1 - f / .16)
            return ahead - (ahead + behind) * f, 0.0, heel * much + (38 if not run else 44) * ease((f - (.58 if not run else .50)) / (1 - (.58 if not run else .50))) * (.4 + .6 * much)
        q = (p - duty) / (1 - duty)
        if run:  # the heel comes up behind, the knee drives forward, the foot drops under it
            z = .52 * math.sin(math.pi * min(1, q ** .72)) ** 1.35 + .05 * math.sin(math.pi * q)
            return _hermite(-behind, ahead, pull * .35, pull * .30, q), z * way, (44 + 22 * math.sin(math.pi * min(1, q / .5)) if q < .5 else 44 - 50 * ease((q - .5) / .42)) * (.4 + .6 * much)
        z = (.125 if name == "walk" else .23 if name == "sneak" else .07) * math.sin(math.pi * q ** .82)
        return _hermite(-behind, ahead, pull * .8, pull * .8, q), z * way, (38 * (1 - ease(q / .55)) + 16 * math.sin(math.pi * min(1, q / .4)) - 17 * ease((q - .5) / .4)) * (.4 + .6 * much)
    (ly, lz, lt), (ry, rz, rt) = foot(phase), foot(phase + .5)
    whole, beat = 2 * math.pi, much * (.3 + .7 * much)
    turn, sway = math.cos(whole * phase), math.sin(whole * (phase - .05))
    swing = min(1.25, arms) * much
    left, right = -math.cos(whole * (phase - .03)) * swing, math.cos(whole * (phase - .03)) * swing
    if run:
        ready = ease(much / .5)
        lh, rh = (tuple(a + (b - a) * ready for a, b in zip(_swung(_WALK_ARM, s), _swung(_RUN_ARM, s))) for s in (left, right))
        return pose(hips=(.010 * sway, .03 * much, -.045 - .035 * much - .040 * bounce * beat * math.cos(2 * whole * (phase - .16))), hip_yaw=-11 * turn * much, hip_roll=-4 * roll * sway * much, lean=4 + 13 * much, nod=2 + 3 * much,
                    twist=25 * turn * swing, tilt=1.0 * sway, lh=lh, rh=rh, lf=(.075, ly, lz), rf=(.075, ry, rz), lt=lt, rt=rt)
    if name == "sneak":
        return pose(hips=(.016 * sway, .02, -.24 + .012 * math.cos(2 * whole * phase)), hip_yaw=-6 * turn, lean=30, nod=-4, twist=8 * turn, look=14 * math.sin(whole * phase * .5), lh=(.10, .46 + .08 * left, -.36), rh=(.10, .46 + .08 * right, -.40),
                    lf=(.10, ly, lz), rf=(.10, ry, rz), lt=lt * .6, rt=rt * .6)
    if name == "stagger":  # the body falls from one leg onto the other
        return pose(hips=(.075 * sway, 0, -.10 + .02 * math.cos(2 * whole * phase)), hip_roll=-6 * sway, hip_yaw=-8 * turn, lean=17 + 7 * math.sin(whole * (phase + .2)), bend=-11 * sway, nod=16 + 6 * math.sin(whole * phase), tilt=9 * sway, twist=10 * turn,
                    lh=(.24 + .06 * sway, .24 + .16 * left, -.80), rh=(-.20, .32, -.50), lf=(.15, ly, lz), rf=(.15, ry, rz), lt=lt, rt=rt)
    return pose(hips=(.021 * sway * (1 + .6 * (roll - 1)), 0, -.040 - .021 * bounce * beat * math.cos(2 * whole * (phase - .04))), hip_yaw=-8 * turn * much, hip_roll=-3.2 * roll * sway * much, lean=2 + 2.5 * much, nod=1.5, twist=15 * turn * swing, tilt=.8 * sway,
                lh=_swung(_WALK_ARM, left), rh=_swung(_WALK_ARM, right), lf=(.085, ly, lz), rf=(.085, ry, rz), lt=lt, rt=rt)


def cycle(name, leg, manner=None, much=1.0):
    """How many metres two steps take."""
    kind = GAITS[name]
    return (kind["ahead"] + kind["behind"]) * MANNERS[manner or "steady"].get("gait", (1,))[0] * (.30 + .70 * much) * leg / kind["duty"]


def speed(name, leg, manner=None):
    """Metres each second for a body with this leg length."""
    return cycle(name, leg, manner) * MANNERS[manner or "steady"].get("tempo", 1) / GAITS[name]["seconds"]


def sample(name, t, manner=None):
    """The pose at second t of a move. Temperament colours everything but blows and falls: those obey the target."""
    move, own = MOVES[name], MANNERS[manner or "steady"]
    if "gait" in move:
        return coloured(stride(name, t * own.get("tempo", 1) / move["seconds"], manner), own, 1)
    if name == "idle" and "idle" in own:
        return _read("idle", t % own["idle"]["seconds"], {}, manner)
    if manner == "mechanical" and (move.get("gesture") or name == "guard"):  # a machine goes from stop to stop
        whole = math.floor(t * 5)
        t = min((whole + ease(min(1, (t * 5 - whole) / .45))) / 5, move["seconds"] if not move.get("loop") else math.inf)
    t = t % move["seconds"] if move.get("loop") else min(max(t, 0), move["seconds"])
    now = _read(name, t, move)
    if not own or "contact" in move or move.get("face"):
        return now
    much = math.sin(math.pi * t / move["seconds"]) if move.get("gesture") else .5 if name == "guard" else 0
    if move.get("gesture") and own["big"] != 1:
        now = {k: tuple(r + (x - r) * own["big"] for x, r in zip(v, REST[k])) if isinstance(v, tuple) else REST[k] + (v - REST[k]) * own["big"] for k, v in now.items()}
    return coloured(now, own, much)


def coloured(now, own, much):
    for name, value in own.get("add", {}).items():
        now[name] += value * much
    return now


def _read(name, t, move, manner=None):
    return read(_track(name, manner), REST, t, move)


def read(tracks, rest, t, move):
    """The pose at second t. In a blow or a fall some parts of the body are early and some are late. tracks: of the whole body, and of the hands of a person."""
    track, hands = tracks
    seconds, column, out = move.get("seconds", math.inf), 0, {}
    # Early and late parts meet again at both ends, so moves still join.
    room = min(1.0, t / .08, (seconds - t) / .08) if "contact" in move or move.get("face") or move.get("own") else 0
    free = {"lh", "rh"} - {move.get("limb")}
    for part, usual in rest.items():
        now = t + room * AHEAD.get(part, -.025 if part in free else 0)
        size = len(usual) if isinstance(usual, tuple) else 1
        if part in hands:  # a punch goes straight, everything else goes round
            values = tuple(_between(hands[part], now, n) for n in range(3))
        else:
            values = tuple(_between(track, now, column + n) for n in range(size))
        out[part] = values if isinstance(usual, tuple) else values[0]
        column += size
    if "flight" in move and move["flight"][0] < t < move["flight"][1]:
        out["up"] = flying(move["flight"], t)
    for start, off, land, until, low, last, top in move.get("flights", ()):
        if start < t < until:
            out["up"] = low if t <= off else last if t >= land else flying((off, land, low, last, top), t)
    return out


def slowed(actions, blows):
    """[(begin, end)] in the time of the world: the moments that the director wants to be drawn out. blows: what `fight` has found, for the same actions."""
    if not any((action.get("how") or {}).get("slow") for action in actions):
        return []
    import motion  # only a film of a director needs these words
    stops = [(blow["moment"], entry_of(blow["action"])["stop"] / FPS) for blow in blows if blow["hit"]]
    world, out = lambda moment: moment + sum(seconds for start, seconds in stops if start < moment), []
    for action in actions:
        if not (action.get("how") or {}).get("slow") or action["move"] not in motion.ACTIONS:
            continue
        blow = next((one for one in blows if all(one["action"][key] == action[key] for key in ("who", "move", "start"))), None)
        hurt = blow and blow["hit"] and (blow["reaction"] or next((one["move"] for one in actions if one["who"] == action.get("target") and abs(one["start"] - blow["moment"]) < .4 and entry_of(one).get("face")), None))
        part = motion.drawn_out(action["move"], action["how"], hurt or None)
        if part:
            out.append(tuple(world(action["start"] + t) for t in part))
    out.sort()
    return [part for n, part in enumerate(out) if not n or part[0] >= out[n - 1][1]]  # one after the other


def flight_height(age):
    """Both fighters rise on the same parabola relative to contact, in body seconds."""
    return max(0., 4.905 * (.43**2 - age**2))


def fight_pose(pose, age, attacking, blocked, airborne, limb, target=None):
    """Shift the pelvis before foot planting and IK. At contact keep the solved reach."""
    def pulse(centre, width):
        return max(0., 1 - ((age-centre)/width)**2)**2

    load = pulse(-.18, .18) if attacking else 0.
    if attacking and limb in ("rh", "lh") and target in ("head", "guard", "chest"):
        # Roll onto the first two knuckles through the last part of the extension.
        turn = pulse(.016, .18)
        if turn:
            pose[limb+"_roll"] = turn
    recoil = pulse(.12, .12) * (.45 if blocked else 1.) if not attacking else 0.
    landing = pulse(.51, .15) + pulse(-.50, .12) if airborne else 0.
    if load or recoil or landing:
        x, y, z = pose["hips"]
        pose["hips"] = x, y-.048*load-.032*recoil, z-.058*load-.035*recoil-.10*landing
        pose["lean"] += 6*load-8*recoil+11*landing
        pose["nod"] -= 10*recoil
    if not attacking and not blocked and target == "chest" and limb in ("lh", "rh"):
        # An unsuccessful parry passes the cheek. The other arm trails the ribs.
        high, low = ("lh", "rh") if limb == "rh" else ("rh", "lh")
        for hand, goal, offset in ((high, (.59, -.06, .44), -.02), (low, (.68, -.24, -.26), .03)):
            weight = pulse(offset, .24)
            pose[hand] = tuple(a+(b-a)*weight for a,b in zip(pose[hand], goal))
    elif not attacking and not blocked and limb in ("lf", "rf"):
        # A kick catches the defender with the guard open. Keep the forearms
        # out of the boot's path through the hold, then flow into the fall.
        open_guard = pulse(.015, .21)
        for hand, goal in (("lh", (.53,.22,.22)), ("rh", (.39,.36,.14))):
            pose[hand] = tuple(a+(b-a)*open_guard for a,b in zip(pose[hand],goal))
    if airborne:
        tuck = flight_height(age)
        # The planted leg takes the load first. The free knee trails at
        # takeoff, folds under the trunk, then opens ahead of the landing.
        compression = pulse(-.49,.12) + pulse(.51,.19)
        pose["lean"] += 12*compression
        x,y,z = pose["hips"]
        pose["hips"] = x,y-.055*compression,z-.10*compression
        if not blocked and not attacking and target == "head":
            # Carry the struck body away from the fist until the feet brake.
            recoil = ease(age/.35)
            pose["fwd"] -= .33*recoil
            pose["bend"] += 14*pulse(.21,.21)
            pose["lean"] -= 15*pulse(.23,.23)
            pose["rh"] = tuple(v+d*pulse(.26,.26) for v,d in zip(pose["rh"],(.22,-.39,.13)))
        folding = pulse(-.08 if attacking else .16,.30)
        for foot, side in (("lf", 1), ("rf", -1)):
            if attacking and foot == limb:
                continue
            x, y, z = pose[foot]
            front = side == 1
            # The defender folds the leading knee back, clear of the other
            # fighter's boot. The trailing leg extends below the hips.
            reach = .10 if attacking and front else -.24 if front else -.13
            pose[foot] = (x, y+reach*tuck,
                          z+(.31 if front else .13)*tuck + (.27 if front else .08)*folding*tuck)


def fight_recovery(pose, age, attacking, blocked, limb, until, counter, airborne=False):
    """Lead with the hips into a counter or catch the weight on the trailing foot.

    Work in body time, ahead of foot planting. Release all offsets before
    the next contact so that its target and the impact hold stay exact.
    """
    kick = limb in ("lf","rf")
    start = .44 if airborne else .32 if kick else .14
    if age <= start or until <= .24:
        return
    free = ease((until-.24)/.29)
    step = ease((age-start)/.29)
    load = free*step*(1-ease((age-start-.36)/.68))
    settle = free*ease((age-start-.29)/.43)
    left = limb.startswith("l")
    direction = (1 if left else -1) * (1 if attacking else -1)
    x,y,z = pose["hips"]
    if attacking:
        # The shoulder follows through less on a block or a failed attack.
        weight = .58 if blocked else 1.
        pose["hips"] = x+.046*direction*load, y+.086*load*weight, z-.084*load
        pose["lean"] += 12*load*weight - 4*settle
        pose["twist"] += direction*(18*load+7*settle)
        pose["bend"] += 8*direction*load
        low = "lh" if left else "rh"
    else:
        # A braced guard absorbs less distance. The released arm covers the
        # face while the opposite shoulder winds up for the reply.
        weight = .46 if blocked else 1.
        pose["hips"] = x-.07*direction*load, y-.10*load*weight, z-.13*load*weight
        pose["lean"] += (17 if counter else 9)*load*weight
        pose["bend"] -= 13*direction*load
        pose["nod"] += 11*load*weight
        pose["twist"] -= direction*(19*load+8*settle)
        low = "rh" if left else "lh"
        if math.isinf(until):
            # The rear foot plants before the leading foot gathers back in.
            pose["fwd"] -= .21*weight*step*free
    if counter in ("lh","rh"):
        low = counter
    for hand in ("lh","rh"):
        a,b,c = pose[hand]
        if hand == low:
            pose[hand] = a+.18*load, b-.34*load-.16*settle, c-.28*load-.18*settle
        else:
            pose[hand] = a-.09*load, b-.17*load, c+.21*load+.08*settle
    if not attacking and not blocked and math.isinf(until) and not airborne:
        # Fold over the hit. The chin lifts after the eyes have found the
        # opponent, and the leading glove comes back up alongside the jaw.
        fold = ease((age-.42)/.37)*(1-ease((age-1.02)/.59))
        guard = ease((age-.73)/.48)*(1-ease((age-1.41)/.55))
        pose["lean"] += 14*fold
        pose["nod"] += 19*fold-6*guard
        pose["tilt"] -= direction*(9*fold-5*guard)
        pose["twist"] += 19*guard
        # Keep the knuckles in front of the collar as the chest turns.
        cover = ease((age-.28)/.30)
        for hand, goal in (("lh",(.045,.58,.026 if kick else .13)), ("rh",(.18,.49,-.12 if kick else -.06))):
            weight = guard if hand == "lh" else cover
            pose[hand] = tuple(a+(b-a)*weight for a,b in zip(pose[hand],goal))


def fight_face(face, age, attacking, blocked, side, landing=None, heading=0., recovering=False):
    """Contact, delayed exhale and recovery. Keep the speaking mouth independent."""
    if recovering and age >= .56:
        catch = ease((age-.56)/.29)
        focus = ease((age-.91)/.21)
        breath = math.sin(math.pi*ease((age-.56)/.89))
        face.update(face="fight", strength=.35+.58*focus, tension=.28+.42*focus,
                    blink=.82*catch*(1-focus), brow_bias=side*(.52-.74*focus),
                    look=heading*(.09+.47*focus), vertical_gaze=-.5+.94*focus,
                    gap=.06+.44*breath+.08*focus)
        return
    if landing is not None and age > .36 and not attacking and not blocked:
        slam = max(0., 1-abs(age-landing)/.18)
        breath = math.exp(-max(0., age-landing)*1.8)
        face.update(face="hurt", strength=.68+.32*slam, blink=max(face["blink"], .68+.32*slam),
                    brow_bias=-.46*side, tension=.38+.52*slam, compress=.76*slam,
                    gap=.09+.18*breath+.32*slam, vertical_gaze=-.48,
                    open_hand=.66*ease((age-.36)/.32) + .2*slam)
        return
    if -.60 < age <= 0:
        # Keep the target in sight through the wind-up. The eyes lead the
        # head, then narrow as the body commits. A hit can still close them.
        lock = ease((age+.60)/.18)
        brace = ease((age+.42)/.23)
        face.update(blink=0., look=heading*(.77*lock-.41*brace),
                    vertical_gaze=.28*brace, brow_bias=.38*side*lock)
        if attacking:
            face.update(face="fight", strength=.57+.30*brace, tension=.36*brace,
                        gap=.06+.22*lock-.20*brace)
        elif not blocked:
            face.update(face="wide_eyes", strength=.32+.53*lock, shock=.56*lock, gap=.16*lock)
    if not -.28 < age < .72:
        return
    strain = max(0., 1 - abs(age)/(.28 if age < 0 else .72))**2
    if attacking:
        if age > 0:
            face.update(blink=0., look=heading*.36*strain, vertical_gaze=.28*strain)
        face.update(face="fight", strength=.72+.28*strain, brow_bias=side*.45*strain,
                    follow=-side*strain, tension=.36+.33*strain)
        face["gap"] = .08+.51*strain
    else:
        flinch = strain*(.39 if blocked else 1.)
        # The eyes track the incoming fist until the last two frames.
        squeeze = ease((age+.09)/.09) * (1-ease((age-.04)/.22))
        breath = max(0., 1-abs(age-.15)/.24)
        if not blocked and age < -.09:
            return
        face.update(face="fight" if blocked else "hurt", strength=.55+.45*flinch if blocked else flinch,
                    shock=0.,
                    blink=max(face["blink"], squeeze*(.17 if blocked else 1.)), brow_bias=-side*flinch, tension=flinch,
                    follow=side*1.7*flinch, compress=flinch, vertical_gaze=-.52*flinch,
                    gap=.27*flinch+(.06 if blocked else .52)*breath)


def freeze(t, stops):
    """Turns the time of the world into body time: at each hit both bodies stand still for a moment."""
    for moment, seconds in stops:
        if t > moment:
            t -= min(seconds, t - moment)
    return t


# What controls a blow, and what keeps count of the way. A join between two moves leaves it alone.
_NOT_JOINED = {"step", "aim", "fwd", "side"}
_FASTEST = 420.0, 7.0  # degrees, and arm or leg lengths, in each second: what a join may carry over from the move before


def carried(gap, pace, t, long):
    """What is left of a difference `gap` after `t` seconds, if it starts with speed `pace` and is gone after `long`, without a jerk at either end."""
    if t >= long:
        return 0.0
    a = -(6 * pace * long + 12 * gap) / (2 * long ** 5)
    b = (16 * pace * long + 30 * gap) / (2 * long ** 4)
    c = -(12 * pace * long + 20 * gap) / (2 * long ** 3)
    return ((((a * t + b) * t + c) * t) * t + pace) * t + gap


LIBRARY = {}  # what acting.py adds: name -> function(how, posture, armed) that builds the entry
POSTURES = {"stand": REST, "guard": GUARD}  # in what somebody stays when nothing else is asked. acting.py adds kneeling, sitting and lying
_BUILT = {}


def look_up(name, how=None, posture="stand", armed=None):
    """What a body does in an action: one that acting.py builds from the wishes of the director, or a ready-made move. Without wishes it is the ready-made one."""
    if name not in LIBRARY or how is None and name in MOVES:
        return MOVES[name]
    key = name, tuple(sorted((how or {}).items())), posture, armed
    if key not in _BUILT:
        _BUILT[key] = {"name": name, **LIBRARY[name](how or {}, posture, armed)}
    return _BUILT[key]


def play(entry, t, manner=None):
    """The pose at second t of an entry that is no walk. Temperament colours everything but blows and falls: those obey the target."""
    own = MANNERS[manner or "steady"]
    if entry.get("library"):
        if "track" not in entry:
            entry["track"] = line_up(entry["keys"], entry.get("contact"), entry.get("snaps", ())), swings(entry)
        t = t % entry["seconds"] if entry.get("loop") else min(max(t, 0), entry["seconds"])
        now = read(entry["track"], REST, t, entry)
        return now if not own or "contact" in entry or entry.get("face") or not entry.get("calm") else coloured(now, own, .5)
    return sample(entry["name"], t, manner)


def tipped(pose):
    """How far a body is from upright, in degrees."""
    return math.degrees(math.acos(max(-1, min(1, math.cos(math.radians(pose["pitch"])) * math.cos(math.radians(pose.get("tip", 0)))))))


def _round_turn(angle):
    """The part of a rotation that can be seen: a full turn is none."""
    return (angle + 180) % 360 - 180


_TURNS = ("turn", "pitch", "roll", "tip")


class Part:
    """Everything one character does in one shot.

    Each action starts where the one before has left the body: at that place, in that posture and with that speed.
    """

    def __init__(self, base, leg, length, moves=None, manner=None, phase=0.0, wide=1.0, armed=None):
        """base: the posture at the start, or "idle", which means standing. moves: whatever knows how this kind of body moves: something with
        `sample`, `speed`, `look_up` and `postures`. People, if nothing is given. phase: where in a breath this character starts, so two of
        them never breathe as one. wide: metres of one unit of `side`. armed: what the right hand holds: "one" or "two" for a weapon that takes
        so many hands, "full" for anything else, None if it is free."""
        self.posture = "stand" if base == "idle" else base
        self.leg, self.length, self.acts, self.start_fwd, self.phase, self.wide, self.armed = leg, length, [], 0.0, phase, wide, armed
        self.person, self.manner = moves is None or getattr(moves, "MOVES", None) is MOVES, manner
        self.body = None if self.person else moves
        self.relax = None  # from here on nobody has to be on guard any more
        self._joins, self._paths = {}, {}

    @property
    def base(self):
        return "idle" if self.posture == "stand" else self.posture

    def sample(self, name, t):
        return (self.body.sample if self.body else sample)(name, t, self.manner)

    def _look_up(self, *wishes):
        return (self.body.look_up if self.body else look_up)(*wishes)

    def _play(self, entry, t):
        return (self.body.play if self.body else play)(entry, t, self.manner)

    def _posed(self, posture):
        return dict((self.body.postures if self.body else POSTURES)[posture])

    def add(self, name, start, how=None, **more):
        """more: lunge (metres on the way to the target), face (the direction in which the body turns, in degrees from where it stood at first),
        metres (how far a walk goes)."""
        self.acts.append({"move": name, "how": how or {}, "wishes": how, "start": start, "lunge": 0.0, "rise": 0.0, "dip": 0.0, "bow": 0.0, "back": 0.0, "push": 1.0, "face": None, "metres": None, **more})
        self.acts.sort(key=lambda act: act["start"])
        posture = self.posture
        for act in self.acts:
            act["entry"], act["from"] = self._look_up(act["move"], act["wishes"], posture, self.armed), posture
            if self.body and "gait" in act["entry"] and act["metres"] and act.get("seconds"):  # short legs have to trot where others walk
                for faster in ("trot", "run"):
                    if faster in self.body.MOVES and act["metres"] / act["seconds"] > 1.5 * self.body.speed(act["entry"]["name"], self.leg, self.manner):
                        act["entry"] = {**self.body.MOVES[faster], **{k: act["entry"][k] for k in ("low", "weak", "natural") if k in act["entry"]}}
            before = self.acts[self.acts.index(act) - 1] if self.acts.index(act) else None
            if self.person and before and act["move"] in ("look", "nod", "shake_head") and before["entry"].get("stay") and before["entry"].get("library") and not before["entry"].get("contact") and before["entry"]["ends"] == posture:
                last, arms = before["entry"]["keys"][-1][1], ("lh", "rh", "blade", "shrug")  # only the head moves: the arms stay where they were
                held = before["entry"].get("places")
                act["entry"] = {**act["entry"], "keys": [(t, {**one, **{part: last[part] for part in arms}}) for t, one in act["entry"]["keys"]], **({"places": [(0, *held[-1][1:]), (act["entry"]["seconds"], *held[-1][1:])], "stay": True} if held else {"stay": True})}
                act["entry"].pop("track", None)
            posture = self._ends(act)
        self._joins.clear()
        return next(act for act in self.acts if act["move"] == name and act["start"] == start)

    @staticmethod
    def _ends(act):
        entry = act["entry"]
        return entry.get("ends") or ("lie_back" if entry.get("face") and entry.get("stay") else act["from"])

    def settle(self):
        """Whoever walks in arrives at their place, so they have to start further back."""
        self.start_fwd = -sum(self._walked(n, self.length) for n in range(len(self.acts)) if self.acts[n]["metres"] is None)
        self._joins.clear()

    def _until(self, n):
        """When the next action starts, or this walk has reached its end."""
        act = self.acts[n]
        after = self.acts[n + 1]["start"] if n + 1 < len(self.acts) else self.length
        return min(after, act["start"] + act["seconds"]) if act.get("seconds") else after

    def _pace(self, n, t):
        """How fast somebody walks `t` seconds after the start of a walk, compared with full speed: they start slowly and brake before the next move."""
        act, whole = self.acts[n], self._until(n) - self.acts[n]["start"]
        before = self.acts[n - 1]["entry"] if n else {}
        ends = act.get("seconds") and act["start"] + act["seconds"] < (self.acts[n + 1]["start"] if n + 1 < len(self.acts) else self.length) + .02
        after = self.acts[n + 1]["entry"] if n + 1 < len(self.acts) else {} if ends else {"gait": 1}  # at a cut nobody stops
        begin = min(.40, whole * .4) if (act["start"] > 0 or act.get("seconds")) and "gait" not in before and not act.get("moving") else 0
        brake = min(act["entry"]["seconds"] * .6, whole * .4) if "gait" not in after else 0
        t, whole = t - act.get("wait", 0), whole - act.get("wait", 0)  # somebody who turns round first
        if not 0 <= t <= whole:
            return 0.0
        return min(.25 + .75 * ease(t / begin) if begin and t < begin else 1.0, .12 + .88 * ease((whole - t) / brake) if brake and t > whole - brake else 1.0)

    def _path(self, n):
        """(metres gone, share of a cycle, speed) at every 96th of a second of a walk."""
        act = self.acts[n]
        whole = max(0.0, self._until(n) - act["start"])
        goes = n and "gait" in self.acts[n - 1]["entry"] and self._until(n - 1) > act["start"] - .02  # the feet go on where the last walk has left them
        begins = self._path(n - 1)[-1][1] if goes else act.get("phase", self.phase if act.get("moving") else 0.0 if not act["start"] and act["metres"] is None else .30)  # from a stand: one foot stays, the other one goes
        key = n, act["start"], whole, act["metres"], act.get("seconds"), len(self.acts), begins
        if key in self._paths:
            return self._paths[key]
        entry, body = act["entry"], self.body
        name, manner = entry.get("gait_of", act["move"]) if self.person else entry["name"], entry.get("manner") or self.manner
        full = (body.speed if body else speed)(name, self.leg, manner)
        paces = [self._pace(n, i / 96) for i in range(int(whole * 96) + 2)]
        gone = [0.0]
        for a, b in zip(paces, paces[1:]):
            gone.append(gone[-1] + full * (a + b) / 192)
        much = act["metres"] / gone[-1] if act["metres"] is not None and gone[-1] > 1e-6 else 1.0
        turns, out = begins, []
        for i, (pace, way) in enumerate(zip(paces, gone)):
            if i:
                step = (cycle if self.person else body.cycle)(name, self.leg, manner, pace)
                turns += abs(way - gone[i - 1]) * abs(much) / max(.05, step) if abs(much) < 1.7 else abs(way - gone[i - 1]) * 1.7 / max(.05, step)
            out.append((way * much, turns, pace))
        self._paths[key] = out
        return out

    def footfalls(self, n):
        """Return local heel contacts from the same half cycles that plant the feet."""
        previous = -1
        for i, (_,turns,_) in enumerate(self._path(n)):
            half = int(2*turns)
            if half != previous and (i or turns == 0):
                yield i/96, half
            previous = half

    def _walk(self, n, local):
        path = self._path(n)
        i = min(max(local, 0) * 96, len(path) - 1.0001) if len(path) > 1 else 0
        k = int(i)
        return tuple(a + (b - a) * (i - k) for a, b in zip(path[k], path[min(k + 1, len(path) - 1)]))

    def _walked(self, n, t):
        act = self.acts[n]
        return self._walk(n, min(t, self._until(n)) - act["start"])[0] if "gait" in act["entry"] else 0.0

    def _ground(self, t, posture=None):
        """What the body does when it is not asked to do anything."""
        posture = posture or self.posture
        if posture not in ("stand", "guard"):
            return self._posed(posture)
        if posture == "guard" and self.armed in ("one", "two") and self.person:
            now = self._posed("armed")
            beat = math.sin(2 * math.pi * (.62 * t + self.phase))
            x, y, z = now["hips"]
            now["hips"], now["twist"] = (x + .012 * math.sin(2 * math.pi * (.23 * t + self.phase)), y + .012 * beat, z + .010 * beat), now["twist"] + 2 * beat
            a, b, c = now["blade"]
            now["blade"] = (a + .05 * math.sin(2 * math.pi * (.31 * t + self.phase)), b, c + .05 * beat)
            return now if self.relax is None or t <= self.relax else mix(now, self.sample("idle", t), ease((t - self.relax) / 1.0))
        now = self.sample("idle" if posture == "stand" else posture, t)
        if posture == "guard" and self.person and self.manner != "mechanical":
            # On the balls of the feet: a small bounce, a step in and a step out, and now and then a feint.
            whole = 2 * math.pi
            beat = math.sin(whole * (1.7 * t + self.phase))
            x, y, z = now["hips"]
            now["rt"] += 5 * beat
            now["fwd"] += .13 * math.sin(whole * (.29 * t + self.phase)) + .06 * math.sin(whole * (.67 * t + 2 * self.phase))
            count, since = divmod(t / 1.15 + self.phase * 5, 1)
            chance = math.modf(math.sin(count * 12.9898 + self.phase * 78.233) * 43758.5453)[0] % 1
            fake = math.sin(math.pi * min(1, since / .36)) ** 2
            if chance < .36:  # the front hand flicks out
                out, ahead, up = now["lh"]
                now["lh"], now["twist"], now["hip_yaw"] = (out - .05 * fake, ahead + .26 * fake, up + .06 * fake), now["twist"] - 9 * fake, now["hip_yaw"] - 5 * fake
            elif chance < .66:  # down, as if to go for the legs
                z, now["lean"], now["nod"] = z - .075 * fake, now["lean"] + 7 * fake, now["nod"] - 5 * fake
            elif chance < .88:  # the head slips to one side
                side = 1 if chance < .77 else -1
                x, now["bend"], now["tilt"] = x + side * .03 * fake, now["bend"] - side * 10 * fake, now["tilt"] - side * 5 * fake
            now["hips"] = (x + .012 * math.sin(whole * (.62 * t + self.phase)), y, z + .013 * beat)
        if self.relax is not None and t > self.relax and posture == "guard":
            now = mix(now, self.sample("idle", t), ease((t - self.relax) / 1.0))
        return now

    def _alone(self, n, t):
        """One action and what follows it, seen from the place and the direction in which it started."""
        act = self.acts[n]
        move, local, posture = act["entry"], t - act["start"], self._ends(act)
        if "gait" in move:
            gone, phase, pace = self._walk(n, min(t, self._until(n)) - act["start"])
            now = self.body.walk(move, act["move"], phase, pace, self.manner) if self.body else go(move, act["move"], phase, pace, self.manner)
            now["fwd"] += gone * (-1 if move.get("backwards") else 1)
        else:
            now = self._play(move, local)
        if self.person and act["from"] == "stand" and move.get("keys") and move["keys"][0][1] == GUARD and not move.get("face"):
            # Written for fighters. Somebody who jumps for joy starts and ends without raised fists.
            fists = 1 - ease(min(local, move["seconds"] - local) / .2)
            if fists:
                now = mix(now, {**self._ground(t, "stand"), **{k: now[k] for k in ("fwd", "side", "up", "turn", "step", "aim")}}, fists)
        if move.get("face"):
            now["fwd"] *= act["push"]
        now["fwd"] += now["step"] * act["lunge"]
        if act["back"]:  # out from under a large body, once the blow has landed
            now["fwd"] -= act["back"] * ease((local - move["contact"] - .12) / .45)
        now["up"] += now["aim"] * act["rise"]
        if act.get("across"):
            limb = move["limb"]
            x, y, z = now[limb]
            now[limb] = (x + now["aim"] * act["across"], y, z)
        now["lean"] += now["step"] * act["bow"]
        if act["dip"]:
            now["hips"] = (*now["hips"][:2], max(-.7, now["hips"][2] - now["aim"] * act["dip"]))
        if act.get("missed") and move["contact"] < local < move["contact"] + .45:
            # Nothing stops this blow. It pulls the whole body on, and only then comes back.
            for part, pair in self._swept(act).items():
                if isinstance(pair, list):
                    now[part] = tuple(v + carried(0.0, pace, local - move["contact"], .45) for v, pace in zip(now[part], pair))
                else:
                    now[part] += carried(0.0, pair, local - move["contact"], .45)
        end = self._until(n) - act["start"] if "gait" in move else move["seconds"]
        if local > end and not move.get("loop") and not move.get("stay") and ("gait" not in move or act.get("seconds")):
            rest = self._ground(t, posture)
            # Nobody stays within reach after a blow: some of the way in is taken back.
            out = .55 * now["step"] * act["lunge"] if act["lunge"] > 0 and self.person and move.get("contact") and not move.get("touch") else 0
            rest.update(fwd=now["fwd"] + rest["fwd"] - out * ease((local - end) / .8), side=now["side"] + rest["side"], **{k: now[k] - _round_turn(now[k]) + rest[k] for k in _TURNS[1:] if k in now}, turn=now["turn"] + rest["turn"])
            now = mix(now, rest, ease((local - end) / .45))
        elif move.get("stay") and move.get("face") and self.person and posture == "lie_back":
            # On the ground, but not switched off: the chest heaves, and the head tries to come up.
            tried = ease((local - end - .15) / .7) * (.55 + .45 * math.sin(2.3 * (local - end)))
            now["lean"] += 13 * tried
            now["nod"] += 12 * tried
            now["look"] += 14 * tried
            now["lf"] = (now["lf"][0], now["lf"][1] - .10 * tried, now["lf"][2] + .05 * tried)
        return now

    def _swept(self, act):
        """The speed of every part at the moment a blow would land."""
        entry = act["entry"]
        key = "swept", id(entry)
        if key not in self._joins:
            contact, step = entry["contact"], 1 / 240
            a, b = self._play(entry, contact - step), self._play(entry, contact)
            slow = lambda x, y, most: max(-most, min(most, (y - x) / step))
            self._joins[key] = {part: [slow(x, y, 4.0) for x, y in zip(a[part], b[part])] if isinstance(b[part], tuple) else slow(a[part], b[part], 4.0 if part in ("up", "side") else 260.0)
                                for part in b if part not in _NOT_JOINED}
        return self._joins[key]

    def _heading(self, n):
        """The direction in which the body faces once action n has begun, without the turns that belong to the action itself."""
        for act in reversed(self.acts[:n + 1]):
            if act["face"] is not None:
                return act["face"]
        return 0.0

    def _join(self, n):
        """Where the body was at the start of action n, and what else was different, with its speed."""
        key = (n, *((a["start"], a["lunge"], a["rise"], a["dip"], a.get("across", 0.),
                    a["bow"], a["back"], a["push"], a["face"], a["metres"])
                   for a in self.acts[:n + 1]), self.relax, self.start_fwd)
        if key not in self._joins:
            start, step, heading = self.acts[n]["start"], 1 / 240, self._heading(n)
            before, earlier, first, second = self.at(start, n), self.at(start - step, n), self._alone(n, start), self._alone(n, start + step)
            join = {}
            for part, value in first.items():
                if part in _NOT_JOINED:
                    continue
                many = isinstance(value, tuple)
                fastest = _FASTEST[many or part in ("up", "shrug")]
                rows = zip(*(x[part] if many else (x[part],) for x in (before, earlier, first, second)))
                pairs = []
                for a, b, c, d in rows:
                    gap = a - c - (heading if part == "turn" else 0)
                    if part in _TURNS:  # a full turn is no difference
                        gap = _round_turn(gap)
                    pairs.append((gap, max(-fastest, min(fastest, ((a - b) - (d - c)) / step))))
                join[part] = pairs if many else pairs[0]
            self._joins[key] = before["fwd"], before["side"], first["fwd"], first["side"], join
        return self._joins[key]

    def at(self, t, count=None):
        """The pose at body time t. `fwd` and `side` are the way from the character's place, `turn` is the turn from its first direction."""
        n = next((i for i in reversed(range(len(self.acts) if count is None else count)) if self.acts[i]["start"] <= t), None)
        if n is None:
            now = self._ground(t)
            now["fwd"] += self.start_fwd
            return now
        act = self.acts[n]
        move, local, now, heading = act["entry"], t - act["start"], self._alone(n, t), self._heading(n)
        first = act["start"] <= 0 and (act["from"] in ("stand", "guard") and not move.get("library") or act.get("moving"))  # nothing was before
        ahead, aside, gone, off, join = (self.start_fwd, 0.0, 0.0, 0.0, {}) if first else self._join(n)
        way, gone, off = math.radians(heading), now["fwd"] - gone, now["side"] - off
        now["fwd"] = ahead + gone * math.cos(way) - off * self.wide * math.sin(way)
        now["side"] = aside + (gone * math.sin(way) / self.wide + off * math.cos(way))
        now["turn"] += heading
        # A blow is ready long before it lands. A hit throws the body at once.
        long = min(.30, move["contact"] * .75) if "contact" in move else .10 if move.get("face") else move.get("begin", .32)
        if (self.acts[n - 1]["entry"].get("stay") if n else act["from"] not in ("stand", "guard")) and "contact" not in move and not move.get("library"):
            long = .6  # getting up from the ground takes a while
        turning = max(long, min(.75, abs(join["turn"][0]) / 260)) if join else long
        for part, pair in join.items():
            time = turning if part == "turn" else long
            if local < time:
                if isinstance(pair, list):
                    goal = now[part]
                    now[part] = tuple(v + carried(gap, pace, local, time) for v, (gap, pace) in zip(goal, pair))
                    if self.person and part in ("lh", "rh") and "contact" not in move:
                        now[part] = _round(now[part], tuple(v + gap for v, (gap, _) in zip(goal, pair)), goal, 1 - carried(1.0, 0.0, local, time))
                else:
                    now[part] += carried(*pair, local, time)
        return now

    def tired(self, t):
        """0 to 1: how hard somebody breathes after blows and falls."""
        return max((1 - ease((t - a["start"]) / 5) for a in self.acts if a["start"] <= t and ("contact" in a["entry"] and not a["entry"].get("touch") or a["entry"].get("face") or a["move"] in ("run", "jump") or a["entry"].get("hard"))), default=0.0)

    def alive(self, now, t):
        """Adds breath and small shifts of weight. Nobody who lives is ever quite still. Around a blow there is none."""
        if self.manner == "mechanical":
            return now
        still, own, whole = 1 - now["aim"], self.phase * 2 * math.pi, 2 * math.pi
        hard = self.tired(t)
        breath = (1 - .6 * hard) * math.sin(whole * .27 * t + own) + 1.5 * hard * math.sin(whole * .68 * t + own)
        sway = math.sin(whole * .11 * t + own * 1.7) + .5 * math.sin(whole * .19 * t + own * 2.3)
        glance = math.sin(whole * .083 * t + own * 3.1) * math.sin(whole * .21 * t + own)
        x, y, z = now["hips"]
        stands = 1 if tipped(now) < 30 else 0
        now["hips"] = (x + .009 * sway * stands * still, y, z + .0025 * breath * still)
        for part, amount in (("lean", .75 * breath), ("nod", -.55 * breath + .8 * glance), ("hip_roll", 1.0 * sway * stands), ("look", 2.4 * glance), ("tilt", 1.0 * glance - .5 * sway)):
            now[part] += amount * still
        if self.person:
            now["shrug"] += .10 * breath * still
            for hand in ("lh", "rh"):
                x, y, z = now[hand]
                now[hand] = (x + .004 * breath * still, y + .003 * sway * still, z + .010 * breath * still)
        return now

    def act_at(self, t):
        """The last action that has begun, or None."""
        return next((a for a in reversed(self.acts) if a["start"] <= t), None)

    def doing(self, t):
        """The action that goes on at this moment, or None if the body only stays in its posture."""
        act = self.act_at(t)
        entry = act["entry"] if act else {}
        return act if act and (t - act["start"] <= (act.get("seconds") or entry["seconds"]) or entry.get("stay") or entry.get("loop") or "gait" in entry and not act.get("seconds")) else None


def go(entry, name, phase, pace, manner=None):
    """A person who walks or runs: one moment of it."""
    manner = entry.get("manner") or manner
    if entry.get("backwards"):  # the same steps the other way round
        phase = -phase
    now = coloured(stride(entry.get("gait_of", name), phase, manner, pace), MANNERS[manner or "steady"], 1)
    return entry["shape"](now, phase, pace) if entry.get("shape") else now


def entry_of(action):
    return look_up(action["move"], action.get("how"))


def in_order(actions):
    """The same actions, but nobody falls before the blow has landed: a hurt that was planned for the start of an attack waits for its contact."""
    out = [dict(action) for action in actions]
    for blow in actions:
        move = entry_of(blow)
        if "contact" in move and not move.get("touch") and blow.get("target"):
            for hurt in out:
                if hurt["who"] == blow["target"] and entry_of(hurt).get("face") and blow["start"] - .2 <= hurt["start"] < blow["start"] + move["contact"]:
                    hurt["start"] = blow["start"] + move["contact"]
    return out


def escapes(entry, local, target):
    """True if an action has taken this part of the body out of the way of a blow by then."""
    if "gait" in entry:
        return False
    now, first = (play(entry, min(t, entry["seconds"])) for t in (local, 0))
    if abs(now["side"] - first["side"]) > .30 or now["fwd"] - first["fwd"] < -.45:
        return True
    if target == "knee":
        return now["up"] > .25
    return now["up"] + now["hips"][2] < -.27 or tipped(now) > 50


def fall_events(parts, stops, length):
    """Actor and film time for each uninterrupted landing, including contact holds."""
    for who, part in parts.items():
        for act, after in zip(part.acts, [*part.acts[1:], None]):
            ground = act["start"] + act["entry"].get("lands", math.inf)
            if ground < length and (not after or after["start"] > ground):
                yield who, ground + sum(seconds for start, seconds in stops if start < ground)


def fight(shot, reactions):
    """When every blow of a shot arrives and what it does. The picture and the sound both follow this.

    reactions: {attack: reaction}. Returns the blows in order, and the moments at which somebody falls to the ground.
    `moment` is in body time. `time` is in film time, which is later, because both bodies stand still for a moment at every hit.
    It is the first frame that shows the blow. In a shot that goes on with an action (`take`), film time counts from the start of this shot,
    so what happened before the cut has a time below 0.
    """
    take = shot.get("take") or {"frames": shot["frames"], "first": 0}
    length, late, parts, stops, blows, actions = take["frames"] / FPS, take["first"] / FPS, {}, [], [], in_order(shot["actions"])
    begins = shot.get("begins", {})
    for action in actions:
        for name in filter(None, (action["who"], action.get("target"))):
            parts.setdefault(name, Part(begins.get(name, "guard"), 1, length))
        parts[action["who"]].add(action["move"], action["start"], action.get("how"))

    order = sorted((a["start"] + entry_of(a)["contact"], n, a) for n, a in enumerate(actions) if "contact" in entry_of(a) and not entry_of(a).get("touch") and a.get("target"))
    for moment, _, action in order:
        if moment >= length or action["who"] == action["target"]:
            continue
        move, defender = entry_of(action), parts[action["target"]]
        doing = defender.doing(moment)
        answer = doing["move"] if doing else None
        away = answer in ("dodge", "jump") or doing and doing["entry"].get("library") and escapes(doing["entry"], moment - doing["start"], move["target"])
        blow = {"action": action, "moment": moment, "answer": "block" if answer == "parry" else answer, "hit": not away, "reaction": None,
                "time": math.ceil(round((moment + sum(seconds for _, seconds in stops)) * FPS, 4)) / FPS - late}
        blows.append(blow)
        if blow["hit"]:
            stops.append((moment, move["stop"] / FPS))
            planned = any(a["who"] == action["target"] and abs(a["start"] - moment) < .4 and entry_of(a).get("face") for a in actions)
            if blow["answer"] != "block" and not planned:
                blow["reaction"] = move["reaction"] if move.get("library") else reactions.get(action["move"]) or move["reaction"]
                defender.add(blow["reaction"], moment)
    slow, on_film = slowed(actions, blows), lambda t: t
    if slow:
        from motion import drawn
        on_film = lambda t: drawn(t, slow)
        for blow in blows:
            blow["time"] = math.ceil(round(on_film(blow["moment"] + sum(seconds for start, seconds in stops if start < blow["moment"])) * FPS, 4)) / FPS - late
    return blows, sorted(on_film(time) - late for _, time in fall_events(parts, stops, length))


def speak(pose_now, body, strength, talking):
    """Adds the voice direction to the body. `talking` is 0 to 1 and nods with the voice."""
    amount, out = .4 + .6 * strength, dict(pose_now)
    for name, value in BODIES[body].items():
        if name in ("lh", "rh"):
            out[name] = tuple(x + (y - x) * amount * .8 for x, y in zip(out[name], value))
        elif name == "hips":
            out[name] = tuple(x + y * amount for x, y in zip(out[name], value))
        else:
            out[name] += value * amount
    for hand in ("lh", "rh"):  # raised fists would hide the face from the camera
        x, y, z = out[hand]
        out[hand] = (x + .10, y * .85, z - .30) if z > -.35 else (x, y, z)
    out["nod"] -= 3.5 * talking
    return out
