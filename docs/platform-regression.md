# TrueNAS platform regression record

This is historical evidence for the versions listed below. For current installation
steps use the [Custom App guide](installation/truenas-scale.md). A new release
needs its own [live acceptance record](nas-acceptance.md) before catalog submission.

On 2026-12-12 an isolated AMD64 VM running TrueNAS SCALE 25.10.8,
Docker 28.3.1 and Compose 2.38.1 exercised the Custom App transition.
The VM used a 24 GiB boot disk, a 16 GiB disposable ZFS pool and no
external network. All values and records were synthetic.

![TrueNAS console after both applications were recreated](../catalog/media/truenas-lab.png)

## Test boundaries

The TrueNAS middleware installed and managed the applications via
`midclt`. The catalog was a local copy built with the TrueNAS publishing
tools. The test copy used locally loaded images and forced the offline CI
command. The Custom App also used the offline command and a private
diagnostic health check. These overrides prevented Telegram polling.
No public listing or production dataset was involved.

| Check | Result |
| --- | --- |
| Original Custom App | v1.2.16 started healthy as 10001:10001 on a dedicated host path. |
| Stopped copy | The original and its ZFS snapshot clone had identical database checksums. |
| Catalog migration | The v1.2.17 comparison command matched preferences and queue data. The local catalog app mounted the clone as 10001:10001. |
| Fresh installation | TrueNAS provisioned an ixVolume under the app mounts dataset. The permissions helper completed and the bot wrote as 568:568. |
| Recreation | Both container IDs changed after redeployment. Both diagnostics recovered and each database retained its own fingerprint. The polling check returned 1. |
| Rollback | After stopping both catalog apps the original Custom App started healthy. Vehicle 42, Italian and the sent, pending and failed records with retry counts 0, 1 and 2 were intact. |

## Repeat the checks

1. On a disposable test NAS, install the old Custom App with synthetic
   values and the offline command. Seed a vehicle choice, language and three
   queue states. Stop the app before cloning the dataset.
2. Follow the [migration procedure](installation/custom-app-migration.md)
   using a locally staged catalog package and the offline test command.
   Compare the original with the clone before starting the new instance.
3. Separately create a fresh ixVolume installation. Write a new fixture
   in that dataset. Record the identity, mount source and logical fingerprint
   of each app. Redeploy both and compare each result with its own baseline.
4. Stop the test apps, compare the stopped copies again and start the original
   with the original dataset. Confirm the vehicle, language and retry counts.

The [release test](../.github/scripts/test-platform.sh) automates the two
rendered Compose cases on Linux AMD64 with temporary directories. It checks
the permissions helper, recreation, independent health signals and rollback.
TrueNAS itself provisions the ixVolume only in the NAS exercise.

Still pending before submission are the graphical installation flow,
a live private Telegram exchange with a disposable LubeLogger server,
NFSv4 ACL inheritance and independent HexOS verification.
