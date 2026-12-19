#!/usr/bin/env bash
# Resolve both platforms before deciding whether a new build is safe.
set -euo pipefail
resolve() {
  python3 -m scripts.registry "$GITHUB_REPOSITORY" "$GITHUB_REF_NAME" "$GITHUB_SHA"
}
existing=$(resolve)
if [[ $existing == '{}' ]]; then
  echo "new=true" >> "$GITHUB_OUTPUT"
else
  echo "new=false" >> "$GITHUB_OUTPUT"
fi
for arch in amd64 arm64; do
  if [[ $existing == '{}' ]]; then
    bash .github/scripts/build-platform.sh "$arch" \
      --label "org.opencontainers.image.revision=$GITHUB_SHA" \
      --label "org.opencontainers.image.version=$GITHUB_REF_NAME" \
      --output "type=image,name=$IMAGE,push-by-digest=true,name-canonical=true,push=true" \
      --metadata-file "$RUNNER_TEMP/$arch.json"
    digest=$(jq -er '."containerimage.digest"' "$RUNNER_TEMP/$arch.json")
  else
    digest=$(jq -er --arg arch "$arch" '.[$arch]' <<< "$existing")
    echo "Reusing $arch $digest"
  fi
  [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
  ref="$IMAGE@$digest"
  bash .github/scripts/scan.sh "$arch" image --image-src remote --platform "linux/$arch" \
    --scanners vuln,secret "$ref"
  bash .github/scripts/test-runtime.sh "$arch" "$ref"
  echo "$arch=$digest" >> "$GITHUB_OUTPUT"
  if [[ $arch == amd64 ]]; then
    bash .github/scripts/test-truenas.sh "$ref"
  fi
done
