# Mini NVR 3.0.2 · Feature guide

[Installation and first recording](USER-GUIDE.en.md) · [Tiếng Việt](FEATURES.vi.md)

These instructions apply to Standalone, Docker Compose and the Home Assistant App. The **v3.0.2 Soft Flat UI** matches the approved demo across **6 consolidated screens** in **MONITORING** (Live View, Playback) and **MANAGEMENT** (Cameras & Recording, Storage & Backup, Integrations, System), with a compact single-row header showing hostname, current version and an inline update badge (`↑ x.y.z`), **Green / Amber / Red** **RESOURCES** meters (`<70%` / `≥70%` / `≥85%`; temperature `<70°C` / `≥70°C` / `≥80°C`) in the desktop sidebar footer (automatically moving to a bottom strip when collapsed or on mobile `≤720px` with a fixed 6-item bottom tab bar), a **3-accent selector** (**Monochrome / Blue / Amber**) and clean modal dialogs instead of cluttered accordions. Viewers can use Live, Playback and Event Gallery. Sign in as **Mini NVR Admin** to change server settings, inspect jobs, run Diagnostics or manage backups.

## Cameras, ONVIF and the wizard

Go to **Cameras & Recording → Add Camera** (modal dialog). Enter a label, channel, the SD RTSP URL and optionally an HD URL. For example, use `rtsp://camera.example.invalid/Streaming/Channels/102` and the same path ending in `101`. Select **OFF / On Demand** before saving a test camera. Keep the assigned ID such as `cam01` for mapping and Playback. Open both qualities in Live and check for advancing frames. For an offline stream, check its profile, the RTSP account and reachability from the runtime.

For an ONVIF camera, click **ONVIF Discovery** on **Cameras & Recording**, load interfaces, select its LAN interface and discover devices. Enter the ONVIF endpoint and camera account, preview both profiles, check the resolutions, enter a label and save in OFF mode. If a Docker bridge or HA network blocks multicast, enter the private IPv4 endpoint directly. For a Hikvision DVR, **Bulk Add** accepts selected channels. Check each one after adding it. Select OFF to stop recording. Archiving a camera stops its Live view and preserves recordings for Playback. A restored camera starts in OFF.

## Live, Smart Audio and display

In **Live View**, select 1/4/8 tiles, SD/HD, the transport and a page using ‹ / ›. Only tiles on that page open players. **Stop** closes this browser's Live view. In single-tile view, select **Smart Audio**, unmute the player and listen. A gray AUD badge means an audio track was detected, green indicates audio playback, and video-only streams have no badge. Hover for the source codec. Try SD H.264 when the client cannot decode HD. **System → General Settings** has browser Live defaults, the Admin-controlled global aspect ratio, and Admin password change. Choose Original / Auto to return to source proportions.

- **Standalone** starts with HLS after a fresh install. From the source directory, run `standalone-webrtc.py --project-dir "$RUNTIME_DIR" --lan-ip "$NVR_LAN_IP"` with Python 3 to stage an override. Repeat `--lan-ip` for a VPN address. Review Compose before applying it in a maintenance window.
- **Compose** and **App** default to Auto for a new browser. Ingress carries WHEP signaling over HTTP. The browser also needs UDP 8189 to the advertised LAN/VPN address. Configure `NVR_WEBRTC_HOSTS` on Compose or `webrtc_hosts` on the App. Auto falls back to HLS after ICE failure or stalled video. Select HLS to keep viewing. [Platform commands and rollback](SMART-LIVE.md)

## Recording, events and snapshots

Admin opens **Cameras & Recording → Recording Modes** to set per-camera recording modes (OFF, SD, HD, Both, Event SD, Event HD, SD + Event HD) and **Cameras & Recording → Events & Snapshots** to configure event sources and snapshots. Click **Add source**, enter the name, provider, mapping and post-record duration, then save. Switch back to **Recording Modes → SD + Event HD → Apply**. Check REC SD before, during and after an event. Once the HD segment closes, choose **Playback → Timeline & Playback → HD** and open the new clip. READY indicates provider readiness, REC requires recent segment evidence and FB indicates fallback.

| Provider | Minimum lab configuration and check |
|---|---|
| ISAPI | Enter the DVR HTTPS origin, an event-reading account and `cam01=1`. Check motion, schedule and Notify Surveillance Center on the DVR. |
| ONVIF PullPoint | Enter the device/event service, topic and boolean item for the camera. A single camera can use `cam01=*`. For multiple cameras select individual source tokens. |
| Software Motion | Map one SD stream with `cam01=SD`. Select Event Mode and check MOT and CPU load. The host supports up to two simultaneous workers. |
| HA WebSocket | Enter the HA origin and token in the private form. Save, edit when connected and map `cam01=binary_sensor.motion`. Toggle a test entity. |
| MQTT Event Provider | Enter `mqtt://broker.example.invalid:1883`, account, ON/OFF payloads and `cam01=lab/motion`. Publish updates periodically, including idle. Retained messages are ignored. |
| Webhook | Generate a token and map `cam01=event`. The LAN/VPN sender supplies heartbeat and state with timestamp and ID. |
| Manual | Map `cam01=manual`, select Event Mode, then use **Manual start/stop** on the lab camera. |

Consult the [provider and webhook examples](../README.md#126-home-assistant-websocket-không-cần-ha-cài-trên-ha1) for the sender contract. To retire event recording, first switch the camera to SD, then disable its source once other cameras have finished using it. Disabling a source while its cameras remain in Event Mode can activate fallback SD recording.

**Event Snapshot** is off by default. Open **Cameras & Recording → Event sources → Event Snapshot**, enable capture, set days and MiB, then save. **Capture after (seconds)** accepts 0–120 seconds from the event start. The default of 0 preserves the existing capture timing. Stills reside on recording storage. A viewer can open **Playback → Event Gallery**, select a camera and at most 24 hours. Gallery prefers an overlapping HD clip, then SD. Consult the timeline when a clip is still open or has expired. Disable capture to stop creating new stills.

## Playback and first clip

In **Playback → Timeline & Playback**, select the camera, date and SD/HD. Select a completed range on the timeline. **Play HLS** plays across segments and **MP4 Range** opens an original segment. Auto prefers HD covering the requested time and uses SD where appropriate. Expand **Playback options** for the viewing interval and gap setting. Download an original file and open it partway through to verify it. On iPhone try HLS or MP4 + AAC. Audio remux preserves the video codec. Try SD H.264 when the device cannot decode HD. Stop closes the player.

## Recording storage, Storage Guard and retention

Open **Storage & Backup → Disk** (or select **Quota / Storage Guard** in the **Backup** tab). Check the path, free space, guard state, retention forecast, per-camera limits and open **Delete recordings…** for manual deletion. A camera quota of zero uses the global limit. Lowering a quota can delete old clips. Recover the exact recording mount before resuming services after mount loss. Standalone uses the mount chosen during installation. Compose binds an existing directory at `/recordings`. The App uses `/media/mini-nvr` or dedicated Supervisor Media, for example `recording_storage: camera`. [App Media setup](HOME-ASSISTANT.md)

Under **Storage & Backup → Retention & Backup**, select **Retention → Load settings** to manage age, size and free-space thresholds per camera and class. Example: `{"autoRetention":false,"retention":[{"camera":"cam01","type":"sd","days":14}]}`. Use `event_hd` for HD identified by available event history. Save, run **Retention dry-run** and review the reasons and protected clips. **Bind retention to this volume** only after verifying the mount identity. Apply can immediately delete recordings. Save `autoRetention:false` to stop this schedule. The global quota and MediaMTX age policy continue to operate.

## Video backup destinations

In **Storage & Backup → Backup Destinations**, open a saved destination or select **Add backup destination**, and use **Storage & Backup → Job history** to monitor queue progress, retry failed jobs, clear completed history or clean orphaned jobs. Legacy NAS and S3 destinations appear in the same list. [Multi-destination backup and remote playback](ARCHIVE-STORAGE.en.md) · [Create the Google Drive OAuth client](ARCHIVE-STORAGE.en.md#create-an-oauth-client-in-google-cloud)

### NAS and S3 in v2.9.8

In **Storage & Backup → Backup Destinations**, open NAS or S3, select **Load settings**, then select a saved target or a new ID. Changing a backup target leaves recording storage and old clips in place. Enable a target to back up newly completed clips. Use a new ID when switching locations so you can inspect history and restore objects from the previous destination. Enter comma-separated camera IDs or leave the field empty for all cameras.

| Target | Prerequisites and fields |
|---|---|
| NAS | Mount NFS/SMB first. Example ID `nas-lab`, mount `/mnt/nvr-archive`. Use the exact source from `findmnt -n -o SOURCE --mountpoint /mnt/nvr-archive` in the backend namespace. Standalone uses a host mount. Pass that mount into the Compose container. On the App use Supervisor-mapped network Media whose NFS/CIFS source is visible inside the App. |
| S3-compatible | Enter ID `objects`, endpoint `https://s3.example.invalid`, existing bucket, region, access key and secret access key. Use a trusted CA and permissions to check the bucket and read/write objects. Standalone needs boto3 for S3. The prefix is fixed at `mini-nvr/`; the object key is `mini-nvr/<sha256>.mp4`. Leave key fields empty when editing a saved target to retain the keys. Re-enter keys for a changed endpoint. |

Save with **Enabled** off to prepare a target. **Test destination** checks the exact NAS mount, source and write access with a private test file. The S3 test checks access to the bucket. To verify write and restore, enable the target, create a new lab clip, open **Job history**, find `done` and the read-back SHA-256, and play the restored file. The queue retries delivery failures. After recovery use **Retry** on a failed job. Clear Enabled and save to stop the target. Local recordings remain subject to their own quota and retention.

Restore a clip to a new staging file. Set `ARCHIVE_TOOL` to `$RUNTIME_DIR/backend/nvr_features/archive.py` on Standalone or `/opt/mini-nvr/nvr_features/archive.py` inside a container. Set `CONFIG` to the runtime's `config/advanced.json` or the container's `/data/config/advanced.json`. Run as an account allowed to read the private configuration.

```bash
python3 "$ARCHIVE_TOOL" --config "$CONFIG" restore objects --sha256 "$DIGEST" --output "$STAGE/restored.mp4"
sha256sum "$STAGE/restored.mp4"
ffprobe -v error -show_streams "$STAGE/restored.mp4"
```

## Home Assistant, MQTT and Generic Camera

Admin opens **Integrations → Home Assistant · MQTT Discovery**. Use HA's broker and the `homeassistant` prefix. Grant the account read access to `homeassistant/status` and publish access to this installation's topics. On a trusted LAN try host `broker.example.invalid`, port `1883`, TLS off. For TLS enter the actual listener port, usually `8883`, enable **TLS** and check the certificate hostname. Check the port before saving. Turn on **Enable Discovery** in the panel heading, wait for Connected, then check the camera REC entity in HA's Mini NVR device. Change theme, reload and reopen the form to check host and username. The password field is empty and a saved indicator confirms a stored password. Type a new password to replace it or select **Clear password** to remove it, then click **Save settings** beside the password field.

For Offline, check runtime DNS, port, CA, broker account and ACL. Before changing listeners, turn off **Enable Discovery**, keep the old listener available until cleanup finishes and the status reads Disabled, then change host, port or TLS. Keep the installation ID and stop the previous instance when migrating. The separate MQTT Event Provider receives events under **Cameras & Recording → Events & Snapshots**. [Entities and automations](INTEGRATIONS.md)

To add **Generic Camera** in HA you need integration-management access and a reachable direct Basic Auth listener. Use Still Image URL `http://<nvr-host>:8088/nvr/snapshot/cam01.jpg` and Stream Source `http://<nvr-host>:8088/live/cam01/index.m3u8` on a trusted network, or use your authenticated HTTPS origin. Enter the viewer account in the authentication fields. Compose binds loopback by default. On the App enable direct web and map a private LAN port. Session-specific Ingress URLs are unsuitable here. Verify both the still and the live stream in HA. Remove the Generic Camera entry to disable it.

## Notification Center, Diagnostics and recovery

- Open **Integrations → Notifications → Notification Center → Load settings** as Admin to send alerts via webhook or ntfy. Minimal example: `{"notifications":{"lab":{"kind":"webhook","enabled":false,"url":"https://alerts.example.invalid/nvr","types":["offline","recovery"],"cooldown":120}}}`. Replace the URL with your lab receiver, enable and save. Open **Job history**, select the destination, use **Test destination** and check delivery at the receiver and in the queue. On failure check HTTPS, CA and token. Keep the destination ID and set `enabled` to false to stop delivery. Other rules and history remain accessible.
- Open **System → Diagnostics → Diagnostics 1.2 → Run Quick**. Compare mount identity, Storage Guard, SD/HD paths and recent segments. OnDemand IDLE can be expected. Standalone also supports `bash "$RUNTIME_DIR/status.sh" --project-dir "$RUNTIME_DIR" --stdout-only`. Containers and the App use profile-specific reports. Deep can wake cameras. Redact credentials, RTSP URLs, tokens and private addresses before sharing a report.
- **Storage & Backup → Retention & Backup → Backup & Restore** exchanges encrypted camera configuration. A Standalone snapshot recovers a runtime version and settings. An App-only Supervisor backup preserves `/data`. Keep separate copies of video. See [installation and recovery](USER-GUIDE.en.md) for snapshot list/create/rollback, offline Compose volume backup and Supervisor restore. After restore check the mount and provider, continuous SD and a new playable HD event clip. Reattach verified media to recover old footage.
