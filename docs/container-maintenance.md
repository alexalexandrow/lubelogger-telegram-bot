# Container maintenance

## Runtime decision · 2026-12-19

Keep the minimal Alpine runtime. It passed the offline probes and the release
scan on Linux AMD64 and ARM64. A change to Wolfi would require supplying time
zone data, rebuilding Python dependencies for glibc and repeating the NAS
upgrade and rollback tests.

Trivy 0.77.0 scanned each platform separately on the same day. The alternatives
were stock Python images. Only the Alpine image included OdoBot. Counts are
package findings per architecture and depend on each distribution's advisories.

| Image | HIGH / CRITICAL on each platform | Offline result |
| --- | --- | --- |
| OdoBot 1.14.2, Alpine 3.25 | 0 / 0 | SQLite WAL, CA roots and Europe/Riga passed |
| Distroless Python, Debian 13 nonroot | 41 / 0 | Python 3.13.5, SQLite integrity check, CA roots and Europe/Riga passed |
| Chainguard Python, Wolfi | 0 / 0 | Python 3.15 loaded SQLite and TLS modules. Europe/Riga was missing |

Repeat with the following index references. For each image use
`trivy image --scanners vuln --platform linux/amd64 "$image"` and repeat with
`linux/arm64`. Run the interpreter with networking disabled and UID 10001.
Check `zoneinfo.ZoneInfo("Europe/Riga")`, `ssl.create_default_context().get_ca_certs()`
and SQLite's `PRAGMA integrity_check`.

- `ghcr.io/alexalexandrow/odobot@sha256:ea5a2ba8ea34ed5a3bb3d461fc61437ca023b64de1a469ccbec0f22eecb2e3da`
- `gcr.io/distroless/python3-debian13@sha256:ea9e345788506e3b546f48ac256f461ab4c98bd08360878ae27fb1ec500304f0`
- `cgr.dev/chainguard/python@sha256:1dca1874f8172e0dcd241189a0677e59295b9615983dd29eed68a012d33d3613`

## What ships

The [Dockerfile](../Dockerfile) builds from Python's Alpine image and installs
its shared library dependencies into an empty root with the CA bundle,
time zones and APK inventory. The final image starts from scratch. BusyBox,
its shell, ssl_client, apk, pip and uv stay out. Use an explicit Python command
such as `docker compose exec odobot python -m bot.health` for diagnostics.

The stable SQLite package must reach 3.54.1-r1. When a mirror still serves
an older package, the build requests only signed `sqlite-libs=3.55.0-r0`
from Alpine edge. This temporary fallback was needed for ARM64. Remove it
once both stable indexes supply the fix. If the pin disappears first, review
the signed packages and rebuild. Keep the severity gate enabled.

[Runtime checks](../.github/scripts/runtime_probe.py) run offline with a
read-only root, no capabilities and disposable temporary storage. The checks
ensure that package metadata remains readable, verify UID and GID 10001,
check CA roots and Riga seasonal offsets, and reopen a committed SQLite
database in WAL mode. The database never touches the user's dataset.
