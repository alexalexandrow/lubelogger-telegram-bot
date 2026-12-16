# Troubleshooting

For common setup and usage questions, start with the [FAQ](faq.md).

Start with a private chat. Send `/status` and `/queue` separately. They show
your own counts across vehicles. Avoid entering the same record again while
its delivery is uncertain.

## The bot does not reply

| Symptom | What to check |
| --- | --- |
| No reply in private | Confirm the container is running, the token is current and your numeric user ID appears in `ALLOWED_USER_IDS`. |
| Private chat works but groups do not | Try `/status@your_bot` with the actual username. Check `GROUP_MODE` and any negative IDs in `ALLOWED_CHAT_IDS`. |
| Group status works but data entry does not | Include the arguments in one message. Guided entry works in private chats. |
| Polling conflict after a move | Stop the old instance using the same token. Check both the old host and the new one. |
| Docker reports unhealthy | Check outbound Telegram access and the writable `/tmp` mount. The health check expects a successful poll within 90 seconds. |

## The bot replies but entries are missing

- **Server offline.** Check the URL from the container's network, DNS, port
  and certificate trust. A healthy Docker status alone does not confirm
  LubeLogger connectivity.
- **Reads work but writes fail.** Check the selected vehicle and the account's
  write permissions. A complete Basic Auth pair takes precedence over the API key.
- **Pending.** The default retry interval is five minutes. A network outage
  pauses delivery. Check the original vehicle's history even if you have since
  selected another vehicle.
- **Failed.** Automatic retries have stopped. Check the private notification,
  correct the underlying problem and compare the record with LubeLogger
  before entering it manually. `/queue` reports counts and does not replay rows.
- **Preferences disappeared after an upgrade.** Stop the bot. Check the
  original Compose project name, the host path or named volume mounted at
  `/data` and the value of `DB_PATH`. Keep both copies until you identify the
  original database.

## Collect diagnostics

For a bot-only Docker installation, run these commands from its project directory.

```bash
docker compose ps
docker compose logs --tail 100 odobot
```

For the full stack, add `-f docker-compose.full.yml` after `docker compose`.
For a NAS, inspect the app logs in TrueNAS. See the
[storage checks](installation/truenas-scale.md#troubleshooting) and
[HexOS upgrade guide](installation/hexos.md#upgrade-an-existing-bot).

Before [opening an issue](https://github.com/alexalexandrow/odobot/issues/new/choose),
remove tokens, API keys, private addresses, IDs and vehicle data. Include
the image tag, installation method and what changed. Follow the
[security policy](../SECURITY.md) for credential exposure or a suspected vulnerability.
