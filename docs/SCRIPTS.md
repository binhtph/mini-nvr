# Tra cứu lệnh Mini NVR · Script reference

[README](../README.md) · [Cài đặt](INSTALL.vi.md) · [Installation](INSTALL.en.md) · [Quy trình CI](RELEASE-PROCESS.md)

## Quy ước

Chạy từ thư mục mã nguồn đã kiểm tra trên Linux bằng Bash. Đặt `RT=/opt/mini-nvr` theo runtime thật. `sudo` cần quyền quản trị. Thay chữ in hoa như `ID` bằng giá trị đã kiểm tra. Dùng cửa sổ bảo trì khi thay đổi dịch vụ. Script Standalone không áp dụng cho Docker Compose và HAOS.

## Standalone

| Mục đích | Lệnh | Điều kiện và kết quả |
|---|---|---|
| Cài mới | `sudo bash fresh-install.sh --project-dir "$RT"` | Đích trống, ổ đã mount, xác nhận FRESH. Tạo cấu hình, dịch vụ, cron và hai container. |
| Nâng tại chỗ | `sudo bash install.sh --project-dir "$RT"` | Runtime đang chạy, API sẵn sàng. Tạo snapshot, thay backend và web, nâng MediaMTX chuẩn cũ nếu cần. |
| Chọn tag | `sudo bash upgrade-version.sh --project-dir "$RT" --version 3.4.2` | Chạy từ Git clone. Bỏ `--version` để nhập tương tác. Kiểm tra tag, snapshot và khả năng tương thích trước khi hạ bản. |
| Cài tiếp | `sudo bash resume-install.sh --project-dir "$RT"` | Cấu hình phải đủ và kho đã mount. Đọc kiểm tra, nhập RESUME để bật thành phần bị thiếu hoặc dừng và chạy installer. |
| Chẩn đoán | `sudo bash "$RT/status.sh" --since 30 --stdout-only` | Quick, 30 phút log, chỉ in. Bỏ `--stdout-only` để lưu báo cáo. `--deep` mở thử các luồng, tăng tải. |
| Snapshot | `sudo python3 "$RT/nvr-backup.py" --project-dir "$RT" list` | Thay `list` bằng `create` để sao chép cấu hình và backend (tạm dừng dịch vụ), `restore ID` hoặc `rollback ID` để phục hồi (RESTORE), `delete ID` để xóa snapshot (DELETE). Không kèm clip. |
| Rollback khẩn | `sudo bash "$RT/backend/rollback.sh" "$RT/backups/ID"` | Chỉ dùng snapshot đúng runtime khi công cụ trên không chạy. Áp dụng ngay. Snapshot nâng image cần giữ image cũ cục bộ và Compose chưa chỉnh. |
| Xuất dự án | `sudo bash "$RT/backup-project.sh" /root/nvr.tar.gz.age` | Đường dẫn mới ngoài runtime, mật khẩu age hoặc thêm `--recipient age1...`. Tạm dừng backend. Bản sao riêng tư, không chứa video. |
| Giải nén kiểm tra | `sudo bash restore-project.sh /root/nvr.tar.gz.age /root/nvr-stage` | Thư mục mới, không tự kích hoạt. Với recipient dùng khóa tương ứng để giải mã bằng age. Kiểm tra cấu hình, quyền, đường dẫn và mount trước khi khôi phục vào runtime trống đã dừng. |
| Di chuyển ổ | `sudo bash move-nvr-storage.sh "$RT" /mnt/newdisk/recordings 20 48h` | Đích đã mount, trống, đủ chỗ cho dữ liệu và quota. Xác nhận MOVE STORAGE, gián đoạn ghi. Đối chiếu bản sao và clip mới trước khi xử lý ổ cũ. |
| Chuẩn bị đích bắt buộc | `sudo python3 prepare-archive-retention.py --project-dir "$RT"` | Mặc định xem trước. Đọc [trình tự dừng, --apply và tạo lại](ARCHIVE-STORAGE.vi.md) trước khi đổi xóa native. |
| Mẫu DVR | `python3 preset.py /path/to/private/cameras.json` | Chạy trong thư mục riêng, nhập host, cổng và tài khoản theo lời nhắc. Tệp chứa bí mật. Không ghi thẳng lên registry đang dùng. |
| Gỡ | `sudo bash "$RT/uninstall.sh"` | Xác nhận UNINSTALL. Dừng và gỡ dịch vụ, giữ dữ liệu. |

### Bật WebRTC qua LAN và VPN

Xác định địa chỉ IPv4 của chính máy ghi bằng `ip -br -4 addr`. Thay IP ví dụ, bỏ IP thứ hai nếu chỉ dùng LAN. Nếu có override, sao lưu riêng và đối chiếu trước khi áp dụng. Giới hạn UDP 8189 bằng firewall của mạng tin cậy. Lệnh `up` có thể ngắt ghi ngắn.

```bash
RT=/opt/mini-nvr
sudo python3 standalone-webrtc.py --project-dir "$RT" --lan-ip 192.0.2.10 --lan-ip 198.51.100.10
sudo docker compose --project-directory "$RT" config --quiet &&
sudo docker compose --project-directory "$RT" up -d --no-deps mediamtx
sudo ss -lun | grep ':8189'
```

Mở Live ở từng mạng, chọn WebRTC và kiểm tra hình tiến liên tục. Nếu thất bại, trả lại override đã lưu, chạy lại `up` và tạm chọn HLS.

### API offline

```bash
sudo docker inspect -f '{{.State.Status}} {{.State.Pid}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.Config.Image}}' mediamtx
sudo journalctl -b -t camera-backup -n 20 --no-pager
sudo journalctl -b -u docker -n 20 --no-pager
sudo ps -eLo pid,tid,stat,wchan:24,comm | grep mediamtx
sudo ss -lntp '( sport = :9997 or sport = :8554 )'
curl -fsS --max-time 5 http://127.0.0.1:9997/v3/info
curl -fsS --max-time 10 http://127.0.0.1:8091/nvr/ready
```

- `SAFETY STOP` yêu cầu kiểm tra thiết bị, mount, quyền ghi, quota và dung lượng trống trước. Trạng thái `Safety guard OK` không xác nhận API. Nếu container đã dừng, kiểm tra đúng project, bind và cổng trống, rồi mới chạy `sudo docker compose --project-directory "$RT" start mediamtx`. Đối chiếu API, Live và đoạn ghi mới sau hai phút.
- Cron chờ Docker khi khởi động. Sau ba lần lỗi API liên tiếp trên container đang chạy, kiểm tra lại bind và ổ ghi, tối đa một lần thử restart mỗi 30 phút. Không bật lại container đã dừng. Kiểm tra journal nếu lỗi lặp.
- Nếu Docker báo exited nhưng cổng vẫn bị giữ và có thread trạng thái D, thu thập log kernel và kiểm tra host. Không ép chạy thêm một instance. Dự kiến cửa sổ bảo trì nếu cần reboot.

## Script được gọi nội bộ

| Tệp | Cách dùng |
|---|---|
| `project-path.sh`, `deploy/standalone/fresh-storage.py` | Installer nạp hàm chọn runtime và kiểm tra ổ. Không dùng để tự tạo dấu mount. |
| `deploy/standalone/install-system-deps.sh`, `install-archive-deps.sh` | Installer kiểm tra gói hệ thống và môi trường Python. Chạy lại installer khi thiếu module. |
| `deploy/standalone/mediamtx-upgrade.py`, `nvr_features/mediamtx_watchdog.py` | Chỉ gọi qua installer, rollback hoặc cron dưới khóa bảo trì. |
| `server.py`, `cleanup.py` | Backend và Storage Guard do systemd/cron hoặc container quản lý. Chạy cleanup trực tiếp có thể xóa clip và dừng ghi. |
| `unpack-project-backup.py` | Đọc tar từ stdin đã giải mã qua restore-project.sh, kiểm tra danh sách đường dẫn. |
| `upgrade-ui.sh` | Lối vào cũ chỉ in hướng dẫn. Dùng install.sh cho toàn bộ ứng dụng. |
| `nvr_features/archive.py` | Đích cũ dùng `python3 nvr_features/archive.py --config /private/advanced.json test ID`. Để khôi phục thay `test ID` bằng `restore ID --sha256 DIGEST --output /private/new.mp4`. Dùng Python của backend. Đích mới tải trong Xem lại. |
| `deploy/docker/{bootstrap,service,platform_runtime,scheduler,maintenance,diagnostics}.py` | Entrypoint và thư viện container cho cấu hình, tiến trình, lịch, restart và chẩn đoán. Dùng Compose hoặc Supervisor. |

## Phát triển và lab

Chỉ dùng VM cô lập với dữ liệu mô phỏng. Xem [workflow regression](../.github/workflows/regression.yml) và [build](../.github/workflows/build-images.yml) để lấy đúng tham số, biến môi trường và thứ tự. Các lệnh lab có thể tạo, dừng hoặc xóa container, ổ thử và máy ảo.

| Nhóm | Lệnh hoặc điểm chạy |
|---|---|
| `selftest*.py`, `selftest-paths.sh` | Từ gốc repo, ví dụ `python3 selftest-mediamtx.py`, `bash selftest-paths.sh`. UI cần Playwright, Chromium. MediaMTX thật dùng bước Live trong regression. Các bài theo phiên bản cũ giữ để bắt hồi quy. |
| `deploy/standalone/test-install.py`, `test-retention.py` | VM Ubuntu sạch, checkout tag cũ vào `baseline/`. Chạy `sudo python3 deploy/standalone/test-install.py v330` hoặc `candidate`. Kiểm tra mount bằng `sudo unshare --mount --propagation private python3 deploy/standalone/test-retention.py`. |
| `deploy/docker/smoke.sh`, `test-*.sh`, `test-*.py`, `ingress_fixture.py` | Chạy job build-images trên image lab để thử ghi, sao lưu, nâng/hạ, read-only và Ingress. Wrapper .sh cấp tham số cho fixture Python. |
| `deploy/haos/test-core.sh`, `test-*.py`, `haos-*.py`, `onvif_camera.py`, `lifecycle.sh` | test-core kiểm tra tích hợp. [Quy trình HAOS](RELEASE-PROCESS.md) cấp máy ảo, tài khoản lab, camera giả, kiểm tra dashboard, Ingress và restore. |
| `deploy/release/package.py` | `python3 deploy/release/package.py --output-dir artifacts/package` tạo ZIP và SHA256SUMS từ Git. Chỉ dùng commit đã kiểm tra. |
