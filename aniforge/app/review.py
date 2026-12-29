"""Private director drafts, immutable approval evidence and local production."""
import json
import shutil
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from PySide6.QtCore import QLockFile

from ..config import write_json
from ..shared.formats import is_id, voice_seconds
from ..voice.mouth import mouth_track
from ..shared.job import available_mb, build_job, digest
from ..shared.sfx import SOUND_VERSION
from ..blender.moves import VERSION as MOVES_VERSION
from ..shared.render_cache import fingerprint as movie_digest, receipt
from ..shared.timing import rendered_frames
from .blender import BlenderError, render_movie
from .captions import draw_captions
from .direction import RENDER_VERSION, changes, compile_cut, designs, identity, plan
from .series import database
from .drawing_library import stamp
from . import casting
from .store import Store

VIEWS = ("front", "side", "back", "reverse", "angle", "face", "turn", "profile", "high", "low", "fear", "resolve", "relief")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def latest(db, series):
    db.execute("""CREATE TABLE IF NOT EXISTS direction (
        series TEXT, revision INTEGER, data TEXT, PRIMARY KEY(series, revision))""")
    row = db.execute("SELECT data FROM direction WHERE series=? ORDER BY revision DESC LIMIT 1", (series,)).fetchone()
    return json.loads(row[0]) if row else dict(revision=0, past=[], library={})


class Review:
    def __init__(self, home, store):
        self.home = home
        self.series = store.project.get("series")
        self.root = store.place() / ".director"
        if not self.root.resolve().is_relative_to(store.folder.resolve()):
            raise ValueError("Unsafe director folder.")
        self.root.mkdir(exist_ok=True)
        for path in self.root.rglob("*"):
            if path.is_symlink() or getattr(path,"is_junction",lambda:False)():
                raise ValueError("Director folders must contain local files only.")
        self.file = self.root / "draft.json"
        self.data = read(self.file) if self.file.exists() else {}
        self.series = self.data.get("series") or self.series or uuid4().hex
        self.basis = digest(self.data)

    @contextmanager
    def writing(self):
        lock = QLockFile(str(self.root / "draft.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            raise ValueError("Director is busy in another window.")
        try:
            stored = read(self.file) if self.file.exists() else {}
            if self.basis != digest(stored):
                raise ValueError("Draft changed. Reopen it before continuing.")
            try:
                yield
                write_json(self.file, self.data)
                self.basis = digest(self.data)
            except Exception:
                self.data = stored
                raise
        finally:
            lock.unlock()

    def start(self, interview, label="Creator"):
        with self.writing(), database(self.home) as db:
            previous = self.data.get("last_final")
            snapshot = latest(db,self.series)
            self.data = dict(series=self.series, interview=interview, review_by=label,
                             base=snapshot["revision"], past=snapshot["past"])
            if previous:
                self.data["last_final"] = previous

    def sequel(self, prompt):
        from .direction import interview
        self.check()
        self.verify_board()
        previous = self.data["interview"]
        new = interview(prompt,previous["languages"],previous["style"])
        store = Store(home=self.home)
        store.apply(dict(store.project, title=prompt[:55], idea=prompt))
        store.name_folder()
        review = Review(self.home,store)
        review.series = self.series
        review.start(new,self.data["review_by"])
        return store

    def save_interview(self, interview):
        with self.writing():
            if "proposal" in self.data:
                raise ValueError("Apply or discard the pending preview before changing the interview.")
            self.data["interview"] = deepcopy(interview)
            for key in ("plan", "plan_ok", "board", "cut_ok"):
                self.data.pop(key, None)

    def prepare(self):
        with database(self.home) as db:
            library = latest(db,self.series)["library"]
        result = plan(self.data["interview"], library)
        # A sequel begins after the most recent reviewed change. Individual beats
        # remain editable, so an earlier story time can still be a flashback.
        offset = max((e["time"] for e in self.data["past"]),default=0)
        for shot in result["shots"]:
            shot["story_time"] += offset
        for event in result["events"]:
            event["time"] += offset
        self.revise(result)
        return result

    @staticmethod
    def prepared_plan(new):
        plan = deepcopy(new)
        for shot in plan["shots"]:
            if "drawing_art" in shot:
                shot["drawing_art"] = stamp(shot["drawing_art"])
        return plan

    def revise(self, new):
        with self.writing():
            if "proposal" in self.data:
                raise ValueError("Apply or discard the pending preview before revising the plan.")
            self.data["plan"] = self.prepared_plan(new)
            for key in ("plan_ok", "board", "cut_ok"):
                self.data.pop(key, None)

    def import_voice(self, path, shot):
        """Stage a private, content-addressed recording for a prospective shot edit."""
        path = Path(path)
        seconds = voice_seconds(path,shot["id"])
        if seconds > 8 or path.stat().st_size > 8 * 1024 * 1024:
            raise ValueError("Use a 16-bit WAV recording of at most eight seconds for each shot.")
        content = path.read_bytes()
        key = digest(content)
        with self.writing():
            folder = self.root / "source" / "audio"
            folder.mkdir(parents=True,exist_ok=True)
            target = folder / (key + ".wav")
            if not target.is_file() or movie_digest(target) != key:
                part = target.with_suffix(".part")
                part.write_bytes(content)
                if movie_digest(part) != key or voice_seconds(part,shot["id"]) != seconds:
                    raise ValueError("The recording changed during import.")
                part.replace(target)
        existing = shot.get("voice") or {}
        if existing.get("digest") == key and existing.get("seconds") == seconds:
            return deepcopy(existing)
        return dict(digest=key, actor=existing.get("actor", shot["focus_on"]),
                    frame=existing.get("frame", 0), seconds=seconds)

    def prepare_voices(self, project):
        source = self.root / "source"
        for line in project["lines"]:
            take = line["takes"][0]
            reading = source / take["file"]
            if (not reading.resolve().is_relative_to(source.resolve()) or not reading.is_file()
                    or movie_digest(reading) != reading.stem):
                raise ValueError(f"{line['id']}: the review recording changed. Attach the original WAV again.")
            if voice_seconds(reading,line["id"]) != take["seconds"]:
                raise ValueError(f"{line['id']}: the recording duration changed. Attach the WAV again.")
            write_json(source / take["mouth"],mouth_track(reading,line["text"]))

    def inspect_actor(self, blender, draft, index):
        """Build an isolated fitting from the editor without altering any approval."""
        project, _ = compile_cut(draft, self.data["past"])
        actor = project["characters"][index]
        maker = actor["source"]["type"] == "maker"
        approach = draft.get("approach")
        order = dict(id=actor["id"], source=actor["source"], style=project["style"], approach=approach,
                     director_wardrobe=designs([actor])[actor["id"]] if maker else None, model_sheet=True)
        parent = self.root / "fittings" / digest([RENDER_VERSION,actor["id"],project["style"],approach,"model-sheet"])
        target = parent / digest(order)
        with self.writing():
            parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                with TemporaryDirectory(dir=parent) as temp:
                    folder = Path(temp) / "views"
                    write_json(folder / "order.json", order)
                    blender.run("--build", folder / "order.json", folder)
                    if not all((folder / file).is_file() for file in ["character.blend", *(v+".png" for v in VIEWS)]):
                        raise ValueError("Incomplete fitting. Try rendering the views again.")
                    folder.rename(target)
            older = sorted((p for p in parent.iterdir() if p != target and (p/"order.json").is_file()),
                           key=lambda p:p.stat().st_mtime, reverse=True)
        return target, older

    def check(self, approved=True):
        with database(self.home) as db:
            if latest(db,self.series)["revision"] != self.data["base"]:
                raise ValueError("A newer world version exists. Restart the interview to refresh it.")
        if approved and not self.plan_approved():
            raise ValueError("Approve the current production plan first.")

    def plan_approved(self):
        return self.data.get("plan_ok") == digest([RENDER_VERSION, self.data["plan"]])

    def approve_plan(self):
        with self.writing():
            self.check(False)
            compile_cut(self.data["plan"], self.data["past"])
            self.data["plan_ok"] = digest([RENDER_VERSION, self.data["plan"]])
            write_json(self.root / "plans" / self.data["plan_ok"] / "plan.json", self.data)

    def record(self, assets=False):
        """Explicit opt-in independent of both production gates."""
        with self.writing(), database(self.home) as db:
            db.execute("BEGIN IMMEDIATE")
            state = latest(db,self.series)
            if self.data["base"] != state["revision"]:
                raise ValueError("Stale world version.")
            if "proposal" in self.data:
                raise ValueError("Confirm or discard the preview before recording changes.")
            plan = self.data["plan"]
            compile_cut(plan, state["past"])
            if assets:
                if not self.data.get("board") or not self.plan_approved():
                    raise ValueError("Inspect the current draft assets in the storyboard first.")
                self.verify_board()
                visible = {k for s in plan["shots"] for k in s["visible"]}
                if visible != {c["id"] for c in plan["cast"]} or set(plan["places"]) != {s["place"] for s in plan["shots"]}:
                    raise ValueError("Show each asset in a shot before approving reuse.")
                state["library"].update({identity(c["name"]): c for c in plan["cast"]})
                for c in plan["cast"]:
                    family = c["source"].get("assembly")
                    if part := casting.recipe(family,c["source"]):
                        state["library"]["rig/"+family] = part
                state["library"].update({"place/" + key: value for key, value in plan["places"].items()})
                for shot in plan["shots"]:
                    if "drawing_art" in shot:
                        recipe = stamp(shot["drawing_art"])
                        state["library"]["drawing/" + recipe["variant"]] = recipe
            else:
                if not plan["events"]:
                    raise ValueError("No permanent changes proposed.")
                state["past"].extend(plan["events"])
                self.data["past"] = state["past"]
                plan["events"] = []
                for k in ("plan_ok", "board", "cut_ok", "proposal"):
                    self.data.pop(k, None)
            state["revision"] += 1
            self.data["base"] = state["revision"]
            state["review_by"] = self.data["review_by"]
            db.execute("INSERT INTO direction VALUES(?,?,?)", (self.series,state["revision"],json.dumps(state)))

    def media(self, proof, final=False):
        key = proof["key"]
        if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError("Invalid review ID.")
        return self.root / "cuts" / key / ("film.mp4" if final else "animatic.mp4")

    def panels(self, job):
        """Bind approval to the displayed drawings as well as the encoded cut."""
        hashes = []
        for shot in job["shots"]:
            if not is_id(shot["id"]) or not is_id("k" + shot["key"][:10]):
                raise ValueError("Invalid storyboard ID.")
            folder = self.root / "job" / "out" / "preview" / (shot["id"] + "-" + shot["key"][:10])
            for frame in rendered_frames(shot):
                try:
                    hashes.append(movie_digest(folder / f"{frame:04d}.png"))
                except OSError as exc:
                    raise ValueError("A storyboard drawing is missing. Rebuild the preview.") from exc
        return hashes

    def reports(self, job):
        reports = []
        for shot in job["shots"]:
            folder = self.root / "job" / "out" / "preview" / (shot["id"] + "-" + shot["key"][:10])
            record = receipt(folder, shot, MOVES_VERSION)
            if not record:
                raise ValueError(f"{shot['id']}: storyboard metadata changed. Rebuild the preview.")
            reports.append(record["checks.json"])
        return reports

    def _cut_key(self, plan, hd_board):
        return digest([RENDER_VERSION, SOUND_VERSION, plan, self.data["past"], hd_board])

    def current_final(self):
        proof = self.data.get("last_final")
        board = self.data.get("board")
        return bool(proof and board and self.data.get("cut_ok") == digest(board)
                    and proof["key"] == self._cut_key(self.data["plan"], board.get("hd_board", False)))

    def verify_board(self, view=None):
        try:
            return self._verify_board(view)
        except (OSError, KeyError, TypeError, IndexError, AttributeError, json.JSONDecodeError) as error:
            raise ValueError("The storyboard or its manifest is damaged. Rebuild the preview.") from error

    def _verify_board(self, view):
        view = self.data if view is None else view
        proof = view.get("board")
        if (not proof or proof.get("sound_version") != SOUND_VERSION or proof["key"] != self._cut_key(view["plan"], proof.get("hd_board", False))
                or movie_digest(self.media(proof)) != proof["movie"]):
            raise ValueError("Rebuild and review this storyboard and animatic.")
        job = read(self.media(proof).with_suffix(".json"))
        if (job["frames"] != proof["frames"] or proof["shots"] != [s["id"]+"-"+s["key"][:10] for s in job["shots"]]
                or proof.get("manifest") != digest(job) or proof.get("panels") != self.panels(job)
                or proof.get("reports") != self.reports(job)):
            raise ValueError("Storyboard changed. Rebuild it before continuing.")
        return digest(proof)

    def approve_cut(self):
        with self.writing():
            self.check()
            if "proposal" in self.data:
                raise ValueError("Confirm or discard the preview first.")
            self.prepare_voices(compile_cut(self.data["plan"], self.data["past"])[0])
            self.data["cut_ok"] = self.verify_board()
            write_json(self.media(self.data["board"]).with_name("approval.json"), self.data)

    def render(self, blender, final=False, proposal=None, progress=lambda e: None, *, hd_board=False):
        with self.writing():
            self.check()
            original = self.data["plan"]
            plan = original if proposal is None else self.prepared_plan(proposal)
            if final:
                if proposal is not None or "proposal" in self.data or self.data.get("cut_ok") != self.verify_board():
                    raise ValueError("Approve the storyboard and animatic before production.")
            if proposal is not None:
                self.verify_board()
                if "proposal" in self.data and self.data["proposal"]["plan"] != plan:
                    raise ValueError("Apply or discard the current preview before replacing it.")
                affected = changes(original,plan,self.data["past"])
                if not affected and plan == original:
                    raise ValueError("Edit a shot before previewing.")
            project, notes = compile_cut(plan,self.data["past"])
            if final or proposal is not None:
                hd_board = self.data["board"].get("hd_board", False)
            key = self._cut_key(plan, hd_board)
            mode = "final" if final else "preview"
            folder = self.root / "job"
            self.prepare_voices(project)
            write_json(self.root / "source" / "project.json", project)
            job = build_job(self.root / "source", folder, mode, directions=notes, board=not final,
                            memory=available_mb() if not final else None, hd_board=hd_board and not final)
            draw_captions(job,folder)
            render_movie(blender, folder, job, progress, previous=bool(self.data.get("last_final")))
            if digest(read(self.file)) != self.basis:
                raise ValueError("The draft changed during rendering. Refresh before continuing.")
            self.check()
            if final and self.data.get("cut_ok") != self.verify_board():
                raise ValueError("The approved cut changed during rendering.")
            out = folder / "out" / mode
            movie = out / "film.mp4"
            proof = dict(key=key, renderer=RENDER_VERSION, sound_version=SOUND_VERSION, manifest=digest(job), movie=movie_digest(movie), frames=job["frames"],
                         shots=[s["id"]+"-"+s["key"][:10] for s in job["shots"]])
            if not final:
                proof["reduced"] = any(s.get("detail") for s in job["shots"])
                proof["hd_board"] = hd_board
                proof["panels"] = self.panels(job)
                proof["reports"] = self.reports(job)
            target = self.media(proof,final)
            target.parent.mkdir(parents=True,exist_ok=True)
            temporary = target.with_suffix(".part")
            shutil.copyfile(movie,temporary)
            if movie_digest(temporary) != proof["movie"]:
                raise ValueError("Could not verify the copied film. Check free disk space and resume.")
            try:
                if getattr(blender, "stopped", False):
                    raise BlenderError("Stopped. The saved cut and finished frames are kept.")
                write_json(target.with_suffix(".json"), job)
                temporary.replace(target)
            except PermissionError as error:
                raise ValueError(f"Close {target.name} in other players and retry. The previous film is safe.") from error
            if final:
                self.data["last_final"] = proof
            elif proposal is not None:
                self.data["proposal"] = dict(plan=deepcopy(plan), affected=affected, board=proof,
                                             before=digest(original))
            else:
                self.data["board"] = proof
                self.data.pop("cut_ok",None)
                # A repaired base board does not discard a separately staged edit.
            return target

    def confirm(self, accept):
        with self.writing():
            proposal = self.data.pop("proposal")
            if accept:
                self.check()
                if proposal["before"] != digest(self.data["plan"]):
                    raise ValueError("Refresh the preview.")
                self.data.update(plan=proposal["plan"], board=proposal["board"])
                self.data.pop("cut_ok",None)
                self.data.pop("plan_ok",None)
                self.verify_board()
