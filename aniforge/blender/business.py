"""Continuous desk action and short acting inserts on the shot clock."""
import math

from mathutils import Quaternion, Vector

import numpy as np

from look import mesh_object
from people import ball, tube
from performance import draw, key_transform, steer
from stage import box
from timing import ramp


def reaction(cut, pose, face, frame, silent):
    kind = cut["reaction"]
    if kind == "hold":
        return
    t = (frame-cut["start"])/max(1, cut["end"]-cut["start"]-1)
    surprise = kind in ("shock", "tears")
    amount = ramp(t, 0, .26 if surprise else .52)
    kick = amount - ramp(t, .28, .91)
    pose["tilt"] += kick * (-9 if surprise else 5)
    pose["nod"] += -12*kick if surprise else 8*amount
    pose["shrug"] += .92*kick
    pose["lean"] -= 9*kick
    face.update(face={"shock":"wide_eyes", "doubt":"narrow_eyes_small_mouth",
                      "resolve":"hard_brows_tight_mouth", "tears":"low_brows_eyes_down",
                      "smile":"smile_soft_eyes"}[kind], strength=amount,
                follow=math.sin(t*math.tau)*amount, vertical_gaze=-.33*(1-amount))
    if surprise:
        face.update(blink=0., shock=amount-.28*ramp(t,.56,1), tears=amount if kind=="tears" else 0.)
        face["look"] *= 1-.8*kick
        if silent:
            face["gap"] = .12+.83*ramp(t,.1,.46)-.37*ramp(t,.58,1)
    if kind == "smile":
        face["blink"] = ramp(t,.18,.4)
        if silent:
            face["gap"] = .57*(ramp(t,.32,.58)-ramp(t,.66,.93))


def closeup(person, cut, n, angle):
    t = (n-cut["start"])/max(1,cut["end"]-cut["start"]-1)
    side = 1 if person.head_point().x < 0 else -1
    hit = cut["reaction"] in ("shock","tears")
    aim = person.head_point()+Vector((.022*side,0,-.014))*person.scale
    push = .13*ramp(t,0,.34) if hit else .075*t
    offset = Vector((.15*side,-1.02+push,.02 if hit else -.11))*person.scale
    offset.rotate(Quaternion((0,0,1),math.radians(angle)))
    return aim+offset, aim, 32, side*math.radians(4 if hit else 0)


def office(where):
    """Deep filing shelves flanking a sunlit barred window."""
    draw("Plaster", [box((0,3.2,1.8),(14,.08,5))], "#537073",where)
    draw("Afternoon", [box((0,3,1.87),(2.85,.08,2.43))], "#ffde99",where,1.7)
    trim = [box((x,2.9,1.88),(.045,.12,2.51)) for x in (-1.42,-.71,0,.71,1.42)]
    trim += [box((0,2.9,z),(2.90,.13,.054)) for z in (.65,1.56,2.59,3.10)]
    files = [[],[],[],[]]
    tags = []
    for sign in (-1,1):
        for row in range(6):
            z = .36+row*.42
            trim.append(box((2.62*sign,2.48,z),(2.35,.52,.046)))
            for i in range(18):
                x = sign*(1.59+.12*i)
                h = .26+.084*math.sin(i*7.4+row)**2
                files[(7*i+row+i//3)%4].append(box((x,2.47,z+h/2+.023),(.106,.34,h)))
                tags.append(box((x,2.295,z+h*.7),(.062,.008,.045)))
    draw("Teak",trim,"#583744",where)
    draw("Spine labels",tags,"#e9cca1",where)
    for group, colour in zip(files,("#b66354","#30827d","#374b68","#c29652")):
        draw("Case files",group,colour,where)


class Press:
    def __init__(self, performance):
        self.performance = performance
        data = performance.notes["press"]
        people = performance.studio.people
        self.actor = people[data["actor"]]
        self.other = people.get(data["interrupted"])
        self.events = data["events"]
        self.last = performance.length-1
        self.rest = min(self.last-3, self.events["clear"]+15)
        where = performance.studio.scene.collection
        marks = performance.shot.shot["marks"]
        a = marks[self.actor.id]
        b = marks[self.other.id] if self.other else a
        x, y = (a["x"]+b["x"])/2, (a["y"]+b["y"])/2-.34
        self.sign = 1 if a["x"] >= b["x"] else -1
        self.side = "right" if self.sign == 1 else "left"
        self.second = "left" if self.sign == 1 else "right"
        z = self.actor.rest[self.side+"UpperArm"].z*self.actor.scale-.37
        if self.other:
            z = min(z,self.other.rest[self.second+"UpperArm"].z*self.other.scale-.115)
        # The palm and forearm are separate meshes. Cover the wrist seam at
        # sharp bends with a rounded end on the forearm, clear of the fingers.
        for person, side in ((self.actor,self.side),(self.other,self.second)):
            if person is None:
                continue
            vertices, faces = ball(person.rest[side+"Hand"],(.032*person.shape["hand"],)*3)
            mask = np.ones(len(vertices))
            joint = mesh_object("Wrist", vertices, faces, person.skin, where=person.where,
                                attributes={"cloth":-mask, "boot":-mask, "glove":mask})
            person.dress(joint,{side+"LowerArm":1.},outline=False)
        self.handle = dict(palm_reach=.066, palm_padding=.016, finger_arc=113.)
        self.wrap = self.actor.fit_wrist(self.side,.021,self.handle)
        self.base = Vector((x+.035*self.sign,y,z))
        self.destination = Vector((x+.20*self.sign,y-.095,z))
        draw("Writing counter",[box((x,y-.21,z-.054),(2.96,.86,.10)),
                                box((x,y-.56,z-.50),(2.8,.09,.89))],"#995338",where)
        draw("Brass trim",[box((x,y-.645,z-.042),(2.96,.012,.019))],"#ffb54d",where)
        draw("Blotter",[box((x,y-.15,z-.0025),(1.15,.66,.0035))],"#204753",where)
        draw("Ink pad",[box((x,y,z+.008),(.154,.134,.016))],"#312439",where)
        draw("Vermilion",[box((x,y,z+.017),(.139,.118,.003))],"#bd2543",where)
        self.base.z += .019
        dx,dy,_ = self.destination
        draw("Document",[box((dx+.064*self.sign,dy-.047,z),(.29,.36,.002))],"#fff0bc",where,1.06)
        draw("Ruling",[box((dx+.075*self.sign,dy-.071-i*.018,z+.0012),(.206-.018*(i%3),.002,.0003))
                       for i in range(8)]+[box((dx+.08*self.sign,dy+.051,z+.0012),(.214,.01,.0003))],
             "#684546",where,.8)
        self.destination.z += .0013
        self.tool = draw("Seal", [tube([(0,0,0),(0,0,.033),(0,0,.049)],[.056,.056,.036],36),
                                  tube([(0,0,.047),(0,0,.115),(0,0,.151)],[.021,.021,.025],24),
                                  ball((0,0,.16),(.032,.032,.021),24,12)],"#a41d38",where)
        draw("Seal ferrule",[tube([(0,0,.033),(0,0,.044)],[.057,.047],32),
                              tube([(0,0,.141),(0,0,.15)],[.026,.029],24)],"#ffd262",where,1.1).parent = self.tool
        rings = []
        for radius in (.044,.037):
            points = [(radius*math.cos(i*math.pi/24),radius*math.sin(i*math.pi/24),0) for i in range(49)]
            rings.append(tube(points,[.0017]*len(points),6))
        rings.append(tube([(-.023,.003,0),(-.007,-.015,0),(.023,.02,0)],[.004]*3,8))
        self.imprint = draw("Stamped",rings,"#bd1631",where,.84)

    def act(self, name, pose, face, n, silent):
        e = self.events
        if self.other and name == self.other.id:
            reach = ramp(n,e["reach"],e["block"])-ramp(n,e["block"]+3,e["withdraw"])
            alarm = ramp(n,e["block"],e["block"]+4)
            pose["lean"] += 16*reach-6*alarm
            pose["look"] += 12*alarm*self.sign
            pose["nod"] += 16*(1-alarm)
            pose["tilt"] += -7*math.sin(n*.17)*(1-alarm)
            face["blink"] = max(0, 1-abs(n-e["reach"]*.72)/2.)
            face.update(face="wide_eyes" if alarm else "narrow_eyes_small_mouth",
                        strength=.68, look=.65*self.sign, vertical_gaze=-.84+.95*alarm, open_hand=.94)
            if silent:
                face["gap"] = .11+.28*alarm
        elif name == self.actor.id:
            stop = 0 if not self.other else ramp(n,e["block"]-10,e["block"])-ramp(n,e["block"]+4,e["withdraw"])
            lift = ramp(n,e["grasp"],e["lift"])-ramp(n,e["strike"]-6,e["strike"])
            hit = ramp(n,e["strike"]-7,e["strike"])-ramp(n,e["strike"]+2,e["clear"]+8)
            carry = ramp(n,e["grasp"]-16,e["grasp"])-ramp(n,self.rest,self.rest+10)
            pose["lean"] += 18*stop + 19*carry - 9*lift + 7*hit
            pose["lh" if self.side=="right" else "rh"] = (.21,-.37,-.66)
            pose["nod"] += 9*stop + 18*carry - 6*lift
            pose["twist"] += -self.sign*(17*stop+11*carry)
            pose["shrug"] += lift
            pose["hips"] = (0,0,-.06*hit-.06*stop-.055*carry)
            face.update(face="hard_brows_tight_mouth", strength=.27+.69*max(stop,carry),
                        look=-self.sign*(.9-.78*carry), vertical_gaze=-.72, open_hand=.91)
            face["follow"] = lift - hit
        else:
            face.update(look=.65 if self.performance.shot.shot["marks"].get(name,{}).get("x",0)<0 else -.65,
                        vertical_gaze=-.65)

    def solve(self, n):
        e, s = self.events, self.sign
        start, peak, down, end = (e[k] for k in ("grasp","lift","strike","clear"))
        up = ramp(n,start+2,peak)
        impact = ramp(n,down-6,down)
        rest = self.rest
        lift = .248*(up-impact)+.135*(ramp(n,down+3,end)-ramp(n,end+4,rest))
        shift = ramp(n,start+3,down-5)-ramp(n,end-2,rest-3)
        tool = self.base.lerp(self.destination,shift)+Vector((0,0,lift))
        self.tool.location = tool
        self.imprint.location = self.destination-Vector((0,0,0 if n>=down else .02))
        for obj in (self.tool,self.imprint):
            key_transform(obj,n+1)
        axis, normal = Vector((-.8*s,-.6,0)), Vector((.6*s,-.8,0))
        size = self.actor.scale*self.actor.shape["hand"]
        grip = tool+Vector((0,0,.085))-axis*self.handle["palm_reach"]*size
        grip -= normal*(.021+self.handle["palm_padding"]*size)
        weight = ramp(n,start-17,start-2)
        grip.z += .18*(1-weight)
        grip.y += .15*(1-weight)
        if self.other:
            reach, block, withdraw = (e[k] for k in ("reach","block","withdraw"))
            contact = self.base+Vector((-.106*s,0,.205))
            extension = ramp(n,reach,block)-ramp(n,block+4,withdraw)
            intercept = ramp(n,block-10,block)-ramp(n,block+4,withdraw)
            away = 1-extension
            goal = contact+Vector((-(.08+.12*away)*s,.13*away,.26*away))
            forward, down_axis = Vector((-s,0,0)),Vector((0,0,-1))
            steer(self.other,self.second,goal,-forward,down_axis,extension)
            across = contact+Vector((.075*s,0,.044+.17*(1-intercept)))
            if n < withdraw:
                grip, weight = across, intercept
                axis, normal = forward, down_axis
        if n > rest:
            back = ramp(n,rest+3,rest+11)
            grip += Vector((.18*s,.10,.06))*back
            weight = 1-back
        steer(self.actor,self.side,grip,axis,normal,weight)
        closure = ramp(n,start-4,start+2)-ramp(n,rest,rest+3)
        self.actor.fit_wrist_frame(self.side,self.wrap,closure,n+1)
        if start <= n <= rest:
            error = (self.actor.point(self.side+"Hand")-grip).length
            self.performance.metrics.append(dict(frame=n+1, target="stamp", wrist_error_mm=round(error*1000,2)))

    def camera(self, n):
        e = self.events
        a = self.actor.head_point()
        b = self.other.head_point() if self.other else a
        stop = e.get("block",0)
        strike = e["strike"]
        notice = round(e.get("reach",0)*.66)
        answer = round((e.get("reach",0)*2+stop)/3)
        if self.other and notice <= n < answer:
            return closeup(self.other,dict(start=notice,end=answer,reaction="hold"),n,self.performance.notes.get("angle",0))
        if self.other and answer <= n < stop+6:
            aim = self.base + Vector((-.045*self.sign,0,.15))
            offset = Vector((.14,-1.00,.31))
            roll = -.085*self.sign
        elif e["grasp"]-12 <= n < e["lift"]-3 or strike-8 <= n < e["clear"]+8:
            follow = ramp(n,e["grasp"]+4,strike-6)
            aim = self.base.lerp(self.destination,follow)+Vector((0,0,.13-.065*ramp(n,strike,strike+5)))
            aim.z += .013*math.sin(2*(n-strike))*(ramp(n,strike-1,strike)-ramp(n,strike,strike+6))
            offset = Vector((-.23,-.84,.56+.18*ramp(n,strike,strike+6)))
            roll = .055*self.sign*(1-follow)
        elif e["lift"]-3 <= n < strike-8:
            aim = a.lerp(self.tool.location,.39)
            offset = Vector((-.31,-1.43,-.26))
            roll = .118*self.sign
        else:
            aim = (a+b)*.5
            aim.z = (max(a.z,b.z)+self.base.z)/2
            offset = Vector((-.18,-3.04+.22*ramp(n,0,26),.26))
            roll = 0.
        offset.rotate(Quaternion((0,0,1),math.radians(self.performance.notes.get("angle",0))))
        return aim+offset,aim,42,roll

    def accents(self, n, trails):
        e = self.events
        for event in ("block","strike"):
            if event not in e:
                continue
            age = n-e[event]
            if not 0 <= age <= 4:
                continue
            hit = self.destination if event=="strike" else self.base+Vector((-.106*self.sign,0,.23))
            for i in range(13):
                a = math.tau*i/13
                if event == "block" and math.cos(a)<-.6 or event == "strike" and abs(math.cos(a)) < .63:
                    continue
                axis = Vector((math.cos(a),.23*math.sin(a),abs(math.sin(a)) if event=="strike" else math.sin(a)))
                trails.append([hit+axis*(.090+.024*age+.012*(i%3)+q*(4-age)*.021) for q in (0,.5,1)])
