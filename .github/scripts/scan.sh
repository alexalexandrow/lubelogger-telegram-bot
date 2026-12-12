#!/usr/bin/env bash
set -euo pipefail
trivy="$RUNNER_TEMP/trivy"
target=$1
shift
report="$RUNNER_TEMP/trivy-$target.json"
"$trivy" "$@" --no-progress --format json --output "$report"

# Keep raw JSON on the ephemeral runner. Only publish counts and masked tables.
{
  echo "### Trivy · $target"
  echo '| Critical | High | Medium | Low | Unknown |'
  echo '| ---: | ---: | ---: | ---: | ---: |'
  jq -r '[.Results[] | (.Vulnerabilities[]?, .Misconfigurations[]?, .Secrets[]?) | .Severity] as $hits
    | ["CRITICAL","HIGH","MEDIUM","LOW","UNKNOWN"]
    | map(. as $s | [$hits[] | select(. == $s)] | length | tostring)
    | "| " + join(" | ") + " |"' "$report"
} >> "$GITHUB_STEP_SUMMARY"
"$trivy" convert --format table "$report"
"$trivy" convert --severity HIGH,CRITICAL --exit-code 1 --output /dev/null "$report"
