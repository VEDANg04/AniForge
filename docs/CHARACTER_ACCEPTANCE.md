# Character generation and motion trials

[Design study](CHARACTER_STUDY.md) · [Character workshop](GUIDE.md#character-workshop) · [Reproduce the tests](#verification-and-limits)

**28 December 2026** · The native Blender workflow produced articulated bodies for three prompts that previously yielded human stand-ins. The optional SDXL and TripoSR trials did not improve the finished motion enough to justify shipping them. The measurements below cover a small set of scenes.

## Using the changes

- In Characters, choose **Build with review**. Use **Local Blender** for text on this device. Try `male swordsman in a red coat`, `a mechanical cat with pointed ears`, `a T. rex`, `a ring of twelve separate raindrops`, or `a walking cube with wings and a hinged lid`. A bare Doraemon reference suggests an original mechanical cat. Automatic uses local assemblies for recognized bodies without an image. The action button shows whether it will send a request.
- For a new body beyond those rules, describe its pieces, pivots, empty space and movement in **Free shapes**. GLM designs from the brief and any selected reference. DeepSeek proposes bounded Blender data. Sending reference pixels to DeepSeek requires its own checkbox. GLM can compare the reference with four views and four action samples. These remote options use credits. Select up to two corrections and optionally one fresh redesign. Schema retries may incur additional requests. No billable calls were made for this study.
- Compare the previews. **Edit brief…** lets you decide what may change. Local edits retain the draft variation. **Review drafts locally** reopens canceled results without another request while the same project and actor remain open in this window. **Use this version** applies one choice. A later new creation draws a fresh variation. Edit an existing actor's maker controls for a wardrobe change. Keep its source to reuse it. Generated candidates are probabilistic and may occasionally look alike.
- The Characters description action, missing-character completion and script casting share the body decision. Assisted paths can still use Sarvam for other designs. **Direct locally** uses no API. Give one design per role separated by semicolons. An existing selected or approved actor keeps its source. Change its rig in Characters. Production plan and storyboard/animatic approvals remain separate.
- To reuse parts within a series, inspect the rendered board and explicitly approve reuse. The series retains the original cast and places privately. The additional rig records store uncoloured geometry, joint pivots, motion roles, version, origin, family and a digest. They contain no actor name, picture, story or prompt. Only compatible native theropod, vessel and orbit records transfer. Custom generated geometry and fitted likenesses stay with their own actors. No global publishing or model training occurs.

## Stage results

1. **Reference and baseline — pass.** Reviewed the top 75 entries by MyAnimeList favorites to get 50 distinct franchises. See the linked observations and four official scene stills. The ranking measures favourites on one site. The visual sample consists of portraits and stills. Original footage, plans and source snapshot are in `local/cast-study/before` and `baseline-code`. The original talking take was replayed on frozen code with the same short voice as the new actor.
2. **Distinct actors and reuse — pass on sampled cases.** The three red coats differ in grayscale by chin, eye angle, fringe, hair mass, shoulders, hem and accessories. A saved plan reopened with just `outfit_colour` changed from `#c84136` to `#1e5884` matched on every other field. Compared corresponding face regions in the raw 1920 × 1080 PNGs. All 24 wide crops (878,180,158,182) and 22 of 24 close crops (755,66,302,425) matched byte for byte. Close frames 21 and 22 each differed by one level in one channel of one pixel. Existing actor, import, portrait and drawing protections are also covered by software tests. No private portraits were used for this trial.
3. **Articulation — pass for the five filmed briefs.** New local construction combines body shapes, sweeps, paired stepping chains, hinge, wing, jaw, tail and separated orbital parts. A focus can replace the visible head. Validation checks parents, pivots, motion roles, bounds and finite coordinates before Blender runs. Geometry data never executes as generated scripts. A walking teapot used the same hinge and legs available to other vessels. A winged walking box was tested as data.
4. **Refinement — partial.** Real footage exposed a cropped vessel, an empty orbital shot and a visible mechanical neck gap. Camera targeting and a socket, post and bearing corrected those defects. Repeated versions, a failed review, an additional redesign, image consent and cancel/resume were exercised with simulated services. Live visual judgment and automatic correction reliability remain untested. For impossible counts, keep the brief and any previous valid preview. A first invalid attempt has no render to show. No automatic reduction.
5. **Local reuse — pass for compatible native parts.** Tested opt-in, an approved dinosaur component applied after restart to a different actor, and rejection of damaged or incompatible entries. Approval remains series-specific. Reuse requires matching joints and form layout. The current library does not infer a safe generic component from arbitrary new meshes.
6. **Hybrid experiment — see measurements below.** No optional route is enabled in the app.
7. **Final animation — original body coverage confirmed, artistic assessment provisional.** Matched two-shot takes at 1080p24 and a second variation per role. Replayed the anonymous reel at source speed with FFmpeg and inspected time samples, selected raw frames, contacts and cuts. There was no independent blind viewer panel. No studio parity claim.

## Dinosaur gait follow-up

The first run used a human stride. The feet lifted too high and the torso twisted through the step. The revised theropod walk and run use a lower recovery arc. Each planted foot moves back relative to the pelvis at the speed the body advances. The hips shift towards the loaded side while the tail counters the turn.

The follow-up render used the same two beats at 1920 × 1080 and 24 fps. In the first 24 frames, left and right paw joints rose by up to 156 and 157 mm respectively. Adjacent planted samples showed 0 mm of displacement rounded to the nearest millimetre. This measures the joints in one run. It cannot rule out claw penetration or slipping on every pose. The second shot checks the head turn. The original comparison table below predates this change.

Recreate the two shots with `python -m tools.cast_review local/rex-check --cases rex --variation 0` and open `local/rex-check/rex/job/out/final/film.mp4`. Choose a new directory for each run.

## Local evidence

File names below identify local research outputs relative to `local/cast-study/`. The repository excludes recordings, model weights and generated footage. The reels are silent for comparison. Original movie files retain their audio.

| File | What to inspect |
| --- | --- |
| `review/compare.mp4` | Eight seconds. Old on the left, new on the right. Each half is 1920 × 1080. |
| `review/new-cast.mp4` | Five unretouched two-second takes in order, ending with the teapot. |
| `review/blind.mp4` | Workflow labels omitted. Each subject appears twice. |
| `review/variations.png` and colour reel (`review/variations.mp4`) | Three different actors, then the first in a blue coat. |
| `review/repeat.mp4` | Second design for each of the four subjects. |
| Spoken take (`cast-a/hero/job/out/final/film.mp4`) | The Windows David Desktop voice says “Hello”. Same local reading and mouth analysis on both versions. |
| `review/mesh.mp4` | TripoSR trial from plain-background native views, rigged and replayed. |

Raw plans, projects, rendered shot folders and movies are under `{run}/{subject}/job/out/final/` with inputs and metrics above the job. Use `cast-a` for the first take and `cast-b` for the second, except the mechanical animal uses `socket-a` and `socket-b`. Other runs are `cast-c/hero`, `reopened/hero`, `talk-before/hero` and `before/{robot,rex,ring}`. The variants use 0, 2 and 9. All takes use Jewel and the same two 24-frame beats. Camera directions are matched. Nonhuman framing scales and targets follow the new body so the subject stays visible. The requested Hill shrine still resolves to the existing bridge set.

| Subject | Visible result and remaining limitation | Native seconds / sampled peak MiB |
| --- | --- | ---: |
| Swordsman | More readable upper lid, fringe, shadow edge and layered coat. The gaze and speaking mouth survive the cut. Recognition is subtle. The topknot reaches the frame edge and the long coat partly hides the sheath. A longer side-on acting test is still warranted. | 52.17 / 2022 |
| Mechanical companion | Pointed ears and a lit eye band remain distinct through the wave and turn. Neck has a visible bearing. Rigid arm and mitten motion still lack finger acting. | 67.58 / 3773 |
| T. rex | Forward mass, counterbalancing tail, hind-foot plants and small arms now read in profile. The close turn foreshortens the snout. Body bounce remains stylized. | 49.98 / 2029 |
| Rain spirit | Independent drops orbit, disperse and return with a clear opening. Wide dispersion puts the outer drops near the edge. | 50.25 / 2182 |
| Walking teapot | Feet alternate and the lid tips up on the recoil. Handle and spout read in silhouette. The handle is angular. | 48.34 / 2203 |

Measured baked paw joints in the first 24 frames of both dinosaur runs and the teapot. Adjacent samples within 6 mm of each joint's minimum height moved 0 mm after rounding. This checks held plants, not every vertex, surface or possible gait. See `measured.log` and the per-take `motion.json`.

## Optional models

Sarvam's public [Token Factory catalogue](https://api.sarvam.ai/v2/models) showed 14 models when checked. Image input and structured replies can help construction. I did not find a documented text-to-image or image-to-3D output API payable with these credits. Indus Cowork's image feature alone does not establish API access. No Sarvam key, personal images or paid inference were used in the comparison.

A local RTX 4060 Laptop GPU with 8 GiB ran isolated model processes. App Python 3.12.14, Blender 5.3.1, experimental Torch 2.8.0+cu128, diffusers 0.35.2 and transformers 4.57.3. [SDXL base 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/tree/462165984030d82259a11f4367a4eed129e94a7b) and [TripoSR](https://huggingface.co/stabilityai/TripoSR/tree/5b521936b01fbe1890f6f9baed0254ab6351c04a) weights were verified. The isolated [TripoSR source](https://github.com/VAST-AI-Research/TripoSR/tree/107cefdc244c39106fa830359024f6a2f1c78871) uses scikit-image marching cubes on Windows and weights-only loading. Blender figures use device-wide nvidia-smi samples every 0.7 s. Model peaks use Torch's allocated bytes. These measure different things and the times are machine-specific.

### Independent TripoSR control

An ordinary graded Blender background reconstructed as a slab. A second native render on a neutral gray world gave usable volumes. Inspected front, side and rear. At 160³ all four surfaces were watertight. None had a skeleton. A rigid alignment, uniform scale and inverse-distance transfer from the four nearest weighted rest vertices allowed the original armature, lighting, actions and camera to replay without hand shaping. Vertex colour shading was needed for the mesh. The fitting distances below measure geometry mismatch with the original rest surface. Poor automatic registration and the material change both contribute to the result.

| Input | Faces / pieces | Mesh seconds / peak MiB | Replay seconds / peak MiB | Median / p95 distance in mm | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Hero | 22104 / 1 | 3.66 / 1866 | 56.49 / 3757 | 45 / 144 | Reject. Face and speech detail collapse. |
| Companion | 21196 / 2 | 1.17 / 1866 | 35.02 / 2015 | 31 / 100 | Reject. Mask and eyes blur, waving arm stretches. |
| Dinosaur | 17608 / 2 | 1.03 / 1866 | 41.22 / 3523 | 73 / 176 | Reject. Teeth and feet lose definition. |
| Rain | 8296 / 13 | 0.98 / 1866 | 50.08 / 3617 | 64 / 173 | Reject. Separate pieces survive but silhouettes soften and motion adds no benefit. |

See `plain/*-views.png`, `plain/tsr-*.json`, `rig-trial/{subject}/{0,1}/metrics.json` and `replay.log`. Only original designs were used. Optional tools run outside project folders and cannot replace a selected actor.

### Text → SDXL → Blender and TripoSR

The first load stopped early. Model-level CPU offload subsequently hit an actual CUDA allocation failure at 3991 MiB allocated. With sequential CPU offload the four 768 × 768 concepts finished as a single batch in 489.73 s plus 6.16 s setup. Peak allocation was 2198 MiB, reserved 2232 MiB. No individual SDXL timings are inferred from the batch. Each used 24 Euler steps, guidance 6.5 and seed 12703. See `sequential.py`, `pilot2-sdxl.log` and `pilot4-sdxl.log`. Missing weights and a simulated low-memory guard were exercised separately in `negative.log`. The native renders below ran after the real failure.

The original briefs were expanded with design cues for SDXL. To test the concept without a paid translator, `guided.py` samples the median HSV in a subject-specific colour range and applies a few **manually selected** design choices from the resulting picture to the same saved native source. No retouching of finished frames. The rig, shots, audio and project style stay fixed. This is a bounded art-direction trial. It does not prove unattended concept translation. TripoSR received each complete original concept. No masks, hand cleanup or hidden-side corrections were supplied.

| Concept and raw mesh views | Guided Blender seconds / peak MiB | TripoSR seconds / peak MiB | Result and decision |
| --- | ---: | ---: | --- |
| Hero (`pilot/hero.png`) · mesh (`pilot/hero-views.png`) | 51.64 / 2003 | 3.52 / 1866 | Short hair, narrow red jacket and navy scarf expose the sheath. Acting is unchanged. The drawing introduced extra blades and a diagram. Its 76294 triangles in two pieces form a thick block. Reject the mesh before rigging. Keep the native options. |
| Companion (`pilot/robot.png`) · mesh (`pilot/robot-views.png`) | 55.23 / 3527 | 1.12 / 1866 | Gold eyes and pale trim read well but give no clear motion gain. Two views fused into one thin panel of 38400 triangles. Reject before rigging. |
| Dinosaur (`pilot/rex.png`) · mesh (`pilot/rex-views.png`) | 47.09 / 3157 | 1.03 / 1866 | Gold head and limbs separate from the dark green body but create abrupt seams. No gain in weight or contact. The 29718-triangle reconstruction has a body, a fused ground shadow and four small fragments. Tested in motion below. |
| Rain (`pilot/ring.png`) · mesh (`pilot/ring-views.png`) | 50.25 / 3680 | 1.20 / 1866 | SDXL invented a person inside a continuous ring. Kept only its blues, which reduced contrast in the native take. The 49296 triangles in 16 pieces include a figure and base. Reject before rigging. |

Native vs guided (`review/concept-compare.mp4`) · Guided takes (`review/guided.mp4`) · Guided samples (`review/guided.png`). Each mesh has a separate topology report under `pilot/tsr-*.json`. Only the dinosaur passed the initial volume check. The other three SDXL mesh animations remain untested. A single concept batch cannot establish general model accuracy.

The initial dinosaur replay (`review/reconstruction.mp4`) matched length but buried the feet. Median / p95 fitting distances were 209 / 539 mm, with 35.34 s for the two shots and a 2025 MiB device peak. Refitting to height and ground (`review/fitted.mp4`) reduced these to 57 / 232 mm, with 35.48 s and 2702 MiB. The shadow solid dragged with the feet. Triangles stretched between the knees and torso. Reject both transfers. A future attempt would need a clean single view, ground separation, joint-aware topology and a rest pose matched to the actual subject before animation. The isolated study environments and weights occupy about 16 GiB locally. They are excluded from the app and from Git.

## Verification and limits

- Run `python -m pytest -m "not blender" -q -rs` for the main test selection. Some unmarked tests still start Blender. The Windows run on the integrated branch passed 580 tests and skipped one Unix shell fixture. The earlier punch regression passed in this run.
- Run `python -m pytest -m blender tests/test_casting.py tests/test_workshop.py tests/test_fight_direction.py -q` to inspect rigs, workshop previews and staged impacts in Blender. All 10 selected cases passed on Windows with Blender 5.3.1. The other 40 tests marked `blender` were outside this run.
- Offline classification uses English words and limited context. Unknown abstractions with clear cues prompt for moving parts or Free shapes. Unrecognized phrases can still be misclassified. The local ring supports 3–22 independently moving pieces. General custom plans allow 2–24 bones and 3–48 forms. An open center is checked against simple solids in front view. Complex surfaces and actual motion still require visual review. Local building does not autonomously critique images. The remote review loop has only been tested with simulated responses.

From the repository root, run `python -m tools.cast_review local/cast-study/rerun --variation 0`. For the spoken sample, add `--voice` followed by the path to a local 16-bit WAV of “Hello” under one second. The tool refuses to overwrite a case. Use `--variation 2` for fresh takes or `--recolour local/cast-study/rerun/hero/plan.json` for the wardrobe comparison.
