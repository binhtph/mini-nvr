# Triển khai và rollback Mini NVR v3.3.0

Các tích hợp của v2.9.2 cần được quản trị viên bật. Tạo snapshot trước khi nâng cấp. [Home Assistant](docs/INTEGRATIONS.md) · [Smart Live](docs/SMART-LIVE.md) · [Camera, retention và backup video](docs/OPERATIONS.md)

Gói bàn giao có ZIP và `SHA256SUMS`. Image phát hành Docker và Home Assistant App có manifest cho AMD64 và ARM64. Catalog Home Assistant ở mức `experimental`. Khi thử container, dùng kho video riêng của lab và ghi phiên bản/digest trong báo cáo. [Releases](https://github.com/binhtph/mini-nvr/releases) · [Kết quả kiểm thử](TEST-RESULTS.md#v330--live-sdhd-qua-motpost-và-nâng-cấp)

## Trạng thái HA1 production

HA1 Standalone đã nâng lại từ `2.9.0` lên `2.9.1` sau đợt diễn tập rollback. Kiểm tra chỉ đọc do chủ dự án thực hiện xác nhận mount và bind kho video khớp, Storage Guard báo `storageOK=true`, CAM02, CAM07, CAM08 và CAM09 có tín hiệu ghi SD tại thời điểm đọc. Snapshot của lần nâng lại là `20261203-104428-IXB0AG`, chứa `2.9.0`. EVENT HD của CAM09 vẫn **NOT RUN**. [Kết quả sau khi nâng lại](TEST-RESULTS.md#kiểm-tra-chỉ-đọc-sau-khi-nâng-lại-v291)

Chủ dự án đã backup ngoài máy và nâng cấp HA1 từ `2.8.3.1` lên `2.9.0-beta.3` theo mô hình Standalone ngày 03/12/2026. Kiểm tra chỉ đọc xác nhận runtime, mount và bind kho video, Storage Guard, trạng thái ghi và Event Provider. Snapshot đúng đợt nâng cấp chứa `2.8.3.1`. Theo dõi 24 giờ và EVENT HD tự nhiên của CAM09 được bỏ qua cho beta.3 và ghi **NOT RUN**. [Kết quả HA1 production](TEST-RESULTS.md#ha1-production-sau-nâng-cấp-v290-beta3--03122026)

HA1 là Armbian ARM64, 4 lõi, RAM khoảng 1,75 GiB, dùng MediaMTX 1.21.4 và quota ghi 20 GiB cho 10 camera. Runtime HA1 là `/home/binh/mini-nvr`. Quản trị viên xác nhận đường dẫn và thực hiện cài, restart hoặc rollback thủ công trong cửa sổ bảo trì đã duyệt. [Di chuyển và rollback theo nền tảng](docs/MIGRATION.md)

## Đối chiếu release với runtime

1. Dùng ZIP và checksum của cùng bản hoặc checkout đúng commit của tag phát hành. Kiểm checksum bằng `sha256sum --strict -c SHA256SUMS` trong thư mục tải trước khi giải nén. Dùng ứng viên trong lab trước khi triển khai. [Releases](https://github.com/binhtph/mini-nvr/releases)
2. Trên Linux với quyền đọc phù hợp, đặt `SOURCE_DIR` tới checkout hoặc bản giải nén đã xác minh và `RUNTIME_DIR` tới runtime. Xác minh `mini-nvr.service` trỏ tới `backend/server.py` và `config/mini-nvr.json` của đúng runtime. Xác minh mount MediaMTX và cron dùng `config/storage.json` của runtime. Chỉ xuất các giá trị/bằng chứng cần đối chiếu đã được lọc.
3. Nếu dùng checkout Git, kiểm tra `git -C "$SOURCE_DIR" rev-parse HEAD` và `git -C "$SOURCE_DIR" status --short`. Đối chiếu artifact có thể so byte trực tiếp và HTML theo phép biến đổi của installer:

```bash
(
  set -euo pipefail
  : "${SOURCE_DIR:?Set the verified release source directory}"
  : "${RUNTIME_DIR:?Set the verified installed runtime directory}"
  test -f "$RUNTIME_DIR/.fresh-nvr"
  cmp "$SOURCE_DIR/VERSION" "$RUNTIME_DIR/VERSION"
  cmp "$SOURCE_DIR/server.py" "$RUNTIME_DIR/backend/server.py"
  cmp "$SOURCE_DIR/cleanup.py" "$RUNTIME_DIR/backend/cleanup.py"
  cmp "$SOURCE_DIR/cleanup.py" "$RUNTIME_DIR/cleanup.py"
  cmp "$SOURCE_DIR/status.sh" "$RUNTIME_DIR/status.sh"
  cmp "$SOURCE_DIR/nginx.conf" "$RUNTIME_DIR/webui/nginx.conf"
  cmp "$SOURCE_DIR/web/nvr.js" "$RUNTIME_DIR/webui/html/nvr.js"
  cmp "$SOURCE_DIR/web/nvr.css" "$RUNTIME_DIR/webui/html/nvr.css"
  release=$(cat "$SOURCE_DIR/VERSION")
  [[ "$release" =~ ^[0-9]+(\.[0-9]+){1,3}(-(beta|rc)\.[0-9]+)?$ ]]
  sed -E "s/(id=\"(releaseVersion|footerVersion)\">)[^<]*/\1${release}/" \
    "$SOURCE_DIR/web/index.html" | cmp - "$RUNTIME_DIR/webui/html/index.html"
  printf 'Core release files match installed runtime\n'
)
```

Systemd unit, cron, compose, MediaMTX YAML và JSON runtime được tạo hoặc cấu hình riêng. Đối chiếu đường dẫn, phiên bản, bind và health mà không xuất toàn bộ cấu hình. Giữ manifest checksum của release và kết quả so sánh tệp cài đặt ở nơi nội bộ phù hợp.

## Chuẩn bị và nâng cấp Standalone

1. Chốt phiên bản đích và kiểm tra kết quả regression, nâng cấp và rollback ở staging. Dùng gói đã xác minh ở mục trên và giải nén vào thư mục staging riêng. Ghi rõ phiên bản đang chạy trước khi cài.
2. Xác nhận `.fresh-nvr`, root filesystem còn tối thiểu 3 GiB trống, ổ ghi còn tối thiểu 2 GiB trống, mount đúng và bind đang trỏ tới cùng device/inode. Kiểm tra cron `camera-backup`, Control API, health và các dịch vụ hiện có. Nếu preflight không đạt, dừng trước khi thay đổi.
3. Xuất bản backup cấu hình mã hóa từ Web UI và lưu ngoài máy. Sao lưu video quan trọng riêng và kiểm tra bản sao. Nếu cần sao lưu cả cấu hình host và mã bằng `backup-project.sh`, kiểm tra `age` và lên lịch trước vì script tạm dừng backend và loại trừ video.
4. Trong cửa sổ bảo trì, chạy full installer bằng `sudo bash "$SOURCE_DIR/install.sh" --project-dir "$RUNTIME_DIR"`. Installer giữ maintenance lock, tạo snapshot, restart backend và recreate Web UI. MediaMTX được giữ chạy. Phiên Admin và event đang active có thể gián đoạn. Ghi lại đúng đường dẫn `Backup:` do installer in ra.
5. Đối chiếu `VERSION`, Header/Footer, `/nvr/health`, `storageOK`, `/nvr/status`, Basic Auth, dịch vụ và cron. So mốc `StartedAt` của MediaMTX trước và sau cài. Chạy Diagnostics 1.2 Quick qua System → Diagnostics với Admin hoặc dùng `sudo bash "$RUNTIME_DIR/status.sh" --project-dir "$RUNTIME_DIR" --since 10`. Quick thụ động với stream. Chỉ dùng `--deep` khi đã duyệt việc kích hoạt OnDemand. Nghiệm thu live SD/HD, REC SD, clip EVENT HD và playback theo phạm vi đã duyệt rồi ghi riêng kết quả production. [TEST-RESULTS.md](TEST-RESULTS.md)

`fresh-install.sh` dành cho host/thư mục mới. Sau xác nhận FRESH và kiểm tra kho ghi, installer cài thư viện Drive, S3 và SMB qua APT và PyPI. Từ v2.9.11, bộ cài Standalone kiểm tra và cài gói còn thiếu trong cửa sổ bảo trì. Docker Engine và Compose do quản trị viên chuẩn bị. [Hướng dẫn cấu hình đích sao lưu](docs/ARCHIVE-STORAGE.vi.md)

`resume-install.sh` chạy từ bundle release khi cài bị gián đoạn và bộ tệp runtime đã đủ. `restore-project.sh` giải mã vào staging mới để xem xét trước khi phục hồi riêng. Xem README để biết yêu cầu của từng chế độ.

## Nâng riêng MediaMTX trên Standalone / Standalone MediaMTX upgrade

**VI.** Từ v3.2.0, cài mới dùng MediaMTX 1.22.1. Với runtime hiện có, chạy bộ cài Mini NVR như trên rồi nâng MediaMTX trong cửa sổ bảo trì riêng. Giữ nguyên cấu hình camera, mount kho ghi và các giá trị WebRTC trong Compose override.

**EN.** New Standalone installs use MediaMTX 1.22.1. On an existing runtime, run the Mini NVR installer as above and switch MediaMTX during a maintenance window. Preserve camera configuration, the recording mount and the Compose WebRTC override.

1. Sao lưu Compose và override bên ngoài runtime nếu có. / Back up the Compose file and any override outside the runtime.
2. Trong `services.mediamtx.image` của tệp Compose có hiệu lực, đổi tag sang `bluenviron/mediamtx:1.22.1`. Giữ mount và biến môi trường hiện tại. / Change the effective image tag and retain the current mounts and environment.
3. Chạy lệnh bên dưới từ runtime đã xác minh với quyền Docker. Chỉ tạo lại container sau khi kiểm tra cấu hình đạt. / Run the commands from the verified runtime with Docker access. Recreate the container after configuration validation succeeds.

```bash
cd "$RUNTIME_DIR"
docker compose config --images
docker compose pull mediamtx
docker compose run --rm --no-deps -T mediamtx --validate-conf=/mediamtx.yml
docker compose up -d --no-deps --force-recreate mediamtx
curl -fsS --max-time 5 http://127.0.0.1:9997/v3/info
curl -fsS --max-time 5 http://127.0.0.1:8091/nvr/storage-health
```

**VI.** Xác nhận image có hiệu lực là `bluenviron/mediamtx:1.22.1` trước khi tạo lại container. Live và ghi hình sẽ gián đoạn trong lúc kết nối lại. Sau đó kiểm tra `v1.22.1`, `storageOK=true`, Live SD/HD, một clip REC SD và một clip EVENT HD mới. Nếu cần quay lại, phục hồi Compose đã sao lưu và tạo lại riêng MediaMTX. Snapshot của bộ cài Mini NVR và rollback image MediaMTX là hai bước riêng.

**EN.** Confirm the effective image shows `bluenviron/mediamtx:1.22.1` before recreating the container. Live viewing and recording pause while sources reconnect. Verify `v1.22.1`, `storageOK=true`, SD/HD Live, a new SD recording and a new EVENT HD clip. To roll back, restore the saved Compose configuration and recreate MediaMTX. The Mini NVR installer snapshot and the MediaMTX image rollback are separate steps.

## Rollback

1. Dừng nghiệm thu khi version lệch, health/Storage Guard lỗi, mất ghi hình hoặc có hồi quy nghiêm trọng. Lưu bằng chứng đã lọc rồi xác định snapshot từ đúng lần nâng cấp. Kiểm tra `paths`, marker `was-active`/`was-enabled`, trạng thái mount và `VERSION` bên trong snapshot. Snapshot của lần nâng lại HA1 lên `2.9.1` đã được xác nhận chứa `2.9.0`. [Bằng chứng snapshot HA1](TEST-RESULTS.md#kiểm-tra-chỉ-đọc-sau-khi-nâng-lại-v291)
2. Nếu installer báo đã thử phục hồi khi lỗi, kiểm tra kết quả trước. Khi cần chạy tay, đặt `SNAPSHOT_DIR` tới snapshot đã xác minh dưới `$RUNTIME_DIR/backups/`, rồi chạy `sudo bash "$RUNTIME_DIR/backend/rollback.sh" "$SNAPSHOT_DIR"`. Ưu tiên snapshot chính xác. `backups/latest` chỉ dùng khi đã kiểm tra symlink trỏ đúng lần nâng cấp.
3. Đối chiếu lại tệp, version, backend/UI, mount, cron, live, recording và Playback sau rollback. Snapshot phục hồi cấu hình/artefact được liệt kê và giữ bản sao cấu hình sau nâng cấp. Video đã xóa và các thay đổi qua MediaMTX runtime API cần xử lý riêng.

Từ checkout đã clone, chạy `sudo bash ./upgrade-version.sh --project-dir /path/to/mini-nvr` (hoặc truyền `--version 2.9.12` / `--version latest`), rồi nhập phiên bản cần cài (nhấn Enter để chọn bản ổn định mới nhất). Script tự fetch tag từ `origin`, đồng bộ checkout nếu repo sạch (giữ nguyên quyền sở hữu tệp khi chạy qua `sudo`), cài đúng phiên bản đã chọn và tự động kiểm tra sau cài (`VERSION`, `mini-nvr.service`, `/nvr/health` + `storageOK`, `StartedAt` của MediaMTX, và snapshot `installer` mới qua `nvr-backup.py list`). Với phiên bản thấp hơn runtime, script giữ nguyên repo và gọi `nvr-backup.py rollback` theo snapshot tương ứng. Dùng ID snapshot khi một phiên bản có nhiều bản sao; thiếu snapshot phù hợp sẽ dừng hạ phiên bản.

## Quản lý snapshot Standalone

Lệnh này có từ v2.9.1. Sau khi cài, dùng đường dẫn runtime đã xác minh.

```bash
RUNTIME_DIR=/path/to/installed/mini-nvr
sudo python3 "$RUNTIME_DIR/nvr-backup.py" list
sudo python3 "$RUNTIME_DIR/nvr-backup.py" create
sudo python3 "$RUNTIME_DIR/nvr-backup.py" restore SNAPSHOT_ID
sudo python3 "$RUNTIME_DIR/nvr-backup.py" rollback v2.9.0
sudo python3 "$RUNTIME_DIR/nvr-backup.py" delete SNAPSHOT_ID
```

- `list` hiển thị ID (có mốc thời gian), phiên bản và loại snapshot. `restore` và `rollback` cùng phục hồi tệp cài đặt và cấu hình trên runtime đã tạo snapshot. Cả hai thao tác, cùng `delete`, nhận ID hoặc phiên bản. Nếu có nhiều bản cùng phiên bản, chọn ID từ `list`.
- Tạo và phục hồi có thể dừng backend trong thời gian ngắn. Gõ `RESTORE` để xác nhận phiên bản đích. Lệnh kiểm tra snapshot, yêu cầu cấu hình kho ghi khớp runtime, rồi giữ một snapshot `before-restore-…` để phục hồi khi thao tác thất bại. Gõ `DELETE` để xóa snapshot đã chọn. Nếu xóa snapshot mà `latest` đang trỏ tới, con trỏ đó cũng được gỡ.
- Snapshot mới có checksum và được lưu ở `backups/` với quyền riêng cho root. Snapshot installer cũ được kiểm tra theo manifest và các tệp bắt buộc. Duy trì bản `backup-project.sh` mã hóa ngoài máy và sao lưu video riêng để chuẩn bị cho sự cố ổ đĩa hoặc chuyển máy.
