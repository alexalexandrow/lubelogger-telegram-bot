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
