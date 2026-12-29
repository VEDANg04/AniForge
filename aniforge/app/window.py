"""The main window: the menu, the screens, and the one place where slow work is started."""

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (QButtonGroup, QInputDialog, QFileDialog, QFrame, QHBoxLayout, QMainWindow, QMessageBox, QProgressBar, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from .. import config
from ..sarvam.budget import Ledger
from ..sarvam.client import Sarvam
from ..sarvam.voices import Flash, load_voice_model
from ..shared.formats import LANGUAGES
from ..shared.cues import reading
from ..shared import formats
from ..shared.job import available_mb
from . import series
from .blender import Blender, BlenderError, memory_error, render_movie
from .captions import draw_captions
from .characters import CharactersPage
from .export import ExportPage
from .idea import IdeaPage
from .settings import SettingsPage
from .scene import BurningButton, Wipe, calm
from .shots import ShotsPage
from .steps import done, local_step, in_words, next_step, problem_shot
from .store import HOME, Store, recent
from .ui import STYLE, button, label, step_icon
from .work import Worker

SAMPLES = Path(formats.__file__).parent
ENOUGH = 1500  # megabytes of free memory that the quick drawings before a film need


class Window(QMainWindow):
    def __init__(self, store=None, home=None):
        super().__init__()
        self.store, self.home, self._sarvam = store or Store(home=home), home or HOME, None
        self.worker = Worker(self)
        self.director = None
        self._pending_refresh = False
        self.worker.changed.connect(self.work_changed)
        self.setStyleSheet(STYLE)
        self.resize(1280, 820)
        self.setMinimumSize(1090, 640)

        self.pages = {"Idea": IdeaPage(self), "Characters": CharactersPage(self), "Shots": ShotsPage(self), "Export": ExportPage(self), "Settings": SettingsPage(self)}
        self.stack, self.tabs, side = QStackedWidget(), QButtonGroup(self), QVBoxLayout()
        side.setContentsMargins(12, 20, 12, 16)
        side.setSpacing(5)
        side.addWidget(label("AniForge", "title"))
        side.addSpacing(6)
        self.project_name, self.saved = label("", "strong"), label("", "soft")
        self.project_name.setMaximumHeight(62)
        self.project_name.setMinimumWidth(0)
        side.addWidget(self.project_name)
        side.addWidget(self.saved)
        side.addSpacing(14)
        self.buttons = {}
        for number, (name, page) in enumerate(self.pages.items(), 1):
            self.stack.addWidget(page)
            tab = QPushButton(name)
            tab.setCheckable(True)
            tab.setIconSize(QSize(22, 22))
            tab.setShortcut(QKeySequence(f"Ctrl+{number}"))
            tab.clicked.connect(lambda _, name=name: self.show_page(name))
            self.tabs.addButton(tab)
            self.buttons[name] = tab
            if name == "Settings":
                side.addStretch(1)
            side.addWidget(tab)
        self.screenplay = button("← Screenplay", lambda: self.show_page("Idea"))
        side.insertWidget(5, self.screenplay)
        self.credits = label("", "soft")
        side.addWidget(self.credits)
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(174)
        sidebar.setLayout(side)

        # The bar at the bottom. Its burning button always does the next step, whatever screen is open.
        self.step_text, self.message, self.bar, self._step = label("", "strong"), label("", "soft"), QProgressBar(), None
        self.next_button, self.stop_button = BurningButton(self.do_next), button("Stop", self.worker.stop)
        self.bar.setTextVisible(False)
        self.bar.setFixedWidth(220)
        self.bar.setAccessibleName("Progress")
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addWidget(self.step_text)
        words.addWidget(self.message)
        footer = QFrame()
        footer.setObjectName("footer")
        foot = QHBoxLayout(footer)
        foot.setContentsMargins(18, 4, 16, 4)
        foot.setSpacing(14)
        foot.addLayout(words, 1)
        for widget in (self.bar, self.stop_button, self.next_button):
            foot.addWidget(widget)
        footer.setMinimumHeight(64)
        self.wipe = Wipe(self.stack)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self.stack, 1)
        right.addWidget(footer)
        whole = QHBoxLayout()
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        whole.addWidget(sidebar)
        whole.addLayout(right, 1)
        center = QWidget()
        center.setLayout(whole)
        self.setCentralWidget(center)
        self._menus()
        self.show_page("Idea")

    def _menus(self):
        def action(menu, text, slot, key=None):
            made = QAction(text, self)
            made.triggered.connect(lambda: slot())
            if key:
                made.setShortcut(key)
            menu.addAction(made)
            return made

        file, edit = self.menuBar().addMenu("File"), self.menuBar().addMenu("Edit")
        action(file, "New project", self.new_project, QKeySequence.StandardKey.New)
        action(file, "Open project...", self.open_dialog, QKeySequence.StandardKey.Open)
        self.approve_action = action(file, "Approve episode version…", self.approve_episode)
        action(file, "Open approved version as draft…", lambda: self.from_series(False))
        action(file, "New episode from series…", lambda: self.from_series(True))
        self.recent_menu = file.addMenu("Open recent")
        self.recent_menu.aboutToShow.connect(self.fill_recent)
        file.addSeparator()
        action(file, "Open the sample project", lambda: self.open_store(lambda: Store.copy_of(SAMPLES / "sample_project", self.home)))
        action(file, "Open The Last Gate", self.open_example)
        action(file, "Open Afterglow", lambda: self.open_store(lambda: Store.copy_of(SAMPLES / "afterglow", self.home)))
        self.undo_action = action(edit, "Undo", lambda: self.step(self.store.undo), QKeySequence.StandardKey.Undo)
        self.redo_action = action(edit, "Redo", lambda: self.step(self.store.redo), QKeySequence.StandardKey.Redo)

    # --- projects ---

    def new_project(self):
        self.open_store(lambda: Store(home=self.home))

    def open_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "Open a project folder", str(self.home if self.home.is_dir() else Path.home()))
        if folder:
            self.open_store(lambda: Store(folder))

    def recent(self):
        """The projects in the home folder, without the open one."""
        return [(title, folder) for title, folder in recent(self.home) if folder != self.store.folder]

    def fill_recent(self):
        self.recent_menu.clear()
        for title, folder in self.recent():
            self.recent_menu.addAction(title, lambda folder=folder: self.open_store(lambda: Store(folder))).setToolTip(str(folder))
        if self.recent_menu.isEmpty():
            self.recent_menu.addAction("No other projects yet").setEnabled(False)

    def approve_episode(self):
        if self.director:
            return self.say("Return to Screenplay to approve a screenplay episode.")
        if self.worker.busy:
            return self.say_busy()
        self.keep()
        if QMessageBox.question(self, "Approve episode", "Save the current cast, designs, voices and approved history as a new local version? Pending suggestions are excluded.") != QMessageBox.StandardButton.Yes:
            return
        try:
            snapshot = series.approve(self.home, self.store)
        except (ValueError, OSError, series.sqlite3.Error) as error:
            return self.fail(error)
        self.refresh()
        message = f"Episode {snapshot['episode']} saved as series version {snapshot['revision']}."
        if snapshot.get("review_shots"):
            message += " Review later shots for continuity — " + ", ".join(snapshot["review_shots"])
        self.say(message)

    def from_series(self, sequel):
        if self.worker.busy:
            return self.say_busy()
        try:
            records = series.versions(self.home)
            if not records:
                return self.say("Approve an episode first to start a local series.")
            choices = {f"{title} · {s[:8]} · Episode {e} · v{r}": (s, r) for s, r, e, title in records}
            choice, ok = QInputDialog.getItem(self, "Local series", "Approved episode", list(choices), 0, False)
            if ok:
                self.open_store(lambda: series.open_version(self.home, *choices[choice], sequel=sequel))
        except (OSError, series.sqlite3.Error) as error:
            self.fail(error)

    def open_example(self):
        """Our own film, as a copy. It opens without a key."""
        self.open_store(lambda: Store.copy_of(SAMPLES / "last_gate", self.home))

    def open_director(self, review):
        from .review_dialog import DirectorDialog
        if self.worker.busy:
            return self.say_busy()
        if self.director:
            return self.director
        if not self.store.folder or review.root.parent.resolve() != self.store.folder.resolve():
            raise ValueError("Open this project's local draft first.")
        self.keep()
        self.pause_media()
        editor = DirectorDialog(self, review)
        self.director = editor
        self.stack.addWidget(editor)
        self.stack.setCurrentWidget(editor)
        self.refresh()
        editor.focus_task()
        return editor

    def pause_media(self):
        page = self.stack.currentWidget()
        if page is self.pages["Shots"]:
            page.stage.player.pause()
            page.player.stop()
        elif page is self.pages["Export"]:
            page.player.pause()
        elif page is self.pages["Characters"]:
            page.player.stop()

    def leave_director(self, *, confirmed=False):
        editor = self.director
        if editor:
            if not confirmed and not editor.can_leave():
                return False
            editor.release()
            self.director = None
            self.stack.removeWidget(editor)
            self.stack.setCurrentWidget(self.pages[self.screen])
            editor.deleteLater()
        return True

    def open_store(self, make):
        if self.worker.busy:
            return self.say_busy()
        if self.director and not self.director.can_leave():
            return
        self.keep()
        try:
            store = make()
        except (OSError, ValueError) as error:
            return self.fail(f"This project could not be opened. {error}")
        self.leave_director(confirmed=True)
        self.pause_media()
        self.store = store
        if getattr(self._sarvam, "prop_cache", None) is not None:
            self._sarvam.prop_cache.clear()
        self.pages["Characters"].missing.clear()
        self.pages["Export"].forget()
        self.say("")
        self.refresh()

    def keep(self):
        """Save what is still being typed in the open project. Then no text box holds on to words of another project."""
        page = self.stack.currentWidget()
        if page is self.pages["Idea"]:
            page.keep()
        elif page is self.pages["Shots"]:
            page.commit()
        if self.focusWidget():
            self.focusWidget().clearFocus()

    def step(self, undo_or_redo):
        if self.worker.busy or self.director:
            return
        self.keep()
        undo_or_redo()
        self.say("Undone." if undo_or_redo == self.store.undo else "Redone.")
        self.refresh()

    # --- shared by the screens ---

    @property
    def voice(self):
        return self.voice_model()

    def voice_model(self):
        try:
            return load_voice_model(config.settings()["voice_model"])
        except (ValueError, KeyError, OSError):
            return Flash()

    def languages(self):
        """[(code, name)] that the voice model can speak. A story in another language would stop at its first voice."""
        voices = self.voice_model().voices
        return [(code, name) for code, name in LANGUAGES.items() if voices.get(code)]

    def has_blender(self):
        return Path(config.settings()["blender"]).is_file()

    def sarvam(self):
        if not self._sarvam:
            self._sarvam = Sarvam()
        return self._sarvam

    def voice_service(self, line):
        return self.sarvam() if reading(line).words else None

    def forget_sarvam(self):
        self._sarvam = None

    def blender(self):
        return Blender(config.settings()["blender"])

    def run(self, text, task, done, failed=None, stop=None):
        """Start slow work. `failed` runs in addition to showing the reason."""
        def fail(error):
            if failed:
                failed()
            self.fail(error)

        self.say("")
        if not self.worker.start(text, task, done, fail, stop):
            self.say_busy()
            return False
        return True

    def start_render(self, mode, shots, text, done, event=lambda event, job: None, always=lambda: None):
        """Build the job and let Blender work on it. Shots of the director that nobody has seen yet are drawn quickly first, and what is weak in them is corrected."""
        store = self.store
        if self.worker.busy:
            always()
            return self.say_busy()
        try:
            if store.prepare_render():
                self.refresh()
            project = store.project
            problems = store.problems()
            if problems:
                message = in_words(project, problems[0])
                if " is too short for " in problems[0]:
                    message += " Use Make the shot longer in Shots or turn on Auto-extend shots for voices in Export."
                raise ValueError(message)
        except (ValueError, OSError) as error:
            always()
            return self.fail(error)
        if mode != "still":
            self.pages["Export"].forget()  # Release Windows playback handles after any preflight refresh.
        ids = store.to_check() if mode != "still" and shots is None and available_mb() > ENOUGH else []
        if ids:
            self._check(ids, event, always, lambda: self._draw(mode, shots, text, done, event, always))
        else:
            self._draw(mode, shots, text, done, event, always)

    def _check(self, ids, event, always, then):
        """Three quick drawings of each of these shots. Blender judges them and tries other words for the camera and the light where a shot is weak. Nothing leaves this computer."""
        store, blender, project, found, left = self.store, self.blender(), self.store.project, [], self.store.left()

        def task(tell):
            job = store.build("preview", ids, memory=available_mb(), leave=[shot for shot in ids if shot in left])

            def heard(e):
                if e.get("event") == "checked":
                    found.append(e)
                tell(lambda e: event(e, job), e)
            try:
                blender.run("--check", store.job_folder, on_event=heard)
            except BlenderError:
                if blender.stopped:
                    raise
                return "The quick drawings did not work out, so the film is drawn as it is."  # it is no reason to have no film

        def finished(problem):
            store.take_advice(found, project)
            self.refresh()
            then()
            if problem:
                self.say(problem)

        if not self.run("Drawing quick pictures of every shot", task, finished, always, blender.stop):
            always()

    def _draw(self, mode, shots, text, done, event, always):
        store, blender, project = self.store, self.blender(), self.store.project

        def task(tell):
            job = store.build(mode, shots, memory=available_mb())
            job["notes"] = notes = {}  # what the renderer had to change, for the Shots screen

            def heard(e):
                if e.get("event") == "retry":
                    tell(self.progress, e["message"])
                    return
                if e.get("event") == "film_done":
                    job["assembled"] = True
                if e.get("note"):
                    notes[e["shot"]] = e["note"]
                tell(lambda e: event(e, job), e)
            draw_captions(job, store.job_folder)
            try:
                if job["mode"] == "still" or shots is not None:
                    blender.run(store.job_folder, on_event=heard)
                else:
                    render_movie(blender, store.job_folder, job, heard, previous=bool(store.film("final")))
            except BlenderError as error:
                if job["mode"] != "preview" or not memory_error(error) or getattr(blender, "stopped", False):
                    raise
                job = store.build("still", shots, memory=0)
                blender.run(store.job_folder)
            return job

        def finished(job):
            store.remember_made(project, job)
            always()
            if mode == "preview" and job["mode"] == "still":
                self.show_page("Shots")
                self.say("Low memory. Showing storyboard stills with the complete cast.")
            else:
                done()
            self.refresh()

        if not self.run(text, task, finished, always, blender.stop):
            always()

    # --- the next step ---

    def next_step(self):
        if self.director:
            return local_step(self.director.review.data, self.director.dirty, self.director.stage)
        return next_step(self.store, bool(self._sarvam or config.api_key()), self.has_blender())

    def do_next(self):
        if self.worker.busy:
            return self.say_busy()
        if self.director:
            return self.director.focus_task()
        self.keep()
        step = self.next_step()
        self.show_page(step.page)
        if step.name == "script":
            self.pages["Idea"].start()
        elif step.name == "characters":
            self.pages["Characters"].make_all()
        elif step.name in ("problem", "lengthen"):
            self.pages["Shots"].select(problem_shot(self.store.project, self.store.problems()[0]))
            if step.name == "lengthen":
                self.pages["Shots"].make_longer()
        elif step.name == "voices":
            self.pages["Export"].speak_all()
        elif step.name == "preview":
            self.pages["Export"].render_film("preview")
        elif step.name == "watch":
            self.pages["Export"].play()

    def show_next(self):
        step, busy, finished = self.next_step(), self.worker.busy, {} if self.director else done(self.store)
        here = self.stack.currentWidget() is self.pages.get(step.page)
        self.step_text.setText(step.text)
        self.step_text.setVisible(not busy)
        self.message.setVisible(bool(self.message.text()))
        if self._step != (step.name, busy):  # something is over, and something new can be done
            self._step = (step.name, busy)
            self.next_button.flare()
        self.next_button.setText(step.button)
        self.next_button.updateGeometry()
        # A button that would only open the screen that is open already is no help.
        self.next_button.setVisible(not busy and not (here and step.name in ("settings", "watch")))
        self.bar.setVisible(busy)
        self.stop_button.setVisible(self.worker.can_stop)
        for number, (name, tab) in enumerate(self.buttons.items(), 1):
            if name == "Settings":
                state = "next" if step.page == name else ""
                tab.setIcon(step_icon("!", state) if state else QIcon())
            else:
                state = "done" if finished.get(name) else "next" if step.page == name else ""
                tab.setIcon(step_icon(number, state))
            tab.setToolTip({"done": "Done", "next": "The next step is here"}.get(state, ""))

    def show_page(self, name):
        if self.worker.busy:
            return self.say_busy()
        if not self.leave_director():
            self.show_state()
            return
        self.screen = name
        if self.stack.currentWidget() is not self.pages[name]:
            self.keep()
            self.pause_media()
        if self.isVisible() and self.stack.currentWidget() is not self.pages[name] and not calm():
            self.wipe.hide()  # otherwise a stroke that is still moving would be part of the picture
            old = self.stack.grab()
            self.stack.setCurrentWidget(self.pages[name])
            self.wipe.start(old)
        self.stack.setCurrentWidget(self.pages[name])
        self.buttons[name].setChecked(True)
        self.refresh()

    def say(self, text):
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def progress(self, text):
        self.worker.label = text
        self.say(f"{text}...")  # refresh() removes a message with dots when the work is over

    def say_busy(self):
        self.say(f"{self.worker.label}. Wait until this is finished.")

    def fail(self, error):
        box = QMessageBox(QMessageBox.Icon.Warning, "AniForge", "", QMessageBox.StandardButton.Ok, self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        if isinstance(error, OSError) and (error.errno == 28 or getattr(error, "winerror", None) == 112):
            box.setText("The disk is full. Free space and retry. Completed frames and the previous film are kept.")
        else:
            box.setText(str(error))
        box.open()

    def show_state(self):
        title = self.store.project["title"]
        self.project_name.setText(self.project_name.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, 144))
        self.project_name.setToolTip(title)
        local = self.director is not None
        self.screenplay.setVisible(local)
        self.tabs.setExclusive(False)
        for name, tab in self.buttons.items():
            tab.setChecked(not local and name == self.screen)
        self.tabs.setExclusive(True)
        self.credits.setVisible(not local)
        if local:
            state = "Unsaved edit" if self.director.dirty else "Preview saved" if "proposal" in self.director.review.data else "Saved locally"
            self.saved.setText("Local director\n" + state)
        else:
            self.saved.setText("Saved automatically" if self.store.folder else "Nothing to save yet")
        self.approve_action.setEnabled(not local and not self.worker.busy)
        self.setWindowTitle(f"{self.store.project['title']} - AniForge")
        self.undo_action.setEnabled(not local and not self.worker.busy and self.store.can_undo)
        self.redo_action.setEnabled(not local and not self.worker.busy and self.store.can_redo)
        self.show_next()

    def work_changed(self):
        # Worker signals bracket delivery. Only a committed project change needs a page rebuild.
        busy = self.worker.busy
        self.stack.setEnabled(not busy)
        for name, button in self.buttons.items():
            button.setEnabled(not busy)
        self.screenplay.setEnabled(not busy)
        self.menuBar().setEnabled(not busy)
        if busy:
            self.bar.setRange(0, 0)
            self.say(f"{self.worker.label}...")
        elif self.message.text().endswith("..."):
            self.say("")
        if not busy and self._pending_refresh:
            self._pending_refresh = False
            self.refresh()
        else:
            self.show_state()

    def refresh(self):
        if self.director:
            self.show_state()
            return
        if self.worker.busy:
            self._pending_refresh = True
            return
        self.bar.setRange(0, 0)  # the next task shows only that something is going on, until it can count
        usage, voice = Ledger().summary(), self.voice
        note = f"{usage['spent']:.2f} credits counted"
        if usage["unpriced_characters"]:
            note += f"\n+ {usage['unpriced_characters']} unpriced characters"
        if voice.credits is None:
            note += "\nAccount billed. Speech excluded from local limit."
        self.credits.setText(f"{getattr(voice, 'display_name', voice.name)}\n{note}")
        if self.message.text().endswith("..."):
            self.say("")
        self.show_state()
        self.stack.currentWidget().refresh()

    def closeEvent(self, event):
        if self.worker.busy:
            self.worker.stop()
            self.say("Wait for the current job to finish stopping before closing." if self.worker.can_stop
                     else "Wait for the current request to finish before closing.")
            event.ignore()
            return
        if not self.leave_director():
            event.ignore()
            return
        self.keep()
        super().closeEvent(event)
