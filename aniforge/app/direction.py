"""Local Idea director. The interview is independent of the open screenplay."""
import math
import re
from copy import deepcopy

from .. import sculta
from ..shared import formats, motion, world
from ..shared.job import RENDER_VERSION, digest
from ..shared.timing import APPROACHES, check_inserts, check_sheet, retime_tracks, staging_sources, wrist_sheet
from .action import check_press, cues, fight_beat, press_roles, sound_events, stage_business
from .drawing_library import fitted_wrist, stamp
from .characters import default_parts
from . import casting

FITTING = dict(orbit_flatness=.68, spring=1., coat_ease_mm=22)

QUESTIONS = {
    "cast": ("Who is in the scene? Separate names with commas.", ["Rei", "Rei, Noor"]),
    "place": ("Where do we find them?", ["Bridge", "Forest", "City gate", "Theatre"]),
    "feeling": ("What should the first reaction reveal?", ["Relief", "Suspicion", "Fear", "Wonder"]),
    "design": ("What do they wear? Use one description per role, separated by semicolons.",
               ["Scarf", "Raincoat", "Gold brooch", "Six wings"]),
    "ending": ("What changes at the end?", ["A smile", "A retreat", "A wave"]),
}
DEFAULTS = dict(cast="Rei", place="Hill shrine", feeling="Wonder", design="Scarf", ending="A smile")
PLACES = ("office", "night market", "wind farm", "clock shop", "clock tower", "city gate", "gate", "forest", "bridge",
          "theatre", "stage", "river", "port", "shrine", "station", "courtyard", "doorway", "mountain", "street")
MOODS = {"happy": "smile|relief|joy|happy|grin|laugh|giggl|chuckl", "fear": "fear|nervous|afraid|slip|fall|warn",
         "angry": "rage|angry|anger|glares?|fury", "sad": "tears|sad|grief",
         "confused": r"suspici|doubt|unsure|wonder|recogniz|surprised?\b|shock(?:ed)?\b",
         "shout": "shout|yell|scream"}
MOVES = {"run": "sprint|race|run", "walk": "walk|step", "bow": "bow", "recoil": "retreat|recoil|slip",
         "wave": "wave", "offer": r"offer|(?:lift(?:s|ed|ing)?|rais(?:e[sd]?|ing))\b(?!\s+(?:(?:his|her|their|the)\s+)?guard\b)|reach",
         "think": "suspic|doubt|ponder", "wonder": "wonder|shock", "sway": "dance|sway",
         "jump": "jump|leap", "guard": r"brac(?:e[sd]?|ing)\b|guard(?:s|ed|ing)?\b"}


def match(text, choices, default=None):
    return next((k for k, pattern in choices.items() if re.search(r"\b(?:" + pattern + ")", text, re.I)), default)


def unquoted(text):
    return re.sub(r'["“][^"”]*["”]', ' ', text)


def story_beats(text):
    # Punctuation inside a spoken line belongs to that line.
    return [s.strip() for s in re.findall(r'(?:["“][^"”]*["”]|[^.!?\n"“])+', text) if s.strip()]


def interview(prompt, languages, style=None, limit=None, cast=(), previous=None):
    if not prompt.strip():
        raise ValueError("Describe a scene first.")
    found = {}
    staging = unquoted(prompt)
    names = re.findall(r"\b[A-Z][a-z]{1,20}\b", staging)
    names = list(dict.fromkeys(n for n in names if n.lower() not in
                 "the then from on in at after before under two one her his she he they rain as finally and".split()))
    for role in re.findall(r"\b(?:her|his|their) (brother|sister|friend|father|mother)\b", staging, re.I):
        if role.title() not in names:
            names.append(role.title())
    if cast or names:
        found["cast"] = ", ".join(c["name"] for c in cast) or ", ".join(names)
    if place := next((w for w in PLACES if re.search(r"\b"+re.escape(w)+r"\b", staging, re.I)), None):
        found["place"] = place
    features = re.findall(r"\b(?:raincoat|brooch|(?:(?:\d+|two|four|six|eight)[ -])?wings?|scarf|armour|cape|horns?|tail)\b",
                          staging.lower())
    if features:
        found["design"] = " ".join(dict.fromkeys(features))
    if mood := match(staging, MOODS):
        found["feeling"] = mood
    if re.search(r"\b(smiles?|waves?|leaves?|finally|escapes?|retreats?|ends?|wins?|catches|returns?)\b", staging, re.I):
        found["ending"] = story_beats(prompt)[-1]
    if previous:
        style = style or previous["style"]
    return dict(prompt=prompt.strip(), languages=languages, style=style, limit=limit, roles=list(cast),
                variation=previous["variation"] if previous and "variation" in previous else casting.fresh_seed(),
                inferred=found, answers=dict((previous or {}).get("answers", {})), delegated=False)


def question(data):
    if not data["delegated"]:
        for key in QUESTIONS:
            if key not in data["answers"] and key not in data["inferred"]:
                return key


def answer(data, key, value, replace=False):
    value = value.strip()
    if key not in QUESTIONS or len(value) > 500:
        raise ValueError("Choose a question and keep answers under 500 characters.")
    old = {**data["inferred"], **data["answers"]}.get(key)
    if old and old != value and not replace:
        raise ValueError(f"Confirm replacing {old!r} with {value!r}.")
    data["answers"][key] = value


def identity(name):
    return "d_" + digest(name.strip().casefold())[:12]


def actor(name, design, language, index, *, variation=None, style=None, library=None):
    seed = int(digest(name)[:6] if variation is None else digest([name,variation])[:8], 16)
    source = casting.special(name+" "+design,seed,library=library,offline=True)
    if source:
        return dict(id=identity(name), name=name, language=language, description=design, source=source)
    male = bool(re.search(r"\b(man|male|boy|brother|swordsman|father|gentleman)\b", design, re.I))
    parts = default_parts()
    palette = ["#144456", "#831e46", "#304069", "#cd6138", "#396e73", "#523063"]
    hair = match(design, {"twin_buns": "buns", "curls": "curl", "topknot": "topknot|bun",
                          "hair_male": "short", "hair_female": "long"}, "hair_male" if male else "hair_female")
    parts.update(body="male" if male else "female", hair=hair,
                 outfit="outfit_4" if male or "coat" in design else "outfit_1",
                 pieces=[p for p in formats.CATALOGUE["parts"]["pieces"] if p.replace("_", " ") in design.lower()
                         and not re.search(r"\b(?:no|without) (?:a )?" + p.replace("_", " "), design, re.I)],
                 eye_colour=["#4aaac1", "#ca7737", "#8362ba", "#30987c"][seed % 4],
                 hair_colour=match(design, {"#dac5a9": "blond", "#b1b7cd": "silver", "#813448": "auburn",
                                            "#262139": "black"}, ["#32243d", "#452132", "#19273b"][seed % 3]),
                 outfit_colour=match(design, {"#c84136": "red", "#1e5884": "blue", "#e7a332": "yellow",
                                              "#297870": "green", "#faf0cf": "white"}, palette[seed % len(palette)]),
                 skin_colour=["#f8c4a5", "#c68058", "#f3af8e", "#e1a27e"][(seed // 4) % 4],
                 piece_colour="#e7ab57" if index else "#ed5046", height=1.025 if male else .98,
                 sweep=(seed % 11 - 5) / 10, opening=.85 + seed % 4 * .05, jaw=.86 + seed % 5 * .06,
                 wave=.25 + seed % 4 * .18, volume=1.06, tilt=.12 if male else -.12)
    if variation is not None:
        casting.proportions(parts, design, style, seed)
    if re.search(r"\bwide[ -]cuffs?\b", design):
        parts["cuffs"] = 1.65
    if re.search(r"\btall\b",design):
        parts["height"] = 1.1
    elif re.search(r"\b(?:petite|small stature)\b",design):
        parts["height"] = .90
    if re.search(r"\b(?:broad|stocky)\b",design):
        parts["shoulders"] = 1.16
    # Use the existing sculpt tool when the slot catalogue has no suitable part.
    for feature, anchor, points, colour in (
        ("horn", "head", [[6,0,8],[10,3,15],[8,6,21]], "#f6dbb4"),
        ("tail", "hips", [[0,8,1],[0,26,-4],[3,34,13]], parts["hair_colour"]),
    ):
        if feature in design:
            shape = dict(anchor=anchor, start=points[0], bend=points[1], end=points[2],
                         width=2.1, tip=.25, thickness=.85, colour=colour, mirror=feature=="horn")
            if not formats.check_sculpt([shape]):
                parts.setdefault("sculpt", []).append(shape)
    contours = ("angular","oval") if "swordsman" in design else ("round","angular","square","oval")
    contour = match(design, {k: k + r"[ -](?:face|jaw)" for k in ("round", "angular", "square", "oval")},
                    contours[(seed // 31) % len(contours)])
    source = dict(type="maker",parts=parts)
    if variation is not None:
        source.update(shape_seed=seed)
        if "swordsman" in design and not re.search(r"\b(?:no sword|unarmed|without a sword)\b", design):
            source["scabbard"] = True
    return dict(id=identity(name), name=name, language=language, description=design, contour=contour, source=source)


def location(name):
    kind = match(name, {"street": "street", "canal": "market|river|port|canal", "clock": "clock|workshop|office", "stage": "stage|theatre|curtain",
                        "ridge": "farm|mountain|wind", "gate": "gate|doorway", "woods": "forest|woods"}, "bridge")
    layers = []

    def row(shape, colour, x, depth, z, h, width, span=0, count=1):
        layers.append(dict(kind=shape, colour=colour, x=x, depth=depth, base=z, height=h,
                           width=width, span=span, count=count))

    dark = kind in ("canal", "clock", "stage", "street")
    row("moon" if dark else "sun", "#fff5c8", -3, 23, 2, 2.1, 2.1)
    row("peak", "#393d68" if dark else "#857799", 0, 21, 0, 5, 8, 38, 9)
    if kind == "canal":
        row("pagoda", "#243260", 0, 15, 0, 6, 3.5, 32, 6)
        row("house", "#3f325d", 0, 9, 0, 3, 2.6, 27, 10)
        row("cloud", "#654679", 0, 19, 3, 1.7, 6, 36, 10)
    elif kind == "street":
        row("tower", "#292846", 0, 17, 0, 9.2, 3.6, 39, 14)
        row("house", "#39304d", 0, 9, 0, 5.6, 3.1, 34, 12)
        row("cloud", "#76526d", 0, 21, 4.2, 1.2, 7, 40, 12)
    elif kind in ("clock", "stage"):
        row("wall", "#321f3a" if kind == "clock" else "#692448", 0, 7, 0, 7, 20)
        row("column", "#834550", 0, 5, 0, 6, .28, 14, 8)
        row("lantern", "#ffb35a", 0, 4, 2.15, .25, .16, 13, 20)
    elif kind in ("woods", "gate"):
        row("pine", "#285267", 0, 8, 0, 5, 2.4, 26, 17)
        if kind == "gate":
            row("arch", "#c24c39", 0, 4, 0, 3.1, 3)
    else:
        row("cloud", "#f9dfc8", 0, 16, 3, 1.4, 5, 30, 7)
        row("peak" if kind == "ridge" else "tower", "#535472", 0, 11, 0, 2.2, 3, 32, 15)
        row("beam", "#343450", 0, 4, .88, .11, 20)
        row("column", "#343450", 0, 4, 0, .88, .1, 20, 16)
    return dict(kind=kind, season="summer", weather="clear", damage=False, objects={},
                set=dict(name=name, sky="#101437" if dark else "#4278aa", horizon="#94486c" if dark else "#ffbc81",
                         surface="metal" if kind == "canal" else "wood" if kind in ("clock", "stage") else "stone",
                         ground="#393451" if dark else "#777088",
                         sun=-64 if dark else 42, shade=1.02, ink=.82, layers=layers))


def action_stage(place, beats=""):
    """Light an outdoor action set with the same place vocabulary as the online director."""
    kind, setting = place["kind"], place["set"]
    if kind not in ("ridge", "woods", "street", "bridge", "gate"):
        return
    street = kind == "street"
    space = {"street":"street", "bridge":"bridge", "woods":"open"}.get(kind, "yard")
    del setting["layers"]
    setting.update(ground="#83768a", sky="#292d61", horizon="#ffb67b", sun=-42,
                   art=dict(outline="#231933",rim="#ffd9a1",saturation=1.,threshold=.35,bloom=.09,hold=1))
    trees = dict(name="Cedar", form="conifer", height=6., shape="tall", leaf="needle", leaf_colour="#1a3546",
                 leaf_second="#36586a", stem_colour="#523842", flower="none", flower_colour="#ffffff",
                 fullness=.74, where="far", amount="many" if kind=="woods" else "some", because="Wooded horizon")
    lanterns = dict(what="street_lamp" if street else "stone_lantern", count=4, size=1., colour="#584556",
                    second="#ffbe67", where="sides", because="Light along the edge of the path")
    setting["place"] = dict(space=space, size="normal", age="modern" if street else "old",
        time="dusk" if street else "sunset", light="#ffe2bd", shadow="#726493", haze=.19,
        clouds="banks", cloud_colour="#ffcfbd", disc="sun", stars=False, second="#554958", relief="flat",
        marks="none", snow=0., wet=False, edge="railing" if space in ("yard","bridge") else "none",
        edge_colour="#773542", wall="stone", wall_colour="#906979", wall_low="#65485a", trim="#684654",
        ceiling="none", plants=[] if street else [trees], buildings=[], things=[] if kind=="woods" else [lanterns],
        own=[], far=[dict(what="city" if street else "mountains",colour="#705579",height="high",snow=not street)],
        free=[-4.5,4.5,-1.8,1.8], seed=setting["name"][:160])
    stage = setting["place"]
    if kind == "woods":
        setting.update(sky="#29485e", horizon="#f9d495", ground="#617075")
        stage.update(time="morning", light="#fff1c5", shadow="#53688b", haze=.28,
                     clouds="wisps", relief="gentle", second="#364c52",
                     far=[dict(what="forest", colour="#36555c", height="high", snow=False)])
        if not re.search(r"\b(stone|paving|paved|tiles?)\b", setting["name"]+" "+beats, re.I):
            setting.update(surface="grass", ground="#477458")
            stage.update(second="#9caa54")
            stage["plants"].append(dict(trees, name="Meadow", form="grass", shape="broad", height=.12,
                                        leaf="blade", leaf_colour="#52804e", leaf_second="#b7bf63",
                                        amount="carpet", where="everywhere", fullness=.5, because="Short grass across the clearing"))
        stage["plants"].append(dict(trees, name="Undergrowth", form="bush", shape="broad", height=1.1,
                                    leaf="oval", leaf_colour="#255747", leaf_second="#659657", where="back",
                                    amount="many", because="Low foliage between the trunks"))
        stage["plants"].append(dict(trees, name="Bamboo", form="bamboo", height=5.4, leaf="needle",
                                    leaf_colour="#366447", leaf_second="#8da753", where="back",
                                    amount="some", because="Sunlight through the clearing"))
        stage["things"].append(dict(lanterns, what="rock", colour="#535761", second="#82867a",
                                    count=7, where="around", because="Edge of the clearing"))
    elif kind == "ridge":
        stage.update(edge="parapet", clouds="wisps", haze=.13)
        stage["far"].append(dict(what="hills", colour="#493f65", height="low", snow=False))
        stage["things"].append(dict(lanterns, count=3, where="back", size=.84))


def direct_reaction(shot, cast):
    """Keep the leads on opposite sides of the axis between exchanges."""
    if shot["prop"] or shot["performance"] not in ("rest","turn"):
        return
    if any(a["move"] != "guard" for a in shot["actions"]):
        return
    keys = [p["id"] for p in cast if p["id"] in shot["visible"]]
    alone = len(keys) == 1
    if not alone and len(keys) != 2:
        return
    if shot.get("inserts") and alone:
        return
    side = 1 if shot["focus_on"] == cast[0]["id"] else -1
    shot.update(begins=dict.fromkeys(keys, "guard"), camera="push_in_slow" if alone else "wide_two",
                view=dict(show="one" if alone else "all", size="face" if alone else "whole",
                          side="quarter" if alone else "side", lens="long" if alone else "wide",
                          move="push_in" if alone else "drift"),
                light={"from":"front","focus":"soft" if alone else "deep"})
    if alone:
        if shot["actions"] and shot["expressions"].get(shot["focus_on"]) == "neutral":
            shot["expressions"][shot["focus_on"]] = "angry"
        shot["marks"][keys[0]].update(x=-side*.79, yaw=side*38)
        shot.update(gaze=side*.77,turn=side*(24 if shot["performance"]=="turn" else 8))
    else:
        shot["marks"] = {key:dict(x=.79*k,y=0,yaw=-90*k) for key,k in zip(keys,(-1,1))}


def plan(data, library=None):
    if question(data):
        raise ValueError("Answer the next question or delegate.")
    prompt = data["prompt"]
    staging = unquoted(prompt)
    chosen = {**data["inferred"], **{k: v for k, v in data["answers"].items() if v}}
    choices = {**DEFAULTS, **chosen}
    names = [s.strip() for s in choices["cast"].split(",") if s.strip()]
    if not 1 <= len(names) <= 16:
        raise ValueError("Use 1 to 16 named roles. Split larger ensembles into scenes.")
    designs = choices["design"].lower().split(";")
    explicit = bool(data["answers"].get("design"))
    roles = {identity(c["name"]): c for c in data["roles"]}
    library = library or {}
    cast = []
    look = data["style"] or match(staging, {k:k for k in formats.CATALOGUE["styles"]})
    if not look:
        look = match(staging, {"impact":"run|race|fight", "waterlight":"rain|water",
                              "nocturne":"night|dark"}, "jewel")
    # Keep the subject of each clause. A later description of a different actor
    # must not make every actor in the sentence a mechanical animal.
    story = re.sub(r"\bT\.\s*(?=rex\b)", "T ", prompt, flags=re.I)
    split_roles = re.split(r"\b("+"|".join(re.escape(n) for n in sorted(names,key=len,reverse=True))+r")\b",
                           unquoted(story), flags=re.I)
    briefs = {n.casefold():[] for n in names}
    for role, clause in zip(split_roles[1::2], split_roles[2::2]):
        briefs[role.casefold()].append(re.split(r"[.!?\n]",clause,maxsplit=1)[0])
    for i, name in enumerate(names):
        lang = data["languages"][min(i, len(data["languages"]) - 1)]
        design = (designs[i] if i < len(designs) else designs[0] if len(designs) == 1 else "").strip()
        context = unquoted(story) if len(names)==1 else " ".join(briefs[name.casefold()])
        if not explicit and len(names) > 1 and "design" in chosen:
            design = " ".join(w for w in design.split() if re.search(rf"\b{re.escape(w)}\b", context, re.I))
        person = deepcopy(roles.get(identity(name)) or library.get(identity(name)))
        if not person:
            if not explicit:
                if casting.kind(context) or casting.family(context) or casting.unfamiliar(context) or re.search(
                        r"\b(?:swordsman|man|woman|boy|girl|red|coat|hair|eyes|male|female|jacket|robe)\b",context,re.I):
                    design = context.lower().strip()
            person = actor(name, design, lang, i, variation=data.get("variation"), style=look, library=library)
        elif ("design" in chosen and design and person.get("description") != design and
              (explicit or (person.get("source") or {}).get("type") == "maker")):
            # Tailor a draft without replacing the saved identity or rebuilding its face.
            if (person.get("source") or {}).get("type") != "maker":
                raise ValueError(f"Revise {name} in Characters before changing this existing design.")
            parts = person["source"]["parts"]
            proposal = actor(name, design, lang, i)["source"]
            if proposal["type"] != "maker":
                raise ValueError(f"Choose a new body for {name} in Characters before changing the rig.")
            new = proposal["parts"]
            if new["pieces"]:
                parts["pieces"] = new["pieces"]
            if "raincoat" in design:
                parts["outfit"] = new["outfit"]
            if re.search(r"\b(red|blue|green|white|yellow)\b", design):
                parts["outfit_colour"] = new["outfit_colour"]
            if "sculpt" in new:
                shapes = parts.setdefault("sculpt", [])
                shapes.extend(shape for shape in new["sculpt"] if shape not in shapes)
            person["description"] = design
        if person["source"]["type"] == "maker":
            person.setdefault("fitting", FITTING.copy())
        cast.append(dict(person, language=lang))
    places = {}
    duration = re.match(r"^\s*\[(\d{1,5})s\]\s*", prompt, re.I)
    beats = story_beats(story[duration.end() if duration else 0:])
    presses = [press_roles(unquoted(beat), cast) for beat in beats]
    if not beats:
        raise ValueError("Describe the action using words.")
    fights = [fight_beat(unquoted(beat), cast) for beat in beats]
    style = data["style"] or match(staging, {k: k for k in formats.CATALOGUE["styles"]})
    if not style:
        style = "impact" if any(fights) else match(staging, {"impact": "run|race|fight", "waterlight": "rain|water",
                                                            "nocturne": "night|dark"}, "jewel")
    solo_guard = (len(beats) == 1 and style == "impact" and not presses[0] and not fights[0]
                  and match(unquoted(beats[0]), MOVES) == "guard")
    profile = re.compile(r"\b(?:in profile|side view)\b", re.I)
    solo_stride = len(beats) == 1 and match(unquoted(beats[0]), MOVES) in ("walk","run") and profile.search(unquoted(beats[0]))
    if len(beats) == 1 and not presses[0] and not fights[0] and not solo_guard and not solo_stride:
        beats.append(choices["feeling"])
    ending = re.sub(r"^\s*\[\d{1,5}s\]\s*", "", choices["ending"], flags=re.I) if duration else choices["ending"]
    if ending not in beats and ("ending" in chosen or not (presses[-1] or fights[-1] or solo_guard or solo_stride)):
        beats.append(ending)
    shots = []
    events = []
    here = choices["place"]
    action_cues = cues([unquoted(beat) for beat in beats], cast)
    for i, beat in enumerate(beats):
        staging = unquoted(beat)
        if "place" not in data["answers"]:
            here = next((w for w in PLACES if re.search(r"\b"+re.escape(w)+r"\b", staging, re.I)), here)
        place = identity(here)
        if place not in places:
            places[place] = deepcopy(library.get("place/" + place) or location(here))
        if re.search(r"\b(?:broken|ruined|damaged|destroyed|repaired|rebuilt)\s+(?:railing|gate|bridge|wall|floor|ground)\b", staging, re.I):
            damaged = not re.search(r"\b(?:repaired|rebuilt)\b", staging, re.I)
            events.append(dict(place=place, time=i+1, change=dict(damage=damaged)))
        present = [c["id"] for c in cast if re.search(r"\b" + re.escape(c["name"]) + r"\b", staging, re.I)]
        present.sort(key=lambda key: staging.casefold().index(next(c["name"] for c in cast if c["id"] == key).casefold()))
        visible = present or [c["id"] for c in cast]
        focus = visible[0]
        move = match(staging, MOVES)
        gesture = match(staging, {"catch": "catch|grasp|grab|clasp hands", "pin": r"pin(?:s|ned|ning)?\b|fasten",
                               "turn": "turn|recogniz|glance|look away", "cross": "cross|drift|float"}, "rest")
        contact = action_cues[i]["contact"]
        if contact:
            gesture = "catch"
            focus = contact["actor"]
            visible = [focus, contact["target"]]
        elif gesture in ("catch", "pin") and len(cast) > 1:
            visible = present[:2] if len(present) > 1 else [focus, next(c["id"] for c in cast if c["id"] != focus)]
        elif gesture == "catch":
            gesture = "rest"
        mood = match(staging, MOODS, match(choices["feeling"], MOODS, "neutral") if not i and len(beats) == 1 else "neutral")
        if i == 0 and data["answers"].get("feeling"):
            mood = match(choices["feeling"], MOODS, mood)
        camera = "wide_two" if not i else "push_in_slow" if i == len(beats)-1 else "close_up"
        if mood == "fear" and not move:
            camera = "push_in_gentle"
        if move == "run":
            camera = "low_side_track"
        elif gesture in ("catch", "pin", "cross"):
            camera = "drift_slight"
            move = None
        marks = {k: dict(x=(n - (len(visible)-1)/2) * (.65 if gesture == "pin" else .99 if gesture == "catch" else 1.19),
                         y=0, yaw=18 if n == 0 else -25) for n, k in enumerate(visible)}
        actions = []
        waiting = None
        if move:
            destination = re.search(r"\b(?:runs?|sprints?|races?)\s+(?:to|towards?|past|up to)\s+([\w-]+)", staging, re.I)
            waiting = next((c["id"] for c in cast if destination and c["name"].casefold() == destination[1].casefold()), None)
            runners = visible if move == "run" and waiting not in visible else [focus]
            for n, k in enumerate(runners):
                actions.append(dict(who=k, move=move, start=min(.16, n*.08)))
                if move == "run":
                    if waiting in visible and waiting != k:
                        marks[k].update(yaw=90)
                    else:
                        marks[k].update(yaw=90, x=-n*1.1 if len(runners) > 1 else 1.8, y=.36 * n)
        if gesture == "catch":
            marks[visible[0]]["yaw"] = 58
            marks[visible[-1]]["yaw"] = -58
        if gesture == "pin":
            marks[visible[0]]["yaw"] = 74
        prop = "lantern" if "lantern" in staging.lower() else None
        if prop:
            camera = "orbit"
        frames = 24 + min(24, len(beat.split()) * 2) + (12 if gesture in ("turn", "pin", "cross") else 0)
        if move == "walk" and places[place]["kind"] == "gate":
            marks[focus]["yaw"] = 0
            frames, camera = 76, "wide_two"
        quote = re.search(r'["“]([^"”]+)["”]',beat)
        if quote:
            frames = max(frames,24 + 8*len(quote[1].split()))
        shots.append(dict(id=f"s{i+1:02}", beat=beat, place=place, story_time=i+1, local={},
                          frames=frames, camera=camera, visible=visible, focus_on=focus, marks=marks,
                          expressions={focus: mood}, actions=actions, dialogue=quote[1] if quote else "",
                          performance=gesture, prop=prop, gaze=.65 if mood != "sad" else -.5, turn=60 if gesture == "turn" else 9,
                          correction=True, effects=[]))
        if move == "run" and len(visible) == 2 and waiting in visible and waiting != focus:
            # Start at the established separation and finish on the next two-shot's mark.
            distance = min(3.2, round(motion.SPEED["run"] * (frames / formats.FPS - .64), 2))
            marks[focus]["x"] -= distance
            actions[0]["how"] = dict(metres=distance, seconds=round(frames / formats.FPS, 3))
            shots[-1]["view"] = dict(show="all", size="whole", side="side", height="level", move="follow")
            if i:
                opening = shots[-2]
                if (opening["place"] == place and set(opening["visible"]) == set(visible)
                        and not opening["actions"] and not opening["dialogue"] and opening["performance"] == "rest"):
                    opening.update(marks=deepcopy(marks), view=dict(shots[-1]["view"], move="still"))
                    opening["marks"][focus]["yaw"] = 62
        if (i and len(visible) == 2 and not move and not quote and gesture == "rest"
                and shots[-2]["place"] == place and shots[-2]["visible"] == visible[::-1]
                and all(a["move"] == "offer" for a in shots[-2]["actions"]) and shots[-2]["performance"] == "rest"
                and not shots[-2]["dialogue"] and shots[-2]["marks"][focus]["x"] > 0):
            # A reverse reaction keeps the previous pair on their own sides of the set.
            shots[-1].update(marks=deepcopy(shots[-2]["marks"]), turn=-9, gaze=-.65)
        if quote and len(visible) == 2 and not move and gesture == "rest":
            # Speaker changes do not exchange the actors' floor marks.
            pair = [c["id"] for c in cast if c["id"] in visible]
            side = 1 if pair[0] == focus else -1
            for who, facing in zip(pair, (1, -1)):
                marks[who].update(x=-.48*facing, yaw=28*facing)
            shots[-1].update(camera="wide_two" if not i else "push_in_slow",
                             gaze=.68*side, turn=12*side, light={"from":"front", "focus":"soft"})
        if contact:
            shots[-1]["contact"] = contact
            if contact["kind"] == "wrist":
                shots[-1]["timing"] = wrist_sheet(frames)
    for i, shot in enumerate(shots):
        if (contact := shot.get("contact")) and contact["kind"] == "wrist":
            target = next(c for c in cast if c["id"] == contact["target"])
            shot["drawing_art"] = fitted_wrist(target, library)
            stage_rescue(shots, action_cues, i, contact)
    profiles = {}
    for shot in shots:
        if (len(shot["actions"]) == 1 and len(shot["visible"]) == 1
                and shot["actions"][0]["move"] in ("walk", "run")
                and not any(k in shot for k in ("contact","rescue","establish"))
                and profile.search(unquoted(shot["beat"]))):
            profiles[shot["id"]] = shot
            shot.update(camera="low_side_track", begins={shot["focus_on"]:"stand"},
                        view=dict(show="one",size="whole",side="side",height="level",move="follow"))
    if any(fights) or solo_guard or profiles:
        for key in {s["place"] for s, fight in zip(shots, fights) if fight or solo_guard or s["id"] in profiles}:
            if not library.get("place/" + key):
                action_stage(places[key], " ".join(unquoted(s["beat"]) for s in shots if s["place"] == key))
    for shot, press, attack in zip(shots, presses, fights):
        if not any(key in shot for key in ("contact", "rescue", "establish")):
            if attack and not press:
                shot.update(attack, frames=max(shot["frames"], attack["frames"]))
            else:
                stage_business(shot, cast, press)
                if not press and (any(fights) or solo_guard):
                    direct_reaction(shot, cast)
                    if re.search(r"\b(?:gets? up|rises?|stands? back up)\b", unquoted(shot["beat"]), re.I) and len(shot["visible"]) == 1:
                        who = shot["focus_on"]
                        shot.update(actions=[dict(who=who,move="rise",how={},start=.08)], frames=82,
                                    begins={who:"lie_back"}, camera="wide_two", performance="rest",
                                    view=dict(show="one",size="whole",side="quarter",height="high",move="follow"))
        if sounds := sound_events(unquoted(shot["beat"]), shot["frames"]):
            shot["sfx"] = {"cues": sounds}
    if duration:
        length = int(duration[1])*formats.FPS
        extra = length - sum(s["frames"] for s in shots)
        if extra < 0 or length > len(shots)*192:
            raise ValueError("The requested duration must fit the action and at most eight seconds per shot.")
        # Retain body-time strike cues. Stretch the proportional acting tracks only once.
        original = [s["frames"] for s in shots]
        while extra:
            for shot in shots:
                if extra and shot["frames"] < 192:
                    shot["frames"] += 1
                    extra -= 1
        for shot, old in zip(shots, original):
            if not any(a.get("target") for a in shot["actions"]):
                retime_tracks(shot, old, shot["frames"])
    # Group runs arrive on their marks. Use one clock through adjacent cuts,
    # and centre the full run on the set to leave room beyond the landmark.
    def running(shot):
        return (shot["camera"] == "low_side_track" and len(shot["actions"]) > 1
                and not shot.get("rescue") and all(a["move"] == "run" for a in shot["actions"]))

    for index, first in enumerate(shots):
        if not running(first):
            continue
        end = index + 1
        while (end < len(shots) and running(shots[end]) and first["place"] == shots[end]["place"]
               and first["marks"] == shots[end]["marks"]):
            shots[end].update(goes_on=0, actions=[])
            end += 1
        run = shots[index:end]
        travel = motion.SPEED["run"] * sum(s["frames"] for s in run) / formats.FPS
        for part in run:
            for n, who in enumerate(first["visible"]):
                part["marks"][who]["x"] = round(min(6., travel/2) - n*1.1, 2)
    for shot in profiles.values():
        # Unmeasured gait actions arrive on their mark. Centre the track so
        # the start of a long run stays on the same paving as the finish.
        speed = motion.SPEED[shot["actions"][0]["move"]]
        shot["marks"][shot["focus_on"]].update(yaw=90, x=round(min(6., speed*shot["frames"]/(2*formats.FPS)), 2))
    if re.search(r"\brain", unquoted(prompt), re.I):
        for shot in shots:
            shot["local"]["weather"] = "rain"
    if data["limit"] is not None and sum(s["frames"] for s in shots) > data["limit"] * formats.FPS:
        raise ValueError(f"The beats exceed {data['limit']} seconds. Split before {shots[len(shots)//2]['beat']!r} or choose unlimited timing.")
    return dict(story=prompt, title=beats[0][:65], choices=choices, assumptions={k: v for k, v in DEFAULTS.items() if k not in chosen},
                style=style, approach="drawn", cast=cast, places=places, events=events, shots=shots, limit=data["limit"])


def stage_rescue(shots, cues, index, contact):
    """Keep connected beats on the same side of the axis of action."""
    grip = shots[index]
    rescuer, faller = contact["actor"], contact["target"]
    direction = 1 if contact["side"] == "right" else -1
    marks = {rescuer: dict(x=-.36 * direction, y=-.035, yaw=60 * direction),
             faller: dict(x=.32 * direction, y=.06, yaw=-60 * direction)}
    grip.update(marks=deepcopy(marks), expressions={rescuer: "angry", faller: "fear"},
                rescue=dict(phase="grip", **contact))
    for offset in range(index - 1, max(-1, index - 4), -1):
        shot, cue = shots[offset], cues[offset]
        if shot["place"] != grip["place"] or "rescue" in shot or "contact" in shot:
            break
        if cue["slip"] == faller:
            phase, camera, focus = "slip", "push_in_gentle", faller
        elif cue["reach"] == rescuer:
            phase, camera, focus = "reach", "low_side_track", rescuer
        else:
            break
        shot.update(rescue=dict(phase=phase, **contact), camera=camera, focus_on=focus,
                    visible=[rescuer, faller], marks=deepcopy(marks), actions=[], expressions={faller: "fear"})
    for opening in shots[max(0,index-3):index]:
        if (opening["place"] == grip["place"] and set(opening["visible"]) == set(marks)
                and "rescue" not in opening and not opening["actions"] and opening["performance"] == "rest"):
            opening.update(establish=True,camera="wide_two", marks=deepcopy(marks))
            opening["marks"][rescuer]["x"] -= 1.22 * direction
            opening["marks"][rescuer]["y"] += .68
    if index + 1 < len(shots) and cues[index + 1]["recover"]:
        shot = shots[index + 1]
        if shot["place"] == grip["place"] and faller in shot["visible"] and "contact" not in shot:
            shot.update(rescue=dict(phase="recovery", **contact), camera="push_in_slow", focus_on=faller,
                        visible=[rescuer, faller], marks=deepcopy(marks), actions=[], expressions={})


def resolve(place, past, events, shot):
    state = deepcopy(place)
    state.pop("recipes", None)  # Only the editor needs the numeric designs.
    changes = sorted([e for e in past + events if e["place"] == shot["place"] and e["time"] <= shot["story_time"]],
                     key=lambda e: e["time"])
    for patch in [e["change"] for e in changes] + [shot["local"]]:
        if not isinstance(patch, dict) or set(patch) - {"weather", "season", "damage", "objects"}:
            raise ValueError("Change weather, season, damage or object positions only.")
        for field, value in patch.items():
            if field == "objects":
                state[field].update(value)
            else:
                state[field] = value
    if (state["weather"] not in ("rain", "clear") or state["season"] not in ("winter", "summer", "spring", "autumn")
            or type(state["damage"]) is not bool or len(state["objects"]) > 32):
        raise ValueError("Check weather, season, damage and objects.")
    for name, xyz in state["objects"].items():
        if not formats.is_id(name) or len(xyz) != 3 or not all(formats.is_number(v) and abs(v) <= 30 for v in xyz):
            raise ValueError("Give each prop a short ID and [x, y, z] within 30 metres.")
    setting = state["set"]
    if state["damage"]:
        for layer in setting.get("layers", []):
            if layer["kind"] in ("arch", "beam", "wall"):
                layer.update(kind="rock", height=.55, width=1.2, count=5, span=4)
    if state["season"] != "summer":
        setting["ground"] = {"winter": "#cee3eb", "autumn": "#ac5337", "spring": "#669173"}[state["season"]]
        if state["season"] == "winter":
            setting["surface"] = "snow"
    return state


def wings(count, half_width=.48):
    """Sweep all six tapered panels through a one metre doorway, in metres."""
    if count != 6:
        raise ValueError("Available rig: six wings. Revise the design or keep the draft for custom modelling.")
    attempts = []
    for fold in (48, 78, 84):
        clearance = float("inf")
        for frame in range(41):
            amount = min(1., frame / 10, (40 - frame) / 6)
            for row in range(3):
                angle = math.radians((fold + 2 * row) * amount)
                span = .16 + (.72 - row * .06) * math.cos(angle) + .04
                if 10 <= frame <= 34:
                    clearance = min(clearance, half_width - span)
        attempts.append(dict(fold=fold, clearance=round(clearance, 4), poses=41))
        if clearance >= .02:
            break
    if clearance < .02:
        raise ValueError(f"Wing tips at doorway frame 14: {attempts}. Widen the doorway or shorten the panels.")
    return attempts


def designs(cast):
    result = {}
    for person in cast:
        description = person.get("description", "").lower()
        spec = dict(coat="raincoat" in description, jewel="brooch" in description)
        if person["source"]["type"] == "maker":
            contour = person.get("contour",person["source"].get("contour"))
            if contour is not None:
                if contour not in ("round", "angular", "square", "oval"):
                    raise ValueError("Choose a round, angular, square or oval contour.")
                spec.update(contour=contour, glasses="glasses" in description,
                            bindi="bindi" in description, moustache=bool(re.search("mou?stache", description)))
            fitting = person.get("fitting", {})
            if not isinstance(fitting, dict) or fitting.keys() - FITTING.keys():
                raise ValueError("Use orbit_flatness, spring and coat_ease_mm for fitting.")
            spec.update({**FITTING, **fitting})
            for field, lo, hi in (("coat_ease_mm", 10, 55), ("orbit_flatness", 0, .8), ("spring", 0, 1)):
                if not formats.is_number(spec[field]) or not lo <= spec[field] <= hi:
                    raise ValueError(f"Choose {field} between {lo} and {hi}.")
        if "wing" in description and person["source"]["type"] == "maker":
            spec["tests"] = wings(6 if re.search(r"\b(six|6)[ -]wing", description) else 0)
        result[person["id"]] = spec
    return result


def compile_cut(plan, past=()):
    """Only shot dependencies enter the renderer. No private library or interview in job.json."""
    project = dict(formats.new_project(plan["title"]), style=plan["style"], characters=deepcopy(plan["cast"]))
    if not all((c.get("source") or {}).get("type") in ("maker", "build", "design") for c in project["characters"]):
        raise ValueError("Local director supports built rigs. Use Characters for imported models.")
    if not 1 <= len(project["characters"]) <= 16 or not plan["shots"]:
        raise ValueError("Use 1 to 16 actors and at least one shot.")
    if plan["limit"] is not None and (not formats.is_number(plan["limit"]) or plan["limit"] <= 0):
        raise ValueError("Choose a positive film length or leave it unlimited.")
    project["max_seconds"] = plan["limit"]
    for person in project["characters"]:
        if person["source"]["type"]=="maker":
            person["source"]["parts"] = {**default_parts(), **person["source"]["parts"]}
    specs = designs(project["characters"])
    workshop = {c["id"] for c in project["characters"] if c["source"]["type"] != "maker"}
    for key, place in plan["places"].items():
        if not formats.is_id(key):
            raise ValueError("Use a short ID for each place.")
        if place["kind"] not in ("bridge","gate","stage","ridge","woods","canal","clock","street"):
            raise ValueError("Choose a known base set, including street, bridge, gate, stage, ridge, woods, canal or clock.")
        problems = formats.check_setting(place["set"]) + world.check_models(place)
        if problems:
            raise ValueError(problems[0])
        recipes = place.get("recipes", {})
        if not isinstance(recipes, dict) or not recipes.keys() <= place.get("models", {}).keys():
            raise ValueError("Keep a matching model for each custom recipe.")
        for parts in recipes.values():
            sculta.recipe_forms(parts)
    for event in plan["events"]:
        if not formats.is_number(event["time"]):
            raise ValueError("Give each world change a numeric story time.")
        resolve(plan["places"][event["place"]], [], [], dict(place=event["place"], story_time=0, local=event["change"]))
    if "approach" in plan and plan["approach"] not in APPROACHES:
        raise ValueError("Choose a film production approach.")
    directions = {}
    pins = [(s["story_time"], s["visible"][-1]) for s in plan["shots"] if s["performance"] == "pin"]
    for shot in plan["shots"]:
        state = resolve(plan["places"][shot["place"]], list(past), plan["events"], shot)
        if shot.get("prop") not in (None,"lantern","stamp"):
            raise ValueError("Available hand props: lantern and stamp. Place simple set props under objects.")
        if (type(shot["frames"]) is not int or not formats.is_number(shot["turn"]) or abs(shot["turn"]) > 85
                or not formats.is_number(shot["gaze"]) or abs(shot["gaze"]) > 1
                or shot["performance"] not in ("turn", "catch", "pin", "cross", "rest")
                or type(shot["correction"]) is not bool or not isinstance(shot["dialogue"], str)):
            raise ValueError("Check integer frames, turn (±85°), gaze (±1), correction and performance.")
        if shot["performance"] in ("pin", "catch") and len(shot["visible"]) != 2:
            raise ValueError("Stage this interaction with two visible actors.")
        check_inserts(shot)
        check_press(shot, workshop)
        contact = shot.get("contact")
        rescue = shot.get("rescue")
        for pair in (contact, rescue):
            if pair is not None and (not isinstance(pair, dict) or set(pair) !=
                    ({"actor", "target", "side", "target_side", "kind"} | ({"phase"} if pair is rescue else set()))
                    or pair["actor"] == pair["target"] or not all(pair[k] in shot["visible"] for k in ("actor", "target"))
                    or any(pair[k] not in ("left", "right") for k in ("side", "target_side"))
                    or pair["kind"] not in ("wrist", "hand")):
                raise ValueError("Choose two visible contact roles and a side for each hand.")
        if contact and shot["performance"] != "catch":
            raise ValueError("Set the performance to catch for a hand or wrist contact.")
        if rescue and (rescue["phase"] not in ("slip", "reach", "grip", "recovery") or rescue["kind"] != "wrist"
                       or (rescue["phase"] == "grip" and (not contact or any(contact[k] != rescue[k] for k in contact)))):
            raise ValueError("Choose a valid wrist rescue phase and matching grip.")
        timing = shot.get("timing")
        if timing is not None and (not contact or contact["kind"] != "wrist"):
            raise ValueError("This timing sheet requires a wrist contact.")
        drawing_art = None
        if contact and contact["kind"] == "wrist":
            timing = wrist_sheet(shot["frames"]) if timing is None else timing
            check_sheet(timing, shot["frames"])
            target = next(c for c in project["characters"] if c["id"] == contact["target"])
            drawing_art = stamp(shot["drawing_art"] if "drawing_art" in shot else fitted_wrist(target, {}))
        approach = shot.get("approach", plan.get("approach"))
        if "approach" in shot and approach not in APPROACHES:
            raise ValueError("Choose a shot production approach or clear it to follow the film.")
        if ((rescue or shot["performance"] in ("pin", "catch")) and workshop.intersection(shot["visible"])
                or shot.get("prop") and shot["focus_on"] in workshop):
            raise ValueError("Hand contact requires maker rigs. Choose another gesture for a Workshop role.")
        effects = list(shot["effects"])
        if state["weather"] == "rain" and "rain" not in effects:
            effects.append("rain")
        row = {k: deepcopy(shot[k]) for k in ("id", "story_time", "camera", "focus_on", "visible", "marks", "actions",
               "expressions", "look", "sfx", "view", "begins", "light", "shows", "goes_on", "faces")
               if k in shot}
        if "view" in row:
            row.setdefault("begins", dict.fromkeys(shot["visible"], "stand"))
        compiled = dict(row, seconds=shot["frames"]/24, cinematic=True, effects=effects)
        project["shots"].append(compiled)
        if (voice := shot.get("voice")) is not None:
            if (not isinstance(voice,dict) or set(voice)!={"digest","actor","frame","seconds"}
                    or not isinstance(voice["digest"],str) or not re.fullmatch("[0-9a-f]{64}",voice["digest"])
                    or voice["actor"] not in shot["visible"] or not shot["dialogue"].strip()
                    or type(voice["frame"]) is not int or not 0<=voice["frame"]<shot["frames"]
                    or not formats.is_number(voice["seconds"]) or not 0<voice["seconds"]<=8):
                raise ValueError("Attach a local WAV to a visible speaker and give it dialogue and a start frame.")
            line = "voice_" + digest(shot["id"])[:20]
            take = dict(id="local", file=f"audio/{voice['digest']}.wav", mouth=f"mouth/{line}.json",
                        seconds=voice["seconds"])
            project["lines"].append(dict(id=line, who=voice["actor"], direction="neutral",
                                         text=shot["dialogue"], meaning=shot["dialogue"], sound=None,
                                         takes=[take], take=take["id"]))
            compiled.update(line=line,line_start=voice["frame"]/formats.FPS)
        controls = {k: shot[k] for k in ("performance", "turn", "gaze", "correction", "dialogue")}
        if shot.get("aerial"):
            attacks = [a for a in shot["actions"] if motion.ACTIONS.get(a["move"], {}).get("kind") == "attack"]
            if (shot["aerial"] is not True or len(shot["visible"]) != 2 or workshop.intersection(shot["visible"])
                    or len(attacks) != 1 or not attacks[0].get("target") or "begins" not in row
                    or shot.get("goes_on") is not None):
                raise ValueError("An aerial shot needs one attack between two maker actors.")
            strike = attacks[0]
            apex = strike["start"] + motion.ACTIONS[strike["move"]]["contact"]
            if apex < .43 or apex+.43+4/formats.FPS > compiled["seconds"]:
                raise ValueError("Leave enough frames for takeoff and landing around the aerial strike.")
            controls["aerial"] = True
        for key, value in (("contact", contact), ("rescue", rescue), ("timing", timing), ("approach", approach),
                           ("drawing_art", drawing_art), ("inserts", shot.get("inserts")), ("press", shot.get("press"))):
            if value is not None:
                controls[key] = deepcopy(value)
        if shot.get("establish") is True:
            controls["establish"] = True
        if "angle" in shot:
            if not formats.is_number(shot["angle"]) or abs(shot["angle"]) > 60 or not (rescue or shot.get("press")):
                raise ValueError("Choose an action camera angle between -60 and 60 degrees.")
            controls["angle"] = shot["angle"]
        locks = shot.get("locks", [])
        if not isinstance(locks, list) or any(item not in ("camera", "marks", "pose") for item in locks):
            raise ValueError("Supported shot locks are camera, marks and pose.")
        if locks:
            controls["locks"] = locks.copy()
        wardrobe = {k: dict(specs[k]) for k in shot["visible"]}
        for key in workshop.intersection(wardrobe):
            wardrobe[key].update(scatter=match(shot.get("beat",""),{"out":"scatter|dispers|burst",
                                               "in":"regroup|reassembl|reform|gather"},"cycle"))
        for time, recipient in sorted(pins, reverse=True):
            if recipient in wardrobe:
                wardrobe[recipient]["jewel"] = shot["story_time"] > time
        directions[shot["id"]] = dict(controls, prop=shot.get("prop"), world=state, wardrobe=wardrobe, version=RENDER_VERSION)
    # Ground impacts belong to a location and a story instant, regardless of edit order.
    sources = [s for s in plan["shots"] if "ground_break" in s["effects"]]
    for shot in plan["shots"]:
        if not sources or shot["local"].get("damage") is False:
            continue
        restored = max((e["time"] for e in [*past, *plan["events"]] if e["place"] == shot["place"]
                        and e["time"] <= shot["story_time"] and e["change"].get("damage") is False),
                       default=-math.inf)
        earlier = [s for s in sources if s["place"] == shot["place"]
                   and restored <= s["story_time"] < shot["story_time"]]
        if earlier:
            directions[shot["id"]]["rubble_from"] = [s["id"] for s in sorted(earlier, key=lambda s: s["story_time"])]
    link_fights(plan["shots"], directions)
    total = sum(s["frames"] for s in plan["shots"])
    if plan["limit"] is not None and total > formats.FPS * plan["limit"]:
        raise ValueError(f"{total} frames exceed the limit. Split before {plan['shots'][len(plan['shots'])//2]['id']} or revise timing.")
    problems = formats.check_project(project)
    if problems:
        raise ValueError("\n".join(problems))
    return project, directions


def link_fights(shots, directions):
    """Keep the last pair's solved floor positions through reactions and the next exchange."""
    source = previous = None
    # A replay shares its own clock and starting marks with its original take.
    takes = {s["id"] for pair in zip(shots, shots[1:]) if pair[1].get("goes_on") is not None for s in pair}
    for shot in sorted(shots, key=lambda s: s["story_time"]):
        notes = directions[shot["id"]]
        if previous and (shot["place"] != previous["place"] or shot["story_time"] != previous["story_time"] + 1):
            source = None
        previous = shot
        if (shot["id"] in takes or not shot.get("view") or "marks" in notes.get("locks", ())
                or shot["performance"] not in ("rest", "turn") or shot.get("prop") or notes.get("press")
                or len(shot["visible"]) > 2 or shot["local"].get("damage") is False):
            source = None
            continue
        attack = "contact_cut" in shot["effects"] and len(shot["visible"]) == 2
        if source:
            # A manual reblock, a new pair or a move away ends the run. Never use
            # a crater as a proxy for an actor. A repaired set breaks the link too.
            standing = all(a["move"] in ("guard", "rise") for a in shot["actions"])
            if (not (attack or standing)
                    or ("ground_break" in source["effects"] and source["id"] not in notes.get("rubble_from", ()))
                    or any(name not in source["marks"] or any(shot["marks"][name][k] != source["marks"][name][k]
                           for k in ("x", "y")) for name in shot["visible"])):
                source = None
            elif not (attack and "impact_frame" in source["effects"]):
                notes["positions_from"] = source["id"]
        if attack:
            source = shot


def timeline(shots):
    start = 0
    for shot in shots:
        yield start, start + shot["frames"], shot
        start += shot["frames"]


def changes(old, new, past=()):
    before, after = compile_cut(old, past), compile_cut(new, past)

    def rows(cut, compiled):
        project, controls = compiled
        cast = {c["id"]: c for c in project["characters"]}
        resolved = {s["id"]: s.get("look", project["style"]) for s in project["shots"]}
        rows = {s["id"]: (a, b, s, resolved[s["id"]], controls[s["id"]], [cast[k] for k in s["visible"]])
                for a, b, s in timeline(cut["shots"])}
        return rows
    left, right = rows(old, before), rows(new, after)
    keys = dict.fromkeys([*left, *right])
    changed = {k for k in keys if left.get(k) != right.get(k)}
    for s in sorted(new["shots"], key=lambda s: s["story_time"]):
        if changed.intersection(staging_sources(after[1][s["id"]])):
            changed.add(s["id"])
    # Retiming one section of a continuous take also changes its earlier run-up.
    from ..shared.job import takes
    for cut in (before[0], after[0]):
        clocks = takes(cut["shots"])
        affected = {clock[3] for key, clock in clocks.items() if key in changed and clock[3]}
        changed.update(key for key, clock in clocks.items() if clock[3] in affected)
    return [k for k in keys if k in changed]


def design_review(cast):
    """Search the maker catalogue, sculpt anchors and tested motion recipes locally."""
    report = []
    for person in cast:
        name = person["name"]
        if (person.get("source") or {}).get("type") != "maker":
            source = person.get("source") or {}
            if source.get("type") == "build":
                motions = sorted({bone["motion"] for bone in source["plan"]["bones"]})
                report.append(f"{name} · constructed rig with {', '.join(motions)}. Check movement on the board.")
            else:
                report.append(f"{name} uses an existing design. New tailoring needs a maker rig.")
            continue
        description = person.get("description", "").lower()
        supported = set("male female man woman girl boy long short hair blond silver black auburn curls buns topknot red blue green yellow white scarf cape belt gloves shoulder armour raincoat brooch six 6 wings horns horn tail and a with in".split())
        supported.update("swordsman coat".split())
        supported.update(formats.CATALOGUE["parts"]["pieces"])
        other = sorted(set(re.findall(r"[\w]+", description)) - supported)
        if other:
            report.append(f"{name} · no verified part or sculpt for {', '.join(other)}. Review the nearest maker design.")
        if "wing" in description:
            try:
                tests = designs([person])[person["id"]]["tests"]
                history = ", ".join(f"{attempt['fold']}° ({attempt['clearance']:+.3f} m)" for attempt in tests)
                report.append(f"{name} · six panels, hinge sweep at doorway {history}. Verify silhouettes on the board.")
            except ValueError as error:
                report.append(f"{name} · {error}")
    return report


def continuity_notes(plan, past):
    """Show the context of each cut, including the story-time state of each set."""
    _, notes = compile_cut(plan, past)
    lines = []
    previous = None
    for start, end, s in timeline(plan["shots"]):
        state = notes[s["id"]]["world"]
        items = ", ".join(f"{key} {xyz}" for key,xyz in state["objects"].items())
        direction = " · flashback" if previous and previous["story_time"] > s["story_time"] else ""
        sources = notes[s["id"]].get("rubble_from", ())
        if sources:
            direction += " · landing damage from " + ", ".join(sources)
        if origin := notes[s["id"]].get("positions_from"):
            direction += f" · positions from {origin}"
        if previous:
            for actor in set(s["marks"]) & set(previous["marks"]):
                old, new = previous["marks"][actor], s["marks"][actor]
                if previous["place"] == s["place"] and abs(old["x"]-new["x"]) > .75:
                    name = next(c["name"] for c in plan["cast"] if c["id"] == actor)
                    direction += f" · check {name}'s position"
        lines.append(f"{s['id']}  [{start}, {end})  {s['camera']}  ·  time {s['story_time']}  "
                     f"{state['set']['name']}  {state['season']}  {state['weather']}  "
                     f"{'damaged' if state['damage'] or sources else 'intact'} {items}{direction}")
        previous = s
    return lines


def retime(plan, index, frames, keep_length):
    """Balance a fixed cut against neighboring shots, in nearest-first order."""
    draft = deepcopy(plan)
    shot = draft["shots"][index]
    delta = frames - shot["frames"]
    shot["frames"] = frames
    if keep_length:
        for i in sorted(range(len(draft["shots"])), key=lambda i: abs(i-index)):
            if i == index or not delta:
                continue
            nearby = draft["shots"][i]
            change = min(nearby["frames"]-24,max(delta,nearby["frames"]-192))
            nearby["frames"] -= change
            delta -= change
        if delta:
            raise ValueError("The other shots cannot absorb this change. Allow a different running time or split the cut.")
    for before, after in zip(plan["shots"], draft["shots"]):
        retime_tracks(after, before["frames"], after["frames"])
    return draft


def manual_reference():
    """Fixed technical lookup. Never give the HTTP client project data or follow redirects."""
    from http.client import HTTPSConnection, HTTPException
    path = "/manual/en/latest/animation/constraints/transform/limit_rotation.html"
    client = HTTPSConnection("docs.blender.org", timeout=3)
    try:
        client.request("GET", path, headers={"Accept": "text/html"})
        response = client.getresponse()
        if response.status == 200 and b"Limit Rotation" in response.read(196608):
            return "Blender Manual · Limit Rotation. For hinged parts, check local rotation limits on the parent bone. https://docs.blender.org" + path
    except (HTTPException, OSError):
        pass
    finally:
        client.close()
    return "Blender Manual unavailable. The local rig and design remain editable."
