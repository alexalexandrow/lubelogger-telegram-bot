# Frequently asked questions

## Can I install from Discover Apps?

The Community package is still a [draft](../catalog/README.md).
Use [Custom App on TrueNAS SCALE](installation/truenas-scale.md) or
[the HexOS procedure](installation/hexos.md). Run one poller per token.

## Why is the container healthy while LubeLogger is offline?

The health check tracks Telegram polling. Send `/status` privately to check
LubeLogger. A URL containing `localhost` points back to the bot container.
Check the [server address and authentication](installation/docker.md#connect-to-a-running-server).

## Did my entry arrive?

Check `/queue` and the original vehicle's history. A timeout can occur
after a successful write. Review [pending and failed entries](troubleshooting.md#the-bot-replies-but-entries-are-missing)
before sending the record again. Use [record corrections](record-corrections.md)
if the entry was saved with the wrong values.

## Why does the command list use a different language?

Telegram selects the command list using the client language. Use `/lang`
for replies, buttons and reports. The [language matrix](localization.md)
explains regional formatting and command input.

## Why did my settings disappear after an update?

See the [backup and recovery procedure](backup-restore.md) before changing mounts.

Check the project name, volume, dataset and `DB_PATH` before entering
new records. A fresh mount can look like a reset. Stop the new instance
and preserve both copies. See [Docker upgrades](installation/docker.md).

## Can family members share the bot?

Yes. Add each numeric ID and review [vehicle and group access](configuration.md#family-and-vehicle-access).
Use private chats for sensitive information. If only group commands fail,
check [mentions and allowlists](troubleshooting.md#the-bot-does-not-reply).

## What should I include in a support request?

Follow [diagnostic collection](troubleshooting.md#collect-diagnostics).
For sensitive security reports use the [private reporting process](../SECURITY.md).
