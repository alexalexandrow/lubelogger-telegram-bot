# Testing and coverage

Run from the repository root with synthetic configuration and disposable
storage. CI tests Python 3.11 and 3.15. Download the corresponding coverage
artifact within 14 days and open index.html locally.

```bash
uv run --locked pytest --cov=bot --cov-branch --cov-report=term-missing \
  --cov-report=html:htmlcov --cov-report=json:htmlcov/coverage.json
```

The combined rate counts executed statements and taken branch outcomes
together. A high score alone cannot establish that assertions are correct.
Baseline v1.9.2 had 503 passing tests, 89.68% line coverage and 82.69%
branch coverage. Live Telegram and NAS checks remain separate.

## Progress

### Block A · v1.10.3

Startup, shutdown, scheduled cleanup and the diagnostic loop run with
local SQLite, simulated signals and no external polling.

Local Python 3.15 results with 513 passing tests covered 91.82% of lines, 84.99% of branches and 90.43% combined.

### Block B · v1.10.8

Conversation tests send real Telegram update objects through a local transport.
They exercise retries, invalid drafts, cancellations, unavailable vehicles,
time zone selection and removal of inaccessible favorites from backups.

Local Python 3.15 results with 530 passing tests covered 95.90% of lines, 89.35% of branches and 94.56% combined.

### Block C · v1.10.13

Failure tests cover malformed API data, retries after uncertain writes,
revoked access, delivery conflicts and damaged SQLite state. Run
`bash .github/scripts/check-legacy.sh` to repeat both legacy round trips.

Local Python 3.15 results with 559 passing tests covered 97.86% of lines, 93.98% of branches and 97.07% combined.

### Block D · v1.10.18

Generated examples check exact costs by currency, charge intervals and CSV
escaping. Boundary tests exercise leap dates, DST, document limits, long
messages, restart prompts and command-line exits. Both downloaded reports
from [CI](https://github.com/alexalexandrow/lubelogger-telegram-bot/actions/runs/49129916833)
show zero missed statements and branches. The four baseline exclusions are
unchanged. Python 3.11 counts 3,250 statements and 3.15 counts 3,226.

Local Python 3.15 results with 595 passing tests covered 100.00% of lines, 100.00% of branches and 100.00% combined.
