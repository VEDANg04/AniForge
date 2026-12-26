"""The moves and objects that one film needs, invented for this film. The model only writes checked data, never code.

First one request plans the physical business of the story. Then every move and every object gets a request of its own, a few at the same time.
What cannot be written is replaced by the nearest move of the catalogue, or left out, and the notes say so.
"""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

from ..shared import motion, world
from ..shared.formats import CATALOGUE, _list, _maybe, _number, _object, _one_of
from .client import SarvamError
from .director import PlanError, _ask

AT_ONCE = 3
MOST_MOVES, MOST_THINGS = 9, 4
# How a body is at the start and at the end of a move: (hips, roll_over) of that beat, and words for the model.
POSTURES = {
    "standing": (.95, 0, "standing on both feet, hips 0.8 to 1, roll_over 0"), "kneeling": (.38, 0, "kneeling, hips about 0.38, roll_over 0, one or both feet back"),
    "sitting": (.14, 0, "sitting on the ground, hips about 0.14, roll_over 0, feet forward"), "lying_on_the_back": (.12, -90, "lying on the back, hips 0.12, roll_over -90"),
    "lying_on_the_belly": (.12, 90, "lying on the belly, hips 0.12, roll_over 90"),
}
WHEN = ("before", "during", "after")
TIMING = {
    "own_moment": "it has its own moment in the film",
    "evades_previous": "it gets out of the way of the attack listed just before it, at the same time",
    "answers_previous": "it is what the attack listed just before it does to this body: staggering, falling, being thrown. It starts when the blow lands",
    "with_previous": "it happens at the same time as the move listed just before it, by the other person, such as a hug or a dance",
}

PLAN_RULES = f"""You are the action director of a short anime film. You plan what the bodies do, and which objects they need. Answer only in the given JSON format.

- moves: every important physical action of the story becomes a move of its own, invented for this film. Do not settle for waving and nodding. Look for the one or two moments that make an audience gasp, laugh or cry, and make them big and clear. Also plan small acting: how somebody waits, hesitates, triumphs, breaks down. List them in story order.
- Follow the story exactly. If somebody ducks, slides, plays music, cooks, falls or hugs, there is a move for it.
- what: what the body does from start to end, in one to three plain sentences for an animator: direction, height, which hand and foot, speed, how it ends. One person, one continuous movement. Running a long way is not part of it, because the catalogue has walking and running.
- who: number of the character who does it. partner: number of the character it is aimed at or who is touched, otherwise null.
- attack is true only for a blow, kick or cut that hits or is meant to hit the partner. Shooting a ball, throwing something to somebody and evading a blow are not attacks.
- timing: {'; '.join(f"{name}: {what}" for name, what in TIMING.items())}. A partner who only suffers a blow gets a reaction from the app, so plan answers_previous only for a big fall.
- line and when: at which spoken line it happens, by its number, and if before, during or after it. A gesture of the speaker is during. A fight is before or after. Without lines, line is 0.
- big is true for the one or two moments that the film is made for. They are shown from several sides.
- ends: the posture at the end: {', '.join(POSTURES)}. The next move of the same person starts in it, so whoever has fallen needs a move that gets up before standing, running or fighting again. Plan it, or leave them on the ground.
- seconds: 0.7 to 4. A blow takes 0.8 to 1.4, a gesture 1.2 to 2.5, a fall 1 to 2.
- thing: number of the object that is in the hands or used in this move, counted from 1, otherwise null. Whoever lifts, shows, gives or uses an object has its number here, also if somebody else had it before. Looking at it does not count.
- nearest: the ready-made move that comes closest. It is used if the new one fails.
- things: objects that the story really needs in somebody's hands or right in front of them. Never a character, nothing that is part of a body such as a door in a robot's chest, no clothes, no furniture of the place, no vehicles. because: copy the words of the idea or story that ask for it. No object without such words. If two people fight or play with something, each of them needs one. An empty list is fine.
- from_start is true if the character has the object from the first picture on, and false if it is picked up or handed over later.
- hold: {'; '.join(f"{name}: {what}" for name, what in world.HOLDS.items())}.
- look: shape, parts, size in centimetres, materials and colours, so that somebody can build it. Original design, no brand and no logo.
- who is the character who has it first. A move by somebody else with this thing means that this person has it then."""

BEAT_RULES = """You are a key-pose animator for dynamic anime. You write one movement of one body as key poses (beats) for a 3D rig. Answer in the JSON format only.
Think like an animator: anticipation in the opposite direction, then the fast action, then overshoot, follow-through and settling. Usually 6 to 11 beats. Clear silhouettes, big shapes, the whole body takes part: hips and shoulders turn against each other, the free arm balances.
The first beat is at time 0. Times rise. A fast action takes 0.08 to 0.2 seconds between beats, an anticipation 0.15 to 0.4, a settling 0.3 to 0.6.
Values are for the whole pose at that time, not changes:
- hips: height of the hips. 1 standing, 0.85 bent knees, 0.55 deep squat, 0.35 kneeling, 0.12 sitting or lying on the ground, 1.2 to 1.6 in the air.
- forward, side: metres travelled from the start. side is to the body's own left.
- roll_over: rotation of the whole body around the hips in degrees. 0 upright, 90 face down, -90 on the back, -360 one full backflip, 360 one full front flip or forward roll. It keeps counting, so after a backflip it stays at -360.
- spin: turn of the whole body around the vertical in degrees, positive to its left. It keeps counting.
- lean: upper body forward (+) or back (-). bend: upper body to its left (+) or right (-). twist: shoulders to its left (+) or right (-). look_up: chin up (+) or down (-). look_side: head to its left (+) or right (-). All in degrees.
- hands and feet: the nearest named place, seen from the body itself. across means to the other side of the body. ground means the hand supports the body on the floor.
- A foot named under, forward, far_forward, back, far_back, wide or crossed stands on the ground. The other foot places are in the air. One foot must stand on the ground unless the body is in the air, sits or lies.
- speed: how the pose is reached. flow is smooth, snap arrives at full speed, hold is a pose that stays: repeat the values of the beat before.
Begin and end on the ground, in a pose from which it can go on."""

FORM_RULES = """You build one object for a 3D anime film from simple forms. Output one compact plan, no code. Centimetres. Original design, no brand, no writing.
Forms:
- ellipsoid and box: points=[[centreX,centreY,centreZ],[halfX,halfY,halfZ]].
- sweep: points=[[x,y,z,widthRadius,thicknessRadius],...], a tapered tube along at least 2 different centres. Good for blades, handles, necks, legs, curved and round bodies. Radii at least 0.05.
- mesh: points are XYZ vertices, triangles are three zero-based indices with outward winding, all faces triangulated. Only for simple angular parts. For all other shapes triangles=[].
- finish: cel is painted, facet has hard edges, metal shines, light glows. colour as #rrggbb, with clear contrast between the parts.
- copies and step: the form repeated, each time moved by step. 1 and [0,0,0] for a single one. Good for strings, frets, planks, spokes.
Use 4 to 20 forms: a strong silhouette first, then the details that make it recognisable at a glance. All pieces touch. Real proportions and real size next to a person of 165 cm. No ground, no hand, no person.
"""

PLACED = {
    "fist": "It is held in one fist. The middle of the fist is at [0,0,0], and the handle runs through it along X. +X comes out of the fist on the side of the thumb: the blade, the flame, the canopy or the head of the tool is there. "
            "+Z points away from the holder: the cutting edge or the front. The handle has a radius of 1.2 to 2 there. end is the far tip on +X. If a second hand can hold it too, two_hands is true and second is its place on the handle, 8 to 14 cm from the first, towards -X. "
            "A mug or lantern hangs or stands beside the fist in the direction in which it should be.",
    "palm": "It lies on the open hand or between two hands. Its middle is at [0,0,0]. Z is up, X goes from the right hand to the left hand. two_hands is true if it is wider than 14 cm, and second is then the edge on the side of the left hand. end is its edge on +X.",
    "body": "It hangs in front of the belly. The place where the right hand works is at [0,0,0]: the strings over the sound hole, the skin of the drum, the rim of the basket. +X goes to the holder's left, where the neck of a guitar is. +Z is the front, away from the holder, so the back of the object is at negative Z. "
            "+Y is up. Leave out the strap and any cable. two_hands is true, and second is where the left hand holds it, for a guitar about 45 cm along the neck. end is the far end on +X.",
    "ground": "It stands or lies on the ground. Z is up and its lowest point is at Z=0. +X is to the left of the person who stands or kneels behind it. two_hands is false, second is [0,0,0], end is its highest point.",
}


def _slug(name, taken):
    base = "own_" + (re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:20].strip("_") or "move")
    found, n = base, 2
    while found in taken:
        found, n = f"{base}_{n}", n + 1
    return found


def plan_schema(people, lines):
    text = {"type": "string", "minLength": 1, "maxLength": 420}
    who = _number(1, people) | {"type": "integer"}
    thing = _object(name=text, because=text, who=who, from_start={"type": "boolean"}, hold=_one_of(world.HOLDS), look=text)
    near = [name for name, move in CATALOGUE["moves"].items() if move["kind"] not in ("reaction",)]
    move = _object(name=text, who=who, what=text, partner=_maybe(who), attack={"type": "boolean"}, timing=_one_of(TIMING), line=_number(0, lines) | {"type": "integer"}, when=_one_of(WHEN), big={"type": "boolean"}, ends=_one_of(POSTURES), seconds=_number(.5, 5), thing=_maybe(_number(1, MOST_THINGS) | {"type": "integer"}), nearest=_one_of(near))
    return _object(things=_list(thing, 0, MOST_THINGS), moves=_list(move, 1, MOST_MOVES))


def _what(words):
    """The thing itself in a description: "A small fox with orange fur, two years old" is a fox."""
    first = re.split(r"[.,;:(]|\b(?:with|in|of|who|that|wearing|carrying|holding|from|made)\b", words.strip().lower())[0]
    return (re.findall(r"\w+", first) or [""])[-1]


def _patient(task):
    """Several requests at once can be too many. Then one of them waits a little."""
    for wait in (2.5, 6, None):
        try:
            return task()
        except SarvamError as error:
            if wait is None or "Too many requests" not in str(error):
                raise
            time.sleep(wait)


def plan(sarvam, idea, story, characters, lines, seconds=None):
    """What has to be made: {"things": [...], "moves": [...]}, with IDs, and people named by their ID. seconds: the time for all moves together."""
    people = [c["id"] for c in characters]
    count = f"3 to {MOST_MOVES} moves" if seconds is None else f"about {max(2, min(MOST_MOVES, round(seconds / 1.7)))} moves that take about {seconds:.0f} seconds together"

    def build(answer):
        taken, things, moves, problems, posture = set(), [], [], [], dict.fromkeys(people, "standing")
        words = set(re.findall(r"\w+", " ".join([idea, story, *(c.get("description", "") for c in characters), *(line["meaning"] for line in lines)]).lower()))
        beings = {_what(c.get("description", "")) for c in characters} | {c["name"].lower() for c in characters}
        for raw in answer["things"]:
            asked = [w for w in re.findall(r"\w+", raw["because"].lower()) if len(w) > 3]
            what = _what(raw["name"])
            if not {what, what.rstrip("s"), f"{what}s"} & words and (not asked or sum(w in words for w in asked) < len(asked) / 2):
                continue  # nobody asked for it
            if _what(raw["name"]) in beings:
                continue  # the fox is somebody, not something
            name = _slug(raw["name"], taken)
            taken.add(name)
            things.append({"id": name, "name": raw["name"].strip()[:80], "because": raw["because"].strip()[:200], "who": people[int(raw["who"]) - 1], "from_start": bool(raw["from_start"]), "hold": raw["hold"], "look": raw["look"], "number": len(things) + 1})
        for raw in answer["moves"]:
            who = people[int(raw["who"]) - 1]
            partner = people[int(raw["partner"]) - 1] if raw["partner"] is not None else None
            partner = None if partner == who else partner
            if raw["attack"] and partner is None:
                problems.append(f"The attack {raw['name']!r} needs a partner who is the target.")
                continue
            name = _slug(raw["name"], taken)
            taken.add(name)
            mine = next((t["id"] for t in things if t["number"] == raw["thing"]), None)
            timing = raw["timing"] if moves and moves[-1]["who"] != who else "own_moment"
            if timing in ("evades_previous", "answers_previous") and not moves[-1]["attack"]:
                timing = "with_previous"
            first = mine is not None and not any(m["thing"] == mine for m in moves)
            takes = first and raw["attack"] is False and next(t for t in things if t["id"] == mine)["from_start"] is False and next(t for t in things if t["id"] == mine)["hold"] != "ground"
            moves.append({"takes": takes, "timing": timing, "line": min(len(lines), max(0, int(raw["line"]))), "when": raw["when"], "big": bool(raw["big"]), "starts": posture[who], "ends": raw["ends"], "id": name, "name": raw["name"].strip()[:80], "who": who, "partner": partner, "attack": bool(raw["attack"]), "what": raw["what"], "seconds": raw["seconds"], "thing": mine, "nearest": raw["nearest"]})
            posture[who] = raw["ends"]
        return {"things": things, "moves": moves}, problems

    cast = "\n".join(f"{n}. {c['name']}: {c.get('description', '')}" for n, c in enumerate(characters, 1))
    spoken = "\n".join(f"{n}. {next(c['name'] for c in characters if c['id'] == line['who'])}: {line['meaning']}" for n, line in enumerate(lines, 1)) or "Nobody speaks."
    return _patient(lambda: _ask(sarvam, "business", plan_schema(len(people), len(lines)), [
        {"role": "system", "content": PLAN_RULES + "\n\nReady-made moves for nearest: " + ", ".join(CATALOGUE["moves"])},
        {"role": "user", "content": f"The idea: {idea}\nThe story: {story}\nCharacters:\n{cast}\nLines:\n{spoken}\nPlan {count}."}], build, 3600))


def _in_posture(move, starts, ends):
    """The first and the last beat fit to the moves before and after, also when the model did not think of it."""
    beats = move["beats"]
    whole = 360 * round((beats[-1]["roll_over"] - POSTURES[ends][1]) / 360)
    for beat, name, turns in ((beats[0], starts, 0), (beats[-1], ends, whole)):
        hips, roll, _ = POSTURES[name]
        if abs(beat["hips"] - hips) > .2:
            beat["hips"] = hips
        if abs(beat["roll_over"] - roll - turns) > 25:
            beat["roll_over"] = roll + turns
        if name == "sitting":
            for foot in ("left_foot", "right_foot"):
                beat[foot] = beat[foot] if beat[foot] in ("forward", "far_forward", "crossed") else "forward"
    return move


def write_move(sarvam, order, body="person", thing=None):
    """One move as beats. order: {"id", "name", "what", "seconds", "attack", "partner"}. thing: the object in use, or None."""
    strikes, takes = order["attack"], bool(thing and order.get("takes"))

    def build(answer):
        beats = answer["beats"]
        move = {"id": order["id"], "name": order["name"], "beats": beats, "loop": False, "strike": None, "takes": answer["takes_beat"] if takes else None, "release": None}
        if strikes:
            armed = thing and thing["hold"] == "fist" and answer["hits_with"] == "right_hand"  # the hand with the sword means the sword
            move["strike"] = {"beat": answer["hit_beat"], "with": "thing" if armed else answer["hits_with"], "at": answer["hits_at"], "force": answer["force"]}
        if thing and answer.get("lets_go_beat", -1) >= 1:
            move["release"] = answer["lets_go_beat"]
        move = motion.settle(_in_posture(move, order.get("starts", "standing"), order.get("ends", "standing")))
        return move, motion.check_move(move)

    system = f"{BEAT_RULES}\nFirst beat: {POSTURES[order.get('starts', 'standing')][2]}. Last beat: {POSTURES[order.get('ends', 'standing')][2]}."
    if body != "person":
        system += f"\nThis body is no person: {body}. Its hands are its front paws or wings, its feet are the back legs. Use hips, lean, forward, look_up and twist most. A body on four legs lifts both hands only when it rears or leaps."
    if strikes:
        system += "\nThis is an attack. hit_beat is the number of the beat in which it lands, counted from 0. That beat is a snap, 0.25 to 0.7 seconds after the start, with the striking limb fully stretched towards the target. hits_with is what lands, hits_at the part of the target, force how hard. The rig moves the attacker so that it really touches."
    if order.get("partner"):
        system += "\npartner_hand, partner_shoulder, partner_face, partner_chest and partner_back bring a hand onto the other person, who stands about 1.2 metres in front. Go forward 0.6 to 0.9 for a hug or a touch."
    if thing:
        hold = {"fist": "The object is in the right fist and moves with it. thing_far brings the left hand to it as well.", "palm": "The object lies on the hands and moves with them.",
                "body": "The object hangs in front of the belly. thing, thing_up and thing_down are where the right hand works, up and down across it. thing_far and thing_farther are where the left hand holds it. Change between them in a rhythm.",
                "ground": "The object is on the ground right in front. thing, thing_up and thing_down bring a hand onto it, further away and nearer."}[thing["hold"]]
        system += f"\nThe object: {thing['name']}. {hold}\nlets_go_beat is the number of the beat, counted from 0, in which it is thrown, dropped or kicked away, or -1 if it stays."
    if takes:
        system += "\nThe object lies on the ground right in front at first. takes_beat is the number of the beat in which the hands grab it: the body is low there, and the hands are at ground_front. After that it is in the hands."
    return _patient(lambda: _ask(sarvam, "motion", motion.beats_schema(strikes, thing is not None, bool(order.get("partner")), takes), [
        {"role": "system", "content": system},
        {"role": "user", "content": f"{order['name']}: {order['what']}\nAbout {order['seconds']:g} seconds."}], build, 3000))


def build_thing(sarvam, order):
    """One object as forms. order: {"id", "name", "because", "hold", "look"}"""
    def build(answer):
        thing = {"id": order["id"], "name": order["name"], "because": order["because"], "hold": order["hold"], "second": answer["second"] if answer["two_hands"] else None, "end": answer["end"], "forms": answer["forms"]}
        problems = world.check_thing(thing)
        if not problems:
            points = [[p[i] + sign * (form["points"][1][i] if form["shape"] in ("ellipsoid", "box") else 0) for i in range(3)]
                      for form in thing["forms"] for p in (form["points"][:1] if form["shape"] in ("ellipsoid", "box") else form["points"]) for sign in (-1, 1)]
            size = [max(p[i] for p in points) - min(p[i] for p in points) for i in range(3)]
            if max(size) < 3 or max(size) > 260:
                problems = [f"The object is {max(size):.0f} cm large. Use centimetres and its real size."]
        return thing, problems

    return _patient(lambda: _ask(sarvam, "thing", world.thing_schema(), [
        {"role": "system", "content": FORM_RULES + PLACED[order["hold"]]},
        {"role": "user", "content": f"{order['name']}: {order['look']}"}], build, 4200))


PEOPLE = re.compile(r"\b(man|woman|boy|girl|child|lady|guy|person|human|elder|grand\w+|robot|android|golem|elf|fairy|angel|demon|warrior|knight|king|queen|prince|princess)\b", re.I)


def bodies(characters):
    """What kind of body each character has, in words, or "person"."""
    out = {}
    for c in characters:
        design = (c.get("source") or {}).get("design")
        if design:
            out[c["id"]] = "person" if design["stance"] in ("person", "upright") else f"{design['like']}, {design['stance'].replace('_', ' ')}"
        else:  # it has no body yet, but its description starts with what it is
            first = re.split(r"[.,;]", c.get("description", ""))[0]
            out[c["id"]] = "person" if not first or (c.get("source") or {}).get("type") in ("maker", "vrm") or PEOPLE.search(first) else first
    return out


def invent(sarvam, idea, story, characters, lines, seconds=None, progress=lambda text: None):
    """Everything that this film needs and the catalogue does not have.

    Returns {"moves", "things", "guide": what each move is for and who has which object, "notes": what did not work}.
    """
    progress("Planning the action")
    wanted, notes = plan(sarvam, idea, story, characters, lines, seconds), []
    kinds, things, moves = bodies(characters), {}, {}

    def attempt(kind, order, task):
        try:
            return kind, order, task()
        except (PlanError, SarvamError, ValueError) as error:
            return kind, order, error

    progress(f"Inventing {len(wanted['moves'])} moves" + (f" and {len(wanted['things'])} objects" if wanted["things"] else ""))
    by_id = {thing["id"]: thing for thing in wanted["things"]}
    with ThreadPoolExecutor(AT_ONCE) as pool:
        jobs = [pool.submit(attempt, "thing", order, lambda order=order: build_thing(sarvam, order)) for order in wanted["things"]]
        jobs += [pool.submit(attempt, "move", order, lambda order=order: write_move(sarvam, order, kinds[order["who"]], by_id.get(order["thing"]))) for order in wanted["moves"]]
        for job in jobs:
            kind, order, made = job.result()
            if isinstance(made, Exception):
                notes.append(f"{order['name']} could not be built and is left out." if kind == "thing" else
                             f"The move {order['name']!r} could not be written. {CATALOGUE['moves'][order['nearest']]['label']} is used instead.")
            else:
                (things if kind == "thing" else moves)[order["id"]] = made
    guide = [{**order, "move": order["id"] if order["id"] in moves else order["nearest"], "seconds": moves[order["id"]]["beats"][-1]["time"] if order["id"] in moves else order["seconds"]} for order in wanted["moves"]]
    owners = {order["id"]: order["who"] for order in wanted["things"] if order["id"] in things and order["from_start"]}
    for one in guide:
        one["thing"] = one["thing"] if one["thing"] in things else None
    return {"moves": list(moves.values()), "things": list(things.values()), "owners": owners, "guide": guide, "notes": notes}
