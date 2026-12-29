<div align="center">

# AniForge

**Direct original anime scenes on your desktop. Render them in Blender.**

[Download](https://aniforge-app.vercel.app) · [Quick start](#quick-start) · [Production guide](GUIDE.md) · [Local director](DIRECTOR.md) · [Architecture](#architecture) · [Development](#development)

<img src="aniforge/app/art/waterlight.jpg" width="32%" alt="Mira crossing a rain-soaked bridge under a full moon"> <img src="aniforge/app/art/impact.jpg" width="32%" alt="A sparring exchange with hand-drawn impact lines"> <img src="aniforge/app/art/jewel.jpg" width="32%" alt="Mira smiling in a close-up with the city lights behind her">

*Waterlight · Impact ink · Jewel light*

</div>

AniForge is an animation editor for macOS, Windows and Linux, for building a cast, staging performances and producing a finished cut. Edit a line, change a camera or adjust a footfall, then preview the affected shots. Blender renders on your machine. Optional Sarvam services add scriptwriting, multilingual voices and visual review.

| Desktop | Runtime | Renderer | Final output |
| --- | --- | --- | --- |
| macOS · Windows · Linux | Python 3.11+ · PySide6 | Blender 5.3.1, on Intel Macs 4.5 LTS | 1920 × 1080 · 24 fps · MP4 |

## Quick start

[Install the app](#installation), then choose **File → Open Afterglow**. The six-second sample contains two characters and four shots. Open **Export**, render a preview and watch it in the app. This path works without an API key.

To make the scene your own, open **Shots → Cast, positions and camera**, change the camera subject or look, and render again. The sample opens as an editable copy.

## Installation

### Installers

Download AniForge from the [website](https://aniforge-app.vercel.app) or from [the newest release](https://github.com/byte-banditt/AniForge/releases/latest), and install Blender beside it.

| System | File | Blender |
| --- | --- | --- |
| Windows 10 or 11, x64 | `AniForge-…-windows-x64.exe` in [GitHub Packages](https://github.com/byte-banditt/AniForge/packages) | [5.3.1](https://download.blender.org/release/Blender5.3/) |
| Mac with Apple silicon, macOS 14.4 or later | `…-mac-apple-silicon.dmg` | [5.3.1](https://download.blender.org/release/Blender5.3/) in Applications |
| Mac with an Intel processor, macOS 14.4 or later | `…-mac-intel.dmg` | [4.5 LTS](https://download.blender.org/release/Blender4.5/) in Applications. Newer versions do not run on these Macs |
| 64-bit Linux, Ubuntu 22.04 or of the same age | `…-linux-x86_64.AppImage` | [5.3.1](https://download.blender.org/release/Blender5.3/), unpacked in the home folder, in Downloads or in `/opt` |

**Windows.** Get `AniForge.Windows` from the [GitHub NuGet registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-nuget-registry) for `byte-banditt`. GitHub requires sign-in and package read access. Open the `.nupkg` as a ZIP and extract `tools`. Check the installer with `Get-FileHash .\AniForge-…-windows-x64.exe` against the adjacent `.sha256` file. Run the installer and open AniForge from Start. Windows may flag the unsigned installer. Python and Qt are included. Settings and the optional API key stay in `%LOCALAPPDATA%\AniForge`, outside the program directory.

**Mac.** Drag AniForge into **Applications**. Apple has not checked this version, so macOS stops it the first time. Choose **Done**, open **System Settings → Privacy & Security**, scroll down and choose **Open Anyway**. The app keeps the API key and the settings in `~/Library/Application Support/AniForge`.

**Linux.** Allow the file to run as a program (`chmod +x`) and start it. It keeps the API key and the settings in `~/.local/share/AniForge`. If the system cannot open an AppImage, add `--appimage-extract-and-run`.

The projects are in `~/AniForge` on every system.

### From the source

Install [Python](https://www.python.org/downloads/) and [Blender](https://www.blender.org/download/). Run the following commands from the repository root. The virtual environment keeps the desktop dependencies separate from Blender's Python.

**Windows · PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m aniforge.app
```

**macOS and Linux · Terminal**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m aniforge.app
```

In **Settings**, verify the Blender executable. If you want online features, add a [Sarvam API key](https://www.sarvam.ai/) and check the spending limits before sending a request. You can also supply `SARVAM_API_KEY` through the environment.

### Optional Sculta props

Use [Sculta v0.6.0](https://github.com/wrong-nebula/sculta/releases/tag/v0.6.0) to build custom hard-surface props. Extract the native CLI for your system into `local/sculta/` under the repository root. On Windows x64, use `sculta.exe` from `sculta-windows-x86_64.zip` (archive SHA-256 `0467e5962d864999de5ab58f8b05f6f985e385308d80cd35a3e6652e7548efba`). On macOS, use the executable named `sculta`. An installed app looks for it in `local/sculta/` beside its settings, on a Mac in `~/Library/Application Support/AniForge/local/sculta/`. The CLI stays local. Neither an MCP server nor an API key is needed for offline modeling.

* **Idea → Write a new script** and **Place** use the existing Sarvam studio workflow. Describe an unfamiliar object, its distinctive features, and whether an actor should hold it. For example, try “A brass tide gauge with two holes stands beside the window. Rei holds a small toothed dial with a hollow centre.” Sarvam can combine Sculta parts with the existing shapes. Stock set pieces still use their original builders. Without Sculta, Sarvam receives the original shape choices. If a native build fails, check the notes for simpler replacement solids.
* **Idea → Direct locally → Production plan → Build Sculta prop** opens a numeric recipe for a custom set object. Use a new short lowercase ID and a place ID from the plan. **Edit Sculta prop** reopens a saved recipe. Save the revision and review the board. Local modeling is offline and does not interpret free-text prop descriptions.

In the production plan editor, rename the key under `objects` or change its `at` position in metres. Keep the `model` reference with the entry. Delete the entire entry to remove the prop. Pending position changes follow an ID rename. IDs with approved position changes must stay intact. Older baked models can still move and render without a saved recipe.

AniForge fits custom scenery containing Sculta parts to all three requested dimensions. Where the supports have room, they absorb the change in proportions so circular details retain their shape. Inspect the board for stretched details on designs with incompatible dimensions. Assembly warnings flag separated groups and coincident bounds. Intentional overlaps at joints are allowed, and a clean check does not guarantee a collision-free assembly.

The open project reuses up to 16 successful prop designs in memory. Identical simultaneous requests share one attempt. Changing projects clears the design cache. A separate in-memory cache reuses up to 64 validated local solids across positions and colours. Restarts clear both caches. Saved projects retain baked geometry. A new script or location can still incur Sarvam charges for planning. A failed panel or ring operation can get one local reconstruction before the online workflow uses a simpler solid. Check the notes after generation.

Each part uses centimetres. X points right, Y goes away from the audience and Z points up. Start `points` with the centre `[x,y,z]`. All shapes accept a hex `colour`, a `finish` of `facet`, `cel`, `metal` or `light`, and optional `copies` with a `step` vector.

| Shape | Remaining points |
| --- | --- |
| `panel` | `[halfWidth,halfDepth,halfHeight]` followed by up to six `[localX,localZ,holeRadius]` entries |
| `frame` | `[halfWidth,halfDepth,halfHeight]`, then `[openingHalfWidth,0,openingHalfHeight]` |
| `gear` | `[outerRadius,halfDepth,teeth]` with 8–24 teeth |
| `ring` | `[outerRadius,halfDepth,innerRadius]` |
| `profile` | `[0,halfDepth,0]` followed by 3–14 ordered `[localX,0,localZ]` corners, without repeating the first |

The offline builder also accepts native `box`, `ellipsoid` and `sweep` parts. Use up to 12 distinct Sculta parts per object. AniForge saves checked triangles with the design. The receiving renderer needs this branch's code, and can render those designs without Sculta. Run `python -m pytest -q tests/test_sculta.py` with the CLI installed to exercise the native path.

## From idea to film

| Goal | Where to start | What happens next |
| --- | --- | --- |
| Direct a scene offline | **Idea → Direct locally** | Answer the interview, inspect the plan, approve the storyboard and animatic, then produce the final cut. |
| Draft a screenplay with Sarvam | **Idea → Write a new script** | Review the cast, dialogue, set and shot list. Edit the screenplay before recording. |
| Design an actor | **Characters → Build from text or image…** | Choose a builder, inspect four views and motion samples, then apply one version or refine the brief. |
| Dub a scene | **Characters → Translate lines** | Check the translated lines, audition voices and keep or replace individual takes. |
| Continue a series | **File → Approve episode version** | Save a snapshot of the cast, approved history and recordings for later episodes. |

### Try a local scene

> Ember the T. rex runs across a bridge. Ember turns.

Use **Direct locally** and check that Ember is the only role. The local parser uses English action cues and capitalized names. Enter `T. rex with short forearms and a long tail` for the design and `Ember turns` for the ending. Check the planted feet in the tracking shot and the head turn as the camera moves closer. For a local sound effect in the screenplay editor, enter `[roar]` in **Shots**.

The local director keeps its own cut alongside the screenplay. It can use a local WAV recording. The screenplay editor supports synthesized dialogue, captions and take selection. [Compare the workflows](DIRECTOR.md) before starting a longer film.

### Characters and motion

- **Identity.** Fresh designs vary in silhouette, facial proportions, hair and clothing. Edit an existing actor to preserve the chosen design across shots.
- **Anatomy.** Mechanical companions, dinosaurs, walking objects and groups of orbiting pieces can use different joints and motion. A headless character can use an invisible focus point.
- **Review.** Check a silhouette from several angles, inspect a short action and choose what to revise. Approved compatible parts can be reused within a series.
- **Limits.** The local parser recognizes a bounded set of shapes. Online Free shapes accepts up to 24 bones and 48 forms. Inspect unusual bodies for collisions and hidden features before approving a cut.

[Character workshop](GUIDE.md#character-workshop) · [Character design study](CHARACTER_STUDY.md) · [Animation trials](CHARACTER_ACCEPTANCE.md) · [Art direction](GUIDE.md#art-direction)

## Architecture

The desktop editor validates a project and writes a render job. A separate Blender process reads that job, builds the scene and writes frames and a movie. The editor tracks completed work so an interrupted render can resume. Preview and final output have separate caches.

```mermaid
flowchart LR
    A[Desktop editor] --> B[Validated project]
    B --> C[Render job]
    C --> D[Blender]
    D --> E[Frames and MP4]
    E --> A
    A <-->|Optional requests| F[Sarvam]
```

| Component | Responsibility |
| --- | --- |
| [Desktop editor](aniforge/app/) | Project storage, direction, cast editing, approval and export |
| [Shared formats](aniforge/shared/CONTRACT.md) | Project validation, timing and the render job contract |
| [Blender renderer](aniforge/blender/README.md) | Geometry, rigging, performance, lighting, cameras and compositing |
| [Sarvam integration](aniforge/sarvam/) | Structured requests, model selection and credit accounting |
| [Voice pipeline](aniforge/voice/) | Speaker selection, take history, word checks and mouth timing |
| [Voice lab](aniforge/lab/) | Listening trials and comparison reports |

## Privacy and costs

**Local work.** Sample playback, local direction, portrait fitting, local text builds and Blender rendering do not require a Sarvam request. Keep the project folders and their hidden `.studio` directory together when backing up a series.

**Online work.** Depending on the action, Sarvam can receive text, audio, review frames or a selected video. An online workshop reference goes to the design model. Sending it to the geometry model requires a separate checkbox. Retries can incur additional charges. See [model routing](GUIDE.md#sarvam-models) and [data handling](GUIDE.md#privacy-and-safety).

Keep `.env`, `preview.local.json`, personal references and generated projects out of version control. Blender opens generated jobs with automatic script execution disabled.

## Development

Use the virtual environment from [Installation](#installation). Activate it with `.\.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on macOS and Linux.

```bash
python -m pip install -e ".[dev]"
python -m pytest tests/test_moves.py tests/test_sarvam.py -q
python -m pytest -m blender tests/test_casting.py tests/test_workshop.py -q
python -m pytest
```

The second test command launches Blender when installed. Some tests also detect Blender independently of the marker. Tests use simulated responses for billable services.

Render a repeatable character study in a fresh local directory with the following command.

```bash
python -m tools.cast_review local/cast-review --cases hero robot rex ring pot --variation 0
```

Open `local/cast-review/rex/job/out/final/film.mp4` to inspect the dinosaur’s gait. Each case has its own plan, render job and movie.

Run `python tools/secret_scan.py` before sharing changes. To enable the repository's pre-push check in your checkout, run `git config core.hooksPath tools/hooks`.

### Building the installers

| Tool | What it builds |
| --- | --- |
| `python tools/pack_mac.py` | The Mac app and its disk image, for the kind of Mac on which it runs. Nothing is downloaded. The virtual environment has to be made with the Python from python.org, and the command line tools of Xcode have to be installed |
| `python tools/pack_linux.py` | The AppImage, on Ubuntu 22.04 |
| `python tools/build_windows.py dist "PATH\TO\ISCC.exe"` | Windows x64 installer. Use a clean checkout with the dependencies in [windows.yml](.github/workflows/windows.yml) and Inno Setup 6. The older `pack_windows.py` creates a render job for another computer. |
| `tools/try_app.py` | Runs inside an installed app, opens every screen, draws the sample film with Blender and plays it |

For Windows, run [Windows installer](.github/workflows/windows.yml) on `main` with both inputs empty. It installs the build on a fresh runner, opens and closes the editor, uninstalls it and saves the installer as a workflow artifact. After testing that file, run the same workflow on the same commit with the build run ID and the installer's SHA-256. This publishes the checked file to GitHub Packages and verifies the downloaded copy. Each NuGet version is unique.

GitHub builds and tests the Mac and Linux installers when a pull request changes their tools, see [installers.yml](.github/workflows/installers.yml). For a new version, raise `version` in `pyproject.toml` and push a tag such as `v0.2.0`. The installers then lie in the draft of a release, which somebody checks and publishes. The website links to that release. It is hosted on Vercel and is not part of this repository.

[Windows verification](windows-handoff/README.md) · [Platform and model test history](STATUS.md) · [Test suite](tests/)

## Licensing

The repository does not declare a project-wide licence. Check the terms of any imported asset before including it in a film. Third-party components retain their own licences.

| Used | Licence |
|---|---|
| Qt for Python (PySide6) | LGPL 3.0 |
| NumPy | BSD 3-Clause |
| pytest, for tests only | MIT |
| sarvamai | See its package page |
| Blender, installed separately | GPL |
