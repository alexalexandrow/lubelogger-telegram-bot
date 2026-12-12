# Configuration compatibility

Keep your existing v1.x settings when upgrading within v1.2.x. The
[configuration table](../README.md#configuration) lists all 17 settings
and their defaults. Use the [example](../.env.example) for a fresh install.
Never copy the example over a working file.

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
