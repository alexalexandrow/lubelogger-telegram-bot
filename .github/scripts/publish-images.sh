#!/usr/bin/env bash
# Promote only the digests that passed both scanning and the catalog gate.
set -euo pipefail
resolve() {
  python3 -m scripts.registry "$GITHUB_REPOSITORY" "$GITHUB_REF_NAME" "$GITHUB_SHA"
}
for digest in "$AMD64_DIGEST" "$ARM64_DIGEST"; do
  [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
done
existing=$(resolve)
if [[ $existing == '{}' ]]; then
  [[ $NEW_INDEX == true ]] || { echo "Published index disappeared. Refusing to replace it."; exit 1; }
  docker buildx imagetools create -t "$IMAGE:$GITHUB_REF_NAME" \
    "$IMAGE@$AMD64_DIGEST" "$IMAGE@$ARM64_DIGEST"
fi
python3 -m scripts.promote images "$AMD64_DIGEST" "$ARM64_DIGEST"
