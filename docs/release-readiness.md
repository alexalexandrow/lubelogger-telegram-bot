# Pre-submission checks

## Security and performance

On 2026-12-13 the [v1.9.0 workflow](https://github.com/alexalexandrow/lubelogger-telegram-bot/actions/runs/49108457719)
passed Python 3.11 and 3.15 tests, Gitleaks and Trivy gates. Trivy blocks
high and critical findings. A separate local pip-audit check of the locked
runtime packages reported no known vulnerabilities. These checks cover
known advisories and configured rules at the time of the run.

For a repeat check from the repository root, use a temporary requirements
file and keep production settings out of the test environment.

```bash
runtime=$(mktemp)
uv export --locked --no-dev --no-emit-project --no-hashes -o "$runtime"
uvx pip-audit -r "$runtime" --no-deps --disable-pip
rm -f "$runtime"
uv run --locked pytest --cov=bot
uv run --locked python -m scripts.benchmark_subscriptions
```

Local coverage was 90% across the bot with 503 tests. Review focused on
private routing, per-user vehicle rules, stale subscriptions and separation
of server state. Polling checks access before sharing raw reminders for a
vehicle within a cycle. Message text, preferences and delivery state remain
per user. The poll test covers two authorized users, a disallowed vehicle
and a removed user. Recheck these boundaries when changing subscriptions.

The median of 31 local updates to the last of 5,000 synthetic subscriptions
fell from 7.79 ms to 0.56 ms after using the compound primary key. This
measures configuration updates only. Every cycle still enumerates active
subscriptions, and API latency and NAS storage speed can dominate delivery.

## Database compatibility

Run `uv sync --locked` and `bash .github/scripts/check-legacy.sh` in a
trusted checkout containing the v1.0.0 and v1.1.14 tags. The test extracts
old Python code into separate temporary directories and uses the current
interpreter and dependencies. Both round trips passed locally. In v1.0.0
the fixture marks the last retry failed explicitly, matching the old writer.

The [v1.9.1 container run](https://github.com/alexalexandrow/lubelogger-telegram-bot/actions/runs/49109354192)
also passed with the pinned v1.1.14 AMD64 image and previous v1.9.0 image.
Each wrote its original database, upgraded, wrote again after rollback and
returned to the candidate. Assertions include SQLite integrity, schema
revision, payloads, retry counts, sent, pending and failed states, vehicle,
language, timezone, energy unit, draft, quiet hours and delivery targets.
The Custom App clone rollback passed separately.

Use a stopped, backed-up dataset and test on a clone before a live upgrade.
Do not start two pollers with the same token. See the
[migration procedure](installation/custom-app-migration.md).
