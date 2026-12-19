# Mini NVR 3.4.1 · Cài đặt và bảo trì

[README](../README.md) · [Sử dụng](USER-GUIDE.vi.md) · [Scripts](SCRIPTS.md)

Chọn một cách cài. Mỗi mục có cấu trúc ứng dụng, cài mới, nâng cấp, khôi phục và gỡ.

| Nền tảng | Khi nào chọn | Bắt đầu |
|---|---|---|
| [Standalone](#standalone) | Máy Ubuntu riêng, có systemd và quyền sudo | [Ổ ghi Linux](#linux) |
| [Docker Compose](#docker-compose) | Máy đã vận hành container, muốn tách cấu hình khỏi image | [Ổ ghi Linux](#linux) |
| [Home Assistant App](#home-assistant-app) | HAOS amd64 / aarch64, Supervisor, Ingress | [Cài từ kho App](#home-assistant-app) |

Chuẩn bị máy 64 bit, nguồn ổn định, đồng hồ đồng bộ, mạng dây nếu có và camera có RTSP truy cập được từ máy ghi. Thử một luồng H.264 trước. Tăng dần số camera, kiểm tra CPU, nhiệt, RAM và tốc độ ghi. 1 Mbit/s liên tục cần khoảng 10,8 GB/ngày. Cộng các luồng ghi đồng thời và chừa chỗ cho sự kiện, dữ liệu hệ thống và file được bảo vệ. Ưu tiên SSD hoặc thẻ high endurance.

Chỉ cho phép truy cập qua LAN/VPN tin cậy. Thay các giá trị mẫu. Không đưa mật khẩu vào Git hoặc lịch sử lệnh. Sao lưu cấu hình và video riêng trước khi thay đổi. Dừng ghi trong cửa sổ bảo trì khi đổi image hoặc ổ.

## Linux

Ví dụ dùng Ubuntu Server 24.04 và Bash. Cài [Docker Engine và Compose plugin](https://docs.docker.com/engine/install/ubuntu/) theo kiến trúc máy, tránh trộn các nguồn gói Docker. Kiểm tra trước khi tiếp tục.

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl unzip git python3 util-linux iproute2
sudo systemctl enable --now docker
sudo docker info --format '{{.Architecture}}'
sudo docker compose version
lsblk -o NAME,SIZE,MODEL,FSTYPE,UUID,MOUNTPOINTS
df -h /
```

1. Gắn SSD/thẻ vào host hoặc chuyển riêng ổ cho VM. Chọn phân vùng ext4 theo dung lượng và UUID. Với ổ mới trống, tạo phân vùng GPT và định dạng ext4 bằng Disks trên máy Linux trước. Định dạng xóa dữ liệu. Không chọn ổ hệ thống hoặc định dạng lại ổ đã có clip.
2. Nếu đã mount ổ ghi, giữ nguyên đường dẫn hiện có. Với ổ mới, chạy các lệnh sau và thêm đúng một dòng vào [fstab](https://man7.org/linux/man-pages/man5/fstab.5.html), thay UUID mẫu bằng giá trị thật.

```bash
sudo mkdir -p /mnt/nvr
sudo cp -a /etc/fstab "/etc/fstab.before-nvr-$(date +%s)"
sudoedit /etc/fstab
```

```fstab
UUID=REPLACE_WITH_EXT4_UUID /mnt/nvr ext4 defaults,noatime,nofail 0 2
```

3. Chỉ tiếp tục khi đúng UUID, có `rw`, còn ít nhất 3 GiB trên ổ hệ thống và dung lượng lớn hơn quota ít nhất 2 GiB trên ổ ghi. `nofail` cho phép boot khi thiếu ổ. Luôn kiểm tra mount trước khi tạo thư mục hay chạy Compose.

```bash
sudo systemctl daemon-reload
sudo mount /mnt/nvr
mountpoint /mnt/nvr && findmnt -T /mnt/nvr -o TARGET,SOURCE,UUID,OPTIONS
df -h / /mnt/nvr
```

### Tải mã nguồn trên Linux

Dùng thư mục mới cho mỗi phiên bản. Chỉ chạy tiếp khi SHA-256 báo OK. Nếu cần chọn phiên bản bằng script, dùng Git thay cho ZIP.

```bash
V=3.4.1
mkdir -p "$HOME/nvr-src/$V" && cd "$HOME/nvr-src/$V"
URL="https://github.com/binhtph/mini-nvr/releases/download/v$V"
curl -fSLO "$URL/mini-nvr-$V.zip" &&
curl -fSLO "$URL/SHA256SUMS" &&
sha256sum --strict -c SHA256SUMS &&
unzip -q "mini-nvr-$V.zip" && cd mini-nvr && cat VERSION
```

```bash
git clone --branch v3.4.1 https://github.com/binhtph/mini-nvr.git mini-nvr-src
cd mini-nvr-src
```

## Standalone

Máy Linux dùng systemd cho backend, cron cho Storage Guard, Docker cho Nginx và MediaMTX. Chỉ chạy một bản vì dùng tên service và cổng cố định. Chạy lệnh từ thư mục mã nguồn tin cậy, bên ngoài runtime.

```text
/opt/mini-nvr/
  backend/                 mini-nvr.service · 127.0.0.1:8091
  webui/                   camera-webui · TCP 8088
  .env, docker-compose.yml, mediamtx.yml   mediamtx · API 127.0.0.1:9997
  config/                  JSON
  backups/                 snapshots
/mnt/nvr/recordings/       → /recordings
```

### Cài mới

```bash
RT=/opt/mini-nvr
mountpoint -q /mnt/nvr && sudo bash ./fresh-install.sh --project-dir "$RT"
```

1. Kiểm tra tên thư mục đích trống rồi nhập `FRESH`. Chọn `/mnt/nvr/recordings` trên ổ đã mount, ví dụ 20 GiB và `48h` nếu đủ chỗ. Để mặc định trong runtime sẽ dùng ổ hệ thống, tuổi mặc định chỉ 30 phút.
2. Sau xác nhận, bộ cài bổ sung các gói thiếu cho cron, HTTPS, mật khẩu, FFmpeg, Paho MQTT, WebSocket, mã hóa, sao chép và thư viện sao lưu. Đặt mật khẩu `viewer` và Admin riêng. Viewer trống cho phép mọi người truy cập được cổng web xem camera.
3. Mở `http://HOST:8088`, đăng nhập `viewer` rồi chọn biểu tượng người dùng để đăng nhập Admin. WebRTC tùy chọn, xem [lệnh LAN/VPN](SCRIPTS.md). Thử [clip đầu tiên](#check).

### Sao lưu, nâng cấp từ 3.4.0 và rollback

Đặt lại `RT` theo thư mục đang chạy. Dùng đúng mount thực tế. Lưu bản sao mã hóa ngoài runtime, giữ mật khẩu ở nơi khác. Đảm bảo API hoạt động rồi chạy từ source mới. Không chạy FRESH lần hai.

```bash
RT=/opt/mini-nvr
command -v age >/dev/null || sudo apt-get install -y age
if sudo test -f "$RT/docker-compose.override.yml"; then
  sudo cp -a "$RT/docker-compose.override.yml" "/root/nvr-override-$(date +%s).yml"
fi
sudo bash "$RT/backup-project.sh" "/root/nvr-$(date +%Y%m%d-%H%M%S).tar.gz.age" &&
curl -fsS --max-time 5 http://127.0.0.1:9997/v3/info &&
sudo bash ./install.sh --project-dir "$RT"
sudo python3 "$RT/nvr-backup.py" --project-dir "$RT" list
sudo bash "$RT/status.sh" --stdout-only
```

Standalone dùng `ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.1` trên AMD64 và ARM64. Docker và Home Assistant App đóng gói cùng bản vá. Với image chuẩn cũ, kể cả 1.22.1 gốc, bộ cài kiểm tra phiên bản image có sẵn hoặc tải về, xác thực cấu hình, lưu Compose cũ và chỉ tạo lại MediaMTX khi cần. Giữ file override. Nếu API sau đổi image lỗi, bộ cài thử rollback. Nếu đã đúng phiên bản, các phiên MediaMTX được giữ. Image tùy biến cần kiểm tra thủ công. Giữ image cũ đến hết thời gian rollback.

Để quay lại, lấy đúng ID dòng `installer` mang phiên bản trước, xác nhận `RESTORE`. Kiểm tra lại [clip](#check). Để gỡ, chọn riêng lệnh thứ hai và xác nhận `UNINSTALL`. Giữ runtime và ổ ghi cho đến khi kiểm tra bản sao.

```bash
sudo python3 "$RT/nvr-backup.py" --project-dir "$RT" rollback SNAPSHOT_ID
```

```bash
sudo bash "$RT/uninstall.sh"
```

## Docker Compose

Một container `nvr` chứa Nginx, backend, MediaMTX và bộ lập lịch. Volume `mini-nvr_config` gắn tại `/data`. Thư mục video của host gắn tại `/recordings`. Ví dụ Linux bên dưới dùng image phát hành. Giữ tên project cố định khi đổi thư mục source.

### Cài mới

Từ thư mục source đã tải, tạo cấu hình ngoài repo. Chỉ tạo file mật khẩu khi cài mới. Thay IP mẫu bằng địa chỉ thật của host và dùng mật khẩu riêng.

```bash
D="$HOME/.config/mini-nvr"
umask 077
mkdir -p "$D"
mountpoint -q /mnt/nvr && sudo mkdir -p /mnt/nvr/recordings
for role in admin viewer; do
  read -rsp "$role password: " pw && echo
  [[ -n "$pw" ]] && printf '%s\n' "$pw" > "$D/$role"
  unset pw
done
cat > "$D/runtime.env" <<EOF
RECORDINGS_DIR=/mnt/nvr/recordings
ADMIN_PASSWORD_FILE=$D/admin
VIEWER_PASSWORD_FILE=$D/viewer
NVR_BIND_IP=192.0.2.10
NVR_WEBRTC_HOSTS=192.0.2.10
TZ=Asia/Ho_Chi_Minh
EOF
cat > "$D/image.yaml" <<'EOF'
services:
  nvr:
    image: ghcr.io/binhtph/mini-nvr:3.4.1
EOF
```

Chạy lại đoạn định nghĩa `dc` trong mỗi phiên Bash từ thư mục source. TCP 8088 và UDP 8189 cùng bind một IP. `NVR_WEBRTC_HOSTS` nhận nhiều IP cách nhau bằng dấu phẩy, nhưng từng IP phải có đường đến cổng UDP thật.

```bash
D="$HOME/.config/mini-nvr"
dc() {
  sudo docker compose -p mini-nvr --env-file "$D/runtime.env" \
    -f deploy/docker/compose.yaml -f "$D/image.yaml" "$@"
}
mountpoint -q /mnt/nvr && dc config --quiet && dc pull nvr && dc up -d --no-build
dc ps
```

Mở `http://HOST:8088`, dùng `viewer` và mật khẩu tương ứng, đăng nhập Admin bằng biểu tượng người dùng. Xác minh [ghi và phát](#check). Trên Docker Desktop, đường dẫn bind phải được chia sẻ với VM Linux. Named volume do Docker quản lý, không trỏ tới thư mục video Windows.

### Nâng cấp, rollback và gỡ

1. Với bản đang chạy, xác minh đúng project, tên volume, đường dẫn video và file secrets. Nếu tên khác, dùng đúng giá trị cũ. Xuất cấu hình từ Web UI và lưu thêm bản volume khi dịch vụ đã dừng. Cất bản tar có chứa secret trong kho mã hóa.

```bash
umask 077
sudo docker volume inspect mini-nvr_config --format '{{.Name}}' &&
dc stop &&
sudo docker run --rm -v mini-nvr_config:/data:ro alpine:3.22 tar -C /data -czf - . > "$D/config-$(date +%s).tgz"
```

2. Kiểm tra `tar -tzf FILE.tgz >/dev/null`, giữ file image cũ và đổi tag trong `image.yaml` thành `3.4.1`. Chạy lại `dc pull nvr` rồi `mountpoint -q /mnt/nvr && dc up -d --no-build`. Kiểm tra camera cũ và clip mới.
3. Rollback bằng tag cũ và cấu hình cùng thời điểm. Khi cần phục hồi dữ liệu, dừng container, giải nén vào volume mới chưa dùng, tạo file override dưới đây. Thay `FILE.tgz` và kiểm tra kho ghi trước khi bật. Giữ override cho các lần sau.

```bash
dc stop
RESTORED="mini-nvr-restore-$(date +%s)"
sudo docker volume create "$RESTORED" &&
sudo docker run --rm -i -v "$RESTORED:/data" alpine:3.22 tar -C /data -xzf - < "$D/FILE.tgz" &&
printf 'volumes:\n  config:\n    external: true\n    name: %s\n' "$RESTORED" > "$D/restore.yaml" &&
mountpoint -q /mnt/nvr && dc -f "$D/restore.yaml" up -d --no-build
```

4. Gỡ dịch vụ bằng `dc down` với cùng file Compose. Giữ volume, secrets và bản ghi. Không thêm `-v`.

## Home Assistant App

Supervisor quản lý image `ghcr.io/binhtph/mini-nvr-ha`. Ingress dùng cổng nội bộ 8099, cấu hình ở `/data`, video mặc định ở `/media/mini-nvr`. Kho cũ có thể nằm trong thư mục con `recordings`. Không chạy script Linux trên HAOS.

1. Dùng tài khoản quản trị HA. Để tách ổ, gắn SSD vào host/VM, mở **Settings → System → Storage**, thêm [Local disk storage](https://www.home-assistant.io/common-tasks/os/#local-disk-storage) loại **Media**, tên `camera` nếu hệ thống hỗ trợ. Đọc cảnh báo định dạng. Nếu chưa có ổ, để trống `recording_storage`.
2. Mở **Settings → Apps → App Store → ⋮ → Repositories**, thêm `https://github.com/binhtph/ha-addons`, làm mới, chọn **Mini NVR** (experimental) → **Install**. Trong **Configuration**, điền mật khẩu Admin thật và cấu hình bên dưới.

```yaml
admin_password: "REPLACE_WITH_PRIVATE_PASSWORD"
viewer_password: ""
direct_web: false
quota_gib: 20
recording_storage: ""
timezone: "Asia/Ho_Chi_Minh"
log_level: info
webrtc_hosts: ""
```

3. Nếu đã gắn đúng ổ Media, đổi thành `recording_storage: camera` để dùng `/media/camera/mini-nvr`. Đổi kho không chuyển video cũ. Lưu, bật Start on boot và Show in sidebar, nhấn Start → Open Web UI. Phiên HA cho quyền xem qua Ingress. Đăng nhập Mini NVR Admin để cấu hình. Muốn mở 8088 riêng phải đặt Viewer, bật `direct_web` và ánh xạ cổng trong Network.
4. Thử [clip đầu tiên](#check). Trong **Settings → System → Backups**, tạo bản sao thủ công chỉ chọn App Mini NVR, tải về cùng thông tin giải mã trước Update. Chọn thêm Media hoặc sao lưu video riêng nếu cần. Sau cập nhật thử lại Ingress và ghi/phát.
5. Rollback bằng Restore bản sao đã chọn đúng phiên bản App trong Supervisor. Trên máy mới thêm lại repo, khôi phục App và gắn đúng kho trước khi chạy. Gỡ bằng Stop → Uninstall sau khi kiểm tra bản sao. Không xóa Media.

<a id="check"></a>
## Kiểm tra chung sau cài đặt

1. Trong **Hệ thống → Tổng quan** kiểm tra API MediaMTX, sau đó **Lưu trữ & Sao lưu → Ổ ghi** đối chiếu đường dẫn, dung lượng và Storage Guard. Nếu sai kho, dừng tại đây.
2. Admin mở **Camera & Ghi hình → Camera → Thêm**, nhập tên và URL SD `rtsp://camera.example.invalid:554/stream1` thay bằng URL của camera thử, lưu OFF. Mở **Trực tiếp** và xác minh hình chuyển động.
3. Chọn SD liên tục, chờ ít nhất hai phút, mở **Xem lại**, chọn camera, ngày và đoạn vừa hoàn tất. Phát đến cuối. Kiểm tra lần nữa sau khi khởi động lại trong kỳ bảo trì. Đổi OFF nếu chỉ thử. [Tiếp tục cấu hình](USER-GUIDE.vi.md).
