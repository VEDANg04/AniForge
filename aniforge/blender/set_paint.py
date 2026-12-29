"""Paint for places: broad tones with a clean edge between light and shadow, darker corners, and air that takes the colours of what is far away.

The colour of every form is stored in its corners as `tint`, and its fourth number says how much it glows by itself. So one material paints a whole
room. A Mood holds what all paints of a film share: the colour of the light, of the shadow, of the lamps and of the air.

The sun of the renderer is white and the lamps of a place are orange without any blue. So a paint can tell them apart, although Blender only
gives it their sum: blue is how much sun there is, and red without blue is how much lamp light.
"""

import math

import bpy

import look
from look import STYLE, tint

LAMP = (1.0, .5, 0.0)  # what a lamp shines with. Its real colour is in the Mood


def _four(colour):
    return (*colour[:3], 1)


class Mood:
    def __init__(self, sun=(1, 1, 1), shade=(.50, .52, .74), air=(.5, .6, .8), thick=.010, start=9.0, lit=None, corners=.62, lamp=(1.0, .72, .42), top=(.2, .45, .85), low=(.75, .87, .97),
                 clouds="none", cloud=(1, 1, 1), disc="none", stars=False, deep=False, way=(-.4, .8, .45), glow=(1, .9, .7)):
        """thick: how quickly the air covers things, per metre behind `start`. corners: how dark a corner gets, 1 for not at all. deep: there is no land, only stars all round. way: where the sun or the moon stands in the sky."""
        self.sun, self.shade, self.air, self.lamp, self.top, self.low, self.cloud, self.glow = map(_four, (sun, shade, air, lamp, top, low, cloud, glow))
        self.thick, self.start, self.lit, self.corners = thick, start, STYLE["lit"] if lit is None else lit, corners
        self.clouds, self.disc, self.stars, self.deep = "none" if deep else clouds, disc, stars or deep, deep
        long = math.sqrt(sum(v * v for v in way))
        self.way = tuple(v / long for v in way)


def _light(nodes, normal=None):
    """(how much sun, how much lamp light) falls on a spot, with all shadows."""
    diffuse = nodes.add("BsdfDiffuse", (1, 1, 1, 1))
    if normal is not None:
        nodes.set(diffuse.inputs["Normal"], normal)
    parts = nodes.add("SeparateColor", nodes.add("ShaderToRGB", diffuse.outputs[0]).outputs[0]).outputs
    return parts[2], nodes.math("SUBTRACT", parts[0], parts[2])


def _step(nodes, value, edge, soft=.05):
    return nodes.add("MapRange", value, edge - soft, edge + soft, 0, 1, interpolation_type="SMOOTHSTEP").outputs[0]


def _calm(nodes, colour):
    """Some styles make all colours stronger. The place takes less of that than the actors, or a sunset would only be orange."""
    much = STYLE["colour"] * max(STYLE["gain"]) ** .5
    if much <= 1.12 or not STYLE["colour"]:
        return colour
    node = nodes.add("HueSaturation")
    nodes.set(node.inputs["Color"], colour)
    node.inputs["Saturation"].default_value, node.inputs["Value"].default_value = max(.5, 1.24 / much), 1 / max(STYLE["gain"]) ** .5
    return node.outputs[0]


def _air(nodes, colour, mood):
    """What is far away takes the colour of the air."""
    far = nodes.math("MAXIMUM", nodes.math("SUBTRACT", nodes.add("CameraData").outputs["View Distance"], mood.start), 0)
    clear = nodes.math("EXPONENT", nodes.math("MULTIPLY", far, -mood.thick))
    return _calm(nodes, nodes.mix(clear, mood.air, colour))


def _attribute(nodes, name="tint"):
    return nodes.add("Attribute", attribute_name=name).outputs


def _times(nodes, a, b):
    return nodes.mix(1.0, a, b, "MULTIPLY")


def _shaded(nodes, colour, light, mood, soft=.06, shade=None):
    """The colour in shadow, in the sun and in the light of lamps. Lamps make two rings of light with clean edges."""
    sun, lamp = light
    lit = _step(nodes, sun, mood.lit, soft)
    out = nodes.mix(lit, _times(nodes, colour, shade or mood.shade), _times(nodes, colour, mood.sun))
    warm = _times(nodes, colour, mood.lamp)
    out = nodes.mix(nodes.math("MULTIPLY", _step(nodes, lamp, .10, .035), .52), out, warm)
    return nodes.mix(nodes.math("MULTIPLY", _step(nodes, lamp, .42, .07), .80), out, warm), lit


def _wind(nodes):
    """Slow gusts that travel over the field, and a quick tremble of every leaf. `clock` is set for every picture, `gale` says how strongly it blows."""
    clock, gale = nodes.value("clock"), nodes.value("gale", 1.0)
    place = nodes.add("SeparateXYZ", nodes.add("NewGeometry").outputs["Position"])
    run = nodes.math("ADD", nodes.math("MULTIPLY", place.outputs[0], -.55), nodes.math("MULTIPLY", place.outputs[1], .32))
    gust = nodes.math("SINE", nodes.math("ADD", nodes.math("MULTIPLY", clock, 2.1), run))
    small = nodes.math("SINE", nodes.math("ADD", nodes.math("MULTIPLY", clock, 5.3), nodes.math("ADD", nodes.math("MULTIPLY", run, 3.7), nodes.math("MULTIPLY", place.outputs[2], 2.9))))
    much = nodes.math("ADD", nodes.math("ADD", .55, nodes.math("MULTIPLY", gust, .62)), nodes.math("MULTIPLY", small, .24))
    far = nodes.math("MULTIPLY", nodes.math("MULTIPLY", much, _attribute(nodes, "sway")["Fac"]), gale)
    return nodes.add("CombineXYZ", far, nodes.math("MULTIPLY", nodes.math("MULTIPLY", small, .35), far), nodes.math("MULTIPLY", far, -.16)).outputs[0]


def blow(clock, gale=1.0):
    """The wind and the water of one picture, for all leaves and waves at once."""
    for material in bpy.data.materials:
        if material.name.startswith("set ") and "clock" in material.node_tree.nodes:
            material.node_tree.nodes["clock"].outputs[0].default_value = clock
            if "gale" in material.node_tree.nodes:
                material.node_tree.nodes["gale"].outputs[0].default_value = gale


def _corner(nodes, mood, distance=.7):
    """Darker where two things meet."""
    shut = nodes.add("AmbientOcclusion", samples=8, only_local=False)
    shut.inputs["Distance"].default_value = distance
    corner = nodes.add("MapRange", shut.outputs["AO"], .25, .85, mood.corners, 1, interpolation_type="SMOOTHSTEP").outputs[0]
    return nodes.add("CombineColor", corner, corner, nodes.math("POWER", corner, .8)).outputs[0]


def _shining(nodes, colour, paint):
    """What glows by itself keeps its colour, also at night and in the shadow."""
    return nodes.mix(nodes.math("MINIMUM", paint["Alpha"], 1), colour, paint["Color"])


def _new(out, name):
    material, nodes, end = look._material(f"set {name}")
    if STYLE.get("painted") and name not in ("beam", "patch"):
        mask = nodes.add("OutputAOV", aov_name=look.SET_MASK)
        mask.inputs["Value"].default_value = 1
    out[name] = material
    return material, nodes, end


def _matte(out, name, mood, grain=.07, shine=0.0, metal=False, shade=None):
    """Painted walls, wood, stone and cloth."""
    material, nodes, end = _new(out, name)
    paint = _attribute(nodes)
    patches = nodes.add("TexNoise", nodes.add("VectorMath", nodes.add("NewGeometry").outputs["Position"], (1, 1, 2.2), operation="MULTIPLY").outputs[0])
    patches.inputs["Scale"].default_value, patches.inputs["Detail"].default_value = .9, 4
    tone = nodes.mix(_step(nodes, patches.outputs[0], .54, .03), _times(nodes, paint["Color"], (1 - grain, 1 - grain, 1 - .6 * grain, 1)), paint["Color"])
    light = _light(nodes)
    colour, lit = _shaded(nodes, tone, light, mood, shade=shade)
    colour = _times(nodes, colour, _corner(nodes, mood))
    if shine:  # one clean band of light
        glance = nodes.add("VectorMath", nodes.add("NewGeometry").outputs["Normal"], (-.36, -.62, .70), operation="DOT_PRODUCT").outputs["Value"]
        seen = nodes.math("MAXIMUM", lit, _step(nodes, light[1], .10, .035))
        band = nodes.math("MULTIPLY", _step(nodes, glance, .90 if metal else .95, .02), nodes.math("MULTIPLY", seen, shine))
        edge = nodes.math("MULTIPLY", _step(nodes, nodes.add("LayerWeight", .35).outputs["Facing"], .72, .06), shine * .55)
        pale = nodes.mix(.55, mood.air, tuple(min(1.0, .35 + .75 * c) for c in mood.sun[:3]) + (1,))
        colour = nodes.mix(nodes.math("MAXIMUM", band, edge), colour, pale)
    look._finish(nodes, end, _air(nodes, _shining(nodes, colour, paint), mood), lit)
    return material


def shell(mood):
    """The rock of a cave. From behind it cannot be seen, so a camera may stand outside."""
    material = _matte({}, "shell", mood, .12)
    material.use_backface_culling = True
    return material


def sunbeams(mood):
    """Light on the floor below a window, and the pale beam above it. Both only add light to what is behind them."""
    made = []
    for name, much in (("patch", .34), ("beam", .055)):
        material, nodes, end = _new({}, name)
        colour = nodes.add("VectorMath", _attribute(nodes)["Color"], tuple(much * c for c in mood.sun[:3]), operation="MULTIPLY").outputs[0]
        nodes.set(end.inputs[0], nodes.add("AddShader", nodes.add("BsdfTransparent").outputs[0], nodes.add("Emission", colour).outputs[0]).outputs[0])
        material.surface_render_method = "BLENDED"
        made.append(material)
    return made


def paints(mood):
    """The materials of a place, by name."""
    out = {}
    _matte(out, "matte", mood)
    _matte(out, "gloss", mood, .05, .45)
    _matte(out, "metal", mood, .04, .80, True)
    _matte(out, "cloth", mood, .05, shade=tuple(.62 * c + .30 * s for c, s in zip(mood.shade[:3], mood.sun[:3])) + (1,))

    # Distant peaks have their own painted light and valley mist. Local
    # triangle normals would break a distant slope into vertical stripes.
    material, nodes, end = _new(out, "ridge")
    colour = _times(nodes, _attribute(nodes)["Color"], nodes.mix(.4, mood.shade, mood.sun))
    nodes.set(end.inputs[0], nodes.add("Emission", _air(nodes, colour, mood)).outputs[0])

    # The far side of a form, a little larger: a line in a dark tone of the form itself.
    material, nodes, end = _new(out, "line")
    dark = nodes.mix(.62, _times(nodes, _attribute(nodes)["Color"], (.30, .27, .36, 1)), STYLE["ink"])
    nodes.set(end.inputs[0], nodes.add("Emission", _air(nodes, dark, mood)).outputs[0])
    material.use_backface_culling = material.use_backface_culling_shadow = True

    # Leaves let light through: also in the shadow they are not grey. Both sides of a leaf look for the light as the plant tells them (`way`), or half of
    # them would be dark. The wind moves every point as far as its `sway` says.
    material, nodes, end = _new(out, "leaf")
    paint = _attribute(nodes)
    way = nodes.add("VectorTransform", _attribute(nodes, "way")["Vector"], vector_type="NORMAL", convert_from="OBJECT", convert_to="WORLD").outputs[0]
    deep = _step(nodes, nodes.add("SeparateXYZ", way).outputs[2], -.12, .22)
    shade = tuple(.60 * a + .40 * b * max(mood.shade[:3]) / .84 for a, b in zip(mood.shade[:3], (.66, .84, .66))) + (1,)
    colour, lit = _shaded(nodes, paint["Color"], _light(nodes, way), mood, .07, nodes.mix(deep, _times(nodes, shade, (.58, .64, .84, 1)), shade))
    look._finish(nodes, end, _air(nodes, _shining(nodes, colour, paint), mood), lit)
    nodes.set(end.inputs["Displacement"], _wind(nodes))
    material.displacement_method = "DISPLACEMENT"

    # Glass shows the sky, with two slanting bands of light.
    material, nodes, end = _new(out, "glass")
    paint = _attribute(nodes)
    seen = nodes.add("SeparateXYZ", nodes.add("NewGeometry").outputs["Position"])
    slant = nodes.math("FRACT", nodes.math("MULTIPLY", nodes.math("ADD", nodes.math("ADD", seen.outputs[0], seen.outputs[1]), nodes.math("MULTIPLY", seen.outputs[2], .8)), .55))
    bands = nodes.math("MAXIMUM", nodes.math("MULTIPLY", nodes.math("GREATER_THAN", slant, .18), nodes.math("LESS_THAN", slant, .34)),
                       nodes.math("MULTIPLY", nodes.math("GREATER_THAN", slant, .39), nodes.math("LESS_THAN", slant, .43)))
    base = nodes.mix(.45, _times(nodes, paint["Color"], mood.sun), nodes.mix(.4, mood.low, mood.top))
    colour = nodes.mix(nodes.math("MULTIPLY", bands, .26), base, nodes.mix(.6, mood.low, (1, 1, 1, 1)))
    nodes.set(end.inputs[0], nodes.add("Emission", _air(nodes, _shining(nodes, colour, paint), mood)).outputs[0])

    # Water takes the colour of the sky where one looks along it. Its ripples are short bright strokes that wander.
    material, nodes, end = _new(out, "water")
    paint, clock = _attribute(nodes), nodes.value("clock")
    place = nodes.add("NewGeometry").outputs["Position"]
    drift = nodes.add("CombineXYZ", nodes.math("MULTIPLY", clock, .11), nodes.math("MULTIPLY", clock, .16), nodes.math("MULTIPLY", clock, .10))
    spot = nodes.add("VectorMath", nodes.add("VectorMath", place, (.62, 1.75, 1), operation="MULTIPLY").outputs[0], drift.outputs[0], operation="ADD").outputs[0]
    waves = nodes.add("TexNoise", spot)
    waves.inputs["Scale"].default_value, waves.inputs["Detail"].default_value, waves.inputs["Distortion"].default_value = 1.15, 3, .9
    flat = nodes.math("POWER", nodes.math("SUBTRACT", 1, nodes.math("ABSOLUTE", nodes.add("SeparateXYZ", nodes.add("NewGeometry").outputs["Incoming"]).outputs[2])), 2.2)
    base = nodes.mix(nodes.math("MULTIPLY", flat, .52), _times(nodes, paint["Color"], mood.sun), nodes.mix(.30, mood.low, mood.top))
    base = nodes.mix(nodes.math("MULTIPLY", _step(nodes, waves.outputs[0], .47, .02), .22), base, _times(nodes, paint["Color"], mood.shade))
    ridge = nodes.math("ABSOLUTE", nodes.math("SUBTRACT", waves.outputs[0], .56))
    lit = _step(nodes, _light(nodes)[0], mood.lit, .06)
    base = nodes.mix(nodes.math("MULTIPLY", nodes.math("LESS_THAN", ridge, .0085), nodes.math("ADD", .25, nodes.math("MULTIPLY", lit, .6))), base, nodes.mix(.65, mood.low, mood.glow))
    nodes.set(end.inputs[0], nodes.add("Emission", _air(nodes, base, mood)).outputs[0])
    return out


# --- the ground ---

def ground(kind, colour, second, mood, snow=0.0, wet=False, slope=False):
    """The floor of a place. It is one large plane, and its slabs, boards and stones are only painted, in world coordinates."""
    out = {}
    material, nodes, end = _new(out, f"ground {kind}")
    place = nodes.add("NewGeometry").outputs["Position"]
    second = _four(second)
    colour = _four(colour)

    def noise(scale, detail=3, at=None, distort=0.0):
        node = nodes.add("TexNoise", at or place)
        node.inputs["Scale"].default_value, node.inputs["Detail"].default_value, node.inputs["Distortion"].default_value = scale, detail, distort
        return node.outputs[0]

    def cells(scale, at=None, feature="F1", metric="EUCLIDEAN"):
        node = nodes.add("TexVoronoi", feature=feature)
        nodes.set(node.inputs["Vector"], at or place)
        node.inputs["Scale"].default_value = scale
        return node

    def slabs(width, height, joint, one, two, offset=.5, turn=0.0, mortar=None):
        spot = nodes.add("Mapping", place)
        spot.inputs["Rotation"].default_value = (0, 0, turn)
        node = nodes.add("TexBrick", spot.outputs[0])
        node.offset = offset
        for label, value in (("Color1", one), ("Color2", two), ("Mortar", mortar or second), ("Scale", 1.0), ("Brick Width", width), ("Row Height", height), ("Mortar Size", joint), ("Mortar Smooth", 0.0), ("Bias", 0.0)):
            node.inputs[label].default_value = value
        return node.outputs["Color"], node.outputs["Fac"]
    light, dark = tint(colour, 1.10), tint(colour, .84)
    patches = _step(nodes, noise(.55, 4), .53, .04)
    if kind == "stone":
        paint, _ = slabs(1.15, .78, .012, light, dark)
        paint = nodes.mix(nodes.math("MULTIPLY", patches, .35), paint, tint(colour, .93))
    elif kind == "marble":
        paint, _ = slabs(1.3, 1.3, .007, light, tint(colour, .97), 0.0)
        vein = nodes.math("ABSOLUTE", nodes.math("SUBTRACT", noise(1.1, 6, distort=1.6), .5))
        paint = nodes.mix(nodes.math("MULTIPLY", nodes.math("LESS_THAN", vein, .012), .42), paint, second)
    elif kind == "tiles":
        paint, _ = slabs(.42, .42, .010, light, dark, 0.0, mortar=tint(second, .8))
        half = nodes.add("TexChecker", place, colour, second)
        half.inputs["Scale"].default_value = 1 / .42
        paint = nodes.mix(.62, paint, half.outputs[0])
    elif kind == "wood":
        paint, _ = slabs(2.6, .155, .0045, light, dark, .37, mortar=tint(colour, .42))
        grain = noise(3.0, 4, nodes.add("VectorMath", place, (.55, 14, 1), operation="MULTIPLY").outputs[0], .4)
        paint = nodes.mix(nodes.math("MULTIPLY", _step(nodes, grain, .58, .02), .30), paint, tint(colour, .70))
    elif kind == "concrete":
        paint, _ = slabs(3.0, 3.0, .008, colour, tint(colour, .95), 0.0, mortar=tint(colour, .55))
        paint = nodes.mix(nodes.math("MULTIPLY", _step(nodes, noise(.7, 5, distort=.8), .56, .03), .5), paint, second)
    elif kind == "metal":
        paint, _ = slabs(1.5, 1.0, .010, light, tint(colour, .92), 0.0, mortar=tint(colour, .40))
    elif kind == "carpet":
        paint = nodes.mix(.5, colour, light)
        x, y = (nodes.math("ABSOLUTE", nodes.math("SUBTRACT", nodes.math("FRACT", nodes.math("MULTIPLY", part, 1.25)), .5)) for part in nodes.add("SeparateXYZ", place).outputs[:2])
        much = nodes.math("ADD", x, y)
        ring = nodes.math("MULTIPLY", nodes.math("GREATER_THAN", much, .30), nodes.math("LESS_THAN", much, .37))
        paint = nodes.mix(nodes.math("MAXIMUM", ring, nodes.math("LESS_THAN", much, .10)), paint, second)
    elif kind in ("cobbles", "gravel"):
        node, rim = cells(4.2 if kind == "cobbles" else 15), cells(4.2 if kind == "cobbles" else 15, feature="DISTANCE_TO_EDGE")
        tone = nodes.add("SeparateColor", node.outputs["Color"]).outputs[0]
        paint = nodes.mix(tone, dark, light)
        paint = nodes.mix(nodes.math("LESS_THAN", rim.outputs["Distance"], .055 if kind == "cobbles" else .07), paint, tint(second, .78))
    elif kind == "asphalt":
        paint = nodes.mix(nodes.math("MULTIPLY", _step(nodes, noise(42, 2), .60, .05), .30), colour, light)
        paint = nodes.mix(nodes.math("MULTIPLY", patches, .5), paint, dark)
        crack = cells(.42, nodes.add("VectorMath", place, nodes.add("VectorMath", nodes.add("TexNoise", place).outputs[1], (.35, .35, 0), operation="MULTIPLY").outputs[0], operation="ADD").outputs[0], "DISTANCE_TO_EDGE")
        paint = nodes.mix(nodes.math("MULTIPLY", nodes.math("LESS_THAN", crack.outputs["Distance"], .0035), _step(nodes, noise(.3), .5, .05)), paint, tint(colour, .5))
    elif kind == "sand":
        lines = nodes.math("SINE", nodes.math("ADD", nodes.math("MULTIPLY", nodes.add("SeparateXYZ", place).outputs[1], 13), nodes.math("MULTIPLY", noise(.7, 3), 16)))
        paint = nodes.mix(nodes.math("MULTIPLY", nodes.math("GREATER_THAN", lines, .72), .45), nodes.mix(nodes.math("MULTIPLY", patches, .4), colour, second), dark)
    elif kind == "snow":
        paint = nodes.mix(nodes.math("MULTIPLY", patches, .55), colour, nodes.mix(.55, colour, mood.top))
        spark = cells(26)
        paint = nodes.mix(nodes.math("LESS_THAN", spark.outputs["Distance"], .045), paint, (1, 1, 1, 1))
    elif kind == "ice":
        crack = cells(.55, nodes.add("VectorMath", place, nodes.add("VectorMath", nodes.add("TexNoise", place).outputs[1], (.8, .8, 0), operation="MULTIPLY").outputs[0], operation="ADD").outputs[0], "DISTANCE_TO_EDGE")
        paint = nodes.mix(nodes.math("MULTIPLY", patches, .6), colour, second)
        paint = nodes.mix(nodes.math("LESS_THAN", crack.outputs["Distance"], .008), paint, (1, 1, 1, 1))
    elif kind == "leaves":
        node = cells(8.5, metric="MANHATTAN")
        tone = nodes.add("SeparateColor", node.outputs["Color"]).outputs[0]
        paint = nodes.mix(tone, tint(colour, .62), nodes.mix(tone, colour, second))
        paint = nodes.mix(nodes.math("GREATER_THAN", node.outputs["Distance"], .52), paint, tint(colour, .40))
    elif kind == "grass":
        paint = nodes.mix(_step(nodes, noise(.42, 4), .52, .05), tint(colour, .80), nodes.mix(.35, colour, second))
        paint = nodes.mix(nodes.math("MULTIPLY", _step(nodes, noise(5.5, 3), .60, .03), .5), paint, tint(colour, .62))
    else:  # earth
        paint = nodes.mix(_step(nodes, noise(.5, 5, distort=.5), .55, .04), colour, nodes.mix(.6, colour, second))
        paint = nodes.mix(nodes.math("MULTIPLY", _step(nodes, noise(6.5, 3), .63, .02), .5), paint, dark)
        stones = cells(3.4)
        chosen = nodes.math("GREATER_THAN", nodes.add("SeparateColor", stones.outputs["Color"]).outputs[1], .72)
        paint = nodes.mix(nodes.math("MULTIPLY", chosen, nodes.math("LESS_THAN", stones.outputs["Distance"], .15)), paint, tint(second, 1.06))
    if slope:  # where the land is steep, rock or earth comes through
        steep = nodes.math("SUBTRACT", 1, nodes.add("SeparateXYZ", nodes.add("NewGeometry").outputs["Normal"]).outputs[2])
        paint = nodes.mix(_step(nodes, steep, .30, .06), paint, nodes.mix(.5, second, (.22, .20, .19, 1)))
    if snow > .02 and kind != "snow":
        paint = nodes.mix(_step(nodes, noise(.8, 4), 1.0 - .85 * snow, .04), paint, (.90, .94, 1.0, 1))
    if STYLE.get("painted"):
        # Broad pools of cool shade broken by dry strokes. Use the surface,
        # never the camera, as the paper so the marks stay put during a pan.
        along = nodes.add("VectorMath", place, (.6, 3.5, 1), operation="MULTIPLY").outputs[0]
        pool = _step(nodes, noise(.21, 2, distort=.24), .48, .09)
        stroke = _step(nodes, noise(1.65, 2, along, .34), .55, .035)
        shade = nodes.mix(.54, (.62, .70, .84, 1), mood.shade)
        wash = nodes.mix(pool, shade, (1.12, 1.07, .98, 1))
        paint = _times(nodes, paint, wash)
        paint = nodes.mix(nodes.math("MULTIPLY", stroke, .17), paint, _times(nodes, light, mood.sun))
    light_ = _light(nodes)
    done, lit = _shaded(nodes, paint, light_, mood)
    done = _times(nodes, done, _corner(nodes, mood, .55))
    done = _air(nodes, done, mood)
    look._finish(nodes, end, done, lit)
    if wet or kind in ("marble", "ice"):  # puddles, or a polished floor
        ripple = nodes.add("TexNoise", nodes.add("VectorMath", place, (3, 16, 1), operation="MULTIPLY").outputs[0])
        ripple.inputs["Scale"].default_value = 1.8
        bump = nodes.add("Bump")
        for key, value in (("Strength", .26 if wet else .02), ("Distance", .009), ("Height", ripple.outputs[0])):
            nodes.set(bump.inputs[key], value)
        mirror = nodes.add("BsdfAnisotropic")
        nodes.set(mirror.inputs["Normal"], bump.outputs[0])
        mirror.inputs["Roughness"].default_value = .12 if wet else .06
        pools = _step(nodes, noise(.75, 3), .49, .015)
        share = nodes.math("ADD", .08, nodes.math("MULTIPLY", pools, .52)) if wet else .22
        nodes.set(end.inputs[0], nodes.add("MixShader", share, end.inputs[0].links[0].from_socket, mirror.outputs[0]).outputs[0])
    return material


# --- the sky ---

def _puffs(nodes, place, rough=1.0):
    """The density of a heap cloud: large shapes with round bumps at their edge."""
    big = nodes.add("TexNoise", place)
    big.inputs["Scale"].default_value, big.inputs["Detail"].default_value, big.inputs["Roughness"].default_value = 1.25, 2.0, .45
    total = big.outputs[0]
    for scale, much in ((4.4, .17), (10.5, .085), (23.0, .035)):
        bumps = nodes.add("TexVoronoi", feature="SMOOTH_F1")
        nodes.set(bumps.inputs["Vector"], place)
        bumps.inputs["Scale"].default_value, bumps.inputs["Smoothness"].default_value = scale, .35
        total = nodes.math("ADD", total, nodes.math("MULTIPLY", nodes.math("SUBTRACT", .42, bumps.outputs["Distance"]), much * rough))
    return total


DISC = {"sun": 2.1, "moon": 2.7}  # degrees from the middle of the disc to its edge


def move_disc(sky, mood, way=None, size=None):
    """Puts the sun or the moon somewhere else for one shot, as large as it is wanted there. Without a way it goes back to its place."""
    nodes = sky.data.materials[0].node_tree.nodes
    if "disc size" not in nodes:
        return
    edge = math.cos(math.radians(size or DISC[mood.disc]))
    nodes["disc way"].inputs[1].default_value = way if way is not None else mood.way
    nodes["disc size"].inputs[1].default_value, nodes["disc size"].inputs[2].default_value = edge - .00006 * (size or 1), edge + .00006 * (size or 1)


def sky(mood):
    """The dome around the place: from the horizon to the top, with the sun or the moon, stars and clouds. Everything depends only on the direction."""
    out = {}
    material, nodes, end = _new(out, "sky")
    way = nodes.add("VectorMath", nodes.add("NewGeometry").outputs["Position"], operation="NORMALIZE").outputs[0]
    parts = nodes.add("SeparateXYZ", way).outputs
    up = parts[2]
    f = nodes.add("MapRange", up, .0, .62, 0, 1, interpolation_type="SMOOTHSTEP").outputs[0]
    colour = nodes.mix(nodes.math("POWER", f, .72), mood.low, mood.top)
    if mood.deep:  # a pale band of far stars across the dark
        band = nodes.add("TexNoise", nodes.add("VectorMath", way, (1.2, 1.2, 3.4), operation="MULTIPLY").outputs[0])
        band.inputs["Scale"].default_value, band.inputs["Detail"].default_value = 1.6, 6
        colour = nodes.mix(nodes.add("MapRange", band.outputs[0], .50, .78, 0, .55, interpolation_type="SMOOTHSTEP").outputs[0], tint(mood.top, .55), nodes.mix(.5, mood.low, mood.glow))
    toward = nodes.math("MAXIMUM", nodes.add("VectorMath", way, mood.way, operation="DOT_PRODUCT", name="disc way").outputs["Value"], 0)
    if mood.disc != "none":
        halo = nodes.math("ADD", nodes.math("MULTIPLY", nodes.math("POWER", toward, 7), .30 if mood.disc == "sun" else .10), nodes.math("MULTIPLY", nodes.math("POWER", toward, 60), .45 if mood.disc == "sun" else .28))
        colour = nodes.mix(halo, colour, mood.glow)
    if mood.stars:
        node = nodes.add("TexVoronoi")
        nodes.set(node.inputs["Vector"], way)
        node.inputs["Scale"].default_value = 58
        chance = nodes.add("SeparateColor", node.outputs["Color"]).outputs
        size = nodes.math("MULTIPLY", nodes.math("GREATER_THAN", chance[0], .58), nodes.math("ADD", .030, nodes.math("MULTIPLY", nodes.math("POWER", chance[1], 5), .085)))
        star = nodes.math("MULTIPLY", nodes.math("LESS_THAN", node.outputs["Distance"], size), 1.0 if mood.deep else _step(nodes, up, .14, .10))
        colour = nodes.mix(star, colour, nodes.mix(chance[2], (.80, .88, 1, 1), (1, .95, .82, 1)))
    if mood.disc != "none":
        edge = math.cos(math.radians(DISC[mood.disc]))
        disc = _step(nodes, toward, edge, .00006)
        disc.node.name = "disc size"
        face = mood.glow if mood.disc == "sun" else (.96, .97, .93, 1)
        if mood.disc == "moon":
            spots = nodes.add("TexNoise", way)
            spots.inputs["Scale"].default_value, spots.inputs["Detail"].default_value = 34, 2
            face = nodes.mix(_step(nodes, spots.outputs[0], .54, .03), (.98, .98, .93, 1), (.80, .84, .90, 1))
        else:
            face = tuple(min(1, .55 + .5 * c) for c in mood.glow[:3]) + (1,)
        colour = nodes.mix(disc, colour, face)
    white = mood.cloud
    shade = tuple(.52 * a + .48 * b * .78 for a, b in zip(white[:3], mood.top[:3])) + (1,)
    if STYLE.get("painted") and mood.clouds != "none":
        # Long ribbons low on the dome carry the horizon colour up into the
        # cooler shade of the large clouds. Keep cover and storm skies heavy.
        shade = nodes.mix(.32, shade, _times(nodes, mood.top, mood.shade))
        if mood.clouds not in ("storm", "cover"):
            stretch = nodes.add("VectorMath", way, (2.2, 2.2, 16), operation="MULTIPLY").outputs[0]
            streak = nodes.add("TexNoise", stretch)
            streak.inputs["Scale"].default_value, streak.inputs["Detail"].default_value = 1.4, 3
            ridge = _step(nodes, streak.outputs[0], .555, .038)
            edge = _step(nodes, streak.outputs[0], .63, .018)
            bank = nodes.mix(edge, nodes.mix(.45, shade, mood.low), white)
            band = nodes.add("MapRange", up, .04, .48, .68, 0, interpolation_type="SMOOTHSTEP").outputs[0]
            colour = nodes.mix(nodes.math("MULTIPLY", ridge, band), colour, bank)
    side = nodes.add("VectorMath", tuple(v * .055 for v in (mood.way[0], mood.way[1], max(.35, mood.way[2]))), (0, 0, .0), operation="ADD").outputs[0]
    if mood.clouds == "heaps":
        # Towers that stand on the horizon, and some smaller ones above them.
        for squeeze, shift, lift, cut in ((1.25, 3.1, .78, .600), (1.0, 11.7, .30, .655)):
            size = 1.75 if lift > .5 else 2.6
            place = nodes.add("VectorMath", way, (size, size, size * squeeze), operation="MULTIPLY").outputs[0]
            place = nodes.add("VectorMath", place, (shift, shift * .7, 0), operation="ADD").outputs[0]
            dense = _puffs(nodes, place)
            above = _puffs(nodes, nodes.add("VectorMath", place, side, operation="ADD").outputs[0])
            level = nodes.math("SUBTRACT", dense, nodes.math("MULTIPLY", nodes.math("MAXIMUM", nodes.math("SUBTRACT", up, .02), 0), lift * .62))
            level = nodes.math("ADD", level, .085 if lift > .5 else -.01)
            if STYLE.get("painted"):
                level = nodes.math("ADD", level, .055 if lift > .5 else .085)
            mask = nodes.math("MULTIPLY", _step(nodes, level, cut, .010), _step(nodes, up, .005 if lift > .5 else .22, .02))
            bright = _step(nodes, nodes.math("SUBTRACT", dense, above), -.012, .028)
            inside = _step(nodes, level, cut + .10, .10)
            tone = nodes.mix(bright, nodes.mix(nodes.math("MULTIPLY", inside, .35), shade, white), white)
            if STYLE.get("painted"):
                rim = nodes.math("SUBTRACT", 1, _step(nodes, level, cut + .025, .018))
                tone = nodes.mix(nodes.math("MULTIPLY", rim, bright), tone, nodes.mix(.28, white, mood.glow))
            tone = nodes.mix(nodes.math("MULTIPLY", nodes.add("MapRange", up, .0, .16, .72, 0).outputs[0], 1), tone, mood.low)
            colour = nodes.mix(mask, colour, tone)
    elif mood.clouds in ("banks", "storm", "cover"):
        flat, soft = {"banks": (5.2, .022), "storm": (3.0, .060), "cover": (3.6, .10)}[mood.clouds]
        place = nodes.add("VectorMath", way, (1.7, 1.7, 1.7 * flat), operation="MULTIPLY").outputs[0]
        fine = nodes.add("TexNoise", place)
        fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value, fine.inputs["Distortion"].default_value = 1.35, 6, .35 if mood.clouds != "storm" else .55
        lower = nodes.add("TexNoise", nodes.add("VectorMath", place, (mood.way[0] * .08, mood.way[1] * .08, -.10 if mood.clouds == "banks" else .12), operation="ADD").outputs[0])
        lower.inputs["Scale"].default_value, lower.inputs["Detail"].default_value, lower.inputs["Distortion"].default_value = 1.35, 6, .35 if mood.clouds != "storm" else .55
        cut = {"banks": .52, "storm": .44, "cover": .36}[mood.clouds]
        mask = nodes.math("MULTIPLY", _step(nodes, fine.outputs[0], cut, soft), _step(nodes, up, .02, .03))
        bright = _step(nodes, nodes.math("SUBTRACT", fine.outputs[0], lower.outputs[0]), .012, .030 if mood.clouds == "banks" else .075)
        dim = shade if mood.clouds == "banks" else tuple(.62 * c for c in white[:3]) + (1,)
        tone = nodes.mix(bright, dim, nodes.mix(.35, white, mood.glow) if mood.clouds == "banks" else white)
        tone = nodes.mix(nodes.math("MULTIPLY", nodes.math("POWER", toward, 5), .5 if mood.disc != "none" else 0), tone, mood.glow)
        colour = nodes.mix(nodes.math("MULTIPLY", mask, .94), colour, tone)
    if mood.clouds in ("wisps", "heaps"):
        place = nodes.add("VectorMath", way, (1.4, 3.4, 8.5), operation="MULTIPLY").outputs[0]
        fine = nodes.add("TexNoise", place)
        fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value, fine.inputs["Distortion"].default_value = 1.5, 7, 1.1
        mask = nodes.math("MULTIPLY", nodes.add("MapRange", fine.outputs[0], .54, .76, 0, .75 if mood.clouds == "wisps" else .32, interpolation_type="SMOOTHSTEP").outputs[0], _step(nodes, up, .20, .12))
        colour = nodes.mix(mask, colour, white)
    nodes.set(end.inputs[0], nodes.add("Emission", _calm(nodes, colour)).outputs[0])
    return material
