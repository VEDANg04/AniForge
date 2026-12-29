# Install AniForge

[Website](https://aniforge-app.vercel.app) · [Newest release](https://github.com/byte-banditt/AniForge/releases/latest) · [From the source](#from-the-source) · [Back to the overview](../README.md)

## Installers

Download AniForge from the [website](https://aniforge-app.vercel.app) or from [the newest release](https://github.com/byte-banditt/AniForge/releases/latest), and install Blender beside it.

| System | File | Blender |
| --- | --- | --- |
| Windows 10 or 11, x64 | `AniForge-…-windows-x64.exe` in [GitHub Packages](https://github.com/byte-banditt/AniForge/packages) | [5.3.1](https://download.blender.org/release/Blender5.3/) |
| Mac with Apple silicon, macOS 14.4 or later | `…-mac-apple-silicon.dmg` | [5.3.1](https://download.blender.org/release/Blender5.3/) in Applications |
| Mac with an Intel processor, macOS 14.4 or later | `…-mac-intel.dmg` | [4.5 LTS](https://download.blender.org/release/Blender4.5/) in Applications. Newer versions do not run on these Macs |
| 64-bit Linux, Ubuntu 22.04 or of the same age | `…-linux-x86_64.AppImage` | [5.3.1](https://download.blender.org/release/Blender5.3/), unpacked in the home folder, in Downloads or in `/opt` |

### Windows

Get `AniForge.Windows` from the [GitHub NuGet registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-nuget-registry) for `byte-banditt`. GitHub requires sign-in and package read access. Open the `.nupkg` as a ZIP and extract `tools`. Check the installer with `Get-FileHash .\AniForge-…-windows-x64.exe` against the adjacent `.sha256` file. Run the installer and open AniForge from Start. Windows may flag the unsigned installer. Python and Qt are included. Settings and the optional API key stay in `%LOCALAPPDATA%\AniForge`, outside the program directory.

### Mac

Drag AniForge into **Applications**. Apple has not checked this version, so macOS stops it the first time. Choose **Done**, open **System Settings → Privacy & Security**, scroll down and choose **Open Anyway**. The app keeps the API key and the settings in `~/Library/Application Support/AniForge`.

### Linux

Allow the file to run as a program (`chmod +x`) and start it. It keeps the API key and the settings in `~/.local/share/AniForge`. If the system cannot open an AppImage, add `--appimage-extract-and-run`.

### Where your films are

The projects are in `~/AniForge` on every system.

## From the source

Install [Python](https://www.python.org/downloads/) and [Blender](https://www.blender.org/download/). Run the following commands from the repository root. The virtual environment keeps the desktop dependencies separate from Blender's Python.

### Windows · PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m aniforge.app
```

### macOS and Linux · Terminal

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m aniforge.app
```

### First start

In **Settings**, verify the Blender executable. If you want online features, add a [Sarvam API key](https://www.sarvam.ai/) and check the spending limits before sending a request. You can also supply `SARVAM_API_KEY` through the environment.

Then choose **File → Open Afterglow** and render a preview. It needs no API key. Custom hard-surface props need one more tool, see [Sculta props](SCULTA.md).
