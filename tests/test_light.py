"""The light, the focus and everything small that flies, with the real Blender. What the words mean without it is tested with the director."""

import json

import pytest

from aniforge.sarvam import director, set_designer
from aniforge.shared import formats
from aniforge.shared.design import blank
from aniforge.shared.job import build_job


@pytest.mark.blender
def test_every_word_for_light_and_effects_can_be_drawn():
    from test_choreographer import _in_blender
    done, _ = _in_blender("probe_light.py")
    last = [line for line in done.stdout.splitlines() if line.startswith(("PROBLEM", "BUILT"))]
    assert last and last[-1].endswith("PROBLEMS 0"), "\n".join(last[-30:]) + done.stderr[-2000:]
    assert int(last[-1].split()[1]) > 1500


@pytest.mark.blender
def test_a_film_in_a_place_with_light_focus_and_effects(tmp_path):
    """Every frame of a film in which every shot wants another light, a ball is kicked in front of a large moon, dust rises and tears fall."""
    from test_choreographer import ANSWER, SCENE, _in_blender, act, flying, script, seen, shot
    from test_place import answer, plant, thing
    ball = {"name": "Ball", "because": "a ball", "who": 1, "from_start": True, "hold": "ground", "look": "white leather"}
    effects = [flying(), flying("Rings of sound", "ring", "waves", "body"), flying("Steps", "puff", "bursts", "feet", glows=False), flying("Tears", "drop", "falls", "eyes", glows=False)]
    words = [{"from": "backlight", "focus": "deep"}, {"from": "side", "tone": "black_white", "focus": "soft"}, {"from": "silhouette", "tone": "rich", "focus": "to_thing"}, {"from": "from_below", "focus": "to_partner"}, {"from": "front", "focus": "to_distance"}]
    shots = [shot("They run", act(1, "run"), act(2, "run", "with"), stand="one_behind_the_other", first=1, flies=[(3, 1, 0)]), shot("She speaks", act(1, "cry"), line=1, visible=[1], flies=[(4, 1, 1)]),
             shot("The kick", act(1, "overhead_kick", thing=1), views=[seen(1, "one", "half", "front", "low")], flies=[(1, 1, 1), (2, 1, 1)], effects=["dust", "impact_frame", "shock_ring"]),
             shot("He falls", act(1, "rise"), act(1, "sweep", to="partner"), act(2, "swept", "with"), flies=[(1, 2, 2)], effects=["dust"]), shot("He laughs", act(2, "laugh"), line=2, visible=[2])]
    _, film = script(idea=SCENE + " She kicks a ball.", scene={**ANSWER, "things": [ball], "own_effects": effects, "shots": [{**one, "light": {**one["light"], **light}} for one, light in zip(shots, words)]})
    snow = {**flying("Snow", "flake", "falls", "air", glows=False), "because": "winter"}
    place = answer("yard", floor="snow", ground="#e8eef8", snow=.8, time="moonlight", air=[snow, {**snow, "name": "Mist", "shape": "puff", "moves": "hangs", "at": "ground"}], plants=[plant("Fir", "conifer", "back", "some")], things=[thing("street_lamp", "sides", 2)], named=[])
    project = director.apply_script(formats.new_project(), {**film, "setting": set_designer.settle(place, "a yard in deep snow")}, SCENE)
    for character, body in zip(project["characters"], ("woman", "man")):
        character["source"] = {"type": "design", "design": blank(stance="person", like="human", covering="skin", body=body, outfit="dress" if body == "woman" else "robe", size=1.65 if body == "woman" else 1.8)}
    (tmp_path / "project").mkdir()
    (tmp_path / "project/project.json").write_text(json.dumps(project), encoding="utf-8")
    assert formats.check_project(project) == [] and len({one["light"]["from"] for one in project["shots"] if one.get("light")}) == 5
    build_job(tmp_path / "project", tmp_path / "job", "still")
    done, said = _in_blender("probe_film.py", tmp_path / "job")
    assert said and said[-1].startswith("FILM"), done.stdout[-1500:] + done.stderr[-1500:]  # every frame has been set up
    assert len(said) < 4, "\n".join(said)  # nobody has thought about the pictures of this film, so one of them may be weak
