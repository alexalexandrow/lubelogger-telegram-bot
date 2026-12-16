# TrueNAS acceptance run

Use this worksheet for each submission candidate on a disposable NAS.
Copy it into the test record and mark each check **pass**, **fail** or
**pending**. A rendered template alone cannot establish a live installation.
Keep the [previous lab record](platform-regression.md) as historical evidence.

## Identify the candidate

| Field | Record for each run |
| --- | --- |
| Build | Date, Git tag, commit, image index digest and platform digest |
| Catalog | Package version, apps revision, library hash, validation run URL |
| Environment | SCALE release, CPU architecture, storage mode, UID, GID and ACL type |
| Dependencies | Disposable LubeLogger version, authentication mode and time zone |
| Evidence | Redacted screenshots, timestamps, observed counts and deviations |

Use a separate Telegram test bot and synthetic vehicle. Keep tokens, IDs,
real server URLs and raw logs out of public evidence. Check the image digest
and release checksums using the [release checklist](release-readiness.md).
Stop immediately if the target is a production dataset or another instance
is polling with the same token.

## Fresh install and persistence

1. Open the test catalog in the SCALE GUI. Check the icon, description,
   defaults and private input fields. Install with a fresh ixVolume.
   Expect the permissions helper to finish and the bot to run as the
   selected non-root identity. Check the mount at `/data`.
2. In private, send `/start`, `/status` and `/vehicle`. Select the test
   vehicle. Change the language and a display setting. Confirm a synthetic
   `/odo` entry with a higher reading and verify exactly one server record.
   From a second test account outside the allowlist, confirm the bot ignores
   a private command and produces no additional server writes.
3. Interrupt access to the disposable LubeLogger instance only. Confirm a
   second entry. Expect one pending row in `/queue`. Redeploy and verify
   the selection, language and count. Restore access and allow a retry.
   Expect one matching write and an empty pending queue.
4. Stop the instance. Repeat on a new Host Path with NFSv4 ACLs. Verify
   traversal, file creation and writes after redeployment. Inspect inherited
   permissions on newly created files. Record any manual ACL steps. Avoid
   recursive changes on shared datasets.

## Migration and rollback

1. Follow the [migration guide](installation/custom-app-migration.md) on a
   synthetic Custom App installation. Record a stopped snapshot, clone it
   and require a matching fingerprint before starting the candidate.
2. Select the clone as Host Path and preserve the original numeric identity.
   Verify the stored choices, active vehicle and queue after recreation.
   Keep the original stopped. Avoid new submissions during this stage.
3. Stop the candidate and reconcile any writes that occurred during retries.
   If counts differ, preserve both copies and investigate before reconnecting.
   With no outstanding differences, start the original image on its original
   mount. Confirm the same settings, queue and server history.
4. Mark the run failed on data loss, duplicate writes, leaked secrets,
   permissions errors or failed rollback. Attach redacted evidence and repeat
   affected checks with the fixed build.

## Publication boundary

Record the result of each storage mode and rollback separately. Repeat
discovery and fresh installation from the public catalog only after publication.
Record [HexOS](installation/hexos.md) with its own version and outcome.
Leave untested platforms pending.
