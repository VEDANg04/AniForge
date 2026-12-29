# AniForge production guide

[Install AniForge](INSTALL.md) · [Direct locally](DIRECTOR.md) · [Characters](#character-workshop) · [Episodes](#recurring-casts-and-episodes) · [Sarvam](#sarvam-models) · [Privacy](#privacy-and-safety) · [Art direction](#art-direction)

## Editing a screenplay

The action bar suggests the next step for the current project. Use the four screens below to change the cast, performance or cut before exporting. The local director keeps its own plan and approval history.

1. **Idea.** Describe the genre, mood, clothing, location and lighting. Let the director pick a base look or click a look to keep it. Use **Add role** or **Omit** to set the cast for the next script. **Move up** reorders recurring actors and keeps their existing shot positions. **Silent film** tells the story through action without speech requests. The **Place** panel lists every building, plant and thing of the set with the reason why it is there. Take something away, change a number, or say what should be different, such as "make it autumn, more lanterns and no scooter", and choose **Change this place**. **Redesign location** makes a new place from your words. The cast and the script stay.
2. **Characters.** Make a character from its description, then change it by hand. Or import a `.vrm` file whose licence allows it. Use **Voice direction** to describe delivery. **Listen** casts the role and records its first line.
3. **Shots.** Change words, direction, camera, moves and effects. The camera is written in words, such as "through the eyes of Ananya, from below, very wide lens". Choose other words, and the app looks for the best place. You can also ask for a change, such as "make this shot angrier". You see it before it is applied. For feedback on a current render, choose **Review still** and confirm the picture. You can copy a suggestion into the change field, then use **Propose** to see the edit.
4. **Export.** Render a fast preview, then the final 1080p video. You see the pictures while Blender draws them. Watch the film here and save it where you want.

Before a film is drawn for the first time, Blender makes three small, quick drawings of every shot and looks for what is weak in them: a face from behind, half of somebody at the edge, somebody who can hardly be told from the wall. Then the app films this shot in another way, says so on **Shots**, and **Film it as it was** takes it back. Your own choices are never changed. This happens on your computer, and no picture leaves it.

Shots and Export show the film as a strip: pictures, voices, moves and how the tension rises and falls, each as long as it lasts. Click a shot to choose it, or use the arrow keys. Drag the end of a shot to change its length. The **Length** field does the same.

**Feelings are heard.** Whoever laughs, cries, gasps, sighs, shouts, pants, shivers, cheers, sniffs or is hit in a picture also makes the sound of it, for as long as the action lasts. The voice is as high as the one that speaks the lines of this character. If a character never speaks, it fits the body. Animals whimper, yip and bark. All of it is made on this computer, without credits. A film from an earlier version gets these sounds when you render it again, and keeps its pictures. **Sound effects…** on Shots changes their level or turns them off, and its group **Voice** adds more of them.

**Vocal effects.** In Shots, type `[laugh]` to create a local sound with jaw movement, without speech or credits. Try `[cry]`, `[gasp]`, `[sigh]`, `[scream]`, `[pant]`, `[shiver]`, `[sniffle]`, `[groan]`, `[cheer]`, `[cough]`, `[grunt]`, `[growl]`, `[roar]` or `[snarl]`. Stage directions such as `(sighs)` or `*sobbing*` work as well. If a line asks for a laugh or a cough and the voice model cannot perform it, the app adds it before the words. Use one cue per line, before or after the words. For example, `[growl] Stay back!` translates, records and captions only “Stay back!” and plays a growl first. The Sound menu can also add a growl before speech. To say the word “growl” on its own, put it in quotation marks. Recreate affected takes in Shots or Export for older projects. Earlier recordings stay available.

**Fitting voices.** Enable **Auto-extend shots for voices** in Shots or Export to fit every selected recording and future takes in this project. Enabling it repairs existing short shots in one undoable edit. Only affected shots grow, with up to six extra frames after speech. This can extend the film past its original script limit. Turn it off to approve each extension by hand. Plan and storyboard approvals remain separate.

Before rendering, AniForge checks the selected WAV files against the cut at 24 fps. If a file is missing or damaged, restore it or select another take in Shots. Retry to reuse finished frames. On a memory error the final render restarts Blender once at full quality. The previous final stays available until its replacement passes playback checks.

If your system is set to show less motion, the app does not move by itself.

**File > Open The Last Gate** opens our own film as an example. **File > Open recent** lists your films. They are saved automatically in `AniForge` in your home folder.

## Characters from words

Give each role a separate description. Start with the body and what it must do, then add silhouette, colour and expression. **Make from the description**, script casting and completion of missing characters recognize local assemblies. Other descriptions may use Sarvam. Use the workshop's **Local Blender** mode for a text-only build on this device.

New actors can vary in face, hair, proportions and costume. Edit the existing actor to retain its identity across shots. The maker exposes editable parts. A detailed design lists wishes it could not express. Review the body and motion before accepting a custom build.

## Describe the scene like a director

Describe the setting and cast first. Give each shot one action, a camera direction and any dialogue.

> Place: the tiled roof of an old house in Jaipur at sunset.
> People: Ananya, 19, a slim woman with short black hair and a dark red jacket. Raghav, 52, a tall man with long white hair and a blue coat. Each of them holds a curved sword.
> Shot 1. Wide. They stand a few steps apart and take their fighting stance.
> Shot 2. Close on Ananya. She breathes in. She says: "Today I win, master."
> Shot 3. From the side. Raghav swings at her head. She ducks under the blade, spins and kicks his legs away. He falls onto his back.
> Shot 4. She points her sword down at him. He laughs.

Compare the proposed names, designs, quoted dialogue and shot order with the brief before recording.

**Write the script** turns this into about 110 actions that bodies really know: duck, kneel, hug, cry, help somebody up, spring up from the ground, throw, lose something to the wind and catch it out of the air, play an instrument, trip, collapse, and 17 blows with and without a weapon. The model directs with words. It never moves an arm itself. The app works out when a duck has to start, how far apart two people stand, who still lies on the ground in the next shot, where the camera must be so that you see it all, and when the film cuts to another side of the same blow. It also builds the objects that somebody holds, such as a sword, a suitcase or a ball.

Every film has one or two big moments, and everything before leads up to them. Write "this is the big moment" if you want to choose it, or "in slow motion" for a single action. Otherwise the model decides. There the film holds its breath for a second, shows the action from head to foot, then the blow or the jump from a daring place and in slow motion, and stays with what it has done. The strongest cameras, colours and flashes are kept for it.

Say what somebody feels, and above all when it changes: "she smiles, but her eyes fill with tears", "his grin freezes when the blade is at his throat". There are 33 feelings, from tender and cheeky to terrified, with tears, red cheeks, a drop of sweat or eyes without light. For a funny moment write "as in a comic": then eyes become dots or stars. Eyes follow whoever speaks and whatever happens by themselves.

The words in quotation marks stay yours. If you write them in the language of the character, such as Hindi or Marathi, they are said exactly like that. Otherwise they are translated.

Say what the light and the air are like, if you care: "petals in the wind", "the sun behind them", "like an old memory", "blue flames on his blade". Otherwise the model decides. The place gives everybody its light, and a few shots get their own: light from behind or from one side, warm, cold or faded colours, and a focus that goes from a face to what the hand holds. Up to four kinds of effects are invented for each film, such as sparks where blades meet or notes that rise from a guitar.

On **Shots** every action can be changed: which one, when, how, where to and with which hand. **Faces** shows what everybody in the picture feels, and what comes during it. Choose another feeling or a sign such as tears, sweat or a wink, and it changes in every picture of the same action. Films that were directed before this existed keep their faces. **Light and focus** has three choices for each picture, and effects that were made for this film can be removed. What is in the air of a place is listed in the **Place** panel on **Idea**. Time and credit use depend on the request and model.

## Character workshop

1. Open **Characters → Build from text or image…** in an empty project. In an existing cast use **Add from text or image…** or select **Build with review…** on a card. Give the actor a name and brief.
2. Choose the builder below. The action button distinguishes **Build locally** from **Send and build**. For a photograph that must stay on this computer, use **Fit portrait locally** on a maker actor.
3. Inspect the front, side, back, three-quarter view and action samples. Watch for disconnected joints, hidden features and parts that collide. **Edit brief…** reopens the selected draft. Local revisions retain its variation. Cancel keeps the project unchanged. **Review drafts locally** can reopen results while the same actor and project remain in this window.
4. Choose **Use this version** to apply the selected result. A new actor in an empty project starts with a three-second wave shot. **Save Blender rig** creates an editable `.blend` file. Changes made in Blender do not sync back to AniForge.

| Builder | Use it for | Processing |
| --- | --- | --- |
| Local Blender | A swordsman, mechanical cat, running dinosaur or an open ring of twelve drops | Local text rules and Blender. English action and anatomy cues work best. |
| Automatic | A recognized body or an assisted character design | Recognized assemblies without a reference can run locally. Other designs use Sarvam. |
| Free shapes | Custom surfaces, articulated parts and unfamiliar bodies | GLM interprets the brief. DeepSeek proposes geometry and joints. Blender builds the rig locally. |

Online review supports up to two corrections and an optional extra redesign. Each additional request can cost credits. The model's verdict is advisory. Earlier complete versions remain available when a later revision fails.

Free shapes supports up to 24 bones and 48 forms. A focus joint allows a headless body. Geometry can use mirrored copies, triangle meshes, sweeps, boxes and ellipsoids. The local open ring supports 3–22 independently moving pieces. If a requirement cannot be met, decide which constraint to revise. A single reference can leave hidden surfaces ambiguous. An action that needs a missing limb may be incomplete.

## Recurring casts and episodes

* On **Characters**, **Add editable actor locally** starts a maker rig without a model call. **Fit portrait locally** uses a near-frontal reference, 15 clicks and feature choices. Follow the landmarks from the viewer’s left, then sample the indicated colours. The file stays on this machine. A local fit replaces the current look and description. Undo restores them. Use **Save Blender rig** for the armature, facial shape keys and separate accessories. Unseen surfaces are inferred. For a nonhuman actor use the separate text or image workshop.
* On **Shots**, open **Cast, positions and camera**. Choose visible actors, marks in metres, facing in degrees, sightlines, expressions, look and camera subject. For the letter exchange, place two actors facing one another about 1 m apart, then choose the giver and receiver. Choose **Letter** for an insert. Use **Lens depth of field** for closer linework and wet reflections on rainy hard surfaces at full detail. An actor needs to be visible to speak or act.
* Set story time in that dialog. It defaults to 100 times the episode number plus the zero-based shot index. Set a smaller value for a flashback. In **Story continuity**, propose a change or ask the model for suggestions. Keep the same topic and kind when correcting a belief. **Accept selected** includes it for review. **Reject selected** withdraws it. Rewriting the scene clears outdated proposals. The maker can display left and right eye patches. More complex physical changes still need design work.
* **File → Approve episode version** snapshots designs, actors, casting, recordings, imported models and accepted history. Autosave only updates a working draft. **Open approved version as draft** makes a fresh copy. **New episode from series** continues the latest approved version. **Recall series actor** on Idea restores someone omitted from the current cast. Keep the project folders and the hidden `.studio` directory together in backups. The local library is private to the filesystem user and is not encrypted separately.
* On **Characters**, choose the language and use **Translate lines** to dub from saved English meanings. Check text on Shots before recording. AI chooses the initial voice on first synthesis. When the selected model or language cannot use a saved speaker, listen to a suggested replacement and approve or reject it. Earlier takes are playable on Shots. Changes to casting apply to future recordings. Model suggestions, translation, auditions and voice creation use credits.
* On **Shots**, **Save technique** approves a private recipe. **Use technique** maps its roles onto another cast. It can include numeric tailoring for the first role. The recipe excludes dialogue, names, files and story history. Applying it makes an editable copy.
* **Export** keeps previews and 1080p finals separate. Available RAM and cast size determine detail for uncached previews. A storyboard samples a frame per shot under high pressure. Even a still needs enough memory to load all visible rigs. A failed render leaves the last completed movie on disk.

## Sarvam models

For preview speech, follow [Set up Sarvam preview voices](INSTALL.md#sarvam-preview-voices). The app can create the file from your assigned model and speaker IDs or import an existing configuration.

**Settings → Dialogue translation** selects the translator for new screenplays and **Characters → Translate lines**. Mayura v1 is the default. It translates each distinct spoken English line once per character into colloquial native script. The actor confirmation shows the estimated cost before sending. English and standalone cues stay local. Check the words and the speaker's intended meaning on **Shots** before creating a take. When a translation changes, the earlier recording remains playable. Select **Sarvam 105B** for translation with story context. A failed request never switches providers automatically. See the [Mayura translation guide](MAYURA.md).

| Model | Job |
|---|---|
| Saaras v4 | Writes down spoken ideas and changes, and checks the words of every made voice |
| Mayura v1 | Translates spoken English to the selected Indian language, billed at ₹2 per 1,000 characters at pay-as-you-go rates |
| Sarvam 105B | Writes the script, casts voices and optionally translates with context |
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
- The online workshop sends the brief, any selected reference and review sheets to GLM. Free shapes sends DeepSeek the design and geometry. Its separate image checkbox also sends the selected reference to DeepSeek. The app re-encodes image pixels at up to 768 pixels per side without source metadata. Stopping a run cannot recall a request already sent.
- Blender files, textures and project files stay local. **Review still** sends the confirmed picture or pair to your chosen reviewer. The app copies the pixels into new PNGs up to 768 pixels per side and omits the project text, file paths, audio and original metadata.
- Only **Review MP4 with Kimi** uploads video. The whole selected file goes to Sarvam, including any audio and metadata. Choose a clip you have permission to share. Cancel before sending to keep it local.
- Online story checks and rehearsals can include the selected actor’s private knowledge from approved episodes. Memory search sends the query and the entries shown, excluding future events and draft proposals. Search vectors are temporary. No private history goes into the shared techniques library.
- Sarvam creates synthesized takes. The local director can also use a recording you attach.
- The app never runs code written by a model. The app checks model answers against catalogues and numeric bounds before rendering.
- Blender always starts with automatic scripts disabled. `.blend` imports are refused because they can contain scripts. Workshop exports are built from a fresh scene.

## Art direction

### Choosing a look

Choose **File → Open Afterglow** to make an editable copy of the six-second example. Render it directly from the **Export** page without calling a model. It has two maker actors and four shots. The first and last shots show Mira on the bridge, with a memory of a sparring match in between.

The six original looks are still available. Four more use layered lighting and a different finish for maker characters. Pick one on **Idea** or override it under **Shots → Cast, positions and camera**.

| Frame | Look | Try it with |
|---|---|---|
| <img src="../aniforge/app/art/impact.jpg" width="200" alt="Impact ink frame"> | Impact ink | A jab or kick with a target. Low side tracking pushes toward contact. Radial strokes and sparks follow the hit. |
| <img src="../aniforge/app/art/nocturne.jpg" width="200" alt="Nocturne frame"> | Nocturne | A gentle push toward a face with strong side light, cut shadows and fine outlines. |
| <img src="../aniforge/app/art/waterlight.jpg" width="200" alt="Waterlight frame"> | Waterlight | A wide shot of a city footbridge. Ask for a viaduct, towers, stone paving and rain. Wet reflections require full detail. |
| <img src="../aniforge/app/art/jewel.jpg" width="200" alt="Jewel light frame"> | Jewel light | A slow push toward a smile. Extra iris highlights, fine lines and soft focus around the face. |

Lens depth of field follows the look by default. Choose **On** or **Off** to override it for one shot. The four new looks default to **On**. Only maker rigs receive new facial drawings, hair and clothing geometry. Imported actors retain their own meshes. The styles are starting points for original scenes. They do not replicate a reference film.

All ten looks support per-film ink and rim colours, lighting, shadows, saturation, glow and pose timing. Manga keeps a monochrome screen.

**Set design.** The online director can place buildings, plants and props, or propose a new object built from simple shapes. Review the set in **Idea → Place**. The renderer can move objects aside to keep the cast visible.

For example, try a solo harbour dance in bright colours with auburn curls, teal jacket, yellow trousers and a goodbye wave. Then try a moonlit manga mystery with a pale bob, long dark coat, faceted ice and a startled reaction. Use **Silent film** for both.

The online screenplay uses one place. Direct locally accepts up to 16 named roles. Available memory, scene complexity and provider context windows constrain practical size. The regular humanoid maker builds from rigged foundations and bounded shapes. Hair, garments and gestures have a finite set of starting forms. It can miss details or produce intersecting geometry. Casting uses available speaker IDs with directed delivery.
