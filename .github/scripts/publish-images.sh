#!/usr/bin/env bash
# Resolve both platforms before deciding whether a new build is safe.
set -euo pipefail
resolve() {
  python3 -m scripts.registry "$GITHUB_REPOSITORY" "$GITHUB_REF_NAME" "$GITHUB_SHA"
}
existing=$(resolve)
refs=()
for arch in amd64 arm64; do
  if [[ $existing == '{}' ]]; then
    docker buildx build --platform "linux/$arch" --provenance=false \
      --label "org.opencontainers.image.revision=$GITHUB_SHA" \
      --label "org.opencontainers.image.version=$GITHUB_REF_NAME" \
      --output "type=image,name=$IMAGE,push-by-digest=true,name-canonical=true,push=true" \
      --metadata-file "$RUNNER_TEMP/$arch.json" .
    digest=$(jq -er '."containerimage.digest"' "$RUNNER_TEMP/$arch.json")
  else
    digest=$(jq -er --arg arch "$arch" '.[$arch]' <<< "$existing")
    echo "Reusing $arch $digest"
  fi
  [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
  ref="$IMAGE@$digest"
  bash .github/scripts/scan.sh "$arch" image --image-src remote --platform "linux/$arch" \
    --scanners vuln,secret "$ref"
  echo "$arch=$digest" >> "$GITHUB_OUTPUT"
  if [[ $arch == amd64 ]]; then
    bash .github/scripts/test-truenas.sh "$ref"
  fi
  refs+=("$ref")
done

if [[ $existing == '{}' ]]; then
  current=$(resolve)
  [[ $current == '{}' ]] || { echo "Tag appeared during build. Retry to verify it."; exit 1; }
  docker buildx imagetools create -t "$IMAGE:$GITHUB_REF_NAME" "${refs[@]}"
fi
published=$(resolve)
jq -e --arg amd "${refs[0]#*@}" --arg arm "${refs[1]#*@}" \
  '. == {amd64: $amd, arm64: $arm}' <<< "$published"
docker buildx imagetools create -t "$IMAGE:$major" -t "$IMAGE:latest" "${refs[@]}"
