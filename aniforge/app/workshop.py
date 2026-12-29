"""Character construction dialogs. The project changes only after a version is accepted."""
from pathlib import Path
from uuid import uuid4
from tempfile import TemporaryDirectory

from PySide6.QtCore import QIODevice, QSaveFile, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QVBoxLayout)

from .. import config
from ..shared import formats
from . import casting
from .build import Workshop, reference_png, render_source
from .ui import TextBox, button, choose, combo, label, row


def thumbnail(data, side):
    pixels = QPixmap()
    pixels.loadFromData(data)
    return pixels.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


class Brief(QDialog):
    def __init__(self, parent, character):
        super().__init__(parent)
        self.setWindowTitle("Build a rigged character")
        self.setMinimumWidth(510)
        self.reference = None
        self.variation = None
        workspace = QHBoxLayout(self)
        layout = QVBoxLayout()
        self.name = QLineEdit(character.get("name", ""))
        self.name.setPlaceholderText("Character name")
        self.name.setAccessibleName("Character name")
        self.prompt = TextBox(88, "A person, an animal, a dragon, a robot, a spirit. Describe body, colours and temperament, attach an image, or do both.")
        self.prompt.setAccessibleName("Design brief")
        self.inherited = character.get("description", "")
        self.prompt.setPlainText(self.inherited)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.hide()
        self.problem = label("", "warning")
        self.remove = button("Remove", self.clear)
        self.remove.hide()
        self.rounds = combo([(0, "No second look"), (1, "Up to one correction"), (2, "Up to two corrections")])
        choose(self.rounds, 1)
        self.rounds.setAccessibleName("Automatic correction limit")
        self.builder = combo([(False, "Automatic · local assemblies or Sarvam character design"),
                              (True, "Free shapes · design custom geometry and joints with Sarvam")])
        self.builder.setAccessibleName("How the character is built")
        self.builder.addItem("Local Blender · text only, no credits", "local")
        self.share = QCheckBox("Also send this reference to DeepSeek for Free shapes")
        self.redesign = QCheckBox("Allow one extra redesign and review if corrections fail (uses credits)")
        layout.addWidget(label("Character workshop", "heading"))
        layout.addWidget(self.name)
        layout.addWidget(self.prompt)
        layout.addWidget(row(button("Choose reference…", self.choose), self.remove, self.rounds))
        layout.addWidget(self.builder)
        layout.addWidget(self.share)
        layout.addWidget(self.redesign)
        workspace.addWidget(self.preview, 1)
        workspace.addLayout(layout, 2)
        self.notice = label("", "soft")
        layout.addWidget(self.notice)
        layout.addWidget(self.problem)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.submit = self.buttons.addButton("Send and build", QDialogButtonBox.ButtonRole.AcceptRole)
        self.resume = self.buttons.addButton("Review drafts locally", QDialogButtonBox.ButtonRole.ActionRole)
        self.resume.clicked.connect(lambda: self.done(2))
        self.resume.hide()
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.builder.currentIndexChanged.connect(self.controls)
        self.prompt.textChanged.connect(self.controls)
        self.name.textChanged.connect(self.controls)
        self.builder.setCurrentIndex(0 if config.settings().get("studio_models", True) else 2)
        self.controls()

    def local(self):
        choice = self.builder.currentData()
        return choice == "local" or (choice is False and not self.reference and
                                     bool(casting.kind(self.name.text() + " " + self.prompt.toPlainText())))

    def controls(self):
        local = self.local()
        self.rounds.setEnabled(not local)
        self.redesign.setEnabled(not local)
        self.share.setEnabled(self.builder.currentData() is True and bool(self.reference))
        if not self.share.isEnabled():
            self.share.setChecked(False)
        self.submit.setText("Build locally" if local else "Send and build")
        self.notice.setText("Local Blender uses the brief on this device. For portraits use Fit portrait locally."
                            if local else "Use an original design or a reference you may use. GLM receives the brief, "
                            "selected image and previews for review. Free shapes sends design text and geometry to "
                            "DeepSeek. Each request uses Sarvam credits. Only your chosen version is applied.")

    def clear(self):
        self.reference = None
        self.controls()
        self.preview.hide()
        self.remove.hide()
        self.problem.clear()

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Reference image", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if path:
            self.clear()
            try:
                self.reference = reference_png(path)
            except (ValueError, OSError) as problem:
                self.problem.setText(str(problem))
                return
            if self.prompt.toPlainText() == self.inherited:
                self.prompt.clear()
            self.prompt.setPlaceholderText("Only intentional changes to the new reference. Leave blank to follow the picture.")
            self.preview.setPixmap(thumbnail(self.reference, 150))
            self.preview.show()
            self.remove.show()
            self.controls()

    def accept(self):
        if not self.name.text().strip():
            self.problem.setText("Give the character a name.")
        elif not self.reference and not self.prompt.toPlainText().strip():
            self.problem.setText("Describe a character or choose a reference.")
        elif self.builder.currentData() == "local" and self.reference:
            self.problem.setText("Remove the image to build locally, or use Fit portrait locally.")
        elif not self.local() and not config.settings().get("studio_models", True):
            self.problem.setText("Choose Local Blender or enable Token Factory in Settings.")
        else:
            if self.local():
                try:
                    casting.special(self.name.text() + " " + self.prompt.toPlainText(), 0, offline=True)
                except ValueError as exc:
                    self.problem.setText(str(exc))
                    return
            super().accept()


class Results(QDialog):
    def __init__(self, parent, versions, warning):
        super().__init__(parent)
        self.setWindowTitle("Choose a character")
        self.versions = versions
        layout = QVBoxLayout(self)
        self.choices = combo([(i, f"Version {i+1}") for i in range(len(versions))])
        self.choices.setAccessibleName("Character version")
        self.choices.setCurrentIndex(len(versions)-1)
        layout.addWidget(self.choices)
        self.picture = QLabel()
        self.info = label("", "strong")
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setAccessibleName("Visual review")
        self.notes.setMinimumWidth(252)
        self.resize(840, min(625, self.screen().availableGeometry().height()-50))
        if warning:
            layout.addWidget(label(warning[:240], "warning"))
        detail = QVBoxLayout()
        detail.addWidget(self.info)
        detail.addWidget(self.notes, 1)
        both = QHBoxLayout()
        both.addWidget(self.picture)
        both.addLayout(detail, 1)
        layout.addLayout(both)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        revise = actions.addButton("Edit brief…", QDialogButtonBox.ButtonRole.ActionRole)
        revise.clicked.connect(lambda: self.done(2))
        actions.addButton("Use this version", QDialogButtonBox.ButtonRole.AcceptRole)
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)
        self.choices.currentIndexChanged.connect(self.update_view)
        self.update_view()

    def update_view(self):
        version = self.versions[self.choices.currentIndex()]
        self.picture.setPixmap(thumbnail(version.sheet, min(500, max(260, self.screen().availableGeometry().height()-230))))
        review = version.review
        verdict = "Review unavailable" if not review else "GLM approved" if review["approved"] else "GLM suggests changes"
        self.info.setText(f"{verdict}\n{in_short(version.source)}")
        notes = f"{review['observation']}\n\n{review['correction']}" if review else "Inspect the views before applying."
        if version.missing:
            notes += "\n\nNo part can show this, so it is left out: " + "; ".join(m["asked"] for m in version.missing)
        self.notes.setPlainText(notes)


def in_short(source):
    if source["type"] == "maker":
        return " · ".join(source["parts"][k].replace("_", " ") for k in ("body", "hair", "outfit"))
    if source["type"] == "build":
        return f"{len(source['plan']['bones'])} bones · {len(source['plan']['forms'])} forms"
    chosen = source["design"]
    return " · ".join(word.replace("_", " ") for word in ((chosen["body"], chosen["hair"], chosen["outfit"], chosen["manner"]) if chosen["stance"] == "person" else (chosen["like"], chosen["stance"], chosen["covering"], chosen["manner"])))


def with_character(project, actor_id, name, description, source):
    errors = formats.check_generated(source)
    if errors:
        raise ValueError(errors[0])
    return with_source(project, actor_id, name, description, source)


def with_source(project, actor_id, name, description, source):
    fields = dict(name=name, description=description, source=source)
    if actor_id:
        return {**project, "characters": [{**c, **fields} if c["id"] == actor_id else c for c in project["characters"]]}
    if project["characters"] or project["shots"] or project["lines"]:
        actor = dict(id="actor_" + uuid4().hex[:20], language="en-IN", **fields)
        shots = [dict(s, visible=formats.visible_ids(s, project["characters"])) for s in project["shots"]]
        return {**project, "characters": [*project["characters"], actor], "shots": shots}
    actor = dict(id="actor", language="en-IN", **fields)
    shot = {**formats.SHOT_DEFAULTS, "id": "shot_01", "camera": "wide_two", "seconds": 3,
            "actions": [{"who": "actor", "move": "wave", "start": .3, "target": None}]}
    return {**project, "title": name, "characters": [actor], "shots": [shot]}


def start(page, actor=None):
    app, store = page.app, page.app.store
    if not app.has_blender():
        return app.fail("Choose Blender in Settings first.")
    project = store.project
    # Drafts and reference pixels live only in this window, bound to the current project.
    draft = getattr(page, "workshop_draft", None)
    if draft and draft[0] is project and draft[1] is actor:
        dialog, earlier = draft[2:]
    else:
        if draft:
            draft[2].deleteLater()
        dialog, earlier = Brief(page, actor or {}), []
        page.workshop_draft = project, actor, dialog, earlier
    dialog.resume.setVisible(bool(earlier))
    action = dialog.exec()
    if action != QDialog.DialogCode.Accepted and not (action == 2 and earlier):
        return
    name, text = dialog.name.text().strip(), dialog.prompt.toPlainText().strip()
    reference, corrections, free = dialog.reference, dialog.rounds.currentData(), dialog.builder.currentData()
    local_name = name if dialog.local() else None
    variation = dialog.variation
    dialog.variation = None
    if not local_name and not reference and casting.unfamiliar(text):
        free = True
    share, redesign = dialog.share.isChecked(), dialog.redesign.isChecked()
    style = project.get("style", formats.DEFAULT_STYLE)
    workshop = Workshop(app.blender())

    def work(tell):
        return workshop.run(None if local_name else app.sarvam(), text, reference, style, corrections,
                            lambda msg: tell(app.progress, msg), free is True, local_name=local_name,
                            share_picture=share, redesign=redesign, variation=variation)

    def done(answer):
        if app.store is not store or store.project is not project:
            return app.fail("The project changed. No character was replaced.")
        versions, warning = answer
        for version in versions:
            version.description = text or version.description
            version.name = name
        earlier.extend(versions)
        result = Results(page, earlier, warning)
        decision = result.exec()
        version = earlier[result.choices.currentIndex()]
        result.deleteLater()
        if decision == 2:
            dialog.variation = version.variation
            dialog.name.setText(version.name)
            dialog.prompt.setPlainText(version.description)
            dialog.problem.setText("Keep the required features. Describe what may change or be simplified.")
            return start(page, actor)
        if decision != QDialog.DialogCode.Accepted:
            return
        actor_id = actor["id"] if actor else None
        store.apply(with_character(project, actor_id, version.name, version.description, version.source))
        page.workshop_draft = None
        dialog.deleteLater()
        store.name_folder()
        key = actor_id or store.project["characters"][-1]["id"]
        page.missing[key] = version.missing
        page.refresh()
        path = page.cards[key].picture_path()
        try:
            path.parent.mkdir(exist_ok=True)
            if not path.resolve().is_relative_to(store.folder.resolve()):
                raise ValueError("The picture path leaves the project.")
            save_file(str(path), version.portrait)
        except (ValueError, OSError):
            app.refresh()
            return app.fail("The character was saved, but its portrait could not be stored.")
        app.refresh()
        app.say("Character applied. Use Save Blender rig to edit it in Blender, or Undo to restore the previous design.")

    if action == 2:
        return done(([], None))
    app.run("Designing the character", work, done, stop=workshop.stop)


def save_file(target, data):
    out = QSaveFile(target)
    if not out.open(QIODevice.OpenModeFlag.WriteOnly) or out.write(data) != len(data) or not out.commit():
        raise OSError("Could not save the file. Check the destination.")


def export_rig(card):
    target, _ = QFileDialog.getSaveFileName(card, "Save Blender rig", f"{card.id}.blend", "Blender (*.blend)")
    if not target:
        return
    if Path(target).suffix.lower() != ".blend":
        return card.app.fail("Choose a file ending in .blend.")
    character = card.character
    style = card.app.store.project.get("style", formats.DEFAULT_STYLE)
    blender = card.app.blender()

    def save(tell):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            if character["source"]["type"] == "maker":
                order = folder / "order.json"
                config.write_json(order, {**character, "style": style})
                blender.run("--build", order, folder)
            else:
                render_source(blender, folder, character["source"], style)
            save_file(target, (folder / "character.blend").read_bytes())

    card.app.run("Building the Blender rig", save, lambda _: card.app.say("Blender rig saved."), stop=blender.stop)
