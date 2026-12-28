"""The arc of a film: calm, build-up, one or two big moments, release.

The director writes with one word how much is at stake in each shot. A model likes to make everything big, and then nothing is. Here its words
become one wave, and every shot is filmed as its place in this wave needs it: what is quiet stays quiet, and the strongest pictures, the
strongest effects, the held breath and the slow motion are kept for the big moment. No model is asked in here.
"""

from ..shared import motion
from ..shared.motion import ACTIONS
from ..shared.tension import LEVELS
from ..shared.view import PARTS
from .cutting import AT_THE_LEGS, BALLS, FORCEFUL, WILD, _big, lively, weights

BY_HAND = ("pat", "hold_hands", "give", "help_up")  # the hand that touches somebody says it all
FEW = 6  # shots: a shorter film has one big moment and not two
NEARLY = .7  # if the director has named no big moment: how much smaller a second one may be than the first
SPARE = 5  # pictures that a big moment may have at most
# How much an action moves an audience. A word of its own counts more than its kind.
KINDS = {"attack": 3.2, "air": 3.2, "together": 2.3, "defence": 2.0, "reaction": 1.6, "object": 1.2, "whole": 1.2, "acting": 1.0, "posture": .9, "travel": .8}
WORDS = {"final_blow": 5.0, "overhead_kick": 4.8, "kick_ball": 3.4, "bat": 3.2, "jump_catch": 4.0, "lose": 2.2, "hug": 3.4, "power_up": 3.0, "shout": 2.8, "cry": 2.7, "celebrate": 2.2, "run": 2.2, "sink_down": 2.0, "gasp": 2.0, "stay": .3, "look": .6}
LYING = ("lie_back", "lie_front", "curl")


def force(act, answers=()):
    """How strong one action is. answers: what the other one does at the same moment: whoever ducks takes the force out of a blow."""
    word, much = ACTIONS[act["do"]], WORDS.get(act["do"]) or KINDS[ACTIONS[act["do"]]["kind"]]
    if word["kind"] == "attack":
        much += motion.ends(word["reaction"], "stand") in LYING
        much -= 1.2 * any(ACTIONS[one["do"]].get("safe") for one in answers)
    if act.get("manner") in FORCEFUL:
        much += 1.4 if act["do"] in WILD else .4
    return much


def strongest(shot):
    """(number, action) of what counts most in a shot. Of two that are equal it is the later one."""
    acts = shot["acts"]
    answers = lambda n: [one for one in acts[n + 1:n + 3] if one["who"] != acts[n]["who"] and one["when"] == "with"]
    n = max(range(len(acts)), key=lambda n: (round(force(acts[n], answers(n)), 2), n))
    return n + 1, acts[n]


def weigh(shot):
    """How big a whole shot is."""
    number, act = strongest(shot)
    answers = [one for one in shot["acts"][number:number + 2] if one["who"] != act["who"] and one["when"] == "with"]
    return force(act, answers) + shot.get("strength", .7) + .6 * ("impact_frame" in shot["effects"]) + .3 * bool({"shake_strong", "shock_ring", "energy_glow"} & set(shot["effects"]))


def settle(score):
    """Gives every shot its word. Those of the director count, as far as they make a wave: one or two big moments, something that comes before each of
    them, and something that is left after the last one."""
    many = len(score)
    asked = [shot.get("tension") if shot.get("tension") in LEVELS else None for shot in score]
    size = [weigh(shot) + .8 * n / max(1, many - 1) for n, shot in enumerate(score)]  # of two equal moments the later one is the big one
    peaks, apart = [n for n, word in enumerate(asked) if word == "peak"], []
    if not peaks:
        most = max(size[many > 2:])
        peaks = [n for n in range(many > 2, many) if size[n] >= most - NEARLY]
    for n in sorted(peaks, key=lambda n: -size[n]):  # two big moments in a row are one, and the stronger one is the top of it
        if all(abs(n - one) > 1 for one in apart) and len(apart) < (1 if many < FEW else 2):
            apart.append(n)
    peaks = sorted(apart)
    begins = next((n for n, shot in enumerate(score) if any(map(_big, shot["acts"]))), many // 3)  # without a word: it rises when somebody does something big
    out, rises = [], False
    for n, word in enumerate(asked):
        after, coming = [one for one in peaks if one < n], next((one for one in peaks if one > n), None)
        if n in peaks:
            word, rises = "peak", False
        elif coming is None:  # the film may rise once more before it ends, but nothing is calm any more as it was before
            word = "rising" if word == "rising" and n < many - 1 else "release"
        elif n == coming - 1 and n:
            word = "rising"  # nothing big comes out of nowhere
        elif after:
            word = "release" if n == after[-1] + 1 and word != "rising" else "rising"
        else:
            word = "rising" if rises or (word == "rising" or word in (None, "peak") and n >= max(1, begins)) else "calm"
        rises = rises or word == "rising"
        out.append(word)
    return out


# --- how a shot is filmed at its place in the wave ---

SOFTER = {"lens": {"extreme": "wide"}, "tilt": {"strong": "slight"}, "move": {}}
QUIETER = {"lens": {"extreme": "wide"}, "tilt": {"strong": "none", "slight": "none"}, "move": {"whip": "push_in", "crash_in": "push_in", "hand_held": "drift"}}
LOUD = ("impact_frame", "shake_strong")


def _view(on, show="one", size="whole", side="quarter", height="level", lens="normal", tilt="none", move="still", from_act=1, on_hit=False, **more):
    return dict(on=on, show=show, size=size, side=side, height=height, lens=lens, tilt=tilt, move=move, from_act=from_act, on_hit=on_hit, **more)


def _softer(view, words):
    return {**view, **{key: change.get(view[key], view[key]) for key, change in words.items()}}


def _others(shot, who):
    """Who else is there, whoever takes part in the action first."""
    acting = [act["who"] for act in shot["acts"] if act["who"] != who]
    return list(dict.fromkeys([*acting, *(one for one in shot["visible"] if one != who)]))


def _high(act):
    """A blow that can come at the audience. Nobody sees his own legs being kicked away."""
    return ACTIONS[act["do"]]["kind"] == "attack" and act["do"] not in AT_THE_LEGS and act.get("at") != "legs"


def _daring(act, number):
    """The strongest picture of an action: the film cuts to it right before the moment that counts."""
    who, kind = act["who"], ACTIONS[act["do"]]["kind"]
    if _high(act):
        return _view(who, size="half", side="partner", height="low", lens="extreme", tilt="strong", from_act=number, on_hit=True)
    if kind == "attack":  # the foot, and whose it is: a boot alone is only a boot
        return _view(who, "foot", "half", "side", "ground", "wide", "slight", from_act=number, on_hit=True)
    if act["do"] in BALLS:
        return _view(who, "object" if act["do"] == "bat" else "foot", "detail", "side", "low", "wide", "strong", from_act=number, on_hit=True)
    return _view(who, side="quarter" if act["do"] in ("jump", "spring_up") else "side", height="ground", lens="extreme", tilt="strong", from_act=number, on_hit=True)  # from below, so that somebody hangs in front of the sky


def _breath(shot, act, before):
    """What the audience looks at while everybody holds the breath: the eyes, or the hand at the weapon or the foot if the picture before was a face already."""
    seen = before["views"][-1] if before and before["views"] else None
    near = seen and seen["on"] == act["who"] and seen["show"] not in PARTS and (seen["show"] == "eyes" or seen["size"] in ("face", "detail"))
    if act["do"] in WILD or near and ACTIONS[act["do"]].get("armed"):
        return _view(act["who"], "hand", "detail", height="low", tilt="slight", move="push_in")
    if near:
        return _view(act["who"], "foot", "detail", "side", "ground", "wide", move="push_in")
    return _view(act["who"], "eyes", "detail", "front", lens="long", move="push_in")


def _climax(shot, before):
    """A big moment with a big action: a held breath, the action from head to foot, the moment that counts from a daring place, and what it has done."""
    number, act = strongest(shot)
    views, who, others = [dict(view) for view in shot["views"]], act["who"], _others(shot, act["who"])
    whole = next((view for view in views if view["size"] in ("whole", "far") and view["show"] in ("all", "one", "partner") and view["side"] != "partner" and not view["on_hit"] and view["from_act"] <= number), None)
    fights = ACTIONS[act["do"]]["kind"] == "attack" and others
    whole = whole or _view(who, "all" if fights else "one", side="side", height="low", lens="wide", tilt="slight", move="follow")
    hit = next((view for view in views if view["on_hit"] and view["from_act"] <= number + 1), None) or _daring(act, number)
    if others and (_high(act) and hit["side"] != "partner" or not _high(act) and fights and hit["size"] == "detail") or not fights and act["do"] not in BALLS:
        hit = _daring(act, number)
    after = next((view for view in reversed(views) if view["from_act"] > number and view not in (whole, hit) and not view["on_hit"]), None)
    opens = views[0] if views[0]["size"] in ("face", "detail") and views[0]["show"] not in ("foot", "object") and len(views) > 1 and views[1]["from_act"] <= 1 else _breath(shot, act, before)
    chosen = [{**opens, "from_act": 1, "on_hit": False}, {**whole, "size": "whole", "from_act": 1, "move": whole["move"] if whole["move"] != "still" else "follow"}, {**hit, "from_act": number, "on_hit": True, "move": "still"}, *([after] if after else [])]  # a flash needs no camera that moves
    more = [view for view in views if view["from_act"] < number and all(view is not one for one in (whole, hit, after)) and view["from_act"] > 1 and not view["on_hit"]]
    return sorted([*chosen, *more[: SPARE - len(chosen)]], key=lambda view: view["from_act"])


def _embrace(shot):
    """A big moment in which nobody fights or falls: time stands still. First everybody, then the hand that touches, then for a long time a face."""
    number, act = strongest(shot)
    views, others = [dict(view) for view in shot["views"]], _others(shot, act["who"])
    hands = next((n for n in range(len(shot["acts"]), 0, -1) if shot["acts"][n - 1]["do"] in BY_HAND), None)
    touches = ACTIONS[act["do"]]["kind"] == "together" and others
    first = views[0]
    if touches and (first["show"] not in ("all", "one", "partner") or first["size"] in ("face", "detail", "far")):
        first = _view(act["who"], "all", "whole", "side", "level", "normal", move="push_in")
    out = [{**first, "from_act": 1, "on_hit": False, **({"show": "all"} if touches else {})}]
    weight = weights(shot)
    most = max(weight, key=weight.get) if weight and max(weight.values()) > 1 else None  # who feels most
    feels = next((view["on"] for view in reversed(views[1:]) if view["show"] == "one" and view["size"] in ("half", "face")), most or (others[0] if touches else act["who"]))  # whom the director wants to see
    if touches and hands:
        gives = shot["acts"][hands - 1]["who"]
        feels, number = _others(shot, gives)[0], hands  # whoever is touched
        out.append(_view(gives, "hand", "detail", move="push_in", from_act=hands, touch=.15))
    out.append(_view(feels, size="face", side="side" if act["do"] == "hug" else "quarter", lens="long", move="crash_in" if act["do"] in ("shout", "gasp") else "push_in", from_act=number, touch=None if not touches else 1.5 if hands else .35))
    return out


def draw_out(shot):
    """The strongest action of a big moment is seen in slow motion. In any other shot only what the scene itself wants to be slow."""
    act = strongest(shot)[1]
    for one in shot["acts"]:
        one["slow"] = (one is act and shot.get("tension") == "peak" and lively(act) or bool(one.get("slow"))) and motion.drawn_out(one["do"]) is not None


def shape(score):
    """Films every shot as its place in the arc needs it. Changes the shots of the director and returns them."""
    for shot, word in zip(score, settle(score)):
        shot["tension"] = word
        draw_out(shot)
    for tone in {(shot.get("light") or {}).get("tone", "none") for shot in score} - {"none"}:  # a colour of the whole film is no mood. Without it the big moment stands out
        toned = [shot for shot in score if (shot.get("light") or {}).get("tone") == tone]
        for shot in toned if len(toned) > len(score) / 2 else ():
            if shot["tension"] != "peak":
                shot["light"] = {**shot["light"], "tone": "none"}
    top = [shot for shot in score if shot["tension"] == "peak"]
    hits = [shot for shot in score if any(ACTIONS[act["do"]]["kind"] == "attack" or act["do"] in BALLS for act in shot["acts"])]
    loud = [shot for shot in hits if shot in top] or sorted(hits, key=weigh)[-1:]  # where the picture may turn black and white and the camera shake
    aimed = next((shot for shot in reversed(top) if _high(strongest(shot)[1])), None) or max((shot for shot in hits if any(map(_high, shot["acts"]))), key=weigh, default=None)  # one blow of the film comes at the audience
    for before, shot in zip([None, *score], score):
        word, big = shot["tension"], any(map(_big, shot["acts"]))
        if not any(shot is one for one in loud):
            shot["effects"] = [{"shake_strong": "shake_light"}.get(name, name) for name in shot["effects"] if name != "impact_frame" and (name not in LOUD or word == "rising")]
        if word == "peak":
            shot["views"] = _climax(shot, before) if lively(strongest(shot)[1]) else _embrace(shot)
        else:
            shot["views"] = [_softer(view, SOFTER if big or word == "rising" else QUIETER) for view in shot["views"]]
        if shot is aimed and word != "peak":
            number = next(n for n, act in enumerate(shot["acts"], 1) if _high(act))
            there = next((n for n, view in enumerate(shot["views"]) if view["on_hit"] and view["show"] not in ("hand", "foot", "object")), None)
            if there:
                shot["views"][there] = _daring(shot["acts"][number - 1], number)
            elif len(shot["views"]) < 4:
                shot["views"].insert(next((n for n, view in enumerate(shot["views"]) if view["from_act"] > number), len(shot["views"])), _daring(shot["acts"][number - 1], number))
    return score
