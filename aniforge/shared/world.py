"""A film's own objects, built from simple forms that a Sarvam model describes for this one film.

An object is only ever data: forms, sizes and colours. The renderer sculpts and paints it and puts it into a hand, onto a body
or onto the ground. Standard library only: the app, the tests and Blender all import this.
"""

import re

COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
OWN = re.compile(r"own_[a-z0-9_]{1,27}")
SHAPES = ("ellipsoid", "box", "sweep", "mesh")
FINISHES = ("cel", "facet", "metal", "light")
HOLDS = {
    "weapon": "a long weapon or tool that is swung with one or both hands, like a sword, a staff, an axe, a spear, a cricket bat or a broom",
    "fist": "in one closed hand and carried upright, like a torch, an umbrella, a mug or a flag",
    "hang": "hangs from one hand beside the leg by its handle, like a suitcase, a bag, a bucket or a lantern",
    "palm": "on the open hand or between both hands, like a ball, a book, a bread or a plate",
    "sheet": "upright between both hands, flat, its face to the front, like a kite, a picture, a poster, a map or a letter",
    "body": "hangs in front of the belly on a strap, and both hands play or carry it, like a guitar, a drum or a big box",
    "ground": "stands or lies on the ground right in front of the person, like a stove, a low table or a football",
}
MAX_FORMS, MAX_COPIES, FARTHEST = 40, 24, 300  # centimetres
PART_TRIANGLES = 1536
OBJECT_TRIANGLES = 32000


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float("inf")


def is_vector(value, size, limit=FARTHEST):
    return isinstance(value, list) and len(value) == size and all(is_number(n) and abs(n) <= limit for n in value)


def _is_triangle(face, points):
    if not isinstance(face, list) or len(face) != 3 or any(type(i) is not int or not 0 <= i < len(points) for i in face):
        return False
    a, b, c = [points[i] for i in face]
    v, w = ([p - q for p, q in zip(point, a)] for point in (b, c))
    return any(abs(v[i] * w[i-1] - v[i-1] * w[i]) > 1e-5 for i in range(3))


def valid_part(form, limit, holes=None):
    """A single closed, outward-facing shell. Check the actual triangles even on a saved job."""
    if not isinstance(form, dict):
        return False
    points, faces = form.get("points"), form.get("triangles")
    if (not isinstance(points, list) or not 4 <= len(points) <= PART_TRIANGLES // 2 + 2
            or not all(is_vector(p, 3, limit) for p in points)
            or len(set(map(tuple, points))) != len(points)
            or not isinstance(faces, list) or not 4 <= len(faces) <= PART_TRIANGLES):
        return False
    # A closed triangular mesh has 3F/2 edges. Its Euler characteristic
    # distinguishes a solid disc from an annulus even if a report is stale.
    genus = 1 + len(faces) / 4 - len(points) / 2
    if not genus.is_integer() or not 0 <= genus <= 6 or (holes is not None and genus != holes):
        return False
    links = [{} for _ in points]
    volume = 0.
    for face in faces:
        if not _is_triangle(face, points):
            return False
        i, j, k = face
        for centre, start, end in ((i,j,k), (j,k,i), (k,i,j)):
            if start in links[centre]:
                return False
            links[centre][start] = end
        a, b, c = points[i], points[j], points[k]
        volume += (a[0] * (b[1]*c[2] - b[2]*c[1]) + a[1] * (b[2]*c[0] - b[0]*c[2])
                   + a[2] * (b[0]*c[1] - b[1]*c[0]))
    if volume <= 0:
        return False
    # The triangles around every vertex must form one cycle, never two
    # touching shells, an open edge or a pinched vertex.
    seen, stack = {0}, [0]
    while stack:
        link = links[stack.pop()]
        if len(link) < 3:
            return False
        start = point = next(iter(link))
        while point in link:
            if point not in seen:
                seen.add(point)
                stack.append(point)
            point = link.pop(point)
        if point != start or link:
            return False
    return len(seen) == len(points)


def check_shape(form, number):
    """One form of a character or an object: its points and, for a mesh, its triangles."""
    points, triangles, shape = form["points"], form["triangles"], form["shape"]
    if (not isinstance(points, list) or not 2 <= len(points) <= 32
            or not all(is_vector(p, 5 if shape == "sweep" else 3) for p in points)
            or not isinstance(triangles, list) or (shape != "mesh" and triangles)):
        return [f"Check the points of form {number}. Only sweep has five numbers per point. Only mesh takes triangles."]
    if shape == "mesh":
        if (not 1 <= len(triangles) <= 48 or not all(_is_triangle(f, points) for f in triangles)
                or {v for face in triangles for v in face} != set(range(len(points)))):
            return [f"Mesh {number} needs nondegenerate triangles with zero-based indices using every vertex."]
    elif shape == "sweep":
        if (any(min(p[3:]) < .05 for p in points)
                or any(sum((x-y)**2 for x, y in zip(a[:3], b[:3])) < .0025 for a, b in zip(points, points[1:]))):
            return [f"Sweep {number} needs positive radii and distinct consecutive centres."]
    elif len(points) != 2 or min(points[1]) < .05:
        return [f"Form {number} needs a centre and three positive radii."]
    return []


def check_thing(thing):
    """Plain sentences about everything that is wrong. An empty list means "fine"."""
    if not isinstance(thing, dict) or set(thing) != {"id", "name", "because", "hold", "second", "end", "forms"}:
        return ["An own object needs id, name, because, hold, second, end and forms."]
    if not isinstance(thing["id"], str) or not OWN.fullmatch(thing["id"]):
        return ["The ID of an own object starts with own_ and has only lower-case letters, digits and _."]
    where = thing["id"]
    if any(not isinstance(thing[name], str) or not 1 <= len(thing[name].strip()) <= 200 for name in ("name", "because")):
        return [f"{where}: give the object a name and the words of the idea it comes from."]
    if thing["hold"] not in HOLDS or thing["second"] is not None and not is_vector(thing["second"], 3) or not is_vector(thing["end"], 3):
        return [f"{where}: say how it is held, and where the second hand and its far end are."]
    return check_object_forms(thing["forms"], where)


def valid_object_fields(form):
    """Fields shared by authored recipes and their portable forms."""
    return (isinstance(form, dict) and set(form) == {"shape", "finish", "colour", "points", "triangles", "copies", "step"}
            and form["finish"] in FINISHES and isinstance(form["colour"], str) and COLOUR.fullmatch(form["colour"])
            and type(form["copies"]) is int and 1 <= form["copies"] <= MAX_COPIES and is_vector(form["step"], 3))


def check_object_forms(forms, where):
    if not isinstance(forms, list) or not 1 <= len(forms) <= MAX_FORMS:
        return [f"{where}: use 1 to {MAX_FORMS} forms."]
    triangles = 0
    for number, form in enumerate(forms):
        if not valid_object_fields(form) or form["shape"] not in (*SHAPES, "sculta"):
            return [f"{where}: check shape, finish, hex colour, copies and step of form {number}."]
        if form["shape"] == "sculta":
            if not valid_part(form, FARTHEST):
                return [f"{where}: check the solid mesh of form {number}."]
            triangles += len(form["triangles"]) * form["copies"]
            if triangles > OBJECT_TRIANGLES:
                return [f"{where}: too many triangles in repeated parts."]
            continue
        problems = check_shape(form, number)
        if problems:
            return [f"{where}: {problems[0]}"]
    return []


def check_things(things):
    if not isinstance(things, list) or len(things) > 24:
        return ["Own objects must be a list of at most 24."]
    problems = [problem for thing in things for problem in check_thing(thing)]
    names = [thing["id"] for thing in things if isinstance(thing, dict) and isinstance(thing.get("id"), str)]
    return problems + (["Two own objects have the same ID."] if len(set(names)) < len(names) else [])


def check_models(place):
    """Optional local director meshes follow their corresponding object positions."""
    if "models" not in place:
        return []
    models = place["models"]
    if (not isinstance(models, dict) or len(models) > 8 or not isinstance(place.get("objects"), dict)
            or not models.keys() <= place["objects"].keys()):
        return ["Use up to eight custom models with matching object positions."]
    return [problem for name, forms in models.items() for problem in check_object_forms(forms, name)]


def thing_schema(extra_shapes=()):
    """The fixed answer format for the model that builds one object."""
    def closed(properties):
        return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}

    def listed(items, low, high):
        return {"type": "array", "items": items, "minItems": low, "maxItems": high}
    size = {"type": "number", "minimum": -FARTHEST, "maximum": FARTHEST}
    form = closed({"shape": {"type": "string", "enum": [*SHAPES, *extra_shapes]}, "finish": {"type": "string", "enum": list(FINISHES)}, "colour": {"type": "string", "pattern": f"^{COLOUR.pattern}$"},
                   "points": listed(listed(size, 3, 5), 2, 32), "triangles": listed(listed({"type": "integer", "minimum": 0, "maximum": 31}, 3, 3), 0, 48),
                   "copies": {"type": "integer", "minimum": 1, "maximum": MAX_COPIES}, "step": listed(size, 3, 3)})
    return closed({"two_hands": {"type": "boolean"}, "second": listed(size, 3, 3), "end": listed(size, 3, 3), "forms": listed(form, 1, MAX_FORMS)})
