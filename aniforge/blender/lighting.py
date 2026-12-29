"""The light on the actors. It belongs to their place: the colour of its sun and of its shadow, the glow of its lamps, and a bright line
along the side from which the strongest light comes.

Every paint of an actor ends in `on_actors`. Its numbers are set once for a shot, and the lamps for every picture, so no shader is built twice.
A project without a place in words has none of this and keeps its pictures.
"""

import bpy
import numpy as np

import look
from look import STYLE

PAINT, SKIN, DRAWING, HAIR = "AniForge Light", "AniForge Light on skin", "AniForge Light on drawings", "AniForge Light on hair"
KEYED = ("AniForge Toon", "AniForge Toon skin", "AniForge Detailed", "AniForge Detailed skin", "AniForge Detailed hair")  # these know from where the light comes
LAMPS = 2
WHITE = (1.0, 1.0, 1.0)
# Blender reads every node of every paint again for each picture. So the rig has as few as possible, and a number that changes is set right where it is
# used: {name: [(node, its input)]}.
WHERE = {
    "key": [("tone", 7), ("skin tone", 7)], "shade": [("tone", 6)], "skin shade": [("skin tone", 6)], "feet": [("ground tone", 6)], "drawn": [("drawn", 7)], "rim": [("rim colour", 7)], "rim from": [("rim edge", 1)], "rim to": [("rim edge", 2)],
    "rim way": [("rim side", 1)], "rim low": [("rim soft", 1)], "rim high": [("rim soft", 2)], "rim much": [("rim much", 1)], "own key": [("own key", 0)], "key way": [("key way", 1)], "sun way": [("sun way", 1)],
    "own key on faces": [("own key on faces", 0)],
    **{f"lamp {n}": [(f"lamp {n}", 0)] for n in range(LAMPS)}, **{f"reach {n}": [(f"near {n}", 1)] for n in range(LAMPS)}, **{f"lamp colour {n}": [(f"shine {n}", 0)] for n in range(LAMPS)},
}


def calm(colour, much):
    """A colour with less of its own tone, and as bright as before."""
    return tuple(v * (1 - much) + max(colour[:3]) * much for v in colour[:3])


def level(colour, top):
    """A colour with its largest part at this value."""
    big = max(1e-3, *colour[:3])
    return tuple(c * top / big for c in colour[:3])


def _step(nodes, value, low, high, name=""):
    return nodes.add("MapRange", value, low, high, 0, 1, interpolation_type="SMOOTHSTEP", **({"name": name} if name else {})).outputs[0]


def _dot(nodes, a, b, name=""):
    return nodes.add("VectorMath", a, b, operation="DOT_PRODUCT", **({"name": name} if name else {})).outputs["Value"]


def _mix(nodes, factor, a, b, name="", blend="MIX"):
    out = nodes.mix(factor, a, b, blend)
    if name:
        out.node.name = name
    return out


def _times(nodes, a, b, name=""):
    return _mix(nodes, 1.0, a, b, name, "MULTIPLY")


def _rig(name):
    """The node group that paints share. DRAWING: what is drawn on a face is flat, so it takes the colour of the light and nothing else.
    SKIN: like all other paint, but its shade is warmer. HAIR: the bright line runs along the whole head of hair, and not along each lock, whose own edge is thinner than a pixel."""
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    tree = bpy.data.node_groups.new(name, "ShaderNodeTree")
    for label, kind in (("Colour", "NodeSocketColor"), ("Base", "NodeSocketColor"), ("Lit", "NodeSocketFloat"), ("Form", "NodeSocketVector")):
        tree.interface.new_socket(label, in_out="INPUT", socket_type=kind)
    tree.interface.new_socket("Colour", in_out="OUTPUT", socket_type="NodeSocketColor")
    nodes = look.Nodes(tree)
    start, end = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    colour, base, lit = (start.outputs[n] for n in range(3))
    if name == DRAWING:
        done = _times(nodes, colour, (1, 1, 1, 1), "drawn")
    else:
        shape = nodes.add("NewGeometry")
        at, normal = shape.outputs["Position"], shape.outputs["Normal"]
        done = _times(nodes, colour, _mix(nodes, lit, (1, 1, 1, 1), (1, 1, 1, 1), "skin tone" if name == SKIN else "tone"))
        high = _step(nodes, nodes.add("SeparateXYZ", at).outputs[2], 0.0, 1.15)
        done = _times(nodes, done, _mix(nodes, high, (1, 1, 1, 1), (1, 1, 1, 1), "ground tone"))  # a body is a little darker near the ground
        for n in range(LAMPS if STYLE.get("lamps") else 0):
            way = nodes.add("VectorMath", (0, 0, -50), at, operation="SUBTRACT", name=f"lamp {n}").outputs[0]
            faces = _step(nodes, _dot(nodes, normal, nodes.add("VectorMath", way, operation="NORMALIZE").outputs[0]), -.10, .60)
            near = _step(nodes, nodes.add("VectorMath", way, operation="LENGTH").outputs["Value"], 1.0, .15, f"near {n}")
            ring = _step(nodes, nodes.math("MULTIPLY", faces, near), .16, .30)
            shine = nodes.add("VectorMath", (0, 0, 0), operation="SCALE", name=f"shine {n}")
            nodes.set(shine.inputs["Scale"], ring)
            done = nodes.add("VectorMath", base, shine.outputs[0], done, operation="MULTIPLY_ADD").outputs[0]
        facing = nodes.add("LayerWeight", .5).outputs["Facing"] if name != HAIR else None
        fine = name == HAIR and STYLE.get("felt")  # a film that is about faces. On dark hair a broad white band is a streak of white hair
        if name == HAIR:
            normal = start.outputs[3]
            facing = nodes.math("SUBTRACT", .92 if fine else 1.0, _dot(nodes, normal, shape.outputs["Incoming"]))
        edge = _step(nodes, facing, .73, .81, "rim edge")
        side = _step(nodes, _dot(nodes, normal, (0, 0, 1), "rim side"), .10, .34, "rim soft")
        # Nothing shines from below. A lock of dark hair that hangs beside a face is all edge, and in white it would be a scratch across the picture.
        low = (.10, .46) if fine else (-.34, .04)
        side = nodes.math("MULTIPLY", side, _step(nodes, nodes.add("SeparateXYZ", normal).outputs[2], *low))
        much = nodes.add("Math", nodes.math("MULTIPLY", edge, side), 0.0, operation="MULTIPLY", name="rim much").outputs[0]
        done = nodes.mix(much, done, _mix(nodes, .55 if fine else .82, base, (1, 1, 1, 1), "rim colour"))
    strong = STYLE["colour"] * max(STYLE["gain"]) ** .5
    if STYLE["colour"] and strong > 1.12:  # a style that makes all colours stronger would turn every skin orange
        soft = nodes.add("HueSaturation")
        nodes.set(soft.inputs["Color"], done)
        soft.inputs["Saturation"].default_value, soft.inputs["Value"].default_value = max(.60, 1.24 / strong), 1 / max(STYLE["gain"]) ** .25
        done = soft.outputs[0]
    nodes.set(end.inputs[0], done)
    return tree


def on_actors(nodes, colour, base, lit, form=None, skin=False):
    """The colour of an actor in the light of the place. base: the paint without any light, or None for a drawing on the face.
    form: the way out of a whole head of hair, instead of that of one lock."""
    node = nodes.add("Group", node_tree=_rig(DRAWING if base is None else SKIN if skin else PAINT if form is None else HAIR))
    nodes.set(node.inputs[0], colour)
    if base is not None:
        nodes.set(node.inputs[1], base)
        nodes.set(node.inputs[2], lit)
        nodes.set(node.inputs[3], form)
    return node.outputs[0]


def way_of_hair(nodes):
    """`form` for `on_actors`. It is stored on the points for a head that looks straight ahead."""
    return nodes.add("VectorRotate", nodes.add("Attribute", attribute_name="form").outputs["Vector"], rotation_type="EULER_XYZ", name="head turn").outputs[0]


def turn_hair(paint, head):
    """Call it for every picture. head: how the head is turned in the world."""
    node = paint.node_tree.nodes.get("head turn")
    if node:
        turn, socket = head.to_euler(), node.inputs["Rotation"]
        if max(abs(a - b) for a, b in zip(turn, socket.default_value)) > .01:
            socket.default_value = turn


def key(nodes, light, normal):
    """How much light falls on a spot: from the sun of the place, or from where this shot wants it."""
    if not STYLE.get("keyed"):
        return light
    own = nodes.math("MAXIMUM", _dot(nodes, normal, (0, 0, 1), "key way"), 0.0)
    return nodes.add("Mix", 0.0, None, light, own, data_type="FLOAT", name="own key").outputs[0]


def on_a_face(nodes, lit):
    """The light on a face has a drawn edge along the cheek. Only light from below has no such drawing, and follows the form."""
    if not STYLE.get("keyed"):
        return lit
    own = _step(nodes, _dot(nodes, nodes.add("NewGeometry").outputs["Normal"], (0, 0, 1), "key way"), .56, .64)
    return nodes.add("Mix", 0.0, None, lit, own, data_type="FLOAT", name="own key on faces").outputs[0]


def deeper(nodes, colour, lit, normal):
    """A second, darker tone where a form is turned right away from the light. So a body is round also inside its shadow."""
    core = _step(nodes, _dot(nodes, normal, (0, 0, 1), "sun way"), -.54, -.62)
    return nodes.mix(nodes.math("MULTIPLY", core, nodes.math("SUBTRACT", 1.0, lit)), colour, _times(nodes, colour, (.76, .75, .87, 1)))


def warm_edge(nodes, colour, base, value, edge, much):
    """Skin glows a little where light turns into shadow. value: how much light there is, edge: where the shadow begins."""
    band = _step(nodes, nodes.math("ABSOLUTE", nodes.math("SUBTRACT", value, edge)), .075, .012)
    return nodes.mix(nodes.math("MULTIPLY", band, much), colour, _times(nodes, base, (1.0, .50, .38, 1)))


# What a word for the light of a shot changes. key and shade: how bright the lit and the dark side are, compared with the light of the place.
# from: where the light comes from, as (to the right of the camera, up, toward the scene), or None for the sun of the place.
WORDS = {
    "natural": {},
    "backlight": {"key": .86, "shade": .80, "rim": 1.9, "wide": .10, "round": 1.0, "from": (.35, .75, .55)},
    "side": {"key": 1.04, "shade": .50, "rim": .7, "from": (-.92, .25, .20)},  # for a face: from its far side, whatever way it looks
    "from_below": {"key": 1.04, "shade": .50, "rim": .6, "from": (.10, -.80, -.60)},
    "front": {"key": 1.05, "shade": 1.0, "rim": .4, "from": (.18, .35, -.92)},
    "silhouette": {"key": .035, "shade": .028, "rim": 1.6, "wide": .02, "round": .9, "lamps": 0},
}


class Light:
    """The numbers of the light in one shot."""

    def __init__(self, key=WHITE, shade=WHITE, feet=(.88, .86, .93), rim=WHITE, much=.4, lamp=WHITE):
        """much: how strong the bright line along the edge is. lamp: the colour of the lamps."""
        self.key, self.shade, self.feet, self.rim, self.much, self.lamp = key, shade, feet, rim, much, lamp


def set_values(values, faces=()):
    """values: {name: number, colour or vector}. All paints of all actors change at once. faces: paints that are not made of these groups.
    Nothing is set that is the same already, because Blender works through every paint again after a change."""
    for tree in [bpy.data.node_groups[name] for name in (PAINT, SKIN, DRAWING, HAIR, *KEYED) if name in bpy.data.node_groups] + [face.node_tree for face in faces]:
        for name, value in values.items():
            for node_name, number in WHERE.get(name, ()):
                node = tree.nodes.get(node_name)
                if node is None:
                    continue
                socket = node.inputs[number]
                if isinstance(socket.default_value, float):
                    if abs(socket.default_value - float(value)) > 1e-4:
                        socket.default_value = float(value)
                else:
                    new = [float(v) for v in value[:3]]
                    if max(abs(a - b) for a, b in zip(socket.default_value, new)) > 1e-4:
                        socket.default_value = (*new, 1) if len(socket.default_value) == 4 else new


def _on_skin(shade):
    """The shade of a place on skin: blood shines through it, so a blue evening does not make a face blue."""
    red, green, blue = shade[:3]
    cold = max(0.0, blue - red)
    return red + .20 * cold, green + .15 * cold, blue - .22 * cold


def lamp_values(lamps, colour, word="natural"):
    """lamps: [(place, reach in metres, colour or None)], the nearest first."""
    out = {}
    for n in range(LAMPS):
        at, reach, own = lamps[n] if n < len(lamps) and WORDS[word].get("lamps", 1) else ((0, 0, -50), 1.0, (0, 0, 0))
        out |= {f"lamp {n}": tuple(round(v / .08) * .08 for v in at), f"reach {n}": 2.6 * reach, f"lamp colour {n}": own if own is not None else colour}
    return out


def shot_values(light, word, camera, fov, source, face=None, sun=(0, 0, 1)):
    """The numbers for one shot. camera: (right, up, ahead) in the world, and its field of view. source: (way to the strongest light behind the actors, how much it counts).
    face: the way in which the one in the picture looks. sun: the way to the sun of the place."""
    change = WORDS[word]
    narrow = .73 + .10 * max(0.0, min(1.0, (fov - 45) / 45)) - change.get("wide", 0.0)  # a very wide lens sees whole sides of a body from their edge
    right, up, ahead = (np.asarray(v, float) for v in camera)
    way, count = source
    aside = float(np.dot(way, right))
    round_ = max(0.0, .9 - 2.4 * abs(aside)) if float(np.dot(way, ahead)) > .3 else 0.0  # right behind somebody it shines round both sides
    rim_way = right * (1 if aside >= 0 else -1) * .84 + up * .42 + ahead * .30
    out = {"key": tuple(c * change.get("key", 1) for c in light.key), "shade": tuple(c * change.get("shade", 1) for c in light.shade), "feet": light.feet, "rim": light.rim,
           "rim way": rim_way, "rim low": .10 - max(round_, change.get("round", 0.0)), "rim high": .34 - max(round_, change.get("round", 0.0)), "rim much": min(1.0, light.much * count * change.get("rim", 1)),
           "rim from": narrow, "rim to": narrow + .08, "own key": 0.0, "own key on faces": float(word == "from_below"), "sun way": sun}
    if change.get("from"):
        a, b, c = change["from"]
        side = 1 if aside >= 0 else -1  # from the side on which the place has its light
        way_ = right * a * side + up * b + ahead * c
        if word == "side" and face is not None and abs(float(face[2])) < .8:
            across = np.array((-face[1], face[0], 0.0))
            way_ = across * (1 if float(across @ ahead) + .15 * side * float(across @ right) > 0 else -1) + (0, 0, .28)
        way_ = way_ / np.linalg.norm(way_)
        out |= {"own key": 1.0, "key way": way_, "sun way": way_}
    out["skin shade"] = _on_skin(out["shade"])
    out["drawn"] = tuple(.62 * a + .38 * b for a, b in zip(out["key"], out["shade"]))
    return out
