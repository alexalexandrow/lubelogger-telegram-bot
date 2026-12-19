#!/usr/bin/env bash
set -euo pipefail
case $(uname -m) in
  x86_64)
    platform=64bit
    checksum=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6 ;;
  aarch64)
    platform=ARM64
    checksum=fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595 ;;
  *) echo "Unsupported runner architecture" >&2; exit 1 ;;
esac
curl -fsSL --retry 3 "https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-$platform.tar.gz" -o "$RUNNER_TEMP/trivy.tar.gz"
echo "$checksum  $RUNNER_TEMP/trivy.tar.gz" | sha256sum -c -
tar -xzf "$RUNNER_TEMP/trivy.tar.gz" -C "$RUNNER_TEMP" trivy
