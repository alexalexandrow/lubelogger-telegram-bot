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
for file in "$work"/outputs/*.json; do
  docker compose -p catalog-test -f "$file" config --quiet
  echo "Validated ${file##*/}"
done

# Only the tag workflow starts a candidate, using disposable host storage.
if [[ -n ${CANDIDATE_DIGEST:-} ]]; then
  [[ $CANDIDATE_DIGEST =~ ^sha256:[a-f0-9]{64}$ ]]
  image="ghcr.io/$GITHUB_REPOSITORY@$CANDIDATE_DIGEST"
  docker pull --platform linux/amd64 "$image"
  docker image inspect "$image" | jq -e --arg sha "$GITHUB_SHA" \
    '.[0].Config.Labels["org.opencontainers.image.revision"] == $sha'
  sudo install -d -o 10001 -g 10001 -m 0700 "$work/data"
  jq --arg image "$image" --arg path "$work/data" '
    .services["lubelogger-telegram-bot"] |= (.image = $image | .volumes[0].source = $path)
  ' "$work/outputs/host-ci.json" > "$work/candidate.json"
  compose=(docker compose --env-file /dev/null -p "catalog-$GITHUB_RUN_ID" -f "$work/candidate.json")
  trap '"${compose[@]}" down || true; sudo rm -rf -- "$work"' EXIT
  "${compose[@]}" up --pull never --wait --wait-timeout 90
  "${compose[@]}" exec -T lubelogger-telegram-bot python -m bot.selfcheck --health
  status=0
  "${compose[@]}" exec -T lubelogger-telegram-bot python -m bot.health || status=$?
  [[ $status == 1 ]]
  echo "Candidate passed offline diagnostics without reporting production polling"
fi
