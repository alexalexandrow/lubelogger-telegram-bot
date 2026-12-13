#!/usr/bin/env bash
# Export the exact single-platform manifests approved by the scan job.
set -euo pipefail
out="$RUNNER_TEMP/assets"
mkdir -p "$out"
cp docker-compose.yml docker-compose.truenas.yml "$out/"
git archive --format=tar --prefix="odobot-$GITHUB_REF_NAME/" "$GITHUB_SHA" | gzip -n > "$out/odobot-$GITHUB_REF_NAME-source.tar.gz"
image="ghcr.io/$GITHUB_REPOSITORY"
tag="$image:$GITHUB_REF_NAME"

for arch in amd64 arm64; do
  digest=$AMD64_DIGEST
  if [[ $arch == arm64 ]]; then digest=$ARM64_DIGEST; fi
  [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
  ref="$image@$digest"
  file="$out/odobot-$GITHUB_REF_NAME-linux-$arch.tar.gz"
  docker pull --platform "linux/$arch" "$ref"
  docker tag "$ref" "$tag"
  id=$(docker image inspect --format '{{.Id}}' "$tag")
  docker save "$tag" | gzip -n > "$file"
  docker image rm "$tag"
  docker load -i "$file"
  docker image inspect "$tag" | jq -e --arg arch "$arch" --arg id "$id" --arg sha "$GITHUB_SHA" '
    .[0] | .Id == $id and .Architecture == $arch and .Os == "linux"
    and .Config.Labels["org.opencontainers.image.revision"] == $sha
    and .Config.Labels["org.opencontainers.image.licenses"] == "AGPL-3.0-only"'
  docker image rm "$tag"
done
cd "$out"
sha256sum *.tar.gz *.yml > SHA256SUMS
