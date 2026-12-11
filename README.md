<img src="assets/icon.png" width="96" height="96" align="right" alt="LubeLogger Telegram Bot">

# LubeLogger Telegram Bot

A Telegram bot that lets you log fuel fill-ups, service records, and odometer readings to [LubeLogger](https://github.com/hargata/lubelog) — right from your phone. No web UI needed.

**Why this exists:** Logging a refuel shouldn't mean opening a browser, navigating to your LubeLogger instance, and filling out a form. With this bot, you send a Telegram message and you're done. It also works great when your LubeLogger runs on a home server with no public access — the bot sits next to it on the same network, and Telegram bridges the gap from anywhere. If LubeLogger is temporarily down, records queue locally and sync later.

<img width="384" height="688" alt="telegram_bot" src="https://github.com/user-attachments/assets/5db9100e-2435-4f8b-a4d3-a9c5dfe70add" />

This fork is maintained independently by [alexalexandrow](https://github.com/alexalexandrow/lubelogger-telegram-bot). It builds on [Eddie Barzi’s original project](https://github.com/19eddie/lubelogger-telegram-bot) under the MIT license.

## Quick Start

Download the [v1.1.1 source](https://github.com/alexalexandrow/lubelogger-telegram-bot/releases/tag/v1.1.1) and open the extracted directory. The Compose files use `ghcr.io/alexalexandrow/lubelogger-telegram-bot:v1.1.1`.

1. **Create a Telegram bot** via [@BotFather](https://t.me/BotFather) and grab your token.

2. **(Recommended)** Enable authentication in LubeLogger ([guide](https://docs.lubelogger.com/Installation/Authentication/)). For current versions, create an API key with Editor scope ([API docs](https://docs.lubelogger.com/Advanced/API/)). For older LubeLogger, configure Basic Auth credentials instead: set `LUBELOGGER_USERNAME` and `LUBELOGGER_PASSWORD` in `.env`.

3. **Get your Telegram user ID** — send `/start` to [@userinfobot](https://t.me/userinfobot).

4. **Create a `.env` file** (see `.env.example`):
   ```env
   TELEGRAM_BOT_TOKEN=your-token
   LUBELOGGER_URL=http://192.168.1.100:8080  # your LubeLogger address
   LUBELOGGER_API_KEY=your-api-key  # current LubeLogger versions; omit if using Basic Auth
   ALLOWED_USER_IDS=123456789
   ```

5. **Start the bot:**
   ```bash
   docker compose up -d
   ```

If LubeLogger runs in the same Docker Compose stack, use the service name as URL (e.g., `http://app:8080`). See [Docker Compose](#docker-compose) for details.

## Commands Reference

| Command | Description |
|---------|-------------|
| `/start` | Welcome message, prompts vehicle selection |
| `/help` | Show available commands and usage |
| `/vehicle` | Select active vehicle via inline keyboard |
| `/fuel <odo> <quantity> <cost> [options]` | Log a fuel fill-up; optional `--date YYYY-MM-DD` and `--missed` |
| `/service <odo> "<desc>" <cost>` | Log a maintenance record |
| `/odo <odo>` | Log an odometer reading |
| `/last fuel` | Show latest fuel record |
| `/last odo` | Show latest odometer record |
| `/status` | Check LubeLogger connectivity and queue status |
| `/queue` | Show your pending records and failures requiring review |
| `/lang` | Change bot language (English / Italian) |
| `/cancel` | Cancel active conversation |

### Usage examples

```
/fuel 45000 42.5 78.90                         # Log today's fuel record
/fuel 45000 42.5 78.90 --date 2026-08-25       # Log a past fuel record
/fuel 45000 42.5 78.90 --date 2026-08-25 --missed # Mark previous fuel-up as missed
/fuel 45000 42,5 78,90                         # Comma decimals work too
/service 45100 "Oil change" 89.00
/odo 45200
/last fuel
/status
```

In private chats, all data-entry commands also work without arguments — the bot will guide you through a step-by-step conversation. During guided `/fuel`, tap the inline `📅 Today` button for the current date, or enter `YYYY-MM-DD` for a past date.

### Groups

By default, use `/status@your_bot` or `/odo@your_bot 45200` in a group. Replace `your_bot` with the actual username. Matching ignores case. Ordinary messages and commands for other bots are ignored. Enter fuel, service and odometer records in a single message. Use a private chat for guided entry.

`ALLOWED_USER_IDS` applies to messages and buttons in every chat. `ALLOWED_CHAT_IDS` optionally restricts groups and supergroups. An empty list permits authorized users in any group. Group members can read replies. Set `GROUP_MODE=disabled` for private use.

## Configuration

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | Yes | — | Bot token from @BotFather |
| `LUBELOGGER_URL` | Yes | — | LubeLogger base URL (e.g. `http://lubelogger:8080`) |
| `LUBELOGGER_API_KEY` | No | — | API key for modern LubeLogger versions. Do not use as v1.5.5 Basic Auth credential. ([docs](https://docs.lubelogger.com/Advanced/API/)) |
| `LUBELOGGER_USERNAME` | No | — | Basic Auth username for older LubeLogger; must be paired with password |
| `LUBELOGGER_PASSWORD` | No | — | Basic Auth password for older LubeLogger; must be paired with username |
| `ALLOWED_USER_IDS` | Yes | — | Comma-separated Telegram user IDs |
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

To spin up both LubeLogger and the bot together:

```bash
docker compose -f docker-compose.full.yml up -d
```

The full-stack Compose file loads bot configuration from `.env`. It overrides only `LUBELOGGER_URL` inside the bot to `http://app:8080`, because `app` is the LubeLogger service name — no extra ports are exposed for the bot.

### TrueNAS SCALE / HexOS

Open [the Custom App YAML](docker-compose.truenas.yml), replace the sample IDs, token, API key, server URL and dataset path locally, then paste the configuration into TrueNAS. Use the existing dataset path when upgrading. The host directory must exist. Keep the token and API key private.

Use the bot image above in your Custom App. For offline installation, import the Linux AMD64 Docker archive from the release and select the imported image with the pull policy set to **Never**. For Docker CLI installations, load the archive with `docker load -i lubelogger-telegram-bot-v1.1.1-linux-amd64.tar.gz` before starting Compose.

- Keep your environment variables, database path and persistent storage. Mount the SQLite dataset at `/data` with read/write access for UID/GID `10001:10001`. Grant access to the directory and existing database, WAL and SHM files. Back up the dataset before upgrading.
- Stop the previous polling instance before starting v1 with the same Telegram token. Check `/status`, `/vehicle` and `/queue` after startup.
- When upgrading from v1.0, remove the old Group Guard mount at `/custom` and the corresponding `PYTHONPATH=/custom` override. Group Guard is built in. Transfer any group restrictions to `ALLOWED_CHAT_IDS`. Keep the writable `/tmp` tmpfs for Docker's health check.
- The allowlist controls who can issue commands. Other group members can see replies. Use a private chat for sensitive records.

To build this version locally, run `docker build -t ghcr.io/alexalexandrow/lubelogger-telegram-bot:v1.1.1 .` from the source directory.

### Delivery and health

A rejected write (including HTTP 200 with `success: false`) produces an error. When a response is lost, the bot checks the vehicle history before retrying. It compares date and odometer, plus service description and cost or fuel volume, cost and available flags. Identical records can be indistinguishable. Check LubeLogger before manually entering a queued record again.

Network outages pause delivery. Repeated API errors or unreadable reconciliation responses count toward `MAX_RETRY_ATTEMPTS`. After the limit, the bot sends a private notification and keeps the failed row for review. `/queue` and `/status` show your own counts. Cleanup runs one minute after startup and daily thereafter, deleting only old `sent` rows in SQLite. It never deletes records from LubeLogger.

Docker checks for a successful Telegram poll within the last 90 seconds, including empty polls. No extra Telegram API calls are made. LubeLogger availability is reported separately by `/status`. The release workflow scans the AMD64 and ARM64 images with Trivy before assigning release tags. High and critical findings block publication.

## Architecture

```
bot/
├── main.py              # Entry point: config → DB init → handlers → polling
├── config.py            # pydantic-settings config from env vars
├── exceptions.py        # Custom exception hierarchy
├── i18n.py              # Locale loader (JSON files, English fallback)
├── command_catalog.py   # User-facing command metadata for generated help
├── handlers/            # Telegram command & conversation handlers
│   ├── fuel.py
│   ├── help.py
│   ├── service.py
│   ├── odometer.py
│   ├── vehicle.py
│   ├── query.py
│   └── settings.py
├── services/            # Business logic
│   ├── lubelogger_client.py   # httpx async client (x-api-key auth)
│   ├── queue_service.py       # Offline queue with SQLite persistence
│   ├── config_store.py        # Per-user preferences (vehicle, language)
│   └── command_parser.py      # Argument parsing & decimal normalization
├── models/              # Pydantic models for validation & serialization
│   ├── inputs.py
│   ├── validators.py
│   ├── payloads.py
│   └── responses.py
├── middleware/          # User allowlist and group command guard
└── locales/             # Translation JSON files (en.json, it.json)
```

**Data flow:** Command → Parser → Pydantic Validator → LubeLogger Client → API  
**Unconfirmed writes:** Check history → Queue in SQLite → Verify again before retrying

## Contributing

```bash
# Clone and install
git clone https://github.com/alexalexandrow/lubelogger-telegram-bot.git
cd lubelogger-telegram-bot
uv sync

# Run tests
uv run pytest

# Lint & format
uv run ruff check .
uv run ruff format .
```

### Adding a language

Create a JSON file in `bot/locales/` with the same keys as `en.json`. Add the language to `SUPPORTED_LANGUAGES` and the callback pattern in `bot/handlers/settings.py`.

### Tech stack

- Python 3.11+ with async/await
- `python-telegram-bot` v20+ (polling mode)
- `httpx` for async HTTP
- `pydantic` v2 for validation
- `aiosqlite` for persistence
- `hypothesis` for property-based testing

## License

MIT
