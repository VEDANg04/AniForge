"""Original painted street elements fitted to a stable, spatial set."""
import math
import random

import numpy as np

from look import glow, linear, mesh_object, painted
from people import join, tube
from stage import box


def street(where):
    rng = random.Random(927)
    curb, sidewalk, plaster, sill, glass, curtains, amber, blue, roof, pipes, signs, streaks = ([] for _ in range(12))
    for i in range(-10,11):
        x = i*1.28
        curb.append(box((x,1.14,.046),(1.267,.17,.092)))
        sidewalk.append(box((x,1.75,.052),(1.274,1.19,.104)))
        track = rng.uniform(.68,1.0)
        streaks.append(box((x+.2,-.62,.006),(.70*track,.018,.002)))
        base = x + .26
        z = 3.2 if i%3 else 4.5
        plaster.append(box((base,4.32,z/2),(1.21,.59,z)))
        roof.append(box((base,3.93,z-.22),(1.36,.82,.10),-.10))
        pipes.extend((box((base+.57,3.96,z/2),(.041,.06,z)),box((base-.52,3.96,z/2),(.020,.04,z))))
        for floor in np.arange(.60,z-.34,.86):
            depth=3.997
            sill.append(box((base,depth,floor+.04),(.96,.11,.08)))
            sill.append(box((base,depth,floor+.49),(.97,.11,.07)))
            glass.append(box((base,depth-.05,floor+.26),(.89,.026,.41)))
            for j in range(5):
                edge = base+(j-2)*.199
                curtains.append(box((edge,depth-.085,floor+.26),(.015,.04,.41)))
                if j==4 or rng.random() < .46:
                    continue
                opening=box((edge+.095,depth-.076,floor+.26),(.151,.018,.36))
                (amber if (i+2)%5 < 3 else blue).append(opening)
        if i % 3 == 1:
            lantern = base-.42
            signs.append(box((lantern,3.75,1.40),(.15,.24,1.07)))
            for j in range(4):
                amber.append(box((lantern,3.60,1.07+.195*j),(.096,.05,.103)))
            for j in range(19):
                y=rng.uniform(1.25,2.25)
                streaks.append(box((lantern+rng.uniform(-.14,.14),y,.107),
                                   (rng.uniform(.015,.23),rng.uniform(.013,.034),.002)))
    for name, shapes, color, accent in (
        ("Kerbstones",curb,"#686078",0),("Painted paving",sidewalk,"#4d495d",0),
        ("Dusk plaster",plaster,"#634756",0),("Shop window frames",sill,"#574552",0),
        ("Glass underpainting",glass,"#27283e",0),("Window mullions",curtains,"#402e43",0),
        ("Amber window cards",amber,"#f7a575",.86),("Blue window cards",blue,"#758fc4",.70),
        ("Weathered canopy tiles",roof,"#303147",0),("Gutters and downpipes",pipes,"#211e30",0),
        ("Hanging lamp bodies",signs,"#653444",0),("Hand-painted pavement reflections",streaks,"#765966",.48)):
        material = glow(name,linear(color),accent) if accent else painted(name,linear(color),scale=2.6,far=24.)
        mesh_object(name,*join(shapes),material,where=where)
    # Recessed shop fronts, overhanging valances and pools of broken window light.
    awning, cloth, panes, brass, glow_marks, violet, cables = ([] for _ in range(7))
    for x in (-6.5,-2.4,1.96,6.32):
        awning.append(box((x,3.80,1.01),(2.66,.25,1.85)))
        for i in range(7):
            left = x-1.20+i*.39
            panes.append(box((left,3.64,1.03),(.34,.04,1.48)))
            brass.append(box((left,3.58,.63),(.37,.05,.025)))
            if i in (1,2,5):
                glow_marks.append(box((left,3.60,1.37),(.28,.04,.54)))
        for i in range(15):
            at = x-1.40+i*.20
            colour = cloth if i%3 else violet
            vertices, faces = box((at,3.26,2.12),(.198,1.06,.055))
            vertices[:,2] += .37*(vertices[:,1]-3.26)
            colour.extend(((vertices,faces),box((at,2.74,1.83),(.198,.045,.16))))
        for k in range(2):
            path = [(x+t*4.37,2.73+.18*k,2.84+.13*k-.44*math.sin(math.pi*t)) for t in np.linspace(0,1,27)]
            cables.append(tube(path,[.009]*len(path),5))
        for k in range(41):
            y = rng.uniform(-1.62,1.02)
            at = x+rng.uniform(-.32,.32)-.12*y
            span = rng.uniform(.036,.30)
            (brass if k%5 else violet).append(box((at,y,.0052), (span,.009+.019*rng.random(),.001)))
    for name, shapes, colour, light in (
        ("Recessed shop fronts",awning,"#231f37",0),("Canvas",cloth,"#6b3048",0),
        ("Overhead cables",cables,"#251e31",0),("Window light",panes,"#825467",.61),
        ("Late sunlight",glow_marks,"#ffa368",1.11),("Scattered gold",brass,"#c38278",.60),
        ("Indigo and lilac",violet,"#806d9a",.58)):
        mat = glow(name,linear(colour),light) if light else painted(name,linear(colour),scale=3.,far=25.)
        mesh_object(name,*join(shapes),mat,where=where)
    # Pools have hard geometry below them and hand-painted highlights above it.
    for j,(cx,cy,rx,ry) in enumerate(((.35,-.19,.62,.31),(-1.47,.21,.48,.24),(2.8,.31,.9,.23))):
        rng = random.Random(14+j)
        rim = [(cx+rx*math.cos(t)*rng.uniform(.81,1.08),cy+ry*math.sin(t),.0034)
               for t in np.linspace(0,math.tau,45,endpoint=False)]
        mat=painted("Pond glaze",linear("#574c68"),linear("#453c57"),scale=4.7,far=25,wet=False)
        mesh_object("Runoff glaze",rim,[tuple(range(len(rim)))],mat,smooth=False,where=where)
        strokes=[]
        for k in range(11):
            y=cy+ry*rng.uniform(-.80,.80)
            l=rng.uniform(.02,.27)*rx
            x=cx+rng.uniform(-.60,.48)*rx
            strokes.append(tube([(x-l,y,.004),(x,y+.007,.004),(x+l,y+.006,.004)],[.0021,.003,.0012],6))
        mesh_object("Gutter reflected dusk",*join(strokes),glow("Pink wet strokes",linear("#ba839a"),.58),where=where)
