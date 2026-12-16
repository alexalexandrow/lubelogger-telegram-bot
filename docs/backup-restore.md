# Back up and restore OdoBot

A settings export saves one user's choices. A full backup also protects
the SQLite queue, drafts, subscriptions and vehicle selections. Back up
the LubeLogger server separately. Store the bot configuration and credentials
in a separate protected location.

## Make a stopped copy

1. Record the image tag, project name, mount, owner, permissions and
   `DB_PATH`. Note the pending and failed counts with `/queue`.
2. Stop the bot. On TrueNAS use **Stop**, then take a snapshot of the
   dedicated dataset and replicate it to independent storage. For Docker
   Compose, use the commands below from the original project directory.
3. Copy the complete data directory, including journal and WAL files.
   Keep the source intact. A custom database outside `/data` requires its
   own backup.

```bash
umask 077
backup=$(mktemp -d "$HOME/odobot-backup.XXXXXXXX")
mkdir "$backup/source"
docker compose stop odobot
docker compose ps -a odobot
```

Confirm the container is stopped before continuing. These examples use
the bot-only Compose file and the default `/data/bot.db`.

```bash
docker compose cp odobot:/data/. "$backup/source/"
test -s "$backup/source/bot.db" && (
  cd "$backup" &&
  tar -C source -czf data.tar.gz . &&
  sha256sum data.tar.gz > SHA256SUMS
)
```

Stop on any error. Protect the directory and move the archive and checksum
to independent encrypted storage. The checksum detects accidental damage.

## Rehearse a restore

Use a fresh destination. For a NAS snapshot use a clone and follow the
[offline comparison procedure](installation/custom-app-migration.md).
For the Compose backup, run the following in the same shell.

```bash
(
  cd "$backup" &&
  sha256sum -c SHA256SUMS &&
  mkdir restored &&
  tar -C restored -xzf data.tar.gz
)
```

From a trusted matching source checkout with uv, compare the two stopped
directories. Use the same OdoBot version for both. The command operates
on temporary copies and needs scratch space for SQLite.

```bash
uv run --locked python -m bot.migration "$backup/source" "$backup/restored"
```

Exit 0 means matching fingerprints, 1 means different data and 2 means
the check could not complete. On failure keep both copies stopped. If only
the archive survives, pass the restored directory alone for an integrity
check. That cannot prove it matches the lost source.

## Return to service

For a rehearsal, restart only the original with `docker compose start odobot`.
For recovery, preserve the current mount and point the stopped service at
the verified copy. In the bot-only Compose file replace the service mount
`odobot_data:/data` with an absolute path such as `/srv/odobot-restored:/data`.
Match the recorded UID, GID and ACLs before launching. Use the saved image
and settings. On TrueNAS select the verified Host Path.

Check pending writes against the server before reconnecting an older backup.
A restored queue may contain entries already delivered since the snapshot.
Start just one instance with `docker compose up -d odobot` or the NAS
equivalent. Verify `/status`, `/vehicle`, `/settings` and `/queue`.
If anything differs, stop it and restore the original mount and image.
Keep both datasets until the reconciliation is complete.
