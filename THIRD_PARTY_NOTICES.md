# Third-party notices

OdoBot modifications © 2026 alexalexandrow and contributors. As of
2026-12-13, release 1.11.4 distributes the combined application under
[AGPL-3.0-only](LICENSE). Changes include the Telegram interface, storage,
reporting and NAS deployment. Keep this change notice with the application.

OdoBot derives from [LubeLogger Telegram Bot](https://github.com/19eddie/lubelogger-telegram-bot).
Copyright (c) 2026 Eddie Barzi. The [complete MIT notice](LICENSES/MIT.txt)
applies to the inherited code. Keep it with redistributed copies.

## Python runtime

The image contains the following components in `/app/.venv/lib/python3.15/site-packages`.
Each distribution carries its own terms in `*.dist-info/licenses/`.
Package versions, source distribution URLs and SHA-256 hashes are in
[uv.lock](uv.lock). Find the matching `[[package]]` and its `sdist` entry.
Download the URL and check the hash before unpacking.

| Terms | Packages |
| --- | --- |
| MIT | aiosqlite, annotated-types, anyio, APScheduler, charset-normalizer, h11, pydantic, pydantic-core, pydantic-settings, typing-inspection, tzlocal |
| BSD-3-Clause | httpcore, httpx, idna, python-dotenv, reportlab |
| MIT-CMU and bundled library licenses | Pillow |
| PSF-2.0 | typing-extensions |
| MPL-2.0 | certifi |
| LGPL v3 option | python-telegram-bot |

OdoBot imports python-telegram-bot as a separate library. Its GPL and
LGPL texts and dual-license notice ship together. To use a compatible
modified version, change the dependency, regenerate the lock and rebuild
the image. The unmodified certifi bundle remains under its own MPL terms.

## Fonts and platform

PDFs use DejaVu Sans and DejaVu Sans Bold from [DejaVu 2.37](https://github.com/dejavu-fonts/dejavu-fonts/releases/tag/version_2_37).
The original TTF files and their [license](bot/fonts/LICENSE.txt) ship together.

ReportLab includes `reportlab/fonts/bitstream-vera-license.txt` and
`DarkGarden-copying*.txt`. Preserve these files alongside the fonts.
Pillow's license file includes notices for its bundled libraries.

The official Python Alpine image, APK packages and timezone data retain
their respective licenses. The runtime has no shell or package manager. Read
`/lib/apk/db/installed` with `docker cp` from a stopped container for package
names, versions and licenses. Python includes its license under
`/usr/local/lib/python3.15/`. The uv executable is confined to the builder.
