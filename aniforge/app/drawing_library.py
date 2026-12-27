"""Original wrist artwork controls and their provenance.

Only a reviewed cut may add an adapted recipe to its private series library.
Cross-project techniques use the existing role-based controls in techniques.py.
"""
from copy import deepcopy

from ..shared.formats import is_number
from ..shared.job import digest

WRIST = dict(palm_reach=.069, palm_padding=.016, wrist_depth=.047, finger_arc=101.)
LIMITS = dict(palm_reach=(.048,.090), palm_padding=(.009,.029),
              wrist_depth=(.025,.14), finger_arc=(65.,132.))
VERSION = 2
PARENT = digest([VERSION, WRIST])


def category(target):
    source = target["source"]
    parts = source.get("parts", {})
    fitting = target.get("fitting", {})
    return "wide-cuff" if parts.get("cuffs", 1) > 1.25 or fitting.get("coat_ease_mm", 22) > 30 else "wrist"


def fitted_wrist(target, library):
    variant = category(target)
    stored = library.get("drawing/" + variant)
    if stored:
        validate_wrist(stored, require_digest=True)
        return deepcopy(stored)
    values = dict(WRIST)
    if variant == "wide-cuff":
        values.update(palm_reach=.077, palm_padding=.019, wrist_depth=.031, finger_arc=94.)
    result = dict(values, parent=PARENT, method="fit-forearm", version=VERSION, variant=variant)
    return dict(result, digest=digest(result))


def validate_wrist(data, require_digest=False):
    fields = set(LIMITS) | {"digest","parent","method","version","variant"}
    if not isinstance(data,dict) or set(data)!=fields or data["parent"]!=PARENT or data["version"]!=VERSION \
            or data["method"]!="fit-forearm" or data["variant"] not in ("wrist","wide-cuff"):
        raise ValueError("Check the wrist drawing recipe and provenance.")
    for field, (low,high) in LIMITS.items():
        if not is_number(data[field]) or not low<=data[field]<=high:
            raise ValueError(f"{field} is out of the fitted wrist drawing range.")
    if require_digest and data["digest"] != recipe_digest(data):
        raise ValueError("The saved wrist drawing recipe has changed.")


def recipe_digest(data):
    return digest({key:value for key,value in data.items() if key!="digest"})


def stamp(data):
    validate_wrist(data)
    return dict(data, digest=recipe_digest(data))
