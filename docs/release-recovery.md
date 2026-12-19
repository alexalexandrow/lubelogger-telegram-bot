# Recovering an interrupted release

Use this procedure for the [release workflow](../.github/workflows/release.yml)
from v1.2.11 onward. Earlier tags run the workflow stored in their own commit.
These checks apply to this repository's publisher. They cannot prevent a
separate registry writer from changing tags.

Since v1.2.15 the staging job builds or reuses the platform digests.
A separate read-only job runs the [catalog checks](../catalog/README.md#reproduce-the-checks)
on the AMD64 candidate before promotion. A failure there leaves public tags
unchanged. Check the renderer logs and the offline health result before retrying.
From v1.2.18, look for both storage recreation results and the final Custom
App rollback result. See the [platform regression record](platform-regression.md).

From v1.14.2, a version tag can exist before signing completes. If Cosign
fails, check the tag workflow identity and the two approved platform digests.
Retry the same tag when they match. The publisher signs and verifies the index
before advancing either alias. Never advance an alias manually to repair a
failed signature. [Verify the release](container-maintenance.md#verify-a-release)
and both CycloneDX downloads after recovery.

## Inspect before retrying

1. Open the failed run. Record the tag, commit SHA, failed step and any
   published digests. Check that the tag still points to the intended commit.

2. Run the following read-only checks from a checkout with the release tags
   and Python 3.11 or later. Replace the example tag as needed.

   ```bash
   tag=v1.2.11
   repo=alexalexandrow/odobot
   sha=$(git rev-parse "$tag^{commit}")
   python3 -m scripts.registry "$repo" "$tag" "$sha"
   gh release view "$tag" -R "$repo" --json isDraft,author,assets
   ```

3. Compare the output to the run. The registry command reads the public GHCR
   package. It returns an AMD64 and ARM64 digest pair for a matching image,
   or `{}` when the registry confirms the manifest is absent. Resolve lookup
   errors before proceeding. Check the Releases page for drafts if the
   GitHub command fails.

## Choose the recovery path

| Observed state | Action |
| --- | --- |
| Version tag absent and no GitHub release | Retry the same Git tag. A new build may produce different digests before the first index is published. |
| Version tag matches and release is missing | Retry to rescan both original digests, run the NAS probes and export the same images. |
| Only one moving alias advanced | Retry to finish promotion. Each alias is compared independently using numeric version order. |
| Draft owned by `github-actions[bot]` | Retry to replace generated assets and verify downloads before publication. |
| Unexpected draft owner, conflicting revision, incomplete index or digest mismatch | Stop and investigate. Keep the existing tags and draft intact. Publish corrections under a new patch version. |
| GitHub release already public | Publication is skipped. Verify the downloaded files manually if the final check was interrupted. |

## Run and verify

Select **Run workflow** on the original release tag, or use the following
command with the variables above. Run one release at a time.

```bash
gh workflow run release.yml -R "$repo" --ref "$tag"
```

After the run succeeds, check the published assets in a fresh directory.

```bash
dest=$(mktemp -d)
gh release download "$tag" -R "$repo" --dir "$dest"
(cd "$dest" && sha256sum --strict -c SHA256SUMS)
python3 -m scripts.registry "$repo" "$tag" "$sha"
```

Compare the two platform digests with the original published pair. The archive
checksums cover the downloaded files. The registry digests identify the image
manifests. A newer release may already own `latest`, the major tag or GitHub
Latest. Leave those pointers in place.

## Historical references

The December 2026 branch review found that Dependabot PR #4 was merged
with no unique commits left on its branch. Preserve
`security/docker-hardening` while the [upstream review](https://github.com/19eddie/lubelogger-telegram-bot/pull/15)
is open. Always check the PR state and exact branch tip before pruning.
The upstream repository and PR are historical references. Building the
current application requires neither checkout.

Keep the old GHCR package under alexalexandrow available. The TrueNAS
rollback test pulls 1.1.14 and the catalog migration test pulls 1.2.16,
both by AMD64 digest. Renaming those paths without copying and checking
the images would break releases. Deploy current images from the
[installation guide](../README.md#updating-the-bot).

Local Kiro post-save and task hooks were retired in 1.11.6. Use the
[testing guide](testing.md) for editor-independent checks.
