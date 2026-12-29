# Contributing to AniForge

Thank you for helping. See the app first on the [website](https://aniforge-app.vercel.app), and look in the [status](STATUS.md) for what works and what is still open.

## Set up

Install Python 3.11 or later and [Blender](https://www.blender.org/download/), then follow [From the source](docs/INSTALL.md#from-the-source). Activate the environment with `source .venv/bin/activate` on macOS and Linux, or `.\.venv\Scripts\Activate.ps1` on Windows, and add the tools for development:

```bash
python -m pip install -e ".[dev]"
git config core.hooksPath tools/hooks
```

The second line turns on the check that runs before every push.

## Test

```bash
python -m pytest -m "not blender"
python -m pytest -m blender tests/test_casting.py tests/test_workshop.py -q
python -m pytest
```

The first command is the one that GitHub runs for every pull request. The second one starts the real Blender. Some tests also look for Blender on their own. Billable services are always simulated, so no test costs credits.

If you changed how something looks, render it and look at it. This makes a repeatable study of some characters:

```bash
python -m tools.cast_review local/cast-review --cases hero robot rex ring pot --variation 0
```

Each case has its own plan, render job and film, such as `local/cast-review/rex/job/out/final/film.mp4`.

## Send a pull request

1. Start a branch from `main`, and open the pull request into `main`.
2. Keep one topic in one pull request, with a test for each change in behaviour.
3. Say what you ran, on which system, and what you did not test. Add a picture or a short clip if the film or the app looks different.
4. Run `python tools/secret_scan.py` before you share anything.

## Rules of the code

- **`aniforge/shared/` belongs to both owners.** The app and the renderer meet there. Propose a change to these formats in an issue before you write it, and keep [CONTRACT.md](aniforge/shared/CONTRACT.md) correct.
- **New code in the renderer** has to run in Blender 5.3 and 4.5 LTS. The differences belong in `aniforge/blender/compat.py`.
- **Models write words and numbers, never code.** Their answers are checked against the catalogue before anything is drawn.
- **Assets need a licence that allows publication.** Name the source and the licence of everything you add.

## Keep private things private

Never commit `.env`, `preview.local.json`, personal reference pictures or your own film projects. `.gitignore` covers the usual places. Your work in `local/` stays on your computer.

[Build the installers](docs/BUILDING.md) · [Windows verification](windows-handoff/README.md) · [Test suite](tests/)
