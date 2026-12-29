"""The disk image: the app beside the Applications folder, on a picture that says what to do.

The Finder keeps the look of a window in a hidden file, .DS_Store. It is written here byte by byte, so nobody has to
arrange the window by hand, and the Finder does not have to be controlled by a script.
"""

import ctypes
import plistlib
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

SIZE, SEEN = (660, 520), 484  # of the picture, in points. All words are in its upper 428, because some people's Finder has one or two bars at the lower edge
ICON, APP, APPLICATIONS = 112, (180, 262), (480, 262)  # the size of an icon and the middle of both


def hdiutil(*arguments):
    subprocess.run(["hdiutil", *map(str, arguments), "-quiet"], check=True)


def remembered(file):
    """How macOS remembers a file, as (alias, bookmark). With them the Finder finds the picture on any Mac."""
    def ask(library, name, result, *arguments):
        function = getattr(ctypes.CDLL(f"/System/Library/Frameworks/{library}.framework/{library}"), name)
        function.restype, function.argtypes = result, [type(argument) for argument in arguments]
        return function(*arguments)

    pointer, number, path = ctypes.c_void_p, ctypes.c_long, str(file).encode()
    handle = pointer()
    ask("CoreServices", "FSNewAliasFromPath", number, pointer(), ctypes.c_char_p(path), ctypes.c_uint32(), ctypes.pointer(handle), ctypes.pointer(ctypes.c_ubyte()))
    alias = ctypes.string_at(ctypes.cast(handle, ctypes.POINTER(pointer))[0], ask("CoreServices", "GetAliasSize", number, handle))
    url = pointer(ask("CoreFoundation", "CFURLCreateFromFileSystemRepresentation", pointer, pointer(), ctypes.c_char_p(path), number(len(path)), ctypes.c_bool()))
    data = pointer(ask("CoreFoundation", "CFURLCreateBookmarkData", pointer, pointer(), url, ctypes.c_ulong(), pointer(), pointer(), pointer()))
    return alias, ctypes.string_at(ask("CoreFoundation", "CFDataGetBytePtr", pointer, data), ask("CoreFoundation", "CFDataGetLength", number, data))


def ds_store(records):
    """[(name of a file, what it says, kind, value)] as the contents of a .DS_Store with a single page."""
    page = b""
    for name, code, kind, value in sorted(records, key=lambda record: (record[0].lower(), record[1])):
        value = struct.pack(">I", len(value)) + value if kind == b"blob" else value
        page += struct.pack(">I", len(name)) + name.encode("utf-16-be") + code + kind + value
    page = struct.pack(">II", 0, len(records)) + page
    if len(page) > 4096:
        raise ValueError("The window needs more than one page.")

    # Every block lies at a multiple of its size: the list of blocks, the start of the tree, and the tree's only page.
    blocks, high = {0: (2048, 11), 1: (32, 5), 2: (4096, 12)}, 2 ** 31
    addresses = [offset | power for offset, power in blocks.values()]
    free, at = [[] for _ in range(32)], 32  # the file begins with 32 bytes that belong to no block
    for offset, power in sorted(blocks.values()) + [(high, 0)]:  # what lies between them is free, in pieces that lie at multiples of their size too
        while at < offset:
            piece = min(at & -at, 1 << ((offset - at).bit_length() - 1))
            free[piece.bit_length() - 1].append(at)
            at += piece
        at = offset + (1 << power)
    root = struct.pack(">II", len(addresses), 0) + struct.pack(">256I", *addresses, *[0] * (256 - len(addresses)))
    root += struct.pack(">I", 1) + b"\x04DSDB" + struct.pack(">I", 1)
    root += b"".join(struct.pack(f">I{len(offsets)}I", len(offsets), *offsets) for offsets in free)

    out = bytearray(4 + 8192)
    out[:36] = struct.pack(">I4sIII16s", 1, b"Bud1", 2048, len(root), 2048, bytes.fromhex("0000100c000000870000200b00000000"))
    for (offset, _), data in zip(blocks.values(), (root, struct.pack(">5I", 2, 0, len(records), 1, 4096), page)):
        out[4 + offset:4 + offset + len(data)] = data
    return bytes(out)


def window(picture, app):
    """The records of the window. The picture and the two icons keep their places."""
    alias, known = remembered(picture)
    look = {"viewOptionsVersion": 1, "backgroundType": 2, "backgroundImageAlias": alias, "backgroundColorRed": 1.0, "backgroundColorGreen": 1.0, "backgroundColorBlue": 1.0,
            "gridOffsetX": 0.0, "gridOffsetY": 0.0, "gridSpacing": 100.0, "arrangeBy": "none", "showIconPreview": False, "showItemInfo": False, "labelOnBottom": True,
            "textSize": 13.0, "iconSize": float(ICON), "scrollPositionX": 0.0, "scrollPositionY": 0.0}
    frame = {"ShowStatusBar": False, "ShowToolbar": False, "ShowTabView": False, "ShowPathbar": False, "ShowSidebar": False, "ContainerShowSidebar": False,
             "PreviewPaneVisibility": False, "SidebarWidth": 0, "WindowBounds": f"{{{{240, 160}}, {{{SIZE[0]}, {SEEN + 28}}}}}"}

    def binary(data):
        return plistlib.dumps(data, fmt=plistlib.FMT_BINARY)

    def place(at):
        return struct.pack(">II", *at) + b"\xff" * 6 + b"\0\0"
    return [(".", b"bwsp", b"blob", binary(frame)), (".", b"icvp", b"blob", binary(look)), (".", b"pBBk", b"blob", known), (".", b"vSrn", b"long", struct.pack(">I", 1)), (".", b"vstl", b"type", b"icnv"),
            (app, b"Iloc", b"blob", place(APP)), ("Applications", b"Iloc", b"blob", place(APPLICATIONS))]


def disk_image(app, target, picture):
    """`picture` has twice the size of the window, for sharp screens."""
    target.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        temporary = Path(temporary)
        draft, volume = temporary / "draft.dmg", Path("/Volumes") / app.stem
        if volume.exists():
            raise OSError(f"Eject the disk {volume.name} first.")
        megabytes = sum(file.stat().st_size for file in app.rglob("*") if not file.is_symlink()) // 1_000_000 + 60
        hdiutil("create", draft, "-size", f"{megabytes}m", "-fs", "HFS+", "-volname", app.stem)
        hdiutil("attach", draft, "-nobrowse", "-noautoopen", "-mountpoint", volume)
        try:
            shutil.copytree(app, volume / app.name, symlinks=True)
            (volume / "Applications").symlink_to("/Applications")
            (volume / ".background").mkdir()
            inside = volume / ".background" / "window.tiff"
            half = temporary / "half.png"
            subprocess.run(["sips", "-z", str(SIZE[1]), str(SIZE[0]), str(picture), "--out", str(half)], check=True, capture_output=True)
            subprocess.run(["tiffutil", "-cathidpicheck", str(half), str(picture), "-out", str(inside)], check=True, capture_output=True)
            (volume / ".DS_Store").write_bytes(ds_store(window(inside, app.name)))
        finally:
            hdiutil("detach", volume)
        hdiutil("convert", draft, "-format", "ULMO", "-o", target)
    return target
