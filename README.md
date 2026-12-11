# Mini NVR v3.2.0

Giao diện **Soft Flat** tinh gọn khớp chuẩn bản demo trên cả 3 nền tảng (Standalone, Docker Compose, Home Assistant OS App) với **6 màn hình hợp nhất** chia làm 2 nhóm (**GIÁM SÁT / QUẢN LÝ**), đầu trang 1 hàng hiển thị tên máy chủ + phiên bản hiện tại + huy hiệu bản mới ngay bên cạnh, **3 màu nhấn** (**Đơn sắc / Xanh / Hổ phách**), Sáng/Tối/Hệ thống, hộp thoại modal thay cho các khối xổ xuống rườm rà, thanh **TÀI NGUYÊN** **Xanh/Vàng/Đỏ** ở chân sidebar (tự chuyển xuống dưới khi thu gọn sidebar hoặc trên mobile kèm thanh 6 tab cố định dưới đáy), cùng hiệu ứng phản hồi nhấn nút; giữ nguyên 100% tính năng ghi hình, phát lại, sự kiện và sao lưu nhiều đích.

Clean **Soft Flat** Web UI matching the approved demo across all three platforms (Standalone, Docker Compose, Home Assistant OS App) with **6 consolidated screens** in two groups (**MONITORING / MANAGEMENT**), single-row header with hostname, current version and inline update badge, three accent presets (**Monochrome / Blue / Amber**), Light/Dark/System themes, clean modal dialogs instead of cluttered accordions, **Green/Amber/Red** resource meters in the sidebar (automatically moved to a bottom strip on collapsed desktop rail and mobile with a fixed 6-item bottom tab bar), and tactile button press feedback while preserving 100% of recording, playback, event and multi-destination backup features. [Hướng dẫn sao lưu](docs/ARCHIVE-STORAGE.vi.md) · [English](docs/ARCHIVE-STORAGE.en.md)

**Cài đặt và bản ghi đầu tiên / Install and play your first recording** · [Tiếng Việt](docs/USER-GUIDE.vi.md) · [English](docs/USER-GUIDE.en.md)

**Hướng dẫn theo tính năng / Feature guide** · [Tiếng Việt](docs/FEATURES.vi.md) · [English](docs/FEATURES.en.md)

**Tạo OAuth client cho sao lưu Google Drive / Set up Google Drive backup OAuth** · [Tiếng Việt](docs/ARCHIVE-STORAGE.vi.md#tạo-oauth-client-trong-google-cloud) · [English](docs/ARCHIVE-STORAGE.en.md#create-an-oauth-client-in-google-cloud)

Live View mở ngay lưới camera trên điện thoại. Sáu màn hình hợp nhất chia rõ: **Trực tiếp**, **Xem lại** (Timeline / Thư viện sự kiện), **Camera & Ghi hình** (Camera / Chế độ ghi / Nguồn sự kiện), **Lưu trữ & Sao lưu** (Ổ ghi / Sao lưu / Tự dọn), **Tích hợp** (Home Assistant MQTT Discovery + Generic Camera + Thông báo) và **Hệ thống** (Tổng quan / Nhật ký / Chẩn đoán / Cài đặt chung). Live View puts cameras first on phones, while six consolidated screens organize playback, cameras & events, storage & backup, integrations and system controls cleanly via underline sub-tabs and modal dialogs.

MQTT Discovery đưa trạng thái hệ thống và camera vào cùng device Mini NVR. Mỗi entity giữ nguyên định danh và topic. MQTT Discovery groups host and camera telemetry under one Mini NVR device. [Hướng dẫn MQTT và nâng cấp](docs/INTEGRATIONS.md)

MQTT Discovery có tùy chọn **Dùng TLS** cho broker MQTT thường trên cổng 1883 và TLS trên cổng 8883. MQTT Discovery supports plain and TLS listeners with a separate TLS setting. [Hướng dẫn MQTT](docs/INTEGRATIONS.md)

Bản 2.9.2 bổ sung MQTT Discovery, Smart Live, Camera Wizard và lưu trữ video từ xa. This version adds opt-in integrations, Smart Live, camera discovery and archive operations. See the [MQTT / Generic Camera guide](docs/INTEGRATIONS.md), [Smart Live guide](docs/SMART-LIVE.md) and [camera, retention and archive guide](docs/OPERATIONS.md).

Home Assistant App hỗ trợ chọn ổ Media riêng bằng `recording_storage` và mở Mini NVR từ sidebar bằng tài khoản HA thường. The Home Assistant App supports a dedicated Media mount and sidebar access for regular HA users. [Ổ ghi và sidebar](docs/HOME-ASSISTANT.md)

Docker và Home Assistant App tự bật WebRTC. Sau khi cài Standalone mới, dùng `standalone-webrtc.py` để chọn một hoặc nhiều IP LAN/VPN. Docker and the Home Assistant App enable WebRTC by default. Standalone operators can stage a WebRTC override for one or more LAN/VPN addresses. [Thiết lập WebRTC](docs/SMART-LIVE.md#standalone-trên-lanvpn)

Mini NVR gồm Standalone, Docker Compose và Home Assistant App. Hướng dẫn trên đưa người dùng từ cài đặt và đăng nhập đến phát và tải bản ghi đầu tiên. Web UI chuyển VI/EN tại chỗ, giữ phiên live và lưu ngôn ngữ riêng với theme. [Releases](https://github.com/binhtph/mini-nvr/releases)

## Triển khai

- **Standalone.** Dùng `fresh-install.sh` cho cài mới và full installer `install.sh --project-dir` cho nâng cấp. Xác minh checksum, chuẩn bị backup ngoài máy và chọn snapshot đúng lần nâng cấp khi rollback. [Hướng dẫn triển khai](DEPLOYMENT.md)
- **Docker.** Hai kiến trúc AMD64 và ARM64. Có thể build ứng viên từ checkout hoặc ZIP đã kiểm tra. Image công khai theo tag được ghi trong bản phát hành tương ứng. [Compose và persistent volumes](docs/DOCKER.md)
- **Home Assistant.** Catalog ở mức `experimental` cho AMD64 và ARM64. App dùng Ingress, lưu cấu hình khôi phục trong `/data` và mặc định ghi video vào `/media/mini-nvr` khi cài mới. [Hướng dẫn Home Assistant](docs/HOME-ASSISTANT.md)

## Nghiệm thu v2.9.1

Kết quả Standalone, Docker Compose và Home Assistant được ghi theo nền tảng và phiên bản image. v2.9.1 thêm quản lý snapshot cục bộ cho Standalone. [Biên bản kiểm thử](TEST-RESULTS.md#nghiệm-thu-v291) · [Releases](https://github.com/binhtph/mini-nvr/releases)

## Kết quả lịch sử của beta.3

- **HA1 production.** Chủ dự án đã nâng cấp Standalone từ `2.8.3.1` lên `2.9.0-beta.3`. Kiểm tra sau cài xác nhận phiên bản, mount và bind kho video, Storage Guard, trạng thái ghi và Event Provider. Snapshot rollback chứa `2.8.3.1`. Theo dõi 24 giờ và EVENT HD tự nhiên của CAM09 là **NOT RUN** cho beta.3. [Kết quả HA1 production](TEST-RESULTS.md#ha1-production-sau-nâng-cấp-v290-beta3--03122026)
- **HAOS VM và ha2 Supervised.** HAOS VM đã qua kiểm tra Ingress, live, ghi hình, playback trên hai camera thật và kiểm kê backup riêng App. Restore trên ha2 Supervised đã qua kiểm tra cấu hình, REC SD và playback EVENT HD, với image có sẵn trên ha2. Restore trên HAOS sạch và pull khi máy đích chưa có image là **NOT RUN**. [Kết quả từng môi trường](TEST-RESULTS.md) · [Các vấn đề đang theo dõi](KNOWN-ISSUES.md)

Quy trình chuẩn bị release và cập nhật catalog được ghi riêng theo từng repo. [RELEASE-PROCESS.md](docs/RELEASE-PROCESS.md)

## Diagnostics 1.2

Trong **System → Diagnostics**, đăng nhập Admin rồi chọn **Chạy Quick**. Báo cáo dùng cùng script với CLI, chạy trong quyền của backend, với log 10 phút và giới hạn 96 KiB / 120 giây. Quick thụ động với các stream OnDemand. Deep dùng CLI và có thể đánh thức camera.

Từ checkout hoặc runtime, chạy `bash status.sh`. CLI tìm runtime qua marker của bản đã cài hoặc cấu hình của `mini-nvr.service`. Dùng `bash status.sh --project-dir "$RUNTIME_DIR" --since 10` khi cần chọn đúng runtime. Chỉ thêm `--deep` trong phạm vi được duyệt để probe RTSP. CLI mặc định lưu báo cáo quyền `0600` tại `/tmp`. Báo cáo Web trả về trình duyệt. Khi status API timeout, phần camera diagnostics hiện `SKIP`.

Diagnostics 1.2 có từ `v2.8.3.1`, baseline đối chiếu và phiên bản rollback của lần nâng cấp HA1. Hướng dẫn của các phiên bản trước được lưu bên dưới theo phiên bản ghi trên từng tiêu đề. [Changelog](CHANGELOG.md)

---

# Mini NVR v2.8.3 — Stream Recovery & CPU Temperature (Release Candidate)

## Hướng dẫn lịch sử nâng cấp từ v2.8.2 lên v2.8.3

- Reconnect SD/HD thủ công từ Live View (↻) hoặc System → Overview → Camera status (Reconnect). Chỉ stream RTSP được chọn; Admin + xác nhận, không tự reconnect hoặc tự retry. Mở Logs (≡) cạnh stream để lọc chính xác tên path, không gộp `cam10` với `cam10hd`.
- System → Logs: bảng tổng hợp timestamp errors, recorder late sample, lỗi khác trên mẫu log MediaMTX đã tải (không phải tổng toàn bộ journal). Cảnh báo nếu HLS timestamp error, ≥10 late sample hoặc lỗi timestamp khác; không tự sửa/khởi động lại. Xem Backend logs cho các dòng `Web stream reconnect requested/result`.
- CPU temperature xuất hiện cạnh CPU trên thanh summary, cùng System → Overview. Đọc Linux sysfs `/sys/class/thermal` và `/sys/class/hwmon`; ưu tiên sensor CPU được nhận diện, lấy giá trị cao nhất; fallback sensor SoC có nhãn riêng, không lấy GPU/SSD làm CPU. Giá trị °C cập nhật theo status 10s, không thêm polling, không cần lm-sensors. Không có cảm biến đọc được: N/A/—; màu xám. Xanh dưới 70°C, cam từ 70°C, đỏ từ 80°C (ngưỡng tham khảo UI, không phải giới hạn nhiệt của mọi CPU). Không tự shutdown/throttle; chưa lưu lịch sử nhiệt độ hoặc gửi cảnh báo ra ngoài.
- Version footer và header dùng chung VERSION (installer điền cả hai, JS đồng bộ từ header); engine 2.7.3.1 là nhãn nền tảng giữ nguyên. status.sh Diagnostics 1.1 byte-identical.

Sao lưu cấu hình và video quan trọng; chọn thời điểm cho phép gián đoạn backend/event. Upload ZIP vào /tmp/:

```bash
mkdir -p /tmp/mini-nvr-283
unzip -o /tmp/mini-nvr-2.8.3.zip -d /tmp/mini-nvr-283
cd /tmp/mini-nvr-283/mini-nvr
sudo bash install.sh --project-dir /home/binh/mini-nvr
```

Không dùng upgrade-ui.sh: có API mới. Installer restart backend và tạo lại Web UI, không chủ động restart MediaMTX. Ctrl+F5; kiểm tra:

```bash
cd /home/binh/mini-nvr
cat VERSION
curl -fsS http://127.0.0.1:8091/nvr/health
curl -fsS http://127.0.0.1:8091/nvr/status | python3 -c 'import json,sys; print(json.load(sys.stdin).get("cpuTemperature"))'
systemctl is-active mini-nvr cron
./status.sh --deep --since 10
```

Installed HTML: `$BASE/webui/html/index.html` (source: `web/index.html`). Nếu không có sensor, kiểm tra `for z in /sys/class/thermal/thermal_zone*; do echo "$z"; cat "$z/type" "$z/temp" 2>/dev/null; done`. Giá trị sysfs thường là milli°C. Không đổi quyền /sys hoặc ghi vào sensor. Rollback: `sudo bash /home/binh/mini-nvr/backend/rollback.sh` (xem snapshot thực tế).

## Cơ chế Reconnect

POST `/nvr/cameras/reconnect` với Admin cookie, X-NVR-Action và Origin check hiện có, path allowlist `camNN`/`camNNhd` tồn tại và không archive, confirm `RECONNECT <path>`. Dùng maintenance lock và mode lock; cooldown 20s, kiểm tra storage/mount cho path đang ghi. Không chạy shell tùy ý, không sửa URL hoặc codec. Dựa trên source MediaMTX 1.21.4 `internal/core/path_manager.go` (`pathConfCanBeUpdated`, `doReloadConf`): đổi `sourceOnDemandCloseAfter` tạm thời rồi khôi phục giá trị gốc bằng hai PATCH đúng path. Không thay đổi `record`, `sourceOnDemand` hoặc settings/mode của Mini NVR. Hai lần reload cấu hình có thể làm stream được chọn ngắt/reconnect hai lần; live, audio relay hoặc bản ghi event có thể gián đoạn ngắn. Các camera khác không chủ động reset; nghiệm thu trên HA1 để xác minh. Không dùng khi đang có upgrade/restart; không tự reconnect định kỳ. Mode lock được nhả trước khi chờ online. FFmpeg detector hiện có tự reconnect theo logic cũ; không thêm worker. Không đảm bảo mọi lỗi HLS được sửa bằng reconnect.

UI chỉ thông báo `online` khi API cho thấy phiên mới online; `ondemand` khi cấu hình đã khôi phục nhưng chưa thấy phiên mới trên path OnDemand (mở Live View); `unverified` khi chưa xác nhận phiên mới. Không đồng nghĩa HLS/recorder đã hoạt động. Nếu PATCH/restore mất phản hồi, không tự retry; xem Backend log và kiểm tra path qua SSH. Có thể còn giá trị close timeout tạm thời nếu restore thất bại; `record`/`sourceOnDemand` không bị thao tác này sửa. Không xóa bản ghi. Không đổi MediaMTX image/firmware. Cơ chế được thiết kế từ MediaMTX 1.21.4. Xem kết quả hồi quy của phiên bản đi kèm ở [TEST-RESULTS.md](TEST-RESULTS.md).

Nghiệm thu: khi CAM10 đang hoạt động, lưu ý khoảng gián đoạn; chọn Reconnect SD, xác minh `cam10` mới online, HLS xem được, Recording Mode vẫn EVENT_SD, software motion worker reconnect, tạo motion và kiểm tra file Playback. Sau đó thử HD; xác minh các camera còn lại không có path reset. Nếu lỗi timestamp quay lại, dùng Logs shortcut và lưu báo cáo, không restart hàng loạt. Kiểm tra nhiệt độ thực tế và không nhầm sensor SoC với CPU. Kiểm tra Safari/iPhone riêng.

Manifest `UNCHANGED-FROM-V282-SHA256SUMS` lưu đối chiếu byte-for-byte với ZIP v2.8.2. Báo cáo v2.8.3 lúc đó ghi chưa nghiệm thu HA1 và nguyên nhân gốc lỗi timestamp còn mở. [TEST-RESULTS.md](TEST-RESULTS.md)

---

# Mini NVR v2.8.2 — UI Polish + System Logs (Release Candidate)

## Hướng dẫn lịch sử nâng cấp lên v2.8.2

Baseline: v2.8.1. Một nút theme Light/Dark/System, icon CPU/RAM/Disk với màu theo ngưỡng (70% cảnh báo, 85% cao), trạng thái camera dạng chấm, title trình duyệt lấy hostname từ API hiện có. Chấm xanh = RTSP online, đỏ = offline, vòng xanh dương = OnDemand idle, vàng = chưa biết. Trạng thái HLS của player MediaMTX được quan sát riêng qua iframe cùng origin (không đổi player, URL, RTSP, codec hoặc recording). Với camera chỉ có HD đang online, chấm camera tổng có thể xanh dù SD không online; chấm trên tile phản ánh chất lượng đang xem. Không sửa nguyên nhân HLS CAM10 nếu chưa có log thực tế.

Backup cấu hình mã hóa và video quan trọng, kiểm tra storage trước nâng cấp. Upload ZIP vào /tmp/ rồi chạy:

```bash
mkdir -p /tmp/mini-nvr-282
unzip -o /tmp/mini-nvr-2.8.2.zip -d /tmp/mini-nvr-282
cd /tmp/mini-nvr-282/mini-nvr
bash install.sh --project-dir /home/binh/mini-nvr
```

Không dùng upgrade-ui.sh: bản này thêm API log backend, cần full installer. Backend khởi động lại, Web UI được tạo lại, MediaMTX không chủ động restart. Event active và phiên Admin có thể reset. Sau đó Ctrl+F5, kiểm tra `cat VERSION`, `curl -fsS http://127.0.0.1:8091/nvr/health`, `./status.sh --deep --since 60`. Rollback theo snapshot do installer in ra hoặc script backend/rollback.sh.

## System → Overview / Logs

Overview giữ nguyên service management, System Logs nằm ở tab con riêng. Login Admin, chọn Backend, MediaMTX, Nginx/Web UI, Cron, Kernel hoặc Service restart. Chọn 10 phút/1h/6h/24h và tối đa 100/200/500 dòng mỗi nguồn, bấm Đọc log. Search camera (cam10), từ khóa hoặc level INFO/WARN/ERROR trên các dòng đã tải. Auto refresh 15s chỉ hoạt động khi đang xem tab Logs, trình duyệt đang mở, một nguồn đã được đọc và Admin còn hiệu lực. Chọn Tất cả (bundle) rồi Download để tải log tổng hợp; đặt Level All và xóa search nếu muốn tải mọi dòng đã thu thập. Copy có thể bị chặn trên HTTP thường; Download vẫn dùng được.

Endpoint POST /nvr/system/logs: chỉ Admin cookie, CSRF header và Origin check sẵn có; allowlist 6 nguồn, 6 giây và 96 KiB raw output/nguồn, single-flight, không shell, không đường dẫn hoặc unit do người dùng nhập. Redaction các dòng nghi có thông tin bí mật/URL/token; vẫn kiểm tra log trước khi chia sẻ. Nguồn không có quyền đọc/không có lệnh được báo unavailable. Không thêm access log Nginx, audit trail riêng hoặc tự chạy status.sh từ Web. `PrivateTmp=true` của backend được giữ nguyên, không mở host /tmp cho web. Báo cáo Diagnostics 1.1 vẫn lấy qua SSH tại /tmp/mini-nvr-status-*.log; script giữ nguyên checksum. Cron log phụ thuộc journal hiện có, không đảm bảo có mọi stdout cleanup.

## Storage

Storage → Quota ghi hình · Chỉnh dung lượng → Apply quota (Admin). Có thể tăng quota mềm tổng hoặc từng camera trong giới hạn hard cap và chỉnh giảm với xác nhận xóa video cũ. Backend vẫn giữ validation cũ; hard cap được đọc từ .env qua installer; không tự tăng hard cap, mount, format hoặc chuyển đĩa từ Web. Hiển thị hard cap và filesystem free rõ hơn. Nếu quota mềm đã bằng hard cap thì cần quản trị SSH sau khi kiểm tra dung lượng và dự phòng filesystem. Không thay đổi cơ chế cleanup.

## Trace CAM10 SD

Mở Live View CAM10 SD và giữ lỗi xuất hiện. Dùng System → Logs → MediaMTX → 10 phút, tìm cam10, kiểm tra HLS muxer error/timeout/404. So sánh với RTSP và playlist trực tiếp trên HA1:

```bash
curl -sS --max-time 20 -o /tmp/cam10-hls.m3u8 -w 'HTTP %{http_code}\n' http://127.0.0.1:8888/cam10/index.m3u8
ffprobe -v error -rtsp_transport tcp -show_entries stream=codec_name,width,height -of json rtsp://127.0.0.1:8554/cam10
docker logs --since 5m mediamtx 2>&1 | grep -Ei 'cam10|HLS|DTS|PTS'
```

RTSP PASS + HLS 404 không chứng minh camera mất kết nối. Kiểm tra log muxer, không tự đổi sourceOnDemand hoặc codec. Các stream, event và recording giữ nguyên.

## Phạm vi kiểm thử

Đợt kiểm thử v2.8.2 chưa chạy trên HA1 và chưa nghiệm thu Safari hoặc camera thật. Các manifest lưu dấu đối chiếu cho phiên bản này. [TEST-RESULTS.md](TEST-RESULTS.md) · [UNCHANGED-FROM-V281-SHA256SUMS](UNCHANGED-FROM-V281-SHA256SUMS) · [UI-SHA256SUMS](UI-SHA256SUMS)

---

# Mini NVR v2.8.1 — Service Management + Diagnostics (Release Candidate)

## Phạm vi / scope

UI v2.8 giữ nguyên. Bổ sung `status.sh` Diagnostics 1.1 (đúng file đã phát hành riêng) và hai thao tác Admin trong System → Service Management: Restart Backend, Restart MediaMTX. Recording/Playback/Event Engine và các API cũ giữ nguyên logic v2.7.3.1. Không thêm container, package hay Docker socket mount cho Nginx. Backend có thêm API quản trị và systemd transient job chạy trên host, không nhận shell command tùy ý từ Web.

## Nâng cấp từ 2.7.3.1 hoặc 2.8

Export encrypted configuration và sao lưu video quan trọng. Kiểm tra storage mount, `./status.sh` và API health. Tải ZIP, giải nén vào thư mục riêng:

```bash
mkdir -p /tmp/mini-nvr-281
unzip -o /tmp/mini-nvr-2.8.1.zip -d /tmp/mini-nvr-281
cd /tmp/mini-nvr-281/mini-nvr
bash install.sh --project-dir /home/binh/mini-nvr
```

**Không dùng upgrade-ui.sh cho 2.8.1**: API restart cần backend mới. Installer hiện có tạo snapshot gồm status.sh, backend, UI, config và VERSION, restart backend/recreate Web UI. MediaMTX không chủ động restart khi cài. Event đang active và phiên Admin có thể reset. Bản này thay thế status.sh đang cài bằng Diagnostics 1.1; bản cũ nằm trong snapshot. `systemd-run` là dependency host có sẵn trên hệ thống systemd thông thường; preflight kiểm tra trước khi thay đổi.

```bash
cd /home/binh/mini-nvr
cat VERSION
curl -fsS http://127.0.0.1:8091/nvr/health
systemctl is-active mini-nvr cron
./status.sh --deep --since 60
```

Ctrl+F5 trên Web UI. Kiểm tra VERSION=2.8.1 và API health. `status.sh` tự tạo báo cáo `/tmp/mini-nvr-status-<host>-<timestamp>-<id>.log` quyền 0600. Quick check mặc định, `--deep` probe từng stream tuần tự, `--since MINUTES` mặc định 10, 1..1440. Không xóa log tự động; báo cáo có redaction nhưng nên xem lại trước khi chia sẻ. Script là CLI, không có chức năng tải/chạy diagnostics từ Web trong bản này.

## Service Management

Mở System → Service Management. Chọn Restart Backend hoặc Restart MediaMTX, đọc cảnh báo, xác nhận, đăng nhập Admin nếu cần. Hai nút bị khóa đồng thời khi có tác vụ đang chạy, chưa xác định hoặc trong cooldown 15 giây. Poll trạng thái không gửi lại POST. Chờ trạng thái Thành công/Chưa thành công/Chưa xác định; HTTP 202 chỉ là tiếp nhận, không phải thành công. Nếu backend restart, Admin session cũ mất và cần đăng nhập lại. Nếu backend đã offline từ trước, Web không thể nhận lệnh restart: dùng SSH.

- Backend restart: `systemctl restart mini-nvr.service` qua transient job độc lập; verify InvocationID thay đổi, service active, API health trả ok. Có thể mất event active, phiên playback và detector process; không chủ động restart MediaMTX. Storage health hiển thị riêng.
- MediaMTX restart: tất cả camera có thể mất Live View/Recording một thời gian; có thể mất phần segment đang ghi. Helper kiểm tra storage mount, path, container bind/inode đang chạy và project; restart theo container ID đã inspect; verify StartedAt mới, container running, backend health/storage OK và các camera path được registry reconcile. Không chứng nhận từng camera đã online hoặc đang ghi: chạy deep diagnostics và kiểm tra recording/motion riêng. Không tự restart backend hoặc dịch vụ khác.
- Chỉ POST `/nvr/system/restart` với cookie Admin hợp lệ, CSRF header, JSON, Origin check, target allowlist backend/mediamtx, explicit confirmation. `GET /nvr/system/services` trả metadata an toàn của tác vụ gần nhất; Nginx Basic Auth vẫn áp dụng. Root-only file `config/web-service-job.json` lưu trạng thái qua restart, không chứa credential. Helper dùng transient timer/service `mini-nvr-web-maintenance-<id>`, chạy độc lập sau khoảng 2 giây và khóa cùng `/run/mini-nvr-maintenance.lock` với installer/rollback. No shell, no arbitrary target, no Docker socket mount into Web container. Chỉ chạy qua LAN/VPN tin cậy; không expose API loopback hoặc Docker socket.

### Troubleshooting / chưa xác định

```bash
curl -fsS http://127.0.0.1:8091/nvr/system/services
systemctl status mini-nvr --no-pager
systemctl list-timers --all 'mini-nvr-web-maintenance-*'
systemctl list-units --all 'mini-nvr-web-maintenance-*'
journalctl -u 'mini-nvr-web-maintenance-*' --since '15 min ago' --no-pager
docker ps -a --filter name=mediamtx
./status.sh --since 60
```

Nếu backend chết trước khi gửi lệnh, dùng `systemctl restart mini-nvr.service` qua SSH. Trạng thái unknown khóa thao tác mới để tránh restart trùng. Chỉ khi đã xác minh tất cả transient job/timer cũ không còn chạy, dịch vụ ổn định và không có bảo trì khác, Admin hệ điều hành mới được lưu bản sao và di chuyển file trạng thái `config/web-service-job.json` ra khỏi config để mở khóa. Không xóa file khi job còn hoạt động.

### Rollback

Dùng đường dẫn backup chính xác do installer in (hoặc `backups/latest` nếu chắc chắn là snapshot trước 2.8.1):

```bash
bash /home/binh/mini-nvr/backend/rollback.sh
```

Không dùng rollback UI riêng cho bản này. Chờ maintenance job hoàn tất trước rollback. Rollback khôi phục config snapshot, status.sh, backend, UI và VERSION; không chủ động xóa video, không đảo ngược các thay đổi API trực tiếp. Các thay đổi config sau upgrade có thể mất; export config trước rollback.

## Nghiệm thu

1. Chạy Diagnostics Quick/Deep, xác nhận log `/tmp`, 20 stream và storage guard. 2. Viewer không có Admin không được restart. 3. Admin Cancel không gửi request. 4. Restart Backend: một POST, chờ API phục hồi, đăng nhập lại; MediaMTX StartedAt giữ nguyên. 5. Restart MediaMTX trong maintenance window: xác nhận container restart, 20 stream và recording phục hồi, CAM10 Software Motion reconnect, Event Sources connected. 6. Kiểm tra theme, Playback, Event modes và Download. Không cố tình unmount thẻ đang ghi để test. 7. Theo dõi log và tài nguyên 24h. 

Tests: `selftest-v281.py`, `selftest-ui-v281.py` plus historical regressions. Actual systemd/Docker restart and HA1 production acceptance are **not tested in development**. No claim of zero recording interruption. `UNCHANGED-FROM-V28-SHA256SUMS` identifies unchanged files. Historical v2.8 baseline manifest below is archived as `V28-BASELINE-SHA256SUMS` and is not a current integrity manifest.

---

# Historical v2.8 UI-only documentation (do not use its upgrade-ui.sh instructions for 2.8.1)

# Mini NVR v2.8 — Modern UI/UX Edition (Release Candidate)

**UI release 2.8 / Engine 2.7.3.1.** Only the Web UI changes. Original backend, installer, MediaMTX, Nginx routing, recording, event providers, cleanup, authentication and API are byte-identical to the baseline. No extra dependency, CDN or runtime. Original `status.sh` in the full source archive is unchanged; the UI-only upgrade preserves the already installed Diagnostics 1.1 (or any local status script).

## Upgrade UI only (recommended for existing 2.7.3.1 HA1)

Extract this ZIP into a directory separate from the installed project. Run as root:

```bash
bash upgrade-ui.sh --project-dir /home/binh/mini-nvr
```

Preflight checks: canonical project, version 2.7.3.1/2.8, SHA-256 of runtime backend matches the baseline, running Nginx directory bind and device/inode, backend health and HTTP 401 without viewer credentials. If the preflight fails, stop and investigate rather than bypass the checks. The script backs up the original three UI files and VERSION to `backups/ui/<timestamp>-<id>`, replaces static assets individually, verifies the running Nginx view and health, then reports the backup path and exact rollback command. It does not restart services, alter config or overwrite status.sh. Close existing UI tabs while applying; reload with Ctrl+F5 when done. Static files are atomically replaced individually, not as a single multi-file transaction; a reload during the short deployment window can see mixed assets. Existing recording is unaffected by a browser reload; the viewer may reconnect. Backend reports 2.7.3.1 by design.

Rollback using the exact path printed by the upgrade:

```bash
bash upgrade-ui.sh --project-dir /home/binh/mini-nvr --rollback /home/binh/mini-nvr/backups/ui/EXACT_BACKUP_DIRECTORY
```

Do not use `backend/rollback.sh` for UI-only rollback: that is the separate full-install rollback. The original full install/fresh install scripts are retained for new installations; they restart services and can replace a custom status.sh. They are not recommended for upgrading the running HA1 from 2.7.3.1 just for this UI release.

## UI changes

- Light, Dark, System theme stored per browser; follows system theme in System mode. Sidebar collapses; phone menu collapses after navigation. Inline original outline SVG icons, no extra Nginx routes or font dependency.
- Compact header and summary strip; camera filters collapse; desktop multi-camera viewport sizing; mobile stacked view. Existing 1/4/8 modes and stream requests remain unchanged. Playback video placed first, timeline, original player controls and all download modes remain available. Aspect controls are a disclosure. Configuration, quota/delete and event source forms use inline expandable sections (not modal drawers), with original validation and confirmation flows. Click Add source/Edit to expand event editor.
- Async action buttons display spinner and elapsed time in a nonblocking task indicator; same action key is guarded while its existing promise is pending. No artificial success, no automatic retries. Stop and navigation remain available. Existing backend notices become dismissible toasts (retained until dismissed or replaced, including diagnostic results). Video wait feedback uses browser events; live viewer opening does not certify decoded frames. Actual backend or network duration is unchanged.
- Status refresh remains 10s, playback refresh 30s. Existing live iframe is not rebuilt for theme/layout chrome changes. Configuration row DOM is retained when its displayed fields do not change; manual camera options are not replaced if identical. This does not guarantee unsaved inputs survive a genuine camera registry/mapping change; existing rebuild semantics remain.

## Acceptance on HA1

1. Verify `cat VERSION` -> 2.8; `curl -fsS http://127.0.0.1:8091/nvr/health`; `./status.sh --deep --since 60` if Diagnostics 1.1 is installed. Verify MediaMTX and backend remain running, FFmpeg PID unchanged if stream stable.
2. Desktop: theme switch / system preference / browser reload, sidebar, 1/4/8 layout, filter, SD/HD, smart audio, fullscreen, camera status and Live View stop.
3. Playback: CAM09 EVENT_SD or EVENT_HD, CAM10 and mixed recordings; Auto, manual, skip gaps, calendar, timeline, MP4 Range, Blob, downloads, audio and aspect. Test real iPhone/Safari separately.
4. Admin: save/test with mock or spare camera only, delayed feedback, error, cancel, no duplicate POST, refresh while editing, event provider controls, quota and destructive actions only on disposable data, export/import on separate test instance.
5. Rollback UI using the printed backup only if required. Confirm VERSION and three assets, recording still healthy. Do not force test with real recordings or erase any production data.

Automated tests and baseline manifest: `TEST-RESULTS.md`, `BASELINE-SHA256SUMS`, `UI-SHA256SUMS`, `selftest-ui-v28.py`, `selftest-ui-deploy.py`. Tests require optional development Chromium/Playwright; nothing new is required on HA1. Real deployment and Safari playback remain unverified.

---

# Historical v2.7.3 / v2.7.3.1 engine documentation (retained)

# Mini NVR v2.7.3 — Smart Playback Engine (release candidate)

Lightweight Linux RTSP NVR — MediaMTX 1.21.4, Python, Nginx, FFmpeg. This release is an in-place upgrade from v2.7.2 (`VERSION=2.7.3`), with Auto Playback, unified SD/HD timeline/calendar, gap handling and event-filtered downloads. It preserves the seven v2.7.2 Event Providers, ISAPI health checks, conservative fallback, recording/audio/storage features and installer lifecycle. See section 13 for Vietnamese Smart Playback setup and acceptance and section 12 for event provider configuration. Local test results are in TEST-RESULTS.md; real HA1/browser acceptance is required.

## 1. Features and limits

- Up to 32 cameras (including archived), SD/HD separately, 1/4/8 Live View with pagination, aspect ratio per stream, smart AAC audio for one Live camera at a time.
- Continuous recording: OFF, SD, HD, BOTH. Event recording: EVENT_SD, EVENT_HD, SD_EVENT_HD (continuous SD + event HD). No video transcoding; only audio transcodes when required. H.264/H.265 playback depends on browser/device support.
- Up to 8 configured event sources total: ISAPI HTTPS/Digest, ONVIF PullPoint, Software Motion, Home Assistant WebSocket, MQTT, HTTP Webhook, and Manual Only. Each camera has one automatic source; manual triggers may overlay it. Multiple cameras may share one HA entity or MQTT topic. Automatic cross-provider OR/AND/failover and ONVIF topic auto-discovery are not implemented in this candidate; Home Assistant entity selection is available after initial connection. Different ISAPI sources may use the same channel ID. See section 12.
- Motion event VMD/active starts or extends recording; repeated notifications merge. No VMD for the post interval stops event recording. A heartbeat does not extend it. No RTSP channel 103 required. No HD pre-record buffer. HD on-demand startup/keyframe/API delays can miss the first seconds. If a source fails, mapping is missing/invalid, or idle event configuration is not verified READY, its Event Mode cameras fall back to continuous SD, subject to available storage; other sources continue independently.
- Live header: SD/HD = stream state (IDLE is normal for on-demand). REC SD / REC HD / REC SD+HD = recording evidence: API record enabled, online, valid storage, file updated within 180 seconds. WAIT SD/HD = recording enabled but not yet confirmed; REC ? = unknown API state; REC OFF = neither configured to record. REC is evidence, not proof of every frame. The viewed SD/HD stream and the configured recording mode remain independent. Fullscreen sits next to the name; indicators use a second compact row, wrapping on very narrow screens. A single filtered camera uses a full-width tile. AUD describes the viewed track, not guaranteed browser playback. Status updates every 10s without recreating live iframe. Filter uses a snapshot on Apply.
- Event configuration health: read-only HTTPS/Digest GETs with each source's existing TLS policy. EVT RDY = Motion enabled, Center enabled, recognized arming schedule currently active; EVT DIS = explicit DVR Motion OFF; EVT CTR = missing Center linkage in recognized trigger; EVT SCH = outside recognized schedule; EVT ? = missing, unrecognized, stale or unreadable information; EVT ERR = disconnected/unmapped; EVT OFF = Mini NVR Event Mode disabled. MOT/POST indicate received VMD/post timer. FB indicates SD fallback requested, not proof of successful SD writes. Last VMD comes from received event history. Connection/Ready does not prove the detector will trigger. No DVR configuration is changed.
- Playback: Auto (default) merges SD/HD and prefers playable HD at the selected wall time, with green SD, blue HD, yellow pending and orange events; explicit SD/HD still supported. Calendar and timeline summarize file metadata; Auto HLS verifies candidate files via ffprobe and opens independent per-file HLS sessions. See section 13. History per source keeps up to 2,000 completed events in 7 days (active event in RAM); an event marker does not guarantee video still exists. HLS fMP4 supports AAC copy and G711 to AAC, preserves video; MP4 Range/Blob original, download original or compatible MP4/AAC (single segment, size limits). Playlist stops at incompatible codec/audio layout changes. No automatic long clip concatenation.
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
| Backup password | Optional for Web UI `.nvrbackup`. Enter at least 12 characters to encrypt, or confirm an unencrypted download. The age passphrase/key is separate. |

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
mkdir -p /tmp/mini-nvr-273
unzip -o /tmp/mini-nvr-2.7.3.zip -d /tmp/mini-nvr-273
cd /tmp/mini-nvr-273/mini-nvr
bash fresh-install.sh --project-dir /home/binh/mini-nvr
```

Fresh prompts: type `FRESH`, recording directory `/mnt/sdcard/recordings` (must be empty), hard cap `20` GiB (default on external disk min(20, available−2 GiB), on root 1 GiB), maximum age `48h` (external default; root 30m), viewer password, optional 8-channel Hikvision preset (channels 1–7,9), a required Admin password. Leave both Viewer prompts blank to allow viewing without a login. Choose preset **N** when restoring backup. Portable default project path `/opt/mini-nvr` if not specified. Fresh refuses existing same-name containers, service/cron, legacy state or nonempty runtime directory; it no longer automatically replaces other instances. Use upgrade/resume or deliberate uninstall of old instance instead. No recordings deleted by installer.

Installer creates compose/YAML, `.env`, registry/config, cron guard, Nginx Basic Auth and backend unit. MediaMTX images pulled via Docker. External mount must be correct and pre-mounted; `.storage-mount` records mountpoint. Configure sources and recording modes manually after fresh install; no automatic Motion Detection changes on DVR.

## 5. Upgrade v2.7.2 to v2.7.3 (recommended path)

1. Export encrypted config from Web UI; save important video separately. Optional full snapshot (older runtime may have older backup helper). Confirm `df -h / /mnt/sdcard`, `findmnt /mnt/sdcard`, `./status.sh` and `curl -fsS http://127.0.0.1:8091/nvr/health`.
2. Unzip unified ZIP to **new** source directory as in section 4, then run:

```bash
cd /tmp/mini-nvr-273/mini-nvr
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

Expected `2.7.3`, `storageOK: true`, `RECORDINGS_DIR=/mnt/sdcard/recordings`, 20 GiB on HA1 (retention is your existing configuration). Refresh browser Ctrl+F5. Check 10 cameras and selected playback; verify status badges and existing ISAPI source. The upgrade does not deliberately restart MediaMTX; if stale bind is detected, stop and recreate MediaMTX manually only after verifying actual mounted storage, with recording interruption.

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

HA1 recommendation: CAM01–07 = test `SD + Event HD` one at a time; CAM08 Yoosee via DVR channel RTSP 9 = HD if audio needed (SD had no audio). Map CAM08 only after its ISAPI event channel verified. CAM09 independent Hikvision IP = HD, separate source if supported and tested; CAM10 EZVIZ AAC = SD until Software Motion acceptance; then SD + Event HD (ONVIF not confirmed). Camera RTSP source independent of event source. Source failure fallback is always SD in unified release. If backend stops completely MediaMTX may keep last mode; independent storage guard still runs. No high-availability guarantee.

### 6.1. Verify DVR settings (ISAPI health retained from v2.7.1)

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
| Web encrypted `.nvrbackup` | Camera registry/RTSP credentials, modes, quota, aspect, all event provider configs/passwords/tokens/mappings | No video, admin/viewer auth, physical mount/hard cap/retention, event history; portable host migration |
| Full encrypted `tar.gz.age` | Runtime project, config including all providers and history, auth hashes, compose/YAML, `.env`, storage settings and service templates | No recordings, no Docker images, no OS, no nested backups; disaster recovery/staged extraction |
| Upgrade local rollback | Previous runtime files/config, cron/unit and system templates | Not encrypted at rest; permissions 0700; no videos or full OS; same project only |
| Video backup | Selected original or compatible MP4 copied separately | Recording media is not included in any config archive |

### A. Portable Web backup

Configuration → Backup & Restore → backup password ≥12 chars → Export encrypted backup → Admin login if session absent. Save `.nvrbackup` off-host and separate password. Encrypted payload includes all provider credentials (not plaintext export), format backward-compatible with older `.nvrbackup`; old backups do not include ISAPI. Import to older releases may ignore new fields or reject new mode; do not downgrade via portable backup without converting modes first.

New host: mount storage first, Fresh Install preset N and sufficiently large hard cap, create new viewer/admin passwords. Import with original backup password and new host Admin. Restore validates source IDs, registry, mappings, quota and conflicts. **All event sources restore disabled** on host without existing sources; explicitly edit/save each source to enable after testing. Existing Event Modes fallback SD until source enabled. Imported sources do not automatically overwrite existing sources: when destination already has any sources, imported event sources are skipped and UI reports count; reconcile mapping manually. Camera import merges same IDs only if SD/HD source URLs identical, does not lower existing quota. Existing continuous modes in backup can immediately start recording; verify bandwidth/storage before import. No historical event metadata or video transferred by Web backup. Avoid running both hosts recording the same cameras simultaneously unless capacity verified.

### B. Full project backup (age)

Install age if missing. Run the installed helper as root; pick separate mounted backup destination or `/root`, not recording/web/config folder:

```bash
cd /home/binh/mini-nvr
bash backup-project.sh "/root/mini-nvr-$(date +%F-%H%M%S).tar.gz.age"
```

Prompts age passphrase. Option `--recipient age1...` uses trusted recipient key. New file only. Helper briefly stops backend, copies a private snapshot (0600/0700), resumes it **before prompting/encrypting**, keeps MediaMTX running in last mode; admin sessions reset and active event metadata may not survive restart. Uses maintenance lock and removes temporary snapshot on ordinary exit. Power loss/SIGKILL may leave plaintext private `backups/snapshot-*` directory; inspect/remove after verification, do not publish. Copy encrypted file off-host; save passphrase/private key separately. No scheduled backup included.

Staged recovery from full backup (source checkout, age installed):

```bash
cd /tmp/mini-nvr-273/mini-nvr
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

Keep source checkout separate. Test HA1 first. Copy source release into repository, not runtime; check `git status` and `git diff --cached` for secrets. Runtime `.env`, config, backend, webui, backups, recordings, age files excluded via `.gitignore`. Do not force-replace existing tags: if original v2.7 tag exists, create the new `v2.7.3` tag without replacing old tags.

```bash
cd /root/src/mini-nvr
git switch main
git pull --ff-only origin main
cp -a /tmp/mini-nvr-273/mini-nvr/. .
git add .
git status
git diff --cached --stat
git diff --cached
git commit -m "Mini NVR v2.7.3: smart playback"
git push origin main
git tag -a v2.7.3 -m "Mini NVR v2.7.3"
git push origin v2.7.3
```

## 11. Test and acceptance

Development tests use temporary files, media samples, mocked MediaMTX API and local HTTPS Digest server. `selftest-v271.py` covers motion/center/schedule states, stale/late checks, fallback and multi-source isolation. `selftest-event-https.py` verifies actual read-only health GETs alongside streaming over local HTTPS. `selftest-ui.py` uses optional Playwright+Chromium and inline mocked API, not real video or HA1. `selftest-lifecycle.py` tests isolated backup/restore shell flow with mocked age/systemctl (requires root). `selftest-backup-archive.py` tests staged extraction. See `TEST-RESULTS.md` for results. Real Docker/systemd upgrade/fresh/resume/uninstall, actual age encryption, multi-DVR real live recording and real browser playback on HA1 are not tested here. Accept on HA1 one camera at a time; test storage, session, event active/post/fallback, actual HD file, calendar, export/import on spare host, verified backup restore, SD/HD/AAC playback. Do not enable all cameras before validating source bandwidth/CPU/storage. Rollback if issues.

---

## 12. Hướng dẫn v2.7.2 — Multi-Protocol Event Engine (tiếng Việt)

### 12.1. Phạm vi và trạng thái bản phát hành

Đây là **release candidate** để nghiệm thu trên HA1. Không có truy cập SSH/thiết bị thật từ môi trường phát triển. Nâng cấp giữ cấu hình, quota, thư mục ghi hình, tài khoản, RTSP, retention và ISAPI cũ. Không bật provider hoặc thay mode của bất kỳ camera nào tự động. Không format SD. Không cài Home Assistant, broker MQTT hoặc OpenCV vào HA1. FFmpeg/FFprobe là dependency hệ điều hành, không được nhúng binary vào ZIP.

| Provider | Mapping ví dụ | Trạng thái READY |
|---|---|---|
| ISAPI | `cam01=1,cam02=2` | Kết nối + kiểm tra motion/center/schedule; VMD thực tế ưu tiên |
| ONVIF PullPoint | `cam09=*` hoặc `cam09=token1` | Subscription hoạt động và đã nhận trạng thái boolean khớp topic/source |
| Software Motion | `cam10=SD` | FFmpeg nhận đủ frame, detector đã có trạng thái |
| Home Assistant | `cam10=binary_sensor.motion` | Auth/subscription/snapshot và state đúng ON/OFF |
| MQTT | `cam10=mini-nvr/cam10/motion` | Subscribe + nhận payload live hợp lệ chưa hết lease |
| HTTP Webhook | `cam10=motion` | Request hợp lệ, trạng thái chưa hết lease |
| Manual Only | `cam10=manual` | Đã enable; không tự phát hiện |

Tối đa 8 nguồn cấu hình tổng cộng, tối đa 32 camera. Một camera chỉ có một provider tự động (mapping độc quyền). Có thể dùng chung sensor hoặc topic cho nhiều camera, manual overlay không hủy event của provider. Chưa có nhóm OR/AND/failover tự động, auto-discovery ONVIF, AI detection, cloud vendor API, HD prebuffer, giới hạn CPU hard riêng từng worker, tự cấu hình motion trên camera hoặc manual ngay trên tile live. Điều kiện AND/OR có thể xử lý bên Home Assistant rồi gửi webhook/MQTT; migration nguồn cần gỡ mapping cũ, không xóa video. Manual chỉ áp dụng camera có mapping và Event Mode. 

### 12.2. Cài mới / Upgrade / Resume

Các bước preflight, fresh install, restore, upgrade, uninstall, storage mount và rollback ở mục 3–11 vẫn áp dụng. Với HA1 đang chạy v2.7.2, dùng **install.sh** (không dùng fresh-install.sh). Trước upgrade: export encrypted backup trên Web UI, sao lưu video quan trọng riêng, xác nhận mount đúng và `storageOK:true`; lưu backup snapshot off-host nếu cần.

```bash
cd /home/binh/mini-nvr
cat VERSION
./status.sh
findmnt /mnt/sdcard
curl -fsS http://127.0.0.1:8091/nvr/health
command -v ffmpeg ffprobe
```

Sau khi chuyển ZIP mới vào HA1:

```bash
mkdir -p /tmp/mini-nvr-273
unzip -o /tmp/mini-nvr-2.7.3.zip -d /tmp/mini-nvr-273
cd /tmp/mini-nvr-273/mini-nvr
bash install.sh --project-dir /home/binh/mini-nvr
```

FFmpeg đã chạy trên HA1 trong benchmark, không cần nâng cấp. Nếu thiếu có thể dùng opt-in `NVR_INSTALL_DEPS=1` khi chạy fresh/install/resume. Nếu cần HA WebSocket và MQTT, có thể cài các gói tùy chọn bằng apt:

```bash
apt-get update
apt-get install -y --no-install-recommends python3-websocket python3-paho-mqtt
/usr/bin/python3 -c 'import websocket; import paho.mqtt.client; print("Event dependencies OK")'
```

Hoặc opt-in ngay khi nâng cấp (chỉ cài package thiếu):

```bash
NVR_INSTALL_DEPS=1 NVR_INSTALL_EVENT_DEPS=1 bash install.sh --project-dir /home/binh/mini-nvr
```

ONVIF dùng curl/stdlib SOAP, không cần Zeep. Gói MQTT và websocket chỉ cần khi dùng provider tương ứng; thiếu gói thì báo lỗi và SD fallback, không làm dừng ISAPI. Opt-in apt cần mạng repository và quyền root, không rollback các package OS khi rollback Mini NVR. Không tự upgrade FFmpeg nếu đã có cả ffmpeg/ffprobe. Giữ cổng backend 8091, MediaMTX 8554/8888/9996/9997 loopback. Cổng UI 8088 chỉ LAN/VPN. Không expose camera/HA/MQTT hoặc webhook ra Internet. 

Sau cài: `cat /home/binh/mini-nvr/VERSION` = 2.7.3; `systemctl is-active mini-nvr cron`; `curl -fsS http://127.0.0.1:8091/nvr/health`; Ctrl+F5. Kiểm tra đủ camera, storage, mode, audio, quota và ISAPI trước khi thêm nguồn. Installer sao lưu config và unit cũ; MediaMTX không chủ động restart, Web UI/backend có gián đoạn ngắn. Admin session và các event active RAM reset. Nếu lỗi, dùng installed `backend/rollback.sh` (mục 9); xác minh lại mode thực tế. Không import backup v2.7.2 vào 2.7.1 vì phiên bản cũ không hiểu provider mới.

### 12.3. Web UI và state machine

Settings/Recording Management → Unified Event Recording → `+ Add source` → chọn Provider → nhập Name, mapping, endpoint/token nếu cần, Post (15–120s), heartbeat (20–180s), retry (2–60s) → Save Event Source → chọn Event Mode ở bảng Recording Management → Apply. Khi edit, giữ mật khẩu bằng cách để trống (chỉ khi endpoint/user không đổi). Test/reconnect reset connection và trạng thái; Check ISAPI Configuration chỉ chạy GET cho ISAPI. Disable giữ mapping/credentials và fallback; Delete xóa nguồn/credentials/history nguồn đó, không xóa file ghi hình. Đổi loại provider bằng tạo nguồn mới sau khi bỏ mapping cũ. Event details chỉ dành Admin, không trả lại mật khẩu.

| Mode | Idle khi READY | Active / POST | Source lỗi hoặc state unknown |
|---|---|---|---|
| EVENT_SD | OFF | SD | SD |
| EVENT_HD | OFF | HD | SD |
| SD_EVENT_HD | SD | SD+HD | SD |
| OFF / SD / HD / BOTH | Giữ nguyên | Giữ nguyên | Giữ nguyên |

ISAPI lặp VMD active: gia hạn từ event cuối. HA, ONVIF, software và MQTT/webhook sử dụng level boolean; active liên tục giữ event, inactive bắt đầu post. MQTT/webhook phải refresh state định kỳ, quá lease chuyển UNKNOWN. `unknown`/`unavailable` (HA) không coi là OFF, chuyển fallback. Khi mất kết nối, active window có thể kết thúc sớm để fallback SD; manual đang active vẫn ưu tiên event mode, nhưng không vượt storage guard. Calendar orange là metadata, không chứng minh file video còn tồn tại. REC/WAIT vẫn theo API record + online + mtime/valid storage. Provider badge SWM/ONVIF/HA/MQTT/HOOK/MANUAL; MOT/POST; FB. `EVT RDY` với provider khác ISAPI nghĩa có trạng thái đã nhận, không chứng minh camera có motion detection cấu hình đúng.

### 12.4. CAM10 EZVIZ / Software Motion (ưu tiên nghiệm thu)

CAM10 đã xác minh SD H.265 768×432 10fps và HD 2304×1296 ~15fps, cả hai AAC 16kHz. HA1 4 cores, RAM 1787 MiB; benchmark cũ `scene` cuối 17% một core (~4.25% tổng) và 54.1 MiB RSS. Detector mới sử dụng grayscale frame difference (không phải cùng thuật toán `scene`), nên CPU thực tế cần đo lại. Không cần mở NAT hoặc truy cập camera trực tiếp; đọc luồng local MediaMTX `/cam10`.

- Provider: Software Motion; Name: EZVIZ-CAM10; Mapping `cam10=SD`.
- FPS 2; Changed pixel fraction 0.03; Pixel delta 20; ROI `0,0,100,100` (% x,y,width,height). Chỉ một camera cho mỗi source; luôn sử dụng SD local, mapping value chỉ là nhãn.
- Post 30s; Heartbeat 45s; retry 5s. Save, chọn `SD + Event HD`, acceptHD. Worker chỉ chạy khi camera ở Event Mode. `Waiting for Event Mode` khi vẫn SD/HD/OFF.
- Detector lấy frame xám 320×180, tính tỷ lệ pixel trong ROI có |delta| >= pixel delta so với frame trước. 2/3 frame vượt ngưỡng xác nhận motion; số phiếu giảm thì chuyển inactive, rồi giữ post. Score 0..1 được hiển thị tại source. Giảm fraction/delta tăng độ nhạy. Người đứng yên có thể hết motion; camera quay/IR/ánh sáng, mưa hoặc nén video có thể gây false positive. ROI theo ảnh đã scale, không theo tọa độ native. Không có AI nhận diện người.
- Worker `nice +10` so với backend (backend đã Nice=10), decoder/filter/output mỗi loại 1 thread; tối đa 2 worker toàn host. Không có per-worker hard CPU quota. Shared backend CPUQuota=150%, MemoryMax=384M, TasksMax=96 (cũ 100%, 320M, 64). Worker kiểm tra MemAvailable <160 MiB và RSS >128 MiB mỗi 5s thì dừng; retry theo cấu hình. 15s không có decoded frame thì reconnect; stale hoặc mất detector fallback SD. Không tự tăng worker. Mức resource mới phải nghiệm thu HA1; RAM budget không đồng nghĩa cgroup riêng, OOM tổng service có thể xảy ra. Nếu thấy lag/OOM, disable Software Motion hoặc đổi CAM10 SD ngay, rồi kiểm tra service.
- Kiểm tra SD/HD event: lúc không có motion HD không ghi; tạo chuyển động, quan sát MOT và REC SD+HD (WAIT HD trong lúc khởi tạo), ngừng motion, POST ~30s, quay lại REC SD. Mở Playback calendar để kiểm tra file thật và audio. Nếu detector không READY, SD vẫn ghi. HD không có prebuffer, có thể bỏ lỡ đầu event. Không bật auto-follow nếu false positive quá nhiều, nếu thay đổi đó phù hợp nhu cầu giám sát.

```bash
ps -C ffmpeg -o pid,ppid,%cpu,%mem,rss,etime,args | sed -E 's#(rtsps?://)[^@[:space:]]+@#\1***@#g'
vmstat 2 10
free -m
systemctl show mini-nvr -p MemoryCurrent -p CPUUsageNSec -p TasksCurrent
journalctl -u mini-nvr --since '10 min ago' --no-pager
for Z in /sys/class/thermal/thermal_zone*; do echo "$(cat "$Z/type"): $(awk '{print $1/1000 " °C"}' "$Z/temp")"; done
```

Đo 24h có live/playback, theo dõi swapping, run queue, nhiệt, timestamp file, SD quota/retention. CAM01–09 vẫn ưu tiên ISAPI đã có; software hoạt động với H.264/H.265 RTSP mọi hãng nếu FFmpeg giải mã được, nhưng không mở nhiều worker trên HA1.

### 12.5. ONVIF PullPoint

Chỉ áp dụng nếu camera có Events service và ONVIF user được cấp quyền. Không đồng nghĩa RTSP có ONVIF Event. Với CAM09 giữ ISAPI nếu đang hoạt động. CAM10 firmware/model chưa xác nhận ONVIF, chỉ biết RTSP NAT 25554; không dùng port RTSP cho SOAP. Tốt nhất VPN/LAN; không thêm public NAT chỉ để thử.

Provider ONVIF; Endpoint `https://camera.example/onvif/device_service` hoặc explicit event service `https://camera.example/onvif/events_service`; username/password ONVIF; TLS Verify hoặc SHA256 public-key pin (HTTPS); NAT override mặc định off. HTTP chỉ mạng tin cậy/VPN. Cấu hình `cam09=*` chỉ cho nguồn map đúng 1 camera; nếu nhiều kênh phải dùng exact source token, ví dụ `cam01=VideoToken1,cam02=VideoToken2`. Wildcard không xác minh kênh, không dùng cho DVR nhiều kênh. Topic suffix `CellMotionDetector/Motion`; boolean item `IsMotion`; source item `VideoSourceConfigurationToken`. Chỉnh theo XML thực tế, ví dụ human event vendor-specific cần đúng topic và item; không giả định chuẩn nào cũng hỗ trợ. `GetCapabilities` lấy XAddr khi endpoint device service, `GetEventProperties`, `CreatePullPointSubscription` PT120S, `SetSynchronizationPoint`, PullMessages PT8S, `Renew` mỗi 45s, best-effort `Unsubscribe`. WSSE UsernameToken PasswordDigest; HTTP 401 retry Digest. Đồng bộ thời gian/NTP camera và HA1; không tự sửa đồng hồ. ONVIF SOAP 1.2, no WS-Discovery, no GetProfiles GUI/auto token discovery, no vendor clock skew correction. Camera tự trả XAddr/SubscriptionReference khác origin bị từ chối trừ khi explicit NAT override; override chỉ giữ path/query và đưa về origin do Admin cấu hình, không theo redirect. Có thể có firmware không tương thích với SOAP action, WS-Addressing refs, authentication hoặc renewal. Khi chưa nhận boolean state đúng, `EVT ?` và fallback SD là bình thường. Validate active/inactive + expiry/reconnect trên camera thật; không coi Connected = motion verified.

### 12.6. Home Assistant WebSocket (không cần HA cài trên HA1)

Cài package `python3-websocket` trên HA1. Home Assistant có thể ở máy chủ riêng, miễn HA1 tới được URL qua LAN/VPN. Tạo tài khoản riêng với quyền tối thiểu phù hợp và Long-lived Access Token trong profile Home Assistant. Ưu tiên `wss://` hoặc `https://` với CA tin cậy; `ws/http` chỉ mạng tin cậy. Token có quyền theo tài khoản HA, không gửi ra ngoài hoặc chia sẻ log.

Settings → Unified Event Recording → Add source → Home Assistant WebSocket. Endpoint `https://ha.example.lan:8123` (hoặc `wss://...`). Password/Token: token HA; username không cần. Mapping:

```text
cam10=binary_sensor.motion_sensor_occupancy
```

Hoặc fanout cùng sensor:

```text
cam09=binary_sensor.front_door,cam10=binary_sensor.front_door
```

Nhập exact entity ID từ HA Developer Tools → States, hoặc lưu nguồn HA khi chưa có mapping, đợi Connected rồi Edit để lấy danh sách tối đa 2.000 entity ID từ snapshot. Chọn entity và camera, nhấn Add entity mapping, Save lại. Danh sách chỉ Admin thấy, không trả token hoặc state/attributes toàn HA. Active state `on`, Inactive `off` (case-sensitive); ví dụ cửa, PIR, mmWave, alarm, switch. Numeric sensor cần tạo binary template/automation bên HA để so sánh ngưỡng. Với một source, mọi mapping dùng chung cặp state. Save và chọn `SD + Event HD`; test ON/OFF. Native provider subscribe `state_changed`, `get_states` snapshot sau subscription, ping định kỳ và reconnect; `unknown` / `unavailable` / entity mất -> fallback. Sensor ON lúc backend restart sẽ khởi động lại event từ snapshot. Sensor OFF/ON thay đổi -> post và resume. Không cần YAML automation với native provider. Nếu cùng camera đã có ISAPI/Software Motion, bỏ mapping trước hoặc xử lý OR/AND trong HA và dùng một webhook/MQTT source thay thế. Không auto-record khi sensor ON nếu managed mode là OFF/SD/HD/BOTH.

### 12.7. HTTP Webhook

Provider HTTP Webhook, Name, mapping `cam10=motion` (value chỉ là nhãn), Generate webhook token hoặc token ngẫu nhiên tối thiểu 32 ký tự; copy trước Save vì token không hiện lại. Sau Save, UI hiển thị `/nvr/events/webhook/<source-id>`; dùng port 8088 (không expose backend loopback). Header `X-NVR-Event-Token`, không dùng viewer Basic Auth; Nginx chỉ cho RFC1918/localhost/IPv6 ULA; backend kiểm token độc lập, scope camera mapping, giới hạn payload 4 KiB, timestamp ±60s, id chống replay RAM 120s, 5 event/s/camera, cache giới hạn 512 id. Replay cache reset khi restart/edit. Token gửi qua HTTP không được mã hóa; dùng HTTPS private reverse proxy hoặc VPN. Không expose route qua public reverse proxy (private proxy address có thể vượt ACL), hạn chế firewall. 

```bash
# Trên LAN/VPN, đọc token ẩn; không đưa token vào history/argv.
read -rsp 'Webhook token: ' TOKEN; echo
read -rp 'Source ID: ' SID
printf 'header = "X-NVR-Event-Token: %s"\n' "$TOKEN" | curl -q --config - -fsS \
  -H 'Content-Type: application/json' \
  --data "{\"camera\":\"cam10\",\"state\":\"pulse\",\"timestamp\":$(date +%s),\"id\":\"$(openssl rand -hex 16)\"}" \
  "http://ha1:8088/nvr/events/webhook/$SID"
unset TOKEN
```

`active` giữ event cho đến inactive hoặc lease hết; `pulse` kích hoạt post một lần; `inactive` duy trì idle / kết thúc active và bắt đầu post nếu trước đó active. Cần gửi trạng thái mỗi ~20s với heartbeat 45s để không fallback khi idle. Dùng sender time đồng bộ NTP. Không gửi `unknown` thành inactive; ngừng refresh để lease hết. Trạng thái chỉ ảnh hưởng Event Mode. 

Ví dụ Home Assistant `configuration.yaml` (thay URL/source-id đúng, dùng trusted TLS/VPN):

```yaml
rest_command:
  mini_nvr_event:
    url: "http://ha1:8088/nvr/events/webhook/SOURCE_ID"
    method: POST
    headers:
      X-NVR-Event-Token: !secret mini_nvr_event_token
    content_type: "application/json"
    payload: >-
      {{ {'camera':'cam10','state':event_state,
          'timestamp':as_timestamp(now())|int,
          'id':now().strftime('%Y%m%d%H%M%S%f')} | to_json }}
    timeout: 10
```

Trong `secrets.yaml`: `mini_nvr_event_token: "YOUR_RANDOM_TOKEN"`.

```yaml
alias: Mini NVR CAM10 presence
triggers:
  - trigger: state
    entity_id: binary_sensor.motion_sensor_occupancy
    to: "on"
  - trigger: state
    entity_id: binary_sensor.motion_sensor_occupancy
    to: "off"
  - trigger: time_pattern
    seconds: "/20"
conditions:
  - condition: template
    value_template: "{{ states('binary_sensor.motion_sensor_occupancy') in ['on','off'] }}"
actions:
  - action: rest_command.mini_nvr_event
    data:
      event_state: "{{ 'active' if is_state('binary_sensor.motion_sensor_occupancy','on') else 'inactive' }}"
mode: queued
```

Để kết hợp nhiều sensor/AND/OR, dùng một template binary sensor HA hoặc automation điều kiện, gửi state tổng hợp. Không có API điều khiển DVR từ webhook. 

### 12.8. MQTT

Cài `python3-paho-mqtt`. Broker có sẵn trên máy khác hoặc LAN; không tự cài Mosquitto trên HA1. Provider MQTT → Endpoint `mqtts://broker.example:8883` (TLS CA verify) hoặc `mqtt://broker:1883` trên trusted network, username/password nếu cần; Mapping `cam10=mini-nvr/cam10/motion`; ON=`ON`, OFF=`OFF`; heartbeat 45s. Topic chính xác, không wildcard; subscribe QoS 1. Bỏ retained để không ghi do state cũ. Sender phải publish trạng thái live mỗi ~20s kể cả OFF; mất refresh -> SD fallback, reconnect không dùng retained. MQTT 1.x và 2.x callback adapter có trong code; local test sử dụng callback mock, chưa test broker thật.

```yaml
# Trong HA automation, trigger state + time_pattern như ví dụ webhook.
actions:
  - action: mqtt.publish
    data:
      topic: mini-nvr/cam10/motion
      payload: "{{ 'ON' if is_state('binary_sensor.motion_sensor_occupancy','on') else 'OFF' }}"
      qos: 1
      retain: false
```

Giữ conditions kiểm state hợp lệ như trên. Broker ACL chỉ cho sender publish topic của mình và Mini NVR subscribe. Khi test dùng `mosquitto_pub` từ máy có client, gửi ON/OFF non-retained, không in credential ra log.

### 12.9. Manual Recording

Trong Settings/Unified Event Recording chọn Manual camera, Duration 15–600s, Manual start / stop, đăng nhập Admin. Camera cần mapping và Event Mode. Manual dùng mode sẵn có (EVENT_SD ghi SD; EVENT_HD ghi HD; SD_EVENT_HD ghi cả hai); không override OFF hoặc continuous mode. Nếu muốn camera chỉ ghi theo thao tác, tạo Manual Only source, map `cam10=manual`, chọn Event Mode. Manual start gia hạn thời gian, stop chỉ hủy manual, không hủy automatic event đang active. Overlay có marker MANUAL; history giữ riêng, đọc chung timeline. Restart làm mất active manual trong RAM; history hoàn tất đã lưu. Storage guard vẫn áp dụng. 

### 12.10. Kiểm tra CLI và khắc phục sự cố

```bash
cd /home/binh/mini-nvr
./status.sh
curl -fsS http://127.0.0.1:8091/nvr/status | python3 -c '
import json,sys
s=json.load(sys.stdin)
for src in s.get("events",{}).get("sources",[]):
 print(src["name"],src.get("provider","isapi"),src.get("connected"),src.get("message"),src.get("score"),src.get("workerCPU"),src.get("workerRSS"))
for c,e in s.get("events",{}).get("cameras",{}).items():
 print(c,e.get("provider"),e.get("health",{}).get("state"),e.get("phase"),e.get("fallback"))'
```

| Symptom | Kiểm tra / hành động |
|---|---|
| ISAPI curl 90 | Pin riêng của camera; đối chiếu chứng chỉ từ nguồn tin cậy, không copy pin DVR khác |
| ONVIF different origin | URL returned nội bộ; dùng NAT override chỉ với explicit camera origin đã xác minh |
| ONVIF Connected / EVT ? | Chưa nhận đúng topic/state/source token; inspect bằng client ONVIF trên LAN; fallback SD |
| HA auth failed | URL/token/user, TLS và quyền; không đăng token trong log |
| HA unknown | Entity ID sai hoặc sensor unavailable; kiểm HA Developer Tools |
| MQTT/HOOK lease hết | Sender refresh ON/OFF, đồng bộ clock, ACL/token, retained=false |
| Software worker limit | Tối đa 2 worker; tắt một nguồn khác hoặc đổi mode khác để giải phóng slot |
| Software low memory / RSS | Disable nguồn, kiểm tra UniFi/Playback, memory/CPU/temp, không tăng quota bừa |
| WAIT HD | Kiểm tra stream HD có online, storageOK, free space, file mtime, GOP latency |
| Không có video dù có event | Event history không chứng minh ghi thành công; xem actual REC, MediaMTX logs và mount |
| Sau upgrade web lỗi | Ctrl+F5, `docker logs camera-webui`, `journalctl -u mini-nvr`, rollback nếu cần |

### 12.11. Test case nghiệm thu HA1 (thực hiện tuần tự)

Không xóa recordings để test. Trước khi thử nguồn mới chọn SD cho camera đó. Kiểm tra media quan trọng đã sao lưu, mount và free space đúng. Mọi trường hợp 'expected' dưới đây là nghiệm thu chưa được thực hiện trên HA1 từ môi trường phát triển.

| ID | Test / thao tác | Expected |
|---|---|---|
| A01 | Export backup, kiểm version/mount/health trước upgrade; chạy install | Snapshot, VERSION 2.7.2, 10 camera/mode/quota/retention giữ nguyên |
| A02 | Restart backend, Ctrl+F5, login viewer/admin | Session admin cũ invalid; viewer xem được; không lộ credentials |
| A03 | ISAPI DVR01 + CAM09 tạo motion, ngắt từng event source | VMD/POST, actual HD file, fallback SD độc lập; không ảnh hưởng source khác |
| A04 | CAM10 SWM add, giữ mode SD rồi chọn SD_EVENT_HD | Worker không chạy lúc SD, bắt đầu ở event mode; READY, CPU/RSS/score hiện |
| A05 | Tạo chuyển động CAM10 rồi ngừng | MOT -> REC SD+HD -> POST -> REC SD, có file HD/audio AAC |
| A06 | Camera xoay/IR, ánh sáng, ROI masking | Đo false positives, chỉnh threshold/pixelDelta, không kỳ vọng AI |
| A07 | Disable detector / ngắt stream / đổi mode SD | Worker giải phóng, FB SD nếu event mode, không bỏ qua storage guard |
| A08 | Thử source software thứ hai có camera riêng | Chỉ một worker; source thứ hai fallback (chỉ thử sau khi kiểm tra tải) |
| A09 | ONVIF camera hỗ trợ, đúng token, active/inactive, chờ >2 phút | PullPoint state, renew, post, reconnect; nếu XML không tương thích thì fallback |
| A10 | ONVIF endpoint trả URL khác origin, NAT override off/on | Từ chối mặc định; chỉ rewrite khi explicit, không follow redirect |
| A11 | HA sensor ON/OFF, HA restart, sensor unavailable | Snapshot reconnect, active/post, fallback khi unavailable; không hiểu unknown là off |
| A12 | HA một entity map hai camera rảnh | Cả hai camera đúng Event Mode, không map nhầm |
| A13 | Webhook token sai, camera ngoài mapping, timestamp cũ, replay | 403/400/duplicate; không kích hoạt event trái phép |
| A14 | Webhook pulse, heartbeat active/inactive, ngừng heartbeat | Post, sustained, fallback khi lease hết; test từ LAN/VPN |
| A15 | MQTT live ON/OFF và retained cũ, ngắt broker | Retained bị bỏ; lease fallback; reconnect cần live state |
| A16 | Manual start/stop khi automatic active; hết duration | Manual overlay theo mode, stop không hủy automatic; timeout kết thúc |
| A17 | Test SD/HD playback iPhone/desktop, AAC/G711, calendar | File thật decode được, calendar event độc lập file, status đúng |
| A18 | Storage guard dry review, không ngắt SD đang ghi thật | Không bypass guard; nếu test mount, chỉ trên host spare/fixture |
| A19 | Web backup export/import trên host spare | Credentials mã hóa, restore sources disabled, không overwrite source cũ |
| A20 | Full age backup, decrypt stage trên spare, rollback/reinstall | Không có video trong archive; restore không tự overwrite; rollback giữ video |
| A21 | 24h cùng UniFi/MediaMTX, live multi-camera, playback | Không OOM/restart bất thường, CPU/RAM/temp/latency trong ngưỡng chấp nhận; ghi đầy đủ |

### 12.12. Tham khảo protocol và giới hạn kiểm thử

- ONVIF event WSDL: https://www.onvif.org/ver10/events/wsdl/event.wsdl
- Home Assistant WebSocket: https://developers.home-assistant.io/docs/api/websocket/
- Home Assistant REST command: https://www.home-assistant.io/integrations/rest_command/
- Paho MQTT: https://eclipse.dev/paho/files/paho.mqtt.python/html/
- FFmpeg: https://ffmpeg.org/ffmpeg-filters.html

Xem `TEST-RESULTS.md` trong ZIP để phân biệt test đã chạy, mock, timeout và acceptance chưa chạy. Đây là candidate; không cam kết ONVIF compatibility trên mọi firmware hoặc production HA1 ổn định 24/7 trước khi nghiệm thu. Giữ ISAPI đang hoạt động, triển khai CAM10 Software Motion trước, bật các provider mới từng nguồn. Automatic multi-provider OR/AND/failover và ONVIF capability/topic GUI, dedicated cgroup worker, live manual button, cloud API và AI là hạng mục sau khi nghiệm thu candidate.

## 13. Mini NVR v2.7.3 — Smart Playback Engine (tiếng Việt)

### 13.1. Nâng cấp và bảo toàn dữ liệu

Khuyến nghị từ v2.7.2 đã hoạt động ổn định. Không chạy Fresh Install trên HA1. Không có dependency mới, schema config mới, thay đổi codec, MediaMTX, worker limit hoặc retention. Installer cũ vẫn kiểm tra mount/bind, snapshot và tự rollback nếu lỗi. Backend/Web UI gián đoạn ngắn, phiên Admin và event đang active trong RAM có thể reset. Tránh nâng cấp lúc đang cần ghi Event HD quan trọng. Export encrypted config và sao lưu clip quan trọng trước. Không chạy trực tiếp tại thư mục runtime/source lẫn nhau.

```bash
cd /home/binh/mini-nvr
cat VERSION
./status.sh
findmnt /mnt/sdcard
curl -fsS http://127.0.0.1:8091/nvr/health
# Sau khi upload ZIP lên /tmp:
mkdir -p /tmp/mini-nvr-273
unzip -o /tmp/mini-nvr-2.7.3.zip -d /tmp/mini-nvr-273
cd /tmp/mini-nvr-273/mini-nvr
bash install.sh --project-dir /home/binh/mini-nvr
cd /home/binh/mini-nvr
cat VERSION
systemctl is-active mini-nvr cron
./status.sh
curl -fsS http://127.0.0.1:8091/nvr/health
```

Kỳ vọng VERSION `2.7.3`, health `ok=true, storageOK=true`, các mode/registry/source hiện có còn nguyên. Ctrl+F5. Dependency opt-in của v2.7.2 vẫn áp dụng nếu cần provider HA/MQTT; không bật thêm nếu đã cài đủ. Không cần restart MediaMTX chỉ để dùng Auto. Nếu không thể nghiệm thu, dùng `bash /home/binh/mini-nvr/backend/rollback.sh` (snapshot trước upgrade), xác minh VERSION, config, recording thực tế và nguồn event. Không xóa video khi rollback; không khôi phục được video đã cleanup. Mục 9 của tài liệu mô tả thêm quy trình.

### 13.2. Sử dụng Playback

1. Chọn Playback → camera → Stream `Auto (HD ưu tiên)` (mặc định nếu chưa lưu preference). SD/HD thủ công vẫn có. Chọn lịch/ngày, giờ hoặc click timeline. Các khung 15/30 phút, 1/3/6/24 giờ hỗ trợ tìm event.
2. Auto hiển thị cả hai lane: xanh lá SD, xanh dương HD, vàng pending, cam event. Lịch có chấm SD/HD riêng và event; click ngày nhảy tới file playable đầu tiên theo metadata. Ngày có event không nhất thiết có video. Calendar/timeline cập nhật định kỳ; duration trong overview là ước tính, không probe mọi file.
3. Chọn `Khoảng xem` 5–60 phút, `Skip gaps (Auto)` rồi Play HLS. Auto ưu tiên HD tại thời điểm đã chọn, kể cả khi mode hiện tại OFF/SD nhưng còn video HD cũ. Nếu không có HD, dùng SD; nếu không có cả hai, skip sẽ nhảy đến bản ghi tiếp theo trong khoảng xem, nếu tắt skip thì dừng. Khoảng xem là thời gian đồng hồ, không phải tổng số phút video. Không tự phát vượt mốc kết thúc. Hết khoảng hiện tại thì chọn mốc khác. Nhãn AUTO → HD/SD thể hiện luồng được chọn cho phiên, không phải chất lượng Live hoặc mode recording.
4. Với CAM09 EVENT_HD: Auto tìm bản ghi HD; nếu SD cũ hoặc fallback SD có tại mốc đó thì Auto dùng SD. Chỉ chọn HD nếu muốn xem đúng các file HD. CAM10 và CAM01 SD_EVENT_HD: Auto xem SD liên tục và chuyển HD tại vùng có file HD playable. Không sửa recording mode để sử dụng Auto.
5. Khi đổi camera, Stream, ngày, giờ, zoom hoặc click mốc khác, phiên đang phát dừng. Stop hủy request đang chờ và player; nhấn Play HLS để bắt đầu tại mốc mới. Seek bằng thanh video chỉ trong file đang phát; seek toàn timeline bằng click rồi Play HLS. Trình phát có thể yêu cầu bấm Play sau khi đổi stream tùy autoplay/browser. Stream preference và skip lưu tại localStorage của trình duyệt, không đưa vào backup config.
6. Mở Events theo provider, chọn bộ lọc; Previous/Next chỉ trong khung giờ đang tải và theo filter. Chọn event để tìm video, không mặc định xác nhận video tồn tại. Event marker không phải bằng chứng đã ghi đủ frame. Provider metadata từ feed lịch sử đã được identity check, dữ liệu lịch sử cũ không lưu tên sensor/chi tiết topic tại thời điểm event nên không suy diễn.

### 13.3. Download và tương thích

Tại mốc được chọn, UI lấy HD playable theo timeline metadata, nếu không có HD lấy SD. Khi ở gap và Skip bật, link chọn file tiếp theo; khi Skip tắt không đưa link của file khác mốc. Nhãn download chỉ rõ SD/HD. MP4 Range/Blob phát một file/clip bằng luồng được chọn, **không** tự chuyển SD/HD; chỉ Play HLS Auto tự chuyển. MP4 Range và link gốc bảo toàn dữ liệu. Compatible MP4 đổi audio G711 sang AAC nếu cần, không đổi HEVC thành H264; trình duyệt vẫn cần hỗ trợ codec video. Blob có giới hạn 32 MiB cũ, không dùng cho archived camera. 

Mục Events cung cấp link tải từng file playable giao với event trong khung giờ và filter hiện tại, tối đa 180 link; file nguyên gốc có thể bắt đầu sớm/kết thúc muộn hơn event. Không triển khai xuất ZIP lớn/all-events tự động, cắt chính xác event hoặc ghép nhiều độ phân giải thành một MP4. Không transcoding video, không phát sinh bản ghi thường trực. Nếu cần xuất chứng cứ, chọn file gốc, lưu riêng ngoài thẻ nhớ trước cleanup. Các giới hạn remux/cache của v2.7.2 giữ nguyên (file đầu vào 48 MiB, cache 96 MiB, audio remux khi cần).

### 13.4. Backend, bảo mật và giới hạn

- API hiện có `/nvr/timeline`, `/nvr/calendar`, `/nvr/events/history`, `/nvr/playlist`, `/nvr/file/...` không bị loại bỏ. UI gọi timeline/calendar SD và HD song song ở Auto. `GET /nvr/events/history` bổ sung trường `provider` cho mỗi interval (isapi/onvif/software/homeassistant/mqtt/webhook/manual); vẫn giữ `start,end`.
- `POST /nvr/smart/step` chỉ đọc, cần `X-NVR-Action: 1`, JSON; backend loopback, viewer Basic Auth qua Nginx. Không thêm port hay quyền public. Body `{"camera":"cam09","start":"2026-12-01T18:30:00+07:00","end":"2026-12-01T18:45:00+07:00","skip":true}`. `camera` phải là camera đã đăng ký (không truyền URL hoặc đường dẫn file); tối đa 60 phút và timezone bắt buộc. `done=true` khi không có file hoặc strict gap. Trả `quality,path,start,end,seek,cut,next,skipped,fileId,segments,url`. `start/end` là phạm vi wall clock được chọn cho bước, `seek/cut` là offset trong file; `next` làm tròn lên mili giây để tránh lặp ranh giới dưới 1ms. `url` là HLS VOD session nội bộ. Không ghi log credential. Ví dụ:

```bash
curl -fsS -H 'X-NVR-Action: 1' -H 'Content-Type: application/json' \
  -d '{"camera":"cam09","start":"2026-12-01T18:30:00+07:00","end":"2026-12-01T18:45:00+07:00","skip":true}' \
  http://127.0.0.1:8091/nvr/smart/step
```

- Mỗi bước chọn một file, probe duration/codec/audio thật; ưu tiên HD nếu cover thời điểm đó, SD được cắt phiên phát tại thời điểm HD tiếp theo có thể đọc. File pending/corrupt/đã xóa bị bỏ qua khi phát hiện; file có thể bị cleanup sau bước chọn, khi lỗi phát thì chọn mốc/Refresh lại. Không sửa/xóa file bằng API này. Overview dùng mtime để chọn ứng viên gần nhất (lookback tối đa 600s, 24 probe/step, deadline khởi động probe ~25s, mỗi ffprobe timeout 10s), không bảo đảm tìm mọi file nếu metadata sai lệch lớn. Probe cache, storage guard và kiểm tra inode/mtime giữ nguyên. Một khóa lập Auto dùng chung giúp giới hạn tải; concurrent step có thể nhận 409 và người dùng thử lại. Các API cũ và storage guard vẫn chạy.
- Không ghép HLS nhiều codec/độ phân giải vào một playlist. Auto mở phiên HLS độc lập mỗi file; có thể ngắt/buffer ngắn ngay cả khi cùng chất lượng. Không hứa seamless, không đảm bảo browser hỗ trợ HEVC, không tự hạ SD chỉ vì trình duyệt không decode HD. HLS timeupdate/ended điều khiển chuyển phiên; ranh giới hình ảnh có thể lệch nhẹ do browser/keyframe. MP4 Range/Blob/SD thủ công vẫn là fallback. Một phiên HLS mới không phải FFmpeg Motion worker. Backend giữ 24 session/1h; nhiều viewer đồng thời cần kiểm tra tải và retry nếu session hết hạn.
- Timeline/calendar dùng scan cache cũ (4s), file newest/recent có thể chưa playable; event HD ngắn phải đợi đủ tuổi/hoàn thành theo quy tắc storage v2.7.2. Chưa triển khai pre-record HD. Không tự failover nhiều automatic provider. Không có thêm database hoặc background transcoding.

### 13.5. Acceptance P01–P16 trên HA1

Thực hiện từng camera, ưu tiên CAM09 và CAM10. Không giả lập lỗi bằng unmount thiết bị đang ghi, không xóa file production để test. Dùng máy spare/temp nếu cần test lỗi storage/cleanup. Đánh dấu PASS chỉ sau khi xem video thật.

| ID | Test | Expected Result |
|---|---|---|
| P01 | Camera chỉ có SD, chọn mốc có SD | Auto → SD, audio nếu có |
| P02 | Camera chỉ có HD, chọn mốc có HD | Auto → HD |
| P03 | CAM09 EVENT_HD, tìm thời gian motion | Timeline HD/event; Auto phát file HD; SD chỉ khi file cũ/fallback tồn tại |
| P04 | SD_EVENT_HD với event nằm giữa SD | Timeline cả 2 lane; Auto chọn HD tại mốc giao nhau |
| P05 | Play trước event, qua event, hết event | SD → HD → SD, chấp nhận buffer ngắn; không trộn codec |
| P06 | Gap giữa 2 event; bật/tắt Skip | Bật nhảy đến file kế tiếp trong cửa sổ; tắt dừng |
| P07 | Bản ghi từ mode cũ và mode mới | Auto dựa trên file, không phụ thuộc mode hiện tại |
| P08 | Có SD do fallback | Auto tìm SD nếu không có HD |
| P09 | Calendar có SD/HD/event; filter provider | Đúng các dấu chấm; history lọc theo provider, không cam kết video |
| P10 | Click timeline/previous-next, Stop, đổi camera | Phiên cũ bị hủy; Play bắt đầu tại mốc mới; không phát stale |
| P11 | G711/AAC/no audio | HLS audio phù hợp; không sửa video nguồn; nếu lỗi kiểm tra manual |
| P12 | iPhone Safari, PC Chromium | Test H264/HEVC native, chuyển file, autoplay và audio; thử MP4 Range nếu cần |
| P13 | Download mốc có cả SD/HD, event-file links | HD ưu tiên; đúng file ID, tên stream; không zip/cắt chính xác event |
| P14 | File hết retention lúc playback (spare test) | Báo lỗi hoặc chọn file còn lại; không tự sửa/xóa recording |
| P15 | Upgrade/rollback | Version/registry, modes, quota, provider, storage guard đúng; clip còn nguyên |
| P16 | CPU/RAM/iowait/nhiệt độ khi Auto + SWM + Live | So với baseline; không OOM, không mất camera; xác minh bằng status/journal |

Giám sát sau nâng cấp:

```bash
journalctl -u mini-nvr -n 100 --no-pager
ps -C ffmpeg -o pid,%cpu,%mem,rss,etime
free -m
vmstat 2 10
docker stats --no-stream
```

Kiểm thử tự động v2.7.3: `python3 selftest-v273.py` tạo video H264/G711 và H265/AAC trong thư mục tạm và gọi HTTP loopback; `python3 selftest-ui-v273.py` dùng Chromium/Playwright và player/API mock. Chạy trên development host, không cần trên HA1. Xem TEST-RESULTS.md về các regression test đã chạy và các giới hạn còn lại.

## 14. v2.7.3.1 — Software Motion stream lifecycle hotfix

CAM10 thực tế bị vòng lặp RTSP EOF: `record=false, sourceOnDemand=true` khi detector sẵn sàng, rồi `record=true, sourceOnDemand=false` khi detector mất RTSP. MediaMTX tái tạo path khi sourceOnDemand thay đổi. Hotfix tách ý định duy trì đầu vào detector khỏi trạng thái record, áp dụng chung cho apply_mode và reconcile_cameras (registry động và legacy). Chỉ PATCH thuộc tính thay đổi. Không thay đổi codec, storage quota, event modes, playback, cấu hình nguồn hoặc dependency.

Khi camera ở Event Mode và có mapping Software Motion hợp lệ đang bật, SD luôn có sourceOnDemand=false, kể cả idle, fallback, khởi tạo và storage guard. Điều này giữ kết nối SD và băng thông SD liên tục ngay cả nếu không lưu file. Khi rời Event Mode hoặc disable/xóa mapping, quay về chính sách on-demand theo record. HD vẫn theo chính sách cũ. Đổi provider/mode có thể cần một lần tái tạo path; không phải cam kết không gián đoạn trong mọi trường hợp.

### Upgrade / kiểm tra

Sao lưu encrypted config và video quan trọng. Tải ZIP, giải nén thư mục riêng, chạy `bash install.sh --project-dir /home/binh/mini-nvr`. Kiểm tra `cat VERSION`, `./status.sh`, `curl -fsS http://127.0.0.1:8091/nvr/health`. Không chạy fresh-install. Installer restart backend/UI và giữ cơ chế rollback; có thể mất trạng thái event tạm thời.

Sau nâng cấp, bật Software Motion mapping `cam10=SD` và chọn `EVENT_SD`. Kiểm tra:

```bash
for i in $(seq 1 60); do
    printf '%s ' "$(date +%T)"
    curl -fsS http://127.0.0.1:9997/v3/config/paths/get/cam10 | python3 -c 'import json,sys; d=json.load(sys.stdin); print("record:",d.get("record"),"sourceOnDemand:",d.get("sourceOnDemand"))'
    ps -C ffmpeg -o pid,%cpu,%mem,rss,etime
    sleep 2
done
```

Không có motion: record=false, sourceOnDemand=false. Có motion: record=true, sourceOnDemand=false. Sau post 30s: record=false, sourceOnDemand=false. FFmpeg PID giữ nguyên trong một chu kỳ ổn định. Sau 2 phút kiểm tra `docker logs --since 2m mediamtx 2>&1 | grep -F '[path cam10]'`. Không còn `path is closing` lặp lại; recorder start/stop khi có event là bình thường. Kiểm tra cả EVENT_HD và SD_EVENT_HD nếu cần. Kiểm tra SD fallback khi detector lỗi, và quota/storage guard trên môi trường test, không tháo SD đang ghi production.

Nếu vẫn lỗi: chuyển CAM10 về SD liên tục, lấy journalctl và MediaMTX logs. Rollback bằng `bash /home/binh/mini-nvr/backend/rollback.sh`. Không tăng CPU/RAM limits để xử lý vòng lặp. Chưa bổ sung stderr/exit code/reconnect backoff hoặc UI test detector trong hotfix này. Chưa nghiệm thu trên HA1 hoặc MediaMTX thật; xem TEST-RESULTS.md.
