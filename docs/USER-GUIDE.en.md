# Mini NVR · User guide

[README](../README.md) · [Installation](INSTALL.en.md) · [Video backup](ARCHIVE-STORAGE.en.md) · [Scripts](SCRIPTS.md)

[Camera](#camera) · [Live](#live) · [Recording and events](#events) · [Playback](#playback) · [Storage](#storage) · [Home Assistant](#ha) · [System](#system)

These steps apply to all three deployments. Viewers can watch live and recorded video. Use the account icon to sign in as Admin for changes. Ingress uses Home Assistant for access and a separate Mini NVR Admin password for changes.

## Camera

1. Go to **Cameras & Recording → Camera → Add**. Enter a name, channel, SD and optional HD RTSP sources. For example use `rtsp://camera.example.invalid:554/stream2` and `rtsp://camera.example.invalid:554/stream1`, replacing them with vendor URLs. Select OFF for viewing only. Adjust each stream’s aspect ratio if distorted.
2. Use **ONVIF** discovery, load interfaces, select the camera LAN and search. If multicast is blocked, enter the LAN device service URL manually. Enter the ONVIF account, inspect profiles and save in OFF. For Hikvision DVRs use bulk add and check channel numbers and substreams before saving.
3. Check each stream in Live View. For missing video try H.264 and verify RTSP access, path and network from the recorder. Use ⋯ to edit, archive or restore cameras. Changing mode preserves existing clips subject to retention.

## Live

In **Live View** choose 1/4/9/12 tiles, page, SD/HD and Auto, WebRTC or HLS. Filter by source and status and toggle information and controls separately. Browser choices can override global defaults. Expand a tile for detail. Stop closes Live and Play reconnects.

- Only tiles on the current page need players. Layout changes reuse compatible players. A minimized window can still consume bandwidth. Allow for WebRTC/HLS timeouts after closing. Recording and motion detection can still require RTSP.
- Auto can fall back to HLS if WebRTC ICE fails. Docker and App include WebRTC. For Standalone configure [LAN/VPN addresses](SCRIPTS.md). Ingress carries signaling but the browser still needs UDP 8189 to the host. Try HLS for black video and check advertised addresses, routing and firewall.
- Smart Audio detects audio. AUD is grey for available muted audio, green when enabled and absent after a negative probe. Inspect the codec tooltip. Click the speaker if the browser requires interaction.

<a id="events"></a>
## Recording and events

In **Cameras & Recording** choose SD, HD or SD + HD for continuous recording. Event SD and Event HD record on events. SD + Event HD adds event HD to continuous SD. HD requires a valid HD URL. Check fallback status on provider loss. Return to OFF to stop recording.

Open **Event sources → Add**. Set name, provider, camera mapping, post-recording (e.g. 30 seconds), heartbeat and retry. Save, select an event mode on the camera, trigger motion and check MOT → POST → idle. Check mapping, heartbeat and permissions for missing events. Use ⋯ to test, disable or restore a source.

| Provider | Minimum lab configuration and check |
|---|---|
| ISAPI | Enter the DVR HTTPS origin, an event-reading account and `cam01=1`. Check motion, schedule and Notify Surveillance Center on the DVR. |
| ONVIF PullPoint | Enter the device/event service, topic and boolean item for the camera. A single camera can use `cam01=*`. For multiple cameras select individual source tokens. |
| Software Motion | Map one SD stream with `cam01=SD`. Select Event Mode and check MOT and CPU load. The host supports up to two simultaneous workers. |
| HA WebSocket | Enter the HA origin and token in the private form. Save, edit when connected and map `cam01=binary_sensor.motion`. Toggle a test entity. |
| MQTT Event Provider | Enter `mqtt://broker.example.invalid:1883`, account, ON/OFF payloads and `cam01=lab/motion`. Publish updates periodically, including idle. Retained messages are ignored. |
| Webhook | Generate a token and map `cam01=event`. The LAN/VPN sender supplies heartbeat and state with timestamp and ID. |
| Manual | Map `cam01=manual`, select Event Mode, then use **Manual start/stop** on the lab camera. |

Send JSON via POST to `/nvr/events/webhook/SOURCE_ID` with the `X-NVR-Event-Token` header. Replace the timestamp with current Unix seconds (within 60 seconds) and use a fresh ID on every request. Use `pulse` for one event or `active` and `inactive` for state.

```json
{"camera":"cam01","state":"pulse","timestamp":0,"id":"sample_001"}
```

Under **Event snapshots** enable capture and set delay in seconds, days and MiB. Save, trigger a new event and check Playback. For grey snapshots with clear Live video, try a 1–2 second delay and check keyframes. Disable capture to stop new snapshots.

<a id="playback"></a>
## Playback

Choose camera, date in recorder time, SD/HD or Auto and playback source. Select recorded time or Latest. Filter Events by provider or select and download a recording under Files. HLS uses playlists, MP4 Range reads portions and Blob buffers a complete clip. Pending segments may still be open. Check date, filters and volume for gaps. For 503 try local playback or check remote connectivity and permissions. Stop releases the session.

<a id="storage"></a>
## Storage and backup

In **Storage & Backup** check the recording volume, free space, protected files and bitrate forecast. Admin can set the total quota, e.g. 10 GiB under a 20 GiB installation limit, and cap individual cameras. Reducing quota can remove clips immediately. Export important clips first. Verify camera, stream and interval before confirming deletion.

For Storage Guard errors check device identity, write permissions, space and bind. Restore storage before restarting recording. **Backup → Add destination** handles newly completed clips. Each destination has its own retention. See [NAS, SMB, S3, Drive, history and recovery](ARCHIVE-STORAGE.en.md).

<a id="ha"></a>
## Home Assistant

In **Integrations → Home Assistant · MQTT Discovery**, enter the HA broker, account, password and port. Use e.g. `broker.example.invalid`, 1883 on a trusted LAN or 8883 with TLS and trusted CA. TLS does not change the port. Enable Discovery, refresh and check the Mini NVR device and camera entities in HA → MQTT. For Offline check DNS, listener, ACL and certificates. Blank password retains the saved secret. Disable Discovery while the old broker is reachable and wait for retained cleanup before switching. The MQTT event provider is a separate input.

Add **Generic Camera** in HA using the Viewer account on the direct listener. Use `http://HOST:8088/nvr/snapshot/cam01.jpg` and `http://HOST:8088/live/cam01/index.m3u8`. Check the image and stream from HA’s network. Remove the integration when unused.

<a id="system"></a>
## System

- In **System → Overview → Mini NVR Backend**, select **Check new version** for the latest stable release. Admins can use **Check and unlock** for unverified maintenance jobs. Unlocking verifies services before closing the job without restarting them.

- **Overview** shows backend and MediaMTX versions. Filter **Logs** by service, interval and severity. Redact URLs and private data before sharing. Run **Diagnostics → Quick** for storage and services. Restarting MediaMTX interrupts viewing and recording.
- **General Settings** controls appearance, aspect ratio, Live defaults, passwords and 30/60/90-minute Admin idle timeout or no idle locking. Sessions still expire after 8 hours. Sign out when finished. HA manages Ingress viewing access.
- Use **Configuration backup** to export with encryption because the file includes camera and integration credentials. On the new host install and prepare storage first, export current settings then import. Review skipped items, mounts, OAuth, MQTT, separate Admin/Viewer access and a test clip. Video is excluded. Restore the previous export to undo.

### Advanced alerts

The bell shows in-app alerts. Existing webhook and ntfy rules run in the background. The current UI has no rule creation form. On Standalone, host administrators can back up and merge this example into `config/advanced.json` with the backend stopped. Preserve other entries and mode 0600. Do not edit files inside the App. Substitute a private HTTPS endpoint, set `enabled` to true and start the backend. Trigger a test event and check the receiver. The example has a 60-second cooldown. Set false again to disable.

```json
{"notifications":{"alerts":{"kind":"webhook","enabled":false,"url":"https://alerts.example.invalid/nvr","types":["event","offline","recovery"],"cooldown":60}}}
```
