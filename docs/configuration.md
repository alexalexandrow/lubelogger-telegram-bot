# Configuration compatibility

Keep your existing settings when updating within v1.x. The
[configuration table](#environment-variables) lists the supported settings
and their defaults. Use the [example](../.env.example) for a fresh install.
Never copy the example over a working file.

## Environment variables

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
| `CURRENCY_SYMBOL` | No | `€` | Currency label positioned according to the display language, e.g. `$` or `£` |

### Units

The bot formats numbers for display without converting the underlying units. `DISTANCE_UNIT`, `VOLUME_UNIT` and `CURRENCY_SYMBOL` only change the labels in the bot's messages, so set them to the units you use in LubeLogger. Each label can be 1–10 characters.

| Setup | `DISTANCE_UNIT` | `VOLUME_UNIT` | `CURRENCY_SYMBOL` |
|-------|-----------------|---------------|-------------------|
| Default (metric, euro) | `km` | `L` | `€` |
| United States | `mi` | `gal` | `$` |
| United Kingdom | `mi` | `L` | `£` |
| Canada / Australia | `km` | `L` | `$` |

These defaults apply unless a user selects personal labels. If all your vehicles are electric, `VOLUME_UNIT=kWh` works too.

## Upgrading from v1.0 or v1.1

The bot requires `TELEGRAM_BOT_TOKEN`, `LUBELOGGER_URL` and
`ALLOWED_USER_IDS`. Supply positive user IDs separated by commas.
For an authenticated server, keep the API key or the complete Basic Auth
username and password pair used by your server.

If your file predates v1.1, review these defaults before starting the bot.

- Groups require explicit mentions (`GROUP_MODE=mention_only`). An empty
  `ALLOWED_CHAT_IDS` allows authorized users in any group. Restrict it with
  comma-separated negative chat IDs or choose `GROUP_MODE=disabled`.
- Record dates use `TZ=Europe/Riga`. Choose an IANA zone for your location.
- Confirmed queue entries expire after 30 days. Set `SENT_RETENTION_DAYS=0`
  before startup to retain them indefinitely.

Process environment variables take precedence over a local `.env` read by
the bot. With Docker, check the values passed to the container by Compose
or Custom App. Keep `BOT_HEALTHCHECK=1` in the image environment.
It controls the container heartbeat and belongs outside the bot settings file.

## Family and vehicle access

Both JSON maps are optional and default to `{}`. Supply them through the
container environment. This example uses a Compose `.env` file.

```dotenv
ALLOWED_USER_IDS=123456789,987654321
ALLOWED_CHAT_IDS=-1001,-1002
GROUP_MODE=mention_only
FAMILY_GROUPS='{"-1001":{"members":[123456789,987654321]},"-1002":{"members":[123456789],"read_only":false}}'
VEHICLE_ACCESS='{"123456789":[1,2],"987654321":[2]}'
```

- In group `-1001` both members can query records. Read-only mode blocks
  fuel, service and mileage writes. In `-1002` only the first member can
  use the bot and record entries. Both groups still require mentions.
- A nonempty family map excludes unlisted groups. It cannot grant access
  beyond the user and chat allowlists or override disabled group mode.
- The second user can only access vehicle 2, including in private chats.
  With a nonempty vehicle map, omitted users and empty vehicle lists grant
  no vehicle access. Use LubeLogger vehicle IDs. The bot still uses a shared
  server credential. Restrict its permissions independently.
- Revoking a user or vehicle pauses matching queued entries without using
  retries. Restoring access allows retries again. A change to group rules
  alone does not revoke a user's vehicle access or suspend prior entries.
- For TrueNAS Custom App, put each mapping in a quoted YAML string under
  `environment` as shown in the [template](../docker-compose.truenas.yml).
  Recreate the container for changed environment values to take effect.

Before upgrading, stop the bot and back up the mounted data directory.
Private records now use [review and confirmation](commands.md#review-before-saving)
by default. Older releases do not enforce the new access maps. Before a
rollback restrict the old deployment to trusted users and check queued writes.

## Changing settings in future releases

Add new settings with defaults that keep existing installations working.
For a rename, accept the old name as an alias and document which value wins
when both are present. Announce deprecations in the README and changelog
at least one minor release before removal. Reserve removals and new required
settings for a major release with migration instructions.

Run `uv run --locked pytest tests/test_config_contract.py` when changing
configuration. Keep the historical fixture intact and add a separate test
for each supported transition.

## Offline diagnostics

With synthetic credentials and an existing writable data directory, run
`python -m bot.selfcheck --once` inside the container. It loads the bot
configuration, creates a private temporary directory beside `DB_PATH`,
initializes SQLite, commits a preference and reads it through a new connection.
It removes the scratch directory and exits with 0 for success, 1 for storage
failure or 2 for invalid configuration. It never opens the configured database
or contacts either service. Existing file permissions still need checking.

Omit `--once` for repeated checks every 30 seconds in isolated CI containers.
Production continues to run `python -m bot.main`.

For the continuous CI command, override the container health command with
`python -m bot.selfcheck --health`. It checks `/tmp/lubelogger-selfcheck`,
refreshed after a successful SQLite check and removed on graceful shutdown.
One-shot checks leave no marker. Keep `/tmp` private to the container.

The image default `python -m bot.health` reads only the Telegram polling
marker. Both checks require a marker less than 90 seconds old and reject
future timestamps, links and files owned by another user.

## Upgrading an existing profile

Keep the SQLite mount and the existing Telegram user IDs. The first
authorized interaction initializes a new profile from the Telegram client
language. Returning users keep their choice. Use `/lang` to change it
and `/settings` to review time zone, units and confirmation behavior.

[Display formats](localization.md) affect messages and PDF reports.
Keep ISO dates in commands. Changing a currency label does not convert
historical costs. The catalog form and Compose example can have different
defaults, so compare the deployed time zone and volume owner before moving.
