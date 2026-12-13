# OdoBot distribution review

## Baseline

The release under review is 1.11.0. Its [license](https://github.com/alexalexandrow/odobot/blob/v1.11.0/LICENSE)
matches the MIT text at upstream commit `6ab51d4` byte for byte.
Keep Eddie Barzi's 2026 notice, permission and warranty disclaimer with
copies of the inherited material. The rename did not transfer ownership.
Earlier releases retain the terms shipped with them.

The fork history through `92d5c9c` records work by alexalexandrow and
Dependabot. Review bot-authored changes like any other imported code.
The icon entered the fork in `8ff84c2`. Catalog screenshots illustrate a
test installation. Git records provenance, but cannot establish exclusive
rights to artwork or third-party marks. Check the original assets and any
outside contributions before making ownership claims.

## Reproduce the review

1. Run `git diff 6ab51d4 v1.11.0 -- LICENSE` and `git shortlog -sn 6ab51d4..92d5c9c`.
2. Run `uv tree --locked --no-dev`. Separate the runtime graph from development tools.
3. Download both Linux image archives and the Compose files from the same
   release. Run `sha256sum --check SHA256SUMS` in the download directory.
4. Inspect the layers listed in each archive's manifest. Compare the
   application license with the tag and match the installed distributions
   under `/app/.venv` to the locked graph. Check font notices separately.
5. On each dependency change, review license expressions, bundled components,
   notice files and availability of matching sources for both architectures.

## Findings and boundaries

Both 1.11.0 archives contain the MIT application license, license files for
all 20 runtime distributions, ReportLab's Bitstream Vera notice and both
DarkGarden copying files. Preserve the full wheels, including Pillow's
native library terms. Keep python-telegram-bot replaceable as a Python
package and preserve its LGPL texts. Keep certifi's MPL-covered files
separate and provide access to their sources. These packages retain their
own terms when the application's license changes.

The builder uses uv. The runtime inherits Python, Alpine packages and
timezone data. An application license label describes OdoBot only.
Inspect the specific base image digest and installed APK versions before
redistributing a modified image. This inventory does not certify every
transitive native component or establish rights to external services.
