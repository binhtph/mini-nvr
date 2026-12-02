# Workflows

Regression runs Linux engine, CLI, shell and Chromium fixtures. Test platform images uses native AMD64 and ARM64 runners to build both targets and run container smoke checks. Pull requests have read-only contents access. Check runner availability and billing in repository settings before executing.

After candidate push is approved, use Actions → Test platform images → Run workflow for the feature branch. The equivalent PowerShell/Bash command is `gh workflow run build-images.yml --ref feature/multi-platform-ha-app` after this workflow is available on the default branch. A pull request also triggers tests. Inspect each architecture independently. Use the HAOS lab acceptance steps in HOME-ASSISTANT.md before enabling the catalog manifest.

Publish reviewed candidate is tag-triggered and depends on regression and native builds. Configure the release environment with reviewer protection before use. Package write is limited to the release job. Verify GHCR package visibility and anonymous pull for each version. A private package requires registry credentials available to Supervisor. Public visibility is the simplest distribution option.

For subsequent catalog updates, the optional catalog-pr workflow accepts a published version, verifies both manifest architectures and proposes a one-file PR in ha-addons. It requires approval on the catalog-review environment and a scoped HA_ADDONS_PR_TOKEN with contents/PR write for that repository. Use the manual review procedure if no such credential has been provisioned.
