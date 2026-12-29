"""One shot: who stands where, when a hit lands, and what every single frame looks like."""

import json
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from look import flat, glow, light_faces, linear, mesh_object, move_points, STYLE, no_notes, render_path, set_impact, set_tone, use_style
from footing import apart, drag, plant
from holding import Holder, Thing, has_hands
import acting
import faces
import flying
import gaze
import layout
import lighting
from camera import NoPlace, View
from framing import Framing, axes, ease, stand
import motion
from motion import ACTIONS, drawn, quick
from moves import fight_face, fight_pose, fight_recovery, flight_height
from moves import ATTACKS, MANNERS, MOVES, Part, entry_of, exposure_frame, fall_events, fight, freeze, in_order, mix, slowed, tipped
from people import FORWARD, LEFT, Person, toward
from scenery import Place
from set_paint import blow as blow_wind
from stage import box, FPS, Effects, camera_plan, courtyard, location, look_from, shake
from view import PARTS
from vocal import FLUTTER, PANTING

GAP = 1.7  # metres between the two characters
# How far in front of the bone the surface is: of what gets hit, and of the fist or foot that hits it.
DEPTH = {"head": .09, "chest": .12, "knee": .05, "ankle": .05, "guard": .02}
TIP = {"lh": .07, "rh": .07, "rf": .06, "lf": .06}
LINE_WIDTH = .0019  # of the picture's width
UP = Vector((0, 0, 1))
WETS = ("stone", "cobbles", "tiles", "wood", "asphalt", "concrete", "metal", "marble", "earth", "gravel")  # ground that mirrors when it is wet
# These cameras stand in front of somebody and look at the face. For somebody on the ground that would be the view from the feet.
FACING = ("fixed", "close_up", "over_shoulder", "low_angle", "push_in_slow", "push_in_gentle", "pull_back_slow", "snap_zoom", "drift_slight")


def smooth(track, seconds):
    """Averages a path over time, so the camera never copies a jerk of the body."""
    n, wide = len(track), seconds * FPS
    away = np.arange(n)[:, None] - np.arange(n)[None]
    weight = np.exp(-(away / wide) ** 2)
    return weight @ track / weight.sum(1, keepdims=True)


CROWN = {"spiky": .23, "bun": .19}  # hair that stands up needs room in the picture


class Actor:
    """One character during one shot."""

    def __init__(self, person, side, base, length, phase=0.0, thing=None):
        self.person, self.size = person, getattr(person, "face_size", person.scale)  # cameras measure with the face
        self.room = getattr(person, "room", 0)  # how much more space than a person it needs
        reach = max(0, getattr(person, "front", 0) - .15)  # a long body stands farther back, so the faces are as far apart as ever
        self.place, self.ahead, self.facing = Vector((side * (GAP / 2 + reach), 0, 0)), Vector((-side, 0, 0)), -90 * side
        self.holder = Holder(self, thing)
        self.part = Part(base, person.leg * person.scale, length, person.moves, person.manner, phase, person.scale, self.holder.busy())
        if not self.part.person:
            self.part.wide = 1.0
        self.poses, self.first = [], 0  # a pose for each frame, once `follow` has run, and the frame at which the shot starts
        self.aims = []  # (from, to, limb, height) in body time
        self.crown = .15  # how far the head and its hair stand up above the middle of the head, in the size of the head
        self.gaze = []  # (from this moment on, at what)
        self.impulses = []
        self.recover = False
        self.last_hit = None
        self.apex = None

    def ground(self, pose):
        """The place on the ground below the body, in the world."""
        return self.place + self.ahead * pose["fwd"] + UP.cross(self.ahead) * (pose["side"] * self.part.wide)

    def posture_now(self):
        """The posture after everything that is planned by now."""
        return self.part._ends(self.part.acts[-1]) if self.part.acts else self.part.posture

    def room_in_front(self):
        """Metres that a knee or the crossed legs need in front of somebody who is down there."""
        return {"kneel": .30, "knees": .22, "sit": .30, "crouch": .16}.get(self.posture_now(), 0) * self.size if self.part.person else 0.0

    def where(self, body):
        """(place, direction in degrees) at a moment of body time, as far as the shot is planned by now."""
        pose = self.part.at(body)
        return self.ground(pose), self.facing + self.part._heading(len(self.part.acts) - 1)

    def toward(self, direction, body):
        """What `face` has to be so that the body turns there the short way. direction: a vector in the world."""
        now = self.part._heading(len(self.part.acts) - 1)
        wanted = math.degrees(math.atan2(direction.x, -direction.y)) - self.facing
        return now + (wanted - now + 180) % 360 - 180

    def heading(self, body):
        """The direction in which it goes and strikes at this moment."""
        acts = [n for n, act in enumerate(self.part.acts) if act["start"] <= body]
        angle = math.radians(self.facing + (self.part._heading(acts[-1]) if acts else 0))
        return Vector((math.sin(angle), -math.cos(angle), 0))

    def tip(self, limb, with_thing=False):
        """The place that strikes, in the world: hand, foot, teeth, or most of the way to the end of what is in the hand."""
        thing = self.holder.thing
        if with_thing and thing and not self.holder.mouth:
            matrix = self.holder.carried()
            return matrix @ (thing.end * .8)
        return self.person.tip(limb)

    def contact_tip(self, body, limb, blunt, target):
        wrist = self.tip(limb)
        if self.impulses and target in ("head", "chest", "guard") and limb in ("lh", "rh"):
            return wrist + (wrist - self.elbow(limb)).normalized() * blunt
        return wrist + self.heading(body) * blunt

    def elbow(self, limb, with_thing=False):
        """The other end of the trail that a blow leaves in the air."""
        if with_thing and self.holder.thing and not self.holder.mouth:
            return self.holder.carried() @ (self.holder.thing.end * .25)
        return self.person.elbow(limb)

    def pose(self, body):
        return self.part.alive(self.part.at(body), body)

    def stand(self, body, pose=None):
        aim = next(((limb, height) for start, end, limb, height in self.aims if start <= body <= end), None)
        self.person.clock = body
        self.person.stand(pose or self.pose(body), self.place, self.facing, aim)
        if self.apex is not None:
            self.person.world.translation.z += flight_height(body - self.apex)

    def target(self, name, incoming=None):
        """What a blow goes for, and how far in front of that point the surface is."""
        if hasattr(self.person, "mark"):
            return self.person.mark(name)
        if name == "chest" and incoming is not None and getattr(self.person, "impact", False):
            return self.person.point("chest"), self.person.chest_depth(-incoming)
        deep = DEPTH[name] * self.person.scale
        if name == "head":
            if getattr(self.person, "impact", False):
                # A cheek hit sits below the eyes, even as the chin tucks or rolls.
                skull = self.person.shape["skull"] * self.person.scale
                up = self.person.world.to_quaternion() @ self.person.turns["head"] @ UP
                return self.person.head_point() - up * (.044 * skull), .096 * skull
            return self.person.head_point(), deep
        if name == "guard":
            if self.holder.thing and self.holder.weapon():  # steel stops steel
                return self.holder.carried() @ (self.holder.thing.end * .55), .01
            hands = [self.person.point(hand) for hand in ("leftHand", "rightHand")]
            return max(hands, key=lambda hand: hand.dot(self.ahead)), deep
        return self.person.point({"chest": "chest", "knee": "leftLowerLeg", "ankle": "leftFoot"}[name]), deep

    def act(self, times, blows):
        """Works out the pose of every frame, with what follows late. times: the body time of every frame. blows: the moments at which something touches."""
        self.poses = [self.pose(body) for body in times]
        self._rest(times)
        for index, (moment, attack, blocked, limb, target) in enumerate(self.impulses):
            following = self.impulses[index+1] if index+1 < len(self.impulses) else None
            counter = following[3] if following and following[1] else None
            for pose, t in zip(self.poses, times):
                fight_pose(pose, t-moment, attack, blocked, self.apex is not None, limb, target)
                if self.recover and t > moment and (not following or t < following[0]):
                    until = following[0]-t if following else math.inf
                    fight_recovery(pose, t-moment, attack, blocked, limb, until, counter, self.apex is not None)
        drag(self.poses, times, self.person.leg * self.person.scale, blows, arms=self.part.person)

    # How thick the body is around its joints: what touches the ground when somebody lies, sits or rolls.
    ROUND = {"head": .10, "chest": .115, "spine": .10, "hips": .105, "LowerLeg": .055, "LowerArm": .045, "UpperArm": .06, "Hand": .035}

    def _heights(self, pose, turns, places, over):
        """How high the lowest part of the body and the lower foot are above the ground, with flesh, shoes and head."""
        person = self.person
        if not self.part.person or "leftFoot" not in places:
            low = min((place.z for name, place in places.items() if not name.startswith("tail")), default=.03) - .03
            return low, low
        parts, feet = [places[name].z - next(r for part, r in self.ROUND.items() if name.endswith(part)) for name in places if name.endswith(tuple(self.ROUND))], []
        for foot, toes in (("leftFoot", "lt"), ("rightFoot", "rt")):
            tiptoe = person.tiptoe(pose[toes]) if hasattr(person, "tiptoe") and over < .2 and 0 < pose[toes] < 86 else 0
            feet.append(places[foot].z - (person.ankle * (1 - over) + .05 * over) - tiptoe)
        if hasattr(person, "head_centre"):
            big = getattr(person, "big", 1.0)
            parts.append((places["head"] + turns["head"] @ ((Vector(person.head_centre) - person.rest["head"]) * big)).z - .125 * big)
        return min(parts), min(feet)

    def _rest(self, times):
        """Nobody sinks into the ground, and whoever sits, lies or rolls really touches it."""
        person, moves = self.person, []  # moves: (the whole body, the hips, in the air) for every frame, in leg lengths
        for body, pose in zip(times, self.poses):
            act = self.part.act_at(body)
            entry, local = (act["entry"], body - act["start"]) if act else ({}, 0.0)
            low = acting.lowness(self.part, act, local)
            if not low and not (entry.get("library") and entry.get("ground")):
                moves.append((0.0, 0.0, False))
                continue
            over, flies = max(0, min(1, (tipped(pose) - 14) / 26)), acting.flies(entry, local)
            person.clock = body
            flesh, foot = self._heights(pose, *person.solve(pose), over)
            ground = entry.get("ground")
            lowest = min(flesh, foot)
            much = 1 if lowest < 0 else 0 if flies or ground == "above" else 1 if ground == "touch" else max(low, over)
            # Whoever is tipped over moves as a whole. Whoever sits or kneels upright has the feet on the ground already, and only the hips move.
            hips = (flesh if flesh < 0 else flesh * low) * (1 - over) * (0 if flies or ground == "above" else 1) if foot > -.02 else 0.0
            whole = min(flesh - hips, foot) * much * (over if ground != "touch" and foot >= -.01 else 1)
            moves.append((whole / person.leg, hips / person.leg, flies))
        if not self.part.person and hasattr(person, "mark"):  # an animal that lies there keeps its nose out of the ground
            for body, pose in zip(times, self.poses):
                person.clock = body
                for _ in range(6):
                    turns, places = person.solve(pose)
                    if min(places[getattr(person, "head", "head")].z - .05, person._mouth_point(turns, places).z - .02) > 0:
                        break
                    pose["crane"], pose["nod"] = pose["crane"] + 7, pose["nod"] - 4
        if any(any(move[:2]) for move in moves):
            for first in range(len(moves)):  # a jump starts and ends where the body really is
                if moves[first][2] and (first == 0 or not moves[first - 1][2]):
                    last = next((n for n in range(first, len(moves)) if not moves[n][2]), len(moves) - 1)
                    a, b = moves[max(0, first - 1)], moves[last]
                    for n in range(first, last):
                        f = (n - first + 1) / (last - first + 1)
                        way = a[0] + (b[0] - a[0]) * f
                        moves[n] = (min(moves[n][0], way) if moves[n][0] < 0 else way, a[1] + (b[1] - a[1]) * f, True)
            even = smooth(np.array([move[:2] for move in moves]), .035)
            for body, pose, (whole, hips), (_, _, flies) in zip(times, self.poses, even, moves):
                pose["up"] -= float(whole)
                pose["hips"] = (*pose["hips"][:2], pose["hips"][2] - float(hips))
                person.clock = body
                for _ in range(7 if self.part.person else 3):  # a bent knee comes up less than the hips, so a little is left
                    over, (turns, places) = max(0, min(1, (tipped(pose) - 14) / 26)), person.solve(pose)
                    under = min(0.0, self._heights(pose, turns, places, over)[0]) / person.leg
                    if under > -.012 or flies:
                        break
                    for knee, leg in (("lk", "leftLowerLeg"), ("rk", "rightLowerLeg")):  # and a knee that swings round does it above the ground
                        if knee in pose and leg in places and over < .5 and places[leg].z < self.ROUND["LowerLeg"] - .012:
                            pose[knee] = (*pose[knee][:2], pose[knee][2] + .5)
                    pose["up"] -= under * over
                    pose["hips"] = (*pose["hips"][:2], pose["hips"][2] - (1.5 if self.part.person else 1) * under * (1 - over))
        for pose in self.poses:
            for part in ("pitch", "tip"):
                if part in pose:
                    pose[part] = (pose[part] + 180) % 360 - 180

    def _knees(self):
        """A knee turns to another side in its own time. Where the leg goes the same way as the knee should point, its side is unclear, and the frames around decide."""
        person = self.person
        for knee, side, sign, out in (("lk", "left", 1, "ly"), ("rk", "right", -1, "ry")):
            legs, sides = [], []  # sides: the side of the knee as an angle around the leg, longer the clearer it is
            for pose in self.poses:
                _, places = person.solve(pose)
                back = (person.root(pose) @ person.heading(pose, sign, out)).inverted()
                way, wish = (back @ (places[f"{side}Foot"] - places[f"{side}UpperLeg"])).normalized(), toward(pose[knee][0] * sign, *pose[knee][1:]).normalized()
                usual = (-UP).rotation_difference(way) @ FORWARD
                legs.append((way, usual, way.cross(usual)))
                sides.append(complex(wish.dot(usual), wish.dot(legs[-1][2])))
            sides = np.array(sides)
            away = np.arange(len(sides))[:, None] - np.arange(len(sides))[None]
            even = np.exp(-(away / (.07 * FPS)) ** 2) @ (sides * np.abs(sides))
            for pose, (_, usual, across), turned_ in zip(self.poses, legs, even):
                if abs(turned_) > 1e-4:
                    way = usual * (turned_.real / abs(turned_)) + across * (turned_.imag / abs(turned_))
                    pose[knee] = way.dot(LEFT) * sign, way.dot(FORWARD), way.dot(UP)

    def follow(self, times):
        """Puts the feet on the ground, and finds the smooth paths that the camera follows."""
        person, heads, roots = self.person, [], []
        leg = person.leg * person.scale
        if person.feet:
            plant(self.poses, times, leg, person.scale if self.part.person else 1.0, person.feet)
        if self.part.person and hasattr(person, "heading") and "leftFoot" in person.rest:
            self._knees()
        high, self.points = [], []  # points: for every frame the outline of the face, of the upper body and of the whole body
        for body, pose in zip(times, self.poses):
            self.stand(body, pose)
            high.append([self.person.point("chest").z])
            self.points.append(self.outline(body))
            heads.append(self.person.head_point())
            roots.append(self.ground(pose))
        self.high = smooth(np.array(high), .35)[:, 0]
        # How far the body is from standing upright, and how high a leg is lifted. Cameras keep a decent distance from both.
        self.tilted = np.array([[max(0.0, min(1.0, (tipped(pose) - 15) / 30)), max(0.0, min(1.0, (max(pose["lf"][2], pose["rf"][2]) - .45) / .25))] for pose in self.poses])
        self.tracks = {"still": smooth(np.array(heads), 1.6), "head": smooth(np.array(heads), .35), "root": smooth(np.array(roots), .22)}

    def hide(self, away, name=""):
        """Takes the body and what it holds out of the picture, or puts them back. The shadow stays."""
        if away:
            root = self.holder.thing.root if self.holder.thing else None
            self.away = [(thing, thing.visible_camera) for thing in bpy.data.objects if thing.name.startswith(f"{name} ") or thing.parent is not None and thing.parent in (self.person.armature, root)]
            for thing, _ in self.away:
                thing.visible_camera = False
        else:
            for thing, seen in self.away:
                thing.visible_camera = seen

    def outline(self, body):
        """Points around the face, around the upper body and around everything, with what is in the hands. The camera keeps them in the picture."""
        person, size = self.person, self.size
        head, big = person.head_point(), getattr(person, "big", 1.0) * size
        face = [head + UP * self.crown * big, head - UP * .17 * big, head + Vector((.13, 0, 0)) * big, head - Vector((.13, 0, 0)) * big]
        if self.part.person and "hips" in person.rest:  # a body from the workshop has bones of its own
            chest, down = person.point("chest"), tipped(person.pose) > 50
            half, arms = [*face, chest, person.point("spine" if down else "hips")], []
            for side in ("left", "right"):
                hand, elbow = person.point(f"{side}Hand"), person.point(f"{side}LowerArm")
                tip = hand + (hand - elbow).normalized() * .16 * size
                arms += [elbow, tip]
                # An arm that only lies there needs no room in a close picture.
                half += [chest, chest] if down and (tip - chest).length > .42 * size else [elbow, tip]
            whole = [*half, *arms, person.point("hips"), *(person.point(f"{side}{part}") for side in ("left", "right") for part in ("LowerLeg", "Foot"))]
            whole += [person.point(f"{side}Foot") + Vector((0, 0, -.09 * size)) for side in ("left", "right")]
            whole += [person.point(f"{side}Foot", (0, -.15, -.04)) for side in ("left", "right")]
        else:
            whole = [*face, *(person.world @ place for name, place in person.places.items())]
            tail = getattr(getattr(person, "frame", None), "tail", None) or []
            if tail and tail[-1] in person.rest and "hips" in person.rest and not self.part.person and person.stance != "serpent":  # it swings on its own, so only about here
                whole.append(person.point("hips", (person.rest[tail[-1]] - person.rest["hips"]) * 1.1))
            half = whole
        thing = self.holder.thing
        if thing is not None:
            matrix = self.holder.carried() if self.holder._flight(body) is None else None  # nobody follows what was thrown
            ends = [matrix @ Vector([thing.room[i][n] for n, i in enumerate(which)]) if matrix else person.point("chest") for which in ((0, 0, 0), (1, 1, 1), (0, 1, 1), (1, 0, 0))]
            whole = whole + ends
            if thing.hold != "ground" and not self.holder.weapon():
                half = half + ends
        return tuple(np.array([tuple(p) for p in part]) for part in (face, half, whole))

    # Bones and how thick the body is around them: whatever stands between the camera and a face hides it.
    THICK = (("chest", "hips", .15), ("leftUpperArm", "leftLowerArm", .05), ("leftLowerArm", "leftHand", .045), ("rightUpperArm", "rightLowerArm", .05), ("rightLowerArm", "rightHand", .045),
             ("leftUpperLeg", "leftLowerLeg", .085), ("leftLowerLeg", "leftFoot", .06), ("rightUpperLeg", "rightLowerLeg", .085), ("rightLowerLeg", "rightFoot", .06))

    def snapshot(self, body):
        """What the camera has to know about this body at one frame, in the world."""
        person, size, big = self.person, self.size, getattr(self.person, "big", 1.0) * self.size
        turn, head = person.world.to_quaternion(), person.head_point()
        face = turn @ person.turns[getattr(person, "head", "head")] @ FORWARD
        chest = person.point("chest")
        hips = person.point("hips") if "hips" in person.places else chest
        ahead = turn @ (person.root(person.pose) @ FORWARD if "tip" in person.pose else Quaternion(UP, math.radians(person.pose.get("turn", 0))) @ FORWARD)
        lies = Vector((head.x - hips.x, head.y - hips.y, 0))
        if tipped(person.pose) > 50 and lies.length > .1:  # who lies there is seen from the side on which the audience sits
            ahead = lies.cross(UP) if lies.cross(UP).y < 0 else UP.cross(lies)
        ahead = Vector((ahead.x, ahead.y, 0))
        eyes = person.eyes_point() if STYLE["felt"] and hasattr(person, "eyes_point") else head + face * .10 * big
        out = {"head": head, "eyes": eyes, "face": face, "big": big, "chest": chest, "hips": hips, "ahead": ahead.normalized() if ahead.length > .05 else self.ahead.copy(), "limbs": {}, "thing": None, "blade": None}
        spheres = [(head, head + UP * .01, .13 * big)]
        if self.part.person and "leftHand" in person.places and "leftUpperLeg" in person.places:
            spheres += [(person.point(a), person.point(b), wide * size) for a, b, wide in self.THICK]
            for name, bone, before in (("lh", "leftHand", "leftLowerArm"), ("rh", "rightHand", "rightLowerArm")):
                hand = person.point(bone)
                out["limbs"][name] = hand + (hand - person.point(before)).normalized() * .08 * size
                spheres += [(hand, out["limbs"][name], .055 * size)]
            out["limbs"] |= {"lf": person.point("leftFoot"), "rf": person.point("rightFoot")}
            spheres += [(person.point(foot), person.point(foot, (0, -.15, -.04)), .06 * size) for foot in ("leftFoot", "rightFoot")]  # a boot hides much from a camera on the ground
            out["knees"] = (person.point("leftLowerLeg") + person.point("rightLowerLeg")) / 2
        else:
            spheres += [(chest, hips, max(.05, .32 * (chest - hips).length))]
            spheres += [(person.world @ place, person.world @ place + UP * .01, .05 * size) for name, place in person.places.items() if not name.startswith(("tail", "head"))]
        thing = self.holder.thing
        if thing is not None:
            matrix = self.holder._flight(body) or self.holder.carried()
            wide = [float(high - low) for low, high in zip(*thing.room)]
            long, middle = wide.index(max(wide)), Vector([(low + high) / 2 for low, high in zip(*thing.room)])
            tips = [Vector([(end[n] if n == long else middle[n]) for n in range(3)]) for end in thing.room]
            spheres += [(matrix @ tips[0], matrix @ tips[1], .35 * sorted(wide)[1])]
            if thing.weapon:  # from the hand to the tip
                out["blade"] = np.array([tuple(matrix @ (thing.end * share)) for share in (.24, .43, .62, .81, 1.0)])
            out["thing"] = np.array([tuple(matrix @ Vector([thing.room[i][n] for n, i in enumerate(which)])) for which in ((a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1))])
        plain = {key: np.array(value) if isinstance(value, Vector) else {k: np.array(v) for k, v in value.items()} if key == "limbs" else value for key, value in out.items()}
        plain["bones"] = np.array([tuple(a) for a, _, _ in spheres]), np.array([tuple(b) for _, b, _ in spheres]), np.array([w for _, _, w in spheres])
        return plain

    def _track(self, name, t):
        return Vector(self.tracks[name][min(len(self.tracks[name]) - 1, max(0, round(t * FPS) + self.first))])

    def still(self, t):
        return self._track("still", t)

    def head(self, t):
        return self._track("head", t)

    def root(self, t):
        return self._track("root", t)


def featured(shot):
    important = set(shot.get("focus", [])) | set((shot.get("exchange") or {}).values())
    if shot.get("speaker"):
        important.add(shot["speaker"])
    for action in shot.get("actions", []):
        important.add(action["who"])
        if action.get("target"):
            important.add(action["target"])
    return important


class Studio:
    """The scene that all shots share. It is built once."""

    def __init__(self, job, folder):
        self.folder, self.warm, self.tree = folder, False, None  # warm: it has drawn a picture before
        for thing in list(bpy.data.objects):
            bpy.data.objects.remove(thing)
        self.scene = scene = bpy.context.scene
        no_notes(scene)
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = 32 if job["mode"] == "final" else 8
        scene.view_settings.view_transform = "Standard"
        scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
        scene.render.resolution_x, scene.render.resolution_y = job["resolution"]
        art = (job.get("setting") or {}).get("art")
        approach = next(iter(job.get("shots", [])), {}).get("direction_notes", {}).get("approach")
        place = (job.get("setting") or {}).get("place")
        use_style(job.get("style", "cel"), scene, art, approach, toned=place is not None and not job.get("turntable"),
                  painted=bool(place and place.get("painted")))
        STYLE["directed"] = bool(job.get("shots") and job["shots"][0].get("direction_notes"))
        # EEVEE needs a depth pass to composite mesh hands in front of drawn faces.
        if STYLE["directed"] and STYLE["name"] == "impact" and approach in ("drawn", "hybrid"):
            scene.view_layers[0].use_pass_z = True
        STYLE["placed"] = "place" in (job.get("setting") or {}) and not job.get("turntable")  # the actors stand in the light of their place
        STYLE["felt"] = "faces" in next(iter(job.get("shots", [])), {})  # the film says what people feel
        self.hold = art["hold"] if art else 1 if STYLE["name"] == "jewel" else 2
        scene.render.resolution_percentage, scene.render.fps = 100, job["fps"]
        scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGB"
        self.sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        scene.collection.objects.link(self.sun)
        self.sun.data.energy, self.sun.data.angle, self.sun.data.shadow_maximum_resolution = math.pi, 0, .0004
        self.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        self.camera.data.clip_start = .05
        scene.collection.objects.link(self.camera)
        scene.camera = self.camera
        shot = next(iter(job.get("shots", [])), {})
        self.cinematic = shot.get("cinematic", "bounce" in STYLE)
        self.setting = job.get("setting")
        self.things = {thing["id"]: thing for thing in job.get("things", [])}
        self.scenery = bpy.data.collections.new(self.setting["name"] if self.setting else "courtyard")
        self.breeze, self.place = [], None  # place: a place that is described in words
        scene.collection.children.link(self.scenery)
        if job.get("turntable"):
            world = scene.world.node_tree
            background = world.nodes["Background"]
            background.inputs[0].default_value = (.58, .62, .71, 1)
            world.links.new(world.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], background.inputs[1])
        elif self.setting:
            STYLE["line"] *= self.setting["ink"]
            STYLE["shade"] *= self.setting["shade"]
            wet = (self.cinematic and self.setting["surface"] in ("stone", "metal", "wood")
                   and bool({"rain", "rain_slow"}.intersection(shot.get("effects", [])))
                   and not shot.get("detail") and approach != "drawn")
            if "place" in self.setting:
                wet = not shot.get("detail") and approach != "drawn" and (self.setting["place"]["wet"] or bool({"rain", "rain_slow"}.intersection(shot.get("effects", [])))) and self.setting["surface"] in WETS
                self.place, self.camera.data.clip_end = Place(self.scenery, self.setting, job["mode"], wet), 600
                film = job.get("film") or job.get("shots", [])
                shine = [row["glows"] for row in (self.place.plan.get("air") or []) + [one["effect"] for each in film for one in each.get("shows", [])]]
                STYLE["glint"] = lighting.level(self.place.light.rim, 1.0)
                STYLE["lamps"] = bool(self.place.lamps or self.place.trains or any(shine))
                STYLE["keyed"] = any(lighting.WORDS[(one.get("light") or {}).get("from", "natural")].get("from") for one in film)
            else:
                self.breeze = location(self.scenery, self.setting, wet=wet)
            if wet:
                scene.eevee.use_raytracing = True
        else:
            courtyard(self.scenery)
        articulated = STYLE["directed"] or bool(self.setting) or any(a.get("how") is not None or MOVES.get(a["move"], {}).get("gesture")
                                                 for shot in job.get("shots", []) for a in shot["actions"])
        light = shot.get("detail") in ("light", "storyboard") and job["mode"] != "final"
        if light:
            scene.eevee.taa_render_samples = 2
        elif self.cinematic and job["mode"] == "preview":
            scene.eevee.taa_render_samples = 12
        important = featured(shot)
        self.people = {}
        for character in job["characters"]:
            key = character["id"]
            design = dict(character, cinematic=self.cinematic, eye_patch=shot.get("eye_patches", {}).get(key),
                          simplify=light and key not in important)
            if STYLE["directed"]:
                design["fitting"] = shot["direction_notes"]["wardrobe"][key]
            self.people[key] = person(design, scene.collection, folder, articulated)

    def walls(self):
        """A tree of everything that stands in this place, to see what is in the way of a camera."""
        if self.place:
            return self.place
        if self.tree is None:
            points, faces, first = [], [], 0
            for thing in self.scenery.all_objects:
                if thing.type != "MESH" or thing.name.startswith(("ground", "sky")) or max(thing.dimensions) > 90:
                    continue
                points += [thing.matrix_world @ vertex.co for vertex in thing.data.vertices]
                faces += [[i + first for i in face.vertices] for face in thing.data.polygons]
                first = len(points)
            self.tree = BVHTree.FromPolygons(points, faces) if faces else False
        return self.tree or None

    def portrait(self, name, angle=22):
        """One character on its own, from head to foot, turned a little."""
        person, view = self.people[name], Vector((0, -3.75, 1.15))
        if getattr(person, "fit", None) and not self.scene.render.resolution_x == self.scene.render.resolution_y:
            return self.close_portrait(name, angle, 1)
        pose = person.moves.sample("idle", 0, person.manner)
        if STYLE["directed"]:
            pose.update(lh=(.66, .02, -.75), rh=(.66, .02, -.75), look=0, tilt=0, nod=0)
        person.stand(pose, (0, 0, 0), angle)
        person.show({"face": "calm", "strength": 1, "mouth": {}, "blink": 0, "look": 0, "gap": 0}, 0)
        person.lines(.0035 * STYLE["line"])
        self.sun.rotation_euler = (math.radians(50), 0, math.radians(18))
        light_faces([person], self.sun)
        if hasattr(person, "span"):
            self.camera.data.type = "ORTHO"
            ratio = max(1, self.scene.render.resolution_y / self.scene.render.resolution_x)
            self.camera.data.ortho_scale = max(person.height, person.span * ratio) * 1.16
            middle = Vector((0, 0, person.height / 2))
            if getattr(person, "new_shell", False):
                self.camera.data.ortho_scale *= 1.13
                middle.z += person.height * .045
            if getattr(person, "floating", False):
                middle = person.point(person.by_motion.get("focus", person.root))
            self.camera.matrix_world = look_from(middle + Vector((0, -4, .16)), middle)
        else:
            self.camera.matrix_world, self.camera.data.angle = look_from(view, Vector((0, 0, .93 * person.scale))), math.radians(34)
        if hasattr(person, "clean_face"):
            person.frame_face(view)
        self._clear(person)

    def _clear(self, person):
        """Nothing of the place stands in front of somebody who has a picture taken."""
        if self.place:
            head, turned = np.array(person.head_point()), self.camera.matrix_world.to_3x3()
            look = tuple(np.array(turned.col[i]) * (1 if i < 2 else -1) for i in range(3))
            spots = np.array([head * (1, 1, share) for share in (1, .75, .5, .2)])
            render = self.scene.render
            self.place.dress([np.array(self.camera.matrix_world.translation)], [look], [spots], np.insert(spots, 3, 0, 1), math.degrees(self.camera.data.angle), render.resolution_x / render.resolution_y)

    def close_portrait(self, name, yaw=0, smile=0, blink=0, mouth=None, tilt=0, elevation=.045, expression=None):
        person = self.people[name]
        pose = person.moves.sample("idle", 0, person.manner)
        pose["look"] = yaw
        person.stand(pose, (0, 0, 0), 0)
        person.show(dict(face=expression or ("smile_soft_eyes" if smile else "calm"), strength=smile or 1,
                         mouth=mouth or {}, blink=blink, look=0,
                         gap=.31 if expression == "wide_eyes" else 0), 0)
        person.lines(.00085 * STYLE["line"])
        self.sun.rotation_euler = (math.radians(45), 0, math.radians(-56))
        light_faces([person], self.sun)
        target = person.head_point() - Vector((0, 0, .058))
        self.camera.matrix_world = look_from(target + Vector((0, -1.15, elevation)), target, tilt)
        self.camera.data.angle = math.radians(28)
        if hasattr(person, "clean_face"):
            person.frame_face(self.camera.location)
        self._clear(person)

    def picture(self, path):
        self.scene.render.filepath = render_path(path)
        bpy.ops.render.render(write_still=True)


def person(character, collection, folder, articulated=False):
    if character["source"]["type"] == "maker":
        return Person(character, collection, articulated)
    if character["source"]["type"] == "build":
        from constructed import Constructed
        return Constructed(character, collection)
    if character["source"]["type"] == "design":
        if character["source"]["design"]["stance"] == "person":
            from detailed import Detailed
            return Detailed(character, collection)
        from creature import Creature
        return Creature(character, collection)
    from imported import Imported
    return Imported(character, collection, folder)


STREAKS, STEPS = 3, 12


# What happens by itself, in the words of an effect.
PLAIN = {"name": "", "shape": "puff", "moves": "bursts", "at": "hit", "colour": "#ffffff", "second": "#ffffff", "glows": False, "size": "small", "amount": "few", "speed": "normal", "because": ""}


def swing_arc(where):
    faces = [(o + i * 2, o + i * 2 + 1, o + i * 2 + 3, o + i * 2 + 2) for o in range(0, STREAKS * STEPS * 2, STEPS * 2) for i in range(STEPS - 1)]
    trail = mesh_object("swing", np.zeros((STREAKS * STEPS * 2, 3)), faces, glow("swing", (.90, .95, 1, 1), 1.1), smooth=False, where=where)
    trail.visible_shadow = False
    return trail


class Shot:
    def __init__(self, studio, shot, catalogue):
        shot = {**shot, "actions": in_order(shot["actions"])}
        self.studio, self.shot, self.length = studio, shot, shot["frames"] / FPS
        # One action can run through several shots. All of them play the whole action, and each shows its own part of it.
        self.first, self.whole = (shot["take"]["first"], shot["take"]["frames"]) if shot.get("take") else (0, shot["frames"])
        self.where = bpy.data.collections.new(shot["id"])
        studio.scene.collection.children.link(self.where)
        attacks = [a for a in shot["actions"] if a["move"] in ATTACKS
                   or (a.get("target") and ACTIONS.get(a["move"], {}).get("kind") == "attack")]
        fight = bool(attacks)
        self.performance, self.unseen, self.note = None, None, None  # unseen: who lends the camera the eyes. note: what the app tells the user
        self.actors = {}
        for number, (name, who) in enumerate(studio.people.items()):
            who.restart()
            if getattr(who, "floating", False):
                fitting = shot.get("direction_notes", {}).get("wardrobe", {}).get(name, {})
                who.scatter = fitting.get("scatter", "cycle")
                who.duration = max(1, self.whole - 1) / FPS
            thing = studio.things.get(shot.get("holds", {}).get(name))
            self.actors[name] = Actor(who, 1 if number % 2 else -1, shot["begins"].get(name, "stand") if "begins" in shot else "guard" if fight else "idle", self.whole / FPS, (shot["seed"] % 97) / 97 + number * .37,
                                      Thing(thing, self.where) if thing else None)
        if (studio.setting or any(hasattr(p, "span") for p in studio.people.values())) and len(self.actors) == 1:
            solo = next(iter(self.actors.values()))
            solo.place, solo.ahead, solo.facing = Vector((0, 0, 0)), Vector((.342, -.94, 0)), 20
            if "begins" in shot:  # half from the side, so that both the face and the movement can be read
                solo.facing = 42
                solo.ahead = Vector((math.sin(math.radians(solo.facing)), -math.cos(math.radians(solo.facing)), 0))
        for index, (name, actor) in enumerate(self.actors.items()):
            mark = shot.get("marks", {}).get(name)
            if mark:
                actor.place = Vector((mark["x"], mark["y"], 0))
                actor.facing = mark["yaw"]
            elif len(self.actors) > 2:
                actor.place = Vector(((index - (len(self.actors) - 1) / 2) * .92, 0, 0))
                actor.facing = -22 if actor.place.x > 0 else 22
            actor.ahead = Vector((math.sin(math.radians(actor.facing)), -math.cos(math.radians(actor.facing)), 0))
        for action in shot["actions"]:
            if action["move"] in ATTACKS and len(self.actors) > 2 and not shot.get("begins"):
                attacker = self.actors[action["who"]]
                delta = self.actors[action["target"]].place - attacker.place
                if delta.length > .001:
                    attacker.ahead = delta.normalized()
                    attacker.facing = math.degrees(math.atan2(delta.x, -delta.y))
        self.catalogue = catalogue
        self._stage(catalogue)
        if shot.get("direction_notes", {}).get("aerial"):
            attack = next(a for a in attacks if a.get("target"))
            apex = attack["start"] + entry_of(attack)["contact"]
            for actor in self.actors.values():
                actor.apex = apex
            for _, point in self.hits:
                point.z += flight_height(0)
        self.times = times = [freeze(quick(n / FPS, self.slow), self.stops) for n in range(self.whole)]
        self.directed_fight = fight and "begins" in shot and shot.get("direction_notes")
        for _ in range(3 if "begins" not in shot else 6):
            for actor in self.actors.values():
                actor.act(times, self.touches)
            self._apart(times)
            for actor in self.actors.values():
                actor.follow(times)
            if self.directed_fight:
                self._look(times)
            if not self._correct(times):
                break
        if "begins" in shot and not self.directed_fight:
            self._heads_apart(times)
            self._look(times)
        if self.directed_fight:
            for i, (frame, actor, _, target, limb, blunt, _, _, armed) in enumerate(self.aimed):
                if frame < len(times) and not armed:
                    actor.stand(times[frame], actor.poses[frame])
                    self.hits[i] = self.hits[i][0], actor.contact_tip(times[frame], limb, blunt, target)
        for actor in self.actors.values():
            actor.first = self.first
        self.speaker = self.actors[shot.get("speaker", shot["focus"][0])] if shot["line"] else None
        self.acting = catalogue["directions"].get(shot["direction"])
        if self.speaker and self.acting:  # how much the body talks along: not while it does something else, and without a jump in between
            free = [self._gestures(body, pose) for body, pose in zip(times, self.speaker.poses)]
            self.talks = smooth(np.array(free, float)[:, None], .14)[:, 0]
        self.expressions = {i: catalogue["directions"][d]["face"] for i, d in shot.get("expressions", {}).items()}
        self.mouth = json.loads((studio.folder / shot["mouth"]).read_text(encoding="utf-8"))["shapes"] if shot["mouth"] else {}
        self.fight = fight
        self.exchange = shot.get("exchange")
        self.cinematic = studio.cinematic
        self.trail = (flying.Slash(self.where) if studio.place else swing_arc(self.where)) if self.arcs else None
        self.letters = []
        if self.exchange:
            for number, colour in enumerate(("#fff4ce", "#86d9f9")):
                paper = mesh_object(f"Letter {number}", *box((0, 0, 0), (.19, .009, .125)), flat("Paper", linear(colour)), where=self.where)
                if self.cinematic:
                    self._envelope(paper, number)
                else:
                    seal = mesh_object(f"Seal {number}", *box((0, -.006, 0), (.035, .004, .035)), flat("Seal", linear("#a72b34")), where=self.where)
                    seal.parent = paper
                self.letters.append(paper)
        self.frame_fight = fight and "contact_cut" in shot["effects"] and shot["camera"] in ("low_side_track", "orbit", "wide_two")
        if "begins" in shot or self.frame_fight:
            words = shot.get("view")
            for actor in self.actors.values():
                actor.points, actor.frames = [], []
                actor.crown = CROWN.get((getattr(actor.person, "design", None) or {}).get("hair"), .15) if words else .15
            for n, body in enumerate(times):  # once more, as they will be drawn: the heads have turned, and the hands hold something
                self._stand(body, {name: dict(actor.poses[n]) for name, actor in self.actors.items()})
                for actor in self.actors.values():
                    actor.points.append(actor.outline(body))
                    if words:
                        actor.frames.append(actor.snapshot(body))
            if studio.place and words:
                self.hits = sorted([*self.hits, *self._kicks()], key=lambda one: one[0])
        self.moods, self.sights = self._feelings() if "faces" in shot else ({}, {})
        self._film()
        for number in range(-min(self.first, 14), 0):  # hair and cloth are already in motion when this shot starts
            self.frame(number)

    def refilm(self, bare=False, **words):
        """The same action once more, filmed in other words: `view`, `light` and `focus`. The bodies do not have to be worked out again. bare: without anything that flies, for a quick look."""
        if self.unseen:
            self.unseen.hide(False)
        for thing in self.around:
            self._throw_away(thing)
        self.unseen, self.note, self.shot = None, None, {key: value for key, value in {**self.shot, **words}.items() if value is not None or key not in words}
        self._film(bare)

    def _film(self, bare=False):
        """Everything that depends on how the shot is filmed: the camera, what stands in its way, the light, and what flies."""
        studio, shot, there = self.studio, self.shot, set(self.where.objects)
        moment = self.hits[0][0] if self.hits else shot["line_start"]
        self.jolts = [hit[0] for hit in self.hits] or [moment]
        if "begins" in shot or self.frame_fight:
            render, words = studio.scene.render, shot.get("view")
            self.look = self._words(shot, moment, render.resolution_x / render.resolution_y) if words else None
            self.look = self.look or Framing(shot, self.actors, shot["focus"], moment, render.resolution_x / render.resolution_y,
                                             lambda move: (ACTIONS.get(move) or self.catalogue["moves"][move])["kind"])
        else:
            self.look = camera_plan(shot["camera"], self.actors, shot["focus"], self.length, moment, bool(studio.setting) or hasattr(self.actors[shot["focus"][0]].person, "span"))
        lead = self.actors[shot["focus"][0]]
        powered = next((a for a in shot["actions"] if a["move"] == "power_up"), None)
        # The light comes over the camera's shoulder, and in a talking shot from the side the speaker looks at.
        studio.sun.rotation_euler = (math.radians(50), 0, math.radians(studio.setting["sun"] if studio.setting else (34 * lead.ahead.x if shot["line"] else -10)))
        self.glow = (self.actors[powered["who"]], powered["start"] + .35 - self.first / FPS) if powered else (lead, shot["line_start"] if shot["line"] else 0)
        self.goal = self.softest = None
        self.deep, self.key = 4.0, None  # metres from the camera to the actors, and the way to a light of its own
        dusty = studio.place and "begins" in shot and "dust" in shot["effects"] and bool(self.hits or self._landings())
        waves = studio.place and "shock_ring" in shot["effects"]
        names = [name for name in shot["effects"] if not (name == "dust" and dusty or name == "shock_ring" and waves)]
        breaks = []
        if "ground_break" in shot["effects"]:
            parts = {name: actor.part for name, actor in self.actors.items()}
            for name, when in fall_events(parts, self.stops, self.whole / FPS):
                n = math.ceil(round(drawn(when, self.slow) * FPS, 4))
                if self.first <= n < self.first + shot["frames"]:
                    centre = Vector(self.actors[name].points[n][2].mean(0))
                    breaks.append(((n - self.first) / FPS, centre))
        breaks.sort(key=lambda event: event[0])
        self.debris = [(shot["seed"]+i, centre.x, centre.y) for i, (_, centre) in enumerate(breaks)]
        ground = studio.setting["ground"] if studio.setting and ("begins" in shot or breaks or shot.get("settled_ground")) else None
        if ground and studio.setting.get("surface") == "grass" and (breaks or shot.get("settled_ground")):
            ground = "#836654"  # earth below the turf, including in later shots
        landings = breaks or (self._landings() if "begins" in shot else ())
        reveal = isinstance(self.look, Framing) or (self.directed_fight and isinstance(self.look, View)
                  and self.look.view["show"] == "all" and self.look.view["size"] == "whole")
        self.landing = breaks[-1] if breaks and self.frame_fight and reveal and breaks[-1][0] > moment else None
        shine = shot.get("shine", False)
        if studio.place:
            self.moon = self._moon()
            studio.place.dress(*self._for_the_set(), shot["seed"], self.moon, beams=not studio.place.plan.get("painted") or shine)
            self._light()
        dark = bool(studio.place and studio.place.dark)
        self.effects = Effects({**shot, "effects": [] if bare else names}, self.where, self._felt(self.hits), lead.root(0) + Vector((0, 0, .9)),
                               self.glow[0].person, studio.camera, ground, self._felt(landings), dark=dark,
                               dry=layout.dry(studio.place.plan) if studio.place else None, breaks=self._felt(breaks))
        self.swarms = self._swarms(dusty, waves) if (studio.place or shot.get("shows")) and not bare else []
        self.around = [thing for thing in self.where.objects if thing not in there]  # what was made for this way to film it
        set_tone(studio.scene, (shot.get("light") or {}).get("tone", "none"), dark, shine)
        chance = random.Random(shot["seed"])
        self.blinks = {name: [t for t in np.cumsum([chance.uniform(1.2, 3.8) for _ in range(12)])] for name in self.actors}

    def _moon(self):
        """Black shapes stand in front of the moon or the sun: (its way, how many degrees it is large). It may leave its place for this one shot, as in drawn films."""
        place = self.studio.place
        if (self.shot.get("light") or {}).get("from") != "silhouette" or place.mood.disc == "none" or place.plan["space"] in layout.INDOORS or not isinstance(self.look, View):
            return None
        at, target, fov = self.look(self.length / 2)
        frames = [one.frames[self.first + self.shot["frames"] // 2] for one in self.look.seen]
        ways = np.array([(now["head"] * .7 + now["hips"] * .3 - np.array(at)) for now in frames])
        ways /= np.linalg.norm(ways, axis=1, keepdims=True)
        middle = ways.mean(0) / np.linalg.norm(ways.mean(0))
        apart = max(math.degrees(math.acos(max(-1, min(1, float(way @ middle))))) for way in ways)
        size = min(.26 * fov, max(.11 * fov, .75 * apart + 2))
        middle[2] = max(middle[2], math.sin(math.radians(.45 * size)))
        return tuple(middle / np.linalg.norm(middle)), size

    def _light(self):
        """The actors take the light of their place, and the shot says from where it comes."""
        place, half = self.studio.place, self.length / 2
        at, target, fov = self.look(half)
        self.deep = (Vector(at) - Vector(target)).length
        turned = look_from(at, target).to_3x3()
        right, up, ahead = (np.array(turned.col[i]) * (1 if i < 2 else -1) for i in range(3))
        middle = self._middle(round(half * FPS))
        way, count, colour = place.source(middle, ahead) if self.moon is None else (np.array(self.moon[0]), 1.25, None)
        light = place.light if colour is None else lighting.Light(place.light.key, place.light.shade, place.light.feet, colour, place.light.much, place.light.lamp)
        self.lit = (self.shot.get("light") or {}).get("from", "natural")
        values = lighting.shot_values(light, self.lit, (right, up, ahead), fov, (way, count), self._facing(round(half * FPS)), tuple(self.studio.sun.rotation_euler.to_matrix().col[2]))
        lighting.set_values(values, [actor.person.cheeks for actor in self.actors.values() if hasattr(actor.person, "cheeks")])
        self.key = Vector(values["key way"]) if "key way" in values else None

    def _facing(self, number):
        """The way in which the one whom the picture is about looks."""
        lead = getattr(self.look, "lead", None)
        return lead.frames[self.first + number]["face"] if lead is not None and getattr(lead, "frames", None) else None

    # How large a point far behind the actors gets in the picture, as a share of its width.
    SOFT = {"detail": .030, "face": .024, "half": .014, "whole": .0055, "far": .0022}

    def _sharp(self, camera, number, view, fov):
        """What is sharp, and how soft everything in front of it and behind it is. The focus can go from one thing to another."""
        look_, here, eye, ahead = self.look, self.first + number, view.translation, -(view.to_3x3().col[2])
        deep = lambda spot: max(.12, float((Vector(spot) - eye) @ ahead))
        word, size = (self.shot.get("light") or {}).get("focus", "natural"), look_.view["size"]
        dof, share = camera.data.dof, self.SOFT[size] * {"deep": 0, "soft": 1.8}.get(word, 1)
        dof.use_dof = share > 0
        if not share:
            return
        lead = look_.lead.frames[here]
        spots = [look_._part(here)[0]] if look_.view["show"] in PARTS else [one.frames[here]["eyes"] for one in look_.seen]
        near, far = min(map(deep, spots)), max(map(deep, spots))
        sharp = 2 / (1 / near + 1 / far)
        share = min(share, self._readable(sharp))
        if far - near > .05:  # everybody who is seen stays sharp enough
            share = min(share, .0026 / ((far - sharp) / far))
        goal = {"to_partner": look_.other.frames[here]["eyes"] if look_.other else None, "to_thing": lead["thing"].mean(0) if lead["thing"] is not None else None, "to_distance": eye + ahead * 9}.get(word)
        if goal is not None and self._goes_there(goal):  # it moves in the middle of the shot, a third of a second or longer
            long = min(.8, max(.35, self.length * .25))
            much = max(0.0, min(1.0, (number / FPS - self.length * .5) / long + .5))
            much = much * much * (3 - 2 * much)
            here_ = deep(lead["eyes"])
            sharp = 1 / ((1 - much) / here_ + much / deep(goal))
            share = min(self.SOFT[size] * 1.3, .008 * here_ / max(.01, abs(sharp - here_)))  # whoever is no longer sharp can still be recognised
        lens = camera.data.sensor_width / 2 / math.tan(math.radians(fov) / 2)
        dof.focus_distance = sharp
        dof.aperture_fstop = max(.05, lens ** 2 / (share * camera.data.sensor_width * max(1.0, sharp * 1000 - lens)))
        dof.aperture_blades = 7

    def _readable(self, sharp):
        """How soft the background may be, so that a hand or a blade that comes at the audience still is one. It is the same for the whole shot."""
        if self.softest is None:
            nearest = 9.0
            for n in range(0, self.shot["frames"], 2):
                at, target, fov = self.look(n / FPS)
                back, wide = look_from(at, target).inverted(), math.tan(math.radians(fov) / 2)
                for one in self.look.seen:
                    now = one.frames[self.first + n]
                    hands = [now["limbs"][name] for name in ("lh", "rh") if name in now["limbs"]]
                    blade = [hands[-1] + (corner - hands[-1]) * share for corner in now["thing"] for share in (.25, .5, .75, 1)] if hands and now["thing"] is not None else []
                    for spot in [*hands, *blade]:
                        x, y, z = back @ Vector(spot)
                        if .16 < -z and abs(x) < -z * wide * 1.1 and abs(y) < -z * wide * .65:
                            nearest = min(nearest, -z)
            self.softest = .016 / max(.05, sharp / nearest - 1)
        return self.softest

    def _goes_there(self, goal):
        """Whether the thing to which the focus goes is in the picture at all. It is asked once, in the middle of the shot."""
        if self.goal is None:
            at, target, fov = self.look(self.length * .6)
            spot, wide = look_from(at, target).inverted() @ Vector(goal), math.tan(math.radians(fov) / 2)
            down = (Vector(target) - Vector(at)).normalized().z < -.24  # whoever looks down sees the ground, and nothing far away
            self.goal = -spot.z > .6 and abs(spot.x) < -spot.z * wide and abs(spot.y) < -spot.z * wide * .6 and not (down and self.shot["light"]["focus"] == "to_distance")
        return self.goal

    # --- what flies ---

    def _swarms(self, dusty=False, waves=False):
        """Everything small that flies in this shot: the air of the place, the effects that were made for this film, breath in the cold, and what feet kick up.
        dusty, waves: the shot has the dust or the shock ring of the catalogue, which belong to a fall or a blow."""
        place, shot, made = self.studio.place, self.shot, []
        looks = [self.look(self.length * share) for share in (0, .5, 1)]
        ways = [math.atan2(b[0] - a[0], b[1] - a[1]) for a, b, _ in looks]
        turns = math.degrees(max(abs((w - ways[1] + math.pi) % (2 * math.pi) - math.pi) for w in ways))
        stage = ((math.sin(ways[1]), math.cos(ways[1])), max(fov for *_, fov in looks), turns)
        light = place.light if place else lighting.Light()
        more = {"bright": tuple(.62 * a + .38 * b for a, b in zip(light.key, light.shade)), "floor": place.relief if place else None, "stage": stage}
        for row in (place.plan.get("air") or []) if place else []:
            made.append((row, {"dry": layout.dry(place.plan)}))
        for one in shot.get("shows", []):
            row, who = one["effect"], self.actors.get(one["who"]) or next(iter(self.actors.values()))
            start, hits = one["start"], self._struck(row["shape"], who, one["start"]) if row["at"] == "hit" else ()
            if row["at"] == "feet" and row["moves"] == "bursts":  # with every step, and not only once
                hits = [(t, spot) for t, spot in self._steps(who) if t >= start - .05]
                if not hits:
                    continue
            face = {"scale": .55 * who.size, "clear": .28} if row["shape"] == "puff" and row["at"] in ("mouth", "eyes", "head") else {}  # breath, and no cloud in front of a face
            made.append((row, {"start": start, "hits": hits, "scale": who.size * (.5 if row["at"] == "feet" and hits else 1), "track": None if row["at"] in ("air", "ground", "hit") else self._anchor(row["at"], who, row["shape"] != "ribbon"), **face}))
        made += self._natural() if place else []
        if dusty and not any(one["effect"]["at"] == "hit" and one["effect"]["shape"] in ("puff", "shard") for one in shot.get("shows", [])):
            pale = [.36 * a + .64 * b for a, b in zip(linear(self.studio.setting["ground"]), (.78, .75, .70))]  # the ground, but dry and light: red dust would look like something else
            who = next(iter(self.actors.values()))
            fractures = self.effects.fractures if STYLE.get("directed") else []
            dust = dict(PLAIN, name="dust", colour=tuple(.68*c for c in pale), second=tuple(pale),
                        amount="some", size="normal")
            hits = self._struck("puff", who, 0.0)
            if fractures:
                dust.update(plume=True, colour=tuple(.27*c for c in pale), size="huge")
                hits = [(self.on_film(time), obj.location.copy()) for time, _, obj in fractures]
            made.append((dust, {"hits": hits, "scale": max(one.size for one in self.actors.values())}))
        if waves and not any(one["effect"]["shape"] == "ring" for one in shot.get("shows", [])):
            wave = {**PLAIN, "name": "shock ring", "shape": "ring", "moves": "waves",
                    "colour": "#e8f0ff", "second": "#ffffff", "glows": True, "size": "large",
                    "broken": bool(shot.get("direction_notes"))}
            made.append((wave, {"hits": self._struck("ring", next(iter(self.actors.values())), 0.0)}))
        return [flying.Swarm(row, self.where, (shot["seed"] * 31 + n * 7919) % 2 ** 31, self.length, **{**more, **(self._slowly(kinds) if self.slow else kinds)}) for n, (row, kinds) in enumerate(made)]

    def _felt(self, events):
        """[(film time, place)] in the time of the world."""
        return [(self.world(t), spot) for t, spot in events] if self.slow else events

    def _slowly(self, kinds):
        """What flies in slow motion knows only the time of the world."""
        change = {"start": self.world, "hits": self._felt, "moments": lambda times: [self.world(t) for t in times],
                  **dict.fromkeys(("track", "push"), lambda place: place and (lambda t: place(self.on_film(t))))}
        return {name: change[name](value) if name in change else value for name, value in kinds.items()}

    def _struck(self, shape, who, start):
        """[(film time, place)] where something bursts: where the blow lands, or for dust and splinters rather where somebody comes down."""
        dusty = shape in ("puff", "shard", "leaf", "flake", "petal", "paper", "feather", "drop")
        blows, own, all_ = [(t, spot) for t, spot in self.hits], *(self._along(self._landings(one), dusty) for one in (who, None))
        order = (own, self._ground_hit(who), all_, blows) if dusty else (blows, own, all_)
        for late in (True, False):  # rather what happens after the effect was called for
            for found in order:
                found = [one for one in found if not late or one[0] > start - .3]
                if found:
                    return found
        now = max(0.0, start)
        return [(now, Vector(self._anchor("body", who)(now)[0]))]

    def _ground_hit(self, who):
        """[(film time, place)] where a weapon that has missed crashes into the ground, or nothing."""
        if not self.hits or not getattr(who, "frames", None) or not who.holder.weapon():
            return []
        out = []
        for t, _ in self.hits:
            n = round(t * FPS) + self.first
            low = [(float(who.frames[k]["thing"][:, 2].min()), k) for k in range(max(0, n), min(len(who.frames), n + 12)) if who.frames[k]["thing"] is not None]
            if low and min(low)[0] < .42 * who.size:
                k = next(k for z, k in low if z < min(low)[0] + .06)
                corner = who.frames[k]["thing"][who.frames[k]["thing"][:, 2].argmin()]
                out.append(((k - self.first) / FPS, Vector((corner[0], corner[1], .05 + (self.studio.place.relief(corner[0], corner[1]) if self.studio.place and self.studio.place.relief else 0)))))
        return out

    def _kicks(self):
        """[(film time, place)] at which a foot or a bat meets a ball. It is as strong a moment as a blow."""
        out = []
        for actor in self.actors.values():
            for act in actor.part.acts:
                n = next((n for n, body in enumerate(self.times) if body >= act["start"] + act["entry"]["release"]), None) if act["move"] in ("kick_ball", "overhead_kick", "bat") else None
                if n is not None:
                    now = actor.frames[n]
                    spot = now["limbs"].get("rf", now["hips"]) if act["move"] != "bat" or now["thing"] is None else now["thing"].mean(0)
                    out.append(((n - self.first) / FPS, Vector(spot)))
        return out

    def _along(self, falls, whole=True):
        """Somebody who falls lies there with the whole body: the places of head, hips and feet on the ground instead of the middle. whole: False for the hips alone."""
        out, ground = [], lambda x, y: Vector((x, y, .05 + (self.studio.place.relief(x, y) if self.studio.place and self.studio.place.relief else 0)))
        for t, spot in falls:
            n = min(self.whole - 1, max(0, round(t * FPS) + self.first))
            actor = min(self.actors.values(), key=lambda one: (Vector(one.points[n][2].mean(0)) - spot).length)
            now = actor.frames[n] if getattr(actor, "frames", None) else None
            if now is None or now["head"][2] > .6 * actor.size:  # it has jumped, and stands
                out.append((t, ground(*spot[:2])))
                continue
            feet = [now["limbs"][name] for name in ("lf", "rf") if name in now["limbs"]] or [now["hips"]]
            out += [(t, ground(*place[:2])) for place in ((now["head"], now["hips"], np.mean(feet, 0)) if whole else (now["hips"],))]
        return out

    def _anchor(self, at, actor, along=False):
        """Places on a body or on what it holds, as a function of the film time. along: the whole blade of a weapon, and not only its tip."""
        def of(now):
            limbs, up = now["limbs"], np.array((0, 0, 1.0))
            if at in ("hands", "feet"):
                spots = [limbs[name] for name in (("lh", "rh") if at == "hands" else ("lf", "rf")) if name in limbs]
                if spots:
                    return spots
            if at == "thing" and now["thing"] is not None:
                if now["blade"] is None:
                    return [now["thing"].mean(0)]
                return list(now["blade"]) if along else [now["blade"][-1]]
            if at == "mouth":
                return [now["head"] + now["face"] * .12 * now["big"] - up * .05 * now["big"]]
            if at == "eyes":
                aside = np.cross(now["face"], up) * .034 * now["big"]
                return [now["eyes"] - aside, now["eyes"] + aside]
            if at == "head":
                return [now["head"] + up * .08 * now["big"]]
            return [(now["chest"] + now["hips"]) / 2]

        def track(t):
            here = min(len(actor.frames) - 1.001, max(0.0, t * FPS + self.first))
            a, b, c, d = (np.array(of(actor.frames[min(len(actor.frames) - 1, max(0, int(here) + n))])) for n in (-1, 0, 1, 2))
            if not a.shape == b.shape == c.shape == d.shape:
                return b
            u = here % 1  # a smooth curve through the places of the frames
            return .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3)
        if not getattr(actor, "frames", None):
            return lambda t: np.array([(actor.place.x, actor.place.y, 1.1 * actor.size)])
        return track

    def _steps(self, actor):
        """[(film time, place)] at which a foot comes down in a fast walk or a run."""
        frames = getattr(actor, "frames", None)
        return [(n / FPS, spot + (0, 0, .03)) for foot in ("lf", "rf") for n, spot, run in flying.step_moments(frames, self.first, self.shot["frames"], foot)] if frames else []

    def _natural(self):
        """What happens by itself: breath that one sees in the cold, and snow, sand, leaves or water under fast feet."""
        plan, made = self.studio.place.plan, []
        ground = self.studio.setting["ground"]
        kinds = {"snow": ("flake", "#f2f6ff", "normal"), "sand": ("puff", ground, "small"), "earth": ("puff", ground, "small"), "gravel": ("puff", ground, "small"), "leaves": ("leaf", ground, "small"), "water": ("drop", "#dcecff", "normal")}
        kind = ("drop", "#cfe0f4", "small") if self.studio.place.wet else kinds.get(plan["floor"])
        for name, actor in self.actors.items():
            frames = getattr(actor, "frames", None)
            if not frames:
                continue
            own = any(one["effect"]["at"] == "feet" and one["effect"]["moves"] == "bursts" and one["who"] == name for one in self.shot.get("shows", ()))
            if kind and not own:
                steps = self._steps(actor)
                if steps:
                    made.append(({**PLAIN, "name": f"steps of {name}", "shape": kind[0], "colour": kind[1], "second": kind[1], "size": kind[2], "speed": "slow"}, {"hits": steps, "scale": .7 * actor.size}))
            cold = (plan["snow"] > .25 or plan["floor"] in ("snow", "ice")) and plan["space"] not in layout.INDOORS
            if cold and not getattr(actor.person, "metal", False) and name in self.shot["focus"]:
                talks = lambda t: actor is self.speaker and self.shot["line_start"] <= t <= self.shot["line_start"] + 6 and self._loud(t) > .05
                moments = [t for t in np.arange(-.8, self.length, .085) if talks(t) or (t + self.first / FPS + .9 * len(made)) % 2.7 < .70]
                if moments:
                    small = min(actor.size, getattr(actor.person, "height", 9.0) / 1.65)  # the breath of a fox is as small as the fox
                    push = lambda t, frames=frames, small=small: frames[min(len(frames) - 1, max(0, round(t * FPS) + self.first))]["face"] * .55 * small
                    made.append(({**PLAIN, "name": f"breath of {name}", "moves": "streams", "at": "mouth", "amount": "some", "speed": "slow"}, {"track": self._anchor("mouth", actor), "scale": .52 * small, "clear": .22, "moments": moments, "push": push}))
        return made

    def _middle(self, number):
        """Where the actors of the picture are, at the height of the chest."""
        spots = []
        for name, actor in self.actors.items():
            if name in self.shot["focus"] or len(self.actors) < 3:
                spots.append(actor.frames[self.first + number]["chest"] if getattr(actor, "frames", None) else np.array((actor.place.x, actor.place.y, 1.2 * actor.size)))
        return np.mean(spots, 0) if spots else np.array((0.0, 0.0, 1.2))

    def _for_the_set(self):
        """What the stage hands have to know: where the camera is and looks, what of the actors must be seen, and where bodies are."""
        eyes, looks, spots, fovs, count = [], [], [], [], self.shot["frames"]
        render = self.studio.scene.render
        for number in sorted({round(f * (count - 1) / 14) for f in range(15)}):
            at, target, fov = self.look(number / FPS)
            notes = self.shot.get("direction_notes")
            if (self.frame_fight and notes and "camera" not in notes.get("locks", ())
                    and not any(cut["start"] <= number < cut["end"] for cut in notes.get("inserts", []))):
                at, target, fov, _ = self._fight_camera(number, (at, target, fov, 0.))
            turned = look_from(at, target).to_3x3()
            eyes.append(np.array(at)), looks.append(tuple(np.array(turned.col[i]) * (1 if i < 2 else -1) for i in range(3))), fovs.append(fov)
            seen = getattr(self.look, "seen", None) or [actor for name, actor in self.actors.items() if name in self.shot["focus"] or len(self.actors) < 3] or list(self.actors.values())
            points = []
            for actor in seen:
                now = actor.frames[self.first + number] if getattr(actor, "frames", None) else None
                if now:
                    points += [now["head"], now["chest"], now["hips"], now["head"] + (0, 0, .10 * now["big"]), *now["limbs"].values()][: 4 if len(now["limbs"]) < 4 else 8]
                else:
                    foot, _ = actor.where((self.first + number) / FPS) if hasattr(actor.part, "acts") else (actor.place, 0)
                    points += [np.array((foot[0], foot[1], z * actor.size)) for z in (1.62, 1.25, .95, .55)]
            if isinstance(self.look, View) and self.shot["view"].get("show") in PARTS:
                points.insert(0, self.look._part(self.first + number)[0])
            spots.append(np.array(points))
        ways = []
        for actor in self.actors.values():
            for number in range(0, count, 3):
                now = actor.frames[self.first + number] if getattr(actor, "frames", None) else None
                if now:
                    down = float(now["hips"][2] < .45 * actor.size)
                    ways.append(np.concatenate([np.insert(now["bones"][k], 3, down * (now["bones"][k][:, 2] < .7), 1) for k in (0, 1)]))
                else:
                    ways.append(np.array([(actor.place.x, actor.place.y, z * actor.size, 0) for z in (.1, .5, .9, 1.3, 1.6)]))
        return eyes, looks, spots, np.concatenate(ways) if ways else np.zeros((0, 4)), max(fovs), render.resolution_x / render.resolution_y

    def _words(self, shot, moment, aspect):
        """The camera that is described in words, or None if no place fits them."""
        try:
            look = View({**shot, "struck": self.hits, **({"seen_at": self.seen_at} if self.slow else {})}, self.actors, shot["focus"], moment, self.studio.walls(), aspect)
        except NoPlace as error:
            self.note = f"No place for the camera fits these words, because {error}. A simple camera is used."
            return None
        if look.through:  # nobody sees their own face
            look.through.hide(True, next(name for name, one in self.actors.items() if one is look.through))
            self.unseen = look.through
        return look

    def _envelope(self, paper, number):
        from people import ball, join, tube

        def detail(name, mesh, shade):
            obj = mesh_object(name, *mesh, flat(name, linear(shade)), where=self.where)
            obj.parent = paper

        def flap(y, bottom):
            return [(-.095, y, .0625), (0, y, bottom), (.095, y, .0625)], [(0, 1, 2)]

        detail("Envelope seams", join([tube([(s * .095, -.005, -.062), (0, -.005, .018)], [.00085] * 2, 6)
                                        for s in (-1, 1)]), "#c19d78" if not number else "#457aa6")
        detail("Fold shadow", flap(-.006, -.025), "#d7ad82" if not number else "#467999")
        detail("Fold", flap(-.0065, -.019), "#fffbea" if not number else "#b7eafa")
        detail("Wax", ball((0, -.009, -.01), (.018, .005, .018), 28), "#812536")
        detail("Seal rim", ball((0, -.010, -.009), (.016, .005, .016), 28), "#cc4350")
        detail("Impression", ball((0, -.012, -.009), (.012, .004, .012), 28), "#972539")
        detail("Embossed star", ([(0, -.017, .0005), (-.005, -.017, -.009),
                                  (0, -.017, -.0185), (.005, -.017, -.009)], [(0, 1, 2, 3)]), "#ffbf76")

    def _direct(self, name, actor, pose, face, t):
        mark = self.shot.get("marks", {}).get(name, {})
        look = mark.get("look")
        if (not self.performance and not look and not self.exchange and not self.fight
                and name in self.expressions and actor is not self.speaker and not actor.part.acts):
            # A silent reaction starts in the eyes, then settles into the head and shoulders.
            # Leave authored actions, sightlines and contact poses alone.
            timing = min(.85, self.length * .70)
            def ease(delay, span):
                u = min(1, max(0, (t / timing - delay) / span))
                return u * u * (3 - 2 * u)
            goal = {"smile_soft_eyes": (-4, 6, 7), "low_brows_eyes_down": (10, -5, -9),
                    "hard_brows_tight_mouth": (5, -3, 11), "wide_eyes": (-6, 2, -8)}.get(face["face"])
            if goal:
                pitch, tilt, yaw = goal
                lead, follow = ease(.06, .24), ease(.21, .68)
                pose["nod"] += pitch * follow + 3 * math.sin(follow * math.pi)
                pose["tilt"] += tilt * ease(.26, .74)
                pose["look"] += yaw * follow
                pose["twist"] += yaw * .36 * ease(.4, .85)
                face["look"] = (lead - .78 * follow) * math.copysign(.79, yaw)
                face["strength"] = .12 + .88 * ease(.15, .80)
                if face["face"] == "wide_eyes":
                    face["gap"] = .34 * lead - .19 * ease(.54, .46)
        if look:
            delta = self.actors[look].place - actor.place
            yaw = math.degrees(math.atan2(delta.x, -delta.y))
            turn = (yaw - actor.facing + 180) % 360 - 180
            pose["look"] = max(-58, min(58, turn))
            face["look"] = max(-1, min(1, turn / 45))
        if not self.exchange:
            return
        pair = (self.exchange["giver"], self.exchange["receiver"])
        if name not in pair:
            return
        # Reach with the near hand. The envelopes trade sides at the centre of the gesture.
        amount = math.sin(math.pi * t / self.length) ** 2
        for hand in ("lh", "rh"):
            high = (hand == "rh") == (name == pair[0])
            reach = (.02, .87 if high else .78, -.18 if high else -.48)
            pose[hand] = tuple(a + (b - a) * amount for a, b in zip(pose[hand], reach))
        face["open_hand"] = amount

    def _letters(self, t):
        giver, receiver = (self.actors[self.exchange[key]].person for key in ("giver", "receiver"))
        f = max(0, min(1, (t / self.length - .42) / .16))
        f = f * f * (3 - 2 * f)
        for i, paper in enumerate(self.letters):
            start, end = (receiver, giver) if i else (giver, receiver)
            first = start.point("rightHand")
            last = end.point("leftHand")
            paper.location = first.lerp(last, f) + Vector((0, -.048, .018))
            paper.rotation_euler.y = (.22 - .44 * f) * (1 - 2 * i)

    def _stage(self, catalogue):
        """Adds every action at its moment. Whoever goes to somebody, touches or strikes them first has to know where they are by then."""
        self.stops, self.hits, self.arcs, self.touches, self.aimed = [], [], [], [], []
        self.contact_angles = {}
        blows, _ = fight(self.shot, {name: move.get("reaction") for name, move in catalogue["moves"].items()})
        self.slow = slowed(self.shot["actions"], blows)  # where a big moment is drawn out
        notes = self.shot.get("direction_notes") or {}
        if (blows and notes and not self.shot.get("take") and not self.shot.get("holds")
                and not {"marks", "pose"}.intersection(notes.get("locks", ()))
                and all(a["move"] in ("block","dodge") or
                        (ACTIONS.get(a["move"], {}).get("kind") == "attack" and not ACTIONS[a["move"]].get("armed")
                         and not a.get("how"))
                        for a in self.shot["actions"])
                and not any(b["reaction"] in ("thrown_back","knockdown","swept") for b in blows)):
            # Never layer a recovery over a choreographed fall or a custom move.
            for actor in self.actors.values():
                actor.recover = getattr(actor.person, "impact", False)
            last = blows[-1]
            receiver = self.actors[last["action"]["target"]]
            if (receiver.recover and last["reaction"] in ("hit_light", "hit_heavy")
                    and self.length-last["time"] > 1.28 and not notes.get("aerial")):
                receiver.last_hit = last["moment"]
        events = [(blow["moment"], 0, n, blow) for n, blow in enumerate(blows)] + [(action["start"], 1, n, action) for n, action in enumerate(self.shot["actions"])]
        for _, kind, _, what in sorted(events, key=lambda event: event[:3]):
            self._begin(what) if kind else self._strike(what, blows)
        for actor in self.actors.values():
            actor.part.settle()

    def world(self, t):
        """Film time as the world feels it. In slow motion hair, rain, sparks and bodies are slow. Only the camera and the voice go on as ever."""
        late = self.first / FPS
        return quick(t + late, self.slow) - late if self.slow else t

    def on_film(self, t):
        """The film time at which the world is that far."""
        late = self.first / FPS
        return drawn(t + late, self.slow) - late if self.slow else t

    def seen_at(self, body):
        """The film time at which bodies are that far in their action. Used by the camera of a shot in slow motion."""
        return (next((n for n, now in enumerate(self.times) if now >= body), self.whole) - self.first) / FPS

    def _partner(self, action):
        """The other one, if the action needs somebody: its target, or whoever is nearest."""
        mine, wish = self.actors[action["who"]], (action.get("how") or {}).get("to")
        if action.get("target"):
            return self.actors[action["target"]]
        others = [actor for actor in self.actors.values() if actor is not mine]
        needed = wish in ("partner", "away", "out") or entry_of(action).get("close")
        return min(others, key=lambda other: (other.place - mine.place).length) if others and needed else None

    def _begin(self, action):
        """One action, with the direction and the distance that it needs."""
        actor, how, start = self.actors[action["who"]], action.get("how") or {}, action["start"]
        entry, to, other, more = entry_of(action), how.get("to"), self._partner(action), {}
        here, facing = actor.where(start)
        size = actor.person.leg * actor.person.scale / .895
        fronts = sum(max(0, getattr(one.person, "front", 0) - .15) for one in (actor, other) if one)  # a long body stays farther away
        way = there = None
        if other:
            there = other.where(start + (how.get("seconds") or 0) * .5)[0]
            way = there - here
            if to in ("away", "out"):
                way = -way
        if to in ("camera", "left", "right", "back"):
            turned = math.radians(facing)
            side = -.95 if ACTIONS.get(action["move"], {}).get("kind") == "acting" else 0  # who only acts still shows the face
            way = {"camera": Vector((.45 * math.copysign(1, math.sin(turned) or 1), -1, 0)), "left": Vector((-1, side, 0)), "right": Vector((1, side, 0)), "back": Vector((-math.sin(turned), math.cos(turned), 0))}[to]
        if way is not None and way.length > .05 and (not entry.get("face") and entry.get("turns", True)):
            more["face"] = actor.toward(way, start)
            if "gait" in entry and not (how.get("moving") and start <= 0):  # who runs already when the picture begins has turned round before
                more["wait"] = min(.45, abs(more["face"] - actor.part._heading(len(actor.part.acts) - 1)) / 420)
        if "gait" in entry:
            far = how.get("metres")
            if other and to == "partner":
                after = next((motion.apart(a["move"]) for a in self.shot["actions"] if a["who"] == action["who"] and a["start"] > start), None)
                far = max(0.0, (there - here).length - (after or 1.0) * (size + other.person.leg * other.person.scale / .895) / 2 - fronts - other.room_in_front())
            if how:
                more |= {"seconds": how.get("seconds") or entry.get("natural", 1.6), "metres": far}
                more["moving"] = to == "in" and start < .1 or bool(how.get("moving"))
                if to == "out" or how.get("moving"):  # it is still going on when the picture changes
                    more["seconds"] = None if start + more["seconds"] >= actor.part.length - .15 else more["seconds"]
        elif entry.get("close") and other:
            # Two who hug each other both go half of the way.
            both = next((a for a in self.shot["actions"] if a["who"] != action["who"] and self.actors[a["who"]] is other and entry_of(a).get("close") and abs(a["start"] - start) < .7), None)
            if both:
                early = min(start, both["start"])
                here, there = actor.where(early)[0], other.where(early)[0]
            gap = (there - here).length - entry["close"] * (size + other.person.leg * other.person.scale / .895) / 2 - fronts
            gap -= other.room_in_front()
            more["lunge"] = 0.0 if acting.LOW.get(actor.posture_now(), 0) else max(-.5, min(1.2, gap)) * (.5 if both else 1)  # nobody slides over the ground on a knee
        if how.get("moving"):
            more["moving"] = True
        wishes = action.get("how")  # without any it is one of the old moves
        if action["move"] in ("reach", "point", "pat") and to in ("partner", None) and other and wishes is not None:
            other.stand(start)
            low = actor.person.leg * actor.person.scale * {"kneel": .95, "knees": .85, "sit": .55}.get(actor.posture_now(), 1.45) - other.person.head_point().z
            if low > .45 * size:  # a hand for a small animal, or for somebody on the ground, goes down to them
                wishes = {**how, "to": "down"}
        act = actor.part.add(action["move"], start, wishes, **more)
        if to == "in" and act["metres"]:
            actor.place = actor.place - actor.ahead * act["metres"] if len(actor.part.acts) == 1 else actor.place
        if other and entry.get("touch") and entry.get("places") and has_hands(actor.person) and (action["move"] != "hug" or other.person.leg * other.person.scale < .75 * actor.person.leg * actor.person.scale or acting.LOW.get(other.posture_now())):
            self._bow(actor, other, act, start + entry.get("contact", 0))
        if other and "release" in entry:  # whatever is thrown or given goes to the one it is meant for
            act["goal"] = other

    def _bow(self, actor, other, act, moment):
        """Whoever touches somebody small bends down until the hand gets there."""
        beat = min(act["entry"]["places"], key=lambda one: abs(one[0] - moment + act["start"]))
        side, place = ("right", beat[2]) if beat[2] else ("left", beat[1])
        if not place:
            return
        rest, best = actor.person.rest, None
        long = ((rest[f"{side}LowerArm"] - rest[f"{side}UpperArm"]).length + (rest[f"{side}Hand"] - rest[f"{side}LowerArm"]).length) * actor.person.scale
        other.stand(moment)
        for much in range(0, 56, 8):
            act["bow"] = float(much)
            actor.stand(moment)
            goal = actor.holder._goal(place, side, [other], False)
            away = (goal[0] - actor.person.point(f"{side}UpperArm")).length if goal else 0
            if best is not None and away >= best[0]:
                break
            best = away, float(much)
            if away < long:
                break
        act["bow"] = best[1]

    def _strike(self, blow, blows):
        """Moves the attacker forward so far that the blow really touches, and lets the other one react at that moment."""
        action, moment, answer = blow["action"], blow["moment"], blow["answer"]
        attacker, defender = self.actors[action["who"]], self.actors[action["target"]]
        act = next(a for a in attacker.part.acts if a["move"] == action["move"] and a["start"] == action["start"])
        move = act["entry"]
        ahead = attacker.heading(moment)
        armed = bool(move.get("with_thing") and attacker.holder.thing and not attacker.holder.mouth)
        tip = lambda limb: attacker.tip(limb, armed)
        aimed = "guard" if answer == "block" and move["target"] != "knee" else move["target"]
        defender.stand(moment, {**defender.pose(moment), "side": 0} if answer != "dodge" else {**defender.part.sample("guard", 0), "fwd": defender.part.at(action["start"])["fwd"]})
        spot, deep = defender.target(aimed)
        limb = move["limb"]
        blunt = 0 if armed else TIP.get(limb, 0) * attacker.person.scale
        if not armed and aimed == "chest" and limb in ("lh","rh") and getattr(attacker.person, "impact", False):
            # The extended middle knuckle includes the radius of its last joint.
            blunt = .088 * attacker.person.shape["hand"] * attacker.person.scale
        if armed:
            attacker.holder.marks.append((moment, spot))
        attacker.stand(moment)
        above_hand = tip(limb).z - attacker.person.tip(limb).z if armed else 0
        if blow["hit"] or not move.get("library"):
            attacker.aims.append((action["start"], action["start"] + move["seconds"], limb, spot.z - above_hand))
        attacker.stand(moment)
        act["own"] = bool(move.get("library"))
        short = spot.z - tip(limb).z
        above = 0.0  # how far a creature in the air can come down to its target
        if hasattr(attacker.person, "mark"):
            above = max(0.0, attacker.part.at(moment)["up"]) + (.6 if attacker.person.stance in ("floating", "swimmer") else 0)
        if blow["hit"] and (short > .005 or above and short < -.005):  # too small to reach that high, so the blow becomes a leap
            act["rise"] = max(short / attacker.part.leg, -above)
            attacker.stand(moment)
        gap = (spot - tip(limb)).dot(ahead) - deep - blunt
        act["lunge"] = max(-2.5 if act["own"] else -.4, gap)
        if hasattr(attacker.person, "mark") or hasattr(defender.person, "mark"):
            attacker.stand(moment)
            bodies = sum(getattr(one.person, "front", 0) for one in (attacker, defender)) + .5
            act["back"] = max(0.0, bodies - (defender.person.world.translation - attacker.person.world.translation).dot(ahead))
        if limb != "jaw":  # teeth leave no trace in the air
            late = .12 if self.studio.place and not blow["hit"] else 0  # whoever misses swings on
            self.arcs.append((moment + late, blow["time"] + late, attacker, limb, armed))
        if self.shot.get("direction_notes") and "begins" in self.shot:
            for actor in (attacker, defender):
                if actor.part.person and (actor is attacker or blow["hit"] or self.shot["direction_notes"].get("aerial")):
                    actor.impulses.append((moment, actor is attacker, answer=="block" or not blow["hit"], limb, aimed))
        if not blow["hit"]:
            act["missed"] = True
            return
        self.touches.append(moment)
        self.stops.append((moment, move["stop"] / FPS))
        attacker.stand(moment)
        self.hits.append((blow["time"], tip(limb) + ahead * blunt))
        self.aimed.append((round(blow["time"] * FPS) + self.first, attacker, defender, aimed, limb, blunt, act, len(attacker.aims) - 1, armed))
        if blow["reaction"]:
            heavier = attacker.person.leg * attacker.person.scale / (defender.person.leg * defender.person.scale)
            defender.part.add(blow["reaction"], moment, push=max(.75, min(1.3, heavier)), face=defender.toward(-ahead, moment))
        fell = blow["reaction"] or next((a["move"] for a in self.shot["actions"] if a["who"] == action["target"] and abs(a["start"] - moment) < .05), "idle")
        if entry_of({"move": fell}).get("lands") and "begins" not in self.shot and not any(other["moment"] > moment for other in blows):
            attacker.part.relax = moment + .8  # it is over, and the winner lets the hands sink

    def _decent(self, t, at, target):
        """Nobody is filmed from the feet upwards. Whoever lies, rolls or lifts a leg is seen from the side and from above."""
        who = self.actors[self.shot["focus"][0]]
        if not who.part.person:
            return at, target
        seen = slice(self.first, self.first + self.shot["frames"])  # one place for the whole shot, so the camera does not travel because of this
        turned, lifted = who.tilted[seen].max(0)
        design = getattr(who.person, "design", {})
        careful = design.get("outfit") == "dress" or design.get("body") in ("girl", "boy")
        low = max(0.0, min(1.0, (.95 * who.size - who.high[seen].min()) / (.35 * who.size)))  # sitting or kneeling
        down = max(turned, low * .6 if careful else 0)
        if self.shot["camera"] in FACING and low > 0:
            at = Vector((at.x, at.y, max(at.z, who.head(t).z + .22 * who.size * low)))
        if self.shot["camera"] in FACING and down > 0:
            head = who.head(t)
            side = UP.cross(who.ahead).normalized()
            if side.y > 0 or abs(side.y) < .1 and side.x * at.x < 0:
                side = -side
            far = max(1.25 * who.size, (at - target).length)
            safe = head + (side * .80 + Vector((0, -1, 0)) * .35 + UP * .75).normalized() * far
            at, target = at.lerp(safe, down), target.lerp(head, down)
        if lifted > 0 and at.z < 1.1 * who.size and (careful or self.shot["camera"] in FACING):
            at = Vector((at.x, at.y, at.z + (1.1 * who.size - at.z) * lifted))
        return at, target

    # Where somebody looks who is told to: turned to the left, chin down, in degrees.
    AWAY = {"up": (0, -30), "down": (0, 32), "left": (52, 2), "right": (-52, 2), "forward": (0, 0)}

    def _look(self, times):
        """Everybody looks at the other one, or where the director says. The head goes first, and never farther than a neck can turn."""
        for actor in self.actors.values():
            other = min((one for one in self.actors.values() if one is not actor), key=lambda one: (one.place - actor.place).length, default=None)
            wanted, at = [], None
            for n, (body, pose) in enumerate(zip(times, actor.poses)):
                act = actor.part.act_at(body)
                entry = act["entry"] if act else {}
                if act and (act["move"] in ("look", "point", "reach") or "gait" in entry):
                    at = act["how"].get("to") if act["move"] != "turn" else None
                    at = "forward" if "gait" in entry and at != "partner" else at
                much = entry.get("gaze", 1) * max(0.0, 1 - tipped(pose) / 35) if act and body - act["start"] < entry["seconds"] + .2 or entry.get("stay") or entry.get("loop") else max(0.0, 1 - tipped(pose) / 35)
                if entry.get("hard") or "contact" in entry and not entry.get("touch"):
                    much *= .5
                yaw, chin = self.AWAY.get(at, (0, 0))
                if at == "around":
                    yaw, chin = 50 * math.sin(2 * math.pi * .45 * (body - act["start"])), 0
                elif at == "camera":
                    yaw = (-(actor.facing + pose["turn"]) + 180) % 360 - 180
                elif at not in self.AWAY and other:
                    way = Vector(other.tracks["head"][n]) - Vector(actor.tracks["head"][n])
                    yaw = (math.degrees(math.atan2(way.x, -way.y)) - actor.facing - pose["turn"] + 180) % 360 - 180
                    chin = math.degrees(math.atan2(-way.z, max(.25, math.hypot(way.x, way.y))))
                    much *= max(0.0, min(1.0, (125 - abs(yaw)) / 35))
                    if at == "away":
                        yaw, chin = yaw - math.copysign(58, yaw or 1), 10
                if "faces" in self.shot and act and act["move"] == "hug" and other and actor.part.person and other.part.person and body - act["start"] > .5 * entry["seconds"] / 2.2:  # two people who hold each other do not hide in each other: one looks over a shoulder, the smaller one lays a cheek on it
                    tall = max(-1.0, min(1.0, (actor.tracks["head"][n][2] - other.tracks["head"][n][2]) / (.12 * actor.size)))
                    wanted.append((-34 + (22 if tall > 0 else 30) * tall - pose["look"], 6 - (1 if tall > 0 else -10) * tall - pose["nod"]))
                    continue
                wanted.append((much * max(-62, min(62, yaw)), much * max(-34, min(44, chin))))
            for pose, (yaw, chin) in zip(actor.poses, smooth(np.array(wanted), .16)):
                pose["look"] += float(yaw)
                pose["nod"] += float(chin)

    def _heads_apart(self, times):
        """Two people who stand close together and bend over with laughter do not put their heads into each other: both stay more upright."""
        people = [actor for actor in self.actors.values() if actor.part.person and "head" in actor.tracks]
        if "faces" not in self.shot or len(people) != 2:
            return
        one, two = people
        acts = lambda actor, body: actor.part.act_at(body) is None or ACTIONS.get(actor.part.act_at(body)["move"], {}).get("kind") == "acting"  # whoever hugs or strikes comes close on purpose
        room, near = .200 * sum(actor.size * getattr(actor.person, "big", 1.0) for actor in people), np.zeros((len(times), 1))
        for n, body in enumerate(times):
            way = np.array(one.tracks["head"][n]) - np.array(two.tracks["head"][n])
            if abs(way[2]) < room and acts(one, body) and acts(two, body):
                near[n] = max(0.0, room - math.hypot(*way[:2]))
        if near.any():
            for n, missing in enumerate(smooth(near, .12)[:, 0]):
                for actor in people:
                    back = min(38.0, 1.25 * math.degrees(max(0.0, float(missing)) / 2 / (.55 * actor.size)))
                    actor.poses[n]["lean"] -= back
                    actor.poses[n]["nod"] -= .3 * back

    def _apart(self, times):
        """Keeps two people who go at each other from walking through each other."""
        people = [actor for actor in self.actors.values() if actor.part.person]
        for number, one in enumerate(people):
            for two in people[number + 1:]:
                ways = [two.ground(b) - one.ground(a) for a, b in zip(one.poses, two.poses)]
                if ways[0].dot(ways[-1]) < 0 and min(way.length for way in ways) < .5:
                    self._pass(one, two, ways, .34 * sum(p.person.leg * p.person.scale for p in (one, two)))
                    continue
                least = .30 * sum(p.person.leg * p.person.scale for p in (one, two))
                near = [min([least, *(.9 * act["entry"]["close"] * least / .54 for actor in (one, two) for act in [actor.part.act_at(body)] if act and act["entry"].get("close"))]) for body in times]
                hits = [times[frame] for frame, attacker, defender, *_ in self.aimed if frame < len(times) and {attacker, defender} == {one, two}]
                push = apart(one.poses, two.poses, times, [way.length for way in ways], near, hits)
                for actor, sign in ((one, -.5), (two, .5)):
                    left = UP.cross(actor.ahead)
                    for pose, way, much in zip(actor.poses, ways, push):
                        if much and way.length > 1e-4:
                            move = way.normalized() * (much * sign)
                            pose["fwd"] += move.dot(actor.ahead)
                            pose["side"] += move.dot(left) / actor.part.wide

    def _pass(self, one, two, ways, least):
        """Whoever goes past somebody makes a small bow around them, on the side of the camera. Nobody has to who leaps over them."""
        aside = UP.cross(ways[0].normalized())
        aside = -aside if aside.y > 0 else aside
        goer = max((one, two), key=lambda actor: (actor.ground(actor.poses[-1]) - actor.ground(actor.poses[0])).length)
        free = [tipped(a) > 40 or tipped(b) > 40 or max(a["up"], b["up"]) > .25 for a, b in zip(one.poses, two.poses)]
        room = np.array([[0.0 if over else math.sqrt(max(0.0, least ** 2 - way.dot(ways[0].normalized()) ** 2)) - min(least, abs(way.dot(aside)))] for way, over in zip(ways, free)])
        room = smooth(np.maximum(room, 0), .30)[:, 0] * 1.35
        for pose, much in zip(goer.poses, room):
            step = aside * float(much)
            pose["fwd"] += step.dot(goer.ahead)
            pose["side"] += step.dot(UP.cross(goer.ahead)) / goer.part.wide

    def _correct(self, times):
        """The feet have been put down since the blows were measured, so a knee may be a little elsewhere. True: something was moved."""
        moved = False
        for frame, attacker, defender, aimed, limb, blunt, act, number, armed in self.aimed:
            if frame >= len(times) or not act["own"] and (hasattr(attacker.person, "mark") or hasattr(defender.person, "mark")):
                continue
            for actor in (attacker, defender):
                actor.stand(times[frame], actor.poses[frame])
            ahead = attacker.heading(times[frame])
            spot, deep = defender.target(aimed, ahead if attacker.impulses and not armed else None)
            if armed:
                # The wrist turns the blade onto the target, so only the distance of the hand has to be right.
                spot -= ahead * deep
                attacker.holder.marks = [(at, spot.copy() if abs(at - times[frame]) < 1e-6 else place) for at, place in attacker.holder.marks]
                way, long = spot - attacker.holder.grip(), attacker.holder.thing.end.length * .8
                over = way.z - .75 * long
                short = way.dot(ahead) - math.sqrt(max(.04, long * long - min(way.z, .75 * long) ** 2))
                if abs(short) > .006 or over > .006:
                    act["rise"] += max(0, over) / attacker.part.leg
                    act["lunge"] += short
                    moved = True
                continue
            miss = spot - attacker.contact_tip(times[frame], limb, blunt, aimed)
            short = miss.dot(ahead) - deep
            if (attacker.impulses and aimed in ("head", "chest", "guard") and limb in ("lh", "rh", "lf", "rf")
                    and isinstance(attacker.person, Person)):
                across = miss.dot(UP.cross(ahead))
                if abs(across) > .004:
                    # Hand offsets are in arm lengths and boot offsets in leg lengths.
                    span = (attacker.person.arm if limb.endswith("h") else attacker.person.leg) * attacker.person.scale
                    correction = across / span * (1 if limb.startswith("l") else -1)
                    act["across"] = max(-.6, min(.6, act.get("across", 0.) + correction))
                    moved = True
            if abs(short) > .004 or abs(miss.z) > .004:
                start, end, _, high = attacker.aims[number]
                if act["own"] and miss.z > .012:  # the arm or leg is too short, so the blow becomes a leap
                    act["rise"] += miss.z / attacker.part.leg
                elif act["own"] and miss.z < -.012 and high < spot.z - .1:  # or too short to come down to somebody small
                    act["dip"] = min(.55, act["dip"] - miss.z / attacker.part.leg)
                else:
                    attacker.aims[number] = (start, end, limb, high + miss.z)
                act["lunge"] += short
                moved = True
        return moved

    def _arc(self, t, body):
        """Behind a fast hand or foot the air shows its path for a few frames, as in drawn fights."""
        points, new = np.zeros((STREAKS * STEPS * 2, 3)), isinstance(self.trail, flying.Slash)
        if new:
            self.trail.hide()
        for moment, seen, actor, limb, armed in self.arcs:
            if not (moment - .13 < body and t < seen + 3.5 / FPS):
                continue
            if (not armed and getattr(actor.person, "impact", False) and self.performance
                    and self.performance.drawings and self.shot.get("view") and limb in ("lh", "rh", "lf", "rf")):
                continue  # Grease Pencil already traces this limb on the posed arc.
            end, now = min(body, moment), (actor.person.turns, actor.person.places, actor.person.world)
            path = []
            for age in np.linspace(.17, 0, flying.Slash.STEPS) if new else np.linspace(.15, 0, STEPS):
                actor.stand(end - age)
                path.append((actor.elbow(limb, armed), actor.tip(limb, armed)))
            actor.person.turns, actor.person.places, actor.person.world = now
            a, b = (np.array(side) for side in zip(*path))
            fast = np.linalg.norm(b[-1] - b[0])
            size_ = max(.5, np.linalg.norm(b[-1] - a[-1]) / .4)
            fade = size_ * min(1, max(0, (fast - .25) / .35)) * max(0, 1 - max(0, t - seen) * FPS / 4)
            if new:
                self.trail.show(a, b, min(1.0, fade * (1.0 if armed else .8)), np.array(self.look(t)[0]))
                continue
            grow = np.linspace(0, 1, STEPS)
            rows = []
            for reach, wide, late in ((1.10, .055, 0), (.92, .030, .15), (.74, .018, .35)):
                middle = a + (b - a) * reach
                size = wide * fade * np.clip((grow - late) / (1 - late), 0, 1) ** 1.6 * np.minimum(1, (1.02 - grow) * 9)
                way = (b - a) / np.maximum(np.linalg.norm(b - a, axis=1, keepdims=True), 1e-6)
                rows.append(np.stack([middle - way * size[:, None], middle + way * size[:, None]], 1))
            points = np.concatenate(rows).reshape(-1, 3)
        if not new:
            move_points(self.trail, points)

    def _stand(self, body, poses, faces=None):
        """Places everybody, with the hands where they hold or touch something."""
        for name, actor in self.actors.items():
            actor.holder.ready(poses[name], body)
            actor.stand(body, poses[name])
            if faces:
                actor.holder.curl(faces[name], body)
        for actor in self.actors.values():
            actor.holder.touch(body, [other for other in self.actors.values() if other is not actor])

    def end_positions(self):
        """Read solved floor marks, including the slide after a landing, without rendering."""
        positions = {}
        if self.fight and self.shot.get("view"):
            last = self.first + self.shot["frames"] - 1
            for name, actor in self.actors.items():
                pose = actor.poses[last]
                point = actor.frames[last]["hips"] if tipped(pose) > 50 else actor.ground(pose)
                positions[name] = [float(point[0]), float(point[1])]
        return positions

    def footsteps(self):
        """Keep the staged stride, including travel distance, actor proportions and hit stops."""
        from bisect import bisect_left
        contacts = []
        for name, actor in self.actors.items():
            for n, act in enumerate(actor.part.acts):
                if "gait" not in act["entry"]:
                    continue
                for local, step in actor.part.footfalls(n):
                    when = act["start"] + local
                    if when >= actor.part._until(n):
                        continue
                    frame = bisect_left(self.times, when) - self.first
                    if 0 <= frame < self.shot["frames"]:
                        contacts.append((frame, name, act["move"], step))
        return contacts

    def _landings(self, only=None):
        """[(film time, place)] of everybody who falls to the ground. If nobody does, of everybody who comes down after a jump. only: of this one."""
        falls, jumps = [], []
        for actor in [only] if only else self.actors.values():
            for act in actor.part.acts:
                entry = act["entry"]
                for moment in [entry["lands"]] if entry.get("lands") else [flight[2] for flight in entry.get("flights", ())]:
                    n = next((n for n, body in enumerate(self.times) if body >= act["start"] + moment), None)
                    if n is not None:
                        (falls if entry.get("lands") else jumps).append(((n - self.first) / FPS, Vector(actor.points[n][2].mean(0))))
        return sorted(falls or jumps, key=lambda one: one[0])

    def _gestures(self, body, pose):
        """Whether the speaker has nothing else to do at this moment than to speak."""
        doing = self.speaker.part.doing(body)
        entry = doing["entry"] if doing else {}
        blow = "contact" in entry and not entry.get("touch")
        return not (blow or "gait" in entry or entry.get("gesture") or entry.get("library")) and tipped(pose) < 40

    def _loud(self, t):
        """How far the mouth is open around this moment, 0 to 1, without the flutter of single sounds."""
        middle, wide = round(t * FPS) - round(self.shot["line_start"] * FPS), range(-4, 5)
        return min(1, sum(sum(values[middle + n] for values in self.mouth.values() if 0 <= middle + n < len(values)) for n in wide) / len(wide))

    # --- what they feel, and where they look ---

    SAME = {"smile_soft_eyes": "happy", "low_brows_eyes_down": "sad", "hard_brows_tight_mouth": "angry", "wide_eyes": "surprised", "narrow_eyes_small_mouth": "focused", "fight": "determined",
            "raised_brows": "curious", "wide_mouth_hard_brows": "furious", "hurt": "pained", "calm": "calm"}  # the faces of actions and of spoken lines, in the words of today
    LOUD = {"laugh": ("joyful", .95), "celebrate": ("joyful", .8), "cry": ("grief", .85), "gasp": ("shocked", .8), "pant": ("tired", .6), "lose": ("shocked", .7)}  # these show in the face whatever somebody feels

    def _feelings(self):
        """({name: the face in every picture}, {name: at what the eyes look}). Worked out once for the whole shot, before anything is drawn."""
        shot, moods, sights = self.shot, {}, {}
        rows = {name: [row for row in shot["faces"] if row["who"] == name] for name in self.actors}
        for name, actor in self.actors.items():
            moods[name] = faces.Mood(rows[name], shot["frames"], FPS, lambda number, name=name, actor=actor: self._acted(name, actor, number, bool(rows[name])))
        winks = lambda number: [name for name, mood in moods.items() if (row := mood.at(number - self.first)[2]) and "one_eye" in row["more"]]
        moments = [{**self._moment(number), "winks": winks(number)} for number in range(self.whole)]  # of the whole action, so the eyes go on over a cut
        for order, (name, actor) in enumerate(self.actors.items()):
            others = sorted((other for other in self.actors if other != name), key=lambda other: (self.actors[other].place - actor.place).length)
            sights[name] = gaze.plan(name, moments, {"others": others}, lambda number, mood=moods[name]: mood.feels(number - self.first), FPS, random.Random(shot["seed"] * 7 + order))
        return moods, sights

    def _acted(self, name, actor, number, told):
        """What the body does to the face in one picture: (numbers, how much of them), or None. told: the director has said what this person feels, and that counts more than a smile that belongs to a wave."""
        body = self.times[max(0, min(len(self.times) - 1, number + self.first))]
        doing = actor.part.doing(body)
        entry = doing["entry"] if doing else {}
        speaks = actor is self.speaker and self.acting and self._sounds(number)
        since = body - doing["start"] if doing else 0.0
        if entry.get("face"):
            return faces.FORMS["pained"], 1.0
        if "contact" in entry and not entry.get("touch"):  # a blow: the teeth show when it lands
            hit = max(0.0, 1 - abs(since - entry["contact"]) / .20)
            return faces.mixed(faces.FORMS["determined"], faces.FORMS["furious"], hit), .45 + .5 * hit if told else 1.0
        if doing and doing["move"] in self.LOUD and since > entry.get("begin", .15):
            word, much = self.LOUD[doing["move"]]
            loud = faces.FORMS[word].copy()
            if entry.get("mouth"):
                loud[faces.AT["gap"]] = 0  # the mouth goes with the sound
            return loud, much
        if speaks and not told:
            return faces.FORMS[self.SAME[self.acting["face"]]], min(1.0, .35 + .65 * self.shot["strength"])
        mood = entry.get("mood") or doing and acting.FACES.get(doing["how"].get("manner"))
        if mood:
            return faces.FORMS[self.SAME[mood[0]]], mood[1] * (.25 if told else 1)
        own = MANNERS[actor.person.manner or "steady"].get("face")
        if own and not told:
            return faces.FORMS[self.SAME[own[0]]], own[1]
        return None

    def _sounds(self, number):
        """Whether the voice of this shot is heard in this picture."""
        voice, long = number - round(self.shot["line_start"] * FPS), max(map(len, self.mouth.values()), default=0)
        return bool(self.shot["line"]) and 0 <= voice < long

    def _moment(self, number):
        """What everybody does in one picture of the whole action, for the eyes of the others."""
        body, acts, holds, lost = self.times[number], {}, {}, None
        for name, actor in self.actors.items():
            doing, holder = actor.part.doing(body), actor.holder
            word = ACTIONS.get(doing["move"], {}) if doing else {}
            kind = "attack" if doing and doing["move"] in ATTACKS else word.get("kind")
            acts[name] = (doing["move"], doing["how"], body - doing["start"], kind) if doing else None
            gone = next((act for act in reversed(actor.part.acts) if act["entry"].get("release") is not None and body >= act["start"] + act["entry"]["release"]), None)
            waits = holder.thing is not None and holder._waiting(body)
            holds[name] = holder.thing is not None and not gone and not waits
            if holder.thing is not None and (gone and body < gone["start"] + gone["entry"]["release"] + 1.6 and gone["move"] != "put_down" or waits and any(act["how"].get("loose") for act in actor.part.acts)):
                lost = name
        return {"acts": acts, "holds": holds, "flying": lost, "speaker": next((name for name, actor in self.actors.items() if actor is self.speaker), None) if self._sounds(number - self.first) else None}

    def _target(self, name, sight, body):
        """Where something that somebody looks at is in the world, or None for a direction."""
        kind, *more = sight
        if kind in ("way", "shut"):
            return None
        other = self.actors.get(more[0]) or self.actors[name]
        person, holder = other.person, other.holder
        if kind == "thing" and holder.thing is not None:
            flight = holder._flight(body)
            matrix = flight if flight is not None else holder.carried()
            return matrix @ Vector((holder.thing.low + holder.thing.high) / 2)
        if kind in ("thing", "hands") and "leftHand" in person.places:
            return (person.point("leftHand") + person.point("rightHand")) / 2
        if kind == "spot" and more[1] != "head" and "chest" in person.places:
            return person.point("chest") if more[1] == "chest" or "leftLowerLeg" not in person.places else (person.point("leftLowerLeg") + person.point("rightLowerLeg")) / 2
        return person.head_point()

    def _eyes(self, name, actor, number, body, face):
        """Turns the eyes to what they want to see, now that heads and hands are where they are drawn."""
        person, fixes = actor.person, self.sights[name]
        head = getattr(person, "head", "head")
        if head not in person.turns:
            return
        back = (person.world.to_quaternion() @ person.turns[head]).inverted()

        def turned_to(sight):
            if sight[0] == "way":
                return sight[1], sight[2]
            if sight[0] == "shut":
                return 0.0, -8.0
            way = back @ (self._target(name, sight, body) - person.head_point())
            return gaze.angles(way) if way.length > .02 else (0.0, 0.0)
        sight, last, done, since, rested = gaze.now(fixes, number + self.first)
        a, b = turned_to(sight), turned_to(last)
        at = [last_ + (new - last_) * done for new, last_ in zip(a, b)]
        face["look"], face["up"] = gaze.eyes(*at)
        shut, was = float(sight[0] == "shut"), float(last[0] == "shut")
        blink = 0.0 if shut or was or self.moods[name].startled(number) else gaze.lid(since, rested, math.hypot(a[0] - b[0], a[1] - b[1]), number + self.first - since)
        face["blink"] = max(face["blink"], blink, was + (shut - was) * min(1.0, (since + 1) / 4))

    def _face(self, name, actor, t, body):
        doing = actor.part.doing(body)
        entry, local = (doing["entry"], body - doing["start"]) if doing else ({}, 0.0)
        blow = "contact" in entry and not entry.get("touch")
        voice = round(t * FPS) - round(self.shot["line_start"] * FPS)
        long = max(map(len, self.mouth.values()), default=0)
        # Before and after the voice the face belongs to what the body does: who laughs first and speaks then is seen to laugh.
        talking = actor is self.speaker and self.acting and (not long or -3 <= voice <= long + 4 or not entry.get("mood") and not entry.get("mouth"))
        mouth = {shape: values[voice] for shape, values in self.mouth.items() if 0 <= voice < len(values)} if talking else {}
        blink = max([0.0] + [1.0 if 0 <= t - at < .09 else .5 if 0 <= t - at < .17 else 0.0 for at in self.blinks[name]])
        fights = self.fight if "begins" not in self.shot else blow or actor.part.posture == "guard" or doing and actor.part._ends(doing) == "guard"
        face, strength = ("fight" if fights or doing and (doing["move"] in ("guard", "power_up") or blow) else "calm"), .8
        if talking:
            face, strength = self.acting["face"], self.shot["strength"]
        elif entry.get("face"):
            face, strength, blink = "hurt", 1.0, 0
        if doing and not talking:
            face = {"wave": "smile_soft_eyes", "celebrate": "smile_soft_eyes", "sway": "smile_soft_eyes",
                    "bow": "low_brows_eyes_down", "wonder": "wide_eyes", "recoil": "wide_eyes",
                    "think": "narrow_eyes_small_mouth"}.get(doing["move"], face)
            if entry.get("mood"):
                face, strength = entry["mood"]
            mood = acting.FACES.get(doing["how"].get("manner"))
            if mood and not entry.get("face"):
                face, strength = mood
        own = MANNERS[actor.person.manner or "steady"].get("face")
        if own and face == "calm":  # nothing happens, so the temperament shows
            face, strength = own
        if not entry.get("face") or talking:
            face = self.expressions.get(name, face)
        gap = .5 if blow and not talking else .35 if face == "hurt" else 0
        if entry.get("mouth") and not talking:
            much = min(1, local / .25, max(0, (entry["seconds"] - local) / .25) if not entry.get("loop") else 1)
            if doing["move"] == "laugh" and much > .5:
                blink = 1.0  # laughing out loud, the eyes shut
            gap = much * {"laugh": .66 + .30 * math.sin(2 * math.pi * FLUTTER * local), "open": .85, "pant": .30 + .30 * math.sin(2 * math.pi * PANTING * local), "chew": .16 + .16 * math.sin(2 * math.pi * 2.6 * local)}[entry["mouth"]]
        out = {"face": face, "strength": strength, "mouth": mouth, "blink": blink, "look": 0, "gap": gap}
        return self._felt_face(name, t, out, entry, talking and 0 <= voice < long) if self.moods else out

    def _felt_face(self, name, t, out, entry, talks):
        """The same face with what this person feels. The old words stay for bodies whose faces know nothing else."""
        mood, number = self.moods[name], round(t * FPS)
        form, signs, row, _ = mood.at(number)
        if row and not entry.get("face") and not ("contact" in entry and not entry.get("touch")) and not entry.get("mouth"):
            out["face"], out["strength"] = faces.OLD[row["feels"]]
        out["fist"] = 1.0 if row and row["feels"] in faces.FISTS or out["face"] == "fight" and not (row and out["face"] == faces.OLD[row["feels"]][0]) else 0.0
        if talks:  # the sounds shape the mouth, and the feeling only its corners
            form = form.copy()
            form[faces.AT["gap"]] *= .25
            form[faces.AT["jaw"]] *= .5
            loud = max(0.0, self.shot["strength"] - .5) * .4 + (.35 if self.shot["direction"] == "shout" else .15 if self.shot["direction"] == "angry" else -.12 if self.shot["direction"] == "whisper" else 0)
            form[faces.AT["size"]] = max(1.0, form[faces.AT["size"]]) * (1 + loud)  # the words are formed by a mouth that everybody sees
        out["blink"] = max([out["blink"], *(1.0 if 0 <= t - at < .09 else .5 if 0 <= t - at < .17 else 0.0 for at in mood.blinks)])
        if mood.startled(number):
            out["blink"] = 0
        return {**out, "form": form, "signs": signs, "clock": round(self.world(t) + self.shot["seed"] % 7, 4), "up": 0}

    def _strike_angle(self, hit, attacker, defender, point, target, ahead, side, distance, aim, limb):
        """Choose once per hold. Read the point of contact, limb and faces on one side of the axis."""
        from camera import strike_obstruction
        if hit in self.contact_angles:
            return self.contact_angles[hit]
        front, back = attacker.frames[hit], defender.frames[hit]
        samples = [(np.asarray(point), 5), (np.asarray(point-ahead*.16), 3), (back["eyes"], 1), (front["head"], 1)]
        if limb in front["limbs"]:
            samples.append((front["limbs"][limb], 3))

        def score(delta):
            eye = np.array(target + delta*distance)
            cost = sum(weight * (sum(strike_obstruction(eye, spot, body["bones"]) for body in (front, back))
                                  + (8*self.look._wall(eye, spot) if isinstance(self.look, View) else 0.))
                       for spot, weight in samples)
            if aim == "head":
                # Keep the striking hand in front of the cel, but avoid foreshortening
                # the forearm until the hand covers the eyes.
                cost += abs(View._away(eye, back)-46) / 12
                cost += 6 * abs(delta.dot(ahead)+.72) + 2 * abs(delta.z-.10)
            elif aim == "guard":
                cost += max(0, View._away(eye, back)-68) / 6
            return cost

        choices = [(side - ahead*offset + UP*rise).normalized()
                   for offset in (.32, .65, .04, 1.05, -.28, 1.55) for rise in (.18, .40, .06, .68)]
        self.contact_angles[hit] = min(choices, key=score)
        return self.contact_angles[hit]

    def _anticipation(self, subject, frame, age):
        """Push in on the eyes during the wind-up, staying on the near side of the fight."""
        now = subject.frames[frame]
        face, head = Vector(now["face"]), Vector(now["head"])
        front = subject.heading(self.times[frame])
        side = front.cross(UP)
        if side.y > 0:
            side.negate()
        push = (age+13)/8
        size = subject.person.shape["skull"]*subject.size
        # Follow the head through the turn without orbiting across the line of action.
        way = (front*.60 + face*.40 + side*(.62-.21*push) + UP*.10).normalized()
        target = head + (front*.021-UP*.014)*size
        return target + way*(.72*size), target, 22-6*push, math.radians(front.x*(5+4*push))

    def _reaction_camera(self, actor, frame, kick):
        """Let the audience see the defender catch their breath before the next exchange."""
        turn = ease((self.times[frame]-actor.last_hit-.61)/1.18)
        front = actor.heading(actor.last_hit)
        size = actor.person.shape["skull"]*actor.size
        head = Vector(actor.frames[frame]["head"])
        target = head + (front*.079-UP*(.113-.069*turn))*size
        side = front.cross(UP)
        if side.y > 0:
            side.negate()
        if kick:
            # Rise from a low angle with the defender after the deeper crouch.
            at = target + (front*.85 + side*.54 - UP*(.32-.34*turn)).normalized()*(1.22*size)
            return at, target, 55-15*turn, math.radians(front.x*(-12+13*turn))
        at = target + (front*(.63+.17*turn) + side*.75 + UP*(.17-.19*turn)).normalized()*(1.13*size)
        return at, target, 52-16*turn, math.radians(front.x*(8-12*turn))

    def _flight_camera(self, frame, first, last, attacker, defender):
        """Track the launch from below, widening to show the distance travelled."""
        progress = ease((frame-first)/max(1, last-first))
        sign = attacker.heading(self.times[first]).x
        turn, rise = -sign*(22-19*progress), 10-8*progress
        roll = math.radians(sign*(-13+18*progress))
        # Let the attacker fall behind for the first few frames. Bring the
        # feet and both shadows into the composition as the victim falls.
        points = []
        for n in range(max(first, frame-2), min(self.whole, last, frame+3)):
            body = defender.points[n][2]
            origin = body.mean(0)
            reveal = .28+.72*progress
            points.extend((body, origin + (attacker.points[n][2]-origin)*reveal))
        points = np.concatenate(points)
        lens = 64-12*progress
        return self._air_view(points, turn, rise, roll, lens, .84)

    def _air_view(self, points, turn, rise, roll, lens, fill):
        """Fit the silhouettes inside the set, including a parapet on the near side."""
        for fov in (lens, max(lens, 80), max(lens, 94)):
            eye = stand(points, turn, rise, fov, fill, 1.35, self.look.aspect, roll=roll)
            if eye[2] < .15:
                rise -= math.degrees(math.atan2(.15-eye[2], np.linalg.norm(points.mean(0)-eye)))
                eye = stand(points, turn, rise, fov, fill, 1.35, self.look.aspect, roll=roll)
            if not any(self.look._wall(eye, point) for point in points[::6]):
                break
        _, _, ahead = axes(turn,rise)
        eye[2] = max(.15,eye[2])
        return Vector(eye), Vector(eye+ahead*np.linalg.norm(points.mean(0)-eye)), fov, roll

    def _aerial_camera(self, frame, hit, attacker, defender):
        """Start wide, rush in at the apex and ease back as the feet touch down."""
        age = self.times[frame]-attacker.apex
        push = ease((age+.42)/.39) * (1-ease((age-.04)/.46))
        sign = attacker.heading(self.times[hit]).x
        swing = ease((age+.43)/.92)
        turn, rise = sign*(18-44*swing), 5+12*push
        roll = math.radians(sign*(9-19*swing+6*push))
        # Keep both bodies in view even on an asymmetric guard.
        points = np.concatenate([actor.points[n][2] for actor in (attacker,defender)
                                 for n in range(max(0,frame-2),min(self.whole,frame+3))])
        return self._air_view(points, turn, rise, roll, 71-4*push, .58+.28*push)

    def _fight_camera(self, number, wide):
        """Use the same angles for stage dressing and the rendered shot."""
        t = number / FPS
        if self.landing and t >= self.landing[0] - .25:
            wide = self.look.landing(t, *self.landing)
        frame = self.first + number
        # Cut along the line of attack, keeping the defender and striking limb in shot.
        for aim, (_, point) in zip(self.aimed, self.hits):
            hit, attacker, defender, aimed, limb, _, act, _, armed = aim
            counter = len(self.aimed) > 2 and aim is not self.aimed[-1] and aim is not self.aimed[0]
            staged = self.shot.get("view") and not armed
            directed = self.shot.get("direction_notes") and staged
            if hit >= self.whole:
                continue
            if (directed and defender.last_hit is not None and aim is self.aimed[-1]
                    and self.times[frame]-defender.last_hit >= .61
                    and isinstance(self.look, View) and self.look.view["show"] == "all"
                    and self.look.view["size"] == "whole"):
                return self._reaction_camera(defender, frame, limb in ("lf","rf"))
            if (attacker.apex is not None and directed and isinstance(self.look, View)
                    and self.look.view["show"] == "all" and self.look.view["size"] == "whole"
                    and getattr(attacker.person, "impact", False)):
                return self._aerial_camera(frame, hit, attacker, defender)
            if attacker.apex is not None or (counter and (aimed != "head" or not directed)):
                continue  # read the leap and the middle of a quick exchange in the wide shot
            age = frame - hit
            if (directed and self.landing and aim is self.aimed[-1] and isinstance(self.look, View)
                    and getattr(defender.person, "impact", False)):
                first = hit + act["entry"]["stop"] + 3
                last = self.first + round((self.landing[0]-.25)*FPS)
                if first <= frame < last:
                    return self._flight_camera(frame, first, last, attacker, defender)
            if (directed and -13 <= age < -4 and act["move"] in ("final_blow", "kick_spin")
                    and "impact_frame" in self.shot["effects"] and aim is self.aimed[-1]):
                subject = attacker if act["move"] == "final_blow" else defender
                if getattr(subject.person, "impact", False):
                    return self._anticipation(subject, frame, age)
            if not -4 <= age <= act["entry"]["stop"] + 2 or aimed in ("ankle", "knee"):
                continue
            ahead = attacker.heading(self.times[hit])
            side = ahead.cross(UP)
            if side.y > 0:
                side.negate()
            face = Vector(defender.points[hit][0].mean(0))
            target = point.lerp(face, .53) - ahead * .12
            size = max(defender.size, (face - point).length * 1.95)
            delta = (side * .92 - ahead * .39 + UP * .06).normalized()
            if staged and (aimed == "chest" or directed and aimed in ("head", "guard")):
                if aimed == "chest":
                    target = point.lerp(face, .41) - ahead * .29
                    size *= 1.49
                elif aimed == "head":
                    if counter:
                        # Keep both fighters in a counter. Their head separation sets
                        # the field of view with the striking arm between them.
                        partner = Vector(attacker.frames[hit]["head"])
                        target = partner.lerp(face, .51) - UP*(.12*size)
                        size = max(1.16*size, (partner-face).length*1.29)
                    else:
                        target = point.lerp(face, .46) - ahead * .086
                        size *= .70
                delta = self._strike_angle(hit, attacker, defender, point, target, ahead, side, size*1.29, aimed, limb)
                if directed and aimed == "chest" and age < 0:
                    # Catch the retreating shoulder on the cut back from the eyes.
                    partner = Vector(attacker.frames[frame]["head"])
                    target = target.lerp(partner, .28*ease(-age/4))
                if aimed == "head":
                    # Use the actual recoil to follow the cheek after the hold.
                    shift = Vector(defender.frames[frame]["head"])-Vector(defender.frames[hit]["head"])
                    target += shift * (.56 if age > 0 else .28)
            elif not self.shot.get("view"):
                return target + delta * size * (1.58+.055*max(0,-age)), target, 50, math.radians(-7*ahead.x)
            at = target + delta * size * (1.29 + .076 * max(0, -age))
            return at, target, 49, math.radians(-5 * ahead.x)
        return wide

    def frame(self, number):
        """Sets up one frame, counted from 0. The camera moves every frame, and so does everybody who acts.
        A chosen cadence of 2 or 3 frames is only for calm bodies."""
        here = number + self.first
        busy = self.fight or any(actor.part.doing(self.times[here]) for actor in self.actors.values())
        drawn = here if busy else here // self.studio.hold * self.studio.hold
        if self.performance and not self.fight and not (self.studio.setting or {}).get("art"):
            old = exposure_frame(number, self.shot["frames"], self.performance.cue)
            drawn = self.first + self.performance.sample(number, old)
            # A tracking camera sees even a one-frame slip at a running foot.
            # Honour explicit timing sheets, otherwise sample a fast stride on ones.
            if busy and not self.performance.notes.get("timing") and any(
                    actor.person.manner == "theropod" and (actor.part.doing(self.times[here]) or {}).get("move") == "run"
                    for actor in self.actors.values()):
                drawn = here
        t, held = number / FPS, (drawn - self.first) / FPS
        body = self.times[drawn]
        if self.studio.place:
            blow_wind(self.shot["seed"] % 60 + quick(here / FPS, self.slow))
            place = self.studio.place
            own = [lamp for swarm in self.swarms for lamp in swarm.lamps(self.world(t))]
            lighting.set_values(lighting.lamp_values([*own, *place.glows(self._middle(min(self.shot["frames"] - 1, number)))], place.light.lamp, self.lit))
        for gust, phase in self.studio.breeze:
            gust.value = .63*math.sin(t*2.7+phase) + .28*math.sin(t*4.6-phase)
            if self.performance:
                gust.keyframe_insert("value", frame=number+1)
        fast = self.effects.names & {"speed_lines"} and not self.shot["actions"]
        performances, poses, shown = [], {}, {}
        for name, actor in self.actors.items():
            pose, face, doing = dict(actor.poses[drawn]), self._face(name, actor, t, body), actor.part.doing(body)
            entry, since = (doing["entry"], body - doing["start"]) if doing else (MOVES["idle"], 0.0)
            blow = "contact" in entry and not entry.get("touch")
            if actor is self.speaker and self.acting and self.talks[drawn] > .01:
                pose = mix(pose, actor.person.moves.speak(pose, self.acting["body"], self.shot["strength"], self._loud(held)), float(self.talks[drawn]))
            if entry.get("tremble") and since > .35:
                x, y, z = pose["hips"]
                pose["hips"] = (x + entry["tremble"] * (1 if number // 2 % 2 else -1), y, z)
            fast = fast or doing and doing["move"] == "run" or blow and since < entry["contact"] + .2
            if doing and doing["move"] == "think":
                face["thinking"] = min(1, since * 5)
            elif entry.get("gesture"):
                face["open_hand"] = min(1, since * 5, 1 if entry["loop"] else max(0, (entry["seconds"] - since) * 5))
            self._direct(name, actor, pose, face, held)
            if self.performance:
                self.performance.act(name, pose, face, held, number)
                if actor.impulses and actor is not self.speaker and number not in self.performance.inserts:
                    at, attacking, blocked, limb, _ = min(actor.impulses, key=lambda hit: abs(body-hit[0]))
                    current = actor.part.act_at(body)
                    lands = current["entry"].get("lands") if current and abs(current["start"]-at)<1e-4 else None
                    fight_face(face, body-at, attacking, blocked, 1 if limb[0]=="r" else -1, lands,
                               actor.heading(body).x, recovering=actor.last_hit==at)
            poses[name], shown[name] = pose, face
            strong = self.glow[0] is actor and "energy_glow" in self.effects.names and t >= self.glow[1]
            wind = .35
            if "bounce" in STYLE and self.effects.names & {"rain", "rain_slow"}:
                wind += .52 * (.5 + .5 * math.sin(4 * held - 1))
            performances.append((actor.person, face, 1.1 if strong else wind))
        self._stand(body, poses, shown)
        for name in self.sights:
            self._eyes(name, self.actors[name], number, body, shown[name])
        for person, face, wind in performances:
            person.show(face, body if self.performance and self.fight else self.world(t), wind)
        for actor in self.actors.values():
            actor.holder.place(body)
        if self.performance:
            self.performance.hands(number, drawn - self.first)
        else:
            light_faces(self.studio.people.values(), self.studio.sun, key=self.key)
        if self.trail:
            self._arc(t, body)
        at, target, fov = self.look(t)
        if "begins" not in self.shot and not self.frame_fight:
            at, target = self._decent(t, at, target)
        roll = getattr(self.look, "roll", 0.0)
        if self.performance:
            at, target, fov, roll = self.performance.frame_camera(t, at, target, fov)
        if STYLE["name"] == "impact" and self.hits and self.shot["camera"] == "low_side_track" and not isinstance(self.look, View):
            # Anticipate the nearest hit, hold through contact, ease back on recovery.
            moment, hit = min(self.hits, key=lambda item: abs(item[0] - t))
            age = (t - moment) * FPS
            push = math.exp(-(age / (4 if age < 0 else 7)) ** 2)
            target = target.lerp(hit, .37 * push)
            fov *= 1 - .23 * push
            roll = math.radians(-3 - 6 * push)
        if "contact_cut" in self.effects.names and not (self.performance and
                (number in self.performance.inserts or "camera" in self.performance.notes.get("locks", ()))):
            at, target, fov, roll = self._fight_camera(number, (at, target, fov, roll))
        if self.exchange:
            self._letters(held)
            if self.shot.get("focus_on") == "@letter":
                target = self.letters[0].location.copy()
                at, fov = target + Vector((0, -1.6, .17)), 42
        power = .013 if "shake_strong" in self.effects.names else .005 if "shake_light" in self.effects.names else 0
        x, y = shake(t, self.jolts, power, self.shot["seed"]) if power else (0, 0)
        if self.effects.fractures:
            dx, dy = shake(t, (self.on_film(time) for time, _, _ in self.effects.fractures), .018, self.shot["seed"])
            x, y = x + dx, y + dy
        view = look_from(at, target) @ Matrix.Rotation(x, 4, "Y") @ Matrix.Rotation(y, 4, "X")
        if roll:
            view @= Matrix.Rotation(roll, 4, "Z")
        camera, scene = self.studio.camera, self.studio.scene
        camera.matrix_world, camera.data.angle = view, math.radians(fov)
        if not self.performance:
            for person in self.studio.people.values():
                if hasattr(person, "clean_face"):
                    person.frame_face(at)
        portrait = self.shot["camera"] in ("close_up", "push_in_slow", "drift_slight")
        if self.studio.place and isinstance(self.look, View):
            self._sharp(camera, number, view, fov)
        elif self.cinematic or (portrait and self.studio.setting and "cinematic" not in self.shot):
            camera.data.dof.use_dof = True
            camera.data.dof.focus_distance = (at - target).length
            camera.data.dof.aperture_fstop = 3.2 if self.shot["camera"] != "wide_two" else 7.1
            if "bounce" in STYLE and self.shot["camera"] not in ("wide_two", "low_side_track", "orbit"):
                camera.data.dof.aperture_fstop = 2.0 if STYLE["name"] in ("waterlight", "jewel") else 2.8
            if self.performance and self.performance.rescue:
                camera.data.dof.aperture_fstop = 6.3 if self.performance.approach == "hybrid" else 9.0
            camera.data.dof.aperture_blades = 7
        else:
            camera.data.dof.use_dof = False
        wide = scene.render.resolution_x / scene.render.resolution_y
        for actor in self.actors.values():
            away = (actor.person.point("chest") - at).length
            weight = .68 if self.cinematic else 1
            if actor.holder.thing:
                actor.holder.thing.lines(min(.012, max(.0006, weight * LINE_WIDTH * 2 * math.tan(math.radians(fov) / 2) * away)) * STYLE["line"])
            actor.person.lines(min(.012, max(.0006, weight * LINE_WIDTH * 2 * math.tan(math.radians(fov) / 2) * away)) * STYLE["line"])
        who, since = self.glow
        impact = self.effects.show(self.world(t), (view, fov, wide), (who.person.point("spine"), getattr(who.person, "height", 1.75 * who.size)) if t >= since else None, 1.0 if fast else 0.0,
                                                               [actor.person.head_point() for actor in self.actors.values()] if "view" in self.shot else (), camera.data.dof.focus_distance * .97 if self.studio.place and camera.data.dof.use_dof else .5)
        self.studio.scenery.hide_render = impact
        if impact and self.performance:
            for person, face, wind in performances:
                if hasattr(person, "expression"):
                    person.expression["flash"] = 1 if min(abs(t-hit) for hit,_ in self.hits) < .5/FPS else -1
        if impact and self.studio.place:  # black and white, and every line sharp
            camera.data.dof.use_dof = False

        for swarm in self.swarms:
            swarm.show(self.world(t), (view, fov, self.deep, (at - target).length), [(actor.person.head_point(), .135 * getattr(actor.person, "big", 1.0) * actor.size) for actor in self.actors.values()] if self.moods else ())

    @staticmethod
    def _throw_away(thing):
        data = thing.data
        bpy.data.objects.remove(thing)
        if data and not data.users:  # the aura shares its shapes with the character
            (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.lights).remove(data)

    def remove(self):
        set_impact(False)
        if self.unseen:
            self.unseen.hide(False)
        self.studio.scenery.hide_render = False
        if self.studio.place:
            self.studio.place.undress()
        for thing in list(self.where.objects):
            self._throw_away(thing)
        bpy.data.collections.remove(self.where)
        for group in [g for g in bpy.data.node_groups if g.name.startswith("behind")]:
            bpy.data.node_groups.remove(group)
