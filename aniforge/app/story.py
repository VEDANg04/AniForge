"""Director review. Only episode approval commits accepted events to series history."""
import json

from PySide6.QtWidgets import QDialog, QLineEdit, QListWidget, QVBoxLayout

from .. import config
from ..sarvam import director, consult
from ..sarvam.client import PRISM
from ..shared import continuity
from .consult import Conversation, confirm_text, scores, search_library
from .ui import button, choose, combo, label, row


class Story(QDialog):
    def __init__(self, page):
        super().__init__(page)
        self.app = page.app
        self.store = page.app.store
        self.shot = page.shot
        self.setWindowTitle("Story continuity")
        self.resize(790, 540)
        layout = QVBoxLayout(self)
        project = self.store.project
        self.when = continuity.time_of(project, self.shot)
        self.actor = combo([(a["id"], a["name"]) for a in project["characters"]], self.refresh)
        if page.line:
            choose(self.actor, page.line["who"])
        elif self.shot["actions"]:
            choose(self.actor, self.shot["actions"][0]["who"])
        self.known, self.pending = QListWidget(), QListWidget()
        self.scope = label()
        layout.addWidget(row(self.scope, self.actor, stretch=self.actor))
        layout.addWidget(self.known)
        if config.settings().get("studio_models", True):
            tools = row(button("Check continuity…", self.check), button("Search memory…", self.search),
                        button("Rehearse dialogue…", self.rehearse))
            tools.setEnabled(bool(project["characters"]) and not self.app.worker.busy)
            layout.addWidget(tools)
        self.kind = combo([(k, k.title()) for k in continuity.KINDS])
        self.topic = QLineEdit()
        self.topic.setPlaceholderText("Topic, e.g. culprit")
        self.value = QLineEdit()
        self.value.setPlaceholderText("What changes for this actor?")
        layout.addWidget(row(self.kind, self.topic, self.value, button("Propose", self.propose), stretch=self.value))
        layout.addWidget(label("For appearance, enter “left eye patch”, “right eye patch” or “both eyes visible”. Use a matching topic to correct a belief.", "soft"))
        layout.addWidget(row(label("Episode suggestions"), button("Ask AI to track events · uses credits", self.track)))
        layout.addWidget(self.pending)
        layout.addWidget(label("Accepted events enter history when you approve the episode in File. Rewriting the scene withdraws suggestions.", "soft"))
        layout.addWidget(row(button("Accept selected", lambda: self.review(True)),
                             button("Reject selected", lambda: self.review(False)), button("Done", self.accept)))
        self.refresh()

    def context(self):
        return consult.perspective(self.store.project, self.shot, self.actor.currentData())

    def rehearse(self):
        Conversation(self, self.app, actor=json.dumps(self.context(), ensure_ascii=False, indent=2)).exec()

    def check(self):
        if self.app.worker.busy:
            return self.app.say_busy()
        project, state = self.store.project, self.context()
        if not (state["dialogue"] or state["moves"]):
            return self.app.fail("Select a character with an action or line in this shot.")
        if not confirm_text(self, PRISM, "Check for hidden knowledge, leaked secrets and conflicting motives. "
                            "This includes the selected actor’s private perspective from approved episodes.",
                            json.dumps(state, ensure_ascii=False, indent=2)):
            return
        self.accept()

        def done(result):
            if self.app.store.project is project:
                scores(self.app, f"Prism · {state['actor']}", result)

        self.app.run("Checking continuity", lambda tell: self.app.sarvam().decide(state, consult.STORY_CHECKS), done)

    def search(self):
        if self.app.worker.busy:
            return self.app.say_busy()
        actor, project = self.actor.currentData(), self.store.project
        entries = consult.memories(project, self.shot, actor)
        if not entries:
            return self.app.fail("This actor has no approved history at this point in the story.")

        def done(order):
            if not self.isVisible() or self.actor.currentData() != actor or self.store.project is not project:
                return
            self.known.clear()
            self.scope.setText("Ranked history · includes past beliefs")
            self.known.addItems([entries[i] for i in order])
            self.known.setCurrentRow(0)

        search_library(self, self.app, entries, done)

    def refresh(self):
        project = self.store.project
        self.scope.setText(f"Perspective at story time {self.when:g}")
        self.known.clear()
        for e in continuity.knowledge(project, self.actor.currentData(), self.when, draft=True):
            self.known.addItem(f"{e['time']:g} · {e['kind']} · {e['topic']} — {e['value']}")
        self.pending.clear()
        for p in project.get("proposals", []):
            e = p["event"]
            state = "Accepted" if p["accepted"] else "Review change" if continuity.conflicts(project, e) else "Suggested"
            self.pending.addItem(f"{state} · {e['time']:g} · {e['actor']} · {e['kind']} · {e['topic']} — {e['value']}")
        self.pending.setCurrentRow(0)

    def propose(self):
        event = dict(actor=self.actor.currentData(), time=self.when, kind=self.kind.currentData(),
                     topic=self.topic.text().strip(), value=self.value.text().strip())
        try:
            self.store.apply(continuity.propose(self.store.project, [event]))
        except ValueError as error:
            return self.app.fail(error)
        self.refresh()

    def review(self, accept):
        index = self.pending.currentRow()
        if index >= 0:
            project = self.store.project
            self.store.apply(continuity.review(project, project["proposals"][index], accept))
            self.refresh()

    def track(self):
        original = self.store.project
        self.accept()

        def done(updated):
            if self.store.project is not original:
                return self.app.say("Scenes changed. Suggestions discarded.")
            self.store.apply(updated)
            self.app.refresh()
            self.app.say("Review episode suggestions in Story continuity.")

        self.app.run("Tracking events", lambda tell: director.track_events(self.app.sarvam(), original), done)
