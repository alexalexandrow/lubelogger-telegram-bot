# Security policy

## Report a vulnerability privately

[Open a private vulnerability report](https://github.com/alexalexandrow/lubelogger-telegram-bot/security/advisories/new)
in this repository. Sign in to GitHub if prompted. You can also use
**Security → Report a vulnerability**. Keep details in the private report
until a fix or disclosure plan is agreed. Public issues, pull requests and
discussions are unsuitable for confidential reports.

Include the following information when available.

- The affected release tag or image digest, platform and deployment method.
- What you expected, what happened and who or what could be affected.
- The minimum steps to reproduce in your own test environment using synthetic
  data. Mention whether the issue occurs in a private chat or group.
- Relevant log excerpts with secrets, hostnames, IDs and vehicle data removed.

Never attach a live token, API key, password, populated YAML, environment file,
SQLite database or unredacted screenshot. Use the private thread for follow-up.
For help with setup, use the [installation guides](README.md#installation).

## Supported versions

Security fixes target the [latest stable release](https://github.com/alexalexandrow/lubelogger-telegram-bot/releases/latest)
of this independently maintained fork. Older tags remain available for rollback.
There is no separate backport schedule. If you found an issue on an older
version, include that version in the report even if you cannot test an upgrade.

## If a credential was exposed

1. Stop the affected bot. Replace the Telegram bot token through
   [BotFather](https://core.telegram.org/bots/features/) and revoke exposed
   LubeLogger API keys or change affected passwords as appropriate.
2. Update the private deployment configuration and restart one instance.
   Verify the allowlists, recent vehicle history, `/status` and `/queue`.
3. Remove exposed copies where possible, including logs and shared files.
   Deleting a message or commit alone cannot invalidate a credential.
   If the bot itself caused the exposure, submit a redacted private report.

## Deployment checklist

- Keep the bot token and server credentials out of Git. Restrict access to
  the NAS management interface, backups and any file containing secrets.
- Use only the required LubeLogger permissions. Use HTTPS with a trusted
  certificate when crossing networks. Telegram polling needs no inbound port.
- Use explicit `ALLOWED_USER_IDS`. For private use set `GROUP_MODE=disabled`.
  For shared use restrict `ALLOWED_CHAT_IDS` and review [family and vehicle rules](docs/configuration.md#family-and-vehicle-access).
  Anyone in a group can see replies. Protect local drafts, exports and backups.
- Keep the non-root container, read-only root filesystem and temporary
  writable `/tmp`. Restrict access to `/data`, which contains user preferences
  and queued vehicle records. Back up the entire dataset before upgrades.
- Pin a release tag in Compose. For offline installation, check the archive
  against `SHA256SUMS` from the same release before importing it.
