"""Decide which body can perform a role before asking a designer to dress it."""

import random
import re
import secrets
from copy import deepcopy

from ..shared import assemblies, design, formats
from ..shared.job import digest


def fresh_seed():
    return secrets.randbits(32)


def human(words):
    return re.search(
        r"\b(?:girl|boy|man|woman|child|human|person|swordsman|pilot|mechanic|engineer|rider|knight|warrior)\b"
        r"|\b(?:cat|wolf|fox|dragon|dinosaur)[ -]?(?:girl|boy|man|woman|costume|shirt|mask)\b"
        r"|\b(?:walks?|walking|rides?|riding|feeds?|feeding|wears?|wearing) (?:a |the |his |her )?(?:dog|cat|horse|dragon|fox)\b",
        words,
        re.I,
    )


def kind(words):
    s = words.casefold()
    if re.search(r"\bdoraemon\b", s):
        return "companion"
    if human(s):
        return None
    if re.search(r"\b(?:t[ .-]*rex|tyrannosaur(?:us)?|raptor|theropod|dinosaur)\b", s):
        return "quadruped" if re.search(r"four[ -]leg|quadruped|triceratops|sauropod", s) else "theropod"
    if re.search(r"\b(?:triceratops|stegosaurus|sauropod|brontosaurus)\b", s):
        return "quadruped"
    if re.search(
        r"\b(?:rain ?drops?|rain spirit|black hole|swarm|constellation|orbiting|floating (?:\w+ ){0,2}(?:ring|shards|halo)|(?:ring|cloud|halo|vortex|flock|spiral) of|spirit (?:made )?of (?:rain|fire|water)|(?:shards?|orbs?|pieces|particles|droplets) (?:orbit|scatter|swirl))\b",
        s,
    ):
        return "orbit"
    if re.search(
        r"\b(?:teapot|tea pot|kettle|hinged lid|spout|(?:walking|running|hopping|legged) (?:\w+ ){0,2}(?:cup|mug|clock|radio|chest|box|sphere|orb|cube|lantern|vase)|(?:box|cube|vessel|orb|sphere) (?:with|on) (?:\w+ ){0,2}(?:legs|feet|lid|wings))\b",
        s,
    ):
        return "vessel"
    if re.search(r"\b(?:robot(?:ic)?|mechanical|automaton|android)\b", s):
        return "companion"
    return None


def family(words):
    """Offline animal silhouettes already supported by the creature rig."""
    if human(words):
        return None
    if re.search(r"\b(?:eastern|serpentine|chinese) dragon\b", words, re.I):
        return "serpent", "dragon"
    for stance, likes in design.LIKES.items():
        if stance in ("person", "floating", "upright"):
            continue
        for like in likes:
            if re.search(rf"\b{like}\b", words, re.I):
                return stance, like
    return None


def unfamiliar(words):
    return not human(words) and re.search(
        r"\b(?:abstract|faceless|non[ -]?humanoid|shapeless|headless|amorphous|disembodied|invisible|sentient|"
        r"living object|levitating|floating|animated object|shapeshifter|disconnected|many[ -]limbed|"
        r"(?:three|four|five|six|eight|\d+)[ -](?:arms|heads|legs|tentacles))\b",
        words,
        re.I,
    )


def recipe(key, source):
    if (
        key not in ("orbit", "vessel", "theropod")
        or source.get("type") != "build"
        or source.get("assembly") != key
    ):
        return None
    plan = source.get("plan")
    if formats.check_build(plan):
        return None
    # Only moving parts are reusable. Keep the face, costume and private colours with the actor.
    moving = moving_bones(plan["bones"])
    if not moving:
        return None
    value = dict(
        version=1,
        origin="aniforge.local",
        family=key,
        bones=deepcopy(plan["bones"]),
        forms=[
            {k: deepcopy(v) for k, v in f.items() if k != "colour"}
            for f in plan["forms"]
            if f["bone"] in moving
        ],
    )
    return dict(value, digest=digest(value))


def moving_bones(bones):
    return {
        b["name"]
        for b in bones
        if b["motion"].endswith(("_thigh", "_shin", "_paw")) or b["motion"] in ("orbit", "disk", "hinge")
    }


def fit_recipe(source, key, library):
    if not library or source["type"] != "build":
        return source
    stored = library.get("rig/" + key)
    if (
        not isinstance(stored, dict)
        or stored.get("family") != key
        or stored.get("version") != 1
        or stored.get("origin") != "aniforge.local"
    ):
        return source
    if stored.get("digest") != digest({k: v for k, v in stored.items() if k != "digest"}):
        return source
    old, new = stored.get("forms"), source["plan"]
    if stored.get("bones") != new["bones"]:
        return source
    moving = moving_bones(new["bones"])
    fitted = [f for f in new["forms"] if f["bone"] in moving]
    if not isinstance(old, list) or len(old) != len(fitted) or not fitted:
        return source
    if any(
        not isinstance(a, dict) or any(a.get(k) != b[k] for k in ("bone", "shape", "mirror", "finish"))
        for a, b in zip(old, fitted)
    ):
        return source
    parts = iter(deepcopy(old))
    plan = dict(
        bones=new["bones"],
        forms=[dict(next(parts), colour=f["colour"]) if f["bone"] in moving else f for f in new["forms"]],
    )
    if formats.check_build(plan):
        return source
    return dict(source, plan=plan, fitted_from=stored["digest"])


def special(words, seed, *, library=None, offline=False):
    """Return None for briefs the normal maker or detailed designer should handle."""
    text = words.casefold()
    key = kind(text)
    match = family(text) if offline and not key else None
    if not key and not match:
        if offline and unfamiliar(text):
            raise ValueError(
                "Describe the moving pieces and joints, such as orbiting shards or a box with legs. "
                "Use Free shapes for a custom rig, or keep this draft and change the brief."
            )
        return None
    rng = random.Random(seed)
    palette = {
        "teal": "#118987",
        "green": "#469047",
        "orange": "#ea672a",
        "purple": "#7052bd",
        "blue": "#247acc",
        "gold": "#e7aa36",
        "red": "#c63544",
        "white": "#f3ece1",
        "black": "#282139",
    }
    ink = next((value for name, value in palette.items() if re.search(rf"\b{name}\b", text)), None)
    if key in ("orbit", "theropod", "vessel"):
        tint = rng.choice(
            ["#2dc8eb", "#687dec", "#56dac6"]
            if key == "orbit"
            else ["#127f78", "#983d59", "#4272a5", "#bf5334"]
        )
        # Pick before applying the override. A colour edit cannot shift the subsequent geometry draws.
        tint = ink or tint
        if key == "orbit":
            source = assemblies.orbit(text, rng, tint)
        elif key == "vessel":
            source = assemblies.vessel(text, rng, tint)
        else:
            source = assemblies.theropod(rng, tint)
        source.update(assembly=key, shape_seed=seed)
        return fit_recipe(source, key, library)
    if key == "companion":
        animal = next(
            (k for k in ("dog", "fox", "rabbit", "bear", "cat") if re.search(rf"\b{k}\b", text)),
            "cat" if "doraemon" in text else "human",
        )
        stance = "four_legs" if re.search("four[ -]leg|quadruped", text) and animal != "human" else "upright"
        d = design.blank(
            stance=stance,
            like=animal,
            size=1.25,
            covering="metal",
            eyes="glowing",
            ears="pointed" if animal != "human" else "none",
            manner="mechanical",
            feet="boots",
            head=rng.uniform(1.13, 1.36),
            bulk=rng.uniform(0.84, 1.18),
            legs=rng.uniform(0.65, 0.91),
            tail="thin" if animal != "human" else "none",
            markings="patches",
            colours={
                "main": rng.choice(["#f1912e", "#19796e", "#774ab0"]),
                "second": "#f2d799",
                "accent": "#f56651",
                "mark": "#242146",
                "eyes": "#53e6c8",
            },
        )
        if ink:
            d["colours"]["main"] = ink
        d.update(
            muzzle=rng.uniform(0.72, 1.24),
            ear_size=rng.uniform(0.83, 1.42),
            eye_size=rng.uniform(0.82, 1.12),
            tail_length=rng.uniform(0.75, 1.33),
        )
    elif key == "quadruped":
        d = design.blank(
            stance="four_legs",
            like="lizard",
            size=1.35,
            covering="scales",
            tail="thick",
            back="plates",
            horns="short" if "triceratops" in text else "none",
            neck=1.6 if "sauropod" in text or "brontosaurus" in text else 1.1,
            head=rng.uniform(0.93, 1.18),
            bulk=rng.uniform(0.9, 1.27),
            colours={"main": ink or rng.choice(["#468168", "#526596", "#a45329"])},
        )
    else:
        stance, animal = match
        d = design.blank(
            stance=stance,
            like=animal,
            head=rng.uniform(0.93, 1.23),
            colours={"main": ink or rng.choice(["#8a5438", "#5d6691", "#82526a"])},
        )
        if stance == "bird":
            d.update(wings="feathered", covering="feathers", feet="talons")
        elif animal == "dragon":
            d.update(
                covering="scales",
                tail="thick",
                wings="none" if stance == "serpent" else "leather",
                feet="claws",
                horns="swept",
            )
    errors = design.check_design(d)
    if errors:
        raise ValueError(errors[0])
    return dict(type="design", design=d, shape_seed=seed)


def from_brief(api, text, style, name=""):
    """The script and Characters screens share the same construction decision."""
    from ..sarvam import construction, designer

    seed = fresh_seed()
    source = special(name + " " + text, seed)
    if source:
        return source, []
    if unfamiliar(text):
        if not getattr(api, "studio", False):
            raise ValueError(
                "This body needs Free shapes. Enable Token Factory, or describe a local assembly."
            )
        brief = {
            "request": text,
            "style": style,
            "articulation": "Build the joints for the requested actions.",
        }
        return dict(type="build", plan=construction.construct(api, brief)), []
    answer = designer.design_character(api, text, style=style)
    return dict(type="design", design=answer["design"], shape_seed=seed), answer["not_available"]


def proportions(parts, words, style, seed):
    """Identity is sampled only at creation. Avoid rerolling it during repairs."""
    rng = random.Random(seed)

    def pick(low, high):
        return round(rng.uniform(low, high), 3)

    sharp = style in ("impact", "nocturne") or bool(re.search("swordsman|stoic|stern|guard", words))
    hair = rng.choice(
        ["hair_male", "curls", "topknot"]
        if parts["body"] == "male"
        else ["hair_female", "twin_buns", "curls", "topknot"]
    )
    if not re.search(r"\b(?:long|short|curly|spiky) hair\b|\bcurls?\b|buns?|topknot|bald", words):
        parts["hair"] = hair
    if not re.search("coat|robe|jacket|dress|armour|uniform", words):
        parts["outfit"] = ("outfit_1", "outfit_2", "outfit_3", "outfit_4")[seed % 4]
    if re.search(r"\bcoat\b", words):
        parts["outfit"] = (
            "outfit_2"
            if "long coat" in words
            else "outfit_1"
            if "short coat" in words
            else ("outfit_1", "outfit_2", "outfit_4")[seed % 3]
        )
    if "robe" in words:
        parts["outfit"] = "outfit_2"
    parts.update(
        sweep=pick(-0.77, 0.77),
        volume=pick(0.94, 1.15),
        wave=pick(0.14, 0.91),
        eyes=pick(0.84, 1.01) if sharp else pick(0.89, 1.1),
        spacing=pick(0.89, 1.06),
        tilt=pick(0.04, 0.44) if sharp else pick(-0.35, 0.28),
        opening=pick(0.65, 0.86) if sharp else pick(0.82, 1.08),
        brow=pick(0.85, 1.51),
        jaw=pick(0.86, 1.1),
        head_size=pick(0.94, 1.05),
        build=pick(0.94, 1.065),
        shoulders=pick(0.95, 1.13),
        sleeves=pick(0.85, 1.06),
        flare=pick(0.87, 1.31),
        hem=pick(0.87, 1.2),
        cuffs=pick(0.74, 1.34),
    )
    if sharp and "swordsman" in words and not parts["pieces"] and not re.search("without|no |plain", words):
        parts["pieces"].extend(rng.choice([["scarf"], ["belt", "gloves"], ["scarf", "shoulder_armour"]]))
        parts["piece_colour"] = rng.choice(["#20324d", "#432854", "#183f42"])
