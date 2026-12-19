# Cross-repository release

1. Open a source PR and compare VERSION, Header/Footer and the intended image tags. Check regression, two native builds, Docker recreate and the container Ingress fixture.
2. After CI and review, merge through the repo rules and create a matching new v-prefixed tag. GitHub Actions builds and pushes both architecture manifests with provenance and SBOM.
3. Verify the manifest and anonymous pulls for both architectures of the Docker, HA App and Standalone recorder images. The recorder tag is `ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.1`. The release job checks the recorder binary against each embedded binary. Give changed recorder builds a new suffix, never replace an existing recorder tag. Record immutable digests. The release workflow creates a draft after these checks. Keep previous images available for rollback.
4. Install the exact App image in an isolated HAOS lab and complete Ingress, recording and Supervisor backup/restore checks. The test uses `deploy/haos/catalog.yaml` as the candidate manifest. Once HAOS smoke passes, open a separate ha-addons PR to sync `mini-nvr/config.yaml` with that manifest. Run the catalog validator and follow repo review rules.
5. Refresh the HA store. Verify the displayed version, new install, upgrade, and rollback from backup. Publish the reviewed GitHub draft release according to acceptance status. No cross-repository write token is needed for manual PRs.

## Build an auditable ZIP

Run from a clean checkout with Git and Python 3. Use a fresh output directory outside runtime data.

```bash
git status --short
python3 deploy/release/package.py --output-dir artifacts/package
(cd artifacts/package && sha256sum --strict -c SHA256SUMS)
```

The packager archives only the selected Git commit. It rejects tracked runtime data, caches, logs, old bundles, recordings and private environment files, checks the ZIP against the Git tree, and verifies the UI version and checksums. The release workflow uses the same command. Review staged changes for RTSP credentials, secrets and machine-specific data before pushing. Tests, sample inputs, workflows and changelog remain in the ZIP.

Keep existing local backups, logs and recordings outside the committed tree. Backup and restore acceptance on a clean HAOS VM records the Supervisor version, architecture, source and restored image digest, and proof that a missing local image was pulled. Record a missed mandatory check as **NOT RUN** and keep the handoff in candidate status until it is verified.

## Repeat the Supervisor gate

Use an isolated AMD64 Linux lab with KVM, Docker Engine, QEMU, OVMF, FFmpeg, jq, curl, mtools, dosfstools, SSH and Python 3 with python3-websocket. Install Playwright and its Chromium browser in a lab virtual environment. Allow two 3 GiB guests, space for both virtual disks and network access to the HAOS release and App images. Run from the checkout whose VERSION matches the staged image. The commands expect the invoking lab account to have access to Docker and KVM.

```bash
export RUNNER_TEMP="$(mktemp -d)" GITHUB_RUN_ID="local-$$"
export NVR_HA_VERSION="$(cat VERSION)"
export NVR_BROWSER_PYTHON="/path/to/playwright-venv/bin/python"
export NVR_DIGEST_FILE="$RUNNER_TEMP/ha-image.digest"
docker buildx imagetools inspect "ghcr.io/binhtph/mini-nvr-ha:$NVR_HA_VERSION" |
  awk '$1 == "Digest:" {print $2; exit}' > "$NVR_DIGEST_FILE"
bash deploy/haos/lifecycle.sh
```

Compare the recorded digest with the release image manifest. The fixture installs the previous version from a local test catalog, upgrades it, signs in through HA, and restores an App-only backup on a second pristine VM. It checks old clip absence and reattachment, new recordings, gallery, full backup with Media, rollback and read-only media. With a matching catalog that supports `recording_storage`, it also checks sidebar access for a regular HA user, SD and EVENT HD on a separate Media disk, playback after reboot, mount loss during recording, rejected deletion and return to the default library. The disk fixture uses `sfdisk` and `mkfs.ext4`. The browser check needs the virtual environment above. Verify the published catalog separately after its narrow PR passes. Store only redacted results in Git. The private lab directory holds disposable guest disks, credentials and backups.
