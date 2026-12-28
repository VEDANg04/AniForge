"""Private character workshop. The only external inputs are the agreed brief and pixel previews."""
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from PySide6.QtCore import QBuffer, QIODevice, QRect, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

from ..config import write_json
from ..sarvam import construction, designer
from ..shared.formats import check_generated


def image_png(image):
    if image.isNull():
        raise ValueError("Cannot read the picture.")
    if max(image.width(), image.height()) > 768:
        image = image.scaled(768, 768, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    # Copy only the pixels, dropping embedded paths, comments and other metadata.
    if image.hasAlphaChannel():
        opaque = QImage(image.size(), QImage.Format.Format_RGB32)
        opaque.fill(0xffffffff)
        painter = QPainter(opaque)
        painter.drawImage(0, 0, image)
        painter.end()
        image = opaque
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    pixels = QImage(image.constBits(), image.width(), image.height(), image.bytesPerLine(), image.format())
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not pixels.save(buffer, "PNG"):
        raise ValueError("Cannot prepare the picture for review.")
    return bytes(buffer.data())


def reference_png(path):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if (bytes(reader.format()).lower() not in (b"png", b"jpeg", b"webp") or not size.isValid()
            or size.width() * size.height() > 32_000_000):
        raise ValueError("Choose a PNG, JPEG or WebP reference up to 32 megapixels.")
    return image_png(reader.read())


def contact_sheet(folder, reference=None):
    sheet = QImage(768, 768, QImage.Format.Format_RGB32)
    sheet.fill(0xffedf0f6)
    painter = QPainter(sheet)
    try:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        names = ["angle", "front", "side", "back"]
        if (folder / "pose1.png").exists():
            names += ["pose1", "pose2", "pose3", "pose4"]
        if reference:
            names.insert(0, "reference")
        cols = 3 if len(names) > 4 else 2
        cell = 768 // cols
        for i, name in enumerate(names):
            image = QImage.fromData(reference) if name == "reference" else QImage(str(folder / f"{name}.png"))
            if image.isNull():
                raise ValueError("Blender did not return all requested views.")
            size = image.size().scaled(cell-4, cell-4, Qt.AspectRatioMode.KeepAspectRatio)
            target = QRect(0, 0, size.width(), size.height())
            target.moveCenter(QRect((i % cols)*cell, (i // cols)*cell, cell, cell).center())
            painter.drawImage(target, image)
    finally:
        painter.end()
    return image_png(sheet)


def render_source(blender, folder, source, style, *, motion=False):
    """Four views and the rig of one character, in a folder that is thrown away."""
    errors = check_generated(source)
    if errors:
        raise ValueError(errors[0])
    order = folder / "order.json"
    write_json(order, {"id": "actor", "name": "Actor", "style": style, "source": source, "motion_test": motion})
    blender.run("--build", order, folder)


@dataclass
class Version:
    source: dict
    sheet: bytes
    portrait: bytes
    description: str
    review: dict | None = None
    missing: list = field(default_factory=list)  # wishes that no part can show
    name: str = ""
    variation: int | None = None


class Workshop:
    def __init__(self, blender):
        self.blender = blender
        self.cancelled = Event()

    def stop(self):
        self.cancelled.set()
        self.blender.stop()

    def check(self):
        if self.cancelled.is_set():
            raise RuntimeError("Character creation stopped. The original project is unchanged.")

    def run(self, api, prompt, reference, style, corrections, report, free=False, *,
            local_name=None, share_picture=False, redesign=False, variation=None):
        """Design, build, look, correct. `free` lets the model invent every shape itself, for things that have no body plan."""
        if (type(corrections) is not int or not 0 <= corrections <= 2 or type(redesign) is not bool
                or type(share_picture) is not bool or not (prompt.strip() or reference)):
            raise ValueError("Give a brief or reference and choose up to two corrections.")
        self.check()
        if local_name:
            if reference:
                raise ValueError("Local construction takes text only. Use Fit portrait locally for a photo.")
            from . import casting, direction
            if variation is None:
                variation = casting.fresh_seed()
            actor = direction.actor(local_name, prompt.lower(), "en-IN", 0, variation=variation, style=style)
            source = actor["source"]
            if "contour" in actor:
                source["contour"] = actor["contour"]
            report("Blender is checking four views and an action locally")
            with TemporaryDirectory() as temp:
                folder = Path(temp)
                render_source(self.blender, folder, source, style, motion=True)
                self.check()
                return [Version(source, contact_sheet(folder), (folder / "angle.png").read_bytes(), prompt,
                                variation=variation)], None
        from .casting import fresh_seed
        seed = fresh_seed() if not reference else None
        propose = (self._free(api, prompt, reference, report, share_picture, style) if free else
                   self._designed(api, prompt, reference, report, style))
        versions = []
        previous = correction = warning = None
        stalled = False
        try:
            for index in range(corrections + 1 + int(redesign)):
                self.check()
                rebuilding = index > corrections
                if stalled and not rebuilding:
                    continue
                if rebuilding:
                    report("Rebuilding around the original requirements")
                    previous = None
                source, brief, summary, missing = propose(previous, correction, index)
                if source["type"] == "design" and seed is not None:
                    source["shape_seed"] = seed
                if any(source == seen.source for seen in versions):
                    if redesign and not rebuilding:
                        stalled = True
                        continue
                    warning = "This design repeated. Edit the brief to choose what may change."
                    break
                self.check()
                report(f"Blender is building the rig and drawing four views · version {index+1}")
                with TemporaryDirectory() as temp:
                    folder = Path(temp)
                    render_source(self.blender, folder, source, style, motion=True)
                    version = Version(source, contact_sheet(folder), (folder / "angle.png").read_bytes(), summary, missing=missing)
                    versions.append(version)
                    review_sheet = contact_sheet(folder, reference) if reference else version.sheet
                if not index and not corrections and not free and not redesign:
                    break  # nobody asked for a second opinion
                self.check()
                report(f"GLM is comparing the design with the renders · version {index+1}")
                version.review = construction.inspect(api, brief, review_sheet, bool(reference))
                if version.review["approved"]:
                    break
                previous, correction = source, version.review["correction"]
            if not warning and versions[-1].review and not versions[-1].review["approved"]:
                warning = "Review still found problems. Edit the brief to decide what may change, or keep the draft."
        except (ValueError, RuntimeError, OSError) as problem:
            if not versions:
                raise
            warning = f"Stopped before finishing the review cycle. {problem}"
        self.check()
        return versions, warning

    def _designed(self, api, prompt, reference, report, style):
        def propose(previous, correction, index):
            report("Sarvam is designing the character" if not index else f"Sarvam is improving the design · version {index+1}")
            answer = designer.design_character(api, prompt, reference, previous and previous["design"], correction, style=style)
            chosen = answer["design"]
            what = {"person": f"{chosen['body']}, {chosen['hair'].replace('_', ' ')} hair, {chosen['outfit'].replace('_', ' ')}"}.get(chosen["stance"], f"{chosen['covering']} {chosen['like']}, {chosen['stance'].replace('_', ' ')}")
            brief = {"request": prompt or "Follow the reference picture.", "design": chosen, "cannot_be_shown": [m["asked"] for m in answer["not_available"]]}
            return {"type": "design", "design": chosen}, brief, prompt or f"{what}, {chosen['manner']}", answer["not_available"]
        return propose

    def _free(self, api, prompt, reference, report, share_picture, style):
        report("GLM is designing the character")
        brief = dict(construction.design(api, prompt, reference, style=style), request=prompt, style=style)

        def propose(previous, correction, index):
            report(f"DeepSeek is planning the mesh and joints · version {index+1}")
            plan = construction.construct(api, brief, previous and previous["plan"], correction,
                                          picture=reference if share_picture else None)
            return {"type": "build", "plan": plan}, brief, brief["silhouette"], []
        return propose
