# Kiến trúc Mini NVR v2.9.0-beta.3

Beta.3 đã phát hành dưới dạng prerelease. Ba profile `standalone`, `docker` và `homeassistant` dùng chung backend Python, Recording Engine, Event Engine, Smart Playback, Storage Guard và Web UI. Engine nền là 2.7.3.1, MediaMTX là 1.21.4. [Prerelease beta.3](https://github.com/binhtph/mini-nvr/releases/tag/v2.9.0-beta.3)

## Profile và ranh giới lưu trữ

| Profile | Tiến trình và điểm truy cập | Cấu hình và video |
| --- | --- | --- |
| Standalone | Backend chạy qua systemd trên host. Nginx phục vụ Web UI, cron chạy Storage Guard và MediaMTX chạy trong container riêng. | Runtime do installer chọn. Cấu hình nằm trong `config/`, kho video trên host được bind vào `/recordings` của MediaMTX. |
| Docker | Target `docker` từ Dockerfile chung. `tini` và `supervisord` quản lý backend, Nginx, MediaMTX và scheduler. Web UI mặc định dùng cổng 8088 qua Compose. | Volume cấu hình gắn tại `/data`. Kho video dùng bind mount riêng tại `/recordings`. |
| Home Assistant App | Target `homeassistant` từ cùng Dockerfile chọn profile qua `MINI_NVR_RUNTIME`. Catalog ở mức `experimental`, dùng image App riêng. Supervisor đưa Web UI qua listener Ingress 8099. | `/data` lưu registry camera, mapping SD/HD, Event Provider, quota và trạng thái cần khôi phục. Kho video mặc định ở `/media/mini-nvr`. Cấu hình cũ trỏ `/media/mini-nvr/recordings` tiếp tục dùng kho đó. |

Hai image `ghcr.io/binhtph/mini-nvr:2.9.0-beta.3` và `ghcr.io/binhtph/mini-nvr-ha:2.9.0-beta.3` có AMD64 và ARM64. Bootstrap xác minh mount bền vững `/data`, tạo hash Admin lần đầu và chuyển các đường dẫn cho backend qua cấu hình. Cache và log tiến trình có xoay vòng nằm dưới `/run/mini-nvr`. [Docker](docs/DOCKER.md) · [Home Assistant](docs/HOME-ASSISTANT.md)

Container Storage Guard kiểm tra mount ID, loại filesystem, quyền ghi, device và inode. Khi kho video thiếu, sai định danh hoặc chỉ đọc, cơ chế bảo vệ chặn recording và cleanup. Diagnostics vẫn có thể báo lỗi lưu trữ qua backend. `/data` chỉ dành cho dữ liệu khôi phục và cấu hình, còn video đi qua mount riêng. Scheduler dùng chung lock với engine. Các phép kiểm tra container tách `/nvr/live-health`, `/nvr/ready`, `/nvr/storage-health` và `/nvr/camera-health`.

Ingress giới hạn listener theo peer Supervisor, xác thực prefix trước khi dùng cho cookie và đường dẫn Web UI/API/live. Playlist VOD của App dùng URL tương đối. Backup Supervisor chỉ chọn App lưu cấu hình trong `/data`; một backup toàn hệ thống có chọn Media có thể chứa video. Kiểm kê backup riêng App trên HAOS VM và restore trên ha2 Supervised được ghi riêng. Restore trên HAOS sạch, pull khi máy đích chưa có image, và kiểm tra kho video thiếu hoặc gắn lại đều là **NOT RUN**. [Bảo mật](SECURITY.md) · [Báo cáo nghiệm thu](TEST-RESULTS.md)

## HA1 production

Chủ dự án đã nâng cấp Standalone từ `v2.8.3.1` lên beta.3 ngày 03/12/2026. Kiểm tra chỉ đọc sau nâng cấp xác nhận phiên bản runtime, mount kho video và bind của MediaMTX, Storage Guard, trạng thái ghi và Event Provider tại thời điểm quan sát. Snapshot của lần nâng cấp chứa `v2.8.3.1`. Theo dõi 24 giờ và kiểm tra EVENT HD tự nhiên của CAM09 là **NOT RUN**. [Kết quả HA1 production](TEST-RESULTS.md#ha1-production-sau-nâng-cấp-v290-beta3--03122026) · [Triển khai và rollback](DEPLOYMENT.md)

## Thành phần dùng chung

MediaMTX nhận RTSP từ camera, xử lý luồng live và ghi segment. Backend Python điều khiển registry, recording và event, lập chỉ mục recording, cung cấp API và điều phối playback. Web UI HTML/CSS/JS chạy sau Nginx. Bảng dưới đây dùng điểm vào Standalone để mô tả các thành phần.

| Thành phần | Điểm vào | Trách nhiệm |
| --- | --- | --- |
| MediaMTX | `mediamtx.yml` được tạo tại runtime, Control API cổng 9997 | Path `camNN` (SD) và `camNNhd` (HD), RTSP 8554, HLS 8888, Playback 9996, ghi segment vào bind mount `/recordings`. |
| Nginx và Web UI | `nginx.conf`, `web/index.html`, `web/nvr.css`, `web/nvr.js` | Cổng 8088, Basic Auth, proxy `/live/`, `/api/list`, `/api/get` và `/nvr/`. Live View SD/HD, bố cục/aspect ratio, bộ lọc, trạng thái live/recording, audio, Playback, Cameras, Events, Storage và System. |
| Backend | `server.py`, `mini-nvr.service`, `/nvr/health`, `/nvr/status` | `ThreadingHTTPServer` trên loopback 8091, registry động và hỗ trợ dữ liệu legacy, thêm/sửa/bulk/test/archive camera, chế độ ghi, dự báo lưu trữ, quản lý dịch vụ, log và Reconnect. |
| Live audio và Playback | `NVR.audio_*`, `NVR.recording_calendar`, `NVR.smart_step`, các route playback trong `Handler` | Audio relay dùng FFmpeg khi cần. Timeline và lịch theo múi giờ của profile, mặc định GMT+7 trên Standalone. Playback thủ công SD/HD, Auto ưu tiên HD nếu phủ thời điểm rồi dùng SD, xử lý gap theo tùy chọn, HTTP Range/HLS và tải file/remux tương thích. |
| Event Engine | `EventFeed`, `ExternalFeed`, `EventManager`, `NVR.event_worker` | Hikvision ISAPI, ONVIF PullPoint, Home Assistant WebSocket, MQTT, HTTP Webhook, Software Motion và Manual Recording. Cô lập event theo nguồn và mapping, quản lý readiness, heartbeat, post-recording, fallback và lịch sử event. |
| Storage Guard | `cleanup.py`, cron `camera-backup`, API quota, `storage_ok` và `guard` | Xác thực mount/path/device trước ghi/xóa, phối hợp qua `/run/camera-backup.lock`, quota mềm tổng/từng camera, hard cap từ cấu hình, giữ khoảng trống dự phòng và bảo vệ file còn mới/đang ghi. |
| Vòng đời | `fresh-install.sh`, `install.sh`, `resume-install.sh`, `rollback.sh`, `backup-project.sh`, `restore-project.sh` | Cài mới riêng, nâng cấp tại chỗ, khôi phục cài gián đoạn, rollback snapshot, backup cấu hình/code mã hóa và restore qua staging. |

## Recording, event và Software Motion

- Các mode là `OFF`, `SD`, `HD`, `BOTH`, `EVENT_SD`, `EVENT_HD`, `SD_EVENT_HD`. Mode cấu hình, quyết định event và trạng thái recorder thực tế là ba dữ liệu riêng. Khi nguồn event lỗi hoặc chưa sẵn sàng, các mode event có chính sách fallback SD để giữ recording khi storage an toàn.
- Hotfix v2.7.3.1 dùng `software_input_required` và `recording_path_config` chung cho `apply_mode` và `reconcile_cameras`. Camera ở Event Mode có mapping Software Motion hợp lệ đang bật giữ SD `sourceOnDemand=false` qua idle, motion, post-recording, fallback và guard. `record` thay đổi theo chính sách ghi. Khi tắt mapping hoặc rời Event Mode, SD trở lại chính sách thông thường. HD tiếp tục theo chính sách hiện hành.
- Software Motion dùng mapping `camNN=SD`, một worker FFmpeg trên luồng SD để phân tích frame. `EVENT_HD` vẫn ghi HD khi event active. Chỉ PATCH thuộc tính thay đổi. Một số chuyển đổi cấu hình có thể tái tạo MediaMTX path.
- `ONLINE` là runtime path ready. `IDLE` với `sourceOnDemand=true` biểu thị OnDemand đang chờ. `OFFLINE`, `UNKNOWN`, `UNAVAILABLE` và `ARCHIVED` giữ ý nghĩa riêng. Kiểm chứng HLS, recording mới và Playback cần bằng chứng độc lập.

## Vận hành và bảo mật

- Web UI dùng bộ từ điển VI/EN trong `web/nvr.js`. Nút cạnh theme cập nhật giao diện tại chỗ và giữ phiên live. Lựa chọn ngôn ngữ lưu riêng với theme trong trình duyệt, mặc định là VI.
- Diagnostics 1.2 có từ `v2.8.3.1`. **System → Diagnostics** gọi `POST /nvr/system/diagnostics` qua phiên Admin, Origin và kiểm tra CSRF. Backend chỉ chạy một Quick tại một thời điểm. Standalone gọi `status.sh` trong runtime đã suy ra từ đường dẫn cấu hình dịch vụ, với giới hạn 96 KiB và 120 giây. Docker và App dùng bộ báo cáo container riêng để đọc trạng thái storage, MediaMTX và log theo profile.
- Thao tác quản trị dùng phiên Admin, kiểm tra `X-NVR-Action` và Origin theo route. Webhook dùng token theo nguồn, giới hạn mạng tại Nginx và giới hạn kích thước. System Logs dùng nguồn allowlist, timeout, dung lượng giới hạn và redaction. Xem lại log trước khi chia sẻ.
- Reconnect v2.8.3 chỉ áp dụng từng path RTSP tĩnh đã xác nhận. Backend dùng maintenance/mode lock, cooldown 20 giây và guard khi đang ghi. Hai PATCH thay đổi tạm rồi phục hồi `sourceOnDemandCloseAfter`; hai lần reload có thể gây gián đoạn path đích. API xác minh việc phục hồi cấu hình và báo `online`, `ondemand` hoặc `unverified`. Lỗi phục hồi cần kiểm tra tay.
- Nhiệt độ theo lượt poll status hiện có. Backend duyệt thermal/hwmon, ưu tiên CPU, fallback SoC có nhãn riêng và hiển thị thiếu dữ liệu khi không có sensor phù hợp.
- Ở runtime, backend nằm tại `backend/server.py`, UI tại `webui/html/`, config tại `config/` và diagnostics tại `status.sh`. `install.sh` sinh systemd/cron từ runtime đã chọn. `.fresh-nvr` nhận diện cài đặt động. Cấu hình có credential nằm ngoài source. Xem [DEPLOYMENT.md](DEPLOYMENT.md) để phân biệt checkout, ZIP và runtime.
- `project-path.sh` có gợi ý thư mục mặc định và fallback lịch sử. Installer nhận `--project-dir` để chọn đích cụ thể. Trên Standalone, CLI Diagnostics 1.2 tìm runtime qua marker hoặc tiến trình `mini-nvr.service` và nhận `--project-dir` để chọn đúng đích. Quick chỉ đọc trạng thái, còn Deep có thể kích hoạt luồng OnDemand.
