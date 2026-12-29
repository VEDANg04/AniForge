"""Editable Grease Pencil shapes registered to the posed character."""
import math

import bpy
import numpy as np
from mathutils import Vector

import compat
from look import linear, tint


class Drawings:
    def __init__(self, person, approach, collection):
        self.person = person
        self.portrait = None
        if hasattr(person, "head_meshes") and not person.fit and not person.parts.get("sculpt"):
            from portrait_cels import Portrait
            self.portrait = Portrait(person,collection)
        self.approach = approach
        self.geometry = compat.new_ink(person.id + " illustration")
        self.object = bpy.data.objects.new(self.geometry.name, self.geometry)
        collection.objects.link(self.object)
        self.geometry.stroke_depth_order = "3D"
        self.line = self.layer("Contours")
        self.shade = self.layer("Shadow shapes")
        self.detail = self.layer("Light and fabric")
        palette = getattr(person, "colour", {})
        skin = palette.get("skin_colour", linear("#de9b7a"))
        cloth = palette.get("outfit_colour", linear("#424555"))
        self.material(0, "Warm ink", linear("#54313f"))
        self.material(1, "Skin shadow", tint(skin,.79), fill=True, alpha=.72 if approach=="drawn" else .53)
        self.material(2, "Wet light", linear("#d7def0"), alpha=.62)
        self.material(3, "Cloth shadow", tint(cloth,.68), alpha=.86)
        self.material(4, "Sidelight", linear("#e2bdae"), alpha=.48)
        self.material(5, "Moving cloth", cloth, fill=True, alpha=.65)
        self.material(6, "Crease", tint(cloth,.48), fill=True, alpha=.9)
        if getattr(person, "impact", False):
            fist = palette["piece_colour"] if "gloves" in person.parts["pieces"] else skin
            self.material(7, "Knuckle trail", fist, fill=True, alpha=.52)

    def layer(self, name):
        layer = self.geometry.layers.new(name, set_active=True)
        layer.use_lights = False
        return layer

    def material(self, index, name, rgb, fill=False, alpha=1.):
        mat = bpy.data.materials.new(self.person.id + " " + name)
        bpy.data.materials.create_gpencil_data(mat)
        gp = mat.grease_pencil
        gp.color = gp.fill_color = (*rgb[:3],alpha)
        compat.ink_kind(gp, fill)
        self.geometry.materials.append(mat)
        assert len(self.geometry.materials) == index+1

    @staticmethod
    def draw(layer, frame, entries):
        drawing = layer.frames.new(frame).drawing
        if not entries:
            return
        # Avoid tagging the entire growing Grease Pencil datablock per point.
        # These attributes are the Blender 5.3 stroke and point fields.
        paths, materials, widths, fills = zip(*entries)
        drawing.add_strokes([len(path) for path in paths])

        def write(name, values, kind="FLOAT", domain="POINT", dtype=np.float32):
            attribute = drawing.attributes.get(name) or drawing.attributes.new(name, kind, domain)
            field = "vector" if name == "position" else "value"
            attribute.data.foreach_set(field, np.asarray(values, dtype).ravel())

        write("material_index", materials, "INT", "CURVE", np.int32)
        write("cyclic", fills, "BOOLEAN", "CURVE", np.bool_)
        write("fill_id", [i if fill else 0 for i, fill in enumerate(fills, 1)], "INT", "CURVE", np.int32)
        write("hide_stroke", fills, "BOOLEAN", "CURVE", np.bool_)
        positions = [tuple(v) for path in paths for v in path]
        write("position", positions)
        write("opacity", np.ones(len(positions), np.float32))
        write("radius", [w if fill else w*(.23+.77*max(0.,math.sin(math.pi*j/max(1,len(path)-1)))**.6)
                         for path,w,fill in zip(paths,widths,fills) for j in range(len(path))])
        drawing.tag_positions_changed()

    def _smear(self, sweep, camera, hand, shade, detail):
        """Short overlapping wedges along the last continuous part of the arc."""
        scale = self.person.scale
        tip = sweep[-1]
        along = tip-sweep[-2]
        sight = (camera-tip).normalized()
        normal = along.cross(sight)
        if normal.length < .035*scale:
            return
        normal.normalize()
        tail = sweep[-2]
        for a, b in reversed(list(zip(sweep[:-2], sweep[1:-1]))):
            if (b-a).dot(along) <= 0:
                break
            tail = a
        # Retain the bend through the penultimate pose. Foreshortened arcs are
        # shorter on screen. Stop behind the leading edge of the real fist.
        tail = tip.lerp(tail, min(1., .51*scale/max(.001, (tail-tip).length)))
        control = tail.lerp(tip,.5).lerp(sweep[-2],.35)
        def point(t, width):
            path = tail.lerp(control,t).lerp(control.lerp(tip,t),t)
            return path + (normal*width-sight*.038)*scale
        for start, offset, size, tone in ((0.,0.,.033,7 if hand else 5),
                                          (.25,-.034,.009,5),(.14,.041,.005,5)):
            wedge = [point(start+(1-start)*u, offset*(1.6-u)+size*r)
                     for u,r in ((0,0),(.4,-.45),(.8,-1),(.96,-.67),(.99,0),(.85,.76),(.56,.44))]
            shade.append((wedge,tone,.001,True))
        detail.append(([point(t,.027) for t in (.34,.48,.66,.82,.93)],2,.0014,False))

    def frame(self, frame, camera, rescue, sweep=(), hand=False):
        p = self.person
        line, shade, detail = [], [], []
        if len(sweep) >= 2 and getattr(p, "impact", False):
            self._smear(sweep, camera, hand, shade, detail)
        elif len(sweep) >= 2:
            # A smear spans the actual arc, behind the glove or boot. Taper back to a point.
            along = sweep[-1]-sweep[-2]
            normal = along.cross(camera-sweep[-1]).normalized()
            if along.length > .045*p.scale:
                for bias, size in ((0.,.052),(-.063,.009),(.076,.004)):
                    edge = [pt+normal*(bias+size*sign*i/(len(sweep)-1))*p.scale
                            for sign in (-1,1) for i,pt in (list(enumerate(sweep))[::sign])]
                    shade.append((edge,5,.001,True))
                detail.append(([pt+normal*.045*p.scale for pt in sweep],2,.002,False))
        head = p.head_point()
        if self.portrait:
            from timing import ramp
            lag = 0.
            if rescue and rescue.sheet:
                hair = rescue.sheet["hair"]
                lag = math.sin(math.pi*ramp(frame-1,hair["lag"],hair["rest"]))
            self.portrait.frame(frame,bpy.context.scene.camera,lag)
        if "head" not in p.turns:
            return
        rot = p.world.to_quaternion() @ p.turns["head"]
        local = rot.inverted() @ (camera-head).normalized()
        if not self.portrait and hasattr(p,"shape") and hasattr(p,"grid") and local.y < -.22:
            # Replace the far-side cheek drawing as it turns behind the face.
            signs = (-1,1) if abs(local.x)<.70 else (1 if local.x>0 else -1,)
            k = p.shape["skull"]
            def surface(coords, lift=2.):
                points = p._lay(np.array(coords)*k,lift)
                return [head+rot@Vector(co)*p.scale for co in points]
            for sign in signs:
                side = [(.048,-.028),(.054,-.031),(.056,-.035),(.055,-.040),(.049,-.042),(.045,-.039),
                        (.046,-.035),(.050,-.037),(.053,-.036)]
                if self.approach == "drawn":
                    shade.append((surface([(sign*x,z) for x,z in side]),1,.001,True))
                    for part in range(3):
                        x=.045+part*.004
                        line.append((surface([(sign*x,-.040),(sign*(x+.003),-.035)]),0,.0007,False))
                if local.z > -.47:
                    detail.append((surface([(sign*x,z) for x,z in ((.040,-.066),(.051,-.058),(.061,-.050))],1.),4,.001,False))
        for side, sleeve in getattr(p,"sleeves",{}).items():
            # The wrinkle fans follow the evaluated sleeve, including cuff compression.
            fitted = sleeve.evaluated_get(bpy.context.evaluated_depsgraph_get())
            vertices = fitted.data.vertices
            for ring, offset in ((6,-1),(8,1),(12,1)):
                def at(i, j):
                    return fitted.matrix_world @ vertices[20*i+j%20].co
                index = min(range(20),key=lambda j:(camera-at(ring,j)).length)
                pts = []
                for k, d in ((-3,0),(-2,0),(-1,0),(0,offset),(1,offset),(2,offset)):
                    pt = at(ring+d,index+k)
                    pts.append(pt+(camera-pt).normalized()*.003)
                detail.append((pts,3,.00165,False))
                cheek = at(ring-offset,index+1)
                shade.append((pts+[cheek+(camera-cheek).normalized()*.002],6,.001,True))
                if ring == 6:
                    detail.append(([v+Vector((0,0,.004)) for v in pts],4,.0014,False))
        if rescue and rescue.sheet and p.id in (rescue.actor,rescue.target):
            helper = p.id == rescue.actor
            side = rescue.hand if helper else rescue.wrist
            wrist, elbow = (p.point(side+part) for part in ("Hand","LowerArm"))
            axis = (wrist-elbow).normalized()
            radial = camera-wrist
            radial = (radial-axis*radial.dot(axis)).normalized()
            tangent = radial.cross(axis)
            if helper and hasattr(p,"hands"):
                # These lines are registered to the index and thumb rings of the fitted drawing.
                hand = p.hands[side].evaluated_get(bpy.context.evaluated_depsgraph_get())
                points = hand.data.vertices
                first = len(p.hands[side].data.vertices) - 4*60-40
                for idx in (0,4):
                    start = first + idx*60
                    edge = []
                    for ring in (1,2,3):
                        choices = [hand.matrix_world @ points[start+ring*10+j].co for j in range(10)]
                        pt = max(choices,key=lambda pos: (pos-wrist).dot(radial))
                        edge.append(pt+radial*.0014)
                    detail.append((edge,2,.00155,False))
            elif getattr(p,"cuff_keys",{}).get(side) is not None:
                # Ink the loaded fold along the end of the sleeve.
                radius = rescue.radius+.020
                for j in range(2):
                    base = wrist-axis*(.045+.015*j)
                    base += radial*radius*(1-.25*rescue.pressure)
                    edge = [base+tangent*t + axis*(.16*t*math.sin(j+1)) - radial*(t*t*11)
                            for t in (-.022,-.011,0,.010,.018)]
                    detail.append((edge,3,.002,False))
        self.draw(self.shade,frame,shade)
        self.draw(self.line,frame,line)
        self.draw(self.detail,frame,detail)
