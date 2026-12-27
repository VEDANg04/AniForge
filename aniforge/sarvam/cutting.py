"""From one piece of action to pictures: when the film cuts to another place, and what each picture shows.

The director writes one to four views for a shot and says with which action each of them begins. The action itself goes on over the cut.
Here the cuts get their moment, and what an audience cannot follow is put right: a kick has to be seen as a whole at least once, whoever
speaks is in the picture, and two pictures in a row are never nearly the same. No model is asked in here.
"""

from ..shared.formats import FPS
from ..shared.motion import ACTIONS
from ..shared.view import NEARER, PARTS, tidy

LEAST = {"detail": .46, "face": .58, "half": .58, "whole": .75, "far": 1.0}  # seconds that the eye needs for a picture
BIG = ("attack", "air", "reaction", "travel")  # nobody understands these from a face or a hand
BALLS = ("kick_ball", "overhead_kick", "bat")  # as large as a blow, although they only meet a ball
QUIET = 1.7  # seconds that a picture lasts at least where nobody fights, falls or runs: calm needs time
LEFT = .5  # seconds: the least that a last picture lasts, so that the result can be read
BEFORE, AFTER = .62, .95  # seconds of a picture before anything happens, such as the eyes before a blow, and of one after everything
STEP = .08  # seconds after the start of a movement: a cut in the middle of a movement is hardly noticed
FLASH = .34  # seconds that a blow is seen from very near after it has landed
SOON, AGAIN = .16, .10  # seconds before a blow at which the film cuts, and how much of it is shown once more
MOST_AGAIN = .9  # seconds of an action that may be shown twice
LANDS = .09  # seconds after a blow at which the film cuts to a hand or a foot, which then shows the blow once more. Nobody understands a kick from a boot alone
LONG = 4.4  # seconds that an audience likes to look at small people
STRONG = ("happy", "proud", "angry", "hard", "fast")  # who acts like this is seen from below
TURNED = {"front": "quarter", "quarter": "side", "side": "quarter", "behind": "quarter", "partner": "quarter"}


AT_THE_LEGS = ("sweep", "kick_low")


def _big(act):
    return ACTIONS[act["do"]]["kind"] in BIG or act["do"] in BALLS


def around(views, last):
    """(seconds that the director wants before anything happens, seconds after everything). last: the number of the last action.

    Eyes or a hand and then another view, both with the first action, are a short look before it. A view that begins after the last action shows what it has done to somebody."""
    waits = len(views) > 1 and views[0].get("size") in ("detail", "face") and views[1].get("from_act") in (0, 1) and not views[1].get("on_hit")
    return BEFORE if waits else 0.0, AFTER if len(views) > 1 and (views[-1].get("from_act") or 0) > last else 0.0


def moments(views, spans, seconds, speaks=None, over=None, struck=None):
    """[(second at which the picture begins, seconds that are shown once more, view)]. spans: {number of an action: (start, blow or None, end)}.

    speaks: when a line begins. The recording belongs to the last picture, so nothing cuts into the voice. over: when everything has happened.
    struck: {number of an action: who is hit}."""
    blows, last = {number: hit for number, (_, hit, _) in spans.items() if hit is not None}, views[0].get("from_act") or 1
    looks, on_frame = around(views, max(spans, default=0))[0] > 0, lambda time: round(time * FPS) / FPS  # a cut is between two frames
    out, over_at = [(0.0, 0.0, views[0])], None  # over_at: the blow itself is a flash. Then everybody wants to see what it has done
    for place, view in enumerate(views[1:], 1):
        number, (cut, twice, before) = view.get("from_act") or 1, out[-1]
        start, hit, end = spans.get(number, (None, None, None))
        soonest = max(cut, cut - twice + LEAST[before["size"]])  # the picture before has to be long enough, too
        if view.get("on_hit") and hit is None and blows:  # the duck or the fall that belongs to a blow
            hit = blows[min(blows, key=lambda n: (abs(n - number), n))]
        if view.get("on_hit") and hit is not None:
            part = view["show"] in PARTS
            begins, at = hit - SOON - (0 if part else AGAIN), max(hit + LANDS if part else hit - SOON, soonest)
            again = at - begins  # if there is no time for a cut before the blow, the audience sees it first as a whole and then once more from here
            if again > MOST_AGAIN:
                continue
        else:
            again = 0.0
            if start is None:
                if over is None or number <= max(spans, default=0):
                    continue
                at = over - STEP
            elif number == last and not (looks and place == 1):  # the same action again: in the middle of it
                at = start + .45 * (end - start)
            else:
                at = max(0.0, start - .06) if number == 1 else start + STEP
            if over_at is not None:
                at = min(at, over_at)
            elif at < cut + .2:
                continue  # both want the same moment, and the first one was there before
            at = max(at, soonest)
        last = number
        if at > seconds - max(LEFT, LEAST[view["size"]] - again) or speaks is not None and at > speaks - .04:
            continue
        out.append((on_frame(at), on_frame(again), view))
        over_at = max(at, hit + FLASH) if view.get("on_hit") and hit is not None and view["size"] not in ("far", "whole") else None
    if over_at is not None and seconds - over_at > .7 and speaks is None:  # nothing was asked for after the flash
        view, number = out[-1][2], min(blows, key=lambda n: abs(blows[n] + FLASH - over_at))
        out.append((on_frame(over_at), 0.0, {**view, "on": (struck or {}).get(number) or view.get("on"), "show": "one", "size": "whole", "side": "quarter", "height": "ground", "lens": "wide", "tilt": "slight", "move": "hand_held", "on_hit": False}))
    return out


def _seen(view, who, target):
    """Whether this picture shows the whole body of somebody who does something."""
    return view["size"] in ("far", "whole") and view["show"] not in (*PARTS, "eyes") and (view["show"] == "all" or view.get("on") in (who, target))


def readable(cuts, acts, spans, seconds):
    """Every fight, fall, jump and run is seen from head to foot for at least nearly half of its time. The longest picture of it gives way."""
    ends = [at for at, _, _ in cuts[1:]] + [seconds]
    for act in acts:
        number = act["n"]
        if not _big(act) or number not in spans:
            continue
        start, hit, end = spans[number]
        end = min(seconds, max(end, (hit or 0) + .5))
        share = [max(0.0, min(stop, end) - max(at, start)) for (at, _, _), stop in zip(cuts, ends)]
        seen = sum(long for long, (_, _, view) in zip(share, cuts) if _seen(view, act["who"], act.get("target")))
        if seen >= .42 * max(.3, end - start):
            continue
        at, again, view = cuts[(best := share.index(max(share)))]
        both = act.get("target") is not None and (ACTIONS[act["do"]]["kind"] in ("attack", "defence") or act.get("to") == "partner")
        cuts[best] = at, again, {**view, "size": "whole", "show": "all" if both else "one", "on": act["who"] if not both else view.get("on"),
                                 "side": "quarter" if view["side"] in ("front", "partner") else view["side"], "lens": "wide" if view["lens"] == "long" else view["lens"]}
    return cuts


def _shows(view, act):
    """Whether somebody can be seen acting in this picture. A hand or an object is enough for whatever is done to it, and a face for acting."""
    kind, near = ACTIONS[act["do"]]["kind"], view["show"] in (*PARTS, "eyes") or view["size"] in ("face", "detail")
    if view["show"] in PARTS and kind in ("together", "object", "acting"):
        return view.get("on") in (act["who"], act.get("target"))
    return (view["show"] == "all" or view.get("on") == act["who"] and view["show"] != "partner") and (not near or kind in ("acting", "object"))


def visible(cuts, acts, spans, seconds):
    """A cut waits until at least half of what somebody does has been seen. If no picture shows it at all, the longest one shows everybody."""
    ends = lambda: [at for at, _, _ in cuts[1:]] + [seconds]
    for act in acts:
        if _big(act) or act["do"] == "stay" or act["n"] not in spans:
            continue
        start, _, end = spans[act["n"]]
        end = min(end, seconds)
        half, down = start + .5 * (end - start), ACTIONS[act["do"]]["kind"] == "posture"  # nobody can see from a half picture that somebody kneels down
        for k, ((at, _, view), stop) in enumerate(zip(cuts, ends())):
            latest = stop - LEAST[view["size"]]
            if k and start < at < half and latest > at and not view["on_hit"] and _shows(cuts[k - 1][2], act) and not (_shows(view, act) and not (down and view["size"] == "half")):
                cuts[k] = round(min(latest, half) * FPS) / FPS, 0.0, view
        share = [max(0.0, min(stop, end) - max(at, start)) for (at, _, _), stop in zip(cuts, ends())]
        if sum(long for long, (_, _, view) in zip(share, cuts) if _shows(view, act)) < .25 * (end - start):
            at, again, view = cuts[(best := share.index(max(share)))]
            cuts[best] = at, again, {**view, "show": "all", "size": "whole" if view["size"] in ("face", "detail") else view["size"], "side": "quarter" if view["side"] == "partner" else view["side"]}
    return cuts


def nearer(cuts, acts, spans, seconds):
    """When something new begins in a long picture from far away, the film goes to whoever does it: a cheer or a tear is lost in the distance."""
    out = []
    for (at, again, view), stop in zip(cuts, [at for at, _, _ in cuts[1:]] + [seconds]):
        out.append((at, again, view))
        new = next((act for act in acts if act["n"] in spans and not _big(act) and act["do"] != "stay" and spans[act["n"]][0] > at + LEAST["far"] + .4 and stop - spans[act["n"]][0] > 1.2), None)
        if view["size"] == "far" and stop - at > LONG and new:
            strong = new.get("manner") in STRONG
            out.append((round((spans[new["n"]][0] + STEP) * FPS) / FPS, 0.0, {**view, "show": "one", "on": new["who"], "size": "half" if ACTIONS[new["do"]]["kind"] in ("acting", "object") else "whole", "side": "front" if strong else "quarter",
                                                                              "height": "low" if strong else "level", "lens": "wide" if strong else "normal", "tilt": "none", "move": "drift" if strong else "push_in", "from_act": new["n"], "on_hit": False}))
    return out


def both(cuts, acts, spans, seconds):
    """Until a blow has landed, a picture from head to foot shows the two who fight, or half of the other one would stand at its edge. Afterwards it may be about one of them.

    Whoever goes to somebody arrives there in the picture: otherwise nobody knows where the girl is running to."""
    out, kind = [], lambda act: ACTIONS[act["do"]]["kind"]
    for (at, again, view), stop in zip(cuts, [at for at, _, _ in cuts[1:]] + [seconds]):
        two = [(act, *spans[act["n"]]) for act in acts if act.get("target") and act["n"] in spans]
        fights = any(kind(act) == "attack" and hit is not None and min(stop, hit) - max(at, start) > .2 for act, start, hit, _ in two)
        arrives = any(kind(act) == "travel" and act.get("to") == "partner" and at < end - .2 <= stop for act, _, _, end in two)
        if view["size"] in ("far", "whole") and view["show"] in ("one", "partner") and (fights or arrives):
            view = {**view, "show": "all", "side": "quarter" if view["side"] == "partner" else view["side"]}
        out.append((at, again, view))
    return out


def fresh(view, before, calm=False):
    """A cut to nearly the same picture looks like a mistake, so it goes to another height and round to another side. calm: nothing large happens, so it can also go nearer."""
    same = lambda *keys: all(view.get(key) == before.get(key) for key in keys)
    if before is not None and calm and same("size", "show", "on") and view["size"] in ("whole", "half"):
        return {**view, "size": NEARER[view["size"]]}
    if before is None or not same("size") or view["size"] in ("half", "face", "detail") and not same("show", "on"):
        return view  # two people in turn may be seen in the same way
    if view["side"] != before["side"] and view["height"] != before["height"]:
        return view
    out = dict(view)
    if same("height"):
        out["height"] = {"ground": "level", "low": "high" if view["size"] in ("far", "whole") else "level", "level": "low", "high": "low", "top": "low"}[view["height"]]
    if same("side"):
        out["side"] = TURNED[view["side"]]
    return out


def pictures(views, acts, spans, seconds, seen, line=None, speaks=None, first=False, before=None, over=None, low=()):
    """The pictures of one shot: [(second at which it begins, seconds shown once more, view with `on`)].

    acts: what happens, with IDs, and `n`, the number of each action. seen: who is in the shot. line: who speaks, or None. first: the first shot of the film. before: the last view of the shot before. over: when everything has happened. low: who sits, kneels or lies there without having been seen getting down."""
    ready, blows = [], [act for act in acts if ACTIONS[act["do"]]["kind"] == "attack"]
    for raw in views:
        on = raw.get("on") if raw.get("on") in seen else line or next((act["who"] for act in acts), seen[0])
        if raw.get("side") == "partner" and raw.get("on_hit") and blows:  # the blow comes at the audience, so they look at whoever strikes
            on = min(blows, key=lambda act: abs(act["n"] - (raw.get("from_act") or 1)))["who"]
        ready.append({**tidy({key: raw[key] for key in ("show", "size", "side", "height", "lens", "tilt", "move") if key in raw}, len(seen)), "on": on, "from_act": raw.get("from_act"), "on_hit": raw.get("on_hit"), "keep": raw.get("keep", False)})
    for view in ready[1:]:  # a picture of somebody begins when they do something, and not while the other one still acts
        now = next((act for act in acts if act["n"] == view["from_act"]), None)
        if now and view["show"] != "all" and view["on"] not in (now["who"], now.get("target")):
            view["from_act"] = next((act["n"] for act in acts if act["n"] > now["n"] and act["who"] == view["on"]), view["from_act"])
    ready[1:] = sorted(ready[1:], key=lambda view: view["from_act"] or 1)
    if ready[0]["show"] == "all" and ready[0]["size"] in ("far", "whole") and not blows:  # everybody is seen, but the camera stands where whoever does something is seen from the front
        busy = [act["who"] for act in acts if act["do"] not in ("stay", "look") and act["who"] in seen]
        ready[0]["on"] = ready[0]["on"] if not busy or ready[0]["on"] in busy else busy[0]
    if ready[0]["on"] in low and ready[0]["size"] in ("half", "face") and ready[0]["show"] == "one":
        ready[0] |= {"size": "whole", "move": "push_in" if ready[0]["move"] in ("still", "drift") else ready[0]["move"]}
    if first and ready[0]["size"] not in ("far", "whole"):
        ready[0] |= {"show": "all" if len(seen) > 1 else "one", "size": "far" if seconds > 2 else "whole", "lens": "wide"}  # first of all: where are we?
    if not any(map(_big, acts)):  # a second picture of something calm has to be worth it
        calm = [view for view in ready[1:] if ready[0]["keep"] or not view["on_hit"] and ((spans.get(view["from_act"]) or (over if over is not None and (view["from_act"] or 0) > max(spans, default=0) else 0,))[0] or 0) > QUIET][:1]
        ready = ready[:1] + calm
    cuts = moments(ready, spans, seconds, speaks if line else None, over, {act["n"]: act["target"] for act in acts if act.get("target")})
    if not line:
        cuts = nearer(cuts, acts, spans, seconds)
    cuts = both(readable(visible(cuts, acts, spans, seconds), acts, spans, seconds), acts, spans, seconds)
    if line:  # whoever speaks is in the picture, and the mouth can be seen
        at, again, view = cuts[-1]
        wrong = view["show"] != "all" and view["on"] != line or view["show"] in (*PARTS, "eyes")
        view = {**view, "on": line, **({"show": "one", "size": "half" if view["size"] == "detail" else view["size"]} if wrong else {})}
        if view["size"] in ("face", "detail", "half"):
            view["lens"] = "wide" if view["lens"] == "extreme" else view["lens"]
            view["side"] = "quarter" if view["side"] == "behind" else view["side"]
        cuts[-1] = at, again, view
        if view["size"] in ("far", "whole") and speaks is not None and seconds - speaks > .9:  # a voice from somebody whose mouth nobody can see
            near, cut = {**view, "show": "one", "size": "half", "side": "quarter" if view["side"] != "front" else "front", "lens": "normal", "tilt": "none", "move": "push_in", "on_hit": False}, round((speaks - .12) * FPS) / FPS
            if cut - at >= max(LEAST[view["size"]], again + .4):
                cuts.append((cut, 0.0, near))
            elif not any(_big(act) for act in acts):
                cuts[-1] = at, again, near
    out = []
    large = [spans[act["n"]] for act in acts if act["n"] in spans and (_big(act) or ACTIONS[act["do"]]["kind"] not in ("acting", "object", "together"))]
    for (at, again, view), stop in zip(cuts, [at for at, _, _ in cuts[1:]] + [seconds]):
        view = fresh(view, before, all(min(stop, end) - max(at, start) < .3 for start, _, end in large))
        out.append((at, again, view))
        before = view
    return out


SHOWN = {"thing": "object", "hands": "hand", "feet": "foot"}  # which picture shows an effect that belongs there


def _shows_effect(view, row):
    """Whether the place where an effect burns, glows or flies is in this picture."""
    near = view["size"] in ("face", "detail") or view["show"] in (*PARTS, "eyes")
    return view["show"] == SHOWN[row["effect"]["at"]] and view["on"] == row["who"] or not near and (view["show"] == "all" or view["on"] == row["who"] and view["show"] != "partner") and (view["size"] != "half" or row["effect"]["at"] != "feet")


def noticed(score):
    """What was invented for this film is seen at least once. A model lets flames run up a blade, and films only the face."""
    for shot in score:
        for row in shot.get("shows", ()):
            if row["effect"]["at"] not in SHOWN or row["who"] is None or any(_shows_effect(view, other) for one in score for other in one.get("shows", ()) if other["effect"] == row["effect"] and other["who"] == row["who"] for view in one["views"]):
                continue
            if len(shot["views"]) >= 4 or len(shot["acts"]) < 2 or shot["acts"][0]["who"] != row["who"] or _big(shot["acts"][0]):
                continue  # there is no calm moment for it
            row["from_act"] = 1
            shot["views"] = [{"on": row["who"], "show": SHOWN[row["effect"]["at"]], "size": "detail", "side": "quarter", "height": "low", "lens": "normal", "tilt": "slight", "move": "drift", "from_act": 1, "on_hit": False, "keep": True},
                             *({**view, "from_act": max(2, view["from_act"] or 1)} for view in shot["views"])]
    return score


def thrill(score):
    """What a fight on the screen lives from, if the director has forgotten it: the eyes before the first blow, and one blow that comes at the audience.
    And the shot at the goal is seen as a whole, and once more from near when the foot meets the ball."""
    for shot in score:
        number = next((number for number, act in enumerate(shot["acts"], 1) if act["do"] in BALLS), None)
        if number and len(shot["views"]) == 1:
            view, who = shot["views"][0], shot["acts"][number - 1]["who"]
            shot["views"] = [{**view, "on": who, "show": "one", "size": "whole", "side": view["side"] if view["side"] in ("side", "quarter") else "side"},
                             {"on": who, "show": "object" if shot["acts"][number - 1]["do"] == "bat" else "foot", "size": "detail", "side": "side", "height": "low", "lens": "wide", "tilt": "strong", "move": "still", "from_act": number, "on_hit": True}]
    fights = [shot for shot in score if any(ACTIONS[act["do"]]["kind"] == "attack" for act in shot["acts"])]
    if not fights:
        return score
    views = [view for shot in score for view in shot["views"]]
    high = lambda act: ACTIONS[act["do"]]["kind"] == "attack" and act["do"] not in AT_THE_LEGS and act.get("at") != "legs"
    first = next((shot for shot in fights if any(map(high, shot["acts"]))), fights[0])
    blow = next((number for number, act in enumerate(first["acts"], 1) if high(act)), None) or next(number for number, act in enumerate(first["acts"], 1) if ACTIONS[act["do"]]["kind"] == "attack")
    who, legs = first["acts"][blow - 1]["who"], not high(first["acts"][blow - 1])
    if not any(view["side"] == "partner" and view["on_hit"] for view in views):
        daring = {"on": who, "show": "one", "size": "half", "side": "partner", "height": "low", "lens": "extreme", "tilt": "strong", "move": "still", "from_act": blow, "on_hit": True}
        if legs:  # nobody sees his own legs being kicked away
            daring |= {"show": "foot", "size": "detail", "side": "side", "height": "ground", "lens": "wide", "tilt": "slight"}
        there = next((number for number, view in enumerate(first["views"]) if view["on_hit"] and view["show"] not in PARTS), None)
        if there:
            first["views"][there] = daring
        elif len(first["views"]) < 4:
            first["views"].insert(next((number for number, view in enumerate(first["views"]) if view["from_act"] > blow), len(first["views"])), daring)
    if not any(view["show"] == "eyes" for view in views) and len(first["views"]) < 4 and first["views"][0]["size"] in ("far", "whole"):
        first["views"].insert(0, {"on": who, "show": "eyes", "size": "detail", "side": "front", "height": "level", "lens": "long", "tilt": "none", "move": "push_in", "from_act": 1, "on_hit": False})
        first["views"][1] = {**first["views"][1], "from_act": 1}
    return score
