# Mini NVR · Runtime architecture

[Install](docs/INSTALL.en.md) · [Cài đặt](docs/INSTALL.vi.md) · [Script reference](docs/SCRIPTS.md) · [Release gates](docs/RELEASE-PROCESS.md)

All deployments use the same Web UI, Python backend, recording and event engines, Storage Guard and MediaMTX 1.22.1-nvr.1 target built from the [pinned recorder source and patch](deploy/mediamtx/README.md). Mini NVR, the recording engine and Diagnostics have independent versions.

| Component | Standalone | Docker Compose | Home Assistant App |
|---|---|---|---|
| Supervisor | systemd, cron, Docker | Processes inside `nvr` | HA Supervisor and App processes |
| Entry | `camera-webui` Nginx, 8088 | Nginx, 8088 | Ingress 8099, optional 8088 |
| Configuration | `$RT/config`, `$RT/.env`, Web credentials in `$RT/webui` | `/data/config` in named volume, initial secrets from files | `/data/config` and Supervisor options |
| Media | Host directory bound at `/recordings` | Host directory bound at `/recordings` | `/media/mini-nvr` or `/media/camera/mini-nvr`, preserve existing nested library |
| Maintenance | Installer snapshots, age export | Replace image, keep volume and media | Update and restore through Supervisor |
| Monitoring | `mini-nvr.service`, cron, Docker logs | Container health and logs | App log and Supervisor watchdog |

## Data flow

1. Nginx serves `web/index.html`, `nvr.js` and `nvr.css`. It routes API requests to `server.py` and streaming requests to the media service. Keep the backend and MediaMTX control API private. Ingress validates its Supervisor peer. Privileged calls still require Mini NVR Admin, Origin and CSRF checks.
2. MediaMTX serves RTSP, HLS and WebRTC. Browser signaling travels over HTTP, WebRTC media uses UDP 8189. The backend reconciles SD and HD recording modes with event states. Event POST extends recording after motion ends. Live readers and recording can share sources. Software Motion may keep an SD reader to detect new events.
3. Local playback indexes completed recordings. Remote playback uses verified copies. Each backup destination has an independent queue policy and limits. Required copies protect local files until verified. Keep the catalog and its credentials together.
4. Storage Guard checks mount identity, free space and quota before cleanup. On Standalone it checks the running container’s recording bind, defers cleanup during Docker transitions and can attempt bounded API recovery after a successful guard pass. A blocked kernel task needs host investigation. See [operating commands](docs/SCRIPTS.md#api-offline).

## Source map

- `nvr_features/` contains backend modules. `web/` contains the shared UI. `UI-SHA256SUMS` covers the distributed assets.
- `deploy/standalone/` contains installer helpers. `deploy/docker/` supplies container services and integration tests. `deploy/haos/` contains the candidate manifest, OAuth helper and lab fixtures.
- `deploy/release/` packages a Git commit. `.github/workflows/` defines test, image and publication jobs. [Test evidence](TEST-RESULTS.md) separates fixtures from real environments.
