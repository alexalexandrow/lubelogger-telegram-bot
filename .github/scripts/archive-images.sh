#!/usr/bin/env bash
# Export the exact single-platform manifests approved by the scan job.
set -euo pipefail
out="$RUNNER_TEMP/assets"
mkdir -p "$out"
cp docker-compose.yml docker-compose.truenas.yml "$out/"
source_archive="$out/odobot-$GITHUB_REF_NAME-source.tar.gz"
git archive --format=tar --prefix="odobot-$GITHUB_REF_NAME/" "$GITHUB_SHA" | gzip -n > "$source_archive"
work=$(mktemp -d)
container=
cleanup() {
  if [[ -n "$container" ]]; then docker rm -f "$container" || true; fi
  rm -rf -- "$work"
}
trap cleanup EXIT
tar -xzf "$source_archive" -C "$work"
src="$work/odobot-$GITHUB_REF_NAME"
for path in Dockerfile .dockerignore .github/scripts/stage-images.sh; do
  cmp "$path" "$src/$path"
done
image="ghcr.io/$GITHUB_REPOSITORY"
tag="$image:$GITHUB_REF_NAME"

for arch in amd64 arm64; do
  digest=$AMD64_DIGEST
  if [[ $arch == arm64 ]]; then digest=$ARM64_DIGEST; fi
  [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
  ref="$image@$digest"
  file="$out/odobot-$GITHUB_REF_NAME-linux-$arch.tar.gz"
  inventory="$out/odobot-$GITHUB_REF_NAME-linux-$arch.cdx.json"
  "$RUNNER_TEMP/trivy" image --format cyclonedx --image-src remote --platform "linux/$arch" \
    --output "$inventory" "$ref"
  jq -e --arg ref "$ref" '
    .bomFormat == "CycloneDX" and .metadata.component.name == $ref and
    any(.components[]; .name == "sqlite-libs") and
    any(.components[]; .name == "python-telegram-bot")' "$inventory"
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
  # Compare the reloaded image to the published source without executing it.
  container=$(docker create --platform "linux/$arch" "$tag")
  mkdir "$work/$arch"
  for path in bot LICENSE LICENSES THIRD_PARTY_NOTICES.md pyproject.toml uv.lock; do
    docker cp "$container:/app/$path" "$work/$arch/"
    diff -qr "$src/$path" "$work/$arch/$path"
  done
  docker rm "$container"
  container=
  docker image rm "$tag"
done
cd "$out"
sha256sum *.tar.gz *.yml *.cdx.json > SHA256SUMS
