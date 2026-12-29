"""Colours and lines: two flat tones with a hard edge, a pale rim, dark outlines, and the anime styles."""

import math

import bpy
import numpy as np

import compat

SKIN_SHADE, CLOTH_SHADE = (.78, .52, .52, 1), (.46, .45, .64, 1)
INK = (.012, .010, .022, 1)
FOG = (.105, .140, .235, 1)

# What each style in catalogue.json changes. The values here are "cel", the look of the main film.
# line: width of the outlines, ink: their colour, lit: how much light a surface needs to be bright, shade: how dark it is
# without. Then the finished picture: colour, gain and lift (red, green, blue), bloom, and dots as in a printed manga.
CEL = {"line": 1, "ink": INK, "lit": .30, "shade": 1, "colour": 1, "gain": (1, 1, 1), "lift": (0, 0, 0), "bloom": 0, "dots": False}
STYLES = {
    "cel": {},
    "pastel": {"line": .7, "ink": (.16, .07, .14, 1), "lit": .20, "shade": .45, "colour": 1.35, "gain": (.86, .82, .82), "lift": (.13, .125, .15), "bloom": .08},
    "retro": {"line": 1.3, "lit": .42, "colour": .62, "gain": (1.22, 1.06, .84), "lift": (-.05, -.06, -.02)},
    "manga": {"line": 2.2, "ink": (0, 0, 0, 1), "colour": 0, "gain": (1.45, 1.45, 1.45), "lift": (-.06, -.06, -.06), "dots": True},
    "vivid": {"line": 1.9, "ink": (0, 0, 0, 1), "lit": .34, "colour": 1.4, "gain": (1.32, 1.32, 1.32), "lift": (-.07, -.07, -.07)},
    "neon": {"line": .9, "ink": (.05, .0, .09, 1), "lit": .38, "colour": 1.5, "gain": (1.25, .86, 1.45), "lift": (.02, -.06, .05), "bloom": .7},
}
# Opt-in animation looks. Existing jobs retain the original two-tone shader.
STYLES.update({
    "impact": dict(line=1.24, lit=.42, shade=1.16, colour=1.18, gain=(1.12, 1.07, 1.03),
                   lift=(-.04, -.045, -.04), bloom=.08, bounce=(.24, .19, .34, 1), edge=(1., .55, .28, 1)),
    "nocturne": dict(line=.72, lit=.47, shade=1.19, colour=.93, gain=(1.02, 1., 1.04),
                     lift=(-.019, -.016, .006), bloom=.16, bounce=(.24, .25, .49, 1), edge=(1.6, .63, .22, 1)),
    "waterlight": dict(line=.68, lit=.29, shade=.91, colour=1.08, gain=(.93, 1., 1.06),
                       lift=(.006, .014, .028), bloom=.30, bounce=(.32, .52, .76, 1), edge=(.61, 1.1, 1.6, 1)),
    "jewel": dict(line=.55, lit=.22, shade=.74, colour=1.06, gain=(1.07, 1., 1.02),
                  lift=(.014, .006, .017), bloom=.24, bounce=(.63, .40, .56, 1), edge=(1.6, 1.2, .76, 1)),
})
STYLE = dict(CEL)
SET_MASK = "AniForge scenery"


# What a word for the colours of a shot does to the finished picture: saturation, gain and lift for red, green and blue, more glow, and how dark its edges get.
TONES = {
    "none": (1, (1, 1, 1), (0, 0, 0), 0, 0), "warm": (1.04, (1.07, 1.0, .90), (.012, .004, -.010), .04, .10), "cold": (.90, (.88, .97, 1.09), (-.004, .0, .020), 0, .15),
    "pale": (.52, (.94, .94, .95), (.075, .075, .080), .10, 0), "rich": (1.20, (1.12, 1.10, 1.10), (-.050, -.050, -.045), .05, .20), "dark": (.80, (.80, .80, .84), (-.030, -.030, -.020), 0, .75),
    "dream": (1.05, (1.0, .98, 1.02), (.040, .032, .050), .55, -.05), "old": (.22, (1.05, .95, .78), (.040, .026, .0), .06, .45), "black_white": (0, (1.30, 1.30, 1.30), (-.13, -.13, -.13), 0, .40),
}


def set_tone(scene, name, night=False, shine=False):
    """The colours of one shot. Only works for a project whose pictures are finished with `toned`. night: a dark place needs hardly less light."""
    tree = compat.finish(scene)
    if tree is None or "tone strong" not in tree.nodes:
        return
    strong, gain, lift, more, edges = TONES[name] if name != "dark" or not night else (.88, (.92, .92, .97), (-.010, -.010, .0), 0, .40)
    tree.nodes["tone strong"].inputs["Saturation"].default_value = strong
    tree.nodes["tone gain"].inputs[1].default_value, tree.nodes["tone gain"].inputs[2].default_value = gain, lift
    glow = STYLE["bloom"] + more
    if STYLE["painted"]:
        glow = min(.38, .16 + glow) if shine else 0.0
        tree.nodes["tone glow"].mute = not shine
        tree.nodes["tone glow"].inputs["Threshold"].default_value = .35 if night else .72
    tree.nodes["tone glow"].inputs["Strength"].default_value = glow
    tree.nodes["tone edges"].inputs[1].default_value = edges


def use_style(name, scene, art=None, approach=None, toned=False, painted=False):
    """Call it once the size of the picture is set, and before anything is drawn, because the materials read STYLE. toned: every shot can have its own colours."""
    if name not in STYLES:
        raise ValueError(f"The style {name!r} is not known. This job was made by another version of AniForge.")
    STYLE.clear()
    STYLE.update({**CEL, **STYLES[name]})
    STYLE["name"] = name
    STYLE["approach"] = approach
    if approach == "drawn":
        STYLE["line"] *= 1.55
        STYLE["lit"] = max(.32, STYLE["lit"])
    elif approach == "stylized":
        STYLE["line"] *= .91
    elif approach == "hybrid":
        STYLE["line"] *= 1.21
    if art:
        if STYLE["dots"]:
            # Leave space for midtones on pale sets before applying the halftone screen.
            STYLE.update(gain=(.89, .89, .89), lift=(.015, .015, .015))
        threshold = art["threshold"]
        if "bounce" in STYLE:
            threshold = min(.7, max(.12, threshold + STYLE["lit"] - CEL["lit"]))
        STYLE.update(ink=linear(art["outline"]), rim=linear(art["rim"]), lit=threshold,
                     colour=min(STYLE["colour"] * art["saturation"], max(1.4, STYLE["colour"])), bloom=0 if STYLE["dots"] else art["bloom"])
    else:
        STYLE.pop("rim", None)
    STYLE["toned"] = toned and not STYLE["dots"]
    STYLE["painted"] = painted and STYLE["toned"]
    if STYLE["painted"]:
        layer = scene.view_layers[0]
        mask = layer.aovs.get(SET_MASK) or layer.aovs.add()
        mask.name, mask.type = SET_MASK, "VALUE"
        layer.update_render_passes()
    if STYLE["toned"] or any(STYLE[part] != CEL[part] for part in ("colour", "gain", "lift", "bloom", "dots")):
        _finish_picture(scene)


def _finish_picture(scene):
    """Works on the picture after all shapes are drawn. The captions come later, so they stay as they are."""
    wide = scene.render.resolution_x
    tree, end = compat.new_finish(scene)
    nodes = Nodes(tree)
    raw = tree.nodes.new("CompositorNodeRLayers")
    picture = raw.outputs["Image"]
    if STYLE["painted"]:
        # Only set materials write this pass. Keep partially covered pixels and a
        # narrow strip along the silhouettes in the original ink.
        mask = tree.nodes.new("CompositorNodeDilateErode")
        nodes.set(mask.inputs["Mask"], nodes.math("GREATER_THAN", raw.outputs[SET_MASK], .995))
        mask.inputs["Size"].default_value = -max(1, round(wide / 960))
        wash = tree.nodes.new("CompositorNodeKuwahara")
        compat.choose(wash, "Classic", "variation")
        # At 1080p larger radii gave noisy edges on the skyline and railings.
        wash.inputs["Size"].default_value = min(4, max(2, round(wide / 320)))
        nodes.set(wash.inputs["Image"], picture)
        picture = wash.outputs["Image"]
    if STYLE["bloom"] or STYLE["toned"]:
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.name = "tone glow"
        compat.choose(glare, "Bloom", "glare_type")
        threshold = .87 if "bounce" in STYLE else .55
        glare.inputs["Threshold"].default_value, glare.inputs["Strength"].default_value = threshold, STYLE["bloom"]
        nodes.set(glare.inputs["Image"], picture)
        picture = glare.outputs["Image"]
    if STYLE["painted"]:
        picture = nodes.mix(nodes.math("MULTIPLY", mask.outputs["Mask"], .68), raw.outputs["Image"], picture)
    if not STYLE["colour"]:  # weighed for the eye: without this, a dark red would become white
        grey = tree.nodes.new("CompositorNodeRGBToBW")
        nodes.set(grey.inputs[0], picture)
        picture = grey.outputs[0]
    # Colours are changed as the eye sees them, not as light is added up.
    picture = nodes.gamma(picture, 1 / 2.2)
    strong = tree.nodes.new("CompositorNodeHueSat")
    nodes.set(strong.inputs["Image"], picture)
    strong.inputs["Saturation"].default_value = STYLE["colour"]
    picture = nodes.add("VectorMath", strong.outputs[0], STYLE["gain"], STYLE["lift"], operation="MULTIPLY_ADD").outputs[0]
    picture = nodes.add("VectorMath", picture, (0, 0, 0), operation="MAXIMUM").outputs[0]
    picture = nodes.add("VectorMath", picture, (1, 1, 1), operation="MINIMUM").outputs[0]
    if STYLE["toned"]:
        hue = tree.nodes.new("CompositorNodeHueSat")
        hue.name = "tone strong"
        nodes.set(hue.inputs["Image"], picture)
        picture = nodes.add("VectorMath", hue.outputs[0], (1, 1, 1), (0, 0, 0), operation="MULTIPLY_ADD", name="tone gain").outputs[0]
        coord = nodes.tree.nodes.new("CompositorNodeImageCoordinates")
        nodes.set(coord.inputs[0], raw.outputs["Image"])
        away = nodes.add("VectorMath", coord.outputs["Normalized"], (.5, .5, 0), operation="DISTANCE").outputs["Value"]
        edges = nodes.add("Math", nodes.math("POWER", away, 2.4), 0.0, operation="MULTIPLY", name="tone edges").outputs[0]
        dim = nodes.add("VectorMath", picture, operation="SCALE")
        nodes.set(dim.inputs["Scale"], nodes.math("SUBTRACT", 1.0, edges))
        picture = nodes.add("VectorMath", dim.outputs[0], (0, 0, 0), operation="MAXIMUM").outputs[0]
        picture = nodes.add("VectorMath", picture, (1, 1, 1), operation="MINIMUM").outputs[0]
    if "bounce" in STYLE:
        picture = _exposure(nodes, picture, raw.outputs["Image"])
    if STYLE["dots"]:
        picture = _dots(nodes, picture, raw.outputs["Image"], wide)
    nodes.set(end, nodes.gamma(picture, 2.2))


def _exposure(nodes, picture, size):
    """Shade the frame edge and scatter light from the bright side of the composition."""
    coord = nodes.tree.nodes.new("CompositorNodeImageCoordinates")
    nodes.set(coord.inputs[0], size)
    uv = coord.outputs["Normalized"]
    metric = nodes.add("VectorMath", uv, (.5, .52, 0), operation="DISTANCE").outputs["Value"]
    falloff = nodes.math("MULTIPLY", metric, metric)
    amount = {"impact": .85, "nocturne": 1.08, "waterlight": .75, "jewel": .45}[STYLE["name"]]
    exposure = nodes.math("SUBTRACT", 1.04, nodes.math("MULTIPLY", amount, falloff))
    shade = nodes.add("VectorMath", picture, operation="SCALE")
    nodes.set(shade.inputs["Scale"], exposure)
    # Light spills diagonally from upper left. Keep ink dark on the shadow side.
    key = nodes.add("VectorMath", uv, (.03, 1.05, 0), operation="DISTANCE").outputs["Value"]
    veil = nodes.math("MAXIMUM", 0, nodes.math("SUBTRACT", 1., key))
    scattering = nodes.add("VectorMath", STYLE["edge"][:3], operation="SCALE")
    intensity = {"impact": .03, "nocturne": .075, "waterlight": .095, "jewel": .09}[STYLE["name"]]
    nodes.set(scattering.inputs["Scale"], nodes.math("MULTIPLY", intensity, nodes.math("MULTIPLY", veil, veil)))
    return nodes.add("VectorMath", shade.outputs[0], scattering.outputs[0], operation="ADD").outputs[0]


def _dots(nodes, picture, size, wide):
    """Black, white, and between them dots that grow as the picture gets darker. A dot is a whole number of pixels wide,
    otherwise dots and pixels drift against each other and draw a pattern of their own."""
    grey = nodes.add("SeparateXYZ", picture).outputs[0]
    place = nodes.tree.nodes.new("CompositorNodeImageCoordinates")
    nodes.set(place.inputs[0], size)
    across = nodes.add("SeparateXYZ", place.outputs["Pixel"])
    x, y = across.outputs[0], across.outputs[1]
    step = 2 * max(3, round(wide / 320))
    waves = [nodes.math("COSINE", nodes.math("MULTIPLY", nodes.math(way, x, y), math.tau / step)) for way in ("ADD", "SUBTRACT")]
    raster = nodes.math("MULTIPLY_ADD", nodes.math("ADD", *waves), .16)
    raster.node.inputs[2].default_value = .44  # from .12 to .76: what is darker is black, what is lighter is white
    edge = nodes.math("MULTIPLY_ADD", nodes.math("SUBTRACT", grey, raster), 6)
    edge.node.inputs[2].default_value = .5
    screen = nodes.math("MINIMUM", nodes.math("MAXIMUM", edge, 0), 1)
    if "rim" in STYLE:
        # Keep small facial features readable on directed sets at preview resolution.
        return nodes.math("ADD", nodes.math("MULTIPLY", screen, .42), nodes.math("MULTIPLY", grey, .58))
    return screen


def linear(colour):
    """#rrggbb as the linear colour Blender calculates with."""
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in parts), 1)


def tint(colour, factor):
    return (*(min(1, c * factor) for c in colour[:3]), 1)


class Nodes:
    """A small helper, so a shader reads like a formula."""

    def __init__(self, tree):
        self.tree = tree

    def add(self, kind, *inputs, **settings):
        node = self.tree.nodes.new("ShaderNode" + kind)
        for name, value in settings.items():
            setattr(node, name, value)
        for number, value in enumerate(inputs):
            self.set(node.inputs[number], value)
        return node

    def set(self, socket, value):
        if value is None:
            return
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        return self.add("Math", a, b, operation=operation).outputs[0]

    def mix(self, factor, a, b, blend="MIX"):
        node = self.add("Mix", data_type="RGBA", blend_type=blend)
        for index, value in ((0, factor), (6, a), (7, b)):
            self.set(node.inputs[index], value)
        return node.outputs[2]

    def gamma(self, picture, power):
        """Only for the finished picture. There 4.5 has a node of its own for it."""
        node = self.tree.nodes.new("CompositorNodeGamma" if compat.OLD else "ShaderNodeGamma")
        self.set(node.inputs[0], picture)
        self.set(node.inputs[1], power)
        return node.outputs[0]

    def value(self, name, start=0.0):
        node = self.add("Value", name=name)
        node.outputs[0].default_value = start
        return node.outputs[0]


def _group(name, inputs):
    tree = bpy.data.node_groups.new(name, "ShaderNodeTree")
    for label, kind, default in inputs:
        tree.interface.new_socket(label, in_out="INPUT", socket_type=kind).default_value = default
    tree.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    nodes = Nodes(tree)
    return nodes, tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")


def _lighting():
    """The light of places. It needs this file itself, so it is only loaded when a film has a place."""
    import lighting
    return lighting


def _finish(nodes, end, colour, light, base=None, actor=False, form=None, skin=False):
    """On an impact frame everything is pure black or white, by its light. base: the paint of an actor without any light. form, skin: see `lighting.on_actors`."""
    if actor and STYLE.get("placed"):
        colour = _lighting().on_actors(nodes, colour, base, light, form, skin)
    hard = nodes.math("ABSOLUTE", nodes.add("Math", 0.0, light, operation="SUBTRACT", name="invert").outputs[0])
    seen = nodes.mix(0.0, colour, hard)
    seen.node.name = "impact"
    nodes.tree.links.new(nodes.add("Emission", seen).outputs[0], end.inputs[0])


def face_fields(points):
    """Signed horizontal distances to mirrored cuts, in units of half a face.

    Trace the temple, lower lid, nose tip and chin in rest space. Deforming
    the mesh carries the cuts with it, independent of the camera and UVs.
    """
    x, y, z = points.T
    profile = np.interp(z, (-1, -.72, -.48, -.36, -.25, -.12, .16, 1),
                        (-.24, -.08, .01, .18, .06, -.06, -.12, -.36))
    profile -= np.clip(y + .28, 0, 1) * .68
    return {"key_left": profile - x, "key_right": profile + x}


def face_paint(name, skin, flush, fringe=None):
    material, nodes, end = _material(name)
    def field(key):
        return nodes.add("Attribute", attribute_name=key).outputs["Fac"]

    blush = nodes.mix(field("blush"), skin, flush)
    if fringe:
        blush = nodes.mix(nodes.math("GREATER_THAN", field("fringe"), 0), blush, fringe)
    if STYLE.get("felt"):  # a shadow over the eyes that a feeling throws, and not the light
        blush = nodes.mix(field("dusk"), blush, tuple(a * .17 + b for a, b in zip(skin[:3], (.012, .008, .030))) + (1,))
    side = nodes.value("Key side", 1)
    cut = nodes.value("Cheek cut", -.6)
    left, right = field("key_left"), field("key_right")
    distance = nodes.math("ADD", left, nodes.math("MULTIPLY", side, nodes.math("SUBTRACT", right, left)))
    lit = nodes.add("MapRange", nodes.math("SUBTRACT", distance, cut), -.028, .028, 0, 1,
                    interpolation_type="SMOOTHSTEP").outputs[0]
    lit = nodes.math("MULTIPLY", lit, field("open"))
    if STYLE.get("placed"):
        lit = _lighting().on_a_face(nodes, lit)
    cool = (.65, .52, .68, 1) if STYLE.get("name") == "waterlight" else (.82, .73, .76, 1) if STYLE.get("placed") else (.77, .49, .56, 1)
    shadow = nodes.mix(min(1, STYLE["shade"]), blush, cool, "MULTIPLY")
    colour = nodes.mix(lit, shadow, blush)
    if STYLE.get("placed"):
        colour = _lighting().warm_edge(nodes, colour, blush, nodes.math("SUBTRACT", distance, cut), 0.0, nodes.math("MULTIPLY", field("open"), .60))
    edge = nodes.math("GREATER_THAN", nodes.add("LayerWeight", .5).outputs["Facing"], .81)
    rim = STYLE.get("rim", STYLE.get("edge", (1., .74, .57, 1.)))
    if STYLE.get("placed"):  # the skin of a face takes the light like the rest of the body, and only what is drawn on it is flat
        _use(nodes, _flat(False), end, Colour=_lighting().on_actors(nodes, colour, blush, lit, skin=True))
        return material
    _use(nodes, _flat(), end, Colour=nodes.mix(nodes.math("MULTIPLY", edge, .26), colour, rim))
    return material


def light_faces(people, sun, frame=None, key=None):
    """key: the way to the light, if it is not that of the sun."""
    key = sun.rotation_euler.to_matrix().col[2] if key is None else key
    for person in people:
        if not hasattr(person, "cheeks"):
            continue
        head = person.world.to_quaternion() @ person.turns["head"]
        if STYLE.get("placed") and hasattr(person, "hair_paint"):
            _lighting().turn_hair(person.hair_paint, head)
        local = head.inverted() @ key
        # Blend sides only under frontal light, when both edges are out of view.
        side = min(1., max(0., .5 + local.x * 6))
        cut = max(-1.2, min(.54, .08 + local.y * 1.23))
        for name, value in (("Key side", side), ("Cheek cut", cut)):
            socket = person.cheeks.node_tree.nodes[name].outputs[0]
            if frame is not None or abs(socket.default_value - value) > (.004 if STYLE.get("placed") else 0):
                socket.default_value = value
            if frame is not None:
                socket.keyframe_insert("default_value", frame=frame)


def lantern_spill(light, people):
    """Tint cel surfaces in lamp space. The editable point light drives the falloff."""
    trees = [p.cheeks.node_tree for p in people if hasattr(p, "cheeks")]
    for name in ("AniForge Toon", "AniForge Detailed"):
        if name in bpy.data.node_groups:
            trees.append(bpy.data.node_groups[name])
    for tree in trees:
        nodes = Nodes(tree)
        output = next(n for n in tree.nodes if n.type in ("EMISSION", "GROUP"))
        socket = output.inputs[0]
        base = socket.links[0].from_socket
        delta = nodes.add("TexCoord", object=light).outputs["Object"]
        distance = nodes.add("VectorMath", delta, operation="LENGTH").outputs["Value"]
        falloff = nodes.add("MapRange", distance, .10, .94, 1., 0., interpolation_type="SMOOTHSTEP").outputs[0]
        direction = nodes.add("VectorMath", delta, operation="NORMALIZE").outputs[0]
        facing = nodes.add("VectorMath", direction, nodes.add("NewGeometry").outputs["Normal"],
                           operation="DOT_PRODUCT").outputs["Value"]
        band = nodes.add("MapRange", facing, -.35, .12, 1., .13, interpolation_type="SMOOTHSTEP").outputs[0]
        amount = nodes.math("MULTIPLY", falloff, band)
        nodes.set(socket, nodes.mix(amount, base, (.64, .146, .026, 1), "ADD"))


def _toon(skin=False):
    name = "AniForge Toon skin" if skin else "AniForge Toon"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    nodes, start, end = _group(name, [("Colour", "NodeSocketColor", (1, 1, 1, 1)), ("Shade", "NodeSocketColor", CLOTH_SHADE), ("Rim", "NodeSocketFloat", .5)])
    light = nodes.add("RGBToBW", nodes.add("ShaderToRGB", nodes.add("BsdfDiffuse", (1, 1, 1, 1)).outputs[0]).outputs[0]).outputs[0]
    if STYLE.get("placed"):
        light = _lighting().key(nodes, light, nodes.add("NewGeometry").outputs["Normal"])
    lit = nodes.math("GREATER_THAN", light, STYLE["lit"])
    if STYLE.get("approach") == "stylized":
        lit = nodes.add("MapRange", light, STYLE["lit"]-.045, STYLE["lit"]+.12, 0., 1.,
                        interpolation_type="SMOOTHSTEP").outputs[0]
    shade = nodes.mix(STYLE["shade"], start.outputs["Colour"], start.outputs["Shade"], "MULTIPLY")
    base = start.outputs["Colour"]
    if "bounce" in STYLE:
        # Two cut shadow planes and a graded cap. ShaderToRGB includes cast shadows.
        occluded = nodes.math("LESS_THAN", light, STYLE["lit"] * .45)
        shade = nodes.mix(occluded, shade, STYLE["bounce"], "MULTIPLY")
        level = nodes.math("MINIMUM", 1., nodes.math("MULTIPLY", light, 1.15))
        if STYLE.get("approach") != "drawn":
            base = nodes.mix(level, nodes.mix(1., base, (.74, .75, .87, 1), "MULTIPLY"), base)
    colour = nodes.mix(lit, shade, base)
    edge = nodes.math("GREATER_THAN", nodes.add("LayerWeight", .5).outputs["Facing"], .80)
    up = nodes.math("GREATER_THAN", nodes.add("SeparateXYZ", nodes.add("NewGeometry").outputs["Normal"]).outputs[2], .15)
    rim = nodes.math("MULTIPLY", nodes.math("MULTIPLY", edge, up), start.outputs["Rim"])
    if "bounce" in STYLE:
        # The key catches one side of the silhouette. Leave a narrow line on the other side.
        facing = nodes.add("LayerWeight", .5).outputs["Facing"]
        normal = nodes.add("NewGeometry").outputs["Normal"]
        incidence = nodes.add("VectorMath", normal, (-.78, .27, .56), operation="DOT_PRODUCT").outputs["Value"]
        edge = nodes.math("GREATER_THAN", facing, .67 if STYLE["name"] == "impact" else .58)
        light_side = nodes.math("GREATER_THAN", incidence, .15)
        strength = nodes.math("MULTIPLY", edge, nodes.math("MULTIPLY", light_side, start.outputs["Rim"]))
        rim = nodes.math("MAXIMUM", strength, nodes.math("MULTIPLY", rim, .32))
    if STYLE.get("approach") == "drawn":
        rim = nodes.math("MULTIPLY", rim, .34)
    _finish(nodes, end, nodes.mix(rim, colour, STYLE.get("rim", STYLE.get("edge", (.62, .74, 1, 1)))), lit, start.outputs["Colour"], True, skin=skin)
    return nodes.tree


def _flat(tinted=True):
    """tinted: it takes the colour of the light of its place."""
    name = "AniForge Flat" if tinted else "AniForge Skin"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    nodes, start, end = _group(name, [("Colour", "NodeSocketColor", (1, 1, 1, 1))])
    _finish(nodes, end, start.outputs[0], nodes.math("GREATER_THAN", nodes.add("RGBToBW", start.outputs[0]).outputs[0], .25), actor=tinted)
    return nodes.tree


def set_impact(on, invert=False, frame=None):
    for name in ("AniForge Toon", "AniForge Toon skin", "AniForge Flat", "AniForge Skin", "AniForge Detailed", "AniForge Detailed skin", "AniForge Detailed hair"):
        if name in bpy.data.node_groups:
            values = bpy.data.node_groups[name].nodes
            values["impact"].inputs[0].default_value, values["invert"].inputs[0].default_value = float(on), float(invert)
            if frame is not None:
                for key in ("impact", "invert"):
                    values[key].inputs[0].keyframe_insert("default_value", frame=frame)


def _material(name):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.node_tree.nodes.clear()
    nodes = Nodes(material.node_tree)
    return material, nodes, nodes.add("OutputMaterial")


def _use(nodes, group, end, **inputs):
    node = nodes.add("Group", node_tree=group)
    for name, value in inputs.items():
        nodes.set(node.inputs[name], value)
    nodes.tree.links.new(node.outputs[0], end.inputs[0])


def toon(name, colour, shade=CLOTH_SHADE, rim=.5, zones=(), texture=None, cutout=None, wash=None, skin=False):
    """`zones` are (attribute, colour, its shade, width): where the attribute is above 0, that colour covers the ones
    before it. With a width it is only a border, as wide as that."""
    material, nodes, end = _material(name)
    if texture:
        painting = nodes.add("TexImage", image=texture)
        colour = nodes.mix(1.0, painting.outputs[0], colour, "MULTIPLY")
    if wash:
        attribute, tone = wash
        strength = nodes.add("Attribute", attribute_name=attribute).outputs["Fac"]
        colour = nodes.mix(strength, colour, tone)
    shades = shade
    for attribute, over, over_shade, width in zones:
        distance = nodes.add("Attribute", attribute_name=attribute).outputs["Fac"]
        inside = nodes.math("GREATER_THAN", distance, 0.0)
        if width:
            inside = nodes.math("MULTIPLY", inside, nodes.math("LESS_THAN", distance, width))
        colour, shades = nodes.mix(inside, colour, over), nodes.mix(inside, shades, over_shade)
    _use(nodes, _toon(skin and bool(STYLE.get("placed"))), end, Colour=colour, Shade=shades, Rim=rim)
    if texture and cutout is not None:  # the picture is see-through where its alpha is not above `cutout`
        seen = nodes.math("GREATER_THAN", painting.outputs[1], cutout)
        nodes.set(end.inputs[0], nodes.add("MixShader", seen, nodes.add("BsdfTransparent").outputs[0], end.inputs[0].links[0].from_socket).outputs[0])
    return material


def nothing():
    if "nothing" in bpy.data.materials:
        return bpy.data.materials["nothing"]
    material, nodes, end = _material("nothing")
    nodes.set(end.inputs[0], nodes.add("BsdfTransparent").outputs[0])
    return material


def flat(name, colour):
    material, nodes, end = _material(name)
    _use(nodes, _flat(), end, Colour=colour)
    return material


def drawing(name, points, faces, slots, colours, where, glows=()):
    """The flat shapes that are drawn on a face. slots: which colour each face has. colours: [(name, colour)]. glows: the names of those that shine.
    With a place in words they are one paint, because every paint takes time in every picture."""
    if not STYLE.get("placed"):
        thing = mesh_object(name, points, faces, [glow(label, colour, 1.6) if label in glows else flat(label, colour) for label, colour in colours], smooth=False, where=where)
        thing.data.polygons.foreach_set("material_index", slots)
        return thing
    material, nodes, end = _material(name)
    _use(nodes, _flat(), end, Colour=nodes.add("Attribute", attribute_name="tint").outputs["Color"])
    tones = np.ones((len(points), 4), np.float32)
    for face, slot in zip(faces, slots):
        tones[list(face), :3] = colours[slot][1][:3]
    thing = mesh_object(name, points, faces, [material] + [glow(label, colour, 1.6) for label, colour in colours if label in glows], smooth=False, where=where)
    bright = [label for label, _ in colours if label in glows]
    thing.data.polygons.foreach_set("material_index", [bright.index(colours[slot][0]) + 1 if colours[slot][0] in glows else 0 for slot in slots])
    thing.data.attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", tones.ravel())
    return thing


def ink():
    """The outline is a slightly larger shell that only shows its far side."""
    if "ink" in bpy.data.materials:
        return bpy.data.materials["ink"]
    material, nodes, end = _material("ink")
    nodes.tree.links.new(nodes.add("Emission", STYLE["ink"]).outputs[0], end.inputs[0])
    material.use_backface_culling = material.use_backface_culling_shadow = True
    return material


def painted(name, colour, second=None, scale=1.2, brick=None, glow=0.0, far=16.0, light=False, wet=False):
    """Scenery: broad brush patches, and fog that grows with the distance."""
    material, nodes, end = _material(name)
    place = nodes.add("NewGeometry").outputs["Position"]
    patches = nodes.add("TexNoise", place)
    patches.inputs["Scale"].default_value, patches.inputs["Detail"].default_value = scale, 3
    paint = nodes.mix(nodes.math("GREATER_THAN", patches.outputs[0], .52), colour, second or tint(colour, .82))
    if brick:
        width, height, turned = brick
        spot = nodes.add("Mapping", place)
        spot.inputs["Rotation"].default_value = turned
        wall = nodes.add("TexBrick", spot.outputs[0])
        for label, value in (("Scale", 1.0), ("Brick Width", width), ("Row Height", height), ("Mortar Size", .018), ("Mortar Smooth", 0.0)):
            wall.inputs[label].default_value = value
        paint = nodes.mix(wall.outputs["Fac"], paint, tint(colour, .5))
    if light:  # the ground shows the shadows of the characters
        lit = nodes.add("RGBToBW", nodes.add("ShaderToRGB", nodes.add("BsdfDiffuse", (1, 1, 1, 1)).outputs[0]).outputs[0]).outputs[0]
        paint = nodes.mix(nodes.math("GREATER_THAN", lit, .25), nodes.mix(1.0, paint, (.40, .42, .58, 1), "MULTIPLY"), paint)
    away = nodes.math("MULTIPLY", nodes.math("DIVIDE", nodes.add("CameraData").outputs["View Distance"], far), 1 - glow)
    fog = nodes.mix(nodes.math("MINIMUM", away, .92), paint, FOG)
    surface = nodes.add("Emission", fog).outputs[0]
    if wet:
        # Broken puddles on hard surfaces catch the real moving silhouettes and platform lights.
        ripple = nodes.add("TexNoise", nodes.add("VectorMath", place, (3, 16, 1), operation="MULTIPLY").outputs[0])
        ripple.inputs["Scale"].default_value = 1.8
        bump = nodes.add("Bump")
        for key, value in (("Strength", .26), ("Distance", .009), ("Height", ripple.outputs[0])):
            nodes.set(bump.inputs[key], value)
        reflected = nodes.add("BsdfAnisotropic")
        nodes.set(reflected.inputs["Normal"], bump.outputs[0])
        reflected.inputs["Roughness"].default_value = .12
        pools = nodes.math("GREATER_THAN", patches.outputs[0], .45)
        gloss = nodes.math("ADD", .08, nodes.math("MULTIPLY", pools, .49))
        surface = nodes.add("MixShader", gloss, surface, reflected.outputs[0]).outputs[0]
    nodes.tree.links.new(surface, end.inputs[0])
    return material


def paper_light():
    """A luminous core fading through amber paper to a red silhouette."""
    material, nodes, end = _material("Rice paper")
    z = nodes.add("SeparateXYZ", nodes.add("TexCoord").outputs["Generated"]).outputs[2]
    height = nodes.math("ABSOLUTE", nodes.math("SUBTRACT", z, .5))
    edge = nodes.add("LayerWeight", .5).outputs["Facing"]
    radius = nodes.math("ADD", height, nodes.math("MULTIPLY", edge, .38))
    core = nodes.add("MapRange", radius, .04, .57, 1., 0., interpolation_type="SMOOTHSTEP").outputs[0]
    colour = nodes.mix(core, (.72, .044, .024, 1), (2.4, .92, .22, 1))
    nodes.set(end.inputs[0], nodes.add("Emission", colour).outputs[0])
    return material


def glow(name, colour, strength=1.0):
    material, nodes, end = _material(name)
    nodes.tree.links.new(nodes.add("Emission", colour, strength).outputs[0], end.inputs[0])
    return material


def behind(camera, factor):
    """Geometry nodes that move a shape away from the camera and enlarge it equally. In the picture it stays exactly
    where it was, but now everything else is in front of it."""
    tree = bpy.data.node_groups.new("behind", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    make, link = tree.nodes.new, tree.links.new
    start, end, eye, place = make("NodeGroupInput"), make("NodeGroupOutput"), make("GeometryNodeObjectInfo"), make("GeometryNodeInputPosition")
    eye.transform_space, eye.inputs["Object"].default_value = "RELATIVE", camera
    grown, shifted, total, move = make("ShaderNodeVectorMath"), make("ShaderNodeVectorMath"), make("ShaderNodeVectorMath"), make("GeometryNodeSetPosition")
    grown.operation = shifted.operation = "SCALE"
    grown.inputs["Scale"].default_value, shifted.inputs["Scale"].default_value = factor, 1 - factor
    link(place.outputs[0], grown.inputs[0])
    link(eye.outputs["Location"], shifted.inputs[0])
    link(grown.outputs[0], total.inputs[0])
    link(shifted.outputs[0], total.inputs[1])
    link(start.outputs[0], move.inputs["Geometry"])
    link(total.outputs[0], move.inputs["Position"])
    link(move.outputs[0], end.inputs[0])
    return tree


def render_path(path):
    """Blender treats braces in render destinations as template expressions."""
    return str(path).replace("{", "{{").replace("}", "}}")


def no_notes(scene):
    """Blender hides the date, the render time and file names inside pictures and videos. Without them the same
    picture is the same file, and nothing private ends up in a published film."""
    for name in dir(scene.render):
        if name.startswith("use_stamp"):
            setattr(scene.render, name, False)


def mesh_object(name, points, faces, material, outline=False, open_edge=False, smooth=True, attributes=None, where=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.asarray(points, float).tolist(), [], [tuple(map(int, f)) for f in faces])
    if smooth:
        mesh.shade_smooth()
    for label, values in (attributes or {}).items():
        values = np.asarray(values, np.float32)
        kind, field = ("FLOAT_VECTOR", "vector") if values.ndim == 2 else ("FLOAT", "value")
        mesh.attributes.new(label, kind, "POINT").data.foreach_set(field, values.ravel())
    thing = bpy.data.objects.new(name, mesh)
    (where or bpy.context.scene.collection).objects.link(thing)
    for one in material if isinstance(material, (list, tuple)) else [material]:
        mesh.materials.append(one)
    if outline:
        add_outline(thing, open_edge)
    return thing


def add_outline(thing, open_edge=False):
    """`open_edge` is for sheets of cloth, where the shell would otherwise float beside the edge.
    A see-through material gets no line, because the line would follow its invisible border."""
    mesh = thing.data
    slots = len(mesh.materials)
    for one in list(mesh.materials):
        mesh.materials.append(nothing() if one.get("see_through") else ink())
    shell = thing.modifiers.new("outline", "SOLIDIFY")
    shell.offset, shell.use_flip_normals, shell.use_rim, shell.material_offset, shell.material_offset_rim, shell.thickness = 1, True, open_edge, slots, slots, .004


def move_points(thing, points):
    thing.data.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    thing.data.update()
