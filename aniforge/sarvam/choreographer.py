"""The director of the action: turns a scene into shots in which every body knows what to do.

One request writes the whole scene as shots. The model names actions from shared/motion.py, their order and who stands where. It never
describes a pose, because it cannot see one. staging.py works out the timing and the places. Then every object of the scene gets a request
of its own. The answers are only ever data that is checked, never code.
"""

import re
from concurrent.futures import ThreadPoolExecutor

from .. import sculta
from ..shared import effect, face, formats, light, motion, tension, view, world
from ..shared.formats import CATALOGUE, _list, _number, _object, _one_of
from ..shared.job import takes, together
from . import arc, cutting, staging
from .client import SarvamError, UncertainCharge
from .director import PlanError, _ask, excludes_rain
from .set_designer import _patient, effect_schema

AT_ONCE = 3
MOST_THINGS, MOST_ACTS, MOST_SHOTS, MOST_VIEWS = 4, 7, 24, 4
STARTS = ("as_before", "stand", "crouch", "kneel", "knees", "sit", "lie_back", "lie_front", "curl")
STANDS = ("facing", "side_by_side", "one_behind_the_other", "back_to_back")
SHOWS = ("all", "one", "hand", "foot", "object", "eyes")  # whose hand it is, or who the one is, says `on`
FROM_SOMEBODY = tuple(name for name in effect.AT if name not in effect.AIRY)  # what is in the air belongs to the place


def _words(names=None):
    """The list of actions for the model, one line for each kind."""
    titles = {"acting": "Acting, works while somebody stands, kneels, sits or lies", "whole": "With the whole body, on the spot", "together": "With the partner, both close to each other", "object": "With an object",
              "travel": "Going", "posture": "Down and up", "air": "Through the air", "attack": "Attacks at the partner", "defence": "Getting out of the way", "reaction": "Being hit and falling"}
    lines = []
    for kind, title in titles.items():
        found = [f"{name} ({word['seconds']:g} s): {word['label']}" for name, word in motion.ACTIONS.items() if word["kind"] == kind and (names is None or name in names)]
        if found:
            lines.append(f"{title}:\n  " + "\n  ".join(found))
    return "\n".join(lines)


SCENE_RULES = f"""You are the director of a short anime film. You turn a scene into shots, and a 3D renderer plays exactly what you write. Answer only in the given JSON format.

How to tell it so that everybody understands it, also without sound:
- First write scene: the whole scene in plain words, as you would tell it to the actors. Who stands where, what everybody does with the body step by step, what it does to the other one, how it ends.
- Follow the scene that you are given, event by event, in its order. If it is already written as shots, make exactly these shots. Leave no event out and invent nothing that contradicts it.
- Every shot shows what its own text says and no more. What belongs to the next shot happens there, and nothing is shown twice.
- One shot tells one thing. A cause and its result belong into the same shot: the blow and the fall, the gift and the smile, the stumble and lying there.
- A film is a wave. Decide first what its big_moment is: the one moment for which the audience came, such as the blow that decides, the leap, the embrace, the word that changes everything. Then build up to it, and let it go again. The field tension of every shot says where it is in this wave. calm: {tension.LEVELS['calm']}. Long pictures, small gestures. rising: {tension.LEVELS['rising']}. Somebody hesitates, breathes in, steps nearer, and every shot is a little nearer and shorter than the one before. peak: {tension.LEVELS['peak']}. It is bigger than everything else in the film: not one more punch, but the strongest action that the scene allows, with the most views and the strongest effects. release: {tension.LEVELS['release']}. One or two quiet shots, a face and the whole place.
- A film in which everything is loud has no big moment.
- Fill gaps with small acting: a look, a sigh, a hesitation, a nod. Nobody only stands there for a whole shot unless the stillness itself is the point.
- Bodies follow each other: whoever fell lies there in the next shot, too, until they rise. Whoever sat down is still sitting.

The fields of a shot:
- shows: what the audience sees, in one sentence.
- tension: calm, rising, peak or release. One shot is the peak, or two in a film of more than five shots, but never two in a row. The app itself lets everybody hold the breath before the strongest action of the peak and shows this action in slow motion, so write no pause for it.
- start: the posture of each character when the shot begins, in the order of the characters. as_before: as the shot before has left them, in the first shot they stand. If the scene says that somebody is already in another posture, name it: stand, crouch, kneel (on one knee), knees (on both knees), sit, lie_back, lie_front (on the belly) or curl (curled up on the side). Somebody who sleeps, freezes or has fallen before the film does not stand.
- line: number of the line that is spoken in this shot, or 0. Every line is used exactly once, in order. One line for each shot. A speaking shot shows the speaker, and the speaker does something small.
- visible: the numbers of the characters who are there in this shot.
- stand: how they stand at the start of the shot. facing: they look at each other. side_by_side: next to each other, both turned to the camera. one_behind_the_other: both go in the same direction, for a chase or a walk together, and first is the number of the one in front. back_to_back.
- apart: touching, near (an arm's length), normal (a few steps) or far (across the place).
- views: 1 to {MOST_VIEWS} pictures of the same shot. See "How to film it".
- effects: usually none. {', '.join(name for name in CATALOGUE['effects'] if name != 'title_card')}. Rain only if it rains in the scene. dust for falls and slides, impact_frame and shake_strong only in the peak, energy_glow only for supernatural power.
- strength: 0 to 1, how strongly it is acted.
- light: the place already has its own light, so most shots are natural, none, natural. Change it only in the two to five shots in which the feeling turns or something terrible or wonderful happens, and the audience will feel it without knowing why. from: {'; '.join(f"{name} is {what}" for name, what in light.FROM.items())}. tone, the colours of the whole picture: {'; '.join(f"{name} ({what})" if what else name for name, what in light.TONE.items())}. focus: {'; '.join(f"{name}: {what}" for name, what in light.FOCUS.items())}.
- feelings: what a face shows. The audience loves a film for its faces, so nobody has an empty one. who: the number of the character. feels: one word from this list, the one that a good actor would choose, and not the first that comes to mind: {'; '.join(f"{name} ({what})" if what else name for name, what in face.FEELS.items())}. from_act: the number of the action with which it begins, or 0 for the whole shot. more: usually empty, or at most 2 of {'; '.join(f"{name}: {what}" for name, what in face.MORE.items())}.
  Everybody who is seen in a shot has a feeling with from_act 0, also who only listens. Faces live from the change: when something happens, somebody feels something new, so give a second feeling with the number of the action that causes it. Worried, then relieved. Smirk, then shocked. A calm face that only at the end shows holding_tears is stronger than one that cries all the time. Two people in the same moment rarely feel the same.
  Faces as in a comic are a joke and belong only into light, funny moments, never into the peak, a fight for life or grief: {'; '.join(f"{name}: {what}" for name, what in face.COMIC.items())}. At most two or three in a whole film, and none in a serious one.
- flies: which of your own_effects can be seen in this shot, at most 2. effect is its number, who is the number of the character it belongs to, from_act the number of the action with which it begins, or 0 for the whole shot. Whatever still burns or glows in the next shots is listed there again. Mostly empty.
- acts: 1 to {MOST_ACTS} actions, in the order in which they happen.

The fields of an action:
- who: the number of the character. do: one word from the list below, nothing else. Use the word that shows best what happens. Combine several words for something bigger: sneak, then duck, then sweep.
- when: then means after everything before it is over. with means at the same time as the action before it, done by somebody else.
- After an attack, write what the other one does, with when=with: duck, dodge, block, parry or hop_back if it misses, or swept, trip, collapse or stumble if it hits in a special way. The app lets them duck in time and fall at the moment of the blow. Without an answer the attack hits, and the app adds the reaction.
- to: partner is the other one, away turns round and goes from the other one, in comes into the picture, out turns round and leaves it. up, down, left, right, around and camera are for looking, pointing, reaching. none if it does not matter.
- manner: {', '.join(motion.MANNERS)} or none. It changes speed, posture and face, so use it: walk tired, laugh happy, play careful, run scared.
- at: for blows and cuts: head, chest or legs. side: the hand that acts, left or right. free_hand: where a hand is meanwhile, for example forward while running after a train. metres: how far somebody goes or leaps, or 0. none and 0 if it does not matter.
- thing: the number of the object that is used in this action, or 0. What somebody drops, or what the wind or somebody else tears out of the hands, is gone with lose. Whoever runs after it does run with this thing. It comes back out of the air with jump_catch or catch, and from the ground with pick_up. slow: true only if the scene itself asks for slow motion here.
- Somebody who wants to hit, hug or give something far away first does run or walk with to=partner.
- An action takes the seconds in brackets. A shot may take at most 8 seconds.

How to film it. The app finds the exact place of the camera. You choose with words, like a director of action anime who wants to thrill the audience:
- A shot has 1 to {MOST_VIEWS} views. The first one begins with the shot. Every further one is a cut to another place, while the action goes on. from_act: the number of the action with which it begins. Two views with from_act 1 are a short look before anything happens, and then the action. A number after the last action is a picture of what it has done to somebody. on_hit: true if the film cuts right before the blow of this action lands and shows the blow from the new place.
- on: the number of the character whom this picture is about. show: all is everybody, one is that character, and hand, foot, object or eyes is a part of them.
- size: {'; '.join(f"{name} is {what}" for name, what in view.SIZE.items())}.
- side: {'; '.join(f"{name} is {what}" for name, what in view.SIDE.items())}.
- height: {'; '.join(f"{name} is {what}" for name, what in view.HEIGHT.items())}.
- lens: {'; '.join(f"{name} is {what}" for name, what in view.LENS.items())}. tilt: none, slight or strong.
- move: {'; '.join(f"{name}: the camera {what}" for name, what in view.MOVE.items())}.

Pictures that work, to choose from and to vary (show size side height lens tilt move):
- the place: all far quarter low wide none rise, or all far side high wide none sink
- eyes before a fight or a decision: eyes detail front level long none push_in
- the hand at the weapon, the foot that steps forward: hand detail quarter low wide slight still, foot detail side ground wide slight still
- the blow at the audience, on the attacker, on_hit true: one half partner low extreme strong still
- the kick or the sweep where it lands, on_hit true: foot detail side ground wide slight still
- everything at a glance: all whole side low wide slight follow, or all whole quarter level normal none hand_held
- the fall and the one who lies there: one whole quarter ground wide slight hand_held, or all whole side top normal none orbit
- a run: one whole quarter low wide slight follow, foot detail side ground wide none follow, one half front level long none follow
- strength: one half front ground wide slight rise. Small, lost or lonely: one far front high wide none pull_out
- a shock: one face front level wide slight crash_in. A sudden look from one to the other: one half quarter level normal none whip
- a feeling: one face quarter level long none push_in. A hug, a dance, a stand-off: all half quarter level long none orbit
- talk: one half quarter level normal none drift, or one face quarter level long none push_in
- a feeling that changes: one face front level normal none still, long enough to see both. Nobody can read a face with size whole or far, or from behind. Every feeling that matters gets a view with size half or face of the one who feels it.

Rules for the pictures:
- If the scene says how a shot is filmed, one of its views does exactly that.
- Talk and quiet acting get one view, seldom two. A fight, a fall, a jump or a chase gets 2 or 3. Only the peak gets 4: a look before, the action as a whole, the moment that counts from a daring place, and what it did.
- A view shows somebody while they do something: from_act is an action of the one in on, or one that is done to them. Nobody cheers, cries or falls outside of the picture.
- The audience has to understand: every fight, fall, jump and run has one view with size whole. An action shorter than one second gets no view of its own, except on_hit.
- Every cut changes size and height, also from one shot to the next. In a film with action use at least five different heights and sides, both eyes and hand or foot, and once a blow or a leap that comes at the audience.
- tilt strong and lens extreme only in the two or three strongest moments. Talk has tilt none.

things: objects that the scene really needs in somebody's hands or right in front of them, at most {MOST_THINGS}. Never a character, a part of a body, clothes, furniture of the place or a vehicle. because: copy the words of the scene that ask for it. If two people fight with weapons, each of them needs one. from_start is true if the character has it from the first shot on, false if it is picked up later. hold is how it is held once somebody has it, also if it lies on the ground before: {'; '.join(f"{name}: {what}" for name, what in world.HOLDS.items())}. look: shape, parts, size in centimetres, materials and colours, so that somebody can build it. Original design, no brand and no logo.

own_effects: at most {effect.MOST} kinds of small things that fly, glow or burst at the big moments of this film, invented for it. The renderer draws them from your words. Snow, petals and dust in the air of the place are made elsewhere, and so are rain and the reaction to a blow.
- name. shape: {'; '.join(f"{name} ({what})" if what else name for name, what in effect.SHAPES.items())}. moves: {'; '.join(f"{name} ({what})" if what else name for name, what in effect.MOVES.items())}. at: {'; '.join(f"{name} ({what})" if what else name for name, what in effect.AT.items() if name not in effect.AIRY)}.
- colour and second: its two colours as the audience sees them. glows: true for fire, magic, sparks and lightning. size, amount, speed. because: the words of the scene that ask for it.
- They belong to the world of the film. A fight with swords has sparks where the blades meet and splinters of the floor where somebody falls. Music has notes or rings of sound. Joy in a comedy has stars, tears fall from the eyes of whoever cries. Flames, lightning and ribbons of light are for power, speed and magic: for a goal of the century or the solo of a guitar, not for a goodbye.
- One or two for the strongest moments. Quiet talk has none.

The actions:
{_words()}

Example. "He swings at her head. She ducks, spins and kicks his legs away. He crashes onto his back. She gets up and holds the blade at him": two shots.
Shot 1, facing, near: 2 slash at=head to=partner then; 1 duck with; 1 sweep to=partner then; 2 swept with. Views: on 2 eyes detail front level long push_in, from_act 1; all whole side low wide slight follow, from_act 1; on 1 foot detail side ground wide slight still, from_act 3 on_hit true; on 2 one whole quarter ground wide slight hand_held, from_act 4.
Shot 2, she is above him: 1 rise then; 1 aim to=down then. Views: on 1 one half partner ground wide rise, from_act 1; on 2 one face quarter top long push_in, from_act 3."""

FORM_RULES = """You build one object for a 3D anime film from simple forms. Output one compact plan, no code. Centimetres. Original design, no brand, no writing.
Forms:
- ellipsoid and box: points=[[centreX,centreY,centreZ],[halfX,halfY,halfZ]].
- sweep: points=[[x,y,z,widthRadius,thicknessRadius],...], a tapered tube along at least 2 different centres. Good for blades, handles, necks, legs, curved and round bodies. Radii at least 0.05.
- mesh: points are XYZ vertices, triangles are three zero-based indices with outward winding, all faces triangulated. Only for simple angular parts. For all other shapes triangles=[].
- finish: cel is painted, facet has hard edges, metal shines, light glows. colour as #rrggbb, with clear contrast between the parts.
- copies and step: the form repeated, each time moved by step. 1 and [0,0,0] for a single one. Good for strings, frets, planks, spokes.
Use 4 to 20 forms: a strong silhouette first, then the details that make it recognisable at a glance. The outline alone has to say what it is: an electric guitar has a waist and two horns beside a long neck, an acoustic one a round hole, a sword a bright steel blade and a guard, a suitcase corners and a handle. All pieces touch. Real proportions and real size next to a person of 165 cm. No ground, no hand, no person.
"""
_FIST = ("The middle of the fist is at [0,0,0], and the handle runs through it along X. +X comes out of the fist on the side of the thumb: the blade, the flame, the canopy or the head of the tool is there. "
         "+Z points away from the holder: the cutting edge or the front. The handle has a radius of 1.2 to 2 there. A blade is a sweep along X: its widthRadius goes towards the edge, along Z, and its thicknessRadius along Y. end is the far tip on +X. If a second hand can hold it too, two_hands is true and second is its place on the handle, 8 to 14 cm from the first, towards -X. ")
PLACED = {
    "weapon": "It is swung with the right fist. " + _FIST + "The part in front of the hand is longer than 45 cm, for a sword 70 to 90.",
    "fist": "It is carried upright in one fist. " + _FIST + "A mug stands beside the fist in the direction in which it should be.",
    "hang": "It hangs from the right fist beside the leg. The middle of the fist is at [0,0,0], and the handle or strap runs through the fist along X, with a radius of 0.8 to 1.6 there. Z is up: everything hangs below the handle at negative Z, and nothing is higher than Z=4. +X is the direction in which the holder walks, Y is the thickness, 6 to 24. two_hands is false, second is [0,0,0], end is its lowest point.",
    "palm": "It lies on the open hand or between two hands. Its middle is at [0,0,0]. Z is up, X goes from the right hand to the left hand. two_hands is true if it is wider than 14 cm, and second is then the edge on the side of the left hand. end is its edge on +X. For a sweep along X widthRadius goes along Y and thicknessRadius along Z.",
    "sheet": "Two hands hold it up at its left and its right edge, and its face looks to the front. Its middle is at [0,0,0]. X goes from the right hand to the left hand, Y is up, +Z is the front, away from the holder. It is wide in X and Y and thin in Z. "
             "Whatever hangs from it, such as the tail of a kite, goes down along -Y and is at most 90 long. two_hands is true, second and end are the edge on +X. For a sweep along X widthRadius goes along Y and thicknessRadius along Z.",
    "body": "It hangs in front of the belly. The place where the right hand works is at [0,0,0]: the strings over the sound hole, the skin of the drum, the rim of the basket. +X goes to the holder's left, where the neck of a guitar is. +Z is the front, away from the holder, so the back of the object is at negative Z. "
            "+Y is up. So the flat face of a guitar is wide in X and Y, thin in Z, and its strings are at positive Z. For a sweep along X widthRadius goes along Y and thicknessRadius along Z. "
            "An electric guitar, for example: its body is one sweep through [-24,0,0], [-14,0,0], [-3,0,0], [7,0,0], [14,0,0] with the widths 12, 17, 12, 14, 7 and a thickness of 2.4, never a disc. Two horns are short sweeps from [7,9,0] to [21,13,0] and from [7,-9,0] to [19,-12,0]. A light plate and two dark pickups lie on +Z, the neck is a box from X=13 to 64, the head is wider than the neck, and six strings are one thin sweep with copies=6 and step=[0,1,0]. "
            "Leave out the strap and any cable. two_hands is true, and second is where the left hand holds it, for a guitar about 45 cm along the neck. end is the far end on +X.",
    "ground": "It stands or lies on the ground. Z is up and its lowest point is at Z=0. +X is to the left of the person who stands or kneels behind it. two_hands is false, second is [0,0,0], end is its highest point.",
}


def _form(shape, points, colour, finish="cel"):
    return {"shape": shape, "finish": finish, "colour": colour, "points": points, "triangles": [], "copies": 1, "step": [0, 0, 0]}


LARGEST = 240  # centimetres that an object may be long which somebody carries
# What is used if an object cannot be built: plain, but the action still makes sense.
PLAIN = {
    "weapon": dict(second=[-11, 0, 0], end=[80, 0, 0], forms=[_form("sweep", [[4, 0, 0, 2, .5], [60, 0, .5, 1.8, .4], [80, 0, 1.5, .3, .2]], "#c8d0dc", "metal"), _form("sweep", [[-17, 0, 0, 1.6, 1.6], [4, 0, 0, 1.6, 1.6]], "#402018"), _form("sweep", [[3, 0, 0, 4, 4], [5, 0, 0, 4, 4]], "#b08a30")]),
    "fist": dict(second=None, end=[24, 0, 0], forms=[_form("sweep", [[-10, 0, 0, 1.6, 1.6], [16, 0, 0, 1.6, 1.6]], "#6b4a2c"), _form("ellipsoid", [[20, 0, 0], [6, 4, 4]], "#e8c060")]),
    "hang": dict(second=None, end=[0, 0, -44], forms=[_form("sweep", [[-9, 0, -9, 1, 1], [-7, 0, 0, 1, 1], [7, 0, 0, 1, 1], [9, 0, -9, 1, 1]], "#3a2618"), _form("box", [[0, 0, -26], [24, 8, 17]], "#7a4a28"), _form("box", [[0, 0, -22], [24.4, 8.4, 1.2]], "#c8a050")]),
    "palm": dict(second=None, end=[8, 0, 0], forms=[_form("box", [[0, 0, 3], [8, 6, 3]], "#c08040"), _form("box", [[0, 0, 6.4], [8.4, 6.4, .8]], "#e0b060")]),
    "sheet": dict(second=[16, 0, 0], end=[16, 0, 0], forms=[_form("box", [[0, 0, 0], [16, 21, .3]], "#f0e8d4"), _form("box", [[0, 3, .3], [12, 11, .2]], "#c8643c")]),
    "body": dict(second=[40, 0, 2], end=[68, 0, 2], forms=[_form("ellipsoid", [[-6, 0, -4], [19, 16, 4]], "#b0402c"), _form("sweep", [[8, 0, -1, 2.2, 2.2], [60, 0, 1, 2, 2]], "#5a3a20"), _form("box", [[66, 0, 1], [6, 3.4, 1.2]], "#241812")]),
    "ground": dict(second=None, end=[0, 0, 22], forms=[_form("ellipsoid", [[0, 0, 11], [11, 11, 11]], "#e8e4d8"), _form("ellipsoid", [[0, -5, 14], [6.4, 6.4, 6.4]], "#303438")]),
}


def _slug(name, taken):
    base = "own_" + (re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:20].strip("_") or "thing")
    found, n = base, 2
    while found in taken:
        found, n = f"{base}_{n}", n + 1
    return found


def _maybe_one(names):
    return _one_of(("none", *names))


def view_schema(people):
    whole = lambda low, high: _number(low, high) | {"type": "integer"}
    return _object(on=whole(1, people), show=_one_of(SHOWS), **{key: _one_of(view.FIELDS[key]) for key in ("size", "side", "height", "lens", "tilt", "move")}, from_act=whole(1, MOST_ACTS + 1), on_hit={"type": "boolean"})


def shot_schema(people, lines, things, views=MOST_VIEWS):
    """One shot, as the director of the action writes it."""
    text = {"type": "string", "minLength": 1, "maxLength": 220}
    whole = lambda low, high: _number(low, high) | {"type": "integer"}
    act = _object(who=whole(1, people), do=_one_of(motion.ACTIONS), when=_one_of(("then", "with")), to=_maybe_one(motion.TO), manner=_maybe_one(motion.MANNERS), at=_maybe_one(motion.HEIGHTS), side=_maybe_one(motion.SIDES), free_hand=_maybe_one(motion.HANDS),
                  metres=_number(0, 12), thing=whole(0, things), slow={"type": "boolean"})
    return _object(shows=text, tension=_one_of(tension.LEVELS), start=_list(_one_of(STARTS), people, people), line=whole(0, lines), visible=_list(whole(1, people), 1, people), stand=_one_of(STANDS), apart=_one_of(staging.APART), first=whole(0, people), views=_list(view_schema(people), 1, views),
                   effects=_list(_one_of(name for name in CATALOGUE["effects"] if name != "title_card"), 0, 3), strength=_number(0, 1), light=light_schema(), feelings=_list(_object(who=whole(1, people), feels=_one_of(face.FEELS), from_act=whole(0, MOST_ACTS), more=_list(_one_of((*face.MORE, *face.COMIC)), 0, 2)), 1, face.MOST - 2),
                   flies=_list(_object(effect=whole(1, effect.MOST), who=whole(1, people), from_act=whole(0, MOST_ACTS)), 0, 2), acts=_list(act, 1, MOST_ACTS))


def light_schema():
    return _object(**{name: _one_of(words) for name, words in light.FIELDS.items()})


def scene_schema(people, lines, least, most):
    text = {"type": "string", "minLength": 1, "maxLength": 400}
    thing = _object(name=text, because=text, who=_number(1, people) | {"type": "integer"}, from_start={"type": "boolean"}, hold=_one_of(world.HOLDS), look=text)
    return _object(scene={"type": "string", "minLength": 1, "maxLength": 2200}, big_moment=text, things=_list(thing, 0, MOST_THINGS), own_effects=_list(effect_schema(FROM_SOMEBODY), 0, effect.MOST), shots=_list(shot_schema(people, lines, MOST_THINGS), least, most))


def _what(words):
    """The thing itself in a description: "A small fox with orange fur, two years old" is a fox."""
    first = re.split(r"[.,;:(]|\b(?:with|in|of|who|that|wearing|carrying|holding|from|made)\b", words.strip().lower())[0]
    return (re.findall(r"\w+", first) or [""])[-1]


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


def _wanted_things(answer, people, characters, words):
    """The objects of the answer that somebody has asked for, with IDs. {number in the answer: thing}"""
    found, taken = {}, set()
    beings = {_what(c.get("description", "")) for c in characters} | {c["name"].lower() for c in characters}
    for number, raw in enumerate(answer, 1):
        asked, what = [w for w in re.findall(r"\w+", raw["because"].lower()) if len(w) > 3], _what(raw["name"])
        if not {what, what.rstrip("s"), f"{what}s"} & words and (not asked or sum(w in words for w in asked) < len(asked) / 2) or what in beings:
            continue  # nobody asked for it, or it is somebody and not something
        name = _slug(raw["name"], taken)
        taken.add(name)
        found[number] = {"id": name, "name": raw["name"].strip()[:80], "because": raw["because"].strip()[:200], "who": people[min(len(people), max(1, int(raw["who"]))) - 1], "from_start": bool(raw["from_start"]), "hold": raw["hold"], "look": raw["look"]}
    return found


def _carried(things, score):
    """How every object is held follows from what is done with it. A model says that a guitar belongs on the ground because it lies there when the film begins, and then the boy plays the air."""
    for thing in things:
        acts = [act for shot in score for act in shot["acts"] if act["thing"] == thing["id"] or act["thing"] is None and act["who"] == thing["who"] and motion.ACTIONS[act["do"]].get("thing")]
        done = {act["do"] for act in acts}
        lifted = done & {"pick_up", "take", "catch", "jump_catch", "lose", "give", "show"} or STRINGS.search(thing["name"])
        if thing["hold"] == "ground" and lifted and not done & {"kick_ball", "overhead_kick"}:
            thing["hold"] = "body" if "play" in done else "palm"
        if acts and acts[0]["do"] == "pick_up" and thing["hold"] != "ground":
            thing["from_start"] = False  # it lies there until then
    return things


def _shot(raw, people, lines, things, effects=()):
    """One shot of the answer with IDs in place of numbers. effects: what the director has invented for this film."""
    name = lambda number: people[int(number) - 1] if 1 <= int(number) <= len(people) else None
    acts = []
    for act in raw["acts"]:
        one = {**{key: act[key] for key in ("do", "when", "to", "manner", "at", "side", "metres")}, "who": name(act["who"]), "thing": things.get(int(act["thing"]), {}).get("id"), "slow": bool(act.get("slow"))}
        acts.append({**one, "hand": act["free_hand"]})
    return {**raw, "acts": acts, "start": {who: posture for who, posture in zip(people, raw["start"]) if posture != "as_before"}, "line": lines[int(raw["line"]) - 1]["id"] if 1 <= int(raw["line"]) <= len(lines) else None, "visible": [name(n) for n in raw["visible"] if name(n)], "first": name(raw["first"]),
            "views": [{**one, "on": name(one["on"]), "from_act": int(one["from_act"])} for one in raw["views"]],
            "feelings": [{"who": name(one["who"]), "feels": one["feels"], "from_act": int(one["from_act"]), "more": list(one["more"])} for one in raw.get("feelings", ()) if name(one["who"])],
            "shows": [{"effect": effects[int(one["effect"]) - 1], "who": name(one["who"]), "from_act": int(one["from_act"])} for one in raw.get("flies", ()) if 1 <= int(one["effect"]) <= len(effects) and effects[int(one["effect"]) - 1]]}


def cast_list(characters):
    kinds = bodies(characters)
    animals = {name for name, kind in kinds.items() if kind != "person"}
    cast = "\n".join(f"{n}. {c['name']}: {c.get('description', '')}" + (f" This body is no person ({kinds[c['id']]}). It can only do: {', '.join(motion.ANIMAL)}." if c["id"] in animals else "") for n, c in enumerate(characters, 1))
    return cast, animals


def direct(sarvam, idea, story, characters, lines, seconds=None, progress=lambda text: None):
    """The whole film as shots, and the objects that it needs.

    seconds: how long the film may be, or None. Returns {"shots", "things", "scene": the scene in words, "notes": what did not work}.
    """
    people, notes = [c["id"] for c in characters], []
    cast, animals = cast_list(characters)
    spoken = "\n".join(f"{n}. {next(c['name'] for c in characters if c['id'] == line['who'])}, {line['direction']}: \"{line['meaning']}\"" for n, line in enumerate(lines, 1)) or "Nobody speaks. The film is told with bodies and faces only."
    room = seconds or max(20.0, 3.4 * len(lines) + 14)
    written = len(re.findall(r"^\s*(?:shot|scene)\s*\d+", idea, re.I | re.M))
    least, most = (written, written + 2) if 2 <= written <= MOST_SHOTS - 2 else (max(3, round(room / 4.6)), min(MOST_SHOTS, max(4, round(room / 2.6))))
    # One shot carries at most one line. Keep long stories on the existing simple
    # direction path if one scene cannot fit, without issuing an impossible request.
    if len(lines) > MOST_SHOTS:
        raise PlanError(["The scene has more lines than available shots."], None)
    most = max(most, len(lines))
    least = min(most, max(least, len(lines)))
    words = set(re.findall(r"\w+", " ".join([idea, story, *(c.get("description", "") for c in characters), *(line["meaning"] for line in lines)]).lower()))
    tries, rain, aura = [], re.search(r"\b(?:rain\w*|drizzl\w*|storm\w*|monsoon|downpour|wet)\b", idea, re.I) and not excludes_rain(idea), re.search(r"\b(?:aura|magic\w*|superpower\w*|power.?up|energy|glow\w*)\b", idea, re.I)

    def build(answer):
        tries.append(1)
        found = _wanted_things(answer["things"], people, characters, words)
        own = [None if effect.is_rain(row) else effect.settle(row) for row in answer.get("own_effects", ())]
        # A physical rim or a painted accent is not a wave of energy.
        # Preserve indices for the model's references to other effects.
        if not aura and not re.search(r"\b(?:waves?|ripples?|puls\w*|sonic|sound\w*|music\w*|shockwave\w*|rings? of light)\b", idea, re.I):
            own = [None if row and row["shape"] == "ring" and row["at"] == "thing" and row["moves"] == "waves" else row for row in own]
        score = cutting.read_faces(cutting.noticed(arc.shape(cutting.thrill([_shot(raw, people, lines, found, own) for raw in answer["shots"]]))), {line["id"]: line["who"] for line in lines})
        things = _carried(list(found.values()), score)
        for shot in score:
            shot["effects"] = [e for e in shot["effects"] if (e != "energy_glow" or aura) and (e not in ("rain", "rain_slow") or rain)]
        problems, order = [], [shot["line"] for shot in score if shot["line"]]
        if order != [line["id"] for line in lines]:
            problems.append(f"Use every line exactly once and in order: 1 to {len(lines)}. You used {[int(line[-2:]) for line in order]}." if lines else "Nobody speaks, so line is 0 in every shot.")
        shots, small = staging.stage(score, lines, characters, things, animals)
        long = sum(shot["seconds"] for shot in shots)
        if seconds is not None and long > seconds * 1.35:
            small.append(f"The film takes {long:.0f} seconds and may take {seconds:.0f}. " + " ".join(f"Shot {n} takes {s['seconds']:.1f}." for n, s in enumerate(shots, 1)) + " Leave out what matters least, or use shorter actions.")
        if len(tries) > 1 or not small:  # what is left of the small problems is put right here
            shots, small, left = staging.fit(score, lines, characters, things, animals, seconds)
            notes[:] = [text for text in small if "takes" not in text] + ([f"{left} shot{'s were' if left > 1 else ' was'} left out, because the film may only take {seconds:.0f} seconds."] if left else [])
            small = []
        shots = [{"id": f"shot_{n:02}", **shot} for n, shot in enumerate(shots, 1)]
        held = {thing for shot in shots for thing in shot.get("holds", {}).values()}
        things = [thing for thing in things if thing["id"] in held]
        return {"shots": shots, "things": things, "scene": answer["scene"].strip()}, problems + (small or formats.check_shots(shots, [line["id"] for line in lines], people, seconds, things))

    progress("Directing the scene")
    asked = f"The scene, as the user has described it:\n{idea}\n\nIn short: {story}\n\nCharacters:\n{cast}\n\nLines, in this order:\n{spoken}\n\nMake {least} to {most} shots" + (f" that take about {seconds:.0f} seconds together, never more." if seconds else ".")
    made = _patient(lambda: _ask(sarvam, "scene", scene_schema(len(people), len(lines), least, most), [{"role": "system", "content": SCENE_RULES}, {"role": "user", "content": asked}], build, 3600 + most * 560))
    built = []
    if made["things"]:
        progress(f"Building {len(made['things'])} object" + "s" * (len(made["things"]) > 1))

        def attempt(order):
            try:
                return build_thing(sarvam, order, notes)
            except UncertainCharge:
                raise
            except (PlanError, SarvamError, ValueError):
                notes.append(f"{order['name']} could not be built as described. A plain one is used.")
                return {"id": order["id"], "name": order["name"], "because": order["because"], "hold": order["hold"], **PLAIN[order["hold"]]}
        with ThreadPoolExecutor(AT_ONCE) as pool:
            built = list(pool.map(attempt, made["things"]))
    return {**made, "things": built, "notes": notes}


def _filmed_now(shot, everybody):
    """How a shot is filmed, in the words of a view."""
    if "view" not in shot:
        return f"the simple camera {shot['camera']}"
    on = f" on={everybody.index(shot['focus_on']) + 1}" if shot.get("focus_on") in everybody else ""
    return " ".join(f"{key}={word}" for key, word in shot["view"].items()) + on


def feels_now(run, characters):
    """What everybody feels in all pictures of one action, in words. It is told to the director before a change."""
    names, clock, rows = {c["id"]: c["name"] for c in characters}, 0.0, {}
    for one in run:
        begin = clock - (one.get("goes_on") or 0)
        for row in one.get("faces", ()):
            rows.setdefault((round(max(0.0, begin + row["start"]), 1), row["who"], row["feels"]), row)
        clock = begin + one["seconds"]
    return "; ".join(f"{face.sentence(row, names.get(who, who))}{f' from {at:g} s on' if at else ''}" for (at, who, _), row in sorted(rows.items(), key=lambda one: one[0][:2])) or "nothing special"


def redirect(sarvam, project, shot, wish):
    """What the user asks for, either only for this picture or for the whole action that it shows. Returns (sentence about the change, the shots that take the place of all pictures of this action)."""
    characters, everybody = project["characters"], [c["id"] for c in project["characters"]]
    things = [{**thing, "from_start": False, "who": None} for thing in project.get("things", ())]
    cast, animals = cast_list(characters)
    same = together(project["shots"], shot["id"])
    run = [formats.full_shot(one) for one in project["shots"] if one["id"] in same]
    first, acts, seen = run[0], takes(run)[same[0]][2], formats.visible_ids(shot, characters)
    line = next((line for line in project["lines"] if line["id"] in [one["line"] for one in run]), None)
    has = []
    for one in run:  # the effects that this action has already
        has += [row["effect"] for row in one.get("shows", ()) if row["effect"] not in has]
    schema = _object(summary={"type": "string", "minLength": 1, "maxLength": 200}, view=_list(view_schema(len(everybody)), 0, 1), light=_list(light_schema(), 0, 1),
                     own_effects=_list(effect_schema(FROM_SOMEBODY), 0, 2), shot=_list(shot_schema(len(everybody), 1 if line else 0, len(things)), 0, 1))

    def build(answer):
        fresh = [effect.settle(row) for row in answer["own_effects"] if not effect.is_rain(row)]
        if (answer["view"] or answer["light"] or fresh) and not answer["shot"]:  # everybody does the same, and only this picture looks different
            new, wrong = {key: value for key, value in shot.items() if key != "light" or not answer["light"]}, []
            if answer["light"] and light.tidy(answer["light"][0]):
                new["light"] = light.tidy(answer["light"][0])
            if answer["view"]:
                on = everybody[int(answer["view"][0]["on"]) - 1]
                words = view.tidy({key: answer["view"][0][key] for key in view.FIELDS}, len(seen))
                new |= {"view": words, "camera": view.nearest(words), **({"focus_on": on} if on in seen else {})}
                wrong = [] if on in seen else ["on has to be somebody who is in this shot."]
            if fresh:  # it belongs to whom the picture is about
                who = new.get("focus_on") if new.get("focus_on") in seen else seen[0]
                new["shows"] = [*shot.get("shows", ()), *({"effect": row, "who": who, "start": 0.0} for row in fresh)][-effect.MOST_SHOWN:]
            return (answer["summary"], [new if one["id"] == shot["id"] else one for one in run]), wrong
        if not answer["shot"]:
            return (answer["summary"], run), ["Give one view, a light, an effect, or the whole shot."]
        score = _shot(answer["shot"][0], everybody, [line] if line else [], dict(enumerate(things, 1)), [*has, *fresh])
        score["line"] = line and line["id"]
        arc.draw_out(score)
        shots, problems = staging.stage([score], [line] if line else [], characters, things, animals, first.get("begins", {}), first.get("holds", {}), opening=False)
        taken, names = {one["id"] for one in project["shots"]}, list(same)
        while len(names) < len(shots):
            names.append(next(name for name in (f"shot_{n:02}" for n in range(1, 1000)) if name not in taken and name not in names))
        stays = {key: first[key] for key in ("look", "cinematic", "story_time", "expressions") if key in first}
        shots = [{"id": name, **stays, **one} for name, one in zip(names, shots)]
        if any(one.get("shine") for one in run):
            shots = staging.highlights(shots)
        if not any("faces" in one for one in project["shots"]):  # a film from before keeps its faces, or this shot would look like another film
            shots = [{key: value for key, value in one.items() if key != "faces"} for one in shots]
        return (answer["summary"], shots), problems or formats.check_shots(shots, [line["id"]] if line else [], everybody, None, things)

    listed = "\n".join(f"{n}. {thing['name']}" for n, thing in enumerate(things, 1)) or "none"
    flying = "\n".join(f"{n}. {effect.sentence(row)}" for n, row in enumerate(has, 1)) or "none"
    now = "; ".join(f"{everybody.index(a['who']) + 1} {a['move']} at {a['start']:g} s" + "".join(f" {key}={value}" for key, value in a.get("how", {}).items()) for a in acts)
    pictures = "\n".join(f"- {_filmed_now(one, everybody)}, {one['seconds']:g} seconds" + " (chosen)" * (one["id"] == shot["id"]) for one in run)
    return _ask(sarvam, "scene", schema, [
        {"role": "system", "content": SCENE_RULES + "\n\nYou now change one single shot of the film as the user asks, and nothing else. summary is one short English sentence about the change. There are no new objects. "
         "If everybody does the same as before and only the chosen picture is to look different, give one view with from_act 1 and on_hit false, or a light, or new own_effects that begin with this picture, or several of these, and leave shot empty. "
         "If somebody is to do something else, or the user wants more, fewer or other pictures of the action, leave view empty and give the whole shot with all its views, where everything that the user does not mention stays as it is."},
        {"role": "user", "content": f"Characters:\n{cast}\nObjects:\n{listed}\nEffects that this shot has already, with their numbers. New ones in own_effects get the numbers after them:\n{flying}\nThe light of the chosen picture: {light.sentence(shot.get('light'))}\nThe line of this shot: {line['meaning'] if line else 'none, line is 0'}\nThe tension of this shot: {first.get('tension', 'none')}\nWhat they feel now: {feels_now(run, characters)}\nAt the start: {', '.join(f'{name} {posture}' for name, posture in first.get('begins', {}).items())}. Actions: {now or 'none'}\nThe pictures of the shot now:\n{pictures}\nThe user asks: {wish}"}],
        build, 3200)


STRINGS = re.compile(r"guitar|lute|banjo|ukulele|sitar|veena|violin|\bbass\b|mandolin|sarod|ektara|fiddle|cello", re.I)


def face_forward(thing):
    """An instrument that was built lying on its back is turned to the audience. A model sometimes takes Z for up, and then the guitar is only a line."""
    spots = [[p[i] + sign * (form["points"][1][i] if form["shape"] in ("ellipsoid", "box") else 0) for i in range(3)]
             for form in thing["forms"] if form["shape"] != "sweep" or len(form["points"]) > 1 for p in (form["points"][:1] if form["shape"] in ("ellipsoid", "box") else form["points"]) for sign in (-1, 1)
             if form["shape"] != "sweep"]
    high, deep = ((max(p[i] for p in spots) - min(p[i] for p in spots)) if spots else 1 for i in (1, 2))
    if thing["hold"] != "body" or not STRINGS.search(thing["name"]) or not spots:
        return thing
    if high > .75 * deep:
        return _hand_on_strings(thing)
    turned = lambda p: [p[0], -p[2], p[1]]

    def form_(form):
        points = form["points"]
        if form["shape"] in ("ellipsoid", "box"):
            points = [turned(points[0]), [points[1][0], points[1][2], points[1][1]]]
        else:
            points = [[*turned(p), *reversed(p[3:])] for p in points]
        return {**form, "points": points, "step": turned(form["step"])}
    return _hand_on_strings({**thing, "forms": [form_(form) for form in thing["forms"]], "second": thing["second"] and turned(thing["second"]), "end": turned(thing["end"])})


def _hand_on_strings(thing):
    """Moves an instrument so that the middle of its body, and not the neck, is where the right hand plays."""
    def middle(form):
        """(half its height, middle along X, middle along Y). The body of an instrument is the highest of its parts, and never the neck."""
        points = form["points"]
        if form["shape"] in ("ellipsoid", "box"):
            return points[1][1], points[0][0], points[0][1]
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        return max(p[4] for p in points) if form["shape"] == "sweep" else (max(ys) - min(ys)) / 2, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    _, x, y = max(map(middle, thing["forms"]))
    aside, up = (-6 - x if abs(x + 6) > 7 else 0), (-y if abs(y) > 6 else 0)
    if not aside and not up:
        return thing
    moved = lambda p: [round(p[0] + aside, 2), round(p[1] + up, 2), *p[2:]]
    forms = [{**form, "points": [moved(form["points"][0]), form["points"][1]] if form["shape"] in ("ellipsoid", "box") else [moved(p) for p in form["points"]]} for form in thing["forms"]]
    return {**thing, "forms": forms, "second": thing["second"] and moved(thing["second"]), "end": moved(thing["end"])}


def upright(form):
    """What lies across the body is wide from top to bottom. The renderer measures the width of a sweep along X from back to front, as a blade needs it."""
    points = form["points"]
    if form["shape"] != "sweep" or abs(points[-1][0] - points[0][0]) < max(abs(points[-1][i] - points[0][i]) for i in (1, 2)):
        return form
    return {**form, "points": [[*p[:3], p[4], p[3]] for p in points]}


def build_thing(sarvam, order, notes=None):
    """One object as forms. order: {"id", "name", "because", "hold", "look"}"""
    key = ("held", order["name"], order["hold"], order["look"])
    thing = sculta.design(sarvam, key, lambda warnings: _build_thing(sarvam, order, warnings), notes, order["name"])
    if notes is not None:
        notes.extend(f"{order['name']}: {note}" for note in sculta.assembly_notes(thing["forms"]))
    return {**thing, "id": order["id"], "because": order["because"]}


def _build_thing(sarvam, order, notes):
    enabled = sculta.PROGRAM.is_file()
    front_z = order["hold"] in ("sheet", "body")
    rules = sculta.FRONT_RULES if front_z else sculta.RULES
    def build(answer):
        forms = [form if form["shape"] == "sweep" else {**form, "points": [p[:3] for p in form["points"]]} for form in answer["forms"]]  # only a sweep has a thickness at each point
        warnings = []
        try:
            forms = sculta.bake(forms, held=True, front_z=front_z, warnings=warnings)
        except ValueError as error:
            return None, [str(error)]
        thing = {"id": order["id"], "name": order["name"], "because": order["because"], "hold": order["hold"], "second": answer["second"] if answer["two_hands"] or order["hold"] == "sheet" else None, "end": answer["end"], "forms": forms}
        problems = world.check_thing(thing)
        if not problems and order["hold"] in ("body", "palm", "sheet"):
            thing["forms"] = [upright(form) for form in thing["forms"]]
        if not problems:
            points = [[p[i] + sign * (form["points"][1][i] if form["shape"] in ("ellipsoid", "box") else 0) for i in range(3)]
                      for form in thing["forms"] for p in (form["points"][:1] if form["shape"] in ("ellipsoid", "box") else form["points"]) for sign in (-1, 1)]
            size = [max(p[i] for p in points) - min(p[i] for p in points) for i in range(3)]
            if max(size) < 3 or max(size) > 3 * LARGEST:
                problems = [f"The object is {max(size):.0f} cm large. Use centimetres and its real size."]
            elif max(size) > LARGEST:  # a kite with a long tail, or a flag: the same thing, only smaller
                small = lambda spot: spot and [round(value * LARGEST / max(size), 3) for value in spot]
                thing |= {"second": small(thing["second"]), "end": small(thing["end"]), "forms": [{**form, "points": [small(p) for p in form["points"]], "step": small(form["step"])} for form in thing["forms"]]}
                problems = world.check_thing(thing)
        if not problems:
            thing = face_forward(thing)
            problems = world.check_thing(thing)
        if not problems:
            notes.extend(warnings)
        return thing, problems

    return _patient(lambda: _ask(sarvam, "thing", world.thing_schema(sculta.SHAPES if enabled else ()), [
        {"role": "system", "content": FORM_RULES + (rules if enabled else "") + PLACED[order["hold"]]},
        {"role": "user", "content": f"{order['name']}: {order['look']}"}], build, 4200))
