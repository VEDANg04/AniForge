# Security

## Report a problem

Please do not write the details of a security problem in a public issue. [Open an issue](https://github.com/byte-banditt/AniForge/issues/new/choose) that only says you have found one, without how it works. A maintainer then arranges a private way to talk.

If you have published an API key by mistake, for example in an issue or a log, revoke it with the provider first.

## Supported version

Only the [newest release](https://github.com/byte-banditt/AniForge/releases/latest) and `main` get fixes.

## What AniForge does to protect you

- The API key stays on your computer, in a file that Git ignores or in the settings folder of the installed app.
- Blender opens jobs with automatic scripts disabled. The app does not import `.blend` files, because they can contain scripts.
- Code written by a model is never run. Answers are checked against catalogues and limits.
- The tools that build installers search them for keys and private names, and stop if they find one.

The installers for Mac and Windows are not signed with a paid certificate yet, so the system warns you at the first start. Download them only from this repository or from [aniforge-app.vercel.app](https://aniforge-app.vercel.app), and compare the SHA-256 on the website.

[What is sent to online services](docs/GUIDE.md#privacy-and-safety)
