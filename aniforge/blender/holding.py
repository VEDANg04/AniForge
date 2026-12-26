"""Objects made for one film, and the hands that hold them, lean on the ground or touch somebody else.

shared/world.py says what an object is. Here it gets a shape and paint, and a place in every frame: in a fist, on a palm, in front
of the belly or on the ground. After it was let go it flies and falls.
"""

import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from constructed import geometry
from look import add_outline, glow, linear, mesh_object
from motion import FLOOR, PARTNER, THING
from moves import MOVES, ease
from paint import paint
from people import FORWARD, LEFT, UP, join
from performance import steer
from written import FADE, reach_for

GRIP = .060, .027  # from the wrist to the middle of a closed hand: along the hand, and out of the palm
CURLS = {"fist": .96, "palm": .22, "body": .55, "ground": 0}
FALL = 9.81
CALM = ("idle", "wave", "bow", "wonder", "offer", "celebrate", "think", "sway", "recoil", "walk")


def axes(x, z):
    """A rotation from two directions. The second one gives way if they are not at a right angle."""
    x = x.normalized()
    z = (z - x * z.dot(x))
    z = z.normalized() if z.length > 1e-6 else x.orthogonal().normalized()
    return Matrix((x, z.cross(x), z)).transposed()


def hand_axes(person, side):
    """Directions in the world: along the hand, towards the thumb, out of the palm. In the resting pose the thumb points forward."""
    rest = person.rest
    ahead = (rest[f"{side}Hand"] - rest[f"{side}LowerArm"]).normalized()
    thumb = (FORWARD - ahead * FORWARD.dot(ahead)).normalized()
    palm = ahead.cross(thumb) * (1 if side == "left" else -1)
    turn = person.world.to_quaternion() @ person.turns[f"{side}Hand"]
    return turn @ ahead, turn @ thumb, turn @ palm


def has_hands(person):
    return getattr(person, "stance", "person") in ("person", "upright") and all(f"{side}{part}" in person.rest for side in ("left", "right") for part in ("UpperArm", "LowerArm", "Hand"))


class Thing:
    """One object in one shot."""

    def __init__(self, recipe, where):
        self.name, self.hold = recipe["id"], recipe["hold"]
        self.second = Vector(recipe["second"]) * .01 if recipe["second"] is not None else None
        self.end = Vector(recipe["end"]) * .01
        self.outlined, groups = [], {}
        for form in recipe["forms"]:
            points, faces = geometry(form)
            for n in range(form["copies"]):
                groups.setdefault((form["finish"], form["colour"]), []).append((np.asarray(points, float) * .01 + np.array(form["step"]) * .01 * n, faces))
        self.root = bpy.data.objects.new(self.name, None)
        where.objects.link(self.root)
        everything = np.concatenate([points for shapes in groups.values() for points, _ in shapes])
        self.low, self.high = everything.min(0), everything.max(0)
        near = everything[(np.abs(everything[:, :2]) < .22).all(1)]
        self.back = max(0.0, -float(near[:, 2].min())) if len(near) else 0.0  # how thick it is behind the place where it is held
        for (finish, colour), shapes in groups.items():
            name, tone = f"{finish} {colour}", linear(colour)
            tone = (*(.012 + .988 * c for c in tone[:3]), 1)
            material = bpy.data.materials.get(name) or (glow(name, tone, 1.6) if finish == "light" else paint(name, tone, shine=.9 if finish == "metal" else 0, rim=.35 if finish == "metal" else .2))
            part = mesh_object(f"{self.name} {name}", *join(shapes), material, smooth=finish != "facet", where=where)
            part.parent = self.root
            if finish != "light":
                add_outline(part)
                self.outlined.append(part)
            else:
                part.visible_shadow = False
        self.matrix, self.free = Matrix(), None

    def put(self, matrix):
        self.matrix = self.root.matrix_world = matrix

    def point(self, name="main"):
        """A named place of the object, in the world."""
        spot = {"main": Vector(), "second": self.second or self.end * .5, "end": self.end}[name]
        return self.matrix @ spot

    def lines(self, width):
        for part in self.outlined:
            part.modifiers["outline"].thickness = min(width, .25 * float(min(self.high - self.low)) + .0008)


class Holder:
    """What one actor does with the hands in one shot."""

    def __init__(self, actor, thing=None):
        self.actor, self.thing = actor, thing
        self.flown, self.lies = None, None  # its flight once it was let go, and where it waits to be picked up
        self.marks, self.low = [], 0.0  # (moment, place) of everything it hits, and how far a weapon is lowered
        self.mouth = not has_hands(actor.person)

    # --- where the object is ---

    def _waiting(self, body):
        """(where it lies until somebody picks it up, how much of that is left), or None if they have it already."""
        act = next((a for a in self.actor.part.acts if "takes" in MOVES[a["move"]]), None)
        if act is None:
            return None
        moment = act["start"] + MOVES[act["move"]]["takes"]
        if body >= moment + .16:
            return None
        if self.lies is None:
            person = self.actor.person
            before = person.turns, person.places, person.world, person.clock
            self.actor.stand(moment)
            there = self.held()
            person.turns, person.places, person.world, person.clock = before
            corners = [there @ Vector([(self.thing.low, self.thing.high)[i][n] for n, i in enumerate(which)]) for which in ((a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1))]
            self.lies = Matrix.Translation((0, 0, .01 - min(corner.z for corner in corners))) @ there  # on the ground, right below the hand
        return self.lies, 1 - ease((body - moment) / .16)

    def grip(self, side="right"):
        """The middle of the closed hand, in the world."""
        person = self.actor.person
        ahead, _, palm = hand_axes(person, side)
        return person.point(f"{side}Hand") + (ahead * GRIP[0] + palm * GRIP[1]) * person.scale

    def carried(self):
        """Where the object is until it is let go."""
        now, waits = self.held(), self._waiting(self.actor.person.clock)
        return now.lerp(waits[0], waits[1]) if waits else now

    def held(self):
        """Where the object is while somebody has it."""
        person, thing = self.actor.person, self.thing
        turn = person.world.to_quaternion()
        if thing.hold == "ground":
            small = max(thing.high - thing.low) < .4  # a ball rolls along in front of the feet, a stove stays where it is
            start = person.world.translation if small else self.actor.place
            place = Vector((start.x, start.y, 0)) + self.actor.ahead * (.42 * person.scale + max(0, -thing.low[1])) + UP * -thing.low[2]
            side = UP.cross(self.actor.ahead) * -1
            turned = axes(side, UP).to_4x4()
            if small:
                gone = (person.world.translation - self.actor.place).dot(self.actor.ahead)
                middle = Vector((thing.low + thing.high) / 2)
                turned = Matrix.Translation(turned.to_3x3() @ middle) @ Quaternion(side, -gone / max(.03, float(thing.high[2] - thing.low[2]) / 2)).to_matrix().to_4x4() @ turned @ Matrix.Translation(-middle)
            return Matrix.Translation(place) @ turned
        if self.mouth:
            spot = person.tip("jaw") if hasattr(person, "mark") else person.head_point()
            return Matrix.Translation(spot) @ axes(turn @ person.turns[getattr(person, "head", "head")] @ LEFT, UP).to_4x4()
        if thing.hold == "body":
            chest = turn @ person.turns["chest"]
            spot = person.point("chest", (-.04, -.118, -.19)) + chest @ FORWARD * min(.16, thing.back)
            return Matrix.Translation(spot) @ axes(chest @ (LEFT * .94 + UP * .34), chest @ FORWARD).to_4x4()
        ahead, thumb, palm = hand_axes(person, "right")
        if thing.hold == "palm":
            if thing.second is None:
                return Matrix.Translation(self.grip() + palm * (.022 + max(0, -float(thing.low[2])))) @ axes(ahead, palm).to_4x4()
            left, right = self.grip("left"), self.grip("right")
            return Matrix.Translation((left + right) / 2) @ axes(left - right, UP + turn @ FORWARD * -.35).to_4x4()
        way, edge, here = (thumb + ahead * (.42 + 1.3 * self.low)).normalized(), ahead, self.grip()
        for moment, place in self.marks:  # the wrist brings a weapon round to what it hits
            much = 1 - ease(max(moment - person.clock, (person.clock - moment) * .6) / .13)
            if much > 0:
                goal = (place - here).normalized()
                turn = Quaternion().slerp(way.rotation_difference(goal), much)
                way, edge = turn @ way, turn @ edge
        far = self.thing.end.length
        if here.z + way.z * far < .05 < here.z:  # it does not go into the ground
            flat = Vector((way.x, way.y, 0))
            flat = flat.normalized() if flat.length > .05 else self.actor.ahead.copy()
            down = max(-.98, (.05 - here.z) / far)
            way = flat * math.sqrt(1 - down * down) + UP * down
        return Matrix.Translation(here) @ axes(way, edge).to_4x4()

    def _flight(self, body):
        """Where it is after somebody has let it go, or None while they still have it."""
        act = next((a for a in reversed(self.actor.part.acts) if a["start"] <= body and "release" in MOVES[a["move"]]), None)
        if act is None:
            return None
        moment = act["start"] + MOVES[act["move"]]["release"]
        if body < moment:
            return None
        if self.flown is None or self.flown[0] != moment:
            person = self.actor.person
            before = person.turns, person.places, person.world
            self.actor.stand(moment)
            start = self.carried()
            person.turns, person.places, person.world = before
            way, speed, up = self.actor.ahead.copy(), 8.0, 1.6
            if self.thing.hold == "ground":  # it was kicked
                speed, up = 13.0, 4.2
            other = act.get("goal")
            if other is not None:
                far = other - start.translation
                time = max(.12, Vector((far.x, far.y, 0)).length / speed)
                way, up = Vector((far.x, far.y, 0)).normalized(), far.z / time + FALL * time / 2
            self.flown = moment, start, way * speed, up
        moment, start, way, up = self.flown
        t, floor = body - moment, max(.02, float(-self.thing.low.min()) * .4)
        drop = start.translation.z - floor
        land = (up + math.sqrt(max(0, up * up + 2 * FALL * drop))) / FALL
        spin = Quaternion(start.to_3x3().col[1].normalized(), -9 * min(t, land) if self.thing.hold != "ground" else 14 * min(t, land + .5))
        if t < land:
            place = start.translation + way * t + UP * (up * t - FALL * t * t / 2)
        else:  # one low jump, then it rolls out
            more, hop = t - land, up * .30
            again = 2 * hop / FALL
            place = start.translation + way * (land + .45 * (1 - math.exp(-1.6 * more)))
            place.z = floor + max(0, hop * more - FALL * more * more / 2 if more < again else 0)
        return Matrix.Translation(place) @ (spin.to_matrix() @ start.to_3x3()).to_4x4()

    # --- what the hands do ---

    def _written(self, body):
        """The film's own move that is going on or has just ended, and how long it has been going on."""
        act = next((a for a in reversed(self.actor.part.acts) if a["start"] <= body), None)
        if act is None or not MOVES[act["move"]].get("own"):
            return None, 0.0
        return MOVES[act["move"]], body - act["start"]

    def ready(self, pose, body):
        """Changes a pose so that the arms carry what they hold. Before the body is placed."""
        if self.thing is None or self.mouth or self._flight(body) is not None:
            return
        move, local = self._written(body)
        doing = self.actor.part.doing(body)
        self.low = 0.0
        if self.thing.hold == "fist" and move is None and (doing is None and self.actor.part.base == "idle" or doing and doing["move"] in CALM):
            # Nobody ponders, bows or cheers with a blade in front of the face: that arm hangs, the other one acts.
            self.low, pose["rh"] = 1.0, (.17, .06, -.90)
            if self.thing.end.length < .45:  # a cup or a torch is carried, not lowered
                self.low, pose["rh"] = 0.0, (.02, .52, -.42)
        if self.thing.hold == "palm" and (move is None or local > move["seconds"] + .3):
            if doing is None or doing["move"] in ("idle", "walk", "run"):
                pose["rh"] = (-.16, .46, -.44)
                if self.thing.second is not None:
                    pose["lh"] = (-.16, .46, -.44)

    def touch(self, body, others):
        """Brings hands to the ground, to another person or to the object. After the body is placed, before it is drawn."""
        person = self.actor.person
        if self.mouth:
            return
        move, local = self._written(body)
        wanted = reach_for(move, local) if move else {}
        gone = self.thing is not None and self._flight(body) is not None
        if self.thing is not None and not gone:
            self.thing.matrix = self.carried()
            if self.thing.hold == "body" and (move is None or local > move["seconds"] + FADE):
                wanted = {"rh": [("thing", 1.0)], "lh": [("thing_far", 1.0)]}
            elif self.thing.hold == "fist" and self.thing.second is not None and "lh" not in wanted and (move is None or local > move["seconds"] + FADE) and self.actor.part.base == "guard":
                wanted = {"lh": [("thing_far", 1.0)]}
        for slot, places in wanted.items():
            side = "left" if slot == "lh" else "right"
            for place, much in places:
                goal = self._goal(place, side, others, gone)
                if goal is None or much <= .001:
                    continue
                spot, along, palm = goal
                size = person.scale
                steer(person, side, spot - (along * GRIP[0] + palm * GRIP[1]) * size, along, palm, much)

    def _goal(self, place, side, others, gone):
        """(place for the middle of the hand, direction of the fingers, direction of the palm) in the world."""
        person = self.actor.person
        ahead, thumb, palm = hand_axes(person, side)
        here = person.point(f"{side}Hand") + ahead * GRIP[0] * person.scale
        if place in FLOOR:
            flat = Vector((ahead.x, ahead.y, 0))
            along = flat.normalized() if flat.length > .1 else self.actor.ahead.copy()
            return Vector((here.x, here.y, .030 * person.scale)) + UP * GRIP[1] * person.scale, along, -UP
        if place in PARTNER:
            other = min(others, key=lambda o: (o.person.point("chest") - person.point("chest")).length, default=None)
            if other is None:
                return None
            body, toward = other.person, (person.point("chest") - other.person.point("chest"))
            toward = Vector((toward.x, toward.y, 0)).normalized() if toward.length > .01 else -self.actor.ahead
            big = getattr(other, "size", body.scale)
            if place == "partner_hand" and has_hands(body):
                near = min(("left", "right"), key=lambda s: (body.point(f"{s}Hand") - here).length)
                there = body.point(f"{near}Hand") + hand_axes(body, near)[0] * GRIP[0] * body.scale
                return there + toward * .012, (there - person.point(f"{side}UpperArm")).normalized(), -toward
            spot = {"partner_face": body.head_point() + (toward * .085 - UP * .03) * big, "partner_back": body.point("chest") - toward * .13 * big,
                    "partner_shoulder": body.point(f"{'right' if side == 'left' else 'left'}UpperArm", (0, 0, .05)) if has_hands(body) else body.point("chest") + UP * .1 * big}.get(place, body.point("chest") + toward * .14 * big)
            way = (spot - person.point(f"{side}UpperArm"))
            return spot, way.normalized(), toward if place == "partner_back" else -toward if place != "partner_shoulder" else (-UP - toward * .5).normalized()
        if place in THING and self.thing is not None and not gone:
            thing, turn = self.thing, self.thing.matrix.to_3x3()
            x, y, z = (turn.col[i].normalized() for i in range(3))
            if place in ("thing_far", "thing_farther"):
                spot = thing.point("second") + x * (.11 if place == "thing_farther" else 0)
                return (spot, y, (z - x * .2).normalized() * -1) if thing.hold == "body" else (spot, z, -y) if thing.hold == "fist" else (spot, -y, -z)
            if thing.hold == "fist" and side == "right":
                return None  # the hand that has it cannot go to it
            spot = thing.point() + (y if thing.hold == "body" else z) * {"thing_up": .09, "thing_down": -.09}.get(place, 0.0) * (1 if thing.hold != "ground" else .5)
            if thing.hold == "ground":
                spot = Vector((spot.x, spot.y, float(thing.high[2] - thing.low[2]))) + UP * .02 + self.actor.ahead * {"thing_up": .10, "thing_down": -.08}.get(place, 0.0)
                return spot, self.actor.ahead.copy(), -UP
            return spot, (x + y * -.35).normalized(), -z
        return None

    def curl(self, face, body):
        """Closes the fingers around what is held."""
        if self.thing is None or self.mouth or self._flight(body) is not None:
            return
        shut = [[CURLS[self.thing.hold]] * 3] * 5
        face["right_curl"] = shut
        if self.thing.second is not None and self.thing.hold != "ground":
            face["left_curl"] = shut

    def place(self, body):
        """Puts the object where it belongs now, once the hands are where they will be drawn."""
        if self.thing is not None:
            flight = self._flight(body)
            self.thing.put(flight if flight is not None else self.carried())
