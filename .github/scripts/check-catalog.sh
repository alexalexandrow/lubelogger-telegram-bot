#!/usr/bin/env bash
# Run only the catalog renderer inside the offline validation container.
set -euo pipefail
engine=${ENGINE:-docker}
validator=ghcr.io/truenas/apps_validation@sha256:7e572762185554700b1357250ff2dca995695ac556cc9a82ffbedeb976223c26
revision=$(cat catalog/upstream-revision)
if [[ ${1:-} == --upstream ]]; then
  revision=$(git ls-remote https://github.com/truenas/apps.git HEAD | cut -f1)
fi
[[ $revision =~ ^[0-9a-f]{40}$ ]]
echo "TrueNAS catalog revision $revision"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
curl -fsSL --retry 3 "https://codeload.github.com/truenas/apps/tar.gz/$revision" |
  tar -xz -C "$work" --strip-components=1 "apps-$revision/library" "apps-$revision/.github/scripts"
cp -r catalog/ix-dev catalog/fixtures .github/scripts/catalog_probe.py "$work/"
mkdir "$work/outputs"
user=(--user "$(id -u):$(id -g)")
if [[ $engine == podman ]]; then user+=(--userns=keep-id); fi
"$engine" run --rm "${user[@]}" --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,nosuid,nodev \
  -e PYTHONDONTWRITEBYTECODE=1 -e FAKE_ENV=1 -e PYTHONPATH=/work/.github/scripts \
  -v "$work:/work" -w /work --entrypoint python3 "$validator" catalog_probe.py
files=("$work"/outputs/*.json)
[[ ${#files[@]} == 8 ]]
for file in "$work"/outputs/{api,basic,host,anonymous}-{production,ci}.json; do
  test -s "$file"
  docker compose -p catalog-test -f "$file" config --quiet
  echo "Validated ${file##*/}"
done

# Only the tag workflow starts a candidate, using disposable storage.
if [[ -n ${CANDIDATE_DIGEST:-} ]]; then
  [[ $CANDIDATE_DIGEST =~ ^sha256:[a-f0-9]{64}$ ]]
  image="ghcr.io/$GITHUB_REPOSITORY@$CANDIDATE_DIGEST"
  docker pull --platform linux/amd64 "$image"
  docker image inspect "$image" | jq -e --arg sha "$GITHUB_SHA" \
    '.[0].Config.Labels["org.opencontainers.image.revision"] == $sha'
  # v1.2.16 predates the migration command and represents the old Custom App.
  previous=ghcr.io/alexalexandrow/lubelogger-telegram-bot@sha256:d83d8c93343cf58ecf8ae0ad9a0fa9c4b4256a1529819318754734dd6e8fd281
  docker pull --platform linux/amd64 "$previous"
  docker pull --platform linux/amd64 "$(jq -er '.services.permissions.image' "$work/outputs/api-ci.json")"
  bash .github/scripts/test-platform.sh "$work/outputs" "$image" "$previous"
fi

# Only publish validated metadata and counts. Keep rendered environments private.
library=$(jq -er '.library' "$work/evidence.json")
rejected=$(jq -er '.rejected' "$work/evidence.json")
[[ $library =~ ^[0-9]+[.][0-9]+[.][0-9]+$ ]]
[[ $rejected =~ ^[0-9]+$ && $rejected -ge 21 ]]
{
  echo "### TrueNAS catalog validation"
  echo "- Catalog revision \`$revision\`"
  echo "- Library \`$library\`"
  echo "- Validated ${#files[@]} Compose files and rejected $rejected invalid configurations"
  if [[ -n ${CANDIDATE_DIGEST:-} ]]; then
    echo "- Offline AMD64 recreation and rollback passed with \`$CANDIDATE_DIGEST\`"
  fi
} | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
