# Mini NVR v2.9.8 — từ cài đặt đến bản ghi đầu tiên

Các tích hợp của v2.9.8 cần được quản trị viên bật. Tạo snapshot trước khi nâng cấp. [Home Assistant](INTEGRATIONS.md) · [Smart Live](SMART-LIVE.md) · [Camera, retention và backup video](OPERATIONS.md)

[Hướng dẫn từng tính năng](FEATURES.vi.md) · [English](USER-GUIDE.en.md) · [README](../README.md) · [Kết quả kiểm thử](../TEST-RESULTS.md)

Trang này hướng dẫn v2.9.8. Xem trạng thái nghiệm thu trước khi chọn gói cho máy đang vận hành. [Releases](https://github.com/binhtph/mini-nvr/releases)

## Chọn cách chạy

| Cách chạy | Yêu cầu | Mở giao diện và nơi lưu dữ liệu |
| --- | --- | --- |
| Standalone | Linux có systemd, cron, Docker Engine và Compose v2. CI chạy Ubuntu 24.04 AMD64. Cần quyền sudo, mạng đến camera và các cổng 8554, 8888, 9996, 9997, 8088, 8091 đang trống. | `http://<may-nvr>:8088` qua LAN/VPN tin cậy. Cấu hình nằm trong runtime đã chọn và video nằm trong kho ghi được chỉ định lúc cài. |
| Docker Compose | Linux Docker Engine và Compose v2. Image có target AMD64/ARM64. Cần volume cấu hình bền vững và thư mục ghi đã tồn tại trên filesystem đọc/ghi. | Mặc định `http://127.0.0.1:8088` trên máy Docker. `/data` là volume cấu hình, `/recordings` là bind mount video riêng. |
| Home Assistant App | Home Assistant có Supervisor/App Store. Catalog Mini NVR ở mức `experimental` cho AMD64 và ARM64. HA Core chạy bằng Container riêng không có App Store. | **Open Web UI** qua Ingress. App giữ cấu hình trong `/data`. Cài mới ghi vào `/media/mini-nvr`; cấu hình cũ dùng thư mục `recordings` con tiếp tục dùng đường dẫn đó. |

Kiểm tra mạng từ chính máy hoặc container sẽ chạy Mini NVR tới camera. Chuẩn bị ít nhất 3 GiB trống ở root và 2 GiB ở kho ghi, cộng dung lượng cho quota. Dùng kho video riêng cho từng instance. Chỉ mở Web UI trên LAN/VPN tin cậy hoặc qua Ingress đã đăng nhập.

## 1. Cài và đăng nhập

### Standalone

Tải ZIP và `SHA256SUMS` từ cùng một bản phát hành rồi chạy trong thư mục tải. Dùng các gói prerelease trong lab.

```bash
sha256sum --strict -c SHA256SUMS
unzip mini-nvr-2.9.8.zip
cd mini-nvr
cat VERSION
```

Trên Debian hoặc Ubuntu đã có Docker Engine và Compose v2, cài các công cụ host nếu còn thiếu.

```bash
sudo apt-get install apache2-utils cron curl ffmpeg iproute2 openssl python3 python3-cryptography unzip
docker compose version
RUNTIME_DIR=/opt/mini-nvr
sudo bash fresh-install.sh --project-dir "$RUNTIME_DIR"
```

Chọn một thư mục runtime mới, tuyệt đối, không có khoảng trắng hoặc symlink, nằm ngoài thư mục giải nén. Gõ `FRESH`, chọn kho ghi trống, hard cap và thời gian lưu. Nếu dùng ổ rời, mount ổ trước rồi nhập thư mục trống trên ổ đó. Đặt mật khẩu Admin. Nhập mật khẩu Viewer hoặc để trống cả hai lần để mở trang xem trực tiếp. Bỏ qua preset DVR nếu định thêm từng camera.

FRESH kiểm tra runtime, cổng và kho ghi trước khi cài gói hoặc tạo thư mục ghi. Quota gợi ý tối đa 1 GiB trên ổ hệ thống và 20 GiB trên kho gắn riêng. Installer chừa 3 GiB trên ổ hệ thống và 2 GiB trên ổ ghi riêng. Sau khi xác nhận `FRESH` và kiểm tra quota, installer dùng APT để cài `python3-paho-mqtt` nếu Python hệ thống chưa import được Paho. Chuẩn bị quyền truy cập kho APT nếu thiếu gói. Bật và cấu hình MQTT Discovery sau khi đăng nhập Admin. [Thiết lập MQTT](INTEGRATIONS.md) FRESH cũng tự cài thư viện Google Drive, S3 và SMB. Chuẩn bị kết nối APT và PyPI. [Đích sao lưu](ARCHIVE-STORAGE.vi.md)

Mở `http://<may-nvr>:8088` trong trình duyệt. Nếu đã đặt mật khẩu Viewer, nhập tên `viewer` và mật khẩu đó khi trình duyệt hỏi. Nếu để trống ở bước cài, trang xem mở trực tiếp và lựa chọn này được giữ khi nâng cấp. Chọn **Đăng nhập Admin (Admin Login)** trên thanh trên cùng và nhập mật khẩu Mini NVR Admin để thay đổi cấu hình.

Trong **Hệ thống → Cài đặt chung**, nhập mật khẩu Viewer mới ở một ô rồi bấm **Lưu** trong phiên Admin. Trên Standalone có thể chuyển giữa Viewer có mật khẩu và mở trang xem trực tiếp tại đây.

### Docker Compose

Giải nén ZIP đã kiểm SHA-256 hoặc checkout đúng commit. Chuẩn bị hai tệp riêng tư ngoài checkout. Mật khẩu Admin bắt buộc. Nếu tệp Viewer trống, Basic Auth vẫn dùng tên `viewer` với mật khẩu trống. Giới hạn quyền truy cập tệp và thay các đường dẫn ví dụ bằng đường dẫn thật. Mật khẩu Viewer đã lưu trong Cài đặt chung được ưu tiên hơn tệp Docker ban đầu hoặc tùy chọn truy cập trực tiếp của Home Assistant. Tên project Compose phải giống nhau khi chạy lại hoặc nâng cấp.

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

Đăng nhập `viewer` tại `http://127.0.0.1:8088`, sau đó dùng nút **Admin Login**. Khi dùng image phát hành, đặt `image` của service `nvr` theo tag hoặc digest trong release, kéo image và dùng `up -d --no-build` với cùng project và volume. [Hướng dẫn Docker](DOCKER.md)

### Home Assistant App

1. Trong **Settings → Apps → App Store → Repositories**, thêm repo catalog rồi làm mới cửa hàng. Chọn **Mini NVR** và kiểm tra phiên bản catalog trước khi bấm **Install**. [Catalog](https://github.com/binhtph/ha-addons/tree/main/mini-nvr)
2. Trong **Configuration** của App, đặt `admin_password` có giá trị, `quota_gib` phù hợp dung lượng và `timezone` theo IANA nếu cần. Khi dùng Ingress, giữ `direct_web: false` và để trống `viewer_password`.
3. Bấm **Start**, bật **Show in sidebar** nếu muốn, rồi mở **Open Web UI**. Phiên Home Assistant cho phép xem qua Ingress. Chọn **Admin Login** bên trong Mini NVR để thêm camera và đổi mode.

Catalog và test Supervisor được theo dõi theo từng phiên bản. Nếu phiên bản bàn giao chưa có trong catalog, dùng ứng viên trên lab riêng theo hướng dẫn kỹ thuật. [Home Assistant](HOME-ASSISTANT.md)

Trong **Hệ thống → Cài đặt chung → Tự khóa phiên Admin**, chọn 30, 60 (mặc định), 90 phút hoặc **Không khóa khi không thao tác**, rồi bấm **Lưu**. Tùy chọn áp dụng trên máy chủ cho các phiên Admin. Trang tự làm mới không gia hạn phiên. Phiên vẫn hết hạn tối đa 8 giờ kể từ lúc đăng nhập.

## 2. Thêm camera và xem Live View

1. Chọn **Cấu hình → Camera**, đi tới phần thêm camera. Nhập tên và kênh. Điền RTSP **SD** và **HD** theo tài liệu camera. Ví dụ kiểu Hikvision dùng luồng phụ `102` và luồng chính `101` của kênh 1.

   - SD `rtsp://camera.example.invalid:554/Streaming/Channels/102`
   - HD `rtsp://camera.example.invalid:554/Streaming/Channels/101`

   Thay hostname và đường dẫn bằng giá trị của camera. Với camera cần xác thực, nhập phần tên người dùng và mật khẩu vào URL trong trường Mini NVR Admin. Mã hóa các ký tự dành riêng trong thông tin đăng nhập, ví dụ `@` thành `%40`. Giữ URL đầy đủ ngoài tài liệu, ảnh chụp, Git và báo cáo.

2. Chọn mode **OFF / On Demand** khi thêm, bấm **Thêm camera (Add camera)** và xác nhận. **OFF** vẫn cho phép Live View. Ghi lại ID tự cấp như `cam01` để chọn đúng camera trong Playback và Event Provider.
3. Mở **Xem trực tiếp (Live View)**, chọn camera và chất lượng SD rồi HD. Xác nhận có hình và trạng thái HLS. Luồng OnDemand chưa mở có thể hiện IDLE. Dùng nút **VI / EN** cạnh theme nếu muốn đổi ngôn ngữ.

## 3. Bật ghi và xem bản ghi đầu tiên

1. Trong **Ghi hình (Recording) → Quản lý ghi hình (Recording Management)**, chọn mode **SD** cho camera, nhấn **Áp dụng (Apply)** và xác nhận quyền Admin khi được yêu cầu. UI phải báo `REC SD` khi luồng SD đang ghi. Kiểm tra **Lưu trữ (Storage)** báo kho đã mount.
2. Nếu cần SD liên tục cùng HD khi có sự kiện, mở **Ghi hình theo sự kiện (Unified Event Recording)** trong cùng tab. Tạo nguồn **Phát hiện chuyển động phần mềm (Software Motion)**, ánh xạ `cam01=SD` với ID thật, bật và lưu nguồn. Xác nhận provider sẵn sàng (`EVT RDY`), rồi chọn mode **SD + Event HD** (`SD_EVENT_HD`). Khi có sự kiện, kiểm tra ghi SD và HD cùng hoạt động. Chọn **Event HD** (`EVENT_HD`) nếu chỉ cần HD theo sự kiện. Nguồn chưa sẵn sàng có thể fallback sang SD.

   Trong **Trực tiếp → Bộ lọc nâng cao**, dùng **Tự giữ kết nối HD** để giữ nguồn HD xuyên qua POST cho các ô đang xem HD ở chế độ **SD + Event HD**. Công tắc mặc định bật và được lưu theo trình duyệt. Mini NVR nhả lượt giữ khi chuyển sang SD, dừng Live, rời trang hoặc ẩn tab. Khi trình duyệt mất kết nối đột ngột, lượt giữ hết hạn sau tối đa 35 giây kể từ lần gia hạn cuối. Nếu còn người xem khác giữ cùng luồng, luồng HD vẫn kết nối. Ghi HD kết thúc theo POST và SD tiếp tục ghi khi kho ghi an toàn.
3. Chờ segment đầu đóng, thường khoảng một phút. Nếu bản ghi còn chờ (**Pending**), đợi và làm mới timeline. Mở **Phát lại (Playback)**, chọn camera, ngày/giờ, chọn **SD** nếu bạn ghi SD hoặc **HD** cho đoạn sự kiện. Chọn đoạn sẵn sàng trên timeline hoặc danh sách segment. Dùng **MP4 Range** để phát segment gốc hoặc **Phát HLS (Play HLS)** để xem qua các segment.
4. Trong cùng phần Playback, dùng nút tải của segment đã chọn. Dùng **Tải MP4 + AAC (tương thích)** khi cần remux audio sang AAC. Mở tệp tải về để kiểm tra. Chọn **Auto** nếu muốn Mini NVR ưu tiên HD tại thời điểm có bản ghi và dùng SD ở các đoạn còn lại.

## Quota và thời gian lưu

Trong **Lưu trữ (Storage)**, xem dung lượng trống, ước tính retention và giới hạn an toàn. Chỉnh quota mềm tổng và quota từng camera trong **Quota ghi hình · Chỉnh dung lượng**, rồi chọn **Áp dụng quota (Apply quota)** bằng phiên Admin. `0` ở quota từng camera bỏ giới hạn riêng của camera đó. Tổng quota vẫn áp dụng cho SD và HD. Giảm quota có thể khiến cleanup xóa bản ghi cũ.

Standalone hỏi hard cap và tuổi tối đa lúc cài mới. Mặc định tuổi tối đa là 30 phút nếu ghi trên root hoặc 48 giờ khi dùng mount riêng. Docker/App dùng quota và Storage Guard; cấu hình MediaMTX đi kèm đặt `recordDeleteAfter: 0s`. App lấy hard cap từ `quota_gib`. Retention thực tế phụ thuộc dung lượng, bitrate, quota và tuổi tối đa đã cấu hình. Sao lưu clip quan trọng ra ngoài kho ghi.

## Cài tiếp, nâng cấp và rollback

- **Standalone cài dở.** Giữ runtime và kho ghi. Từ bản giải nén đúng phiên bản, chạy `sudo bash resume-install.sh --project-dir "$RUNTIME_DIR"` và gõ `RESUME` nếu bộ tệp runtime đã đủ. Nếu báo thiếu marker hoặc tệp cấu hình, dừng để phục hồi từ backup hoặc kiểm tra phần cài dở trước khi chọn thư mục trống mới.
- **Standalone nâng cấp từ v2.9.6 hoặc v2.8.3.1.** Chuẩn bị backup ngoài máy, xác nhận mount/bind, phiên bản và dung lượng. Chạy `sudo bash install.sh --project-dir "$RUNTIME_DIR"` từ ZIP mới đã kiểm SHA-256. Installer giữ MediaMTX chạy, cập nhật backend và Web UI, đồng thời tạo snapshot. Ghi lại đường dẫn `Backup:`. Kiểm tra phiên bản trên Header/Footer, Diagnostics Quick, live, ghi và Playback sau cài.
- **Standalone rollback.** Chọn snapshot đúng lần nâng cấp. Kiểm tra bản `VERSION` trong snapshot và chạy `sudo bash "$RUNTIME_DIR/backend/rollback.sh" "$SNAPSHOT_DIR"`. Snapshot phục hồi tệp và cấu hình đã liệt kê; video đã bị xóa không được khôi phục. [Chi tiết triển khai và rollback](../DEPLOYMENT.md)
- **Docker.** Dừng instance để sao lưu volume `/data`. Giữ project Compose, volume và đường dẫn video khi đổi image. Nếu rollback, dừng bản mới rồi mở image cũ theo digest cùng bản backup cấu hình tương ứng. Chạy `ps` và kiểm tra live, ghi, Playback.
- **Home Assistant.** Tạo backup chỉ chọn Mini NVR trước khi update. Sau update kiểm tra phiên bản, Ingress, provider, SD/EVENT HD và Playback. Để rollback, mở **Settings → System → Backups**, chọn backup đúng lần cập nhật và restore chỉ App với image phiên bản cũ còn tải được. [Sao lưu Home Assistant](https://www.home-assistant.io/common-tasks/general/#backups)

## Backup, restore và chuyển máy

Với bản Standalone có `nvr-backup.py`, chạy `sudo python3 "$RUNTIME_DIR/nvr-backup.py" list` hoặc `create` để quản lý snapshot cục bộ. Các lệnh `restore`, `rollback` và `delete` nhận ID hoặc phiên bản đã lưu. Chọn ID nếu một phiên bản có nhiều snapshot. Restore và rollback yêu cầu xác nhận, sau đó sao lưu runtime hiện tại trước khi phục hồi. Dùng backup dự án mã hóa để lưu ngoài máy và sao lưu video riêng. [Các lệnh snapshot](../DEPLOYMENT.md#quản-lý-snapshot-standalone)

| Loại backup | Dữ liệu giữ được | Cách restore |
| --- | --- | --- |
| Web UI → **Hệ thống → Cài đặt chung → Sao lưu cấu hình** | Camera, RTSP, mode, quota, tỉ lệ hình, nguồn sự kiện, MQTT Discovery, các đích NAS/SMB/S3/Google Drive, thông báo, quy tắc retention và thiết lập ảnh sự kiện. Gói chứa thông tin đăng nhập camera, nhà cung cấp và token Drive. Nhập mật khẩu từ 12 ký tự để mã hóa. Để trống và xác nhận xuất sẽ tải bản không mã hóa. Video, ảnh, lịch sử tác vụ/sự kiện, mật khẩu Admin/Viewer và cấu hình ổ ghi của host nằm ngoài gói này. | Trên instance đích, đăng nhập Admin và chọn **Import backup**. Chọn tệp `.nvrbackup`. Nhập mật khẩu gốc với bản mã hóa hoặc để trống với bản không mã hóa. Dùng instance mới để phục hồi đủ các nhóm tích hợp. Nếu host đã có cấu hình của một nhóm tích hợp, Mini NVR bỏ qua nhóm đó. Import có thể bật ghi theo mode đã lưu. |
| Standalone `backup-project.sh` | Bản mã hóa bằng `age` chứa cấu hình và mã runtime. Video được sao lưu riêng. Script tạm dừng backend trong khi chụp snapshot. | Từ nguồn giải nén chạy `sudo bash restore-project.sh /path/backup.tar.gz.age /new/private/stage`. Kiểm tra staging, các đường dẫn và mount rồi phục hồi vào runtime đích dừng và trống. Dùng `resume-install.sh` khi đã đủ tệp. |
| Docker volume `/data` | Cấu hình, registry, hash Admin, mode, quota và dữ liệu ứng dụng. Video nằm trên bind mount khác. Giữ riêng tệp mật khẩu viewer. | Khôi phục volume vào instance dừng, cùng phiên bản/digest, mount lại kho video. |
| Supervisor chỉ chọn App | Cấu hình và dữ liệu App trong `/data`. Video trên `/media` cần bản sao riêng. Backup hệ thống có chọn **Media** có thể mang theo video. | Upload backup ở mục Backups, chọn restore Mini NVR. Xác nhận phiên bản, camera, mapping, provider và clip mới. Gắn lại video đã sao lưu để xem clip cũ. |

Đối với Standalone, cài `age` rồi có thể chạy `sudo bash "$RUNTIME_DIR/backup-project.sh" /path/backup.tar.gz.age` trong cửa sổ bảo trì. Lưu backup mã hóa ngoài máy, ngoài Web root, và giữ mật khẩu/khóa ở nơi riêng. Backup cấu hình có credential camera, kể cả khi không có video.

Khi chuyển máy, chuẩn bị ổ ghi, quota và mount NAS trên host đích. Nếu dùng đích sao lưu bắt buộc, chuẩn bị chế độ retention an toàn của MediaMTX trên host đích trước khi nhập. Sau restore, kiểm tra SD/HD và bật lại nguồn sự kiện, MQTT Discovery, sao lưu video, thông báo và retention theo nhu cầu. Tắt instance cũ trước khi bật lại MQTT Discovery để giữ ID entity mà tránh hai host cùng xuất topic. Kiểm tra từng đích NAS/SMB/S3 và Drive. Nếu cần cấp quyền Drive lại, đăng ký callback của host mới trong Google Cloud trước. Sao chép video riêng, giữ tên thư mục path SD/HD và mốc thời gian. [Di chuyển và rollback](MIGRATION.md) · [Đích sao lưu](ARCHIVE-STORAGE.vi.md)

## Gỡ cài

- **Standalone.** Chạy `sudo bash "$RUNTIME_DIR/uninstall.sh"` và gõ `UNINSTALL`. Script dừng và gỡ container, service và cron thuộc instance đã xác minh. Thư mục dự án, cấu hình, mật khẩu, backup và video được giữ.
- **Docker.** Dùng `docker compose -p mini-nvr -f deploy/docker/compose.yaml down` với đúng project và các biến môi trường như khi cài. Volume cấu hình và bind video vẫn còn. Tùy chọn `-v` xóa volume cấu hình nên chỉ dùng khi chủ dữ liệu chủ động muốn xóa nó.
- **Home Assistant App.** Sao lưu App và video trước khi chọn **Uninstall**. Gỡ App có thể xóa dữ liệu riêng trong `/data`. Kho `/media/mini-nvr` là dữ liệu Media riêng, hãy kiểm tra và quản lý kho này ở Home Assistant.

## Tự kiểm tra phiên bản mới

Mini NVR thực hiện một kiểm tra nền định kỳ (có cache và backoff) tới các bản phát hành ổn định trên `binhtph/mini-nvr` và hiển thị thông báo gọn trong Web UI khi có bản mới hơn (bỏ qua draft và prerelease), kèm nút mở đúng trang GitHub Release. Hệ thống không tự cài hoặc tự khởi động lại:
- **Standalone:** nâng cấp thủ công bằng `upgrade-version.sh` hoặc gói ZIP trong cửa sổ bảo trì.
- **Docker Compose:** cập nhật tag image mới và recreate container.
- **Home Assistant App:** chỉ báo có thể cập nhật trong App Store khi catalog `binhtph/ha-addons` đã cập nhật phiên bản tương ứng; nếu chưa, thông báo ghi rõ đã có trên GitHub nhưng catalog chưa cập nhật.

## Xử lý lỗi

| Triệu chứng | Kiểm tra |
| --- | --- |
| Lịch sử tác vụ báo 504, khóa SQLite hoặc có job kẹt mất đích | Dùng nút **Lịch sử tác vụ** (không bấm liên tục; **Tự làm mới lịch sử** tự giãn chu kỳ khi lỗi và giữ bảng cuối cùng). Nếu còn mục `Đang chờ` ghi **Đích không còn trong cấu hình**, bấm **Dọn tác vụ mất đích** để xem trước ID đích và số dòng rồi xác nhận hủy, sau đó bấm **Xóa lịch sử đã kết thúc**. |
| RTSP Offline | Kiểm tra dòng SD/HD đúng kênh, camera có bật RTSP, mật khẩu đã mã hóa ký tự dành riêng, máy NVR truy cập được hostname/cổng và firewall cho phép. So sánh SD với HD. Phân biệt OnDemand idle với Offline và lỗi HLS khi RTSP vẫn online. |
| Kho đầy, read-only hoặc mất mount | Kiểm tra **Storage**, Quick Diagnostics và dung lượng trống của root/kho. Sửa mount và bind đúng thư mục trước khi tiếp tục ghi. Khi mount sai, Storage Guard chặn ghi và cleanup. Tránh chuyển video vào `/data` hay giảm quota vội khi cần giữ clip. |
| iPhone mở giao diện nhưng không phát | Thử Safari với SD H.264, audio AAC nếu camera hỗ trợ, và HTTPS/Ingress cùng nguồn với giao diện. Với video đã ghi, thử HLS VOD rồi MP4 Range hoặc tải MP4 + AAC. Remux audio không đổi codec video. Bản ghi HEVC cũ có thể cần thiết bị phát hỗ trợ HEVC. |

Để lấy báo cáo **Diagnostics 1.2**, đăng nhập Admin, vào **Hệ thống (System) → Diagnostics** và chọn **Chạy Quick (Run Quick)**. Trên Standalone cũng có thể chạy:

```bash
sudo bash "$RUNTIME_DIR/status.sh" --project-dir "$RUNTIME_DIR" --since 10
```

Quick đọc trạng thái và log mẫu mà không đánh thức OnDemand. `--deep` chủ động probe RTSP, chỉ dùng trong lab hoặc cửa sổ được duyệt. Trước khi gửi báo cáo, rà lại và che thông tin đăng nhập, URL RTSP, token, cookie, hostname/IP nội bộ và đường dẫn riêng. Giữ lại phiên bản, thời gian, tên path như `cam01hd`, trạng thái mount và thông báo lỗi đã lọc. [Bảo mật](../SECURITY.md)
