#!/usr/bin/env bash
# Always rebuild, since the APK index can change without a new Python manifest.
set -euo pipefail
candidate="odobot-refresh:$ARCH"
bash .github/scripts/build-platform.sh "$ARCH" --load --tag "$candidate"
status=0
bash .github/scripts/scan.sh "refresh-$ARCH" image --image-src docker \
  --scanners vuln,secret "$candidate" || status=$?
old="$RUNNER_TEMP/trivy-$ARCH.json"
new="$RUNNER_TEMP/trivy-refresh-$ARCH.json"
if [[ -s $old && -s $new ]]; then
  jq -er -s '
    def base: .Metadata.ImageConfig.config.Labels["org.opencontainers.image.base.digest"];
    def packages: [.Results[] | select(.Type == "alpine") | .Packages[]
                   | {key: .Name, value: .Version}] | from_entries;
    (.[0] | packages) as $old | (.[1] | packages) as $new |
    if ($old | length) == 0 or ($new | length) == 0 or (.[1] | base) == null
    then error("Missing base or Alpine inventory") else
    "Python base: \(.[0] | base // "unrecorded") → \(.[1] | base)",
    "Alpine package changes:",
    ((($old + $new) | keys[]) as $p | select($old[$p] != $new[$p]) |
      "- \($p): \($old[$p] // "absent") → \($new[$p] // "absent")") end
  ' "$old" "$new" | tee -a "$GITHUB_STEP_SUMMARY"
fi
bash .github/scripts/test-runtime.sh "$ARCH" "$candidate"
exit "$status"
