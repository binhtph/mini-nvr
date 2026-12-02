# Docker lab

Use Debian/Ubuntu with Docker Engine and Compose v2. Create a dedicated recording directory on a mounted writable filesystem and two private files containing separate viewer and administrator passwords (10–256 characters). Assign their absolute paths to RECORDINGS_DIR, VIEWER_PASSWORD_FILE and ADMIN_PASSWORD_FILE. Use an IANA timezone in TZ. Run from the repository root:

```bash
docker compose -f deploy/docker/compose.yaml config --quiet
docker compose -f deploy/docker/compose.yaml up -d --build
docker compose -f deploy/docker/compose.yaml ps
```

Open http://localhost:8088 and sign in as viewer. Use Admin Login for changes. /data is a named volume containing registry, service configuration, password hash, modes, event settings and quota. The recording bind is separate. Runtime cache, process locks and rotated process logs live under /run. Persistent state requires a verified writable mount. The startup policy rejects overlay, tmpfs and missing mounts.

Use /nvr/live-health for backend liveness, /nvr/ready for Control API plus safe storage, /nvr/health for storageOK and /nvr/status for individual cameras. Stop the app before copying the config volume to encrypted backup storage. Preserve the same volume name across upgrades. Roll back using the previous image digest and its matching configuration backup. Keep recording data mounted separately. Avoid compose down -v when preserving configuration.

The local Compose configuration builds from source. For the stable image, pull `ghcr.io/binhtph/mini-nvr:2.9.0` and set the `nvr` service image to that reference or the corresponding digest. Run `docker compose up -d --no-build` with the same Compose files, project name, configuration volume and recording bind. The release includes the published digests for both targets. [Release v2.9.0](https://github.com/binhtph/mini-nvr/releases/tag/v2.9.0)

Run `deploy/docker/smoke.sh` only in an isolated Linux Docker lab with a locally built `mini-nvr:docker` image.
