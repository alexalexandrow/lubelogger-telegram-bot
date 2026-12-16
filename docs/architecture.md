# How the bot handles a record

The bot is a single polling process. Run one instance per Telegram token.
It calls Telegram and LubeLogger over outbound connections and stores local
state in SQLite. LubeLogger remains the source of vehicle history.

## From Telegram to LubeLogger

1. [Startup](../bot/main.py) loads [settings](../bot/config.py), initializes
   SQLite and schedules queue retries and cleanup. The process uses the configured
   time zone unless the sender has a personal override for that update.
2. [GroupGuard](../bot/middleware/group_guard.py) runs before command handlers.
   It checks the sender and chat restrictions for messages and callbacks.
   In private chats, users can complete guided entry. In groups, submit a
   complete command addressed to the bot.
3. [Handlers](../bot/handlers/) read the user's selected vehicle and language
   from [ConfigStore](../bot/services/config_store.py). The
   [parser](../bot/services/command_parser.py) and [models](../bot/models/)
   turn command arguments into a validated fuel, service or odometer payload.
   Unit labels affect display only.
4. The [private review](../bot/handlers/review.py) checks mileage and duplicates.
   Confirmation consumes the matching SQLite token before sending. A crash
   between that transaction and delivery requires checking the vehicle and queue.
   [Recovery](../bot/handlers/recovery.py) recreates an unfinished prompt or
   issues a fresh preview without submitting it.
5. [submit_record](../bot/services/queue_service.py) calls the
   [API client](../bot/services/lubelogger_client.py). A confirmed write
   succeeds immediately. A definite rejection returns an error to the user.
   If the outcome is uncertain, the bot checks vehicle history before it
   saves an unconfirmed payload to the local queue.

## Delivery after an outage

The [database](../bot/services/database.py) contains user preferences and a
queue. Each queued payload retains the original user and vehicle IDs even if
the user selects another vehicle later. Queue processing is serialized within
the process. A retry checks history before sending another write.

| Outcome | Local state |
| --- | --- |
| Matching record found or write confirmed | Mark the row sent |
| Server unreachable | Stop the current pass and keep pending rows |
| API or response error during retry | Count the attempt and mark failed at the limit |
| User or vehicle access revoked | Keep pending without contacting the server |
| Invalid stored payload | Mark failed immediately |

History matching cannot distinguish every pair of identical entries. Review
the vehicle history before manually resubmitting a pending or failed record.
Retention removes only old sent rows. Back up the entire mounted directory
with the process stopped so SQLite sidecar files are included.

## Operations and maintenance

- [Docker health](../bot/health.py) tracks successful Telegram polls through
  a temporary file. Use `/status` for connectivity to LubeLogger.
- Keep token, password and API key fields wrapped in `SecretStr`. Avoid
  logging request URLs or settings. Redact overlapping credentials longest
  first before including remote error messages in logs.
- When changing a handler, exercise private and group paths. Check the
  [group guard](../tests/test_group_guard.py), [queue](../tests/test_queue_service.py)
  and [credential handling](../tests/test_security.py) tests. Use synthetic
  credentials and mocked network calls in tests.
- See [development commands](../README.md#contributing) and
  [the release process](../README.md#maintainer-releases).

## SQLite upgrades

Stop the old bot and back up the entire data directory before switching
images. Starting with v1.2.0, startup records the schema revision in SQLite
`PRAGMA user_version`. Revision 1 adopts the existing 1.1 tables without
rewriting their rows. Two independent extension tables, `entry_drafts_v1`
and `preferences_v1`, keep drafts and personal choices separate from legacy
writes. Their creation is idempotent and preserves the revision 1 core layout. No manual SQL or new environment variable is needed.

Startup obtains the SQLite write lock before reading the revision. All pending
steps and revision changes share one transaction. Failure rolls back the
transaction and prevents queue processing. If the revision is newer than the
bot supports or expected tables are missing, check the selected dataset and
image. Do not reset the revision to bypass the check.

### Rollback boundary

The release job runs the [rollback probe](../.github/scripts/rollback_probe.py)
twice on AMD64. One run starts with the pinned v1.1.14 image. The other
starts with the preceding release on the first-parent history, resolved by
commit and digest. Each run uses its own temporary directory and four isolated
containers. They seed a database, upgrade it with the scanned candidate,
change preferences and enqueue a record with the old
image, then reopen it with the candidate. Each step checks SQLite integrity,
schema revision, payloads, delivery states and retry counts.

This verifies the revision 1 layout. It does not downgrade arbitrary future
schemas. The old writer replaces complete rows in `user_config`. Keep future
preferences in a separate table if they must survive a rollback to 1.1.
The probe exercises this design with a test-only table. Before a production
rollback, preserve the current dataset and check pending entries against
LubeLogger before restoring an older snapshot.

## Interface and read-only features

- The [command catalog](../bot/command_catalog.py) supplies Telegram menu
  descriptions and help. [Routing](../bot/main.py) and the
  [conversation exits](../bot/handlers/records.py) must agree when a
  command interrupts a draft. [Screens](../bot/handlers/screens.py) add
  private navigation. Group replies omit that navigation.
- [PersonalApplication](../bot/handlers/personal.py) scopes the user's
  calendar to one update and restores it even after an exception.
  [Preferences](../bot/models/preferences.py) control display overrides.
- [Analytics](../bot/services/analytics.py) reads vehicle records for
  [reports](../bot/handlers/report.py) and [exports](../bot/handlers/export.py).
  [PDF rendering](../bot/services/pdf.py) uses the bundled DejaVu Sans fonts
  and an in-memory buffer. These reads bypass the write queue.
- [Notifications](../bot/services/notifications.py) checks explicit
  subscriptions every 15 minutes. It combines reports and
  [reminder data](../bot/services/reminders.py) for private delivery.
- [Source and license commands](../bot/handlers/help.py) use the version,
  repository and license in [project metadata](../pyproject.toml). The
  [archive step](../.github/scripts/archive-images.sh) packages the tagged
  Git tree and publishes its checksum alongside the two image archives.

## Language selection and formatting

1. After the group guard accepts an update, [load_personal](../bot/handlers/personal.py)
   reads the sender's ID and Telegram language. The [registry](../bot/languages.py)
   normalizes regional codes and falls back to English.
2. [ConfigStore](../bot/services/config_store.py) checks both profile tables.
   Only a new user receives the detected language. A conflicting insert leaves
   the existing row intact. Changing `/lang` writes to `user_config`. Restoring
   a confirmed [settings backup](../bot/models/preferences.py) restores its
   language and preferences together. The sender's ID stays outside the backup.
3. [Message lookup](../bot/i18n.py) uses a cached catalog and falls back to
   the English key when necessary. Telegram selects its own command list
   from the registered descriptions. This can differ from the stored language.
4. [Regional formatting](../bot/regional.py) runs at display time. History,
   previews, reminders and PDF reports use the recipient's language.
   [CSV](../bot/handlers/export.py), queue payloads and server writes keep
   stable machine-readable values. An operator changing display units must
   still enter measurements in the units expected by LubeLogger.

For a new language, follow the [translation checklist](localization.md#contributing-translations).
The [dispatcher tests](../tests/test_dispatch.py) cover two users in the
same chat, restart behavior and delivery after an outage.

## Delivery and health

Before upgrading, stop the bot and back up the entire data directory.
[SQLite migrations](#sqlite-upgrades) run at startup.

A rejected write (including HTTP 200 with `success: false`) produces an error. When a response is lost, the bot checks the vehicle history before retrying. It compares date and odometer, plus service description and cost or fuel volume, cost and available flags. Identical records can be indistinguishable. Check LubeLogger before manually entering a queued record again.

Network outages pause delivery. Repeated API errors or unreadable reconciliation responses count toward `MAX_RETRY_ATTEMPTS`. After the limit, the bot sends a private notification and keeps the failed row for review. `/queue` and `/status` show your own counts. Cleanup runs one minute after startup and daily thereafter, deleting only old `sent` rows in SQLite. It never deletes records from LubeLogger.

Docker checks for a successful Telegram poll within the last 90 seconds, including empty polls. No extra Telegram API calls are made. LubeLogger availability is reported separately by `/status`. The release workflow scans the AMD64 and ARM64 images with Trivy before assigning release tags. High and critical findings block publication.
