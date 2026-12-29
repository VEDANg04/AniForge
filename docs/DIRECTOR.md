# Local director on Windows

Start the existing desktop app with `.venv\Scripts\python.exe -m aniforge.app`. Set the Blender path in Settings. Use **Idea → Direct locally** for the interview. The original Sarvam script, Characters, Shots and Export tools keep their existing behavior. Direct locally has its own cut and render controls. Its shots do not replace the open screenplay.

## Try an original scene

Enter “Rin meets her brother on a rainy bridge. Rin glances away. He waves.” Pick a base look or let the director infer one. Each sentence or line suggests a beat. The local parser uses English cues and capitalized names. Check the inferred roles, set, movement and ending before accepting. Languages selected on Idea are kept per role. Quoted dialogue becomes provisional text. This path does not record or synthesize voices. On a shot with dialogue, use **Attach voice recording** to stage a local 16-bit WAV of up to eight seconds. Check the speaker and zero-based start frame in `voice`. The recording must fit before rendering. Extend the shot or move the start earlier if necessary.

**Unlimited length** is the default for new projects. Both Direct locally and Write a new script can time a film from its story without a total duration cap. Uncheck it to set a maximum in seconds, including values above 60. Existing projects retain their saved numeric limit. In an existing local draft set `limit` to `null` in the production plan to remove a prior limit before approving. Long films use more shots. Free disk space, available memory, Blender's timeline and external services' request and budget limits still apply. Audio is mixed in windows with overlap so an entire feature-length waveform need not fit in RAM.

The interview saves completed answers. Choose an option, type an alternative, delegate one answer or delegate the rest. Close the window to pause. **Resume review** restores the last saved step. Starting again from the same Idea retains explicit answers. Use a fresh project for an unrelated film.

## Direct a cut

1. Review the plan and its assumptions. The JSON editor exposes cast designs, places and proposed shots. Edit the actual fields under `cast`, `places` and `shots` to revise the film. The story, choice summary and beat labels document intent. Changing labels alone does not rewrite the controls. Save revisions before approval.
2. **Approve plan and build boards** renders a reduced H.264 animatic at 24 fps. New production approaches use every scheduled frame for playback and verification. The three panel thumbnails per shot are navigation points. Legacy production retains the three-panel preview. Click a panel, pause, scrub or check continuity. Frame ranges in the continuity view have an exclusive end. Each shot lasts 24–192 frames. A film can contain any number of shots.
3. Adjust a shot's duration, camera or settings. **Keep total length** redistributes time to neighboring shots. Preview, compare before and after, then apply or discard. Applying changes clears both approvals. Use **Approve revised plan**, then review and approve the new board and animatic. Discarding a preview keeps the existing cut. Use **Revise plan** for broader changes such as reordering shots or changing sets.
4. **Approve board and animatic** unlocks **Produce 1080p**. Interrupted shots retain finished PNGs. The renderer replays the simulation from the start of the shot when resuming. Movie assembly checks dimensions, frame rate and count before replacing the file.
5. Use **Open cuts and editable takes** to find the local evidence. In `.director/cuts/<key>` the approved plan, board, movie and job manifests are separate. Each final shot in `.director/job/out/final/<shot>-<key>/` has its own `take.blend` and `checks.json`. Save manual revisions as a separate file. The next automated job uses its plan and cache rather than the edited file.

## Controls and continuity

### Choose the animation and grade

New local plans use **Hand-drawn**. A maker actor without a custom sculpt or portrait uses original, camera-facing Grease Pencil head drawings with layers for back hair, face, acting and fringe. The body, hands and clothing still use a 3D rig. Hair, highlights and cloth accents have separate drawing layers. The camera angle is part of the drawing. Regenerate after moving the camera. Portrait and sculpt designs keep their own head geometry.

Use **Film defaults** to change the production approach independently of the base look. Hand-drawn can hold a body pose for two frames while the eyes change, then switch to single frames during contact. Stylized 3D keeps the mesh head. Cinematic hybrid combines drawn details and a moving set at full cadence. Use **Shot production approach** to override the film or **Follow film** to reset it. The optional shot `look` overrides the grade. Remove that field to inherit the film style. Older plans without an approach use Legacy production. Explicit overrides remain in place when changing a film default.

### Two-person fights

In **Direct locally**, name both fighters in each attack. Use “then” to connect up to four attacks between the same two people. A period starts a new shot. Try these beats with maker actors Kira and Rook on a mountain terrace.

> Kira turns in anger. Rook punches Kira, who blocks, then Kira jabs Rook. Rook punches Kira in midair. Kira lands a spinning kick on Rook and the stone floor shatters. Rook gets up.

The local director recognizes a jab, punch, heavy punch, uppercut, sweep, kick, front kick, flying kick, spinning kick and final punch. Use “throws a front kick at” or “lands an uppercut on” for a named move. A knockdown ends an exchange. Use one strike per midair shot so both actors can land. The scene uses a shared gravity arc around contact, with hit holds on the same clock as sound. The fight defaults to **Impact ink** unless you choose a look. Cast order establishes screen direction. Review the generated actions before rendering.

- **Cut to contact** (`contact_cut`) frames a hit or guard for a few frames. A dodge, midair exchange and the middle of a long combo keep the wider shot. For chest punches and kicks, the director checks up to 24 angles on the same side of the action and keeps one through the hit hold. A camera lock keeps the underlying shot. Knockdowns use a two-frame ink flash on the last hit. Drawn actors have smears sampled from the striking limb and timed eyelid, jaw, brow and cheek reactions. The mesh export includes editable facial targets.
- **Fracture on landing** (`ground_break`) adds cracked slabs, flying debris and sound at the measured landing. Fragments bounce, slide and settle on a plane. Later shots at the same place inherit the settled geometry in story order. A repair event with `damage` set to false clears earlier breaks. A local override hides damage in one shot. Chips do not collide with actors or with each other. Different places and separate projects have independent ground state.
- Use **Jump to action** for the hit frames. **Geometry checks** displays axial and vertical offsets from the rig target in millimetres. Punches and kicks aimed at the head, chest or guard also report lateral offset. Warnings flag offsets above 10 mm, cropping and likely obstruction of chest strikes by the defender. The obstruction test uses bone volumes. Inspect the render for clothing overlap, visible gaps and silhouette clarity. Pause on a frame and choose **Review paused frame with Clef…** for an optional estimate. Sending the previewed image requires a separate confirmation and uses Sarvam credits.
- Select **Review at 1080p** in the production plan for a 1920 × 1080 animatic. The default stays at 640 × 360. Edits inherit the review resolution. Rebuilding the board requires fresh cut approval and preserves the earlier movie. Both sizes use preview settings and the usual production approval workflow.
- An optional prefix such as `[45s]` distributes spare frames across shots at 24 fps. The existing duration limit still applies. Give the action enough time and allow at most eight seconds per shot. Check the proposed beats in the production plan before rendering.

To reproduce the offline technical board, run `python tools/duel_review.py local/screenings/summit --render` from the app directory using its virtual environment. The script writes the generated plan, project, and a preview job with editable takes and `job/out/preview/film.mp4`. Pass `--shots s06 s11` to inspect a subset. This fixture never records production approval, updates character history or calls Sarvam.

For a five-second inspection, use `python tools/duel_review.py local/screenings/impact --scene punch --hd --render`. For a second cast attacking from the other side in a forest, use `python tools/duel_review.py local/screenings/woods --scene reverse --render`. In the second shot, compare the anticipation at frame 19, ink flash at 24, contact at 26, separation at 43 and landing at 54. Review the performance at normal speed as well.

### Direct a wrist catch

For example, enter “Sam slips. Dev reaches with her left hand. Dev grabs Sam by the right wrist. Dev steadies Sam.” Check `contact.actor`, `target`, `side`, `target_side` and `kind`. A handclasp uses `hand`. A wrist catch uses `wrist`. Keep the corresponding `rescue` roles consistent. The local parser handles bounded English cues. Check ambiguous pronouns or multiple possible helpers. Use maker actors for wrist catches.

Edit the wrist shot's `timing` in frame offsets from zero. Body, gaze, mouth, hands, hair, fabric, effects and camera have separate events. Duration changes rescale these offsets. Use `angle` for the camera offset in degrees. The `locks` array can contain `camera`, `marks` and `pose` to restrict automatic corrections. Check the warning list and the take's `checks.json` for attempted corrections and unresolved problems. A wrist clearance estimate samples finger vertices against an idealized forearm. It cannot establish that the performance reads well.

The `drawing_art` controls fit a grip to the wrist and cuff. Edit the numerical controls in the plan or shot editor and preview the change. The saved recipe includes its parent, version, fitting method and content digest. Plan and cut approval do not grant reuse. **Approve assets for reuse** saves cast, sets and fitted recipe controls in this private series. Only approved generic technique controls can travel between projects. A standalone edit to a Blender file does not update the recipe.


### Inspect maker actors

In **Idea → Direct locally → Production plan**, select a cast member and choose **Inspect actor and compare revisions**. Blender builds an editable `character.blend` and thirteen fixed views in the project's `.director/fittings` folder. Inspect the front, back, both sides and three-quarter A-pose, then the face at 0°, 45° and 80°, high and low angles, fear, resolve and relief. The fitting uses the base look and neutral lighting. A shot can change the pose, look, lighting, camera and prop state.

Edit the cast in the plan editor and inspect again. The comparison shows the earlier image, current image and absolute RGB difference for the same view. The count uses the original 600 × 600 pixels and a threshold of 8 out of 255 in any channel. Choose an earlier revision from the list. Revisions are grouped by actor ID, base look, production approach and renderer version. Even small lighting or surface changes can affect the count. Judge likeness visually. Inspection leaves the working plan and both approvals untouched.

Each maker's `fitting` object accepts these controls. Existing plans can add the object or use the defaults.

| Field | Default | Range | Effect |
|---|---:|---:|---|
| `orbit_flatness` | 0.68 | 0–0.8 | Flattens the eye sockets before eyelids and iris layers are drawn. Shot `correction` adjusts near and far eyes independently. |
| `spring` | 1 | 0–1 | Blends in damped motion of hair tips, scarf, cape and raincoat hem. Zero keeps the underlying movement. |
| `coat_ease_mm` | 22 | 10–55 | Extra room around a raincoat, in millimetres before actor scaling. Include `raincoat` in the cast description. |

The raincoat has front and back panels with matching side seam groups, separate sleeves, cuff groups and a clasp fitted to the chest. These are skinned meshes with procedural secondary motion. Check folds and clipping in extreme poses. The hand meshes have three editable shape keys per digit. In a catch the fingers close before the catcher takes the load. The pin gesture presses the brooch onto the recipient's collar and releases it. The lantern follows the lead's left hand.

Select a storyboard shot and open **Geometry checks**. Iris widths are projected spans before occlusion, in preview pixels. Contact reports count intersecting surface pairs and give the nearest sampled hand vertex to the partner hand, pin or lantern. A clear result can also mean the actors are out of reach. Check the gap and staging together. The analysis covers the participating meshes, and does not test every possible collision with clothing or scenery. Final-resolution measurements are in the corresponding take's `checks.json`.

Earlier director boards must be rebuilt and approved again for these changes. Saved films and old takes retain their own paths. Character Workshop builds and imported VRMs keep their existing workflows.

The implementation uses Blender and original geometry. Design references include [Anime Pilot](https://github.com/andrewtdiz/anime-pilot) for orbital surfaces, [Handcraft](https://github.com/kevintngo/handcraft) for phased grips, [GarmentCode](https://github.com/maria-korosteleva/GarmentCode) for fitted panels and [MintoTsukino](https://x.com/MintoTsukino/status/2136585583892082737) for matched-view review. No external add-on, model, reference artwork or motion library is required.

### Character drawings and reaction cuts

New local maker characters can use the design words `round face`, `oval face`, `angular face` and `square jaw`. Each changes the lower face and eye contours. Add `bun`, `curls`, `glasses`, `bindi` or `moustache` to the appropriate semicolon-separated description. In the plan, edit the cast member's `contour` separately from clothing. Existing cast entries without that field keep their previous head drawing. The new head drawings apply to the hand-drawn and hybrid approaches on standard maker heads. Sculpted, portrait and Workshop heads use their own designs.

For example, try “Ira opens the door as Max and Bea gasp.” In Review, use the menu beside Sound to jump to the shot start, an insert or a press event. The menu shows film frame offsets. Edit the shot's `inserts` list to change shot-relative timing. Each entry has a visible actor ID in `subject`, a `reaction` and integer `start` and `end` frame offsets. Start is included and end is excluded. A cut from 24 to 34 displays ten frames. Keep inserts in order without overlaps. The available reactions are `hold`, `shock`, `doubt`, `tears`, `resolve` and `smile`. Use hold to bring the camera close while retaining the actor's current expression. A recorded speaker retains the voice-driven mouth. Changing the shot duration rescales inserts. Audio still uses its recorded length and chosen start frame.

Try “Ira reaches for a stamp in the office, Max stops her as Bea gasps, then Max stamps the form and smiles.” Keep connected action in one sentence. A single actor can also stamp a letter. For this prop use maker actors, `performance` set to `rest` and the `stamp` prop. The `press` entry names the actor, the optional interrupted actor and timing events. Edit reach, block and withdraw for an interruption. Grasp, lift, strike and clear time the stamp. The mark remains on the paper through the rest of the shot. The `wide_two` camera provides automatic coverage. Choose another camera for the underlying shot or edit the close-ups independently. Use `angle` for a horizontal camera offset. Inspect the fingers and sleeve in playback. Geometry checks report wrist target error during the carry, which cannot certify contact or a collision-free motion. A new shot starts a new prop setup.

### Shot and world controls

- Shot IDs and cast IDs are stable. Set `visible`, `focus_on`, `marks`, `expressions`, `camera`, `look`, `actions`, `effects` and `dialogue` per shot. The existing catalogue lists camera, look, movement and expression names. New controls include `turn` in degrees, `gaze` from −1 to 1 and `correction` for the shot drawing. Performances include rest, turn, catch, pin and cross. For pin and older catches without explicit contact roles, order the two visible actors with the initiator first. The lantern hand prop uses `"prop": "lantern"`.
- Keep the original set in `places`. Reference its ID in each shot. A lower `story_time` returns to an earlier state regardless of playback order. A shot's `local` overrides apply only to that shot. Weather supports rain and clear. Season supports summer, winter, spring and autumn. Damage replaces supported structural elements with rubble. Named set props use simple boxes with coordinates in metres.
- A permanent proposal looks like `{"place":"<place ID>","time":3,"change":{"damage":true,"objects":{"crate":[1,1,0.125]}}}`. It appears in the draft from time 3 onward. Remove the proposal to reject it. **Review permanent events** is a separate confirmation. **Approve assets for reuse** archives visible cast and set recipes independently. **Start next episode** creates a new draft with the same director series. Reuse is by identity, so use the same names and inspect designs. Overlapping drafts based on an older version must refresh before approval.
- The local maker searches its catalogue, sculpt controls and supported motion recipes. Six-wing designs test up to three hinge angles. Unrecognized terms need review. Optional manual lookup reads one fixed Blender documentation page with no project data. No downloaded script is run. Imported VRMs and voice work remain in the existing workflow.
- Rig, camera, face, hair, garment motion and Grease Pencil accents are editable. On the drawing mesh, muting the “Camera correction” shape keys restores the unadjusted facial drawing. Disable the shot's correction and regenerate to test a different angle. Procedural effects and material state may need additional baking for an identical standalone Blender re-render.

## Sound effects

Open **Sound effects…** in Shots or beside the player in Review. For a new mix in Review, choose **Preview edit**, check **Sound** and listen before applying. After applying, review the revised plan and animatic before producing the film. Existing movies stay on disk. An older board needs a new mix before it can be used for production.

- **Anime** is the default. It follows movement, contacts, weather, location, reactions, camera and picture effects. A miss gets air without a hit. Repeated gestures use variations. Rain recedes during a wrist catch.
- People and animals have a voice. Laughing, crying, gasping, sighing, panting, cheering and being hit are heard for as long as they are acted, at the pitch of that actor's recorded lines or, without any, one that fits the body. Nobody laughs into their own line. A beat such as “Ira laughs” or “Max coughs” also adds an editable cue from the group **Voice**.
- **Natural** reduces the automatic mix and skips graphic accents such as surprise and sparkle. It retains voices, physical effects, ambience and the extra cues you specify.
- **Manual** isolates a shot and plays only the listed cues. **Off** silences that shot's effects, including incoming tails. Recorded dialogue and voice-track sounds remain in every mode.
- Choose a sound, zero-based frame, gain and stereo position. **Audition** plays an isolated example at the cue level. **Add** or **Replace** keeps it in the list. **OK** applies the list to the shot editor. Use **Remove** to delete an entry. For the complete performance including variations, pan, reflections and speech ducking, play the rendered preview.
- Shot length edits rescale cue positions. If you change duration in Review, cue offsets in the shot editor refer to the original shot until the edit is previewed. A sound-only change reuses compatible pictures.

The local director also suggests editable cues for some English phrases, such as “a window shatters”, “the phone pings” and “thunder rolls”. These are approximate sound placements. The phrase matcher does not animate an object or interpret arbitrary dialogue. If it misses an event, place the sound directly. Bare rests may stay quiet.

### Design references

The category research used the Japanese descriptions from Sound Effect Lab for [anime reactions and transitions](https://soundeffect-lab.info/sound/anime/), [weapons and battle](https://soundeffect-lab.info/sound/battle/), [everyday Foley and walking surfaces](https://soundeffect-lab.info/sound/various/), [environments](https://soundeffect-lab.info/sound/environment/) and [machines and transport](https://soundeffect-lab.info/sound/machine/). These informed the distinction between motion and contact, different materials underfoot, background space, and expressive reaction sounds. The bank synthesizes original effects locally from filtered noise, pitched transients and resonant layers. It includes no recordings from those catalogues. Laughs, sobs and other voices come from a model of the vocal cords, the breath and the throat in [vocal.py](../aniforge/shared/vocal.py), also without recordings.
