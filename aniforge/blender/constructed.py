"""Generate a rigidly skinned character from a checked plan. Axes match the shot solver."""
import math

import numpy as np
from mathutils import Vector, Quaternion

from formats import check_build
from look import flat, linear, mesh_object, toon
from moves import REST
from people import Body, FORWARD, LEFT, UP, ball, mirrored, reach, tube, turned
from stage import box


def geometry(form):
    points = form["points"]
    if form["shape"] == "ellipsoid":
        return ball(*points, 24, 16)
    if form["shape"] == "box":
        return box(points[0], np.array(points[1]) * 2)
    if form["shape"] == "sweep":
        return tube([p[:3] for p in points], [p[3:] for p in points], 14)
    return np.asarray(points, float), form["triangles"]


def seat_detail(points, shell):
    """Extend the back of a raised face plate into its support, keeping the sculpted front intact."""
    centre, radii = np.asarray(shell, float)
    local = (points - centre) / radii
    if local[:, 1].max() >= 0 or np.linalg.norm(local, axis=1).min() < 1:
        return points
    distance = 1 - local[:, 0]**2 - local[:, 2]**2
    back = np.isclose(points[:, 1], points[:, 1].max())
    if np.count_nonzero(back) < 2 or not np.any(~back) or not np.all(distance[back] > 0):
        return points
    surface = centre[1] - radii[1] * np.sqrt(distance[back])
    if (surface - points[back, 1]).max() > radii[1] * .6:
        return points
    result = points.copy()
    result[back, 1] = surface + .03 * radii[1]
    return result


class Constructed(Body):
    feet = ()  # its legs turn at the hip and do not bend, so they cannot hold on to a spot
    def __init__(self, character, collection):
        plan = character["source"]["plan"]
        errors = check_build(plan)
        if errors:
            raise ValueError(errors[0])
        self.id, self.where = character["id"], collection
        self.bones = plan["bones"]
        meshes = []
        for form in plan["forms"]:
            shape = geometry(form)
            meshes.append((form["bone"], form, shape))
            if form["mirror"]:
                meshes.append((form["mirror"], form, mirrored(shape)))
        # Extend toe and ankle roots into the boot on the same bone. Preserve the sculpted tips.
        legs = {b["name"] for b in self.bones if b["motion"].endswith("_leg")}
        for name in legs:
            boots = [points for joint, form, (points, _) in meshes if joint == name and form["shape"] == "box"]
            if not boots:
                continue
            boot = min(boots, key=lambda p: p[:, 2].min())
            low, high = boot.min(0), boot.max(0)
            for joint, form, (points, _) in meshes:
                if joint != name or form["shape"] != "sweep":
                    continue
                first, last = points[:14], points[-14:]
                ring = min((first, last), key=lambda r: np.linalg.norm(r.mean(0) - boot.mean(0)))
                centre = ring.mean(0)
                delta = np.clip(centre, low, high) - centre
                if 0 < np.linalg.norm(delta) < .3 * np.linalg.norm(high-low):
                    ring += delta + .12 * (boot.mean(0) - centre)
        head = next(b["name"] for b in self.bones if b["motion"] in ("head", "focus"))
        shells = [form["points"] for name, form, _ in meshes if name == head and form["shape"] == "ellipsoid" and form["finish"] == "cel"]
        if shells:
            shell = max(shells, key=lambda pair: math.prod(pair[1]))
            meshes = [(name, form, (seat_detail(points, shell), faces) if name == head and form["shape"] == "mesh"
                       else (points, faces)) for name, form, (points, faces) in meshes]
        vertices = np.concatenate([shape[0] for _, _, shape in meshes])
        low, high = vertices.min(0), vertices.max(0)
        w, d, h = high - low
        if min(w, d, h) < 1 or max(w, d, h) / min(w, d, h) > 20:
            raise ValueError("The design is flat or too elongated. Give the character more volume.")
        unit = min(1.78 / h, 2.55 / math.hypot(w, d))
        offset = np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]])
        self.height, self.span = h * unit, math.hypot(w, d) * unit
        self.rest = {b["name"]: Vector((np.array(b["pivot"]) - offset) * unit) for b in self.bones}
        if any(p.length > 4 for p in self.rest.values()):
            raise ValueError("Move the bone pivots closer to the model.")
        parents = {b["name"]: b["parent"] for b in self.bones if b["parent"]}
        self.bind(self.armature_for(self.rest, parents), {name: name for name in self.rest})
        self.root = self.bones[0]["name"]
        self.by_motion = {b["motion"]: b["name"] for b in self.bones}
        self.head = head
        self.scatter, self.duration = "cycle", 2.
        self.floating = any(k in self.by_motion for k in ("disk", "orbit"))
        self.leg = max(.25, min(.86, self.rest[self.root].z))
        self.stepping = "left_thigh" in self.by_motion
        if self.stepping and character["source"].get("assembly") == "theropod":
            self.manner = "theropod"
        if self.stepping:
            self.feet = ("lf", "rf")
            self.leg = max(.1, self.rest[self.by_motion["left_thigh"]].z)
        self.eyes, limits = [], {}
        materials, solids = {}, {}
        for i, (name, form, (points, faces)) in enumerate(meshes):
            points = (points - offset) * unit
            finish, colour = form["finish"], form["colour"]
            key = finish, colour
            if key not in materials:
                paint = flat if finish in ("eye", "light") else toon
                materials[key] = paint(f"{finish} {colour}", linear(colour))
            item = mesh_object(f"{name} {i:02}", points, faces, materials[key], smooth=finish != "facet", where=collection)
            self.dress(item, {name: 1.0}, outline=finish not in ("eye", "light"), open_edge=form["shape"] == "mesh")
            limits.setdefault(name, []).append(points)
            if finish not in ("eye", "light"):
                dimensions = points.max(0) - points.min(0)
                volume = float(dimensions.prod())
                if name not in solids or solids[name][0] < volume:
                    centre = (points.max(0) + points.min(0)) / 2
                    solids[name] = (volume, centre, dimensions, materials[key])
            if finish == "eye":
                item.shape_key_add(name="Open")
                blink = item.shape_key_add(name="Blink")
                closed = points.copy()
                closed[:, 2] = closed[:, 2].mean() + .06 * (closed[:, 2] - closed[:, 2].mean())
                blink.data.foreach_set("co", closed.astype(np.float32).ravel())
                self.eyes.append(blink)
        self.connect_joints(solids)
        self.tips = {}
        for name, pieces in limits.items():
            points = np.concatenate(pieces)
            centre = (points.min(0) + points.max(0)) / 2
            if name == self.head:
                self.head_offset = Vector(centre) - self.rest[name]
            self.tips[name] = Vector((centre[0], centre[1], points[:, 2].min())) - self.rest[name]
        self.head_offset = getattr(self, "head_offset", Vector((0, 0, .1)))

    def connect_joints(self, solids):
        """Carry a socket on the parent and a stem on the child, touching at the pivot even in motion."""
        for bone in self.bones:
            name, parent, motion = bone["name"], bone["parent"], bone["motion"]
            if (not parent or parent not in solids or name not in solids
                    or motion in ("fixed", "ear", "orbit", "disk", "focus", "hinge")
                    or motion.endswith(("_thigh", "_shin", "_paw"))):
                continue
            _, centre, size, material = solids[name]
            _, anchor, parent_size, parent_material = solids[parent]
            at = np.array(self.rest[name])
            radius = min(.105 if motion == "head" else .072, .34 * np.median(size), .27 * np.median(parent_size))
            if radius < .004:
                continue
            # Interior joints need no extra geometry. For separated shells, bridge both sides of the joint.
            if all(np.linalg.norm((at - c) / np.maximum(s * .5, .001)) < .9
                   for c, s in ((centre, size), (anchor, parent_size))):
                continue
            for joint, point, paint in ((parent, anchor, parent_material), (name, centre, material)):
                if np.linalg.norm(point-at) > 2.7 * radius:
                    shape = tube([point, at], [radius * 1.18, radius], 14)
                    item = mesh_object(f"{name} link", *shape, paint, where=self.where)
                    self.dress(item, {joint: 1.0}, outline=False)
            item = mesh_object(f"{name} socket", *ball(at, (radius*1.12,)*3), material, where=self.where)
            self.dress(item, {parent: 1.0}, outline=False)

    def head_point(self):
        return super().point(self.head, self.head_offset)

    def point(self, role, offset=(0, 0, 0)):
        # Existing camera, contact and effects code uses these anatomical landmarks.
        if role in ("leftHand", "rightHand", "leftFoot", "rightFoot", "leftLowerLeg", "rightLowerLeg"):
            side = "left" if role.startswith("left") else "right"
            if self.feet and not role.endswith("Hand"):
                return super().point(self.by_motion[side + ("_paw" if role.endswith("Foot") else "_shin")], offset)
            limb = "_arm" if role.endswith("Hand") else "_leg"
            name = self.by_motion.get(side + limb, self.by_motion.get(side + "_wing", self.root))
            return super().point(name, self.tips.get(name, Vector()) * (.5 if role == "leftLowerLeg" else 1))
        if role in ("spine", "chest"):
            return super().point(self.root, offset)
        return super().point(role, offset)

    def elbow(self, limb):
        """Its limbs do not bend, so the trail of a blow starts where the limb is attached."""
        side = "left" if limb[0] == "l" else "right"
        part = self.by_motion.get(side + ("_arm" if limb[1] == "h" else "_leg"), self.root)
        return super().point(part)

    def solve(self, pose, aim=None):
        self.pose = pose
        return self.rotations(self.clock, 0)

    def step(self, side, turns, places):
        """Use the same foot targets as the shot's foot planting pass."""
        thigh, shin, paw = [self.by_motion[side + k] for k in ("_thigh", "_shin", "_paw")]
        hip = places[thigh]
        upper = self.rest[shin] - self.rest[thigh]
        lower = self.rest[paw] - self.rest[shin]
        _, y, z = self.pose[side[0]+"f"]
        target = self.rest[paw] + Vector((self.pose["side"], -y*self.leg, max(0, z)*self.leg))
        knee, foot = reach(hip, target, upper.length, lower.length, FORWARD)
        places[shin], places[paw] = knee, foot
        turns[thigh] = upper.rotation_difference(knee - hip)
        turns[shin] = lower.rotation_difference(foot - knee)
        turns[paw] = turned(LEFT, self.pose[side[0]+"t"]) if self.manner == "theropod" else Quaternion()

    def rotations(self, t, mouth):
        p = self.pose
        turns, places = {}, {}
        for bone in self.bones:
            name, parent, motion = bone["name"], bone["parent"], bone["motion"]
            if not parent:
                x, y, z = p["hips"]
                places[name] = self.rest[name] + Vector((p["side"] + x*self.leg, -y*self.leg, (p["up"] + z)*self.leg))
                if self.floating:
                    places[name] = self.rest[name] + UP*(.15+.035*math.sin(3*t))
                    turns[name] = Quaternion()
                    continue
                turns[name] = (turned(UP, p["turn"] + p["twist"] + p["hip_yaw"]) @
                               turned(LEFT, p["pitch"] + p["lean"] * .65) @ turned(FORWARD, -p["bend"]))
                continue
            if motion.endswith(("_shin", "_paw")):
                continue
            places[name] = places[parent] + turns[parent] @ (self.rest[name] - self.rest[parent])
            if motion.endswith("_thigh"):
                self.step(motion.split("_")[0], turns, places)
                continue
            rotation = Quaternion()
            if motion in ("orbit", "disk"):
                u = min(1., max(0., t/self.duration))
                spread = {"out": u, "in": 1-u}.get(self.scatter, math.sin(math.pi*u)**2)
                radius = self.rest[name] - self.rest[parent]
                phase = math.atan2(radius.z, radius.x)
                time = u + int(self.scatter == "in")
                angle = (160 if motion == "orbit" else 280)*time
                axis = FORWARD if motion == "orbit" else UP
                radial = turned(axis, angle + 9*spread*math.sin(3*phase)) @ radius
                places[name] = places[parent] + radial*(1 + spread*(.24+.14*math.sin(5*phase)))
                places[name].y += .24*spread*math.cos(4*phase)
                rotation = turned(axis,angle)
            elif motion == "hinge":
                rotation = turned(LEFT,-48*max(mouth, max(0,math.sin(t*5))**3))
            elif motion == "head":
                rotation = turned(UP, p["look"]) @ turned(LEFT, p["nod"] - .55*p["lean"]) @ turned(FORWARD, p["tilt"])
            elif motion == "jaw":
                rotation = turned(LEFT, 24 * mouth)
            elif motion == "ear":
                rotation = turned(LEFT, 5 * math.sin(4*t))
            elif motion == "tail":
                if self.manner == "theropod":
                    rotation = turned(UP, -1.5 * p["hip_yaw"] + 1.8 * math.sin(3*t)) @ turned(LEFT, -.55*p["lean"])
                else:
                    rotation = turned(UP, 16 * math.sin(3*t + self.rest[name].y))
            elif motion.endswith(("_arm", "_wing", "_leg")):
                sign = 1 if motion.startswith("left") else -1
                leg = motion.endswith("_leg")
                key = ("l" if sign == 1 else "r") + ("f" if leg else "h")
                def direction(target):
                    x, y, z = target
                    return Vector((sign*x, -y, z - int(leg))).normalized()
                rotation = direction(REST[key]).rotation_difference(direction(p[key]))
                if leg:
                    places[name].z += max(0, p[key][2]) * self.leg
                if motion.endswith("_wing"):
                    rotation = rotation @ turned(FORWARD, sign * (5 + 4*math.sin(t*4)))
            turns[name] = turns[parent] @ rotation
        return turns, places

    def show(self, face, t, wind=.35):
        self.turns, self.places = self.rotations(t, min(1, max(face["gap"], sum(face["mouth"].values()))))
        for key in self.eyes:
            key.value = face["blink"]
        self.apply()
