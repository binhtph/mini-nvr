# Mini NVR v2.7.1 — Unified Event Health & Compact Live Header

Lightweight Linux RTSP NVR — MediaMTX 1.21.4, Python, Nginx, FFmpeg. This release is an in-place upgrade from v2.7 Unified (`VERSION=2.7.1`), with read-only DVR Motion Detection health checks, conservative event fallback, explicit actual recording indicators and a compact camera header. Multi-source, audio, calendar, and maintenance helpers from Unified are preserved.

## 1. Features and limits

- Up to 32 cameras (including archived), SD/HD separately, 1/4/8 Live View with pagination, aspect ratio per stream, smart AAC audio for one Live camera at a time.
- Continuous recording: OFF, SD, HD, BOTH. Event recording: EVENT_SD, EVENT_HD, SD_EVENT_HD (continuous SD + event HD). No video transcoding; only audio transcodes when required. H.264/H.265 playback depends on browser/device support.
- Up to 8 independent **Hikvision ISAPI HTTPS/Digest sources**; each has its own credentials, mapping, post-recording (15–120 s), heartbeat timeout (20–180 s, default 35), reconnect delay (2–60 s, default 3) and TLS policy. One camera can be mapped to only one source. Different sources may use the same channel ID. No ONVIF or proprietary EZVIZ event integration in this release.
- Motion event VMD/active starts or extends recording; repeated notifications merge. No VMD for the post interval stops event recording. A heartbeat does not extend it. No RTSP channel 103 required. No HD pre-record buffer. HD on-demand startup/keyframe/API delays can miss the first seconds. If a source fails, mapping is missing/invalid, or idle event configuration is not verified READY, its Event Mode cameras fall back to continuous SD, subject to available storage; other sources continue independently.
- Live header: SD/HD = stream state (IDLE is normal for on-demand). REC SD / REC HD / REC SD+HD = recording evidence: API record enabled, online, valid storage, file updated within 180 seconds. WAIT SD/HD = recording enabled but not yet confirmed; REC ? = unknown API state; REC OFF = neither configured to record. REC is evidence, not proof of every frame. The viewed SD/HD stream and the configured recording mode remain independent. Fullscreen sits next to the name; indicators use a second compact row, wrapping on very narrow screens. A single filtered camera uses a full-width tile. AUD describes the viewed track, not guaranteed browser playback. Status updates every 10s without recreating live iframe. Filter uses a snapshot on Apply.
- Event configuration health: read-only HTTPS/Digest GETs with each source's existing TLS policy. EVT RDY = Motion enabled, Center enabled, recognized arming schedule currently active; EVT DIS = explicit DVR Motion OFF; EVT CTR = missing Center linkage in recognized trigger; EVT SCH = outside recognized schedule; EVT ? = missing, unrecognized, stale or unreadable information; EVT ERR = disconnected/unmapped; EVT OFF = Mini NVR Event Mode disabled. MOT/POST indicate received VMD/post timer. FB indicates SD fallback requested, not proof of successful SD writes. Last VMD comes from received event history. Connection/Ready does not prove the detector will trigger. No DVR configuration is changed.
- Playback: calendar green = ready recording, yellow = pending, orange = VMD history; separate SD/HD selection; timeline seeks to recorded segments. History per source keeps up to 2,000 completed events in 7 days (active event in RAM); an event marker does not guarantee video still exists. HLS fMP4 supports AAC copy and G711 to AAC, preserves video; MP4 Range/Blob original, download original or compatible MP4/AAC (single segment, size limits). Playlist stops at incompatible codec/audio layout changes. No automatic long clip concatenation.
- Storage quotas total/per camera, independent cron guard every minute, automatic cleanup, explicit preview/delete, archive/remove camera. 3 GiB free eMMC and 2 GiB free recording filesystem required; newest/recent recordings protected from cleanup. A safety stop requires manual verification before restart. Max recording age and quota are independent, whichever expires first. Event bitrate varies; forecast only reflects currently recording streams with enough completed samples.
- Admin session separate from viewer login, encrypted portable config backup (AES-256-GCM / PBKDF2 600,000), full project snapshot via age, local rollback, resume and uninstall. One Mini NVR instance per host (fixed port/container/service names). No automated backup scheduler, no blind overwrite restore, no factory reset, no multi-user RBAC.

## 2. Architecture and security

```text
DVR01 RTSP SD/HD ----> MediaMTX ----> /recordings (mounted SD/SSD)
DVR01 ISAPI ------\                    ^ Control API 9997 (loopback)
DVR02 ISAPI -------+--> Event Manager -+  Python backend 8091 (loopback)
IP camera ISAPI --/                    |
                                      Nginx Web UI 8088
```

Ports on host: 8554 RTSP, 8888 HLS, 9996 playback, 9997 control API, 8091 backend — bound to loopback; 8088 Web UI Basic Auth (HTTP). Keep 8088 on LAN/VPN, do not expose it to Internet without trusted HTTPS/authentication. DVR RTSP and HTTPS endpoints may be remote; prefer VPN, strong dedicated read-only/notification credentials, trusted TLS or pinned public key. `insecure` skips TLS verification and is for trusted-network testing only.

Passwords are distinct:

| Credential | Use |
|---|---|
| Viewer | Basic Auth login at port 8088, Apache password hash |
| Mini NVR Admin | Management functions, PBKDF2 hash, session 30 min idle / 8 h absolute |
| RTSP camera/DVR | Video stream credentials in registry |
| ISAPI per source | DVR/camera account that can read events (not Hik-Connect cloud password) |
| Backup password | Encrypt `.nvrbackup`, minimum 12 characters; age passphrase/key is separate |

Root-owned project/config/backups (0700), JSON and `.env` (0600). RTSP/ISAPI credentials are readable by root at rest; never publish runtime, backups or credentials to GitHub. Viewer status does not return passwords or ISAPI URL. Admin source details omit passwords. Blank password on edit retains existing only if origin/user unchanged. Admin session expires on backend restart or password change. Source config is `config/event-source-<id>.json`; original single v2.7 uses `config/event-source.json` with ID `legacy`, recognized automatically. Event histories use corresponding `event-history*.json` files.

## 3. Prerequisites

Debian/Ubuntu/Armbian, rootful local Docker Engine with Compose v2, systemd, cron, Python 3.9+, ffmpeg/ffprobe, curl, openssl, Apache htpasswd, cryptography, util-linux, iproute2, coreutils. Verify Docker already installed and running. Optional: age for full backup, rsync for storage migration, unzip. No automatic Docker installation or disk formatting.

```bash
apt update
apt install -y python3 python3-cryptography ffmpeg curl openssl apache2-utils cron util-linux iproute2 unzip rsync age
systemctl enable --now cron
systemctl is-active docker
docker compose version
```

Ensure 3 GiB root free, recording filesystem has quota + 2 GiB free, stable power and storage. External media must be mounted before installation. Do not use the source checkout as the runtime project.

## 4. Fresh Install (new/empty host only)

Example external SD already formatted and mounted at `/mnt/sdcard`. Verify actual device first; do not format an existing installation.

```bash
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
findmnt /mnt/sdcard
df -h / /mnt/sdcard
mountpoint -q /mnt/sdcard && mkdir -p /mnt/sdcard/recordings
```

Set stable UUID mount in `/etc/fstab` yourself and verify reboot before production. A missing external mount is rejected; never create the recording directory on root by accident. The independent guard additionally compares live Docker bind device/inode with host recording path (detect stale binds after an external mount appears). It is a periodic safeguard, not zero-loss boot-time gating; do not start Docker recording with media unmounted.

Unzip release into a separate **source** directory:

```bash
mkdir -p /tmp/mini-nvr-271
unzip -o /tmp/mini-nvr-2.7.1.zip -d /tmp/mini-nvr-271
cd /tmp/mini-nvr-271/mini-nvr
bash fresh-install.sh --project-dir /home/binh/mini-nvr
```

Fresh prompts: type `FRESH`, recording directory `/mnt/sdcard/recordings` (must be empty), hard cap `20` GiB (default on external disk min(20, available−2 GiB), on root 1 GiB), maximum age `48h` (external default; root 30m), viewer password, optional 8-channel Hikvision preset (channels 1–7,9), admin password 10–256 characters. Choose preset **N** when restoring backup. Portable default project path `/opt/mini-nvr` if not specified. Fresh refuses existing same-name containers, service/cron, legacy state or nonempty runtime directory; it no longer automatically replaces other instances. Use upgrade/resume or deliberate uninstall of old instance instead. No recordings deleted by installer.

Installer creates compose/YAML, `.env`, registry/config, cron guard, Nginx Basic Auth and backend unit. MediaMTX images pulled via Docker. External mount must be correct and pre-mounted; `.storage-mount` records mountpoint. Configure sources and recording modes manually after fresh install; no automatic Motion Detection changes on DVR.

## 5. Upgrade v2.6 / v2.7 / v2.7 Unified to v2.7.1

1. Export encrypted config from Web UI; save important video separately. Optional full snapshot (older runtime may have older backup helper). Confirm `df -h / /mnt/sdcard`, `findmnt /mnt/sdcard`, `./status.sh` and `curl -fsS http://127.0.0.1:8091/nvr/health`.
2. Unzip unified ZIP to **new** source directory as in section 4, then run:

```bash
cd /tmp/mini-nvr-271/mini-nvr
bash install.sh --project-dir /home/binh/mini-nvr
```

The installer validates `.fresh-nvr`, files, Docker mounts, **actual live recording bind device/inode**, storage mount, API/ports and service/cron ownership. It locks maintenance operations, stops backend briefly before copying rollback snapshot, leaves MediaMTX running, replaces backend/UI and cron/service templates, recreates Nginx, checks backend health and Web Auth. Preserves `.env`, compose, `mediamtx.yml`, mount, quota, retention, registry, existing modes, password hashes, event source credentials/history, video. Original v2.7 source loads as `legacy`; no manual migration. v2.6 installs with no source until configured. No forced recording mode changes; admin session login again. Existing active event window may be lost on backend restart; fallback SD until feed reconnects and configuration is checked. Existing source settings require no schema migration; health results are RAM-only and are deliberately recomputed on each restart. Old dynamic-registry versions may also pass prerequisites, but direct upgrades from legacy YAML-only or incomplete installs are not guaranteed; use explicit migration/backup.

```bash
cd /home/binh/mini-nvr
cat VERSION
./status.sh
curl -fsS http://127.0.0.1:8091/nvr/health
findmnt /mnt/sdcard
grep '^RECORDINGS_' .env
grep recordDeleteAfter mediamtx.yml
```

Expected `2.7.1`, `storageOK: true`, `RECORDINGS_DIR=/mnt/sdcard/recordings`, 20 GiB on HA1 (retention is your existing configuration). Refresh browser Ctrl+F5. Check 10 cameras and selected playback; verify status badges and existing ISAPI source. The upgrade does not deliberately restart MediaMTX; if stale bind is detected, stop and recreate MediaMTX manually only after verifying actual mounted storage, with recording interruption.

### Interrupted / incomplete install or removed containers

If all generated files exist (registry, `.env`, storage, YAML, viewer htpasswd, Nginx compose), use from release source:

```bash
bash resume-install.sh --project-dir /home/binh/mini-nvr
```

Type `RESUME`. It verifies storage, project ownership, existing same-name containers and registrations, then starts/recreates missing or stopped components and invokes install. It does not create missing credentials or repair very early failed install; preserve partial state and inspect missing file before proceeding. Do not run Fresh over a partial project. If only backend failed and containers/guard are healthy, rerun `install.sh`. If docker storage bind is stale, resolve mount first and recreate MediaMTX. Resume is not an automated full restore of a corrupt project.

## 6. Event Sources and recording

DVR: enable Motion Detection, configured zone, arming schedule and Notify Surveillance Center. Test read-only via HTTPS Digest (curl prompts password):

```bash
read -rp 'DVR HTTPS origin: ' DVR
read -rp 'DVR username: ' DVR_USER
curl -kfSs -N --digest --user "$DVR_USER" --connect-timeout 10 --max-time 120 \
  "$DVR/ISAPI/Event/notification/alertStream" |
  grep --line-buffered -E 'channelID>|dateTime>|eventType>|eventState>'
```

`-k` only for testing trusted network. Test on CAM01 first. On HA1 tested DVR behavior: channel 0 videoloss/inactive every ~9–10s; VMD active channel 1 every 1s during motion, then heartbeat only. Do not interpret heartbeat as motion or `activePostCount=1` as one new event per message.

Web UI **Recording → Hikvision Event Recording → + Add source**:

| Field | Example (replace with actual trusted values) |
|---|---|
| Name | DVR-HIK-1 |
| HTTPS origin | `https://dvr.example.net:8444` (no path/credentials) |
| User/password | Account on that DVR; password previously used in curl |
| Mapping | `cam01=1` initially; add `cam02=2` etc after confirmed VMD |
| Post | 30 s |
| Heartbeat / reconnect | 35 / 3 s |
| TLS | Verify CA or public key pin |

For self-signed DVR, export/verify `dvr.crt` over a trusted channel before computing pin:

```bash
printf 'sha256//'; openssl x509 -in dvr.crt -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256 -binary | openssl base64 -A; echo
```

Save enables source. Edit then Test/reconnect restarts that listener; watch Connected and event state, not just HTTP success. Test does not write DVR config. Disable retains credentials and mapping, sets fallback; Delete permanently removes source credentials and **its event metadata**, not recordings or camera registry. Event Mode then uses SD fallback. To stop recording entirely choose OFF. A disconnected feed does not disable other feeds. Adding DVR2: create source, set its own origin/credentials, map `cam11=1,cam12=2`, etc. Confirm its actual event channel IDs; RTSP channel numbers and ISAPI event IDs need not match. No automatic event-source discovery. Camera URL/channel edits invalidate old mapping identity; re-save mapping explicitly after verification. One configured source per camera.

| Mode | Idle connected + verified READY | VMD/post | Source missing/down or idle health not READY |
|---|---|---|---|
| OFF | OFF | OFF | OFF |
| SD / HD / BOTH | selected mode | same | same |
| EVENT_SD | OFF | SD | SD |
| EVENT_HD | OFF | HD | SD |
| SD_EVENT_HD | SD | SD+HD | SD |

HA1 recommendation: CAM01–07 = test `SD + Event HD` one at a time; CAM08 Yoosee via DVR channel RTSP 9 = HD if audio needed (SD had no audio). Map CAM08 only after its ISAPI event channel verified. CAM09 independent Hikvision IP = HD, separate source if supported and tested; CAM10 EZVIZ AAC = SD, no event source unless supported ISAPI (not assumed). Camera RTSP source independent of event source. Source failure fallback is always SD in unified release. If backend stops completely MediaMTX may keep last mode; independent storage guard still runs. No high-availability guarantee.

### 6.1. Verify DVR settings (v2.7.1)

After upgrade, open Recording → Hikvision Event Recording. The health table includes the camera, source/channel, Motion DVR ON/OFF/?, Center ON/OFF/?, Schedule, check time, last VMD and reason. **Check Event Configuration (all)** is an authenticated admin action; it invalidates prior health results and queues a fresh check without reconnecting the listener. Test/reconnect also rechecks. No passwords are returned to the browser by the health API. Existing pins and credentials are preserved.

Each connected source has an independent check worker. It reads these endpoints per mapped channel with bounded connection/overall timeouts (4/7 seconds per GET; sequential within one source; results best-effort every 5 minutes, expire after 10 minutes):

- `/ISAPI/System/Video/inputs/channels/<ch>/motionDetection` — root-level `enabled`.
- `/ISAPI/Event/triggers/VMD-<ch>` — `EventTriggerNotificationList` and `notificationMethod=center`.
- `/ISAPI/Event/schedules/motionDetections/VMD_video<ch>` — recognized weekly `TimeBlockList`, ISO day 1=Monday; fall back to schedule collection GET on failure. Full-week coverage is ALWAYS. Partial schedule is evaluated using the offset from a recent, timezone-aware DVR alert timestamp if its clock is within 5 minutes of HA1. No guessed timezone or assumed schedule. Unrecognized or unsupported XML/HTTP is UNKNOWN, not OFF. Empty/explicitly disabled recognized schedule is outside schedule. Firmware variants may require a different parser. These checks cannot prove detection area, human/vehicle classification, holiday exceptions, detector sensitivity or event delivery.

With no active VMD, all Event Modes fall back to continuous SD unless health is READY and the listener is connected. This includes unknown/unsupported schedule, permission errors, startup, and a manual refresh while results are pending. A received valid VMD (even if a cached configuration check conflicts or is unknown) still triggers the configured event/post window; after it expires, the idle fallback rule applies. Continuous SD/HD/BOTH/OFF never change due to health. Check outcomes may take longer than 5 minutes for slow/many channels. For HA1, verify each analog channel and CAM08 event mapping before relying on Event-only mode. Ensure sufficient storage and bitrate for fallback. No DVR PUT requests.

CLI: `./status.sh` or `curl -fsS http://127.0.0.1:8091/nvr/status`. In `events.cameras.cam01`, inspect `health.state`, `health.motion`, `health.center`, `health.schedule`, `health.checkedAt`, `lastMotion`, `fallback`, `phase`. `fallback` represents desired protection, subject to valid storage/API and recorder status.

## 7. Playback / Live / Storage operations

- Live header icons describe current MediaMTX and file inventory; open System for detailed per-path status, Recording for configured/actual mode. Status updates every 10s without reloading iframe. Use filter/apply and sorting; switch between 1/4/8 and SD/HD, page navigation. Only one Smart Audio relay when viewing single camera; no relay for AAC native; a G711 source can relay AAC without re-encoding video. No-audio track cannot be invented.
- Playback calendar: choose camera and SD/HD, then date. Green dot file playable according to inventory, orange event independently, yellow pending. HLS may have gaps; timeline approximates recorded duration. HLS copies AAC or converts G711; MP4 Range/Blob or Download Original retain codec. Download Compatible converts audio to AAC if supported (single completed segment; 48 MiB input/47 MiB output limits). If browser cannot decode H.265, use supported player/VLC. Audio track availability in old recordings cannot be changed if none was recorded.
- Configuration: Add camera or Bulk Hikvision; use placeholder copy SD/HD URLs, not credential-bearing URLs in messages. Edit aspect ratio global/per-stream. Archive retains video under quota, disables paths; restore archived camera OFF; Delete after archive requires exact confirmation, no undo, cannot delete recent/unknown files. Use Delete preview/commit for selected recordings.
- 20 GiB cap is not a guarantee of 48h retention. Per-camera quota is optional. External disk free reserve 2 GiB, eMMC reserve 3 GiB. Event frequency varies; compare actual history/usage and measure over a representative day. If safety stop, investigate `journalctl -t camera-backup`; do not bypass limits. Protect SD card endurance; SSD/high endurance recommended for 24/7.

Check:

```bash
cd /home/binh/mini-nvr
./status.sh
journalctl -u mini-nvr -n 80 --no-pager
journalctl -t camera-backup -n 30 --no-pager
journalctl -k --since today | grep -Ei 'mmcblk1|I/O error|EXT4-fs error|timeout'
```

Local RTSP probe without source passwords:

```bash
timeout 25 ffprobe -v error -rtsp_transport tcp \
 -show_entries stream=codec_type,codec_name,sample_rate,channels \
 -of compact=p=0 rtsp://127.0.0.1:8554/cam09hd
```

To move storage: format/mount separately, create an empty destination on the mounted disk, back up config/video. From source:

```bash
bash move-nvr-storage.sh /home/binh/mini-nvr /mnt/sdcard/recordings 20 48h
```

Only if changing from another directory; refuses nonempty target/same filesystem, copies recordings, adjusts config/unit/quota/retention, retains original files. Stops recording temporarily and attempts rollback on error. Do not rerun on HA1 already using this path. No formatting; no source code modifications. Verify storage and recordings before removing any old data.

## 8. Backup strategy and Restore

| Backup type | Includes | Excludes / purpose |
|---|---|---|
| Web encrypted `.nvrbackup` | Camera registry/RTSP credentials, modes, quota, aspect, all ISAPI configs/passwords/mappings | No video, admin/viewer auth, physical mount/hard cap/retention, event history; portable host migration |
| Full encrypted `tar.gz.age` | Runtime project, config including ISAPI and history, auth hashes, compose/YAML, `.env`, storage settings and service templates | No recordings, no Docker images, no OS, no nested backups; disaster recovery/staged extraction |
| Upgrade local rollback | Previous runtime files/config, cron/unit and system templates | Not encrypted at rest; permissions 0700; no videos or full OS; same project only |
| Video backup | Selected original or compatible MP4 copied separately | Recording media is not included in any config archive |

### A. Portable Web backup

Configuration → Backup & Restore → backup password ≥12 chars → Export encrypted backup → Admin login if session absent. Save `.nvrbackup` off-host and separate password. Encrypted payload includes ISAPI credentials now (not plaintext export), format backward-compatible with older `.nvrbackup`; old backups do not include ISAPI. Import to older releases may ignore new fields or reject new mode; do not downgrade via portable backup without converting modes first.

New host: mount storage first, Fresh Install preset N and sufficiently large hard cap, create new viewer/admin passwords. Import with original backup password and new host Admin. Restore validates source IDs, registry, mappings, quota and conflicts. **ISAPI sources restore disabled** on host without existing sources; explicitly edit/save each source to enable after testing. Existing Event Modes fallback SD until source enabled. Imported sources do not automatically overwrite existing sources: when destination already has any sources, imported event sources are skipped and UI reports count; reconcile mapping manually. Camera import merges same IDs only if SD/HD source URLs identical, does not lower existing quota. Existing continuous modes in backup can immediately start recording; verify bandwidth/storage before import. No historical event metadata or video transferred by Web backup. Avoid running both hosts recording the same cameras simultaneously unless capacity verified.

### B. Full project backup (age)

Install age if missing. Run the installed helper as root; pick separate mounted backup destination or `/root`, not recording/web/config folder:

```bash
cd /home/binh/mini-nvr
bash backup-project.sh "/root/mini-nvr-$(date +%F-%H%M%S).tar.gz.age"
```

Prompts age passphrase. Option `--recipient age1...` uses trusted recipient key. New file only. Helper briefly stops backend, copies a private snapshot (0600/0700), resumes it **before prompting/encrypting**, keeps MediaMTX running in last mode; admin sessions reset and active event metadata may not survive restart. Uses maintenance lock and removes temporary snapshot on ordinary exit. Power loss/SIGKILL may leave plaintext private `backups/snapshot-*` directory; inspect/remove after verification, do not publish. Copy encrypted file off-host; save passphrase/private key separately. No scheduled backup included.

Staged recovery from full backup (source checkout, age installed):

```bash
cd /tmp/mini-nvr-271/mini-nvr
bash restore-project.sh /path/backup.tar.gz.age /root/nvr-restore-stage
```

It decrypts to a **new empty private stage**; rejects traversal, symlinks/special files, unexpected paths/video, oversized archive or missing required files. Does not start/stop/overwrite runtime. Review paths, mount, `.env`, compose, settings, registry, service templates, trustworthiness of archive/code. For same-host disaster recovery with runtime missing, verify no running old containers/service or conflicting registrations; place reviewed staged files at the original dedicated runtime path, prepare exact recordings mount and directory, then run `resume-install.sh --project-dir ORIGINAL` from release source. Create runtime `backups/` if absent. Do not overlay live project. Archive is configuration/code, not a disk image. For different path/host, prefer portable `.nvrbackup` instead of replaying absolute paths. After review move stage to protected location or delete private stage; it contains plaintext credentials. Real age encryption/decryption not tested in development sandbox (age unavailable); stage extractor and shell flow tested with mock age. Validate your backup by decrypting to isolated stage before relying on it.

## 9. Rollback / Uninstall / Reinstall

Upgrade snapshots at `/home/binh/mini-nvr/backups/<timestamp>-<suffix>` and `backups/latest` link (latest successful upgrade's pre-install state). On install error automatic rollback attempts restoration using that snapshot. For manual rollback first convert Event Modes to SD/HD if old version cannot support them, then:

```bash
bash /home/binh/mini-nvr/backend/rollback.sh
# Or specify exact snapshot path printed by installer:
bash /home/binh/mini-nvr/backend/rollback.sh /home/binh/mini-nvr/backups/TIMESTAMP-SUFFIX
```

Manifest validated before modifying services. Restores old UI/backend/config/service/cron and system templates (when captured), preserves post-upgrade config in a separate `rollback-config-*` directory, no video deletion. Does not reverse past deleted recordings, Docker images or live API state immediately; check actual modes and source mapping afterward. Snapshot from before upgrade does not include configuration changes after that snapshot. Backend/Nginx interruption, admin login again. If using older source rollback tool, may not recognize unified snapshot; use installed current helper.

Uninstall (runtime helper; preserves configuration and all video):

```bash
cd /home/binh/mini-nvr
bash uninstall.sh
```

Type `UNINSTALL`. Checks ownership of NVR containers/registrations, stops backend, removes only `mediamtx` and `camera-webui` containers, removes dedicated cron/service/tmpfiles registrations and saves copies in `backups/uninstall-*`. Does not delete runtime, storage, recordings, Docker images, Docker service, other containers or system cron. No `docker system prune` or filesystem deletion. Keep project if planning reinstall. Reinstall same runtime with source `resume-install.sh` after verifying storage. For clean new installation use separate empty runtime and recording directory; do not reuse occupied recording folders blindly.

## 10. GitHub release

Keep source checkout separate. Test HA1 first. Copy source release into repository, not runtime; check `git status` and `git diff --cached` for secrets. Runtime `.env`, config, backend, webui, backups, recordings, age files excluded via `.gitignore`. Do not force-replace existing tags: if original v2.7 tag exists, create the new `v2.7.1` tag without replacing old tags.

```bash
cd /root/src/mini-nvr
git switch main
git pull --ff-only origin main
cp -a /tmp/mini-nvr-271/mini-nvr/. .
git add .
git status
git diff --cached --stat
git diff --cached
git commit -m "Mini NVR v2.7.1: verified event config and compact recording indicators"
git push origin main
git tag -a v2.7.1 -m "Mini NVR v2.7.1"
git push origin v2.7.1
```

## 11. Test and acceptance

Development tests use temporary files, media samples, mocked MediaMTX API and local HTTPS Digest server. `selftest-v271.py` covers motion/center/schedule states, stale/late checks, fallback and multi-source isolation. `selftest-event-https.py` verifies actual read-only health GETs alongside streaming over local HTTPS. `selftest-ui.py` uses optional Playwright+Chromium and inline mocked API, not real video or HA1. `selftest-lifecycle.py` tests isolated backup/restore shell flow with mocked age/systemctl (requires root). `selftest-backup-archive.py` tests staged extraction. See `TEST-RESULTS.md` for results. Real Docker/systemd upgrade/fresh/resume/uninstall, actual age encryption, multi-DVR real live recording and real browser playback on HA1 are not tested here. Accept on HA1 one camera at a time; test storage, session, event active/post/fallback, actual HD file, calendar, export/import on spare host, verified backup restore, SD/HD/AAC playback. Do not enable all cameras before validating source bandwidth/CPU/storage. Rollback if issues.
