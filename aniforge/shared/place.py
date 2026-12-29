"""The place of a film in words: what kind of space it is, what grows, stands and hangs there, and where.

A Sarvam model picks the words and the colours for this one film. It never writes a coordinate, because it cannot see the picture. layout.py finds a spot
for everything, and the renderer grows the plants, raises the buildings and builds the things from these descriptions. What no word covers is built
from simple forms, like the own objects of a film (world.py). Standard library only: the app, the tests and Blender all import this.
"""

try:
    from .effect import AIRY, MOST_AIR, check_effects, sentence as flies
    from .world import COLOUR, OBJECT_TRIANGLES, is_number, is_triangle, is_vector, valid_part
except ImportError:  # inside Blender the files of this folder are plain modules
    from effect import AIRY, MOST_AIR, check_effects, sentence as flies
    from world import COLOUR, OBJECT_TRIANGLES, is_number, is_triangle, is_vector, valid_part

SPACES = {
    "open": "open country or any wide ground without walls: a field, a forest, a garden, a beach, a desert, a mountain",
    "street": "a street that runs from left to right, with houses along it",
    "yard": "a ground that is closed all round by its edge: a courtyard, a playground, a cage for football, a village square, a garden with walls",
    "roof": "the flat roof of a house, high above everything else, with an edge. The city or the land lies far below",
    "platform": "the platform of a railway station with a roof on columns, and the rails behind it",
    "bridge": "a long deck with an edge on both sides, high above water or a valley: a bridge, a pier, a ship, a wall that one can walk on",
    "room": "a closed room in a house: a classroom, a kitchen, a shop, a bedroom, an office, a cabin",
    "hall": "a very large and high room with columns: a palace, a temple, a factory, a church, a station hall",
    "cave": "a cave, a tunnel or a mine with rough rock all round",
}
INDOORS = ("room", "hall", "cave")
SIZES = ("small", "normal", "large")
TIMES = {"dawn": "first light", "morning": "", "day": "high sun", "afternoon": "golden light from the side", "sunset": "", "dusk": "blue, just after sunset", "night": "dark, with lamps", "moonlight": "a clear night in cold light", "storm": "dark clouds by day"}
DARK = ("dusk", "night", "moonlight")  # lamps and windows are lit
GROUNDS = {
    "stone": "large paving slabs", "cobbles": "", "tiles": "small square tiles, for floors indoors and for roofs", "wood": "boards", "grass": "", "earth": "", "sand": "", "snow": "", "ice": "",
    "asphalt": "", "concrete": "", "gravel": "", "metal": "plates", "carpet": "", "marble": "polished", "water": "shallow water that people stand in", "leaves": "fallen leaves on earth",
}
RELIEFS = {"flat": "", "gentle": "soft waves", "hilly": "hills all round", "steep": "steep slopes on both sides, like in a valley or a gorge"}
MARKS = {"none": "", "football": "white lines and a circle", "court": "lines for a ball game", "road": "a broken white line", "crossing": "a zebra crossing", "path": "a trodden path", "circle": "a drawn or carved circle in the middle"}
EDGES = {"none": "", "wall": "as high as a person or higher", "parapet": "a low wall to the hip", "railing": "metal bars", "fence": "wooden boards or posts", "wire_fence": "a high net of wire", "hedge": "", "columns": "a row of columns with a roof beam", "arcade": "arches on columns",
         "houses": "the fronts of houses", "rocks": "", "trees": ""}
WALLS = ("plaster", "wood", "brick", "stone", "tiles", "concrete", "metal", "paper", "cloth", "glass", "mud", "rock")
CEILINGS = {"flat": "", "beams": "wooden beams", "vault": "arched", "tubes": "with tube lamps and pipes", "glass": "a glass roof", "none": "open to the sky"}
CLOUDS = {"none": "", "wisps": "thin and high", "heaps": "large white heaps", "banks": "long flat layers, for dawn and sunset", "cover": "the whole sky", "storm": "dark and torn"}
DISCS = ("none", "sun", "moon")
FAR = {"mountains": "", "hills": "", "dunes": "", "forest": "", "city": "in the style of the buildings of this place, or modern", "village": "", "sea": "water to the horizon", "river": "a wide river or lake, land behind it", "cliffs": "", "islands": "rocks in the water or in the air", "fields": "", "space": "nothing but stars all round, for a ship or a station in space"}

WHERE = {
    "back": "a few steps behind the actors, so that it is seen in most pictures", "left": "", "right": "", "sides": "on the left and on the right", "around": "all round the actors, at some distance", "front": "between the audience and the actors, only low or slim things at the edge",
    "everywhere": "over the whole ground, for grass, flowers, stones, leaves", "far": "in the distance", "above": "overhead, for cords with lanterns or flags, cables, hanging lamps",
    "wall_back": "at or on the wall behind the actors", "wall_left": "", "wall_right": "", "walls": "at or on all walls", "corners": "", "rows": "in neat rows that fill the space beside and behind the actors, like the desks of a class or the columns of a temple", "on_last": "on top of the thing that you named right before it",
}

# --- plants ---

FORMS = {"tree": "with a trunk and a round, soft crown", "conifer": "fir, spruce, cypress", "palm": "", "bush": "", "bamboo": "", "grass": "blades: lawn, meadow, reed, wheat, rice, corn", "herb": "a flower or a leafy plant with a stalk", "fern": "", "vine": "hangs down from above or from a wall",
         "cactus": "", "mushroom": "", "lily": "lies on water"}
SHAPES = ("round", "broad", "tall", "umbrella", "weeping")
LEAVES = ("oval", "long", "round", "heart", "lobed", "needle", "blade", "feather", "none")
FLOWERS = {"none": "", "daisy": "many petals round a heart, also a sunflower", "star": "five pointed petals", "cup": "tulip, crocus", "bell": "hangs down", "ball": "full and round: marigold, rose, dahlia", "spike": "many along the stalk: lavender, foxglove, and the ears of wheat and reed", "umbrella": "a flat group of small ones", "lotus": ""}
DENSITIES = {"one": 1, "few": 4, "some": 9, "many": 20, "carpet": 0}

# --- buildings ---

ROOFS = {"flat": "", "parapet": "flat, with a low wall", "gable": "two slopes", "hip": "four slopes", "dome": "", "onion": "a pointed dome", "pagoda": "several curved roofs above each other", "spire": "a steep point", "battlements": "", "thatch": "straw", "tin": "corrugated sheet", "curved": "the swept roof of a Japanese or Chinese house"}
WINDOWS = {"none": "", "square": "", "tall": "", "arch": "round arches", "bows": "the arches of Rajasthan, with small bows", "pointed": "", "round": "", "shutters": "with wooden shutters", "strip": "long bands of glass", "grid": "a modern glass front", "paper": "Japanese paper screens", "slit": "narrow, for a castle"}
EXTRAS = {"balcony": "", "bay": "a covered balcony that stands out from the wall, as in Rajasthan", "awning": "cloth above the shop or door", "shop": "an open shop on the ground floor", "arcade": "arches on the ground floor", "porch": "columns and a small roof at the door", "sign": "a shop sign", "tank": "a water tank on the roof",
          "antenna": "", "chimney": "", "aircon": "boxes on the wall", "pipes": "", "flags": "", "ivy": "", "stairs": "", "laundry": "", "towers": "small towers at the corners", "cables": ""}

# --- things: (what it is, width, depth, height in metres, where it stands: g ground, w on a wall, m with its back to a wall, t on top of something, a in the air) ---

THINGS = {
    # rooms
    "window": ("a window in the wall", 1.3, .2, 1.5, "w"), "porthole": ("a round window with a metal ring, size 1 to 3", 2.0, .2, 2.0, "w"), "door": ("a door in the wall", 1.0, .2, 2.1, "w"), "curtains": ("two curtains at a window", 1.7, .2, 2.2, "w"), "blackboard": ("green or black, with chalk marks", 3.0, .1, 1.2, "w"), "whiteboard": ("", 2.4, .1, 1.2, "w"),
    "notice_board": ("cork with papers", 1.4, .06, .9, "w"), "picture": ("a framed picture", .7, .05, .55, "w"), "poster": ("", .6, .02, .85, "w"), "scroll": ("a hanging cloth or paper picture", .5, .03, 1.2, "w"), "clock": ("a round clock", .36, .08, .36, "w"), "mirror": ("", .7, .05, 1.2, "w"),
    "wall_shelf": ("a board with small things", 1.2, .24, .35, "w"), "wall_lamp": ("", .22, .25, .35, "w"), "screen": ("a flat screen or a control display that glows", 1.3, .08, .75, "w"),
    "school_desk": ("a small desk with a chair behind it", .7, 1.0, .8, "g"), "table": ("", 1.4, .8, .75, "g"), "round_table": ("", 1.0, 1.0, .75, "g"), "low_table": ("to sit on the ground beside it", 1.1, .7, .36, "g"), "office_desk": ("with a computer and a chair", 1.5, 1.35, 1.1, "m"),
    "chair": ("", .45, .48, .88, "g"), "armchair": ("", .85, .85, .9, "g"), "stool": ("", .36, .36, .46, "g"), "sofa": ("", 1.9, .85, .85, "m"), "bench": ("", 1.6, .55, .85, "g"), "bed": ("", 2.05, 1.15, .9, "m"), "throne": ("", 1.1, .9, 2.0, "m"),
    "bookshelf": ("full of books", 1.1, .34, 2.0, "m"), "shelf": ("open, with jars, boxes and pots", 1.2, .4, 1.9, "m"), "cupboard": ("", 1.1, .5, 1.9, "m"), "chest": ("a chest or a chest of drawers", 1.0, .5, .8, "m"), "lockers": ("a row of metal lockers", 1.8, .45, 1.8, "m"), "counter": ("the counter of a shop, a bar or a kitchen", 2.4, .65, .95, "g"), "fridge": ("", .7, .65, 1.75, "m"),
    "stove": ("a kitchen stove", .8, .6, .9, "m"), "fireplace": ("with a fire", 1.6, .5, 1.3, "m"), "piano": ("", 1.5, .65, 1.25, "m"), "stage_lamp": ("a spotlight on a stand", .5, .5, 1.9, "g"), "speaker": ("a loudspeaker box", .55, .45, 1.0, "g"), "machine": ("a big machine with pipes, wheels and dials", 2.2, 1.2, 2.2, "m"), "console": ("a desk with buttons and small screens", 1.8, .8, 1.15, "g"),
    "rug": ("a patterned carpet on the floor", 2.6, 1.8, .02, "g"), "floor_lamp": ("", .4, .4, 1.6, "g"), "hanging_lamp": ("a lamp that hangs from above", .45, .45, .9, "a"), "ceiling_fan": ("", 1.3, 1.3, .3, "a"), "chandelier": ("", 1.1, 1.1, .9, "a"),
    # small things
    "books": ("a pile of books", .28, .22, .22, "t"), "papers": ("", .4, .3, .02, "t"), "vase": ("with flowers", .22, .22, .5, "t"), "pot": ("a pot with a plant", .4, .4, .75, "g"), "candles": ("", .3, .2, .25, "t"), "table_lamp": ("", .26, .26, .45, "t"), "bottles": ("bottles or jars", .4, .2, .3, "t"), "dishes": ("bowls, cups and plates", .5, .35, .14, "t"),
    "fruit": ("a basket or bowl of fruit", .4, .4, .25, "t"), "computer": ("", .5, .4, .42, "t"), "globe": ("", .3, .3, .42, "t"),
    # outside
    "street_lamp": ("a modern street lamp", .5, 1.4, 5.0, "g"), "old_lamp": ("an iron lamp post with a lantern", .4, .4, 3.0, "g"), "stone_lantern": ("of a shrine or garden", .6, .6, 1.5, "g"), "floodlights": ("a high mast with bright lamps", 1.6, .8, 10.0, "g"), "power_pole": ("with cables from pole to pole", 1.6, .4, 7.5, "g"), "traffic_light": ("", .4, .4, 3.2, "g"),
    "signpost": ("a board on a post", 1.0, .12, 2.1, "g"), "bin": ("", .5, .5, .9, "g"), "hydrant": ("", .3, .3, .75, "g"), "vending_machine": ("glows", 1.0, .75, 1.85, "m"), "phone_box": ("", .9, .9, 2.4, "g"), "post_box": ("", .45, .4, 1.3, "g"),
    "stall": ("a market stall with a cloth roof and goods", 2.2, 1.4, 2.3, "g"), "cart": ("a wooden cart with two wheels", 1.9, 1.1, 1.2, "g"), "bicycle": ("", 1.7, .5, 1.05, "g"), "scooter": ("a motor scooter", 1.75, .7, 1.1, "g"), "car": ("", 4.1, 1.75, 1.45, "g"), "rickshaw": ("a three-wheeled taxi", 2.6, 1.3, 1.75, "g"), "bus": ("", 9.0, 2.4, 3.0, "g"), "truck": ("", 6.0, 2.2, 2.7, "g"), "train": ("a train that stands on the rails", 40.0, 2.8, 3.6, "g"), "boat": ("a wooden boat", 4.0, 1.4, .9, "g"), "ship": ("a sailing ship in the distance", 18.0, 5.0, 16.0, "g"),
    "crates": ("wooden boxes", 1.2, .9, 1.0, "g"), "barrels": ("", 1.2, .7, 1.0, "g"), "sacks": ("", 1.1, .8, .7, "g"), "basket": ("", .55, .55, .4, "g"), "tyres": ("", 1.0, .7, .7, "g"), "hay": ("bales of hay", 1.4, 1.0, 1.0, "g"), "firewood": ("a stack of logs", 1.5, .6, .9, "g"), "ladder": ("leans at a wall", .5, .4, 2.6, "m"), "bricks": ("a pile of bricks or rubble", 1.2, 1.0, .5, "g"),
    "well": ("", 1.3, 1.3, 2.0, "g"), "fountain": ("", 2.8, 2.8, 1.9, "g"), "campfire": ("burns", .9, .9, .7, "g"), "torch": ("a burning torch on a stand", .3, .3, 1.7, "g"), "tent": ("", 2.8, 2.6, 1.9, "g"), "parasol": ("", 2.0, 2.0, 2.2, "g"), "swing": ("of a playground", 2.6, 1.5, 2.3, "g"), "slide": ("of a playground", 1.0, 3.0, 2.2, "g"),
    "goal": ("a football goal with a net", 3.4, 1.2, 2.1, "g"), "hoop": ("for basketball", 1.8, 1.2, 3.6, "g"), "water_tank": ("on a roof", 1.3, 1.3, 1.8, "g"), "dish": ("a satellite dish", .9, .8, 1.1, "g"), "aircon": ("the outside box of an air conditioner", .95, .4, .7, "m"), "chimney": ("", .9, .7, 1.7, "g"), "pavilion": ("a small open dome on columns", 2.6, 2.6, 3.4, "g"), "clothes_line": ("washing on a cord", 4.0, .4, 2.0, "g"),
    "column": ("a column of stone or wood", .7, .7, 4.0, "g"), "broken_column": ("", 1.7, 1.0, 1.7, "g"), "arch": ("a free gate or arch", 3.2, .9, 4.0, "g"), "torii": ("the red gate of a shrine", 4.0, .6, 4.2, "g"), "statue": ("a statue of a person on a base", 1.1, 1.1, 2.9, "g"), "gravestone": ("", .7, .25, 1.0, "g"), "steps": ("broad steps that lead up", 3.6, 1.8, .9, "m"),
    "rock": ("", 1.4, 1.1, .9, "g"), "boulder": ("as high as a person", 3.0, 2.4, 2.1, "g"), "log": ("a fallen trunk", 3.0, .5, .5, "g"), "stump": ("", .7, .7, .5, "g"), "crystal": ("glows", 1.3, 1.1, 1.8, "g"), "icicles": ("hang from above", 1.6, .2, .7, "a"), "mine_frame": ("a wooden frame that holds the roof of a mine", 3.0, .4, 2.9, "g"), "bones": ("the skeleton of a huge animal", 6.0, 2.0, 1.4, "g"), "treasure": ("a heap of gold and jewels", 2.4, 2.0, .7, "g"), "fence": ("a stretch of wooden fence", 6.0, .3, 1.1, "g"), "stone_wall": ("a stretch of low wall of loose stones", 6.0, .5, .85, "g"), "windmill": ("", 8.5, 4.2, 10.0, "g"), "lighthouse": ("", 3.6, 3.6, 12.4, "g"),
    "altar": ("a stone altar with candles", 2.4, 1.3, 1.3, "g"), "bell": ("a large temple bell in its frame", 3.0, 1.6, 3.1, "g"), "weapon_rack": ("swords and spears", 1.5, .5, 2.0, "m"), "cage": ("", 1.3, 1.3, 2.4, "g"), "cauldron": ("a kettle on a fire", 1.0, 1.0, 1.0, "g"), "drum": ("a large drum on a stand", 1.1, .9, 1.6, "g"), "oil_lamps": ("small clay lamps on the ground, like diyas", .7, .7, .1, "g"), "waterfall": ("falls from a rock", 6.2, 4.2, 7.8, "g"), "pond": ("a small pond with stones at its rim", 3.6, 2.6, .1, "g"), "snow_heap": ("", 1.8, 1.2, .5, "g"), "pumpkins": ("", 1.0, .8, .5, "g"),
    "flags": ("a cord with small flags", 8.0, .1, .5, "a"), "lanterns": ("a cord with paper lanterns that glow", 8.0, .4, .6, "a"), "bulbs": ("a cord with light bulbs", 8.0, .1, .3, "a"), "cables": ("tangled power cables from house to house", 8.0, .3, .9, "a"), "garlands": ("a thick rope of flowers", 8.0, .2, .9, "a"), "canopy": ("coloured cloth stretched overhead", 5.0, 3.6, .7, "a"), "banner": ("a long cloth on a pole", .9, .3, 3.4, "g"), "neon_sign": ("tubes of light in two colours, on the wall of a house", 1.5, .2, .9, "w"), "kites": ("paper kites in the sky", 14.0, 6.0, 9.0, "a"), "planet": ("a huge planet with rings in the sky", 80.0, 80.0, 44.0, "a"), "birds": ("a flock in the sky", 14.0, 6.0, 9.0, "a"), "balloons": ("", 1.0, 1.0, 2.2, "g"),
}
MODERN = frozenset("window whiteboard screen office_desk lockers fridge stage_lamp speaker computer street_lamp floodlights power_pole traffic_light hydrant vending_machine phone_box scooter car rickshaw bus truck train dish aircon ceiling_fan water_tank hoop tyres neon_sign".split()) - {"window"}
AGES = {"old": "before cars and electricity, also fairy tales and fantasy", "modern": "today or the last hundred years", "future": "science fiction"}
MOST = {"plants": 6, "buildings": 4, "things": 18, "own": 4, "far": 3}
LONGEST_WORDS = 160
PROP_DESCRIPTION = 640


def _hex(value):
    return isinstance(value, str) and bool(COLOUR.fullmatch(value))


def _is(value, low, high):
    return is_number(value) and low <= value <= high


FIELDS = {
    "plants": {"name": None, "form": FORMS, "height": (.05, 30), "shape": SHAPES, "leaf": LEAVES, "leaf_colour": _hex, "leaf_second": _hex, "stem_colour": _hex, "flower": FLOWERS, "flower_colour": _hex, "fullness": (0, 1), "where": WHERE, "amount": DENSITIES, "because": None},
    "buildings": {"name": None, "storeys": (1, 40), "width": (2, 40), "walls": WALLS, "colour": _hex, "trim": _hex, "roof": ROOFS, "roof_colour": _hex, "windows": WINDOWS, "extras": (list, EXTRAS), "where": WHERE, "count": (1, 14), "because": None},
    "things": {"what": THINGS, "where": WHERE, "count": (1, 40), "size": (.3, 3), "colour": _hex, "second": _hex, "because": None},
    "own": {"name": None, "look": None, "width": (.05, 40), "depth": (.05, 40), "height": (.02, 40), "where": WHERE, "count": (1, 12), "because": None},
    "far": {"what": FAR, "colour": _hex, "height": ("low", "middle", "high"), "snow": bool},
}
WHOLE = {"space": SPACES, "size": SIZES, "age": AGES, "time": TIMES, "light": _hex, "shadow": _hex, "haze": (0, 1), "clouds": CLOUDS, "cloud_colour": _hex, "disc": DISCS, "stars": bool, "second": _hex, "relief": RELIEFS, "marks": MARKS, "snow": (0, 1), "wet": bool,
         "edge": EDGES, "edge_colour": _hex, "wall": WALLS, "wall_colour": _hex, "wall_low": _hex, "trim": _hex, "ceiling": CEILINGS}


def _fits(value, rule):
    if rule is None:
        return isinstance(value, str) and 1 <= len(value.strip()) <= LONGEST_WORDS
    if rule is bool:
        return isinstance(value, bool)
    if callable(rule):
        return rule(value)
    if isinstance(rule, tuple) and rule and rule[0] is list:
        return isinstance(value, list) and len(value) <= 8 and all(isinstance(one, str) and one in rule[1] for one in value)
    if isinstance(rule, tuple) and rule and is_number(rule[0]):
        return _is(value, *rule)
    return isinstance(value, str) and value in rule


def check_place(place):
    """Plain sentences about everything that is wrong. An empty list means "fine"."""
    if not isinstance(place, dict):
        return ["The place must be an object."]
    problems = [f"Place: check {name}." for name, rule in WHOLE.items() if not _fits(place.get(name), rule)]
    if not isinstance(place.get("picture", ""), str) or len(place.get("picture", "")) > 1000:
        problems.append("Place: the description must be a text.")
    if not isinstance(place.get("seed", ""), str) or len(place.get("seed", "")) > 200:
        problems.append("Place: the seed must be a text.")
    if "painted" in place and type(place["painted"]) is not bool:
        problems.append("Place: painted must be true or false.")
    if set(place) - set(WHOLE) - set(FIELDS) - {"free", "made", "picture", "seed", "air", "painted"}:
        problems.append("Place: there is a field that does not belong there.")
    if "air" in place:
        wrong = check_effects(place["air"], "Place: what is in the air", MOST_AIR)
        problems += wrong or [f"Place: {row['name']} is in the air or over the ground, and not at somebody." for row in place["air"] if row["at"] not in AIRY]
    for group, fields in FIELDS.items():
        rows = place.get(group)
        if not isinstance(rows, list) or len(rows) > MOST[group]:
            problems.append(f"Place: {group} must be a list of at most {MOST[group]}.")
            continue
        for number, row in enumerate(rows, 1):
            if not isinstance(row, dict) or set(row) != set(fields):
                problems.append(f"Place, {group} {number}: give exactly {', '.join(fields)}.")
                continue
            for name, rule in fields.items():
                value = row[name]
                if group == "own" and name == "look":
                    valid = isinstance(value, str) and 1 <= len(value.strip()) <= PROP_DESCRIPTION
                else:
                    valid = _fits(value, rule)
                if not valid:
                    problems.append(f"Place, {group} {number}: check {name}.")
    free = place.get("free")
    if free is not None and (not is_vector(free, 4, 30) or free[0] >= free[1] or free[2] >= free[3]):
        problems.append("Place: free needs four metres: left, right, near and far.")
    made = place.get("made", [])
    if not isinstance(made, list) or len(made) > MOST["own"]:
        return [*problems, "Place: made must be a list of own things."]
    for number, forms in enumerate(made, 1):
        problems += [f"Own thing {number}: {text}" for text in check_forms(forms)]
    return problems


# --- things that a model builds from forms for this one place ---

PAINTS = ("matte", "gloss", "metal", "glass", "light")
FORMED = {"box": (2, 2), "ball": (2, 2), "tube": (2, 16), "turned": (3, 16), "wheel": (2, 2), "plate": (3, 16)}  # how many points each form has
MOST_FORMS = 48


def check_forms(forms):
    """An own thing of the place: forms in centimetres, x to the right, y away from the audience, z up from the ground."""
    if not isinstance(forms, list) or not 1 <= len(forms) <= MOST_FORMS:
        return [f"use 1 to {MOST_FORMS} forms."]
    triangles = 0
    for number, form in enumerate(forms):
        baked = isinstance(form, dict) and form.get("shape") == "sculta"
        fields = {"shape", "paint", "colour", "points", "copies", "step", "mirror", "ring"}
        if baked:
            fields.add("triangles")
        if (not isinstance(form, dict) or set(form) != fields or form["shape"] not in (*FORMED, "sculta") or form["paint"] not in PAINTS or not _hex(form["colour"])
                or type(form["copies"]) is not int or not 1 <= form["copies"] <= 40 or not is_vector(form["step"], 3, 4000) or not isinstance(form["mirror"], bool) or not isinstance(form["ring"], bool)):
            return [f"check shape, paint, colour, copies, step, mirror and ring of form {number}."]
        if baked:
            if not valid_part(form, 4000):
                return [f"check the solid mesh of form {number}."]
            triangles += len(form["triangles"]) * form["copies"] * (2 if form["mirror"] else 1)
            if triangles > OBJECT_TRIANGLES:
                return ["too many triangles in repeated parts."]
            continue
        points = form["points"]
        size, (least, most) = 4 if form["shape"] == "tube" else 3, FORMED[form["shape"]]
        if not isinstance(points, list) or not least <= len(points) <= most or not all(is_vector(p, size, 4000) for p in points):
            return [f"check the points of form {number}: {least} to {most} points of {size} numbers."]
        if form["shape"] in ("box", "ball") and min(points[1]) < .1 or form["shape"] == "wheel" and min(points[1][:2]) < .1 or form["shape"] == "tube" and min(p[3] for p in points) < .05:
            return [f"form {number} needs sizes above 0."]
        if form["shape"] == "tube" and any(sum((a - b) ** 2 for a, b in zip(p[:3], q[:3])) < .01 for p, q in zip(points, points[1:])):
            return [f"the points of tube {number} must be apart from each other."]
        if form["shape"] == "plate" and len(points) == 3 and not is_triangle([0, 1, 2], points):
            return [f"plate {number} needs three distinct corners enclosing an area."]
    return []


def words(place):
    """What belongs to the place, for the app: [(group, number, sentence, reason)]."""
    out = []
    for group in ("buildings", "plants", "things", "own"):
        for number, row in enumerate(place[group]):
            out.append((group, number, sentence(group, row), row["because"]))
    return out + [("air", number, flies(row), row["because"]) for number, row in enumerate(place.get("air", ()))]


WHERE_WORDS = {"back": "behind the actors", "left": "on the left", "right": "on the right", "sides": "on both sides", "around": "all round", "front": "in front", "everywhere": "everywhere", "far": "far away", "above": "overhead", "wall_back": "at the back wall", "wall_left": "at the left wall",
               "wall_right": "at the right wall", "walls": "at the walls", "corners": "in the corners", "rows": "in rows", "on_last": "on top of it"}


def sentence(group, row):
    where = WHERE_WORDS[row["where"]]
    if group == "plants":
        much = {"one": "One plant", "few": "A few plants", "some": "Some plants", "many": "Many plants", "carpet": "A carpet of plants"}[row["amount"]]
        return f"{row['name']}: {much[0].lower()}{much[1:]}, {row['height']:g} m high, {where}"
    count = round(row["count"])
    if group == "buildings":
        return f"{row['name']}: {count} × {round(row['storeys'])} storey{'s' if round(row['storeys']) > 1 else ''}, {row['roof']} roof, {where}"
    name = row["what"].replace("_", " ").capitalize() if group == "things" else row["name"]
    return f"{name}: {count} × {where}"
