"""Quick drawings of every shot come before the film. The app keeps what was found in them, puts weak shots right in one step, and never changes what somebody has chosen.

A small script plays Blender here. Whether the real one finds what is weak in a picture is asked in probe_judge.py."""

import copy
import json
import os
import sys
import time

import pytest

from aniforge import config
from aniforge.app import blender as launcher
from aniforge.app import series
from aniforge.app.scene import LANTERN
from aniforge.app.store import Store
from aniforge.app.window import SAMPLES
from aniforge.shared import formats
from test_window import qt, shots, wait, window  # noqa: F401

FAR = {"show": "all", "size": "far", "side": "side", "height": "low", "lens": "wide", "tilt": "none", "move": "still"}


def with_film(store):
    """The sample project with three pictures of a director in it, and one from before there was a word for the tension."""
    project = copy.deepcopy(store.project)
    first, second = (one["id"] for one in project["characters"][:2])
    picture = {"camera": "wide_two", "visible": [first, second], "begins": {first: "stand", second: "stand"}, "marks": {first: {"x": -.9, "y": 0, "yaw": 90}, second: {"x": .9, "y": 0, "yaw": -90}}, "focus_on": first}
    wave = {"who": first, "move": "wave", "start": .2, "target": None, "how": {}}
    project["shots"] += [{**picture, "id": "shot_90", "seconds": 1.5, "view": FAR, "tension": "calm", "actions": [wave]},
                         {**picture, "id": "shot_91", "seconds": 2.0, "goes_on": 0, "view": {**FAR, "show": "one", "size": "half"}, "tension": "peak", "actions": []},
                         {**picture, "id": "shot_92", "seconds": 2.0, "view": {**FAR, "side": "quarter"}, "tension": "release", "actions": [wave]},
                         {**picture, "id": "shot_93", "seconds": 2.0, "view": FAR, "actions": [wave]}]
    store.apply({**project, "max_seconds": None})
    return first, second


def looked(shot, total=0.0, faults=None, words=None):
    """What Blender says about its three drawings of a shot."""
    return {"event": "checked", "shot": shot, "number": 1, "of": 3, "place": f"out/check/{shot}-0123456789", "total": total, "faults": faults or {}, "words": words, **({"after": .1} if words else {})}


@pytest.fixture
def film(tmp_path):
    store = Store.copy_of(SAMPLES / "sample_project", tmp_path / "home")
    with_film(store)
    return store


# --- what the app keeps and changes ---

def test_only_new_pictures_of_the_director_are_looked_at(film):
    assert film.to_check() == ["shot_90", "shot_91", "shot_92"]  # an older film stays as it is
    assert film.take_advice([looked("shot_90"), looked("shot_91")]) == [] and film.to_check() == ["shot_92"]
    assert Store(film.folder).to_check() == ["shot_92"]  # also after the app was closed
    film.change_shot("shot_90", seconds=2.5)
    assert film.to_check() == ["shot_92"]  # a longer look at the same picture is no new picture
    film.change_shot("shot_90", view={**FAR, "height": "high"})
    assert film.to_check() == ["shot_90", "shot_92"]
    film.undo()
    assert film.to_check() == ["shot_92"]


def test_weak_pictures_are_put_right_in_one_step(film):
    first, second = film.shot("shot_91")["visible"]
    before = copy.deepcopy(film.project)
    better = {**FAR, "show": "one", "size": "half", "side": "quarter"}
    found = [looked("shot_90", .1, {"empty": [.1, first, None]}), looked("shot_91", 1.3, {"behind": [.8, first, second], "small": [.5, first, None], "lost": [.05, first, None]}, {"view": better, "focus": [second, first], "light": {"from": "backlight"}}), looked("shot_92", .7, {"back": [.7, second, None]})]
    assert film.take_advice(found) == ["shot_91"]
    now = film.shot("shot_91")
    assert now["view"] == better and now["camera"] != before["shots"][-3]["camera"] and now["focus_on"] == second and now["light"] == {"from": "backlight"} and film.problems() == []
    names = {c["id"]: c["name"] for c in film.project["characters"]}
    told = film.advice()
    assert told["shot_91"] == (f"{names[second]} in front of {names[first]}, {names[first]} too small", True)
    assert told["shot_92"][1] is False and names[second] in told["shot_92"][0] and "shot_90" not in told  # a trifle is not worth a word
    assert film.to_check() == []
    film.undo()
    assert film.project == before and film.to_check() == [] and "shot_91" not in film.advice()  # somebody wanted it like that
    film.redo()
    assert film.shot("shot_91")["view"] == better and film.advice()["shot_91"][1]


def test_an_effect_and_a_light_can_be_taken_away(film):
    first, _ = film.shot("shot_92")["visible"]
    mist = {"effect": {"name": "Mist", "shape": "puff", "moves": "hangs", "at": "head", "colour": "#ffffff", "second": "#ffffff", "glows": False, "size": "large", "amount": "many", "speed": "slow", "because": "cold"}, "who": first, "start": 0}
    film.change_shot("shot_92", shows=[mist], light={"tone": "dark"})
    film.take_advice([looked("shot_92", .9, {"veiled": [.9, first, None]}, {"shows": [], "light": None})])
    assert "shows" not in film.shot("shot_92") and "light" not in film.shot("shot_92")
    assert film.without_advice("shot_92") and film.shot("shot_92")["shows"] == [mist] and film.shot("shot_92")["light"] == {"tone": "dark"}


def test_it_can_be_filmed_again_as_it_was(film):
    first, _ = film.shot("shot_91")["visible"]
    before = copy.deepcopy(film.shot("shot_91"))
    film.take_advice([looked("shot_91", .9, {"small": [.9, first, None]}, {"view": {**before["view"], "size": "face"}})])
    assert film.shot("shot_91") != before and film.without_advice("shot_91") and film.shot("shot_91") == before
    assert film.left() == ["shot_91"] and "shot_91" not in film.to_check() and not film.without_advice("shot_90")
    film.forget_looks()  # a new script has new shots with old numbers
    assert film.left() == [] and film.to_check() == ["shot_90", "shot_91", "shot_92"]


def test_what_somebody_changed_in_the_meantime_stays(film):
    first, _ = film.shot("shot_91")["visible"]
    asked = film.project
    film.change_shot("shot_91", view={**FAR, "height": "top"})
    film.change_shot("shot_92", seconds=3.0)
    better = {"view": {**FAR, "size": "whole", "side": "quarter"}}
    assert film.take_advice([looked("shot_91", .9, {"small": [.9, first, None]}, better), looked("shot_92", .9, {"small": [.9, first, None]}, better), looked("shot_77", .9, {}, better)], asked) == ["shot_92"]
    assert film.shot("shot_91")["view"]["height"] == "top" and film.shot("shot_92")["seconds"] == 3.0 and "shot_91" in film.to_check()


@pytest.mark.parametrize("words", [{"view": {**FAR, "size": "huge"}}, {"focus": ["nobody"]}, {"light": {"from": "the moon"}}, {"shows": [{"effect": {}, "who": "nobody", "start": 0}]}])
def test_words_that_do_not_exist_change_nothing(film, words):
    first, _ = film.shot("shot_91")["visible"]
    before = copy.deepcopy(film.project)
    assert film.take_advice([looked("shot_91", .9, {"small": [.9, first, None]}, words)]) == [] and film.project == before
    assert film.advice()["shot_91"][1] is False


@pytest.mark.parametrize("text", ["", "[]", "{", '{"shot_91": 5}', '{"shot_91": {"words": "a"}}', '{"shot_91": {"words": "a", "before": "b", "left": true, "was": [], "faults": 3}}', '{"shot_91": null}'])
def test_a_damaged_note_is_forgotten(film, text):
    film.take_advice([looked("shot_91")])
    (film.job_folder / "looks.json").write_text(text, encoding="utf-8")
    assert film.to_check() == ["shot_90", "shot_91", "shot_92"] and film.advice() == {} and film.left() == [] and not film.without_advice("shot_91")
    film.leave("shot_92")
    assert film.left() == ["shot_92"]


def test_whoever_has_seen_the_film_has_seen_its_pictures(film):
    seen = ["shot_90", "shot_91"]
    job = {"mode": "still", "render": seen, "shots": [{"id": one, "key": "a" * 64, "frames": 24} for one in (*seen, "shot_92")], "output": "out", "notes": {}}
    film.remember_made(film.project, job)
    assert film.left() == []  # a drawing is not the film
    film.take_advice([looked("shot_90", .9, {"small": [.9, "tara", None]})])
    film.remember_made(film.project, {**job, "mode": "preview"})
    assert film.left() == seen and film.to_check() == ["shot_92"] and "shot_90" in film.advice()  # what was found in it can still be read
    film.change_shot("shot_91", view={**FAR, "height": "high"})
    assert film.to_check() == ["shot_91", "shot_92"] and film.left() == seen  # a hint is welcome, but it stays


def test_what_was_approved_is_not_filmed_in_another_way(film, tmp_path):
    first = series.approve(tmp_path, film)
    draft = series.open_version(tmp_path, first["series"], 1)
    assert draft.to_check() == [] and draft.left() == [one["id"] for one in first["shots"]]
    assert series.open_version(tmp_path, first["series"], 1, sequel=True).left() == []


def test_the_word_for_the_tension_draws_no_picture_again(film):
    keys = lambda: {one["id"]: one["key"] for one in film.build("preview")["shots"]}
    before, mark = keys(), film._mark(film.project, "shot_91")
    film.change_shot("shot_91", tension="rising")
    assert keys() == before and film._mark(film.project, "shot_91") == mark
    job = film.build("preview", ["shot_90", "shot_91"], leave=["shot_91"])
    assert job["leave"] == ["shot_91"] and next(one for one in job["shots"] if one["id"] == "shot_91")["tension"] == "rising" and "leave" not in film.build("preview")
    assert formats.check_project({**film.project, "shots": [{**film.project["shots"][-1], "tension": "loud"}]})


# --- from the button to the film ---

FAKE = """
import json, sys, time
from pathlib import Path
check, folder, here = sys.argv[-2] == "--check", Path(sys.argv[-1]), Path(__file__).parent
job, answer = json.loads((folder / "job.json").read_text(encoding="utf-8")), json.loads((here / "answer.json").read_text(encoding="utf-8"))
with open(here / "asked.txt", "a", encoding="utf-8") as asked:
    asked.write(json.dumps([check, job["render"], job.get("leave", []), {one["id"]: one["view"]["side"] for one in job["shots"] if "view" in one}]) + "\\n")
for number, name in enumerate(job["render"], 1):
    shot = next(one for one in job["shots"] if one["id"] == name)
    if check:
        if answer.get("fail") == name:
            sys.exit("It broke")
        if answer.get("wait") == name:
            print("ANIFORGE " + json.dumps({"event": "started"}), flush=True)
            time.sleep(30)
        found = answer.get(name, {"total": 0, "faults": {}, "words": None})
        print("ANIFORGE " + json.dumps({"event": "checked", "shot": name, "number": number, "of": len(job["render"]), "place": f"out/check/{name}-{shot['key'][:10]}", **found}), flush=True)
        continue
    place = folder / "out" / job["mode"] / f"{name}-{shot['key'][:10]}"
    place.mkdir(parents=True, exist_ok=True)
    (place / "done.json").write_text("{}")
    print("ANIFORGE " + json.dumps({"event": "shot_done", "shot": name, "reused": False}), flush=True)
if not check:
    (folder / "out" / job["mode"] / "film.mp4").write_bytes(b"x")
    print("ANIFORGE " + json.dumps({"event": "film_done"}), flush=True)
"""


@pytest.fixture
def studio(window, tmp_path, monkeypatch):  # noqa: F811
    """The window with the film, and a Blender that answers what the test wants. Returns (window, answer(...), asked())."""
    here = tmp_path / "fake"
    here.mkdir()
    (here / "fake.py").write_text(FAKE, encoding="utf-8")
    monkeypatch.setattr(launcher, "command", lambda blender, script, *arguments: [sys.executable, str(here / "fake.py"), *map(str, arguments)])
    monkeypatch.setattr("aniforge.app.window.available_mb", lambda: 8000)
    config.save_settings(blender=sys.executable)
    with_film(window.store)

    def answer(**words):
        (here / "answer.json").write_text(json.dumps(words), encoding="utf-8")
    answer()
    return window, answer, lambda: [json.loads(line) for line in (here / "asked.txt").read_text(encoding="utf-8").splitlines()] if (here / "asked.txt").exists() else []


def test_the_film_is_drawn_after_the_weak_picture_was_put_right(qt, studio):  # noqa: F811
    window, answer, asked = studio  # noqa: F811
    first, _ = window.store.shot("shot_91")["visible"]
    better = {**window.store.shot("shot_91")["view"], "side": "quarter"}
    answer(shot_91={"total": .9, "faults": {"back": [.9, first, None]}, "words": {"view": better}, "after": .1})
    window.show_page("Export")
    page = window.pages["Export"]
    page.render_film("preview")
    wait(qt, window)
    everything = [one["id"] for one in window.store.project["shots"]]
    (check, drawn, left, was), (film, all_of_it, _, now) = asked()
    assert (check, drawn, left, was["shot_91"]) == (True, ["shot_90", "shot_91", "shot_92"], [], "side") and (film, all_of_it, now["shot_91"]) == (False, everything, "quarter")
    assert window.failures == [] and window.store.film_is_current() and page.looked.isVisibleTo(page) and f"1 weak picture was corrected: shot {everything.index('shot_91') + 1}." in page.looked.text()

    page = shots(window, "shot_91")
    name = next(c["name"] for c in window.store.project["characters"] if c["id"] == first)
    assert page.level.text() == "The big moment" and page.found.text().startswith("The quick drawing was weak: ") and name in page.found.text() and page.restore.isVisibleTo(page)
    page.restore.click()
    assert window.store.shot("shot_91")["view"]["side"] == "side" and not page.restore.isVisibleTo(page) and window.failures == []
    window.pages["Export"].render_film("preview")
    wait(qt, window)
    assert len(asked()) == 3 and asked()[-1][0] is False and asked()[-1][3]["shot_91"] == "side"  # nobody corrects it a second time

    page = shots(window, "shot_92")
    page.view["height"].setCurrentIndex(page.view["height"].findData("ground"))
    page.push_view("height")
    window.pages["Export"].render_film("preview")
    wait(qt, window)
    assert asked()[-2][:3] == [True, ["shot_92"], ["shot_92"]] and window.failures == []  # looked at, but it stays as it was chosen by hand


def test_without_quick_drawings_there_is_still_a_film(qt, studio):  # noqa: F811
    window, answer, asked = studio  # noqa: F811
    answer(fail="shot_91")
    window.show_page("Export")
    window.pages["Export"].render_film("preview")
    wait(qt, window)
    assert [one[0] for one in asked()] == [True, False] and window.store.film_is_current() and window.failures == []
    assert window.store.to_check() == []  # somebody has seen the film, so it does not change by itself any more


def test_stop_stops_the_drawings_and_the_film(qt, studio):  # noqa: F811
    window, answer, asked = studio  # noqa: F811
    answer(wait="shot_91")
    before = window.store.project
    window.show_page("Export")
    window.pages["Export"].render_film("preview")
    for _ in range(2000):
        qt.processEvents()
        if window.bar.isVisible() and window.bar.value() == 1:
            break
        time.sleep(.005)
    window.worker.stop()
    wait(qt, window)
    assert window.failures == ["Stopped."] and [one[0] for one in asked()] == [True] and window.store.project == before and window.store.film("preview") is None


def test_little_memory_and_stills_need_no_drawings(qt, studio, monkeypatch):  # noqa: F811
    window, _, asked = studio  # noqa: F811
    window.show_page("Export")
    window.start_render("still", ["shot_90"], "Drawing", lambda: None)
    wait(qt, window)
    monkeypatch.setattr("aniforge.app.window.available_mb", lambda: 1000)
    window.pages["Export"].render_film("preview")
    wait(qt, window)
    assert [one[0] for one in asked()] == [False, False]


def test_the_strip_shows_how_the_tension_rises(qt, window):  # noqa: F811
    page = shots(window, window.store.project["shots"][0]["id"])
    strip, low = page.list, page.list.sizeHint().height()
    assert not strip.tense and not page.level.isVisibleTo(page) and page.happens.text() and not page.found.isVisibleTo(page) and not page.restore.isVisibleTo(page)  # an older film has no such words
    with_film(window.store)
    window.refresh()
    qt.processEvents()
    assert strip.tense and strip.sizeHint().height() == strip.height() > low and [clip.tension for clip in strip.clips[-4:]] == ["calm", "peak", "release", None]
    assert strip.clips[-3].words.startswith(f"Shot {len(strip.clips) - 2}, 2 seconds, the big moment")
    picture = strip.grab().toImage()
    scale, bottom = picture.devicePixelRatio(), picture.height() - 5
    left, wide = strip.edges()[-3]
    shades = [picture.pixelColor(round((left + wide * n / 40) * scale), y).name() for n in range(40) for y in range(round((strip.height() - 32) * scale), bottom)]
    assert LANTERN in shades  # a spark stands over the big moment
    assert shots(window, "shot_91").level.text() == "The big moment" and window.failures == []


# --- the real one ---

@pytest.mark.blender
@pytest.mark.skipif(not os.path.isfile(config.DEFAULT_BLENDER.get(sys.platform, "blender")), reason="Blender is not installed")
def test_the_renderer_finds_what_is_weak_and_films_it_better(qt, film):  # noqa: F811
    """In the first picture a cloud hangs in front of the face, and behind the last one there is nothing to see."""
    from PySide6.QtGui import QImage
    first, _ = film.shot("shot_90")["visible"]
    near = {**FAR, "show": "one", "size": "half", "side": "quarter", "height": "level", "lens": "normal"}
    cloud = {"name": "Cloud", "shape": "puff", "moves": "hangs", "at": "head", "colour": "#ffffff", "second": "#ffffff", "glows": False, "size": "huge", "amount": "many", "speed": "slow", "because": "a test"}
    project = copy.deepcopy(film.project)
    project["shots"] = [{**one, "tension": "calm", "view": FAR if one["id"] == "shot_92" else near, **({"shows": [{"effect": cloud, "who": first, "start": -2.0}]} if one["id"] == "shot_90" else {})} for one in project["shots"] if one["id"] in ("shot_90", "shot_92", "shot_93")]
    film.apply({**project, "lines": []})
    assert film.problems() == []

    def look(*left):
        heard = []
        job = film.build("preview", film.to_check(), leave=left)
        launcher.Blender(config.DEFAULT_BLENDER[sys.platform]).run("--check", film.job_folder, on_event=heard.append)
        assert json.loads((film.job_folder / "job.json").read_text(encoding="utf-8")) == json.loads(json.dumps(job))  # it only looks
        return {one["shot"]: one for one in heard if one["event"] == "checked"}
    found = look()
    clouded, bare = found["shot_90"], found["shot_93"]
    assert list(found) == ["shot_90", "shot_92", "shot_93"] and clouded["faults"]["veiled"][:2] == [1.0, first] and clouded["words"]["shows"] == [] and clouded["after"] < .3 * clouded["total"]
    assert bare["faults"]["empty"][0] > .5 and bare["words"]["view"] != near and bare["after"] < .6 * bare["total"]
    drawings = {name: film.job_folder / one["place"] for name, one in found.items()}
    for place in drawings.values():
        assert sorted(one.name for one in place.iterdir()) == ["1.png", "2.png", "3.png", "found.json"] and all((image := QImage(str(place / f"{n}.png"))).width() == 320 and image.height() == 180 for n in (1, 2, 3))
    times = {one: one.stat().st_mtime_ns for place in drawings.values() for one in place.iterdir()}
    left = look("shot_90")
    assert left["shot_90"]["faults"] == clouded["faults"] and left["shot_90"]["words"] is None and left["shot_93"] == bare
    assert times == {one: one.stat().st_mtime_ns for place in drawings.values() for one in place.iterdir()}  # nothing is drawn twice
    assert {"shot_90", "shot_93"} <= set(film.take_advice(list(found.values()))) and film.problems() == [] and "shows" not in film.shot("shot_90") and film.to_check() == []
