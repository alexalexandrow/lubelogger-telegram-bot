# LubeLogger Telegram Bot roadmap

**Released through [v1.1.14](https://github.com/alexalexandrow/lubelogger-telegram-bot/releases/tag/v1.1.14).**
The next proposed milestone is safe SQLite upgrades. The
[changelog](CHANGELOG.md) records shipped changes. Future versions below
are planning targets and may move as we test them.

## v1.1.x · Reliability and independent releases

| Shipped | Outcome |
| --- | --- |
| v1.1.0 | Built-in group controls, queue reconciliation, retention, time zones and Docker health checks |
| v1.1.1–3 | Changelog, project identity and issue forms |
| v1.1.4–6 | Dependabot, Gitleaks and Trivy |
| v1.1.6.1–2 | Dependency compatibility checks and CI updates |
| v1.1.7–9 | GitHub Releases, verified AMD64 and ARM64 archives and a tested Custom App template |
| v1.1.9.1 | Narrow HTTPX compatibility exception for Dependabot |
| v1.1.10–14 | TrueNAS and HexOS guides, documentation cleanup and checks, private security reporting |

**Field verification still open.** The Compose tests exercise storage and health
checks. A fresh installation, upgrade and rollback through the TrueNAS and
HexOS interfaces still need confirmation on a test NAS.

## v1.2.x · Everyday use

Each row describes a proposed release and how to check it. Keep existing
one-line commands usable and apply the same authorization rules to buttons.

| Target | Deliverable | Acceptance check |
| --- | --- | --- |
| 1.2.0 | Versioned SQLite migrations | Upgrade a populated 1.1 database twice, preserve queue and preferences, and test rollback with an older writer. |
| 1.2.1 | Russian and a shared language registry | Select Russian, complete a fill-up and verify all locale keys and placeholders. |
| 1.2.2 | Latvian | Complete guided entry in Latvian, including typed yes/no answers. |
| 1.2.3 | Telegram language detection | Use the Telegram locale on first use and preserve explicit choices after restart. |
| 1.2.4 | Regional display formats | Test dates, decimal separators and currency display without changing stored values. |
| 1.2.5 | Telegram command list | Generate localized commands from the same catalog as help. |
| 1.2.6 | Private chat menu | Open each main action without typing a command. |
| 1.2.7 | Vehicle overview | Show the selected vehicle, last reading and fill-up, including empty states. |
| 1.2.8 | Quick actions | Start fuel, service or mileage entry for the selected vehicle. |
| 1.2.9 | Navigation | Back and cancel leave no stale draft for the next command. |
| 1.2.10 | Record preview | Display vehicle, units, date and amounts before a guided write. |
| 1.2.11 | Confirmation | Only the initiating user can submit a draft. Duplicate taps produce at most one submission. |
| 1.2.12 | Edit a draft | Change one field, validate it and return to the updated preview. |
| 1.2.13 | Mileage warning | Flag a lower reading while allowing historical entries or odometer replacement. |
| 1.2.14 | Suggested defaults | Let the user review and replace suggestions before saving. |
| 1.2.15 | Duplicate warning | Warn about a matching record and distinguish a retry from an intentional repeat. |
| 1.2.16 | Settings menu | Show the effective settings and their scope. |
| 1.2.17 | Personal preferences | Two users can change preferences independently across restarts. |
| 1.2.18 | Confirmation preferences | Test both guided and one-line entry with each confirmation setting. |
| 1.2.19 | Favorite vehicle | Keep a default vehicle separate from a temporary selection. |
| 1.2.20 | Regression checks and guides | Exercise four languages, private and group use, offline delivery and upgrade from 1.1. |

Editing or undoing an already submitted record remains an investigation.
Check API support, ownership and recovery from uncertain writes before offering it.

## TrueNAS Community catalog · Separate proposal

[Read the integration review](docs/truenas-catalog-review.md).
Custom App installation remains available. Catalog inclusion depends on
TrueNAS review and has no assigned bot version.

- [ ] Discuss an App Request and agree on a credential-free CI approach.
- [ ] Test storage under both UIDs, release recovery and the rendered template.
- [ ] Verify installation, migration and rollback on a disposable NAS.
- [ ] Submit a catalog PR after review and document installation after acceptance.

## v1.3.x · Vehicle history and costs

- [ ] Start with read-only history, date filters and totals for one vehicle.
- [ ] Validate consumption calculations against full tanks, missed fill-ups,
  incomplete periods and distance units before adding charts.
- [ ] Explore monthly reports, comparisons and private CSV exports. Keep
  vehicles with incompatible currencies or units separate.

## v1.4.x · Reminders

- [ ] Check which reminders and completion events the server API exposes.
- [ ] Add opt-in time and mileage reminders with time zones, snooze and
  duplicate suppression after restarts.
- [ ] Evaluate monthly summaries and outage notices with quiet hours.

## v2 options · Receipt entry

Evaluate these alternatives on the same anonymized set of receipts.
Measure accuracy by field, response time, memory use and manual corrections.

| Option | Benefit | Cost or limitation |
| --- | --- | --- |
| Local OCR on the NAS | Avoids an additional cloud processor after Telegram | CPU, memory and language packs |
| Optional self-hosted OCR service | Moves recognition off a small NAS | A second service and its access controls |
| Opt-in hosted recognition | Lower local compute requirements | External data transfer, retention terms and fees |

Keep manual entry available. Show extracted values for correction, ask for
missing mileage and require explicit confirmation before writing. Decide how
images are deleted and disclose where they travel before selecting a backend.

## Keeping this plan current

Update the roadmap in the same change that delivers a milestone. Record the
actual version, link to the release once published and keep unfinished checks
visible. Record changes in scope here and implementation details in the changelog.
Review Dependabot results at the end of each block.
