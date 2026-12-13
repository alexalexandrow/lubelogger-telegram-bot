# Integration decisions

## Record types

Reviewed the [LubeLogger API](https://docs.lubelogger.com/Advanced/API/)
and server revision `b515838b`. Verify routes on the installed server before rollout.

- [Repairs](https://github.com/hargata/lubelog/blob/b515838bf084d5c26a759b1d33ed476df6d93db8/Controllers/API/RepairController.cs)
  have a vehicle-scoped GET. Use `/history repair` to read date, description,
  mileage and cost. Adding a write would also require queue migration,
  reconciliation and a matching permission test.
- [Taxes](https://github.com/hargata/lubelog/blob/b515838bf084d5c26a759b1d33ed476df6d93db8/Controllers/API/TaxController.cs)
  support `/history tax` without requiring mileage. Expense totals across
  taxes, upgrades and supplies need a policy for costs already assigned to
  repairs. Keep reports and exports scoped to fuel and maintenance until
  linked expenses can be reconciled.
- Attachments appear in record metadata. The
  [temporary file API](https://github.com/hargata/lubelog/blob/b515838bf084d5c26a759b1d33ed476df6d93db8/Controllers/APIController.cs)
  alone does not establish ownership. Leave files in LubeLogger pending a
  vehicle-scoped download contract, size and format limits, explicit user
  consent and deletion rules for Telegram copies.

Run `uv run pytest -k 'history_extra or extra_history'` to verify the two
GET routes, private chat boundary and exclusion of notes and file metadata.

## Deployment and energy

**Multiple servers.** Run one instance per LubeLogger server. Copy the
Compose file into separate directories with separate `.env` files, bot
tokens, API credentials and allowlists. Use distinct project names
(`docker compose -p fleet-a up -d` and `docker compose -p fleet-b up -d`).
Verify the volume names with `docker compose -p fleet-a config --volumes`
and inspect the resolved mounts before starting. On TrueNAS use separate
datasets. Keep project names stable during upgrades. Sharing a DB could
route queued writes to the wrong server. A single bot would need server IDs
in credentials, queues, drafts, subscriptions and access rules.

**Charging.** The server handles electric vehicles through its
[gas record API](https://github.com/hargata/lubelog/blob/b515838bf084d5c26a759b1d33ed476df6d93db8/Controllers/API/GasController.cs).
For an electric fleet set `VOLUME_UNIT=kWh` and confirm the server uses
the same units. Only compare equivalent full charges. Partial charges
accumulate between full readings. Mixed fleets need vehicle-specific
labels when the API omits units. Avoid inferring energy from a vehicle name.

Run `uv run pytest -k 'independent_servers or energy_isolation'` to check
isolated state and the boundary between explicit kWh and litre readings.

**Home Assistant.** Merge the [sensor example](../examples/home-assistant.yaml)
into the [REST integration](https://www.home-assistant.io/integrations/rest/).
Replace the sample URL with a trusted internal HTTPS address. Give each
server a different unique ID. Check configuration before reloading.
The server [health response](https://github.com/hargata/lubelog/blob/b515838bf084d5c26a759b1d33ed476df6d93db8/Models/API/ServerHealth.cs)
can be pass, degraded or fail. Treat unavailable and unknown as inconclusive.
A failed HTTP request may leave the sensor unavailable. This check covers
server health only. Keep the endpoint private and avoid forwarding vehicle
data or credentials to the sensor.
