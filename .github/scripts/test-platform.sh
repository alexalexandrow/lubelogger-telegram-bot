#!/usr/bin/env bash
# Exercise only disposable fixtures on an isolated Linux Docker host.
set -euo pipefail
outputs=$1
image=$2
previous=$3
work=$(mktemp -d)
service=lubelogger-telegram-bot
project="migration-${work##*.}"
compose=(docker compose --env-file /dev/null -p "${project,,}" -f "$work/app.json")
cleanup() {
  if [[ -f $work/app.json ]]; then "${compose[@]}" down || true; fi
  sudo rm -rf -- "$work"
}
trap cleanup EXIT
isolated=(--rm --read-only --network none --cap-drop ALL --security-opt no-new-privileges
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m)

old_app() {
  docker run -i "${isolated[@]}" --mount "type=bind,src=$work/original,dst=/data" \
    "$previous" python - "$1" --app-db < .github/scripts/rollback_probe.py
}

compare() {
  docker run "${isolated[@]}" --mount "type=bind,src=$work/original,dst=/old,readonly" \
    --mount "type=bind,src=$work/host,dst=/new,readonly" \
    "$image" python -m bot.migration /old /new
}

check_health() {
  local status=0
  "${compose[@]}" exec -T "$service" python -m bot.selfcheck --health
  "${compose[@]}" exec -T "$service" python -m bot.health || status=$?
  [[ $status == 1 ]]
}

sudo install -d -o 10001 -g 10001 -m 0700 "$work/original"
old_app previous
sudo cp -a "$work/original" "$work/host"
compare

for mode in host api; do
  # The api fixture renders managed storage with a short-lived permissions helper.
  if [[ $mode == api ]]; then mkdir "$work/api"; fi
  jq -e --arg image "$image" --arg path "$work/$mode" --arg service "$service" '
    select(.services[$service].network_mode == "none" and
           .services[$service].command == ["python","-m","bot.selfcheck"]) |
    .services[$service].image = $image |
    .services[].volumes[].source = $path
  ' "$outputs/$mode-ci.json" > "$work/app.json"
  "${compose[@]}" up --pull never --wait --wait-timeout 90
  check_health
  if [[ $mode == api ]]; then
    "${compose[@]}" exec -T "$service" python - previous --app-db < .github/scripts/rollback_probe.py
  fi
  before=$("${compose[@]}" ps -q "$service")
  "${compose[@]}" down
  "${compose[@]}" up --pull never --wait --wait-timeout 90
  [[ -n $before && $before != "$("${compose[@]}" ps -q "$service")" ]]
  check_health
  "${compose[@]}" exec -T "$service" python - verify --app-db < .github/scripts/rollback_probe.py
  "${compose[@]}" down
  rm -f "$work/app.json"
  echo "Catalog $mode recreation preserved queue, retries and preferences"
done

compare
old_app verify
compare
echo "Custom App rollback passed"
