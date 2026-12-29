<div align="center">

<a href="https://aniforge-app.vercel.app"><img src="docs/media/banner.webp" width="100%" alt="AniForge. Speak a scene. Watch it become anime. aniforge-app.vercel.app"></a>

<h3>Live website: <a href="https://aniforge-app.vercel.app">aniforge-app.vercel.app</a></h3>

[![Website](https://img.shields.io/website?url=https%3A%2F%2Faniforge-app.vercel.app&label=website&up_message=live&up_color=e8502f&labelColor=10121c&style=flat-square)](https://aniforge-app.vercel.app)
[![Newest release](https://img.shields.io/github/v/release/byte-banditt/AniForge?label=release&color=f5853a&labelColor=10121c&style=flat-square)](https://github.com/byte-banditt/AniForge/releases/latest)
[![Tests](https://img.shields.io/github/actions/workflow/status/byte-banditt/AniForge/tests.yml?branch=main&label=tests&labelColor=10121c&style=flat-square)](https://github.com/byte-banditt/AniForge/actions/workflows/tests.yml)
![macOS, Windows and Linux](https://img.shields.io/badge/runs%20on-macOS%20%C2%B7%20Windows%20%C2%B7%20Linux-1c2a5e?labelColor=10121c&style=flat-square)
![Python 3.11 or later](https://img.shields.io/badge/python-3.11%2B-1c2a5e?labelColor=10121c&style=flat-square)

[Download](#download) · [Quick start](#quick-start) · [What it does](#what-it-does) · [How it works](#how-it-works) · [Documentation](#documentation) · [Contributing](CONTRIBUTING.md)

</div>

AniForge is a desktop studio for short anime films. You describe a scene the way a director would. The app plans the shots, moves the actors and sets the light, and Blender draws the film on your own computer. Every line, camera, face and footfall stays editable, and only the shots you change are drawn again.

<img src="docs/media/afterglow.webp" width="100%" alt="Afterglow, a film of six seconds: Mira stands on a rainy bridge, remembers a sparring match with Dev, and smiles">

<div align="center"><sub><b>Afterglow</b>, the sample film in this repository, as AniForge renders it. Four shots in four looks, made without an API key.</sub></div>

## Download

| System | Get AniForge | Blender beside it |
| --- | --- | --- |
| **Mac, Apple silicon** · macOS 14.4 or later | [Installer and steps](https://aniforge-app.vercel.app/#mac-apple-silicon) | 5.3.1 |
| **Mac, Intel** · macOS 14.4 or later | [Installer and steps](https://aniforge-app.vercel.app/#mac-intel) | 4.5 LTS |
| **Linux, 64-bit** · Ubuntu 22.04 or later | [AppImage and steps](https://aniforge-app.vercel.app/#linux) | 5.3.1 |
| **Windows 10 or 11, x64** | [Download 0.2.2](https://github.com/byte-banditt/AniForge/releases/download/windows-v0.2.2/AniForge-0.2.2-windows-x64.exe) · [Installation steps](docs/INSTALL.md#windows) | 5.3.1 |

**Windows 0.2.2 is unsigned.** SmartScreen may warn or show “Unknown publisher”. [Verify the installer checksum](docs/INSTALL.md#windows) before running it. To use Sarvam preview speech, [create or import the voice file in Settings](docs/INSTALL.md#sarvam-preview-voices).

All installers are available in [GitHub Releases](https://github.com/byte-banditt/AniForge/releases). To run AniForge from its source, see [Install AniForge](docs/INSTALL.md#from-the-source).

## Quick start

1. Install AniForge and Blender, then start AniForge.
2. Choose **File → Open Afterglow**. It opens as your own editable copy.
3. Choose **Render a preview** and watch the film in the app. No API key is needed.
4. Open **Shots**, pick another camera or look, and render again. Only the changed shot is drawn.

## What it does

<table>
<tr>
<td width="50%"><img src="docs/media/app-idea.webp" alt="The Idea screen with the text of the scene and ten looks to choose from"></td>
<td width="50%"><img src="docs/media/app-shots.webp" alt="The Shots screen with a fight, its camera settings and the timeline"></td>
</tr>
<tr>
<td valign="top"><b>Idea.</b> Type or speak the scene. Choose one of ten looks, from cel-shaded to black-and-white manga, or let the app choose.</td>
<td valign="top"><b>Shots.</b> Change the camera, the action, the light and what everybody feels, one shot at a time.</td>
</tr>
</table>

- **Direction in words.** Write "from below, very wide lens" or "her smile freezes". AniForge finds the camera position and the face for it.
- **Actors that act.** About 110 actions, from a hug to a sword fight, and 33 feelings that can change inside a shot. Eyes follow what happens.
- **Characters from a description.** People, animals, robots and stranger bodies, built as editable rigs.
- **Voices in Indian languages and English.** Optional Sarvam speech, with takes you can compare and mouths that match the words.
- **Sound made on your computer.** Footsteps, blades, laughs, sobs and gasps are generated locally.
- **Work without the internet.** The local director films simple English scenes offline.

### From idea to film

| Goal | Where to start | What happens next |
| --- | --- | --- |
| Direct a scene offline | **Idea → Direct locally** | Answer the interview, inspect the plan, approve the storyboard and animatic, then produce the final cut. |
| Draft a screenplay with Sarvam | **Idea → Write a new script** | Review the cast, dialogue, set and shot list. Edit the screenplay before recording. |
| Design an actor | **Characters → Build from text or image…** | Choose a builder, inspect four views and motion samples, then apply one version or refine the brief. |
| Dub a scene | **Characters → Translate lines** | Check the translated lines, audition voices and keep or replace individual takes. |
| Continue a series | **File → Approve episode version** | Save a snapshot of the cast, approved history and recordings for later episodes. |

Try this in **Direct locally**: *Ember the T. rex runs across a bridge. Ember turns.* The [local director guide](docs/DIRECTOR.md) goes on from there.

## How it works

The desktop editor checks a project and writes a render job. A separate Blender process reads the job, builds the scene and writes the pictures and the film. An interrupted render continues where it stopped. The result is an MP4 with 1920 × 1080 pixels and 24 frames a second.

```mermaid
flowchart LR
    A[Desktop editor] --> B[Render job]
    B --> C[Blender]
    C --> D[Film]
    D --> A
    A <-->|Optional requests| E[Sarvam]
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

**On your computer.** Sample playback, local direction, portrait fitting, local text builds and all rendering work without a Sarvam request. AniForge never runs code that a model wrote, and Blender opens jobs with automatic scripts disabled.

**Online, with your own Sarvam API key.** Depending on what you start, Sarvam can receive text, audio, review pictures or a video that you selected. Requests cost credits, and a retry can cost them again. The app counts them and has a local limit. See [models](docs/GUIDE.md#sarvam-models) and [data handling](docs/GUIDE.md#privacy-and-safety).

## Documentation

| Read this | To |
| --- | --- |
| [Install AniForge](docs/INSTALL.md) | Install on every system, or run it from the source |
| [Production guide](docs/GUIDE.md) | Edit a screenplay, design a cast, choose a look, continue a series |
| [Local director](docs/DIRECTOR.md) | Direct a film offline, with fights, sound effects and approvals |
| [Dialogue translation](docs/MAYURA.md) | Translate lines with Mayura |
| [Sculta props](docs/SCULTA.md) | Build custom hard-surface props |
| [Character design study](docs/CHARACTER_STUDY.md) and [trials](docs/CHARACTER_ACCEPTANCE.md) | See how the characters were designed and tested |
| [Build the installers](docs/BUILDING.md) | Package AniForge for Mac, Windows and Linux |
| [Status](STATUS.md) | See what works, what failed and what is untested |

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) explains the setup, the tests and the pull requests. Found a problem or have an idea? [Open an issue](https://github.com/byte-banditt/AniForge/issues/new/choose). For security problems, read [SECURITY.md](SECURITY.md) first.

AniForge is made by [@byte-banditt](https://github.com/byte-banditt) and [@VEDANg04](https://github.com/VEDANg04).

## Licensing

The repository does not declare a project-wide licence. Check the terms of any imported asset before including it in a film. Third-party components keep their own licences.

| Used | Licence |
| --- | --- |
| Qt for Python (PySide6) | LGPL 3.0 |
| NumPy | BSD 3-Clause |
| pytest, for tests only | MIT |
| sarvamai | See its package page |
| Blender, installed separately | GPL |

<div align="center">
<br>
<a href="https://aniforge-app.vercel.app"><img src="aniforge/app/art/icon.png" width="56" alt="AniForge icon"></a>
<br>
<b><a href="https://aniforge-app.vercel.app">aniforge-app.vercel.app</a></b>
</div>
