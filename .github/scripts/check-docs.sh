#!/usr/bin/env bash
set -euo pipefail
mapfile -d '' -t docs < <(git ls-files -z '*.md')
test "${#docs[@]}" -gt 0
for page in "${docs[@]}"; do
  if [[ $page == docs/*.md && $page != docs/README.md ]]; then
    grep -Fq "(${page#docs/})" docs/README.md || { echo "Missing from docs/README.md: $page" >&2; exit 1; }
  fi
done
tools=$(mktemp -d)
trap 'rm -rf "$tools"' EXIT
cd "$tools"
curl -fsSL --retry 3 https://github.com/lycheeverse/lychee/releases/download/lychee-v0.24.2/lychee-x86_64-unknown-linux-musl.tar.gz -o lychee.tar.gz
echo '73657a111819a30c47c08352896796f23d64e4eb2b3ed39b6d32149241566fc5  lychee.tar.gz' | sha256sum -c -
tar -xzf lychee.tar.gz --strip-components=1 lychee-x86_64-unknown-linux-musl/lychee
cd - >/dev/null
if [[ ${1:-} == --external ]]; then
  "$tools/lychee" --no-progress --exclude-all-private --host-concurrency 2 --timeout 20 "${docs[@]}"
else
  # The README uses an HTML header and wide reference tables.
  uvx rumdl@0.4.2 check --disable MD013,MD033,MD041 "${docs[@]}"
  "$tools/lychee" --no-progress --offline --include-fragments "${docs[@]}"
fi
