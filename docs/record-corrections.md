# Correcting a submitted record

Before saving, change a field in the private preview or cancel the draft.
After saving, open the vehicle and date shown in the receipt in LubeLogger.
Verify the record details before editing. For an offline entry check
`/queue` and wait for reconciliation before entering a replacement.

## Decision for v1.4.10

Keep post-submission changes in LubeLogger. The [API guide](https://docs.lubelogger.com/Advanced/API/)
describes permissions on API keys and points to the server's own `/api`
reference. A shared key represents the integration. Its permissions cannot
identify the Telegram sender who owns a specific record.

The [client](../bot/services/lubelogger_client.py) reads and adds records.
The [delivery service](../bot/services/queue_service.py) can reconcile an
uncertain write by comparing fields with remote records. A successful match
can refer to an identical earlier entry. The bot retains no verified binding
between a remote record ID and its Telegram author.

Enable edits or deletion only after testing the installed server's supported
operations, storing a verified record ID and owner, and checking permissions
and record changes again at execution. Keep ambiguous matches read-only.
The [dispatch tests](../tests/test_dispatch.py) check stale actions after
both direct success and reconciliation.
