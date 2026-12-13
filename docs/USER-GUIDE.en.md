# Mini NVR v2.9.8 — installation to your first recording

The v2.9.8 integrations are opt-in. Take a snapshot before upgrading. [Home Assistant](INTEGRATIONS.md) · [Smart Live](SMART-LIVE.md) · [Camera, retention and video archives](OPERATIONS.md)

[Feature guide](FEATURES.en.md) · [Tiếng Việt](USER-GUIDE.vi.md) · [README](../README.md) · [Test results](../TEST-RESULTS.md)

This guide covers v2.9.8. Check the acceptance status before choosing a package for a system in use. [Releases](https://github.com/binhtph/mini-nvr/releases)

## Choose a deployment

| Deployment | Requirements | Web UI and data |
| --- | --- | --- |
| Standalone | Linux with systemd, cron, Docker Engine and Compose v2. CI uses Ubuntu 24.04 AMD64. You need sudo, network access to the cameras, and available ports 8554, 8888, 9996, 9997, 8088 and 8091. | `http://<nvr-host>:8088` over a trusted LAN/VPN. Configuration lives in the chosen runtime and video is stored in the recording directory selected during install. |
| Docker Compose | Linux Docker Engine and Compose v2. Image targets are AMD64 and ARM64. Use persistent configuration storage and an existing recording directory on a writable filesystem. | Defaults to `http://127.0.0.1:8088` on the Docker host. `/data` is the configuration volume and `/recordings` is a separate video bind mount. |
| Home Assistant App | Home Assistant with Supervisor and an App Store. The Mini NVR catalog entry is `experimental` and supports AMD64 and ARM64. A standalone Home Assistant Core container has no App Store. | **Open Web UI** through Ingress. App configuration is under `/data`. Fresh installs record to `/media/mini-nvr`; existing configurations using its `recordings` subdirectory continue to use it. |

Test network access to the camera from the host or container that will run Mini NVR. Allow at least 3 GiB free on the root filesystem and 2 GiB free on recording storage, plus room for your quota. Give each instance its own video directory. Use a trusted LAN/VPN or authenticated Ingress for Web UI access.

## 1. Install and sign in

### Standalone

Download the ZIP and `SHA256SUMS` from the same release and run the following in the download directory. Use prerelease packages in a lab.

```bash
sha256sum --strict -c SHA256SUMS
unzip mini-nvr-2.9.8.zip
cd mini-nvr
cat VERSION
```

On Debian or Ubuntu with Docker Engine and Compose v2 already installed, install any missing host tools.

```bash
sudo apt-get install apache2-utils cron curl ffmpeg iproute2 openssl python3 python3-cryptography unzip
docker compose version
RUNTIME_DIR=/opt/mini-nvr
sudo bash fresh-install.sh --project-dir "$RUNTIME_DIR"
```

Choose a new absolute runtime directory outside the extracted ZIP, with no spaces or symlinks. Type `FRESH`, then select an empty recording directory, a hard cap and a retention period. For a separate disk, mount it first and enter an empty directory on it. Set an Admin password. Enter a Viewer password, or leave both Viewer prompts blank for viewing without a login. Skip the DVR preset if you plan to add cameras individually.

FRESH checks the runtime, ports and recording path before installing packages or creating the recording directory. The suggested quota is capped at 1 GiB on the system filesystem and 20 GiB on a separate mount. It reserves 3 GiB on the system filesystem and 2 GiB on a separate recording disk. After `FRESH` confirmation and quota validation, the installer uses APT to install `python3-paho-mqtt` if the system Python cannot import Paho. Ensure that APT can reach its repositories if the package is missing. Enable and configure MQTT Discovery after signing in as Admin. [MQTT setup](INTEGRATIONS.md) FRESH also installs Google Drive, S3 and SMB libraries. Ensure access to APT and PyPI. [Backup destinations](ARCHIVE-STORAGE.en.md)

Open `http://<nvr-host>:8088` in a browser. If you set a Viewer password, use it with the username `viewer` in the browser sign-in prompt. A blank Viewer configuration opens the viewer directly and is preserved on upgrade. Select **Admin Login** in the top bar and enter the Mini NVR Admin password to make changes.

In **System → General Settings**, use **Change Viewer password** and **Save** while signed in as Admin. The Standalone Viewer can be switched to or from viewing without a login there.

### Docker Compose

Extract the checksum-verified ZIP or check out the exact commit. Prepare two private files outside the checkout. The Admin password is required. An empty Viewer file keeps Basic Auth with the username `viewer` and a blank password. Restrict file access and replace these example paths with your own. A Viewer password saved in General Settings takes precedence over the initial Docker secret or Home Assistant direct-access option. Use the same Compose project name when restarting or upgrading.

```bash
export RECORDINGS_DIR=/mnt/nvr-media/recordings
export ADMIN_PASSWORD_FILE=/secure/mini-nvr/admin_password
export VIEWER_PASSWORD_FILE=/secure/mini-nvr/viewer_password
export TZ=Asia/Ho_Chi_Minh
test -d "$RECORDINGS_DIR"
docker compose -p mini-nvr -f deploy/docker/compose.yaml config --quiet
docker compose -p mini-nvr -f deploy/docker/compose.yaml up -d --build
docker compose -p mini-nvr -f deploy/docker/compose.yaml ps
```

Sign in as `viewer` at `http://127.0.0.1:8088` and then choose **Admin Login**. To use a release image, set the `nvr` service `image` to the release tag or digest, pull it and use `up -d --no-build` with the same project and volumes. [Docker guide](DOCKER.md)

### Home Assistant App

1. In **Settings → Apps → App Store → Repositories**, add the catalog repository and refresh the store. Select **Mini NVR** and check the catalog version before selecting **Install**. [Catalog](https://github.com/binhtph/ha-addons/tree/main/mini-nvr)
2. In the App **Configuration**, set a nonempty `admin_password`, a `quota_gib` appropriate for the available space, and an IANA `timezone` if needed. Keep `direct_web: false` for Ingress and leave `viewer_password` unset.
3. Select **Start**, optionally enable **Show in sidebar**, and select **Open Web UI**. Your Home Assistant session grants viewer access through Ingress. Use Mini NVR **Admin Login** to add cameras and change recording modes.

The catalog and Supervisor tests are tracked per version. If the handoff version is pending in the catalog, use the candidate in an isolated lab as described in the technical guide. [Home Assistant guide](HOME-ASSISTANT.md)

Under **System → General Settings → Admin idle timeout**, choose 30, 60 (default), 90 minutes or **No idle lock**, then select **Save**. This server setting applies to Admin sessions. Automatic page refreshes do not extend the idle window. Sign-in still expires after at most 8 hours.

## 2. Add a camera and check Live View

1. Open **Configuration → Camera → Add Camera**. Enter a name and channel. Enter the **SD** and **HD** RTSP URLs for the camera. This Hikvision-style example uses substream `102` and mainstream `101` on channel 1.

   - SD `rtsp://camera.example.invalid:554/Streaming/Channels/102`
   - HD `rtsp://camera.example.invalid:554/Streaming/Channels/101`

   Replace the hostname and paths with the camera's values. For cameras requiring authentication, enter the username and password in the URL in the Mini NVR Admin field. Percent-encode reserved characters in credentials, such as `@` as `%40`. Keep full URLs out of documentation, screenshots, Git and reports.

2. Start in **OFF / On Demand**, select **Add camera** and confirm. **OFF** still permits Live View. Note the assigned ID, such as `cam01`, for Playback and event mapping.
3. Open **Live View**, select the camera and check SD, then HD. Confirm a rendered picture and HLS status. An OnDemand stream can show IDLE until opened. Use **VI / EN** beside the theme button to change languages.

## 3. Start recording and play your first clip

1. Under **Recording → Recording Management**, select **SD** for the camera, choose **Apply** and confirm as Admin when prompted. The UI should show `REC SD` while SD is recording. Check that **Storage** shows the recording mount is available.
2. For continuous SD and event-triggered HD, use **Unified Event Recording** in the same tab. Create a **Software Motion** source, map the actual camera ID as in `cam01=SD`, enable and save it. Check provider readiness (`EVT RDY`), then choose **SD + Event HD** (`SD_EVENT_HD`). Check both recorders during an event. Choose **Event HD** (`EVENT_HD`) if you only need event-triggered HD. An unavailable provider can fall back to SD recording.

   Under **Live View → Advanced filters**, use **Keep HD connected while viewing** to keep the source connected through POST for visible HD tiles in **SD + Event HD** mode. The switch defaults to on and is saved in the browser. Mini NVR releases the hold when you switch to SD, stop Live View, leave the page, or hide the tab. After a sudden disconnect, the hold expires within 35 seconds of the last renewal. The source stays connected while another viewer holds the same stream. HD recording still stops at the end of POST, and SD keeps recording while storage is safe.
3. Wait for the first segment to close, usually about one minute. If it is **Pending**, wait and refresh the timeline. Open **Playback**, choose the camera, date and time, then choose **SD** for the continuous recording or **HD** for an event clip. Select a ready segment on the timeline or in the segment list. Use **MP4 Range** for the original segment or **Play HLS** to play across segments.
4. Use the download button for the selected segment on the Playback page. Choose **Download MP4 + AAC (compatible)** if you need audio remuxed to AAC. Open the downloaded file to check it. **Auto** chooses HD where a recording covers the requested time and uses SD for the remaining intervals.

## Quota and retention

Open **Storage** to view available capacity, estimated retention and safety limits. Set the total soft quota and individual camera quotas under **Recording quota · Edit limits**, then choose **Apply quota** in an Admin session. A per-camera value of `0` removes that camera's individual limit. The total quota still covers SD and HD together. Lowering the quota can make cleanup remove older recordings.

Standalone prompts for a hard cap and maximum age at first install. The default maximum age is 30 minutes on the root filesystem and 48 hours with a separate mount. Docker and the App use quotas and Storage Guard; their MediaMTX template sets `recordDeleteAfter: 0s`. The App uses `quota_gib` as its hard cap. Actual retention depends on available space, bitrate, quotas and configured maximum age. Back up important clips outside the recording directory.

## Resume, upgrade and roll back

- **Resume Standalone.** Keep the runtime and recordings. From the matching extracted release, run `sudo bash resume-install.sh --project-dir "$RUNTIME_DIR"` and type `RESUME` if the required runtime files already exist. If a marker or configuration file is missing, recover from backup or inspect the partial install before choosing a new empty directory.
- **Upgrade Standalone from v2.9.6 or v2.8.3.1.** Make an off-host backup and check the mount, bind, running version and space. Run `sudo bash install.sh --project-dir "$RUNTIME_DIR"` from the new checksum-verified ZIP. The installer keeps MediaMTX running while it updates the backend and Web UI and creates a snapshot. Note the displayed `Backup:` path. Check the Header/Footer, Quick Diagnostics, live view, recording and Playback after the upgrade.
- **Roll back Standalone.** Select the snapshot from that upgrade. Check its `VERSION` and run `sudo bash "$RUNTIME_DIR/backend/rollback.sh" "$SNAPSHOT_DIR"`. The snapshot restores the listed files and settings. Deleted video requires a separate backup. [Deployment and rollback details](../DEPLOYMENT.md)
- **Docker.** Stop the instance before backing up `/data`. Keep the Compose project, volume and video path when changing the image. To roll back, stop the new version, restore the corresponding configuration backup and start the previous pinned image. Check `ps`, live view, recording and Playback.
- **Home Assistant.** Create a Mini NVR App-only backup before updating. After the update, check the version, Ingress, provider readiness, SD/EVENT HD and Playback. To roll back, open **Settings → System → Backups** and restore the App from the matching backup while the previous image is still available. [Home Assistant backups](https://www.home-assistant.io/common-tasks/general/#backups)

## Backup, restore and move to another host

For Standalone builds that include `nvr-backup.py`, use `sudo python3 "$RUNTIME_DIR/nvr-backup.py" list` or `create` to manage local snapshots. `restore`, `rollback` and `delete` take a snapshot ID or a saved version. Select the ID when a version has several snapshots. Restore and rollback ask for confirmation and save the current runtime before applying the selected snapshot. Use the encrypted project backup for off-host recovery and copy video separately. [Snapshot commands](../DEPLOYMENT.md#quản-lý-snapshot-standalone)

| Backup | What it preserves | Restore |
| --- | --- | --- |
| Web UI → **System → General Settings → Configuration backup** | Cameras, RTSP, recording modes, quotas, display ratios, event sources, MQTT Discovery, NAS/SMB/S3/Google Drive destinations, notifications, retention rules and event snapshot settings. The package includes camera and provider credentials and Drive tokens. Enter a password of at least 12 characters to encrypt it. Leaving the password blank and confirming export creates an unencrypted file. Video, snapshots, job and event history, Admin and Viewer passwords and host recording volume settings are outside this package. | Sign in as Admin on the target and select **Import backup**. Choose the `.nvrbackup`. Enter the original password for encrypted files or leave it blank for unencrypted files. Use a new instance to restore all integration groups. Mini NVR skips integration groups already configured on the target. Import can enable the saved recording modes. |
| Standalone `backup-project.sh` | An `age`-encrypted copy of configuration and runtime code. Back up video separately. The script pauses the backend while it takes the snapshot. | Run `sudo bash restore-project.sh /path/backup.tar.gz.age /new/private/stage` from the extracted source. Review staging, paths and mounts. Restore into a stopped, empty target runtime and use `resume-install.sh` once the required files are in place. |
| Docker `/data` volume | Configuration, registry, Admin hash, modes, quotas and application state. Video resides on a separate bind mount. Keep the viewer password file separately. | Restore the volume into a stopped instance at the matching version/digest and remount the recording storage. |
| Supervisor App-only backup | App configuration and data under `/data`. Video on `/media` needs a separate copy. A system backup with **Media** selected can include video. | Upload the backup under Backups and restore Mini NVR. Check the version, cameras, mappings, provider and new clips. Reattach the video backup to recover playback of old clips. |

On Standalone, install `age` and use `sudo bash "$RUNTIME_DIR/backup-project.sh" /path/backup.tar.gz.age` in a maintenance window. Keep encrypted backups off the host and outside the web root. Store the password or key separately. A configuration backup contains camera credentials even when it contains no video.

When moving hosts, prepare the target recording volume, quota and NAS mounts. For required backup destinations, prepare the target MediaMTX retention safeguards before importing. After restoring, check SD/HD and re-enable event sources, MQTT Discovery, video backup, notifications and retention as needed. Stop the old instance before enabling MQTT Discovery so the new host keeps the entity IDs without a second publisher. Test each NAS/SMB/S3 and Drive destination. If Drive needs new authorization, register the target callback in Google Cloud first. Copy video separately, keeping the SD/HD path directories and timestamps. [Migration and rollback](MIGRATION.md) · [Backup destinations](ARCHIVE-STORAGE.en.md)

## Uninstall

- **Standalone.** Run `sudo bash "$RUNTIME_DIR/uninstall.sh"` and type `UNINSTALL`. The script stops and removes verified containers, service and cron registrations. It preserves the project directory, configuration, passwords, backups and video.
- **Docker.** Run `docker compose -p mini-nvr -f deploy/docker/compose.yaml down` with the same project and environment as at install. The configuration volume and video bind mount remain. The `-v` option deletes the configuration volume, so use it only if the data owner intends to delete it.
- **Home Assistant App.** Back up the App and video before selecting **Uninstall**. Removing an App can remove its private `/data` directory. Manage the separate `/media/mini-nvr` recording directory under Home Assistant Media.

## Automatic update notification

Mini NVR performs a single cached background check against stable releases on `binhtph/mini-nvr` (ignoring drafts and prereleases) and displays a compact banner in the Web UI when a newer stable version is available, with a button to open the official GitHub Release. It never auto-installs or restarts:
- **Standalone:** upgrade manually with `upgrade-version.sh` or the release ZIP during a maintenance window.
- **Docker Compose:** update the image tag and recreate the container.
- **Home Assistant App:** reports an App Store update only once the `binhtph/ha-addons` catalog is updated to that version; otherwise it states that the release is on GitHub and the catalog is pending.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Task history 504, SQLite busy, or orphaned queued jobs | Let **Auto-refresh history** back off cleanly instead of clicking repeatedly (the last loaded table stays visible on errors). If queued jobs show **Destination no longer configured**, use **Clean orphaned jobs** (preview → confirm) to cancel them, then use **Clear completed history**. |
| RTSP Offline | Check the SD/HD channel paths, that RTSP is enabled on the camera, reserved characters in credentials are encoded, and the NVR can reach the camera hostname and port through the firewall. Compare SD and HD. Distinguish OnDemand idle from Offline and an HLS error while RTSP remains online. |
| Recording disk full, read-only or missing | Check **Storage**, Quick Diagnostics and free space on root and recording storage. Verify the mount and bind path before resuming recording. Storage Guard blocks recording and cleanup if the mount is wrong. Keep video out of `/data` and avoid reducing quotas while preserving clips. |
| iPhone loads the UI but cannot play | Try Safari with SD H.264, AAC audio if supported, and HTTPS/Ingress on the same origin as the UI. For recordings, try HLS VOD, then MP4 Range or Download MP4 + AAC. Audio remux does not change the video codec. Older HEVC clips might need an HEVC-capable player. |

To get a **Diagnostics 1.2** report, sign in as Admin, open **System → Diagnostics** and choose **Run Quick**. On Standalone you can also run:

```bash
sudo bash "$RUNTIME_DIR/status.sh" --project-dir "$RUNTIME_DIR" --since 10
```

Quick reads status and sample logs without activating OnDemand streams. `--deep` actively probes RTSP and belongs in a lab or an approved maintenance window. Before sharing a report, review and mask credentials, RTSP URLs, tokens, cookies, private hostnames/IPs and personal paths. Keep the version, time, logical path such as `cam01hd`, mount status and redacted error messages. [Security](../SECURITY.md)
