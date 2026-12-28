"""Resolve who acts on whom from the local director's bounded English cues."""

import re

from ..shared import motion

CATCH = r"(?:catch(?:es|ing)?|caught|grab(?:s|bed|bing)?|grasp(?:s|ed|ing)?|clasp(?:s|ed|ing)?)"
SLIP = r"(?:slip(?:s|ped|ping)?|fall(?:s|ing)?|fell|los(?:e|es|t) (?:his|her|their) balance)"
RECOVER = r"(?:stead(?:y|ies|ied)|exhal(?:es?|ed)|relax(?:es|ed)?|breath(?:e|es|ed) calmly)"
REACH = r"(?:sprint(?:s|ed)?|run(?:s|ning)?|ran|reach(?:es|ed)?)"
BOUNDARY = r"[,:;]|\b(?:as|while|when|before|after|then|but|until)\b"


# Spot sounds with no animation marker in the local English beat. The director
# can move or delete these guesses in Review before approving the animatic.
SOUND_EVENTS = {
    "thunder": r"thunder(?:s|clap)?",
    "door": r"(?:opens?|closes?|slams?) (?:the |a )?door|door (?:opens?|slams?|closes?)",
    "lock": r"(?:unlocks?|locks?) (?:the |a )?door|lock clicks?",
    "shatter": r"(?:glass|window|mirror) (?:breaks?|shatters?)|shatters? (?:the |a )?(?:glass|window|mirror)",
    "chime": r"(?:bell|chime) (?:rings?|sounds?)",
    "notification": r"(?:phone|message) (?:rings?|pings?|buzzes?)|notification",
    "siren": r"sirens?",
    "train": r"train (?:arrives?|passes|leaves|rushes)",
    "engine": r"engine (?:starts?|revs?|roars?)",
    "paper": r"(?:opens?|unfolds?|folds?|tears?) (?:a |the )?(?:letter|note|newspaper|paper)",
    "electric": r"lightning (?:strikes?|flashes)|sparks? fly",
    "fire": r"campfire|flames? (?:roar|crackle|rise)",
    "burst": r"explosion|explodes?",
    "beam": r"(?:fires?|shoots?) (?:a |the )?(?:laser|beam)",
    "gunshot": r"gunshots?|(?:gun|pistol|rifle) fires?",
    "ricochet": r"ricochets?",
    "draw": r"(?:draws?|unsheathes?) (?:a |the |her |his |their )?(?:blade|sword|katana)",
    "clash": r"(?:blades|swords) clash",
    "vanish": r"vanishes|disappears",
    "sweat_drop": r"sweat drop|sweatdrop",
    "awkward": r"awkward pause",
    "blush": r"blush(?:es|ing)?",
    # The voice of whoever the shot is about. Gasps and tears are reactions and get theirs from the picture.
    "laugh": r"laughs?|laughing|giggles?|chuckles?",
    "cough": r"coughs?",
    "sigh": r"sighs?",
    "groan": r"groans?|moans?",
    "sniffle": r"sniffs?|sniffles?",
    "pant": r"(?<!his )(?<!her )(?<!the )(?<!their )pants|panting|(?:catches|gasps? for) (?:his |her |their )?(?:breath|air)",
    "cheer": r"cheers?|cheering",
    "shout": r"screams?|yells?",
}


def sound_events(beat, frames):
    text = re.sub(r'["“][^"”]*["”]', " ", beat.casefold())
    events = []
    for sound, pattern in SOUND_EVENTS.items():
        found = re.search(r"\b(?:" + pattern + r")\b", text)
        if found and not re.search(r"\b(?:no|nobody|without|not|never|silent|silently)\b[^.,;]*$", text[:found.start()]):
            events.append((found.start(), sound))
    ordered = sorted(events)[:4]
    return [dict(sound=sound, frame=round((frames-1)*(.2+.6*i/len(ordered))), level=.78)
            for i, (_,sound) in enumerate(ordered)]


def roles(cast):
    names = {person["name"].casefold(): person["id"] for person in cast}
    pattern = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return names, re.compile(r"(?<!\w)(?:" + pattern + r")(?!\w)", re.I)


STRIKES = {
    "jab": "punch_jab", "punch": "punch_cross", "heavy punch": "punch_heavy",
    "kick": "kick_high", "spin kick": "kick_spin", "spinning kick": "kick_spin",
    "final punch": "final_blow", "flying kick": "kick_jump", "jump kick": "kick_jump",
    "front kick": "kick_front", "sweep": "sweep", "uppercut": "uppercut",
}


def fight_beat(beat, cast):
    """A short exchange in body time. Hit holds are added by the shared fight clock."""
    text = re.sub(r'["“][^"”]*["”]', " ", beat).casefold()
    clauses = re.split(r"\s*,?\s+(?:and\s+)?then\s+", text)
    parts = [_strike(clause, cast) for clause in clauses]
    if not all(parts):
        return None
    first = parts[0]
    if len(parts) > 4 or any(p["visible"] != first["visible"] for p in parts):
        raise ValueError("Use up to four attacks by the same pair per exchange. Start the next exchange with a period.")
    actions, offset, effects = [], 0., []
    for index, part in enumerate(parts):
        down = part.pop("knockdown")
        if index < len(parts)-1 and down:
            raise ValueError("End the exchange after a knockdown. Give the fallen fighter time to rise.")
        for action in part["actions"]:
            actions.append(dict(action, start=round(action["start"] + offset, 4)))
        effects.extend(part["effects"])
        if index < len(parts)-1:
            # Leave a short recovery, overlapping the return to guard on the next anticipation.
            move = motion.ACTIONS[part["actions"][0]["move"]]
            offset += max(.68, move["contact"] + (.62 if len(part["actions"]) > 1 else .46))
    airborne = bool(re.search(r"\b(?:in mid[- ]?air|midair|airborne)\b", text))
    if airborne and len(parts) > 1:
        raise ValueError("Give each midair exchange its own sentence so the fighters can land.")
    frames = parts[-1]["frames"] + round(offset*24) + 4*(len(parts)-1)
    level = airborne or any(a["move"] in ("kick_front", "kick_spin") for a in actions)
    return dict(first, actions=actions, frames=frames, effects=list(dict.fromkeys(effects)),
                begins=dict.fromkeys(first["visible"], "guard"), aerial=airborne,
                view=dict(show="all", size="whole", side="side", height="level" if level else "low",
                          move="orbit" if len(parts)>1 or airborne else "follow",
                          lens="normal" if level and not airborne else "wide", tilt="slight"),
                light={"from": "front", "focus": "deep"})


def _strike(text, cast):
    """Cast order fixes the screen axis on a counter."""
    names, name = roles(cast)
    pair = list(name.finditer(text))
    if len(pair) < 2 or len({item.group() for item in pair}) != 2:
        return None
    left, right = pair[:2]
    actor, target = (names[item.group()] for item in (left, right))
    if actor == target:
        return None
    verb = text[left.end():right.start()].strip().replace("-", " ")
    phrase = re.fullmatch(r"(?:throws?|lands?) (?:a |an )?(.+) (?:at|on)", verb)
    verb = phrase[1] if phrase else re.sub(r"(?<=ch)es$|s$", "", verb)
    move = STRIKES.get(verb)
    if not move or re.search(r"\b(?:if|unless|never|not|no|imagine|imagines)\b", text[:left.start()]):
        return None
    tail = text[right.end():]
    receiver = re.escape(right.group())
    defense = re.match(rf"\s*,?\s*(?:who|(?:but|and)\s+{receiver})\s+(blocks?|dodges?)\b", tail)
    fracture = not defense and re.search(
        r"\b(?:ground|floor|stone|pavement)\s+(?:cracks|shatters|breaks|splits)\b", tail)
    if fracture and move not in ("kick_spin", "kick_jump", "sweep"):
        move = "kick_spin" if move.startswith("kick") else "final_blow"
    actions = [dict(who=actor, target=target, move=move, start=.32)]
    if move in ("kick_jump", "kick_front", "uppercut", "sweep"):
        actions[0]["how"] = {}
    if defense:
        start = .32 + motion.ACTIONS[move]["contact"] - .25
        actions.append(dict(who=target, move=defense[1].removesuffix("s"), start=round(start, 4)))
    down = not defense and motion.ACTIONS[move]["reaction"] in ("thrown_back", "knockdown", "swept")
    effects = ["contact_cut", "shock_ring", "shake_light"]
    if defense and defense[1].startswith("dodge"):
        effects = ["contact_cut"]
    elif down:
        effects = ["contact_cut", "shock_ring", "dust", "impact_frame", "ground_break" if fracture else "shake_strong"]
    pair = [key for key in names.values() if key in (actor, target)]
    marks = {key: dict(x=.79*sign, y=0, yaw=-90*sign) for key, sign in zip(pair, (-1, 1))}
    return dict(actions=actions, visible=pair, marks=marks, focus_on=actor, performance="rest", knockdown=down,
                camera="low_side_track", effects=effects, gaze=0, turn=0, frames=88 if down else 48,
                expressions={actor: "angry", target: "neutral"})


def subject(text, verb, name, names):
    """Prefer the named subject in the verb's clause."""
    for clause in re.split(BOUNDARY, text, flags=re.I):
        if match := re.search(r"\b" + verb + r"\b", clause, re.I):
            found = list(name.finditer(clause, 0, match.start()))
            if found:
                return names[found[-1].group().casefold()]


def contact(text, cast, previous_slip=None, reach_side=None):
    names, name = roles(cast)
    if len(names) < 2:
        return None
    for clause in re.split(BOUNDARY, text, flags=re.I):
        verb = re.search(r"\b" + CATCH + r"\b", clause, re.I)
        if not verb:
            continue
        before, after = clause[:verb.start()], clause[verb.end():]
        left = list(name.finditer(before))
        right = list(name.finditer(after))
        if not left:
            continue
        joint = len(left) > 1 and not right and re.match(r"\s+hands\b", after, re.I)
        actor = names[left[0 if joint else -1].group().casefold()]
        receiver = names[(left[1] if joint else right[0]).group().casefold()] if joint or right else None
        if re.search(r"\b(?:is|was|gets|got|being)\s*$", before, re.I):
            if not receiver or not re.match(r"\s+by\b", after, re.I):
                continue
            actor, receiver = receiver, actor
        if not receiver:
            receiver = previous_slip if previous_slip != actor else None
            if not receiver and len(names) == 2:
                receiver = next(value for value in names.values() if value != actor)
        if not receiver or receiver == actor:
            continue
        wrist = re.search(r"\b(?:(left|right)\s+)?wrist\b", clause, re.I)
        hand = re.search(r"\bwith\s+(?:(?:his|her|their|the)\s+)?(left|right)\s+hand\b", clause, re.I)
        side = hand[1].lower() if hand else reach_side or "right"
        other = wrist[1].lower() if wrist and wrist[1] else ("left" if side == "right" else "right")
        return dict(actor=actor, target=receiver, side=side, target_side=other, kind="wrist" if wrist else "hand")


def cues(beats, cast):
    names, name = roles(cast)
    slip = None
    reach_side = None
    result = []
    for beat in beats:
        # Ignore quoted speech when determining stage action.
        stage = re.sub(r'["“][^"”]*["”]', "", beat)
        faller = subject(stage, SLIP, name, names)
        if faller:
            slip = faller
        reaching = subject(stage, REACH, name, names)
        if reaching:
            match = re.search(r"\b(left|right)\s+hand\b", stage, re.I)
            reach_side = match[1].lower() if match else None
        result.append(dict(slip=faller, reach=reaching, recover=bool(re.search(r"\b" + RECOVER + r"\b", stage, re.I)),
                           contact=contact(stage, cast, slip, reach_side)))
    return result


def reactions(text, cast):
    """Read coordinated subjects and preserve the order of the clauses."""
    names, name = roles(cast)
    found = {}
    for clause in re.split(BOUNDARY, text, flags=re.I):
        for verb in re.finditer(r"\b(?P<shock>gasps?|flinch(?:es)?|startles?)\b"
                                r"|\b(?P<doubt>squints?|frowns?)\b"
                                r"|\b(?P<tears>weeps?|cries|sobs?)\b"
                                r"|\b(?P<smile>smiles?|grins?)\b", clause, re.I):
            before = clause[:verb.start()]
            group = []
            for match in reversed(list(name.finditer(before))):
                if not re.fullmatch(r"\s*(?:(?:and|both|also|suddenly|quietly)\s+)*", before[match.end():], re.I):
                    break
                group.append(names[match.group().casefold()])
                before = before[:match.start()]
            for who in reversed(group):
                found[who] = verb.lastgroup
    return list(found.items())


def press_roles(text, cast):
    """A rubber stamp can be used alone or after interrupting another reach."""
    names, name = roles(cast)
    verb = (r"(?:stamps?|stamped|stamping)\s+(?:(?:the|a|her|his|their)\s+)?"
            r"(?:paper|form|letter|card|document|file|passport|envelope|page|ticket)")
    press = subject(text, verb, name, names)
    if not press:
        return
    other = subject(text, r"reach(?:es|ed)?\s+for\s+(?:the |a )?(?:rubber )?stamp", name, names)
    block = subject(text, r"(?:blocks?|stops?|interrupts?)", name, names)
    if other and other != press and block != press:
        return
    smile = re.search(r"\b" + verb + r"\b\s+(?:with a (?:smile|grin)|"
                      r"(?:and|then)\s+(?:quietly\s+)?(?:smiles?|grins?))\b", text, re.I)
    return press, other if block == press and other != press else None, bool(smile)


def stage_business(shot, cast, press):
    text = re.sub(r'["“][^"”]*["”]', "", shot["beat"])
    visible = shot["visible"]
    responses = [(who, mood) for who, mood in reactions(text, cast) if who in visible]
    if not press:
        if responses and (len(visible) > 1 or responses[0][1] in ("shock","tears")):
            shot["frames"] = max(shot["frames"], min(192, 24 + 10 * len(responses)))
            start = shot["frames"] - 10 * len(responses)
            shot["inserts"] = [dict(subject=who, reaction=mood, start=start+i*10, end=start+i*10+10)
                               for i, (who, mood) in enumerate(responses)]
        return
    actor, other, smile = press
    smile = smile or (actor, "smile") in responses
    observers = [who for who in visible if who not in (actor, other)]
    exchange = [(other, "shock")] if other else []
    exchange += [(who, mood) for who, mood in responses if who in observers]
    # Budget time for an approach, interruption, recovery and a decisive downstroke.
    stop = 52 if other else 0
    cuts = []
    cursor = stop + 6 if other else 16
    recovery, windup, finish = 28, 29, 48 if smile else 32
    latest = 192 - recovery - windup - finish
    for i, (who, mood) in enumerate(exchange):
        width = 10 - i % 2
        if cursor + width > latest:
            break
        cuts.append(dict(subject=who, reaction=mood, start=cursor, end=cursor+width))
        cursor += width
    grasp = cursor + recovery
    strike = grasp + windup
    if smile:
        cuts.append(dict(subject=actor, reaction="smile", start=strike+19, end=strike+finish))
    events = dict(grasp=grasp, lift=grasp+14, strike=strike, clear=strike+12)
    if other:
        events.update(reach=24, block=stop, withdraw=cursor+10)
    marks = {actor: dict(x=.35, y=0, yaw=-24)}
    if other:
        marks[other] = dict(x=-.35, y=0, yaw=24)
    for i, key in enumerate(observers):
        side = 1 if i % 2 else -1
        marks[key] = dict(x=side*(.88+.55*(i//2)), y=.42, yaw=-side*18)
    shot.update(press=dict(actor=actor, interrupted=other, events=events), prop="stamp",
                focus_on=actor, marks=marks, performance="rest", camera="wide_two", actions=[], expressions={},
                frames=max(shot["frames"], strike+finish), inserts=cuts)


def check_press(shot, workshop):
    press = shot.get("press")
    if "press" not in shot and shot.get("prop") != "stamp":
        return
    if (not isinstance(press, dict) or set(press) != {"actor", "interrupted", "events"}
            or shot.get("prop") != "stamp" or shot["performance"] != "rest" or shot.get("rescue")):
        raise ValueError("Use a stamp and a press sheet on a resting shot.")
    actor, other = press["actor"], press["interrupted"]
    marks = shot.get("marks")
    for key in ([actor] if other is None else [actor,other]):
        if (not isinstance(key, str) or key not in shot["visible"] or key in workshop or actor == other
                or not isinstance(marks,dict) or not isinstance(marks.get(key),dict)
                or not {"x","y"} <= marks[key].keys()):
            raise ValueError("Choose distinct visible maker rigs for the stamp.")
    keys = (["reach", "block", "withdraw"] if other is not None else []) + ["grasp", "lift", "strike", "clear"]
    events = press["events"]
    if not isinstance(events, dict) or set(events) != set(keys):
        raise ValueError("Check the stamp timing events.")
    last = -1
    for key in keys:
        if type(events[key]) is not int or not last < events[key] < shot["frames"]:
            raise ValueError("Leave a frame between successive stamp events.")
        last = events[key]
    if (last > shot["frames"]-8 or events["strike"]-events["lift"] < 6
            or events["lift"]-events["grasp"] < 4 or events["clear"]-events["strike"] < 4):
        raise ValueError("Leave time to lift the stamp and return it after the strike.")
