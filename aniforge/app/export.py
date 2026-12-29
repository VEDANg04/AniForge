"""Screen 4: watch the film, render it, and take it out of the app."""

import shutil
from tempfile import TemporaryDirectory
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMessageBox, QSlider, QVBoxLayout

from .. import config
from ..sarvam.client import VIDEO_LIMIT, VIDEO_RESERVE, check_video
from ..shared.cues import reading
from ..shared.render_cache import fingerprint
from ..voice.takes import make_take
from .captions import draw_captions
from .consult import report
from .scene import Theatre, calm
from .steps import in_words, without_look
from .timeline import Timeline, clips
from .ui import ICONS, AutoLengthen, Page, Panel, button, label, row


def clock(milliseconds):
    return f"{milliseconds // 60000}:{milliseconds // 1000 % 60:02}"


class ExportPage(Page):
    def __init__(self, app):
        super().__init__(app, "Export")
        self.stage, self.strip = Theatre(), Timeline(edit=False)
        self.player = self.stage.player
        self.strip.picked.connect(self.go_to)
        self.strip.opened.connect(lambda _: self.play_or_pause())
        self.old = label("This film is older than your last change.", "warning")
        self.toggle = button("Play", self.play_or_pause, icon="play")
        self.toggle.setMinimumWidth(92)
        self.place, self.time = QSlider(Qt.Orientation.Horizontal), label("0:00", "soft", wrap=False)
        self.place.setAccessibleName("Place in the film")
        self.place.sliderMoved.connect(self.player.setPosition)
        self.player.positionChanged.connect(self.show_place)
        self.player.durationChanged.connect(lambda length: self.place.setRange(0, length))
        self.player.playbackStateChanged.connect(lambda _: self.show_playing())
        self.watch = row(self.toggle, self.place, self.time, stretch=self.place)
        left = QVBoxLayout()
        left.setSpacing(12)
        left.addWidget(self.old)
        left.addWidget(self.stage, 1)
        left.addWidget(self.watch)


        film = Panel("Render")
        self.state, self.blocked = label("", "strong"), label("", "warning")
        self.preview = button("Render a fast preview", lambda: self.render_film("preview"))
        self.final = button("Render the final 1080p video", lambda: self.render_film("final"))
        self.storyboard = button("Draw storyboard stills", lambda: self.app.start_render("still", None, "Drawing storyboard", lambda: self.app.show_page("Shots")))
        self.looked = label("", "soft")
        film.add(self.state, self.blocked, self.preview, self.storyboard, self.final, self.looked, label("The preview is small and quick. Only shots that changed are rendered again.", "soft"))
        self.motion_review = button("Review MP4 with Kimi…", self.review_clip)
        film.add(self.motion_review)
        self.voices = Panel("Voices")
        self.voices_text = label()
        self.make_voices = button("Make the missing voices", self.speak_all)
        self.auto_lengthen = AutoLengthen(app)
        self.voices.add(self.voices_text, self.auto_lengthen,
                        label("Applies to this project, including new takes. The film can grow past its original limit.", "soft"),
                        self.make_voices)
        self.take_out = Panel("Take it with you")
        self.save_preview = button("Save preview as…", lambda: self.save_film("preview"))
        self.save_final = button("Save final as…", self.save_film, main=True)
        self.take_out.add(self.save_final, self.save_preview, button("Show playing file", self.reveal))
        other = Panel("Render on another computer")
        other.add(label("Saves a folder with everything the renderer needs. Copy it to the computer with the stronger graphics card.", "soft"),
                  button("Save the job folder", self.save_job))
        area, column = self.scrolling()
        area.setFixedWidth(298)
        for panel in (film, self.take_out, self.voices, other):
            column.addWidget(panel)
        column.addStretch(1)
        whole = QHBoxLayout()
        whole.setSpacing(16)
        whole.addLayout(left, 1)
        whole.addWidget(area)
        self.outer.addLayout(whole, 1)
        self.outer.addWidget(self.strip)

    @property
    def film(self):
        return self.app.store.film()

    def forget(self):
        """Another project was opened, or the film is about to be replaced."""
        for stage in (self.stage, self.app.pages["Shots"].stage):
            stage.put()
        self.strip.play_head(None)

    def speak_all(self):
        store = self.app.store
        folder, project, missing = store.place(), store.project, store.lines_without_voice()

        def work(tell):
            casts = {}
            lines = {line["id"]: line for line in project["lines"]}
            # Complete independent local effects even when later speech cannot be charged.
            order = sorted(missing, key=lambda key: bool(reading(lines[key]).words))
            for number, line in enumerate(order, 1):
                tell(self.app.progress, f"Making voice {number} of {len(missing)}")
                sarvam = self.app.voice_service(lines[line])
                take = make_take(sarvam, folder, project, line, casts)
                tell(lambda pair: store.add_take(*pair) and self.app.refresh(), (line, take))
                if problem := take.get("check", {}).get("problem"):
                    raise RuntimeError(f"{line}: recording kept, word check incomplete. {problem}")

        self.app.run("Making the voices", work, self.after_voices)

    def after_voices(self, _):
        self.app.refresh()
        self.app.say("All voices are made. You can listen to them on the Shots screen.")

    def render_film(self, mode):
        self.app.start_render(mode, None, "Blender is starting", lambda: self.show_film(mode), self.show_progress)
        if self.app.worker.busy:
            self.stage.put(text="Blender is starting. The pictures appear here as they are drawn.")

    def show_progress(self, event, job):
        """Progress over all frames of the film, finished shots included. The quick drawings come before it."""
        shots = {shot["id"]: shot for shot in job["shots"]}
        order = list(shots)
        if event.get("shot") not in shots:
            return
        if event["event"] == "checked":
            picture, share = self.app.store.job_folder / event["place"] / "2.png", event["number"] / event["of"]
            self.app.bar.setRange(0, event["of"])
            self.app.bar.setValue(event["number"])
            self.strip.progress(share, order.index(event["shot"]), picture)
            self.stage.put(picture, "A quick drawing. What is weak is corrected before the film is drawn", f"{event['number']} of {event['of']}")
            return self.app.progress("Drawing quick pictures of every shot")
        before = sum(shots[s]["frames"] for s in order[:order.index(event["shot"])])
        here = shots[event["shot"]]["frames"] if event["event"] == "shot_done" else event.get("frame", 0)
        self.app.bar.setRange(0, job["frames"])
        self.app.bar.setValue(before + here)
        shot = shots[event["shot"]]
        newest = self.app.store.job_folder / job["output"] / job["mode"] / f"{shot['id']}-{shot['key'][:10]}" / f"{max(1, here):04}.png"
        newest, number = newest if newest.is_file() else None, order.index(shot["id"])
        self.strip.progress((before + here) / job["frames"], number, newest)
        self.stage.put(newest, f"Shot {number + 1} of {len(order)}", f"{100 * (before + here) // job['frames']}%")
        self.app.progress(f"Rendering shot {order.index(event['shot']) + 1} of {len(order)}")

    def show_film(self, mode):
        if not (self.app.store.job_folder / "out" / mode / "film.mp4").is_file():
            return self.app.fail("Blender finished, but the video file is missing.")
        self.app.show_page("Export")
        if calm():
            self.stage.load(self.film, 0)
        else:
            self.play()

    def play(self):
        self.stage.load(self.film, 0)
        self.player.play()

    def play_or_pause(self):
        if self.watch.isVisible():
            self.player.pause() if self.stage.playing else self.player.play()

    def show_playing(self):
        self.toggle.setText("Pause" if self.stage.playing else "Play")
        self.toggle.setIcon(QIcon(str(ICONS / ("pause.svg" if self.stage.playing else "play.svg"))))

    def go_to(self, number):
        if self.stage.film:
            self.player.setPosition(round(1000 * sum(c.seconds for c in self.strip.clips[:number])))

    def hideEvent(self, event):
        super().hideEvent(event)
        self.player.pause()

    def show_place(self, now):
        if not self.place.isSliderDown():
            with QSignalBlocker(self.place):
                self.place.setValue(now)
        self.time.setText(f"{clock(now)} / {clock(self.player.duration())}")
        if self.stage.film:
            self.strip.play_head(now / 1000)

    def save_film(self, mode="final"):
        source = self.app.store.film(mode)
        if not source:
            return self.app.fail(f"Render a {mode} first.")
        name = "".join(c for c in self.app.store.project["title"] if c.isalnum() or c in " -_").strip() or "film"
        target, _ = QFileDialog.getSaveFileName(self, f"Save {mode}", str(Path.home() / f"{name}-{mode}.mp4"), "Video (*.mp4)")
        if target:
            if any(p and p.resolve() == Path(target).resolve() for p in (self.app.store.film("preview"), self.app.store.film("final"))):
                return self.app.fail("Choose a destination outside the rendered films.")
            destination = Path(target)
            try:
                with TemporaryDirectory(dir=destination.parent) as temporary:
                    staged = Path(temporary) / "film.mp4"
                    shutil.copyfile(source, staged)
                    if not staged.stat().st_size or fingerprint(source) != fingerprint(staged):
                        raise ValueError("Could not verify the copy. Check free space and retry.")
                    staged.replace(destination)
            except PermissionError:
                return self.app.fail("Close the destination in other players or choose another folder. The original is safe.")
            except (OSError, ValueError) as error:
                return self.app.fail(error)
            self.app.say(f"Saved: {target}")

    def reveal(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.film.parent)))

    def review_clip(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a clip to review · up to 28 MiB",
                                              str(self.film.parent if self.film else self.app.home), "Video (*.mp4)")
        if not path:
            return
        try:
            source = Path(path).resolve(strict=True)
            if source.suffix.lower() != ".mp4" or not source.is_file() or source.stat().st_size > VIDEO_LIMIT:
                raise ValueError("Choose an MP4 up to 28 MiB.")
            with source.open("rb") as file:
                clip = file.read(VIDEO_LIMIT + 1)
            check_video(clip)
        except (ValueError, OSError) as error:
            return self.app.fail(error)
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Kimi K3.1 Pro · Provisioned Throughput")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(f"{source}\n{len(clip) / 1048576:.2f} MiB\n\n"
                       "Only continue if your organisation has Kimi access and you have permission to share this file. "
                       "Check access and send this entire MP4 to Sarvam, including any audio and metadata? "
                       "Feedback covers visible motion only.\n\n"
                       f"The app reserves {VIDEO_RESERVE:.2f} credits until usage is reported.")
        dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if dialog.exec() != QMessageBox.StandardButton.Yes:
            return
        self.app.run("Reviewing motion with Kimi", lambda tell: self.app.sarvam().review_video(clip),
                     lambda answer: report(self.app, f"Kimi · {source.name}", answer))

    def save_job(self):
        if self.app.worker.busy:
            return self.app.say_busy()
        try:
            if self.app.store.prepare_render():
                self.app.refresh()
            draw_captions(self.app.store.build("final"), self.app.store.job_folder)
        except (OSError, ValueError) as error:
            return self.app.fail(error)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.app.store.job_folder)))
        self.app.say(f"Copy this folder to the other computer: {self.app.store.job_folder}")

    def refresh(self):
        project, missing = self.app.store.project, self.app.store.lines_without_voice()
        self.motion_review.setVisible(config.settings().get("studio_models", True))
        self.motion_review.setEnabled(not self.app.worker.busy)
        self.auto_lengthen.refresh()
        self.voices.setVisible(bool(project["lines"]))
        self.voices_text.setText(f"{len(missing)} of {len(project['lines'])} lines have no voice yet." if missing else "Every line has a voice.")
        self.make_voices.setVisible(bool(missing))
        problems = self.app.store.problems()
        faceless = without_look(project)
        ready = bool(project["shots"]) and not missing and not problems and not faceless and not self.app.worker.busy
        seconds = sum(s["seconds"] for s in project["shots"])
        self.state.setText(f"{len(project['shots'])} shots, {round(seconds, 1):g} seconds." if project["shots"] else "There is no script yet.")
        reasons = [f"{c['name']} has no look yet." for c in faceless] + [in_words(project, p) for p in problems]
        reasons += [f"{len(missing)} of {len(project['lines'])} lines have no voice yet."] if missing else []
        self.blocked.setVisible(bool(project["shots"] and reasons))
        self.blocked.setText("Before the film can be rendered:\n" + "\n".join(f"\u2022 {reason}" for reason in reasons[:6]))
        advice = self.app.store.advice()
        corrected = [number for number, shot in enumerate(project["shots"], 1) if advice.get(shot["id"], ("", False))[1]]
        self.looked.setVisible(bool(corrected))
        self.looked.setText(f"Quick drawings came first, and {len(corrected)} weak picture{'s were' if len(corrected) > 1 else ' was'} corrected: shot{'s' if len(corrected) > 1 else ''} {', '.join(map(str, corrected))}.")
        self.make_voices.setEnabled(not self.app.worker.busy)
        self.storyboard.setEnabled(bool(project["shots"]) and not problems and not faceless and not self.app.worker.busy)
        for mode, control in (("final", self.save_final), ("preview", self.save_preview)):
            control.setEnabled(bool(self.app.store.film(mode)))
            control.setText(f"Save {mode} as…" if self.app.store.film_is_current(mode) else f"Save previous {mode}…")
        self.preview.setEnabled(ready)
        self.final.setEnabled(ready)
        busy, film, current = self.app.worker.busy, self.film, self.app.store.film_is_current()
        self.strip.setVisible(bool(project["shots"]))
        self.strip.put(clips(self.app.store), 0 if self.strip.currentRow() < 0 else None)
        self.watch.setVisible(film is not None and not busy)
        self.take_out.setVisible(film is not None and not busy)
        self.old.setVisible(film is not None and not current)
        if not busy:
            self.strip.progress(None)
            if film:
                self.state.setText(self.state.text() + f" Playing {film.parent.name}.")
                self.stage.load(film)
            else:
                picture = next((p for p in (self.app.store.picture(s["id"])[0] for s in project["shots"]) if p), None)
                self.stage.put(picture, "" if picture else "Your film appears here.")
