"""Things of streets, yards, stations, gardens and wild country. Made like those in props_inside.py."""

import math

import numpy as np

import buildings
from kit import Kit, arc, ball, blend, box, drape, lathe, lump, many_boxes, outline, placed, plain_box, rgb, sheet, tube
from props_inside import BRIGHT, DARK, GOLD, PAPER, STEEL, bright, fire, glowing, legs, small_goods

WARM = "#ffd48a"


def wheel(kit, at, r, colour, spokes=8, thick=.02, hub=.09, tyre=DARK):
    """A wheel that turns round the y axis."""
    x, y, z = at
    a = np.linspace(0, 2 * np.pi, 27)
    kit.add(tube(np.stack([x + np.cos(a) * r, np.full(27, y), z + np.sin(a) * r], 1), thick, 7, False), tyre, "gloss", True)
    for k in range(spokes):
        b = k * 2 * math.pi / spokes
        kit.add(tube([(x, y, z), (x + math.cos(b) * r, y, z + math.sin(b) * r)], thick * .42, 5), colour, line=0)
    kit.add(placed(lathe([(hub * r, -.03), (hub * r, .03)], 10), at, tip=90), colour, "metal", line=0)


def disc_wheel(kit, at, r, wide=.18, colour=STEEL):
    kit.add(placed(lathe([(r * .94, -wide / 2), (r, -wide / 2 + .03), (r, wide / 2 - .03), (r * .94, wide / 2)], 20), at, tip=90), "#24262b", "gloss")
    for side in (-1, 1):
        kit.add(placed(lathe([(r * .60, 0), (r * .52, .012), (r * .16, .02)], 16), (at[0], at[1] + side * wide / 2, at[2]), tip=90 if side < 0 else -90), colour, "metal", line=0)


# --- lamps, poles, signs ---

def street_lamp(kit, one, two, rng, lit):
    kit.add(lathe([(.13, 0), (.12, .06), (.075, .12), (.06, .9), (.045, 4.4)], 12), one, "metal", True)
    kit.add(tube([(0, 0, 4.35), (0, -.12, 4.8), (0, -.55, 4.98), (0, -.95, 4.98)], .035, 8), one, "metal", True)
    kit.add(box((0, -1.10, 4.96), (.24, .50, .10)), one, "metal")
    kit.add(plain_box((0, -1.10, 4.90), (.18, .42, .02)), glowing("#fff0c8", 1 if lit else .35, 1.1), line=0)


def old_lamp(kit, one, two, rng, lit):
    kit.add(lathe([(.16, 0), (.16, .10), (.09, .16), (.11, .30), (.05, .42), (.042, 1.5), (.062, 1.54), (.042, 1.58), (.036, 2.30), (.08, 2.36)], 12), one, "metal", True)
    kit.add(tube([(-.26, 0, 2.12), (.26, 0, 2.12)], .016, 6), one, "metal", True)
    kit.add(lathe([(.10, 2.36), (.17, 2.72)], square=True), glowing(two if _pale(two) else WARM, .95 if lit else .30, 1.05))
    for x in (-1, 1):
        for y in (-1, 1):
            kit.add(tube([(x * .10, y * .10, 2.36), (x * .17, y * .17, 2.72)], .012, 4), one, "metal", line=0)
    kit.add(lathe([(.21, 2.72), (.12, 2.86), (.04, 2.92), (.05, 2.97), (.005, 3.05)], square=True), one, "metal")


def _pale(colour):
    r, g, b, _ = rgb(colour)
    return r > .55 and g > .35


def stone_lantern(kit, one, two, rng, lit):
    kit.add(lathe([(.30, 0), (.30, .10), (.22, .16), (.12, .22), (.12, .68), (.22, .78), (.28, .82), (.28, .90)], 6), one)
    kit.add(plain_box((0, 0, 1.06), (.26, .26, .30)), glowing(WARM, .95 if lit else .12), line=0)
    for x in (-1, 1):
        for y in (-1, 1):
            kit.add(box((x * .15, y * .15, 1.06), (.09, .09, .32)), one)
    kit.add(lathe([(.42, 1.20), (.40, 1.25), (.20, 1.38), (.08, 1.42), (.10, 1.50), (.01, 1.62)], 6), one)


def floodlights(kit, one, two, rng, lit, high=10.0):
    for x in (-.28, .28):
        for y in (-.2, .2):
            kit.add(tube([(x * 1.5, y * 1.5, 0), (x, y, high)], .035, 6), one, "metal", True)
    for k in range(int(high / .9)):
        z, s = k * .9 + .2, 1 if k % 2 else -1
        kit.add(tube([(-.40 * s, -.28, z), (.38 * s, -.28, z + .9)], .016, 5), one, "metal", line=0)
        kit.add(tube([(-.40 * s, .28, z), (.38 * s, .28, z + .9)], .016, 5), one, "metal", line=0)
    kit.add(box((0, -.10, high + .1), (1.9, .10, .9)), one, "metal")
    for x in (-.66, -.22, .22, .66):
        for z in (-.18, .32):
            kit.add(placed(lathe([(.17, 0), (.19, .10)], 14), (x, -.16, high + .04 + z), tip=78), DARK, line=0)
            kit.add(placed(lathe([(.165, 0), (.165, .01)], 14), (x, -.27, high + .02 + z), tip=78), glowing("#f6fbff", 1, 1.5 if lit else .9), line=0)


def power_pole(kit, one, two, rng, lit):
    """The cables between two poles are drawn when the poles have their places."""
    kit.add(lathe([(.14, 0), (.09, 7.5)], 10), one, "matte", True)
    for z, w in ((6.9, 1.6), (6.3, 1.3)):
        kit.add(box((0, -.09, z), (w, .09, .10)), two)
        for x in (-w * .44, -w * .22, w * .22, w * .44):
            kit.add(lathe([(.03, 0), (.045, .04), (.03, .08), (.045, .12), (.02, .15)], 8, (x, -.09, z + .05)), "#dfe6e4", "gloss", True, line=0)
    kit.add(lathe([(.21, 5.0), (.23, 5.05), (.23, 5.65), (.10, 5.75)], 14, (.28, 0, 0)), STEEL, "metal", True)
    kit.add(box((0, -.12, 1.5), (.22, .10, .34)), "#d8dad2")
    for z in np.arange(2.2, 5.6, .45):
        kit.add(tube([(-.16, -.02, z), (.16, -.02, z)], .010, 4), STEEL, "metal", line=0)


def traffic_light(kit, one, two, rng, lit):
    kit.add(lathe([(.10, 0), (.10, .10), (.05, .16), (.045, 2.3)], 12), one, "metal", True)
    kit.add(box((0, -.03, 2.75), (.32, .24, .92), .04), DARK, "gloss")
    for z, tone, on in ((3.02, "#e83c2c", True), (2.75, "#f0b020", False), (2.48, "#3cc06a", False)):
        kit.add(placed(lathe([(.10, 0), (.10, .012)], 14), (0, -.152, z), tip=90), glowing(tone, 1, 1.2) if on else rgb(tone) * .35, line=0)
        kit.add(placed(lathe([(.125, 0), (.125, .10)], 12), (0, -.15, z), tip=90), DARK, line=0)
        kit.parts.pop()


def signpost(kit, one, two, rng, lit):
    for x in (-.36, .36):
        kit.add(tube([(x, 0, 0), (x, 0, 1.95)], .03, 8), DARK, "metal", True)
    kit.add(box((0, -.04, 1.60), (1.1, .05, .56)), glowing(one, .35 if lit else 0), "gloss")
    kit.add(box((0, -.07, 1.60), (1.02, .01, .48)), two, line=0)
    buildings.glyphs(kit, 0, -.08, 1.60, .86, .26, one, rng)


def post_box(kit, one, two, rng, lit):
    kit.add(lathe([(.21, 0), (.21, .10), (.18, .12), (.18, 1.12), (.23, 1.14), (.23, 1.20), (.12, 1.30), (.01, 1.33)], 20), one, "gloss", True)
    kit.add(plain_box((0, -.182, 1.02), (.20, .02, .035)), DARK, line=0)
    kit.add(plain_box((0, -.185, .72), (.17, .015, .20)), PAPER, line=0)


def hydrant(kit, one, two, rng, lit):
    kit.add(lathe([(.14, 0), (.14, .06), (.10, .08), (.10, .48), (.13, .50), (.13, .55), (.09, .64), (.03, .69), (.03, .75)], 16), one, "gloss", True)
    for turn in (0, 90, -90):
        kit.add(placed(lathe([(.05, .08), (.05, .15), (.06, .15), (.06, .18)], 10), (0, 0, .38), tip=90, turn=turn), two, "metal", True)


def bin_(kit, one, two, rng, lit):
    kit.add(lathe([(.20, 0), (.24, .72), (.255, .73), (.255, .78)], 18), one, "metal", True)
    for z in (.2, .42, .6):
        kit.add(lathe([(.215 + .055 * z, z), (.222 + .055 * z, z + .02), (.215 + .055 * z, z + .04)], 18), rgb(one) * .75, line=0)
    kit.add(lathe([(.26, .78), (.24, .86), (.05, .92), (.05, .96)], 18), two, "metal", True)


def vending_machine(kit, one, two, rng, lit):
    kit.add(box((0, 0, .94), (1.0, .72, 1.80), .03), one, "gloss")
    kit.add(plain_box((-.12, -.365, 1.24), (.66, .02, .92)), glowing("#eaf6ff", .95 if lit else .55), line=0)
    for row in range(3):
        for k in range(6):
            tone = rgb(BRIGHT[(k + row * 2) % 7])
            tone[3] = .35 if lit else 0
            kit.add(lathe([(.034, 0), (.036, .15), (.022, .18), (.022, .20)], 8, (-.39 + .108 * k, -.40, .86 + .29 * row)), tone, "gloss", True, line=0)
        kit.add(plain_box((-.12, -.39, .845 + .29 * row), (.64, .06, .016)), STEEL, line=0)
    kit.add(plain_box((.36, -.37, 1.20), (.16, .02, .40)), DARK, line=0)
    for k in range(6):
        kit.add(plain_box((.33 + .06 * (k % 2), -.385, 1.30 - .08 * (k // 2)), (.035, .01, .035)), glowing("#7ae0ff", .9), line=0)
    kit.add(plain_box((-.08, -.37, .42), (.60, .02, .20)), DARK, line=0)
    kit.add(plain_box((0, -.37, 1.77), (.92, .02, .10)), glowing(two, .8 if lit else .3), line=0)


def phone_box(kit, one, two, rng, lit):
    kit.add(box((0, 0, .08), (.92, .92, .16)), one)
    kit.add(box((0, 0, 2.28), (.96, .96, .22)), one, "gloss")
    for x in (-1, 1):
        for y in (-1, 1):
            kit.add(box((x * .42, y * .42, 1.18), (.08, .08, 2.1)), one, "gloss")
    for turn in (0, 90, 180, 270):
        part = Kit(0)
        part.add(plain_box((0, -.42, 1.22), (.76, .012, 1.86)), glowing("#cfe6f0", .5 if lit else 0), "glass")
        for z in np.arange(.42, 2.1, .30):
            part.add(plain_box((0, -.43, z), (.76, .02, .025)), one)
        for x in (-.19, .19):
            part.add(plain_box((x, -.43, 1.22), (.022, .02, 1.86)), one)
        kit.join(part, turn=turn)
    kit.add(plain_box((0, -.485, 2.28), (.66, .01, .10)), glowing("#fff6e0", .8), line=0)


# --- trade and traffic ---

def stall(kit, one, two, rng, lit):
    for x in (-1.0, 1.0):
        for y, high in ((-.62, 2.0), (.62, 2.35)):
            kit.add(box((x, y, high / 2), (.06, .06, high)), "#8a6238")
    kit.add(box((0, -.10, .80), (2.1, .95, .05)), "#a87a48")
    kit.add(plain_box((0, -.56, .42), (2.04, .03, .74)), rgb(two) * .9, line=0)
    for k in range(9):  # the cloth roof
        a, b = -1.2 + 2.4 * k / 9, -1.2 + 2.4 * (k + 1) / 9
        points = np.array([(a, .72, 2.42), (b, .72, 2.42), (b, -.95, 2.02), (a, -.95, 2.02), (a, -.97, 1.86), ((a + b) / 2, -.97, 1.80), (b, -.97, 1.86)])
        kit.add((points, [(0, 1, 2, 3), (3, 2, 1, 0), (3, 2, 6, 5, 4), (4, 5, 6, 2, 3)]), one if k % 2 else two, line=0)
    goods = ["#d8402c", "#f0a02c", "#7aa83c", "#e8d048", "#c86a9a", "#8a5a34"]
    for k in range(5):  # baskets full of something
        x, tone = -.82 + .41 * k, goods[(k + rng.integers(6)) % 6]
        kit.add(lathe([(.15, 0), (.19, .12), (.20, .13)], 12, (x, -.28, .83)), "#b08850")
        for j in range(12):
            a = 2.4 * j
            r = .038 * math.sqrt(j)
            kit.add(ball((x + math.cos(a) * r, -.28 + math.sin(a) * r, .97 + .05 * (j < 4)), .048, 7, 5), rgb(tone) * np.array([*(rng.uniform(.82, 1.12),) * 3, 1]), "matte", True, line=0)
    small_goods(kit, 1.9, .16, .83, .26, rng, two)
    if lit:
        kit.add(tube([(0, -.4, 2.12), (0, -.4, 1.80)], .006, 4), DARK, line=0)
        kit.add(ball((0, -.4, 1.75), .07, 10, 7), glowing("#fff0c0", 1, 1.2), smooth=True, line=0)


def cart(kit, one, two, rng, lit):
    kit.add(box((0, 0, .72), (1.5, .84, .06)), one)
    for y in (-.42, .42):
        kit.add(box((0, y, .92), (1.5, .04, .10)), one)
        kit.add(box((0, y, .80), (1.5, .04, .08)), one)
        kit.add(box((-1.05, y, .74), (.9, .06, .06)), one)
        wheel(kit, (.15, y * 1.24, .46), .44, two, 10, .032, .16, blend(two, DARK, .4))
        for x in (-.7, 0, .7):
            kit.add(box((x, y, .86), (.05, .06, .26)), one)
    kit.add(lump(rng, (.1, 0, .98), (.62, .34, .26), .12, 12, 8), "#c8a850")


def bicycle(kit, one, two, rng, lit):
    r = .33
    for x in (-.52, .52):
        wheel(kit, (x, 0, r), r, STEEL, 14, .018, .07)
    pedal, seat, head, back, fork = (-.08, 0, .30), (-.22, 0, .80), (.36, 0, .82), (-.52, 0, r), (.52, 0, r)
    for a, b, t in ((pedal, seat, .017), (pedal, head, .019), (seat, head, .017), (back, seat, .012), (back, pedal, .013), (fork, head, .015)):
        kit.add(tube([a, b], t, 7), one, "gloss", True)
    kit.add(tube([head, (.33, 0, .96), (.30, 0, .98)], .014, 6), STEEL, "metal", True)
    kit.add(tube([(.22, -.26, .99), (.32, -.20, 1.00), (.33, 0, .98), (.32, .20, 1.00), (.22, .26, .99)], .012, 6), STEEL, "metal", True)
    kit.add(tube([seat, (-.23, 0, .88)], .012, 6), STEEL, "metal", True)
    kit.add(box((-.25, 0, .91), (.26, .14, .055), .02), DARK, "gloss")
    kit.add(placed(lathe([(.09, 0), (.09, .012)], 14), (pedal[0], -.03, pedal[2]), tip=90), STEEL, "metal", line=0)
    kit.add(box((.52, 0, .74), (.26, .32, .20)), "#b08850")
    kit.add(tube([(-.52 + .36 * math.cos(a), 0, r + .36 * math.sin(a)) for a in np.linspace(.3, 2.9, 9)], .014, 5), two, "gloss", True, line=0)


def scooter(kit, one, two, rng, lit):
    for x in (-.58, .60):
        disc_wheel(kit, (x, 0, .23), .23, .11)
    kit.add(tube([(.60, 0, .23), (.50, 0, .60), (.40, 0, 1.0)], .035, 8), STEEL, "metal", True)
    kit.add(placed(box((0, 0, 0), (.09, .42, .62), .04), (.42, 0, .60), roll=14), one, "gloss")
    kit.add(box((.08, 0, .30), (.66, .34, .08), .03), one, "gloss")
    shape = np.array([(-.86, .34), (-.20, .30), (-.14, .56), (-.22, .72), (-.84, .74), (-.92, .56)])
    kit.add(outline(shape, .34), one, "gloss")
    kit.add(box((-.50, 0, .79), (.72, .30, .12), .045), DARK, "gloss")
    kit.add(tube([(.34, -.30, 1.0), (.40, -.16, 1.04), (.40, .16, 1.04), (.34, .30, 1.0)], .016, 6), DARK, "metal", True)
    kit.add(box((.42, 0, .98), (.16, .22, .18), .05), one, "gloss")
    kit.add(placed(lathe([(.075, 0), (.075, .02)], 14), (.505, 0, .98), roll=90), glowing("#fff4d0", .8), line=0)
    for y in (-.24, .24):
        kit.add(tube([(.38, y, 1.04), (.36, y * 1.2, 1.20)], .007, 4), DARK, line=0)
        kit.add(placed(lathe([(.055, 0), (.055, .015)], 12), (.35, y * 1.2, 1.23), roll=-80), STEEL, "metal", line=0)
    kit.add(placed(lathe([(.035, 0), (.035, .02)], 10), (-.93, 0, .58), roll=-90), glowing("#ff4a38", .9), line=0)


def _vehicle(kit, side, wide, colour, tone=1.0, lower=None):
    """The body of a vehicle: its outline from the side, as wide as it is, with rounded shoulders."""
    side, inner = np.asarray(side, float), np.asarray(side, float).copy()
    middle = side.mean(0)
    inner = middle + (side - middle) * .955
    n, half = len(side), wide / 2
    rows = [np.insert(inner, 1, -half, 1), np.insert(side, 1, -half + .10, 1), np.insert(side, 1, half - .10, 1), np.insert(inner, 1, half, 1)]
    points = np.concatenate(rows)
    faces = [tuple(range(n)), tuple(range(3 * n, 4 * n))[::-1]]
    faces += [(r * n + i, (r + 1) * n + i, (r + 1) * n + (i + 1) % n, r * n + (i + 1) % n) for r in range(3) for i in range(n)]
    area = float(np.sum(side[:, 0] * np.roll(side[:, 1], -1) - np.roll(side[:, 0], -1) * side[:, 1]))
    if area < 0:
        faces = [f[::-1] for f in faces]
    kit.add((points, faces), rgb(colour) * tone, "gloss")


def car(kit, one, two, rng, lit):
    _vehicle(kit, [(-2.02, .32), (2.02, .30), (2.05, .62), (1.92, .78), (1.02, .90), (-1.55, .92), (-2.00, .86), (-2.06, .60)], 1.72, one)
    _vehicle(kit, [(-1.62, .90), (1.05, .88), (.42, 1.38), (.10, 1.44), (-.92, 1.44), (-1.22, 1.36)], 1.50, one, .98)
    for y in (-.762, .762):
        for shape in ([(.86, .93), (.36, 1.33), (-.20, 1.36), (-.20, .93)], [(-.28, .93), (-.28, 1.36), (-.90, 1.36), (-1.10, 1.28), (-1.40, .93)]):
            kit.add(placed(outline(np.array(shape), .02), (0, y, 0)), "#4a6478", "glass", line=0)
        kit.add(plain_box((-.24, y * 1.135, .72), (.012, .012, .40)), rgb(one) * .5, line=0)
        kit.add(box((-.40, y * 1.14, .80), (.18, .02, .03)), STEEL, "metal", line=0)
        for x in (-1.28, 1.30):
            kit.add(placed(outline([(math.cos(a) * .39, math.sin(a) * .39) for a in np.linspace(-.25, 3.39, 13)], .03), (x, y * 1.12, .33)), "#1c1e22", line=0)
            disc_wheel(kit, (x, y * 1.03, .32), .32, .20)
    for x, turn, tone in ((.74, 38, 1), (-1.44, -32, 1)):
        kit.add(placed(plain_box((0, 0, 0), (.02, 1.26, .62)), (x, 0, 1.15), roll=-51 if x > 0 else 33), "#4a6478", "glass", line=0)
    for y in (-.62, .62):
        kit.add(box((2.02, y, .62), (.06, .30, .14), .02), glowing("#fff4d8", .9 if lit else .3), line=0)
        kit.add(box((-2.04, y, .68), (.05, .28, .13), .02), glowing("#ff3a2c", .8 if lit else .3), line=0)
    for x in (-2.05, 2.05):
        kit.add(box((x, 0, .40), (.12, 1.66, .14), .03), two, "metal")
        kit.add(plain_box((x * 1.034, 0, .50), (.01, .42, .11)), PAPER, line=0)


def rickshaw(kit, one, two, rng, lit):
    """A three-wheeled taxi, its front to the right."""
    _vehicle(kit, [(-1.20, .34), (.70, .34), (1.12, .42), (1.02, .92), (.90, .98), (-1.20, .92)], 1.24, one)
    _vehicle(kit, [(-1.20, 1.36), (.86, 1.40), (.62, 1.72), (-1.10, 1.74), (-1.24, 1.62)], 1.28, two)
    _vehicle(kit, [(-1.20, .90), (-.92, .92), (-.92, 1.46), (-1.22, 1.46)], 1.24, two, .95)
    for y in (-.56, .56):
        kit.add(tube([(1.0, y, .92), (.80, y, 1.42)], .025, 6), DARK, "metal", True)
        kit.add(box((-.05, y, 1.15), (.05, .05, .52)), DARK, "metal")
        disc_wheel(kit, (-.74, y * 1.06, .22), .22, .12)
        kit.add(plain_box((.45, y * 1.12, .62), (.60, .012, .26)), rgb(two), line=0)
    kit.add(placed(plain_box((0, 0, 0), (.015, 1.04, .52)), (.90, 0, 1.17), roll=-21), "#6a8a9c", "glass", line=0)
    kit.add(box((-.55, 0, .74), (.62, 1.04, .16), .04), DARK, "gloss")
    kit.add(box((.35, 0, .72), (.36, .46, .14), .04), DARK, "gloss")
    disc_wheel(kit, (.86, 0, .22), .22, .11)
    kit.add(placed(lathe([(.10, 0), (.10, .03)], 14), (1.12, 0, .72), roll=78), glowing("#fff4d8", .9), line=0)


def bus(kit, one, two, rng, lit):
    _vehicle(kit, [(-4.5, .42), (4.4, .42), (4.5, .9), (4.46, 1.6), (4.25, 2.9), (3.9, 3.02), (-4.3, 3.02), (-4.5, 2.8)], 2.4, one)
    for y in (-1.205, 1.205):
        kit.add(plain_box((0, y, 1.18), (8.9, .02, .22)), two, line=0)
        for k in range(7):
            on = lit and rng.random() < .8
            pane = glowing("#ffe6a8", .95) if on else rgb("#54707f")
            kit.add(plain_box((-3.55 + 1.12 * k, y, 2.12), (1.0, .03, .86)), pane, "glass", line=0)
        for x in (-2.9, 2.8):
            disc_wheel(kit, (x, y * .92, .48), .48, .28)
            kit.add(placed(outline([(math.cos(a) * .60, math.sin(a) * .60) for a in np.linspace(-.1, 3.24, 13)], .02), (x, y, .50)), "#1c1e22", line=0)
    kit.add(placed(plain_box((0, 0, 0), (.02, 2.1, 1.1)), (4.40, 0, 2.05), roll=-9), "#54707f", "glass", line=0)
    for y in (-.85, .85):
        kit.add(box((4.48, y, .82), (.05, .34, .18)), glowing("#fff4d8", .9), line=0)
        kit.add(box((-4.52, y, .92), (.04, .24, .3)), glowing("#ff3a2c", .7), line=0)
    kit.add(plain_box((4.30, 0, 2.78), (.02, 1.3, .20)), glowing("#ffb040", .95), line=0)


def truck(kit, one, two, rng, lit):
    _vehicle(kit, [(1.15, .50), (2.90, .50), (2.98, 1.05), (2.72, 1.30), (2.55, 2.10), (2.35, 2.25), (1.15, 2.25)], 2.05, one)
    kit.add(box((-1.0, 0, .72), (4.1, 2.0, .14)), DARK)
    for y in (-1.0, 1.0):
        for z in (.98, 1.22, 1.46):
            kit.add(box((-1.0, y, z), (4.1, .05, .20)), two)
        for x in (-2.95, -1.7, -.4, .95):
            kit.add(box((x, y * 1.02, 1.18), (.08, .06, .84)), blend(two, DARK, .5))
        for x in (-2.1, 2.05):
            disc_wheel(kit, (x, y * .90, .42), .42, .26)
        kit.add(placed(outline(np.array([(1.45, 1.42), (2.38, 1.42), (2.22, 2.06), (1.45, 2.06)]), .02), (0, y * 1.028, 0)), "#4a6478", "glass", line=0)
        kit.add(box((2.96, y * .72, .92), (.05, .28, .18)), glowing("#fff4d8", .8), line=0)
    kit.add(box((-3.05, 0, 1.18), (.05, 2.0, .84)), two)
    kit.add(placed(plain_box((0, 0, 0), (.02, 1.75, .74)), (2.62, 0, 1.72), roll=-13), "#4a6478", "glass", line=0)
    for _ in range(9):
        kit.add(box((rng.uniform(-2.6, .5), rng.uniform(-.6, .6), 1.05 + rng.uniform(0, .5)), (.62, .56, .5)), blend("#b08850", bright(rng), .3))


def train(kit, one, two, rng, lit, coaches=5, long=11.5):
    """Coaches along x. The wheels stand on z=0."""
    pale = "#e8dcc0"
    for c in range(coaches):
        x0 = (c - (coaches - 1) / 2) * (long + .5)
        kit.add(box((x0, 0, 1.95), (long, 2.7, 2.35), .10), one, "gloss")
        kit.add(box((x0, 0, 3.22), (long - .1, 2.4, .30), .12), blend(one, "#aeb4ba", .65), "metal")
        kit.add(box((x0, 0, .66), (long - .6, 2.1, .34)), DARK)
        for side in (-1, 1):
            y = side * 1.352
            kit.add(plain_box((x0, y, 1.32), (long - .02, .02, .20)), two, line=0)
            kit.add(plain_box((x0, y, 2.96), (long - .02, .02, .10)), pale, line=0)
            for k in range(9):
                x = x0 - long / 2 + 1.62 + (long - 3.24) * k / 8
                pane = glowing("#ffd890", .95, rng.uniform(.82, 1.0)) if lit and rng.random() < .86 else blend(one, "#42586a", .8)
                kit.add(plain_box((x, y, 2.30), (.78, .02, .72)), pane, "glass" if pane[3] == 0 else "matte", line=0)
                kit.add(box((x, y + side * .02, 1.92), (.86, .05, .05)), pale, line=0)
                kit.add(plain_box((x, y + side * .012, 2.36), (.80, .012, .03)), DARK, line=0)
                for z in (2.12, 2.2) if k % 2 else ():
                    kit.add(plain_box((x, y + side * .014, z), (.76, .010, .016)), DARK, line=0)
            for x in (-long / 2 + .62, long / 2 - .62):
                kit.add(box((x0 + x, y + side * .005, 1.92), (.84, .04, 2.05)), blend(one, "#101418", .25))
                kit.add(plain_box((x0 + x, y + side * .03, 2.34), (.44, .02, .60)), glowing("#ffe0a0", .9) if lit else rgb("#42586a"), "glass", line=0)
                for h in (-.5, .5):
                    kit.add(tube([(x0 + x + h, y + side * .06, 1.45), (x0 + x + h, y + side * .06, 2.45)], .018, 6), GOLD, "metal", True, line=0)
                for z in (.45, .72):
                    kit.add(box((x0 + x, y + side * .05, z), (.80, .26, .05)), STEEL, "metal")
            for x in (-long / 2 + 1.7, -long / 2 + 3.2, long / 2 - 3.2, long / 2 - 1.7):
                disc_wheel(kit, (x0 + x, side * .82, .44), .44, .12)
        for k in range(4):
            kit.add(box((x0 - long * .36 + long * .24 * k, 0, 3.44), (.9, .7, .14)), STEEL, "metal")
        if c:
            kit.add(box((x0 - long / 2 - .25, 0, 1.95), (.52, 1.5, 2.0)), DARK)


def boat(kit, one, two, rng, lit):
    x = np.linspace(-1, 1, 13)

    def hull(half, wide, low, rim):
        """The skin of the boat, from one rim over the keel to the other."""
        out, open_ = [], wide * (1 - np.abs(x) ** 2.6) + .02
        for f, up in ((-1, 1), (-.92, .55), (-.55, .12), (0, 0), (.55, .12), (.92, .55), (1, 1)):
            keel, top = low + .26 * np.abs(x) ** 3, rim + .26 * np.abs(x) ** 2.2
            out.append(np.stack([x * half, open_ * f, keel + (top - keel) * up], 1))
        return out
    rows = hull(2.0, .68, .02, .56)
    kit.add(sheet(rows), one, "matte", True)
    kit.add(sheet(hull(1.88, .60, .12, .56)[::-1]), rgb(one) * .72, "matte", True, line=0)
    for side in (0, -1):
        kit.add(tube(rows[side], .035, 6), two, "matte", True)
    for a, w in ((-.9, 1.0), (.1, 1.16), (1.0, .94)):
        kit.add(box((a, 0, .40), (.24, w, .04)), two)
    for side in (-1, 1):
        kit.add(tube([(-.2, side * .25, .48), (1.1, side * 1.15, .30)], .02, 6), two, "matte", True, line=0)


def ship(kit, one, two, rng, lit):
    n = 11
    x = np.linspace(-8, 8, n)
    wide, rim = 2.3 * (1 - np.abs(x / 8.2) ** 3.2) + .05, 2.2 + 1.3 * np.abs(x / 8) ** 2
    rows = [np.stack([x * (.80 + .20 * up), wide * f, -.4 + (rim + .4) * up], 1) for f, up in ((-1, 1), (-.95, .5), (-.4, 0), (.4, 0), (.95, .5), (1, 1))]
    kit.add(sheet(rows), one, "matte", True)
    kit.add(sheet([rows[0] + (0, 0, -.3), rows[-1] + (0, 0, -.3)]), "#a8804e", line=0)
    kit.add(tube(rows[0] + (0, 0, .05), .10, 6), two, "matte", True, line=0)
    for x0, high, w in ((-4.4, 11, 5.4), (0, 14, 6.6), (4.3, 11, 5.2)):
        kit.add(tube([(x0, 0, 1), (x0, 0, high + 1)], .14, 7), "#6a4a30", "matte", True, line=0)
        for k, (a, b) in enumerate(((.16, .52), (.56, .84))):
            grid = []
            for v in np.linspace(0, 1, 6):
                across = np.linspace(-1, 1, 7) * w * (.5 - .10 * k - .05 * (1 - v))
                grid.append(np.stack([x0 + .9 * math.sin(math.pi * v) + 0 * across, across, 1 + high * (b + (a - b) * v) + 0 * across], 1))
            kit.add(sheet(grid), "#f4ecd8", "matte", True, line=0)
            kit.add(sheet([g[::-1] for g in grid]), "#e8dcc0", "matte", True, line=0)
    kit.add(tube([(7.6, 0, 3.6), (11, 0, 5.0)], .10, 6), "#6a4a30", "matte", True, line=0)


# --- boxes and heaps ---

def crate(kit, at, size, colour, rng, turn=0.0):
    part = Kit(kit.line)
    w, d, h = size
    part.add(plain_box((0, 0, h / 2), (w * .96, d * .96, h * .97)), rgb(colour) * .82, line=0)
    for side, long in ((0, w), (90, d), (180, w), (270, d)):
        deep = (d if side % 180 == 0 else w) / 2
        face = Kit(kit.line * .7)
        for k in range(4):
            face.add(box((0, -deep, h * (k + .5) / 4), (long, .022, h / 4 - .014)), rgb(colour) * np.array([*(rng.uniform(.90, 1.10),) * 3, 1]), line=0)
        for x in (-1, 1):
            face.add(box((x * (long / 2 - .035), -deep - .015, h / 2), (.07, .022, h)), rgb(colour) * 1.12)
        part.join(face, turn=side)
    for k in range(4):
        part.add(box((0, -d / 2 + d * (k + .5) / 4, h), (w, d / 4 - .014, .022)), rgb(colour) * np.array([*(rng.uniform(.94, 1.14),) * 3, 1]), line=0)
    kit.join(part, at, turn=turn)


def crates(kit, one, two, rng, lit):
    crate(kit, (-.30, 0, 0), (.62, .60, .55), one, rng, rng.uniform(-8, 8))
    crate(kit, (.38, .06, 0), (.55, .55, .48), blend(one, two, .4), rng, rng.uniform(-18, 18))
    crate(kit, (-.18, .02, .57), (.50, .50, .42), blend(one, two, .2), rng, rng.uniform(-25, 25))


def barrel(kit, at, r, h, one, two, tilt=0.0):
    x, y, z = at
    t = np.linspace(0, 1, 7)
    shape = lathe([(r * (.80 + .20 * math.sin(math.pi * v)), h * v) for v in t], 16)
    points, faces = shape[:2]
    tones = [.93 if k % 2 else 1.06 for _ in range(6) for k in range(16)] + [.7, .86]
    kit.add(placed((points, faces, tones), at, tip=tilt), one, "matte", False)
    for v in (.12, .30, .70, .88):
        a = r * (.80 + .20 * math.sin(math.pi * v)) + .006
        kit.add(placed(lathe([(a, h * v - .018), (a + .004, h * v), (a, h * v + .018)], 16), at, tip=tilt), two, "metal", line=0)


def barrels(kit, one, two, rng, lit):
    barrel(kit, (-.32, 0, 0), .29, .88, one, two)
    barrel(kit, (.32, .10, 0), .27, .80, one, two)
    if rng.random() < .5:
        barrel(kit, (.02, .10, .86), .24, .68, one, two)


def sacks(kit, one, two, rng, lit):
    for x, y, z, s in ((-.30, 0, 0, 1), (.26, .06, 0, .92), (-.02, .04, .34, .85)):
        kit.add(lump(rng, (x, y, z + .20 * s), (.31 * s, .24 * s, .22 * s), .07, 12, 8), one, "matte", True)
        kit.add(lathe([(.05 * s, 0), (.035 * s, .05), (.075 * s, .11)], 8, (x, y, z + .39 * s)), one, "matte", True)
        kit.add(lathe([(.045 * s, .04), (.045 * s, .06)], 8, (x, y, z + .39 * s)), two, line=0)


def basket(kit, one, two, rng, lit):
    points, faces = lathe([(.19, 0), (.235, .12), (.26, .24), (.27, .30), (.245, .30), (.21, .10)], 18)[:2]
    kit.add((points, faces, [.86 if (k + r) % 2 else 1.08 for r in range(5) for k in range(18)] + [.7, .6]), one)
    kit.add(tube([(math.cos(a) * .27, 0, .28 + math.sin(a) * .22) for a in np.linspace(0, math.pi, 13)], .014, 6), one, "matte", True)
    for k in range(8):
        kit.add(ball((.10 * math.cos(2.4 * k) * math.sqrt(k / 3), .10 * math.sin(2.4 * k) * math.sqrt(k / 3), .27), .055, 8, 6), two, "matte", True, line=0)


def tyres(kit, one, two, rng, lit):
    for k, (x, y, z) in enumerate(((-.22, 0, .11), (-.20, .02, .33), (.36, -.05, .11))):
        a = np.linspace(0, 6.283, 21)
        kit.add(tube(np.stack([x + np.cos(a) * .22, y + np.sin(a) * .22, np.full(21, z)], 1), .10, 8, False), "#2a2c31", "gloss", True)


def hay(kit, one, two, rng, lit):
    for x, z, turn in ((-.34, 0, 4), (.40, 0, -9), (.02, .48, 24)):
        part = Kit(kit.line)
        part.add(box((0, 0, .24), (.72, .95, .47), .035), one)
        for y in (-.24, .24):
            part.add(box((0, y, .24), (.735, .018, .485), .004), two, line=0)
        spots = [(rng.uniform(-.36, .36), rng.choice([-1, 1]) * .475, rng.uniform(.03, .45)) for _ in range(26)]
        part.add(many_boxes(spots, (.10, .02, .010)), rgb(one) * 1.22, line=0)
        kit.join(part, (x, 0, z), turn=turn)


def firewood(kit, one, two, rng, lit):
    k = 0
    for row in range(5):
        for j in range(8 - row % 2):
            r = rng.uniform(.070, .088)
            x, z = -.62 + .172 * j + .086 * (row % 2), .085 + .150 * row
            kit.add(placed(lathe([(r, -.28), (r, .28)], 9), (x, 0, z), tip=90), rgb(one) * np.array([*(rng.uniform(.82, 1.14),) * 3, 1]))
            for side in (-1, 1):
                kit.add(placed(lathe([(r * .84, 0), (r * .84, .006)], 9), (x, side * .282, z), tip=90), "#e0b884", line=0)


def ladder(kit, one, two, rng, lit):
    for x in (-.21, .21):
        kit.add(placed(box((0, 0, 1.35), (.05, .035, 2.7)), (x, -.62, 0), tip=-13), one)
    for k in range(8):
        z = .25 + .31 * k
        kit.add(tube([(-.21, -.62 + z * .225, z * .975), (.21, -.62 + z * .225, z * .975)], .017, 6), one, "matte", True)


def bricks(kit, one, two, rng, lit):
    for k in range(34):
        a, r = rng.uniform(0, 6.28), abs(rng.normal(0, .30))
        z = max(0, .34 - r * .55) * rng.uniform(.5, 1.0)
        kit.add(placed(box((0, 0, 0), (.24, .115, .075), .006), (math.cos(a) * r * 1.5, math.sin(a) * r, z + .04), rng.uniform(0, 180), rng.uniform(-22, 22), rng.uniform(-22, 22)), rgb(one) * np.array([*(rng.uniform(.78, 1.16),) * 3, 1]))
    kit.add(lump(rng, (0, 0, .02), (.62, .44, .22), .25, 11, 7), rgb(two) * .8)


# --- yards, gardens, ruins ---

def well(kit, one, two, rng, lit):
    for row in range(4):
        n = 13
        for k in range(n):
            a = 2 * math.pi * (k + .5 * (row % 2)) / n
            kit.add(placed(box((0, 0, 0), (.30, .17, .185), .018), (math.cos(a) * .60, math.sin(a) * .60, .10 + .19 * row), turn=math.degrees(a) + 90), rgb(one) * np.array([*(rng.uniform(.84, 1.12),) * 3, 1]))
    kit.add(lathe([(.50, .50), (.50, .52)], 16), "#27405a", "glass", line=0)
    for x in (-.62, .62):
        kit.add(box((x, 0, 1.30), (.09, .09, 1.25)), two)
    kit.add(tube([(-.70, 0, 1.55), (.70, 0, 1.55)], .045, 8), two, "matte", True)
    buildings._swept(kit, 1.5, .9, 0, 1.85, .42, blend(two, "#8a4a34", .5), over=.10, rows=4)
    kit.add(tube([(.05, 0, 1.52), (.05, 0, .98)], .010, 5), "#c8b080", line=0)
    kit.add(lathe([(.10, 0), (.13, .22)], 12, (.05, 0, .76)), two, "matte")


def fountain(kit, one, two, rng, lit):
    kit.add(lathe([(1.40, 0), (1.40, .08), (1.30, .12), (1.30, .42), (1.40, .46), (1.40, .52), (1.20, .52), (1.18, .20)], 28), one)
    kit.add(lathe([(1.19, .40), (.001, .41)], 28), two, "water", line=0)
    kit.add(lathe([(.30, .2), (.20, .5), (.12, .85), (.16, 1.0), (.62, 1.18), (.66, 1.24), (.58, 1.24), (.10, 1.16), (.09, 1.45), (.30, 1.55), (.32, 1.59), (.05, 1.56), (.03, 1.70)], 22), one, "matte", True)
    white = glowing("#e8f6ff", .35, .95)
    for k in range(12):
        a = k * math.pi / 6
        out = np.array([math.cos(a), math.sin(a), 0])
        kit.add(tube([(0, 0, 1.70), out * .10 + (0, 0, 2.0), out * .30 + (0, 0, 1.86), out * .48 + (0, 0, 1.28)], [.02, .017, .014, .010], 5), white, "matte", True, line=0)
        kit.add(tube([out * .64 + (0, 0, 1.23), out * .78 + (0, 0, 1.0), out * .86 + (0, 0, .42)], [.022, .018, .012], 5), white, "matte", True, line=0)


def campfire(kit, one, two, rng, lit):
    for k in range(9):
        a = 2 * math.pi * k / 9
        kit.add(lump(rng, (math.cos(a) * .40, math.sin(a) * .40, .06), (.12, .10, .09), .14, 9, 6), two, "matte")
    for a in (0, 1.05, 2.1):
        kit.add(tube([(math.cos(a) * .30, math.sin(a) * .30, .07), (-math.cos(a) * .24, -math.sin(a) * .24, .20)], .045, 7), one, "matte", True)
    fire(kit, 0, 0, .08, .75, rng)


def torch(kit, one, two, rng, lit):
    for a in (0, 2.09, 4.19):
        kit.add(tube([(math.cos(a) * .22, math.sin(a) * .22, 0), (0, 0, .5)], .02, 6), one, "metal", True)
    kit.add(tube([(0, 0, .4), (0, 0, 1.22)], .026, 7), one, "matte", True)
    kit.add(lathe([(.05, 1.18), (.12, 1.30), (.13, 1.36)], 12), two, "metal", True)
    fire(kit, 0, 0, 1.30, .46, rng)


def tent(kit, one, two, rng, lit):
    w, d, h = 1.35, 1.25, 1.75
    for side in (-1, 1):
        rows = [np.stack([np.full(7, side * w * v), np.linspace(-d, d, 7), h * (1 - v) - .10 * math.sin(math.pi * v) + .05 * np.sin(np.linspace(0, 9, 7)) * v], 1) for v in np.linspace(0, 1, 6)]
        kit.add(sheet(rows if side < 0 else rows[::-1]), one if side < 0 else rgb(one) * .94, "cloth", True)
    kit.add((np.array([(-w, d, 0), (w, d, 0), (0, d, h)]), [(0, 1, 2)]), rgb(one) * .8, "cloth", line=0)
    for side in (-1, 1):
        kit.add((np.array([(side * w * .98, -d, 0), (side * .30, -d - .16, 0), (side * .05, -d, h * .96)]), [(0, 1, 2)] if side > 0 else [(2, 1, 0)]), two, "cloth", line=0)
    kit.add(plain_box((0, -d + .3, .01), (1.6, 1.4, .02)), "#3a3230", line=0)
    kit.add(tube([(0, -d - .05, 0), (0, -d - .05, h + .10)], .025, 6), "#8a6238", "matte", True)
    for x in (-1, 1):
        kit.add(tube([(0, -d - .05, h), (x * 1.0, -d - 1.0, .02)], .007, 4), "#d8ccb0", line=0)


def parasol(kit, one, two, rng, lit):
    kit.add(tube([(0, 0, 0), (0, 0, 2.2)], .025, 8), "#c8a878", "matte", True)
    n = 12
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        points = np.array([(0, 0, 2.22), (math.cos(a) * .55, math.sin(a) * .55, 2.10), (math.cos(b) * .55, math.sin(b) * .55, 2.10), (math.cos(a) * 1.0, math.sin(a) * 1.0, 1.84), (math.cos(b) * 1.0, math.sin(b) * 1.0, 1.84)])
        kit.add((points, [(0, 1, 2), (1, 3, 4, 2), (2, 1, 0), (2, 4, 3, 1)]), one if k % 2 else two, "matte", line=0)


def swing(kit, one, two, rng, lit):
    for x in (-1.25, 1.25):
        for y in (-.70, .70):
            kit.add(tube([(x, y, 0), (x * .94, 0, 2.25)], .035, 8), one, "gloss", True)
    kit.add(tube([(-1.20, 0, 2.25), (1.20, 0, 2.25)], .04, 8), one, "gloss", True)
    for x, lean in ((-.52, .12), (.52, -.05)):
        for s in (-.2, .2):
            kit.add(tube([(x + s, 0, 2.25), (x + s, lean, .48)], .009, 5), STEEL, "metal", True, line=0)
        kit.add(box((x, lean, .47), (.46, .20, .035)), two)


def slide(kit, one, two, rng, lit):
    rows = []
    for v in np.linspace(0, 1, 9):
        y, z = 1.1 - 2.5 * v, .32 + 1.45 * (1 - v) ** 1.25
        rows.append([(-.30, y, z + .16), (-.28, y, z), (.28, y, z), (.30, y, z + .16)])
    kit.add(sheet(rows), one, "gloss")
    kit.add(sheet([r[::-1] for r in rows]), rgb(one) * .8, "gloss", line=0)
    kit.add(box((0, 1.35, 1.77), (.62, .52, .05)), two)
    for x in (-.29, .29):
        kit.add(tube([(x, 1.60, 0), (x, 1.58, 2.35)], .024, 7), two, "metal", True)
        kit.add(tube([(x, 1.12, 0), (x, 1.12, 2.35), (x, 1.58, 2.35)], .024, 7), two, "metal", True)
    for k in range(6):
        kit.add(tube([(-.29, 1.60, .28 + .28 * k), (.29, 1.60, .28 + .28 * k)], .017, 6), two, "metal", True, line=0)


def goal(kit, one, two, rng, lit, w=3.4, h=2.1, d=1.1):
    for x in (-w / 2, w / 2):
        kit.add(tube([(x, 0, 0), (x, 0, h)], .05, 10), "#f4f6f4", "gloss", True)
        kit.add(tube([(x, 0, h), (x, d * .55, h - .05), (x, d, .05)], .022, 7), STEEL, "metal", True)
    kit.add(tube([(-w / 2, 0, h), (w / 2, 0, h)], .05, 10), "#f4f6f4", "gloss", True)
    kit.add(tube([(-w / 2, d, .04), (w / 2, d, .04)], .022, 7), STEEL, "metal", True)
    thread = "#dfe6ea"
    path = np.array([(0, h), (d * .55, h - .05), (d, .05)])
    for x in np.linspace(-w / 2, w / 2, 18):
        kit.add(tube([(x, y, z) for y, z in path], .0065, 3), thread, line=0)
    way = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    for s in np.linspace(0, way[-1], 15):
        y, z = np.interp(s, way, path[:, 0]), np.interp(s, way, path[:, 1])
        kit.add(tube([(-w / 2, y, z), (w / 2, y, z)], .0065, 3), thread, line=0)
    for x in (-w / 2, w / 2):
        for k in range(1, 10):
            z = h * k / 10
            far = np.interp(-z, [-h + .05, -.05], [d * .55, d]) if z < h - .05 else 0
            kit.add(tube([(x, 0, z), (x, far, z)], .0065, 3), thread, line=0)
        for y in np.linspace(.12, d * .92, 6):
            top = np.interp(y, path[:, 0], path[:, 1])
            kit.add(tube([(x, y, 0), (x, y, top)], .0065, 3), thread, line=0)


def hoop(kit, one, two, rng, lit):
    kit.add(tube([(0, .9, 0), (0, .9, 2.9), (0, .35, 3.35)], .06, 9), two, "metal", True)
    kit.add(box((0, .30, 3.35), (1.5, .05, 1.0)), "#f2f4f4", "gloss")
    for at, size in (((0, .26, 3.62), (.62, .02, .04)), ((0, .26, 3.18), (.62, .02, .04)), ((-.29, .26, 3.40), (.04, .02, .46)), ((.29, .26, 3.40), (.04, .02, .46))):
        kit.add(plain_box(at, size), one, line=0)
    a = np.linspace(0, 6.283, 21)
    kit.add(tube(np.stack([np.cos(a) * .23, .02 + np.sin(a) * .23, np.full(21, 3.05)], 1), .012, 6, False), one, "metal", True)
    for k in range(12):
        b = k * math.pi / 6
        kit.add(tube([(math.cos(b) * .23, .02 + math.sin(b) * .23, 3.05), (math.cos(b + .4) * .15, .02 + math.sin(b + .4) * .15, 2.62)], .006, 3), "#f4f4f0", line=0)


def water_tank(kit, one, two, rng, lit):
    legs(kit, 1.1, 1.1, .55, two, .07, "metal")
    kit.add(box((0, 0, .56), (1.2, 1.2, .06)), two, "metal")
    kit.add(lathe([(.56, .59), (.58, .62), (.58, 1.42), (.50, 1.55), (.20, 1.66), (.20, 1.74), (.01, 1.76)], 20), one, "gloss", True)
    for z in (.82, 1.05, 1.28):
        kit.add(lathe([(.585, z - .02), (.60, z), (.585, z + .02)], 20), rgb(one) * 1.2, line=0)
    kit.add(tube([(.45, -.40, .70), (.70, -.50, .60), (.70, -.50, 0)], .025, 7), STEEL, "metal", True)


def dish(kit, one, two, rng, lit):
    kit.add(tube([(0, .1, 0), (0, .1, .62)], .03, 8), two, "metal", True)
    bowl = lathe([(.001, 0), (.20, .03), (.36, .10), (.46, .19)], 20)
    kit.add(placed(bowl, (0, .05, .70), tip=52), one, "gloss", True)
    kit.add(placed((bowl[0] + (0, 0, .012), [f[::-1] for f in bowl[1][:-2]]), (0, .05, .70), tip=52), rgb(one) * 1.05, "gloss", True, line=0)
    kit.add(placed(tube([(0, -.42, .16), (0, 0, .44)], .012, 5), (0, .05, .70), tip=52), DARK, "metal", True, line=0)
    kit.add(placed(box((0, 0, .46), (.08, .08, .10)), (0, .05, .70), tip=52), DARK)


def aircon(kit, one, two, rng, lit):
    kit.add(box((0, 0, .35), (.92, .36, .66)), one, "gloss")
    kit.add(placed(lathe([(.26, 0), (.26, .015)], 18), (-.14, -.182, .35), tip=90), "#3a4048", line=0)
    for k in range(3):
        kit.add(placed(tube([(math.cos(a) * r, math.sin(a) * r, .02) for r in (.09 + .07 * k,) for a in np.linspace(0, 6.283, 17)], .005, 4), (-.14, -.182, .35), tip=90), STEEL, line=0)
    for a in (20, 140, 260):
        kit.add(placed(plain_box((.12, 0, 0), (.20, .004, .07)), (-.14, -.20, .35), roll=a), "#59616b", line=0)
    for k in range(6):
        kit.add(plain_box((.32, -.184, .18 + .065 * k), (.18, .006, .02)), rgb(one) * .72, line=0)


def chimney(kit, one, two, rng, lit):
    kit.add(box((0, 0, .75), (.8, .6, 1.5)), one)
    buildings.texture(kit, "brick", -.38, .38, .05, 1.45, -.30, one, rng, 2, 2.0)
    kit.add(box((0, 0, 1.54), (.94, .74, .10)), rgb(one) * .8)
    for x in (-.2, .2):
        kit.add(lathe([(.12, 1.58), (.10, 1.85), (.13, 1.88)], 12, (x, 0, 0)), two, "matte", True)


def pavilion(kit, one, two, rng, lit):
    kit.add(lathe([(1.42, 0), (1.42, .16), (1.30, .18), (1.30, .32)], 8), one)
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        x, y = math.cos(a) * 1.10, math.sin(a) * 1.10
        kit.add(lathe([(.10, .32), (.10, .42), (.062, .48), (.058, 1.72), (.10, 1.82)], 10, (x, y, 0)), one, "matte", True)
    kit.add(lathe([(1.20, 1.82), (1.20, 2.04), (1.52, 2.08), (1.52, 2.14), (1.14, 2.22)], 8), one)
    for k in range(8):
        a = k * math.pi / 4
        curve = arc(.74, .26, "bows")
        shape = np.concatenate([[(-.42, 0)], curve, [(.42, 0), (.42, .30), (-.42, .30)]])
        kit.add(placed(outline(shape, .06), (math.cos(a) * 1.03, math.sin(a) * 1.03, 1.55), turn=math.degrees(a) + 90), one, line=0)
    buildings.dome(kit, 0, 0, 2.18, 1.02, two, one, False, 2, 16)


def clothes_line(kit, one, two, rng, lit, w=4.0):
    for x in (-w / 2, w / 2):
        kit.add(tube([(x, 0, 0), (x, 0, 2.05)], .03, 7), "#8a6a48", "matte", True)
    line = lambda x: 1.95 - .16 * (1 - (2 * x / w) ** 2)
    kit.add(tube([(x, 0, line(x)) for x in np.linspace(-w / 2, w / 2, 13)], .008, 4), "#e8e2d0", line=0)
    x = -w / 2 + .35
    while x < w / 2 - .6:
        a, b = rng.uniform(.45, .85), rng.uniform(.55, 1.15)
        part = drape(a, b, 3, .02, 0)
        colour = [one, two, "#f6f2e8", bright(rng)][rng.integers(4)]
        kit.add(placed(part, (x + a / 2, 0, line(x + a / 2) - b)), colour, "cloth", True)
        x += a + rng.uniform(.05, .18)


def column(kit, one, two, rng, lit, high=4.0):
    kit.add(box((0, 0, .10), (.86, .86, .20)), two)
    kit.add(lathe([(.40, .20), (.42, .27), (.36, .34)], 16), two, "matte", True)
    points, faces = lathe([(.33, .34), (.31, high * .5), (.27, high - .42)], 16)[:2]
    kit.add((points, faces, [.90 if k % 2 else 1.05 for _ in range(2) for k in range(16)] + [1, 1]), one)
    kit.add(lathe([(.28, high - .42), (.36, high - .30), (.42, high - .18)], 16), two, "matte", True)
    kit.add(box((0, 0, high - .09), (.92, .92, .18)), two)


def broken_column(kit, one, two, rng, lit):
    kit.add(box((0, 0, .10), (.86, .86, .20)), two)
    points, faces = lathe([(.34, .20), (.32, .9), (.30, 1.3)], 16)[:2]
    points = points.copy()
    points[-16:, 2] += rng.uniform(-.34, .26, 16)
    kit.add((points, faces, [.90 if k % 2 else 1.05 for _ in range(2) for k in range(16)] + [1, 1.1]), one)
    kit.add(placed(lathe([(.30, -.32), (.29, .32)], 16), (.66, -.32, .29), tip=90, turn=rng.uniform(-50, 50)), one)
    for _ in range(6):
        kit.add(placed(box((0, 0, 0), rng.uniform(.10, .26, 3)), (rng.uniform(-.7, .9), rng.uniform(-.7, .2), .08), rng.uniform(0, 90), 12), rgb(one) * rng.uniform(.85, 1.1))


def arch(kit, one, two, rng, lit, w=3.2, h=4.0):
    for x in (-1, 1):
        kit.add(box((x * (w / 2 - .30), 0, 1.25), (.62, .82, 2.5)), one)
        kit.add(box((x * (w / 2 - .30), 0, .14), (.78, .98, .28)), two)
        kit.add(box((x * (w / 2 - .30), 0, 2.52), (.76, .96, .16)), two)
        buildings.texture(kit, "stone", x * (w / 2 - .30) - .28, x * (w / 2 - .30) + .28, .3, 2.4, -.41, one, rng, 2, 1.6)
    span = w - 1.22
    curve = arc(span, span / 2, "round", 19)
    shape = np.concatenate([[(-w / 2 + .02, 0)], curve, [(w / 2 - .02, 0), (w / 2 - .02, h - 2.6), (-w / 2 + .02, h - 2.6)]])
    kit.add(placed(outline(shape, .80), (0, 0, 2.60)), one)
    n = 13
    for k in range(n):
        a = math.pi * (k + .5) / n
        kit.add(placed(box((0, 0, span / 2 + .16), (span * .5 * math.pi / n * .94, .90, .32), .015), (0, 0, 2.60), roll=90 - math.degrees(a)), rgb(two) * np.array([*(rng.uniform(.9, 1.1),) * 3, 1]))
    kit.add(box((0, 0, h + .06), (w + .24, 1.0, .20)), two)


def torii(kit, one, two, rng, lit):
    for x in (-1.45, 1.45):
        kit.add(placed(lathe([(.17, 0), (.15, 3.6)], 14), (x * 1.06, 0, 0), roll=-math.copysign(2.2, x)), one, "gloss", True)
        kit.add(lathe([(.23, 0), (.22, .32), (.19, .36)], 14, (x * 1.06, 0, 0)), DARK, "matte", True)
    kit.add(box((0, 0, 2.90), (3.6, .16, .26)), one, "gloss")
    x = np.linspace(-1, 1, 13)
    for z, half, thick, deep, tone in ((3.62, 1.95, .24, .30, one), (3.84, 2.12, .16, .40, two)):
        low = np.stack([x * half, np.zeros(13), z + .22 * np.abs(x) ** 3], 1)
        points = np.concatenate([low + (0, s * deep / 2, u * thick) for s, u in ((-1, 0), (1, 0), (1, 1), (-1, 1))])
        faces = [(r * 13 + k, r * 13 + k + 1, ((r + 1) % 4) * 13 + k + 1, ((r + 1) % 4) * 13 + k) for r in range(4) for k in range(12)]
        kit.add((points, [f[::-1] for f in faces] + [(0, 13, 26, 39), (51, 38, 25, 12)]), tone, "gloss")
    kit.add(box((0, -.02, 3.26), (.42, .20, .50)), two)


def statue(kit, one, two, rng, lit):
    """A standing figure in a long robe on a base. Quite simple, as stone is."""
    kit.add(box((0, 0, .14), (1.15, 1.15, .28)), two)
    kit.add(box((0, 0, .58), (.88, .88, .62)), two)
    kit.add(box((0, 0, .93), (1.0, 1.0, .10)), two)
    kit.add(lathe([(.30, .98), (.27, 1.35), (.20, 1.72), (.23, 1.96), (.27, 2.18), (.20, 2.34), (.075, 2.40), (.075, 2.47)], 14), one, "matte", True)
    kit.add(ball((0, 0, 2.62), (.135, .15, .175), 14, 10), one, "matte", True)
    kit.add(ball((0, .05, 2.70), (.155, .15, .15), 12, 8), rgb(one) * .92, "matte", True, line=0)
    for side, path in ((-1, [(-.25, 0, 2.24), (-.34, -.06, 1.95), (-.14, -.27, 1.90)]), (1, [(.25, 0, 2.24), (.37, -.04, 1.98), (.40, -.24, 2.28), (.40, -.26, 2.42)])):
        kit.add(tube(path, [.085, .072] + [.055] * (len(path) - 2), 9), one, "matte", True)
    for k in range(5):
        a = -1.9 + .45 * k
        kit.add(tube([(math.cos(a) * .30, math.sin(a) * .30, 1.0), (math.cos(a) * .24, math.sin(a) * .24, 1.5)], .016, 5), rgb(one) * .78, line=0)


def gravestone(kit, one, two, rng, lit):
    curve = arc(.62, .26, "round")
    kit.add(outline(np.concatenate([[(-.31, 0)], curve + (0, .62), [(.31, 0)]]), .14), one)
    kit.add(box((0, 0, .06), (.84, .34, .12)), two)
    kit.add(plain_box((0, -.075, .60), (.05, .01, .30)), rgb(one) * .62, line=0)
    kit.add(plain_box((0, -.075, .66), (.20, .01, .05)), rgb(one) * .62, line=0)


def steps(kit, one, two, rng, lit, w=3.6):
    for k in range(6):
        y = -.75 + .30 * k
        kit.add(box((0, y, .075 + .15 * k), (w, .34, .15)), one if k % 2 else blend(one, two, .25))
        if k:
            kit.add(plain_box((0, y, .075 * k), (w * .998, .32, .15 * k)), rgb(one) * .8, line=0)
    for x in (-w / 2 - .14, w / 2 + .14):
        kit.add(placed(box((0, 0, 0), (.28, 1.95, .34)), (x, 0, .56), tip=26.5), two)


# --- wild country ---

def rock(kit, one, two, rng, lit, size=1.0, moss=True):
    """A few stones together. Large ones have more corners, and layers as real rock has."""
    fine = size > 1.5
    for at, s in (((0, 0, .30), (.62, .48, .46)), ((.48, -.16, .16), (.34, .30, .26)), ((-.46, .14, .14), (.30, .26, .22))):
        points, faces = lump(rng, (0, 0, 0), np.array(s) * size, .17, *((17, 12) if fine else (10, 7)))
        if fine:
            points = points * (1 + .05 * np.sign(np.sin(points[:, 2:3] * 7 + points[:, :1] * 1.2)))
            points += rng.normal(0, .035 * size * s[2], points.shape)
        points = points + np.array(at) * size
        points[:, 2] = np.maximum(points[:, 2], -.02)
        centres = np.array([points[list(f)].mean(0) for f in faces])
        low, high = points[:, 2].min(), points[:, 2].max()
        kit.add((points, faces, [rng.uniform(.90, 1.08) * (.78 + .32 * (c[2] - low) / max(high - low, .01)) for c in centres]), one)
        top = [f for f, c in zip(faces, centres) if c[2] > low + .74 * (high - low)]
        if moss and top:
            kit.add((points + (0, 0, .006), top), two, line=0)


def boulder(kit, one, two, rng, lit):
    rock(kit, one, two, rng, lit, 2.35)


def log(kit, one, two, rng, lit):
    points, faces = tube([(-1.45, 0, .22), (-.5, .03, .23), (.5, -.02, .22), (1.45, .02, .21)], [.21, .225, .22, .20], 11)[:2]
    kit.add((points, faces, [.86 if k % 3 == 0 else 1.05 for _ in range(3) for k in range(11)] + [1, 1]), one)
    for x, r in ((-1.455, .185), (1.455, .175)):
        kit.add(placed(lathe([(r, 0), (r, .008)], 11), (x, .01, .215), roll=90 if x > 0 else -90), "#d8b080", line=0)
        kit.add(placed(lathe([(r * .55, 0), (r * .55, .012)], 11), (x, .01, .215), roll=90 if x > 0 else -90), "#c09460", line=0)
    kit.add(tube([(.4, 0, .36), (.62, -.04, .66)], [.06, .035], 7), one, "matte")
    for _ in range(4):
        kit.add(ball((rng.uniform(-1.1, 1.1), rng.uniform(-.06, .06), .42), (.22, .13, .05), 9, 5), two, "matte", True, line=0)


def stump(kit, one, two, rng, lit):
    points, faces = lathe([(.40, 0), (.30, .12), (.27, .42)], 12)[:2]
    kit.add((points, faces, [.86 if k % 3 == 0 else 1.05 for _ in range(2) for k in range(12)] + [1, 1]), one)
    for r, tone in ((.25, "#dcb685"), (.17, "#c89c68"), (.10, "#dcb685")):
        kit.add(lathe([(r, .42), (r, .425 + .3 * (.26 - r) * .1)], 14), tone, line=0)
    for a in (.4, 2.3, 4.2):
        kit.add(tube([(math.cos(a) * .26, math.sin(a) * .26, .14), (math.cos(a) * .55, math.sin(a) * .55, .02)], [.09, .03], 7), one, "matte")


def crystal(kit, one, two, rng, lit):
    for k in range(8):
        a = 2.4 * k
        r, tall, thick = .17 * math.sqrt(k), (1.8 if k == 0 else rng.uniform(.55, 1.25)), (.20 if k == 0 else rng.uniform(.09, .15))
        shape = lathe([(thick * .8, -.05), (thick, tall * .72), (.004, tall)], 6)
        faces = shape[1]
        tones = [[1.25, .82, 1.0, 1.35, .72, 1.1][j % 6] for _ in range(2) for j in range(6)] + [1, 1]
        kit.add(placed((shape[0], faces, tones), (math.cos(a) * r, math.sin(a) * r, 0), tip=math.sin(a) * 15 * (k > 0), roll=math.cos(a) * 17 * (k > 0)), glowing(one if k % 3 else two, .55), "gloss")


def icicles(kit, one, two, rng, lit):
    """Hang down from z=0."""
    for k in range(13):
        tall = rng.uniform(.15, .70)
        kit.add(lathe([(.001, -tall), (.022, -tall * .5), (.045, 0)], 7, (-.76 + .127 * k + rng.uniform(-.03, .03), rng.uniform(-.05, .05), 0)), glowing("#dff2ff", .35), "gloss", True, line=0)


def waterfall(kit, one, two, rng, lit, high=7.0):
    for x in (-1, 1):
        for k in range(6):
            kit.add(lump(rng, (x * rng.uniform(1.5, 2.3), .6 + rng.uniform(-.2, .4), high * (k + .4) / 6), (rng.uniform(.8, 1.1), .9, high / 9), .16, 10, 7), rgb(two) * np.array([*(rng.uniform(.84, 1.10),) * 3, 1]))
    kit.add(box((0, .95, high * .5), (3.0, .8, high)), rgb(two) * .62, line=0)
    kit.add(lump(rng, (0, .9, high + .1), (1.8, .8, .5), .15, 10, 7), two)
    for k in range(15):
        x = -1.12 + .16 * k
        w = rng.uniform(.09, .17)
        tone = glowing(blend(one, "#ffffff", rng.uniform(.35, .95)), .30)
        deep = rng.uniform(-.05, .10)
        rows = [[(x - w, .42 + deep, high - .05), (x + w, .42 + deep, high - .05)], [(x - w, .20 + deep, high - .22), (x + w, .20 + deep, high - .22)], [(x - w * .9, .05 + deep, high * .5), (x + w * .9, .05 + deep, high * .5)], [(x - w, -.05 + deep, .05), (x + w, -.05 + deep, .05)]]
        kit.add(sheet(rows), tone, "matte", line=0)
    for k in range(16):
        a = rng.uniform(-1.3, 1.3)
        kit.add(ball((a, -.25 + rng.uniform(-.3, .2), .10), (rng.uniform(.16, .34), .22, rng.uniform(.10, .26)), 9, 6), glowing("#f4fbff", .35), "matte", True, line=0)
    kit.add(lathe([(2.1, .012), (.001, .015)], 24, (0, -.6, 0)), one, "water", line=0)


def pond(kit, one, two, rng, lit):
    angle = np.linspace(0, 2 * np.pi, 33)[:-1]
    r = 1 + .13 * np.sin(2 * angle + 1) + .07 * np.sin(5 * angle)
    shape = np.stack([np.cos(angle) * r * 1.62, np.sin(angle) * r * 1.12], 1)
    kit.add(placed(outline(shape, .02, "xy"), (0, 0, .022)), one, "water", line=0)
    for k in range(20):
        a = 2 * math.pi * k / 20
        s = np.interp(a, angle, r)
        kit.add(lump(rng, (math.cos(a) * s * 1.70, math.sin(a) * s * 1.20, .05), (rng.uniform(.14, .27), rng.uniform(.13, .20), rng.uniform(.08, .16)), .14, 9, 6), rgb(two) * np.array([*(rng.uniform(.82, 1.12),) * 3, 1]))


def snow_heap(kit, one, two, rng, lit):
    for at, s in (((0, 0, .02), (.85, .55, .42)), ((.55, -.1, 0), (.45, .38, .24)), ((-.55, .06, 0), (.42, .36, .22))):
        kit.add(lump(rng, at, s, .08, 14, 9), "#f2f7ff", "matte", True, line=0)


def pumpkins(kit, one, two, rng, lit):
    for x, y, r in ((-.26, 0, .27), (.27, .08, .21), (.06, -.26, .15)):
        points, faces = ball((0, 0, 0), 1.0, 20, 9)
        ribs = 1 + .07 * np.cos(np.arctan2(points[:, 1], points[:, 0]) * 10)
        points = points * ribs[:, None] * (r, r, r * .78) + (x, y, r * .74)
        kit.add((points, faces), one, "gloss", True)
        kit.add(tube([(x, y, r * 1.40), (x + .02, y, r * 1.40 + .07)], [.030, .018], 6), "#6a7a34")


# --- in the air: they hang between -w/2 and w/2, z=0 is where they are tied ---

def _cord(w, sag, n=25):
    sag *= min(1.6, (w / 8) ** .7)
    x = np.linspace(-w / 2, w / 2, n)
    return np.stack([x, np.zeros(n), -sag * (1 - (2 * x / w) ** 2)], 1)


def flags(kit, one, two, rng, lit, w=8.0):
    cord = _cord(w, .55)
    kit.add(tube(cord, .010, 4), "#e8e2d0", line=0)
    colours = [one, two, blend(one, "#ffffff", .6), blend(two, "#ffffff", .25), bright(rng)]
    n = max(4, round(w * 3))
    for k in range(n):
        x = -w / 2 + w * (k + .5) / n
        z = np.interp(x, cord[:, 0], cord[:, 2])
        bend = rng.uniform(-.06, .06)
        shape = np.array([(x - .13, 0, z), (x + .13, 0, z), (x + bend * .5, bend, z - .32)])
        kit.add((np.concatenate([shape, shape]), [(0, 2, 1), (3, 4, 5)]), colours[k % 5], "cloth", line=0)


def lanterns(kit, one, two, rng, lit, w=8.0):
    cord = _cord(w, .50)
    kit.add(tube(cord, .010, 4), DARK, line=0)
    n = max(2, round(w * 1.1))
    for k in range(n):
        x = -w / 2 + w * (k + .5) / n
        z = np.interp(x, cord[:, 0], cord[:, 2]) - .10
        r = .15
        tone = glowing(one if k % 3 else two, .85 if lit else .25, 1.05)
        rows = [(r * .42, -.36), (r * .86, -.31), (r, -.22), (r * 1.02, -.17), (r, -.12), (r * .86, -.04), (r * .42, .0)]
        kit.add(lathe(rows, 14, (x, 0, z)), tone, smooth=True, line=0)
        for a, b in ((-.385, -.355), (-.005, .025)):
            kit.add(lathe([(r * .46, a), (r * .46, b)], 12, (x, 0, z)), DARK, line=0)
        kit.add(tube([(x, 0, z + .02), (x, 0, z + .11)], .005, 4), DARK, line=0)
        kit.add(tube([(x, 0, z - .385), (x, 0, z - .52)], .012, 5), two, line=0)


def bulbs(kit, one, two, rng, lit, w=8.0):
    cord = _cord(w, .50)
    kit.add(tube(cord, .010, 4), DARK, line=0)
    n = max(3, round(w * 2.2))
    for k in range(n):
        x = -w / 2 + w * (k + .5) / n
        z = np.interp(x, cord[:, 0], cord[:, 2])
        kit.add(lathe([(.018, -.05), (.018, 0)], 7, (x, 0, z)), DARK, line=0)
        kit.add(ball((x, 0, z - .095), (.042, .042, .055), 9, 7), glowing("#ffe0a0", 1 if lit else .4, 1.2 if lit else 1), smooth=True, line=0)


def banner(kit, one, two, rng, lit):
    kit.add(tube([(0, 0, 0), (0, 0, 3.4)], .035, 8), "#8a6238", "matte", True)
    kit.add(tube([(-.02, 0, 3.25), (.78, 0, 3.25)], .02, 6), "#8a6238", "matte", True)
    part = drape(.70, 2.2, 2, .045, 0)
    kit.add(placed(part, (.40, -.01, 1.03)), one, "cloth", True)
    kit.add(placed(outline([(math.cos(a) * .20, math.sin(a) * .20) for a in np.linspace(0, 6.28, 15)[:-1]], .004), (.40, -.13, 2.55)), two, line=0)
    for k in range(3):
        kit.add(plain_box((.40, -.13, 2.10 - .22 * k), (.34, .004, .07)), two, line=0)


def kites(kit, one, two, rng, lit):
    """Far up in the sky, seen from the ground."""
    for k in range(6):
        x, y, z, s = rng.uniform(-9, 9), rng.uniform(0, 12), rng.uniform(5, 13), rng.uniform(.45, .8)
        part = Kit(0)
        points = np.array([(0, 0, s), (s * .72, 0, 0), (0, 0, -s), (-s * .72, 0, 0)])
        tone = [one, two, bright(rng)][k % 3]
        part.add((points, [(0, 3, 1), (1, 3, 2), (1, 3, 0), (2, 3, 1)], [1, .8, 1, .8]), tone)
        tail = np.stack([.18 * np.sin(np.linspace(0, 8, 12)), 0 * np.linspace(0, 1, 12), -s - np.linspace(0, 1.6, 12)], 1)
        part.add(tube(tail, .02, 4), two)
        kit.join(part, (x, y, z), rng.uniform(-40, 40), -18, rng.uniform(-35, 35))


def birds(kit, one, two, rng, lit):
    for k in range(11):
        x, y, z, s, up = rng.uniform(-10, 10), rng.uniform(0, 14), rng.uniform(5, 13), rng.uniform(.45, .85), rng.uniform(.15, .75)
        points = np.array([(0, -.16, 0), (0, .16, 0), (s, .05, s * up), (s * 1.9, .14, s * up * .5), (-s, .05, s * up), (-s * 1.9, .14, s * up * .5)])
        part = Kit(0)
        part.add((points, [(0, 2, 1), (2, 3, 1), (1, 4, 0), (1, 5, 4), (1, 2, 0), (1, 3, 2), (0, 4, 1), (4, 5, 1)]), one)
        kit.join(part, (x, y, z), rng.uniform(-60, 60))


def balloons(kit, one, two, rng, lit):
    for k in range(5):
        a = 2.4 * k
        at = np.array([math.cos(a) * .24 * (k > 0), math.sin(a) * .24 * (k > 0), 1.75 + .18 * (k % 3)])
        kit.add(tube([(0, 0, .02), at * (.4, .4, .5), at - (0, 0, .22)], .005, 4), "#f0ece0", line=0)
        kit.add(ball(at, (.16, .16, .20), 14, 10), [one, two, bright(rng)][k % 3], "gloss", True)


# --- festivals, temples, legends, space ---

def garlands(kit, one, two, rng, lit, w=8.0):
    """A thick rope of flowers. Hangs down from z=0."""
    cord = _cord(w, .75)
    n = round(w * 15)
    x = np.linspace(-w / 2, w / 2, n)
    z = np.interp(x, cord[:, 0], cord[:, 2])
    for k in range(n):
        tone = rgb([one, two][(k // 4) % 2]) * np.array([*(rng.uniform(.86, 1.10),) * 3, 1])
        kit.add(ball((x[k], rng.uniform(-.012, .012), z[k]), (.052, .062, .062), 7, 5), tone, "matte", True, line=0)
    for k in range(max(3, round(w * .9))):  # short ends that hang down
        at = -w / 2 + w * (k + .5) / max(3, round(w * .9))
        top, long = np.interp(at, cord[:, 0], cord[:, 2]), rng.uniform(.35, .7)
        for j in range(int(long / .085)):
            kit.add(ball((at, 0, top - .06 - .085 * j), .045, 7, 5), [one, two][(j // 3) % 2], "matte", True, line=0)


def canopy(kit, one, two, rng, lit, w=5.0, d=3.6):
    """Coloured cloth, stretched overhead. Hangs down from z=0."""
    n, m = 21, 13
    u, v = np.linspace(-.5, .5, n), np.linspace(-.5, .5, m)
    rows = [np.stack([u * w, np.full(n, b * d), -.62 * (1 - (2 * u) ** 2) * (1 - .5 * (2 * b) ** 2) + .05 * np.sin(u * 25)], 1) for b in v]
    points, faces = sheet(rows)
    tones = np.array([rgb(one) if (k % (n - 1)) // 4 % 2 else rgb(two) for k in range(len(faces))])
    for paint, side in ((tones, 1), (tones * .86, -1)):
        flat = faces if side > 0 else faces[:, ::-1]
        for colour in (one, two):
            mine = [tuple(f) for f, t in zip(flat, tones) if np.allclose(t[:3], rgb(colour)[:3])]
            kit.add((points, mine), rgb(colour) * (1 if side > 0 else .86), "cloth", True)
    for a, b in ((-.5, -.5), (.5, -.5), (-.5, .5), (.5, .5)):
        kit.add(tube([(a * w, b * d, 0), (a * w * 1.25, b * d * 1.2, .5)], .009, 4), "#e8dcc0", line=0)


def oil_lamps(kit, one, two, rng, lit):
    """A group of small clay lamps on the ground."""
    for k in range(7):
        a, r = 2.4 * k, .15 * math.sqrt(k)
        x, y = math.cos(a) * r, math.sin(a) * r
        kit.add(lathe([(.022, 0), (.050, .018), (.056, .032), (.046, .030), (.02, .014)], 11, (x, y, 0)), one, "matte", True)
        kit.add(lathe([(.004, 0), (.017, .022), (.001, .068)], 7, (x, y - .03, .024)), glowing("#ffc860", 1, 1.25), smooth=True, line=0)


def neon_sign(kit, one, two, rng, lit):
    """Tubes of light on a dark board, for the wall of a house. No letters."""
    kit.add(box((0, -.10, .45), (1.5, .12, .9)), DARK, "metal")
    first, second = glowing(one, 1, 1.35), glowing(two, 1, 1.35)
    a = np.linspace(0, 2 * np.pi, 27)
    kit.add(tube(np.stack([-.44 + np.cos(a) * .24, np.full(27, -.19), .46 + np.sin(a) * .24], 1), .020, 6), first, smooth=True, line=0)
    kit.add(tube([(-.58, -.19, .38), (-.44, -.19, .60), (-.30, -.19, .38)], .017, 6), second, smooth=True, line=0)
    for k in range(3):
        z = .66 - .20 * k
        kit.add(tube([(-.06, -.19, z), (-.06 + rng.uniform(.4, .66), -.19, z)], .018, 6), [second, first][k % 2], smooth=True, line=0)
    kit.add(tube([(-.70, -.18, .06), (.70, -.18, .06), (.70, -.18, .84), (-.70, -.18, .84), (-.70, -.18, .06)], .013, 6), second, line=0)


def planet(kit, one, two, rng, lit):
    """Stands in the sky, very far away."""
    points, faces = ball((0, 0, 0), 1.0, 48, 30)
    band = .5 + .5 * np.sin(points[:, 2] * 17 + 1.6 * np.sin(points[:, 0] * 3 + points[:, 2] * 5))
    base = rgb(one)[None] * (1 - .38 * band[:, None]) + rgb(two)[None] * .38 * band[:, None]
    night = np.clip((points @ np.array((-.62, -.35, .55)) + .35) / .5, .10, 1)
    base[:, :3] *= night[:, None]
    base[:, 3] = 1
    kit.add((points * 22, faces), base.astype(np.float32), smooth=True, line=0)
    angle = np.linspace(0, 2 * np.pi, 73)
    for near, far, tone in ((1.32, 1.52, 1.0), (1.55, 1.72, .72), (1.76, 1.98, .9), (2.0, 2.06, .55)):
        rows = [np.stack([np.cos(angle) * r, np.sin(angle) * r, 0 * angle], 1) for r in (far, near)]
        ring, quads = sheet(rows)
        colour = blend(two, "#ffffff", .25) * tone
        colour[3] = 1
        for flat in (quads, quads[:, ::-1]):
            kit.add(placed((ring * 22, flat), (0, 0, 0), tip=24, roll=14), colour, line=0)


def porthole(kit, one, two, rng, lit, w=2.0):
    """A round window with a riveted ring. The wall behind it is open."""
    r, n = w / 2, 48
    a = np.linspace(0, 2 * np.pi, n + 1)
    square = np.stack([np.clip(np.cos(a) * 1.5, -1, 1) * r * 1.02, np.clip(np.sin(a) * 1.5, -1, 1) * r * 1.02], 1)
    ring = np.stack([np.cos(a), np.sin(a)], 1) * r * .93
    points = np.concatenate([np.insert(square, 1, -.012, 1), np.insert(ring, 1, -.012, 1)]) + (0, 0, r)
    kit.add((points, [(k, k + 1, n + 1 + k + 1, n + 1 + k) for k in range(n)][::1]), one, "metal", line=0)
    kit.add((points, [(n + 1 + k, n + 1 + k + 1, k + 1, k) for k in range(n)]), one, "metal", line=0)
    kit.add(tube(np.stack([np.cos(a) * r * .95, np.full(n + 1, -.05), np.sin(a) * r * .95 + r], 1), .055 * w, 9, False), two, "metal", True)
    for k in range(18):
        b = k * math.pi / 9
        kit.add(ball((math.cos(b) * r * .95, -.05 - .055 * w, math.sin(b) * r * .95 + r), .016 * w, 7, 5), blend(two, "#ffffff", .3), "metal", True, line=0)
    for turn in (0, 90):
        kit.add(placed(box((0, 0, 0), (w * .92, .05, .035 * w)), (0, -.03, r), roll=turn), two, "metal")


def bones(kit, one, two, rng, lit):
    """The skeleton of something huge, half sunk into the ground."""
    x = np.linspace(-2.6, 2.4, 15)
    spine = np.stack([x, .10 * np.sin(x), .62 + .55 * np.cos(x * .55) * (1 - .05 * x)], 1)
    for k, at in enumerate(spine):
        kit.add(ball(at, (.15, .13, .13), 9, 6), rgb(one) * rng.uniform(.9, 1.05), "matte", True)
        kit.add(tube([at + (0, 0, .08), at + (-.06, 0, .30)], [.045, .015], 6), one, "matte", True)
        if 2 < k < 13:
            big = math.sin(math.pi * (k - 1) / 13)
            for side in (-1, 1):
                kit.add(tube([at, at + (.03, side * .55 * big, .06), at + (.05, side * .95 * big, -.35), at + (.02, side * .88 * big, -at[2] * .85), at + (0, side * .62 * big, -at[2] - .1)], [.055, .06, .055, .045, .02], 8), one, "matte", True)
    head = np.array((3.05, .05, .42))
    kit.add(ball(head, (.50, .30, .30), 14, 9), one, "matte", True)
    kit.add(ball(head + (.52, 0, -.12), (.44, .19, .15), 12, 8), one, "matte", True)
    for side in (-1, 1):
        kit.add(ball(head + (.16, side * .235, .08), (.13, .08, .12), 9, 6), "#1c1814", line=0)
        kit.add(tube([head + (-.28, side * .2, .2), head + (-.62, side * .36, .42), head + (-1.0, side * .40, .46)], [.075, .05, .008], 7), blend(one, two, .5), "matte", True)
        for j in range(5):
            kit.add(lathe([(.030, 0), (.001, -.13)][::-1], 6, head + (.24 + .15 * j, side * .13, -.24)), "#f8f2e0", line=0)


def altar(kit, one, two, rng, lit):
    for k, (w, d, h) in enumerate(((2.4, 1.3, .16), (2.0, 1.0, .16))):
        kit.add(box((0, 0, .08 + .16 * k), (w, d, h)), blend(one, two, .25 * k))
    kit.add(box((0, 0, .66), (1.5, .66, .70)), one)
    kit.add(box((0, 0, 1.05), (1.75, .86, .12)), two)
    for x in (-.5, 0, .5):
        kit.add(placed(outline([(math.cos(a) * .15, math.sin(a) * .15) for a in np.linspace(0, 6.28, 9)[:-1]], .03), (x, -.34, .68)), two)
    for x in (-.66, .66):
        kit.add(lathe([(.05, 0), (.035, .05), (.03, .16)], 9, (x, -.1, 1.11)), GOLD, "metal", True)
        kit.add(lathe([(.006, 0), (.022, .03), (.001, .10)], 7, (x, -.1, 1.27)), glowing("#ffc860", 1, 1.25), smooth=True, line=0)
    kit.add(lathe([(.10, 0), (.17, .08), (.19, .15), (.16, .15)], 14, (0, 0, 1.11)), GOLD, "metal", True)


def bell(kit, one, two, rng, lit):
    """A large temple bell in its wooden frame."""
    for x in (-1.05, 1.05):
        for y in (-.35, .35):
            kit.add(placed(box((0, 0, 1.2), (.14, .14, 2.4)), (x, y * 1.4, 0), tip=math.copysign(8, y)), two)
    kit.add(box((0, 0, 2.36), (2.6, .20, .20)), two)
    buildings._swept(kit, 2.6, 1.3, 0, 2.5, .55, blend(two, "#2c343c", .6), over=.25, lift=.12, bow=.4, rows=4)
    kit.add(lathe([(.46, .82), (.44, .90), (.40, 1.30), (.36, 1.62), (.24, 1.86), (.06, 1.94), (.05, 2.10)], 22), one, "metal", True)
    for z in (.94, 1.22, 1.55):
        kit.add(lathe([(.452 - .11 * (z - .9), z - .02), (.468 - .11 * (z - .9), z), (.452 - .11 * (z - .9), z + .02)], 22), blend(one, "#ffffff", .2), "metal", line=0)


def weapon_rack(kit, one, two, rng, lit):
    for x in (-.7, .7):
        kit.add(box((x, 0, .75), (.07, .10, 1.5)), one)
        kit.add(box((x, 0, .04), (.10, .46, .08)), one)
    for z in (.45, 1.2):
        kit.add(box((0, -.04, z), (1.5, .06, .07)), one)
    for k, x in enumerate((-.5, -.25, 0, .25, .5)):
        if k % 2 == 0:
            kit.add(placed(box((0, 0, .95), (.045, .012, 1.1)), (x, -.10, 0), tip=-3), "#c8d0d8", "metal")
            kit.add(placed(box((0, 0, .36), (.20, .03, .035)), (x, -.10, 0), tip=-3), GOLD, "metal")
            kit.add(placed(box((0, 0, .23), (.034, .03, .22)), (x, -.10, 0), tip=-3), two)
        else:
            kit.add(placed(tube([(0, 0, .02), (0, 0, 1.75)], .016, 7), (x, -.11, 0), tip=-3), two, "matte", True)
            kit.add(placed(outline([(-.055, 1.72), (0, 2.02), (.055, 1.72), (0, 1.66)], .02), (x, -.11, 0), tip=-3), "#c8d0d8", "metal")


def treasure(kit, one, two, rng, lit):
    for at, s in (((0, 0, 0), (1.0, .8, .45)), ((.7, .2, 0), (.5, .45, .25)), ((-.65, -.1, 0), (.5, .4, .28))):
        kit.add(lump(rng, at, s, .09, 14, 9), blend(GOLD, "#a87820", .35))
    for _ in range(70):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 1.15
        x, y = math.cos(a) * r, math.sin(a) * r * .8
        z = max(.01, .45 * (1 - (r / 1.05) ** 2))
        kit.add(placed(lathe([(.036, 0), (.036, .010)], 9), (x, y, z), tip=rng.uniform(-35, 35), roll=rng.uniform(-35, 35)), "#f0c850", "metal", line=0)
    for k in range(9):
        a, r = 2.4 * k, .25 * math.sqrt(k)
        kit.add(lathe([(.02, 0), (.055, .05), (.03, .08)], 6, (math.cos(a) * r, math.sin(a) * r, .42 - .25 * (r / .8) ** 2)), ["#d82c4a", "#2c7ad8", "#2ca86a"][k % 3], "gloss", line=0)
    kit.add(lathe([(.07, 0), (.02, .06), (.02, .16), (.09, .24), (.10, .34), (.08, .34)], 14, (.35, -.35, .30)), GOLD, "metal", True)


def cage(kit, one, two, rng, lit):
    for z in (.04, 1.85):
        kit.add(lathe([(.62, z - .04), (.64, z), (.62, z + .04)], 22), one, "metal")
    for k in range(18):
        a = k * math.pi / 9
        kit.add(tube([(math.cos(a) * .60, math.sin(a) * .60, .04), (math.cos(a) * .60, math.sin(a) * .60, 1.85), (math.cos(a) * .20, math.sin(a) * .20, 2.25)], .014, 6), one, "metal", True, line=0)
    kit.add(lathe([(.20, 2.22), (.22, 2.27), (.04, 2.32), (.04, 2.40)], 14), two, "metal", True)


def cauldron(kit, one, two, rng, lit):
    fire(kit, 0, 0, .04, .42, rng)
    for a in (.5, 2.6, 4.7):
        kit.add(tube([(math.cos(a) * .52, math.sin(a) * .52, 0), (math.cos(a) * .36, math.sin(a) * .36, .42)], .026, 6), DARK, "metal", True)
    kit.add(lathe([(.12, .34), (.34, .42), (.45, .62), (.43, .82), (.36, .92), (.42, .98), (.38, .98)], 20), one, "metal", True)
    kit.add(lathe([(.37, .90), (.001, .91)], 20), glowing(two, .45), "gloss", line=0)
    for k in range(5):
        kit.add(ball((.16 * math.cos(2.4 * k), .16 * math.sin(2.4 * k), .92), .045 + .01 * k % 3, 8, 6), glowing(two, .55, 1.1), "gloss", True, line=0)


def drum(kit, one, two, rng, lit):
    """A large drum on a stand."""
    for x in (-.45, .45):
        kit.add(placed(box((0, 0, .5), (.09, .09, 1.05)), (x, 0, 0), roll=math.copysign(16, -x)), two)
        kit.add(box((x * 1.05, 0, .04), (.12, .8, .08)), two)
    barrel_ = [(.36, -.38), (.45, -.18), (.47, 0), (.45, .18), (.36, .38)]
    kit.add(placed(lathe(barrel_, 22), (0, 0, 1.12), tip=90), one, "gloss", True)
    for y in (-1, 1):
        kit.add(placed(lathe([(.375, -.012), (.375, .012)], 22), (0, y * .385, 1.12), tip=90), "#f0e4c8", line=0)
        for k in range(18):
            a = k * math.pi / 9
            kit.add(ball((math.cos(a) * .385, y * .35, 1.12 + math.sin(a) * .385), .020, 6, 4), GOLD, "metal", True, line=0)


def fence(kit, one, two, rng, lit, w=6.0):
    """A stretch of a simple wooden fence."""
    n = round(w / 1.5)
    for k in range(n + 1):
        x = -w / 2 + k * w / n
        kit.add(placed(box((0, 0, .55), (.10, .09, 1.1)), (x, 0, 0), roll=rng.uniform(-3, 3)), rgb(one) * np.array([*(rng.uniform(.88, 1.08),) * 3, 1]))
    for k in range(n):
        for z in (.42, .82):
            x = -w / 2 + (k + .5) * w / n
            kit.add(placed(box((0, 0, 0), (w / n + .10, .035, .11)), (x, -.06, z + rng.uniform(-.03, .03)), roll=rng.uniform(-2.5, 2.5)), rgb(one) * np.array([*(rng.uniform(.90, 1.12),) * 3, 1]))


def stone_wall(kit, one, two, rng, lit, w=6.0):
    """A low wall of loose stones, as between fields."""
    for row in range(4):
        x = -w / 2 + rng.uniform(0, .2)
        while x < w / 2:
            a, h = rng.uniform(.28, .56), .21
            kit.add(placed(box((0, 0, 0), (a - .02, .46 - .05 * row, h - .015), .035), (x + a / 2, rng.uniform(-.03, .03), h * (row + .5)), turn=rng.uniform(-4, 4), roll=rng.uniform(-3, 3)), rgb(one) * np.array([*(rng.uniform(.80, 1.14),) * 3, 1]))
            x += a
    for _ in range(7):
        kit.add(ball((rng.uniform(-w / 2, w / 2), rng.uniform(-.1, .1), .84), (rng.uniform(.12, .3), .16, .05), 9, 5), two, "matte", True, line=0)


def windmill(kit, one, two, rng, lit):
    kit.add(lathe([(2.1, 0), (2.0, .5), (1.55, 5.2), (1.62, 5.4), (1.30, 5.9), (.75, 6.7), (.05, 7.1)], 12), one)
    kit.add(lathe([(1.66, 5.25), (1.70, 5.4), (1.38, 5.95), (.80, 6.75), (.04, 7.15)], 12), two)
    buildings.door(kit, 0, 1.0, 2.1, "#7a4a30", two, rng, -2.0)
    for z, y in ((2.9, -1.80), (4.3, -1.66)):
        part = Kit(0)
        buildings.window(part, "square", 0, 0, .6, .8, one, two, lit, rng, 1)
        kit.join(part, (0, y, z), tip=-6)
    for k in range(4):
        blade = Kit(kit.line)
        blade.add(box((0, 0, 2.3), (.12, .10, 4.4)), two)
        blade.add(plain_box((.42, .02, 2.7), (.78, .02, 3.3)), "#f0e8d4", line=0)
        for j in range(9):
            blade.add(plain_box((.42, -.01, 1.15 + .39 * j), (.80, .035, .045)), two, line=0)
        kit.join(blade, (0, -1.95, 5.6), roll=20 + 90 * k)
    kit.add(ball((0, -2.02, 5.6), .20, 10, 8), two, "matte", True)


def lighthouse(kit, one, two, rng, lit):
    levels = [(1.75, 0), (1.62, 1.9), (1.49, 3.8), (1.36, 5.7), (1.23, 7.6), (1.12, 9.2)]
    for k in range(5):
        kit.add(lathe([levels[k], levels[k + 1]], 20), one if k % 2 else two, "matte", True)
    kit.add(lathe([(1.15, 9.2), (1.62, 9.35), (1.62, 9.5)], 20), DARK)
    for k in range(16):
        a = k * math.pi / 8
        kit.add(tube([(math.cos(a) * 1.55, math.sin(a) * 1.55, 9.5), (math.cos(a) * 1.55, math.sin(a) * 1.55, 10.2)], .022, 5), DARK, line=0)
    kit.add(lathe([(1.57, 10.18), (1.59, 10.21), (1.57, 10.24)], 20), DARK, line=0)
    kit.add(lathe([(.78, 9.5), (.78, 10.9)], 12), glowing("#ffe6a0", 1 if lit else .55, 1.2), line=0)
    kit.add(lathe([(.95, 10.9), (.80, 11.2), (.10, 11.9), (.03, 12.4)], 14), one, "gloss", True)
    buildings.door(kit, 0, 1.0, 2.1, "#7a4a30", DARK, rng, -1.62)


def cables(kit, one, two, rng, lit, w=8.0):
    """Many thin lines that sag, as they cross old streets. They hang down from z=0."""
    for k in range(5):
        a, b, sag = rng.uniform(-.35, .1), rng.uniform(-.35, .1), rng.uniform(.25, .85)
        x = np.linspace(-w / 2, w / 2, 19)
        t = x / w + .5
        z = a + (b - a) * t - sag * (1 - (2 * t - 1) ** 2)
        kit.add(tube(np.stack([x, rng.uniform(-.25, .25) + .10 * np.sin(t * 6 + k), z], 1), rng.uniform(.008, .016), 4), one if k % 4 else two, line=0)
    x = rng.uniform(-.25, .25) * w  # a knot of them
    for _ in range(5):
        a = np.linspace(0, 6.28, 12)
        r = rng.uniform(.10, .22)
        kit.add(tube(np.stack([x + np.cos(a) * r, rng.uniform(-.06, .06) + 0 * a, -.55 + np.sin(a) * r * .8], 1), .010, 4), one, line=0)


def mine_frame(kit, one, two, rng, lit):
    for x in (-1.25, 1.25):
        kit.add(placed(box((0, 0, 1.35), (.26, .26, 2.7), .02), (x, 0, 0), roll=math.copysign(3.5, x)), one)
        kit.add(placed(box((0, 0, 0), (.16, .18, .85)), (x * .80, 0, 2.25), roll=math.copysign(42, x)), blend(one, two, .4))
    kit.add(box((0, 0, 2.74), (3.1, .30, .30), .02), one)
    for x in (-1.25, 1.25):
        kit.add(box((x, -.17, 2.62), (.10, .04, .22)), DARK, "metal")
