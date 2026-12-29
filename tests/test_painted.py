"""Painted places and the light saved for the big moments. No network or credits."""

import json

import pytest

from aniforge.app.store import Store
from aniforge.sarvam import set_designer, staging
from aniforge.shared import formats, view
from aniforge.shared.design import blank
from aniforge.shared.job import build_job
from test_choreographer import Fake, _in_blender
from test_place import answer


def project():
    city = {"what": "city", "colour": "#827a89", "height": "middle", "snow": False}
    raw = answer("open", name="After school", named=[], things=[], far=[city], clouds="heaps", floor="grass")
    setting = set_designer.settle(raw, "A tree on a hill above the city")
    actor = {"id": "asha", "name": "Asha", "language": "en-IN",
             "source": {"type": "design", "design": blank(stance="person", like="human", covering="skin")}}
    shot = {"seconds": 1.0, "camera": "fixed", "begins": {"asha": "stand"}, "light": {"focus": "deep"},
            "view": {**view.USUAL, "side": "front", "show": "one", "size": "whole"},
            "actions": [{"who": "asha", "move": "nod", "start": .1, "target": None, "how": {}}]}
    return {**formats.new_project(), "seed": 17, "characters": [actor], "setting": setting,
            "shots": [{"id": "first", **shot}, {"id": "second", **shot}]}


def test_paint_belongs_to_the_place_and_survives_a_change():
    setting = set_designer.settle(answer(), "A classroom")
    assert setting["place"]["painted"] is True
    for value in (True, False, None):
        if value is None:
            setting["place"].pop("painted")
        else:
            setting["place"]["painted"] = value
        assert "painted" not in set_designer.as_answer(setting)
        changed, _ = set_designer.change(Fake(set=answer(time="morning")), setting, "morning", "A classroom")
        assert changed["place"].get("painted") is value
        assert not formats.check_setting(changed)


def test_bad_paint_and_shine_flags_are_refused(tmp_path):
    for value in (0, 1, None, "true", [], {}):
        film = project()
        for target, field in ((film["setting"]["place"], "painted"), (film["shots"][0], "shine")):
            target[field] = value
            assert field in str(formats.check_project(film))
            (tmp_path / "project.json").write_text(json.dumps(film), encoding="utf-8")
            with pytest.raises(ValueError):
                Store(tmp_path)
            del target[field]


def test_the_longest_wide_picture_of_each_peak_can_shine():
    def shot(seconds, size="whole", tension="peak", light=None):
        return {"seconds": seconds, "view": {**view.USUAL, "size": size}, "tension": tension, "light": light or {}}

    shots = [shot(5, tension="calm"), shot(1), shot(3, "face"), shot(2), shot(4, light={"from": "silhouette"}),
             shot(3, tension="release"), shot(2, "half"), shot(6, "detail")]
    for one in (2, 3, 4, 7):
        shots[one]["goes_on"] = 0
    assert staging.plain_light(shots, {"place": {"light": "#ffffff"}}) == shots
    lit = staging.plain_light(shots, {"place": {"light": "#ffffff", "painted": True}})
    assert [i for i, cut in enumerate(lit) if cut.get("shine")] == [3, 6]
    assert not any("shine" in cut for cut in shots)
    assert staging.highlights(lit) == lit
    assert not any("shine" in cut for cut in staging.highlights([shots[2], shots[4]]))


def test_paint_changes_the_whole_set_and_shine_only_one_picture(tmp_path):
    film = project()

    def keys():
        (tmp_path / "project.json").write_text(json.dumps(film), encoding="utf-8")
        assert Store(tmp_path).project["shots"] == film["shots"]
        return [shot["key"] for shot in build_job(tmp_path, tmp_path / "job", "still")["shots"]]

    painted = keys()
    film["shots"][0]["tension"] = "peak"
    assert keys() == painted
    film["shots"][0]["shine"] = True
    lit = keys()
    assert lit[0] != painted[0] and lit[1] == painted[1]
    del film["shots"][0]["shine"]
    del film["setting"]["place"]["painted"]
    assert all(a != b for a, b in zip(painted, keys()))


@pytest.mark.blender
def test_the_filter_leaves_the_actor_alone_and_the_light_resets(tmp_path):
    (tmp_path / "project.json").write_text(json.dumps(project()), encoding="utf-8")
    folder = tmp_path / "job"
    build_job(tmp_path, folder, "still")
    done, _ = _in_blender("probe_place.py", "paint", folder)
    assert done.returncode == 0 and "PAINT CHECKED" in done.stdout, done.stdout[-1600:] + done.stderr[-1600:]
