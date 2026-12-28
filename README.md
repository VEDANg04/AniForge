# AniForge

Speak an idea in an Indian language. Sarvam writes and voices a short anime scene, and Blender draws it on your own computer.

AniForge is a desktop app for Mac and Windows. You can change every line, voice, move and camera, and only the shots you changed are rendered again.

> **State of this copy** — The Mac app goes from an idea to a film with voices and captions. The renderer draws the same film on Mac and Windows. This branch adds Windows-tested director and character tools. Use the matching renderer for new projects. See the [Windows handoff](windows-handoff/README.md) for videos and reproducible checks, and [STATUS.md](STATUS.md) for the Mac report.

## Set up

You need Python 3.11 or newer, [Blender 5.3.1](https://www.blender.org/download/) and a [Sarvam](https://www.sarvam.ai/) API key. The samples open without a key.

Mac:

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m aniforge.app
```

Windows:

```bash
py -3 -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python -m aniforge.app
```

Then open **Settings** in the app, save your API key and check that Blender was found. The key is kept in a `.env` file in this folder, which Git ignores.

## Use

The bar at the bottom always says what comes next. Its burning yellow button does it, whatever screen is open. So you can press only that button from an idea to a finished preview, and use the four screens to change things.

1. **Idea.** Describe the genre, mood, clothing, location and lighting. Let the director pick a base look or click a look to keep it. Use **Add role** or **Omit** to set the cast for the next script. **Move up** reorders recurring actors and keeps their existing shot positions. **Silent film** tells the story through action without speech requests. The **Place** panel lists every building, plant and thing of the set with the reason why it is there. Take something away, change a number, or say what should be different, such as "make it autumn, more lanterns and no scooter", and choose **Change this place**. **Redesign location** makes a new place from your words. The cast and the script stay.
2. **Characters.** Make a character from its description, then change it by hand. Or import a `.vrm` file whose licence allows it. Use **Voice direction** to describe delivery. **Listen** casts the role and records its first line.
3. **Shots.** Change words, direction, camera, moves and effects. The camera is written in words, such as "through the eyes of Ananya, from below, very wide lens". Choose other words, and the app looks for the best place. You can also ask for a change, such as "make this shot angrier". You see it before it is applied. For feedback on a current render, choose **Review still** and confirm the picture. You can copy a suggestion into the change field, then use **Propose** to see the edit.
4. **Export.** Render a fast preview, then the final 1080p video. You see the pictures while Blender draws them. Watch the film here and save it where you want.

Shots and Export show the film as a strip: pictures, voices and moves, each as long as it lasts. Click a shot to choose it, or use the arrow keys. Drag the end of a shot to change its length. The **Length** field does the same.

**Vocal effects.** In Shots, type `[growl]` to create a local sound with jaw movement, without speech or credits. Try `[roar]`, `[snarl]`, `[grunt]`, `[cough]` or `[laugh]`. Use one cue per line, before or after the words. For example, `[growl] Stay back!` translates, records and captions only “Stay back!” and plays a growl first. The Sound menu can also add a growl before speech. To say the word “growl” on its own, put it in quotation marks. Recreate affected takes in Shots or Export for older projects. Earlier recordings stay available.

**Fitting voices.** Enable **Auto-extend shots for voices** in Shots or Export to fit every selected recording and future takes in this project. Enabling it repairs existing short shots in one undoable edit. Only affected shots grow, with up to six extra frames after speech. This can extend the film past its original script limit. Turn it off to approve each extension by hand. Plan and storyboard approvals remain separate.

Before rendering, AniForge checks the selected WAV files against the cut at 24 fps. If a file is missing or damaged, restore it or select another take in Shots. Retry to reuse finished frames. On a memory error the final render restarts Blender once at full quality. The previous final stays available until its replacement passes playback checks.

If your system is set to show less motion, the app does not move by itself.

**File > Open The Last Gate** opens our own film as an example. **File > Open recent** lists your films. They are saved automatically in `AniForge` in your home folder.

## Characters from words

Describe any person, animal, dragon, robot or spirit in **Characters**, with body, colours and temperament, and select **Make from the description**. A film written from an idea designs its whole cast by itself. One request to Sarvam picks a design from fixed lists, and the app sculpts, paints and rigs it on your computer. All of them know every move, so a wolf and a robot can fight.

Change anything afterwards: every choice is a field below the picture, and undo works. Wishes that the lists cannot show, such as a scar, are named under the description. A sword or a guitar comes from the idea of the film, see below.

## Describe the scene like a director

The more you write, the closer the film comes to what you see. One sentence is enough for a film. A whole scene is better. Say where it is, how everybody looks, and then what happens, shot by shot:

> Place: the tiled roof of an old house in Jaipur at sunset.
> People: Ananya, 19, a slim woman with short black hair and a dark red jacket. Raghav, 52, a tall man with long white hair and a blue coat. Each of them holds a curved sword.
> Shot 1. Wide. They stand a few steps apart and take their fighting stance.
> Shot 2. Close on Ananya. She breathes in. She says: "Today I win, master."
> Shot 3. From the side. Raghav swings at her head. She ducks under the blade, spins and kicks his legs away. He falls onto his back.
> Shot 4. She points her sword down at him. He laughs.

Your shots, your names, your looks and the words in quotation marks stay as you wrote them.

**Write the script** turns this into about 110 actions that bodies really know: duck, kneel, hug, cry, help somebody up, spring up from the ground, throw, play an instrument, trip, collapse, and 17 blows with and without a weapon. The model directs with words. It never moves an arm itself. The app works out when a duck has to start, how far apart two people stand, who still lies on the ground in the next shot, where the camera must be so that you see it all, and when the film cuts to another side of the same blow. It also builds the objects that somebody holds, such as a sword, a suitcase or a ball.

Say what the light and the air are like, if you care: "petals in the wind", "the sun behind them", "like an old memory", "blue flames on his blade". Otherwise the model decides. The place gives everybody its light, and a few shots get their own: light from behind or from one side, warm, cold or faded colours, and a focus that goes from a face to what the hand holds. Up to four kinds of effects are invented for each film, such as sparks where blades meet or notes that rise from a guitar.

On **Shots** every action can be changed: which one, when, how, where to and with which hand. **Light and focus** has three choices for each picture, and effects that were made for this film can be removed. What is in the air of a place is listed in the **Place** panel on **Idea**. Planning a scene uses about 0.5 credits and takes about 20 seconds.

## Character workshop

1. In **Characters**, select **Build from text or image…** for a new actor, or **Build with review…** on a card to replace one. You can start from an empty project or replace one actor. Give the actor a name and write a description, choose a PNG, JPEG or WebP image, or do both. **Detailed body** uses the same designs as above. **Free shapes** is for things without a body plan, such as a walking teapot, and the steps below describe it.
2. Set the correction limit to zero, one or two. **Send and build** authorizes this run. GLM designs the anatomy, appearance and moving parts. DeepSeek specifies a skeleton, materials and geometry. Blender constructs and skins the model locally, then renders four views. GLM reviews each version and can request a new plan until it approves or the limit is reached.
3. Compare versions and review notes. **Use this version** saves the plan. Cancel leaves the project alone. If a later revision fails, earlier complete renders remain available. A model verdict is advisory. Check the silhouette, joints and movement yourself.
4. A new actor in an empty project gets a three-second wave shot. To write a film around it, switch to **Idea**, keep the workshop roles selected and describe the action. Only roles within the chosen cast size carry forward. **Save Blender rig** rebuilds an editable, posed .blend file locally. The file contains a rig, not a baked film. Edits in Blender do not sync back into the project.

Free shapes use rigid skinning, up to 24 bones and 48 geometry instructions with optional mirrored copies. The model can specify individual vertices, triangles, curved sweeps, boxes and ellipsoids. Each actor still needs a body and a head. Single-image interpretation can miss depth, occluded details, clothing, joints and topology. Motion is adapted from the existing action set. A gesture may have no matching limb and detailed finger, leg contact and facial animation are limited. The regular maker and VRM imports remain available.

## Recurring casts and episodes

* On **Characters**, **Add editable actor locally** starts a maker rig without a model call. **Fit portrait locally** uses a near-frontal reference, 15 clicks and feature choices. Follow the landmarks from the viewer’s left, then sample the indicated colours. The file stays on this machine. A local fit replaces the current look and description. Undo restores them. Use **Save Blender rig** for the armature, facial shape keys and separate accessories. Unseen surfaces are inferred. For a nonhuman actor use the separate text or image workshop.
* On **Shots**, open **Cast, positions and camera**. Choose visible actors, marks in metres, facing in degrees, sightlines, expressions, look and camera subject. For the letter exchange, place two actors facing one another about 1 m apart, then choose the giver and receiver. Choose **Letter** for an insert. Use **Lens depth of field** for closer linework and wet reflections on rainy hard surfaces at full detail. An actor needs to be visible to speak or act.
* Set story time in that dialog. It defaults to 100 times the episode number plus the zero-based shot index. Set a smaller value for a flashback. In **Story continuity**, propose a change or ask the model for suggestions. Keep the same topic and kind when correcting a belief. **Accept selected** includes it for review. **Reject selected** withdraws it. Rewriting the scene clears outdated proposals. The maker can display left and right eye patches. More complex physical changes still need design work.
* **File → Approve episode version** snapshots designs, actors, casting, recordings, imported models and accepted history. Autosave only updates a working draft. **Open approved version as draft** makes a fresh copy. **New episode from series** continues the latest approved version. **Recall series actor** on Idea restores someone omitted from the current cast. Keep the project folders and the hidden `.studio` directory together in backups. The local library is private to the filesystem user and is not encrypted separately.
* On **Characters**, choose the language and use **Translate lines** to dub from saved English meanings. Check text on Shots before recording. AI chooses the initial voice on first synthesis. When the selected model or language cannot use a saved speaker, listen to a suggested replacement and approve or reject it. Earlier takes are playable on Shots. Changes to casting apply to future recordings. Model suggestions, translation, auditions and voice creation use credits.
* On **Shots**, **Save technique** approves a private recipe. **Use technique** maps its roles onto another cast. It can include numeric tailoring for the first role. The recipe excludes dialogue, names, files and story history. Applying it makes an editable copy.
* **Export** keeps previews and 1080p finals separate. Available RAM and cast size determine detail for uncached previews. A storyboard samples a frame per shot under high pressure. Even a still needs enough memory to load all visible rigs. A failed render leaves the last completed movie on disk.

## Sarvam models

| Model | Job |
|---|---|
| Saaras v4 | Writes down spoken ideas and changes, and checks the words of every made voice |
| Sarvam 105B | Writes the script, translates lines and casts voices |
| GLM-5.3 Flash | Interprets briefs and reference images, designs characters, sets and lighting, reviews character views and individual stills |
| DeepSeek V4.1 Flash | Plans mesh geometry, joints and corrections, stages actions and camera moves, proposes edits |
| Bulbul v4 Flash, or Sarvam's latest TTS model | Speaks the lines |

The Token Factory option in **Settings** is on by default. Turn it off to use 105B alone for text planning and hide the optional tools below. Each request reserves credits at that model's input and output rates. A retry makes a separate reservation.

### Optional Token Factory tools

These tools run only when you send a request. Opening a dialog, rendering a film or using **Direct locally** does not trigger them. Reviews, searches and conversations never approve an event, change a shot or replace a take.

| Where | Model | What to expect |
|---|---|---|
| Idea → Director interview online | `sarvam-105b-conversations` | Edit the initial idea before sending it. Continue the interview or ask for a brief to copy back. Closing the dialog ends the session. |
| Shots → Story continuity → Rehearse dialogue | `sarvam-105b-conversations` | Send the shown character perspective and your messages to rehearse lines. Each turn includes earlier turns in the dialog. |
| Shots → Story continuity → Check continuity | `sarvam-prism` | Select the actor performing in the shot. Preview their line, moves and perspective. Review estimated risks of hidden knowledge, disclosure and conflicting motives. |
| Shots → Story continuity → Search memory | `embeddinggemma-2` | Rank the selected actor’s approved history up to the shot’s story time, including earlier beliefs. Changing actors restores the normal perspective list. |
| Shots → Search techniques online | `embeddinggemma-2` | Rank saved techniques by the meaning of a query. Only generic action, camera and effect labels accompany the query. Pick a technique, assign actors and choose Apply to use it. **Use technique** still works offline. |
| Shots → Review still | `gemma4`, `qwen38-27b`, `deepseekv4.1-flash-1214` or the default `glm5.3-flash` | Choose a reviewer, confirm a current picture, then decide whether to copy its suggested edit. This does not change which model designs characters. |
| Shots → Review still → Clef options | `clef` | Check a frame for anatomy, contact and framing issues, or compare two consecutive frames for changes in appearance. Draw both shots first. Scores are estimates. Verify physical contact in Blender. |
| Export → Review MP4 with Kimi | `kimi-k3.1-pro` | Choose an MP4 up to 28 MiB. Confirm the upload for time-coded feedback on visible motion. Requires Provisioned Throughput. The app checks the authenticated model catalogue before uploading and stops if video input is unavailable. |

Kimi reserves up to 213.61 credits locally because compressed file size cannot predict the number of video tokens. The app settles against reported usage. An interrupted request with unknown usage can retain the reservation. Check your Sarvam dashboard. No tool automatically switches to another reviewer on failure.

The 700-credit local limit covers priced requests. Public installs use Flash. Preview access needs a private local configuration. Enter its credits per 1,000 characters in Settings. If the account owner explicitly enables account billing without a rate, speech is billed by Sarvam and counted separately in characters. The local limit cannot include those charges until you enter the rate. Check the Sarvam dashboard.

## Privacy and safety

- Online requests can send recordings, ideas, scripts, character descriptions and generated voices for verification to Sarvam. Writing, editing and dubbing can include the current speaker’s private story perspective. Event suggestions send the idea and scene beats. Local portrait fitting, library storage and rendering do not require these calls.
- Workshop runs send the confirmed brief and optional reference to GLM. Each visual review sends a sheet of views, including the reference when supplied. DeepSeek gets text and construction data. Images are reduced to at most 768 pixels per side and re-encoded without the original metadata. The project stores the chosen plan and portrait without the reference file. A stop cannot reverse requests already sent.
- Blender files, textures and project files stay local. **Review still** sends the confirmed picture or pair to your chosen reviewer. The app copies the pixels into new PNGs up to 768 pixels per side and omits the project text, file paths, audio and original metadata.
- Only **Review MP4 with Kimi** uploads video. The whole selected file goes to Sarvam, including any audio and metadata. Choose a clip you have permission to share. Cancel before sending to keep it local.
- Online story checks and rehearsals can include the selected actor’s private knowledge from approved episodes. Memory search sends the query and the entries shown, excluding future events and draft proposals. Search vectors are temporary. No private history goes into the shared techniques library.
- All voices are AI-generated.
- The app never runs code written by a model. The app checks model answers against catalogues and numeric bounds before rendering.
- Blender always starts with automatic scripts disabled. `.blend` imports are refused because they can contain scripts. Workshop exports are built from a fresh scene.

## Art direction

### Choosing a look

Choose **File → Open Afterglow** to make an editable copy of the six-second example. Render it directly from the **Export** page without calling a model. It has two maker actors and four shots. The first and last shots show Mira on the bridge, with a memory of a sparring match in between.

The six original looks are still available. Four more use layered lighting and a different finish for maker characters. Pick one on **Idea** or override it under **Shots → Cast, positions and camera**.

| Frame | Look | Try it with |
|---|---|---|
| <img src="aniforge/app/art/impact.jpg" width="200" alt="Impact ink frame"> | Impact ink | A jab or kick with a target. Low side tracking pushes toward contact. Radial strokes and sparks follow the hit. |
| <img src="aniforge/app/art/nocturne.jpg" width="200" alt="Nocturne frame"> | Nocturne | A gentle push toward a face with strong side light, cut shadows and fine outlines. |
| <img src="aniforge/app/art/waterlight.jpg" width="200" alt="Waterlight frame"> | Waterlight | A wide shot of a city footbridge. Ask for a viaduct, towers, stone paving and rain. Wet reflections require full detail. |
| <img src="aniforge/app/art/jewel.jpg" width="200" alt="Jewel light frame"> | Jewel light | A slow push toward a smile. Extra iris highlights, fine lines and soft focus around the face. |

Lens depth of field follows the look by default. Choose **On** or **Off** to override it for one shot. The four new looks default to **On**. Only maker rigs receive new facial drawings, hair and clothing geometry. Imported actors retain their own meshes. The styles are starting points for original scenes. They do not replicate a reference film.

All ten looks support per-film ink and rim colours, lighting, shadows, saturation, glow and pose timing. Manga keeps a monochrome screen.

**The place is made for each film.** A Sarvam model describes it in words: the kind of space, the light, the sky, its houses, plants and things, each with a colour, a number and a reason. Plants grow and houses are raised from that description, so a blue flower that does not exist is no problem. About 150 things are ready, from a school desk to a rickshaw. What is missing, such as a bunch of bananas on a beam, is built from simple forms. The app finds a spot for everything, and for each shot it carries away what would stand between the camera and the actors. Describe what is close, what is behind the actors and what is far away, and everything that you name will be there.

For example, try a solo harbour dance in bright colours with auburn curls, teal jacket, yellow trousers and a goodbye wave. Then try a moonlit manga mystery with a pale bob, long dark coat, faceted ice and a startled reaction. Use **Silent film** for both.

A film has one place. Cast size has no fixed application limit. Available memory, scene complexity and provider context windows constrain practical size. The regular humanoid maker builds from rigged foundations and bounded shapes. Hair, garments and gestures have a finite set of starting forms. It can miss details or produce intersecting geometry. Casting uses available speaker IDs with directed delivery.

## For developers

```bash
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
git config core.hooksPath tools/hooks
```

The tests spend no credits. Those that start the real Blender take about 90 seconds; `-m "not blender"` leaves them out. The Git hook looks for keys and private names before every push.

| Folder | Content |
|---|---|
| `aniforge/shared/` | Project format, checks, job folder. [CONTRACT.md](aniforge/shared/CONTRACT.md) describes what the renderer receives and returns |
| `aniforge/app/` | The desktop app |
| `aniforge/blender/` | The renderer. [Its README](aniforge/blender/README.md) explains how it works |
| `aniforge/sarvam/` | Sarvam requests, credit limit, script writing |
| `aniforge/voice/` | Voice versions, word check, mouth shapes |
| `aniforge/lab/` | The voice test |

## Licences

No licence has been chosen for this code yet.

| Used | Licence |
|---|---|
| Qt for Python (PySide6) | LGPL 3.0 |
| NumPy | BSD 3-Clause |
| pytest, for tests only | MIT |
| sarvamai | See its package page |
| Blender, installed separately | GPL |
