#!/usr/bin/env bash
# Run only on an ephemeral release runner with the scanned AMD64 manifest.
set -euo pipefail
bash .github/scripts/check-truenas.sh
work=$(mktemp -d)
compose=(docker compose --env-file /dev/null -p "nas-$GITHUB_RUN_ID" -f "$work/compose.yml")
trap '"${compose[@]}" down; sudo rm -rf -- "$work"' EXIT
sed -e 's/REPLACE_WITH_USER_IDS/123456789/' \
    -e 's/REPLACE_WITH_BOT_TOKEN/test-token/' \
    -e 's/REPLACE_WITH_API_KEY/test-key/' \
    -e "s|/mnt/POOL/apps/lubelogger-telegram-bot|$work/data|" \
    docker-compose.truenas.yml > "$work/compose.yml"
sudo install -d -o 10001 -g 10001 -m 0700 "$work/data"
image=$("${compose[@]}" config --images)
docker pull --platform linux/amd64 "$1"
docker tag "$1" "$image"
docker image inspect "$image" | jq -e '.[0].Config.Healthcheck.Test == ["CMD","python","-m","bot.health"]'
for mode in write read; do
  "${compose[@]}" run --rm --no-deps --pull never -T telegram-bot python - "$mode" < .github/scripts/nas_probe.py
done
