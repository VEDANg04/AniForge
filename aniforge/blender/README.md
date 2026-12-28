# The renderer

Turns a job folder into pictures and a film. The app starts it, and [CONTRACT.md](../shared/CONTRACT.md) says what goes in and what comes out.

| File | Content |
|---|---|
| `render_job.py` | Start, progress, errors, reuse of finished frames |
| `shoot.py` | One shot: who stands where, when a hit lands, every frame |
| `moves.py` | The 28 moves for people, ten temperaments, and the body of each voice direction. Plain Python |
| `acting.py` | The movement for each of the 110 actions that a director can ask for, made by hand and checked by eye. Plain Python |
| `faces.py` | A face for each of the 33 feelings, with a left and a right side, and how one goes over into the next during a shot. Plain Python |
| `gaze.py` | Where the eyes go: to whoever speaks, to the hand that acts, to what flies. They jump, rest and come back. Plain Python |
| `camera.py` | The camera that is described in words: tries many places, measures what each one shows, keeps the best and moves it |
| `judge.py` | Three quick drawings of a shot before the film is drawn: measures what is weak in them, and tries other words for the camera and the light |
| `framing.py` | The 12 simple cameras of a directed shot, so that nobody is cut off, and the geometry that `camera.py` uses |
| `holding.py` | Objects made for one film: in the fist, on the palms, held up like a picture, in front of the belly, on the ground, in flight. Hands on the floor, on an object or on another person |
| `footing.py` | Feet that do not slide, head and arms that follow late. Plain Python |
| `beasts.py` | The same 28 moves for bodies on four legs, birds and bodies without legs. Plain Python |
| `people.py` | Skeleton solver, and the characters of the character maker: body, face, hair, cloth |
| `detailed.py` | Designed people: 57 bones, drawn face, 8 hairstyles, 6 outfits, swinging hair and cloth |
| `creature.py` | Every other designed body: skin or shell, head, eyes, jaw, tail, and how it stands and strikes |
| `anatomy.py` | Joints and proportions for each kind of body and head. Plain Python |
| `features.py` | What people and creatures share: ears, horns, wings, tufts, strands |
| `machine.py` | Plates, joints and lights for robots and golems |
| `paint.py` | Two clean tones, crisp zones, coat patterns, coloured outlines |
| `sculpt.py` | The shape tools and the swinging strands. Plain numpy, no Blender |
| `imported.py` | Characters from `.vrm` files, versions 0 and 1 |
| `scenery.py` | A place that is described in words: builds it once, and for every shot carries away what stands in front of the actors |
| `surroundings.py` | Sky, ground, walls, edges, rails, water, the land at the horizon, and fields of grass and flowers where the camera looks |
| `plants.py` | Plants grow from a description: form, height, leaf, flower, colours |
| `buildings.py` | Houses are raised from a description: storeys, walls, 12 roofs, 12 windows, 18 extras |
| `props.py`, `props_inside.py`, `props_outside.py` | About 150 things by their word, each in the two colours of this film |
| `kit.py` | The forms from which places are built: boxes with worn edges, turned bodies, cloth, pierced walls. One mesh for each thing |
| `set_paint.py` | Paint for places: light, shadow, lamps, air, ground, water, sky and clouds |
| `lighting.py` | The light on the actors: that of their place, its lamps, a bright edge on the side of the strongest light, and what a shot wants otherwise |
| `flying.py` | Everything small that flies: snow, petals, sparks, flames, lightning, notes, smoke, tears, breath in the cold, and the path of a blade |
| `stage.py` | The simple sets of older films, courtyard, 12 cameras, effects |
| `look.py` | Cel shading, outlines, impact frames, compositing and ten anime styles |
| `sounds.py` | Rain, swings, hits and falls, calculated without sound files, whose voice is how high, and the mix with the lines. Plain Python |
| `foley.py` | Steps, clothes, objects, accents, and who laughs, cries or gasps, on the clock of the picture. Pictures that show an action once more make no second sound, except for cues that somebody chose. Plain Python |
| `film.py` | Frames, sound and captions to `film.mp4` |
| `probe_windows.py` | Regression checks for two real VRMs, voice length and literal output paths |

## How it works

- **Everything moves on every frame**, camera and bodies. A cadence of 2 or 3 frames, if the director asks for it, is only for calm bodies.
- **A move takes over the speed of the one before it** (`Part._join` in `moves.py`), so nothing jerks where a new action starts. Whoever walks brakes before the next move.
- **No hand, elbow, foot or knee jumps.** A hand swings around the shoulder and never goes through it (`swings` in `moves.py`), an elbow turns with its arm (`elbow_way` in `people.py`), a knee changes its side in its own time (`_knees` in `shoot.py`), and a hand goes over from what one action holds or touches to what the next one does (`_blended` in `holding.py`).
- **A foot stands or steps, but never slides.** `footing.py` goes over all poses of a shot before it is drawn, finds every shift of a foot on the ground and turns it into steps. The same file lets head and arms arrive late. Around a blow everything stays exact.
- **Nobody freezes.** Breath, weight shifts, steps and feints on guard, a winner who lets the hands sink, somebody on the ground who tries to get up.
- **A model directs with words, never with limbs.** A project names an action and a few wishes, for example `help_up` with `to: partner`. `acting.py` has the poses. In December a model wrote the places of hands and feet itself. The numbers were valid and the films could not be understood, so this was taken out again.
- **Acting is a layer.** Laughing, crying or waving only moves the upper body, so it works while somebody stands, kneels, sits or lies. Hands go to exact places on the own body, the other one or an object (`holding.py`). A hand that carries something is busy, and the other one acts.
- **Bodies go on over the cut.** Whoever fell lies there in the next shot, crossed arms stay crossed, and a hug lasts until somebody lets go.
- **A lying, kneeling or rolling body really touches the ground** (`_rest` in `shoot.py`). A weapon is turned onto its target by the wrist, and the distance follows from its length.
- **The camera follows from the bodies** (`framing.py`). All poses are known before the camera is placed. A close camera shows the face, and goes back as far as needed when somebody falls, jumps or touches the other one.
- **A camera in words is a search** (`camera.py`). A shot says what is seen, how large, from where, how high, through which lens and how the camera moves. For up to 28 places that fit, five or six moments of the shot are judged: does a body or a wall stand in between, is the face turned away, do arms and legs stand out, is a part of somebody else cut off at the edge, how much of the place is behind them. Whoever is alone in the picture stands a little aside, with room in front of the eyes. It costs no request. A place that looks at somebody from the feet upwards, sits inside a body or behind a wall is never taken. Then all other sides are tried, and only if these are bad too, a simple camera is used and the app says why.
- **What comes at the audience may leave the picture.** If a blow, a jump or a throw happens in the picture, a camera with `side: partner`, or one that stands still with a very wide lens or for a hand or a foot, waits where it lands (`daring`), and only that moment has to be seen in full. The one who lends the camera the eyes is not drawn, but still has a shadow.
- **Nobody is filmed from the feet upwards.** Whoever lies or lifts a leg is seen from the side. With a dress the camera also comes up. Older shots without `begins` keep their rule in `_decent` in `shoot.py`.
- **A place is built from words** (`scenery.py`). The project says what belongs to it, for example six school desks at both sides and three windows in the left wall. [layout.py](../shared/layout.py) finds a spot for everything, always the same one, and keeps the ground free on which the actors move. No model writes a coordinate.
- **Stage hands clear the view.** The place is the same in all shots. For each shot `Place.dress` follows the lines from the camera to heads, hands and feet, and hides what is in between, what somebody would run into, and walls behind which the camera stands. Then the room goes on for a few metres, so nobody sees its end. A wide picture gets something low near the camera, taken from this place.
- **Grass grows where one looks** (`sow` in `surroundings.py`). For each shot up to 4,000 tufts are copied into one mesh. The same blade always stands on the same spot. It stays low where somebody goes, and never covers a face. The wind is calculated by the graphics card.
- **Everything keeps its spot.** Chance depends on the first name of the place and on the name of a thing, not on its number in the list. So a place without its bin is the same place without the bin.
- **Dust needs somebody who falls or lands.** Without that, the effect `dust` is the fine dust that floats in the light.
- **Lamps can be told apart from the sun.** Their light has no blue, so a paint knows how much of each falls on it. At night the place is dark and blue, and warm around its lamps.
- **The actors stand in the light of their place** (`lighting.py`). Every paint of an actor ends in the same small group of nodes. Its numbers are set for each shot, and those of the lamps for each picture, so no shader is built again: the colour of sun and shadow, a second tone where a form turns right away from the light, a warm edge where light on skin ends, two lamps, and a bright line on the side of the strongest light. On hair this line follows the whole head and not each lock, whose own edge is thinner than a pixel. Blender reads every node of every paint once more for each picture, so the group is kept small, and a drawn face is one paint with stored colours.
- **Black shapes stand in front of the moon** (`_moon` in `shoot.py`). For a silhouette outside the sun or the moon leaves its place for this one shot, becomes as large as the picture needs it, and the stage hands carry away what covers it and lower the mountains.
- **What is sharp** (`_sharp` in `shoot.py`). The blur is a share of the width of the picture and depends on its size: much behind a face, little in a wide shot. Everybody who is seen stays sharp. If a hand or a blade comes near the lens, the whole shot has less blur, or it would be a grey spot. The focus only goes to something that is in the picture.
- **A director says what people feel, and never what a brow does** (`faces.py`). Each word is a set of 22 numbers made by hand: brows, lids and corners of the mouth for each side, the iris, how far the mouth is open, teeth, a trembling lip, a jaw that drops. `Mood` works out the face of a whole shot before it is drawn: what somebody feels, what the body does to the face (a laugh, a blow, a shout), and how one goes over into the other. A shock is there in two pictures, sadness takes ten.
- **The skin moves with the mouth** (`_soft` in `detailed.py`). The jaw takes the lower half of the face along, a smile lifts the cheeks, and whatever is drawn on the face bends in the same way. Red cheeks and the shadow over the eyes are paint of the skin (`_flush`): they go round the head and stand in the same light.
- **Faces are drawn for the camera** (`frame_face`). In a half profile the mouth comes round to the side from which it is seen. In a true profile the near eye and the mouth slide round the head after the camera (`_slide`), until they look as they do from 68 degrees. So two people who face each other both have a face. A drop of sweat is a sign and no water: it hangs at the temple that can be seen, and looks at the camera.
- **Eyes meet their target** (`gaze.py`, `_eyes` in `shoot.py`). The plan says at what somebody looks and from which picture on. The angle is worked out when heads and hands are where they are drawn. Eyes jump within two pictures and rest for at least 0.4 seconds. Whoever is afraid looks everywhere, whoever is shy looks down and aside, a cold stare does not move. Two people who hold each other shut their eyes, and the smaller one lays a cheek on the other's chest, so that both faces can be seen.
- **A near picture stays with the eyes** (`_in_sight` in `camera.py`). A head that heaves, laughs or bends down leaves the middle of the picture, but never comes to its edge. After a blow for which the camera has waited it goes along with whoever falls, so no picture ends empty. The camera knows where the eyes are drawn (`eyes_point`), and not only where a head has its middle.
- **Nothing of the air crosses a face.** Snow, petals and scraps of paper leave a gap between the lens and every face, and breath does not hide the eyes.
- **Dark hair stays dark.** Light from behind draws a bright line on the crown. Hair that hangs beside a face has none, because a whole lock is narrower than the line and would turn white.
- **Two heads do not go into each other** (`_heads_apart` in `shoot.py`) when two people laugh or bow in front of each other. What both hands hold is also eaten and drunk with both (`_both_eat` in `holding.py`).
- **Only a shot with `faces` has all this.** Without the field a shot is drawn as before, point by point.
- **What flies has no memory** (`flying.py`). Each copy gets its place from the time and a chance number. The air of a place is a box around what the camera sees, and what leaves it on one side comes in on the other, so a few hundred flakes fill any place. A burst comes where a blow lands. Dust and splinters rather rise where somebody comes down, along the whole body.
- **Some things happen by themselves**: breath in the cold, and snow, sand, leaves or water under fast feet.
- **A foot that meets a ball is as strong a moment as a blow** (`_kicks`): the camera shakes, and an impact frame or a ring belongs to it.
- **Weak pictures are found before the film is drawn** (`judge.py`, command `--check`). A small picture of the first, the strongest and the last moment is really drawn, and rays say to whom each of its 64 x 36 spots belongs. So it can be measured whether something is in front of a face, whether half of somebody stands at the edge, or whether the outline of an actor can be told from what is behind. For a weak shot up to 30 other wordings are judged with bodies made of sticks and balls, and the best three are drawn. A new one has to leave less than 60 % of the faults, and every changed word costs a little, so nothing is changed for nothing.
- **There are three clocks where a moment is slow.** The film has its own time, and camera and voice belong to it. `quick` in [motion.py](../shared/motion.py) turns it into the time of the world, in which rain, sparks and hair move. From there `freeze` leads to the time of the bodies, which stand still for some frames at a hit. The sound asks the same functions.
- **One action can run through several shots** (`take`). Every shot computes the whole action and draws its own part, so nobody jumps at the cut.
- **A blow that meets nothing swings on**, and pulls the body with it.
- **A pose says where hands and feet are**, not how joints bend. So one move fits every size, and also an imported character.
- **Every blow touches.** The attacker steps forward by the measured gap. A small fighter who cannot reach leaps. A block stops the blow at the hands, and a dodge makes it miss.
- **Both bodies stand still for 2 or 4 frames at a hit.** Then the other one reacts with the `reaction` from the catalogue.
- **Picture and sound share one rule for hits**, `fight` in `moves.py`. A hit sounds on the frame on which it lands, a block sounds softer, and a dodge leaves only the swing. A picture that shows the same blow once more makes no second sound.
- **Rain is heard only in shots with a rain effect.** It gets half as loud while somebody speaks.
- **A shot look overrides the project style.** The `STYLES` entries in `look.py` control outlines, shadows and compositing. The four entries with bounce light also change maker geometry and atmospheric detail. The renderer rebuilds the scene when the look changes. `cel` changes nothing, so it stays the look of the main film.
- **Randomness comes only from the seed of the shot.** The same job gives the same picture files on the same computer.
- **A stopped render goes on** at the first missing frame.

## The characters are stand-ins

The maker builds stand-ins from simple shapes. Its parts, sliders and colours still use those shapes. Two approved [pixiv CC0 samples](../assets/pixiv/README.md) are available as complete imported characters for testing.

Imported `.vrm` files are read with Blender's own glTF importer, so the VRM add-on is not needed. Hair and skirts with their own bones follow stiffly, without swinging.

## Designed characters

The source type `design` is a list of choices in [design.py](../shared/design.py): kind of body, nearest animal, covering, markings, horns, wings, outfit, sizes, colours and temperament. A Sarvam model fills it in from the user's words or a picture. **The model writes no geometry and no code.** This folder sculpts, paints and rigs the body from the choices, in 1 to 3 seconds.

| `stance` | Examples | Skeleton |
|---|---|---|
| `person` | Humans, elves, demons, cat girls | Two legs, hands with 15 finger joints each |
| `upright` | Robots, golems, goblins, a panda who fights like a person | Two legs, simpler hands |
| `four_legs` | Wolf, lion, horse, elephant, dragon, robot dog | Four legs, spine, neck, tail |
| `bird` | Eagle, owl, crane, phoenix | Two legs, wings that fold |
| `serpent` | Snake, naga, eastern dragon | A curve of coils |
| `swimmer` | Fish, shark, whale | No legs, swims through the air |
| `floating` | Ghosts, spirits | No legs, two arms |

- **One solid.** Body and head are one shape, described by distances, and get one closed skin. Weights spread over that skin, so joints bend without gaps.
- **Every body knows every move.** The director's list stays the same. For a wolf a punch is a paw or a bite, for a snake a spinning kick is the tail.
- **Blows are aimed.** A long neck bends until the teeth are at the right height, a tail rises, a small fighter leaps. After the blow the smaller one steps out from under the larger one.
- **Temperament** (`manner`) changes stance, tempo, walk and idle gestures, never the moment of a hit.
- **A kick** loads, lifts the knee, snaps, stops at the hit, pulls back and sets the foot down. The hips turn first, the standing foot turns with them.
- **Known limits:** creatures on four legs carry an object in the mouth. Robots and floating bodies have simple hands. In the fastest blows up to 5 % of a leg may come through a coat for a few frames. The style `vivid` makes strong colours very strong.

`tests/test_design.py` builds twelve different creatures and measures soles, cloth and finger joints of a person in every move. `tests/test_renderer.py` lets designed people, walkers, birds, a robot, a snake and a ghost fight, and measures every blow.

## Windows checks

From the repository root with Blender 5.3.1 installed, run

```powershell
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python aniforge/blender/probe_windows.py
```

Use native Windows Qt when drawing the caption pictures. On the test laptop,
Qt's offscreen platform listed no fonts and rendered Hindi as boxes. The
Windows platform found Nirmala UI. Switching the Qt platform and regenerating
the caption images allowed Blender to reuse all three shots.

See [Windows results and contract review](STATUS.md).

## For both people to agree

These need a change in `shared/`, so they are only proposals:

1. **Caption pictures.** Blender tears Hindi and Marathi letters apart, so the app draws the captions, and the renderer lays them over the film. The job folder gets `captions/index.json` and one picture for each line. Without them, a preview or final render stops at once and says why. Stills do not need them.
2. **Lengths of the moves** for `catalogue.json`. With `contact` filled in, the app can warn when a blow would land after the end of its shot. `reach` is not needed, because the renderer measures it.

| Move | `seconds` | `contact` |
|---|---|---|
| `idle` | 2.6 | |
| `guard` | 1.2 | |
| `walk` | 1.1 | |
| `run` | 0.56 | |
| `jump` | 1.1 | |
| `dodge` | 0.8 | |
| `block` | 1 | |
| `punch_jab` | 0.75 | 0.24 |
| `punch_cross` | 0.85 | 0.3 |
| `punch_heavy` | 1.2 | 0.46 |
| `kick_low` | 0.9 | 0.32 |
| `kick_high` | 1.1 | 0.42 |
| `kick_spin` | 1.3 | 0.56 |
| `final_blow` | 1.7 | 0.62 |
| `hit_light` | 0.7 | |
| `hit_heavy` | 1.1 | |
| `thrown_back` | 1 | |
| `knockdown` | 1.3 | |
| `get_up` | 3.2 | |
| `power_up` | 1.1 | |

3. **Names of the outfits** in `catalogue.json`. "Outfit 1" to "Outfit 4" tell neither the user nor Sarvam 105B what they look like. Asked for a long brown coat, 105B chose the short one 3 of 3 times. With these names it chose the long one 2 of 2 times, and the sleeveless top when asked for it.

| ID | `label` |
|---|---|
| `outfit_1` | Short coat, high boots |
| `outfit_2` | Long wide coat |
| `outfit_3` | Sleeveless top, trousers |
| `outfit_4` | Loose jacket, low boots |

## The same job on the other laptop

```bash
.venv/bin/python tools/pack_windows.py local/first_cut/last-gate local/AniForge_Windows.zip
```

This packs the committed code, the job and some of the Mac's pictures. On Windows, `START.bat` renders the job and `tools/same_job.py` compares the result: number of pictures, length and size of the film, sound, and the look of 67 pictures. A picture passes when at most 0.1 % of it looks different. That limit was measured on the Mac only, so look at `result/difference_1.png` before you trust a PROBLEM that is just above it.

The final film goes the same way:

```bash
.venv/bin/python tools/pack_windows.py local/first_cut/last-gate local/AniForge_Final.zip final
```

Its job is 1920×1080. Windows makes each picture as small as the Mac's preview before it compares them, so the Mac never draws the final film. Here at most 5 % of a picture may look different, because a shrunk picture has other edges. `result/film.mp4` is the final film.
