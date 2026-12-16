<p align="center">
  <img src="assets/icon.png" width="144" height="144" alt="OdoBot icon">
</p>

<h1 align="center">OdoBot</h1>

<p align="center"><strong>Your garage. Your data. Your Telegram.</strong></p>

<p align="center">
  <a href="https://github.com/alexalexandrow/odobot/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/alexalexandrow/odobot?color=087f80"></a>
  <a href="https://github.com/alexalexandrow/odobot/actions/workflows/release.yml"><img alt="Release checks and Docker build" src="https://github.com/alexalexandrow/odobot/actions/workflows/release.yml/badge.svg"></a>
  <a href="docker-compose.yml"><img alt="Docker AMD64 and ARM64" src="https://img.shields.io/badge/Docker-amd64%20%2F%20arm64-087f80"></a>
  <a href="LICENSE"><img alt="AGPL-3.0-only license" src="https://img.shields.io/badge/license-AGPL--3.0--only-efb640"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#commands-reference">Commands</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#installation">Installation</a> ·
  <a href="docs/troubleshooting.md">Troubleshooting</a> ·
  <a href="ROADMAP.md">Roadmap</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

OdoBot connects Telegram to [LubeLogger](https://github.com/hargata/lubelog)
to log fuel, maintenance and mileage. Run OdoBot on your home network alongside LubeLogger.
The bot polls Telegram, so LubeLogger can stay off the public internet.

| At the pump | In the workshop | On the road |
| --- | --- | --- |
| `/fuel 45000 42.5 78.90` | `/service 45100 "Oil change" 89.00` | `/odo 45200` |

- **Multiple vehicles** — each user picks their own active vehicle with `/vehicle`.
- **Private chats and groups** — follow guided prompts in private or send a complete command in a group.
- **Offline queue** — if LubeLogger is down, the bot keeps pending entries in SQLite. Check progress with `/queue`.

## Installation

| Environment | Where to start |
| --- | --- |
| Docker with an existing LubeLogger server | [Quick start](#quick-start) or [Docker installation and updates](docs/installation/docker.md) |
| Docker with a new LubeLogger server | [Set up both services](docs/installation/docker.md#start-a-new-server-and-bot-together) |
| [TrueNAS SCALE](docs/installation/truenas-scale.md) or [HexOS](docs/installation/hexos.md) | [Custom App YAML](docker-compose.truenas.yml) and [NAS setup and upgrades](#truenas-scale--hexos) |
| Offline Linux AMD64 or ARM64 | [Release archive and checksum](https://github.com/alexalexandrow/odobot/releases/tag/v1.13.3) |

The Compose templates pin a version for predictable upgrades. Keep your
existing dataset and settings when updating. Stop the bot and back up the
entire data directory first. TrueNAS and HexOS installations currently use
the Custom App template.
The [TrueNAS catalog package](catalog/README.md) is in development and
has not been submitted to the Community catalog. See the [offline NAS test results](docs/platform-regression.md)
and [migration rehearsal guide](docs/installation/custom-app-migration.md)
before testing on a separate dataset. The [pre-submission checklist](docs/release-readiness.md)
tracks current validation results and pending live tests.

## Quick start

For a first deployment follow the [guided quick start](docs/quick-start.md).

1. Download and extract **Source code** from [v1.13.3](https://github.com/alexalexandrow/odobot/releases/tag/v1.13.3).
   In the extracted directory, run `cp .env.example .env`.

2. Edit these four settings in `.env`. Get a token from [@BotFather](https://t.me/BotFather),
   use your numeric Telegram user ID and enter a server address reachable from the container.
   For [authenticated servers](https://docs.lubelogger.com/Installation/Authentication/),
   use an [Editor API key](https://docs.lubelogger.com/Advanced/API/) or see [Basic Auth settings](#configuration) for older versions.

   ```dotenv
   TELEGRAM_BOT_TOKEN=your-token
   ALLOWED_USER_IDS=123456789
   LUBELOGGER_URL=http://192.168.1.100:8080
   LUBELOGGER_API_KEY=your-api-key
   ```

3. Run `docker compose up -d`. Open a private chat with your bot, send `/start`,
   choose a vehicle and check `/status`.

## Private chat menu

Send `/start` to choose a vehicle, check recent records, inspect connectivity
and queued entries, switch languages or open help. **Back** reopens the
selector after a choice. **Main menu** returns to the start screen.

Choose **My vehicle** for the latest odometer reading and fill-up. If
LubeLogger is offline, the card shows the saved vehicle ID. If the vehicle
was removed, use **Choose vehicle** to select another one.

Tap **Add fuel**, **Add service** or **Add mileage** to start guided entry.
**Back** discards the draft and reopens the card. If you have switched
vehicles since opening a card, reopen **My vehicle** to get current buttons.

Open **Help** and tap a command for a copyable example. Viewing an example
does not send it. Replace the sample values before submitting it.

You can also send `/fuel`, `/service` or `/odo` without arguments for guided entry.
Only one draft is active. Starting another command from the list, returning
to the menu or choosing **Cancel** discards unfinished input. Saved and
queued records are unaffected. Use the latest prompt for fuel answers.

At startup the bot registers the same commands used by `/help`. Telegram
uses its client language for the command list (English fallback).
On first contact, new profiles use the Telegram language when supported.
Existing profiles keep their saved language after an upgrade. Use `/lang`
to change replies, buttons, reports and display formats. If registration
fails, typed commands remain available. See the [language matrix](docs/localization.md)
for examples. Keep dates in commands in `YYYY-MM-DD` format.

## Personal settings

Open `/settings` privately. Settings are stored per Telegram account in SQLite.
Pin the current vehicle as a favorite, then use `/vehicle` to switch temporarily.
Choose **Use** in settings to return to the favorite.

Tap **Display units** and cycle each label to match LubeLogger. **Default**
inherits the server label. Numbers and currencies are never converted.

**Review every entry** is the default in private chats. Choose **Review on
warnings only** for immediate submission when history checks succeed without
warnings. This skips field editing on those entries. Group commands remain
direct. Resetting personal settings preserves language and active vehicle.

Choose **Record time zone** for common zones, or send
`/settings tz Europe/Riga` with an IANA zone. **Default** follows the server
`TZ`. This controls today and future-date validation for your records.
Stored dates are unchanged.

Under **Favorite actions**, tap actions in the order you want them to appear.
Tap again to remove one. Open `/start` with a vehicle selected to see the
shortcuts and vehicle ID. Reopen the menu after changing vehicles.

### Export and restore

In a private chat, choose **Settings → Export settings**. Save the resulting
`/settings import` command privately. Send it back to preview the language,
favorite vehicle ID, labels, time zone, shortcuts and confirmation mode.
Check the ID on the target server and tap **Apply settings** to replace those
preferences. The active vehicle stays unchanged.

An export excludes credentials, access rules, drafts, history and queued
records. It contains personal choices and may include a vehicle ID. Avoid
sharing it in a group. A backup with an unsupported version, unknown field
or forbidden favorite is rejected.

## Commands Reference

| Command | Description |
|---------|-------------|
| `/start` | Open the main menu in private chats |
| `/help` | Browse commands and examples in private chats |
| `/source` | Download the source archive for the running release |
| `/license` | Read the license, warranty notice and source link |
| `/vehicle` | Select active vehicle via inline keyboard |
| `/fuel <odo> <quantity> <cost> [options]` | Log a fuel fill-up; optional `--date YYYY-MM-DD`, `--missed` and `--partial` |
| `/service <odo> "<desc>" <cost>` | Log a maintenance record |
| `/odo <odo>` | Log an odometer reading |
| `/last fuel` | Show latest fuel record |
| `/last odo` | Show latest odometer record |
| `/history [fuel, service, repair, tax or odo] [page]` | Browse private vehicle history |
| `/export csv` or `/export pdf` | Private fuel and maintenance exports |
| `/reminders` | List the active vehicle’s reminders privately |
| `/report` | Private spending and consumption report |
| `/status` | Check LubeLogger connectivity and queue status |
| `/queue` | Show your pending records and failures requiring review |
| `/settings` | Manage private preferences |
| `/lang` | Choose one of eight languages |
| `/cancel` | Cancel active conversation |
| `/resume` | Recover your private draft after a restart |

### Review before saving

By default in private chats, both guided and one-line entries open a review with the
vehicle ID, date and amounts. Tap a pencil to change one value. A fuel flag
toggles immediately in the preview. Enter dates as `YYYY-MM-DD`.

Use **Confirm and save** on the newest preview to send or queue the record.
**Cancel**, a new command or leaving the review discards it. Old confirmation
buttons cannot submit a second copy. Group one-line entries are sent directly.

When guided entry offers a previous reading, reply `=` to reuse it. Otherwise
type the new mileage. Private previews warn about a lower reading or a match
in LubeLogger or your pending queue. Check historical dates and replacement
meters before confirming. If a check times out, you can still queue the entry.

Fuel previews show the price per volume unit to three decimal places. Enter
the **total** paid. For a partial fill-up use `/fuel 45000 20 35 --partial`.
Add `--missed` separately if you skipped recording the previous purchase.

### Recovering a draft

After a restart, send `/resume` first in your private chat. It restores the
next guided question or issues a fresh preview for the original vehicle.
Unconfirmed edits revert to the last validated value. A new command,
navigation or `/cancel` clears the draft. One draft per user stays in SQLite
until discarded, replaced or claimed for delivery. Protect the data directory
and its backups as you would your service history.

After confirmation, check LubeLogger and `/queue` before retrying an interrupted
write. The bot consumes the draft before sending it. See [record corrections](docs/record-corrections.md)
for handling saved entries.

### Usage examples

Send one command per message. The first four examples are alternative ways
to record the same fill-up. Choose one and replace the sample values.

| Task | Telegram message |
| --- | --- |
| Log today's fuel purchase | `/fuel 45000 42.5 78.90` |
| Use comma decimals | `/fuel 45000 42,5 78,90` |
| Enter a past date | `/fuel 45000 42.5 78.90 --date 2026-08-25` |
| Mark a missed previous fill-up | `/fuel 45000 42.5 78.90 --date 2026-08-25 --missed` |
| Log maintenance | `/service 45100 "Oil change" 89.00` |
| Log mileage | `/odo 45200` |
| Check the last fill-up | `/last fuel` |

In private chats, all data-entry commands also work without arguments — the bot will guide you through a step-by-step conversation. During guided `/fuel`, tap the inline `📅 Today` button for the current date, or enter `YYYY-MM-DD` for a past date.

### History and costs

Use `/history repair` or `/history tax` for private, read-only repair and tax
history. Reports and exports still cover fuel and maintenance. See
[integration decisions](docs/integrations.md) for expense and file handling.

In a private chat, send `/history service 2` for the second page of maintenance
records. Use `fuel` (default) or `odo` for other records. Pages show up to
eight entries, newest first. `/report` totals fuel and service costs separately.

Consumption includes partial purchases between full tanks. The first purchase
sets the baseline. A missed purchase or meter reset breaks the interval.
Fuel cost per distance uses only complete intervals with known costs. Explicit
currency and unit labels stay separate. Where the server omits them the bot
assumes your display labels, so verify them before interpreting results.

Use `/report 2026-03` for March or `/report 2026` for a calendar year.
Both ends of each full-tank interval must fall inside the requested period.
`/report chart 2026` plots monthly spending on independent category and
currency scales. Missing months have no rows. Without a year, the chart
uses your local year.

`/report compare 8 2026` shows your current vehicle and vehicle 8 separately.
Both must be allowed. The command leaves your active selection unchanged.

Use `/export csv 2026-03` for spreadsheet rows or `/export pdf 2026` for a
summary with monthly bars. Omit the period for all available dates. Exports
include fuel and service data. They are built in memory and sent as protected
Telegram documents in your private chat. Keep downloaded copies private.
Use a shorter period if a file exceeds the export limit.

### Reminders

Send `/reminders` in private to see current LubeLogger reminders for your
active vehicle. A filled circle indicates a due date or mileage threshold
has been reached. A hollow circle indicates an upcoming reminder. Manage
completion in LubeLogger. See the [API assessment](docs/reminder-api.md).

Use `/reminders on` privately for the selected vehicle. Every 15 minutes
the bot checks local due dates and server-reported remaining distance.
It remembers delivered targets across restarts. `/reminders snooze 24`
pauses delivery for 24 hours (1–720) and repeats still-due items afterwards.
`/reminders off` deletes this vehicle’s subscription and delivery history.
Switching vehicles keeps subscriptions. Access checks apply on every cycle.
The bot records a delivery before sending and retries reported failures.
A crash during a send can skip that alert.

After enabling notifications, use these optional settings per vehicle.
All three start disabled. Replace the last argument with `off` to disable one.

- `/reminders quiet 22-07` pauses all notices from 22:00 until 07:00 in
  your configured time zone (whole hours, 00–23). The bot checks current
  conditions again when quiet hours end.
- `/reminders monthly on` sends the previous calendar month’s fuel and
  service summary on the next eligible check and once per month afterwards.
- `/reminders outages on` reports a failed LubeLogger API check once and
  reports recovery. Check credentials and connectivity if it fails.
  The bot must be running and able to reach Telegram to deliver notices.

### Groups

By default, use `/status@your_bot` or `/odo@your_bot 45200` in a group. Replace `your_bot` with the actual username. Matching ignores case. Ordinary messages and commands for other bots are ignored. Enter fuel, service and odometer records in a single message. Use a private chat for guided entry.

`ALLOWED_USER_IDS` applies to messages and buttons in every chat. `ALLOWED_CHAT_IDS` optionally restricts groups and supergroups. By default, an empty list permits authorized users in any group unless family rules restrict it. Group members can read replies. Set `GROUP_MODE=disabled` for private use.

Only the sender of `/vehicle@your_bot` or `/lang@your_bot` can use its
buttons in the original group message. A selection works once and expires
after 15 minutes. Each chat retains up to 32 pending prompts in memory.
After a restart, upgrade or expired selection, send the command again.

### Family and vehicle access

For shared installations, the operator can restrict which users can use
each group and which vehicles they can access. See the [configuration
examples](docs/configuration.md#family-and-vehicle-access). These rules
also apply to vehicle overrides and restored drafts. Group replies remain
visible to all members, including people who cannot use the bot.

## Configuration

See [configuration compatibility](docs/configuration.md) before upgrading an existing deployment.

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | Yes | — | Bot token from @BotFather |
| `LUBELOGGER_URL` | Yes | — | LubeLogger base URL (e.g. `http://lubelogger:8080`) |
| `LUBELOGGER_API_KEY` | No | — | API key for modern LubeLogger versions. Use a separate username and password for Basic authentication. ([docs](https://docs.lubelogger.com/Advanced/API/)) |
| `LUBELOGGER_USERNAME` | No | — | Basic Auth username for older LubeLogger; must be paired with password |
| `LUBELOGGER_PASSWORD` | No | — | Basic Auth password for older LubeLogger; must be paired with username |
| `ALLOWED_USER_IDS` | Yes | — | Comma-separated Telegram user IDs |
| `VEHICLE_ACCESS` | No | `{}` | JSON mapping of Telegram user IDs to allowed vehicle IDs |
| `FAMILY_GROUPS` | No | `{}` | JSON mapping of group IDs to permitted members and read-only record mode |
| `GROUP_MODE` | No | `mention_only` | Require an explicit bot mention, allow bare commands with `commands`, or block groups with `disabled` |
| `ALLOWED_CHAT_IDS` | No | empty | Comma-separated negative group IDs, e.g. `-1001234567890,-123456789` |
| `TZ` | No | `Europe/Riga` | IANA timezone for record dates and future-date validation, including daylight saving time |
| `SENT_RETENTION_DAYS` | No | `30` | Days to keep confirmed queue entries. Set to `0` to disable cleanup |
| `DB_PATH` | No | `/data/bot.db` | SQLite database file path |
| `QUEUE_RETRY_INTERVAL` | No | `300` | Seconds between queue retry attempts |
| `HTTP_TIMEOUT` | No | `60` | HTTP request timeout in seconds |
| `MAX_RETRY_ATTEMPTS` | No | `3` | Max retries before marking a record as failed |
| `DISTANCE_UNIT` | No | `km` | Distance label shown in messages, e.g. `mi` (see [Units](#units)) |
| `VOLUME_UNIT` | No | `L` | Fuel quantity label, e.g. `gal` or `kWh` |
| `CURRENCY_SYMBOL` | No | `€` | Currency symbol shown before costs, e.g. `$` or `£` |

### Units

The bot never converts values: numbers go to LubeLogger exactly as you type them, and `/last` shows them as stored. `DISTANCE_UNIT`, `VOLUME_UNIT` and `CURRENCY_SYMBOL` only change the labels in the bot's messages, so set them to the units you use in LubeLogger. Each label can be 1–10 characters.

| Setup | `DISTANCE_UNIT` | `VOLUME_UNIT` | `CURRENCY_SYMBOL` |
|-------|-----------------|---------------|-------------------|
| Default (metric, euro) | `km` | `L` | `€` |
| United States | `mi` | `gal` | `$` |
| United Kingdom | `mi` | `L` | `£` |
| Canada / Australia | `km` | `L` | `$` |

The labels apply to every vehicle. If all your vehicles are electric, `VOLUME_UNIT=kWh` works too.

## Docker Compose

### Bot only (recommended)

If you already have LubeLogger running, use the main `docker-compose.yml`:

```bash
docker compose up -d
```

Set `LUBELOGGER_URL` in your `.env` to point to your LubeLogger instance (e.g., `http://192.168.1.100:8080` or `http://lubelogger:8080` if on the same Docker network).

### Full stack (bot + LubeLogger)

The [full stack](docker-compose.full.yml) publishes LubeLogger on port 8080.
Follow the [setup guide](docs/installation/docker.md#start-a-new-server-and-bot-together)
to configure the server before starting the bot.

### Updating the bot

**Upgrading from LubeLogger Telegram Bot** — stop the existing bot and
back up its data. Change only the image in your existing app to
`ghcr.io/alexalexandrow/odobot:v1.13.3`. Keep your service name, project
directory, storage, permissions, token and user IDs. The new templates use
different names for fresh installations. Never run two instances with the
same bot token. The Telegram account name is managed separately in BotFather.

[Update or roll back the bot](docs/installation/docker.md#update-only-the-bot)
from the original Compose project directory to keep the same SQLite volume.
See [troubleshooting](docs/troubleshooting.md) for connection errors, failed
records and missing preferences.

### TrueNAS SCALE / HexOS

1. Back up your existing dataset or create a dedicated directory for the bot.
   Give UID/GID `10001:10001` read/write access and permission to traverse the directory.
2. In a private copy of the [Custom App YAML](docker-compose.truenas.yml), fill in
   the bot token, numeric Telegram user IDs, LubeLogger address and API key.
   Replace the `source` path with the existing directory. Leave `target: /data` unchanged.
3. Stop any previous bot using the same token. Paste the YAML into the Custom App
   editor and deploy. Check `/status`, select a vehicle, then verify the selection
   survives a restart. Never post the populated template in an issue.

Use the image pinned in the YAML. For offline installation, download `SHA256SUMS`
and the Linux archive for your NAS from the same release. Verify the checksum
before importing the archive. The example uses AMD64. Substitute `arm64` for ARM64.

```bash
archive=odobot-v1.13.3-linux-amd64.tar.gz
grep -F "  $archive" SHA256SUMS | sha256sum -c - && docker load -i "$archive"
```

For a NAS with a local image import option, select the imported version and
set the pull policy to **Never** on the offline host.

- Keep your environment variables, database path and persistent storage. Mount the SQLite dataset at `/data` with read/write access for UID/GID `10001:10001`. Grant access to the directory and existing database, WAL and SHM files. Back up the dataset before upgrading.
- Stop the previous polling instance before starting v1 with the same Telegram token. Check `/status`, `/vehicle` and `/queue` after startup.
- When upgrading from v1.0, remove the old Group Guard mount at `/custom` and the corresponding `PYTHONPATH=/custom` override. Group Guard is built in. Transfer any group restrictions to `ALLOWED_CHAT_IDS`. Keep the writable `/tmp` tmpfs for Docker's health check.
- The allowlist controls who can issue commands. Other group members can see replies. Use a private chat for sensitive records.

To build this version locally, run `docker build -t ghcr.io/alexalexandrow/odobot:v1.13.3 .` from the source directory.

### Delivery and health

Before upgrading, stop the bot and back up the entire data directory.
[SQLite migrations](docs/architecture.md#sqlite-upgrades) run at startup.

A rejected write (including HTTP 200 with `success: false`) produces an error. When a response is lost, the bot checks the vehicle history before retrying. It compares date and odometer, plus service description and cost or fuel volume, cost and available flags. Identical records can be indistinguishable. Check LubeLogger before manually entering a queued record again.

Network outages pause delivery. Repeated API errors or unreadable reconciliation responses count toward `MAX_RETRY_ATTEMPTS`. After the limit, the bot sends a private notification and keeps the failed row for review. `/queue` and `/status` show your own counts. Cleanup runs one minute after startup and daily thereafter, deleting only old `sent` rows in SQLite. It never deletes records from LubeLogger.

Docker checks for a successful Telegram poll within the last 90 seconds, including empty polls. No extra Telegram API calls are made. LubeLogger availability is reported separately by `/status`. The release workflow scans the AMD64 and ARM64 images with Trivy before assigning release tags. High and critical findings block publication.

## Architecture

A single Telegram polling process validates commands, sends records to LubeLogger
and keeps user preferences and unconfirmed writes in SQLite.
See [how the bot handles a record](docs/architecture.md) for the delivery
states, retry rules and relevant tests.

## Security

[Report a vulnerability privately](https://github.com/alexalexandrow/odobot/security/advisories/new).
See the [security policy](SECURITY.md) for supported versions, credential
rotation and deployment recommendations.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for change, review and release checks.

[Report a bug, request a feature or get installation help](https://github.com/alexalexandrow/odobot/issues/new/choose).
Issues are public. Remove credentials, private URLs and Telegram IDs before posting.

```bash
# Clone and install
git clone https://github.com/alexalexandrow/odobot.git
cd odobot
uv sync --locked

# Run tests
uv run --locked pytest

# Lint & format
uv run --locked ruff check .
uv run --locked ruff format --check .

# On Linux x86_64, lint tracked Markdown and check local links
bash .github/scripts/check-docs.sh
```

See the [coverage and mutation guide](docs/testing.md) for the CI checks.
The full suite must cover all measured statements and branches in `bot/`.
See the [versioned results](docs/testing.md#release-evidence) and [audit scope](docs/release-readiness.md#verification-baseline).

The [Telegram dispatch tests](tests/test_dispatch.py) use a local Bot API
transport, simulated LubeLogger responses and temporary SQLite databases.
Run `uv run --locked pytest tests/test_dispatch.py` to check localized
navigation, group permissions and delivery after an outage.
These tests require no bot token or live NAS.

### Adding a language

Use `/lang` to choose English, Italian, Russian, Latvian, German, Polish, Spanish or French. The
[v1.12.x localization plan](ROADMAP.md#v112x--localization) tracks localization checks.

Register the two-letter code and native name in [the registry](bot/languages.py).
Copy [English](bot/locales/en.json) into the matching JSON file. Keep every
key, format field and slash command. Run `uv run --locked pytest tests/test_locales.py`
to catch duplicate or missing messages and incompatible placeholders.
Exercise both private and group selectors and test typed fuel answers.

### Tech stack

- Python 3.11+ with async/await
- `python-telegram-bot` 22.8+ (polling mode)
- `httpx` for async HTTP
- `pydantic` v2 for validation
- `aiosqlite` for persistence
- `hypothesis` for property-based testing

## Credits

[alexalexandrow](https://github.com/alexalexandrow/odobot) maintains this fork independently.
It builds on [Eddie Barzi’s original project](https://github.com/19eddie/lubelogger-telegram-bot).
See [OdoBot branding](BRANDING.md) for icon use, attribution and naming independent builds.

## License

Starting with 1.11.4, OdoBot is distributed under the
[GNU Affero General Public License, version 3 only](LICENSE) (AGPL-3.0-only),
without warranty. Releases through 1.11.3 retain their original MIT terms.

Use `/source` or `/license` in Telegram to find the running release's
source archive and license. Each archive includes the build scripts and
dependency lock. Verify it against the release's `SHA256SUMS`.

If you modify the bot and let users interact with it over a network,
prominently offer them the corresponding source of your version at no
charge under section 13. Set your own repository URL and unique version
in `pyproject.toml`, refresh `uv.lock` and publish the matching archive
and license before deployment. For other hosting layouts, adapt
[the command links](bot/handlers/help.py) and test them as a user.

See the [distribution review](docs/license-audit.md), [upstream MIT notice](LICENSES/MIT.txt)
and [third-party notices](THIRD_PARTY_NOTICES.md) for bundled components.

## Maintainer releases

See [independent release verification](docs/release-readiness.md#independent-release-verification)
for source comparison, Podman builds and installation checks.

Update the [roadmap](ROADMAP.md) when a milestone changes. Update the project
version, lockfile, Compose image tags and README examples.
Add one dated section to [CHANGELOG.md](CHANGELOG.md) using the existing format.
Use exactly `vMAJOR.MINOR.PATCH` with no leading zeroes for new stable releases.
Push the matching Git tag (for example, `v1.13.3`) with the release commit.
[Release Actions](https://github.com/alexalexandrow/odobot/actions/workflows/release.yml)
checks the tag, runs tests and scans, publishes both Docker architectures and
creates the GitHub Release. To retry, run the workflow manually on the same tag.
Published releases are skipped. See [release recovery](docs/release-recovery.md)
for digest verification, partial uploads and older release retries.
