"""Wrist rescue blocking and wrist-space contact, shared by all production approaches."""
import math

from mathutils import Vector

from people import FORWARD, framed, reach
from timing import ramp


def fixed_foot(person, side, anchor):
    upper, lower, foot = (side + part for part in ("UpperLeg", "LowerLeg", "Foot"))
    rest, pos, turns = person.rest, person.places, person.turns
    a, b = rest[lower] - rest[upper], rest[foot] - rest[lower]
    pole = FORWARD.copy()
    joint, placement = reach(pos[upper], person.world.inverted() @ anchor, a.length, b.length, pole)
    for bone, link, delta in ((upper, a, joint-pos[upper]), (lower, b, placement-joint)):
        turns[bone] = (framed(delta, pole) @ framed(link, FORWARD).transposed()).to_quaternion()
    pos[lower], pos[foot] = joint, placement


class Rescue:
    """Keeps the falling actor, rescuer and wrist named through cuts and edits."""

    def __init__(self, performance):
        from performance import steer
        self.steer = steer
        self.performance = performance
        notes = performance.notes
        self.length = performance.length
        self.sheet = notes.get("timing")
        self.roles = notes.get("rescue") or dict(notes["contact"], phase="grip")
        binding = self.roles
        self.phase = binding["phase"]
        self.actor, self.target = binding["actor"], binding["target"]
        self.a = performance.studio.people[self.actor]
        self.b = performance.studio.people[self.target]
        self.hand, self.wrist = binding["side"], binding["target_side"]
        self.anchor = {}
        self.goal = None
        self.forearm = None
        self.closure = 0.
        self.proof = []
        self.pressure = 0.
        self.locks = set(notes.get("locks", []))
        self.attempts = []
        self.visibility = []
        self.issues = []
        self.splash = None
        self.previous = None
        self.camera_offset = notes.get("angle", 0)
        if self.sheet:
            self.layout()
            # The small exposed section of wrist is fitted to the recipient's scale.
            shape = getattr(self.b, "shape", None)
            radius = (shape["lower_arm"][-1] * self.b.build if shape else .023) * self.b.scale
            self.radius = radius
            self.recipe = notes["drawing_art"]
            self.wrap = self.a.fit_wrist(self.hand, radius, self.recipe) if hasattr(self.a, "fit_wrist") else None

    def layout(self):
        """Resolve implausible stage distances once, before the actors start moving."""
        actors = self.performance.shot.actors
        helper, partner = actors[self.actor], actors[self.target]
        span = partner.place-helper.place
        reach = self.a.arm*self.a.scale+self.b.arm*self.b.scale
        limit = .83*reach
        if span.length > limit:
            excess = (span.length-limit)*1000
            self.attempts.append(dict(frame=1, attempt=1, issue="starting marks exceed reach",
                                      excess_mm=round(excess,2), action="hold" if "marks" in self.locks else "restage"))
            if "marks" not in self.locks:
                centre = helper.place.lerp(partner.place,.5)
                half = span.normalized()*(limit*.5)
                helper.place, partner.place = centre-half, centre+half
        if abs(span.x) < .23 and "camera" not in self.locks:
            self.camera_offset += 22 if span.y >= 0 else -22
            self.attempts.append(dict(frame=1, attempt=2, issue="overlapping silhouettes", excess_mm=0,
                                      action="rotate camera", degrees=self.camera_offset))

    def fraction(self, n, start, end):
        return ramp(n, start * (self.length - 1), end * (self.length - 1))

    def release_pose(self, helper, pose, amount):
        """Share the hand-off pose across the wrist and recovery shots."""
        side = self.hand if helper else self.wrist
        active, free = ("lh", "rh") if side == "left" else ("rh", "lh")
        # The free arm is still balancing the body when the loaded hand lets go.
        contact = (.21,.81,-.03) if helper else (.14,.62,.075)
        balancing = (.39,-.59,-.48) if helper else (.58,.08,.08)
        def settle(start, end):
            return tuple(a+(b-a)*amount for a,b in zip(start,end))
        pose[active] = settle(contact, (.15,.09,-.94))
        pose[free] = settle(balancing, (.19,-.08,-.93))

    def act(self, name, pose, face, body, frame, silent):
        if name not in (self.actor, self.target):
            return
        helper = name == self.actor
        u = self.fraction
        facing = 1 if self.hand == "right" else -1
        pose.update(nod=1.5, tilt=0., look=(-23. if helper else 21.)*facing)
        # A held torso can carry independent gaze, lip, and lid changes.
        face["look"] = (.68 if helper else -.56)*facing
        if self.phase == "slip":
            face["blink"] = 0.
            loses = u(body,.075,.27)
            hangs = loses - .17*u(body,.60,1)
            if helper:
                arrive = u(body,.70,1)
                pose.update(fwd=-1.43 + .11*arrive, lean=4+11*arrive, look=(-39+23*u(body,.53,.75))*facing,
                            rh=(.2,.19,-.61), lh=(.2,-.12,-.71))
                if silent:
                    face.update(face="wide_eyes", strength=u(frame,.43,.66)*.92,
                                gap=.23*u(frame,.48,.65), look=.87*facing*u(frame,.37,.48))
            else:
                pose.update(fwd=-.13*hangs, hips=(0,0,-.26*hangs), lean=-34*hangs,
                            nod=5-26*hangs, bend=-13*hangs,
                            lf=(.18,.03+.37*loses,.01+.07*loses), rf=(.15,-.22,.01),
                            lh=(.71,.18,.21), rh=(.79,-.04,.13), lt=-27*loses)
                if silent:
                    face.update(face="wide_eyes", strength=loses, gap=.55*loses)
        elif self.phase == "reach":
            face.update(blink=0., open_hand=.86)
            move = u(body,.16,.81)
            brake = u(body,.62,.9)
            if helper:
                # Step arcs run in world distance. Each sole stays put during its support phase.
                drive = u(body,.03,.21)
                travel = 1.34*move
                unit = self.a.scale*self.a.leg
                lead = ramp(move,.00,.42)
                follow = ramp(move,.27,.84)
                plant = ramp(move,.66,1.)
                def swing(progress):
                    return math.sin(math.pi*progress)
                front = (.10+.54*lead+.92*plant-travel)/unit
                back = (-.13+1.25*follow-travel)/unit
                stride = swing(lead)-swing(follow)+swing(plant)
                pose.update(fwd=-1.32+travel, lean=15+23*drive+7*swing(follow)-23*brake,
                            nod=4+11*drive-6*brake, twist=14*stride-11*brake,
                            hips=(0,0,-.09-.13*drive+.07*abs(stride)+.055*brake),
                            lf=(.16,front,.22*swing(lead)+.16*swing(plant)),
                            rf=(.16,back,.27*swing(follow)))
                if self.hand=="left":
                    pose["lf"],pose["rf"] = pose["rf"],pose["lf"]
                pose["lh" if self.hand == "left" else "rh"] = (.19,.24+.58*brake+.38*stride,-.32+.29*brake+.24*stride)
                pose["rh" if self.hand == "left" else "lh"] = (.34,-.19-.35*brake-.51*stride,-.50-.19*stride)
                face["open_hand"] = .8
                if silent:
                    face.update(face="hard_brows_tight_mouth", strength=.84, gap=.12)
            else:
                pose.update(fwd=-.10, hips=(0,0,-.22-.07*move), lean=-27, nod=-14+13*move,
                            lf=(.19,.38,.10), rf=(.15,-.22,.01), lh=(.62,.16,.15), rh=(.73,.04,.10))
                offer = u(body,.45,.92)
                pose["lh" if self.wrist=="left" else "rh"] = (.62-.48*offer,.16+.46*offer,.15-.075*offer)
                if silent:
                    face.update(face="wide_eyes", strength=.98, gap=.39)
        elif self.sheet:
            face["blink"] = 0.
            sh = self.sheet
            hand, torso, gaze, mouth = (sh[key] for key in ("hands","body","gaze","mouth"))
            anticipate = ramp(body,torso["anticipate"],torso["extend"])
            load = ramp(body,torso["load"],torso["recover"])
            ease_out = ramp(body,torso["recover"],hand["release"])
            pose["shrug"] = (.9 if helper else .68)*(load-ease_out)
            if helper:
                pose.update(fwd=.02+.085*anticipate-.05*load, lean=19+11*anticipate+13*load-20*ease_out,
                            hips=(0,0,-.15-.19*load+.19*ease_out), bend=-9*load+5*ease_out,
                            lf=(.18,.28,0), rf=(.17,-.26,0), nod=9+10*load-14*ease_out,
                            twist=-11*(1-anticipate))
                if silent:
                    face.update(face="hard_brows_tight_mouth", strength=.91-.53*ramp(frame,gaze["soften"],self.length-1))
            else:
                pose.update(fwd=-.10+.078*load-.025*ease_out, lean=-24+13*load+12*ease_out,
                            hips=(0,0,-.26-.13*load+.24*ease_out), bend=10+9*load-8*ease_out,
                            lf=(.18,.38,.04-.04*ease_out), rf=(.17,-.26,0),
                            nod=-9+17*load-8*ease_out)
                if silent:
                    face.update(face="wide_eyes", strength=.92-.74*ramp(frame,gaze["soften"]-4,self.length-1))
            self.release_pose(helper, pose, 0.)
            notice = ramp(frame,gaze["find"],torso["extend"])
            face["look"] *= (.42+.58*notice)
            pose["look"] += (11 if helper else -9)*anticipate*facing
            if silent:
                face["gap"] = (.23 if helper else .51) * ramp(frame,mouth["inhale"],hand["touch"]) * (1-ramp(frame,mouth["exhale"],self.length-1))
            face["open_hand"] = .78 if not helper else .57
        else:
            release = u(body,.06,.92)
            relax = u(frame,.28,.92)
            hold = 1-release
            pose.update(lean=(23 if helper else 1)*hold+3*release,
                        fwd=(.055 if helper else -.047)*hold,
                        hips=(0,0,-.15*hold-.034*release),
                        bend=(-4 if helper else 11)*hold, nod=5*hold if helper else 0.,
                        lf=(.18,(.28 if helper else .38)*hold,0), rf=(.17,-.26*hold,0))
            pose["look"] += (11 if helper else -9)*hold*facing
            self.release_pose(helper, pose, release)
            finger_ease = u(frame,.12,.84)
            aperture = .57 if helper else .78
            face["open_hand"] = aperture+(.83-aperture)*finger_ease
            if silent:
                face.update(face="smile_soft_eyes", strength=.16+.68*relax,
                            gap=.22*math.sin(math.pi*u(frame,.19,.67)),
                            blink=max(face["blink"], 1-abs(frame-(self.length-1)*.62)*.48))

    def solve(self, n):
        if self.phase != "reach":
            seated = (self.b,) if self.phase == "slip" else (self.a, self.b)
        else:
            seated = (self.b,) if n < .81*self.length else (self.a, self.b)
        for person in seated:
            side = "right" if person == self.b or self.hand == "left" else "left"
            key = person.id
            if key not in self.anchor:
                pos = person.point(side + "Foot")
                pos.z = person.ankle * person.scale
                self.anchor[key] = pos
            # Lower the pelvis if the planted ankle falls outside the leg's reach sphere.
            # Preserve the free foot and both arm lengths while shifting the torso.
            if "pose" not in self.locks:
                upper, lower, foot = (side+joint for joint in ("UpperLeg","LowerLeg","Foot"))
                rest = person.rest
                length = .998*((rest[upper]-rest[lower]).length+(rest[lower]-rest[foot]).length)
                delta = person.places[upper] - person.world.inverted() @ self.anchor[key]
                excess = delta.z-math.sqrt(max(0.,length**2-delta.x**2-delta.y**2))
                if excess > .001:
                    shift = Vector((0,0,min(.085,excess)))
                    other = "right" if side=="left" else "left"
                    free = person.point(other+"Foot")
                    for loc in person.places.values():
                        loc -= shift
                    fixed_foot(person,other,free)
                    self.attempts.append(dict(frame=n+1,actor=key,attempt=1,issue="support leg extension",
                                              excess_mm=round(1000*excess,2),action="lower hips"))
            fixed_foot(person, side, self.anchor[key])
            person.apply()
        if self.phase == "slip" and self.splash is None and n >= .08*self.length:
            self.splash = self.b.point("leftFoot")
            self.splash.z = .014
        if not self.sheet:
            return
        a, b = self.a, self.b
        touch = self.sheet["hands"]
        engagement = ramp(n, touch["reach"], touch["touch"])
        closure = ramp(n, touch["touch"], touch["close"])
        opening = ramp(n, touch["release"], self.length-1)
        # Let both arms return to their unforced pose before cutting to recovery.
        engagement *= 1-opening
        self.closure = closure * (1-opening)
        self.pressure = ramp(n,self.sheet["fabric"]["compress"],touch["settle"]) * (1-ramp(n,self.sheet["fabric"]["relax"],self.length-1))
        a_start, b_start = a.point(self.hand+"UpperArm"), b.point(self.wrist+"UpperArm")
        line = b_start - a_start
        across = Vector((line.x, line.y, 0)).normalized()
        front = Vector((0,-1,0))
        # The wrist socket consumes room on the shorter arm. Offset the midpoint
        # before solving either elbow, then refine the offered wrist if it is out of reach.
        reach_a, reach_b = a.arm*a.scale, b.arm*b.scale
        mid = a_start.lerp(b_start, max(.24, (reach_a-.12)/(reach_a+reach_b)))
        desired = mid + Vector((0,-.10,-.15-.036*self.pressure))
        original = desired.copy()
        scale = a.scale*getattr(a,"shape",{}).get("hand",1.)
        limit = 1 if "pose" in self.locks else 3
        for attempt in range(limit):
            offered = ((desired-b_start)*.65+front*.26).normalized()
            palm = (Vector((0,0,1))-offered*offered.z).normalized()
            self.steer(b,self.wrist,desired,offered,palm,engagement if attempt == 0 else 1.)
            end = b.point(self.wrist+"Hand")
            elbow = b.point(self.wrist+"LowerArm")
            direction = (end-elbow).normalized()
            self.goal = end.lerp(elbow, self.recipe["wrist_depth"])
            along = across - direction*across.dot(direction)
            if along.length < .10:
                along = across + front*.68
                along -= direction*along.dot(direction)
            along.normalize()
            normal = direction.cross(along).normalized()
            if normal.z > 0:
                normal.negate()
            radial = self.radius+self.recipe["palm_padding"]*scale
            socket = self.goal-(along*self.recipe["palm_reach"]*scale+normal*radial)
            excess = (socket-a_start).length-reach_a*.994
            if engagement < .99 or opening > .06 or excess <= .003:
                break
            prior = (desired-original).length
            self.attempts.append(dict(frame=n+1, attempt=attempt+1, issue="wrist outside arm reach",
                                      excess_mm=round(excess*1000,2), correction_mm=round(prior*1000,2)))
            if attempt+1 == limit:
                break
            adjust = (a_start-socket).normalized() * min(.19,excess+.019)
            desired += adjust
        self.forearm = direction
        self.steer(a,self.hand,socket,along,normal,engagement)
        if self.wrap:
            a.fit_wrist_frame(self.hand, self.wrap, self.closure, n+1)
        if hasattr(b,"compress_cuff"):
            b.compress_cuff(self.wrist,self.pressure,n+1)
        actual = a.point(self.hand+"Hand")
        self.proof.append(dict(frame=n+1, actor=self.actor, target_actor=self.target, side=self.hand,
                               target_side=self.wrist, target="wrist", closure=round(self.closure,3),
                               pressure=round(self.pressure,3), socket_error_mm=round((actual-socket).length*1000,2)))
        if self.closure >= .94 and self.proof[-1]["socket_error_mm"] > 15:
            self.issues.append(dict(frame=n+1,issue="wrist contact beyond fitted reach"))

    def insert(self, n):
        if not self.sheet or "camera" in self.locks or self.performance.shot.shot["camera"] != "drift_slight":
            return False
        track = self.sheet["camera"]
        return track["follow"] <= n < track["ease"]

    def inspect(self, n, scene):
        from bpy_extras.object_utils import world_to_camera_view
        actor, target = (world_to_camera_view(scene,scene.camera,p.head_point()) for p in (self.a,self.b))
        sizes = {}
        for person in (self.a,self.b):
            for side in ("left","right"):
                foot = person.point(side+"Foot")
                sizes[person.id+":"+side]=round(foot.z*1000,1)
        record = dict(frame=n+1, heads=[[round(p.x,3),round(p.y,3)] for p in (actor,target)], ankle_height_mm=sizes)
        if self.goal is not None:
            grip = world_to_camera_view(scene,scene.camera,self.goal)
            record["grip"] = [round(grip.x,3),round(grip.y,3)]
            if self.closure > .2 and self.wrap:
                import bpy
                obj = self.a.hands[self.hand].evaluated_get(bpy.context.evaluated_depsgraph_get())
                verts = obj.data.vertices
                base_count = len(self.a.hands[self.hand].data.vertices)
                index = base_count-280
                for label, start, stop in (("fingers",index,index+240),("thumb",index+240,base_count)):
                    distances = []
                    for v in verts[start:stop]:
                        offset = obj.matrix_world @ v.co-self.goal
                        axial = self.forearm.dot(offset)
                        if abs(axial) < .060:
                            distances.append((offset-axial*self.forearm).length-self.radius)
                    self.proof[-1][label+"_gap_mm"] = round(min(distances)*1000,2) if distances else None
            if self.closure>=.94 and (min(grip.x,grip.y)<.065 or max(grip.x,grip.y)>.935 or grip.z<=0):
                self.issues.append(dict(frame=n+1,issue="wrist contact outside safe framing"))
        insert = self.insert(n)
        record["insert"] = insert
        if not insert and self.phase in ("reach","grip","recovery") and abs(actor.x-target.x)<.067:
            self.issues.append(dict(frame=n+1,issue="head silhouettes coincide in projection"))
        if self.previous is not None and self.phase != "slip" and insert == self.insert(n-1):
            if max(abs(new.x-old.x) for new,old in zip((actor,target),self.previous))>.18:
                self.issues.append(dict(frame=n+1,issue="abrupt screen travel"))
        for who, person, point in ((self.actor,self.a,actor),(self.target,self.b,target)):
            if not insert and self.phase != "slip" and (point.z < 0 or not .015 < point.x < .985 or not .015 < point.y < .985):
                self.issues.append(dict(frame=n+1,actor=who,issue="head outside frame"))
            if not insert and (self.phase != "slip" or n >= .78*(self.length-1)):
                crown = person.head_point()+Vector((0,0,.14*person.scale*getattr(person,"shape",{}).get("skull",1.)))
                top = world_to_camera_view(scene,scene.camera,crown)
                record.setdefault("crown_y",{})[who] = round(top.y,3)
                if top.y >= 1:
                    self.issues.append(dict(frame=n+1,actor=who,issue="hair outside frame"))
            if who in self.anchor:
                side = "right" if person == self.b or self.hand == "left" else "left"
                drift = (person.point(side+"Foot")-self.anchor[who]).length
                record.setdefault("plant_error_mm",{})[who] = round(1000*drift,2)
                if drift > .026:
                    self.issues.append(dict(frame=n+1,actor=who,issue="support foot outside reach"))
            eyes = getattr(person,"expression",{})
            record.setdefault("performance",{})[who] = dict(look=round(eyes.get("look",0),3),
                expression=eyes.get("face"), mouth=round(sum(eyes.get("mouth",{}).values()),3),
                blink=round(eyes.get("blink",0),3))
            if abs(eyes.get("look",0))>1:
                self.issues.append(dict(frame=n+1,actor=who,issue="gaze exceeds eye aperture"))
            shoulders = person.point("leftUpperArm").lerp(person.point("rightUpperArm"),.5)
            feet = [person.point(side+"Foot") for side in ("left","right")]
            overhang = max(min(f.x for f in feet)-shoulders.x, shoulders.x-max(f.x for f in feet),0.)
            record.setdefault("overhang_mm",{})[who] = round(1000*overhang,2)
        self.previous = (actor,target)
        self.visibility.append(record)

    def report(self):
        return dict(rescue_phase=self.phase, staging=self.visibility, attempts=self.attempts, issues=self.issues,
                    drawing_recipe=self.recipe if self.sheet else None)

    def camera(self, n, camera, at, target, fov):
        from mathutils import Quaternion
        position, aim, angle, roll = self.composition(n, camera, at, target, fov)
        if self.camera_offset:
            swivel = Quaternion((0,0,1),math.radians(self.camera_offset))
            position = aim+swivel@(position-aim)
        # Fit the crowns, not only the head pivots, in the two-person views.
        # Truck vertically so scale, screen direction and the chosen angle stay fixed.
        if "camera" not in self.locks and not self.insert(n) and (self.phase != "slip" or n >= .78*(self.length-1)):
            from stage import look_from
            view = look_from(position, aim, roll)
            inverse = view.inverted()
            slope = math.tan(math.radians(angle*.5))*9/16
            lift = 0.
            for person in (self.a,self.b):
                local = inverse @ person.head_point()
                crown = .167*person.scale*getattr(person,"shape",{}).get("skull",1.)
                lift = max(lift, local.y+crown+.92*local.z*slope)
            if lift > .001:
                amount = min(.25,lift)
                shift = view.to_3x3() @ Vector((0,amount,0))
                position, aim = position+shift, aim+shift
                self.attempts.append(dict(frame=n+1, attempt=1, issue="insufficient headroom",
                                          action="raise camera", correction_mm=round(amount*1000,2)))
        return position, aim, angle, roll

    def composition(self, n, camera, at, target, fov):
        if camera != {"slip":"push_in_gentle", "reach":"low_side_track", "grip":"drift_slight",
                      "recovery":"push_in_slow"}[self.phase]:
            return at,target,fov,0.
        a, b = self.a, self.b
        u = n / max(1, self.length-1)
        middle = a.point("chest").lerp(b.point("chest"), .52)
        sign = 1 if self.hand == "right" else -1
        if self.phase == "slip":
            if u < .34:
                aim = b.world.translation+Vector((-.13*sign,0,.16))
                return aim+Vector((.22*sign,-1.37,.28)),aim,40,-.046*sign
            if u < .78:
                aim = a.head_point()+Vector((.075*sign,0,-.043))
                return aim+Vector((.24*sign,-1.04+.17*u,.03)),aim,35,0.
            aim = middle-Vector((0,0,.18))
            return aim+Vector((.06*sign,-4.14,.17)),aim,44,-.055*sign
        if self.phase == "reach":
            aim = a.world.translation.lerp(b.world.translation, .42+.08*u)+Vector((0,0,.86))
            return aim + Vector((-.36*sign,-4.30+.37*u,.02)), aim, 46, .029*sign
        if self.sheet and self.goal is not None:
            track = self.sheet["camera"]
            focus = ramp(n,track["follow"],track["hold"])
            release = ramp(n,track["ease"],self.length-1)
            if self.insert(n):
                # Cut on the reaching hand, then return wide to show shoulder load.
                wrist = a.point(self.hand+"Hand")
                aim = self.goal.lerp(wrist,.24*(1-focus))
                return aim+Vector((.13*sign,-.83+.105*focus,.25)), aim, 39, -.067*sign
            aim = (middle+Vector((0,0,.08))).lerp(self.goal,.33*focus*(1-.64*release))
            return aim+Vector((.31*sign-.18*sign*focus,-2.94+.60*focus-.34*release,.18+.18*focus)), aim, 45, .037*sign*(1-release)
        aim = b.head_point().lerp(a.head_point(), .34)-Vector((0,0,.09))
        return aim+Vector((.36*sign,-2.28+.39*u,.11)), aim,41, 0.
