"""The set designer: turns the words of a scene into the place where it happens.

One request describes the whole place with the words of shared/place.py. Then everything for which there is no word gets a request of its own and is
built from simple forms. The model never says where something stands in metres. The answers are only ever data that is checked, never code.
"""

import colorsys
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

from .. import sculta
from ..shared import effect, formats, place
from ..shared.formats import _list, _number, _object, _one_of
from ..shared.layout import belongs
from .client import SarvamError, UncertainCharge
from .director import PlanError, _ask

AT_ONCE = 3
AIR_SHAPES = ("flake", "petal", "leaf", "feather", "paper", "ember", "star", "bubble", "puff")


def _patient(task):
    """Several requests at once can be too many. Then one of them waits a little."""
    for wait in (2.5, 6, None):
        try:
            return task()
        except SarvamError as error:
            if isinstance(error, UncertainCharge) or wait is None or "Too many requests" not in str(error):
                raise
            time.sleep(wait)


def _menu(words):
    """A list of words for the model, with what they mean where that is not clear."""
    return "; ".join(f"{word} ({what})" if what else word for word, what in words.items()) if isinstance(words, dict) else ", ".join(words)


def _things():
    return "; ".join(f"{name} ({what})" if what else name for name, (what, *_) in place.THINGS.items())


RULES = f"""You are the set designer of an anime film. You read a scene and design the place where it happens, as rich and as beautiful as the painted backgrounds of a great anime film. A 3D renderer builds exactly what you write. Answer only in the given JSON format.

How to design it:
- First write picture: the place as you see it, in plain words. What stands close, what is behind the actors, what lies far away, which light falls from where, which three or four colours carry it. Then named: every thing, plant and building of the place that the scene names.
- Everything in named has to be there again as a plant, a building, a thing or an own thing, with the number and the colour that the scene says: the train at the platform, the three windows of the room, the goal of the football ground. Add what such a place usually has, so that it looks lived in and nobody could mistake it for another place. Invent nothing that contradicts the scene or its time and country.
- The place surrounds the actors, and the camera looks in many directions. So put something at the back, on both sides, all round and far away. Nothing may be empty: a room has furniture and things on all four walls (front is the wall behind the audience, with the door or a shelf), a landscape has plants close by, trees or rocks at some distance and a horizon.
- Choose it for this film: its own kinds of plants, its own houses, its own colours. Do not decorate every film alike.
- because: copy the words of the scene that ask for it, or name the kind of place that always has it, for example "classroom".
- Never list the characters, their clothes, or an object that somebody holds or carries. Those are made elsewhere.

The place as a whole:
- space: {_menu(place.SPACES)}.
- size: how much room there is: {', '.join(place.SIZES)}. Quiet scenes of one or two people indoors are small or normal.
- age: {_menu(place.AGES)}. Nothing modern stands in an old place.
- time: {_menu(place.TIMES)}.
- light and shadow: the colour of what the light falls on, and of what lies in shadow. A warm light has a cool shadow, and the other way round. By day the light is nearly white. Never very dark.
- top and low: the colour of the sky above and at the horizon, exactly as it looks at that time. haze: 0 is clear air, 1 is thick mist.
- clouds: {_menu(place.CLOUDS)}. cloud_colour. disc: what stands in the sky. stars.
- floor: {_menu(place.GROUNDS)}. ground is its colour, second the colour of its joints, patches or bare spots. relief: {_menu(place.RELIEFS)}, only for open land. marks: {_menu(place.MARKS)}. snow: 0 to 1, how much of it lies on everything. wet: true if it rains or has just rained, then the ground mirrors the lights.
- edge: what closes a yard, a roof, a platform or a bridge: {_menu(place.EDGES)}. For other spaces none.
- wall, wall_colour, wall_low (the lower part of the wall, the same colour if it is not painted differently), trim (frames, skirting, beams) and ceiling: {_menu(place.CEILINGS)}. They only count in a room, a hall or a cave. wall is {', '.join(place.WALLS)}.
- sun: from which side the light comes, in degrees: -70 is from the left, 0 from the audience, 70 from the right.
- style of the lines: outline and rim colours, saturation, threshold of the shadow, bloom (0 to .4, more only for magic and neon), hold 1.

All colours of things are their natural colours in daylight, as #rrggbb: a red box is red, also at night. The app adds the light of the time. The colours belong together: two or three main colours, one accent. The actors must stand out: behind them nothing large has the main colour of their clothes, hair or fur.

plants, up to {place.MOST['plants']} kinds. They are grown from your description, so any plant is possible, also one that does not exist. Only plants, never crystals, stones or cables:
- form: {_menu(place.FORMS)}. shape for trees and bushes: {', '.join(place.SHAPES)}. height in metres.
- leaf: {', '.join(place.LEAVES)}. leaf_colour, leaf_second (young or dry leaves), stem_colour. flower: {_menu(place.FLOWERS)}, also for blossom and fruit on trees. fullness: 0 to 1.
- amount: one, few, some, many, or carpet, which covers the ground with thousands. A meadow is a carpet of grass, and flowers in it are a second carpet.

buildings, up to {place.MOST['buildings']} kinds, for a street, a yard, or behind a roof or a garden. Each is built from your description:
- storeys, width in metres, walls ({', '.join(place.WALLS)}), colour, trim (frames and edges), roof ({_menu(place.ROOFS)}), roof_colour, windows ({_menu(place.WINDOWS)}), extras: {_menu(place.EXTRAS)}. count: how many of this kind.

things, 6 to {place.MOST['things']}, each with one of these words, a count, a size (1 is normal), its two colours: {_things()}.

own: up to {place.MOST['own']} things that the scene names and for which there is no word above, or one that makes this place special. Put requested unfamiliar props here, keeping their names and distinctive details. Do not silently replace them with a similar stock item. look says shape, openings, parts, materials and colours so exactly that somebody can build it. width, depth and height in metres. Never use own for something that has a word, for a being, or for the moon, the sky, light, smoke or cables.

air: up to {effect.MOST_AIR} kinds of small things that are in the air of this place all the time and bring it to life: falling snow, petals or dry leaves in the wind, dust in the light of a window, fireflies, embers over a fire, ash, mist over the ground. Choose one if the scene names it, or if the place, the time and the season clearly have it. Never rain, which has its own field. Quiet and natural, seldom many.
- name. shape: {_menu({name: what for name, what in effect.SHAPES.items() if name in AIR_SHAPES})}. Mist and smoke are puff. moves: falls, drifts (past, with the wind), rises, swirls or hangs (floats and glitters). at: air, or ground for mist and what blows over the floor. colour, second, glows (fireflies and embers), size, amount, speed.

far, up to {place.MOST['far']}: {_menu(place.FAR)}, with colour, height and snow on it. Only what one can see from there. A closed room without a view has none.

where: {_menu(place.WHERE)}."""


def effect_schema(places, shapes=tuple(effect.SHAPES)):
    """The words of one kind of thing that flies. places: where it can come from."""
    text, colour = {"type": "string", "minLength": 1, "maxLength": effect.LONGEST}, {"type": "string", "pattern": f"^{effect.COLOUR.pattern}$"}
    words = {**effect.FIELDS, "at": places, "shape": shapes}
    return _object(**{name: text if rule is None else {"type": "boolean"} if rule is bool else _one_of(rule) if isinstance(rule, tuple) else colour for name, rule in words.items()})


def schema():
    """The fixed answer format of the set designer."""
    colour = {"type": "string", "pattern": f"^{place.COLOUR.pattern}$"}
    text = {"type": "string", "minLength": 1, "maxLength": place.LONGEST_WORDS}

    def field(rule, whole=False):
        if rule is None:
            return text
        if rule is bool:
            return {"type": "boolean"}
        if callable(rule):
            return colour
        if isinstance(rule, tuple) and rule and rule[0] is list:
            return _list(_one_of(rule[1]), 0, 5)
        if isinstance(rule, tuple) and rule and place.is_number(rule[0]):
            return _number(*rule) | ({"type": "integer"} if whole else {})
        return _one_of(rule)
    rows = {group: _list(_object(**{name: field(rule, name in ("count", "storeys")) for name, rule in fields.items()}), 0, place.MOST[group]) for group, fields in place.FIELDS.items()}
    rows["own"]["items"]["properties"]["look"] = {**text, "maxLength": place.PROP_DESCRIPTION}
    whole = {name: field(rule) for name, rule in place.WHOLE.items()}
    art = _object(outline=colour, rim=colour, **{name: _number(*limits) for name, limits in formats.ART.items()})
    art["properties"]["hold"]["type"] = "integer"
    return _object(picture={"type": "string", "minLength": 1, "maxLength": 900}, named=_list(text, 0, 14), name=text, **{key: whole[key] for key in ("space", "size", "age", "time", "light", "shadow")}, top=colour, low=colour, **{key: whole[key] for key in ("haze", "clouds", "cloud_colour", "disc", "stars")},
                   floor=_one_of(place.GROUNDS), ground=colour, **{key: whole[key] for key in ("second", "relief", "marks", "snow", "wet", "edge", "edge_colour", "wall", "wall_colour", "wall_low", "trim", "ceiling")}, sun=_number(-70, 70), art=art, **rows, air=_list(effect_schema(effect.AIRY, AIR_SHAPES), 0, effect.MOST_AIR))


OWN_RULES = """You build one thing for the set of an anime film from simple forms. Output one compact plan, no code. Centimetres. Original design, no brand, no writing.
x goes to the right, y away from the audience, z up. If it stands, the middle of its foot is at [0,0,0] and nothing is below z=0. Its front looks to -y. If it hangs from above, it is fastened at [0,0,0] and everything has negative z. If it hangs on a wall, the wall is at y=0 and everything has negative y.
First write construction: which large parts it has, how high each one stands, what carries what, and which three colours it has. Then the forms:
- box: points=[[centreX,centreY,centreZ],[halfX,halfY,halfZ]]. ball: the same, for eggs and spheres.
- tube: points=[[x,y,z,radius],...], 2 to 16 of them: a bar, pipe, rope, bone, branch, horn or cable, also bent and tapered.
- turned: points=[[radius,z,0],...], 3 to 16 from bottom to top: everything round that stands upright in the middle, such as pots, domes, vases, columns, bells, tyres that lie flat.
- wheel: points=[[centreX,centreY,centreZ],[radius,halfThickness,0]]: a disc that stands on its edge and looks to the front, such as a wheel, a clock face, a target, a shield, a gong.
- plate: points=[[x,y,z],...], 3 to 16 corners of a flat shape that looks to the front, all with the same y: gables, sails, fins, leaves, cloth.
- paint: matte for wood, stone, clay and cloth, gloss for lacquer and glazed things, metal, glass for windows, light for everything that glows by itself. colour as #rrggbb in daylight, with clear contrast between the parts.
- copies and step: the form repeated, each time moved by step. 1 and [0,0,0] for a single one.
- ring true: the copies stand in a circle round the axis x=0, y=0, so put the form beside the middle, at the radius of the circle: spokes, petals, columns, stones round a fire.
- mirror true: a second one on the other side of x=0, for legs, handles, horns, eyes.
Use 6 to 26 forms. First the large shape that makes it recognisable from ten metres, then its parts, then a few details in a second and third colour. All parts touch or overlap. Real proportions. No ground, no person.
Example, a bunch of bananas that hangs from above, 40 wide and 80 high: tube [[0,0,0,1.5],[0,0,-70,2]] matte #7a5a34 for the stalk. For each of four rows one tube with ring true and copies 9 beside the stalk, for the first [[4,0,-16,1.5],[13,0,-22,2.4],[18,0,-12,2.2],[18,0,-4,0.8]] #e8c23a, for the next rows the same 14 lower and a little smaller, the last one #9ab03c. turned [[0.5,-80,0],[4,-76,0],[5,-70,0],[1.5,-64,0]] #7a2f3c for the flower at the end.
Example, a cart: box for the floor at wheel height, wheel with mirror false and copies 2 and a step along y for the two wheels, tubes for the shafts, boxes with copies for the boards."""


def own_schema(extra_shapes=()):
    colour = {"type": "string", "pattern": f"^{place.COLOUR.pattern}$"}
    size = {"type": "number", "minimum": -4000, "maximum": 4000}
    form = _object(shape=_one_of((*place.FORMED, *extra_shapes)), paint=_one_of(place.PAINTS), colour=colour, points=_list(_list(size, 3, 4), 2, 16), copies=_number(1, 40) | {"type": "integer"}, step=_list(size, 3, 3), ring={"type": "boolean"}, mirror={"type": "boolean"})
    return _object(construction={"type": "string", "minLength": 1, "maxLength": 500}, forms=_list(form, 1, place.MOST_FORMS))


def _design_key(row):
    return tuple(row[key] for key in ("name", "look", "width", "depth", "height", "where"))


def build_own(sarvam, row, where, notes=None):
    """The forms of one thing that has no word. row: the description from the place."""
    forms = sculta.design(sarvam, ("set", where, *_design_key(row)),
                          lambda warnings: _build_own(sarvam, row, where, warnings), notes, row["name"])
    if notes is not None:
        notes.extend(f"{row['name']}: {note}" for note in sculta.assembly_notes(forms))
    return forms


def _build_own(sarvam, row, where, notes):
    enabled = sculta.PROGRAM.is_file()
    def build(answer):
        warnings = []
        try:
            parts = sculta.set_parts(answer["forms"])
            forms = sculta.bake(parts, warnings=warnings)
        except ValueError as error:
            return None, [str(error)]
        problems = place.check_forms(forms)
        if not problems and any(f["shape"] == "sculta" for f in forms):
            sculta.seat_glass(parts, forms)
            problems = place.check_forms(forms)
        if not problems:
            notes.extend(warnings)
        return forms, problems
    hangs = "It hangs from above." if row["where"] == "above" else "It hangs on a wall." if row["where"].startswith("wall") and row["depth"] < .5 else "It stands on the ground."
    return _ask(sarvam, "own", own_schema(sculta.SHAPES if enabled else ()), [{"role": "system", "content": OWN_RULES + (sculta.RULES if enabled else "")},
                                              {"role": "user", "content": f"{row['name']}, for this place: {where}\n{row['look']}\nIt is {row['width'] * 100:.0f} cm wide, {row['depth'] * 100:.0f} cm deep and {row['height'] * 100:.0f} cm high. {hangs}"}], build, 4600)


# These only belong into some places. Without one of the words in the scene they are a mistake.
ONLY_FOR = {
    "train": r"train|railway|station|platform|metro|\brails?\b", "torii": r"japan|shrine|kyoto|tokyo|samurai|ninja|torii|shinto", "stone_lantern": r"japan|shrine|kyoto|tokyo|samurai|ninja|zen|dojo|temple|garden|lantern", "goal": r"football|soccer|goal|hockey|pitch|sport",
    "hoop": r"basketball|sport|school|court|street ?ball", "throne": r"throne|king|queen|emperor|palace|castle|prince|royal|demon lord", "treasure": r"treasure|gold|jewel|hoard|pirate|dragon", "cage": r"cage|prison|bird|zoo|captive|circus|dungeon", "cauldron": r"cauldron|witch|potion|kettle|\bcook|stew|magic|camp",
    "bones": r"bone|skeleton|skull|remains|fossil|dinosaur|desert|dead", "gravestone": r"grave|cemetery|tomb|churchyard|funeral|undead|zombie|ghost", "planet": r"planet|space|orbit|galaxy|\bmoons?\b.*\bsky|alien|star ?ship|other world|sci-?fi", "crystal": r"crystal|gem|magic|cave|mine|ice|fantasy|alien",
    "waterfall": r"waterfall|falls|cascade|gorge|jungle|rainforest|spring", "windmill": r"windmill|mill\b|dutch|holland", "lighthouse": r"lighthouse|coast|\bsea\b|harbou?r|beach|island|cliff|ocean", "ship": r"\bships?\b|sail|harbou?r|\bsea\b|pirate|port\b|ocean|coast", "boat": r"boat|lake|river|\bsea\b|harbou?r|fish|beach|shore|canal|ocean|island|pond",
    "snow_heap": r"snow|winter|\bice|frost|cold|north|blizzard", "icicles": r"snow|winter|\bice|frost|cold|blizzard|cave", "pumpkins": r"pumpkin|autumn|harvest|halloween|farm|field|market", "altar": r"altar|temple|church|shrine|ritual|sacrifice|cult|pray|ruin", "bell": r"\bbells?\b|temple|shrine|monaster|church",
    "weapon_rack": r"sword|weapon|dojo|armou?r|castle|warrior|knight|samurai|guard|training|soldier|smith|fight|duel", "drum": r"drum|festival|music|band|temple|ritual|parade|dance|concert|wedding", "tent": r"tent|camp|circus|desert|nomad|expedition", "campfire": r"fire|camp|bonfire|night|wild", "statue": r"statue|temple|palace|museum|park|ruin|monument|god|shrine|square|castle|garden",
    "rickshaw": r"rickshaw|india|mumbai|delhi|jaipur|kolkata|chennai|bangalore|bengaluru|pune|kerala|tuk|bangkok|dhaka|lahore|colombo|street|city", "neon_sign": r"neon|night|bar\b|club|city|street|alley|tokyo|cyber|market|shop", "balloons": r"balloon|party|birthday|fair|festival|carnival|circus|park",
    "kites": r"kite|wind|festival|jaipur|roof|beach|spring", "hay": r"\bhay\b|farm|barn|field|stable|harvest|village", "console": r"space|ship|control|station|lab|sci|bridge|robot|future|machine|cockpit|power", "machine": r"machin|factor|workshop|engine|space|ship|lab|robot|mill|power|steam|industr|garage|mine",
}
OLD_EXTRAS = ("aircon", "antenna", "tank", "cables", "pipes")
WET = r"\b(?:rain\w*|wet|puddles?|drizzl\w*|storm\w*|monsoon|downpour|flood\w*|damp)\b"


COLOURS = {"red": "#b03028", "blue": "#2f5a9a", "green": "#3f7a48", "yellow": "#e0b030", "orange": "#d87a2c", "white": "#eceae2", "black": "#2a2a2e", "brown": "#7a5236", "grey": "#8a8c8e", "gray": "#8a8c8e", "pink": "#e08aa8", "purple": "#6a4a90", "golden": "#d8ac48", "silver": "#b8bec6"}


def _coloured(phrase):
    """The colour in words such as "a long dark blue train", or None."""
    found = re.search(rf"\b(dark |light |pale |bright )?({'|'.join(COLOURS)})\b", phrase, re.I)
    if not found:
        return None
    factor = {"dark ": .55, "light ": 1.35, "pale ": 1.45}.get((found[1] or "").lower(), 1.0)
    return "#" + "".join(f"{min(245, round(int(COLOURS[found[2].lower()][i:i + 2], 16) * factor)):02x}" for i in (1, 3, 5))


def _quiet(colour):
    """The colour of a large surface. A strong one, such as red tiles in the evening sun, would shout louder than the actors."""
    hue, strong, bright = colorsys.rgb_to_hsv(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    return "#" + "".join(f"{round(255 * c):02x}" for c in colorsys.hsv_to_rgb(hue, min(strong, STRONGEST / max(bright, .01)), bright))


STRONGEST = .36  # of the colour of a large surface, saturation times brightness
SAME = {"desks": "school_desk", "lamps": "old_lamp", "lamp posts": "old_lamp", "street lamps": "street_lamp", "bookcase": "bookshelf", "bookshelves": "bookshelf", "shelves": "shelf", "goalposts": "goal", "couch": "sofa", "benches": "bench", "taxi": "car", "tuk-tuk": "rickshaw", "auto-rickshaw": "rickshaw"}
LAMPS = {"old_lamp", "street_lamp", "oil_lamps", "hanging_lamp", "floor_lamp", "table_lamp", "wall_lamp", "lanterns", "bulbs", "stone_lantern", "floodlights", "chandelier"}
NO_THING = r"\b(?:moon|sun|clouds?|sky|rainbow|rain|snow|fog|mist|haze|smoke|(?:moon|sun|star|day)light|shadows?|reflections?|cables?|wires?|power lines?)$|^(?:\w+ )?stars$"  # the sky and the air have their own words, and cords too
# These words often mean something else: he swings the sword, a light in the chest of the robot, all is well, she trains, they fence.
DOUBTFUL = frozenset("chest train fence goal statue crystal log scroll hoop cart stall banner tent hay fan bricks steps swing slide well speaker drum screen books papers torch dish basket sacks machine console column arch globe fruit door doors bed table chair stool counter mirror picture candles bottles bell car boat ship planet rock cage treasure bones".split())
BEHIND = r"\b(?:at|with|of|on|in|and|under|behind|above|over|near|beside|by|from|that|which|for|to|along|against)\b"  # "the blue train at the platform" is a train
NUMBERS = {word: n for n, word in enumerate("one two three four five six seven eight nine ten".split(), 1)}


def _forgotten(answer, things, text):
    """What the scene names and the model has left out, such as the train of a platform. Whoever writes "a long dark blue train" wants to see one."""
    there, out = {row["what"] for row in things}, []
    others = " ".join(row["name"] for group in ("plants", "buildings", "own") for row in answer[group]).lower()
    words = {**{name.replace("_", " "): name for name in place.THINGS}, **SAME}
    for word, name in words.items():
        found = re.search(rf"((?:[\w-]+ ){{0,6}})\b{re.escape(word)}{'' if word.endswith('s') else '(e?s)?'}\b", text.lower())
        if not found or name in there or name in LAMPS and there & LAMPS or re.search(rf"\b{re.escape(word)}", others):
            continue
        if name in DOUBTFUL and not any(re.split(BEHIND, phrase.lower())[0].strip().rstrip("s").endswith(word.rstrip("s")) for phrase in answer["named"]):
            continue  # the model has understood it as something else
        before, hangs = found[1], place.THINGS[name][4]
        if re.search(r"\b(?:no|without|not|never)\b", " ".join(before.split()[-3:])):
            continue
        many = next((NUMBERS[one] for one in reversed(before.split()[-4:]) if one in NUMBERS), 3 if word.endswith("s") or found.lastindex > 1 else 1)
        there.add(name)
        out.append({"what": name, "where": "wall_back" if hangs == "w" else "above" if hangs == "a" else "back", "count": min(many, 10), "size": 1.0, "colour": _coloured(before) or "#8a7a66", "second": "#d8c8a0", "because": found[0].strip()[-place.LONGEST_WORDS:]})
    return out


def settle(answer, text, whole=True):
    """The answer of the model as the setting of a film. What contradicts the scene, or cannot be there, is left out or put right.

    text: everything that the user and the story say. whole: add what the scene names and the model has left out. Not after a change, or what the user has just taken away would come back."""
    made = {key: answer[key] for key in (*place.WHOLE, *place.FIELDS)}
    if whole:
        made["painted"] = True
    fits = lambda name: (name not in ONLY_FOR or bool(re.search(ONLY_FOR[name], text, re.I))) and not (old and name in place.MODERN and not re.search(rf"\b{name.replace('_', '.?')}", text, re.I))
    old, indoors = made["age"] == "old", made["space"] in place.INDOORS
    things = [{**row, "count": max(1, round(row["count"]))} for row in [*(_forgotten(answer, made["things"], text) if whole else ()), *made["things"]][:place.MOST["things"]] if fits(row["what"])]
    room, left = [], 90
    for row in things:
        if left > 0:
            room.append({**row, "count": min(row["count"], left)})
            left -= row["count"] if row["what"] not in ("oil_lamps", "books", "papers", "candles") else row["count"] // 3
    room = [row for row in room if belongs(row["what"], made["space"], made["edge"])]
    if made["space"] == "room" and room and not any(row["what"] == "door" for row in room) and len(room) < place.MOST["things"]:  # nobody has come in through the wall
        room.append({"what": "door", "where": "front", "count": 1, "size": 1.0, "colour": made["trim"], "second": made["wall_low"], "because": "every room has a door"})
    houses = []
    for row in made["buildings"]:
        row = {**row, "storeys": max(1, round(row["storeys"])), "count": max(1, round(row["count"])), "extras": list(dict.fromkeys(row["extras"]))}
        if old:
            row |= {"storeys": min(row["storeys"], 7), "windows": {"grid": "square", "strip": "square"}.get(row["windows"], row["windows"]), "walls": {"glass": "stone", "concrete": "plaster", "metal": "wood"}.get(row["walls"], row["walls"]), "extras": [extra for extra in row["extras"] if extra not in OLD_EXTRAS]}
        houses.append(row)
    names = {row["what"].replace("_", " ") for row in made["things"]}
    own = [{**row, "count": max(1, round(row["count"]))} for row in made["own"] if row["name"].strip().lower() not in names and not re.search(NO_THING, row["name"].strip(), re.I)]
    most = {"grass": 2.6, "herb": 4.0, "fern": 2.5, "bush": 4.0, "mushroom": 8.0, "lily": 1.6, "cactus": 8.0, "vine": 5.0}
    plants = [{**row, "height": min(row["height"], most.get(row["form"], 30.0))} for row in made["plants"]]
    if indoors and not any(row["what"] in ("window", "door", "porthole") for row in room) and made["ceiling"] not in ("none", "glass"):  # nobody can look out
        made["far"], houses, plants = [], [], [row for row in plants if row["where"] != "far" and row["height"] < 3]
    if made["space"] not in ("yard", "roof", "platform", "bridge"):
        made["edge"] = "none"
    elif made["space"] == "roof" and made["edge"] in ("none", "houses", "trees", "rocks"):
        made["edge"] = "parapet"
    elif made["space"] == "bridge" and made["edge"] in ("none", "houses", "trees", "rocks", "hedge"):
        made["edge"] = "railing"
    floor, dark = answer["floor"], made["time"] in place.DARK
    if made["snow"] > .55 and not indoors and floor in ("grass", "earth", "leaves", "gravel"):
        floor = "snow"
    if floor == "snow":
        made["snow"] = max(made["snow"], .7)
    made["wet"] = bool(made["wet"] and re.search(WET, text, re.I))
    if made["time"] not in ("night", "moonlight", "dusk", "dawn"):
        made["stars"] = False
    if dark and made["disc"] == "sun" and made["time"] != "dusk":
        made["disc"] = "moon"
    sun = float(answer["sun"])
    sides = {row["where"] for row in room if row["what"] in ("window", "porthole")}
    if indoors and sides & {"wall_left", "left"} and not sides & {"wall_right", "right"}:
        sun = min(sun, -48.0)  # the light comes in where the windows are
    elif indoors and sides & {"wall_right", "right"} and not sides & {"wall_left", "left"}:
        sun = max(sun, 48.0)
    air = [effect.settle(row) for row in answer.get("air", ()) if not effect.is_rain(row)]
    if air := [row for row in air if row["at"] in effect.AIRY][:effect.MOST_AIR]:
        made["air"] = air
    made |= {"things": room, "buildings": [{**row, "colour": _quiet(row["colour"])} for row in houses], "plants": plants, "own": own, "picture": answer["picture"].strip()[:900]}
    made |= {part: _quiet(made[part]) for part in ("second", "wall_colour", "wall_low", "edge_colour")}
    return {"name": answer["name"].strip()[:160], "art": answer["art"], "sky": answer["top"], "horizon": answer["low"], "ground": _quiet(answer["ground"]), "surface": floor, "sun": max(-70.0, min(70.0, sun)), "ink": 1.0, "shade": 1.0, "place": made}


def _build_all(sarvam, setting, notes, known=()):
    """Reuse saved designs when the appearance, dimensions and mounting match."""
    rows, known = setting["place"]["own"], dict(known)

    def attempt(row):
        if _design_key(row) in known:
            return known[_design_key(row)]
        try:
            return _patient(lambda: build_own(sarvam, row, setting["name"], notes))
        except UncertainCharge:
            raise
        except (PlanError, SarvamError, ValueError):
            notes.append(f"{row['name']} could not be built and is left out.")
            return None
    with ThreadPoolExecutor(AT_ONCE) as pool:
        made = list(pool.map(attempt, rows))
    setting["place"]["own"] = [row for row, forms in zip(rows, made) if forms]
    setting["place"]["made"] = [forms for forms in made if forms]
    return setting


def design(sarvam, description, text=None):
    """The place for a scene. Returns (the setting, what did not work). text: the words of the user, if the description has more than that."""
    text, notes = text or description, []

    def build(answer):
        setting = settle(answer, text)
        return setting, formats.check_setting(setting)
    setting = _patient(lambda: _ask(sarvam, "set", schema(), [{"role": "system", "content": RULES}, {"role": "user", "content": description}], build, 5200))
    return _build_all(sarvam, setting, notes), notes


def as_answer(setting):
    """A setting in the form in which the model has written it, so that it can change it."""
    made = {key: value for key, value in setting["place"].items() if key not in ("free", "made", "picture", "seed", "painted")}
    made.setdefault("air", [])
    return {"picture": setting["place"].get("picture", setting["name"]), "named": [], "name": setting["name"], "top": setting["sky"], "low": setting["horizon"], "floor": setting["surface"], "ground": setting["ground"], "sun": setting["sun"], "art": setting["art"], **made}


def change(sarvam, setting, wish, text):
    """The place after a wish of the user, such as "make it autumn" or "more lanterns, and no scooter". Everything else stays."""
    notes = []

    def build(answer):
        new = settle(answer, f"{text}\n{wish}", whole=False)
        new["place"]["seed"] = setting["place"].get("seed", setting["name"])  # everything that stays keeps its spot
        for key in ("free", "painted"):
            if key in setting["place"]:
                new["place"][key] = setting["place"][key]
        plain = lambda one: {**one, "place": {key: value for key, value in one["place"].items() if key not in ("made", "seed")}}
        return new, formats.check_setting(new) or ([] if plain(new) != plain(setting) else ["Nothing has changed. Do what the user asks for."])
    new = _patient(lambda: _ask(sarvam, "set", schema(), [{"role": "system", "content": RULES + "\n\nYou now change a place that is there already. Do what the user asks for, everywhere where it shows: autumn changes the leaves, the light and the ground. Copy everything else exactly as it is."},
                                                          {"role": "user", "content": f"The scene: {text}\n\nThe place now:\n{json.dumps(as_answer(setting), ensure_ascii=False)}\n\nThe user asks: {wish}"}], build, 5600))
    known = {_design_key(row): forms for row, forms in zip(setting["place"]["own"], setting["place"].get("made", ()))}
    return _build_all(sarvam, new, notes, known), notes
