"""Screen 3: the storyboard. Every line and every shot can be changed here."""

from PySide6.QtCore import QSignalBlocker, Qt, QUrl
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLineEdit, QMessageBox, QVBoxLayout, QWidget

from .. import config
from ..sarvam import consult, director
from ..sarvam.client import ARTIST, CLEF, STILL_MODELS
from ..shared import effect, face, formats, light, motion
from ..shared.cues import LOCAL, reading
from ..shared.formats import CATALOGUE, full_shot
from ..shared.job import focus, takes, together
from ..shared.tension import TITLES as TENSIONS
from ..shared.view import TITLES, in_words as camera_in_words, nearest, possible, settle, tidy
from ..voice.takes import make_take, said
from .build import image_png
from .consult import scores
from .idea import SpeakButton
from .scene import Theatre
from .steps import in_words
from .timeline import Timeline, clips
from .blocking import Blocking
from .story import Story
from .told import happens
from . import techniques
from .ui import ICONS, AutoLengthen, Page, Panel, TextBox, button, choose, combo, form, label, offer, row, set_slider, slider

INSPECTOR = 424  # width of the fields beside the picture


def review_image(store, shot_id):
    picture, fresh = store.picture(shot_id)
    if not picture or not fresh or not store.folder:
        raise ValueError("Draw this shot first to review the current picture.")
    path = picture.resolve()
    root = (store.folder / "render" / "out").resolve()
    if not root.is_relative_to(store.folder.resolve()) or not path.is_relative_to(root) or path.suffix.lower() != ".png":
        raise ValueError("Choose a rendered PNG from this project.")
    image = QImage(str(path), "PNG")
    return image_png(image)


def names(group):
    return [(key, item["label"]) for key, item in CATALOGUE[group].items()]


def title_of(group, key):
    return (formats.menu() if group == "moves" else CATALOGUE[group]).get(key, {}).get("label", str(key))


def spin(low, high, changed):
    made = QDoubleSpinBox()
    made.setDecimals(4)
    made.setRange(low, high)
    made.setSingleStep(0.25)
    made.setSuffix(" s")
    made.setKeyboardTracking(False)
    made.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    made.wheelEvent = lambda event: event.ignore()
    made.valueChanged.connect(lambda _: changed())
    return made


def set_spin(widget, value):
    with QSignalBlocker(widget):
        widget.setValue(value)


def filmed(project, shot, line):
    """How a shot is filmed: a sentence for a camera in words, or the name of a simple one."""
    if "view" not in shot:
        return title_of("cameras", shot["camera"])
    people = {c["id"]: c["name"] for c in project["characters"]}
    lead = focus(shot, line, project["characters"])[0]
    others = [people[i] for i in formats.visible_ids(shot, project["characters"]) if i != lead and i in people]
    return camera_in_words(shot["view"], people.get(lead, "the one"), others[0] if len(others) == 1 else "the other one")


def feelings(project, shots):
    """What people feel in these pictures, one line for each feeling."""
    people = {c["id"]: c["name"] for c in project["characters"]}
    return "\n".join(dict.fromkeys(face.sentence(row, people.get(row["who"], row["who"])) for one in shots for row in one.get("faces", ())))


def describe(project, shots, line):
    """One shot, or all pictures of one action, in words, as (label, value) pairs. Used to show what a proposed change would do."""
    people, shot, pictures = {c["id"]: c["name"] for c in project["characters"]}, shots[0], [filmed(project, one, line) for one in shots]
    frames, _, acts, _ = takes(shots)[shot["id"]]
    seconds = shot["seconds"] if len(shots) == 1 else round(frames / formats.FPS, 2)
    actions = [f"{people.get(a['who'], a['who'])}: {title_of('moves', a['move'])} at {round(a['start'], 2):g} s" for a in acts]
    said_as = [("Words", line["text"]), ("Direction", title_of("directions", line["direction"])),
               ("Sound", title_of("sounds", line["sound"]) if line["sound"] else "None")] if line else []
    return [*said_as, ("Length", f"{seconds:g} s"), ("Camera", pictures[0] if len(shots) == 1 else "\n".join(f"{n}. {text}" for n, text in enumerate(pictures, 1))), ("Strength", f"{shot['strength']:.0%}"),
            ("Action", ", ".join(actions) or "None"), ("Effects", ", ".join(title_of("effects", e) for e in shot["effects"]) or "None"),
            *([("Light", "\n".join(dict.fromkeys(light.sentence(one.get("light")) for one in shots)))] if any(one.get("light") for one in shots) else []),
            *([("Faces", feelings(project, shots))] if any(one.get("faces") for one in shots) else []),
            *([("Made for this film", "\n".join(dict.fromkeys(effect.sentence(row["effect"]) for one in shots for row in one.get("shows", ()))))] if any(one.get("shows") for one in shots) else [])]


class ShotsPage(Page):
    def __init__(self, app):
        super().__init__(app, None)
        self.tools = row(button("Add a shot", self.add_shot), button("Delete", self.delete_shot, tip="Deletes the chosen shot. Undo brings it back"),
                         button("Draw all pictures", lambda: self.stills(None), tip="Blender draws one picture for each shot. It takes a few seconds"))
        title = label("Shots", "title", wrap=False)
        self.outer.addWidget(row(title, self.tools, stretch=title))
        self.selected, self._filling = None, False
        self.problems = label("", "warning")
        self.outer.addWidget(self.problems)
        self.empty = label("The shots come from the script. Write one on the Idea screen first, or open a sample from the File menu.", "soft")
        self.outer.addWidget(self.empty)

        self.list = Timeline()
        self.list.picked.connect(self.pick)
        self.list.resized.connect(self.stretch)
        self.list.opened.connect(self.play_from)
        self.stage = Theatre()
        self.stage.player.positionChanged.connect(self.follow)
        self.stage.player.playbackStateChanged.connect(lambda _: self.show_playing())
        self.old = label("", "soft")
        self.watch = button("Play from here", self.play_or_pause, icon="play")
        self.draw_one = button("Draw this shot", lambda: self.stills([self.selected]))
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(self.stage, 1)
        left.addWidget(row(self.watch, self.draw_one, self.old, stretch=self.old))
        area, self.column = self.scrolling()
        area.setMinimumWidth(INSPECTOR)
        top = QHBoxLayout()
        top.setSpacing(16)
        top.addLayout(left, 3)
        top.addWidget(area, 2)
        whole = QVBoxLayout()
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(12)
        whole.addLayout(top, 1)
        whole.addWidget(self.list)
        self.body = QWidget()
        self.body.setLayout(whole)
        self.outer.addWidget(self.body, 1)

        self.player, self.output = QMediaPlayer(self), QAudioOutput(self)
        self.player.setAudioOutput(self.output)
        self._story_panel()
        self._line_panel()
        self._ask_panel()
        self._camera_panel()
        self._faces_panel()
        self._light_panel()
        self._picture_panel()
        self.column.addStretch(1)

    # --- building the editor ---

    def _story_panel(self):
        """What the audience sees in this shot, and what the quick drawings have found in it."""
        self.story_panel = Panel("What happens")
        self.level, self.happens, self.found = label("", "strong"), label(""), label("", "soft")
        self.restore = button("Film it as it was", self.as_it_was, tip="Takes back the correction. This shot is not corrected by itself again")
        self.story_panel.add(self.level, self.happens, self.found, row(self.restore))
        self.column.addWidget(self.story_panel)

    def as_it_was(self):
        self.after(self.app.store.without_advice(self.selected))

    def _line_panel(self):
        self.line_panel = Panel("Line")
        self.words = TextBox(72, speech=True)
        self.words.setAccessibleName("Words of the line")
        self.words.left.connect(self.push_line)
        self.meaning = QLineEdit()
        self.meaning.editingFinished.connect(self.push_line)
        self.who = combo([], self.push_line)
        self.direction = combo(names("directions"), self.push_direction)
        self.sound = combo([(None, "None"), *names("sounds")], self.push_line)
        self.sound.setToolTip("Adds a sound before the words, such as a laugh or a growl. For a sound alone, type it in the words field: [laugh], [cry], [gasp], [sigh], [scream] or [growl].")
        fields = form()
        fields.addRow("Speaker", self.who)
        fields.addRow("Direction", self.direction)
        fields.addRow("Sound", self.sound)
        fields.addRow("Meaning", self.meaning)
        self.line_panel.add(self.words)
        self.line_panel.box.addLayout(fields)
        self.make = button("Make a new version", self.retake)
        self.takes = QVBoxLayout()
        self.takes.setSpacing(6)
        self.line_panel.add(row(self.make))
        self.line_panel.box.addLayout(self.takes)
        self.archived = QVBoxLayout()
        self.line_panel.box.addLayout(self.archived)
        self.too_long = label("", "warning")
        self.lengthen = button("Make the shot longer", self.make_longer)
        self.auto_lengthen = AutoLengthen(self.app)
        self.line_panel.add(self.too_long, row(self.lengthen), self.auto_lengthen)
        self.column.addWidget(self.line_panel)

    def _ask_panel(self):
        panel = Panel("Ask Sarvam for a change")
        self.wish = QLineEdit()
        self.wish.setPlaceholderText("Make this the big moment of the film")
        self.wish.setAccessibleName("The change you want")
        self.wish.returnPressed.connect(self.ask)
        self.speak = SpeakButton(self.app, self.wish.setText, "Speak")
        self.propose = button("Propose", self.ask)
        panel.add(label("You see the change before anything happens.", "soft"), row(self.wish, self.speak.button, self.propose, stretch=self.wish), self.speak.meter)
        self.reviewer = combo([*STILL_MODELS.items(), (CLEF, "Clef · frame checks"), ("compare", "Clef · compare previous")])
        self.reviewer.setAccessibleName("Still reviewer")
        self.review = button("Review still", self.review_still, tip="Preview and confirm the frames to send")
        panel.add(row(self.reviewer, self.review, stretch=self.reviewer))
        self.column.addWidget(panel)

    def review_still(self):
        self.commit()
        store, shot_id = self.app.store, self.selected
        project = store.project
        model, title = self.reviewer.currentData(), self.reviewer.currentText()
        try:
            image = review_image(store, shot_id)
            pictures = [image]
            if model == "compare":
                index = [s["id"] for s in project["shots"]].index(shot_id)
                if not index:
                    raise ValueError("Choose a shot with a previous picture to compare.")
                pictures.insert(0, review_image(store, project["shots"][index - 1]["id"]))
        except (ValueError, OSError) as error:
            return self.app.fail(str(error))
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Review still")
        subject = "the previous and current frames" if len(pictures) == 2 else "this frame"
        dialog.setText(f"Send {subject} to Sarvam ({title})? This uses credits. No script or audio is sent.")
        if len(pictures) == 2:
            preview = QPixmap(480, 160)
            preview.fill(Qt.GlobalColor.black)
            painter = QPainter(preview)
            for n, data in enumerate(pictures):
                frame = QPixmap.fromImage(QImage.fromData(data)).scaled(240, 160, Qt.AspectRatioMode.KeepAspectRatio)
                painter.drawPixmap(n * 240, 0, frame)
            painter.end()
        else:
            preview = QPixmap.fromImage(QImage.fromData(image)).scaled(280, 280, Qt.AspectRatioMode.KeepAspectRatio,
                                                                      Qt.TransformationMode.SmoothTransformation)
        dialog.setIconPixmap(preview)
        dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if dialog.exec() != QMessageBox.StandardButton.Yes:
            return

        def ask(tell):
            api = self.app.sarvam()
            if model in (CLEF, "compare"):
                return consult.check_still(api, pictures)
            if model == ARTIST:
                return director.review_still(api, image)
            return director.review_still(api, image, model)

        def done(review):
            if self.app.store.project is not project or self.selected != shot_id:
                return self.app.say("Shot changed. The review was discarded.")
            if model in (CLEF, "compare"):
                return scores(self, title, review)
            message = QMessageBox(self)
            message.setWindowTitle(f"{title} still review")
            message.setTextFormat(Qt.TextFormat.PlainText)
            message.setText(f"{review['observation']}\n\n{review['suggestion']}\n\nCopy the suggestion into the change field?")
            message.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if message.exec() == QMessageBox.StandardButton.Yes:
                self.wish.setText(review["suggestion"])

        self.app.run("Reviewing the still", ask, done)

    def _camera_panel(self):
        """A directed shot is filmed as words say. Blender looks for the best place that fits them."""
        self.camera_panel = Panel("Camera")
        self.sentence, self.no_place = label("", "soft"), label("", "warning")
        self.view, self.whom, fields = {}, combo([], self.push_whom), form()
        for key, title in TITLES.items():
            self.view[key] = combo([], lambda key=key: self.push_view(key))
            fields.addRow(title, self.view[key])
            if key == "show":
                fields.addRow("Who", self.whom)
        self.whom_row = (fields, self.whom)
        self.camera_panel.add(self.sentence, self.no_place)
        self.camera_panel.box.addLayout(fields)
        self.column.addWidget(self.camera_panel)

    def _faces_panel(self):
        """What everybody in this picture feels. The renderer has a face for every word."""
        self.faces_panel = Panel("Faces")
        self.faces = QVBoxLayout()
        self.faces.setSpacing(8)
        self.faces_panel.box.addLayout(self.faces)
        self.column.addWidget(self.faces_panel)

    def push_face(self, row_, feels=None, sign=None):
        """row_: the feeling that changes. It changes in every picture of the same action."""
        if self._filling or not self.shot:
            return
        new = {**row_, **({"feels": feels} if feels else {}), **({"more": face.tidy([sign] if sign else [])} if sign is not None else {})}
        if new != row_:
            self.after(self.app.store.feel(self.selected, row_["who"], new["feels"], new["more"], row_.get("start")))

    def _light_panel(self):
        """The place gives every shot its light. Here one picture can differ from it."""
        self.light_panel = Panel("Light and focus")
        self.light, fields = {}, form()
        for key, title in light.TITLES.items():
            self.light[key] = combo([(word, text[0].upper() + text[1:]) for word, text in light.MENU[key].items()], lambda key=key: self.push_light(key))
            fields.addRow(title, self.light[key])
        self.focus_row = (fields, self.light["focus"])
        self.light_panel.box.addLayout(fields)
        self.column.addWidget(self.light_panel)

    def _picture_panel(self):
        panel = Panel("Picture")
        panel.add(row(button("Save technique…", lambda: techniques.library(self, True)),
                      button("Use technique…", lambda: techniques.library(self, False))))
        self.search_moves = button("Search techniques online…", lambda: techniques.library(self, False, search=True))
        panel.add(row(self.search_moves))
        self.camera = combo(names("cameras"), self.push_shot)
        self.seconds = spin(formats.SHORTEST, formats.MAX_SHOT, self.push_shot)
        self.line_start = spin(0, formats.MAX_SHOT, self.push_shot)
        self.strength = slider(0, 1, self.push_shot)
        fields = form()
        fields.addRow("Camera", self.camera)
        fields.addRow("Length", self.seconds)
        self.camera_row = (fields, self.camera)
        fields.addRow("Line starts at", self.line_start)
        fields.addRow("Strength", self.strength)
        self.strength.setToolTip("How strongly the line is acted")
        self.start_row = (fields, self.line_start)
        self.only_the_cut = label("The next shot goes on with the same action, so a new length only moves the cut.", "soft")
        panel.box.addLayout(fields)
        panel.add(self.only_the_cut)
        panel.add(button("Story continuity…", self.story), button("Cast, positions and camera…", self.blocking), label("Action", "heading"))
        self.actions = QVBoxLayout()
        self.actions.setSpacing(6)
        panel.box.addLayout(self.actions)
        panel.add(row(button("Add an action", self.add_action)), label("Effects", "heading"))
        grid, self.effects = QGridLayout(), {}
        for number, (key, text) in enumerate(names("effects")):
            self.effects[key] = QCheckBox(text)
            self.effects[key].clicked.connect(lambda _: self.push_shot())
            grid.addWidget(self.effects[key], number // 2, number % 2)
        panel.box.addLayout(grid)
        self.own_heading, self.own_effects = label("Made for this film", "heading"), QVBoxLayout()
        self.own_effects.setSpacing(6)
        panel.add(self.own_heading)
        panel.box.addLayout(self.own_effects)
        panel.add(button("Sound effects…", self.edit_effects))
        self.column.addWidget(panel)

    def edit_effects(self):
        if not self.shot:
            return
        from .sound_editor import SoundEditor
        value = self.shot.get("sfx", {})
        editor = SoundEditor(self, formats.shot_frames(self.shot), value)
        if editor.exec() and editor.value() != value:
            self.after(self.app.store.change_shot(self.selected, sfx=editor.value()))

    # --- the shot being edited ---

    @property
    def shot(self):
        found = self.app.store.shot(self.selected)
        return full_shot(found) if found else None

    @property
    def line(self):
        return self.app.store.line(self.shot["line"]) if self.shot and self.shot["line"] else None

    def pick(self, number):
        shots = self.app.store.project["shots"]
        if 0 <= number < len(shots) and not self._filling:
            self.commit()
            self.stage.player.pause()
            self.selected = shots[number]["id"]
            self.fill()

    def select(self, shot_id):
        """Open one shot from somewhere else in the app."""
        ids = [s["id"] for s in self.app.store.project["shots"]]
        if shot_id in ids:
            self.list.setCurrentRow(ids.index(shot_id))

    def commit(self):
        """Text that is still being typed is saved before anything else happens."""
        if self.line and self.words.hasFocus():
            self.push_line()

    def after(self, changed):
        if changed:
            self.app.refresh()

    def push_shot(self):
        if self._filling or not self.shot:
            return
        simple = {} if "view" in self.shot else {"camera": self.camera.currentData()}
        self.after(self.app.store.change_shot(
            self.selected, **simple, seconds=round(self.seconds.value(), 4), line_start=round(self.line_start.value(), 4),
            strength=self.strength.value() / 100, effects=[k for k, box in self.effects.items() if box.isChecked()]))

    def push_view(self, key):
        """One word was changed. Words that contradict it change with it."""
        if self._filling or not self.shot:
            return
        people = len(formats.visible_ids(self.shot, self.app.store.project["characters"]))
        view = settle({**tidy(self.shot["view"], people), key: self.view[key].currentData()}, key, people)
        self.app.store.leave(self.selected)
        self.after(self.app.store.change_shot(self.selected, view=view, camera=nearest(view)))

    def push_light(self, key):
        if not self._filling and self.shot:
            self.app.store.leave(self.selected)
            self.after(self.app.store.light_shot(self.selected, light.tidy({**self.shot.get("light", {}), key: self.light[key].currentData()})))

    def push_whom(self):
        if not self._filling and self.shot:
            self.app.store.leave(self.selected)
            self.after(self.app.store.change_shot(self.selected, focus_on=self.whom.currentData()))

    def push_line(self):
        if self._filling or not self.line:
            return
        sound = self.sound.currentData()
        text = self.words.toPlainText().strip() or (f"[{sound}]" if sound in LOCAL else self.line["text"])
        project = director.change_line(self.app.store.project, self.line["id"], text=text, meaning=self.meaning.text().strip(), who=self.who.currentData(),
                                       direction=self.direction.currentData(), sound=sound)
        self.after(self.app.store.apply(project))

    def push_direction(self):
        """One choice sets the voice, face, body and camera together. The camera can be changed again afterwards. A camera in words stays as it is."""
        if self._filling or not self.line:
            return
        new, old = CATALOGUE["directions"][self.direction.currentData()], CATALOGUE["directions"].get(self.line["direction"], {"effects": []})
        project = director.change_line(self.app.store.project, self.line["id"], direction=self.direction.currentData())
        effects = [e for e in self.shot["effects"] if e not in old["effects"]]
        effects += [e for e in new["effects"] if e not in effects]
        project["shots"] = [{**s, **({} if "view" in s else {"camera": new["camera"]}), "effects": effects} if s["id"] == self.selected else s for s in project["shots"]]
        self.after(self.app.store.apply(project))

    def story(self):
        self.commit()
        Story(self).exec()
        self.app.refresh()

    def blocking(self):
        self.commit()
        dialog = Blocking(self, self.app.store.project, self.shot)
        if dialog.exec():
            self.after(self.app.store.apply(dialog.project))

    def add_action(self):
        people = formats.visible_ids(self.shot, self.app.store.project["characters"])
        directed = {"how": {}} if "begins" in self.shot else {}
        self.after(self.app.store.change_shot(self.selected, actions=[*self.shot["actions"], {"who": people[0], "move": "look" if directed else "guard", "start": 0, "target": None, **directed}]))

    def change_action(self, number, **values):
        actions = [dict(a) for a in self.shot["actions"]]
        manner = values.pop("manner", None)
        if manner is not None:
            values["how"] = {**{k: v for k, v in actions[number]["how"].items() if k != "manner"}, **({"manner": manner} if manner else {})}
        elif "move" in values and "how" in actions[number]:  # another action takes its own time and goes its own way
            values["how"] = {k: v for k, v in actions[number]["how"].items() if k in ("manner", "to")}
        actions[number].update(values)
        others = [i for i in formats.visible_ids(self.shot, self.app.store.project["characters"]) if i != actions[number]["who"]]
        aimed = _aimed(actions[number]["move"])
        if actions[number].get("target") not in others or not aimed:
            actions[number]["target"] = others[0] if aimed and others else None
        self.after(self.app.store.change_shot(self.selected, actions=actions))

    def move_action(self, number, start):
        """Saved without redrawing, so the field keeps the focus while the user steps through values."""
        actions = [{**a, "start": start} if n == number else a for n, a in enumerate(self.shot["actions"])]
        self.app.store.change_shot(self.selected, actions=actions)
        self.app.show_state()
        self.show_problems()

    def remove_action(self, number):
        self.after(self.app.store.change_shot(self.selected, actions=[a for n, a in enumerate(self.shot["actions"]) if n != number]))

    def add_shot(self):
        project = self.app.store.project
        if not project["characters"]:
            return self.app.fail("Write a script first.")
        taken, number = {s["id"] for s in project["shots"]}, 1
        while f"shot_{number:02}" in taken:
            number += 1
        new = {**full_shot({}), "id": f"shot_{number:02}", "seconds": 2.0, "camera": "wide_two", **({"faces": []} if any("faces" in s for s in project["shots"]) else {})}
        at = next((n + 1 for n, s in enumerate(project["shots"]) if s["id"] == self.selected), len(project["shots"]))
        while at < len(project["shots"]) and project["shots"][at].get("goes_on") is not None:  # never in the middle of an action
            at += 1
        self.selected = new["id"]
        self.after(self.app.store.apply_shots([*project["shots"][:at], new, *project["shots"][at:]]))

    def delete_shot(self):
        project = self.app.store.project
        if not self.shot:
            return
        if len(project["shots"]) == 1:
            return self.app.fail("A film needs at least one shot.")
        line, later = self.shot["line"], self.app.store.next_picture(self.selected)
        gone, self.selected = self.selected, later and later["id"]
        self.app.store.delete_shot(gone)
        self.app.refresh()
        self.app.say("Shot deleted" + (" together with its line" if line else "") + (". The next shot now shows this part of the action" if later else "") + ". Undo brings it back.")

    # --- voice ---

    def retake(self):
        self.commit()
        store, line = self.app.store, self.line
        line_id = line["id"]
        project, folder = store.project, store.place()

        def done(take):
            if not store.add_take(line_id, take):
                self.app.say("The line changed while its voice was being made, so that version was not used.")
            self.app.refresh()

        self.app.run("Making the voice", lambda tell: make_take(self.app.voice_service(line), folder, project, line_id), done)

    def play(self, take):
        self.player.setSource(QUrl.fromLocalFile(str(self.app.store.place() / take["file"])))
        self.player.play()

    def make_longer(self):
        for shot, _, needed in formats.check_speech_fits(self.app.store.project):
            if shot == self.selected:
                self.after(self.app.store.lengthen_shot(shot, needed))

    # --- changes proposed by Sarvam ---

    def ask(self):
        self.commit()
        wish, shot_id, project = self.wish.text().strip(), self.selected, self.app.store.project
        if not wish or not shot_id:
            return self.app.fail("Write what should change in this shot.")

        def work(tell):
            try:
                return director.propose_edit(self.app.sarvam(), project, shot_id, wish)
            except director.PlanError as error:
                raise RuntimeError(f"This change did not work out:\n{error}") from None

        def done(edit):
            if self.app.store.project is not project:
                return self.app.fail("The project changed in the meantime. Ask again.")
            if self.approve(project, edit):
                self.app.store.apply(director.apply_edit(project, edit))
                self.app.store.leave(*(one["id"] for one in edit.get("shots") or [edit["shot"]]))  # this is how the user wants it
                self.wish.clear()
                self.app.refresh()

        self.app.run("Planning the shot change", work, done)

    def approve(self, project, edit):
        new = edit.get("shots") or [edit["shot"]]
        old = [full_shot(s) for s in project["shots"] if s["id"] in (together(project["shots"], new[0]["id"]) if "shots" in edit else [new[0]["id"]])]
        line = next((l for l in project["lines"] if l["id"] in [s["line"] for s in old]), None)
        before, after = describe(project, old, line), describe(project, new, {**line, **edit["new_line"]} if edit["new_line"] else line)
        changes = [(name, *_only_changed(was, becomes)) for (name, was), (_, becomes) in zip(before, after) if was != becomes]
        window, wide = QDialog(self), 720
        window.setWindowTitle("Apply this change?")
        window.setMinimumWidth(560)
        layout = QVBoxLayout(window)
        layout.addWidget(label(edit["summary"], "heading"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        for column, text in enumerate(("", "Now", "New")):
            grid.addWidget(label(text, "soft"), 0, column)
        for number, change in enumerate(changes, 1):
            for column, text in enumerate(change):
                grid.addWidget(label(text), number, column, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        layout.addLayout(grid)
        if edit["new_line"] and line.get("take"):
            layout.addWidget(label("This line will need a new voice.", "warning"))
        choices = QDialogButtonBox()
        choices.addButton("Apply", QDialogButtonBox.ButtonRole.AcceptRole).setProperty("role", "main")
        choices.addButton("Discard", QDialogButtonBox.ButtonRole.RejectRole)
        choices.accepted.connect(window.accept)
        choices.rejected.connect(window.reject)
        layout.addWidget(choices)
        window.resize(wide, max(layout.sizeHint().height(), layout.heightForWidth(wide)))  # long texts need more lines
        return window.exec() == QDialog.DialogCode.Accepted

    def stills(self, shots):
        self.commit()
        self.app.start_render("still", shots, "Blender is drawing stills", lambda: None)

    # --- showing the project ---

    def refresh(self):
        project = self.app.store.project
        shots, has = project["shots"], bool(project["shots"])
        self.empty.setVisible(not has)
        self.body.setVisible(has)
        self.tools.setVisible(has)
        self.show_problems()
        if not has:
            return
        ids = [s["id"] for s in shots]
        if self.selected not in ids:
            self.selected = ids[0]
        self._filling = True
        try:
            self.list.put(clips(self.app.store), ids.index(self.selected))
        finally:
            self._filling = False
        self.fill()

    def show_problems(self):
        problems = self.app.store.problems()
        self.problems.setVisible(bool(problems))
        self.problems.setText("Before this film can be rendered:\n" + "\n".join(f"\u2022 {in_words(self.app.store.project, p)}" for p in problems[:6]) + (f"\nand {len(problems) - 6} more" if len(problems) > 6 else ""))

    def fill(self):
        shot, line, project = self.shot, self.line, self.app.store.project
        self._filling = True
        try:
            self._fill_still(shot)
            self._fill_story(shot, project)
            self._fill_camera(shot, line, project)
            self._fill_faces(shot, project)
            self._fill_light(shot, project)
            self.seconds.setMaximum(formats.MAX_DIALOGUE if line else formats.MAX_SHOT)
            self.line_start.setMaximum(max(formats.MAX_SHOT, shot["seconds"]))
            set_spin(self.seconds, shot["seconds"])
            self.only_the_cut.setVisible(self.app.store.next_picture(shot["id"]) is not None)
            set_spin(self.line_start, shot["line_start"])
            set_slider(self.strength, shot["strength"])
            fields, field = self.start_row
            fields.setRowVisible(field, line is not None)
            for key, box in self.effects.items():
                box.setChecked(key in shot["effects"])
            self._fill_actions(shot, project)
            self.line_panel.setVisible(line is not None)
            if line:
                if not self.words.hasFocus():
                    self.words.show_text(line["text"])
                if not self.meaning.hasFocus():
                    self.meaning.setText(line["meaning"])
                self.who.clear()
                for person in project["characters"]:
                    self.who.addItem(person["name"], person["id"])
                choose(self.who, line["who"])
                choose(self.direction, line["direction"])
                choose(self.sound, line["sound"])
                self._fill_takes(line)
        finally:
            self._filling = False
        self.make.setEnabled(not self.app.worker.busy)
        self.propose.setEnabled(not self.app.worker.busy)

    def _fill_story(self, shot, project):
        words, corrected = self.app.store.advice().get(shot["id"], ("", False))
        self.level.setVisible(bool(shot.get("tension")))
        self.level.setText(TENSIONS.get(shot.get("tension"), ""))
        self.happens.setText(happens(project, shot["id"]))
        self.found.setVisible(bool(words))
        self.found.setText(f"The quick drawing was weak: {words}. So this shot is filmed in another way now." if corrected else f"The quick drawing is weak: {words}. You can choose other words for the camera below." if words else "")
        self.restore.setVisible(corrected)

    def _fill_camera(self, shot, line, project):
        words, (fields, field) = "view" in shot, self.camera_row
        fields.setRowVisible(field, not words)
        self.camera_panel.setVisible(words)
        choose(self.camera, shot["camera"])
        if not words:
            return
        people = [(c["id"], c["name"]) for c in project["characters"] if c["id"] in formats.visible_ids(shot, project["characters"])]
        for key, word in tidy(shot["view"], len(people)).items():
            offer(self.view[key], [(one, text[0].upper() + text[1:]) for one, text in possible(key, len(people)).items()])
            choose(self.view[key], word)
        offer(self.whom, people)
        choose(self.whom, focus(shot, line, project["characters"])[0])
        fields, field = self.whom_row
        fields.setRowVisible(field, len(people) > 1)
        self.sentence.setText(filmed(project, shot, line) + ".")
        note = self.app.store.camera_note(shot["id"])
        self.no_place.setVisible(bool(note))
        self.no_place.setText(note or "")

    def _fill_faces(self, shot, project):
        """One line for everybody at the start of the picture, and one more for every feeling that comes during it."""
        self.faces_panel.setVisible("faces" in shot)
        _clear(self.faces)
        if "faces" not in shot:
            return
        words = [(word, face.title(word).capitalize()) for word in face.FEELS]
        signs = [("", "Nothing more"), *((word, face.title(word).capitalize()) for word in (*face.MORE, *face.COMIC))]
        for person in project["characters"]:
            if person["id"] not in formats.visible_ids(shot, project["characters"]):
                continue
            for one in [r for r in shot["faces"] if r["who"] == person["id"]] or [{"who": person["id"], "feels": "", "more": []}]:
                feels, more = combo(([] if one["feels"] else [("", "As the body does")]) + words), combo(signs)
                choose(feels, one["feels"])
                choose(more, one["more"][0] if one["more"] else "")
                feels.setToolTip("\n".join(f"{face.title(word).capitalize()}: {text}" for word, text in face.FEELS.items() if text))
                more.setToolTip("\n".join(f"{face.title(word).capitalize()}: {text}" for word, text in (*face.MORE.items(), *face.COMIC.items())))
                feels.activated.connect(lambda _, one=one, box=feels: box.currentData() and self.push_face(one, feels=box.currentData()))
                more.activated.connect(lambda _, one=one, box=more: self.push_face(one, sign=box.currentData()))
                more.setEnabled(bool(one["feels"]))
                name = label(person["name"] + (f", from {one['start']:.1f} s" if one.get("start", 0) > 0 else ""))
                feels.setAccessibleName(f"What {person['name']} feels")
                more.setAccessibleName(f"What else the face of {person['name']} shows")
                self.faces.addWidget(name)
                self.faces.addWidget(row(feels, more, stretch=more))

    def _fill_light(self, shot, project):
        placed, shown = "place" in project.get("setting", {}), shot.get("shows", [])
        self.light_panel.setVisible(placed)
        for key, box in self.light.items():
            choose(box, {**light.PLAIN, **shot.get("light", {})}[key])
        fields, field = self.focus_row
        fields.setRowVisible(field, "view" in shot)
        _clear(self.own_effects)
        self.own_heading.setVisible(bool(shown))
        for number, one in enumerate(shown):
            remove = button("Remove", lambda n=number: self.after(self.app.store.without_effect(shot["id"], n)), tip="From every picture of this action. Undo brings it back")
            remove.setAccessibleName(f"Remove {one['effect']['name']}")
            words = label(effect.sentence(one["effect"]))
            self.own_effects.addWidget(row(words, remove, stretch=words))

    # --- the picture, or the film itself when it is up to date ---

    def start_of(self, shot_id):
        """Where a shot starts in the film, in milliseconds."""
        shots = self.app.store.project["shots"]
        return round(1000 * sum(s["seconds"] for s in shots[:[s["id"] for s in shots].index(shot_id)]))

    def _fill_still(self, shot):
        picture, fresh = self.app.store.picture(shot["id"])
        ready = self.app.store.film_is_current() and not self.app.worker.busy
        if not (ready and self.stage.playing):
            self.stage.put(picture, "" if picture else "No picture of this shot yet")
            self.list.play_head(None)
        self.watch.setVisible(ready)
        self.draw_one.setText("Draw it again" if picture else "Draw this shot")
        self.draw_one.setVisible(not fresh)
        self.draw_one.setEnabled(not self.app.worker.busy)
        enabled = config.settings().get("studio_models", True)
        self.reviewer.setVisible(enabled)
        self.review.setVisible(enabled)
        self.search_moves.setVisible(enabled)
        self.search_moves.setEnabled(not self.app.worker.busy)
        self.review.setEnabled(bool(picture and fresh and not self.app.worker.busy))
        self.old.setText("" if fresh or not picture else "This picture is older than your last change.")

    def play_from(self, number):
        if self.watch.isVisible():
            self.list.setCurrentRow(number)
            self.stage.load(self.app.store.film(), self.start_of(self.selected))
            self.stage.player.play()

    def play_or_pause(self):
        self.stage.player.pause() if self.stage.playing else self.play_from(self.list.currentRow())

    def show_playing(self):
        self.watch.setText("Pause" if self.stage.playing else "Play from here")
        self.watch.setIcon(QIcon(str(ICONS / ("pause.svg" if self.stage.playing else "play.svg"))))

    def follow(self, milliseconds):
        if self.stage.film:
            self.list.play_head(milliseconds / 1000)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.stage.player.pause()

    def stretch(self, number, seconds):
        """The end of a shot was dragged on the film strip."""
        self.commit()
        self.selected = self.app.store.project["shots"][number]["id"]
        self.after(self.app.store.change_shot(self.selected, seconds=seconds))

    def _fill_actions(self, shot, project):
        _clear(self.actions)
        people = [(c["id"], c["name"]) for c in project["characters"] if c["id"] in formats.visible_ids(shot, project["characters"])]
        for number, action in enumerate(shot["actions"]):
            who = combo(people)
            choose(who, action["who"])
            who.activated.connect(lambda _, n=number, w=who: self.change_action(n, who=w.currentData()))
            words = formats.menu() if "how" in action else formats.CATALOGUE["moves"]
            move = combo(sorted(((key, item["label"]) for key, item in words.items()), key=lambda pair: pair[1]))
            choose(move, action["move"])
            move.activated.connect(lambda _, n=number, m=move: self.change_action(n, move=m.currentData()))
            start = spin(0, max(formats.MAX_SHOT, shot["seconds"]), lambda: None)
            set_spin(start, action["start"])
            start.valueChanged.connect(lambda value, n=number: self.move_action(n, round(value, 4)))
            for widget, name in ((who, "Who"), (move, "Move"), (start, "Start")):
                widget.setAccessibleName(f"{name}, action {number + 1}")
            start.setMaximumWidth(92)
            remove = button("\u00d7", lambda n=number: self.remove_action(n), tip="Remove this move")
            remove.setAccessibleName(f"Remove action {number + 1}")
            remove.setFixedWidth(36)
            self.actions.addWidget(row(who, move, start, remove, stretch=move))
            if "how" in action:
                manner = combo([("", "As usual"), *((name, name.capitalize()) for name in motion.MANNERS)])
                choose(manner, action["how"].get("manner", ""))
                manner.activated.connect(lambda _, n=number, w=manner: self.change_action(n, manner=w.currentData()))
                manner.setAccessibleName(f"How, action {number + 1}")
                self.actions.addWidget(row(label("How"), manner, stretch=manner))
            if _aimed(action["move"]) or action.get("target"):
                partner = combo([(i, name) for i, name in people if i != action["who"]])
                choose(partner, action.get("target"))
                partner.activated.connect(lambda _, n=number, w=partner: self.change_action(n, target=w.currentData()))
                self.actions.addWidget(row(label("Target"), partner, stretch=partner))

    def _fill_takes(self, line):
        self.auto_lengthen.refresh()
        _clear(self.takes)
        _clear(self.archived)
        delivery = reading(line)
        current = [t for t in line.get("takes", []) if t.get("said", said(line)) == said(line) and t.get("effect") == delivery.effect]
        for number, take in enumerate(current, 1):
            check = take.get("check") or {}
            verdict = {True: "words match", False: "check the words: Saaras heard “%s”" % check.get("heard"), None: "words not checked"}[check.get("ok")]
            if delivery.effect:
                verdict = f"Local {delivery.effect}" + (f" · {verdict}" if delivery.words else "")
            used = take["id"] == line.get("take")
            text = label(f"Version {number}, {take['seconds']:.1f} s, {verdict}", "warning" if check.get("ok") is False else "soft")
            use = button("In use" if used else "Use this", lambda t=take: self.after(self.app.store.use_take(line["id"], t["id"])))
            use.setEnabled(not used)
            self.takes.addWidget(row(button("Play", lambda t=take: self.play(t)), text, use, stretch=text))
        for take in [*line.get("previous_takes", []), *(t for t in line.get("takes", []) if t not in current)]:
            language = take.get("cast", {}).get("language", "")
            self.archived.addWidget(button(f"Play earlier recording · {language} · {take['id']}", lambda t=take: self.play(t)))
        self.make.setText(f"Make {delivery.effect} locally" if not delivery.words else "Make a new version" if current else "Make the voice")
        short = next((need for shot, _, need in formats.check_speech_fits(self.app.store.project) if shot == self.selected), None)
        self.too_long.setVisible(short is not None)
        self.lengthen.setVisible(short is not None and short <= formats.MAX_DIALOGUE)
        if short is not None:
            advice = "Use another version, or make the shot longer." if short <= formats.MAX_DIALOGUE else "Split the line or choose a shorter take."
            self.too_long.setText(f"This version needs {short:.3f} s. The shot is {self.shot['seconds']:g} s. {advice}")


def _only_changed(was, becomes):
    """Two texts of which only the lines that are different are left, if they have the same number of lines."""
    old, new = was.split("\n"), becomes.split("\n")
    if len(old) != len(new) or len(old) == 1:
        return was, becomes
    return tuple("\n".join(line for line, other in zip(*pair) if line != other) for pair in ((old, new), (new, old)))


def _aimed(move):
    """True for an action that is meant for somebody: an attack, or one that touches another person."""
    found = formats.menu().get(move, {})
    return found.get("kind") == "attack" or bool(found.get("partner"))


def _clear(layout):
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget:
            widget.hide()
            widget.deleteLater()
