# Cross-repository release

1. Open a source PR and compare VERSION, Header/Footer and the intended image tags. Check regression, two native builds, Docker recreate and the container Ingress fixture.
2. After CI and review, merge through the repo rules and create a matching new v-prefixed tag. GitHub Actions builds and pushes both architecture manifests with provenance and SBOM.
3. Verify the manifest and anonymous pulls for both architectures. Record immutable digests. The release workflow creates a draft after these checks. Keep previous images available for rollback.
4. Install the exact App image on HAOS lab and complete Ingress, recording and Supervisor backup/restore checks. Once HAOS smoke passes, open a separate ha-addons PR to promote mini-nvr/config.yaml.in to config.yaml with the tested version. Run the catalog validator and follow repo review rules.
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
