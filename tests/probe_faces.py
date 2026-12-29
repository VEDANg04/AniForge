"""Runs inside the real Blender. Builds five heads and one film, without drawing them:

- every feeling with every sign, every direction of the eyes and every sound can be drawn, with always the same number of points,
- nothing that is drawn leaves the face: eyes and mouth lie on the skin, the chin stays below the mouth, the iris stays between the lids,
- a jaw that drops takes the skin along, and leaves the eyes where they are,
- from the front to the profile an eye and the mouth can be read, and a shadow over the eyes or a drop of sweat is where it belongs,
- two who laugh do not put their heads into each other, and both hands bring to the mouth what both hold,
- a head of a film in which nobody says what people feel is the same as ever,
- in a film the eyes meet what they want to see, and they are never still for the whole time,
- a head that moves a lot stays in a picture that shows only the face, and nobody falls out of a picture that has waited for a kick.

    blender --background --python tests/probe_faces.py -- JOB_DIR
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "aniforge" / "blender"), str(ROOT / "aniforge" / "shared")]
sys.dont_write_bytecode = True

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import detailed  # noqa: E402
import face as words  # noqa: E402
import faces  # noqa: E402
import gaze  # noqa: E402
import look  # noqa: E402
from design import blank  # noqa: E402
from people import MOUTHS  # noqa: E402

problems, drawn, pictures = [], 0, 0


def head(felt, **design):
    look.STYLE["felt"], look.STYLE["placed"] = felt, False
    plan = blank(stance="person", like="human", covering="skin", **design)
    return detailed.Detailed({"id": f"{design['body']} {felt}", "source": {"type": "design", "design": plan}}, bpy.context.scene.collection)


def points_of(thing):
    points = np.empty(len(thing.data.vertices) * 3, np.float32)
    thing.data.vertices.foreach_get("co", points)
    return points.reshape(-1, 3)


def shapes(person, face):
    """{name of a colour: [points]} as they are drawn."""
    out = {}
    for name, points, _ in person._draw(person._told(face)):
        out.setdefault(name, []).append(points)
    return out


def check(person, face, what):
    global drawn
    person.express(face)
    drawn += 1
    points = points_of(person.drawing)
    if not np.isfinite(points).all():
        return problems.append(f"{what}: a point without a place")
    if (np.abs(points[:, 0]) > .095).any() or (points[:, 2] - detailed.CHIN < -.030).any() or (points[:, 2] - detailed.CHIN > .85 * detailed.TALL).any():
        problems.append(f"{what}: something is drawn outside of the face")
    parts = shapes(person, face)
    joke = any(face["signs"][faces.SIGN[name]] > .5 for name in ("dot_eyes", "blank_eyes", "squeezed_eyes"))
    if not joke:
        for iris, white in zip(parts["rim"], parts["white"][0:3:2]):  # between them are the round eyes of a joke, and after them the teeth
            half = len(iris) // 2
            iris = iris[np.tile(iris[:half, 1] - iris[half:, 1] > .0004, 2)]  # where the lids let it be seen
            if len(iris) and (np.abs(iris[:, 0]).max() > np.abs(white[:, 0]).max() + .0015 or iris[:, 1].max() > white[:, 1].max() + .0015 or iris[:, 1].min() < white[:, 1].min() - .0015):
                problems.append(f"{what}: the iris leaves the eye")
    mouth = np.concatenate(parts["mouth"])
    if mouth[:, 1].min() < .006:
        problems.append(f"{what}: the mouth hangs {1000 * mouth[:, 1].min():.0f} mm above the chin")


def every_face():
    people = [head(True, body="woman", outfit="dress", hair="long"), head(True, body="man", outfit="jacket", hair="bald", mane="beard"), head(True, body="girl", outfit="jacket", hair="twin_tails", eyes="narrow"),
              head(True, body="boy", outfit="kurta", hair="spiky", eyes="slit")]
    calm = {"face": "calm", "strength": 1, "mouth": {}, "blink": 0, "look": 0, "up": 0, "gap": 0, "clock": 0}
    signs = [(), *((sign,) for sign in (*words.MORE, *words.COMIC))]
    for place, person in enumerate(people):
        many = len(person.drawing.data.vertices)
        for n, feels in enumerate(words.FEELS):
            for k, more in enumerate(signs):
                if (n + k) % len(people) != place:
                    continue  # one of the four has it
                row = {"feels": feels, "more": list(more)}
                told = {"form": faces.numbers(row), "signs": faces.signs(row)}
                x, z = ((0, 0), (1, .6), (-1, -1), (.5, 1), (-.4, -.5))[(n + k) % 5]
                sound = {} if (n + k) % 3 else {list(MOUTHS)[k % 5]: 1.0}
                check(person, {**calm, **told, "look": x, "up": z, "blink": (0, 0, 1, .5)[k % 4], "mouth": sound, "clock": n + .1 * k}, f"{person.id} {feels} {' '.join(more)}")
                if len(person.clean_face) != many:
                    return problems.append(f"{person.id}: the number of points changes")
        rest, eyes = points_of(person.head_mesh), person.skull[:, 2] > .30 * detailed.TALL
        person.express({**calm, "form": faces.FORMS["shocked"], "signs": np.zeros(len(faces.SIGNS))})
        open_ = points_of(person.head_mesh)
        person.express({**calm, "form": faces.CALM, "signs": np.zeros(len(faces.SIGNS))})
        shut = points_of(person.head_mesh)
        if not .004 < (shut - open_)[:, 2].max() < .02 or np.abs(shut - open_)[eyes].max() > 1e-4 or np.abs(shut - person.skull - (0, 0, detailed.CHIN)).max() > 1e-4 or len(rest) != len(shut):
            problems.append(f"{person.id}: the jaw drops by {1000 * (shut - open_)[:, 2].max():.0f} mm")
        for view in ((.9, -.3), (-.9, -.3), (.5, -.8), (0, -1), (.2, .9)):  # and it can be seen from everywhere
            person.stand(person.moves.sample("idle", 0, person.manner), (0, 0, 0), 0)
            person.express({**calm, "form": faces.FORMS["furious"], "signs": np.zeros(len(faces.SIGNS))})
            if not np.isfinite(person.frame_face(person.head_point() + Vector((*view, .1)))).all():
                problems.append(f"{person.id}: no face from {view}")
        from_all_sides(person, calm)


def from_all_sides(person, calm):
    """From the front to the profile and a little farther an eye and the mouth can be read, and nothing of them sinks into the head. The signs that belong to no eye are where they can be seen."""
    signs = lambda *names: np.array([float(name in names) for name in faces.SIGNS])
    skin, turn = BVHTree.FromPolygons(person.skull.tolist(), person._skull()[1].tolist()), person.world.to_quaternion() @ person.turns["head"]
    drawn_ = np.array([name in ("white", "rim", "ink", "brow", "mouth", "lip", "tongue") for name, curves, _ in person._draw(person._told({**calm, "form": faces.FORMS["afraid"], "signs": signs()})) for _ in curves])
    for side in (1, -1):
        for angle in range(0, 101, 10):
            person.express({**calm, "form": faces.FORMS["afraid"], "signs": signs("sweat")})
            view = Vector((side * math.sin(math.radians(angle)), -math.cos(math.radians(angle)), 0))
            points, right = person.frame_face(person.head_point() + turn @ view * 1.3), np.array(Vector((0, 0, 1)).cross(view))
            near = side if angle else 1
            wide = np.ptp(points[person.iris_indices[near]] @ right)
            usual = wide if not angle else usual
            if wide < .45 * usual:
                problems.append(f"{person.id}: from {side * angle} degrees the eye is only {wide / usual:.0%} as wide as from the front")
            drop = points[person.drop_indices]
            if angle > 20 and np.sign(drop[:, 0].mean()) != side or np.ptp(drop @ np.array(view)) > .001 or np.ptp(drop @ right) < .008:
                problems.append(f"{person.id}: from {side * angle} degrees the drop of sweat cannot be seen")
            if angle in (70, 90, 100):
                which = person.eye_side == side
                which[person.mouth_from:] = True
                for spot in points[which & drawn_] - (0, 0, detailed.CHIN):
                    middle = person.round_middle(spot[2])
                    way = Vector((spot[0], spot[1] - middle, 0))
                    hit = skin.ray_cast((0, middle, spot[2]), way.normalized())[3]
                    if hit is not None and way.length < hit - .0004:
                        problems.append(f"{person.id}: from {side * angle} degrees something is drawn {1000 * (hit - way.length):.1f} mm inside the head")
                        break
    dusk = lambda: np.array([one.value for one in person.head_mesh.data.attributes["dusk"].data])
    dark, high = {**calm, "form": faces.FORMS["cold"], "signs": signs("shadowed")}, person.skull[:, 2] / detailed.TALL
    person.express(dark)
    if dusk()[high > .45].min() < .7 or dusk()[high < .24].max() > 0 or max(np.ptp(iris, 0).max() for iris in shapes(person, dark)["iris"]) > 1e-4:
        problems.append(f"{person.id}: the shadow over the eyes is not over the eyes")
    person.express({**calm, "form": faces.CALM, "signs": signs()})
    if dusk().any():
        problems.append(f"{person.id}: the shadow over the eyes stays")


def as_ever():
    """Nothing of all this touches a film that does not ask for it."""
    person = head(False, body="woman", outfit="dress", hair="bob")
    calm = {"face": "smile_soft_eyes", "strength": .8, "mouth": {"aa": .5}, "blink": 0, "look": .3, "gap": 0}
    person.express(calm)
    before = points_of(person.drawing)
    person.drawn = None
    person.express({**calm, "form": faces.FORMS["grief"], "signs": np.ones(len(faces.SIGNS)), "clock": 1, "up": 1})
    names = {name for name, *_ in person._draw(calm)}
    if (before != points_of(person.drawing)).any() or names & {"deep", "water", "wet", "anger"} or person.soft_now != (0.0, 0.0):
        problems.append("an older film has other faces")


def every_eye(folder):
    global pictures
    from formats import menu
    import shoot
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    catalogue = json.loads((ROOT / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
    catalogue["moves"] = menu()
    cast, studio, jumps, met = {c["id"]: c for c in job["characters"]}, None, 0, 0
    for shot in job["shots"]:
        seen = shot.get("visible", list(cast))
        if studio is None or list(studio.people) != seen:
            bpy.ops.wm.read_factory_settings(use_empty=False)
            studio = shoot.Studio({**job, "characters": [cast[i] for i in seen], "shots": [shot], "film": job["shots"]}, folder)
        play, last = shoot.Shot(studio, shot, catalogue), {}
        for number in range(0, shot["frames"], 2):
            play.frame(number)
            pictures += 1
            for name, actor in play.actors.items():
                person, (sight, before, done, *_) = actor.person, gaze.now(play.sights[name], number + play.first)
                raw, open_ = person.clean_face, 1 - play.moods[name].signs[number + play.moods[name].early][faces.SIGN["dot_eyes"]]
                iris = np.mean([raw[person.iris_indices[side], 0].mean() - side * detailed.EYE_X * person.parts.get("spacing", 1) for side in (1, -1)])  # how far both have gone to the left
                told, real = Vector(actor.frames[number + play.first]["eyes"]), person.point("head", (Vector(np.mean([raw[person.iris_indices[side]].mean(0) for side in (1, -1)], 0)) - Vector(person.rest["head"])) * person.big)
                if (told - real).length > .016 * person.big * actor.size:
                    problems.append(f"{shot['id']} {number}: the camera looks for the eyes of {name} {1000 * (told - real).length:.0f} mm away from them")
                if name in last and abs(iris - last[name]) > .0012:
                    jumps += 1
                last[name] = iris
                if done < 1 or open_ < .5 or sight[0] == "shut":
                    continue
                if sight[0] == "way":
                    if abs(sight[1]) > 11 and iris * sight[1] <= 0:
                        problems.append(f"{shot['id']} {number}: {name} should glance {sight[1]:.0f} degrees aside and looks {1000 * iris:.1f} mm")
                    continue
                target = play._target(name, sight, play.times[number + play.first])
                way = (person.world.to_quaternion() @ person.turns["head"]).inverted() @ (target - person.head_point())
                aside = gaze.angles(way)[0]
                if abs(aside) > 9 and abs(aside) < 120:
                    met += 1
                    if iris * aside <= 0:
                        problems.append(f"{shot['id']} {number}: {name} looks {1000 * iris:.1f} mm aside, and what is to be seen is at {aside:.0f} degrees")
        play.remove()
    if not met or jumps < 4:
        problems.append(f"only {met} looks aside and {jumps} jumps of the eyes in the whole film")


def every_near_picture(folder):
    """A head that heaves, shakes with laughter or gets up stays in a picture that shows nothing but a face."""
    global pictures
    from formats import menu
    from framing import axes
    import shoot
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    catalogue = json.loads((ROOT / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
    catalogue["moves"] = menu()
    who = job["characters"][0]["id"]
    alone = {**job["shots"][0], "visible": [who], "focus": [who], "focus_on": who, "begins": {who: "stand"}, "holds": {}, "shows": [], "effects": [], "faces": [], "line": None, "mouth": None, "seconds": 3.0, "frames": 72,
             "marks": {who: {"x": 0.0, "y": 0, "yaw": 20}}}
    for key in ("goes_on", "take"):
        alone.pop(key, None)
    bpy.ops.wm.read_factory_settings(use_empty=False)
    studio = shoot.Studio({**job, "characters": job["characters"][:1], "shots": [alone], "film": [alone]}, folder)
    for move in ("pant", "laugh", "cry", "shout", "bow", "sink_down"):
        play = shoot.Shot(studio, {**alone, "actions": [{"who": who, "move": move, "start": .15, "target": None, "how": {}}]}, catalogue)
        for camera in ("still", "push_in", "crash_in"):
            play.refilm(view={"show": "one", "size": "face", "side": "front", "height": "level", "lens": "wide", "tilt": "none", "move": camera})
            if not hasattr(play.look, "path"):
                problems.append(f"{move} {camera}: no camera")
                continue
            at, turns, rises, rolls, fovs = play.look.path
            for number in range(play.look.count):
                right, up, ahead = axes(turns[number], rises[number], math.radians(rolls[number]))
                way, wide = play.look.lead.frames[number]["eyes"] - at[number], math.tan(math.radians(fovs[number]) / 2)
                aside, high = float(way @ right) / float(way @ ahead) / wide, float(way @ up) / float(way @ ahead) / wide * play.look.aspect
                pictures += 1
                if abs(high) > .86 or abs(aside) > .86:
                    problems.append(f"{move} {camera} {number}: the eyes are at the edge of the picture, {aside:.2f} {high:.2f}")
                    break
        play.remove()
    # Whoever looks at the ground is filmed from below, or one would see nothing but hair.
    down = [{"who": who, "move": move, "start": start, "target": None, "how": how} for move, start, how in (("kneel", 0.0, {}), ("reach", .9, {"to": "down", "seconds": 2.1}))]
    play = shoot.Shot(studio, {**alone, "actions": down, "goes_on": None, "take": {"frames": 72, "first": 30, "actions": down}, "frames": 40, "view": {"show": "one", "size": "face", "side": "quarter", "height": "level", "lens": "long", "tilt": "none", "move": "still"}}, catalogue)
    faces_down = np.mean([play.look.lead.frames[number]["face"][2] for number in play.look.frames])
    if faces_down > -.55 or not hasattr(play.look, "path") or play.look.path[2].mean() < 8:
        problems.append(f"kneel and reach down: the face looks {faces_down:.2f} down, and the camera {play.look.path[2].mean():.0f} degrees up")
    play.remove()
    # A camera that waits for a kick does not stay behind with an empty picture.
    play = shoot.Shot(studio, {**alone, "actions": [{"who": who, "move": "overhead_kick", "start": .15, "target": None, "how": {}}], "view": {"show": "foot", "size": "detail", "side": "side", "height": "ground", "lens": "extreme", "tilt": "strong", "move": "still"}}, catalogue)
    at, turns, rises, rolls, fovs = play.look.path
    for number in range(round(play.look.moment * 24) + 6, play.look.count):
        right, up, ahead = axes(turns[number], rises[number], math.radians(rolls[number]))
        way, wide = play.look.shown["detail"][number].mean(0) - at[number], math.tan(math.radians(fovs[number]) / 2)
        if not play.look.daring or max(abs(float(way @ right)), abs(float(way @ up)) * play.look.aspect) > float(way @ ahead) * wide:
            problems.append(f"overhead_kick {number}: nobody is in the picture any more")
            break


SWEET = {"id": "own_sweet", "name": "Sweet", "because": "a sweet", "hold": "palm", "second": [-7, 0, 1], "end": [7, 0, 1], "forms": [
    {"shape": "sweep", "finish": "cel", "colour": "#f5a623", "points": [[round(6.5 * math.cos(a), 2), round(6.5 * math.sin(a), 2), 1, 1.0, 1.0] for a in np.linspace(0, 2 * math.pi, 9)], "triangles": [], "copies": 1, "step": [0, 0, 0]}]}


def close_together(folder):
    """Two who laugh in front of each other keep their heads apart, and what two hands hold is eaten with both."""
    from formats import menu
    import shoot
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    catalogue = json.loads((ROOT / "aniforge/shared/catalogue.json").read_text(encoding="utf-8"))
    catalogue["moves"] = menu()
    one, two = (person["id"] for person in job["characters"][:2])
    shot = {**job["shots"][0], "visible": [one, two], "focus": [one, two], "focus_on": one, "begins": {one: "stand", two: "stand"}, "holds": {two: SWEET["id"]}, "shows": [], "effects": [], "faces": [], "line": None, "mouth": None,
            "seconds": 3.5, "frames": 84, "marks": {one: {"x": -.36, "y": 0, "yaw": 90}, two: {"x": .36, "y": 0, "yaw": -90}}, "view": {"show": "all", "size": "half", "side": "side", "height": "level", "lens": "normal", "tilt": "none", "move": "still"}}
    for key in ("goes_on", "take"):
        shot.pop(key, None)
    act = lambda who, move, **how: {"who": who, "move": move, "start": .15, "target": None, "how": how}
    bpy.ops.wm.read_factory_settings(use_empty=False)
    studio = shoot.Studio({**job, "characters": job["characters"][:2], "things": [SWEET], "shots": [shot], "film": [shot]}, folder)
    rooms, careful = [], shoot.Shot._heads_apart
    for way in (careful, lambda self, times: None):  # as it is, and as it would be without any care
        shoot.Shot._heads_apart = way
        play = shoot.Shot(studio, {**shot, "holds": {}, "actions": [*(act(who, "hug", to="partner", seconds=1.3) for who in (one, two)), *({**act(who, "laugh", manner="happy", seconds=1.8), "start": 1.45} for who in (one, two))]}, catalogue)
        a, b = (play.actors[who] for who in (one, two))
        rooms.append(min(math.hypot(*(np.array(x["head"]) - np.array(y["head"]))[:2]) for x, y in zip(a.frames[48:], b.frames[48:])) / ((a.size * a.person.big + b.size * b.person.big) / 2))
        play.remove()
    shoot.Shot._heads_apart = careful
    if rooms[0] < .22 or rooms[0] < rooms[1] + .02:  # noses touch at .21
        problems.append(f"two who laugh put their heads into each other: {rooms[0]:.2f} between them, and {rooms[1]:.2f} without any care")
    play = shoot.Shot(studio, {**shot, "actions": [act(two, "eat")]}, catalogue)
    eats, nearest = play.actors[two], 9.0
    for number in range(0, 66, 2):
        play.frame(number)
        spot = eats.holder.thing.matrix.translation
        away = [(eats.person.point(f"{side}Hand") - spot).length for side in ("left", "right")]
        if max(away) > .20 * eats.size or abs(away[0] - away[1]) > .02:
            problems.append(f"eat {number}: the hands are {away[0]:.2f} and {away[1]:.2f} m away from what both hold")
            break
        nearest = min(nearest, (spot - Vector(eats.frames[number]["eyes"])).length)
    if nearest > .24 * eats.size * eats.person.big:
        problems.append(f"eat: it never comes to the mouth, only to {nearest:.2f} m from the eyes")


every_face()
as_ever()
close_together(Path(sys.argv[sys.argv.index("--") + 1]))
every_eye(Path(sys.argv[sys.argv.index("--") + 1]))
every_near_picture(Path(sys.argv[sys.argv.index("--") + 1]))
for problem in problems[:40]:
    print("PROBLEM", problem)
print("FACES", drawn, "PICTURES", pictures, "PROBLEMS", len(problems))
