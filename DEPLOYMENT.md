# Triển khai candidate 2.9.0-beta.3 trong lab

[Docker](docs/DOCKER.md) · [HAOS](docs/HOME-ASSISTANT.md) · [Migration/rollback](docs/MIGRATION.md) · [CI](docs/GITHUB-ACTIONS.md). Chỉ sử dụng thư mục và volumes dành riêng cho lab. Thu thập kiến trúc, digest, kết quả health, recording, Ingress và restore theo từng môi trường.

# Nâng cấp Mini NVR v2.8.3.1

Dùng full installer như quy trình bên dưới. Sau nâng cấp, kiểm tra VERSION, Header/Footer 2.8.3.1, mở System → Diagnostics, xác thực Admin và chạy Quick. So với CLI trên cùng runtime và cửa sổ log. Nếu cần rollback, dùng snapshot của lần nâng cấp này rồi đối chiếu lại UI, backend và status.sh cũ.

# Triển khai và rollback Mini NVR

Baseline v2.8.3. Tài liệu này dành cho quản trị viên thực hiện thủ công sau khi duyệt thay đổi và cửa sổ bảo trì. HA1 được bàn giao là Armbian ARM64, 4 lõi, RAM khoảng 1.75 GiB, MediaMTX 1.21.4, 10 camera/20 stream SD/HD và recording quota 20 GiB. Checkout hiện tại là `/root/src/mini-nvr`, runtime là `/home/binh/mini-nvr`. Đây là thông tin của HA1. Các lệnh bên dưới dùng đường dẫn do người vận hành xác minh.

## Đối chiếu release với runtime

1. Đối chiếu `HEAD`, `main` và tag trên GitHub, kiểm tra Git tree, kiểm tra checksum ZIP, và ghi nguồn của từng bằng chứng. Audit v2.8.3 đã xác nhận GitHub và ZIP theo [TEST-RESULTS.md](TEST-RESULTS.md).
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
  [[ "$release" =~ ^[0-9]+(\.[0-9]+){1,3}$ ]]
  sed -E "s/(id=\"(releaseVersion|footerVersion)\">)[^<]*/\1${release}/" \
    "$SOURCE_DIR/web/index.html" | cmp - "$RUNTIME_DIR/webui/html/index.html"
  printf 'Core release files match installed runtime\n'
)
```

Systemd unit, cron, compose, MediaMTX YAML và JSON runtime được tạo hoặc cấu hình riêng. Đối chiếu đường dẫn, phiên bản, bind và health mà không xuất toàn bộ cấu hình. Giữ manifest checksum của release và kết quả so sánh tệp cài đặt ở nơi nội bộ phù hợp.

## Release và nâng cấp thủ công

1. Review diff, kiểm tra version, chạy regression Linux, diễn tập nâng cấp và rollback ở staging rồi đóng gói ZIP từ commit được duyệt. Lưu checksum, commit/tag và test report. Giải nén vào thư mục riêng, xác minh checksum và kiểm tra nội dung ZIP trước khi sao chép sang host.
2. Xác nhận `.fresh-nvr`, root filesystem còn tối thiểu 3 GiB trống, recording filesystem giữ ít nhất 2 GiB dự phòng ngoài ngân sách ghi, mount đúng và bind đang trỏ tới cùng device/inode. Kiểm tra cron `camera-backup`, Control API, health và các dịch vụ hiện có. Nếu preflight không đạt, dừng trước khi thay đổi.
3. Xuất bản backup cấu hình mã hóa từ Web UI và sao lưu video quan trọng riêng. Nếu cần full backup cấu hình/code qua `backup-project.sh`, lên lịch trước vì script tạm dừng backend, cần `age` và không chứa recording. Giữ backup ngoài web root/recording root.
4. Với v2.8.3, chạy `sudo bash "$SOURCE_DIR/install.sh" --project-dir "$RUNTIME_DIR"`. Reconnect có API mới nên dùng full installer. Installer giữ maintenance lock, tạo snapshot, restart backend và recreate Web UI. MediaMTX được giữ chạy trong quy trình nâng cấp. Phiên Admin và event đang active có thể bị gián đoạn. Lưu đường dẫn snapshot được installer in ra.
5. Đối chiếu `VERSION` và UI sau khi làm mới trang, kiểm tra `/nvr/health`, `storageOK`, `/nvr/status`, Basic Auth, dịch vụ và cron. Với Diagnostics 1.1 chạy `sudo bash "$RUNTIME_DIR/status.sh" --project-dir "$RUNTIME_DIR" --since 10`. Quick không kích hoạt stream. Chỉ chạy thêm `--deep` khi chấp nhận kích hoạt OnDemand. Test Live View SD/HD, event, file mới, Web Playback và Storage Guard theo [TEST-RESULTS.md](TEST-RESULTS.md).

`fresh-install.sh` dành cho host/thư mục mới. `resume-install.sh` chạy từ bundle release khi cài bị gián đoạn và bộ tệp runtime đã đủ. `restore-project.sh` giải mã vào staging mới để xem xét trước khi phục hồi riêng. Xem README để biết yêu cầu của từng chế độ.

## Rollback

1. Dừng nghiệm thu khi version lệch, health/storage guard lỗi, mất recording hoặc có hồi quy nghiêm trọng. Lưu bằng chứng đã lọc và xác định snapshot tương ứng lần nâng cấp. Kiểm tra `paths`, marker `was-active`/`was-enabled` và trạng thái mount trước khi phục hồi.
2. Nếu installer báo đã thử phục hồi khi lỗi, kiểm tra kết quả trước. Khi cần chạy tay, đặt `SNAPSHOT_DIR` tới snapshot đã xác minh dưới `$RUNTIME_DIR/backups/`, rồi chạy `sudo bash "$RUNTIME_DIR/backend/rollback.sh" "$SNAPSHOT_DIR"`. Ưu tiên snapshot chính xác. `backups/latest` chỉ dùng khi đã kiểm tra symlink trỏ đúng lần nâng cấp.
3. Đối chiếu lại tệp, version, backend/UI, mount, cron, live, recording và Playback sau rollback. Snapshot phục hồi cấu hình/artefact được liệt kê và giữ bản sao cấu hình sau nâng cấp. Video đã xóa và các thay đổi qua MediaMTX runtime API cần xử lý riêng.
