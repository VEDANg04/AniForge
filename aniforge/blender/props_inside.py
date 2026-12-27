"""Things of rooms. Every maker gets a Kit, the two colours that were chosen for this film, a source of chance and whether lamps burn.

Metres, the front looks to -y, the middle of the foot is at 0. Things for a wall hang with their back at y=0 and their middle at x=0, z=0 is their
lower edge. Things from above hang down from z=0. The sizes agree with shared/place.py.
"""

import math

import numpy as np

from kit import Kit, ball, blend, box, drape, lathe, many_boxes, outline, placed, plain_box, rgb, tube

STEEL, DARK, PAPER, GOLD = "#8c949c", "#2c3036", "#f4efe2", "#d8ac48"
BRIGHT = ["#c8402e", "#e0a02c", "#2f7a86", "#4c8a4e", "#7a5aa0", "#d86a34", "#3f64a8", "#e8dcc0"]


def bright(rng):
    return BRIGHT[rng.integers(len(BRIGHT))]


def glowing(colour, much=1.0, light=1.0):
    out = rgb(colour, light)
    out[3] = much
    return out


def legs(kit, w, d, high, colour, thick=.045, paint="matte", round_=False, at=(0, 0), inset=.04):
    for x in (-1, 1):
        for y in (-1, 1):
            px, py = at[0] + x * (w / 2 - inset), at[1] + y * (d / 2 - inset)
            kit.add(tube([(px, py, 0), (px, py, high)], thick * .5, 8) if round_ else box((px, py, high / 2), (thick, thick, high)), colour, paint, round_)


def plate(kit, x, y, z, r, colour, thick=.012, paint="gloss"):
    kit.add(lathe([(r * .5, 0), (r, thick), (r * .96, thick * 1.4), (r * .5, thick * .6)], 14, (x, y, z)), colour, paint, True)


# --- on a wall ---

def window(kit, one, two, rng, lit, w=1.3, h=1.5):
    """Only the frame: the wall behind it is open, and one looks out."""
    frame = rgb(two)
    for x in (-1, 1):
        kit.add(box((x * (w / 2 + .04), -.03, h / 2), (.09, .13, h + .16)), frame)
    kit.add(box((0, -.03, h + .04), (w + .18, .13, .09)), frame)
    kit.add(box((0, -.09, -.05), (w + .30, .26, .07)), frame)
    kit.add(box((0, -.02, h / 2), (.055, .06, h)), frame)
    for z in (.36, .70):
        kit.add(box((0, -.015, h * z), (w, .045, .04)), frame, line=0)


def door(kit, one, two, rng, lit, w=1.0, h=2.1, ajar=False):
    """ajar: it stands open, and one looks out through the wall."""
    leaf = Kit(kit.line)
    leaf.add(box((0, -.02, h / 2), (w, .05, h)), one)
    for x in (-1, 1):
        for z, high in ((h * .27, h * .36), (h * .71, h * .38)):
            leaf.add(box((x * w * .22, -.05, z), (w * .32, .02, high)), rgb(one) * .86, line=0)
    leaf.add(ball((w * .38, -.08, h * .47), .035, 8, 6), GOLD, "metal", True, line=0)
    if ajar:
        kit.join(Kit(kit.line).join(leaf, (w / 2, 0, 0)), (-w / 2, -.02, 0), turn=-78)
    else:
        kit.join(leaf)
    for x in (-1, 1):
        kit.add(box((x * (w / 2 + .05), -.035, h / 2 + .03), (.11, .11, h + .06)), two)
    kit.add(box((0, -.04, h + .06), (w + .24, .12, .12)), two)


def curtains(kit, one, two, rng, lit, w=1.7, h=2.2):
    kit.add(tube([(-w / 2 - .12, -.10, h + .02), (w / 2 + .12, -.10, h + .02)], .016, 6), two, "metal", True)
    for side in (-1, 1):
        kit.add(placed(drape(w * .30, h, 4, .035, .18, seed=side), (side * w * .38, -.10, 0)), one, "cloth", True)


def blackboard(kit, one, two, rng, lit, w=3.0, h=1.2):
    kit.add(box((0, -.03, h / 2), (w, .05, h)), one)
    frame = "#8a6238"
    for z in (0, h):
        kit.add(box((0, -.045, z), (w + .14, .08, .07)), frame)
    for x in (-1, 1):
        kit.add(box((x * (w / 2 + .035), -.045, h / 2), (.07, .08, h)), frame)
    kit.add(box((0, -.12, -.02), (w * .96, .12, .03)), frame)
    chalk = blend(one, "#ffffff", .62)
    for line in range(4):  # writing that nobody can read, a circle and a triangle
        x, z = -.43 * w, h * (.84 - .17 * line)
        while x < (.06 if line < 3 else -.16) * w:
            long, shift = rng.uniform(.06, .17), rng.uniform(0, 6)
            t = np.linspace(0, long, max(6, int(long / .009)))
            kit.add(tube(np.stack([x + t, np.full(len(t), -.059), z + .017 * np.sin(t * 260 + shift) * (.65 + .35 * np.sin(t * 71 + shift))], 1), .0036, 3), chalk, line=0)
            x += long + .04
    kit.add(tube([(w * .30 + .22 * math.cos(a), -.06, h * .55 + .22 * math.sin(a)) for a in np.linspace(0, 6.28, 22)], .006, 4), chalk, line=0)
    kit.add(tube([(w * .16, -.06, h * .25), (w * .30, -.06, h * .82), (w * .43, -.06, h * .25), (w * .16, -.06, h * .25)], .005, 4), chalk, line=0)
    for k in range(3):
        kit.add(plain_box((-w * .3 + k * .09, -.13, .005), (.07, .016, .016)), ["#ffffff", "#f2c0c0", "#f4e6a0"][k], line=0)
    kit.add(box((w * .34, -.13, .02), (.16, .06, .045)), "#c86a3c")


def whiteboard(kit, one, two, rng, lit):
    w, h = 2.4, 1.2
    kit.add(box((0, -.03, h / 2), (w, .05, h)), "#f4f6f6", "gloss")
    for z in (0, h):
        kit.add(box((0, -.04, z), (w + .1, .07, .05)), STEEL, "metal")
    for x in (-1, 1):
        kit.add(box((x * (w / 2 + .02), -.04, h / 2), (.05, .07, h)), STEEL, "metal")
    for k in range(7):
        kit.add(plain_box((-w * .22 + rng.uniform(-.1, .1), -.058, h * (.85 - .1 * k)), (rng.uniform(.5, 1.2), .003, .014)), ["#2f4a8a", "#c8402e", "#2c3036"][k % 3], line=0)
    kit.add(box((0, -.10, -.01), (w * .4, .10, .025)), STEEL, "metal")


def notice_board(kit, one, two, rng, lit, w=1.4, h=.9):
    kit.add(box((0, -.02, h / 2), (w, .04, h)), one)
    for z in (0, h):
        kit.add(box((0, -.03, z), (w + .1, .06, .06)), "#7a5634")
    for x in (-1, 1):
        kit.add(box((x * (w / 2 + .03), -.03, h / 2), (.06, .06, h)), "#7a5634")
    for k in range(11):
        a, b = rng.uniform(.13, .24), rng.uniform(.16, .28)
        x, z = -w * .40 + w * .80 * ((k % 6) + .5) / 6, h * (.70 if k < 6 else .28) + rng.uniform(-.05, .05)
        paper = PAPER if rng.random() < .55 else blend(bright(rng), "#ffffff", .45)
        kit.add(placed(box((0, 0, 0), (a, .006, b), .001), (x, -.046, z), roll=rng.uniform(-7, 7)), paper, line=0)
        for j in range(3):
            kit.add(plain_box((x, -.051, z + b * (.22 - .2 * j)), (a * .66, .002, .010)), "#8a8a92", line=0)
        kit.add(ball((x, -.055, z + b * .42), .011, 6, 4), "#d03a2c", line=0)


def picture(kit, one, two, rng, lit, w=.7, h=.55):
    kit.add(box((0, -.02, h / 2), (w, .04, h)), two)
    kit.add(plain_box((0, -.043, h / 2), (w * .84, .006, h * .80)), blend(one, "#f0e8d8", .35), line=0)
    kit.add(placed(outline([(-w * .40, 0), (w * .40, 0), (w * .40, h * .16), (w * .16, h * .34), (-w * .04, h * .18), (-w * .22, h * .30), (-w * .40, h * .12)], .003), (0, -.049, h * .12)), blend(one, "#24343c", .45), line=0)
    kit.add(placed(outline([(math.cos(a) * w * .09, math.sin(a) * w * .09) for a in np.linspace(0, 6.28, 13)[:-1]], .003), (w * .18, -.05, h * .66)), "#f6d890", line=0)


def poster(kit, one, two, rng, lit, w=.6, h=.85):
    """One of four pictures: a mountain under the sun, rings, a city, or somebody's head and shoulders."""
    kind = rng.integers(4)
    one, two = (one, two) if rng.random() < .6 else (two, one)
    dark = blend(one, "#1c2030", .6)
    circle = lambda r, n=19: [(math.cos(a) * r, math.sin(a) * r) for a in np.linspace(0, 6.28, n)[:-1]]
    kit.add(box((0, -.008, h / 2), (w, .008, h), .001), one)
    if kind == 0:
        kit.add(placed(outline(circle(w * .30), .003), (0, -.015, h * .62)), two, line=0)
        kit.add(placed(outline([(-w * .36, 0), (w * .36, 0), (w * .10, h * .32), (-w * .06, h * .26)], .003), (0, -.017, h * .28)), dark, line=0)
    elif kind == 1:
        for k, r in enumerate((.38, .28, .18, .08)):
            kit.add(placed(outline(circle(w * r), .003), (0, -.014 - .002 * k, h * .60)), two if k % 2 == 0 else one, line=0)
    elif kind == 2:
        x = -w * .40
        while x < w * .36:
            a, b = rng.uniform(.09, .16) * w, rng.uniform(.18, .46) * h
            kit.add(plain_box((x + a / 2, -.015, h * .30 + b / 2), (a * .92, .004, b)), dark if rng.random() < .5 else two, line=0)
            x += a
    else:
        kit.add(placed(outline([(-w * .34, 0), (w * .34, 0), (w * .20, h * .16), (-w * .20, h * .16)], .003), (0, -.015, h * .30)), two, line=0)
        kit.add(placed(outline(circle(w * .17), .003), (0, -.017, h * .60)), blend(two, "#f0d8c0", .5), line=0)
        kit.add(placed(outline([(-w * .20, 0), (w * .20, 0), (w * .15, h * .13), (0, h * .19), (-w * .15, h * .13)], .003), (0, -.019, h * .61)), dark, line=0)
    for k in range(3):
        kit.add(plain_box((0, -.015, h * (.20 - .055 * k)), (w * (.7 - .15 * k), .003, .022)), two, line=0)


def scroll(kit, one, two, rng, lit, w=.5, h=1.2):
    kit.add(box((0, -.01, h / 2), (w, .012, h), .001), one)
    kit.add(plain_box((0, -.018, h * .52), (w * .74, .004, h * .70)), PAPER, line=0)
    for z in (0, h):
        kit.add(tube([(-w * .56, -.02, z), (w * .56, -.02, z)], .018, 8), two, "gloss", True)
    ink = "#22242c"
    kit.add(tube([(-w * .16, -.022, h * .28), (-w * .05, -.022, h * .52), (w * .12, -.022, h * .70), (w * .05, -.022, h * .80)], [.014, .010, .006, .002], 5), ink, line=0)
    for _ in range(9):
        kit.add(ball((rng.uniform(-.02, .24) * w, -.024, h * rng.uniform(.55, .82)), (.02, .003, .016), 7, 4), "#d8506a", line=0)


def clock(kit, one, two, rng, lit, r=.18):
    kit.add(placed(lathe([(r, 0), (r * 1.04, .02), (r * 1.04, .05), (r * .96, .06)], 24), (0, 0, r), tip=90), two)
    kit.add(placed(lathe([(r * .90, 0), (r * .90, .012)], 24), (0, -.055, r), tip=90), "#fbf8ee", line=0)
    for k in range(12):
        a = k * math.pi / 6
        kit.add(placed(plain_box((0, 0, r * .76), (.010, .004, .035 if k % 3 else .06)), (0, -.07, r), roll=math.degrees(a)), DARK, line=0)
    for long, turn, thick in ((.44, -58, .018), (.66, 122, .012)):
        kit.add(placed(plain_box((0, 0, r * long / 2), (thick, .004, r * long)), (0, -.074, r), roll=turn), DARK, line=0)


def mirror(kit, one, two, rng, lit, w=.7, h=1.2):
    angle = np.linspace(0, 2 * np.pi, 29)[:-1]
    kit.add(placed(outline(np.stack([np.cos(angle) * w / 2, np.sin(angle) * h / 2], 1), .05), (0, -.03, h / 2)), two, "metal")
    kit.add(placed(outline(np.stack([np.cos(angle) * w * .43, np.sin(angle) * h * .44], 1), .01), (0, -.06, h / 2)), "#c4d8e4", "glass", line=0)


def wall_shelf(kit, one, two, rng, lit, w=1.2):
    kit.add(box((0, -.12, 0), (w, .24, .035)), one)
    for x in (-.38, .38):
        kit.add(box((x * w, -.09, -.09), (.03, .16, .15)), one)
    small_goods(kit, w * .9, -.12, .02, .26, rng, two)


def wall_lamp(kit, one, two, rng, lit):
    kit.add(box((0, -.015, .10), (.10, .03, .18)), one, "metal")
    kit.add(tube([(0, -.02, .12), (0, -.12, .10), (0, -.13, .16)], .010, 6), one, "metal", True)
    kit.add(lathe([(.05, .15), (.10, .19), (.115, .28), (.085, .33)], 14, (0, -.13, 0)), glowing("#ffd890", .95 if lit else .25), smooth=True)


def screen(kit, one, two, rng, lit, w=1.3, h=.75):
    kit.add(box((0, -.04, h / 2), (w, .07, h)), "#23272e", "gloss")
    kit.add(plain_box((0, -.08, h / 2), (w * .94, .006, h * .90)), glowing(one, .92, .55), line=0)
    line = glowing(one, 1, 1.5)
    x = np.linspace(-w * .42, w * .10, 24)
    kit.add(tube(np.stack([x, np.full(24, -.086), h * (.62 + .13 * np.sin(x * 17 + rng.uniform(0, 6)) * np.sin(x * 5))], 1), .006, 4), line, line=0)
    for k in range(6):
        kit.add(plain_box((w * .28, -.086, h * (.80 - .11 * k)), (w * rng.uniform(.10, .26), .004, .022)), glowing(two if k % 3 == 0 else one, 1, 1.2), line=0)
    for k in range(9):
        a = rng.uniform(.04, .22) * h
        kit.add(plain_box((-w * .40 + w * .055 * k, -.086, h * .12 + a / 2), (w * .035, .004, a)), glowing(one, 1, 1.1), line=0)


# --- furniture ---

def chair(kit, one, two, rng, lit, steel=False):
    if steel:
        for x in (-.17, .17):
            kit.add(tube([(x, .17, 0), (x, .18, .42), (x, .21, .84)], .012, 8), two, "metal", True)
            kit.add(tube([(x, -.17, 0), (x, -.17, .42)], .012, 8), two, "metal", True)
            kit.add(tube([(x, -.17, .16), (x, .17, .16)], .009, 6), two, "metal", True, line=0)
    else:
        for x in (-.18, .18):
            kit.add(box((x, -.18, .21), (.042, .042, .42)), two)
            kit.add(placed(box((0, 0, .44), (.042, .042, .88)), (x, .17, 0), tip=-4), two)
        kit.add(box((0, .18, .20), (.34, .025, .035)), two)
    kit.add(box((0, -.01, .435), (.42, .42, .035)), one, "gloss")
    if steel:
        kit.add(placed(box((0, 0, 0), (.38, .022, .20)), (0, .20, .74), tip=-8), one, "gloss")
    else:
        for z in (.60, .72, .84):
            kit.add(placed(box((0, 0, 0), (.36, .022, .07)), (0, .185 + (z - .44) * .07, z), tip=-4), one)


def school_desk(kit, one, two, rng, lit):
    y = -.28
    kit.add(box((0, y, .71), (.65, .45, .032)), one, "gloss")
    kit.add(box((0, y + .02, .62), (.58, .38, .11)), blend(one, "#5a3c22", .35))
    kit.add(plain_box((0, y + .215, .62), (.50, .012, .075)), "#241c18", line=0)
    for x in (-.28, .28):
        for dy in (-.18, .18):
            kit.add(tube([(x, y + dy, 0), (x, y + dy, .57)], .013, 8), two, "metal", True)
        kit.add(tube([(x, y - .18, .10), (x, y + .18, .10)], .010, 6), two, "metal", True, line=0)
    if rng.random() < .45:
        kit.add(placed(box((0, 0, 0), (.24, .17, .025)), (rng.uniform(-.14, .14), y, .742), turn=rng.uniform(-20, 20)), bright(rng))
    if rng.random() < .3:
        kit.add(tube([(.24, y - .1, .735), (.13, y - .16, .735)], .006, 5), "#e0b030", line=0)
    part = Kit(kit.line)
    chair(part, one, two, rng, lit, True)
    kit.join(part, (rng.uniform(-.03, .03), .22 + rng.uniform(0, .10), 0), turn=rng.uniform(-6, 6))


def table(kit, one, two, rng, lit, w=1.4, d=.8, h=.75):
    kit.add(box((0, 0, h - .025), (w, d, .05)), one, "gloss")
    kit.add(box((0, 0, h - .09), (w * .90, d * .84, .09)), two)
    legs(kit, w, d, h - .05, two, .065, inset=.09)


def round_table(kit, one, two, rng, lit):
    kit.add(lathe([(.50, .715), (.515, .735), (.50, .755)], 28), one, "gloss")
    kit.add(lathe([(.30, 0), (.28, .035), (.06, .09), (.045, .40), (.07, .68), (.20, .715)], 14), two, "matte", True)


def low_table(kit, one, two, rng, lit):
    kit.add(box((0, 0, .335), (1.1, .7, .05)), one, "gloss")
    kit.add(box((0, 0, .285), (1.0, .6, .05)), two)
    legs(kit, 1.1, .7, .31, two, .07, inset=.08)


def stool(kit, one, two, rng, lit):
    kit.add(lathe([(.17, .425), (.18, .44), (.17, .46)], 18), one, "gloss")
    for a in (.785, 2.356, 3.927, 5.498):
        kit.add(tube([(math.cos(a) * .17, math.sin(a) * .17, 0), (math.cos(a) * .11, math.sin(a) * .11, .43)], .016, 7), two, "matte", True)
    kit.add(tube([(math.cos(a) * .145, math.sin(a) * .145, .16) for a in np.linspace(0, 6.28, 14)], .009, 5), two, "matte", True, line=0)


def bench(kit, one, two, rng, lit, w=1.6):
    for y in (-.16, -.03, .10):
        kit.add(box((0, y, .44), (w, .11, .035)), one)
    for k, z in enumerate((.62, .77)):
        kit.add(placed(box((0, 0, 0), (w, .028, .11)), (0, .215 + .03 * k, z), tip=-10), one)
    for x in (-w * .40, w * .40):
        kit.add(box((x, -.17, .21), (.055, .055, .42)), two, "metal")
        kit.add(placed(box((0, 0, .42), (.055, .05, .84)), (x, .15, 0), tip=-6), two, "metal")
        kit.add(box((x, -.02, .395), (.05, .38, .045)), two, "metal")


def armchair(kit, one, two, rng, lit, w=.85, seats=1):
    kit.add(box((0, .03, .20), (w, .74, .22), .03), rgb(one) * .86)
    for k in range(seats):
        kit.add(box(((k + .5) * (w - .28) / seats - (w - .28) / 2, -.06, .38), ((w - .28) / seats - .015, .60, .17), .045), one)
    kit.add(placed(box((0, 0, 0), (w - .10, .18, .56), .05), (0, .30, .62), tip=-9), one)
    for x in (-1, 1):
        kit.add(box((x * (w / 2 - .07), -.02, .43), (.15, .74, .34), .045), rgb(one) * .93)
        for y in (-.28, .30):
            kit.add(box((x * (w / 2 - .09), y, .045), (.05, .05, .09)), two)
    if rng.random() < .7:
        kit.add(placed(box((0, 0, 0), (.34, .12, .32), .05), (-(w / 2 - .30), .14, .60), tip=-16, roll=8), two)


def sofa(kit, one, two, rng, lit):
    armchair(kit, one, two, rng, lit, 1.9, 2)


def bed(kit, one, two, rng, lit):
    """Its long side is at the wall, its head on the left."""
    part, w, d = Kit(kit.line), 1.1, 2.0
    part.add(box((0, 0, .28), (w, d, .12)), two)
    legs(part, w, d, .28, two, .08)
    part.add(box((0, d / 2 - .03, .58), (w + .06, .06, .66)), two)
    part.add(box((0, -d / 2 + .03, .36), (w + .06, .06, .28)), two)
    part.add(box((0, -.02, .42), (w - .04, d - .12, .18), .05), "#f2eee4")
    part.add(box((0, -.32, .50), (w + .04, d * .62, .10), .045), one)
    part.add(box((0, d * .02, .555), (w + .02, .22, .05), .02), blend(one, "#ffffff", .5))
    part.add(placed(box((0, 0, 0), (w * .66, .36, .13), .06), (0, d / 2 - .30, .57), tip=14), "#fbf9f2")
    kit.join(part, turn=90)


def throne(kit, one, two, rng, lit):
    kit.add(box((0, 0, .09), (1.3, 1.2, .18)), blend(two, "#6a6058", .5))
    kit.add(box((0, 0, .38), (.95, .8, .42)), two)
    kit.add(box((0, -.03, .62), (.74, .68, .10), .04), one)
    kit.add(box((0, .36, 1.12), (.92, .14, 1.05)), two)
    kit.add(box((0, .28, 1.10), (.66, .06, .80), .03), one)
    kit.add(placed(outline([(-.52, 0), (.52, 0), (.40, .24), (.20, .22), (0, .48), (-.20, .22), (-.40, .24)], .15), (0, .36, 1.62)), GOLD, "metal")
    for x in (-1, 1):
        kit.add(box((x * .47, -.02, .72), (.13, .78, .14)), GOLD, "metal")
        kit.add(ball((x * .47, -.40, .78), .09, 12, 8), GOLD, "metal", True)
        kit.add(ball((x * .46, .36, 1.72), .075, 12, 8), GOLD, "metal", True)


def small_goods(kit, w, y, z, tall, rng, colour, paint="gloss"):
    """Jars, pots and boxes on a board."""
    x = -w / 2 + .05
    while x < w / 2 - .06:
        a, b, kind = rng.uniform(.045, .085), rng.uniform(.45, .92) * tall, rng.random()
        tone = blend(colour, bright(rng), rng.uniform(.0, .8))
        if kind < .42:
            kit.add(lathe([(a * .8, 0), (a, b * .3), (a * .95, b * .66), (a * .5, b * .80), (a * .52, b)], 10, (x + a, y + rng.uniform(-.03, .03), z)), tone, paint, True, line=0)
        elif kind < .70:
            kit.add(lathe([(a, 0), (a, b * .74), (a * .98, b * .76)], 10, (x + a, y, z)), blend("#d8e4e4", tone, .5), paint, True, line=0)
            kit.add(lathe([(a * 1.04, b * .76), (a * 1.04, b * .88)], 10, (x + a, y, z)), GOLD, "metal", line=0)
        else:
            kit.add(box((x + a, y, z + b * .32), (a * 1.8, .14, b * .64)), tone, "matte", line=0)
        x += a * 2 + rng.uniform(.01, .05)


def books_row(kit, w, y, z, tall, rng, deep=.20):
    x = -w / 2
    while x < w / 2 - .03:
        a, b = rng.uniform(.018, .048), rng.uniform(.66, .96) * tall
        if rng.random() < .05:
            x += rng.uniform(.04, .12)
            continue
        kit.add(plain_box((x + a / 2, y, z + b / 2), (a - .003, deep, b)), rgb(bright(rng)) * (.85, .85, .85, 1) if rng.random() < .8 else PAPER, line=0)
        if rng.random() < .5:
            kit.add(plain_box((x + a / 2, y - deep / 2 - .001, z + b * .74), (a - .003, .003, .018)), GOLD, line=0)
        x += a


def bookshelf(kit, one, two, rng, lit, w=1.1, h=2.0, d=.32, books=True):
    for x in (-1, 1):
        kit.add(box((x * (w / 2 - .015), 0, h / 2), (.03, d, h)), one)
    kit.add(plain_box((0, d / 2 - .01, h / 2), (w - .04, .015, h - .02)), rgb(one) * .60, line=0)
    kit.add(box((0, 0, h - .02), (w + .04, d + .03, .04)), one)
    kit.add(box((0, 0, .05), (w, d, .10)), one)
    n = 5
    for k in range(n):
        z = .10 + k * (h - .14) / n
        kit.add(plain_box((0, 0, z), (w - .05, d - .03, .025)), rgb(one) * 1.05, line=0)
        if books:
            books_row(kit, w - .08, -.02, z + .013, (h - .14) / n - .04, rng)
        else:
            small_goods(kit, w - .08, -.02, z + .013, (h - .14) / n - .05, rng, two)


def shelf(kit, one, two, rng, lit):
    bookshelf(kit, one, two, rng, lit, 1.2, 1.9, .38, False)


def cupboard(kit, one, two, rng, lit, w=1.1, h=1.9, d=.5):
    kit.add(box((0, 0, h / 2 + .04), (w, d, h - .08)), one)
    kit.add(box((0, -.01, h), (w + .08, d + .06, .06)), two)
    kit.add(box((0, 0, .05), (w - .04, d - .04, .10)), two)
    for x in (-1, 1):
        kit.add(box((x * w * .245, -d / 2 - .008, h / 2 + .06), (w * .46, .03, h - .28)), rgb(one) * 1.06)
        for z, high in ((.31, .38), (.75, .36)):
            kit.add(box((x * w * .245, -d / 2 - .026, h * z + .04), (w * .32, .014, h * high)), rgb(one) * .86, line=0)
        kit.add(ball((x * w * .05, -d / 2 - .045, h * .52), .022, 8, 6), GOLD, "metal", True, line=0)


def chest(kit, one, two, rng, lit, w=1.0, h=.8, d=.5):
    kit.add(box((0, 0, h / 2 + .02), (w, d, h - .06)), one)
    kit.add(box((0, -.01, h), (w + .06, d + .05, .04)), one, "gloss")
    for k in range(3):
        z = .16 + k * (h - .12) / 3
        kit.add(box((0, -d / 2 - .008, z + .08), (w * .92, .025, (h - .12) / 3 - .025)), rgb(one) * 1.07)
        for x in (-.26, .26):
            kit.add(tube([(x * w - .05, -d / 2 - .03, z + .08), (x * w, -d / 2 - .055, z + .07), (x * w + .05, -d / 2 - .03, z + .08)], .009, 5), two, "metal", True, line=0)
    legs(kit, w, d, .06, two, .06)


def lockers(kit, one, two, rng, lit, w=1.8, h=1.8, d=.45):
    n = 4
    kit.add(box((0, 0, h / 2), (w, d, h)), rgb(one) * .82)
    for k in range(n):
        x = (k + .5) * w / n - w / 2
        kit.add(box((x, -d / 2 - .008, h / 2 + .02), (w / n - .022, .022, h - .12)), one, "gloss")
        for j in range(4):
            kit.add(plain_box((x, -d / 2 - .021, h * .84 + .035 * j), (w / n * .46, .004, .012)), DARK, line=0)
        kit.add(box((x + w / n * .30, -d / 2 - .03, h * .52), (.022, .025, .12)), two, "metal")
        kit.add(plain_box((x, -d / 2 - .021, h * .74), (.10, .004, .05)), PAPER, line=0)


def counter(kit, one, two, rng, lit, w=2.4, h=.95, d=.65):
    kit.add(box((0, 0, h / 2 - .03), (w, d * .86, h - .06)), one)
    kit.add(box((0, -.02, h - .025), (w + .12, d, .05)), two, "gloss")
    n = max(3, int(w / .5))
    for k in range(n):
        kit.add(box(((k + .5) * w / n - w / 2, -d * .43 - .01, h * .50), (w / n * .80, .025, h * .66)), rgb(one) * 1.10)
    kit.add(box((0, -.01, .05), (w - .06, d * .8, .10)), rgb(one) * .6)


def fridge(kit, one, two, rng, lit):
    kit.add(box((0, 0, .88), (.7, .62, 1.72), .035), one, "gloss")
    kit.add(plain_box((0, -.312, 1.18), (.68, .006, .012)), DARK, line=0)
    for z, long in ((1.38, .26), (.94, .36)):
        kit.add(tube([(-.26, -.33, z - long / 2), (-.26, -.36, z - long / 2 + .03), (-.26, -.36, z + long / 2 - .03), (-.26, -.33, z + long / 2)], .012, 6), STEEL, "metal", True)
    for k in range(5):
        kit.add(plain_box((rng.uniform(-.1, .24), -.314, rng.uniform(.9, 1.55)), (.06, .005, .07)), bright(rng), line=0)


def pot_on(kit, x, y, z, r, colour, steam=False):
    kit.add(lathe([(r * .7, 0), (r, r * .35), (r * 1.02, r * .85), (r * .92, r * 1.05), (r * 1.06, r * 1.12)], 16, (x, y, z)), colour, "metal", True)


def stove(kit, one, two, rng, lit):
    kit.add(box((0, 0, .43), (.8, .58, .86)), one, "gloss")
    kit.add(box((0, -.01, .88), (.84, .62, .04)), DARK, "gloss")
    kit.add(box((0, -.30, .44), (.60, .03, .46)), rgb(one) * .8)
    kit.add(plain_box((0, -.318, .46), (.46, .004, .28)), glowing("#ff9a3c", .8 if lit else .5, .9), line=0)
    kit.add(tube([(-.28, -.34, .72), (.28, -.34, .72)], .013, 6), STEEL, "metal", True)
    for x in (-.2, 0, .2):
        kit.add(placed(lathe([(.03, 0), (.03, .03)], 10), (x, -.30, .80), tip=90), two, "metal", line=0)
    pot_on(kit, -.19, .05, .90, .13, two)
    kit.add(lathe([(.10, 0), (.15, .03), (.155, .045)], 16, (.2, -.05, .90)), DARK, "metal", True)
    kit.add(tube([(.2, -.18, .935), (.2, -.42, .95)], .013, 6), "#5a3a22", line=0)


def fire(kit, x, y, z, size, rng):
    """Flames as pointed tongues, yellow at the foot and red at the tip."""
    foot_, middle, tip = glowing("#ffe88a", 1, 1.15), glowing("#ff9a24", 1, 1.15), glowing("#e8481c", 1, 1.05)
    for k in range(9):
        a = 2.4 * k + rng.uniform(-.4, .4)
        r, tall = size * .11 * math.sqrt(k), size * (1.0 if k == 0 else rng.uniform(.45, .88))
        foot, way = np.array([x + math.cos(a) * r, y + math.sin(a) * r, z]), rng.uniform(-.14, .14) * size
        path = np.array([foot, foot + (0, 0, tall * .16), foot + (way * .3, 0, tall * .42), foot + (-way * .2, 0, tall * .70), foot + (way, 0, tall)])
        points, faces = tube(path, [size * .07, size * .125, size * .115, size * .055, .002], 8)
        colours = np.repeat(np.array([foot_, foot_, middle, tip * .6 + middle * .4, tip]), 8, 0)
        kit.add((points, faces), colours, smooth=True, line=0)


def fireplace(kit, one, two, rng, lit):
    kit.add(box((-.62, 0, .55), (.36, .5, 1.1)), one)
    kit.add(box((.62, 0, .55), (.36, .5, 1.1)), one)
    kit.add(box((0, 0, .98), (.90, .5, .26)), one)
    kit.add(plain_box((0, .20, .45), (.92, .06, .9)), "#1c1614", line=0)
    kit.add(box((0, -.03, 1.16), (1.76, .60, .09)), two, "gloss")
    kit.add(box((0, -.12, .035), (1.7, .74, .07)), rgb(one) * .8)
    for s in (-1, 1):
        for k in range(5):
            kit.add(box((s * .62 + rng.uniform(-.06, .06), -.256, .16 + .2 * k), (.20, .012, .13)), rgb(one) * np.array([*(rng.uniform(.80, 1.14),) * 3, 1]), line=0)
    for k in range(3):
        kit.add(tube([(-.26 + .05 * k, .02 - .07 * k, .11 + .06 * (k == 1)), (.26 - .03 * k, .0 + .05 * k, .13 + .06 * (k == 1))], .045, 7), "#4a3020")
    fire(kit, 0, 0, .15, .55, rng)
    small_goods(kit, 1.2, -.03, 1.21, .22, rng, two)


def piano(kit, one, two, rng, lit):
    kit.add(box((0, .12, .62), (1.5, .34, 1.24)), one, "gloss")
    kit.add(box((0, -.14, .66), (1.46, .34, .10)), one, "gloss")
    kit.add(box((0, -.16, .725), (1.30, .22, .03)), "#fbf8ee", "gloss", line=0)
    kit.add(many_boxes([(-.62 + .0465 * k, -.13, .75) for k in range(28) if k % 7 not in (2, 6)], (.022, .13, .03)), "#1a1c20", "gloss", line=0)
    for x in (-.70, .70):
        kit.add(box((x, -.26, .32), (.07, .07, .64)), one, "gloss")
    kit.add(box((0, -.05, .92), (.60, .02, .26)), rgb(one) * 1.3)
    kit.add(placed(box((0, 0, 0), (.42, .006, .28), .001), (0, -.075, .94), tip=-8), PAPER, line=0)
    for z in np.linspace(.86, 1.02, 5):
        kit.add(plain_box((0, -.084, z), (.34, .002, .006)), "#8a8a92", line=0)


def office_desk(kit, one, two, rng, lit):
    """It stands at a wall, and its chair in front of it."""
    y = .28
    kit.add(box((0, y, .725), (1.5, .72, .035)), one, "gloss")
    for x in (-.70, .70):
        kit.add(box((x, y, .36), (.04, .64, .70)), two)
    kit.add(box((.48, y, .46), (.40, .58, .46)), rgb(two) * 1.1)
    computer(kit, two, one, rng, lit, (-.05, y + .16, .745))
    for k in range(3):
        kit.add(placed(box((0, 0, 0), (.21, .30, .012), .001), (-.50 + .03 * k, y - .05, .752 + .012 * k), turn=rng.uniform(-14, 14)), PAPER, line=0)
    kit.add(lathe([(.035, 0), (.04, .09)], 10, (.46, y - .10, .745)), bright(rng), "gloss", True)
    at = -.36
    kit.add(lathe([(.03, 0), (.03, .40)], 8, (0, at, .05)), STEEL, "metal", True)
    for a in np.linspace(0, 6.28, 6)[:-1]:
        kit.add(tube([(0, at, .08), (math.cos(a) * .26, at + math.sin(a) * .26, .05)], .016, 6), DARK)
    kit.add(box((0, at, .48), (.48, .46, .08), .03), DARK)
    kit.add(placed(box((0, 0, 0), (.44, .06, .52), .03), (0, at - .24, .84), tip=8), DARK)


def computer(kit, one, two, rng, lit, at=(0, 0, 0)):
    x, y, z = at
    kit.add(box((x, y, z + .27), (.52, .035, .32)), DARK, "gloss")
    kit.add(plain_box((x, y - .02, z + .27), (.48, .004, .28)), glowing("#8ac4e8", .9, .9), line=0)
    for k in range(4):
        kit.add(plain_box((x - .06 + rng.uniform(-.05, .05), y - .024, z + .36 - .05 * k), (rng.uniform(.14, .30), .002, .016)), glowing("#f4fbff", 1), line=0)
    kit.add(lathe([(.10, 0), (.10, .012), (.02, .02), (.02, .12)], 12, (x, y + .03, z)), DARK)
    kit.add(box((x, y - .22, z + .012), (.40, .13, .022)), "#d8dade")
    kit.add(box((x + .28, y - .22, z + .014), (.055, .09, .026), .012), "#d8dade")


def stage_lamp(kit, one, two, rng, lit):
    for a in (.5, 2.6, 4.7):
        kit.add(tube([(math.cos(a) * .30, math.sin(a) * .30, 0), (0, 0, .5)], .013, 6), DARK, "metal", True)
    kit.add(tube([(0, 0, .4), (0, 0, 1.65)], .016, 7), DARK, "metal", True)
    kit.add(placed(lathe([(.10, 0), (.13, .06), (.13, .28), (.16, .32)], 14), (0, .08, 1.75), tip=105), one, "gloss")
    kit.add(placed(lathe([(.14, 0), (.13, .012)], 14), (0, -.235, 1.665), tip=105), glowing("#fff2cc", .95), line=0)


def speaker(kit, one, two, rng, lit):
    kit.add(box((0, 0, .5), (.55, .45, 1.0)), DARK)
    for z, r in ((.30, .20), (.70, .13)):
        kit.add(placed(lathe([(r, 0), (r * 1.02, .02), (r * .86, .035), (r * .3, .012), (.001, .03)], 18), (0, -.225, z), tip=90), "#565c66", "gloss", True)


def machine(kit, one, two, rng, lit):
    kit.add(box((0, .1, .75), (2.1, .95, 1.5)), one, "metal")
    kit.add(box((-.45, .05, 1.75), (.95, .85, .6)), rgb(one) * 1.08, "metal")
    kit.add(placed(lathe([(.42, -.55), (.44, -.5), (.44, .5), (.42, .55)], 18), (.55, .1, 1.85), roll=90), two, "metal", True)
    for x in (.16, .55, .94):
        kit.add(placed(lathe([(.46, -.03), (.46, .03)], 18), (x, .1, 1.85), roll=90), rgb(two) * .7, "metal")
    for a, b in (((-.8, -.42, 1.5), (-.8, -.50, .5)), ((-.62, -.42, 1.5), (-.62, -.50, .3))):
        kit.add(tube([a, (a[0], -.52, 1.2), b, (b[0] + .2, -.52, b[2] - .15), (.3, -.52, b[2] - .15)], .045, 8), blend(two, "#c87a3c", .5), "metal", True)
    for k, (x, z, r) in enumerate(((.35, 1.05, .15), (.72, 1.05, .11), (.54, .72, .09))):
        kit.add(placed(lathe([(r, 0), (r * 1.05, .03), (r * .9, .04)], 16), (x, -.375, z), tip=90), GOLD, "metal", True)
        kit.add(placed(lathe([(r * .86, 0), (r * .86, .006)], 16), (x, -.41, z), tip=90), "#fbf4e0", line=0)
        kit.add(placed(plain_box((0, 0, r * .3), (.012, .004, r * .6)), (x, -.42, z), roll=-40 + 50 * k), "#c8302c", line=0)
    kit.add(placed(tube([(math.cos(a) * .22, 0, math.sin(a) * .22) for a in np.linspace(0, 6.28, 19)], .022, 6), (-.15, -.42, .9)), "#c8402e", "metal", True)
    for a in (0, 60, 120):
        kit.add(placed(plain_box((0, 0, 0), (.44, .02, .025)), (-.15, -.42, .9), roll=a), "#c8402e", line=0)
    for k in range(4):
        kit.add(ball((-.75 + .11 * k, -.39, 1.85), .028, 8, 6), glowing(["#ff5a3c", "#ffc040", "#6ae07a", "#ff5a3c"][k], 1, 1.1), line=0)


def console(kit, one, two, rng, lit):
    kit.add(box((0, .12, .42), (1.8, .5, .84)), one, "metal")
    shape = np.array([(-.52, .74), (.34, .74), (.34, 1.14), (.18, 1.14), (-.02, .90), (-.52, .80)])
    kit.add(placed(outline(shape, 1.8), (0, 0, 0), turn=90), rgb(one) * 1.08, "metal")
    for x in (-.58, 0, .58):
        kit.add(placed(box((0, 0, 0), (.48, .02, .26)), (x, .085, 1.03), tip=-40), glowing(two, .92, .55), line=0)
        for k in range(3):
            kit.add(placed(plain_box((rng.uniform(-.05, .05), -.014, .07 - .06 * k), (rng.uniform(.14, .36), .003, .014)), (x, .085, 1.03), tip=-40), glowing(two, 1, 1.5), line=0)
    for k in range(26):
        x, y = -.80 + .124 * (k % 13), -.38 + .13 * (k // 13)
        tone = glowing(["#ffc040", "#ff5a3c", "#7ad0f0", "#e8ecf0"][rng.integers(4)], .9 if rng.random() < .6 else 0, .9)
        kit.add(box((x, y, .845 + (y + .38) * .2), (.055, .055, .03)), tone, line=0)


def rug(kit, one, two, rng, lit, w=2.6, d=1.8):
    kit.add(plain_box((0, 0, .008), (w, d, .016)), one, line=0)
    for share, tone in ((.90, two), (.84, one), (.70, blend(one, two, .35)), (.66, one)):
        kit.add(plain_box((0, 0, .010 + .010 * (1 - share)), (w * share + (1 - share) * (w - d) * .5, d * share, .016)), tone, line=0)
    for x in (-.24, 0, .24):
        kit.add(placed(outline([(-.17, 0), (0, -.30), (.17, 0), (0, .30)], .004, "xy"), (x * w, 0, .024)), two, line=0)
        kit.add(placed(outline([(-.08, 0), (0, -.15), (.08, 0), (0, .15)], .004, "xy"), (x * w, 0, .027)), "#f0e0b8", line=0)
    for side in (-1, 1):
        kit.add(many_boxes([(side * (w / 2 + .03), -d / 2 + d * (k + .5) / 30, .006) for k in range(30)], (.06, .02, .008)), "#efe6d0", line=0)


def floor_lamp(kit, one, two, rng, lit):
    kit.add(lathe([(.17, 0), (.17, .02), (.03, .04), (.014, .10), (.014, 1.25)], 16), two, "metal", True)
    kit.add(lathe([(.22, 1.22), (.14, 1.55)], 18), glowing("#ffe0a0", .9) if lit else blend(one, "#fff2d8", .4), smooth=True)


def table_lamp(kit, one, two, rng, lit):
    kit.add(lathe([(.08, 0), (.09, .02), (.05, .07), (.065, .13), (.02, .21), (.012, .26)], 14), two, "gloss", True)
    kit.add(lathe([(.14, .24), (.085, .43)], 16), glowing("#ffe0a0", .9) if lit else blend(one, "#fff2d8", .4), smooth=True)


def hanging_lamp(kit, one, two, rng, lit):
    """Hangs down from z=0."""
    kit.add(tube([(0, 0, 0), (0, 0, -.55)], .007, 5), DARK, line=0)
    kit.add(lathe([(.23, -.84), (.225, -.80), (.10, -.62), (.04, -.55)], 18), one, "gloss", True)
    kit.add(lathe([(.20, -.835), (.001, -.83)], 18), glowing("#fff0c8", .95 if lit else .55), line=0)
    kit.add(ball((0, 0, -.82), .065, 10, 7), glowing("#fff6dc", 1 if lit else .7), smooth=True, line=0)


def ceiling_fan(kit, one, two, rng, lit):
    kit.add(tube([(0, 0, 0), (0, 0, -.32)], .014, 6), two, "metal", True)
    kit.add(lathe([(.05, -.44), (.11, -.42), (.11, -.34), (.05, -.31)], 14), two, "metal", True)
    for a in (20, 140, 260):
        kit.add(placed(box((.36, 0, 0), (.52, .13, .012)), (0, 0, -.385), turn=a), one)


def chandelier(kit, one, two, rng, lit):
    kit.add(tube([(0, 0, 0), (0, 0, -.5)], .012, 6), GOLD, "metal", True)
    kit.add(lathe([(.02, -1.0), (.09, -.92), (.05, -.80), (.11, -.68), (.03, -.50)], 12), GOLD, "metal", True)
    for k in range(8):
        a = k * math.pi / 4
        out = np.array([math.cos(a), math.sin(a), 0])
        kit.add(tube([out * .06 + (0, 0, -.78), out * .28 + (0, 0, -.92), out * .48 + (0, 0, -.80), out * .50 + (0, 0, -.72)], .013, 6), GOLD, "metal", True)
        kit.add(lathe([(.05, 0), (.055, .02)], 10, out * .50 + (0, 0, -.72)), GOLD, "metal", True, line=0)
        kit.add(lathe([(.016, 0), (.016, .11)], 7, out * .50 + (0, 0, -.70)), "#fbf4e0", line=0)
        kit.add(lathe([(.006, 0), (.018, .025), (.001, .075)], 7, out * .50 + (0, 0, -.59)), glowing("#ffd070", 1, 1.2), smooth=True, line=0)
        kit.add(ball(out * .30 + (0, 0, -.98), (.018, .018, .035), 6, 5), "#dcecf4", "glass", True, line=0)


# --- small things for a table ---

def books(kit, one, two, rng, lit):
    z = 0
    for k in range(rng.integers(3, 6)):
        a, b, t = rng.uniform(.19, .26), rng.uniform(.14, .19), rng.uniform(.025, .045)
        kit.add(placed(box((0, 0, t / 2), (a, b, t), .003), (0, 0, z), turn=rng.uniform(-16, 16)), [one, two, bright(rng)][k % 3])
        z += t


def papers(kit, one, two, rng, lit):
    for k in range(5):
        kit.add(placed(box((0, 0, 0), (.21, .297, .002), .0005), (rng.uniform(-.12, .12), rng.uniform(-.08, .08), .002 + .003 * k), turn=rng.uniform(-40, 40)), PAPER, line=0)


def vase(kit, one, two, rng, lit):
    kit.add(lathe([(.045, 0), (.085, .06), (.09, .11), (.045, .18), (.04, .21), (.06, .23)], 16), one, "gloss", True)
    import plants
    green = plants.Green()
    for k in range(6):
        a = 2.4 * k
        top = np.array([math.cos(a) * .10 * (k > 0), math.sin(a) * .10 * (k > 0), .44 - .03 * (k > 0)])
        green.stem([(0, 0, .2), top * (.5, .5, .75), top], .004, rgb("#5a8a3c"), 4)
        plants.flower(green, top, top * (1.6, 1.6, .4) + (0, -.15, .2), .045, {"flower": ["daisy", "ball", "star"][rng.integers(3)], "flower_colour": two}, rng, simple=True)
    kit.green = green


def pot(kit, one, two, rng, lit):
    kit.add(lathe([(.12, 0), (.17, .26), (.19, .27), (.19, .32), (.165, .32), (.15, .29)], 18), one, "gloss", True)
    import plants
    form = ["fern", "bush", "palm", "herb"][rng.integers(4)]
    plan = {"form": form, "height": {"fern": .42, "bush": .50, "palm": .75, "herb": .5}[form], "leaf": "oval" if form != "herb" else "long", "leaf_colour": two if _green(two) else "#4c8a42", "leaf_second": "#7aac50", "flower": "none" if form != "herb" else "ball", "flower_colour": "#e0503c", "fullness": .7}
    kit.green = plants.Green().join(plants.grow(plan, int(rng.integers(1000)), 1.1), (0, 0, .28))


def _green(colour):
    r, g, b, _ = rgb(colour)
    return g > r * 1.15 and g > b * 1.15


def candles(kit, one, two, rng, lit):
    for x, tall in ((-.08, .16), (.02, .22), (.10, .11)):
        kit.add(lathe([(.045, 0), (.05, .01)], 10, (x, 0, 0)), GOLD, "metal", True, line=0)
        kit.add(lathe([(.024, .008), (.022, tall)], 9, (x, 0, 0)), one, "matte", True)
        kit.add(lathe([(.004, 0), (.015, .02), (.001, .062)], 7, (x, 0, tall)), glowing("#ffd070", 1, 1.2), smooth=True, line=0)


def bottles(kit, one, two, rng, lit):
    for k in range(5):
        r, tall = rng.uniform(.03, .045), rng.uniform(.18, .30)
        kit.add(lathe([(r, 0), (r, tall * .55), (r * .35, tall * .74), (r * .35, tall * .94), (r * .45, tall)], 10, (-.17 + .085 * k, rng.uniform(-.04, .04), 0)), [one, two, bright(rng)][k % 3], "gloss", True)


def dishes(kit, one, two, rng, lit):
    plate(kit, -.13, 0, 0, .11, one)
    kit.add(lathe([(.035, 0), (.07, .035), (.078, .065), (.066, .065), (.05, .03)], 14, (.06, .06, 0)), two, "gloss", True)
    kit.add(lathe([(.028, 0), (.036, .08), (.031, .08), (.028, .02)], 12, (.17, -.05, 0)), one, "gloss", True)
    kit.add(ball((-.13, 0, .03), (.05, .045, .025), 9, 6), "#c88a48", "matte", True, line=0)


def fruit(kit, one, two, rng, lit):
    kit.add(lathe([(.10, 0), (.17, .07), (.19, .11), (.175, .11), (.13, .06)], 18), two)
    for k in range(9):
        a = 2.4 * k
        r = .05 * math.sqrt(k)
        kit.add(ball((math.cos(a) * r, math.sin(a) * r, .13 + .05 * (k < 3)), .043, 9, 7), ["#d8402c", "#f0a02c", "#e8c840", "#8ab03c"][k % 4], "gloss", True)


def globe(kit, one, two, rng, lit):
    kit.add(lathe([(.10, 0), (.10, .02), (.02, .05), (.02, .09)], 14), two, "gloss", True)
    kit.add(ball((0, 0, .25), .14, 18, 12), "#5a9ac8", "gloss", True)
    for _ in range(7):
        a, b = rng.uniform(0, 6.28), rng.uniform(-.9, .9)
        kit.add(ball((.115 * math.cos(a) * math.cos(b), .115 * math.sin(a) * math.cos(b), .25 + .115 * math.sin(b)), (.045, .045, .035), 8, 6), "#7aa85a", "matte", True, line=0)
    kit.add(tube([(.155 * math.cos(a), 0, .25 + .155 * math.sin(a)) for a in np.linspace(-1.3, 1.5, 12)], .008, 5), GOLD, "metal", True)
