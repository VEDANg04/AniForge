"""Original view-dependent head drawings fitted to the maker head and expression rig."""
import math

import bpy
from mathutils import Vector

from look import linear, tint


def oval(x, y, w, h, count=18):
    return [(x+w*math.cos(i*math.tau/count), y+h*math.sin(i*math.tau/count)) for i in range(count)]


def smooth(points):
    """One corner-cutting pass, leaving the two ends of a lock sharp."""
    result = [points[0]]
    for (x,y), (u,v) in zip(points,points[1:]):
        result.extend([(.74*x+.26*u,.74*y+.26*v),(.26*x+.74*u,.26*y+.74*v)])
    return result + [points[-1]]


class Portrait:
    def __init__(self, person, collection):
        self.person = person
        self.data = bpy.data.grease_pencils.new(person.id+" model cels")
        self.object = bpy.data.objects.new(self.data.name,self.data)
        collection.objects.link(self.object)
        self.data.stroke_depth_order = "2D"
        self.layers = {}
        for name in ("Back hair","Face","Acting","Fringe"):
            layer = self.data.layers.new(name,set_active=True)
            layer.use_lights = False
            self.layers[name] = layer
        self.materials = {}
        hair = person.colour["hair_colour"]
        skin = person.colour["skin_colour"]
        eye = person.colour["eye_colour"]
        self.palette = {
            "ink":linear("#251931"), "outline":linear("#482532"), "skin":skin, "shadow":(skin[0]*.84,skin[1]*.63,skin[2]*.73,1),
            "blush":(skin[0]*.85,skin[1]*.48,skin[2]*.51,1),
            "hair":hair, "dark":tint(hair,.47), "sheen":tuple(.068+1.11*c for c in hair[:3])+(1,),
            "rim":linear("#ffcca8"), "iris":eye, "depth":tint(eye,.32),
            "white":linear("#fff8ee"), "lip":linear("#612e3e"), "tongue":linear("#db7772"),
            "sky":linear("#b6cde7"), "lash":linear("#24172a"),
            "glint":tuple(.32+.86*c for c in eye[:3])+(1,),
            "fringe":tint(hair,.71), "gold":linear("#ffc452"), "vermilion":linear("#b31635"),
            "water":linear("#83d5e8"),
            "cheek":(skin[0]*1.01,skin[1]*.61,skin[2]*.71,1),
            "black flash":(0.,0.,0.,1.), "white flash":(1.,1.,1.,1.),
        }
        for mesh in (*person.head_meshes,person.face,person.hair_object):
            mesh.hide_render = True
            mesh.hide_set(True)

    def material(self, tone, fill):
        key = tone, fill
        if key not in self.materials:
            mat = bpy.data.materials.new(self.person.id+" "+tone+(" wash" if fill else " line"))
            bpy.data.materials.create_gpencil_data(mat)
            paint = mat.grease_pencil
            paint.color = paint.fill_color = self.palette[tone]
            self.materials[key] = len(self.data.materials)
            self.data.materials.append(mat)
        return self.materials[key]

    def frame(self, number, camera, lag=0):
        from drawings import Drawings
        p = self.person
        face = p.expression
        head = p.head_point()
        rotation = p.world.to_quaternion() @ p.turns["head"]
        sight = (camera.location-head).normalized()
        view = rotation.inverted() @ sight
        vertical = rotation @ Vector((0,0,1))
        right = vertical.cross(sight).normalized()
        up = sight.cross(right).normalized()
        # The drawing faces the lens. Roll and pitch still come from the posed neck.
        unit = .00105*p.scale*p.shape["skull"]
        centre = head + sight*(unit*33)
        yaw = max(-1.,min(1., -view.x))
        sign = 1 if yaw >= 0 else -1
        turn = abs(yaw)
        pitch = max(-20.,min(20.,-view.z*34))
        parts = p.parts
        jaw = parts.get("jaw",1)
        male = p.male
        style = getattr(p, "portrait_style", {})
        shape = style.get("contour")
        # Jaw width, chin half-width, chin drop, eye width, height and outer lift.
        cheek, tip_width, drop, eye_w, eye_h, lift = {
            "round": (1.15, 15, -9, 1.06, 1.18, -2.8),
            "square": (1.37, 27, 6, .99, .78, 1.4),
            "angular": (.91, 4, 5, 1.09, .85, 3.7),
            "oval": (1.03, 10, 1, .96, 1.04, .6),
        }.get(shape, (1, 6, 0, 1, 1, 0))
        state = face["face"]
        fear = face["strength"] if state in ("wide_eyes","raised_brows") else 0.
        resolve = face["strength"] if state in ("hard_brows_tight_mouth","fight") else 0.
        relief = face["strength"] if state == "smile_soft_eyes" else 0.
        worry = face["strength"] if state in ("low_brows_eyes_down", "hurt") else 0.
        doubt = face["strength"] if state == "narrow_eyes_small_mouth" else 0.
        if state == "wide_mouth_hard_brows":
            resolve = face["strength"]
        shock = face.get("shock", 0)
        tension = face.get("tension", 0)
        pressure = face.get("compress", 0)
        tears = face.get("tears", 0)
        entries = {name:[] for name in self.layers}
        layer = entries["Back hair"]

        def stroke(tone, points, width=0):
            if face.get("flash"):
                white = tone in ("skin", "rim", "white", "glint", "sheen", "sky")
                if tone == "hair":
                    white = sum(self.palette["hair"][:3]) > .75
                tone = "white flash" if white == (face["flash"]>0) else "black flash"
            # Keep the part and lighting on the same side as the gaze crosses centre.
            hair = layer is entries["Back hair"] or layer is entries["Fringe"]
            if hair:
                points = [(x+yaw*max(0.,1-abs(x)/95)*max(0.,1-y/135)*49,y)
                          for x,y in points]
            mirror = 1 if hair else sign
            # A short squash through the cheek and jaw. Keep the skull and hairline anchored.
            path = []
            for x, y in points:
                squeeze = pressure*max(0.,min(1.,(30-y)/80)) if not hair else 0.
                path.append(centre+unit*(right*x*mirror*(1+.062*squeeze)+up*(y+8*squeeze)))
            layer.append((path,self.material(tone,not width),unit*(width or .1),not width))

        def patch(tone, points, width=1.25):
            stroke(tone,points)
            if width:
                stroke("ink",points+[points[0]],width)

        long = parts["hair"] in ("hair_female","curls")
        wind = math.sin(number*.119+p.parts.get("sweep",0))*3.5 + lag*11 + face.get("follow", 0)*9
        if hasattr(p, "cel_drift"):
            wind = lag*11 + max(-31., min(31., p.cel_drift.dot(right)*490)) + face.get("follow", 0)*7
        length = (176 if long else 93)*parts.get("hair_length",1.)
        if parts["hair"] in ("twin_buns","topknot"):
            for x in ((-68,60) if parts["hair"]=="twin_buns" else (-22,)):
                y = 118 if parts["hair"]=="topknot" else 96
                patch("dark",oval(x,y,45,44),1.9)
                stroke("fringe",smooth([(x-40,y),(x-34,y+43),(x+3,y+44),(x+34,y+20),(x+12,y+29)]))
                stroke("sheen",smooth([(x-31,y+6),(x-9,y+28),(x+17,y+31)]),2.4)
        mantle = [(-69,-14),(-94,-52),(-102+wind,-length),(-81+wind,-length*.79),
                  (-75+wind,-length*1.09),(-52,-length*.84),(-29,-length*.94),(60,-63),
                  (88,-84),(82,-24),(91,34),(64,94),(-4,110),(-73,86),(-96,28)]
        bob = not male and parts["hair"] == "hair_male"
        if shape and parts["hair"]=="topknot":
            mantle = [(-80,1),(-74,-41),(-50,-62),(0,-70),(60,-49),(84,0),(78,60),
                      (47,101),(-47,106),(-78,84)]
        if bob:
            mantle = [(-75,43),(-101,21),(-93,-53),(-110+wind,-92),(-95,-79),(-88,-108),
                      (-77,-91),(-64,-111),(-44,-83),(36,-90),(61,-107),(70,-84),
                      (95+wind,-101),(88,-72),(107+wind,-86),(93,-63),(98,15),(67,87),(-49,105)]
        patch("dark",smooth(mantle),1.5)
        if long:
            for dx in (0,18):
                stroke("hair",smooth([(-89+dx,14),(-97+dx,-69),(-84+dx+wind,-length*.95),
                                      (-78+dx+wind,-96),(-68+dx,-47)]))
        if shape and parts["hair"] == "curls":
            for side in (-1, 1):
                for i in range(5):
                    x = side*(82 + 10*math.sin(i)) + wind*i/5
                    y = 55 - 40*i
                    patch("hair", oval(x, y, 30, 32))
                    stroke("fringe", smooth([(x-16,y-17),(x+11,y-20),(x+18,y+10)]), 3)
        layer = entries["Face"]
        chin = (44 if male else 39)*turn
        edge = (53 if male else 49)*jaw*cheek
        # A different outline carries the nose, upper lip and chin in profile.
        profile = max(0., min(1., (turn-.68)/.28))
        base = -109+pitch*.75-drop-10*shock-5*face.get("gap",0)
        chin_width = tip_width*(1-turn*.6) if shape else tip_width
        outline = [(-79,38),(-83,-6),(-76,-49),(-edge+chin*.33,-79+pitch*.4),
                   (chin-18,base+6),(chin-6,base),(chin+6,base),(chin+16,base+5),
                   (61+11*turn,-78+pitch*.64),(75+3*turn,-53+pitch*.78),
                   (79,-45+pitch*.85),(79+15*profile,-39+pitch),(78,-20+pitch),
                   (82,9+pitch),(76,61),(38,99),(-36,98),(-75,65)]
        if shape:
            outline[2:9] = [(-77,-51), (-edge+chin*.34,-79+pitch*.4-drop*.65),
                            (chin-chin_width-14,base+6),(chin-chin_width,base),
                            (chin+chin_width,base),(chin+chin_width+12,base+6),
                            (edge+(73-edge)*turn,-79+pitch*.64-drop*.65)]
        contour = smooth(smooth(outline))
        stroke("skin",contour)
        stroke("outline",contour+[contour[0]],1.18)
        # Soft reflected light at the jaw, with a sharper break below the hair.
        stroke("shadow",[(x*sign,y) for x,y in smooth(smooth([(-79,41),(-79,-6),(-69,-47),(-edge+chin*.33*sign,-74+pitch*.4),
                            (chin*sign-12,base+10),(chin*sign-27,base+19),(-43+14*yaw,-50),
                            (-58+17*yaw,-22),(-57,22),(-15,46),(42,25+pitch),
                            (71,12+pitch),(74,40),(26,72),(-54,66)]))])
        ear = -76+27*turn
        if turn > .16:
            patch("skin",smooth([(ear+3,-7),(ear-10,1),(ear-19,-5),(ear-17,-24),
                             (ear-8,-39),(ear+2,-41),(ear+6,-34)]),1.12)
            stroke("blush",smooth([(ear-12,-15),(ear-11,-8),(ear-4,-13),(ear+1,-21),
                               (ear-7,-24),(ear-2,-31)]),1.5)
            stroke("rim",smooth([(ear-16,-11),(ear-16,-23),(ear-9,-34)]),1.05)
            if style.get("bindi"):
                patch("gold",oval(ear-6,-41,4.6,5),.8)
                patch("gold",[(ear-6,-44),(ear,-57),(ear-13,-57)],.8)
                stroke("white",oval(ear-7,-59,2.7,2.7))
        if view.y < .1:
            layer = entries["Acting"]
            for side in (-1,1):
                far = side == 1
                if far and turn >= .82:
                    continue
                x = side*35*parts.get("spacing",1)+turn*(36 if far else 60)
                width = (21.0 if male else 22.4)*parts.get("eyes",1)
                width *= eye_w*max(.07,1-(1.16 if far else .34)*turn**2)
                y = -16+pitch+(2 if far else -1)*turn
                height = eye_h*(13.8 if male else 16.3)*parts.get("opening",1)
                blink = max(0.,min(1.,face.get("blink",0)))
                open_amount = (1-blink)*(1+.20*fear+.32*shock-.23*resolve-.14*relief-.38*doubt-.29*worry)
                slant = lift+1.5+6*parts.get("tilt",0)+resolve*3.-1.5*fear

                def lid(q, top):
                    # Both contours meet at the corners and share one closed pose.
                    arch = max(0.,1-q*q)**(.46 if shape=="square" else .82 if shape=="round" else .66)
                    closed = ((10.2 if shape else 4.3)*relief-2.7)*arch
                    bow = (1.03+.17*q) if top else (-.76+.22*relief+.08*q)
                    return y+q*slant+closed*blink+height*bow*arch*open_amount

                def point(q, fraction):
                    low,high = lid(q,False),lid(q,True)
                    return x+side*q*width,low+(high-low)*fraction

                steps = [i/12 for i in range(-12,13)]
                upper = [point(q,1) for q in steps]
                lower = [point(q,0) for q in steps]
                if open_amount>.055:
                    stroke("white",upper+lower[-2:0:-1])
                    stroke("sky",upper+[point(q,.79-.10*q) for q in steps[-2:0:-1]])
                    centre_q = max(-.46,min(.46,side*sign*face.get("look",0)*.31-.09))
                    cy = y+centre_q*slant+height*(.14-.41*worry+face.get("vertical_gaze", 0)*.46)
                    rx = (.60 if male else .65)*(1-.17*fear-.32*shock)
                    ry = height*(1.07-.13*fear-.38*shock)
                    # Clip every iris band to the actual lid aperture, including blinks.
                    def pigment(tone, dx, dy, w, h, count=20):
                        hi,lo=[],[]
                        for j in range(count+1):
                            t=math.cos(math.pi*j/count)
                            q=centre_q+rx*(t*w+dx*side*sign)
                            if not -1<q<1:
                                continue
                            middle=cy+dy*ry
                            radius=h*ry*math.sqrt(max(0.,1-t*t))
                            a=max(lid(q,False),middle-radius)
                            b=min(lid(q,True),middle+radius)
                            if a < b:
                                hi.append((x+side*q*width,b))
                                lo.append((x+side*q*width,a))
                        if len(hi)>1:
                            stroke(tone,hi+lo[::-1])

                    pigment("lash",0,0,1,1)
                    pigment("depth",0,-.11,.91,.81)
                    pigment("iris",0,-.41,.83,.48)
                    pigment("glint",0,-.64,.57,.20)
                    pigment("depth",0,-.33,.47,.35)
                    pigment("lash",0,.10,.345,.50)
                    pigment("white",-.45,.36,.21,.145,12)
                    pigment("white",.49,-.30,.115,.085,10)
                    pigment("white",-.25,-.69,.07,.053,8)
                    stroke("lip",lower[10:22],.69)
                    stroke("outline",lower[20:],.92)
                    stroke("blush",[(px,py+3.75) for px,py in upper[4:19]],.71)
                    if fear>.5:
                        stroke("rim",[(px,py-.68) for px,py in lower[12:19]],1.)
                # Draw a wedge at the outer corner, tapering into the upper lash.
                thickness = (3.25 if male else 4.12)*(1-.31*blink)
                outside = [(px,py+thickness*max(0.,1-(q-.19)**2*.71))
                           for q,(px,py) in zip(steps,upper)]
                tip = x+side*width*1.22, y+slant+4.2-3*blink
                stroke("lash",upper+[tip]+outside[::-1])
                stroke("lash",upper,.78)
                if width > 9 and shape:
                    # A second lid fold tightens toward the inside as the brow drops.
                    crease = [(px,py+5.6+.12*i-1.8*tension) for i,(px,py) in enumerate(upper[4:21])]
                    stroke("blush",crease,.63)
                    stroke("outline",crease[8:15],.46)
                    if tension > .22 or worry > .3:
                        px,py = lower[17]
                        stroke("lip",smooth([(px-side*7,py-4),(px,py-4.6),(px+side*7,py-1.4)]),.56)
                if not male and blink<.85:
                    for j in (18,20):
                        px,py=upper[j]
                        stroke("lash",[(px-side*4,py+3),(px+side*7,py+7),(px+side*3,py+.4)])
                brow = y+21+7.2*fear-5.4*resolve+7*shock+(4*side*doubt+6*relief if shape else 0)
                brow += 5*side*sign*face.get("brow_bias",0) - 4*tension
                slope = 8.4*resolve-6.8*fear+(-3.1 if shape else 1.8)*relief-6*worry+4*side*doubt+6*tension
                brow_line = smooth([(x-side*width,brow-slope),(x-side*.27*width,brow+3),
                                    (x+side*width*.52,brow+4+slope),(x+side*width*1.09,brow+slope)])
                if style.get("moustache") and shock > .3:
                    for j in range(3):
                        tx = x+side*(width*.62+3*j)
                        stroke("blush",[(tx,y-height-4),(tx+side*3,y-height-9-2*j)],1.)
                if shape:
                    weight = 6 if shape == "square" else 3.5
                    stroke("ink",brow_line + [(u,v+weight*(1-i/len(brow_line)))
                                               for i,(u,v) in reversed(list(enumerate(brow_line)))])
                else:
                    stroke("dark",brow_line,2.02 if male else 1.47)
                if tears:
                    tx,ty = point(.61,0)
                    end = ty-tears*(45+5*side)
                    stroke("water",smooth([(tx-5,ty),(tx+5,ty+2),(tx+2,end+6),(tx+5,end),
                                           (tx,end-6),(tx-4,end),(tx-1,end+6)]))
                    stroke("white",[(tx-1,ty),(tx-2,end+5)],1.15)
                if style.get("glasses"):
                    frame = oval(x,y,width*1.29,21,40)
                    stroke("ink",frame+frame[:1],1.55)
                    stroke("rim",frame[22:28],.93)
                    stroke("white",frame[4:7],1.52)
                    stroke("ink",[(x-side*width*1.29,y+2),(turn*47,y+3)],1.1)
                if shock > .6 and not far and not style.get("moustache"):
                    tx = x+side*width*1.21
                    stroke("white",smooth([(tx,y+8),(tx+4,y-4),(tx,y-10),(tx-4,y-5)]))
                for j in range(5):
                    xx=x+side*(width*.04+j*3.1)
                    yy=y-height*.92-5-1.3*math.sin(j*.9)
                    stroke("cheek",[(xx-1.5,yy),(xx+1.6,yy+4.8)],.82)
                if not far:
                    stroke("rim",oval(x-side*width*.44,y-height-4,1.7,.69,10))
                    if tension > .25:
                        for i in range(3):
                            px,py=x+side*(width*.5+4*i),y-height-4
                            stroke("outline",[(px,py),(px-side*6*tension,py-8*tension)],.78)
            if style.get("bindi") and turn < .86:
                stroke("vermilion",oval(49*turn,14+pitch,4*(1-turn*.5),5))
                stroke("gold",oval(49*turn,23+pitch,1.45,1.7))
            nx=turn*76
            if profile < .92:
                stroke("cheek",[(nx-1,-30+pitch),(nx+4,-41+pitch),(nx-4,-44+pitch)])
                stroke("blush",smooth([(nx-1.4,-38+pitch),(nx+1.7,-42+pitch),(nx-2,-43+pitch)]),.97)
                stroke("rim",oval(nx-.9,-36+pitch,1.04,1.8,9))
            mx=turn*61
            my=-66+pitch*.81
            gap=min(1.,max(.84*resolve if state=="wide_mouth_hard_brows" else 0.,face.get("gap",0),sum(face.get("mouth",{}).values())))
            mw=(13.7+relief*6-4*gap-3*fear)*(1-.46*turn)
            if shape:
                mw += (8*relief+10*shock+4*gap+4*resolve)*(1-.65*turn)
            # Keep each reaction readable even when several actors gasp in succession.
            grimace = max(tension, shock if shape == "square" else 0)
            purse = shock if shape == "oval" else 0
            mw *= 1+.41*grimace-.47*purse
            def mouth(q):
                return my+(5.6*relief-2*resolve-1.3*fear-3.3*worry-6*grimace)*q*q+.32*math.sin(5*q)
            qs=[i/9 for i in range(-9,10)]
            if gap>.07:
                h=1+gap*(12+8*shock+3*relief-11*grimace-6*purse)
                def lip(q,level):
                    return mx+mw*q,mouth(q)+level*h*(1-q*q)**(.63-.23*grimace)
                stroke("lip",[lip(q,.85) for q in qs]+[lip(q,-1) for q in qs[-2:0:-1]])
                stroke("tongue",[lip(q,-.24-.65*q*q) for q in qs[1:-1]]+[lip(q,-.94) for q in qs[-2:0:-1]])
                if grimace > .55:
                    stroke("white",[lip(q,-.08) for q in qs[1:-1]]+[lip(q,-.8) for q in qs[-2:0:-1]])
                if gap>.30 and purse<.45:
                    stroke("white",[lip(q,.74) for q in qs[2:-2]]+[lip(q,.41-.34*grimace) for q in qs[-3:1:-1]])
                stroke("outline",[lip(q,.85) for q in qs],.79)
            else:
                smile=[(mx+mw*q,mouth(q)) for q in qs]
                stroke("lip",smile[:11],1.04)
                stroke("lip",smile[11:],.96)
            stroke("cheek",[(mx-4,my-6-gap*10),(mx+1,my-7-gap*10),(mx+5,my-6-gap*10)],.83)

            if style.get("moustache"):
                for side in (-1,1):
                    span = side*(31+4*shock)*(1-.7*turn)
                    y = my+11+gap*7
                    patch("dark",smooth([(mx,y+1),(mx+.45*span,y+6),(mx+.85*span,y-4),
                                         (mx+span,y-2+9*shock),(mx+.91*span,y-13+9*shock),
                                         (mx+.48*span,y-9),(mx,y-6)]),.8)

        layer=entries["Fringe"]
        sweep=parts.get("sweep",0)*21
        top=128*parts.get("volume",1.)
        back=view.y>=.10
        crown=[(-93,-15),(-103,31),(-91,80),(-58,116),(-11,top+3),
               (39,top-4),(82,99),(101,51),(91,-21)]
        if male and not long:
            crown=[(-80,-44),(-106,-7),(-98,27),(-115,14),(-100,57),(-116,60),
                   (-82,93),(-101,100),(-62,111),(-64,127),(-32,122),
                   (-42,top+12),(7,top),(46,top-10),(81,100),(104,57),(92,63),(96,21),(84,-16)]
        if long:
            crown[:3]=[(-91+wind,-length),(-112,-40),(-101,53),(-76,100)]
        if back:
            crown += [(75,-79),(48,-101),(19,-91),(3,-111),(-15,-94),(-50,-103),(-81,-63)]
        else:
            crown += [(73,11),(61,47),(28+sweep,64),(-8+sweep,56),(-38,41),(-69,8)]
        if parts["hair"]=="curls":
            crown=[(x+6*math.sin(i*2.3),y+6*math.cos(i*1.4)) for i,(x,y) in enumerate(crown)]
        patch("hair",smooth(smooth(crown)),1.42)
        if shape:
            # Curved planes of shadow break up the large cap, including in reverse angles.
            for side in (-1,1):
                for j in range(3):
                    x = side*(48 + 15*j)
                    y = 24-13*j if not back else -70+10*j
                    root = (sweep+side*(6+11*j),top-5-4*j)
                    tip = (x+wind*(.12+.08*j),y)
                    edge = [root,(x*.94,108-j*7),(x*1.21,66-j*6),tip]
                    stroke("fringe",smooth(smooth(edge+[(x*1.05,60-j*6),(x*.68,107-j*7),root])))
                    stroke("dark",smooth(smooth(edge)),.68)
        if back:
            for j in (-2,-1,0,1,2):
                x=j*28
                tip=(x*.92+wind,-92+5*abs(j))
                stroke("fringe",smooth([(x-17,-21),(x-12,-69),tip,(x+16,-42),(x+6,-64)]))
                stroke("ink",smooth([(x-17,-21),(x-12,-69),tip]),.86)
        stroke("dark",smooth([(-91,2),(-96,57),(-54,106),(-15,119),(-55,91),(-74,57),(-80,-7)]))
        if not back:
            # Draw locks from the part down, with tapered ends and offset cast shadows.
            def lock(root, curve, tip, inner, split=False):
                def arc(a,b,c):
                    return [((1-t)**2*a[0]+2*t*(1-t)*b[0]+t*t*c[0],
                             (1-t)**2*a[1]+2*t*(1-t)*b[1]+t*t*c[1]) for t in (j/13 for j in range(14))]
                a=(root[0]+sweep,root[1])
                c=(tip[0]+wind*.38,tip[1]+.53*pitch)
                outside=arc(a,curve,c)
                inside=arc(c,inner,a)
                if abs(tip[0]) < 67:
                    stroke("shadow",[(x+2.2,y-4.3) for x,y in outside[7:]+inside[1:6]])
                stroke("hair",outside+inside[1:-1])
                stroke("fringe",inside[:10]+[(x*.82+c[0]*.18,y) for x,y in reversed(inside[2:8])])
                stroke("ink",outside[3:]+inside[1:6],1.06)
                if shape:
                    ridge = [(x*.78+u*.22,y*.78+v*.22) for (x,y),(u,v) in zip(outside,inside[::-1])]
                    stroke("fringe",ridge[2:12],.75)
                    stroke("sheen",ridge[3:7],.51)
                if split:
                    stroke("ink",arc((a[0]+6,a[1]),(curve[0]+5,curve[1]),(c[0]+8,c[1]-4))[3:],.63)
            if shape and parts["hair"] == "topknot":
                lock((-6,115),(-75,103),(-85,19),(-52,62),True)
                lock((6,119),(75,96),(89,0),(83,75))
                lock((-8,111),(-48,44),(-90,8),(-37,14),True)
                lock((4,111),(8,45),(79,9),(29,32))
                lock((-2,110),(-3,60),(-37,10),(-12,18),True)
                lock((1,109),(-9,71),(28,27),(12,58))
                lock((10,97),(91,62),(77,-68),(108,44),True)
                lock((-29,89),(-94,40),(-72,-63),(-80,37))
                lock((-5,105),(-56,78),(-52,26),(-37,63))
                lock((9,110),(56,104),(64,33),(59,80),True)
                for j in range(4):
                    stroke("gold",oval(-67+j*6,91+j*4,3.2,4))
            elif shape and parts["hair"] == "curls":
                for j in range(-2,3):
                    x = j*33
                    lock((x-12,107),(x-46,55),(x-9,27-4*abs(j)),(x+29,46),True)
                lock((34,89),(101,35),(79,-85),(122,11))
            elif male:
                lock((-8,115),(-86,104),(-75,-41),(-55,74),True)
                lock((1,119),(-68,87),(-57,6),(-31,61))
                lock((23,109),(-8,58),(-40,-1),(12,19),True)
                lock((17,119),(32,42),(2,1),(64,42))
                lock((15,114),(59,89),(57,7),(84,65),True)
                lock((42,109),(92,59),(80,-33),(108,72))
            else:
                lock((-19,101),(-103,72),(-84,-82 if bob else -length*.8),(-47,33),True)
                lock((-8,109),(-78,71),(-67,-52),(-48,17))
                lock((-4,113),(-48,68),(-57,1),(-8,53),True)
                lock((3,117),(-24,55),(-24,13),(23,51))
                lock((6,117),(19,44),(-7,3),(49,41),True)
                lock((8,119),(23,45),(66,4),(57,73))
                lock((22,117),(78,67),(77,-61),(111,43),True)
                lock((25,119),(117,64),(88,-91),(114,83))
        # A broken band of light follows the crown curvature.
        for j in range(-6,7):
            x=j*12+sweep*.45
            y=82-.0039*x*x+4*math.sin(j*1.7)
            w=(2,5,8,3,6,2,1,4,9,6,3,6,3)[j+6]
            dx=-x*.092
            stroke("sheen",[(x-w*.63,y-4),(x-w*.34+dx,y+5),(x+w*.34+dx*1.4,y+11),
                            (x+w*.22+dx,y+4),(x+w*.69,y+2),(x+w*.23-dx*.35,y-3),(x,y+.4)])
            if j in (-4,-2,2,3,5):
                stroke("sheen",[(x+w,y), (x+w+dx*1.3,y+10)],.76)
        stroke("rim",smooth(smooth([(17,top-5),(54,top-13),(87,92),(98,55)])),1.36)
        for side in (-1,1):
            for j in range(3):
                strand = [(side*(24+15*j),top-6-j*8),(side*(88+7*j),112-12*j),
                          (side*(99+5*j)+wind*.3,55-15*j),(side*(89+4*j)+wind,8-j*13)]
                stroke("rim" if side>0 and j==1 else "ink",smooth(smooth(strand)),.66)
        stroke("ink",smooth([(-54,106),(-32,top+3),(-12,top+6),(3,top-2)]),.95)
        for name,layer in self.layers.items():
            Drawings.draw(layer,number,entries[name])
