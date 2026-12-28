"""The camera in words, and the cuts from one piece of action to several pictures. Nothing is drawn and nothing is spent here."""

import copy

import pytest

from aniforge.app.store import Store
from aniforge.sarvam import cutting
from aniforge.shared import formats, view
from aniforge.shared.job import takes, together

LONG = 6.0
SPANS = {1: (.4, None, 1.6), 2: (1.6, 2.1, 2.9)}  # somebody walks there, and then kicks: the blow lands at 2.1 s
WALK = dict(who="a", do="walk", target="b", n=1, to="partner")
KICK = dict(who="a", do="kick_high", target="b", n=2)


def wish(**words):
    return {"on": "a", "from_act": 1, "on_hit": False, **view.USUAL, **words}


def film(*views, acts=(WALK, KICK), spans=SPANS, seconds=LONG, seen=("a", "b"), **more):
    return cutting.pictures(list(views), list(acts), spans, seconds, list(seen), **more)


# --- the words ---

def test_every_word_can_be_checked_shown_and_read():
    for key, words in view.FIELDS.items():
        assert key in view.TITLES and view.USUAL[key] in words
        for word in words:
            full = {**view.USUAL, key: word}
            assert view.check_view(full) == [] and view.nearest(full) in formats.CATALOGUE["cameras"] and len(view.in_words(full)) > 10
    assert view.check_view({"size": "huge"}) and view.check_view({"zoom": 3}) and view.check_view("low") and view.check_view({"size": ["face"]})
    assert view.in_words({**view.USUAL, "show": "one", "size": "face", "side": "partner", "height": "low"}, "Asha", "Bela") == "Asha, the face, through the eyes of Bela, from below"


def test_words_that_contradict_each_other_are_put_right():
    assert view.tidy({"show": "eyes", "size": "far"})["size"] == "detail"  # eyes are always near
    assert view.tidy({"show": "hand", "size": "whole"})["size"] == "half"  # the hand, and whose it is
    alone = view.tidy({"show": "all", "side": "partner", "move": "whip"}, 1)
    assert (alone["show"], alone["side"], alone["move"]) == ("one", "front", "crash_in")  # there is nobody else
    for people in (1, 2, 3):
        for key, words in view.FIELDS.items():
            for word in view.possible(key, people):
                for other, more in view.FIELDS.items():
                    for before in more:
                        now = view.settle({**view.USUAL, other: before, key: word}, key, people)
                        assert now[key] == word, (people, key, word, other, before)  # what somebody has just chosen counts
                        assert view.tidy(now, people) == now
    assert "partner" not in view.possible("side", 1) and "partner" in view.possible("side", 2)


def test_a_camera_in_words_belongs_to_a_directed_shot():
    shot = {"id": "shot_01", "seconds": 2, "camera": "wide_two", "begins": {"a": "stand"}, "view": dict(view.USUAL)}
    assert formats.check_shots([shot], [], ["a"]) == []
    assert any("needs begins" in problem for problem in formats.check_shots([{key: value for key, value in shot.items() if key != "begins"}], [], ["a"]))
    assert any("not available" in problem for problem in formats.check_shots([{**shot, "view": {"lens": "fisheye"}}], [], ["a"]))


# --- the cuts ---

def test_the_film_cuts_right_before_the_blow_and_shows_a_little_of_it_twice():
    cuts = film(wish(size="far"), wish(from_act=2, on_hit=True, show="one", size="half", side="partner", lens="extreme"), first=True)
    at, again, blow = cuts[1]
    assert at == pytest.approx(2.1 - cutting.SOON, abs=1 / 24) and again == pytest.approx(cutting.AGAIN, abs=1 / 24) and blow["side"] == "partner"
    assert all(abs(at * 24 - round(at * 24)) < 1e-6 for at, _, _ in cuts)  # a cut is between two frames
    wrong = film(wish(size="far"), wish(from_act=2, on="b", on_hit=True, show="one", size="half", side="partner"), first=True)
    assert wrong[1][2]["on"] == "a"  # through the eyes of the one who is hit, so they see whoever strikes
    after, _, whole = cuts[2]  # the blow is a flash. Then everybody sees what it has done to him
    assert whole["size"] == "whole" and whole["on"] == "b" and after - at < .6


def test_eyes_come_before_the_action_and_the_result_after_it():
    assert cutting.around([wish(show="eyes", size="detail"), wish()], 2) == (cutting.BEFORE, 0)
    assert cutting.around([wish(), wish(from_act=3)], 2) == (0, cutting.AFTER)
    assert cutting.around([wish(size="face")], 2) == (0, 0)
    spans = {number: tuple(t and t + cutting.BEFORE for t in span) for number, span in SPANS.items()}
    cuts = film(wish(show="eyes", size="detail"), wish(), spans=spans)
    assert cuts[0][2]["show"] == "eyes" and cutting.LEAST["detail"] - .03 <= cuts[1][0] <= cutting.BEFORE + .4


def test_every_fight_is_seen_from_head_to_foot():
    cuts = film(wish(show="hand", size="detail", from_act=1), wish(show="one", size="face", from_act=2))
    ends = [at for at, _, _ in cuts[1:]] + [LONG]
    seen = sum(max(0, min(end, 2.9) - max(at, 1.6)) for (at, _, one), end in zip(cuts, ends) if one["size"] in ("far", "whole") and one["show"] in ("all", "one"))
    assert seen > .42 * 1.3


def test_until_a_blow_lands_both_are_in_the_picture_from_head_to_foot():
    cuts = film(wish(show="one", size="whole", on="a"), wish(show="one", size="half", from_act=2, on_hit=True))
    assert cuts[0][2]["show"] == "all" and cuts[1][2]["show"] == "one" and cuts[2][2]["show"] == "one"  # half of a fighter at the edge says nothing, but afterwards it may be about one of them
    run = film(wish(show="one", size="whole", on="a"), acts=[dict(who="a", do="run", target=None, n=1)], spans={1: (0, None, 3)}, seconds=3)
    assert run[0][2]["show"] == "one"  # nobody fights here
    towards = film(wish(show="one", size="whole", on="a"), acts=[dict(who="a", do="run", target="b", to="partner", n=1)], spans={1: (0, None, 2)}, seconds=2.4)
    assert towards[0][2]["show"] == "all"  # and she arrives at somebody


def test_the_film_does_not_look_away_while_somebody_does_something():
    """She springs up, cheers, and he claps. The director wanted to see him while she cheered, and nobody saw her cheer."""
    acts = [dict(who="a", do="spring_up", n=1), dict(who="a", do="celebrate", n=2), dict(who="b", do="clap", n=3)]
    spans, views = {1: (.4, 1.0, 1.6), 2: (1.5, None, 3.4), 3: (3.3, None, 5.2)}, (wish(size="far"), wish(show="one", size="whole", side="front"), wish(show="one", size="half", on="b", from_act=2))
    cuts = film(*views, acts=acts, spans=spans, seconds=5.6)
    assert cuts[-1][2]["on"] == "b" and cuts[-1][0] == pytest.approx(3.3 + cutting.STEP, abs=1 / 24)  # he is seen when he begins to clap
    only = film(wish(show="one", size="whole"), wish(show="one", size="face", side="quarter", on="b", from_act=2), acts=acts[:2], spans={1: (.4, 1.0, 1.6), 2: (1.5, None, 3.4)}, seconds=4)
    assert only[-1][2]["on"] == "b" and only[-1][0] >= 1.5 + .5 * 1.9 - 1 / 24  # and if he does nothing, after half of her cheering
    never = film(wish(show="one", size="face", on="b"), acts=[dict(who="a", do="bow", n=1), dict(who="b", do="nod", n=2)], spans={1: (.2, None, 2), 2: (2, None, 3)}, seconds=3)
    assert never[0][2]["show"] == "all" and never[0][2]["size"] == "whole"
    hand = film(wish(show="hand", size="detail", on="b"), acts=[dict(who="a", do="sniff", target="b", n=1)], spans={1: (.2, None, 2)}, seconds=3)
    assert hand[0][2]["show"] == "hand"  # whoever sniffs at a hand is in the picture of the hand


def test_nobody_cheers_far_away_for_long():
    acts, spans = [dict(who="a", do="rise", n=1), dict(who="a", do="celebrate", manner="happy", n=2), dict(who="b", do="clap", n=3)], {1: (0, None, 2.6), 2: (2.8, None, 4.7), 3: (4.6, None, 6.2)}
    cuts = film(wish(size="far", height="high"), wish(show="one", size="half", on="b", from_act=3), acts=acts, spans=spans, seconds=6.6)
    assert [(one["size"], one["on"]) for _, _, one in cuts] == [("far", "a"), ("whole", "a"), ("half", "b")] and cuts[1][2]["height"] == "low" and cuts[1][0] == pytest.approx(2.88, abs=1 / 24)
    assert len(film(wish(size="far"), acts=acts[:1], spans={1: (0, None, 2.6)}, seconds=6)) == 1  # nothing new begins
    assert len(film(wish(size="far"), acts=acts, spans=spans, seconds=6.6, line="a", speaks=.2)) == 1  # and nothing cuts into a voice


def test_a_bow_that_only_a_far_picture_shows_comes_nearer():
    acts, spans = [dict(who="a", do="bow", n=1), dict(who="b", do="bow", n=2)], {1: (.2, None, 2.2), 2: (2.2, None, 4.2)}
    him, her = wish(size="far"), wish(show="one", size="half", on="b", from_act=2)
    assert [one["size"] for *_, one in film(him, her, acts=acts, spans=spans, seconds=5)][0] == "whole"
    assert film(him, her, acts=[{**acts[0], "do": "nod"}, acts[1]], spans=spans, seconds=5)[0][2]["size"] == "far"  # a nod is no reason, and a nearer picture shows her bow
    assert film(him, her, acts=acts, spans=spans, seconds=5, first=True)[0][2]["size"] == "far"  # the first picture of a film shows the place


def test_after_a_fall_the_film_goes_nearer_and_not_to_the_same_picture():
    fall = [dict(who="a", do="overhead_kick", n=1)]
    cuts = film(wish(show="one", size="whole", side="quarter", height="ground"), wish(show="one", size="whole", side="side", from_act=2), acts=fall, spans={1: (.1, .8, 1.9)}, seconds=3, over=1.9)
    assert [one["size"] for _, _, one in cuts] == ["whole", "half"]


def test_no_picture_is_too_short_to_be_read_and_none_looks_like_the_one_before():
    many = [wish(from_act=1), wish(from_act=1), wish(from_act=2), wish(from_act=2, on_hit=True)]
    cuts = film(*many)
    lasts = [b[0] - a[0] for a, b in zip(cuts, [*cuts[1:], (LONG, 0, None)])]
    assert all(long >= cutting.LEAST[one["size"]] - .06 for long, (_, _, one) in zip(lasts[:-1], cuts))
    for (_, _, one), (_, _, two) in zip(cuts, cuts[1:]):
        assert any(one[key] != two[key] for key in ("size", "show", "on")) or one["side"] != two["side"] and one["height"] != two["height"]


def test_calm_scenes_stay_calm_and_whoever_speaks_is_seen():
    acts, spans = [dict(who="a", do="nod", target=None, n=1), dict(who="a", do="sigh", target=None, n=2)], {1: (.2, None, 1.0), 2: (1.2, None, 2.4)}
    calm = film(wish(show="one", size="half"), wish(show="one", size="face", from_act=2), acts=acts, spans=spans, seconds=3)
    assert len(calm) == 1  # a cut after a second would only disturb
    said = film(wish(show="one", size="half", on="a"), wish(show="eyes", size="detail", from_act=2, on="a"), acts=acts, spans={**spans, 2: (2.2, None, 3)}, line="b", speaks=.2)
    assert len(said) == 1 and said[-1][2]["on"] == "b" and said[-1][2]["show"] == "one" and said[-1][2]["side"] != "behind"


def test_a_film_begins_with_the_place():
    views = wish(show="eyes", size="detail"), wish(from_act=2)
    acts = dict(who="a", do="nod", target=None, n=1), KICK
    assert film(*views, acts=acts, first=True)[0][2]["size"] == "far" and film(*views, acts=acts)[0][2]["show"] == "eyes"


def test_the_shot_at_the_goal_gets_a_second_picture_and_nothing_else_does():
    goal = [{"acts": [dict(who="a", do="kick_ball")], "views": [wish(size="far", side="front")]}, {"acts": [KICK], "views": [wish()]}, {"acts": [dict(who="a", do="nod")], "views": [wish()]}]
    made = cutting.thrill(copy.deepcopy(goal))
    assert [(one["show"], one["size"], one["side"]) for one in made[0]["views"]] == [("one", "whole", "side"), ("foot", "detail", "side")] and made[0]["views"][1]["on_hit"]
    assert made[1:] == goal[1:] and cutting.thrill(copy.deepcopy(made)) == made


# --- changing pictures of one action in the app ---

def project():
    who = {"id": "a", "name": "Asha", "language": "en-IN"}
    act = lambda move, start: {"who": "a", "move": move, "start": start, "target": None, "how": {}}
    picture = lambda name, seconds, acts, **more: {"id": name, "camera": "fixed", "seconds": seconds, "actions": acts, "begins": {"a": "stand"}, "view": dict(view.USUAL), "marks": {"a": {"x": 0, "y": 0, "yaw": 0}}, **more}
    return {**formats.new_project(), "characters": [who], "lines": [{"id": "line_01", "who": "a", "direction": "neutral", "sound": None, "text": "Now.", "meaning": "Now."}], "shots": [
        picture("one", 1.0, [act("jump", .25)]), picture("two", 1.5, [act("wave", .5)], goes_on=.125), picture("three", 3.0, [act("nod", 0)], goes_on=0, line="line_01", line_start=.5), picture("four", 2.0, [])]}


def played(store):
    """(everything that happens in the first action, when the line is spoken, its length in frames)"""
    shots = [formats.full_shot(one) for one in store.project["shots"]]
    found = takes(shots)
    frames, _, acts, _ = found[shots[0]["id"]]
    last = next(one for one in shots if one["line"])
    return [(a["move"], round(a["start"], 2)) for a in acts], round(found[last["id"]][1] / 24 + last["line_start"], 2), frames


def test_a_new_length_only_moves_the_cut_while_the_action_goes_on(tmp_path):
    store = Store(home=tmp_path)
    store.apply(project())
    before = played(store)
    assert before[0] == [("jump", .25), ("wave", 1.38), ("nod", 2.38)] and together(store.project["shots"], "two") == ["one", "two", "three"]
    for name, seconds in (("one", 1.75), ("one", .5), ("two", .5), ("two", 2.5), ("one", 8.0), ("two", 4.0)):
        assert store.change_shot(name, seconds=seconds)
        assert played(store) == before, (name, seconds)  # everything still happens at its moment
        assert formats.check_project(store.project) == [] and sum(one["seconds"] for one in store.project["shots"]) == pytest.approx(7.5)
        assert all(action["start"] < one["seconds"] for one in store.project["shots"] for action in one["actions"])
        store.undo()
    assert store.change_shot("three", seconds=4.0) and sum(one["seconds"] for one in store.project["shots"]) == pytest.approx(8.5)  # nothing goes on after it


def test_a_chosen_sound_keeps_its_moment_when_a_cut_moves_or_a_picture_is_deleted(tmp_path):
    store, film_ = Store(home=tmp_path), project()
    film_["shots"][0]["sfx"] = {"cues": [{"sound": "chime", "frame": 20}]}
    film_["shots"][1]["sfx"] = {"cues": [{"sound": "step", "frame": 4}]}
    store.apply(film_)

    def heard():
        out, first = [], 0
        for one in store.project["shots"]:
            out += [(cue["sound"], first + cue["frame"]) for cue in one.get("sfx", {}).get("cues", [])]
            first += formats.shot_frames(one)
        return sorted(out)

    before = heard()
    assert before == [("chime", 20), ("step", 28)]
    for name, seconds in (("one", .5), ("one", 1.75), ("two", .5), ("two", 2.5)):
        assert store.change_shot(name, seconds=seconds) and heard() == before and formats.check_project(store.project) == [], (name, seconds)
        store.undo()
    assert store.delete_shot("one") and heard() == [("chime", 20), ("step", 25)] and formats.check_project(store.project) == []  # the second picture began 3 frames before the cut


def test_a_picture_that_shows_a_blow_once_more_can_lose_the_one_before_it(tmp_path):
    store, film_ = Store(home=tmp_path), project()
    film_["shots"][1]["seconds"], film_["shots"][2]["goes_on"], film_["shots"][2]["seconds"] = .75, .875, 3.875  # the third picture begins before the second one
    film_["shots"][2]["actions"][0]["start"], film_["shots"][2]["line_start"] = .875, 1.375
    store.apply(film_)
    before = played(store)
    for gone in ("one", "two"):
        assert store.delete_shot(gone) and formats.check_project(store.project) == []
        after = played(store)
        assert after == before if gone == "two" else [move for move, _ in after[0]] == [move for move, _ in before[0]]
        store.undo()


def test_a_deleted_picture_leaves_its_action_to_the_next_one(tmp_path):
    store = Store(home=tmp_path)
    store.apply(project())
    before = played(store)
    for gone, left in (("one", ["two", "three"]), ("two", ["one", "three"])):
        assert store.delete_shot(gone) and played(store) == before and together(store.project["shots"], left[0]) == left and formats.check_project(store.project) == []
        store.undo()
    store.delete_shot("three")
    assert store.project["lines"] == [] and [one["id"] for one in store.project["shots"]] == ["one", "two", "four"] and formats.check_project(store.project) == []
    store.undo()
    assert store.delete_shot("four") and played(store) == before


def test_the_blind_viewer_sees_every_picture_of_an_action():
    from aniforge.lab.viewer import chosen
    assert len(chosen([list(range(53))])) == 9 and chosen([list(range(9))]) == list(range(9))
    fight = [[(part, n) for n in range(long)] for part, long in enumerate((13, 35, 14, 18))]
    found = chosen(fight)
    assert len(found) == 12 and found == sorted(found) and all(sum(part == n for part, _ in found) >= 2 for n in range(4)) and found[0] == (0, 0) and found[-1] == (3, 17)
