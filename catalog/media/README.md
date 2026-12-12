# Catalog media

Use these files for the eventual Community application review. The examples
show bot replies with fictional data, rendered from the English locale.
They are illustrations. Platform screenshots still require a test installation.

| File | Dimensions | Purpose |
| --- | --- | --- |
| [Project icon](../../assets/icon.png) | 1254 × 1254 | Square PNG for the catalog reviewer |
| [Log a fill-up](records.png) | 1280 × 800 | Fuel entry and mileage confirmation |
| [Offline queue](queue.png) | 1280 × 800 | Local delivery queue and server status |

Run `node catalog/media/render.mjs` with Chromium and Noto fonts available
to regenerate the two examples. The script reads only the project icon and
English message templates. It uses a temporary browser profile.

Attach the images or link to a reviewed commit in the future submission.
Use the final CDN URLs supplied by the catalog reviewer. Keep private
messages, account names, server addresses and tokens out of all captures.
