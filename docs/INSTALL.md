# Install AniForge

[Website](https://aniforge-app.vercel.app) · [Newest release](https://github.com/byte-banditt/AniForge/releases/latest) · [From the source](#from-the-source) · [Back to the overview](../README.md)

## Installers

Download AniForge from [GitHub Releases](https://github.com/byte-banditt/AniForge/releases) and install Blender beside it. The [website](https://aniforge-app.vercel.app) also offers the Mac and Linux downloads.

| System | File | Blender |
| --- | --- | --- |
| Windows 10 or 11, x64 | [AniForge-0.2.2-windows-x64.exe](https://github.com/byte-banditt/AniForge/releases/download/windows-v0.2.2/AniForge-0.2.2-windows-x64.exe) | [5.3.1](https://download.blender.org/release/Blender5.3/) |
| Mac with Apple silicon, macOS 14.4 or later | `…-mac-apple-silicon.dmg` | [5.3.1](https://download.blender.org/release/Blender5.3/) in Applications |
| Mac with an Intel processor, macOS 14.4 or later | `…-mac-intel.dmg` | [4.5 LTS](https://download.blender.org/release/Blender4.5/) in Applications. Newer versions do not run on these Macs |
| 64-bit Linux, Ubuntu 22.04 or of the same age | `…-linux-x86_64.AppImage` | [5.3.1](https://download.blender.org/release/Blender5.3/), unpacked in the home folder, in Downloads or in `/opt` |

### Windows

> [!WARNING]
> **The Windows installer is unsigned.** Microsoft Defender SmartScreen may warn or show “Unknown publisher”. A matching SHA-256 confirms that the file matches the published download. It cannot verify the publisher's identity.

1. Download the installer from the [Windows 0.2.2 release](https://github.com/byte-banditt/AniForge/releases/tag/windows-v0.2.2).
2. In PowerShell, run `Get-FileHash .\AniForge-0.2.2-windows-x64.exe` in the download folder. Compare the result with the [release checksum](https://github.com/byte-banditt/AniForge/releases/download/windows-v0.2.2/AniForge-0.2.2-windows-x64.exe.sha256). If they differ, do not run the file.
3. Run the installer and open **AniForge** from Start. Python and Qt are included. Settings and the optional API key stay in `%LOCALAPPDATA%\AniForge`, outside the program directory.

### Sarvam preview voices

Windows 0.2.2 adds **Settings → Preview voices**. You can use Bulbul v4 Flash with an API key without setting up a preview.

1. Save the API key for your preview-enabled Sarvam account in **Settings**. Keep it separate from the voice file.
2. If you already have a trusted AniForge `preview.local.json`, choose **Import file…**. AniForge checks it before copying it and asks before replacing an existing setup.
3. If you have access but no file, choose **Create file…**. Enter the exact model ID and one or more speaker IDs from your Sarvam preview guide. Use commas for multiple speakers in one language. If you only have a key, ask your preview contact for these IDs and the rate. The form creates a plain speech configuration. Import a complete file for custom performance tags.
4. Enter the price in credits per 1,000 characters when creating the file. If you explicitly select the unknown-rate option, Sarvam can still charge for speech and AniForge cannot include it in the local spending limit. You can enter the rate later under **Preview price**.
5. Select the preview under **Voice model**. File checks are local. They do not verify account access or generate speech.

**Open folder** shows where AniForge reads the file. On Windows the default is `%LOCALAPPDATA%\AniForge\preview.local.json`, regardless of the installer destination. If you copied it manually, choose **Check again**. Windows 0.2.1 users can put the file there and restart. Keep this file private. The public example contains Flash settings.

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
