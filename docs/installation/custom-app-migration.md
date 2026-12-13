# Migrate a TrueNAS Custom App to the catalog package

Use this procedure on a disposable NAS with the [catalog draft](../../catalog/README.md)
or after the package becomes available. Current users can keep the
[Custom App](truenas-scale.md). This procedure assumes a dedicated dataset
with the standard `/data/bot.db` location and the same LubeLogger server.

## Preserve the original installation

1. Record the current image tag, numeric UID/GID, host path and private YAML.
   Record the selected vehicle, language and counts from `/queue`. Check
   LubeLogger for any uncertain deliveries. Keep tokens out of screenshots.
2. Disable automatic startup and stop the old app. Confirm that no other
   instance is polling with this token. Keep the original app and dataset.
3. Snapshot the complete stopped dataset. Keep an independent backup and
   clone the snapshot to a new dedicated dataset. Include any SQLite journal,
   WAL and shared memory files. Preserve the existing owner and ACLs.
4. Verify read/write access to the clone for the selected UID/GID, including
   file creation and directory traversal. Do not change the owner of the
   original dataset. The catalog permissions helper skips host paths.

## Compare the stopped datasets

From a Docker host with both directories available, replace the example
paths with the original and the clone. The comparison image needs no secrets.
Use the unmodified TrueNAS YAML from the target release (v1.2.17 or newer)
to select the matching comparison image.

```bash
image=$(awk '$1 == "image:" {print $2}' docker-compose.truenas.yml)
docker pull "$image"
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --user 10001:10001 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m \
  --mount type=bind,src=/mnt/tank/apps/bot,dst=/old,readonly \
  --mount type=bind,src=/mnt/tank/apps/bot-clone,dst=/new,readonly \
  "$image" python -m bot.migration /old /new
```

Match the numeric identity to your dataset. Allow enough scratch space for
one complete database and its journals. The command checks SQLite integrity
and schema on temporary copies. It reports preference and queue counts and
a SHA256 fingerprint covering user configuration, queue, preferences, drafts
and subscriptions. Compare both copies with the same bot version because
v1.10.13 extended the fingerprint. Treat the output as private. It never
prints messages, credentials, IDs or payloads. Exit 0 means matching data,
1 means different data and 2 means validation could not finish. Stop on any
nonzero result. Compare before starting the new app because normal delivery
and retention can change the queue.

## Map the settings

Choose a unique installation name and **Host Path** pointing to the clone.
The default ixVolume starts empty. If your original database uses another
path, prepare a separate copy with the standard filenames before proceeding.

| Custom App | Catalog field |
| --- | --- |
| `user` | User ID and Group ID. Preserve both, commonly 10001 and 10001. |
| `TELEGRAM_BOT_TOKEN` | Telegram Bot Token |
| `ALLOWED_USER_IDS` | Allowed Telegram User IDs |
| `GROUP_MODE`, `ALLOWED_CHAT_IDS` | Telegram Group Access and Allowed Telegram Group IDs |
| `LUBELOGGER_URL` | LubeLogger Base URL |
| `LUBELOGGER_API_KEY` | Editor API key mode and LubeLogger API Key |
| `LUBELOGGER_USERNAME`, `LUBELOGGER_PASSWORD` | Basic mode with both fields. Choose it if both auth methods were previously configured. |
| No server credentials | Explicitly select no authentication only for a server configured that way. |
| `TZ` | Timezone. Preserve the old zone, including Europe/Riga if used. |
| Units, retry, timeout and retention settings | Copy explicit values under Additional Environment Variables. |

Review the [configuration defaults](../configuration.md). A blank group list
allows authorized users in any group unless group access is disabled.

## Verify and roll back

Start only the new instance. Check `/status`, `/queue`, language and the active
vehicle with `/last odo`. Restart once and repeat. Reconcile delivered records
with the server. Keep the original snapshot until the migration is accepted.

If verification fails, stop the new app and snapshot the clone. Before
restarting the old app, reconcile any records sent since the snapshot and
preserve new pending entries. An older queue can replay a delivery. If no
writes occurred, restart the original app with its original dataset and
image. Otherwise recover on a separate copy and resolve differences first.
Never run two pollers or merge live SQLite files.
