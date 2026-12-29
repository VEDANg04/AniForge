"""Turns the scene of a director into shots: when everything happens, who stands where, who has which object, and how long a shot lasts.

The director names actions in their order, and says what happens at the same time. No model is asked in here. The timing follows from the
actions: a duck is down when the blade passes, a fall starts when the kick lands, and whoever lies on the ground gets up before running.
"""

from itertools import groupby

from ..shared import formats, motion
from ..shared.motion import ACTIONS, ANIMAL, FLAT, LOW, NEAREST
from ..shared.effect import MOST_SHOWN
from ..shared.face import COMIC, MOST as MOST_FACES, tidy as tidy_signs
from ..shared.light import tidy as tidy_light
from ..shared.view import FIELDS, PARTS, front_to_quarter, nearest, presentation
from .cutting import FELT, around, pictures

APART = {"touching": .75, "near": 1.15, "normal": 1.8, "far": 4.4}
LYING = ("lie_back", "lie_front", "curl")
CATCHES = ("catch", "jump_catch")
TAIL, OPENING = .45, 2.2  # seconds: what remains visible after the last action, and the least for a first shot
QUIET = {"calm": .65, "release": .85}  # the same where nothing is at stake yet, and after the big moment
CLOSING = 1.4  # and at the end of the film
FACE = 2.0  # seconds for a face after two people have touched each other
LEAD = .15, .40  # seconds before the first action of a shot, and before a blow or a jump: the eye has to find them first
# Whoever leaps over somebody: (metres between the two at the start, metres of the leap, how much later it starts), so that it goes over them and not through them.
OVER = {"dive": (3.4, 3.0, .30), "slide": (3.3, 3.0, 0.0), "roll": (2.7, 2.7, 0.0)}
APPROACH = {"run": 4.2, "walk": 1.9, "sneak": 1.3, "stagger": 1.2, "crawl": 1.0}  # metres that somebody goes at least to reach the other one, or the way is over before it is seen
FADES = {"surprised": "curious", "shocked": "worried", "pained": "tense", "furious": "angry", "joyful": "happy", "terrified": "afraid", "grief": "sad", "awe": "happy", "cheeky": "happy", "smirk": "proud"}  # what is left of a strong feeling in the next shot
SEEN = .9  # seconds that a feeling lasts at least before the next one
HEAVY = ("grief", "holding_tears", "terrified", "sad", "pained", "furious")  # nobody makes a joke while somebody feels like this
KNOCK = {"thrown_back": 1.9, "knockdown": 1.4, "hit_heavy": .5, "stumble": .9, "swept": .35, "hit_light": .1}  # metres


class Body:
    """What the plan knows about one character from shot to shot."""

    def __init__(self, person, side, animal=False):
        self.id, self.side, self.animal = person, side, animal
        self.posture, self.thing, self.front = "stand", None, .45 if animal else 0.0
        self.near = None  # (the other one, metres between them) at the end of the last shot that showed both
        self.keeps = None  # (action, wishes, target) that goes on in the next shot, such as crossed arms or a hug
        self.feels = None  # the last thing that they felt, see `felt`


def _wishes(act):
    """The wishes of the director in the form that the renderer reads. Everything that was left open is left out."""
    how = {key: act[key] for key in ("to", "manner", "side", "at") if act.get(key) not in (None, "none")}
    if act.get("hand") not in (None, "none") and ACTIONS[act["do"]]["kind"] in ("acting", "travel", "whole"):
        how["left_hand" if how.get("side") == "left" or act.get("full") else "right_hand"] = act["hand"]
    if act.get("full") and how.get("side") == "right" and ACTIONS[act["do"]]["kind"] in ("acting", "whole", "together"):
        del how["side"]  # that hand holds something
    if act.get("full") and act["do"] in ("pat", "hold_hands", "help_up"):
        how["mirror"] = True  # the other hand is free
    if act.get("metres"):
        how["metres"] = round(min(12, max(.3, act["metres"])), 2)
    for word in ("slow", "loose"):
        if act.get(word):
            how[word] = True
    return how


def _groups(acts):
    """What happens at the same time belongs together. One body cannot do two things at once, so the second one follows."""
    groups = []
    for act in acts:
        same = groups and act["when"] == "with" and not any(one["who"] == act["who"] for one in groups[-1])
        groups[-1].append(act) if same else groups.append([act])
    return groups


def _meets(act):
    """How far two grown-ups are apart when this action touches the other one, or None."""
    word = ACTIONS[act["do"]]
    return word.get("reach") or word.get("close")


def _after(main, act, how):
    """How long after the start of the main action another one of the same moment starts."""
    word, first = ACTIONS[act["do"]], ACTIONS[main["do"]]
    contact = (first.get("contact") or 0) * (motion.pace(main["do"], how) if first["kind"] != "attack" else 1)
    if first["kind"] == "attack" and act["who"] == main["target"]:
        if word["kind"] == "reaction":
            return contact
        if word.get("safe") is not None:
            return contact - word["safe"]
    if word["kind"] == first["kind"] == "travel":
        return 0.0  # a chase, or a walk together
    if main["do"] in OVER and act["do"] in ("leap", "flip_front"):
        return OVER[main["do"]][2]
    return {("help_up", "rise"): .90, ("give", "take"): .15, ("throw", "catch"): .50, ("throw", "jump_catch"): .37, ("lose", "catch"): .55, ("lose", "jump_catch"): .45}.get((main["do"], act["do"]), .10 if word["kind"] != "together" else 0.0)


SHORTEST, LONGEST = 1.9, 3.4  # seconds that somebody goes in one shot: long enough to see it, and a longer way is not more interesting


def timeline(acts, bodies, gap, tempo=1.0):
    """Lays out the actions of one shot in time. Changes the postures of `bodies`.

    gap: metres between the two who have to do with each other. tempo: below 1 everything but blows and falls takes less time.
    Returns (actions for the project, seconds).
    """
    out, free, clock = [], dict.fromkeys(bodies, 0.0), 0.0

    def put(act, start, how, seconds=None):
        out.append({"who": act["who"], "move": act["do"], "start": round(max(0, start), 2), "target": act["target"], "n": act.get("n"), "how": how if seconds is None else {**how, "seconds": round(max(.3, min(8, seconds)), 2)}})

    acts = [act for n, act in enumerate(acts) if act["do"] != "rise" or bodies[act["who"]].posture in LOW or any(one["who"] == act["who"] and motion.ends(one["do"], "stand") in LOW or one["target"] == act["who"] for one in acts[:n])]  # nobody gets up who stands
    lasting = {name: body.keeps[0] if body.keeps else None for name, body in bodies.items()}  # what somebody is in the middle of, such as a hug, tears or a song
    for group in _groups(acts):
        waits = [act for act in group if lasting.get(act["who"]) and (act["do"] == "stay" or act["do"] in motion.HEAD and lasting[act["who"]] in BOTH_HANDS)]
        if waits:  # they stay like that, so nothing new begins: nobody stops playing or lets go only to look
            clock = max([clock, *(free[act["who"]] for act in waits)]) + max(motion.seconds(act["do"], _wishes(act)) for act in waits)
            for act in waits:
                free[act["who"]] = clock
            group = [act for act in group if act not in waits]
            if not group:
                continue
        if len(group) == 1 and group[0]["do"] in ("hug", "hold_hands") and group[0]["target"] and not bodies[group[0]["target"]].animal and bodies[group[0]["target"]].posture not in LOW:
            group.append({**group[0], "who": group[0]["target"], "target": group[0]["who"]})  # it takes two
        lasting |= {act["who"]: act["do"] if ACTIONS[act["do"]].get("stays") and (ACTIONS[act["do"]]["kind"] in ("together", "acting") or act["do"] in BOTH_HANDS) else None for act in group}
        group = [act for act in group if not (ACTIONS[act["do"]]["kind"] == "posture" and act["do"] != "rise" and ACTIONS[act["do"]].get("ends") == bodies[act["who"]].posture)]  # already lies or sits there
        group = [act for act in group if not (ACTIONS[act["do"]]["kind"] == "reaction" and motion.ends(act["do"], "stand") in LYING and bodies[act["who"]].posture in LYING)]  # nobody falls twice: the first fall is written as two of these words
        if not group:
            continue
        group = [{**act, "do": "sigh"} if act["do"] == "pant" and bodies[act["who"]].posture in LYING else act for act in group]  # out of breath on the back, and not first on the feet
        main = next((act for act in group if ACTIONS[act["do"]]["kind"] == "attack" and act["target"]), next((act for act in group if ACTIONS[act["do"]]["kind"] == "together"), group[0]))
        plan = []
        for act in group:
            word, body, how = ACTIONS[act["do"]], bodies[act["who"]], _wishes(act)
            if tempo < 1 and word["kind"] not in ("attack", "reaction", "defence", "travel", "air") and act["do"] != "rise":
                how["seconds"] = round(max(.6, motion.seconds(act["do"], how, body.posture) * tempo), 2)
            later = 0.0 if act is main else _after(main, act, _wishes(main))
            helped = next((one for one in group if one["do"] == "rise" and one["who"] != act["who"]), None) if act["do"] == "help_up" else None
            if helped and bodies[helped["who"]].posture in motion.PULLED:  # both hold on to each other until the one stands
                how["seconds"] = round(.90 + motion.PULLED[bodies[helped["who"]].posture] + .35, 2)
            if act["do"] == "rise":
                how = {"to": "partner"} if main["do"] == "help_up" and body.posture in motion.PULLED else {key: value for key, value in how.items() if key != "to"}
            before = []  # what this body has to do first: get up, and come near enough
            if word.get("needs") == "up" and body.posture in LOW:
                before.append(("rise", {}, motion.RISE[body.posture] * max(.8, tempo)))
            elif word["kind"] == "acting" and not body.animal and act["do"] not in FLAT.get(body.posture, (act["do"],)):  # nobody claps on the belly
                first = "sit" if body.posture == "curl" else "sink_down"
                before.append((first, {}, motion.seconds(first, None, body.posture)))
            meets = _meets(act)
            if act is main and act["target"] and meets is not None:
                missing = gap - meets * 1.0 - body.front - bodies[act["target"]].front
                if missing > .7:
                    going = "run" if word["kind"] == "attack" else "walk"
                    before.append((going, {"to": "partner"}, missing / motion.SPEED[going] + .35))
                    gap -= missing
            plan.append((act, how, later, before))
        holds = any((bodies[act["who"]].keeps or ("",))[0] in ("hug", "hold_hands") for act in group)  # nobody walks off in the middle of a hug without letting go
        start = max(clock, 0.0 if out or main["do"] in motion.SPEED and not holds else LEAD[ACTIONS[main["do"]]["kind"] in ("attack", "air") or main["do"] in motion.PEAK] * tempo)
        for act, how, later, before in plan:  # nobody starts before they are free, and everybody waits for the slowest
            start = max(start, free[act["who"]] + sum(long for _, _, long in before) - later)
        first = min((later for _, _, later, _ in plan), default=0)
        start = max(start, -first)
        done = start
        for act, how, later, before in plan:
            word, body = ACTIONS[act["do"]], bodies[act["who"]]
            at = start + later
            t = at - sum(long for _, _, long in before)
            for name, wish, long in before:
                put({**act, "do": name, "target": act["target"] if wish else None}, t, wish, long)
                t += long
            if word["kind"] == "travel" and act["do"] != "turn":
                far = how.get("metres")
                if how.get("to") == "partner" and act["target"]:
                    after = next((motion.apart(one["do"]) for one in acts[acts.index(act) + 1:] if one["who"] == act["who"] and motion.apart(one["do"])), None) or 1.0
                    far = max(0.0, gap - after - body.front - bodies[act["target"]].front)
                    if far < .35:
                        continue  # already there
                    gap -= far
                elif not far:
                    far = {"run": 5.0, "walk": 2.2, "sneak": 1.4, "stagger": 1.3, "back_off": 1.2, "crawl": 1.0}[act["do"]]
                quick = motion.SPEED[act["do"]] * motion.FASTER.get(how.get("manner"), 1.0) / tempo
                on_the_way = at < .05 and act["do"] != "back_off" and how.get("to") not in ("partner", "in")
                if on_the_way:  # long enough to see somebody run
                    far = max(far, round(quick * SHORTEST * tempo, 2))
                far = min(far, round(quick * (LONGEST * tempo - .45), 2))
                how["metres"] = far
                long = far / quick + .45
                if how.get("to") == "partner":
                    how.pop("metres", None)
                if on_the_way:
                    how["moving"] = True  # the cut finds them on the way
                put(act, at, how, long)
                gap += far if how.get("to") in ("away", "out") and len(bodies) > 1 else 0
            else:
                long = motion.seconds(act["do"], how, body.posture)
                if act["do"] == "rise":
                    long *= max(.8, tempo)
                    put(act, at, how, long)
                else:
                    put(act, at, how)
            for name, _, _ in before:
                body.posture = motion.ends(name, body.posture)
            body.posture = motion.ends(act["do"], body.posture)
            end = at + long
            if word["kind"] == "attack" and act["target"]:
                contact, other = at + word["contact"], bodies[act["target"]]
                answers = [one for one, *_ in plan if one["who"] == act["target"]]
                gap = min(gap, _meets(act) + body.front + other.front)
                if not answers or not any(ACTIONS[one["do"]]["kind"] == "reaction" or ACTIONS[one["do"]].get("safe") is not None for one in answers):
                    hurt = motion.reaction(act["do"], how)
                    free[act["target"]] = max(free[act["target"]], contact + ACTIONS[hurt]["seconds"])
                    other.posture = motion.ends(hurt, "guard")
                    gap += KNOCK.get(hurt, 0)
                    done = max(done, contact + min(1.0, ACTIONS[hurt]["seconds"]))
                else:
                    gap += sum(KNOCK.get(one["do"], 0) + (1.2 if one["do"] == "hop_back" else 0) for one in answers)
                done, free[act["who"]] = max(done, contact + .60), max(free[act["who"]], contact + .62)
            else:
                free[act["who"]] = max(free[act["who"]], end - (.12 if word["kind"] in ("acting", "defence", "air", "reaction") else 0))
                done = max(done, end - .12)
        clock = done
    if len(bodies) == 2:
        one, two = bodies.values()
        one.near, two.near = (two.id, gap - one.front - two.front), (one.id, gap - one.front - two.front)
    return sorted(out, key=lambda a: a["start"]), max([clock, *free.values()])


def _slowed(actions):
    """[(begin, end, number of the action)] of what is drawn out in a shot. The renderer finds the same in `slowed` of moves.py."""
    out = []
    for action in (one for one in actions if one["how"].get("slow")):
        word, hurt = ACTIONS[action["move"]], None
        if word["kind"] == "attack" and action["target"]:
            lands = action["start"] + word["contact"]
            answers = [one["move"] for one in actions if one["who"] == action["target"] and -.6 < one["start"] - lands < .4]
            avoided = any(ACTIONS[name].get("safe") is not None for name in answers)
            hurt = None if avoided else next((name for name in answers if ACTIONS[name]["kind"] == "reaction"), motion.reaction(action["move"], action["how"]))
        part = motion.drawn_out(action["move"], action["how"], hurt)
        if part:
            out.append((*(round(action["start"] + t, 3) for t in part), action.get("n")))
    return sorted(out)[:1]  # one is enough for a shot


def _spans(acts, actions):
    """{number of an action in the shot: (start, moment of the blow or None, end)}. Going there first belongs to it."""
    out = {}
    for act in acts:
        number, mine = act["n"], [one for one in actions if one.get("n") == act["n"] and one["who"] == act["who"]]
        if mine:
            last = mine[-1]
            contact = motion.PEAK.get(last["move"]) and motion.PEAK[last["move"]] * motion.pace(last["move"], last["how"]) or (ACTIONS[last["move"]].get("contact") if ACTIONS[last["move"]]["kind"] == "attack" else None)
            out[number] = mine[0]["start"], contact and last["start"] + contact, last["start"] + motion.seconds(last["move"], last["how"])
    return out


def _touches(acts, actions):
    """{number of an action in the shot: the second at which two people touch each other}."""
    return {n: round(end - motion.seconds(act["do"], _wishes(act)) + ACTIONS[act["do"]]["contact"], 2) for act in acts
            if ACTIONS[act["do"]]["kind"] == "together" and ACTIONS[act["do"]].get("contact") for n, (_, _, end) in _spans([act], actions).items()}


def places(kind, distance, front, bodies, acts, behind=False, flat=()):
    """Where everybody stands at the start of a shot. The first character of the film is always on the left, so nobody jumps from side to side.

    kind: facing, side_by_side, one_behind_the_other or back_to_back. front: who is ahead. behind: somebody alone is seen from the back, and looks into the place."""
    names = sorted(bodies, key=lambda name: bodies[name].side)
    half = distance / 2 + sum(body.front for body in bodies.values()) / 2
    way = lambda name: next((a["how"].get("metres") or a["how"]["seconds"] * motion.SPEED[a["move"]] for a in acts if a["who"] == name and a["how"].get("moving") and a["move"] in motion.SPEED), 0)
    if len(names) == 1:
        name, sign = names[0], 1 if bodies[names[0]].side == 0 else -1
        far, moves = way(name), [ACTIONS[a["move"]] for a in acts if a["who"] == name]
        # A jump, a kick or a fall is read best from the side. For everything else the face matters more.
        first = next((a["how"].get("to") for a in acts if a["who"] == name), None)
        sign = {"left": -1, "right": 1}.get(first, sign)  # already turned to where they look or go
        side = bodies[name].posture in ("lie_back", "lie_front") or any(move["kind"] in ("air", "attack", "defence", "reaction") or move.get("ends") in ("lie_back", "lie_front") or move.get("loses") for move in moves)
        # Keep the front of a stationary presenter's prop facing the audience.
        facing = name in flat and kind == "facing" and not any(a["how"].get("to") in ("left", "right") for a in acts)
        yaw = 82 if far else 144 if behind else 74 if side else 0 if facing else 42
        return {name: {"x": round(-sign * far / 2, 2), "y": 0, "yaw": sign * yaw}}
    marks = {}
    for n, name in enumerate(names):
        sign = -1 if n == 0 else 1
        x, y = sign * half + (n - 1) * .9 * (n > 1), .55 * (n - 1) * (n > 1)
        if kind == "one_behind_the_other":
            to = 1 if front == names[-1] else -1  # they go to the side on which the first one is
            ahead = name == (front if front in names else names[-1])
            shift = -to * max(way(one) for one in names) / 2
            marks[name] = {"x": round(to * max(half, .8) * (1 if ahead else -1) + shift, 2), "y": 0 if ahead else .22 + .4 * (n > 1), "yaw": 90 * to}
        elif kind == "side_by_side":
            marks[name] = {"x": round(sign * max(.42, half * .8) + (n - 1) * .8 * (n > 1), 2), "y": 0, "yaw": -sign * 24}
        elif kind == "back_to_back":
            marks[name] = {"x": round(sign * max(.30, min(half, .8)), 2), "y": 0, "yaw": sign * 90}
        else:
            marks[name] = {"x": round(x, 2), "y": round(y, 2), "yaw": -sign * 90}
    return marks


def stage(score, lines, characters, things, animals=(), begins=None, holds=None, tempo=1.0, opening=True):
    """The shots of the film. score: the scene as the director has written it, with IDs in place of numbers. Returns (shots, problems).

    opening: the first of these shots is the first one of the film. begins, holds: the posture and the object of everybody at the start. tempo: below 1 for a film that would be too long."""
    bodies = {c["id"]: Body(c["id"], n, c["id"] in animals) for n, c in enumerate(characters)}
    known, shots, problems = {thing["id"]: thing for thing in things}, [], []
    for thing in things:
        if thing.get("from_start") and thing.get("who") in bodies:
            bodies[thing["who"]].thing = thing["id"]
    for name, posture in (begins or {}).items():
        bodies[name].posture = posture
    for name, thing in (holds or {}).items():
        bodies[name].thing = thing
    spoken, airborne = {line["id"]: line for line in lines}, None  # airborne: the object that the wind has, or that somebody has thrown and nobody has caught yet
    catches = [((number, n), act["who"], act.get("thing")) for number, raw in enumerate(score, 1) for n, act in enumerate(raw["acts"], 1) if act["do"] in CATCHES]
    for number, raw in enumerate(score, 1):
        where, line = f"Shot {number}", spoken.get(raw.get("line"))
        seen = [name for name in bodies if name in raw["visible"] or any(name in (a["who"], a.get("target")) for a in raw["acts"]) or line and line["who"] == name] or list(bodies)
        unseen = []  # who kneels or lies there now, and nobody has seen it happen
        for name, posture in (raw.get("start") or {}).items():  # they have changed between the shots. Getting up is worth seeing, so that is left to an action
            if posture in motion.POSTURES and (number == 1 or posture in LOW and (bodies[name].posture in LOW or name in seen)):
                if posture != bodies[name].posture:  # who still kneels there may still stretch out a hand
                    bodies[name].posture, bodies[name].keeps = posture, None
                    unseen += [name] * (posture in LOW and name in seen)
        acts, holding, chased = [], {}, {}
        for number_, act in enumerate(raw["acts"], 1):
            body, others = bodies[act["who"]], [name for name in seen if name != act["who"]]
            act = {**act, "target": act.get("target") if act.get("target") in others else others[0] if others else None}
            if body.animal and act["do"] not in ANIMAL:
                act["do"] = NEAREST.get(act["do"], "stay")
            if act["do"] == "spring_up" and body.posture not in ("lie_back", "long_sit", "curl"):
                act["do"] = "rise" if body.posture in LOW else "jump"
            held = known[body.thing]["hold"] if body.thing else None
            word, act["armed"], act["full"] = ACTIONS[act["do"]], held == "weapon", held in ("weapon", "fist", "hang")
            thing = act.get("thing") if act.get("thing") in known else None
            thrown = any(one["do"] in ("throw", "lose") and one["who"] != act["who"] for one in raw["acts"])
            if act["do"] in CATCHES and not thrown:  # it comes flying out of the air
                thing = thing or airborne or body.thing
                if thing and known[thing]["hold"] in ("fist", "hang", "palm", "sheet"):
                    act |= {"loose": True, "thing": thing, "target": None}
                else:
                    act["do"] = "jump" if act["do"] == "jump_catch" else "reach"
                word = ACTIONS[act["do"]]
            elif airborne and word["kind"] in ("travel", "air") and body.thing in (None, airborne) and (thing == airborne or act["who"] == next((who for when, who, what in catches if when > (number, number_) and what in (None, airborne)), None)):
                act["loose"], chased[act["who"]], thing = True, airborne, None  # whoever will catch it runs after it
            if thing and (act["do"] not in ("take", *CATCHES) or act.get("loose")) and body.thing != thing:
                for one in bodies.values():
                    one.thing = None if one.thing == thing else one.thing
                body.thing = thing
            if act["do"] == "lose" and act.get("to") not in (None, "none", "down", "partner") or act["do"] == "throw":
                airborne = body.thing
            elif act["do"] in ("pick_up", *CATCHES):
                airborne = None
            if (word["kind"] in ("attack", "together") or act["do"] in ("take", *CATCHES) and not act.get("loose")) and act["target"] is None:
                problems.append(f"{where}: {act['do']} needs a partner in the picture.")
                continue
            if word.get("armed") and (body.thing is None or known[body.thing]["hold"] != "weapon") and not body.animal:
                problems.append(f"{where}: {act['who']} has no weapon in the hand for {act['do']}. Use an action without a weapon, or give them one.")
                continue
            if word.get("thing") and body.thing is None and not body.animal:
                problems.append(f"{where}: {act['who']} has nothing in the hands for {act['do']}.")
                continue
            if word["kind"] not in ("attack", "together", "defence", "reaction", "travel") and act.get("to") != "partner" and act["do"] not in ("give", "take", "throw", *CATCHES):
                act["target"] = None
            if act["do"] == "throw" and act.get("to") != "partner":
                act["target"] = None
            acts.append({**act, "n": number_})
        for name in seen:
            if bodies[name].thing:
                holding[name] = bodies[name].thing
            elif name in chased:
                holding[name] = chased[name]
        here, begin = {name: bodies[name] for name in seen}, {name: bodies[name].posture for name in seen}
        distance = APART.get(raw.get("apart"), 1.8)
        one = bodies[seen[0]]
        if len(seen) == 2 and one.near and one.near[0] == seen[1] and raw["stand"] == "facing" and distance < 3:
            distance = min(distance, max(.8, one.near[1]))  # who came near in the last shot is still near
            if raw.get("apart") == "normal" and one.near[1] > 3.2:
                distance = min(one.near[1], APART["far"])  # and who has run away is still far off
        for n, act in enumerate(acts):  # over somebody who throws themselves at them
            other = next((one for one in acts[max(0, n - 1):n + 2] if one["who"] != act["who"] and one["do"] in OVER), None)
            if act["do"] in ("leap", "flip_front") and other:
                distance, act["metres"], _ = OVER[other["do"]]
                other["metres"], act["to"] = 0, "partner"
                acts[max(n, acts.index(other))]["when"] = "with"
        coming = next((act for act in acts if act["do"] in APPROACH and act["target"] and act.get("to") == "partner"), None)
        if coming and raw["stand"] != "one_behind_the_other":
            after = next((motion.apart(act["do"]) for act in acts[acts.index(coming) + 1:] if act["who"] == coming["who"] and motion.apart(act["do"])), None) or 1.0
            strikes = coming["do"] == "walk" and any(act["who"] == coming["who"] and ACTIONS[act["do"]]["kind"] == "attack" for act in acts)
            distance = max(distance, after + (.9 if strikes else APPROACH[coming["do"]] * (motion.FASTER.get(coming.get("manner"), 1.0) if coming["do"] != "run" else 1.0)))  # one long step before a blow
        first = next((act for act in acts if act["target"] and _meets(act)), None)
        if first is None and coming is None and raw["stand"] == "facing" and len(seen) == 2:
            down = [name for name in seen if bodies[name].posture in LOW]
            if any(act["do"] == "aim" and act.get("to") == "down" for act in acts) and down:
                distance = min(distance, 1.15)  # over somebody who lies there
            elif not down and all(bodies[name].thing and known[bodies[name].thing]["hold"] == "weapon" for name in seen):
                distance = max(distance, 2.6 if any(act["do"] in ("guard", "aim") for act in acts) else 2.1)  # two blades that do not cross yet
        held = [name for name in seen if bodies[name].keeps and bodies[name].keeps[0] in ("hug", "hold_hands") and bodies[name].keeps[2] in seen and (bodies[name].animal or bodies[bodies[name].keeps[2]].animal or bodies[bodies[name].keeps[2]].keeps)]
        if held and coming is None:
            distance = 1.0  # they still hold each other
        alone = first is None or any(act["do"] in motion.SPEED for act in acts[:acts.index(first)])
        if not alone and raw["stand"] == "facing" and distance < 3:  # one step away from what happens first
            distance = _meets(first) + (.35 if ACTIONS[first["do"]]["kind"] == "attack" else .55)
        actions, long = timeline(acts, here, distance + sum(body.front for body in here.values()), tempo)
        for a in actions if len(seen) == 1 and one.near else ():  # the other one does not run along
            if a["move"] in motion.SPEED and a["how"].get("to") in ("away", "out"):
                other, metres = one.near[0], one.near[1] + a["how"].get("metres", 3.0)
                one.near, bodies[other].near = (other, metres), (one.id, metres)
        tension = raw.get("tension")
        waits, after = (seconds * tempo for seconds in around(raw.get("views") or [], len(raw["acts"]), tension))
        if waits and not line:  # a look before anything happens
            actions, long = [{**a, "start": round(a["start"] + waits, 2)} for a in actions], long + waits
        for name in seen:  # what the shot before has shown goes on until this body does something else
            if bodies[name].keeps:
                move, how, other = bodies[name].keeps
                if (move not in ("hug", "hold_hands") or name in held) and not any(a["who"] == name and a["start"] < .1 for a in actions):
                    how = {key: value for key, value in how.items() if key not in ("seconds", "to") or key == "to" and (value != "partner" or other in seen)}
                    actions.insert(0, {"who": name, "move": move, "start": 0, "target": other if other in seen else None, "how": {**how, "moving": True, "seconds": 8}})
        for name in held:  # when one of them goes, the other one does not hug the air
            partner = bodies[name].keeps[2]
            leaves = next((a["start"] for a in actions if a["who"] == partner and ACTIONS[a["move"]]["kind"] in ("travel", "air", "posture", "defence", "reaction", "attack")), None)
            if leaves is not None and any(a["who"] == name and a["how"].get("moving") for a in actions) and not any(a["who"] == name and 0 < a["start"] < leaves + .6 for a in actions):
                actions.append({"who": name, "move": "stay", "start": round(leaves + .15, 2), "target": partner, "how": {"to": "partner"}})
        actions.sort(key=lambda a: a["start"])
        for name in seen:
            last = next((a for a in reversed(actions) if a["who"] == name), None)
            if last:
                bodies[name].keeps = (last["move"], last["how"], last["target"]) if last["move"] in motion.KEEPS else None
        for act in acts:  # who has what afterwards
            word, body = ACTIONS[act["do"]], bodies[act["who"]]
            if word.get("gives") and act["target"]:
                bodies[act["target"]].thing, body.thing = body.thing, None
            elif act["do"] in ("throw", "lose") and (other := next((one["who"] for one in acts if one["do"] in CATCHES and one["who"] != act["who"]), None)):
                bodies[other].thing, body.thing = body.thing, None
            elif word.get("loses"):
                body.thing = None
            elif act.get("loose") and act["do"] in CATCHES:
                body.thing = act["thing"]
        slow = _slowed(actions)
        on_film = lambda t: t and motion.drawn(t, [part[:2] for part in slow])
        long = on_film(long)
        goes_on = actions and actions[-1]["how"].get("moving") and actions[-1]["move"] in motion.SPEED  # the cut comes while they still run
        tail = CLOSING if opening and tension and number == len(score) else QUIET.get(tension, TAIL)
        feels = [on_film(touched) + view["touch"] + FACE * tempo for view in raw["views"] if view.get("touch") is not None and (touched := _touches(acts, actions).get(view["from_act"])) is not None]
        seen_, began = max(FELT, 1.3) * tempo, _spans(acts, actions)  # a face that says something gets its time
        feels += [max(on_film(began[view["from_act"]][0]) if view["from_act"] in began else long, seen_) + seen_ + .2 for view in raw["views"][1:] if view.get("felt")]
        seconds = max(long + (after if goes_on else max(after, tail * tempo)), 1.2, OPENING * tempo if number == 1 and opening else 0, *feels)
        speaks = on_film(_voice(actions, line["who"])) if line else None
        if line and raw["views"][0].get("keep"):  # first of all everybody sees what burns or glows there
            speaks = max(speaks, next((a["start"] for a in actions if a.get("n") == 2), 1.0) + .25)
        spoken_until = min(formats.MAX_DIALOGUE, speaks + speaking_seconds(line["text"], line.get("sound")) + .1) if line else 0
        seconds, most = max(seconds, spoken_until), max(formats.MAX_SHOT, spoken_until)
        if seconds > most:
            if seconds > most + .8:
                problems.append(f"{where} takes {seconds:.1f} seconds. No shot may be longer than {formats.MAX_SHOT:g}. Split it into two shots.")
            seconds = most
        lands = lambda a: ACTIONS[a["move"]]["contact"] + .1 if ACTIONS[a["move"]]["kind"] == "attack" and a["target"] else .25
        actions = [a for a in actions if a["start"] < seconds - lands(a)]  # a blow that would land after the end is left out
        spans, touches = ({n: on_film(t) if not isinstance(t, tuple) else tuple(map(on_film, t)) for n, t in found.items()} for found in (_spans(acts, actions), _touches(acts, actions)))
        actions = [{key: value for key, value in a.items() if key != "n"} for a in actions]
        filmed = _filmed(raw, {"actions": actions, "faces": felt(raw, acts, spans, here), "begins": begin, "holds": holding, "visible": seen if len(seen) < len(bodies) else None, "flat": [name for name, thing in holding.items() if known[thing]["hold"] in ("sheet", "body")]}, acts, spans, seconds, here, distance, line, speaks, shots, opening, long, unseen, touches, {n: (on_film(begin), on_film(end)) for begin, end, n in slow})
        if shots and len(seen) == 1 and not raw.get("start") and holding and known[holding[seen[0]]]["hold"] == "sheet":
            _continue_presentation(shots[-1], filmed[0])
        shots += filmed
    return shots, problems


def _continue_presentation(previous, current):
    """Play a stationary presentation as one take across a change of camera."""
    if any(previous.get(key) != current.get(key) for key in ("holds", "marks", "begins", "visible")):
        return
    if not previous["actions"] or previous["actions"][-1]["move"] not in ("admire", "show"):
        return
    if not presentation(previous["actions"] + current["actions"]):
        return
    current["goes_on"] = 0
    before, view = previous["view"], current["view"]
    if front_to_quarter(before, view) and view["move"] == "still" and current["seconds"] >= 1.5:
        view.update(move="orbit", lens=before["lens"])
        if "light" in previous and "light" not in current:
            current["light"] = dict(previous["light"])
        current["camera"] = nearest(view)


def plain_light(shots, setting):
    """A colour mood that the place has already says nothing if it is in many shots. Without it the few shots with another mood stand out."""
    if setting.get("place", {}).get("painted"):
        shots = highlights(shots)
    light = setting.get("place", {}).get("light")
    if not light:
        return shots
    red, blue = (int(light[n:n + 2], 16) for n in (1, 5))
    usual = "warm" if red > blue + 24 else "cold" if blue > red + 12 else None
    tone = lambda shot: (shot.get("light") or {}).get("tone")
    if usual is None or sum(tone(shot) == usual for shot in shots) <= len(shots) * .2:
        return shots
    out = []
    for shot in shots:
        if tone(shot) == usual:
            lit = {name: word for name, word in shot["light"].items() if name != "tone"}
            shot = {**{key: value for key, value in shot.items() if key != "light"}, **({"light": lit} if lit else {})}
        out.append(shot)
    return out


def highlights(shots):
    """Choose one wider view per peak after the cuts. A close-up keeps its ink."""
    def wide(shot):
        view = shot.get("view", {})
        return (view.get("size") in ("far", "whole", "half") and view.get("show") in ("one", "all", "partner")
                and (shot.get("light") or {}).get("from") != "silhouette")

    out = [{k: v for k, v in shot.items() if k != "shine"} for shot in shots]
    for peak, run in groupby(out, key=lambda shot: shot.get("tension") == "peak"):
        if peak:
            chosen = max(filter(wide, run), key=lambda shot: shot["seconds"], default=None)
            if chosen:
                chosen["shine"] = True
    return out


def felt(raw, acts, spans, bodies):
    """What everybody in one shot feels, on the clock of its action: [{"who", "feels", "start", "more"}]. Whoever has no feeling of their own still feels what was left of the last one.

    A feeling comes just before somebody does something because of it, and a moment after somebody else has done something to them."""
    rows, by = [], {act["n"]: act for act in acts}
    joke = raw.get("tension") != "peak" and not any(one["feels"] in HEAVY for one in raw.get("feelings", ()))
    for one in raw.get("feelings", ()):
        if one["who"] not in bodies:
            continue
        act, span = by.get(one["from_act"]), spans.get(one["from_act"])
        if one["from_act"] <= 0 or span is None and one["from_act"] <= 1:
            start = -1.0
        elif span is None:  # an action that was left out: at the end of what is there
            start = max((end for _, _, end in spans.values()), default=0.0) - .5
        else:
            start = span[0] - .12 if act and act["who"] == one["who"] else (span[1] if span[1] is not None else span[0] + .1) + .16
        rows.append({"who": one["who"], "feels": one["feels"], "start": round(max(-1.0, start), 3), "more": tidy_signs(one["more"], joke)})
    for name, body in bodies.items():
        mine = [row for row in rows if row["who"] == name]
        if body.feels and not any(row["start"] <= 0 for row in mine):
            rows.append({"who": name, "feels": FADES.get(body.feels["feels"], body.feels["feels"]), "start": -2.0, "more": [sign for sign in body.feels["more"] if sign in ("blush", "wet_eyes")]})
    rows.sort(key=lambda row: row["start"])
    since = {}  # {who: when the last feeling could be seen first}
    for row in rows:
        if row["who"] in since:  # a feeling that changes at once was never seen, so each one gets its time
            row["start"] = round(max(row["start"], since[row["who"]] + SEEN), 3)
        since[row["who"]] = max(0.0, row["start"])
        bodies[row["who"]].feels = row
    return sorted(rows, key=lambda row: row["start"])


def _in_picture(rows, begins, end, bodies):
    """The feelings of one picture, which begins and ends at these moments of the action. What was over before it is left out."""
    here = [{**row, "start": round(row["start"] - begins, 3)} for row in rows if row["start"] < end and row["who"] in bodies]
    return [row for n, row in enumerate(here) if row["start"] > 0 or not any(other["who"] == row["who"] and other["start"] <= 0 for other in here[n + 1:])][-MOST_FACES:]


def _filmed(raw, played, acts, spans, seconds, bodies, distance, line, speaks, before, opening, over, unseen=(), touches=None, slow=None):
    """One piece of action as one or several shots, which show it from different places. All of them play the same action."""
    last = before[-1] if before else None
    told = {**last["view"], "on": last.get("focus_on")} if last and "view" in last else None
    cuts = pictures(raw["views"], acts, spans, seconds, list(bodies), line and line["who"], speaks, last is None and opening, told, over, unseen, raw.get("tension"), touches, slow, played["flat"])
    alone = len(bodies) == 1 and cuts[0][2]["side"] == "behind"
    marks = places(raw["stand"], distance, raw.get("first"), bodies, played["actions"], alone, played["flat"])
    shared = {"begins": played["begins"], "marks": marks, **{key: played[key] for key in ("holds", "visible") if played[key]}}
    out, ends = [], [at for at, _, _ in cuts[1:]] + [max(seconds, cuts[-1][0] + .5)]
    flying = [(one, spans.get(one.get("from_act"), (0.0,))[0]) for one in raw.get("shows", ())]  # what flies begins with an action, or with the shot
    calm = max(range(len(cuts)), key=lambda n: (cuts[n][2]["show"] not in PARTS and cuts[n][2]["size"] in ("face", "half", "whole"), ends[n] - cuts[n][0]))  # the focus moves in one picture only: the longest that shows somebody
    for number, ((at, again, view), end) in enumerate(zip(cuts, ends)):
        begins = at - again  # every action belongs to the picture in which it starts
        mine = [{**action, "start": round(max(0.0, action["start"] - begins), 4)} for action in played["actions"] if at <= action["start"] < end or number == 0 and action["start"] < at]
        words = {key: view[key] for key in FIELDS}
        shot = {"line": line["id"] if line and number == len(cuts) - 1 else None, "camera": nearest(words), "view": words, "seconds": round(end - at + again, 4), "actions": mine,
                "effects": list(dict.fromkeys(raw.get("effects", []))), "strength": round(raw.get("strength", .7), 2), **({"tension": raw["tension"]} if raw.get("tension") else {}), **shared}
        shot["faces"] = _in_picture(played["faces"], begins, end, bodies)
        shown = [{"effect": one["effect"], "who": one["who"] if one["who"] in bodies else None, "start": round(at_ - begins, 3)} for one, at_ in flying if at_ < end and (one["effect"]["moves"] != "bursts" or one["effect"]["at"] == "hit" or at_ > begins - 2)]
        if shown:
            shot["shows"] = shown[:MOST_SHOWN]
        speaks_here = line and number == len(cuts) - 1 and (raw.get("light") or {}).get("focus") in ("to_thing", "to_distance")  # whoever speaks stays sharp
        lit = tidy_light({**(raw.get("light") or {}), **({} if number == calm and not speaks_here else {"focus": "natural"})})
        if lit:
            shot["light"] = lit
        if number:
            shot["goes_on"] = round(again, 4)
        if shot["line"] and speaks - at + again < shot["seconds"] - 1:
            shot["line_start"] = round(max(.05, speaks - at + again), 2)
        if view["on"] in bodies:
            shot["focus_on"] = view["on"]
        out.append(shot)
    return out


BOTH_HANDS = ("hug", "hold_hands", "play", "work", "hammer", "stir", "dance")  # goes on while somebody looks up or nods
MOUTHS = ("laugh", "sigh", "pant", "gasp", "cry", "eat", "drink")


def _voice(actions, speaker):
    """When a line begins: after whatever the mouth does first, such as laughing or being out of breath. A shout is the line itself."""
    start = .2
    for action in (one for one in actions if one["who"] == speaker):
        if action["move"] == "shout":
            return round(action["start"] + .32, 2)
        if action["move"] not in MOUTHS:
            break
        start = action["start"] + motion.seconds(action["move"], action["how"]) - .15
    shout = next((one for one in actions if one["who"] == speaker and one["move"] == "shout"), None)
    return round(shout["start"] + .32 if shout else min(start, 3.2), 2)


def _without_pause(shot):
    """Trim an empty beat before its action, retaining cue numbers for that action."""
    acts = shot["acts"]
    for n, (act, following) in enumerate(zip(acts, acts[1:]), 1):
        if (act["do"] != "stay" or act.get("thing") or act["who"] != following["who"]
                or following["when"] != "then" or act["when"] != "then"):
            continue
        shorter = {**shot, "acts": acts[:n-1] + acts[n:]}
        for group in ("views", "feelings", "shows"):
            if group in shot:
                shorter[group] = [{**row, "from_act": row["from_act"] - 1} if (row.get("from_act") or 0) > n else row
                                  for row in shot[group]]
        return shorter


def fit(score, lines, characters, things, animals, limit):
    """The same scene in the time that there is: first everybody is a little quicker, then the shots go that matter least, and at last every shot has only one picture.

    Returns (shots, problems, how many shots were left out)."""
    score, out = list(score), 0
    while True:
        shots, problems = stage(score, lines, characters, things, animals)
        long = sum(shot["seconds"] for shot in shots)
        if limit is None or long <= limit:
            return shots, problems, out
        for tempo in (.9, .8, .72):
            shots, problems = stage(score, lines, characters, things, animals, tempo=tempo)
            if sum(shot["seconds"] for shot in shots) <= limit:
                return shots, problems, out
        weight = lambda n: (score[n]["line"] is not None, any(ACTIONS[act["do"]]["kind"] not in ("acting", "whole") for act in score[n]["acts"]), len(score[n]["acts"]))
        spare = [n for n in range(1, len(score) - 1) if score[n]["line"] is None and score[n].get("tension") != "peak"]  # the big moment goes last of all
        # A pause costs less to lose than the gesture or the shot it introduces.
        pause = next(((i, shorter) for i, shot in enumerate(score) if (shorter := _without_pause(shot))), None)
        if pause:
            score[pause[0]] = pause[1]
        elif spare:
            score.pop(min(spare, key=weight))
            out += 1
        elif any(len(shot["views"]) > 1 or any(act.get("slow") for act in shot["acts"]) for shot in score):  # a look before and after takes time, and so does slow motion
            score = [{**shot, "views": shot["views"][:1], "acts": [{**act, "slow": False} for act in shot["acts"]]} for shot in score]
        elif any(len(shot["acts"]) > 1 for shot in score):  # the shot in which most happens tells less
            n = max(range(len(score)), key=lambda n: len(score[n]["acts"]))
            score[n] = {**score[n], "acts": score[n]["acts"][:-1]}
        elif len(score) > 2 and any(shot["line"] is None for shot in score[1:-1]):
            score.pop(next(n for n in range(1, len(score) - 1) if score[n]["line"] is None))
            out += 1
        else:
            return shots, problems, out


def speaking_seconds(text, sound=None):
    """A first guess, until the real voice is made. The pilot clips took about 0.3 seconds for each word. A laugh or a growl before the words takes its time as well."""
    return round(min(formats.MAX_SHOT, max(2.0, len(text.split()) * 0.4 + 1.2) + (1.1 if sound else 0)), 2)
