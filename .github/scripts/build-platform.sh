#!/usr/bin/env bash
# Resolve the exact platform manifest once, even if the Python tag moves mid-build.
set -euo pipefail
arch=$1
shift
[[ $arch == amd64 || $arch == arm64 ]]
base=$(awk '$1 == "FROM" && $4 == "builder" {print $2}' Dockerfile)
[[ $base == docker.io/library/python:* ]]
digest=$(docker buildx imagetools inspect "$base" --raw |
  jq -er --arg arch "$arch" '
    [.manifests[] | select(.platform.os == "linux" and .platform.architecture == $arch)]
    | select(length == 1) | .[0].digest')
[[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
echo "Building linux/$arch with $base@$digest"
awk -v ref="${base%@*}@$digest" '$1 == "FROM" && $4 == "builder" {$2 = ref} {print}' Dockerfile |
  docker buildx build --file - --pull --no-cache --platform "linux/$arch" --provenance=false \
    --label "org.opencontainers.image.base.name=$base" \
    --label "org.opencontainers.image.base.digest=$digest" "$@" .
