# Contributing to OdoBot

Use the [documentation index](docs/README.md) to find the guides affected by your change.

Check the [roadmap](ROADMAP.md) and [existing issues](https://github.com/alexalexandrow/odobot/issues)
before starting. Report suspected security problems through the
[private security process](SECURITY.md). Keep tokens, personal records,
screenshots of real vehicles and database copies out of issues and fixtures.

## Make a focused change

1. Branch from `main`. Read the [architecture guide](docs/architecture.md)
   for the relevant handler, service and storage boundaries.
2. Add a regression test with synthetic data. Use the local Telegram
   transport for command routing. Check denied users and group behavior.
3. For interface changes update both locales, examples and the command
   catalog. For schema changes test upgrade, rollback and restore.
4. Describe observable changes under Unreleased in the [changelog](CHANGELOG.md).
   Include any migration steps and compatibility risks in the pull request.
5. Contribute work you can share under [AGPL-3.0-only](LICENSE). Identify
   imported work and retain [third-party notices](THIRD_PARTY_NOTICES.md).

## Check locally

Use Python 3.11 or 3.15 and uv. Run these commands from a clean checkout.

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest --cov=bot --cov-branch --cov-fail-under=100
bash .github/scripts/check-docs.sh
```

The Markdown check uses Linux x86_64. The [testing guide](docs/testing.md)
covers changed lines, branches and mutation testing. For storage changes,
fetch historical tags and run `bash .github/scripts/check-legacy.sh`.
Use a disposable dataset for integration tests.

## Review and release

Include the issue, expected outcome, tests run and any unverified platforms.
Avoid unrelated dependency or formatting changes. Maintainers follow the
[release checklist](README.md#maintainer-releases), check both image
architectures, verify the source download and review Dependabot feedback.
Use [release recovery](docs/release-recovery.md) for a partial publication.
