"""The forms from which places are built: boxes with worn edges, turned bodies, cloth, walls with openings, leaves.

A Kit collects painted forms and turns them into one mesh with few materials, so a furnished room costs no more than a wall. The colour
is stored in the corners. Metres. Everything stands on z=0, its front looks to -y, where the audience is.
"""

import math

import bpy
import numpy as np

from look import linear


def rgb(colour, factor=1.0):
    """#rrggbb or a linear colour, times a factor, as four numbers. The fourth says how much it glows."""
    one = linear(colour) if isinstance(colour, str) else colour
    return np.array([min(4.0, c * factor) for c in one[:3]] + [one[3] if len(one) > 3 and not isinstance(colour, str) else 0.0], np.float32)


def blend(a, b, f):
    a, b = rgb(a), rgb(b)
    return a * (1 - f) + b * f


# --- shapes: (points, faces) or (points, faces, a factor of the colour for every face) ---

_CORNERS = np.array([(x, y, z) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)], float)


def _chamfered():
    """A box whose edges are cut off: 24 points, 6 sides, 12 edges, 8 corners. Point 3 * corner + axis lies on the side of that axis."""
    sides, faces, kinds = {}, [], []
    middle = lambda ids: np.mean([_CORNERS[i // 3] * 2 + np.eye(3)[i % 3] * _CORNERS[i // 3] for i in ids], 0)

    def wound(ids, out):
        spots = np.array([_CORNERS[i // 3] * 2 + np.eye(3)[i % 3] * _CORNERS[i // 3] for i in ids])
        centre = spots.mean(0)
        u = spots[0] - centre
        v = np.cross(out, u)
        order = np.argsort([math.atan2((p - centre) @ v, (p - centre) @ u) for p in spots])
        return tuple(ids[i] for i in order)
    for axis in range(3):
        for sign in (-1, 1):
            ids = [3 * c + axis for c in range(8) if _CORNERS[c][axis] == sign]
            faces.append(wound(ids, np.eye(3)[axis] * sign))
            kinds.append(0)
    for a in range(8):
        for b in range(a + 1, 8):
            differ = np.flatnonzero(_CORNERS[a] != _CORNERS[b])
            if len(differ) == 1:
                one, two = [axis for axis in range(3) if axis != differ[0]]
                ids = [3 * a + one, 3 * a + two, 3 * b + one, 3 * b + two]
                faces.append(wound(ids, middle(ids)))
                kinds.append(1)
    for c in range(8):
        faces.append(wound([3 * c, 3 * c + 1, 3 * c + 2], _CORNERS[c]))
        kinds.append(1)
    return faces, np.array(kinds)


_FACES, _KINDS = _chamfered()


def box(centre, size, worn=None, light=1.16):
    """A box with cut edges that catch the light. worn: how wide the cut is, by itself a little more on larger things."""
    size = np.maximum(np.abs(np.array(size, float)), 1e-4)
    cut = min(.02, .06 * float(size.min()) + .0012) if worn is None else worn
    cut = min(cut, .3 * float(size.min()))
    half, points = size / 2, np.empty((24, 3))
    for c in range(8):
        for axis in range(3):
            points[3 * c + axis] = _CORNERS[c] * (half - cut)
            points[3 * c + axis][axis] = _CORNERS[c][axis] * half[axis]
    return points + np.array(centre, float), _FACES, np.where(_KINDS == 1, light, 1.0)


def plain_box(centre, size):
    """Six sides without cut edges, for what is small or far away."""
    points = _CORNERS * np.array(size, float) / 2 + np.array(centre, float)
    return points, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]


def many_boxes(centres, sizes):
    """Hundreds of plain boxes at once."""
    centres, sizes = np.asarray(centres, float).reshape(-1, 3), np.broadcast_to(np.asarray(sizes, float), (len(np.asarray(centres).reshape(-1, 3)), 3))
    points = (centres[:, None] + _CORNERS[None] * sizes[:, None] / 2).reshape(-1, 3)
    one = np.array([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    return points, (one[None] + 8 * np.arange(len(centres))[:, None, None]).reshape(-1, 4)


def _grid(rows, columns, closed=False, first=0):
    """Quads between rows of points."""
    r, c = np.meshgrid(np.arange(rows - 1), np.arange(columns if closed else columns - 1), indexing="ij")
    r, c, n = r.ravel(), c.ravel(), (c.ravel() + 1) % columns
    return np.stack([r * columns + c, r * columns + n, (r + 1) * columns + n, (r + 1) * columns + c], 1) + first


def lathe(profile, sides=16, centre=(0, 0, 0), square=False):
    """A turned body. profile: (radius, height) from bottom to top. square: with four sides, turned so that they look forward."""
    sides = 4 if square else sides
    angle = np.linspace(0, 2 * np.pi, sides, endpoint=False) + (np.pi / 4 if square else 0)
    ring = np.stack([np.cos(angle), np.sin(angle)], 1) * (math.sqrt(2) if square else 1)
    points = np.concatenate([np.concatenate([ring * max(r, 1e-4), np.full((sides, 1), z)], 1) for r, z in profile])
    faces = [*map(tuple, _grid(len(profile), sides, True))]
    faces += [tuple(range(sides))[::-1], tuple(range(len(points) - sides, len(points)))]
    return points + np.array(centre, float), faces


def tube(path, radii, sides=8, caps=True):
    """A tube along points. The rings do not twist."""
    path = np.asarray(path, float)
    radii = np.broadcast_to(np.asarray(radii, float), (len(path),))
    ways = np.gradient(path, axis=0) if len(path) > 1 else np.array([[0, 0, 1.0]])
    ways = ways / np.maximum(np.linalg.norm(ways, axis=1), 1e-9)[:, None]
    u = np.cross(ways[0], (0, 0, 1.0) if abs(ways[0][2]) < .9 else (1.0, 0, 0))
    angle, rings = np.linspace(0, 2 * np.pi, sides, endpoint=False), []
    for at, way, r in zip(path, ways, radii):
        u = u - way * (u @ way)
        u /= max(np.linalg.norm(u), 1e-9)
        rings.append(at + r * (np.outer(np.cos(angle), u) + np.outer(np.sin(angle), np.cross(way, u))))
    points = np.concatenate(rings)
    faces = [*map(tuple, _grid(len(path), sides, True))]
    if caps:
        faces += [tuple(range(sides))[::-1], tuple(range(len(points) - sides, len(points)))]
    return points, faces


def ball(centre, size, sides=14, rings=9):
    size = np.broadcast_to(np.asarray(size, float), (3,))
    lean = np.linspace(-.5 * np.pi, .5 * np.pi, rings)
    shape = lathe([(max(1e-3, math.cos(a)), math.sin(a)) for a in lean], sides)
    return shape[0] * size + np.array(centre, float), shape[1]


def lump(rng, centre, size, rough=.16, sides=11, rings=8):
    """A ball with bumps: a stone, a heap, a cloud."""
    points, faces = ball((0, 0, 0), 1.0, sides, rings)
    waves = rng.normal(size=(5, 3)) * 1.7
    much = sum(np.sin(points @ wave + rng.uniform(0, 6)) for wave in waves) / 5
    return points * (1 + rough * 1.6 * much)[:, None] * np.asarray(size, float) + np.array(centre, float), faces


def outline(points, thick, plane="xz"):
    """A flat shape with an outline in x and z (or x and y) and a thickness."""
    flat, n = np.asarray(points, float), len(points)
    front, back = (np.insert(flat, 1, side * thick / 2, 1) if plane == "xz" else np.insert(flat, 2, side * thick / 2, 1) for side in ((-1, 1) if plane == "xz" else (1, -1)))
    area = float(np.sum(flat[:, 0] * np.roll(flat[:, 1], -1) - np.roll(flat[:, 0], -1) * flat[:, 1]))
    ring = [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    faces = [tuple(range(n)), tuple(range(n, 2 * n))[::-1], *ring]
    if area < 0:
        faces = [face[::-1] for face in faces]
    return np.concatenate([front, back]), faces


def sheet(rows):
    """Cloth: a grid of points, rows from top to bottom. Both sides can be seen."""
    rows = np.asarray(rows, float)
    return rows.reshape(-1, 3), _grid(rows.shape[0], rows.shape[1])


def drape(width, height, folds=7, deep=.05, open_at=0.0, sag=0.0, steps=5, seed=0):
    """A hanging cloth with folds. open_at: how far it is gathered at the bottom."""
    across, down = np.linspace(-.5, .5, folds * 6 + 1), np.linspace(0, 1, steps)
    rows = []
    for v in down:
        gather = 1 - open_at * v
        wave = np.sin(across * folds * 2 * np.pi + seed + 1.3 * v) * deep * (.5 + .7 * v)
        rows.append(np.stack([across * width * gather, wave, height * (1 - v) - sag * (1 - (2 * across) ** 2)], 1))
    return sheet(rows)


def pierced(width, height, thick, openings, reveal=True):
    """A wall in x and z with openings (x, z of the lower left corner, width, height). The wall looks to -y and stands on z=0."""
    xs = sorted({-width / 2, width / 2, *(x for o in openings for x in (o[0], o[0] + o[2]) if -width / 2 < x < width / 2)})
    zs = sorted({0.0, height, *(z for o in openings for z in (o[1], o[1] + o[3]) if 0 < z < height)})
    points, faces = [], []

    def quad(*corners):
        faces.append(tuple(range(len(points), len(points) + 4)))
        points.extend(corners)
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(zs, zs[1:]):
            x, z = (a + b) / 2, (c + d) / 2
            if any(o[0] < x < o[0] + o[2] and o[1] < z < o[1] + o[3] for o in openings):
                continue
            quad((a, 0, c), (b, 0, c), (b, 0, d), (a, 0, d))
            quad((b, thick, c), (a, thick, c), (a, thick, d), (b, thick, d))
    if reveal:
        for x, z, w, h in openings:
            quad((x, 0, z), (x, thick, z), (x, thick, z + h), (x, 0, z + h))
            quad((x + w, thick, z), (x + w, 0, z), (x + w, 0, z + h), (x + w, thick, z + h))
            quad((x, 0, z + h), (x, thick, z + h), (x + w, thick, z + h), (x + w, 0, z + h))
            quad((x, thick, z), (x, 0, z), (x + w, 0, z), (x + w, thick, z))
        quad((-width / 2, 0, height), (width / 2, 0, height), (width / 2, thick, height), (-width / 2, thick, height))
        quad((-width / 2, thick, 0), (-width / 2, 0, 0), (-width / 2, 0, height), (-width / 2, thick, height))
        quad((width / 2, 0, 0), (width / 2, thick, 0), (width / 2, thick, height), (width / 2, 0, height))
    return np.array(points, float), faces


def arc(width, height, kind="round", steps=14):
    """The curve of an opening from left to right as (x, z): round, pointed, or with the small bows of a palace in Rajasthan."""
    t = np.linspace(0, np.pi, steps)
    x, z = -np.cos(t) * width / 2, np.sin(t) * height
    if kind == "pointed":
        z = height * (1 - np.abs(np.linspace(-1, 1, steps)) ** 1.7)
        x = np.linspace(-width / 2, width / 2, steps)
    if kind == "bows":
        t = np.linspace(0, np.pi, 41)
        wave = 1 - .13 * np.abs(np.sin(4.5 * t))
        x, z = -np.cos(t) * width / 2 * np.where(np.abs(np.cos(t)) > .97, 1, wave), np.sin(t) ** .8 * height * wave
    return np.stack([x, z], 1)


def placed(shape, at=(0, 0, 0), turn=0.0, tip=0.0, roll=0.0, size=1.0):
    """A shape in another place. turn: degrees round z. tip: forward over x. roll: sideways over y."""
    points = shape[0] * size
    for angle, (a, b) in ((roll, (2, 0)), (tip, (1, 2)), (turn, (0, 1))):
        if angle:
            c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            points = points.copy()
            points[:, a], points[:, b] = points[:, a] * c - points[:, b] * s, points[:, a] * s + points[:, b] * c
    return (points + np.array(at, float), *shape[1:])


# --- the kit ---

def _corners(faces):
    """All corners in one row, and where every face starts."""
    if isinstance(faces, np.ndarray) and faces.ndim == 2:
        return faces.astype(np.int32).ravel(), np.arange(0, faces.size, faces.shape[1], dtype=np.int32), np.full(len(faces), faces.shape[1], np.int32)
    long = np.array([len(face) for face in faces], np.int32)
    return np.concatenate([np.asarray(face, np.int32) for face in faces]), np.concatenate([[0], np.cumsum(long)[:-1]]).astype(np.int32), long


def point_normals(points, corners, starts, long):
    """Which way every point looks: the mean of its faces, by their size."""
    a, b, c = points[corners[starts]], points[corners[starts + 1]], points[corners[starts + 2]]
    ways = np.cross(b - a, c - a)
    out = np.zeros_like(points)
    np.add.at(out, corners, np.repeat(ways, long, 0))
    return out / np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]


class Kit:
    """Painted forms on their way to a mesh. `line` is how wide the dark outline of a form is, 0 for none."""

    def __init__(self, line=0.0):
        self.line, self.parts = line, []

    def add(self, shape, colour, paint="matte", smooth=False, line=None, shade=None):
        """shade: a factor of the colour for every point, for example dark at the foot."""
        points, faces, *tones = shape
        corners, starts, long = _corners(faces)
        colour = np.asarray(colour, np.float32) if isinstance(colour, np.ndarray) and colour.ndim == 2 else rgb(colour)
        paints = colour[corners] if colour.ndim == 2 else np.broadcast_to(colour, (len(corners), 4)).copy()
        if tones and tones[0] is not None:
            paints[:, :3] *= np.repeat(np.asarray(tones[0], np.float32), long)[:, None]
        if shade is not None:
            paints[:, :3] *= np.asarray(shade, np.float32)[corners][:, None]
        self.parts.append((np.asarray(points, np.float32), corners, starts, long, paints, paint, bool(smooth), self.line if line is None else line))
        return self

    def join(self, other, at=(0, 0, 0), turn=0.0, tip=0.0, roll=0.0, size=1.0):
        """Everything of another kit, in its place."""
        for points, *rest in other.parts:
            self.parts.append((placed((points,), at, turn, tip, roll, size)[0].astype(np.float32), *rest[:-1], rest[-1]))
        return self

    def limits(self):
        points = np.concatenate([part[0] for part in self.parts])
        return points.min(0), points.max(0)

    def count(self):
        return sum(len(part[3]) for part in self.parts)

    def mesh(self, name, paints):
        """One Blender mesh. paints: {name: material}. The outline is a slightly larger shell that only shows its far side."""
        names = list(dict.fromkeys(part[5] for part in self.parts))
        lined = [part for part in self.parts if part[7] > 0]
        points, corners, long, colours, slots, smooth, first = [], [], [], [], [], [], 0
        for p, c, s, n, colour, paint, soft, line in self.parts:
            points.append(p), corners.append(c + first), long.append(n), colours.append(colour)
            slots.append(np.full(len(n), names.index(paint), np.int32)), smooth.append(np.full(len(n), soft))
            first += len(p)
        for p, c, s, n, colour, paint, soft, line in lined:
            points.append(p + point_normals(p, c, s, n) * line)
            ends = np.repeat(s + n - 1, n) - (np.arange(len(c)) - np.repeat(s, n))  # every face the other way round
            corners.append(c[ends] + first), long.append(n), colours.append(colour[ends])
            slots.append(np.full(len(n), len(names), np.int32)), smooth.append(np.full(len(n), False))
            first += len(p)
        mesh = raw_mesh(name, np.concatenate(points), np.concatenate(corners), np.concatenate(long), np.concatenate(smooth))
        mesh.attributes.new("tint", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.concatenate(colours).astype(np.float32).ravel())
        for one in [*names, *(["line"] if lined else [])]:
            mesh.materials.append(paints[one])
        mesh.polygons.foreach_set("material_index", np.concatenate(slots))
        mesh.update()
        return mesh


def raw_mesh(name, points, corners, long, smooth=None):
    """A mesh straight from arrays, which is a hundred times faster than from lists."""
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set("vertex_index", np.asarray(corners, np.int32))
    mesh.polygons.add(len(long))
    mesh.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(long)[:-1]]).astype(np.int32))
    if smooth is not None:
        mesh.polygons.foreach_set("use_smooth", np.asarray(smooth, bool))
    mesh.update(calc_edges=True)
    return mesh


def put(name, mesh, where, at=(0, 0, 0), turn=0.0, size=1.0):
    """One object that shows a mesh. Many objects can share it."""
    thing = bpy.data.objects.new(name, mesh)
    thing.location, thing.rotation_euler, thing.scale = at, (0, 0, math.radians(turn)), (size,) * 3 if isinstance(size, (int, float)) else size
    where.objects.link(thing)
    return thing
