# Docker lab

Take a configuration backup before upgrading. [Home Assistant](INTEGRATIONS.md) · [Smart Live](SMART-LIVE.md) · [Camera, retention and video archives](OPERATIONS.md)

Use Debian/Ubuntu with Docker Engine and Compose v2. Create a dedicated recording directory on a mounted writable filesystem and two private files for Viewer and Admin. The Admin password is required. An empty Viewer file still uses Basic Auth with username `viewer` and a blank password. Assign their absolute paths to RECORDINGS_DIR, VIEWER_PASSWORD_FILE and ADMIN_PASSWORD_FILE. Use an IANA timezone in TZ. Run from the repository root:

```bash
docker compose -f deploy/docker/compose.yaml config --quiet
docker compose -f deploy/docker/compose.yaml up -d --build
docker compose -f deploy/docker/compose.yaml ps
```

Open http://localhost:8088 and sign in as viewer. Use Admin Login for changes. /data is a named volume containing registry, service configuration, password hash, modes, event settings and quota. The recording bind is separate. Runtime cache, process locks and rotated process logs live under /run. Persistent state requires a verified writable mount. The startup policy rejects overlay, tmpfs and missing mounts.

WebRTC is enabled and Compose publishes UDP 8189 on the same address as the Web UI. For LAN or VPN access, set `NVR_BIND_IP` to the Docker host's reachable IPv4 address before bringing the service up. `NVR_WEBRTC_HOSTS` can override the list of advertised IPv4 addresses. Use [Smart Live](SMART-LIVE.md) to configure more than one network.

Use /nvr/live-health for backend liveness, /nvr/ready for Control API plus safe storage, /nvr/health for storageOK and /nvr/status for individual cameras. Stop the app before copying the config volume to encrypted backup storage. Preserve the same volume name across upgrades. Roll back using the previous image digest and its matching configuration backup. Keep recording data mounted separately. Avoid compose down -v when preserving configuration.

The local Compose configuration builds from source. For a published image, use the version tag or digest of `ghcr.io/binhtph/mini-nvr` from the release. Set the `nvr` service image, pull it and run `docker compose up -d --no-build` with the same Compose files, project name, configuration volume and recording bind. [Releases](https://github.com/binhtph/mini-nvr/releases)

Run `deploy/docker/smoke.sh` only in an isolated Linux Docker lab with a locally built `mini-nvr:docker` image.
