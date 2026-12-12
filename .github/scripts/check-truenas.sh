#!/usr/bin/env bash
# Validate the public template without loading real credentials or creating a dataset.
set -euo pipefail
version=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
image="ghcr.io/alexalexandrow/lubelogger-telegram-bot:v$version"
docker compose --env-file /dev/null -f docker-compose.truenas.yml config --format json |
  jq -e --arg image "$image" '
    .services["telegram-bot"] |
    .image == $image and .user == "10001:10001" and .read_only and
    .cap_drop == ["ALL"] and .security_opt == ["no-new-privileges:true"] and
    (.tmpfs[0] | startswith("/tmp:rw,")) and
    .environment.ALLOWED_USER_IDS == "REPLACE_WITH_USER_IDS" and
    .environment.TELEGRAM_BOT_TOKEN == "REPLACE_WITH_BOT_TOKEN" and
    .environment.LUBELOGGER_API_KEY == "REPLACE_WITH_API_KEY" and
    (.volumes | length == 1) and .volumes[0].type == "bind" and
    .volumes[0].source == "/mnt/POOL/apps/lubelogger-telegram-bot" and
    .volumes[0].target == "/data" and .volumes[0].bind.create_host_path == false'
