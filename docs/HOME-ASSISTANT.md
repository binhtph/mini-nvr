# Mini NVR on Home Assistant

The experimental catalog uses `ghcr.io/binhtph/mini-nvr-ha` for AMD64 and ARM64. Check the published version in its manifest. The image, container fixtures and Supervisor test results are tracked separately. [Catalog and installation](https://github.com/binhtph/ha-addons/tree/main/mini-nvr) · [Test results](../TEST-RESULTS.md#nghiệm-thu-v290)

The catalog entry is in the binhtph/ha-addons repository under mini-nvr. A dedicated image target selects the homeassistant profile. The same engine serves HTTP requests behind a Supervisor-only ingress port. `/data` holds restorable App configuration, including the camera registry, SD/HD and event mappings, credentials, quota, settings and event state. Fresh App installs store video under `/media/mini-nvr`. Existing App state that selects the nested `recordings` directory continues using it. An App-only Supervisor backup excludes the media mount. A system backup that selects Media may include recordings.

After the catalog and image are approved, add https://github.com/binhtph/ha-addons in the App Store, refresh, install Mini NVR, configure an Admin password, quota and timezone, start and select Show in sidebar. Configure RTSP sources through Cameras. Leave `viewer_password` unset when using Ingress only. If you enable the direct port, set a nonempty Viewer password and test Basic Auth separately. HA login permits viewing, while Mini NVR Admin requires a nonempty password to make changes.

WebRTC is enabled by default. Keep the App network mapping at UDP 8189 and allow it from the viewing network. The App discovers IPv4 addresses using Supervisor's read-only `default` role. Configure `webrtc_hosts` and restart the App if the browser reaches the host via an address that discovery misses. Auto falls back to HLS when the browser can reach Ingress but cannot reach the UDP media listener. [Smart Live](SMART-LIVE.md)

## Ổ Media riêng / Dedicated Media storage

**VI** Gắn ổ phụ vào host hoặc VM HAOS. Vào **Settings → System → Storage**, thêm **Local disk storage**, chọn **Media** và đặt tên `camera`. Trong tab **Configuration** của Mini NVR App, đặt `recording_storage: camera`, lưu rồi khởi động lại App. Kiểm tra Diagnostics và thử phát một clip mới từ `/media/camera/mini-nvr`. Tính năng Local disk storage yêu cầu Home Assistant 2026.11 trở lên. [Hướng dẫn ổ đĩa HAOS](https://www.home-assistant.io/common-tasks/os/#local-disk-storage)

**EN** Attach a second disk to the HAOS host or VM. In **Settings → System → Storage**, add **Local disk storage**, select **Media**, and name it `camera`. Set `recording_storage: camera` on the Mini NVR App **Configuration** tab, save, and restart the App. Check Diagnostics and play a new clip from `/media/camera/mini-nvr`. Local disk storage requires Home Assistant 2026.11 or later. [HAOS local disk instructions](https://www.home-assistant.io/common-tasks/os/#local-disk-storage)

**VI** Để trống `recording_storage` để dùng kho mặc định hoặc kho `recordings` lồng đã có. Đổi kho giữ các clip tại vị trí cũ. Kho ghi cần duy trì ít nhất 2 GiB trống. Khi mount riêng bị mất hoặc chuyển sang chỉ đọc, Storage Guard chặn ghi và xóa. Sau khi Media hoạt động lại, khởi động lại App. Sao lưu clip riêng với bản sao lưu chỉ chọn App.

**EN** Leave `recording_storage` empty to use the default or existing nested `recordings` library. Switching libraries leaves clips in their original location. Keep at least 2 GiB free on the recording volume. If the selected mount disappears or becomes read-only, Storage Guard blocks recording and deletion. Restart the App after restoring Media. Back up clips separately from the App-only backup.

## Sidebar cho tài khoản HA thường / Sidebar for regular HA users

**VI** Quản trị viên HA bật **Show in sidebar** trong trang Mini NVR App. Tài khoản HA thường có thể dùng mục **Mini NVR** để xem live và phát lại. Cấu hình, đổi chế độ ghi và xóa bản ghi yêu cầu đăng nhập **Mini NVR Admin**. Chỉ cấp tài khoản HA cho người được phép xem các camera này.

**EN** A Home Assistant administrator can enable **Show in sidebar** on the Mini NVR App page. Regular HA users can then open **Mini NVR** to view live streams and play recordings. Settings, recording mode changes, and clip deletion require a **Mini NVR Admin** login. Give HA accounts to people authorized to view these cameras.

## HAOS acceptance in an isolated lab

For 2.9.2, follow the real Supervisor lifecycle check with a staged image digest. It uses two new guests, App-only and full backups, synthetic SD/HD streams, the actual HA owner login, Ingress, and a rollback to 2.9.1. See [Release process](RELEASE-PROCESS.md#repeat-the-supervisor-gate). Để cấu hình Discovery và Generic Camera, xem [tích hợp Home Assistant](INTEGRATIONS.md).

The local package builds from source. Extract its `mini_nvr_lab` directory under the lab's local Apps folder, then reload the store and install **Mini NVR Lab**. Use the `addons` share on HAOS. On the tested Supervised host, Supervisor 2026.11.0 reads `apps/local` under its data root. The lab slug keeps its App data separate from the catalog App. The recording path is shared with the catalog App, so use a lab with an isolated `/media/mini-nvr/recordings` directory. [Local App setup](https://contributors.home-assistant.io/apps/first-app/).

1. Install the lab package for the version under test and run the Ingress checks below with a lab camera. Record HAOS and Supervisor versions, CPU architecture, displayed App version and image ID.
2. Configure a fixture camera with continuous SD and event-triggered HD. Generate clips for both streams and create a partial backup selecting only the lab App. Check the archive for restorable configuration and absence of video. Test Media separately with a system backup whose selection includes Media.
3. Restore the App-only backup on a clean VM with no cached image or old media. Record the restored tag and image digest. Check the camera registry, SD/HD mapping, provider readiness, event start and stop, continuous SD recording and playback of a new event HD clip. Check that missing old files are absent in playback. Reattach the fixture media and verify playback of an old clip.
4. For the prior beta.1 local update and rollback fixture, replace the source folder with the versioned fixture and reload the store. The fixture reports `2.9.0-beta.2` and carries the beta.1 implementation. Check the version, readiness, settings, registry, Admin login and playback after updating. Restore the pre-update App backup with the original source in place and verify that beta.1 and playback recover.

Use an isolated camera for this sequence:

1. Confirm an unauthenticated direct Ingress-port request is denied. Log in through HA, load the CSS and JS, and confirm all requests stay inside the Ingress path.
2. Test a Live SD and HD iframe, playlist and actual media segment. Check first rendered frame and audio. Probe the same camera on LAN and in the HA mobile app.
3. Test Manual and Auto Playback, HLS init/media segments, MP4 Range 206 and file download. Confirm that a cookie scoped to this ingress session authorizes admin actions only after Mini NVR login.
4. Disconnect the camera and confirm the watchdog stays live. Simulate a missing/read-only recording mount on a disposable fixture. Check that recording and cleanup stop safely.
5. Record a test event, note settings, recreate, restore backup to a second lab instance, and verify event ownership, admin login, quota and playable recordings. Record actual hardware, digest, outcomes and timestamps.

With the optional authenticated direct listener, configure Generic Camera's Still Image URL as `http://<app-host>:<direct-port>/nvr/snapshot/cam01.jpg` and its stream source as the protected HLS playlist at `/live/cam01/index.m3u8` if supported by the client, or the camera's own RTSP stream. Supply credentials in HA privately. A snapshot can wake an OnDemand source. The endpoint allows one short-lived FFmpeg capture at a time. MediaMTX upstream ports are loopback-only. The v2.9.2 candidate provides [MQTT Discovery](INTEGRATIONS.md), [Smart Live](SMART-LIVE.md) and an [event gallery](OPERATIONS.md).

## Kiểm tra tác vụ restart / Restart maintenance

**VI** Trong Mini NVR, mở **Hệ thống → Tổng quan**. Khi tác vụ cũ hiện **Chưa xác định**, Admin có thể bấm **Kiểm tra để mở khóa**. App xác minh tiến trình bảo trì, trạng thái dịch vụ và kho ghi trước khi đóng tác vụ cũ. Nếu MediaMTX đã dừng và kho ghi an toàn, chờ hết thời gian chờ rồi bấm **Restart MediaMTX** để khởi động nó. Xem chi tiết ở **Hệ thống → Logs → Service restart**.

**EN** Open **System → Overview** in Mini NVR. For an **Unknown** maintenance job, an Admin can select **Check and unlock**. The App verifies the maintenance process, service and recording storage before closing the old job. When MediaMTX is stopped and storage is safe, wait for the cooldown and select **Restart MediaMTX** to start it. See **System → Logs → Service restart** for details.
