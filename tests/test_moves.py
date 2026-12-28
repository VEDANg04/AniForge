"""The moves are plain Python, so most of what they promise can be checked without Blender."""

import math
import sys
from pathlib import Path

import pytest

from aniforge.shared.formats import CATALOGUE

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aniforge" / "blender"))
from footing import apart, drag, plant  # noqa: E402
import acting  # noqa: E402, F401
import motion  # noqa: E402
from moves import ATTACKS, BODIES, LIBRARY, MANNERS, MOVES, POSTURES, REST, Part, exposure_frame, freeze, go, look_up, play, sample, speak, speed  # noqa: E402


@pytest.mark.parametrize("cue", ["catch", "pin", "turn", "rest", "cross"])
def test_exposure_never_reverses_or_skips_the_last_pose(cue):
    for count in range(1, 100):
        track = [exposure_frame(i, count, cue) for i in range(count)]
        assert track == sorted(track) and track[0] == 0 and track[-1] == count-1
        assert all(0 <= frame <= i for i, frame in enumerate(track))


def test_exposure_holds_contact_and_draws_fast_turns_on_ones():
    assert [exposure_frame(n, 30, "catch") for n in range(12, 17)] == [12, 13, 14, 14, 16]
    assert [exposure_frame(n, 30, "turn") for n in range(6)] == [0, 0, 0, 3, 4, 5]


def test_every_move_and_direction_of_the_catalogue_exists():
    assert set(MOVES) == set(CATALOGUE["moves"])
    assert set(ATTACKS) == {name for name, move in CATALOGUE["moves"].items() if move["kind"] == "attack"}
    assert {direction["body"] for direction in CATALOGUE["directions"].values()} <= set(BODIES)


@pytest.mark.parametrize("name", MOVES)
def test_a_move_always_gives_a_whole_pose(name):
    for step in range(60):
        assert set(sample(name, step / 20)) == set(REST)
    assert set(speak(sample(name, .3), "lean_in", 1.0, 1.0)) == set(REST)


@pytest.mark.parametrize("manner", MANNERS)
@pytest.mark.parametrize("name", ["walk", "run"])
def test_feet_do_not_slide(name, manner):
    leg, step, seen = .9, 1 / 240, 0
    for n in range(int(MOVES[name]["seconds"] / 2 / step) - 1):
        a, b = sample(name, n * step, manner), sample(name, (n + 1) * step, manner)
        if a["lf"][2] == b["lf"][2] == 0:  # the left foot is on the ground
            seen += 1
            assert (b["lf"][1] - a["lf"][1]) * leg / step == pytest.approx(-speed(name, leg, manner), rel=1e-6)
    assert seen > 30


def test_every_temperament_stands_differently_but_strikes_the_same():
    from aniforge.shared.design import CHOICES
    looks = [tuple(sample("idle", t, manner)["lh"] for t in (0, 1)) for manner in CHOICES["manner"]]
    assert len(set(looks)) == len(CHOICES["manner"])  # sad and scared are moods of one action, nobody is like that all the time
    for manner in MANNERS:
        for name in MOVES:
            for step in range(40):
                assert set(sample(name, step / 16, manner)) == set(REST)
        for name in ATTACKS:
            contact = MOVES[name]["contact"]
            assert sample(name, contact, manner) == sample(name, contact)
        rounds = MANNERS[manner].get("idle", MOVES["idle"])["seconds"]
        assert sample("idle", 0, manner)["lh"] == pytest.approx(sample("idle", rounds - 1e-9, manner)["lh"], abs=1e-6)


def test_a_blow_starts_in_the_hips_and_lands_at_full_speed():
    for name in ATTACKS:
        move, step = MOVES[name], .01
        limb, contact = move["limb"], move["contact"]
        way = [sum((x - y) ** 2 for x, y in zip(sample(name, contact - n * step)[limb], sample(name, contact - (n + 1) * step)[limb])) ** .5 for n in range(12)]
        assert way[0] > .5 * max(way), name  # not braking before it lands
        assert sample(name, contact)[limb] == pytest.approx(dict(move["keys"])[contact][limb])
        assert sample(name, contact - .02)["hip_yaw"] == pytest.approx(dict(move["keys"])[contact]["hip_yaw"], abs=12), name  # the hips are there first


def test_a_hit_stops_time_and_then_time_goes_on():
    stops = [(1.0, .1), (2.0, .2)]
    assert [round(freeze(t, stops), 6) for t in (.5, 1.0, 1.05, 1.1, 1.5, 2.1, 2.2, 2.3, 3.0)] == [.5, 1.0, 1.0, 1.0, 1.4, 2.0, 2.0, 2.0, 2.7]


def test_walking_in_ends_at_the_place_and_nothing_jumps():
    part = Part("guard", .9, 4.0)
    part.add("run", 0)
    part.add("punch_jab", 1.2)
    part.add("hit_heavy", 2.4)
    part.settle()
    assert part.at(0)["fwd"] < -2 and part.at(1.2)["fwd"] == pytest.approx(0, abs=1e-6)
    places = [part.at(n / 24)["fwd"] for n in range(96)]
    assert max(abs(a - b) for a, b in zip(places, places[1:])) < .2


def test_hits_freeze_for_two_to_four_frames():
    assert all(MOVES[name]["stop"] in (2, 4) and MOVES[name]["contact"] < MOVES[name]["seconds"] for name in ATTACKS)


def test_gestures_have_distinct_poses_and_return_to_rest():
    poses = []
    for name, move in MOVES.items():
        if not move.get("gesture"):
            continue
        assert move["seconds"] == CATALOGUE["moves"][name]["seconds"]
        assert sample(name, 0) == REST
        for key, value in sample(name, move["seconds"]).items():
            assert value == pytest.approx(REST[key])
        pose = sample(name, .8)
        assert pose != REST and pose not in poses
        poses.append(pose)
    assert len(poses) == 8


def test_one_move_flows_into_the_next_without_a_jolt():
    """The speed of every part changes gradually, also where a new move starts in the middle of another one."""
    part, step = Part("idle", .9, 6.0, phase=.3), 1 / 120
    for name, start in (("walk", 0), ("bow", 1.3), ("wave", 2.6), ("run", 3.4), ("jump", 4.3)):
        part.add(name, start)
    part.settle()
    poses = [part.at(n * step) for n in range(round(6 / step))]
    for name, most in (("lean", 4), ("nod", 4), ("twist", 4), ("fwd", .02)):  # largest change of speed from one step to the next
        ways = [b[name] - a[name] for a, b in zip(poses, poses[1:])]
        assert max(abs(b - a) for a, b in zip(ways, ways[1:])) < most, name
    for hand in ("lh", "rh"):
        assert max(max(abs(x - y) for x, y in zip(a[hand], b[hand])) for a, b in zip(poses, poses[1:])) < .22  # the arms of a jump are the fastest


def test_nobody_is_ever_quite_still_and_two_people_do_not_breathe_as_one():
    one, two = (Part("idle", .9, 4.0, phase=phase) for phase in (.1, .47))
    for part in (one, two):
        poses = [part.alive(part.at(n / 24), n / 24) for n in range(96)]
        assert all(a != b for a, b in zip(poses, poses[1:]))
    assert one.alive(one.at(1), 1)["lean"] != two.alive(two.at(1), 1)["lean"]
    machine = Part("idle", .9, 4.0, manner="mechanical")
    assert machine.alive(machine.at(.8), .8) == machine.at(.8)


def test_a_blow_without_resistance_swings_on_and_a_hit_stops():
    def path(missed):
        part = Part("guard", .9, 3.0)
        part.add("punch_cross", .5)
        part.acts[0]["missed"] = missed
        return [part.at(.8 + n / 100)["hip_yaw"] for n in range(6)]
    hit, swung = path(False), path(True)
    assert hit[0] == pytest.approx(swung[0]) and swung[5] - hit[5] > 1


def test_a_body_in_the_air_falls_as_things_fall():
    for name in ("jump", "thrown_back"):
        begin, end, *_ = flight = MOVES[name]["flight"]
        step = (end - begin) / 20
        heights = [sample(name, begin + n * step)["up"] for n in range(1, 20)]
        pulls = [a - 2 * b + c for a, b, c in zip(heights, heights[1:], heights[2:])]
        assert max(pulls) < 0 and max(pulls) - min(pulls) < 1e-6, name
        assert max(heights) == pytest.approx(flight[2] + flight[4], abs=.02)


@pytest.mark.parametrize("acts", [[("punch_heavy", .3)], [("dodge", .2), ("kick_high", 1.0)], [("walk", 0), ("bow", 1.2)], [("jump", .4)], [("hit_heavy", .5)], []])
def test_a_foot_stands_or_steps_but_never_slides(acts):
    leg, times = .9, [n / 24 for n in range(72)]
    part = Part("guard" if acts and acts[0][0] in ("punch_heavy", "dodge", "hit_heavy") or not acts else "idle", leg, 3.0, phase=.2)
    for name, start in acts:
        part.add(name, start, lunge=.5 if name in ATTACKS else 0)
    part.settle()
    poses = [part.at(t) for t in times]
    plant(poses, times, leg)
    slid, stood = 0, 0
    for foot, sign in (("lf", 1), ("rf", -1)):
        spots = [(p["side"] + sign * p[foot][0] * leg, p["fwd"] + p[foot][1] * leg) for p in poses]
        for a, b, one, two in zip(spots, spots[1:], poses, poses[1:]):
            if max(one[foot][2], two[foot][2], one["up"], two["up"]) < .005 and abs(one["turn"]) + abs(two["turn"]) == 0:
                stood += 1
                slid = max(slid, math.dist(a, b))
    assert stood > 40 and slid < .012


def test_loose_parts_arrive_late_but_a_blow_stays_exact():
    times = [n / 24 for n in range(48)]
    poses = [pose_of(fwd=0 if t < .5 else min(1, (t - .5) * 3)) for t in times]
    before = [dict(p) for p in poses]
    drag(poses, times, .9, blows=[times[20]])
    assert poses[20]["nod"] == before[20]["nod"] and poses[20]["lh"] == before[20]["lh"]
    assert min(p["nod"] - q["nod"] for p, q in zip(poses, before)) < -1  # the head stays behind when the body starts
    assert abs(poses[-1]["nod"] - before[-1]["nod"]) < .5


def test_two_people_never_stand_in_the_same_place():
    one, two = ([pose_of(fwd=.75 * math.sin(math.pi * n / 40)) for n in range(41)] for _ in range(2))
    times = [min(n, 20) / 24 + max(0, n - 24) / 24 for n in range(41)]  # time stands still for 4 frames
    far = lambda: [1.7 - a["fwd"] - b["fwd"] for a, b in zip(one, two)]
    assert min(far()) < .3

    def give_way(blows=()):
        for a, b, much in zip(one, two, apart(one, two, times, far(), .54, blows)):
            a["fwd"], b["fwd"] = a["fwd"] - much / 2, b["fwd"] - much / 2
    give_way()
    assert min(far()) > .53 and one[0]["fwd"] == pytest.approx(0, abs=.001)
    ways = [b["fwd"] - a["fwd"] for a, b in zip(one, one[1:])]
    assert max(abs(b - a) for a, b in zip(ways, ways[1:])) < .03
    one, two = ([pose_of(fwd=.75) for _ in times] for _ in range(2))
    give_way([times[20]])
    assert [p["fwd"] for p in one[20:25]] == [.75] * 5 and one[5]["fwd"] < .6  # a hit stays as it is, also while it freezes


def pose_of(**changes):
    return {**REST, **changes}


def test_who_lies_stays_down_until_a_move_brings_them_up():
    part = Part("lie_back", .9, 6.0)
    part.add("laugh", .5, {})
    part.add("rise", 3.0, {"seconds": 2.75})
    part.settle()
    down = POSTURES["lie_back"]["pitch"]
    assert part.at(0)["pitch"] == part.at(2.9)["pitch"] == down and part.at(0)["fwd"] == 0  # laughs where the body lies
    assert part.at(3.6)["pitch"] > down and part.at(5.9)["pitch"] == pytest.approx(0, abs=1e-6)
    pitches = [part.at(3 + n / 48)["pitch"] for n in range(140)]
    assert max(abs(b - a) for a, b in zip(pitches, pitches[1:])) < 8  # getting up is no jump


def test_the_next_action_starts_where_the_body_is_and_goes_where_it_looks():
    part = Part("stand", .9, 8.0)
    part.add("walk", 0, {"metres": 2, "seconds": 2}, metres=2.0, seconds=2.0)
    part.add("turn", 2.2, {}, face=180.0)
    part.add("walk", 3.2, {"metres": 1, "seconds": 1.4}, metres=1.0, seconds=1.4)
    part.settle()
    assert part.at(2.1)["fwd"] == pytest.approx(2, abs=.02) and part.at(5.5)["fwd"] == pytest.approx(1, abs=.03)  # there and half of the way back
    assert part.at(3.1)["turn"] == pytest.approx(180, abs=2)
    ways = [part.at(n / 48)["fwd"] for n in range(300)]
    assert max(abs(b - a) for a, b in zip(ways, ways[1:])) < .06


def test_every_word_has_a_movement_with_the_same_timing():
    """The app plans with the seconds of motion.py, the renderer plays the poses of acting.py."""
    assert set(motion.ACTIONS) <= {*LIBRARY, *MOVES} and set(LIBRARY) <= set(motion.ACTIONS)
    assert set(motion.POSTURES) <= set(POSTURES) and set(motion.NEAREST.values()) <= set(motion.ANIMAL) <= set(motion.ACTIONS)
    for name, word in motion.ACTIONS.items():
        for how in ({}, {"manner": "slow"}, {"manner": "hard"}, {"seconds": 2.0}):
            entry = look_up(name, how, "stand", "two" if word.get("armed") else None)
            assert set(play(entry, .3)) == set(REST) if "gait" not in entry else True
            if "contact" in word:
                assert entry["contact"] == pytest.approx(word["contact"] * (1 if entry.get("exact") and how.get("seconds") else motion.pace(name, how)), abs=.011), name
            if name not in motion.SPEED and not word.get("stays") and name not in ("rise", "crawl", "turn"):
                assert entry["seconds"] == pytest.approx(motion.seconds(name, how), abs=.02) or how.get("seconds") and word["kind"] in ("attack", "defence", "reaction"), (name, how)
            hurt = entry.get("reaction") or CATALOGUE["moves"].get(name, {}).get("reaction")  # the catalogue knows what the simple blows do
            assert motion.reaction(name, how) == (hurt if word["kind"] == "attack" else None), (name, how)
        after = look_up(name, {}, "stand").get("ends")
        assert name in MOVES and name not in LIBRARY or {"guard": "guard", "stand": "stand"}.get(motion.ends(name, "stand"), motion.ends(name, "stand")) == after, name


def test_a_hand_that_the_director_places_stays_there_while_somebody_runs():
    entry = look_up("run", {"right_hand": "forward"})
    hands = [go(entry, "run", n / 20, 1)["rh"] for n in range(20)]
    assert len(set(hands)) == 1 and hands[0][1] > .9


def _turns(entry, hand):
    """The most degrees that a hand goes round its shoulder from one frame to the next."""
    ways = [play(entry, n / 24)[hand] for n in range(int(entry["seconds"] * 24) + 1)]
    return max(math.degrees(math.acos(max(-1, min(1, sum(p * q for p, q in zip(a, b)) / math.hypot(*a) / math.hypot(*b))))) for a, b in zip(ways, ways[1:]))


def test_no_hand_goes_through_its_shoulder():
    """Straight from low behind to high in front an arm would fold up and turn over within one frame."""
    for name, word in motion.ACTIONS.items():
        entry = look_up(name, {}, "guard" if word["kind"] in ("attack", "reaction") else "stand", "one" if word.get("armed") else None)
        if entry.get("library") and "gait" not in entry:
            for hand in {"lh", "rh"} - {entry.get("limb")}:  # a punch goes straight
                assert _turns(entry, hand) < 75, (name, hand)  # it was up to 105


def test_the_heels_of_a_runner_never_reach_the_hips():
    for manner in MANNERS:
        entry = look_up("run", {})
        high = max(go(entry, "run", n / 40, 1, manner)[foot][2] for n in range(40) for foot in ("lf", "rf"))
        if manner == "theropod":
            assert .18 < high < .25
        else:
            assert .3 < high < .65, manner


@pytest.mark.parametrize("move", ["walk", "run"])
def test_theropod_shifts_weight_and_keeps_each_stance_foot_still(move):
    part = Part("idle", .73, 3, manner="theropod")
    part.add(move, 0)
    times = [n / 24 for n in range(72)]
    poses = [part.at(t) for t in times]
    plant(poses, times, part.leg)
    for foot, sign in (("lf", 1), ("rf", -1)):
        planted = [p for p in poses if p[foot][2] == 0]
        assert sum(sign * p["hips"][0] for p in planted) > 0
        assert max(abs(p["twist"]) for p in poses) < 5
        for a, b in zip(poses, poses[1:]):
            if a[foot][2] == b[foot][2] == 0:
                assert a["fwd"] + part.leg*a[foot][1] == pytest.approx(b["fwd"] + part.leg*b[foot][1])


def test_getting_up_goes_over_a_knee_or_the_feet_from_every_posture():
    """From the back an edit had once cut this off, and the body rose like a plank."""
    for posture in motion.LOW:
        for how in ({}, {"to": "partner"}):
            entry = look_up("rise", how, posture)
            assert entry["ends"] == "stand" and entry["seconds"] > .9
            if posture in ("lie_back", "curl", "lie_front"):
                bent = [one for _, one in entry["keys"][1:-1] if abs((one["pitch"] + 180) % 360 - 180) < 20 and one["hips"][2] < -.25]
                assert entry["seconds"] > 2 and bent, (posture, how)
