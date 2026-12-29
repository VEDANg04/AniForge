# Build the installers

[Contributing](../CONTRIBUTING.md) · [Install AniForge](INSTALL.md)

| Tool | What it builds |
| --- | --- |
| `python tools/pack_mac.py` | The Mac app and its disk image, for the kind of Mac on which it runs. Nothing is downloaded. The virtual environment has to be made with the Python from python.org, and the command line tools of Xcode have to be installed |
| `python tools/pack_linux.py` | The AppImage, on Ubuntu 22.04 |
| `python tools/build_windows.py dist "PATH\TO\ISCC.exe"` | Windows x64 installer. Use a clean checkout with the dependencies in [windows.yml](../.github/workflows/windows.yml) and Inno Setup 6. The older `pack_windows.py` creates a render job for another computer. |
| `tools/try_app.py` | Runs inside an installed app, opens every screen, draws the sample film with Blender and plays it |

For Windows, run [Windows installer](../.github/workflows/windows.yml) on `main` with both inputs empty. It installs the build on a fresh runner, opens and closes the editor, uninstalls it and saves the installer as a workflow artifact. After testing that file, run the same workflow on the same commit with the build run ID and the installer's SHA-256. It stages the installer and checksum in a GitHub Release draft tagged `windows-v<version>` and verifies the downloaded copy. Review and publish the draft, then update the Windows download links in the README and installation guide.

GitHub builds and tests the Mac and Linux installers when a pull request changes their tools, see [installers.yml](../.github/workflows/installers.yml). For a new version, raise `version` in `pyproject.toml` and push a tag such as `v0.2.0`. The installers then lie in the draft of a release, which somebody checks and publishes. The website links to that release. It is hosted on Vercel and is not part of this repository.
