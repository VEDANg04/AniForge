"""Puts the spoken lines and the invented moves of a film into shots: what happens when, who has which object, and where a big moment is cut.

No model is asked in here. The director of the shots only adds cameras, effects and what the others do.
"""

from ..shared import formats, motion

WHOLE_BODY = ("wide_two", "low_side_track", "orbit")
ORDER = {"before": -.4, "during": 0, "after": .4}


def _extreme(move):
    """The moment at which a body is farthest out of the way."""
    beats = move["beats"]
    return max(beats, key=lambda b: abs(b["side"]) + max(0, .9 - b["hips"]) * 1.4 + max(0, b["hips"] - 1) + max(0, -b["forward"]) * .8)["time"]


def _contact(one, moves):
    if one["move"] in moves:
        return motion.about(moves[one["move"]])["contact"] or .4
    return {"kick_high": .42, "kick_spin": .56, "final_blow": .62, "punch_heavy": .46}.get(one["move"], .32)


def arrange(guide, made, lines):
    """The shape of the film. Returns [{"line": ID or None, "actions": [...], "what": words for the director, "big": bool, "until": seconds}]."""
    moves = {move["id"]: move for move in made}
    groups = []
    for one in guide:
        start = 0.0
        if one["timing"] != "own_moment" and groups:
            first = groups[-1]["parts"][0]
            if one["timing"] == "evades_previous":
                start = _contact(first, moves) - (_extreme(moves[one["move"]]) if one["move"] in moves else .2)
            elif one["timing"] == "answers_previous":
                start = _contact(first, moves)
            groups[-1]["parts"].append({**one, "start": start})
        else:
            groups.append({"parts": [{**one, "start": start}], "line": one["line"], "when": one["when"]})
    for group in groups:
        early = min(part["start"] for part in group["parts"])
        for part in group["parts"]:
            part["start"] = round(part["start"] - min(0, early), 2)
    places = [(number, 0, {"line": line["id"], "actions": [], "what": "", "big": False, "until": 0}) for number, line in enumerate(lines, 1)]
    spoken, before = {number: slot for number, _, slot in places}, -1.0
    for n, group in enumerate(groups):
        actions = [{"who": p["who"], "move": p["move"], "start": p["start"], "target": p["partner"]} for p in group["parts"]]
        slot = {"line": None, "actions": actions, "what": " ".join(f"{p['who']}: {p['what']}" for p in group["parts"]), "big": any(p["big"] for p in group["parts"]),
                "until": max(p["start"] + p["seconds"] for p in group["parts"]), "things": {p["who"]: p["thing"] for p in group["parts"] if p["thing"]}}
        host = spoken.get(group["line"])
        busy = {a["who"] for a in host["actions"]} if host else set()
        if group["when"] == "during" and host and group["line"] >= before and not slot["big"] and not busy & {a["who"] for a in actions}:
            host["actions"] += [{**a, "start": round(a["start"] + .1, 2)} for a in actions]
            host["until"], host["what"] = max(host["until"], slot["until"] + .1), f"{host['what']} {slot['what']}".strip()
            host["things"] = {**host.get("things", {}), **slot["things"]}
            before = max(before, group["line"])
        else:  # the moves are listed in story order, so none of them comes before the one above it
            before = max(before, group["line"] + ORDER[group["when"]] + (.1 if group["when"] == "during" else 0))
            places.append((before, n + 1, slot))
    return [slot for _, _, slot in sorted(places, key=lambda place: place[:2])]


def stays_down(move):
    """True if this move of the film ends sitting, kneeling or lying."""
    return not move["loop"] and (move["beats"][-1]["hips"] < .72 or abs((move["beats"][-1]["roll_over"] + 180) % 360 - 180) > 30)


def lie_down(shots, moves):
    """Who ends a shot on the ground is still there in the next one, until a move of their own brings them up."""
    moves, down = {move["id"]: move for move in moves}, {}
    for shot in shots:
        here = {who: move for who, move in down.items() if who in shot.get("visible", down)}
        if here:
            shot["rests"] = here
            shot["actions"] = [a for a in shot["actions"] if a["who"] not in here or a["move"] in moves or a["move"] in ("get_up", "knockdown", "thrown_back")]
        for action in sorted(shot["actions"], key=lambda a: a["start"]):
            move = moves.get(action["move"])
            if move is None:
                if action["move"] in ("knockdown", "thrown_back"):
                    down[action["who"]] = action["move"]
                elif action["who"] in down:
                    down.pop(action["who"])
                continue
            down.pop(action["who"], None)
            if stays_down(move):
                down[action["who"]] = action["move"]
            strike = move["strike"]
            if strike and strike["force"] == "throws" and action["target"] and not any(a["who"] == action["target"] and a["move"] in moves for a in shot["actions"]):
                down[action["target"]] = "thrown_back"  # the blow itself does that
    return shots


def show_speaker(shot, speaker, moves):
    """Somebody who speaks on the ground is not in the picture of a camera that looks at two people who stand."""
    moves = {move["id"]: move for move in moves}
    down = speaker in shot.get("rests", {}) or any(a["who"] == speaker and a["move"] in moves and (stays_down(moves[a["move"]]) or moves[a["move"]]["beats"][0]["hips"] < .5) for a in shot["actions"])
    if down and shot["camera"] not in ("close_up", "push_in_gentle", "push_in_slow", "drift_slight"):
        shot["camera"] = "push_in_gentle"
    return shot


def needs_room(action, moves):
    """True if a close camera would cut off what this body does."""
    move = moves.get(action["move"])
    if move is None:
        return formats.CATALOGUE["moves"][action["move"]]["kind"] in ("attack", "travel", "reaction") or action["move"] in ("celebrate", "sway", "bow", "jump", "dodge")
    return any(b["hips"] < .62 or b["hips"] > 1.05 or abs(b["roll_over"]) > 40 or abs(b["forward"]) > .7 or abs(b["spin"]) > 200 for b in move["beats"])


def hand_out(shots, moves, things, owners):
    """Writes into every shot who has which object. It goes to whoever uses it, stays there, and is gone once it was thrown."""
    moves, known = {move["id"]: move for move in moves}, {thing["id"] for thing in things}
    has = {who: thing for thing, who in owners.items() if thing in known}
    for shot in shots:
        for who, thing in shot.pop("things", {}).items():
            has = {person: held for person, held in has.items() if held != thing}
            has[who] = thing
        if has:
            shot["holds"] = {who: thing for who, thing in has.items() if who in shot.get("visible", has)}
        for action in shot["actions"]:
            if (moves.get(action["move"]) or {}).get("release") is not None:
                has.pop(action["who"], None)
    return shots


def cut_up(shot, moves):
    """A big moment in three shots of the same action: how it begins, the moment itself from the side and a little of it again, and what is left of it."""
    moves = {move["id"]: move for move in moves}
    main = next((a for a in shot["actions"] if a["move"] in moves), None)
    if main is None or shot["line"]:
        return [shot]
    move = moves[main["move"]]
    beats = move["beats"]
    if move["strike"]:
        peak = beats[move["strike"]["beat"]]["time"]
    else:  # the beat with the largest shape: highest, lowest or farthest turned
        peak = max(beats[1:], key=lambda b: abs(b["hips"] - .9) * 2 + abs(b["roll_over"]) / 180 + abs(b["spin"]) / 400)["time"]
    peak += main["start"]
    first, whole = max(formats.SHORTEST + .1, peak - .22), shot["seconds"]
    if whole - first < 1.0:
        return [shot]
    again = .12
    second = min(1.0, whole - first)
    parts = [{**shot, "seconds": round(first, 2), "camera": "wide_two" if needs_room(main, moves) else "low_angle", "focus_on": main["who"]},
             {**shot, "seconds": round(second + again, 2), "camera": "low_side_track", "goes_on": again, "actions": []}]
    rest = whole - first - second
    if rest >= .7:
        parts.append({**shot, "seconds": round(rest, 2), "camera": "orbit" if parts[0]["camera"] == "wide_two" else "wide_two", "goes_on": 0, "actions": [], "effects": [e for e in shot["effects"] if e not in ("impact_frame", "shock_ring", "speed_lines")]})
    parts[1].pop("focus_on", None)
    # Whatever starts later belongs to the part in which it starts.
    begins, end = [], 0.0
    for part in parts:
        begins.append(end - (part.get("goes_on") or 0 if begins else 0))
        end = begins[-1] + part["seconds"]
    for part in parts:
        part["actions"] = []
        if part.get("goes_on") is not None:
            part.pop("rests", None)  # it is the same action, and that has a beginning already
    for action in shot["actions"]:
        n = max(n for n, begin in enumerate(begins) if n == 0 or action["start"] >= begin + (parts[n].get("goes_on") or 0))
        start = round(action["start"] - begins[n], 2)
        if start < parts[n]["seconds"]:
            parts[n]["actions"].append({**action, "start": start})
    return parts
