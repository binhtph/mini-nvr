# Cross-repository release

1. Open a source PR and compare VERSION, Header/Footer and the intended image tags. Check regression, two native builds, Docker recreate and the container Ingress fixture.
2. After CI and review, merge through the repo rules and create a matching new v-prefixed tag. GitHub Actions builds and pushes both architecture manifests with provenance and SBOM.
3. Verify the manifest and anonymous pulls for both architectures. Record immutable digests. The release workflow creates a draft after these checks. Keep previous images available for rollback.
4. Install the exact App image on HAOS lab and complete Ingress, recording and Supervisor backup/restore checks. Once HAOS smoke passes, open a separate ha-addons PR to promote mini-nvr/config.yaml.in to config.yaml with the tested version. Run the catalog validator and follow repo review rules.
5. Refresh the HA store. Verify the displayed version, new install, upgrade, and rollback from backup. Publish the reviewed GitHub draft release according to acceptance status. No cross-repository write token is needed for manual PRs.
