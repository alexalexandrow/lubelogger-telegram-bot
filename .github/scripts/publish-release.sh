#!/usr/bin/env bash
set -euo pipefail
tag=$GITHUB_REF_NAME
out="$RUNNER_TEMP/assets"
notes="$RUNNER_TEMP/notes.md"
python3 scripts/release_notes.py "$tag" > "$notes"

# Resume only a draft created by this automation.
state=$(gh api --paginate "repos/$GITHUB_REPOSITORY/releases?per_page=100" |
  jq -sc --arg tag "$tag" '[.[][] | select(.tag_name == $tag)]')
if [[ $state == '[]' ]]; then
  gh release create "$tag" --draft --verify-tag \
    --title "LubeLogger Telegram Bot $tag" --notes-file "$notes"
else
  jq -e 'length == 1 and .[0].draft and .[0].author.login == "github-actions[bot]"' <<< "$state"
fi
gh release upload "$tag" "$out"/* --clobber
verify_assets() {
  local dest=$1
  gh release download "$tag" --dir "$dest"
  cmp "$out/SHA256SUMS" "$dest/SHA256SUMS"
  (cd "$dest" && sha256sum --strict -c SHA256SUMS)
}
verify_assets "$RUNNER_TEMP/draft"
previous=$(gh api "repos/$GITHUB_REPOSITORY/releases/latest" --jq .tag_name)
latest=$(python3 -m scripts.promote latest "$previous")
gh release edit "$tag" --latest="$latest" --draft=false --notes-file "$notes"
verify_assets "$RUNNER_TEMP/published"
