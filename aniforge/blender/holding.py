"""Objects made for one film, and hands that hold them, lean on the ground, touch the own body or somebody else.

shared/world.py says what an object is. Here it gets a shape and paint, and a place in every frame: in a fist, on a palm, in front
of the belly or on the ground. After it was let go it flies and falls, or the other one has it.
"""

import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from constructed import geometry
from look import add_outline, glow, linear, mesh_object
from moves import ease, tipped
from paint import paint
from people import FORWARD, LEFT, UP, join, toward, turned
from performance import steer

GRIP = .060, .027  # from the wrist to the middle of a closed hand: along the hand, and out of the palm
CURLS = {"weapon": .96, "fist": .96, "hang": .96, "palm": .22, "body": .55, "ground": 0}
FALL = 9.81
LOB = 1.45  # metres that a ball goes up before somebody kicks it over the own head
FADE = .22  # seconds in which a hand lets go of a place after an action
# Fingers of an empty hand, as the share of a fist: index, middle, ring, little, thumb.
FINGERS = {"open": [[.06] * 3] * 5, "fist": [[1.0] * 3] * 5, "point": [[.03] * 3, [.92] * 3, [.95] * 3, [.96] * 3, [.55] * 3]}


def reach_for(entry, local):
    """{"left": {place: how much}, "right": ...}: which places the hands go to at this moment of an action."""
    out = {"left": {}, "right": {}}
    beats = entry.get("places")
    if not beats:
        return out
    for column, side in ((1, "left"), (2, "right")):
        n = next((n for n, beat in enumerate(beats) if local <= beat[0]), None)
        if n is None:
            place = beats[-1][column]
            if place:
                out[side][place] = 1.0 if entry.get("stay") else 1 - ease((local - beats[-1][0]) / FADE)
            continue
        before, after = beats[max(0, n - 1)], beats[n]
        f = ease((local - before[0]) / max(.01, after[0] - before[0])) if n else 1.0
        for place, much in ((before[column], 1 - f), (after[column], f)):
            if place and much > .001:
                out[side][place] = min(1.0, out[side].get(place, 0) + much)
    return out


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


def tipped_over(pose):
    return tipped(pose) > 40


def has_hands(person):
    return getattr(person, "stance", "person") in ("person", "upright") and all(f"{side}{part}" in person.rest for side in ("left", "right") for part in ("UpperArm", "LowerArm", "Hand"))


class Thing:
    """One object in one shot."""

    def __init__(self, recipe, where):
        self.name, self.hold, self.weapon = recipe["id"], "fist" if recipe["hold"] == "weapon" else recipe["hold"], recipe["hold"] == "weapon"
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
        self.marks = []  # (moment, place) of everything it hits
        self.mouth = not has_hands(actor.person)

    def weapon(self):
        """"two" for a weapon with room for the second hand, "one" for any other, None without one."""
        return None if self.mouth or not self.thing or not self.thing.weapon else "two" if self.thing.second is not None else "one"

    def busy(self):
        """What keeps the right hand from anything else: "two" or "one" for a weapon, "full" for a suitcase or a cup. None: it is free."""
        full = self.thing and not self.mouth and (self.thing.hold in ("fist", "hang") or self.thing.hold == "palm" and self.thing.second is None)
        return self.weapon() or ("full" if full else None)

    def _uses(self, act):
        """Whether this action does something with the object. All others leave the arm to it."""
        entry = act["entry"] if act else {}
        return bool(entry.get("armed") or entry.get("release") is not None or entry.get("takes") is not None or act and act["move"] in ("show", "admire", "aim", "eat", "drink", "play", "work", "hammer", "stir", "guard", "parry", "duck", "slide"))

    # --- where the object is ---

    def _waiting(self, body):
        """(where it lies until somebody picks it up, how much of that is left), or None if they have it already."""
        act = next((a for a in self.actor.part.acts if a["entry"].get("takes") is not None), None)
        if act is None or act["move"] == "catch":
            return None
        moment = act["start"] + act["entry"]["takes"]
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

    def _fist(self):
        """(wrist, along the hand, towards the thumb, out of the palm, where the object points) of the right hand, as the wrist turns it for what it holds."""
        person = self.actor.person
        wrist, elbow = person.point("rightHand"), person.point("rightLowerArm")
        arm = (wrist - elbow).normalized()
        pose = person.pose
        out, ahead, up = pose.get("blade", (0, .6, .6))
        root = turned(UP, pose["turn"]) @ turned(FORWARD, -pose.get("tip", 0)) @ turned(LEFT, pose["pitch"]) @ turned(UP, pose.get("roll", 0))
        blade = (person.world.to_quaternion() @ root @ toward(-out, ahead, up)).normalized()
        for moment, place in self.marks:  # the wrist brings a weapon round to what it hits
            much = 1 - ease(max(moment - person.clock, (person.clock - moment) * .6) / .10)
            if much > 0:
                blade = Quaternion().slerp(blade.rotation_difference((place - wrist).normalized()), much) @ blade
        far = self.thing.end.length
        if wrist.z + blade.z * far < .05:  # it does not go into the ground
            flat = Vector((blade.x, blade.y, 0))
            flat = flat.normalized() if flat.length > .05 else self.actor.ahead.copy()
            down = max(-.98, min(.5, (.05 - wrist.z) / far))
            blade = flat * math.sqrt(1 - down * down) + UP * down
        # A wrist bends only so far. Between the hand and what it holds there are 50 to 105 degrees.
        angle = math.degrees(blade.angle(arm))
        wanted = max(50, min(105, angle))
        axis = blade.cross(arm)
        axis = axis.normalized() if axis.length > 1e-4 else blade.orthogonal().normalized()
        along = Quaternion(axis, math.radians(wanted)) @ blade
        thumb = (blade - along * blade.dot(along)).normalized()
        return wrist, along, thumb, along.cross(thumb) * -1, blade

    def grip(self, side="right"):
        """The middle of the closed hand, in the world."""
        person = self.actor.person
        if side == "right" and self.thing is not None and self.thing.hold == "fist" and not self.mouth:
            wrist, ahead, _, palm, _ = self._fist()
            return wrist + (ahead * GRIP[0] + palm * GRIP[1]) * person.scale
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
            ahead = self.actor.heading(person.clock) if small else self.actor.ahead
            place = Vector((start.x, start.y, 0)) + ahead * (.42 * person.scale + max(0, -thing.low[1])) + UP * -thing.low[2]
            act = self.actor.part.act_at(person.clock)
            if small and act and act["move"] == "overhead_kick":  # flicked up first, so that it hangs in the air where the foot comes
                place += UP * LOB * person.scale * (1 - (1 - max(0.0, min(1.0, (person.clock - act["start"] - .16) / (act["entry"]["release"] - .16)))) ** 2)
            side = UP.cross(ahead) * -1
            spun = axes(side, UP).to_4x4()
            if small:
                gone = (person.world.translation - self.actor.place).dot(ahead)
                middle = Vector((thing.low + thing.high) / 2)
                spun = Matrix.Translation(spun.to_3x3() @ middle) @ Quaternion(side, -gone / max(.03, float(thing.high[2] - thing.low[2]) / 2)).to_matrix().to_4x4() @ spun @ Matrix.Translation(-middle)
            return Matrix.Translation(place) @ spun
        if self.mouth:
            spot = person.tip("jaw") if hasattr(person, "mark") else person.head_point()
            return Matrix.Translation(spot) @ axes(turn @ person.turns[getattr(person, "head", "head")] @ LEFT, UP).to_4x4()
        if thing.hold == "body":
            chest = turn @ person.turns["chest"]
            spot = person.point("chest", (-.04, -.118, -.19)) + chest @ FORWARD * min(.16, thing.back)
            return Matrix.Translation(spot) @ axes(chest @ (LEFT * .94 + UP * .34), chest @ FORWARD).to_4x4()
        if thing.hold == "hang":  # by its own weight, or it stands on the ground beside whoever is down there
            ahead = turn @ person.turns["chest"] @ FORWARD
            ahead = Vector((ahead.x, ahead.y, 0))
            place = self.grip()
            place.z = max(place.z, .01 - float(thing.low[2]))
            return Matrix.Translation(place) @ axes(ahead if ahead.length > .3 else self.actor.ahead, UP).to_4x4()
        if thing.hold == "palm":
            ahead, thumb, palm = hand_axes(person, "right")
            if thing.second is None:
                return Matrix.Translation(self.grip() + palm * (.022 + max(0, -float(thing.low[2])))) @ axes(ahead, palm).to_4x4()
            left, right = self.grip("left"), self.grip("right")
            return Matrix.Translation((left + right) / 2) @ axes(left - right, UP + turn @ FORWARD * -.35).to_4x4()
        _, ahead, _, _, blade = self._fist()
        return Matrix.Translation(self.grip()) @ axes(blade, ahead).to_4x4()

    def _flight(self, body):
        """Where it is after somebody has let it go, or None while they still have it."""
        act = next((a for a in reversed(self.actor.part.acts) if a["start"] <= body and a["entry"].get("release") is not None), None)
        if act is None:
            return None
        moment = act["start"] + act["entry"]["release"]
        if body < moment:
            return None
        other = act.get("goal")
        if act["move"] == "give" and other is not None:  # from hand to hand
            mine, theirs = self.carried(), other.holder.offered(self.thing)
            return mine.lerp(theirs, ease((body - moment) / .30)) if theirs is not None else mine
        if self.flown is None or self.flown[0] != moment:
            person = self.actor.person
            before = person.turns, person.places, person.world, person.clock, person.pose
            self.actor.stand(moment)
            start, ahead = self.carried(), self.actor.heading(moment)
            person.turns, person.places, person.world, person.clock, person.pose = before
            way, speed, up = ahead, 9.0, 1.8
            if self.thing.hold == "ground":  # it was kicked
                speed, up = 14.0, 4.0
            if act["move"] == "put_down":
                speed, up = .2, 0.0
            if act["move"] == "overhead_kick":  # over the head, to where the back pointed
                start, way, speed, up = Matrix.Translation(person.place_of_kick if hasattr(person, "place_of_kick") else start.translation) @ start.to_3x3().to_4x4(), -ahead, 13.0, 1.0
            if other is not None and act["move"] == "throw":
                spot = other.person.point("chest") if other.person.places else other.place + UP * 1.1
                far = spot - start.translation
                time = max(.14, Vector((far.x, far.y, 0)).length / speed)
                way, up = Vector((far.x, far.y, 0)).normalized(), far.z / time + FALL * time / 2
            self.flown = moment, start, way * speed, up
        moment, start, way, up = self.flown
        t, floor = body - moment, max(.02, float(-self.thing.low.min()) * .4)
        catches = next((a["start"] + a["entry"]["takes"] for a in other.part.acts if a["move"] == "catch"), None) if other is not None else None
        if catches is not None and body >= catches:
            theirs = other.holder.offered(self.thing)
            if theirs is not None:
                return theirs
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

    def offered(self, thing):
        """Where somebody else's object is once this one has it."""
        if self.mouth or not self.actor.person.places:
            return None
        mine, self.thing = self.thing, thing
        try:
            return self.held()
        finally:
            self.thing = mine

    # --- what the hands do ---

    def ready(self, pose, body):
        """Changes a pose so that the arms carry what they hold. Before the body is placed."""
        if self.thing is None or self.mouth or self._flight(body) is not None:
            return
        act = self.actor.part.act_at(body)
        waits = self._waiting(body)
        if waits and waits[1] > .5:
            return
        entry, local = (act["entry"], body - act["start"]) if act else ({}, 9.0)
        much = 1.0
        if self._uses(act):
            long = entry["seconds"]
            much = max(1 - ease(local / .3), 0.0 if entry.get("stay") or entry.get("loop") or local < long else ease((local - long) / .4))
        posture = self.actor.part._ends(act) if act else self.actor.part.posture
        if self.thing.hold == "fist" and much:
            if self.thing.weapon and posture == "guard":
                return
            if tipped_over(pose):
                hand, blade = pose["rh"], (.75, .10, -.10)
            elif self.thing.weapon:  # the arm hangs, and the point is low in front
                hand, blade = pose["rh"] if "gait" in entry else (.16, .10, -.90), pose["blade"] if "gait" in entry else (.10, .72, -.66)
            else:  # a torch, a cup or an umbrella is carried upright
                hand, blade = (.04, .52, -.44), (.06, .10, 1.0)
            pose["rh"] = tuple(a + (b - a) * much for a, b in zip(pose["rh"], hand))
            pose["blade"] = tuple(a + (b - a) * much for a, b in zip(pose["blade"], blade))
        if self.thing.hold == "hang" and much:  # as far from the leg as it is thick, and it swings a little with the steps
            hand = (min(.42, .10 + 1.6 * float(max(-self.thing.low[1], self.thing.high[1]))), .02 + .25 * pose["rh"][1] * ("gait" in entry), -.96)
            pose["rh"] = tuple(a + (b - a) * much for a, b in zip(pose["rh"], hand))
        if self.thing.hold == "palm" and much:
            both = ("rh", "lh") if self.thing.second is not None else ("rh",)
            for hand in both:
                pose[hand] = tuple(a + (b - a) * much for a, b in zip(pose[hand], (-.16, .50, -.44)))

    def _wanted(self, body):
        """The places to which each hand goes now, also those that it is just leaving."""
        part = self.actor.part
        act = part.act_at(body)
        if act is None:
            return {"left": {}, "right": {}}
        local = body - act["start"]
        wanted = reach_for(act["entry"], local % act["entry"]["seconds"] if act["entry"].get("loop") else local)
        if local < FADE and part.acts.index(act):
            before = part.acts[part.acts.index(act) - 1]
            for side, places in reach_for(before["entry"], act["start"] - before["start"]).items():
                for place, much in places.items():
                    wanted[side][place] = max(wanted[side].get(place, 0), much * (1 - ease(local / FADE)))
        return wanted

    def touch(self, body, others):
        """Brings hands to the ground, to the own body, to another person or to the object. After the body is placed, before it is drawn."""
        person = self.actor.person
        if self.mouth or not has_hands(person):
            return
        wanted, act = self._wanted(body), self.actor.part.act_at(body)
        gone = self.thing is not None and self._flight(body) is not None
        waits = self.thing is not None and self._waiting(body)
        if self.busy() and not gone and not (waits and waits[1] > .5) and not self._uses(act):
            wanted["right"] = {}
        if self.thing is not None and not gone:
            if self.thing.hold == "hang" and not (waits and waits[1] > .5):
                along, palm = -UP, person.world.to_quaternion() @ person.turns["chest"] @ LEFT
                spot = person.point("rightHand") + (along * GRIP[0] + palm * GRIP[1]) * person.scale
                spot.z = max(spot.z, .01 - float(self.thing.low[2]))
                steer(person, "right", spot - (along * GRIP[0] + palm * GRIP[1]) * person.scale, along, palm, 1.0)
            if self.thing.hold == "fist" and not (waits and waits[1] > .5):
                wrist, along, thumb, palm, _ = self._fist()
                steer(person, "right", wrist, along, palm, 1.0)
            self.thing.matrix = self.carried()
            if self.thing.hold == "body" and not (act and act["move"] == "play"):
                wanted = {"right": {"thing": 1.0}, "left": {"thing_far": 1.0}}
            elif self.weapon() == "two" and not wanted["left"]:
                entry, local = (act["entry"], body - act["start"]) if act else ({}, 0.0)
                both = entry.get("two", entry.get("armed") or act and act["move"] in ("guard", "parry", "duck") or not act)
                holds = 1.0 if both and (self.actor.part._ends(act) if act else self.actor.part.posture) == "guard" else 0.0
                if entry.get("two") is False:  # one hand strikes, the other one comes back afterwards
                    holds = max(1 - ease(local / .20), ease((local - entry["seconds"] + .35) / .3))
                wanted["left"] = {"thing_far": holds} if holds > .001 else {}
        for side, places in wanted.items():
            for place, much in sorted(places.items(), key=lambda item: item[1]):
                goal = self._goal(place, side, others, gone)
                if goal is None:
                    continue
                spot, along, palm = goal
                steer(person, side, spot - (along * GRIP[0] + palm * GRIP[1]) * person.scale, along, palm, much)

    def _own_body(self, place, side):
        """Places on the own body: they turn with the head, the chest or the hips."""
        person, sign = self.actor.person, 1 if side == "left" else -1
        turn = person.world.to_quaternion()

        def on(bone, spot, along, palm, middle=None):
            """spot, along, palm: (towards this hand's side, forwards, up)"""
            now = turn @ person.turns[bone]
            here = middle if middle is not None else person.point(bone)
            return here + now @ toward(spot[0] * sign, *spot[1:]) * size, (now @ toward(along[0] * sign, *along[1:])).normalized(), (now @ toward(palm[0] * sign, *palm[1:])).normalized()
        size, head, big = person.scale, person.head_point(), getattr(person, "big", 1.0) * person.scale
        if place in ("chin", "mouth", "eyes", "eye", "cheek", "forehead", "ear"):
            spot, along, palm = {"chin": ((-.010, .100, -.142), (-.50, .10, .75), (.0, -.75, .55)), "mouth": ((.004, .128, -.096), (-.93, .05, .22), (0, -1, 0)), "eyes": ((.034, .124, -.012), (-.25, .0, .95), (0, -1, 0)),
                                 "eye": ((.036, .118, -.016), (-.55, .10, .80), (0, -1, 0)), "cheek": ((.076, .082, -.050), (-.20, -.10, .95), (-.55, -.80, 0)), "forehead": ((.058, .118, .062), (-.78, .20, .45), (-.10, -.55, -.85)),
                                 "ear": ((.110, .020, -.010), (-.10, .10, .98), (-.90, -.40, 0))}[place]
            now = turn @ person.turns["head"]
            return head + now @ toward(spot[0] * sign, *spot[1:]) * big, (now @ toward(along[0] * sign, *along[1:])).normalized(), (now @ toward(palm[0] * sign, *palm[1:])).normalized()
        if place == "heart":
            return on("chest", (-.03 if side == "right" else .03, .128, .055), (-.86, .10, .42), (0, -1, 0))
        if place == "belly":
            return on("spine", (-.02, .135, -.02), (-.95, .10, .05), (0, -1, 0))
        if place == "hip":
            return on("hips", (.142, .030, .045), (-.25, .80, -.52), (-1, 0, 0))
        if place == "knee":
            leg = person.point(f"{side}LowerLeg")
            thigh = (leg - person.point(f"{side}UpperLeg")).normalized()
            front = (turn @ person.turns[f"{side}UpperLeg"] @ FORWARD).normalized()
            return leg - thigh * .055 * size + front * .075 * size, (thigh * .8 + front * .25).normalized(), -front
        if place in ("other_arm", "other_arm_low", "other_elbow"):
            other = "right" if side == "left" else "left"
            top, elbow = person.point(f"{other}UpperArm"), person.point(f"{other}LowerArm")
            along = (elbow - top).normalized()
            out = (turn @ person.turns["chest"] @ LEFT) * -sign
            f = {"other_arm": .52, "other_arm_low": .78, "other_elbow": .90}[place]
            ahead = turn @ person.turns["chest"] @ FORWARD
            return top.lerp(elbow, f) + (out * .035 + ahead * .055) * size, (out * .85 - ahead * .10 + UP * .15).normalized(), (-out * .25 - ahead).normalized()
        if place == "other_hand":
            now = turn @ person.turns["chest"]
            return person.point("chest") + now @ toward(.014 * sign, .245, .075) * size, (now @ toward(0, .42, .90)).normalized(), (now @ toward(-sign, 0, 0)).normalized()
        if place == "palm_up":
            ahead, _, _ = hand_axes(person, side)
            flat = (ahead - UP * ahead.z * .7).normalized()
            wrist = person.point(f"{side}Hand")
            palm = (UP - flat * flat.z).normalized()
            return wrist + (flat * GRIP[0] + palm * GRIP[1]) * size, flat, palm
        return None

    def _goal(self, place, side, others, gone):
        """(place for the middle of the hand, direction of the fingers, direction of the palm) in the world."""
        person = self.actor.person
        ahead, thumb, palm = hand_axes(person, side)
        here = person.point(f"{side}Hand") + ahead * GRIP[0] * person.scale
        if place.startswith("ground"):
            flat = Vector((ahead.x, ahead.y, 0))
            along = flat.normalized() if flat.length > .1 else self.actor.ahead.copy()
            return Vector((here.x, here.y, .030 * person.scale)) + UP * GRIP[1] * person.scale, along, -UP
        if place.startswith("partner"):
            other = min(others, key=lambda o: (o.person.point("chest") - person.point("chest")).length, default=None)
            if other is None:
                return None
            body, between = other.person, (person.point("chest") - other.person.point("chest"))
            between = Vector((between.x, between.y, 0)).normalized() if between.length > .01 else -self.actor.ahead
            big = getattr(other, "size", body.scale)
            if place == "partner_hand" and has_hands(body):
                near = min(("left", "right"), key=lambda s: (body.point(f"{s}Hand") - here).length)
                there = body.point(f"{near}Hand") + hand_axes(body, near)[0] * GRIP[0] * body.scale
                return there + between * .012, (there - person.point(f"{side}UpperArm")).normalized(), -between
            across = UP.cross(between) * (1 if side == "left" else -1)
            if place in ("partner_back", "partner_waist") and has_hands(body):
                low = place == "partner_waist"
                middle = body.point("spine" if low else "chest") + UP * (.02 if low else .10) * big
                return middle - between * .125 * big + across * -.03 * big, (-across * .9 + UP * (.1 if low else .35)).normalized(), between
            if place == "partner_head" and body.head_point().z < person.point(f"{side}UpperArm").z + .42 * person.scale:  # a child cannot reach the head of a grown-up
                top = body.head_point() + UP * .115 * big * getattr(body, "big", 1.0) + between * .02
                return top, (-between * .9 + UP * .1).normalized(), -UP
            spot = {"partner_face": body.head_point() + (between * .085 - UP * .03) * big,
                    "partner_shoulder": body.point(f"{'right' if side == 'left' else 'left'}UpperArm", (0, 0, .05)) if has_hands(body) else body.point("chest") + UP * .1 * big,
                    "partner_head": body.point(f"{'right' if side == 'left' else 'left'}LowerArm") if has_hands(body) else body.point("chest")}.get(place, body.point("chest") + between * .14 * big)
            way = (spot - person.point(f"{side}UpperArm"))
            return spot, way.normalized(), -between if place != "partner_shoulder" else (-UP - between * .5).normalized()
        if place.startswith("thing"):
            if self.thing is None or gone:
                return None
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
                aside = UP.cross(self.actor.ahead) * (.07 if side == "left" else -.07) * person.scale
                return spot + aside, self.actor.ahead.copy(), -UP
            return spot, (x + y * -.35).normalized(), -z
        return self._own_body(place, side)

    def curl(self, face, body):
        """Closes the fingers around what is held, and shapes the empty hands."""
        act = self.actor.part.doing(body)
        shape = FINGERS.get(act["entry"].get("fingers")) if act else None
        if shape:
            left = act["how"].get("side") == "left" or bool(self.busy()) and act["how"].get("side") != "right"
            for side in ("left", "right"):
                if act["entry"]["fingers"] != "point" or (side == "left") == left:
                    face[f"{side}_curl"] = shape
        if self.thing is None or self.mouth or self._flight(body) is not None:
            return
        waits = self._waiting(body)
        if waits and waits[1] > .5:
            return
        shut = [[CURLS[self.thing.hold]] * 3] * 5
        if self.thing.hold != "ground":
            face["right_curl"] = shut
            if self.thing.second is not None and (self.thing.hold != "fist" or self._wanted(body)["left"] or self.actor.part.posture == "guard"):
                face["left_curl"] = shut

    def place(self, body):
        """Puts the object where it belongs now, once the hands are where they will be drawn."""
        if self.thing is not None:
            flight = self._flight(body)
            self.thing.put(flight if flight is not None else self.carried())
