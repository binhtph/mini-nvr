# Kiến trúc 2.9.0-beta.3

Ba profile `standalone`, `docker`, `homeassistant` dùng chung server.py, cleanup.py và Web UI. Standalone dùng systemd, cron và MediaMTX container cũ. Hai target OCI cùng dùng MediaMTX 1.21.4, Nginx, FFmpeg, tini và supervisord. App target chọn profile qua biến môi trường trong image. Docker và App tách image tag để Supervisor chọn đúng cấu hình mà không cần override entrypoint.

Trong container, bootstrap xác minh mount `/data`, đọc cấu hình, tạo hash Admin lần đầu, lưu registry/config riêng khỏi recordings, và khởi chạy dịch vụ. Storage Guard dựa trên mount ID, loại filesystem, cờ read/write, device và inode. Scheduler dùng cùng lock với engine. Nginx giới hạn Ingress theo peer Supervisor, thu hẹp cookie path và chèn prefix vào asset/API. Playlist VOD dùng URL tương đối trong profile App. Health tách liveness, readiness, storage và snapshot trạng thái path. System Logs đọc log nội bộ đã lọc, giới hạn và rotate. [Security](SECURITY.md).

# Mini NVR v2.8.3.1

System → Diagnostics gọi POST /nvr/system/diagnostics qua Admin cookie, Origin và CSRF. Backend chạy duy nhất một Quick tại một thời điểm bằng status.sh đã cài, lấy runtime từ đường dẫn config của dịch vụ. Web nhận output đã lọc với giới hạn thời gian/dung lượng. CLI hỗ trợ cả Quick và Deep. Các thành phần recording/event/storage/playback theo baseline dưới đây.

# Kiến trúc Mini NVR v2.8.3

MediaMTX 1.21.4 nhận RTSP từ camera và xử lý luồng live cùng file recording. Backend Python trên host điều khiển registry, recording và event, lập chỉ mục recording, cung cấp API và điều phối playback. Web UI HTML/CSS/JS chạy sau Nginx. `cleanup.py` và cron tạo lớp bảo vệ lưu trữ riêng trên host.

| Thành phần | Điểm vào | Trách nhiệm |
| --- | --- | --- |
| MediaMTX | `mediamtx.yml` được tạo tại runtime, Control API cổng 9997 | Path `camNN` (SD) và `camNNhd` (HD), RTSP 8554, HLS 8888, Playback 9996, ghi segment vào bind mount `/recordings`. |
| Nginx và Web UI | `nginx.conf`, `web/index.html`, `web/nvr.css`, `web/nvr.js` | Cổng 8088, Basic Auth, proxy `/live/`, `/api/list`, `/api/get` và `/nvr/`. Live View SD/HD, bố cục/aspect ratio, bộ lọc, trạng thái live/recording, audio, Playback, Cameras, Events, Storage và System. |
| Backend | `server.py`, `mini-nvr.service`, `/nvr/health`, `/nvr/status` | `ThreadingHTTPServer` trên loopback 8091, registry động và hỗ trợ dữ liệu legacy, thêm/sửa/bulk/test/archive camera, chế độ ghi, dự báo lưu trữ, quản lý dịch vụ, log và Reconnect. |
| Live audio và Playback | `NVR.audio_*`, `NVR.recording_calendar`, `NVR.smart_step`, các route playback trong `Handler` | Audio relay dùng FFmpeg khi cần, timeline và lịch GMT+7, playback thủ công SD/HD, Auto ưu tiên HD nếu phủ thời điểm rồi dùng SD, xử lý gap theo tùy chọn, HTTP Range/HLS và tải file/remux tương thích. |
| Event Engine | `EventFeed`, `ExternalFeed`, `EventManager`, `NVR.event_worker` | Hikvision ISAPI, ONVIF PullPoint, Home Assistant WebSocket, MQTT, HTTP Webhook, Software Motion và Manual Recording. Cô lập event theo nguồn và mapping, quản lý readiness, heartbeat, post-recording, fallback và lịch sử event. |
| Storage Guard | `cleanup.py`, cron `camera-backup`, API quota, `storage_ok` và `guard` | Xác thực mount/path/device trước ghi/xóa, phối hợp qua `/run/camera-backup.lock`, quota mềm tổng/từng camera, hard cap từ cấu hình, giữ khoảng trống dự phòng và bảo vệ file còn mới/đang ghi. |
| Vòng đời | `fresh-install.sh`, `install.sh`, `resume-install.sh`, `rollback.sh`, `backup-project.sh`, `restore-project.sh` | Cài mới riêng, nâng cấp tại chỗ, khôi phục cài gián đoạn, rollback snapshot, backup cấu hình/code mã hóa và restore qua staging. |

## Recording, event và Software Motion

- Các mode là `OFF`, `SD`, `HD`, `BOTH`, `EVENT_SD`, `EVENT_HD`, `SD_EVENT_HD`. Mode cấu hình, quyết định event và trạng thái recorder thực tế là ba dữ liệu riêng. Khi nguồn event lỗi hoặc chưa sẵn sàng, các mode event có chính sách fallback SD để giữ recording khi storage an toàn.
- Hotfix v2.7.3.1 dùng `software_input_required` và `recording_path_config` chung cho `apply_mode` và `reconcile_cameras`. Camera ở Event Mode có mapping Software Motion hợp lệ đang bật giữ SD `sourceOnDemand=false` qua idle, motion, post-recording, fallback và guard. `record` thay đổi theo chính sách ghi. Khi tắt mapping hoặc rời Event Mode, SD trở lại chính sách thông thường. HD tiếp tục theo chính sách hiện hành.
- Software Motion dùng mapping `camNN=SD`, một worker FFmpeg trên luồng SD để phân tích frame. `EVENT_HD` vẫn ghi HD khi event active. Chỉ PATCH thuộc tính thay đổi. Một số chuyển đổi cấu hình có thể tái tạo MediaMTX path.
- `ONLINE` là runtime path ready. `IDLE` với `sourceOnDemand=true` biểu thị OnDemand đang chờ. `OFFLINE`, `UNKNOWN`, `UNAVAILABLE` và `ARCHIVED` giữ ý nghĩa riêng. Kiểm chứng HLS, recording mới và Playback cần bằng chứng độc lập.

## Vận hành và bảo mật

- Thao tác quản trị dùng phiên Admin, kiểm tra `X-NVR-Action` và Origin theo route. Webhook dùng token theo nguồn, giới hạn mạng tại Nginx và giới hạn kích thước. System Logs dùng nguồn allowlist, timeout, dung lượng giới hạn và redaction. Xem lại log trước khi chia sẻ.
- Reconnect v2.8.3 chỉ áp dụng từng path RTSP tĩnh đã xác nhận. Backend dùng maintenance/mode lock, cooldown 20 giây và guard khi đang ghi. Hai PATCH thay đổi tạm rồi phục hồi `sourceOnDemandCloseAfter`; hai lần reload có thể gây gián đoạn path đích. API xác minh việc phục hồi cấu hình và báo `online`, `ondemand` hoặc `unverified`. Lỗi phục hồi cần kiểm tra tay.
- Nhiệt độ theo lượt poll status hiện có. Backend duyệt thermal/hwmon, ưu tiên CPU, fallback SoC có nhãn riêng và hiển thị thiếu dữ liệu khi không có sensor phù hợp.
- Ở runtime, backend nằm tại `backend/server.py`, UI tại `webui/html/`, config tại `config/` và diagnostics tại `status.sh`. `install.sh` sinh systemd/cron từ runtime đã chọn. `.fresh-nvr` nhận diện cài đặt động. Cấu hình có credential nằm ngoài source. Xem [DEPLOYMENT.md](DEPLOYMENT.md) để phân biệt checkout, ZIP và runtime.
- `project-path.sh` có gợi ý thư mục mặc định và fallback lịch sử. Installer nhận `--project-dir` để chọn đích cụ thể. Diagnostics 1.1 mặc định theo vị trí script, nên CLI từ checkout cần trỏ runtime đã xác minh.
