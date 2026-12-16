# Catalog media

Use these files for the eventual Community application review. The examples
show bot replies with fictional data in English, Russian and Latvian.
The chat examples are illustrations. The console capture comes
from the [TrueNAS lab](../../docs/platform-regression.md).

| File | Dimensions | Purpose |
| --- | --- | --- |
| [Project icon](../../assets/icon.png) | 1254 × 1254 | Square PNG for the catalog reviewer |
| [Two language profiles](languages.png) | 1280 × 800 | Russian and Latvian responses to the same query |
| [Log a fill-up](records.png) | 1280 × 800 | Fuel entry and mileage confirmation |
| [Offline queue](queue.png) | 1280 × 800 | Local delivery queue and server status |
| [TrueNAS lab](truenas-lab.png) | 1280 × 800 | Console capture after Host Path and ixVolume redeployment |

Run `node catalog/media/render.mjs` with uv, Chromium and Noto fonts available
to regenerate the examples. Pass `languages` to render only the localized view. The script uses the icon,
English templates and the Python display formatters. It uses a temporary browser profile.

Attach the images or link to a reviewed commit in the future submission.
Use the final CDN URLs supplied by the catalog reviewer. Keep private
messages, account names, server addresses and tokens out of all captures.
