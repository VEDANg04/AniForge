"""Blender 4.5 beside 5.3. Macs with an Intel processor stop at 4.5 LTS. Everything that has another name or another place there is in this file."""

import bpy
import gpu

OLD = bpy.app.version < (5, 0, 0)
TOO_OLD = bpy.app.version < (4, 5, 0) and (f"This is Blender {bpy.app.version_string}, and AniForge needs 5.3. Install Blender 5.3 from blender.org, "
                                          "or 4.5 LTS on a Mac with an Intel processor. Then choose it in Settings.")


def use_eevee(scene):
    scene.render.engine = "BLENDER_EEVEE_NEXT" if OLD else "BLENDER_EEVEE"


def save_as_video(scene):
    if not OLD:  # 5.0 asks first whether a picture or a video is saved
        scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"


def graphics():
    """The name of the graphics card, or of the driver that takes its place."""
    if hasattr(gpu, "init"):  # newer versions start it only when somebody asks for it. An older one has drawn already
        gpu.init()
    return gpu.platform.renderer_get()


def finish(scene):
    """The tree that works on the finished picture, or None. A film without one shows its pictures as they were drawn."""
    return (scene.node_tree if scene.use_nodes else None) if OLD else scene.compositing_node_group


def new_finish(scene):
    """An empty tree for the finished picture, and the socket that takes the result."""
    if OLD:
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        return tree, tree.nodes.new("CompositorNodeComposite").inputs[0]
    tree = scene.compositing_node_group = bpy.data.node_groups.new("style", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    return tree, tree.nodes.new("NodeGroupOutput").inputs[0]


def choose(node, name, field):
    """The kind of a glare or of a filter: a socket in 5.0, before that a field."""
    if OLD:
        setattr(node, field, name.upper())
    else:
        node.inputs["Type"].default_value = name


def new_ink(name):
    """Drawn lines and shapes (Grease Pencil)."""
    return (bpy.data.grease_pencils_v3 if OLD else bpy.data.grease_pencils).new(name)


def ink_kind(paint, fill):
    """Since 5.3 every stroke says itself whether it is a line or a filled shape. Before that its material did."""
    if bpy.app.version < (5, 3, 0):
        paint.show_stroke, paint.show_fill = not fill, fill
