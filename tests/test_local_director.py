"""Offline fixtures only. No artistic approvals, network or creator files."""
from copy import deepcopy
from pathlib import Path

import pytest

from aniforge.app.direction import (answer, changes, compile_cut, identity, interview, plan,
                                     question, timeline, wings)
from aniforge.app.review import Review, read
from aniforge.app.store import Store
from aniforge.config import write_json
from aniforge.shared.job import build_job
from aniforge.shared.timing import rendered_frames

LABEL = "OFFLINE TEST FIXTURE"


def start(tmp_path, prompt="Mira meets her brother on a rainy bridge.", folder="episode", series=None):
    store = Store(home=tmp_path)
    store.folder = tmp_path / folder
    if series:
        store.project.update(series=series)
    store.save()
    r = Review(tmp_path, store)
    data = interview(prompt, ["en-IN","hi-IN"])
    data.update(delegated=True)
    r.start(data,LABEL)
    return r


def reopen(r):
    return Review(r.home,Store(r.root.parent))


def test_interview_preserves_choices(tmp_path):
    sparse = interview("a secret",["en-IN"])
    assert question(sparse) == "cast"
    rich = interview("Mira in a raincoat smiles on a bridge.", ["en-IN"])
    assert question(rich) is None
    r = start(tmp_path)
    saved = read(r.root.parent/"project.json")
    d = deepcopy(r.data["interview"])
    d["delegated"] = False
    assert question(d) == "feeling"
    answer(d,"feeling","Suspicion")
    with pytest.raises(ValueError,match="Confirm"):
        answer(d,"feeling","Fear")
    r.save_interview(d)
    assert question(reopen(r).data["interview"]) == "design"
    rewrite = interview("Mira smiles",["en-IN"],previous=d)
    rewrite["delegated"] = True
    assert plan(rewrite)["choices"]["feeling"] == "Suspicion"
    assert read(r.root.parent/"project.json") == saved


def test_world_time_reorder_rejection_stale_and_sequel(tmp_path):
    r = start(tmp_path,"Rin at a city gate. Rin in the forest. Rin returns to the city gate. Rin smiles at the city gate.")
    stale = start(tmp_path,folder="stale",series=r.series)
    stale.prepare()
    p = r.prepare()
    gate = p["shots"][0]["place"]
    p["shots"][3]["story_time"] = 1
    p["shots"][1]["local"] = dict(weather="rain")
    p["events"] = [dict(place=gate,time=2,change=dict(damage=True,season="winter",objects={"crate":[1,1,.125]}))]
    def states(p, past=()):
        return {k:v["world"] for k,v in compile_cut(p,past)[1].items()}
    original = states(p)
    assert original["s03"]["damage"] and not original["s04"]["damage"]
    p["shots"].reverse()
    assert states(p)==original
    r.revise(p)
    r.approve_plan()
    assert not r.data["past"]
    r.record()
    with pytest.raises(ValueError,match="newer"):
        stale.approve_plan()
    sequel = start(tmp_path,"Rin at a city gate. Rin smiles.",folder="next",series=r.series)
    q = sequel.prepare()
    q["shots"][0]["story_time"] = 14
    proposed = deepcopy(q)
    proposed["events"].append(dict(place=gate,time=10,change=dict(damage=False)))
    assert not states(proposed,sequel.data["past"])["s01"]["damage"]
    assert states(q,reopen(sequel).data["past"])["s01"]["objects"]["crate"] == [1,1,.125]
    assert states(q,sequel.data["past"])["s01"]["damage"]


def test_bounded_repair():
    attempts = wings(6)
    assert attempts[0]["clearance"] < 0 < attempts[-1]["clearance"] and len(attempts)<=3
    with pytest.raises(ValueError,match="doorway frame"):
        wings(6,.15)
    with pytest.raises(ValueError,match="six wings"):
        wings(8)


class Offline:
    def run(self,folder,on_event):
        job = read(folder/"job.json")
        dest = folder/"out"/job["mode"]
        dest.mkdir(exist_ok=True,parents=True)
        if job["mode"] == "preview":
            for shot in job["shots"]:
                folder = dest / (shot["id"] + "-" + shot["key"][:10])
                folder.mkdir(exist_ok=True)
                for frame in rendered_frames(shot):
                    (folder / f"{frame:04d}.png").write_bytes(b"offline panel")
                from aniforge.shared.render_cache import finish_shot, write_record, fingerprint
                from aniforge.blender.moves import VERSION
                for name in ("checks.json", "take.blend"):
                    (folder / name).write_bytes(b"{}")
                images = {p.name: fingerprint(p) for p in folder.glob("*.png")}
                write_record(folder / "frames.json", dict(images=images, moves=VERSION, key=shot["key"]))
                finish_shot(folder, shot, VERSION, footsteps=[], debris=[], positions={})
        (dest/"film.mp4").write_bytes(str(job["frames"]).encode())
        on_event({"event":"film_done"})


def test_reviews_timing_reuse_and_approval(tmp_path,monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions",lambda *a:None)
    r = start(tmp_path)
    p = r.prepare()
    p["shots"][0]["dialogue"] = "Provisional dialogue"
    r.revise(p)
    with pytest.raises(ValueError):
        r.render(Offline())
    r.approve_plan()
    r.render(Offline())
    assert read(r.root/"job/job.json")["shots"][0]["caption"]=="Provisional dialogue"
    r.record(assets=True)
    next_episode = start(tmp_path,folder="sequel",series=r.series)
    assert next_episode.prepare()["cast"] == p["cast"]
    with pytest.raises(ValueError):
        r.render(Offline(),True)
    r.approve_cut()
    r = reopen(r)
    final = r.render(Offline(),True)
    old = final.read_bytes()
    e = deepcopy(p)
    e["shots"][0]["frames"] += 12
    r.render(Offline(),proposal=e)
    assert changes(p,e) == [s["id"] for s in p["shots"]]
    assert r.data["plan"]==p
    r.confirm(False)
    assert r.data["plan"]==p
    r.render(Offline(),proposal=e)
    r.confirm(True)
    assert final.read_bytes()==old
    with pytest.raises(ValueError):
        r.render(Offline(),True)
    r.approve_plan()
    r.approve_cut()
    r.data["plan"]["shots"][0]["frames"] += 1
    with pytest.raises(ValueError):
        r.render(Offline(),True)
    assert list(timeline(e["shots"]))[1][0] == p["shots"][0]["frames"]+12


def test_hd_board_uses_separate_cut_and_preserves_approval_gates(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    review = start(tmp_path)
    plan = review.prepare()
    review.approve_plan()
    small = review.render(Offline())
    review.approve_cut()
    large = review.render(Offline(), hd_board=True)
    assert large != small and small.is_file()
    assert read(large.with_suffix(".json"))["resolution"] == [1920, 1080]
    assert "cut_ok" not in review.data
    with pytest.raises(ValueError, match="Approve the storyboard"):
        review.render(Offline(), True)
    edit = deepcopy(plan)
    edit["shots"][0]["frames"] += 4
    candidate = review.render(Offline(), proposal=edit)
    assert read(candidate.with_suffix(".json"))["resolution"] == [1920, 1080]
    review.confirm(False)
    review.approve_cut()
    final = reopen(review).render(Offline(), True)
    assert read(final.with_suffix(".json"))["mode"] == "final"


def test_stale_review_and_legacy(tmp_path):
    r = start(tmp_path)
    old = reopen(r)
    r.prepare()
    with pytest.raises(ValueError,match="changed"):
        old.prepare()
    folder = Path(__file__).parents[1]/"aniforge/shared/afterglow"
    before = (folder/"project.json").read_bytes()
    assert Store(folder).project["setting"]["name"] == "East crossing"
    assert (folder/"project.json").read_bytes() == before


def test_dependencies_and_limits(tmp_path):
    r = start(tmp_path,"Mira at a city gate. Kai in a forest. Mira returns to the city gate.")
    p = r.prepare()
    def keys():
        proj,notes = compile_cut(p)
        write_json(tmp_path/"project.json",proj)
        return [s["key"] for s in build_job(tmp_path,tmp_path/"job","final",directions=notes)["shots"]]
    a = keys()
    p["shots"][1]["local"].update(weather="rain")
    b = keys()
    assert a[0]==b[0] and a[1]!=b[1] and a[2]==b[2]
    p["cast"][1]["source"]["parts"]["hair_colour"] = "#f45232"
    c = keys()
    assert b[0]==c[0] and b[1]!=c[1] and b[2]==c[2]
    p["shots"][0]["camera"] = "orbit"
    d = keys()
    assert c[0]!=d[0] and c[1:]==d[1:]
    p["limit"] = 1
    with pytest.raises(ValueError,match="Split"):
        keys()


def test_retiming_and_linked_continuity(tmp_path):
    from aniforge.app.direction import continuity_notes,retime
    p = start(tmp_path, "Kai waits by a bridge. Kai glances at the horizon. Kai smiles.").prepare()
    length = sum(s["frames"] for s in p["shots"])
    alt = retime(p,0,p["shots"][0]["frames"]+12,True)
    assert sum(s["frames"] for s in alt["shots"]) == length
    assert alt["shots"][1]["frames"] == p["shots"][1]["frames"]-12
    alt["shots"][1]["story_time"] = 0
    assert "flashback" in continuity_notes(alt,[])[1]


def test_maker_fallback_and_requested_feature(tmp_path):
    from aniforge.app.direction import design_review
    r = start(tmp_path,'Rin in a forest. Rin smiles.')
    data = deepcopy(r.data["interview"])
    answer(data,"design","horns and tail with hologram")
    r.save_interview(data)
    p = r.prepare()
    assert len(p["cast"][0]["source"]["parts"]["sculpt"]) == 2
    assert "hologram" in design_review(p["cast"])[0]
    compile_cut(p)


def test_reopen_new_episode_and_tampered_board(tmp_path,monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions",lambda *a:None)
    r = start(tmp_path,"Rin on a bridge. Rin smiles.")
    p = r.prepare()
    p["cast"][0]["source"]["parts"]["hair_colour"] = "#abcdef"
    r.revise(p)
    r.approve_plan()
    r.render(Offline())
    r.record(assets=True)
    r.approve_cut()
    store = r.sequel("Rin on a bridge. Rin waves.")
    second = Review(tmp_path,store)
    assert second.series == r.series
    second.save_interview(dict(second.data["interview"],delegated=True))
    assert second.prepare()["cast"][0]["source"]["parts"]["hair_colour"] == "#abcdef"
    r.media(r.data["board"]).write_bytes(b"changed")
    with pytest.raises(ValueError,match="Rebuild"):
        r.render(Offline(),True)


def test_manual_offline_and_private(monkeypatch):
    from aniforge.app.direction import manual_reference
    requested = []
    class Unavailable:
        def __init__(self,host,timeout):
            assert host == "docs.blender.org" and timeout <= 3

        def request(self,method,path,headers):
            requested.append((method,path))
            raise OSError("offline fixture")

        def close(self):
            pass
    monkeypatch.setattr("http.client.HTTPSConnection",Unavailable)
    assert "unavailable" in manual_reference()
    assert requested == [("GET","/manual/en/latest/animation/constraints/transform/limit_rotation.html")]


def test_missing_movie_and_cancelled_draft(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions",lambda *a:None)
    r = start(tmp_path)
    r.prepare()
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    old = r.render(Offline(), True)
    class Cancelled:
        def run(self, folder, on_event):
            pass
    with pytest.raises(ValueError, match="No complete movie"):
        r.render(Cancelled(),True)
    assert old.read_bytes() and reopen(r).data == r.data


def test_panel_replacement_blocks_production(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    review = start(tmp_path)
    review.prepare()
    review.approve_plan()
    review.render(Offline())
    review.approve_cut()
    panel = next((review.root / "job/out/preview").glob("*/0001.png"))
    panel.write_bytes(b"different drawing")
    with pytest.raises(ValueError, match="Storyboard changed"):
        reopen(review).render(Offline(), True)


def test_retailor_approved_design_in_isolated_episode(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    first = start(tmp_path, "Rin wears a scarf at a bridge. Rin smiles.")
    original = first.prepare()
    first.approve_plan()
    first.render(Offline())
    first.record(assets=True)
    second = start(tmp_path, "Rin wears a raincoat with six wings. Rin smiles.", "next", first.series)
    draft = second.prepare()
    new = draft["cast"][0]
    old = original["cast"][0]
    assert new["id"] == old["id"] and new["source"]["parts"]["jaw"] == old["source"]["parts"]["jaw"]
    controls = compile_cut(draft)[1]["s01"]["wardrobe"][new["id"]]
    assert controls["coat"] and controls["tests"][-1]["clearance"] > 0
    assert first.data["plan"] == original
    later = start(tmp_path, "Rin smiles.", "later", first.series)
    assert later.prepare()["cast"] == original["cast"]


def test_named_partner_and_unsupported_wings(tmp_path):
    draft = start(tmp_path, "Rin waits. Tao catches Jun. Jun smiles.").prepare()
    assert draft["shots"][1]["visible"] == [identity("Tao"), identity("Jun")]
    other = start(tmp_path, "Rin has eight wings and a scarf.", "other").prepare()
    with pytest.raises(ValueError, match="six wings"):
        compile_cut(other)

@pytest.mark.blender
def test_workshop_actor_in_low_memory_animatic(tmp_path, monkeypatch):
    from aniforge import config
    from aniforge.app import workshop
    from aniforge.app.blender import Blender
    from aniforge.shared import formats
    from test_workshop import plan as robot

    exe = Path(config.settings()["blender"])
    if not exe.is_file():
        pytest.skip("Blender is not installed")
    review = start(tmp_path, "Blue waves at a bridge.")
    project = workshop.with_character(formats.new_project(), None, "Blue", "Robot", {"type": "build", "plan": robot()})
    review.save_interview(dict(review.data["interview"], roles=project["characters"]))
    review.prepare()
    review.approve_plan()
    monkeypatch.setattr("aniforge.app.review.available_mb", lambda: 300)
    assert review.render(Blender(exe)).is_file()
    job = read(review.root / "job/job.json")
    assert all(s["detail"] == "light" for s in job["shots"])
    review.approve_cut()
    assert review.verify_board() == review.data["cut_ok"]

def test_prompt_damage_is_proposed_and_repair_uses_episode_time(tmp_path):
    review = start(tmp_path, "Ira sees the gate. Ira sees the broken gate. Ira smiles.")
    draft = review.prepare()
    place = draft["shots"][0]["place"]
    assert draft["events"] == [dict(place=place, time=2, change={"damage": True})]
    assert not review.data["past"]
    review.record()
    sequel = start(tmp_path, "Ira sees the repaired gate. Ira smiles.", "return", review.series)
    repair = sequel.prepare()
    assert repair["events"] == [dict(place=place, time=3, change={"damage": False})]
    assert sequel.data["past"][0]["change"]["damage"]
    assert not compile_cut(repair, sequel.data["past"])[1]["s01"]["world"]["damage"]


def test_unlimited_cut_survives_reopen_and_retiming(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    review = start(tmp_path, "Rin walks on the bridge. " * 100 + "Rin smiles.")
    p = review.prepare()
    frames = sum(s["frames"] for s in p["shots"])
    assert len(p["shots"]) == 101 and frames > 60 * 24
    review.approve_plan()
    review.render(Offline())
    review.approve_cut()
    review = reopen(review)
    review.render(Offline(), True)
    assert review.data["last_final"]["frames"] == frames == review.data["board"]["frames"]
    job = read(review.root / "job/job.json")
    assert job["shots"][-1]["first_frame"] + job["shots"][-1]["frames"] == frames
    assert read(review.root / "source/project.json")["max_seconds"] is None
    store = Store(review.root / "source")
    store.change_shot("s01", seconds=7)
    store.lengthen_shot("s02", 4)
    assert Store(store.folder).project["max_seconds"] is None
    assert not store.problems()
    p["limit"] = 300
    project, _ = compile_cut(p)
    assert project["max_seconds"] == 300
    p["limit"] = 90
    with pytest.raises(ValueError, match="Split"):
        compile_cut(p)
    for limit in (-1, 0, True, float("inf"), "unlimited"):
        with pytest.raises(ValueError, match="positive"):
            compile_cut(dict(p, limit=limit))


def test_director_fitting_versions_and_constraints(tmp_path, monkeypatch):
    from aniforge.app import review
    monkeypatch.setattr(review, "draw_captions", lambda *a: None)
    r = start(tmp_path, "Mira turns in a raincoat.")
    p = r.prepare()
    actor = p["cast"][0]
    def spec():
        return compile_cut(p)[1]["s01"]["wardrobe"][actor["id"]]
    assert spec()["coat"]
    fitting = actor.pop("fitting")
    assert spec()["coat_ease_mm"] == fitting["coat_ease_mm"]
    for key, bad in (("spring", True), ("coat_ease_mm", 2), ("orbit_flatness", float("nan")), ("typo", 1)):
        actor["fitting"] = {key:bad}
        with pytest.raises(ValueError):
            spec()
    actor["fitting"] = dict(fitting, coat_ease_mm=38)
    assert spec()["coat_ease_mm"] == 38
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    monkeypatch.setattr(review,"RENDER_VERSION",review.RENDER_VERSION+1)
    with pytest.raises(ValueError, match="plan"):
        r.render(Offline(),True)
    r.approve_plan()
    with pytest.raises(ValueError, match="Rebuild"):
        r.approve_cut()


def test_inspect_unsaved_revision_without_approval(tmp_path):
    from aniforge.app.review import VIEWS
    from aniforge.app.review_dialog import difference
    from PySide6.QtGui import QImage, QColor

    class Views:
        def run(self, flag, source, folder):
            assert flag == "--build"
            order = read(source)
            assert "story" not in order and "name" not in order
            image = QImage(3, 2, QImage.Format.Format_RGB32)
            image.fill(QColor("black"))
            image.setPixelColor(1, 0, QColor(order["director_wardrobe"]["coat_ease_mm"],0,0))
            for view in VIEWS:
                image.save(str(folder / (view + ".png")))
            (folder / "character.blend").touch()

    r = start(tmp_path,"Mira turns in a raincoat.")
    p = r.prepare()
    first, prior = r.inspect_actor(Views(),p,0)
    assert not prior
    p["cast"][0]["fitting"]["coat_ease_mm"] += 10
    second, prior = r.inspect_actor(Views(),p,0)
    assert prior == [first] and first != second
    assert r.inspect_actor(None,p,0) == (second,prior)
    diff, count = difference(QImage(str(first/"front.png")),QImage(str(second/"front.png")))
    assert count == 1 and diff.pixelColor(1,0).red() == 10
    with pytest.raises(ValueError):
        difference(diff,QImage())
    data = reopen(r).data
    assert data["plan"] != p and "plan_ok" not in data and "board" not in data


@pytest.mark.blender
@pytest.mark.parametrize("action", ["catches", "pins a jewel on"])
def test_contact_and_face_checks_in_real_boards(tmp_path, action):
    from aniforge.config import settings
    from aniforge.app.blender import Blender
    exe = Path(settings()["blender"])
    if not exe.is_file():
        pytest.skip("Blender not installed")
    r = start(tmp_path, f"Mira {action} Kai.")
    data = deepcopy(r.data["interview"])
    data.update(answers={"cast":"Mira, Kai", "design":"auburn red scarf; male black blue belt"})
    r.save_interview(data)
    p = r.prepare()
    catch = action == "catches"
    assert p["shots"][0]["performance"] == ("catch" if catch else "pin")
    r.approve_plan()
    r.render(Blender(exe))
    folder = r.root/"job"/"out"/"preview"/r.data["board"]["shots"][0]
    checks = read(folder/"checks.json")
    assert (folder/"take.blend").is_file()
    assert len(checks["projected"]) == 2*p["shots"][0]["frames"]
    assert not any(x["overlap_faces"] for x in checks["contact"])
    contact = checks["contact"]
    if catch:
        assert max(x["nearest_mm"] for x in contact[-5:]) < 2
    else:
        assert contact[round(.58*(len(contact)-1))]["nearest_mm"] < 2
        assert contact[-1]["nearest_mm"] > 10

@pytest.mark.parametrize("beat,actor,target,kind", [
    ("Kai slips as Mira grabs his wrist", "Mira", "Kai", "wrist"),
    ("Mira grabs Kai by his left wrist as he falls", "Mira", "Kai", "wrist"),
    ("Kai is caught by Mira at the left wrist", "Mira", "Kai", "wrist"),
    ("Mira slips as Kai catches her wrist", "Kai", "Mira", "wrist"),
    ("Kai and Mira clasp hands", "Kai", "Mira", "hand"),
])
def test_contact_resolves_the_verb(beat, actor, target, kind):
    from aniforge.app.action import cues
    cast = [dict(id=n.lower(),name=n) for n in ("Kai","Mira")]
    pair = cues([beat], cast)[0]["contact"]
    assert pair == dict(actor=actor.lower(),target=target.lower(),side="right",target_side="left",kind=kind)
    assert cues(['Kai says "Mira grabs his wrist"'], cast)[0]["contact"] is None


def rescue_review(tmp_path, folder="first", series=None):
    r = start(tmp_path,"Nia slips on the street. Isha reaches with her left hand. "
              "Isha grabs Nia by her right wrist. Isha steadies Nia as they finally relax.",folder,series)
    r.save_interview(dict(r.data["interview"], answers={"design":"tall wide cuffs raincoat; petite green scarf"}))
    return r


def test_wrist_provenance_and_consent(tmp_path,monkeypatch):
    from aniforge.app.drawing_library import validate_wrist
    from aniforge.app.techniques import save
    monkeypatch.setattr("aniforge.app.review.draw_captions",lambda *a:None)
    r = rescue_review(tmp_path)
    p = r.prepare()
    shot = p["shots"][2]
    assert shot["contact"]["side"] == "left"
    assert shot["drawing_art"]["variant"] == "wide-cuff"
    shot["drawing_art"]["finger_arc"] = 110.
    r.revise(p)
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    original = reopen(r).data["plan"]
    validate_wrist(original["shots"][2]["drawing_art"],require_digest=True)
    assert rescue_review(tmp_path,"unapproved",r.series).prepare()["shots"][2]["drawing_art"]["finger_arc"] != 110
    r.record(assets=True)
    approved = rescue_review(tmp_path,"approved",r.series).prepare()
    assert approved["shots"][2]["drawing_art"] == original["shots"][2]["drawing_art"]
    assert rescue_review(tmp_path,"separate").prepare()["shots"][2]["drawing_art"]["finger_arc"] != 110
    project, _ = compile_cut(p)
    generic = save(tmp_path,project,project["shots"][2]).read_text()
    assert all(t not in generic for t in ("Nia","Isha",identity("Nia"),"drawing_art","finger_arc","wrist","voice"))
    with pytest.raises(ValueError):
        validate_wrist(dict(shot["drawing_art"],portrait="private"))
    with pytest.raises(ValueError):
        validate_wrist(shot["drawing_art"],require_digest=True)


def test_approved_frames_and_optional_edits(tmp_path,monkeypatch):
    from aniforge.app.direction import retime
    from aniforge.shared.timing import exposure
    monkeypatch.setattr("aniforge.app.review.draw_captions",lambda *a:None)
    r = rescue_review(tmp_path)
    p = r.prepare()
    assert [s["rescue"]["phase"] for s in p["shots"]] == ["slip","reach","grip","recovery"]
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    proof = r.data["board"]
    assert len(proof["panels"]) == proof["frames"]
    png = r.root/"job/out/preview"/proof["shots"][0]/"0007.png"
    png.write_bytes(b"changed frame")
    with pytest.raises(ValueError,match="Storyboard changed"):
        r.render(Offline(),True)
    png.write_bytes(b"offline panel")
    e = retime(p,2,58,False)
    grip = e["shots"][2]
    grip.update(locks=["marks","pose","camera"],angle=19,approach="hybrid")
    grip["drawing_art"]["finger_arc"] = 106
    sheet = grip["timing"]
    assert len(sheet)==8 and sheet["hands"]["touch"] != p["shots"][2]["timing"]["hands"]["touch"]
    assert exposure(1,"drawn",sheet)==0
    e.update(style="manga",approach="stylized")
    r.render(Offline(),proposal=e)
    with pytest.raises(ValueError):
        r.render(Offline(),True)
    r.confirm(False)
    assert r.verify_board()==r.data["cut_ok"] and r.data["plan"]==p
    r.render(Offline(),proposal=e)
    r.confirm(True)
    assert "cut_ok" not in r.data and not r.plan_approved()
    r.approve_plan()
    r.approve_cut()
    r = reopen(r)
    r.render(Offline(),True)
    final = read(r.root/"job/job.json")["shots"][2]["direction_notes"]
    assert final["timing"]==sheet and final["angle"]==19 and final["locks"]==grip["locks"]
    assert final["approach"]=="hybrid" and final["drawing_art"]["finger_arc"]==106


def test_film_inheritance_reset_and_reorder(tmp_path):
    draft = rescue_review(tmp_path).prepare()
    def keys(plan):
        project, notes = compile_cut(plan)
        write_json(tmp_path/"source/project.json",project)
        job = build_job(tmp_path/"source",tmp_path/"job",directions=notes,board=True)
        return {s["id"]:s["key"] for s in job["shots"]}
    draft["shots"][0].update(look="manga",approach="stylized")
    old = keys(draft)
    draft.update(style="nocturne",approach="hybrid")
    new = keys(draft)
    assert [key for key in old if old[key]==new[key]] == ["s01"]
    del draft["shots"][0]["look"],draft["shots"][0]["approach"]
    reset = keys(draft)
    assert [key for key in new if new[key]!=reset[key]] == ["s01"]
    draft["shots"].reverse()
    assert keys(draft)==reset
    draft.pop("approach")
    draft["shots"][0]["look"]="cel"
    project,notes=compile_cut(draft)
    assert "approach" not in notes["s04"] and project["shots"][0]["look"]=="cel"


def test_wav_retime_and_replacement(tmp_path,monkeypatch):
    import wave
    from aniforge.app.direction import retime
    monkeypatch.setattr("aniforge.app.review.draw_captions",lambda *a:None)
    r = rescue_review(tmp_path)
    p = r.prepare()
    shot = p["shots"][2]
    wav = tmp_path/"line.wav"
    with wave.open(str(wav),"wb") as stream:
        stream.setparams((1,2,16000,0,"NONE",""))
        stream.writeframes(bytes(2*16000*2))
    shot.update(dialogue="Please hold on.",voice=r.import_voice(wav,shot))
    shot["voice"]["frame"]=5
    with pytest.raises(ValueError):
        compile_cut(p)
    p = retime(p,2,60,False)
    r.revise(p)
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    next((r.root/"source/audio").glob("*.wav")).write_bytes(b"replaced")
    with pytest.raises(ValueError,match="recording changed"):
        r.render(Offline(),True)


def test_actor_contours_follow_identity_and_legacy_keeps_its_model(tmp_path):
    review = start(tmp_path, "Anya and Leo watch the sunset.")
    data = deepcopy(review.data["interview"])
    data["answers"]["design"] = "angular face bun bindi; square jaw short moustache glasses"
    review.save_interview(data)
    draft = review.prepare()
    _, notes = compile_cut(draft)
    a, b = draft["cast"]
    wardrobe = notes["s01"]["wardrobe"]
    assert wardrobe[a["id"]]["contour"] == "angular" and wardrobe[a["id"]]["bindi"]
    assert wardrobe[b["id"]]["contour"] == "square"
    assert wardrobe[b["id"]]["moustache"] and wardrobe[b["id"]]["glasses"]
    del a["contour"]
    assert "contour" not in compile_cut(draft)[1]["s01"]["wardrobe"][a["id"]]
    b["contour"] = "unknown"
    with pytest.raises(ValueError, match="contour"):
        compile_cut(draft)


def test_reactions_without_a_prop_and_quoted_instructions(tmp_path):
    r = start(tmp_path, 'Lea opens the door as Tariq and Rosa both gasp. Lea says "Rosa stamps the paper".')
    p = r.prepare()
    _, notes = compile_cut(p)
    cuts = notes["s01"]["inserts"]
    assert [c["subject"] for c in cuts] == [identity("Tariq"), identity("Rosa")]
    assert all(c["reaction"]=="shock" for c in cuts)
    assert "press" not in notes["s02"] and "inserts" not in notes["s02"]
    one = start(tmp_path,"Ira stamps a letter.",folder="alone").prepare()
    assert len(one["shots"]) == 1
    assert compile_cut(one)[1]["s01"]["press"]["interrupted"] is None


def test_press_retime_preview_reopen_and_rebuild(tmp_path, monkeypatch):
    from aniforge.app.direction import retime
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a:None)
    r = start(tmp_path, "Ira reaches for a stamp, Sam stops her as May and Alex gasp, then Sam stamps the ticket and smiles.")
    p = r.prepare()
    shot, = p["shots"]
    assert shot["press"]["actor"] == identity("Sam")
    assert shot["press"]["interrupted"] == identity("Ira")
    assert [c["end"]-c["start"] for c in shot["inserts"][:3]] == [10,9,10]
    assert [c["subject"] for c in shot["inserts"]] == list(map(identity,["Ira","May","Alex","Sam"]))
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    previous = r.data["cut_ok"]
    update = retime(p,0,144,False)
    edited = update["shots"][0]
    assert edited["inserts"][-1]["end"] == 144 and shot["inserts"][-1]["end"] == 192
    assert edited["press"]["events"]["strike"] < shot["press"]["events"]["strike"]
    edited["inserts"][1]["reaction"] = "tears"
    edited.update(angle=11, locks=["camera"])
    r.render(Offline(), proposal=update)
    r.confirm(False)
    assert r.verify_board() == previous
    r.render(Offline(), proposal=update)
    r.confirm(True)
    assert not r.plan_approved() and "cut_ok" not in r.data
    r.approve_plan()
    r.approve_cut()
    r = reopen(r)
    r.render(Offline(),True)
    job = read(r.root/"job/job.json")
    assert len(job["shots"]) == 1 and job["frames"] == 144
    notes = job["shots"][0]["direction_notes"]
    for field in ("angle", "locks", "press", "inserts"):
        assert notes[field] == edited[field]


def test_invalid_press_and_insert_edits_never_reach_blender(tmp_path):
    p = start(tmp_path,"Mei reaches for the stamp, Tom blocks her as Fred gasps, then Tom stamps the paper.").prepare()
    shot = p["shots"][0]
    for patch in (dict(subject="absent"), dict(reaction="unknown"), dict(end=193),
                  dict(start=True), dict(end=shot["inserts"][1]["start"]+1)):
        broken = deepcopy(p)
        broken["shots"][0]["inserts"][0].update(patch)
        with pytest.raises(ValueError,match="insert"):
            compile_cut(broken)
    for patch in (dict(actor=identity("Mei")), dict(interrupted="absent"),
                  dict(events={}), dict(events=dict(shot["press"]["events"],strike=1))):
        broken = deepcopy(p)
        broken["shots"][0]["press"].update(patch)
        with pytest.raises(ValueError,match="stamp"):
            compile_cut(broken)
    p["cast"][0]["source"] = dict(type="build")
    with pytest.raises(ValueError,match="maker"):
        compile_cut(p)


def test_reaction_order_and_stamp_in_a_later_shot(tmp_path):
    p = start(tmp_path, "Omar gasps as Leena cries. Raja stamps the document as Omar smiles.").prepare()
    _, notes = compile_cut(p)
    assert [(cut["subject"],cut["reaction"]) for cut in notes["s01"]["inserts"]] == [
        (identity("Omar"),"shock"),(identity("Leena"),"tears")]
    assert p["shots"][1]["camera"] == "wide_two"
    assert [cut["subject"] for cut in notes["s02"]["inserts"]] == [identity("Omar")]
    assert notes["s02"]["press"]["actor"] == identity("Raja")
    solo = start(tmp_path, "Alex stamps a letter with a smile.", folder="solo").prepare()
    cut, = compile_cut(solo)[1]["s01"]["inserts"]
    assert cut["reaction"]=="smile" and cut["subject"]==identity("Alex")


def test_sound_proposal_reuses_images_requires_review_and_survives_export(tmp_path,monkeypatch):
    from aniforge.app.direction import retime
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a:None)
    r = start(tmp_path, "Mira runs as her phone pings.")
    p = r.prepare()
    assert p["shots"][0]["sfx"]["cues"][0]["sound"] == "notification"
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    approved = r.verify_board()
    before = r.data["board"]
    new = deepcopy(p)
    new["shots"][0]["sfx"] = dict(mode="manual",cues=[dict(frame=7,sound="chime")])
    r.render(Offline(),proposal=new)
    assert r.data["proposal"]["board"]["shots"] == before["shots"]
    with pytest.raises(ValueError):
        r.render(Offline(),True)
    r.confirm(False)
    assert r.verify_board() == approved
    r.render(Offline(),proposal=new)
    r.confirm(True)
    assert not r.plan_approved() and "cut_ok" not in r.data
    r.approve_plan()
    r.approve_cut()
    r = reopen(r)
    r.render(Offline(),True)
    assert read(r.root/"job/job.json")["shots"][0]["sfx"] == new["shots"][0]["sfx"]
    r.data["board"].pop("sound_version")
    with pytest.raises(ValueError):
        r.verify_board()
    old = new["shots"][0]["frames"]
    assert retime(new,0,old*2-1,False)["shots"][0]["sfx"]["cues"][0]["frame"] == 14

def test_import_restores_the_approved_recording_and_preserves_its_offset(tmp_path, monkeypatch):
    from aniforge.app.window import SAMPLES
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    r = start(tmp_path, "Ari says hello to Mei. Mei smiles.")
    p = r.prepare()
    shot = p["shots"][0]
    source = SAMPLES / "sample_project/audio/line_02_test_tone.wav"
    take = dict(r.import_voice(source, shot), frame=4)
    shot.update(dialogue="Test fixture", voice=take, frames=56)
    r.revise(p)
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    approved = deepcopy(r.data)
    path = r.root / "source" / "audio" / (take["digest"] + ".wav")
    for damage in (lambda: path.unlink(), lambda: path.write_bytes(b"broken")):
        damage()
        with pytest.raises(ValueError, match="original WAV"):
            r.render(Offline(), True)
        assert r.import_voice(source, shot) == take
        assert path.read_bytes() == source.read_bytes() and r.data == approved
    other = r.import_voice(source.with_name("line_04_test_tone.wav"), shot)
    assert other["digest"] != take["digest"] and other["frame"] == 4 and r.data == approved
    r.render(Offline(), True)


def test_damage_needs_fresh_review_even_with_an_old_movie(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    r = start(tmp_path)
    r.prepare()
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    final = r.render(Offline(), True)
    contents = final.read_bytes()
    board = r.media(r.data["board"])
    first = next((r.root / "job/out/preview").glob("*/0001.png")).parent
    for target in (board.with_suffix(".json"), board, first / "0001.png", first / "checks.json",
                   first / "done.json", first / "frames.json", first / "take.blend"):
        target.write_bytes(b"{")
        with pytest.raises(ValueError):
            r.render(Offline(), True)
        r.render(Offline())
        assert "cut_ok" not in r.data
        r.approve_cut()
        assert contents == final.read_bytes()


def test_dialogue_does_not_recast_or_direct_the_words_in_quotes():
    data = interview('Ren tells Tao "Run now!" then waits. Tao smiles at Ren "I know".', ["en-IN"])
    data.update(delegated=True)
    draft = plan(data)
    a, b = draft["shots"][:2]
    assert [c["name"] for c in draft["cast"]] == ["Ren", "Tao"]
    assert not a["actions"] and a["dialogue"] == "Run now!"
    assert a["marks"] == b["marks"] and a["gaze"] == -b["gaze"]
    assert a["focus_on"] != b["focus_on"] and a["expressions"][a["focus_on"]] == "neutral"


def test_chase_clocks_and_waiting_actor():
    from aniforge.shared.job import takes
    data = interview("Ria and Moe run past the gate. Ria and Moe sprint away. Ria runs to Moe.", ["en-IN"])
    draft = plan(dict(data, delegated=True))
    a, b, c = draft["shots"][:3]
    assert b["goes_on"] == 0 and not b["actions"]
    assert a["marks"] == b["marks"] and min(mark["x"] for mark in a["marks"].values()) > 2
    assert draft["places"][a["place"]]["kind"] == "gate"
    assert [it["who"] for it in c["actions"]] == [identity("Ria")]
    project, notes = compile_cut(draft)
    assert takes(project["shots"])[b["id"]][1] == a["frames"]
    revised = deepcopy(draft)
    revised["shots"][1]["frames"] += 4
    assert "s01" in changes(draft, revised)

def test_approach_starts_in_the_wide_and_ends_at_the_reaction():
    data = interview("Ren sees Jo. Ren runs to Jo. Ren offers Jo a lantern. Jo smiles at Ren.", ["en-IN"])
    draft = plan(dict(data, delegated=True))
    compile_cut(draft)
    wide, run, offer, reaction = draft["shots"][:4]
    actor = run["focus_on"]
    assert wide["marks"][actor]["x"] == run["marks"][actor]["x"]
    assert run["marks"][actor]["x"] + run["actions"][0]["how"]["metres"] == pytest.approx(offer["marks"][actor]["x"])
    assert reaction["marks"] == offer["marks"]

def test_quoted_design_place_weather_and_history_do_not_change_the_stage():
    data = interview('Ren tells Jo "Her brother waits in the rain at the broken gate." Jo smiles "Take my cape!"', ["en-IN"])
    assert data["inferred"]["cast"] == "Ren, Jo"
    assert "place" not in data["inferred"] and "design" not in data["inferred"]
    assert data["inferred"]["ending"].endswith('cape!"')
    draft = plan(dict(data, delegated=True))
    assert not draft["events"] and all("weather" not in shot["local"] for shot in draft["shots"])

def test_repair_retains_proposed_revision_until_review(tmp_path, monkeypatch):
    monkeypatch.setattr("aniforge.app.review.draw_captions", lambda *a: None)
    r = start(tmp_path)
    original = r.prepare()
    r.approve_plan()
    r.render(Offline())
    r.approve_cut()
    staged = deepcopy(original)
    staged["shots"][0]["frames"] += 4
    r.render(Offline(), proposal=staged)
    pending = deepcopy(r.data["proposal"])
    r.media(r.data["board"]).write_bytes(b"broken")
    with pytest.raises(ValueError, match="pending preview"):
        r.revise(original)
    with pytest.raises(ValueError, match="pending preview"):
        r.save_interview(r.data["interview"])
    r.render(Offline())
    assert r.data["proposal"] == pending and "cut_ok" not in r.data
    r = reopen(r)
    r.confirm(True)
    assert r.data["plan"] == staged and not r.plan_approved()
    with pytest.raises(ValueError, match="production plan"):
        r.render(Offline(), True)
