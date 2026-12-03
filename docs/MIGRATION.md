# Migration and rollback

The v2.9.2-rc.1 candidate uses opt-in settings. Upgrade in a lab with a pre-upgrade snapshot. [Home Assistant](INTEGRATIONS.md) · [Smart Live](SMART-LIVE.md) · [Camera, retention and video archives](OPERATIONS.md)

Standalone continues to use fresh-install.sh on a dedicated new host, install.sh --project-dir for upgrade, and the installed backend/rollback.sh with the exact snapshot. See DEPLOYMENT.md. uninstall.sh removes verified registrations; review its prompts and preserve recordings.

Create an encrypted configuration export, save the source version and test restoration on a separate instance. Create empty persistent config storage and a dedicated recording mount on the new deployment. Import via the existing Admin workflow and verify imported sources, modes, timezone, quotas and secrets. Never let two instances clean or write the same recording root. Preserve originals until Playback and Storage Guard pass. Roll back by stopping the new instance and restoring the previous app/configuration pair.
