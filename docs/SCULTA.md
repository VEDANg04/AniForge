# Sculta props

Sculta is optional. AniForge works without it.

Use [Sculta v0.6.0](https://github.com/wrong-nebula/sculta/releases/tag/v0.6.0) to build custom hard-surface props. Extract the native CLI for your system into `local/sculta/` under the repository root. On Windows x64, use `sculta.exe` from `sculta-windows-x86_64.zip` (archive SHA-256 `0467e5962d864999de5ab58f8b05f6f985e385308d80cd35a3e6652e7548efba`). On macOS, use the executable named `sculta`. An installed app looks for it in `local/sculta/` beside its settings, on a Mac in `~/Library/Application Support/AniForge/local/sculta/`. The CLI stays local. Neither an MCP server nor an API key is needed for offline modeling.

* **Idea → Write a new script** and **Place** use the existing Sarvam studio workflow. Describe an unfamiliar object, its distinctive features, and whether an actor should hold it. For example, try “A brass tide gauge with two holes stands beside the window. Rei holds a small toothed dial with a hollow centre.” Sarvam can combine Sculta parts with the existing shapes. Stock set pieces still use their original builders. Without Sculta, Sarvam receives the original shape choices. If a native build fails, check the notes for simpler replacement solids.
* **Idea → Direct locally → Production plan → Build Sculta prop** opens a numeric recipe for a custom set object. Use a new short lowercase ID and a place ID from the plan. **Edit Sculta prop** reopens a saved recipe. Save the revision and review the board. Local modeling is offline and does not interpret free-text prop descriptions.

## Changing a prop

In the production plan editor, rename the key under `objects` or change its `at` position in metres. Keep the `model` reference with the entry. Delete the entire entry to remove the prop. Pending position changes follow an ID rename. IDs with approved position changes must stay intact. Older baked models can still move and render without a saved recipe.

## Fit and caching

AniForge fits custom scenery containing Sculta parts to all three requested dimensions. Where the supports have room, they absorb the change in proportions so circular details retain their shape. Inspect the board for stretched details on designs with incompatible dimensions. Assembly warnings flag separated groups and coincident bounds. Intentional overlaps at joints are allowed, and a clean check does not guarantee a collision-free assembly.

The open project reuses up to 16 successful prop designs in memory. Identical simultaneous requests share one attempt. Changing projects clears the design cache. A separate in-memory cache reuses up to 64 validated local solids across positions and colours. Restarts clear both caches. Saved projects retain baked geometry. A new script or location can still incur Sarvam charges for planning. A failed panel or ring operation can get one local reconstruction before the online workflow uses a simpler solid. Check the notes after generation.

## Shapes

Each part uses centimetres. X points right, Y goes away from the audience and Z points up. Start `points` with the centre `[x,y,z]`. All shapes accept a hex `colour`, a `finish` of `facet`, `cel`, `metal` or `light`, and optional `copies` with a `step` vector.

| Shape | Remaining points |
| --- | --- |
| `panel` | `[halfWidth,halfDepth,halfHeight]` followed by up to six `[localX,localZ,holeRadius]` entries |
| `frame` | `[halfWidth,halfDepth,halfHeight]`, then `[openingHalfWidth,0,openingHalfHeight]` |
| `gear` | `[outerRadius,halfDepth,teeth]` with 8–24 teeth |
| `ring` | `[outerRadius,halfDepth,innerRadius]` |
| `profile` | `[0,halfDepth,0]` followed by 3–14 ordered `[localX,0,localZ]` corners, without repeating the first |

The offline builder also accepts native `box`, `ellipsoid` and `sweep` parts. Use up to 12 distinct Sculta parts per object. AniForge saves checked triangles with the design. The receiving renderer needs a version of AniForge with Sculta support, and can render those designs without Sculta itself. Run `python -m pytest -q tests/test_sculta.py` with the CLI installed to exercise the native path.
