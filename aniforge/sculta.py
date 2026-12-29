"""Bake numeric prop designs into portable meshes before a plan reaches Blender.

Only this module builds Sculta expressions. Neither projects nor model replies
can supply a program, a command line, a filename or an executable.
"""
import json
import os
import struct
import subprocess
import tempfile
from pathlib import Path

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
"""


def _expression(shape, points):
    if not isinstance(points, list) or not 2 <= len(points) <= 16 or not all(
            world.is_vector(p, 3, 4000) for p in points):
        raise ValueError("Use centimetres and three numbers per point.")
    (x, y, z), (a, b, c), *extra = points
    if b < .05 or (shape != "profile" and min(a, c) < .1):
        raise ValueError("Give the part positive dimensions.")
    holes = 0
    if shape == "profile":
        if len(extra) < 3 or any(v != 0 for _, v, _ in extra):
            raise ValueError("Give the outline at least three [x,0,z] corners.")
        outline = [(u, v) for u, _, v in extra]
        body = f'extrude2d({outline},{-b},{b},plane="xz")'
    elif shape == "panel" and len(extra) <= 6:
        edge = min(a, b, c) * .15
        body = f"box({2*a},{2*b},{2*c}) | bevel(all,{edge},segs=2)"
        for u, v, r in extra:
            if r < .05 or abs(u) + r >= a - edge or abs(v) + r >= c - edge:
                raise ValueError("Keep each hole inside the panel rim.")
            body += f" | cut(cyl({r},{4*b},axis=y),at=({u},0,{v}))"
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
        body = f"pipe({a},{c},{2*b}) | rot(90,0,0)"
        holes = 1
    else:
        raise ValueError("Check the part type, dimensions and number of points.")
    return f"part = {body} | move({x},{y},{z})", holes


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


def _bake(expression, holes):
    with tempfile.TemporaryDirectory(prefix="aniforge-sculta-") as folder:
        target = Path(folder) / "part.stl"
        result = subprocess.run(
            [str(PROGRAM), "eval", "--strict", "--no-fs", "--json", "--out", "part.stl", "-"],
            input=expression.encode("ascii"), cwd=folder, capture_output=True, timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            raise ValueError("Sculta could not make this solid. Check the dimensions and openings.")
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


def bake(forms, *, held=False, warnings=None):
    """Replace only Sculta parts. Keep the model's colours, placements and repetitions."""
    made, cache = [], {}
    if not isinstance(forms, list) or len(forms) > (world.MAX_FORMS if held else place.MOST_FORMS):
        raise ValueError("Too many parts in the object.")
    for form in forms:
        shape = form["shape"]
        if shape not in SHAPES:
            if shape == "sculta":
                raise ValueError("Supply a part design, not a baked mesh.")
            made.append(form)
            continue
        key = _expression(shape, form["points"])
        if key not in cache:
            if len(cache) >= 12:
                raise ValueError("Use up to 12 different Sculta parts per object.")
            try:
                cache[key] = _bake(*key)
                if not world.valid_part(cache[key], world.FARTHEST if held else 4000):
                    raise ValueError("Sculta returned invalid geometry or a part outside the allowed size.")
            except (OSError, subprocess.TimeoutExpired, KeyError, ValueError, TypeError, struct.error) as error:
                if warnings is None:
                    raise ValueError(f"Sculta failed to build the {shape}. Check its dimensions and the installation.") from error
                warnings.append(f"Sculta could not build a {shape}. A simpler solid was used.")
                cache[key] = None
        if cache[key] is None:
            made.append(_plain(form, held))
            continue
        made.append({**form, **cache[key]})
    return made


def build_model(parts):
    """Compact, offline version of the same numeric form plan the director uses."""
    if not isinstance(parts, list) or not 1 <= len(parts) <= world.MAX_FORMS:
        raise ValueError(f"Use 1 to {world.MAX_FORMS} parts.")
    forms = []
    for part in parts:
        if (not isinstance(part, dict) or part.keys() - {"shape", "points", "colour", "finish", "copies", "step"}
                or part.get("shape") not in (*SHAPES, "box", "ellipsoid", "sweep") or "points" not in part):
            raise ValueError("Each part needs a supported shape and points.")
        forms.append({"colour": "#bd8239", "finish": "facet", "copies": 1, "step": [0, 0, 0], "triangles": [], **part})
    made = bake(forms, held=True)
    problems = world.check_object_forms(made, "Custom prop")
    if problems:
        raise ValueError(problems[0])
    return made
