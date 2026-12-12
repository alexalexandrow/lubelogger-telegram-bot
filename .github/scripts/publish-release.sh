#!/usr/bin/env bash
set -euo pipefail
tag=$GITHUB_REF_NAME
out="$RUNNER_TEMP/assets"
notes="$RUNNER_TEMP/notes.md"
python3 scripts/release_notes.py "$tag" > "$notes"

# Resume only a draft created by this automation.
if gh release view "$tag" --json isDraft,author > "$RUNNER_TEMP/state.json"; then
  jq -e '.isDraft and .author.login == "github-actions[bot]"' "$RUNNER_TEMP/state.json"
else
  gh release create "$tag" --draft --verify-tag \
    --title "LubeLogger Telegram Bot $tag" --notes-file "$notes"
fi
gh release upload "$tag" "$out"/* --clobber
verify_assets() {
  local dest=$1
  gh release download "$tag" --dir "$dest"
  cmp "$out/SHA256SUMS" "$dest/SHA256SUMS"
  (cd "$dest" && sha256sum --strict -c SHA256SUMS)
}
verify_assets "$RUNNER_TEMP/draft"
gh release edit "$tag" --draft=false --notes-file "$notes"
verify_assets "$RUNNER_TEMP/published"
