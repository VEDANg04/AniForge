"""From one piece of action to pictures: when the film cuts to another place, and what each picture shows.

The director writes one to four views for a shot and says with which action each of them begins. The action itself goes on over the cut.
Here the cuts get their moment, and what an audience cannot follow is put right: a kick has to be seen as a whole at least once, whoever
speaks is in the picture, and two pictures in a row are never nearly the same. No model is asked in here.
"""

from ..shared.face import WEIGHT
from ..shared.formats import FPS, MAX_SHOT
from ..shared.motion import ACTIONS
from ..shared.view import NEARER, PARTS, tidy

LEAST = {"detail": .46, "face": .58, "half": .58, "whole": .75, "far": 1.0}  # seconds that the eye needs for a picture
BIG = ("attack", "air", "reaction", "travel")  # nobody understands these from a face or a hand
BALLS = ("kick_ball", "overhead_kick", "bat")  # as large as a blow, although they only meet a ball
QUIET = 1.7  # seconds that a picture lasts at least where nobody fights, falls or runs: calm needs time
LEFT = .5  # seconds: the least that a last picture lasts, so that the result can be read
BEFORE, AFTER = .62, .95  # seconds of a picture before anything happens, such as the eyes before a blow, and of one after everything
BREATH, REST = .92, 1.35  # the same at the big moment: everybody holds the breath first, and nobody looks away from what it has done
FELT = 1.25  # seconds that a picture of a big moment lasts at least in which nobody fights or falls
STEP = .08  # seconds after the start of a movement: a cut in the middle of a movement is hardly noticed
WHERE = 1.8  # seconds that the audience needs at the beginning of a film to see where it is
READY = .30  # seconds before the first movement if the film comes from the eyes: the audience has to find everybody again
FLASH = .34  # seconds that a blow is seen from very near after it has landed
SOON, AGAIN = .16, .10  # seconds before a blow at which the film cuts, and how much of it is shown once more
MOST_AGAIN = .9  # seconds of an action that may be shown twice
LANDS = .09  # seconds after a blow at which the film cuts to a hand or a foot, which then shows the blow once more. Nobody understands a kick from a boot alone
LONG = 4.4  # seconds that an audience likes to look at small people
STRONG = ("happy", "proud", "angry", "hard", "fast")  # who acts like this is seen from below
TURNED = {"front": "quarter", "quarter": "side", "side": "quarter", "behind": "quarter", "partner": "quarter"}


AT_THE_LEGS = ("sweep", "kick_low")
WILD, FORCEFUL = ("play", "dance", "work", "hammer"), ("hard", "angry", "fast", "happy")  # what somebody can do with the whole body, and the manners that say so


def _big(act):
    return ACTIONS[act["do"]]["kind"] in BIG or act["do"] in BALLS


def lively(act):
    """Whether an action has the force for several pictures: a fight, a fall, or somebody who plays and dances with the whole body."""
    return _big(act) or act["do"] in WILD and act.get("manner") in FORCEFUL


def around(views, last, tension=None):
    """(seconds that the director wants before anything happens, seconds after everything). last: the number of the last action. tension: the word of the shot.

    Eyes or a hand and then another view, both with the first action, are a short look before it. A view that begins after the last action shows what it has done to somebody."""
    waits, top = len(views) > 1 and views[0].get("size") in ("detail", "face") and views[1].get("from_act") in (0, 1) and not views[1].get("on_hit"), tension == "peak"
    return (BREATH if top else BEFORE) if waits else 0.0, (REST if top else AFTER) if len(views) > 1 and (views[-1].get("from_act") or 0) > last else 0.0


def moments(views, spans, seconds, speaks=None, over=None, struck=None, least=0.0, slow=None):
    """[(second at which the picture begins, seconds that are shown once more, view)]. spans: {number of an action: (start, blow or None, end)}.

    speaks: when a line begins. The recording belongs to the last picture, so nothing cuts into the voice. over: when everything has happened.
    struck: {number of an action: who is hit}. least: seconds that every picture lasts, if the eye would need less. slow: {number of an action: (begin, end) of what is seen in slow motion}."""
    blows, last = {number: hit for number, (_, hit, _) in spans.items() if hit is not None}, views[0].get("from_act") or 1
    looks, on_frame = around(views, max(spans, default=0))[0] > 0, lambda time: round(time * FPS) / FPS  # a cut is between two frames
    out, over_at = [(0.0, 0.0, views[0])], None  # over_at: the blow itself is a flash. Then everybody wants to see what it has done
    same = {number: sum((view.get("from_act") or 1) == number and not view.get("on_hit") for view in views[looks:]) for number in spans}  # how many pictures share one action
    turn = {last: 1}
    for place, view in enumerate(views[1:], 1):
        number, (cut, twice, before) = view.get("from_act") or 1, out[-1]
        start, hit, end = spans.get(number, (None, None, None))
        soonest = max(cut, cut - twice + max(least, LEAST[before["size"]], before.get("least", 0)))  # the picture before has to be long enough, too
        if view.get("on_hit") and hit is None and blows:  # the duck or the fall that belongs to a blow
            hit = blows[min(blows, key=lambda n: (abs(n - number), n))]
        if view.get("on_hit") and hit is not None:
            part, held = view["show"] in PARTS, (slow or {}).get(number, (hit, hit))
            begins, at = hit - SOON - (0 if part else AGAIN), max(hit + LANDS if part else hit - SOON, soonest)
            if held[0] < hit and not part:  # the new place comes when the time begins to stand still
                begins = at = max(held[0] - 1 / FPS, soonest)
            again = at - begins  # if there is no time for a cut before the blow, the audience sees it first as a whole and then once more from here
            if again > MOST_AGAIN:
                continue
        else:
            again = 0.0
            if start is None:
                if over is None or number <= max(spans, default=0):
                    continue
                at = over - STEP
            elif view.get("at") is not None:  # when a hand has touched somebody
                at = view["at"]
            elif number == last and not (looks and place == 1):  # the same action again: in the middle of it
                at = start + (.45 if same[number] < 3 else turn.get(number, 1) / same[number]) * (end - start)
                turn[number] = turn.get(number, 1) + 1
            else:
                at = max(0.0, start - (READY if looks and place == 1 else .06)) if number == 1 else start + STEP
            if over_at is not None:
                at = min(at, over_at)
            elif at < cut + .2:
                continue  # both want the same moment, and the first one was there before
            at = max(at, soonest)
        last = number
        if at > seconds - max(LEFT, least, LEAST[view["size"]] - again) or speaks is not None and at > speaks - .04:
            continue
        out.append((on_frame(at), on_frame(again), view))
        over_at = max(at, at + LEAST[view["size"]] - again, hit + FLASH, held[1] + .12 if held[0] < hit else 0) if view.get("on_hit") and hit is not None and view["size"] not in ("far", "whole") else None
    if over_at is not None and seconds - over_at > .7 and speaks is None:  # nothing was asked for after the flash
        view, number = out[-1][2], min(blows, key=lambda n: abs(blows[n] + FLASH - over_at))
        out.append((on_frame(over_at), 0.0, {**view, "on": (struck or {}).get(number) or view.get("on"), "show": "one", "size": "whole", "side": "quarter", "height": "ground", "lens": "wide", "tilt": "slight", "move": "hand_held", "on_hit": False}))
    return out


def _seen(view, who, target):
    """Whether this picture shows the whole body of somebody who does something."""
    return view["size"] in ("far", "whole") and view["show"] not in (*PARTS, "eyes") and (view["show"] == "all" or view.get("on") in (who, target))


def readable(cuts, acts, spans, seconds, speaks=None):
    """Every fight, fall, jump and run is seen from head to foot for at least nearly half of its time. The longest picture of it gives way.

    If it goes on for long after somebody has got there, the film cuts back to what the director wanted to see. speaks: when a line begins, into which nothing cuts."""
    for act in acts:
        ends = [at for at, _, _ in cuts[1:]] + [seconds]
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
        there = round((end + STEP) * FPS) / FPS
        if view["size"] in ("half", "face") and ACTIONS[act["do"]]["kind"] == "travel" and there - at > LEAST["whole"] and ends[best] - there > QUIET and (speaks is None or there < speaks - .04):
            cuts.insert(best + 1, (there, 0.0, {**view, "on_hit": False}))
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


def readable_from_afar(cuts, acts, spans, seconds):
    """From far away nobody can tell a bow or a cheer. If no nearer picture shows it, a picture of several people comes nearer itself."""
    ends = [at for at, _, _ in cuts[1:]] + [seconds]
    during = lambda act, k: min(ends[k], spans[act["n"]][2]) - max(cuts[k][0], spans[act["n"]][0])
    out = []
    for k, (at, again, view) in enumerate(cuts):
        lost = [act for act in acts if act["n"] in spans and ACTIONS[act["do"]]["kind"] == "whole" and during(act, k) > .5
                and not any(during(act, n) > .5 for n, (_, _, other) in enumerate(cuts) if other["size"] != "far" and _shows(other, act))]
        out.append((at, again, {**view, "size": "whole"} if view["size"] == "far" and view["show"] == "all" and lost else view))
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


def fresh(view, before, calm=False, broad=False):
    """A cut to nearly the same picture looks like a mistake, so it goes to another height and round to another side. calm: nothing large happens, so it can also go nearer. broad: from the side nobody would see what somebody plays or holds."""
    same = lambda *keys: all(view.get(key) == before.get(key) for key in keys)
    if before is not None and broad and view["size"] == "half" and not same("side"):
        return view
    if before is not None and calm and same("size", "show", "on") and (view["size"] == "whole" or view["size"] == "half" and not broad):
        return {**view, "size": NEARER[view["size"]]}
    if before is None or not same("size") or view["size"] in ("half", "face", "detail") and not same("show", "on"):
        return view  # two people in turn may be seen in the same way
    if view["side"] != before["side"] and view["height"] != before["height"]:
        return view
    out = dict(view)
    if same("height"):
        out["height"] = {"ground": "level", "low": "high" if view["size"] in ("far", "whole") else "level", "level": "low", "high": "low", "top": "low"}[view["height"]]
    if same("side"):
        out["side"] = "front" if broad and view["side"] == "quarter" else TURNED[view["side"]]
    return out


def pictures(views, acts, spans, seconds, seen, line=None, speaks=None, first=False, before=None, over=None, low=(), tension=None, touches=None, slow=None, flat=()):
    """The pictures of one shot: [(second at which it begins, seconds shown once more, view with `on`)].

    acts: what happens, with IDs, and `n`, the number of each action. seen: who is in the shot. line: who speaks, or None. first: the first shot of the film. before: the last view of the shot before. over: when everything has happened. low: who sits, kneels or lies there without having been seen getting down.
    tension: the word of the shot. touches: {number of an action: when two people touch each other}. slow: {number of an action: (begin, end) of its slow motion}. flat: who has something in the hands that is flat, such as a guitar or a kite."""
    ready, blows = [], [act for act in acts if ACTIONS[act["do"]]["kind"] == "attack"]
    for raw in views:
        on = raw.get("on") if raw.get("on") in seen else line or next((act["who"] for act in acts), seen[0])
        if raw.get("side") == "partner" and raw.get("on_hit") and blows:  # the blow comes at the audience, so they look at whoever strikes
            on = min(blows, key=lambda act: abs(act["n"] - (raw.get("from_act") or 1)))["who"]
        at = (touches or {}).get(raw.get("from_act"))
        ready.append({**tidy({key: raw[key] for key in ("show", "size", "side", "height", "lens", "tilt", "move") if key in raw}, len(seen)), "on": on, "from_act": raw.get("from_act"), "on_hit": raw.get("on_hit"), "keep": raw.get("keep", False), "felt": raw.get("felt", False),
                      **({"at": at + raw["touch"]} if at is not None and raw.get("touch") is not None else {})})
    for view in ready[1:]:  # a picture of somebody begins when they do something, and not while the other one still acts
        now = next((act for act in acts if act["n"] == view["from_act"]), None)
        if now and view["show"] != "all" and view["on"] not in (now["who"], now.get("target")):
            view["from_act"] = next((act["n"] for act in acts if act["n"] > now["n"] and act["who"] == view["on"]), view["from_act"])
    ready[1:] = sorted(ready[1:], key=lambda view: view["from_act"] or 1)

    def broad(view):
        """Whether it is about somebody with an instrument, a kite or a picture, of which nobody sees more than the edge from the side."""
        mine = [act for act in acts if act["who"] == view["on"]]
        return (view["show"] == "one" or view["show"] == "all" and len(seen) == 1) and (any(act["do"] == "play" for act in mine) or view["on"] in flat and not any(map(_big, mine)))
    for view in ready:
        if not broad(view):
            continue
        if view["side"] in ("side", "behind"):
            view["side"] = "quarter"
        # Looking up past a broad object hides the face admiring it.
        if view["height"] in ("low", "ground") and any(a["do"] == "admire" and a["who"] == view["on"] for a in acts):
            view["height"] = "level"
            if view["move"] == "rise":
                view["move"] = "drift"
    if ready[0]["show"] == "all" and ready[0]["size"] in ("far", "whole") and not blows:  # everybody is seen, but the camera stands where whoever does something is seen from the front
        busy = [act["who"] for act in acts if act["do"] not in ("stay", "look") and act["who"] in seen]
        ready[0]["on"] = ready[0]["on"] if not busy or ready[0]["on"] in busy else busy[0]
    if ready[0]["on"] in low and ready[0]["size"] in ("half", "face") and ready[0]["show"] == "one":
        ready[0] |= {"size": "whole", "move": "push_in" if ready[0]["move"] in ("still", "drift") else ready[0]["move"]}
    if first and ready[0]["size"] not in ("far", "whole"):
        ready[0] |= {"show": "all" if len(seen) > 1 else "one", "size": "far" if seconds > 2 else "whole", "lens": "wide"}  # first of all: where are we?
    if first:
        ready[0]["least"] = WHERE
    lives = any(map(lively, acts))
    if not lives and tension != "peak":  # a second picture of something calm has to be worth it
        calm = [view for view in ready[1:] if view["felt"]] or [view for view in ready[1:] if ready[0]["keep"] or not view["on_hit"] and ((spans.get(view["from_act"]) or (over if over is not None and (view["from_act"] or 0) > max(spans, default=0) else 0,))[0] or 0) > QUIET]
        calm = calm[:1]
        if not calm:  # but what the first picture cannot show at all is worth it
            late = next((act for act in acts if act["n"] in spans and spans[act["n"]][0] > LEAST[ready[0]["size"]] + .6 and act["do"] != "stay" and not _shows(ready[0], act)), None)
            calm = [{**view, "from_act": late["n"], "on_hit": False} for view in ready[1:] if late and _shows(view, late)][:1]
        ready = ready[:1] + calm
    cuts = moments(ready, spans, seconds, speaks if line else None, over, {act["n"]: act["target"] for act in acts if act.get("target")}, 0.0 if lives else FELT, slow)
    if not line:
        cuts = nearer(cuts, acts, spans, seconds)
    cuts = both(readable(visible(cuts, acts, spans, seconds), acts, spans, seconds, speaks if line else None), acts, spans, seconds)
    if len(seen) > 1:
        cuts = [*cuts[:first], *readable_from_afar(cuts, acts, spans, seconds)[first:]]  # the first picture of a film shows the place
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
    ends = [at for at, _, _ in cuts[1:]] + [seconds]
    for place, ((at, again, view), stop) in reversed(list(enumerate(zip(cuts, ends)))):  # nobody looks at one picture for longer than this, unless somebody speaks in it
        if stop - at + again > MAX_SHOT and not (line and place == len(cuts) - 1):
            cuts.insert(place + 1, (round((at + stop) / 2 * FPS) / FPS, 0.0, {**view, "on_hit": False}))
    out = []
    large = [spans[act["n"]] for act in acts if act["n"] in spans and (_big(act) or ACTIONS[act["do"]]["kind"] not in ("acting", "object", "together"))]
    for (at, again, view), stop in zip(cuts, [at for at, _, _ in cuts[1:]] + [seconds]):
        view = fresh(view, before, all(min(stop, end) - max(at, start) < .3 for start, _, end in large), broad(view))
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


HIDDEN = ("cry", "facepalm", "gasp", "wipe_tears", "pray")  # the hands cover the face
LOUD, FRIGHT = ("joyful", "furious", "proud", "cheeky", "smirk", "angry", "happy"), ("shocked", "terrified", "surprised", "afraid")


def _near(view, who):
    """Whether the face of somebody can be read in this picture."""
    return view["size"] in ("half", "face", "detail") and view["show"] in ("one", "all", "eyes") and view["side"] != "behind" and (view["show"] == "all" or view.get("on") == who)


def weights(shot):
    """How much the feeling matters that everybody in a shot has at its end: {who: 0 to 4}."""
    rows = {row["who"]: row for row in sorted(shot.get("feelings", ()), key=lambda row: row["from_act"]) if row["who"]}
    return {who: WEIGHT.get(row["feels"], 0) + ("tears" in row["more"]) for who, row in rows.items()}


def read_faces(score, speakers):
    """After something has happened, a film shows what it does to a face. A model writes the tears of the sister, and films both of them from head to foot.

    In every shot the picture from near that matters most is marked as `felt`, so that it gets its time. If there is none for a strong feeling, one is added. speakers: {ID of a line: who says it}. Whoever speaks is seen from near anyway, and nobody cuts away from them."""
    for place, shot in enumerate(score):
        views, acts, last, weight = shot["views"], shot["acts"], len(shot["acts"]), weights(shot)
        rows = {row["who"]: row for row in sorted(shot.get("feelings", ()), key=lambda row: row["from_act"])}  # what everybody feels at the end of the shot
        if shot.get("line") or not weight or max(weight.values()) < 2:
            continue
        good = [view for view in views[1:] if any(_near(view, who) and much > 1 for who, much in weight.items())]
        if good:
            max(good, key=lambda view: weight.get(view.get("on"), 0))["felt"] = True
            continue
        lost = {who: much for who, much in weight.items() if much > 1 and not any(_near(view, who) for view in views)}
        fights, top = any(_big(act) for act in acts), max(lost.values(), default=0)
        if not lost or len(views) >= 4 or top < 3 and (fights and shot.get("tension") != "peak" or place == len(score) - 1):
            continue  # in the middle of a fight a glance is enough, and the last picture of a film belongs to the director
        who = max(lost, key=lost.get)
        if rows[who]["feels"] in LOUD:
            words = ("half", "front", "low", "normal", "push_in")
        elif rows[who]["feels"] in FRIGHT:
            words = ("face", "front", "level", "wide", "crash_in")
        else:
            words = ("face", "quarter", "level", "long", "push_in")
        show = "one"
        if any(act["do"] == "hug" for act in acts):  # a cheek that lies on a shoulder is seen from the side
            words = ("face", "side", *words[2:])
        elif len(lost) > 1 and any(ACTIONS[act["do"]]["kind"] == "together" for act in acts):  # they touch each other, so both faces belong into one picture
            show, words = "all", ("half", "side", "level", "long", "push_in")
        elif any(act["who"] == who and act["do"] in HIDDEN for act in acts):
            words = ("half", *words[1:])
        view = {"on": who, "show": show, **dict(zip(("size", "side", "height", "lens", "move"), words)), "tilt": "none", "from_act": last + 1, "on_hit": False, "felt": True}
        if place == len(score) - 1 and len(views) > 1 and views[-1]["size"] == "far":  # the film ends as the director wants it to end
            views.insert(len(views) - 1, {**view, "from_act": max(1, last)})
        elif len(views) > 1 and not any(map(lively, acts)) and shot.get("tension") != "peak":
            views[-1] = view  # a calm shot has two pictures at most
        else:
            views.append(view)
    return score


def thrill(score):
    """A model likes to film the shot at the goal in one picture. It is seen as a whole, and once more from near when the foot meets the ball."""
    for shot in score:
        number = next((number for number, act in enumerate(shot["acts"], 1) if act["do"] in BALLS), None)
        if number and len(shot["views"]) == 1:
            view, who = shot["views"][0], shot["acts"][number - 1]["who"]
            shot["views"] = [{**view, "on": who, "show": "one", "size": "whole", "side": view["side"] if view["side"] in ("side", "quarter") else "side"},
                             {"on": who, "show": "object" if shot["acts"][number - 1]["do"] == "bat" else "foot", "size": "detail", "side": "side", "height": "low", "lens": "wide", "tilt": "strong", "move": "still", "from_act": number, "on_hit": True}]
    return score
