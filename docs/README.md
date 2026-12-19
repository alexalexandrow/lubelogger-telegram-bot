# OdoBot documentation

Start with the [first run](quick-start.md) if you have Docker and a working
LubeLogger server. For an existing installation, [back up](backup-restore.md)
before changing the image or storage.

## Install and operate

| Task | Guide |
| --- | --- |
| Connect an existing server or deploy both services | [Docker Compose](installation/docker.md) |
| Use a NAS dataset | [TrueNAS SCALE](installation/truenas-scale.md) · [HexOS](installation/hexos.md) |
| Configure access, credentials, time zone and units | [Configuration](configuration.md) |
| Understand what leaves the host | [Privacy and retention](privacy.md) |
| Verify container contents and runtime choices | [Container maintenance](container-maintenance.md) |
| Diagnose problems | [FAQ](faq.md) · [Troubleshooting](troubleshooting.md) |
| Recover a database | [Backup and restore](backup-restore.md) |

## Use the bot

- [Commands and examples](commands.md) covers private chats, groups and reports.
- [Language matrix](localization.md) explains language selection and regional formats.
- [Record corrections](record-corrections.md) explains how to check a saved entry.
- [Reminder API](reminder-api.md) and [integration decisions](integrations.md) describe server behavior and limitations.

## Develop and release

- [Contribution guide](../CONTRIBUTING.md) and [architecture](architecture.md)
- [Testing and coverage](testing.md) and [security reporting](../SECURITY.md)
- [Release readiness](release-readiness.md) and [release recovery](release-recovery.md)
- [License review](license-audit.md), [notices](../THIRD_PARTY_NOTICES.md) and [branding](../BRANDING.md)
- [Roadmap](../ROADMAP.md) and [changelog](../CHANGELOG.md)

## Evaluate the TrueNAS draft

Use the [NAS acceptance worksheet](nas-acceptance.md) to record new live results.

Use the [catalog review](truenas-catalog-review.md) for design context and
the [draft package](../catalog/README.md) to reproduce validation.
Read the [platform test record](platform-regression.md) before a
[Custom App migration rehearsal](installation/custom-app-migration.md).
The supported installation path remains Custom App while review is pending.
