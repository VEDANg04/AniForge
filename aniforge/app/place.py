"""The place of the film: what stands, grows and hangs there, in words. Everything can be taken away, counted anew, or changed with a sentence."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QSpinBox, QWidget

from ..sarvam import director, set_designer
from ..shared import effect, place
from ..shared.formats import FPS
from ..shared.layout import free_ground, placed, without_things
from ..shared.formats import full_shot
from .ui import Panel, TextBox, button, choose, combo, label, row

COUNTED_IN_WORDS = ("plants", "air")
AMOUNTS = [("one", "one"), ("few", "a few"), ("some", "some"), ("many", "many"), ("carpet", "a carpet")]
HEADINGS = {"buildings": "Buildings", "plants": "Plants", "things": "Things", "own": "Built for this film", "air": "In the air"}


def without(setting, group, number):
    """The setting without one kind of thing."""
    changed = {**setting["place"], group: [row for n, row in enumerate(setting["place"][group]) if n != number]}
    if group == "own" and changed.get("made"):
        changed["made"] = [forms for n, forms in enumerate(changed["made"]) if n != number]
    return {**setting, "place": changed}


def with_count(setting, group, number, value):
    """The setting with another number of one kind of thing."""
    key = "amount" if group in COUNTED_IN_WORDS else "count"
    return {**setting, "place": {**setting["place"], group: [{**row, key: value} if n == number else row for n, row in enumerate(setting["place"][group])]}}


class PlacePanel(Panel):
    def __init__(self, app):
        super().__init__("Place")
        self.app, self.store, self.shown = app, None, None
        self.name, self.picture = label("", "strong"), label("", "soft")
        self.rows = QWidget()
        self.wish = TextBox(68, "What should be different? For example: make it autumn, more lanterns and no scooter. Or describe a new place.")
        self.wish.setAccessibleName("Location direction")
        self.change = button("Change this place", self.change_it, tip="Everything that you do not mention stays as it is")
        self.new = button("Redesign location", self.design_new, tip="A new place from this text. The cast and the script stay")
        self.add(self.name, self.picture, self.wish, row(self.change, self.new), self.rows)

    def refresh(self):
        project = self.app.store.project
        if self.store is not self.app.store:
            self.wish.show_text("")
            self.store = self.app.store
        setting = project.get("setting", {})
        words = setting.get("place")
        art = setting.get("art")
        details = "" if words or not art else f"   ·   {len(setting['layers'])} layers   ·   {FPS // art['hold']} poses/s"
        self.name.setText(setting.get("name", "") + details)
        self.picture.setText(words.get("picture", "") if words else "")
        self.picture.setVisible(bool(words and words.get("picture")))
        for one in (self.change, self.new):
            one.setEnabled(not self.app.worker.busy)
        self.change.setVisible(bool(words))
        if words is not self.shown or words is None:
            self.shown = words
            self._list(words, placed(setting) if words else {})
        self.rows.setEnabled(not self.app.worker.busy)

    def _list(self, words, found):
        """What belongs to the place: its name and where it is, how many there are, why it is there, and a button that takes it away. found: what has a spot."""
        table = QWidget()
        grid = QGridLayout(table)
        grid.setContentsMargins(0, 4, 0, 4)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(0, 2)
        grid.setColumnStretch(1, 3)
        line, group_before = 0, None
        for group, number, sentence, reason in place.words(words) if words else ():
            if group != group_before:
                grid.addWidget(label(HEADINGS[group], "heading"), line, 0, 1, 4)
                line, group_before = line + 1, group
            entry = words[group][number]
            what = sentence.split(":", 1)
            grid.addWidget(label(f"{what[0][:1].upper()}{what[0][1:]}, {effect.PLACED[entry['at']] if group == 'air' else place.WHERE_WORDS[entry['where']]}"), line, 0)
            grid.addWidget(label(reason if group == "air" or (group, number) in found else "There is no room for it, so the film does not show it.", "soft"), line, 1)
            if group in COUNTED_IN_WORDS:
                count = combo([one for one in AMOUNTS if group == "plants" or one[0] in effect.AMOUNTS], lambda g=group, n=number: self.count(g, n))
                choose(count, entry["amount"])
            else:
                count = QSpinBox()
                count.setRange(1, int(place.FIELDS[group]["count"][1]))
                count.setValue(round(entry["count"]))
                count.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                count.wheelEvent = lambda event: event.ignore()
                count.editingFinished.connect(lambda g=group, n=number, box=count: self.count(g, n, box))
            count.setAccessibleName(f"How many: {what[0]}")
            remove = button("Remove", lambda g=group, n=number: self.remove(g, n))
            remove.setAccessibleName(f"Remove {what[0]}")
            grid.addWidget(count, line, 2)
            grid.addWidget(remove, line, 3)
            count.setProperty("kind", group)
            line += 1
        self.box.replaceWidget(self.rows, table)
        self.rows.hide()
        self.rows.deleteLater()
        self.rows = table
        self.rows.setVisible(line > 0)

    def _apply(self, setting):
        self.app.store.apply({**self.app.store.project, "setting": setting})
        self.app.refresh()

    def remove(self, group, number):
        self._apply(without(self.app.store.project["setting"], group, number))
        self.app.say("Taken away. Undo brings it back.")

    def count(self, group, number, box=None):
        setting = self.app.store.project["setting"]
        value = box.value() if box else self.sender_value(group, number)
        if setting["place"][group][number]["amount" if group in COUNTED_IN_WORDS else "count"] != value:
            self._apply(with_count(setting, group, number, value))

    def sender_value(self, group, number):
        """What has just been chosen for a kind of plant, or for what is in the air."""
        boxes = [one for one in self.rows.findChildren(QWidget) if one.property("kind") == group]
        return boxes[number].currentData()

    def _text(self):
        text = self.wish.toPlainText().strip()
        if not text:
            self.app.fail("Describe the new location first." if not self.shown else "Say what should be different first.")
        return text

    def change_it(self):
        text, store = self._text(), self.app.store
        if not text:
            return
        setting, idea = store.project["setting"], store.project["idea"]

        def done(answer):
            if store.project.get("setting") is not setting:
                return self.app.fail("The place changed while Sarvam was working. Try again.")
            new, notes = answer
            self.wish.show_text("")
            self._apply(new)
            self.app.say(" ".join(["The place has changed. Render a still on Shots to see it.", *notes]))
        self.app.run("Changing the place", lambda tell: set_designer.change(self.app.sarvam(), setting, text, idea), done)

    def design_new(self):
        text, store = self._text(), self.app.store
        if not text:
            return

        def design(tell):
            sarvam = self.app.sarvam()
            try:
                setting, notes = set_designer.design(sarvam, text) if sarvam.studio else (None, [])
            except director.PlanError:
                setting, notes = None, ["It could not be described in detail, so it is simple."]
            return setting or director.redesign_location(sarvam, text), notes

        def done(answer):
            setting, notes = answer
            if "place" in setting:
                setting["place"] = {**without_things(setting["place"], store.project.get("things", [])), "free": free_ground([full_shot(shot) for shot in store.project["shots"]])}
            self.wish.show_text("")
            store.apply({**store.project, "setting": setting})
            self.app.refresh()
            self.app.say(" ".join(["Location updated. Render a still on Shots to see it.", *notes]))
        self.app.run("Designing the location", design, done)
