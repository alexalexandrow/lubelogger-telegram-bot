# Install and update with Docker Compose

Use this guide on a Docker host with the Compose plugin. For a NAS Custom App,
follow the [TrueNAS SCALE](truenas-scale.md) or [HexOS](hexos.md) guide instead.

## Choose a deployment

| You have | Compose file | What runs |
| --- | --- | --- |
| An existing LubeLogger server | [docker-compose.yml](../../docker-compose.yml) | Bot only |
| A new installation | [docker-compose.full.yml](../../docker-compose.full.yml) | Bot and LubeLogger, with port 8080 published for LubeLogger |

Download and extract the [release source](https://github.com/alexalexandrow/odobot/releases/latest).
Use a stable project directory. Compose normally derives the project name and
volume names from that directory. A different name can give you an empty database
after an upgrade.

For a new installation, copy [the environment template](../../.env.example)
to `.env` in the project directory. Replace **all** sample user IDs with your
own. Keep the token and server credentials private. See the
[configuration table](../configuration.md#environment-variables) for optional settings.

## Connect to a running server

Set `LUBELOGGER_URL` to an address reachable from the bot container. A LAN
address works across separate Docker hosts. A service name works on a shared
Docker network. Inside the container, `localhost` points to the bot itself.

Choose one authentication method. Set `LUBELOGGER_API_KEY` for API key access.
For a legacy Basic Auth server, set both `LUBELOGGER_USERNAME` and
`LUBELOGGER_PASSWORD` and leave the API key empty. A complete username and
password pair takes precedence over an API key.

```bash
docker compose config --quiet
docker compose up -d odobot
docker compose ps
```

## Start a new server and bot together

The full stack publishes LubeLogger on host port 8080. Restrict access to your
trusted network. Create the private `.env` file before starting the server.

```bash
docker compose -f docker-compose.full.yml config --quiet
docker compose -f docker-compose.full.yml up -d app
```

Open LubeLogger on the Docker host's port 8080. Set up authentication, add a
vehicle and enter the credentials in `.env`. Compose sets the bot's internal
server address to `http://app:8080`.

```bash
docker compose -f docker-compose.full.yml up -d odobot
docker compose -f docker-compose.full.yml ps
```

## Verify without writing a record

In a private Telegram chat, send `/start`, choose a vehicle, then send
`/status`, `/last odo` and `/queue` separately. An empty history is expected for
a new vehicle. Docker health tracks Telegram polling. Check `/status` for the
server connection and [troubleshooting](../troubleshooting.md) for recovery.

## Update only the bot

For installations before OdoBot, use your original service name
(`telegram-bot`) in place of `odobot` in the commands below. Keep the
existing volume key `lubelogger_bot_data`. Change the full image reference
to the new GHCR package from the [upgrade notes](../../README.md#updating-the-bot).

1. Record your current image tag, selected vehicle and queue counts. Save
   the current Compose file and `.env` privately. Review the
   [changelog](../../CHANGELOG.md) for migration instructions.

2. Run the commands below from the original project directory. For the full
   stack, use `docker compose -f docker-compose.full.yml` in every command.
   Keep the same project name, volume mapping and database path.

   ```bash
   docker compose stop odobot
   ```

3. Back up the entire volume mounted at `/data`, including SQLite sidecar
   files. Change only the bot image reference in your Compose file to the desired
   release. Leave the LubeLogger service and its volumes in place.

   ```bash
   docker compose config --quiet
   docker compose pull odobot
   docker compose up -d --no-deps odobot
   ```

4. Repeat the verification above. If you see an unexpected empty queue or
   missing preferences, check the project name and mount before adding records.
   To roll back, stop the bot, restore the previous Compose file and start
   the previous bot image against compatible data. Before restoring an old
   queue, check LubeLogger for entries already delivered.

For an offline host, [verify and load the archive](../../README.md#truenas-scale--hexos)
matching the pinned tag and architecture. Skip the pull command and use
`docker compose up -d --no-deps --pull never odobot`. The running bot
still needs outbound access to Telegram and LubeLogger.
