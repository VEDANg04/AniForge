"""Bake numeric prop designs into portable meshes before a plan reaches Blender.

Only this module builds Sculta expressions. Neither projects nor model replies
can supply a program, a command line, a filename or an executable.
"""
import json
import math
import os
import struct
import subprocess
import tempfile
from collections import OrderedDict
from concurrent.futures import Future
from copy import deepcopy
from pathlib import Path
from threading import Lock

import numpy as np

from .config import ROOT
from .shared import place, world

PROGRAM = ROOT / "local" / "sculta" / ("sculta.exe" if os.name == "nt" else "sculta")
SHAPES = ("panel", "frame", "gear", "ring", "profile")
RULES = """
For custom hard surfaces use these Sculta forms. Same paint or finish, colour, copies and step as other forms. All dimensions are in cm.
Each starts with centre [x,y,z]. Faces lie in XZ, thickness goes along Y.
- panel: [centre,[halfWidth,halfDepth,halfHeight]] for a rounded metal or wooden plate. For through holes append up to 6 [localX,localZ,radius] inside the plate. Example [[0,0,12],[16,2,12],[-8,0,3],[8,0,3]].
- frame: [centre,[halfWidth,halfDepth,halfHeight],[openingHalfWidth,0,openingHalfHeight]] for a rectangular opening.
- gear: [centre,[outerRadius,halfDepth,teeth]] with 8 to 24 teeth and a central bore.
- ring: [centre,[outerRadius,halfDepth,innerRadius]] for an open circular rim.
- profile: [centre,[0,halfDepth,0],[localX,0,localZ],...] extrudes a simple outline of 3 to 14 corners in order. Do not repeat the first corner.
Combine up to 12 different Sculta parts with ordinary forms to build the requested object. Use empty triangles if the schema asks for triangles. Never write code.
Keep circular openings separate. Seat lenses just inside their rims, with the same centre and radius as the opening. Use attached highlights. Include feet, overhangs and repeated parts in the overall dimensions.
"""
FRONT_RULES = RULES.replace("Faces lie in XZ, thickness goes along Y.",
    "Faces lie in XY, thickness goes along Z. Use XYZ for centres and steps. For each part keep the local dimension and outline formats below. Local height (localZ) goes UP along Y and the front faces +Z.")


class PropCache:
    """Bounded in-memory reuse. Concurrent requests for one key share the same attempt."""
    def __init__(self, capacity):
        self.capacity = capacity
        self.ready = OrderedDict()
        self.pending = {}
        self.lock = Lock()

    def clear(self):
        # The window changes project only after all workers have finished.
        with self.lock:
            self.ready.clear()

    def get(self, key, build):
        with self.lock:
            ready = self.ready.get(key)
            if ready is not None:
                self.ready.move_to_end(key)
            else:
                future = self.pending.get(key)
                if future is None:
                    self.pending[key] = Future()
        if ready is not None:
            return deepcopy(ready)
        if future is not None:
            return deepcopy(future.result())
        try:
            value, warnings = build()
        except BaseException as error:
            with self.lock:
                self.pending.pop(key).set_exception(error)
            raise
        with self.lock:
            result = value, warnings
            if not warnings:
                self.ready[key] = result
                if len(self.ready) > self.capacity:
                    self.ready.popitem(last=False)
            self.pending.pop(key).set_result(result)
        return deepcopy(result)


_SOLIDS = PropCache(64)


def _version():
    try:
        info = PROGRAM.stat()
    except OSError:
        return None
    return PROGRAM, info.st_mtime_ns, info.st_size


def design(sarvam, key, make, notes, name):
    """Only validated, full-quality responses may replace another paid request."""
    cache = getattr(sarvam, "prop_cache", None)
    def build():
        warnings = []
        return make(warnings), warnings
    value, warnings = cache.get((sarvam.studio, _version(), *key), build) if cache is not None else build()
    if notes is not None:
        notes.extend(f"{name}: {warning}" for warning in warnings)
    return value


def _simple_outline(outline):
    """Reject crossing, overlapping or repeated edges before extrusion."""
    def turn(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    if len(set(outline)) != len(outline) or len(outline) < 3:
        return False
    edges = list(zip(outline, outline[1:] + outline[:1]))
    for i, (a, b) in enumerate(edges):
        if abs(turn(outline[i-1], a, b)) < 1e-8:
            return False
        for c, d in edges[i+2:]:
            if a == d:
                continue
            if any(max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k]) for k in (0, 1)):
                continue
            if turn(a,b,c) * turn(a,b,d) <= 0 and turn(c,d,a) * turn(c,d,b) <= 0:
                return False
    return True


def _sides(radius, maximum=96):
    return min(maximum, max(32, 4 * math.ceil(6 * math.sqrt(radius))))


def _expression(shape, points, *, fine=True, repair=False):
    if not isinstance(points, list) or not 2 <= len(points) <= 16 or not all(
            world.is_vector(p, 3, 4000) for p in points):
        raise ValueError("Use centimetres and three numbers per point.")
    _, (a, b, c), *extra = points
    if b < .05 or (shape != "profile" and min(a, c) < .1):
        raise ValueError("Give the part positive dimensions.")
    holes = 0
    if shape == "profile":
        if len(extra) < 3 or any(v != 0 for _, v, _ in extra):
            raise ValueError("Give the outline at least three [x,0,z] corners.")
        outline = [(u, v) for u, _, v in extra]
        if outline[-1] == outline[0]:
            outline.pop()
        if not _simple_outline(outline):
            raise ValueError("Use a simple outline with distinct corners and no crossing edges.")
        body = f'extrude2d({outline},{-b},{b},plane="xz")'
    elif shape == "panel" and len(extra) <= 6:
        edge = min(a, b, c) * .15
        body = f"box({2*a},{2*b},{2*c})"
        if not repair:
            body += f" | bevel(all,{edge},segs=2)"
        for i, (u, v, r) in enumerate(extra):
            if r < .05 or abs(u) + r >= a - edge or abs(v) + r >= c - edge:
                raise ValueError("Keep each hole inside the panel rim.")
            if any(math.hypot(x-u, z-v) <= r+other for x,z,other in extra[:i]):
                raise ValueError("Keep the panel holes separate.")
            sides = _sides(r, min(96, 4 * (80 // len(extra)))) if fine else 32
            body += f" | cut(cyl({r},{4*b},axis=y,segs={sides}),at=({u},0,{v}))"
        holes = len(extra)
    elif shape == "frame" and len(extra) == 1:
        w, _, h = extra[0]
        if not (0 < w < a and 0 < h < c):
            raise ValueError("Keep the opening inside the frame.")
        body = f"box({2*a},{2*b},{2*c}) | cut(box({2*w},{4*b},{2*h}))"
        holes = 1
    elif shape == "gear" and not extra and 8 <= c <= 24 and c == int(c):
        body = f"gear({int(c)},m={2*a/(c+2)},h={2*b},bore={.22*a}) | rot(90,0,0)"
        holes = 1
    elif shape == "ring" and not extra and c < a:
        sides = _sides(a) if fine else 32
        body = (f"cyl({a},{2*b},axis=y) | cut(cyl({c},{4*b},axis=y))" if repair else
                f"pipe({a},{c},{2*b},segs={sides}) | rot(90,0,0)")
        holes = 1
    else:
        raise ValueError("Check the part type, dimensions and number of points.")
    return f"part = {body}", holes


def _mesh(path, report, holes):
    """Binary STL keeps Sculta's Z-up coordinates. Weld matching corners for outlines."""
    part = report["parts"]["part"]
    if (not report["ok"] or report["boolean_approximate"] or not part["watertight"]
            or not part["consistent_winding"] or part["components"] != 1 or part["genus"] != holes
            or part["degenerate_faces"] or not 0 < part["tris"] <= world.PART_TRIANGLES):
        raise ValueError("Sculta returned a broken solid or the wrong number of openings.")
    with path.open("rb") as handle:
        data = handle.read(85 + 50 * world.PART_TRIANGLES)
    if len(data) != 84 + 50 * part["tris"] or struct.unpack_from("<I", data, 80)[0] != part["tris"]:
        raise ValueError("Sculta returned an incomplete mesh.")
    vertices, faces = {}, []
    for row in struct.iter_unpack("<12fH", data[84:]):
        faces.append([vertices.setdefault(row[i:i+3], len(vertices)) for i in (3, 6, 9)])
    return dict(shape="sculta", points=list(map(list, vertices)), triangles=faces)


class _BuildFailed(ValueError):
    """The native operation failed. An alternative construction may still work."""


def _bake(expression, holes):
    with tempfile.TemporaryDirectory(prefix="aniforge-sculta-") as folder:
        target = Path(folder) / "part.stl"
        result = subprocess.run(
            [str(PROGRAM), "eval", "--strict", "--no-fs", "--json", "--out", "part.stl", "-"],
            input=expression.encode("ascii"), cwd=folder, capture_output=True, timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            raise _BuildFailed("Sculta could not make this solid. Check the dimensions and openings.")
        return _mesh(target, json.loads(result.stdout), holes)


def _plain(form, held):
    """Keep a recognisable silhouette when an optional native build fails."""
    centre, (a, b, c), *extra = form["points"]
    shape = "box"
    if form["shape"] in ("gear", "ring"):
        shape = "ellipsoid" if held else "wheel"
        c = a if held else 0
    if form["shape"] == "profile":
        xs, _, zs = zip(*extra)
        a, c = (max(xs) - min(xs)) / 2, (max(zs) - min(zs)) / 2
        centre = [centre[0] + min(xs) + a, centre[1], centre[2] + min(zs) + c]
    return {**form, "shape": shape, "points": [centre, [a, b, c]]}


def _solid(shape, points, key):
    def build():
        messages = []
        try:
            mesh = _bake(*key)
        except _BuildFailed:
            if shape not in ("panel", "ring"):
                raise
            mesh = _bake(*_expression(shape, points, fine=False, repair=True))
            messages.append(f"Rebuilt the {shape} locally with a simpler edge and preserved its openings.")
        if not world.valid_part(mesh, 8000, key[1]):
            raise ValueError("Sculta returned invalid geometry or the wrong openings.")
        return mesh, messages
    return _SOLIDS.get((_version(), _bake, key), build)


def bake(forms, *, held=False, front_z=False, warnings=None):
    """Replace only Sculta parts. Keep the model's colours, placements and repetitions."""
    made, cache = [], {}
    if not isinstance(forms, list) or len(forms) > (world.MAX_FORMS if held else place.MOST_FORMS):
        raise ValueError("Too many parts in the object.")
    if any(not isinstance(f, dict) or "shape" not in f or "points" not in f for f in forms):
        raise ValueError("Give each part a shape and points.")
    # Repeated details share a mesh but still cost triangles for every instance.
    # Keep dense circular edges for hero props and the original resolution on large arrays.
    instances = sum(form.get("copies", 1) * (2 if form.get("mirror") else 1)
                    for form in forms if form["shape"] in SHAPES and type(form.get("copies", 1)) is int)
    fine = instances * world.PART_TRIANGLES <= world.OBJECT_TRIANGLES
    for form in forms:
        shape = form["shape"]
        if shape not in SHAPES:
            if shape == "sculta":
                raise ValueError("Supply a part design, not a baked mesh.")
            made.append(form)
            continue
        key = _expression(shape, form["points"], fine=fine)
        if key not in cache:
            if len(cache) >= 12:
                raise ValueError("Use up to 12 different Sculta parts per object.")
            try:
                cache[key], repaired = _solid(shape, form["points"], key)
                if warnings is not None:
                    warnings.extend(repaired)
            except (OSError, subprocess.TimeoutExpired, KeyError, ValueError, TypeError, struct.error) as error:
                if warnings is None:
                    raise ValueError(f"Sculta failed to build the {shape}. Check its dimensions and the installation.") from error
                warnings.append(f"Sculta could not build a {shape}. A simpler solid was used.")
                cache[key] = None
        if cache[key] is None:
            simple = _plain(form, held)
            if front_z:
                centre, size = simple["points"]
                _, y, z = form["points"][0]
                simple["points"] = [[centre[0], y + (centre[2] - z), z], [size[0], size[2], size[1]]]
            made.append(simple)
            continue
        # Rotate around the part's local origin only. The centre, steps and
        # grip coordinates are already expressed in the object's frame.
        x, y, z = form["points"][0]
        mesh = cache[key]
        vertices = [[x+u, y+w, z-v] if front_z else [x+u, y+v, z+w] for u,v,w in mesh["points"]]
        made.append({**form, **mesh, "points": vertices, "triangles": deepcopy(mesh["triangles"])})
    return made


def recipe_forms(parts):
    """Validate editor input without needing an executable or rebuilding saved props."""
    if not isinstance(parts, list) or not 1 <= len(parts) <= world.MAX_FORMS:
        raise ValueError(f"Use 1 to {world.MAX_FORMS} parts.")
    forms = []
    for part in parts:
        if (not isinstance(part, dict) or part.keys() - {"shape", "points", "colour", "finish", "copies", "step"}
                or part.get("shape") not in (*SHAPES, "box", "ellipsoid", "sweep") or "points" not in part):
            raise ValueError("Each part needs a supported shape and points.")
        forms.append({"colour": "#bd8239", "finish": "facet", "copies": 1, "step": [0, 0, 0], "triangles": [], **part})
    for index, form in enumerate(forms):
        if not world.valid_object_fields(form):
            raise ValueError("Check the finish, colour, copies and step of each prop part.")
        if form["shape"] in SHAPES:
            _expression(form["shape"], form["points"])
            if not world.is_vector(form["points"][0], 3):
                raise ValueError("Keep the centre within the model bounds.")
        elif problems := world.check_shape(form, index):
            raise ValueError(problems[0])
    return forms


def build_model(parts):
    """Compact, offline version of the same numeric form plan the director uses."""
    made = bake(recipe_forms(parts), held=True)
    problems = world.check_object_forms(made, "Custom prop")
    if problems:
        raise ValueError(problems[0])
    return made


def set_parts(forms):
    """Recover a pierced panel only where the matching trim fixes the hole centres.

    A model can describe a bore with two overlapping [x,0,z,r] offsets and a
    separate ring at their midpoint. Never guess when there is no matching rim.
    """
    if not isinstance(forms, list) or len(forms) > place.MOST_FORMS:
        raise ValueError("Too many parts in the object.")

    def single(part):
        return part["copies"] == 1 and not part["mirror"] and not part["ring"]

    def holes(panel):
        centre, size, *cuts = panel["points"]
        if (not world.is_vector(centre, 3, 4000) or not world.is_vector(size, 3, 4000)
                or not 2 <= len(cuts) <= 12 or not all(world.is_vector(c, 4, 4000) and c[1] == 0 for c in cuts)):
            return cuts
        x, y, z = centre
        pairs = {}
        for u, _, v, radius in cuts:
            pairs.setdefault((v, radius), []).append(u)
        result = []
        for (v, radius), offsets in pairs.items():
            if len(offsets) != 2 or not 0 < abs(offsets[0] - offsets[1]) < 2 * radius:
                return cuts
            u = sum(offsets) / 2
            rims = [f for f in forms if f["shape"] == "ring" and single(f)
                    and f["points"][0] == [x+u, y, z+v] and f["points"][1][:2] == [radius, size[1]]]
            if len(rims) != 1:
                return cuts
            result.append([u, v, radius])
        return result

    parts, covered = [], []
    for form in forms:
        if form["shape"] == "panel" and single(form) and len(form["points"]) > 2:
            base = form["points"][:2]
            covered.append({**form, "shape": "box", "points": base})
            form = {**form, "points": base + holes(form)}
        parts.append(form)
    # The first segment of a radial array may also have been supplied as
    # a standalone part. Keep one copy, including for diameters that repeat
    # exactly after a half turn.
    for i, part in enumerate(parts):
        if part["shape"] != "tube" or not part["ring"] or part["copies"] <= 1 or any(part["step"]):
            continue
        covered.append({**part, "copies": 1, "ring": False})
        if part["copies"] % 2 == 0 and len(part["points"]) == 2:
            a, b = part["points"]
            if world.is_vector(a, 4, 4000) and world.is_vector(b, 4, 4000) and a == [-b[0], -b[1], *b[2:]]:
                # Each diameter covers two opposing radii. Keep the step
                # angle by shortening each spoke to half the diameter.
                if math.hypot(*a[:2]) >= .1:
                    parts[i] = {**part, "points": [[0, 0, *a[2:]], b]}
    # An identical solid backing would fill the openings again.
    return [part for part in parts if part not in covered]


def seat_glass(design, forms):
    """Close small clearances on circular glass inserts and seat their painted glints.

    Only adjust matching repetitions and unambiguous near-fits. Keep all authored
    input intact so retries and cached designs have the same starting point.
    """
    rings = [raw for raw, baked in zip(design, forms) if raw["shape"] == "ring" and baked["shape"] == "sculta"]
    for i, pane in enumerate(forms):
        if pane["shape"] != "wheel" or pane["paint"] != "glass":
            continue
        def matches(part):
            return all(part[k] == pane[k] for k in ("copies", "mirror", "ring", "step"))
        (x, y, z), (r, depth, _) = pane["points"]
        fits = []
        for rim in rings:
            (u, v, w), (outer, thick, bore) = rim["points"]
            if (matches(rim) and abs(y-v) <= thick and math.hypot(u-x, w-z) <= .05*bore
                    and .9*bore <= r <= 1.05*bore):
                fits.append((u, w, min(1.01*bore, (outer+bore)/2)))
        if len(fits) != 1:
            continue
        u, w, radius = fits[0]
        forms[i] = {**pane, "points": [[u,y,w], [radius,depth,0]]}
        for j, glint in enumerate(forms):
            if glint["shape"] != "ball" or glint["paint"] != "light" or not matches(glint):
                continue
            (a,b,c), half = glint["points"]
            gap = y - depth - b - half[1]
            if 0 <= gap <= half[1] and math.hypot(a-x, c-z) + max(half) < radius:
                forms[j] = {**glint, "points": [[a + u-x, y-depth-.75*half[1], c + w-z], half]}


def _bounds(form):
    """Conservative part envelopes in cm for the authoring preview, including every copy."""
    shape = form["shape"]
    p = np.array(form["points"], float)
    if shape in ("box", "ellipsoid", "ball", "wheel"):
        half = p[1].copy()
        if shape == "wheel":
            half[2] = half[0]
        low, high = p[0] - half, p[0] + half
    elif shape == "turned":
        r = p[:, 0].max()
        low, high = [-r, -r, p[:, 1].min()], [r, r, p[:, 1].max()]
    elif shape in ("tube", "sweep"):
        r = p[:, 3:].max(axis=1, keepdims=True)
        low, high = (p[:, :3]-r).min(0), (p[:, :3]+r).max(0)
    else:
        low, high = p.min(0), p.max(0)
    centre = (np.array(low) + high) / 2
    half = np.array(high) - centre
    for k in range(form["copies"]):
        if form.get("ring"):
            a = 2 * math.pi * k / form["copies"]
            c, s = math.cos(a), math.sin(a)
            rot = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
            mid, radius = rot @ centre, abs(rot) @ half
        else:
            mid, radius = centre + np.array(form["step"])*k, half
        yield mid - radius, mid + radius
        if form.get("mirror"):
            mid[0] *= -1
            yield mid - radius, mid + radius


def assembly_notes(forms):
    """Warn about visible gaps and coincident parts. Designed overlaps such as joints are legal."""
    if not any(f["shape"] == "sculta" for f in forms):
        return []
    bounds = [pair for form in forms for pair in _bounds(form)]
    low, high = np.array(bounds).transpose(1,0,2)
    notes = []
    if len(np.unique(np.round(np.column_stack((low, high)), 4), axis=0)) < len(bounds):
        notes.append("Some parts have identical bounds. Check for overlapping copies.")
    # Check deep overlap of substantial solid pieces only. The empty interior of a
    # ring or frame is intentionally available to other parts.
    dense = [pair for form in forms if form["shape"] in ("box", "ball", "ellipsoid")
             for pair in _bounds(form)]
    if not notes and len(dense) > 1:
        a, b = np.array(dense).transpose(1, 0, 2)
        volume = (b-a).prod(axis=1)
        for i in range(1, len(a)):
            overlap = np.maximum(0, np.minimum(b[:i], b[i]) - np.maximum(a[:i], a[i]))
            if (overlap.prod(axis=1) > .8 * np.maximum(volume[:i], volume[i])).any():
                notes.append("Two solid parts overlap substantially. Check their positions.")
                break
    # Flood from the largest part. Vectorising one row at a time keeps storage linear.
    pending = [int(np.argmax(np.linalg.norm(high-low, axis=1)))]
    unseen = np.ones(len(low), dtype=bool)
    unseen[pending] = False
    while pending and unseen.any():
        i = pending.pop()
        touch = unseen & ((high >= low[i]-.05) & (low <= high[i]+.05)).all(axis=1)
        unseen[touch] = False
        pending.extend(np.flatnonzero(touch))
    if unseen.any():
        notes.append(f"Check {unseen.sum()} disconnected part(s) for gaps or floating details.")
    return notes
