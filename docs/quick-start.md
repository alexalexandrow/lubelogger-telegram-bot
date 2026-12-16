# First run with Docker Compose

Allow about five minutes once you have Docker Compose, a running LubeLogger
server, its Editor API key, your numeric Telegram ID and a bot token from
[BotFather](https://t.me/BotFather). For NAS deployment use the
[TrueNAS SCALE](installation/truenas-scale.md) or [HexOS](installation/hexos.md)
instructions. If you already run this token, [upgrade that instance](installation/docker.md)
instead of launching another poller.

## 1. Prepare a private directory

Download the source archive from the [latest release](https://github.com/alexalexandrow/odobot/releases/latest).
Extract it and open the directory containing `docker-compose.yml`.
Keep the directory name stable so Compose can find the data volume later.

```bash
umask 077
cp -n .env.example .env
```

## 2. Connect your accounts

Edit the existing entries in `.env`. Replace every example ID and choose
a URL reachable from inside the container. Use the base URL without an API
path. For a first private deployment, disable group commands.

```dotenv
TELEGRAM_BOT_TOKEN=replace-with-your-token
ALLOWED_USER_IDS=123456789
LUBELOGGER_URL=https://garage.example.org
LUBELOGGER_API_KEY=replace-with-your-key
GROUP_MODE=disabled
TZ=Europe/Riga
```

Choose your own IANA time zone. Leave `DB_PATH=/data/bot.db` on the mounted
volume. For other authentication methods see [Docker setup](installation/docker.md#connect-to-a-running-server).

## 3. Start and verify

```bash
docker compose config --quiet
docker compose up -d odobot
docker compose ps
```

Open a private chat with the bot. Send `/start`, then `/status`. Confirm
that LubeLogger is reachable. Select your vehicle with `/vehicle` and try
`/last odo`. A reading or an empty history is a valid response. These
checks do not add records to LubeLogger.

Use `/lang` to change the language and `/help` for examples. If the bot
does not reply, use [troubleshooting](troubleshooting.md). To pause it
while keeping the volume, run `docker compose stop odobot`.
