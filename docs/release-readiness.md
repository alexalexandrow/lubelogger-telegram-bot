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
