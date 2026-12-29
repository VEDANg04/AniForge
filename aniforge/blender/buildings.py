"""Buildings are raised from a description: storeys, walls, roof, windows and what hangs on them (shared/place.py says which words there are).

The front looks to -y and stands on y=0, the house goes back from there. A street house is built with frames, sills and boards, a house in the distance
only with its body, its roof and its windows.
"""

import math

import numpy as np

from kit import Kit, arc, ball, blend, box, lathe, many_boxes, outline, placed, plain_box, rgb, sheet, tube
from look import STYLE

STOREY = 3.0
GLOW = "#ffcf7a"


def _panes(kit, x, y, z, w, h, colour, lit, curve=None, rows=2, columns=2, frame=None, detail=2, paint="glass"):
    """Glass with its bars. curve: the arc above a rectangle, as (x, z) from left to right."""
    pane = rgb(GLOW, .95) if lit else blend(colour, "#5f7f98", .7)
    if lit:
        pane[3] = 1.0
    if curve is not None:
        shape = np.concatenate([[(x - w / 2, z)], curve + (x, z + h), [(x + w / 2, z)]])
        kit.add(placed(outline(shape, .03), (0, y, 0)), pane, paint, line=0)
        h += float(curve[:, 1].max()) * .85
    else:
        kit.add(plain_box((x, y, z + h / 2), (w, .03, h)), pane, paint, line=0)
    if detail > 1 and frame is not None:
        for k in range(1, columns):
            kit.add(plain_box((x - w / 2 + w * k / columns, y - .03, z + h / 2), (.035, .04, h * .98)), frame, line=0)
        for k in range(1, rows):
            kit.add(plain_box((x, y - .03, z + h * k / rows), (w, .04, .035)), frame, line=0)


def _border(kit, curve, x, y, z, h, wide, deep, colour):
    """A frame that follows an arched opening."""
    path = np.concatenate([[(curve[0][0], -h)], curve, [(curve[-1][0], -h)]])
    middle = path[:, 0].mean()
    way = np.gradient(path, axis=0)
    out = np.stack([-way[:, 1], way[:, 0]], 1)
    out /= np.maximum(np.linalg.norm(out, axis=1), 1e-9)[:, None]
    out[[0, -1]] = (-1, 0), (1, 0)
    outer = path + out * wide
    n = len(path)
    points = np.concatenate([np.stack([a[:, 0] + x, np.full(n, y + b), a[:, 1] + z + h], 1) for a, b in ((path, -deep), (outer, -deep), (path, 0), (outer, 0))])
    faces = [f for i in range(n - 1) for f in ((i, i + 1, n + i + 1, n + i), (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i), (2 * n + i, 2 * n + i + 1, i + 1, i))]
    kit.add((points, faces), colour)
    return middle


def window(kit, kind, x, z, w, h, colour, trim, lit, rng, detail=2, y=0.0):
    """One window on a wall that looks to -y. x, z: the middle of its sill."""
    frame, line = rgb(trim), None if detail > 1 else 0
    if kind == "none":
        return
    if detail == 0:
        _panes(kit, x, y - .02, z, w * .8, h, colour, lit, detail=0)
        return
    if kind in ("arch", "bows", "pointed", "round"):
        if kind == "round":
            angle = np.linspace(0, 2 * np.pi, 21)[:-1]
            ring = np.stack([np.cos(angle), np.sin(angle)], 1) * w * .5
            kit.add(placed(outline(ring * 1.22, .10), (x, y, z + h / 2)), frame, line=line)
            pane = rgb(GLOW) if lit else blend(colour, "#5f7f98", .7)
            pane[3] = float(lit)
            kit.add(placed(outline(ring, .06), (x, y - .05, z + h / 2)), pane, "glass", line=0)
            for turn in (0, 90):
                kit.add(placed(plain_box((0, 0, 0), (w, .04, .04)), (x, y - .09, z + h / 2), roll=turn), frame, line=0)
            return
        rise = min(w * (.5 if kind != "pointed" else .75), h * .42)
        curve = arc(w, rise, kind if kind != "arch" else "round")
        _panes(kit, x, y - .01, z, w, h - rise, colour, lit, curve, 3, 2, frame, detail)
        _border(kit, curve, x, y, z, h - rise, .09, .09, frame)
    else:
        pane = {"strip": (2, 4), "grid": (1, 1), "tall": (4, 2), "paper": (4, 4), "slit": (1, 1)}.get(kind, (2, 2))
        w = {"slit": .22, "strip": w * 1.25, "tall": w * .8}.get(kind, w)
        if kind == "paper":
            _panes(kit, x, y - .01, z, w, h, colour, True if lit else False, rows=pane[0], columns=pane[1], frame=frame, detail=detail)
            if not lit:
                kit.parts[-1 - (pane[0] + pane[1] - 2 if detail > 1 else 0)] = (*kit.parts[-1 - (pane[0] + pane[1] - 2 if detail > 1 else 0)][:4], np.broadcast_to(rgb("#efe6d0"), kit.parts[-1 - (pane[0] + pane[1] - 2 if detail > 1 else 0)][4].shape).copy(), "matte", False, 0)
        else:
            _panes(kit, x, y - .01, z, w, h, colour, lit, rows=pane[0], columns=pane[1], frame=frame, detail=detail)
        if kind != "slit":
            for side in (-1, 1):
                kit.add(box((x + side * (w / 2 + .04), y - .03, z + h / 2), (.08, .10, h + .14)), frame, line=line)
            kit.add(box((x, y - .035, z + h + .04), (w + .20, .11, .09)), frame, line=line)
        if kind == "shutters" and detail:
            leaf = blend(trim, colour, .25)
            for side in (-1, 1):
                kit.add(box((x + side * (w / 2 + .10 + w * .24), y - .04, z + h / 2), (w * .48, .05, h)), leaf, line=line)
                if detail > 1:
                    for k in range(5):
                        kit.add(plain_box((x + side * (w / 2 + .10 + w * .24), y - .07, z + h * (.14 + .18 * k)), (w * .40, .02, .035)), leaf * .74, line=0)
    kit.add(box((x, y - .07, z - .04), (w + .26, .17, .08)), frame, line=line)


def door(kit, x, w, h, colour, trim, rng, y=0.0, kind="square", lit=False, detail=2):
    """A wooden door with its frame and a step."""
    frame = rgb(trim)
    if kind in ("arch", "bows", "pointed"):
        rise = min(w * .5, h * .3)
        curve = arc(w, rise, kind if kind != "arch" else "round")
        shape = np.concatenate([[(-w / 2, 0)], curve + (0, h - rise), [(w / 2, 0)]])
        kit.add(placed(outline(shape, .06), (x, y - .01, 0)), colour, "matte")
        _border(kit, curve, x, y, 0, h - rise, .12, .14, frame)
    else:
        kit.add(box((x, y - .02, h / 2), (w, .06, h)), colour)
        for side in (-1, 1):
            kit.add(box((x + side * (w / 2 + .05), y - .04, h / 2 + .03), (.11, .12, h + .06)), frame)
        kit.add(box((x, y - .045, h + .06), (w + .24, .13, .12)), frame)
        if detail > 1:
            for side in (-1, 1):
                for z, high in ((h * .27, h * .36), (h * .72, h * .38)):
                    kit.add(box((x + side * w * .23, y - .055, z), (w * .34, .02, high)), rgb(colour) * .84, line=0)
    kit.add(ball((x + w * .36, y - .08, h * .47), .035, 8, 6), "#d8b45a", "metal", True, line=0)
    kit.add(box((x, y - .22, .05), (w + .4, .44, .12)), blend(trim, "#8a857c", .6))


def texture(kit, kind, x0, x1, z0, z1, y, colour, rng, detail=2, much=1.0):
    """What a wall is made of, drawn as a painter does it: a few bricks here, a crack there, and boards as they are."""
    w, h = x1 - x0, z1 - z0
    if detail < 2 or w < .3 or h < .3:
        return
    base = rgb(colour)

    def tone(low, high):
        return base * np.array([*(rng.uniform(low, high),) * 3, 1])
    if kind == "wood":
        n = max(1, round(h / .19))
        for k in range(n):
            kit.add(box(((x0 + x1) / 2, y - .012, z0 + h * (k + .5) / n), (w, .024, h / n - .012), .004), tone(.84, 1.10), line=0)
    elif kind == "metal":
        n = max(1, round(w / .22))
        kit.add(many_boxes([(x0 + w * (k + .5) / n, y - .015, (z0 + z1) / 2) for k in range(n)], (w / n * .5, .03, h)), base * (1.10, 1.10, 1.12, 1), "metal", line=0)
    elif kind in ("brick", "tiles"):
        a, b = (.24, .085) if kind == "brick" else (.30, .30)
        spots = []
        for _ in range(max(1, int(w * h * .30 * much))):  # small groups of bricks, in their rows
            u, v = rng.uniform(x0, x1), rng.uniform(z0, z1)
            for k in range(rng.integers(3, 9)):
                row = int((v - z0) / b) + rng.integers(-2, 3)
                x = x0 + (int((u - x0) / a) + rng.integers(-3, 4) + .5 * (row % 2) + .5) * a
                z = z0 + (row + .5) * b
                if x0 + a / 2 < x < x1 - a / 2 and z0 + b / 2 < z < z1 - b / 2:
                    spots.append((x, y - .006, z))
        for share in np.array_split(np.array(spots), 3) if len(spots) > 3 else []:
            kit.add(many_boxes(share, (a - .014, .014, b - .014)), tone(.76, 1.16), line=0)
    elif kind in ("stone", "rock"):
        for _ in range(max(2, int(w * h * .55 * much))):
            a, b = rng.uniform(.25, .62), rng.uniform(.18, .36)
            x, z = rng.uniform(x0 + a / 2, max(x0 + a / 2 + .01, x1 - a / 2)), rng.uniform(z0 + b / 2, max(z0 + b / 2 + .01, z1 - b / 2))
            kit.add(box((x, y - .008, z), (a, .03, b), .012), tone(.80, 1.14), line=0)
    elif kind == "concrete":
        for z in np.arange(z0 + 1.5, z1, 1.5):
            kit.add(plain_box(((x0 + x1) / 2, y - .003, z), (w, .006, .02)), base * (.66, .66, .70, 1), line=0)
        for x in np.arange(x0 + 2.4, x1 - .4, 2.4):
            kit.add(plain_box((x, y - .003, (z0 + z1) / 2), (.02, .006, h)), base * (.66, .66, .70, 1), line=0)
    elif kind in ("plaster", "mud"):
        for _ in range(int(w * h * .07 * much)):  # patches where the paint has come off
            a, n = rng.uniform(.16, .5), 9
            angle = np.linspace(0, 2 * np.pi, n, endpoint=False)
            r = a * rng.uniform(.55, 1.05, n)
            x, z = rng.uniform(x0 + a, max(x0 + a + .01, x1 - a)), rng.uniform(z0 + a * .7, max(z0 + a * .7 + .01, z1 - a * .7))
            kit.add(placed(outline(np.stack([np.cos(angle) * r, np.sin(angle) * r * .62], 1), .008), (x, y - .004, z)), tone(.84, .92) if rng.random() < .6 else tone(1.05, 1.12), line=0)


# --- roofs ---

def _slope(u, bow):
    """The height along a slope, 0 at the eaves and 1 at the ridge. bow: how much it swings."""
    return u * (1 - bow) + bow * u ** 2.2


def _swept(kit, w, d, y, z, rise, colour, over=.55, lift=0.0, bow=0.0, hip=1.0, rows=9, detail=2):
    """A roof with rows of tiles. hip: the share of the width that the ridge keeps, 1 for two slopes. lift: how much the corners swing up."""
    hw, hd, base = w / 2 + over, d / 2 + over, rgb(colour)
    columns = max(5, min(27, int(w / .55) | 1)) if detail else 5
    rows = rows if detail else 3
    across = np.linspace(-1, 1, columns)
    for side in (-1, 1):
        grid = []
        for r in range(rows + 1):
            u = r / rows
            x = across * hw * (1 - (1 - hip) * u)
            up = lift * np.abs(across) ** 4 * (1 - u) ** 2
            grid.append(np.stack([x, np.full(columns, y + side * hd * (1 - u)), z + rise * _slope(u, bow) + up], 1))
        grid = np.array(grid)
        for r in range(rows):  # every row of tiles lies a little above the one below
            low, high = grid[r], grid[r + 1]
            step = np.array([0, 0, .055 if detail > 1 else .03])
            points = np.concatenate([low + step, high, low - step * .4])
            faces = [(k, k + 1, columns + k + 1, columns + k) if side < 0 else (k + 1, k, columns + k, columns + k + 1) for k in range(columns - 1)]
            faces += [(2 * columns + k, 2 * columns + k + 1, k + 1, k) if side < 0 else (2 * columns + k + 1, 2 * columns + k, k, k + 1) for k in range(columns - 1)]
            tones = [(.93 if (k + r) % 2 else 1.04) for k in range(columns - 1)] + [.62] * (columns - 1)
            kit.add((points, faces, tones), base * (.97 if r % 2 else 1.03), line=0)
        under = np.concatenate([grid[0] - (0, 0, .12), grid[-1] - (0, 0, .14)])
        kit.add((under, [(k + 1, k, columns + k, columns + k + 1) if side < 0 else (k, k + 1, columns + k + 1, columns + k) for k in range(columns - 1)]), base * (.50, .50, .56, 1), line=0)
    if hip < 1:
        for side in (-1, 1):  # the short slopes
            grid = []
            for r in range(rows + 1):
                u = r / rows
                yy = np.linspace(-1, 1, 7) * hd * (1 - u)
                up = lift * np.abs(np.linspace(-1, 1, 7)) ** 4 * (1 - u) ** 2
                grid.append(np.stack([np.full(7, side * hw * (1 - (1 - hip) * u)), y + yy, z + rise * _slope(u, bow) + up + .02], 1))
            for r in range(rows):
                points = np.concatenate([grid[r] + (0, 0, .05), grid[r + 1]])
                kit.add((points, [(k, k + 1, 7 + k + 1, 7 + k) if side > 0 else (k + 1, k, 7 + k, 7 + k + 1) for k in range(6)]), base * (.90 if r % 2 else .98), line=0)
    kit.add(tube([(-hw * hip - .02, y, z + rise + .03), (hw * hip + .02, y, z + rise + .03)], .10 if detail else .08, 8), base * (.80, .80, .84, 1), "matte", True)


def dome(kit, x, y, z, r, colour, trim, onion=False, detail=2, ribs=12):
    """A dome on its drum, with ribs and a golden point."""
    base = rgb(colour)
    kit.add(lathe([(r * 1.04, z), (r * 1.04, z + r * .16), (r * 1.12, z + r * .18), (r * 1.12, z + r * .25), (r * .98, z + r * .27)], 20 if detail else 12, (x, y, 0)), trim, line=None if detail > 1 else 0)
    if onion:
        profile = [(.92, 0), (1.10, .20), (1.16, .42), (1.05, .72), (.76, 1.02), (.42, 1.26), (.17, 1.48), (.05, 1.72)]
    else:
        profile = [(1, 0), (1.02, .16), (.97, .40), (.84, .64), (.62, .84), (.33, .97), (.06, 1.03)]
    kit.add(lathe([(a * r, z + r * .26 + b * r) for a, b in profile], 22 if detail else 12, (x, y, 0)), base, "matte", True, line=None if detail > 1 else 0)
    if detail > 1:
        for k in range(ribs):
            a = 2 * math.pi * k / ribs
            kit.add(tube([(x + math.cos(a) * p * r * 1.005, y + math.sin(a) * p * r * 1.005, z + r * .26 + q * r) for p, q in profile], .018 * r + .006, 5), base * (.80, .78, .82, 1), line=0)
    top = z + r * (.26 + profile[-1][1])
    kit.add(lathe([(r * .10, top - .02), (r * .05, top + r * .10), (r * .09, top + r * .16), (r * .03, top + r * .24), (.004, top + r * .46)], 8, (x, y, 0)), "#e0b850", "metal", True, line=0)


def _roof(kit, plan, w, d, z, rng, detail, lit):
    """The roof on the body of the house. Returns the height of its top."""
    kind, colour, trim, y = plan["roof"], plan["roof_colour"], plan["trim"], d / 2
    base = rgb(colour)
    if kind in ("gable", "hip", "tin", "thatch", "curved"):
        rise = {"gable": .42, "hip": .34, "tin": .20, "thatch": .62, "curved": .46}[kind] * d * .75
        rise = min(rise, 3.4)
        rows = {"thatch": 5, "tin": 4}.get(kind, max(5, min(12, int(d * 1.1))))
        _swept(kit, w, d, y, z, rise, colour, over={"thatch": .7, "curved": .75}.get(kind, .5), lift=.42 if kind == "curved" else 0, bow=.55 if kind == "curved" else -.15 if kind == "thatch" else 0, hip={"hip": .45, "curved": .72, "thatch": .75}.get(kind, 1.0), rows=rows, detail=detail)
        if kind in ("gable", "tin"):  # the walls below the ridge
            for side in (-1, 1):
                shape = np.array([(-d / 2, 0), (d / 2, 0), (0, rise)])
                kit.add(placed(outline(shape, .12), (side * (w / 2 - .06), y, z), turn=90), plan["colour"], line=0)
        if kind == "curved" and detail:
            for side in (-1, 1):
                kit.add(box((side * w * .36, y, z + rise + .12), (.16, .22, .34)), base * .8)
        return z + rise
    if kind == "pagoda":
        top, width = z, w
        for k in range(3):
            _swept(kit, width, width * .8 if k else d, y, top, .9, colour, over=.8 - .1 * k, lift=.38, bow=.6, hip=.45, rows=5, detail=detail)
            top += .62
            width *= .72
            kit.add(box((0, y, top + .8), (width * .9, width * .72, 1.7)), plan["colour"], line=0 if detail < 2 else None)
            if detail:
                for x in (-.25, .25):
                    window(kit, plan["windows"] if plan["windows"] != "none" else "square", x * width, top + .5, .5, .7, colour, trim, lit, rng, 1, y - width * .36)
            top += 1.6
        _swept(kit, width, width * .8, y, top, 1.2, colour, over=.8, lift=.38, bow=.6, hip=.12, rows=5, detail=detail)
        kit.add(lathe([(.10, top + 1.1), (.16, top + 1.3), (.06, top + 1.6), (.10, top + 1.9), (.01, top + 2.7)], 8, (0, y, 0)), "#d8b050", "metal", True, line=0)
        return top + 2.6
    cornice = .22
    kit.add(box((0, y, z + cornice / 2), (w + .3, d + .3, cornice)), trim, line=None if detail > 1 else 0)
    z += cornice
    if kind == "spire":
        kit.add(lathe([(.46 * min(w, d), z), (.36 * min(w, d), z + .5 * w), (.20 * min(w, d), z + 1.2 * w), (.01, z + 2.1 * w)], 4, (0, y, 0), square=True), colour, line=None if detail > 1 else 0)
        return z + 2.1 * w
    if kind in ("dome", "onion"):
        r = min(w, d) * .36
        kit.add(box((0, y, z + .25), (r * 2.5, r * 2.5, .5)), plan["colour"], line=None if detail > 1 else 0)
        dome(kit, 0, y, z + .5, r, colour, trim, kind == "onion", detail)
        return z + .5 + r * 1.6
    if kind in ("parapet", "battlements"):
        high = .75 if kind == "parapet" else .95
        for at, size in (((0, .10, z + high / 2), (w + .1, .20, high)), ((0, d - .10, z + high / 2), (w + .1, .20, high)), ((-w / 2 + .10, y, z + high / 2), (.20, d - .3, high)), ((w / 2 - .10, y, z + high / 2), (.20, d - .3, high))):
            kit.add(box(at, size), plan["colour"], line=None if detail > 1 else 0)
        if kind == "parapet":
            kit.add(box((0, .08, z + high + .05), (w + .26, .34, .10)), trim, line=None if detail > 1 else 0)
        else:
            n = max(3, int(w / 1.05))
            for k in range(n):
                kit.add(box(((k + .5) * w / n - w / 2, .10, z + high + .28), (w / n * .56, .24, .56)), plan["colour"], line=None if detail > 1 else 0)
        return z + high
    return z


# --- what hangs on a house ---

def _awning(kit, x, y, z, w, deep, one, two, detail=2):
    n = max(4, int(w / .30))
    for k in range(n):
        a, b = -w / 2 + w * k / n, -w / 2 + w * (k + 1) / n
        colour = one if k % 2 else two
        points = [(x + a, y, z), (x + b, y, z), (x + b, y - deep, z - .38), (x + a, y - deep, z - .38), (x + a, y - deep, z - .54), (x + (a + b) / 2, y - deep, z - .62), (x + b, y - deep, z - .54)]
        kit.add((np.array(points), [(3, 2, 1, 0), (0, 1, 2, 3), (4, 5, 6, 2, 3), (3, 2, 6, 5, 4)]), colour, "matte", line=0)
    for side in (-1, 1):
        kit.add(tube([(x + side * w * .48, y - .02, z - .7), (x + side * w * .48, y - deep, z - .42)], .018, 5), "#565b63", "metal", True, line=0)


def _balcony(kit, x, y, z, w, deep, plan, detail=2):
    trim = plan["trim"]
    kit.add(box((x, y - deep / 2, z - .07), (w, deep, .14)), trim)
    for side in (-1, 1):
        kit.add(box((x + side * w * .36, y - deep * .35, z - .26), (.12, deep * .6, .26)), blend(trim, plan["colour"], .4))
    rail = blend(trim, "#2c2f36", .45)
    kit.add(box((x, y - deep + .04, z + .92), (w, .06, .06)), rail)
    for side in (-1, 1):
        kit.add(box((x + side * (w / 2 - .03), y - deep / 2, z + .92), (.06, deep, .06)), rail)
    bars = [(x - w / 2 + .05 + k * (w - .1) / max(1, int(w / .16)), y - deep + .04, z + .46) for k in range(int(w / .16) + 1)] if detail > 1 else [(x + s * w * .48, y - deep + .04, z + .46) for s in (-1, 0, 1)]
    kit.add(many_boxes(bars, (.025, .025, .9)), rail, line=0)


def _bay(kit, x, y, z, plan, lit, rng, detail=2):
    """A jharokha: a small covered balcony with bowed arches and a curved roof."""
    w, deep, colour, trim = 1.7, .62, plan["colour"], plan["trim"]
    kit.add(box((x, y - deep / 2, z - .10), (w + .2, deep + .1, .16)), trim)
    for k in range(3):
        kit.add(box((x, y - deep * (.42 - .12 * k), z - .26 - .16 * k), (w * (.80 - .2 * k), deep * (.75 - .2 * k), .16)), blend(trim, colour, .4))
    kit.add(box((x, y - deep / 2, z + .36), (w, deep, .72)), colour)
    if detail > 1:
        for k in range(5):  # a carved screen
            kit.add(plain_box((x + (k - 2) * w * .19, y - deep - .012, z + .36), (w * .13, .02, .5)), blend(colour, trim, .8), line=0)
    for side in (-1, 0, 1):
        kit.add(box((x + side * (w / 2 - .06), y - deep + .06, z + 1.25), (.10, .10, 1.1)), trim)
    kit.add(plain_box((x, y - .03, z + 1.25), (w - .1, .02, 1.1)), rgb(GLOW) * (1, 1, 1, 0) + (0, 0, 0, 1) if lit else blend(colour, "#2a2230", .75), line=0)
    for side in (-.5, .5):
        curve = arc(w * .42, .30, "bows")
        shape = np.concatenate([[(-w * .24, 0)], curve + (0, 0), [(w * .24, 0), (w * .24, .38), (-w * .24, .38)]])
        kit.add(placed(outline(shape, .06), (x + side * (w - .12) * .5, y - deep + .06, z + 1.44)), colour, line=0)
    kit.add(box((x, y - deep / 2, z + 1.86), (w + .4, deep + .3, .10)), trim)
    rows = []
    for v in np.linspace(0, 1, 6):
        across = np.linspace(-1, 1, 9)
        rows.append(np.stack([x + across * (w / 2 + .12) * (1 - .55 * v ** 2), np.full(9, y - deep - .10 + (deep + .10) * v), z + 1.90 + .52 * np.sin(v * 1.5) * (1 - .35 * across ** 2)], 1))
    kit.add(sheet(rows), plan["roof_colour"], "matte", True, line=0)
    for side in (-.55, 0, .55):
        kit.add(lathe([(.05, 0), (.07, .06), (.02, .12), (.002, .28)], 7, (x + side * w * .6, y - deep * .35, z + 2.28)), "#e0b850", "metal", True, line=0)


def _arcade(kit, w, y, high, deep, plan, detail=2, kind="round"):
    """Arches along the ground floor."""
    n = max(1, round(w / 2.6))
    step = w / n
    kit.add(box((0, y - deep / 2, high + .28), (w, deep, .30)), plan["trim"])
    for k in range(n + 1):
        x = -w / 2 + k * step
        x = max(-w / 2 + .17, min(w / 2 - .17, x))
        kit.add(box((x, y - deep + .17, high * .33), (.30, .30, high * .66)), plan["colour"])
        kit.add(box((x, y - deep + .17, .10), (.42, .42, .20)), plan["trim"])
        kit.add(box((x, y - deep + .17, high * .66), (.40, .40, .12)), plan["trim"])
    for k in range(n):
        x, span = -w / 2 + (k + .5) * step, step - .34
        curve = arc(span, high * .30, kind)
        shape = np.concatenate([[(-step / 2, 0)], curve, [(step / 2, 0), (step / 2, high * .36), (-step / 2, high * .36)]])
        kit.add(placed(outline(shape, .26), (x, y - deep + .17, high * .72)), plan["colour"], line=0)


def _shop(kit, w, plan, lit, rng, detail=2):
    """An open front with a counter and goods inside."""
    high = 2.5
    inside = rgb("#ffdca0") if lit else blend(plan["colour"], "#3a2c28", .6)
    inside[3] = .85 if lit else 0
    kit.add(plain_box((0, -.02, high / 2 + .1), (w * .84, .03, high)), inside, line=0)
    for side in (-1, 1):
        kit.add(box((side * w * .43, -.05, high / 2 + .1), (.16, .16, high + .1)), plan["trim"])
    kit.add(box((0, -.05, high + .18), (w * .90, .18, .20)), plan["trim"])
    kit.add(box((0, -.28, .42), (w * .74, .46, .84)), blend(plan["trim"], "#8a6238", .5))
    if detail:
        goods = ["#d8452c", "#e8b030", "#5a8f3c", "#e87a28", "#f0e0b8", "#7a4a8a"]
        for k in range(int(w * 2.6)):
            x = rng.uniform(-w * .33, w * .33)
            kit.add(ball((x, -.28 + rng.uniform(-.13, .13), .90), rng.uniform(.06, .11), 8, 6), goods[rng.integers(6)], "matte", True, line=0)
        for z in (1.25, 1.75, 2.2):
            kit.add(plain_box((0, -.10, z), (w * .74, .12, .03)), blend(plan["trim"], "#8a6238", .5), line=0)
            for k in range(int(w * 3)):
                a, b = rng.uniform(.08, .2), rng.uniform(.10, .28)
                kit.add(plain_box((-w * .34 + w * .68 * (k + .5) / int(w * 3), -.10, z + b / 2), (a, .10, b)), rgb(goods[rng.integers(6)]) * .8, line=0)


def glyphs(kit, x, y, z, w, h, colour, rng, upright=False):
    """Strokes that look like writing from far away, but say nothing."""
    n = max(2, int((h if upright else w) / ((w if upright else h) * .92)))
    for k in range(n):
        cx, cz = (x, z + h * (.5 - (k + .5) / n)) if upright else (x + w * ((k + .5) / n - .5), z)
        s = (w if upright else h) * .30
        for _ in range(4):
            a, b = rng.uniform(-s, s), rng.uniform(-s, s)
            flat = rng.random() < .5
            kit.add(plain_box((cx + a * .4, y, cz + b * .7), (s * rng.uniform(1.0, 1.9), .012, s * .26) if flat else (s * .26, .012, s * rng.uniform(1.0, 1.9))), colour, line=0)


def _sign(kit, x, y, z, w, h, colour, second, lit, rng, upright=False):
    board = rgb(colour)
    board[3] = .9 if lit else 0
    kit.add(box((x, y - .10, z), (w, .14, h)), board)
    letters = rgb(second)
    letters[3] = 1.0 if lit else 0
    glyphs(kit, x, y - .18, z, w * .88, h * .88, letters, rng, upright)


def _extras(kit, plan, w, d, high, floors, rng, detail, lit):
    extras, colour, trim = set(plan["extras"]), plan["colour"], plan["trim"]
    bright = ["#c8382c", "#e8a828", "#2f7a8a", "#4a8a4a", "#d86a2c"]
    one = bright[rng.integers(5)]
    top = STOREY + .1
    if "shop" in extras:
        _shop(kit, min(w, 6.5) * .92, plan, lit > 0, rng, detail)
    if "awning" in extras:
        _awning(kit, 0, -.05, 3.0, min(w * .86, 6.0), 1.05, one, "#f4ead2", detail)
    if "arcade" in extras:
        _arcade(kit, w, 0, 2.9, 1.5, plan, detail, "bows" if plan["windows"] == "bows" else "round")
    if "porch" in extras:
        for side in (-1, 1):
            kit.add(tube([(side * 1.05, -1.3, 0), (side * 1.05, -1.3, 2.45)], .08, 8), trim, "matte", True)
        _swept(kit, 2.5, 1.5, -.72, 2.45, .55, plan["roof_colour"], over=.18, rows=4, detail=detail)
        kit.add(box((0, -.75, .06), (2.6, 1.6, .14)), blend(trim, "#8a857c", .6))
    if "sign" in extras:
        kind = rng.random()
        if kind < .5 or w < 4:
            _sign(kit, w * .5 - .40, -.42, 3.6 + min(1.2, .3 * floors), .52, 1.7, one, "#fff2d0", lit > 0, rng, True)
        else:
            _sign(kit, 0, -.08, 3.25, min(3.4, w * .6), .55, one, "#fff2d0", lit > 0, rng)
    for k in range(1, floors):
        z = k * STOREY + .1
        if "balcony" in extras and (k + rng.integers(2)) % 2 == 0 or "balcony" in extras and floors == 2:
            _balcony(kit, 0, 0, z + .05, min(w * .55, 3.4), .95, plan, detail)
        if "bay" in extras and k == 1:
            for x in ((0,) if w < 7 else (-w * .28, w * .28)):
                _bay(kit, x, 0, z + .55, plan, lit > .3, rng, detail)
    if "aircon" in extras:
        for _ in range(1 + floors // 2):
            x, z = rng.choice([-1, 1]) * w * rng.uniform(.28, .42), rng.uniform(2.6, max(2.7, high - .8))
            kit.add(box((x, -.20, z), (.80, .36, .56)), "#d4d6d2")
            kit.add(placed(lathe([(.20, 0), (.20, .02)], 14), (x - .12, -.39, z), tip=90), "#4a5058", line=0)
            kit.add(tube([(x + .3, -.1, z - .28), (x + .34, -.03, z - .9), (x + .34, -.03, max(.2, z - 2.4))], .022, 5), "#e8e6de", "matte", True, line=0)
    if "pipes" in extras:
        for x in (-w * .47, w * .46):
            kit.add(tube([(x, -.07, 0), (x, -.07, high)], .05, 7), blend(trim, "#6a6f74", .5), "metal", True, line=0)
            for z in np.arange(1.2, high, 1.6):
                kit.add(box((x, -.07, z), (.15, .12, .05)), blend(trim, "#4a4f54", .6), line=0)
    if "cables" in extras:
        for _ in range(3):
            a, z = rng.uniform(-.5, .5) * w, rng.uniform(2.9, high)
            t = np.linspace(0, 1, 9)
            kit.add(tube(np.stack([a + (rng.uniform(-.5, .5) * w - a) * t, np.full(9, -.06), z - .5 * np.sin(np.pi * t)], 1), .012, 4), "#23262b", line=0)
    if "tank" in extras:
        kit.add(lathe([(.52, 0), (.52, .95), (.44, 1.05), (.18, 1.12), (.18, 1.2)], 14, (w * .24, d * .45, high + .55)), "#2c3138", "gloss", True)
        kit.add(box((w * .24, d * .45, high + .28), (1.2, 1.2, .55)), blend(colour, "#8a857c", .5))
    if "antenna" in extras:
        x = -w * .26
        kit.add(tube([(x, d * .4, high), (x, d * .4, high + 2.2)], .02, 5), "#3a3f46", "metal", True, line=0)
        for k in range(5):
            kit.add(tube([(x - .42 + .05 * k, d * .4, high + 1.4 + .16 * k), (x + .42 - .05 * k, d * .4, high + 1.4 + .16 * k)], .012, 4), "#3a3f46", "metal", True, line=0)
    if "chimney" in extras:
        x = w * .27
        kit.add(box((x, d * .45, high + 1.1), (.62, .62, 2.2)), "#9a5a44")
        kit.add(box((x, d * .45, high + 2.25), (.78, .78, .16)), "#7a4636")
    if "flags" in extras:
        for x in (-w * .4, w * .4):
            kit.add(tube([(x, .2, high), (x, .2, high + 2.0)], .025, 6), "#8a6a3a", "metal", True, line=0)
            wave = np.linspace(0, 1, 7)
            kit.add(sheet([np.stack([x + .9 * wave, .2 + .07 * np.sin(wave * 6), np.full(7, high + 1.95) - .10 * wave], 1), np.stack([x + .75 * wave, .2 + .07 * np.sin(wave * 6 + .5), np.full(7, high + 1.35) - .02 * wave], 1)]), one, "matte", True, line=0)
    if "towers" in extras:
        r = min(.9, w * .10)
        for side in (-1, 1):
            x = side * (w / 2 - r * .5)
            kit.add(lathe([(r * 1.1, 0), (r, .4), (r, high + .6), (r * 1.2, high + .7), (r * 1.2, high + .85)], 8 if detail else 6, (x, r * .5, 0)), colour, line=None if detail > 1 else 0)
            for a in range(6 if detail else 0):
                kit.add(tube([(x + math.cos(a * 1.047) * r * .9, r * .5 + math.sin(a * 1.047) * r * .9, high + .85), (x + math.cos(a * 1.047) * r * .9, r * .5 + math.sin(a * 1.047) * r * .9, high + 1.75)], .05, 6), trim, "matte", True, line=0)
            dome(kit, x, r * .5, high + (1.75 if detail else .85), r * .95, plan["roof_colour"], trim, False, min(detail, 1))
    if "stairs" in extras:
        for k in range(12):
            kit.add(box((w / 2 + .55, .3 + k * .28, .12 + k * .24), (1.0, .30, .10)), blend(trim, "#8a857c", .5), line=0 if detail < 2 else None)
        kit.add(tube([(w / 2 + 1.04, .3, 1.0), (w / 2 + 1.04, 3.5, 3.8)], .025, 5), "#3f444b", "metal", True, line=0)
    if "laundry" in extras and floors > 1:
        z = STOREY * 1.75
        kit.add(tube([(-w * .4, -.7, z), (0, -.7, z - .12), (w * .4, -.7, z)], .008, 4), "#3a3f46", line=0)
        for k in range(int(w)):
            x, a, b = -w * .36 + k * .78, rng.uniform(.4, .6), rng.uniform(.5, .8)
            kit.add(box((x, -.7, z - .10 - b / 2), (a, .02, b), .004), bright[rng.integers(5)] if rng.random() < .6 else "#f2efe6", line=0)
    if "ivy" in extras:
        import plants
        green = plants.Green()
        n = int(260 * (w / 6) * (.4 + .6 * (detail > 1)))
        t, side = rng.random(n) ** .7, rng.choice([-1, 1])
        x = side * (w / 2 - np.abs(rng.normal(0, .16, n)) * w * (1.25 - t))
        x = np.clip(x, -w / 2, w / 2)
        spots = np.stack([x, np.full(n, -.05), t * high * .95], 1)
        shade = rng.uniform(.62, 1.1, (n, 1))
        paint = np.concatenate([rgb("#4f7f38")[:3] * shade, np.zeros((n, 1))], 1)
        green.leaves(spots, np.stack([rng.uniform(-.7, .7, n), np.full(n, -.35), np.full(n, -.8)], 1), (0, -1, .4), .20, .09, paint, "heart", .1, (0, -.85, .5), .02, True)
        kit.green = green
    return top


def _glass_front(kit, plan, w, d, high, rng, detail, lit):
    """A modern tower: bands of glass between thin floors."""
    glass = blend(plan["colour"], "#6fa0c0", .55)
    kit.add(plain_box((0, d / 2, high / 2), (w, d, high)), glass, "glass", line=0)
    floors, bays = max(1, int(high / STOREY)), max(2, int(w / 1.6))
    for k in range(floors + 1):
        kit.add(plain_box((0, d / 2, min(high, k * STOREY + .15)), (w + .10, d + .10, .26 if detail else .5)), plan["trim"], line=0)
    if detail:
        kit.add(many_boxes([(-w / 2 + w * k / bays, -.03, high / 2) for k in range(bays + 1)], (.07, .08, high)), plan["trim"], line=0)
        deep = max(2, int(d / 1.6))
        kit.add(many_boxes([(side * (w / 2 + .03), d * k / deep, high / 2) for side in (-1, 1) for k in range(deep + 1)], (.08, .07, high)), plan["trim"], line=0)
    _lights(kit, w, d, high, bays, lit, rng, .9, 2.0)


def _lights(kit, w, d, high, bays, lit, rng, wide, tall):
    """The windows of a house in which somebody is at home."""
    if lit <= 0:
        return
    floors, on, deep = max(1, int(high / STOREY)), [], max(1, int(d / 2.2))
    for k in range(floors):
        z = k * STOREY + STOREY * .5
        on += [((b + .5) * w / bays - w / 2, -.03, z, 0) for b in range(bays) if rng.random() < lit]
        on += [(side * (w / 2 + .03), (b + .5) * d / deep, z, 1) for side in (-1, 1) for b in range(deep) if rng.random() < lit]
    for along in (0, 1):
        spots = [spot[:3] for spot in on if spot[3] == along]
        if spots:
            for share, tone in ((spots[::2], GLOW), (spots[1::2], "#ffe2b0")):
                if share:
                    paint = rgb(tone, rng.uniform(.8, 1.0))
                    paint[3] = 1.0
                    kit.add(many_boxes(share, (min(wide, w / bays * .62), .04, tall * .7) if not along else (.04, min(wide, d / deep * .62), tall * .7)), paint, line=0)


def _distant(kit, plan, w, d, floors, lit, rng):
    """Break up a skyline with vertical washes and short runs of windows on each visible wall."""
    high = floors * STOREY + .1
    glass = plan["windows"] == "grid" or plan["walls"] == "glass"
    wall = blend(plan["colour"], "#657ca4", .52 if glass else .18)
    body = plain_box((0, d / 2, high / 2), (w, d, high))
    # Air collects between the buildings. Leave the cornices in the clear.
    colours = np.tile(wall, (8, 1))
    colours[:4] = blend(wall, "#9b9bb5", .55)
    kit.add(body, colours, shade=[.82] * 4 + [1.18] * 4)
    if plan["windows"] == "none":
        return
    for span, at, turn in ((w, (0, 0, 0), 0), (d, (w / 2, d / 2, 0), 90), (d, (-w / 2, d / 2, 0), -90)):
        side = Kit()
        edge = rng.choice([-1, 1])
        side.add(plain_box((edge * span * .32, -.018, high / 2), (span * .23, .04, high)),
                 blend(wall, plan["trim"], .65))
        width = span * rng.uniform(.62, .82)
        middle = -edge * span * .06
        height = 1.68 if glass else rng.uniform(.84, 1.28)
        bays = max(2, round(width / rng.uniform(1.4, 2.3)))
        step = width / bays
        for k in range(floors):
            if floors > 2 and rng.random() < .12:
                continue
            z = (k + .53) * STOREY
            tint = blend(wall, "#212843", rng.uniform(.36, .68))
            side.add(plain_box((middle, -.055, z), (width, .04, height)), tint)
            first = rng.integers(bays)
            count = rng.integers(1, bays - first + 1)
            x = middle - width / 2 + (first + count / 2) * step
            glint = blend(tint, "#ffdcc0", rng.uniform(.07, .23))
            if rng.random() < lit:
                glint = blend(GLOW, "#ffedd0", rng.random())
                glint[3] = .85
            side.add(plain_box((x, -.09, z), (step * count - .14, .04, height)), glint)
        bars = [(middle - width / 2 + b * step, -.12, high / 2) for b in range(1, bays)]
        side.add(many_boxes(bars, (.12 if glass else .24, .04, high)), wall)
        kit.join(side, at, turn)


def raise_building(plan, seed, detail=2, lit=0.0):
    """One house. detail: 2 for a street, 1 for a few steps away, 0 for the distance. lit: the share of windows in which light burns."""
    rng, kit = np.random.default_rng(seed), Kit(.0045 if detail > 1 else 0)
    w = plan["width"] * rng.uniform(.90, 1.10)
    floors = max(1, round(plan["storeys"] + (rng.integers(-1, 2) if plan["storeys"] > 2 else 0)))
    d = max(3.0, min(9.0, w * .85))
    high = floors * STOREY + .1
    wall = rgb(plan["colour"]) * np.array([*(rng.uniform(.93, 1.06),) * 3, 1])
    plan = {**plan, "colour": wall}
    kit.size = w, d
    if not detail and STYLE.get("painted"):
        _distant(kit, plan, w, d, floors, lit, rng)
        kit.top = _roof(kit, plan, w, d, high, rng, detail, lit)
        skyline = [e for e in plan["extras"] if e in ("towers", "tank", "chimney", "antenna")]
        if skyline:
            _extras(kit, {**plan, "extras": skyline}, w, d, kit.top, floors, rng, detail, lit)
        return kit
    if plan["windows"] == "grid" or plan["walls"] == "glass":
        _glass_front(kit, plan, w, d, high, rng, detail, lit)
        top = _roof(kit, {**plan, "roof": plan["roof"] if plan["roof"] in ("flat", "parapet", "spire", "dome") else "flat"}, w, d, high, rng, min(detail, 1), lit)
        _extras(kit, {**plan, "extras": [e for e in plan["extras"] if e in ("antenna", "tank", "sign", "flags")]}, w, d, top, floors, rng, detail, lit)
        return kit
    kit.add(box((0, d / 2, high / 2), (w, d, high)), wall, line=None if detail > 1 else 0, shade=None)
    if detail:
        kit.add(box((0, d / 2, .20), (w + .16, d + .16, .42)), blend(plan["trim"], wall, .35), line=None if detail > 1 else 0)
    for k in range(1, floors):
        if detail and (k == 1 or floors < 5):
            kit.add(box((0, d / 2, k * STOREY + .1), (w + .14, d + .14, .13)), plan["trim"], line=None if detail > 1 else 0)
    if plan["walls"] == "wood" and detail:  # posts at the corners
        for x in (-w / 2, 0, w / 2) if w > 6 else (-w / 2, w / 2):
            kit.add(box((x, .0, high / 2), (.18, .14, high)), plan["trim"], line=None if detail > 1 else 0)
    texture(kit, plan["walls"], -w / 2 + .1, w / 2 - .1, .45, high - .05, 0, wall, rng, detail)
    extras, bays = set(plan["extras"]), max(1, round(w / 2.3))
    step, kind = w / bays, plan["windows"]
    front = "door" if kind != "none" or floors < 3 else None
    if detail == 0:
        if kind != "none":
            dark = blend(wall, "#26303f", .62)
            spots = [((b + .5) * step - w / 2, -.02, k * STOREY + 1.6) for k in range(floors) for b in range(bays)] if lit < .95 else []
            if spots:
                kit.add(many_boxes(spots, (min(1.0, step * .42), .04, 1.25)), dark, line=0)
                deep = max(1, int(d / 2.4))
                kit.add(many_boxes([(side * (w / 2 + .01), (b + .5) * d / deep, k * STOREY + 1.6) for side in (-1, 1) for k in range(floors) for b in range(deep)], (.04, .9, 1.25)), dark, line=0)
            _lights(kit, w, d, high, bays, lit, rng, min(1.0, step * .42), 1.6)
    else:
        middle = bays // 2 if bays % 2 else int(rng.integers(bays))
        for k in range(floors):
            for b in range(bays):
                x = (b + .5) * step - w / 2
                if k == 0:
                    if "shop" in extras:
                        continue
                    if b == middle:
                        if front:
                            door(kit, x, 1.05, 2.15, blend(plan["trim"], "#6a452c", .5), plan["trim"], rng, kind=kind if kind in ("arch", "bows", "pointed") else "square", detail=detail)
                        continue
                if "bay" in extras and k == 1 and (w < 7 and abs(x) < 1.4 or w >= 7 and min(abs(x - w * .28), abs(x + w * .28)) < 1.4):
                    continue
                on = rng.random() < lit
                tall = 1.75 if kind in ("arch", "bows", "pointed", "tall") else 1.35
                window(kit, kind, x, k * STOREY + (.95 if tall < 1.5 else .80), min(1.25, step * .52), tall, wall, plan["trim"], on, rng, detail)
        for side in (-1, 1):  # the walls at the sides, simpler
            for k in range(floors):
                for b in range(max(1, int(d / 3.2))):
                    part = Kit(0)
                    window(part, kind, 0, 0, .95, 1.3, wall, plan["trim"], rng.random() < lit, rng, 1)
                    kit.join(part, (side * w / 2, (b + .5) * d / max(1, int(d / 3.2)), k * STOREY + 1.0), turn=90 * side)
    top = _roof(kit, plan, w, d, high, rng, detail, lit > .5)
    if detail:
        _extras(kit, plan, w, d, high + (.22 if plan["roof"] in ("flat", "parapet", "battlements", "dome", "onion", "spire") else .8), floors, rng, detail, lit)
    elif "towers" in extras or "chimney" in extras or "tank" in extras:
        _extras(kit, {**plan, "extras": [e for e in ("towers", "chimney", "tank") if e in extras]}, w, d, high + .22, floors, rng, 0, lit)
    kit.top = top
    return kit
