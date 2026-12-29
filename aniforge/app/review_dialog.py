"""Local interview and two review gates on the Idea page."""
import json
import sqlite3
from copy import deepcopy

import numpy as np

from PySide6.QtCore import QSignalBlocker, Qt, QUrl, QSize
from PySide6.QtGui import QDesktopServices, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QListWidget,
                               QListWidgetItem, QListView, QMessageBox, QScrollArea, QPlainTextEdit, QSlider, QSpinBox, QVBoxLayout, QWidget)

from .. import sculta
from ..shared.formats import CATALOGUE, is_id
from ..shared.world import is_vector
from ..shared.sfx import SOUND_VERSION
from ..shared.timing import APPROACHES, panel_frames, retime_tracks
from .direction import RENDER_VERSION, QUESTIONS, answer, continuity_notes, design_review, manual_reference, question, retime, timeline
from .scene import Theatre, calm
from .review import VIEWS, read
from .ui import button, label, row


def difference(before, after):
    """Compare the unscaled RGB buffers. Ignore alpha and count each pixel once."""
    if before.isNull() or after.isNull() or before.size() != after.size():
        raise ValueError("Matched views need two readable images of the same size.")
    def rgb(image):
        image = image.convertToFormat(QImage.Format.Format_RGBA8888)
        return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.width(), 4)[:,:,:3].astype(np.int16)
    delta = np.abs(rgb(after)-rgb(before)).astype(np.uint8)
    changed = int(np.count_nonzero(delta.max(axis=2) >= 8))
    diff = QImage(delta.data, after.width(), after.height(), delta.strides[0], QImage.Format.Format_RGB888).copy()
    return diff, changed


def correction_text(item):
    """Show camera changes, locked poses and reach corrections in their own units."""
    parts = [f"Frame {item['frame']}", f"attempt {item['attempt']}", item["issue"]]
    if "action" in item:
        parts.append(item["action"])
    if "degrees" in item:
        parts.append(f"{item['degrees']}°")
    if item.get("excess_mm"):
        parts.append(f"{item['excess_mm']} mm beyond reach")
    if "correction_mm" in item:
        parts.append(f"adjustment {item['correction_mm']} mm")
    return " · ".join(parts)


def review_issues(report):
    """Surface measured intersections even when the wrist socket is within reach."""
    issues = list(report.get("issues", []))
    for hit in report.get("strikes", ()):
        if not hit["in_frame"]:
            issues.append(dict(frame=hit["frame"], issue="strike or defender's head outside the frame"))
        elif hit.get("occluded"):
            issues.append(dict(frame=hit["frame"], issue="defender may obscure the strike"))
        if max(abs(hit["axial_gap_mm"]), abs(hit["vertical_gap_mm"]), abs(hit.get("lateral_gap_mm", 0))) > 10:
            issues.append(dict(frame=hit["frame"], issue="strike offset exceeds 10 mm"))
    for sample in report.get("contact", []):
        if sample.get("closure", 0) < .94:
            continue
        for key, label in (("thumb_gap_mm", "thumb"), ("fingers_gap_mm", "fingers")):
            gap = sample.get(key)
            if gap is not None and gap < 0:
                issues.append(dict(frame=sample["frame"], issue=f"{label} inside estimated wrist by {-gap:g} mm"))
    return issues


class DirectorDialog(QWidget):
    def __init__(self, app, review):
        super().__init__(app)
        self.app, self.review = app, review
        self.busy = False
        self.dirty = self.before = self.sound_on = False
        self.stage = "interview"
        self.task = None
        self.selected_id = None
        self.offset = 0
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(18, 12, 18, 8)
        self.heading = label("", "heading")
        self.info = label("")
        self.box.addWidget(self.heading)
        self.box.addWidget(self.info)
        self.body = QWidget()
        self.box.addWidget(self.body, 1)
        self.player = self.theatre = None
        self.refresh()

    def can_leave(self):
        if self.busy or self.app.worker.busy:
            return False
        return not self.dirty or QMessageBox.question(
            self, "Discard unsaved changes?", "Discard your edits and leave the saved draft unchanged?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Discard

    def mark_dirty(self):
        self.dirty = True
        self.info.setText("Unsaved changes · review your edits before leaving.")
        self.app.show_state()

    def release(self):
        if self.player:
            self.player.positionChanged.disconnect(self.position)
            self.theatre.forget()
            self.theatre.hide()
            self.theatre.setParent(self)
            self.player = None

    def reject(self):
        if self.app.director is self:
            self.app.show_page("Idea")
        elif self.can_leave():
            self.release()
            self.hide()

    def focus_task(self):
        if self.task:
            self.task.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def column(self, layout, width=None):
        area = QScrollArea()
        area.setWidgetResizable(True)
        if width:
            area.setFixedWidth(width)
        holder = QWidget()
        area.setWidget(holder)
        column = QVBoxLayout(holder)
        column.setContentsMargins(2, 0, 12, 6)
        column.setSpacing(8)
        layout.addWidget(area)
        return column

    def action(self, text, callback, main=False):
        def run():
            try:
                callback()
            except (ValueError, KeyError, IndexError, TypeError, AttributeError, RuntimeError, OSError, sqlite3.Error) as error:
                QMessageBox.warning(self, "Check this draft", str(error))
        control = button(text, run, main)
        control.setAutoDefault(False)
        if main:
            self.task = control
        return control

    def refresh(self):
        self.busy = False
        self.release()
        self.dirty = False
        self.task = None
        self.stage = "interview"
        old = self.body
        self.body = QWidget()
        self.box.replaceWidget(old,self.body)
        old.hide()
        old.deleteLater()
        content = QVBoxLayout(self.body)
        content.setContentsMargins(0, 4, 0, 0)
        data = self.review.data
        self.info.setText("Saved locally · production and asset reuse require separate approval.")
        if "plan" not in data:
            self.interview(self.column(content))
        elif "board" not in data or getattr(self, "editing_cut", False):
            self.plan(content)
        elif data["board"].get("sound_version") != SOUND_VERSION:
            self.plan(content)
            self.info.setText("The soundtrack changed. Rebuild the animatic and review the mix. Your previous film stays available.")
        elif data["board"].get("renderer") != RENDER_VERSION:
            self.plan(content)
            self.info.setText("Character rendering changed. Review the plan and rebuild boards. Your previous film stays available.")
        else:
            try:
                repair = None
                self.review.verify_board()
                if "proposal" in data:
                    repair = data["proposal"]["plan"]
                    self.review.verify_board(data["proposal"])
            except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as error:
                self.stage = "repair"
                self.heading.setText("Board needs repair")
                self.info.setText(f"{error} The plan and previous film are safe.")
                content.addStretch()
                if self.review.plan_approved():
                    content.addWidget(self.action("Rebuild storyboard and animatic", lambda: self.render(
                        proposal=repair, hd_board=data["board"].get("hd_board", False)), True))
                else:
                    def reapprove():
                        self.review.approve_plan()
                        self.refresh()
                    content.addWidget(self.action("Approve revised plan", reapprove, True))
                content.addStretch()
            else:
                self.cut(content)
        if "last_final" in data and self.stage != "cut":
            content.addWidget(self.saved_film())
        if self.app.director is self:
            self.app.show_state()

    def saved_film(self):
        title = "Open saved film" if self.review.current_final() else "Open previous film"
        return self.action(title, lambda: self.open_file(self.review.media(self.review.data["last_final"], True)))

    def open_file(self,path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def story_view(self, text):
        if len(text) <= 220 and text.count("\n") < 3:
            return label(text)
        view = QPlainTextEdit()
        view.setAccessibleName("Story")
        view.setReadOnly(True)
        view.setPlainText(text)
        view.setMaximumHeight(100)
        return view

    def interview(self, content):
        current = self.review.data["interview"]
        key = question(current)
        self.heading.setText("Director interview")
        content.addWidget(self.story_view(current["prompt"]))
        content.addWidget(label("  ·  ".join(f"{k} → {v or 'delegated'}" for k,v in
                                            {**current["inferred"], **current["answers"]}.items()),"soft"))
        if current["answers"] or current["inferred"]:
            content.addWidget(self.action("Change an answer",self.change_answer))
        content.addStretch()
        if key:
            text, options = QUESTIONS[key]
            content.addWidget(label(text, "heading"))
            response = QComboBox()
            response.setEditable(True)
            response.setAccessibleName(text)
            response.addItems(options)
            response.currentTextChanged.connect(self.mark_dirty)
            content.addWidget(response)
            content.addWidget(row(self.action("Use answer",lambda: self.reply(key,response.currentText()),True),
                                  self.action("Choose for me",lambda: self.reply(key,""))))
        content.addWidget(self.action("Delegate remaining choices and review plan" if key else "Review plan",
                                      lambda: self.reply(None,""), not key))
        content.addStretch()

    def change_answer(self):
        if not self.can_leave():
            return
        data = deepcopy(self.review.data["interview"])
        choices = {**data["inferred"], **data["answers"]}
        key, ok = QInputDialog.getItem(self,"Review answers","Choice",list(QUESTIONS),0,False)
        if not ok:
            return
        value, ok = QInputDialog.getText(self,"Review answers",QUESTIONS[key][0],text=choices.get(key,""))
        if not ok or choices.get(key) == value.strip():
            return
        if choices.get(key) and QMessageBox.question(self,"Replace answer?",f"Replace {choices[key]!r} with {value!r}?") != QMessageBox.StandardButton.Yes:
            return
        answer(data,key,value,replace=True)
        data["delegated"] = False
        self.review.save_interview(data)
        self.refresh()

    def reply(self,key,value):
        if not key and not self.can_leave():
            return
        data = deepcopy(self.review.data["interview"])
        if key:
            answer(data,key,value)
        else:
            data["delegated"] = True
        self.review.save_interview(data)
        if not question(data):
            try:
                self.review.prepare()
            except ValueError:
                self.refresh()
                raise
        self.refresh()

    def editor(self, content, data):
        self.edit = QPlainTextEdit()
        self.edit.setAccessibleName("Editable direction JSON")
        self.edit.setTabChangesFocus(True)
        self.edit.setMinimumHeight(132)
        self.edit.setProperty("role", "code")
        self.edit.setPlainText(json.dumps(data,ensure_ascii=False,indent=2))
        content.addWidget(self.edit,1)

    def plan(self, content):
        self.stage = "plan"
        data = self.review.data
        plan = data["plan"]
        seconds = sum(s["frames"] for s in plan["shots"])/24
        approach = APPROACHES.get(plan.get("approach"), "Legacy")
        self.heading.setText(f"1  Production plan   ·   {seconds:.2f} s   ·   {approach}   ·   {plan['style']}")
        layout = QHBoxLayout()
        content.addLayout(layout, 1)
        main = QVBoxLayout()
        layout.addLayout(main, 1)
        side = self.column(layout, 360)
        content = main
        content.addWidget(self.story_view(plan["story"]))
        content.addWidget(label("Cast   " + "   /   ".join(f"{c['name']} ({c['language']})" for c in plan["cast"])))
        content.addWidget(label("Sets   " + "   /   ".join(p["set"]["name"] for p in plan["places"].values())))
        issues = design_review(plan["cast"])
        if issues:
            report = QPlainTextEdit()
            report.setAccessibleName("Design checks")
            report.setReadOnly(True)
            report.setMaximumHeight(90)
            report.setPlainText("\n".join(issues))
            side.addWidget(report)
            unresolved = any("hinge sweep" not in issue for issue in issues)
            if unresolved and data["interview"].get("manual") and data["review_by"] == "Creator":
                def consult():
                    self.app.run("Checking Blender Manual", lambda tell: manual_reference(), report.appendPlainText,
                                 lambda: report.appendPlainText("Reference unavailable."))
                side.addWidget(self.action("Check Blender Manual online", consult))
        summary = QListWidget()
        summary.setAccessibleName("Proposed shots")
        summary.setMinimumHeight(125)
        for s in plan["shots"]:
            summary.addItem(f"{s['id']}   {s['frames']} frames   {s['camera']}   ·   {s['beat']}")
        content.addWidget(summary, 1)
        side.addWidget(label("Production", "heading"))
        side.addWidget(label("Save changes before approving. Local applies to one shot. Events are proposed until separately approved. Check the inferred designs and missing details.", "soft"))
        content.addWidget(label("Advanced direction", "strong"))
        # The editor carries a stable reference with the position. Renaming the
        # object or its place must not lose the hidden geometry or recipe.
        editable = deepcopy(plan)
        self.models = {}
        for name, place in editable["places"].items():
            recipes = place.pop("recipes", {})
            for key, forms in place.pop("models", {}).items():
                ref = f"{name}/{key}"
                self.models[ref] = (forms, recipes.get(key))
                place["objects"][key] = dict(at=place["objects"][key], model=ref)
        self.editor(content, editable)
        self.edit.textChanged.connect(self.mark_dirty)
        approach_box = QComboBox()
        approach_box.setAccessibleName("Film production approach")
        approach_box.addItem("Legacy production", None)
        for key, title in APPROACHES.items():
            approach_box.addItem(title, key)
        approach_box.setCurrentIndex(approach_box.findData(plan.get("approach")))
        def approach_changed(_):
            self.edit.blockSignals(True)
            try:
                entered = json.loads(self.edit.toPlainText())
                if not isinstance(entered, dict):
                    return
                if approach_box.currentData() is None:
                    entered.pop("approach", None)
                else:
                    entered["approach"] = approach_box.currentData()
                self.edit.setPlainText(json.dumps(entered, ensure_ascii=False, indent=2))
                self.mark_dirty()
            except ValueError:
                pass
            finally:
                self.edit.blockSignals(False)
        approach_box.currentIndexChanged.connect(approach_changed)
        side.addWidget(approach_box)
        cast = QComboBox()
        cast.setAccessibleName("Actor to inspect")
        cast.addItems([c["name"] for c in plan["cast"]])
        side.addWidget(cast)
        side.addWidget(self.action("Inspect actor and compare revisions",lambda:self.inspect(cast.currentIndex())))
        if sculta.PROGRAM.is_file() and "proposal" not in data:
            side.addWidget(self.action("Build Sculta prop", self.build_prop))
            self.edit_prop = self.action("Edit Sculta prop", lambda: self.build_prop(edit=True))
            self.edit_prop.setEnabled(any(parts for _, parts in self.models.values()))
            side.addWidget(self.edit_prop)
        def commit(mode):
            result = self.edited_plan()
            if not isinstance(result,dict) or not all(k in result for k in plan if k != "approach"):
                raise ValueError("Keep the plan fields.")
            from .direction import compile_cut
            compile_cut(result,data["past"])
            if result != plan:
                self.review.revise(result)
                self.refresh()
                return
            if mode == "history":
                events = json.dumps(result["events"],indent=2,ensure_ascii=False)
                if QMessageBox.question(self,"Approve permanent world changes?",events) == QMessageBox.StandardButton.Yes:
                    self.review.record()
            elif mode == "approve":
                unresolved = [issue for issue in issues if "hinge sweep" not in issue]
                if unresolved and QMessageBox.question(self,"Review differences","\n".join(unresolved) + "\nBuild boards with these limitations?") != QMessageBox.StandardButton.Yes:
                    return
                self.review.approve_plan()
                self.render(hd_board=hd.isChecked())
                return
            self.refresh()
        if getattr(self, "editing_cut", False):
            def return_to_board():
                if self.can_leave():
                    self.editing_cut = False
                    self.refresh()
            def preview_plan():
                candidate = self.edited_plan()
                if not isinstance(candidate, dict):
                    raise ValueError("Keep the production plan fields.")
                self.render(proposal=candidate)
            content.addWidget(row(self.action("Return without applying",return_to_board),
                                  self.action("Preview revised plan",preview_plan,True)))
            return
        hd = QCheckBox("Review at 1080p (slower, uses more disk space)")
        hd.setChecked(data.get("board", {}).get("hd_board", False))
        side.addWidget(hd)
        def restart():
            if QMessageBox.question(self,"Revise interview?","Return to your answers? New answers replace the working plan. Saved movies stay available.") == QMessageBox.StandardButton.Yes:
                self.change_answer()
        side.addWidget(self.action("Approve plan and build boards", lambda: commit("approve"), True))
        if "proposal" in data:
            # After a renderer upgrade, rebuild the saved and proposed cuts in order.
            self.edit.setReadOnly(True)
            approach_box.setEnabled(False)
            hd.setEnabled(False)
            side.addWidget(label("Pending changes are saved. Rebuild both cuts to compare them again.", "soft"))
            def discard():
                if QMessageBox.question(self, "Discard pending preview?", "Discard the saved revision and keep the original plan?",
                                        QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                                        QMessageBox.StandardButton.Cancel) == QMessageBox.StandardButton.Discard:
                    self.review.confirm(False)
                    self.refresh()
            side.addWidget(self.action("Discard changes", discard))
            side.addStretch()
            return
        side.addWidget(self.action("Save revision", lambda: commit("save")))
        side.addWidget(self.action("Revisit answers", restart))
        side.addWidget(self.action("Review permanent events", lambda: commit("history")))
        side.addStretch()

    def edited_plan(self):
        draft = json.loads(self.edit.toPlainText())
        targets = {}
        for name, place in draft["places"].items():
            if "models" in place or "recipes" in place:
                raise ValueError("Edit model references under objects. Use Build or Edit Sculta prop for geometry.")
            for key, entry in place["objects"].items():
                if not isinstance(entry, dict):
                    if f"{name}/{key}" in self.models:
                        raise ValueError(f"Keep the model reference on {key}. Edit its at position instead.")
                    continue
                ref = entry.get("model")
                if set(entry) != {"model", "at"} or ref not in self.models or ref in targets:
                    raise ValueError("Each custom prop needs its own original model reference and an at position.")
                targets[ref] = name, key
                forms, recipe = self.models[ref]
                place["objects"][key] = entry["at"]
                place.setdefault("models", {})[key] = forms
                if recipe is not None:
                    place.setdefault("recipes", {})[key] = recipe
        # Apply renames simultaneously, including swaps. Leaving an orphaned
        # position override would bring a deleted prop back as a plain box.
        changes = {}
        for ref in self.models:
            name, key = ref.split("/", 1)
            new_place, new_key = targets.get(ref, (name, None))
            if name != new_place or key != new_key:
                changes.setdefault(name, {})[key] = new_key if name == new_place else None
        for name, moved in changes.items():
            for event in self.review.data["past"]:
                if event["place"] == name and (set(moved) | set(moved.values())).intersection(event["change"].get("objects", {})):
                    raise ValueError("Keep the original prop ID and position history for approved events.")
            patches = [s["local"] for s in draft["shots"] if s["place"] == name]
            patches += [e["change"] for e in draft["events"] if e["place"] == name]
            for patch in patches:
                if "objects" in patch:
                    positions = {}
                    for key, xyz in patch["objects"].items():
                        target = moved.get(key, key)
                        if target in positions:
                            raise ValueError(f"Resolve the conflicting position changes for {target}.")
                        if target is not None:
                            positions[target] = xyz
                    patch["objects"] = positions
        return draft

    def build_prop(self, edit=False):
        """Build into the unsaved plan. Saving and approval stay separate."""
        editor = self.edit
        draft = json.loads(editor.toPlainText())
        if not isinstance(draft.get("places"), dict) or not draft["places"]:
            raise ValueError("Keep at least one place in the plan before building a prop.")
        example = dict(place=next(iter(draft["places"])), id="clockwork", at=[.85, .4, 0], parts=[
            dict(shape="panel", colour="#244050", points=[[0, 0, 47], [33, 9, 47], [0, 18, 16]]),
            dict(shape="gear", colour="#edab46", points=[[0, -11, 65], [21, 3, 16]]),
            dict(shape="ring", colour="#f9d982", points=[[0, -14, 65], [12, 1, 9]])])
        old = None
        if edit:
            choices = {f"{name}/{key}": (name, key, entry) for name, place in draft["places"].items()
                       for key, entry in place["objects"].items() if isinstance(entry, dict)
                       and self.models.get(entry.get("model"), (None, None))[1] is not None}
            if not choices:
                raise ValueError("No editable recipe in this draft. Older props keep their baked meshes.")
            selected, ok = QInputDialog.getItem(self, "Edit Sculta prop", "Place and object", list(choices), 0, False)
            if not ok:
                return
            location, old, entry = choices[selected]
            ref = entry["model"]
            example = dict(place=location, id=old, at=entry["at"], parts=self.models[ref][1])
        text, ok = QInputDialog.getMultiLineText(self, "Edit Sculta prop" if edit else "Build Sculta prop",
            ("Edit the parts, ID or position in this place.\n" if edit else "Use a new ID and an existing place.\n") +
            "Position in metres, parts in cm. Shapes include panel, ring, frame, gear and profile.",
            json.dumps(example, ensure_ascii=False, indent=2))
        if not ok:
            return
        request = json.loads(text)
        if not isinstance(request, dict) or set(request) != {"place", "id", "at", "parts"}:
            raise ValueError("Give the prop a place, id, at position and parts.")
        name, key, xyz = request["place"], request["id"], request["at"]
        if name not in draft["places"] or not is_id(key) or not is_vector(xyz, 3, 30):
            raise ValueError("Choose an existing place, a short lowercase ID and an XYZ position within 30 metres.")
        objects = draft["places"][name]["objects"]
        if edit and name != location:
            raise ValueError("Keep the original place when editing a prop.")
        if not edit:
            ref = f"{name}/{key}"
        if (key != old and key in objects) or (not edit and ref in self.models):
            raise ValueError("Give the prop an unused ID.")
        if not edit and (len(objects) >= 32 or sum(isinstance(v, dict) for v in objects.values()) >= 8):
            raise ValueError("A place can hold up to 32 objects including eight custom models.")
        parts = request["parts"]
        self.busy = True
        self.body.setEnabled(False)
        def restore():
            self.busy = False
            self.body.setEnabled(True)
        def done(result):
            restore()
            if self.edit is not editor:
                return
            forms, warnings = result
            self.models[ref] = forms, parts
            if edit and old != key:
                del objects[old]
            objects[key] = dict(at=xyz, model=ref)
            self.edit_prop.setEnabled(True)
            editor.setPlainText(json.dumps(draft, ensure_ascii=False, indent=2))
            self.info.setText(" ".join([f"Built {key} locally. Edit at under objects, then save and review.", *warnings]))
        def build(tell):
            forms = sculta.build_model(parts)
            return forms, sculta.assembly_notes(forms)
        if not self.app.run("Building Sculta prop", build, done, restore):
            restore()

    def inspect(self, index):
        draft = self.edited_plan()
        if draft["cast"][index]["id"] != self.review.data["plan"]["cast"][index]["id"]:
            raise ValueError("Save the new cast order before comparing.")
        blender = self.app.blender()
        self.busy = True
        self.body.setEnabled(False)
        self.info.setText("Building local A-pose and matched face views. Your plan stays in the editor.")
        def restore():
            self.busy = False
            self.body.setEnabled(True)
            self.info.setText("Fittings are local previews. Save your edits before approval.")
        def done(result):
            restore()
            self.show_fitting(*result)
        if not self.app.run("Inspect actor",lambda tell:self.review.inspect_actor(blender,draft,index),
                            done,restore,blender.stop):
            restore()

    def show_fitting(self, folder, others):
        dialog = QDialog(self)
        dialog.setWindowTitle("Actor fitting")
        layout = QVBoxLayout(dialog)
        view, previous = QComboBox(), QComboBox()
        view.setAccessibleName("Fixed view")
        previous.setAccessibleName("Compare with revision")
        view.addItems(["Front","Right","Back","Left","Three-quarter","Face","Turn 45°","Profile 80°",
                       "High angle","Low angle","Fear","Resolve","Relief"])
        previous.addItems([p.name[:10] for p in others] or ["First fitting"])
        previous.setEnabled(bool(others))
        layout.addWidget(row(view,label("Compare with"),previous,self.action("Open files",lambda:self.open_file(folder))))
        pictures = [label("") for _ in range(3 if others else 1)]
        layout.addWidget(row(*pictures))
        note = label("")
        layout.addWidget(note)
        def display():
            file = VIEWS[view.currentIndex()]+".png"
            current = QImage(str(folder/file))
            images = [current]
            message = "Current fitting "+folder.name[:10]+". Edit the cast and inspect again to compare."
            if others:
                prior = QImage(str(others[previous.currentIndex()]/file))
                try:
                    diff, count = difference(prior,current)
                except ValueError as error:
                    note.setText(str(error))
                    for picture in pictures:
                        picture.clear()
                    return
                images = [prior,current,diff]
                message = f"Previous  ·  Current {folder.name[:10]}  ·  Absolute difference. {count:,} pixels changed by ≥8/255 in any RGB channel."
            for picture,image in zip(pictures,images):
                size = min(600,(self.screen().availableGeometry().width()-130)//len(pictures))
                picture.setPixmap(QPixmap.fromImage(image).scaled(size, max(200, self.screen().availableGeometry().height()-200),
                                  Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            note.setText(message)
        view.currentIndexChanged.connect(display)
        previous.currentIndexChanged.connect(display)
        display()
        dialog.exec()

    def render(self, final=False, proposal=None, *, hd_board=False):
        blender = self.app.blender()
        self.busy = True
        self.body.setEnabled(False)
        if self.player:
            self.player.pause()
        self.info.setText("Rendering locally. Completed frames are kept if you stop.")
        def task(tell):
            def report(event):
                if event["event"] == "retry":
                    tell(self.info.setText, event["message"])
                if event["event"]=="shot":
                    tell(self.info.setText, f"{event['shot']}  ·  {event['frame']} / {event['frames']} frames")
            return self.review.render(blender,final,proposal,report,hd_board=hd_board)
        def failed():
            self.busy = False
            self.body.setEnabled(True)
            self.info.setText("Stopped. Completed frames were kept." if getattr(blender, "stopped", False) else
                              "Could not finish this render. Your edits and previous cut are safe. Correct the error and retry.")
        def complete(path):
            self.editing_cut = self.before = False
            self.refresh()
        if not self.app.run("Local director",task,complete,failed,blender.stop):
            failed()

    def position(self,ms):
        if not self.scrub.isSliderDown():
            self.scrub.setValue(round(ms * 24 / 1000))
            if not self.dirty:
                self.follow(self.scrub.value())
        self.clock.setText(f"{self.scrub.value()} / {self.scrub.maximum()}")

    def cut(self,content):
        self.stage = "cut"
        review, data = self.review,self.review.data
        pending = data.get("proposal")
        self.before = self.before and bool(pending)
        view = data if self.before else pending or data
        plan,proof = view["plan"], view["board"]
        self.heading.setText(f"2  Board and animatic   ·   {proof['frames']} frames   ·   {proof['frames']/24:.3f} s   ·   24 fps")
        if proof.get("reduced"):
            self.heading.setText(self.heading.text() + "   ·   Reduced preview")
        if pending:
            affected = pending["affected"]
            summary = ", ".join(affected) if len(affected) <= 8 else f"{len(affected)} shots · see Check continuity"
            side = "Before" if self.before else "After"
            self.info.setText(f"Viewing {side}   ·   {data['board']['frames']} → {pending['board']['frames']} frames   ·   Affected: {summary}")
        def compare():
            old = continuity_notes(data["plan"], data["past"])
            new = continuity_notes((pending or data)["plan"], data["past"])
            text = "\n".join(old)
            if pending:
                text = "Affected shots: " + ", ".join(affected) + "\n\n" + text + "\n\nProposed cut\n" + "\n".join(new)
            dialog = QDialog(self)
            dialog.setWindowTitle("Timing and continuity")
            dialog.resize(820, 480)
            layout = QVBoxLayout(dialog)
            notes = QPlainTextEdit()
            notes.setAccessibleName("Timing and continuity")
            notes.setReadOnly(True)
            notes.setPlainText(text)
            layout.addWidget(notes)
            layout.addWidget(self.action("Close", dialog.accept))
            dialog.exec()

        split = QHBoxLayout()
        content.addLayout(split,1)
        panels = QListWidget()
        panels.setAccessibleName("Storyboard shots")
        panels.setViewMode(QListView.ViewMode.IconMode)
        panels.setMovement(QListView.Movement.Static)
        panels.setWrapping(False)
        panels.setIconSize(QSize(112, 63))
        panels.setGridSize(QSize(148, 96))
        panels.setFixedHeight(118)
        panels.setHorizontalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        panels.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        canvas = QVBoxLayout()
        split.addLayout(canvas, 1)
        right = self.column(split, 360)
        if self.theatre is None:
            self.theatre = Theatre(sound=True)
            self.theatre.player.errorOccurred.connect(lambda code, msg: self.info.setText(msg))
        video = self.theatre
        video.output.setMuted(not self.sound_on)
        video.setMinimumSize(320,180)
        canvas.addWidget(video, 1)
        self.player = video.player
        video.show()
        self.scrub = QSlider(Qt.Orientation.Horizontal)
        self.scrub.setAccessibleName("Frame")
        self.player.positionChanged.connect(self.position)
        self.clock = label("0", "soft")
        def seek(frame):
            self.player.setPosition((frame * 1000 + 23) // 24)
            self.position((frame * 1000 + 23) // 24)
        self.scrub.sliderMoved.connect(seek)
        self.scrub.actionTriggered.connect(lambda _: seek(self.scrub.sliderPosition()))
        canvas.addWidget(row(self.scrub,self.clock,stretch=self.scrub))
        def show(before):
            if self.before != before:
                self.before = before
                self.offset = self.scrub.value() - entries[panels.currentRow()][0]
                self.refresh()
        playback = [self.action("Play / pause",lambda:self.player.pause() if self.player.isPlaying() else self.player.play())]
        sound = QCheckBox("Sound")
        sound.setChecked(self.sound_on)
        def listen(on):
            self.sound_on = on
            video.output.setMuted(not on)
        sound.toggled.connect(listen)
        playback.append(sound)
        def edit_effects():
            from .sound_editor import SoundEditor
            self.player.pause()
            shot = json.loads(self.edit.toPlainText())
            # Keep the draft on its original clock until the edit is previewed.
            original = plan["shots"][panels.currentRow()]
            value = shot.get("sfx", {})
            editor = SoundEditor(self, original["frames"], value)
            if editor.exec() and editor.value() != value:
                shot["sfx"] = editor.value()
                self.edit.setPlainText(json.dumps(shot,ensure_ascii=False,indent=2))
                self.info.setText("Preview the new mix before applying it. Turn on Sound to hear the cut.")
        if not pending:
            sound_edit = self.action("Sound effects…",edit_effects)
        jump = QComboBox()
        jump.setAccessibleName("Jump to action")
        jump.setToolTip("Jump to a frame in the reviewed shot")
        jump.setMinimumContentsLength(18)
        jump.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        def jump_to(index):
            if index >= 0:
                self.player.pause()
                seek(jump.itemData(index))
        jump.activated.connect(jump_to)
        if pending:
            for title, before in (("Before", True), ("After", False)):
                control = self.action(title, lambda before=before: show(before))
                control.setCheckable(True)
                control.setChecked(before == self.before)
                playback.append(control)
        canvas.addWidget(row(*playback))
        canvas.addWidget(panels)
        entries = list(timeline(plan["shots"]))
        reports = []
        for folder,(start,end,s) in zip(proof["shots"],entries):
            if "/" in folder or "\\" in folder or ":" in folder or ".." in folder:
                raise ValueError("Unsafe storyboard folder.")
            pic = review.root/"job"/"out"/"preview"/folder/f"{panel_frames(s)[1]:04d}.png"
            line = s["dialogue"] or s["beat"]
            action = "stamp" if s.get("press") else s.get("rescue", {}).get("phase", s["performance"])
            checks_file = pic.parent / "checks.json"
            reports.append(read(checks_file) if checks_file.exists() else {})
            if reports[-1].get("strikes"):
                action = "midair" if s.get("aerial") else "exchange"
            if issues := review_issues(reports[-1]):
                line = f"Review frame {issues[0]['frame']} · {issues[0]['issue']} — {line}"
            item = QListWidgetItem(QIcon(str(pic)), f"{s['id']}   {start}–{end-1}")
            item.setToolTip(f"{s['camera']} · {action} · {line}")
            panels.addItem(item)
        panels.setWordWrap(True)
        shot_label = label("", "heading")
        detail = label("", "soft")
        right.addWidget(shot_label)
        right.addWidget(detail)
        right.addWidget(jump)
        frames, camera = QSpinBox(), QComboBox()
        frames.setRange(24,192)
        frames.setSuffix(" frames")
        frames.setAccessibleName("Shot duration")
        camera.addItems(list(CATALOGUE["cameras"]))
        camera.setAccessibleName("Camera")
        balance = QCheckBox("Keep total length")
        balance.setChecked(bool(plan["limit"]))
        shot_approach = QComboBox()
        shot_approach.setAccessibleName("Shot production approach")
        shot_approach.addItem("Follow film", None)
        for key, title in APPROACHES.items():
            shot_approach.addItem(title, key)
        right.addWidget(row(frames, balance))
        right.addWidget(camera)
        right.addWidget(shot_approach)
        self.editor(right, {})
        def select(index):
            start,end,s = entries[index]
            self.selected_id = s["id"]
            shot_label.setText(f"{s['id']}   ·   {s['frames']/24:.2f} s")
            sound_label = "Local recording" if s.get("voice") else "Captions only" if s.get("dialogue") else "Action"
            detail.setText(sound_label + "   ·   " + panels.item(index).toolTip())
            jump.clear()
            names = {c["id"]: c["name"] for c in plan["cast"]}
            points = [(n, event.title()) for event,n in s.get("press",{}).get("events",{}).items()]
            points.extend((hit["frame"]-1, f"{names[hit['attacker']]} · {hit['target']}")
                          for hit in reports[index].get("strikes", ()))
            points.extend((cut["start"], f"{names[cut['subject']]} · {cut['reaction']}") for cut in s.get("inserts",[]))
            jump.setVisible(bool(points) and not pending)
            jump.addItem("Shot start", start)
            for offset, title in sorted(points):
                jump.addItem(f"{start+offset} · {title}", start+offset)
            frames.setValue(s["frames"])
            camera.setCurrentText(s["camera"])
            shot_approach.setCurrentIndex(shot_approach.findData(s.get("approach")))
            self.edit.setPlainText(json.dumps({k:v for k,v in s.items() if k not in ("frames","camera","approach")},ensure_ascii=False,indent=2))
        def checks():
            self.player.pause()
            index = panels.currentRow()
            if not entries[index][0] <= self.scrub.value() < entries[index][1]:
                raise ValueError("Pause on a frame of the selected shot first.")
            path = review.root/"job"/"out"/"preview"/proof["shots"][index]/"checks.json"
            if not path.is_file():
                raise ValueError("Revise the plan and rebuild the boards for geometry checks.")
            review.verify_board(view)
            report = read(path)
            text = ["Projected iris widths in board pixels before occlusion. Hand distances are in millimetres."]
            names = {c["id"]:c["name"] for c in plan["cast"]}
            for hit in report.get("strikes", ()):
                side = f"· lateral {hit['lateral_gap_mm']} mm " if "lateral_gap_mm" in hit else ""
                text.append(f"Frame {hit['frame']} · {names[hit['attacker']]} → {names[hit['defender']]} "
                            f"({hit['target']}) · axial {hit['axial_gap_mm']} mm · vertical {hit['vertical_gap_mm']} mm "
                            f"{side}· {'in frame' if hit['in_frame'] else 'cropped'}")
            for entry in report.get("projected",[]):
                text.append(f"Frame {entry['frame']} · {names[entry['actor']]} · iris {entry['iris_px']}")
            for item in review_issues(report):
                text.append(f"Review frame {item['frame']} · {item['issue']}")
            text.extend(correction_text(item) for item in report.get("attempts", []))
            for entry in report["contact"]:
                if entry.get("target") == "wrist":
                    text.append(f"Frame {entry['frame']} · {names[entry['actor']]} {entry['side']} to "
                                f"{names[entry['target_actor']]} {entry['target_side']} wrist · "
                                f"registration {entry['socket_error_mm']} mm · closure {entry['closure']:.0%}")
                    if entry.get("thumb_gap_mm") is not None and entry.get("fingers_gap_mm") is not None:
                        text.append(f"Estimated wrist clearance · thumb {entry['thumb_gap_mm']} mm · fingers {entry['fingers_gap_mm']} mm")
                elif entry.get("target") == "stamp":
                    text.append(f"Frame {entry['frame']} · stamp wrist target error {entry['wrist_error_mm']} mm")
                elif "overlap_faces" in entry:
                    problem = "Overlap" if entry["overlap_faces"] else "Clear"
                    text.append(f"Frame {entry['frame']} · {problem} · nearest hand vertex to {entry['target']} {entry['nearest_mm']} mm")
                else:
                    text.append(str(entry))
            dialog = QDialog(self)
            dialog.setWindowTitle("Geometry checks · "+entries[index][2]["id"])
            notes = QPlainTextEdit()
            notes.setReadOnly(True)
            notes.setPlainText("\n".join(text))
            QVBoxLayout(dialog).addWidget(notes)
            def inspect_frame():
                from .build import image_png
                from .consult import scores
                from ..sarvam.consult import check_still
                from ..shared.timing import rendered_frames
                review.verify_board(view)
                job = read(review.media(proof).with_suffix(".json"))
                start = entries[index][0]
                number = self.scrub.value()-start+1
                if number not in rendered_frames(job["shots"][index]):
                    raise ValueError("Pause on a rendered frame of the selected shot.")
                picture = (path.parent/f"{number:04d}.png").resolve()
                if not picture.is_relative_to(review.root.resolve()):
                    raise ValueError("Review a board drawing in this project.")
                pixels = image_png(QImage(str(picture), "PNG"))
                title = f"Clef · {entries[index][2]['id']} · frame {number}"
                confirm = QMessageBox(dialog)
                confirm.setWindowTitle(title)
                confirm.setText("Send this image to Sarvam for a visual check? Uses credits. No script or audio is sent.")
                confirm.setIconPixmap(QPixmap.fromImage(QImage.fromData(pixels)).scaledToWidth(320))
                confirm.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
                confirm.setDefaultButton(QMessageBox.StandardButton.Cancel)
                if confirm.exec() == QMessageBox.StandardButton.Yes:
                    self.app.run(title, lambda tell: check_still(self.app.sarvam(), [pixels]),
                                 lambda result: scores(self, title, result))
            dialog.layout().addWidget(self.action("Review paused frame with Clef…", inspect_frame))
            dialog.resize(650,460)
            dialog.exec()
        def edited():
            self.player.pause()
            self.mark_dirty()
            self.task = controls[0]
            for button in protected:
                button.setEnabled(False)

        def load(index, navigate=True):
            if index < 0:
                return
            if self.dirty and not self.can_leave():
                with QSignalBlocker(panels):
                    panels.setCurrentRow(next(i for i, (_, _, s) in enumerate(entries) if s["id"] == self.selected_id))
                return
            self.dirty = False
            with QSignalBlocker(frames), QSignalBlocker(camera), QSignalBlocker(shot_approach), QSignalBlocker(self.edit):
                select(index)
            for button in protected:
                button.setEnabled(True)
            if navigate:
                self.task = controls[-1]
                self.player.pause()
                seek(entries[index][0])
                self.info.setText(status)
                self.app.show_state()

        def follow(frame):
            index = panels.currentRow()
            if index >= 0 and entries[index][0] <= frame < entries[index][1]:
                return
            for i, (start, end, _) in enumerate(entries):
                if start <= frame < end:
                    with QSignalBlocker(panels):
                        panels.setCurrentRow(i)
                    load(i, False)
                    break

        self.follow = follow
        status = self.info.text()
        def film_defaults():
            dialog = QDialog(self)
            dialog.setWindowTitle("Preview film defaults")
            layout = QVBoxLayout(dialog)
            approach, style = QComboBox(), QComboBox()
            approach.addItem("Legacy production", None)
            for key, title in APPROACHES.items():
                approach.addItem(title, key)
            approach.setCurrentIndex(approach.findData(plan.get("approach")))
            style.addItems(list(CATALOGUE["styles"]))
            style.setCurrentText(plan["style"])
            layout.addWidget(row(label("Production"), approach))
            layout.addWidget(row(label("Grade"), style))
            layout.addWidget(self.action("Preview changes", dialog.accept, True))
            if dialog.exec():
                candidate = deepcopy(plan)
                if approach.currentData() is None:
                    candidate.pop("approach", None)
                else:
                    candidate["approach"] = approach.currentData()
                candidate["style"] = style.currentText()
                self.player.stop()
                self.render(proposal=candidate)

        def preview():
            candidate = retime(plan,panels.currentRow(),frames.value(),balance.isChecked())
            index = panels.currentRow()
            original = plan["shots"][index]
            edited_shot = dict(json.loads(self.edit.toPlainText()), frames=frames.value(), camera=camera.currentText())
            if original["camera"] != edited_shot["camera"] and edited_shot.get("view") == original.get("view"):
                edited_shot.pop("view", None)  # a named camera replaces the suggested solver view
            if shot_approach.currentData() is not None:
                edited_shot["approach"] = shot_approach.currentData()
            retime_tracks(edited_shot, original["frames"], frames.value())
            candidate["shots"][index] = edited_shot
            self.player.pause()
            self.render(proposal=candidate)
        def confirm(ok):
            review.confirm(ok)
            self.refresh()
        controls = [self.action("Preview edit",preview), self.action("Check continuity",compare)]
        if pending:
            controls += [self.action("Discard changes",lambda:confirm(False)),self.action("Apply together",lambda:confirm(True),True)]
        else:
            def back():
                self.editing_cut = True
                self.refresh()
            def save_assets():
                if QMessageBox.question(self,"Private library","Save all current cast, sets and fitted drawing recipes for reuse in this series?") == QMessageBox.StandardButton.Yes:
                    review.record(assets=True)
                    self.info.setText("Saved in this series' private library.")
            def approve():
                review.approve_cut()
                self.refresh()
            def reapprove():
                review.approve_plan()
                self.refresh()
            controls += [self.action("Revise plan",back),self.action("Approve assets for reuse",save_assets)]
            if not review.plan_approved():
                controls.append(self.action("Approve revised plan",reapprove,True))
            elif data.get("cut_ok"):
                controls.append(self.action("Produce 1080p",lambda:self.render(True),True))
            else:
                controls.append(self.action("Approve board and animatic",approve,True))
        if not pending:
            right.insertWidget(right.count()-1, controls[0])
        if "last_final" in data:
            right.addWidget(self.saved_film())
        right.addWidget(label("Advanced direction", "strong"))
        right.removeWidget(self.edit)
        right.addWidget(self.edit)
        right.addWidget(controls[1])
        if pending:
            controls[0].hide()
            controls[0].setParent(self.body)
        else:
            right.addWidget(sound_edit)
        content.addWidget(row(*controls[2:]))
        if pending:
            for widget in (frames, camera, shot_approach, balance, self.edit, controls[0]):
                widget.setEnabled(False)
        frames.valueChanged.connect(edited)
        camera.currentIndexChanged.connect(edited)
        shot_approach.currentIndexChanged.connect(edited)
        self.edit.textChanged.connect(edited)
        def next_episode():
            prompt, ok = QInputDialog.getMultiLineText(self,"Next episode","Describe the next scene. Only approved reusable assets and world changes carry over.")
            if ok and prompt.strip():
                store = review.sequel(prompt.strip())
                self.app.open_store(lambda:store)
        def attach_voice():
            value = json.loads(self.edit.toPlainText())
            if not value.get("dialogue","").strip():
                raise ValueError("Enter the dialogue in the shot editor first.")
            file, _ = QFileDialog.getOpenFileName(self,"Attach local voice recording","","16-bit WAV (*.wav)")
            if file:
                take = review.import_voice(file, value)
                if take == value.get("voice"):
                    self.info.setText("Original recording verified. The selected take and timing are unchanged.")
                    return
                value["voice"] = take
                self.edit.setPlainText(json.dumps(value,ensure_ascii=False,indent=2))
                self.info.setText("Recording attached to this edit. Preview it before applying.")
        bottom = [self.action("Geometry checks",checks),self.action("Open cuts and editable takes",lambda:self.open_file(review.root))]
        if not pending:
            bottom.insert(1,self.action("Attach voice recording",attach_voice))
            bottom.insert(1,self.action("Film defaults",film_defaults))
        if data.get("cut_ok") and not pending:
            bottom.append(self.action("Start next episode",next_episode))
        for action in bottom:
            right.addWidget(action)
        right.addStretch()
        protected = [] if pending else [*controls[2:], bottom[1], *bottom[4:]]
        index = next((i for i, (_, _, s) in enumerate(entries) if s["id"] == self.selected_id), 0)
        panels.setCurrentRow(index)
        load(index, False)
        panels.currentRowChanged.connect(load)
        start, end, _ = entries[index]
        frame = start + max(0, min(self.offset, end-start-1))
        self.offset = 0
        self.scrub.setRange(0, proof["frames"]-1)
        video.load(review.media(proof), (frame * 1000 + 23) // 24)
        self.position((frame * 1000 + 23) // 24)
        if not pending and not calm():
            self.player.play()
