# Mini NVR 2.6

**Lightweight RTSP Network Video Recorder · MediaMTX · Python · Nginx**

Mini NVR dành cho Linux (Armbian, Debian, Ubuntu), ghi hình RTSP từ DVR/NVR hoặc IP camera. Ưu tiên không transcoding video, tiết kiệm CPU/RAM và dung lượng ổ đĩa. Hỗ trợ H.264/H.265 tùy khả năng giải mã của trình duyệt.

Tài liệu này dành cho mã nguồn **v2.6**, không bổ sung tính năng chưa có trong phiên bản này. Các lệnh giả định Debian/Ubuntu/Armbian có systemd, Bash và quyền quản trị. Ví dụ dùng HA1 với project `/home/binh/mini-nvr`; host mới có thể chọn `/opt/mini-nvr`. Thay các đường dẫn, địa chỉ và tài khoản ví dụ bằng thông tin của bạn. Không đưa mật khẩu hoặc RTSP URL thực vào GitHub.

## Mục lục

- [1. Tính năng và kiến trúc](#1-tính-năng-và-kiến-trúc)
- [2. Yêu cầu và chuẩn bị host](#2-yêu-cầu-và-chuẩn-bị-host)
- [3. Đưa mã nguồn lên GitHub](#3-đưa-mã-nguồn-lên-github)
- [4. Fresh Install từ GitHub hoặc ZIP](#4-fresh-install-từ-github-hoặc-zip)
- [5. Kiểm tra sau khi cài đặt](#5-kiểm-tra-sau-khi-cài-đặt)
- [6. Cài đặt dang dở và xử lý lỗi](#6-cài-đặt-dang-dở-và-xử-lý-lỗi)
- [7. Nâng cấp và rollback](#7-nâng-cấp-và-rollback)
- [8. Sử dụng Web UI](#8-sử-dụng-web-ui)
- [9. Storage và retention](#9-storage-và-retention)
- [10. Cấu hình và bảo mật](#10-cấu-hình-và-bảo-mật)
- [11. Backup và Restore sang host khác](#11-backup-và-restore-sang-host-khác)
- [12. Chuyển thư mục cài đặt](#12-chuyển-thư-mục-cài-đặt)
- [13. Vận hành và troubleshooting](#13-vận-hành-và-troubleshooting)
- [14. Gỡ cài đặt an toàn](#14-gỡ-cài-đặt-an-toàn)
- [15. Kiểm thử và giới hạn](#15-kiểm-thử-và-giới-hạn)

### Mới trong v2.6

- **Smart Audio:** chọn Live View 1 camera → Audio thông minh. Backend dò audio track theo stream đang xem. AAC phát trực tiếp (không tạo relay); G711/G726 hoặc codec khác có thể giải mã được dùng FFmpeg chuyển sang AAC, giữ nguyên video. Nếu không có audio track, báo rõ. Relay hỗ trợ trạng thái `online` và `ready` của MediaMTX; lỗi FFmpeg được ghi journal (URL RTSP được che), tối đa một relay/host. Không tự bật audio khi mở trang. Có thể phải bấm Play/loa do chính sách autoplay của browser.
- **Playback HLS có audio:** copy AAC-LC khi tương thích, chuyển G711 µ-law/A-law và codec khác có thể giải mã sang AAC-LC 16 kHz mono 32 kbps; bản ghi không audio vẫn video-only. Video H.264/H.265 copy nguyên bản. Playlist dừng nếu thay đổi codec video hoặc cấu hình audio đầu ra, UI thông báo chọn thời gian tiếp theo. Cache HLS phiên bản riêng, dùng chung giới hạn mục tiêu 96 MiB với Download Compatible.
- **Download Compatible MP4:** tải segment đã chọn với video nguyên bản và audio AAC; dùng khi Windows/iPhone không phát G711 trong file gốc. Nút Tải file gốc không thay đổi byte dữ liệu. Cả hai tải một segment, không phải toàn bộ khoảng HLS 5–60 phút. Segment tương thích giới hạn đầu vào 48 MiB, đầu ra dưới 47 MiB; file lớn dùng tải gốc. Không cam kết H.265 phát được trên mọi thiết bị.
- **Lịch bản ghi:** Playback → Lịch bản ghi (cạnh ngày). Chọn tháng bằng mũi tên. Chấm xanh = có ít nhất một segment được đánh giá sẵn sàng; chấm vàng = chỉ có file chưa sẵn sàng; ngày không chấm = không thấy bản ghi trong inventory. Dựa vào camera/SD/HD và file còn tồn tại, múi giờ GMT+7; có tính segment vắt qua nửa đêm. Click ngày có bản ghi sẽ nhảy tới segment sẵn sàng đầu tiên trong ngày, nếu không có thì về 00:00. Inventory refresh mỗi 30 giây khi Playback đang mở, không ffprobe tất cả file. Metadata thời gian ước tính, không bảo đảm từng file giải mã tốt. Giữ date input để nhập tay; lịch native không hỗ trợ chấm tùy chỉnh.
- Upgrade v2.5: Export Configuration, sau đó `bash install.sh --project-dir /home/binh/mini-nvr`. Không chạy Fresh Install. Giữ `/mnt/sdcard/recordings`, quota 20 GiB, retention và cấu hình hiện có; backend/Nginx khởi động lại, không chủ động restart MediaMTX. Đăng nhập Admin lại sau restart.

### Tính năng kế thừa từ v2.5

- Live View phân trang 1/4/8, hỗ trợ nhiều camera HD đồng thời; fallback SD cho camera không có HD. Giữ hai bản vá nền đen và căn giữa single view. Thử tăng dần số HD, không bảo đảm HA1 giải mã được mọi luồng.
- Configuration: Copy RTSP SD/HD mẫu (Hikvision theo kênh; chỉ placeholder). Archive trước khi Delete Camera. Xóa cấu hình vĩnh viễn chỉ khi không còn file hoặc người quản trị xác nhận xóa cả video; bảo vệ file mới dưới 180 giây, file lạ, symlink và mount không hợp lệ. Archive vẫn là cách giữ video. Xóa không có undo; lỗi I/O giữa chừng có thể đã xóa một phần file, registry giữ nguyên nếu chưa commit.
- Admin Login tạo cookie phiên HttpOnly/SameSite=Strict; 30 phút không thao tác Admin, tối đa 8 giờ. Admin Logout, đổi mật khẩu hoặc restart backend làm phiên hết hiệu lực. Basic Auth viewer vẫn riêng; không lưu password trong localStorage/sessionStorage. Các xác nhận xóa/quota vẫn giữ nguyên. HTTP chỉ dùng trên LAN tin cậy hoặc VPN/SSH tunnel; HTTPS reverse proxy phải cấu hình đúng scheme để cookie Secure được bật.
- Test SD/HD hiển thị audio codec. Live View 1 camera → Audio thông minh: AAC trực tiếp, G711 dùng relay AAC 64 Kbps mono 48 kHz; không có audio báo rõ. Chuyển camera/stream hoặc Stop sẽ dừng relay; lease hết hạn khoảng 60 giây sau heartbeat cuối. Xem `journalctl -u mini-nvr -n 80 --no-pager` nếu relay lỗi. Chưa kiểm thử relay thật trên Hikvision/HA1.
- Storage Forecast với ổ ngoài không lấy phần trống eMMC làm quota ổ ngoài (vẫn cần root free >=3 GiB và storage free >=2 GiB). Script `move-nvr-storage.sh` chuyển storage của project đã cài mà không sửa code runtime, người dùng phải tự format và mount trước.

### Tính năng kế thừa từ v2.4

- Configuration → Display Settings: Global Aspect Ratio (`Original / Auto`, `Force 16:9`, `Force 4:3`, `Crop / Cover`).
- Configuration → Edit Camera: đặt SD và HD độc lập; `Theo mặc định` kế thừa global. Camera v2.3 chưa có thuộc tính mới sẽ kế thừa `Original / Auto` sau upgrade. Không tự ép mọi camera về 16:9.
- Playback: chọn tỷ lệ tạm thời cho clip đang xem hoặc kế thừa cấu hình camera. Lựa chọn tạm không được lưu; HLS VOD, MP4 Range và Blob dùng cùng player.
- Live iframe của MediaMTX được hiệu chỉnh bằng CSS cùng origin; không resize/transcode bằng FFmpeg. Chế độ fullscreen native của trình duyệt có thể hiển thị khác. File gốc, bitrate, dung lượng ghi không đổi.
- `Test SD/HD` hiển thị SAR và DAR nếu stream khai báo. Với CAM01 Hikvision 352×288 / 960×1088 thiếu SAR/DAR, thử Force 16:9 cho cả SD/HD; camera khác chọn theo hình ảnh thực tế, CAM08 có thể giữ Original.
- Configuration → Bulk Add — Hikvision: hostname/IPv4, RTSP port, username/password, danh sách kênh cách nhau bằng dấu phẩy (ví dụ `1,2,3,4,5,6,7,9`). Tự URL-encode credential, sinh Main/Sub stream; OFF mặc định, có thể chọn SD. Kiểm tra trùng kênh theo endpoint đã có, không tự dò kênh; tối đa 32 camera kể cả archived. Không chạy lại bulk add cho camera đã đăng ký.
- `config/cameras.json` lưu `aspectRatioSD`, `aspectRatioHD`; `config/settings.json` lưu `defaultAspectRatio`. Export/Import mã hóa v2.6 lưu cả các thuộc tính này. Import backup cũ vẫn hỗ trợ; nếu merge, giữ override hiện có khi backup không chứa thuộc tính mới. Import ngược vào v2.3 có thể bỏ các thiết lập tỷ lệ.

**Upgrade từ v2.3/v2.4/v2.5:** Export Configuration trước, sao lưu project, giải nén v2.6 vào source directory riêng rồi chạy `bash install.sh --project-dir /home/binh/mini-nvr`. Không chạy Fresh Install, không xóa video hoặc registry. Installer restart backend và recreate Web UI, không chủ động restart MediaMTX. Sau khi upgrade, refresh trình duyệt và chọn tỷ lệ trong Edit Camera.

## 1. Tính năng và kiến trúc

| Nhóm | Chức năng |
|---|---|
| Live View | Layout 1/4/8 camera, phân trang; SD/HD đa luồng; AAC relay single view; Stop Live |
| Playback | Lịch có chấm xanh theo ngày; timeline GMT+7; HLS VOD + audio; MP4 Range; Blob; tải segment gốc hoặc MP4 tương thích |
| Storage | Tổng dung lượng, SD/HD từng camera, quota, dự báo bitrate/retention, xóa theo khoảng thời gian hoặc dung lượng |
| Recording | OFF, SD, HD, BOTH; lưu cấu hình qua restart |
| Configuration | Add/Edit/Test/Delete camera; Archive/Restore; copy RTSP mẫu; Export/Import mã hóa; Admin Session |
| System | Camera status, CPU, RAM, swap, load, filesystem; cập nhật dashboard 10 giây |
| Deployment | Fresh Install, upgrade dynamic registry, chọn project/storage path, backup và rollback |

```text
DVR / IP Cameras (RTSP TCP)
           |
           v
MediaMTX 1.21.4 (Docker, host networking) ---> fMP4 recordings
           |                                      |
           | HLS / Playback / Control API          | quota / cleanup / VOD
           v                                      v
Nginx (Docker) <---------------------- Python backend (systemd)
           |
           v
Browser PC / iPhone / Tablet :8088
```

Không database. Hai container cố định `mediamtx`, `camera-webui`; một service `mini-nvr.service` và một cron guard. Chỉ hỗ trợ **một instance trên mỗi host**. Không triển khai AI, ONVIF discovery hay event recording trong bản này. Camera registry tối đa 32 entry (kể cả archived), không phải cam kết hiệu năng phần cứng.

## 2. Yêu cầu và chuẩn bị host

### 2.1. Hệ điều hành và tài nguyên

- Linux ARM64 hoặc AMD64 tương thích Docker image; systemd, cron, Python 3 và FFmpeg/FFprobe.
- Docker Engine và Docker Compose v2 phải có sẵn. Cài theo hướng dẫn chính thức phù hợp distro: https://docs.docker.com/engine/install/ . Không cài chồng lên Docker đang phục vụ ứng dụng khác.
- Kết nối mạng/DNS từ host tới địa chỉ RTSP của camera; cần Internet để tải image lần đầu.
- Root filesystem phải còn ít nhất 3 GiB; filesystem recording phải còn ít nhất 2 GiB. Installer còn kiểm tra quota yêu cầu không vượt dung lượng an toàn. Nếu cùng filesystem root, ngưỡng 3 GiB được áp dụng.
- Nếu dùng ổ rời, mount ổ trước khi cài, cấu hình mount bền vững qua reboot (ví dụ `/etc/fstab` theo UUID). Không để Docker ghi xuống thư mục trống trên eMMC khi ổ bị mất mount.

### 2.2. Dependencies

```bash
sudo apt update
sudo apt install -y git unzip python3 python3-cryptography ffmpeg curl cron util-linux iproute2 apache2-utils openssl
sudo docker info
sudo docker compose version
python3 -c 'from cryptography.hazmat.primitives.ciphers.aead import AESGCM; print("AESGCM OK")'
ffmpeg -version | head -1
uname -m
```

`age` là tùy chọn, chỉ cần khi dùng full project backup. Các lệnh cài đặt và thao tác service phía dưới dùng root. Nếu đang ở user thường, `sudo -i` trước các block quản trị. Git có thể chạy bằng user thường; không cần lưu GitHub credential của user vào root.

### 2.3. Kiểm tra port và storage

```bash
sudo ss -lntp | grep -E ':(8554|8888|9996|9997|8088|8091)\b' || true
sudo docker ps -a
lsblk -f
df -h /
```

| TCP port | Dịch vụ | Bind mặc định |
|---|---|---|
| 8554 | RTSP local MediaMTX | 127.0.0.1 |
| 8888 | HLS Live | 127.0.0.1 |
| 9996 | Playback API | 127.0.0.1 |
| 9997 | Control API | 127.0.0.1 |
| 8091 | Python Backend | 127.0.0.1 |
| 8088 | Web UI Nginx | Host/LAN |

Port 15554 trong ví dụ Hikvision là port **DVR từ xa**, không phải port local Mini NVR. Không kill tiến trình lạ để giải phóng port. Không dừng UniFi, MongoDB hoặc các Docker stack khác. Fresh Install có bước `REPLACE` nếu tìm thấy Mini NVR cũ; đồng ý sẽ dừng và thay hai container NVR, làm gián đoạn ghi hình.

## 3. Đưa mã nguồn lên GitHub

### 3.1. Phân biệt source và runtime

| Thư mục ví dụ | Mục đích | Đưa lên GitHub? |
|---|---|---|
| `~/src/mini-nvr` | Checkout mã nguồn, installer, tests | Có |
| `/home/binh/mini-nvr` | Runtime đang chạy, `.env`, config, video | Không |
| `/opt/mini-nvr` | Runtime mặc định trên host mới | Không |

**Không chạy `git init` hoặc `git add .` trong thư mục runtime.** Gitignore không bảo vệ file đã được track và không thay thế việc kiểm tra staged diff. Repository nên là Private, không chứa mật khẩu kể cả dưới dạng backup không mã hóa.

### 3.2. Chuẩn bị source lần đầu

Tạo repository trống (Private), tên `mini-nvr` tại https://github.com/new . Không khởi tạo README hoặc license trên GitHub nếu muốn push source hiện tại làm commit đầu tiên.

Tải ZIP v2.6 kèm README này hoặc chép README vào bộ cài đã giải nén. Dùng thư mục nguồn riêng, trống, ví dụ:

```bash
mkdir -p "$HOME/src"
# Đổi tên ZIP nếu dùng gói phân phối khác.
unzip /tmp/mini-nvr-2.6.zip -d "$HOME/src"
cd "$HOME/src/mini-nvr"
ls -la
```

File `project-path.sh` và `.gitignore` bắt buộc đi cùng bộ cài. Nếu đang dùng source đã có tại `/tmp/mini-nvr-23/mini-nvr`, có thể copy toàn bộ source (kể cả file ẩn) sang thư mục checkout riêng thay vì unzip lần nữa.

### 3.3. Git identity và SSH authentication

```bash
git config --global user.name "YOUR NAME"
git config --global user.email "YOUR GITHUB EMAIL"
```

Nếu chưa có SSH key cho GitHub, tạo key mới, chọn passphrase và không ghi đè key hiện có:

```bash
ssh-keygen -t ed25519 -C "YOUR GITHUB EMAIL"
# Nếu dùng tên file mặc định và chưa có key cũ:
cat ~/.ssh/id_ed25519.pub
```

Copy **public key `.pub`** vào https://github.com/settings/keys . Không copy private key. Khi kết nối lần đầu, kiểm tra SSH host fingerprint theo tài liệu GitHub trước khi chấp nhận. Nếu key có passphrase, có thể dùng `ssh-agent`/`ssh-add`.

```bash
ssh -T git@github.com
```

GitHub có thể trả exit code 1 dù xác thực SSH thành công (không cung cấp shell); đọc thông báo xác thực. Hướng dẫn: https://docs.github.com/en/authentication/connecting-to-github-with-ssh . Với HTTPS, dùng cơ chế credential/PAT phù hợp, không nhúng token trong URL hay script.

### 3.4. Commit và push

Trong **source checkout**, không phải runtime:

```bash
cd "$HOME/src/mini-nvr"
git init -b main
# Git cũ không có -b: git init rồi git branch -M main

git add .gitignore README.md fresh-install.sh install.sh project-path.sh \
  rollback.sh backup-project.sh cleanup.py preset.py status.sh server.py \
  nginx.conf selftest.py selftest-dynamic.py selftest-config.py selftest-aspect.py selftest-v25.py selftest-paths.sh move-nvr-storage.sh web/
git status --short
git diff --cached --stat
git diff --cached
```

Kiểm tra toàn bộ nội dung staged trên terminal riêng: chỉ có source, không có `.env`, `.htpasswd`, `config/`, recordings, token, RTSP URL chứa tài khoản thật, backup. Không chia sẻ diff nếu vô tình có secret. Khi sạch mới commit:

```bash
git commit -m "Mini NVR 2.6 portable installer and operations guide"
git remote add origin git@github.com:YOUR_USERNAME/mini-nvr.git
git push -u origin main

git tag -a v2.6 -m "Mini NVR 2.6"
git push origin v2.6
```

Thay `YOUR_USERNAME`. Nếu `origin` đã tồn tại, dùng `git remote -v` để xác nhận repository, không thêm lại. Nếu remote đã có commit, không force-push để ghi đè; kiểm tra lịch sử và merge theo nhu cầu. Nếu tag `v2.6` đã tồn tại, không sửa tag phát hành; commit tài liệu mới và dùng tag riêng (ví dụ `v2.6-docs.1`).

### 3.5. Cập nhật mã nguồn về sau

```bash
cd "$HOME/src/mini-nvr"
git status
git pull --ff-only
# Chỉnh sửa source và chạy test (mục 15) trước khi commit.
git add README.md  # ví dụ chỉ thay README
git diff --cached
git commit -m "docs: update installation guide"
git push
```

`git pull` chỉ cập nhật checkout. Không tự nâng cấp runtime. Dùng `install.sh` với đúng project khi nâng cấp phần mềm. Nếu lỡ commit mật khẩu, hãy thu hồi/đổi mật khẩu hoặc token ngay; xóa file và thêm `.gitignore` không xóa secret khỏi lịch sử Git. Xử lý lịch sử theo https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository .

## 4. Fresh Install từ GitHub hoặc ZIP

### 4.1. Chọn đúng loại cài đặt

| Tình huống | Lệnh |
|---|---|
| Host mới, thư mục trống | `fresh-install.sh` |
| Đổi thư mục triển khai, cần giữ cấu hình | Export → Fresh Install vào thư mục mới → Import |
| Fresh Install đã tạo MediaMTX/Nginx nhưng backend lỗi | `install.sh --project-dir ...` nếu đủ prerequisites (mục 6) |
| Upgrade v2.1/v2.2 Fresh Install registry động | `install.sh --project-dir ...` |
| v2.0 hoặc legacy YAML không có `.fresh-nvr` | Không hỗ trợ upgrade trực tiếp; cần migrate hoặc fresh host riêng |

### 4.2. Clone source

Trên host mới có Git và quyền read repository:

```bash
mkdir -p "$HOME/src"
cd "$HOME/src"
git clone --branch v2.6 git@github.com:YOUR_USERNAME/mini-nvr.git
cd mini-nvr
pwd
git log -1 --oneline
```

Có thể thay `v2.6` bằng tag bạn thực sự đã push. Không clone vào thư mục runtime định dùng. SSH private repo phải được cấp quyền trước; host chỉ cài đặt có thể dùng deploy key read-only. Không dùng clone URL chứa password/token.

Nếu cài offline bằng ZIP source đã tải, giải nén tại thư mục riêng. Docker image và packages vẫn cần có sẵn nếu host không kết nối Internet:

```bash
mkdir -p /tmp/mini-nvr-src
unzip /tmp/mini-nvr-2.6.zip -d /tmp/mini-nvr-src
cd /tmp/mini-nvr-src/mini-nvr
```

### 4.3. Fresh Install

Cài dependencies ở mục 2. Chọn thư mục project riêng, tuyệt đối, canonical, không symlink, không dấu cách. Không được trùng hoặc lồng nhau với thư mục source. Dùng `/opt/mini-nvr` cho host mới hoặc `/home/binh/mini-nvr` cho HA1.

```bash
# Đứng trong source checkout đã kiểm tra.
sudo bash fresh-install.sh --project-dir /opt/mini-nvr
# HA1: thay /opt/mini-nvr bằng /home/binh/mini-nvr.
```

Nếu không truyền `--project-dir`, installer sẽ hỏi `Installation directory [/opt/mini-nvr]:`.

| Prompt | Ý nghĩa / ví dụ |
|---|---|
| `Type FRESH to continue` | Nhập `FRESH` nếu cài mới |
| `Recording directory` | Enter = `<project>/recordings`; hoặc đường dẫn mount ngoài đã chuẩn bị |
| `Safety hard cap GiB [1]` | 1 GiB cho lab eMMC; host SSD chọn theo dung lượng an toàn |
| `Maximum recording age ... [30m]` | Ví dụ `30m`, `24h`, `168h` (7 ngày); installer chấp nhận số nguyên kèm `s`, `m`, `h`, không dùng `7d` |
| `REPLACE` (nếu phát hiện cũ) | Chỉ xác nhận sau khi backup; thay container/service NVR cũ |
| Web UI login password | Tạo mật khẩu tài khoản `viewer`, nhập xác nhận |
| Hikvision 8-camera preset `[y/N]` | `y` nếu muốn tạo 8 camera ngay; `N` nếu sẽ Import hoặc Add Camera thủ công |
| DVR hostname/IP, port, username/password | Chỉ hỏi khi preset = y; port mặc định 554; nhập port DVR thực tế |
| Mini NVR Admin password | 10–256 ký tự, nhập lại chính xác; sai được nhập lại |

Preset Hikvision tạo camera `cam01`–`cam08`, kênh 1–7 và 9, SD `channel*100+2`, HD `channel*100+1`. Mặc định ghi SD. HD on demand. Mật khẩu RTSP được nhập ẩn và encode trong URL. Camera thông thường không cần preset; thêm từ tab Configuration sau.

**Fresh Install không dùng thư mục video đã có file.** Chọn thư mục recording mới/trống; không xóa video cũ chỉ để installer chạy. Fresh Install có thể tạo file/thư mục trước khi gặp lỗi, không phải giao dịch nguyên tử. `REPLACE` không phải di chuyển video. Nó dừng stack cũ và có thể archive legacy state; cần giữ backup cũ để phục hồi.

Ví dụ storage ngoài: mount SSD tại `/mnt/nvr-disk`, kiểm tra `findmnt -T /mnt/nvr-disk`, sau đó nhập `/mnt/nvr-disk/recordings` (trống). Installer từ chối external path nằm trên root hoặc chồng lên project. Nếu `/opt/mini-nvr` đang có backend legacy v2.1, chọn thư mục khác; giữ bản cũ cho rollback.

## 5. Kiểm tra sau khi cài đặt

```bash
# Root; chọn chính xác thư mục đã cài.
BASE=/home/binh/mini-nvr
cd "$BASE"
ls -la
ls -la config backend system
systemctl status mini-nvr --no-pager
systemctl show mini-nvr -p ExecStart
systemctl is-active cron
cat /etc/cron.d/camera-backup
curl -fsS http://127.0.0.1:8091/nvr/health
bash status.sh
```

Health phải có `"storageOK": true`. `status.sh` gọi `/nvr/status`, cho biết host, camera, storage, forecast và warning. Xem mount Docker (không in env chứa secret):

```bash
docker inspect mediamtx camera-webui \
  --format '{{.Name}}{{range .Mounts}}{{println}}{{.Source}} -> {{.Destination}}{{end}}'
docker stats mediamtx camera-webui --no-stream
free -h
df -h /
```

Web: `http://HOST-IP:8088` (ví dụ `http://ha1:8088` nếu DNS phân giải được). Login `viewer`. Kiểm tra auth từ terminal:

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/
# Mong muốn: 401 khi chưa đăng nhập.
curl -u viewer -fsS http://127.0.0.1:8088/nvr/health
# curl hỏi mật khẩu viewer, không truyền mật khẩu trên command line.
```

Checklist trước khi đưa vào vận hành:

- [ ] Service `mini-nvr` và cron active; MediaMTX và Nginx running; đường dẫn bind mount, systemd, cron đúng project.
- [ ] Registry có số camera mong muốn; SD đang ghi; HD idle khi không xem là bình thường.
- [ ] Live View SD/HD, Stop; Playback trên PC và iPhone; kiểm tra clip sau khi có segment hoàn thành.
- [ ] Storage/forecast, quota và free disk hợp lý; kiểm tra cron log.
- [ ] Export Configuration mã hóa và lưu off-host; thử restore trên lab riêng nếu có thể.

## 6. Cài đặt dang dở và xử lý lỗi

### 6.1. Chẩn đoán trước khi cài lại

```bash
BASE=/home/binh/mini-nvr
for f in .fresh-nvr .env mediamtx.yml docker-compose.yml cleanup.py \
         webui/docker-compose.yml webui/nginx.conf webui/.htpasswd webui/html/index.html \
         config/cameras.json config/storage.json; do
  if [ -f "$BASE/$f" ]; then printf 'OK      %s\n' "$f"; else printf 'MISSING %s\n' "$f"; fi
done
docker ps -a
systemctl is-active mini-nvr cron
systemctl show mini-nvr -p ExecStart
curl -fsS http://127.0.0.1:9997/v3/paths/list >/dev/null && echo 'MediaMTX API OK'
ss -Hltn 'sport = :8888'
```

Nếu chưa xác định project hiện tại, đọc `ExecStart`, cron và Docker mounts ở mục 5. Không tự tạo `.fresh-nvr` để bypass kiểm tra. Marker chỉ chứng minh installer đã đi tới một bước, không chứng minh toàn bộ infrastructure đã xong.

### 6.2. Resume khi MediaMTX và Nginx đã được triển khai

Áp dụng khi Fresh Install đã tạo đầy đủ file, container, Basic Auth, cron và MediaMTX Control API/HLS hoạt động đúng thư mục. Lỗi nhập password hoặc lỗi backend sau đó không cần cài lại từ đầu.

```bash
# Tại source checkout v2.6, không phải runtime.
sudo bash install.sh --project-dir /home/binh/mini-nvr
```

Nếu lần trước ở `/home/binh/camera-backup`, truyền đúng đường dẫn đó. Installer kiểm tra marker `.fresh-nvr`, các file bắt buộc, Nginx và MediaMTX bind mount, storage, cron, port/API. Backend restart và Nginx recreate; không chủ động restart MediaMTX. Password admin cũ được giữ nếu config còn hash; v2.6 cho nhập lại nếu không đạt 10–256 ký tự hoặc xác nhận sai.

Nếu container tồn tại nhưng chỉ đang dừng, trước khi start phải kiểm tra đúng project/mount và nguyên nhân safety stop. Chỉ khi storage an toàn và config đã đủ:

```bash
BASE=/home/binh/mini-nvr
(cd "$BASE" && docker compose config --quiet && docker compose up -d)
(cd "$BASE/webui" && docker compose -p camera-webui config --quiet && docker compose -p camera-webui up -d)
systemctl is-active cron
```

Sau đó thử `install.sh`. Không chạy `docker compose up` nếu mount, quota hoặc ownership chưa được kiểm tra. Việc start lại MediaMTX có thể mất các path động cho tới khi backend sync.

### 6.3. Nếu Fresh Install thất bại ở giai đoạn sớm

| Lỗi | Xử lý |
|---|---|
| `Missing prerequisite: .../.env` | Sai project hoặc fresh infrastructure chưa tạo. Kiểm tra directory/mount; không tạo `.env` giả. |
| `requires ... dynamic-registry project` | Thiếu `.fresh-nvr` hoặc legacy YAML. Không bypass. |
| `Project directory is not empty` | Fresh Install cần thư mục trống; nếu đủ prerequisites thì resume, nếu chưa thì giữ project lỗi và cài vào thư mục mới. |
| `Nginx/MediaMTX mount does not belong ...` | Chọn lại đúng `--project-dir`, không chạy upgrade vào path mới tùy ý. |
| `Port ... in use` | Kiểm tra listener và owner; không dừng dịch vụ khác. |
| `Not enough free space` | Giảm hard cap hoặc dùng ổ khác đã mount, không tắt safety guard. |

Với cài đặt quá sớm không đủ prerequisites, giữ thư mục lỗi, config/backup và video. Nếu cần cài lại trên cùng host: backup trước, chọn project mới và recording directory trống, xác nhận `REPLACE` chỉ khi đã sẵn sàng ngắt stack cũ. Nếu không chắc stack nào đang chạy, ưu tiên cài trên host lab riêng. Không di chuyển hoặc xóa mount point.

### 6.4. Health check `curl: (7)` lúc khởi động

V2.6 có vòng lặp retry trước khi hoàn tất. Vài dòng `Failed to connect to 127.0.0.1 port 8091` ban đầu có thể chỉ là backend chưa bind socket. Nếu có `Mini NVR installed` và các kiểm tra hiện tại đều OK, không cần cài lại.

```bash
systemctl status mini-nvr --no-pager
curl -fsS http://127.0.0.1:8091/nvr/health
journalctl -u mini-nvr -n 80 --no-pager
```

Nếu curl vẫn lỗi hoặc `storageOK` false, cần tìm nguyên nhân; thông báo success cũ không chứng minh service hiện tại vẫn chạy. Nginx báo không sửa được default.conf read-only là bình thường nếu `nginx -t` thành công (mount `:ro`).

### 6.5. Dashboard `0/0` hoặc `0/8`

`0/0`: không có camera trong registry/view nhận được. `0/8`: đã có 8 camera nhưng chưa ready; với OFF/on-demand idle có thể bình thường. Kiểm tra số lượng registry cũ/mới mà không in password:

```bash
python3 - <<'PY'
import json
from pathlib import Path
for p in map(Path, ['/home/binh/mini-nvr/config/cameras.json',
                    '/home/binh/camera-backup/config/cameras.json',
                    '/var/lib/mini-nvr/cameras.json']):
    print('\n',p)
    if not p.is_file(): print('NOT FOUND'); continue
    try:
        d=json.loads(p.read_text()); print('Total:',len(d))
        for k,v in d.items(): print(k,v.get('label'),v.get('mode'))
    except (ValueError,TypeError,AttributeError): print('Invalid registry')
PY
```

Kiểm tra `state` đang dùng trong backend config (chỉ in đường dẫn):

```bash
python3 -c 'import json; print(json.load(open("/home/binh/mini-nvr/config/mini-nvr.json"))["state"])'
```

Cách ưu tiên: Import `.nvrbackup` qua Configuration khi registry đích trống (mục 11). Nếu không có backup, Add Camera qua Web. Với Hikvision 8 kênh, có thể tạo lại bằng preset CLI dưới đây. Chỉ dùng khi **registry đích trống**, path ID chưa được sử dụng và không có video cũ trùng ID. Nếu registry không trống, không ghi đè; dùng UI hoặc migrate rõ ràng.

```bash
# Root, đứng tại source v2.6 có preset.py.
BASE=/home/binh/mini-nvr
umask 077
TEMP=$(mktemp -d)
python3 preset.py "$TEMP/cameras.json"
# Chỉ tiếp tục nếu preset thành công và điều kiện trên được đáp ứng.
```

Kiểm tra path thực tế (không in source URL):

```bash
curl -fsS 'http://127.0.0.1:9997/v3/paths/list?itemsPerPage=100' | python3 -c 'import json,sys; print([p["name"] for p in json.load(sys.stdin).get("items",[])])'
```

Trong một phiên root, chạy đoạn phục hồi có kiểm tra registry/mode và sao lưu cấu hình, với `TEMP` đã tạo ở trên. Thao tác trực tiếp file chỉ dành cho recovery, không dùng thường xuyên. Không chạy cùng lúc người khác đang đổi cấu hình.

```bash
(
  set -e
  systemctl stop mini-nvr
  trap 'systemctl start mini-nvr' EXIT
  python3 - "$BASE" "$TEMP/cameras.json" <<'PY'
import json,sys
from pathlib import Path
b=Path(sys.argv[1]); cfg=b/'config'; new=json.loads(Path(sys.argv[2]).read_text())
assert json.loads((cfg/'cameras.json').read_text()) == {}, 'Target registry not empty'
s=cfg/'settings.json'
assert not s.exists() or not json.loads(s.read_text()).get('modes'), 'Existing modes: review before recovery'
root=Path(json.loads((cfg/'storage.json').read_text())['recordings'])
assert new and all(not (root/p).exists() for c in new for p in (c,c+'hd')), 'Existing video path: review first'
print('Registry recovery precheck OK')
PY
  SNAP=$(mktemp -d "$BASE/backups/preset-recovery-XXXXXX")
  cp -a "$BASE/config" "$SNAP/"
  install -o root -g root -m 600 "$TEMP/cameras.json" "$BASE/config/.cameras.new"
  mv "$BASE/config/.cameras.new" "$BASE/config/cameras.json"
)
# Sau khi xác nhận thành công, xóa bản plaintext tạm do chính bạn tạo:
rm -f "$TEMP/cameras.json"
rmdir "$TEMP"
```

`preset.py` dùng chế độ tạo file mới độc quyền; không trỏ thẳng vào registry đang tồn tại. Khi backend restart, mode SD từ preset sẽ được áp dụng và quota mặc định từng camera là 0 nếu chưa đặt. Kiểm tra lại `status.sh`, Recording và Live. Nếu muốn tận dụng registry cũ, dùng backup/export từ hệ thống cũ khi có thể; không trộn thủ công settings của hai host.

## 7. Nâng cấp và rollback

### 7.1. Chuẩn bị

Hỗ trợ upgrade v2.1/v2.2/v2.3/v2.4/v2.5 Fresh Install có registry động và cài lại v2.6 trên project tương thích. Không hỗ trợ legacy v2.0 chỉ có YAML/RTSP env. Với v2.1, file state cũ ở `/var/lib/mini-nvr/`, `/etc/mini-nvr*.json` được copy khi file mới chưa tồn tại, không tự xóa. Giữ file cũ phục vụ rollback. Nếu cài mới v2.6 không có marker/đủ prerequisites, làm mục 6 trước.

1. Export `.nvrbackup` ra PC/NAS; nếu có thể, thêm full project backup (mục 11).
2. Kiểm tra disk, mount, service, camera status và xác định đúng project. Lưu release/tag cũ và vị trí backup.
3. Đọc thay đổi của release mới, kiểm tra source trước khi chạy quyền root. Chọn thời điểm ít người xem; thay UI/backend làm gián đoạn Live/Playback của người dùng, dù installer không chủ động dừng recording MediaMTX.

### 7.2. Lấy source và upgrade

```bash
# User thường, trong checkout Git đã có:
cd "$HOME/src/mini-nvr"
git status
git fetch --tags origin
git tag -l
git checkout v2.6
# Thay bằng tag của phiên bản mục tiêu khi có release mới.
```

Nếu checkout theo branch `main`, dùng `git pull --ff-only` thay vì checkout tag. Khi checkout tag, HEAD detached là bình thường; không commit thay đổi mới trên detached HEAD. Dùng source riêng từ ZIP cũng được.

```bash
sudo apt install -y python3-cryptography
sudo bash install.sh --project-dir /home/binh/mini-nvr
# Nếu host chạy ở /home/binh/camera-backup, giữ đúng path cũ khi upgrade.
```

Installer tạo snapshot ở `backups/<timestamp>-<random>`, giữ admin hash nếu có, không thay `.htpasswd`/compose hiện tại, không đổi retention YAML; cập nhật backend, Web UI, cron, systemd. Không tự đổi thư mục đang triển khai. Sau nâng cấp chạy mục 5 và thử Playback, storage, mode, Export. Không gỡ bản cũ ngay khi chưa xác minh.

### 7.3. Rollback

Khi lỗi xảy ra sau bước tạo snapshot, installer có thể tự rollback. Nếu không hoàn tất hoặc cần quay lại UI/backend:

```bash
# Root, đúng project đang cài.
BASE=/home/binh/mini-nvr
ls -ld "$BASE"/backups/*
readlink -f "$BASE/backups/latest"
bash "$BASE/backend/rollback.sh"
```

Có thể chỉ định snapshot cụ thể bằng đường dẫn tuyệt đối nằm bên trong `backups/` và có file `paths`:

```bash
bash "$BASE/backend/rollback.sh" "$BASE/backups/TIMESTAMP-SUFFIX"
```

Thay `TIMESTAMP-SUFFIX` bằng tên thực. `latest` là snapshot trước lần upgrade thành công gần nhất, không nhất thiết là lần thất bại vừa xảy ra; dùng đúng đường dẫn installer đã in. Rollback phục hồi UI/backend/config/cron/service cũ và lưu config mới vào `backups/rollback-config-*`. Không hoàn tác việc xóa video, không phục hồi Docker image/retention YAML đã thay thủ công hoặc mọi thay đổi MediaMTX Control API. Không phải full host restore. Kiểm tra lại trạng thái camera/mode, mount và cron sau rollback. Snapshot chứa secret và đường dẫn tuyệt đối, không dùng trực tiếp trên host/path khác.

## 8. Sử dụng Web UI

### 8.1. Live View

Chọn camera, layout 1/4/8, SD hoặc HD. SD ghi liên tục nếu bật recording; HD không ghi sẽ chỉ mở source khi có người xem. `Stop` dừng Live View, không dừng ghi hình. HLS có timeout đóng muxer/source nên RTSP HD có thể chưa ngắt ngay. Với nhiều camera hoặc thiết bị yếu, ưu tiên SD và single view. Các nút Trang trước/Trang sau hiển thị nếu có nhiều camera hơn layout. 8 camera HD hoạt động nếu nguồn, mạng và client đủ tài nguyên. Dùng Audio thông minh ở layout 1 để tự dò codec: AAC phát trực tiếp; G711 cần relay; stream không có audio báo rõ. Bấm Play/loa nếu browser chặn autoplay. Một relay/host, tự dừng nếu hết lease. Không thay đổi luồng recording.

### 8.2. Playback

1. Chọn camera và SD/HD đã ghi, ngày giờ GMT+7; chọn độ rộng timeline và Refresh. Click vào vùng có video để chọn thời điểm. Vùng trống biểu thị không có bản ghi; segment đang ghi hoặc chưa sẵn sàng có thể chưa xem được.
2. `Play HLS` phát các segment hoàn thành trong khoảng 5/15/30/60 phút. Native HLS trên Safari được ưu tiên; trình duyệt khác có thể cần MP4 Range/Blob nếu không hỗ trợ HLS. Không hứa phát được H.265 trên mọi thiết bị.
3. `MP4 Range` phát một segment gốc, server hỗ trợ HTTP 206. `Blob (1 phút)` tải clip trước khi phát, tốn RAM trình duyệt hơn nhưng tránh lỗi Range của API gốc. `Tải file gốc` lưu segment đang chọn, không phải toàn bộ khoảng HLS.

HLS VOD copy video, giữ AAC-LC hoặc chuyển mã audio sang AAC-LC nếu cần. File gốc giữ nguyên cả video và audio. Lịch bản ghi hiển thị chấm xanh theo camera/SD/HD; ngày chỉ có file pending chấm vàng. Cache VOD và MP4 tương thích trong `/run/mini-nvr/cache` (runtime, giới hạn mục tiêu 96 MiB), không phải bản ghi lâu dài. File mới nhất/chưa hoàn thành được bảo vệ; timeline và lịch dựa trên inventory, không phải frame-accurate editor. Khi playlist dừng do đổi audio layout/codec, chọn thời gian kế tiếp. MP4 tương thích tải đúng segment đã chọn; MP4 Range/Blob không thay đổi.

### 8.3. Configuration: Add/Edit/Test/Archive

| Thao tác | Hướng dẫn |
|---|---|
| Add Camera | Nhập label, channel tùy chọn, SD RTSP bắt buộc, HD tùy chọn, OFF hoặc SD; xác nhận admin |
| Edit | Đổi tên, kênh, URL; URL trống giữ nguyên giá trị cũ; đổi URL có thể reconnect |
| Test SD / Test HD | Probe stream đã lưu qua MediaMTX local; xem codec video/audio, resolution, FPS danh nghĩa; timeout tối đa khoảng 25s |
| Archive | Ngắt Live/Recording và xóa API path, giữ registry và file cũ; quota vẫn áp dụng |
| Delete Camera | Archive trước, xác nhận DELETE CAMERA. Nếu có video phải xác nhận xóa video; chờ ít nhất 180 giây sau file ghi cuối. Giữ Archive nếu muốn xem lại video. |
| Copy RTSP mẫu | Nhập channel, bấm Copy SD/HD; URL chỉ có USERNAME:PASSWORD@HOST:554, sửa cho đúng nguồn. |
| Restore | Khôi phục camera Archived về OFF; bật mode sau khi kiểm tra |
| Change Admin Password | Cần phiên Admin; mật khẩu mới 10–256 ký tự; không đổi viewer/RTSP password |

Ví dụ URL Hikvision (placeholder, không dùng password thật trong tài liệu):

```text
SD: rtsp://USER:PASSWORD@DVR_HOST:554/Streaming/Channels/102
HD: rtsp://USER:PASSWORD@DVR_HOST:554/Streaming/Channels/101
```

Nếu password có ký tự đặc biệt, URL-encode đúng phần user/password; preset CLI thực hiện tự động. Chỉ sử dụng tài khoản RTSP có quyền xem phù hợp. Với camera một stream, điền vào SD, để HD trống. Có Delete Camera sau khi Archive; chưa hỗ trợ loại bỏ riêng HD đã cấu hình. Archive vẫn tính vào giới hạn 32 camera. Không tái sử dụng ID cho camera vật lý khác nếu cần phân biệt video cũ/mới. Với Archived, dùng HLS/MP4 Range; Blob API không hỗ trợ. Retention MediaMTX có thể không tiếp tục khi API path bị xóa; quota/cleanup vẫn chạy.

### 8.4. Recording

| Mode | SD | HD |
|---|---|---|
| OFF | On demand, không ghi | On demand, không ghi |
| SD | Ghi liên tục | On demand |
| HD | On demand | Ghi liên tục |
| BOTH | Ghi liên tục | Ghi liên tục |

Camera một stream chỉ có OFF/SD. Vào Recording, chọn mode, Apply và nhập mật khẩu Admin. Đổi mode có thể reconnect stream; HD/BOTH tăng băng thông, dung lượng và CPU. Backend lưu `settings.json` và reconcile qua API sau restart; không cần sửa YAML cho camera registry động.

## 9. Storage và retention

### 9.1. Ba lớp giới hạn

| Lớp | Chức năng |
|---|---|
| MediaMTX `recordDeleteAfter` | Xóa theo tuổi bản ghi của path hoạt động (mặc định 30m) |
| Quota Mini NVR | Quota tổng và từng camera (SD+HD), dọn file cũ khi vượt giới hạn |
| Safety guard cron | Mỗi phút kiểm tra hard cap, mount và free space; dọn file đủ điều kiện, có thể dừng MediaMTX nếu không còn an toàn |

`cameraGiB = 0` nghĩa là không áp quota riêng, không phải ngừng ghi. Tổng quota Web không được cao hơn hard cap. Dung lượng đĩa thực tế có thể bao gồm file ngoài phạm vi quản lý. Quota áp dụng theo chu kỳ, không phải hard filesystem reservation. Video được bảo vệ có thể làm usage vượt ngưỡng tạm thời. Không tắt guard để ép ghi.

Dùng `Storage` để xem tổng usage, usage từng camera, SD/HD và forecast. Chọn quota thích hợp rồi Apply với admin password. Giảm quota có thể tự động xóa video cũ vĩnh viễn; backup clip cần giữ trước.

### 9.2. Dự báo dung lượng

- Current history: lịch sử còn lưu hiện tại, có thể có gap.
- Estimated retention: ước tính theo tốc độ ghi mẫu, quota tổng/từng camera và giới hạn tuổi.
- Time until full: thời gian đến ngưỡng nếu chưa có dữ liệu được dọn; với circular retention, có thể không thực sự đầy.

Backend lấy mẫu segment playable trong khoảng 30 phút gần nhất; mỗi stream cần ít nhất hai segment và 60 giây mẫu. Camera mới hoặc chưa đủ mẫu có thể hiện chưa xác định. Bitrate VBR, mất kết nối, mode thay đổi, quota và dung lượng filesystem khiến dự báo thay đổi. Đây không phải cam kết thời gian lưu.

Công thức tham khảo: dung lượng GiB/ngày = tổng bitrate bit/s × 86400 / 8 / 2^30. Retention lý tưởng = quota GiB / GiB/ngày × 24 giờ, giới hạn thêm bởi tuổi bản ghi và quota từng camera. 8 luồng SD 128 Kbps, quota 1 GiB cho khoảng 2,33 giờ nếu không áp tuổi; với retention 30m chỉ giữ khoảng 30 phút (cộng trừ chu kỳ cleanup/segment).

### 9.3. Xóa video trên Web

Vào Storage → Xóa bản ghi. Chọn camera hoặc All, stream SD/HD/All, theo dung lượng hoặc khoảng giờ GMT+7. Nhấn Xem trước, đọc số file, dung lượng, khoảng thời gian; nhập `DELETE`, xác nhận với phiên Admin đang còn hiệu lực; nếu hết phiên, đăng nhập lại. Preview có hạn sử dụng. Chỉ xóa các segment đủ điều kiện, giữ file mới nhất mỗi path và file sửa trong 180s gần đây; file thay đổi sau preview bị bỏ qua. Xóa theo thời gian ở granularity segment, không cắt chính xác từng giây. Không có undo. Các cleanup độc lập cũng có thể xóa file trước khi bạn phát lại.

### 9.4. Thay đổi retention hoặc hard cap

Web UI hiện chỉnh quota trong hard cap, không đổi storage path/hard cap/retention YAML. Retention đặt khi Fresh Install, hoặc quản trị viên chỉnh `recordDeleteAfter` trong `mediamtx.yml` theo quy trình bảo trì (backup YAML, validate, kiểm tra mount, áp dụng cấu hình và xác minh lại API paths). Giảm retention có thể xóa bản ghi cũ. Muốn đổi hard cap phải đồng bộ `.env`, backend config và storage guard config; không sửa một file đơn lẻ. Dùng script độc lập dưới đây để chuyển ổ, không thay mã nguồn đang chạy. Script hỗ trợ project dynamic v2.3 trở lên đang hoạt động; backup trước, khóa cleanup, dừng MediaMTX/backend, copy video cũ, đồng bộ `.env`, JSON, mount marker và systemd. Tự rollback nếu lệnh thất bại; bản copy trên ổ mới và bản cũ được giữ. Không dùng để sửa filesystem, không dùng khi ổ mới chưa mount.

### 9.5. Chuyển recordings sang SD/SSD đã mount

**Cảnh báo:** Format xóa toàn bộ dữ liệu. Xác nhận bằng `lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS` và `findmnt /`; chỉ format đúng ổ dành cho recording đã unmount. Ví dụ HA1 thẻ `/dev/mmcblk1`, eMMC hệ điều hành `/dev/mmcblk2` tuyệt đối không format. Kiểm tra I/O trước khi sử dụng. Sau khi chắc chắn đúng thiết bị và mọi partition đã unmount:

```bash
parted -s /dev/mmcblk1 mklabel gpt
parted -s /dev/mmcblk1 mkpart primary ext4 1MiB 100%
partprobe /dev/mmcblk1
udevadm settle
mkfs.ext4 -m 1 -L NVR_STORAGE /dev/mmcblk1p1
mkdir -p /mnt/sdcard
mount /dev/mmcblk1p1 /mnt/sdcard
blkid /dev/mmcblk1p1
```

Backup `/etc/fstab`, thêm **UUID thực tế** với mount `/mnt/sdcard`, ext4, `defaults,noatime,nofail,x-systemd.device-timeout=10s`, `0 2`. Xác minh không có dòng fstab trùng. `systemctl daemon-reload`, `findmnt --verify --verbose`, unmount/mount lại trước khi tạo recordings. Khi chưa mount, thư mục bên dưới mount point không được có `recordings` để Docker không ghi nhầm eMMC. Không xóa file đang có dưới mount point; kiểm tra và lưu riêng nếu cần. Nếu mất mount sau reboot, sửa mount rồi `docker compose up -d mediamtx` tại project và `systemctl restart mini-nvr`. Không tự động tạo thư mục trên root để vượt lỗi.

```bash
mountpoint -q /mnt/sdcard && mkdir -p /mnt/sdcard/recordings
# Từ source checkout, cài rsync nếu chưa có. Đích phải trống.
sudo bash move-nvr-storage.sh /home/binh/mini-nvr /mnt/sdcard/recordings 20 48h
```

Tham số retention cuối tùy chọn, bỏ nếu muốn giữ nguyên tuổi bản ghi hiện tại. 20 GiB = 21.47 GB, script kiểm tra còn 2 GiB trống ngoài quota trên ổ ghi và 3 GiB trên root. Kiểm tra `docker inspect mediamtx`, `./status.sh`, `/nvr/health`, `findmnt`, file mới trước khi xóa bản sao cũ. Script được kiểm tra cú pháp nhưng chưa thử trên mount/host thật; không tháo ổ trong lúc chuyển. Fresh Install chỉ nhận đường dẫn đã mount do người dùng chuẩn bị, không tự format/mount.


## 10. Cấu hình và bảo mật

```text
/home/binh/mini-nvr/                 # hoặc /opt/mini-nvr
  .env                               # storage, hard cap; có thể có legacy secret
  .fresh-nvr / .storage-mount
  docker-compose.yml / mediamtx.yml
  cleanup.py / status.sh / backup-project.sh / README.md
  config/
    cameras.json                     # RTSP URL + username/password plaintext
    settings.json                    # quota + recording mode
    mini-nvr.json                    # admin hash + backend settings
    storage.json                     # safety guard
    registry-recovery.json           # trạng thái trước thay đổi, nếu có
  backend/                           # server.py, cleanup.py, rollback.sh
  system/                            # copies of systemd/cron/tmpfiles definitions
  backups/                           # rollback snapshots, chứa secret
  webui/
    docker-compose.yml / nginx.conf / .htpasswd
    html/                            # index.html, nvr.css, nvr.js
  recordings/                        # mặc định; có thể nằm ngoài project
```

Ngoài project còn có `/etc/systemd/system/mini-nvr.service`, `/etc/cron.d/camera-backup`, `/etc/tmpfiles.d/mini-nvr.conf`, `/run/mini-nvr/`, `/run/camera-backup.lock`. Docker images/logs do Docker quản lý. Registry cũ v2.1 có thể còn lại sau upgrade. Không tự xóa trước khi hết nhu cầu rollback.

Ba loại mật khẩu: RTSP camera (lưu trong URL, không mã hóa at rest); `viewer` Basic Auth (Apache hash); Mini NVR Admin (PBKDF2-HMAC-SHA256 300.000 vòng, salt riêng). Backup `.nvrbackup` dùng passphrase thứ tư, tối thiểu 12 ký tự. Không dùng lại các mật khẩu. `config/`, `backups/`, project root dự kiến `700`; JSON và `.env` `600`. `.htpasswd` cần đọc được bởi Nginx worker trong mount read-only; thư mục project cha do root/trusted admin quản lý.

```bash
BASE=/home/binh/mini-nvr
ls -ld "$BASE" "$BASE/config" "$BASE/backend" "$BASE/backups"
ls -l "$BASE"/config/*.json "$BASE/.env" "$BASE/webui/.htpasswd"
```

Không `cat cameras.json`, `.env` hoặc Control API config paths vào ticket/chat. Root có thể đọc password RTSP; local loopback API là trusted interface. Backend chạy root nhưng có systemd sandbox/resource limits. Các thư mục cha phải thuộc admin tin cậy: người có quyền ghi parent có thể thay thế đường dẫn project. Host multi-user nên dùng `/opt/mini-nvr` root-owned thay vì home của user không tin cậy.

Web dùng HTTP/Basic Auth, không có TLS mặc định. Chỉ dùng LAN tin cậy, VPN, HTTPS reverse proxy phù hợp hoặc SSH tunnel. Không NAT trực tiếp port 8088 ra Internet. Ví dụ tunnel từ PC:

```bash
ssh -N -L 18088:127.0.0.1:8088 USER@HOST
```

Mở `http://127.0.0.1:18088`. Đổi mật khẩu viewer trên host (không dùng `-c` vì sẽ ghi đè file người dùng):

```bash
# Root, đúng runtime path.
BASE=/home/binh/mini-nvr
htpasswd -m "$BASE/webui/.htpasswd" viewer
chmod 644 "$BASE/webui/.htpasswd"
(cd "$BASE/webui" && docker compose -p camera-webui up -d --force-recreate webui)
```

Admin Session không lưu mật khẩu plaintext; session token opaque chỉ trong cookie HttpOnly, hash token trong RAM backend. Phiên hết hạn khi không thao tác admin 30 phút hoặc tối đa 8 giờ; restart backend, logout và đổi password vô hiệu hóa phiên. Xác nhận thao tác nguy hiểm vẫn cần. Nếu không còn admin password, v2.6 không có GUI reset. Giữ backup, không tự xóa hash hoặc file config trên hệ thống đang ghi; dùng quy trình recovery được kiểm tra hoặc triển khai fresh và import backup. Không có GUI đổi viewer password, factory reset hoặc backup scheduler.

## 11. Backup và Restore sang host khác

### 11.1. Hai lớp backup

| Backup | Nội dung | Không bao gồm |
|---|---|---|
| GitHub source | Installer, code, UI, test, README | Secret, config runtime, video |
| Web `.nvrbackup` | Camera/RTSP credentials, archive state, recording mode, quota; AES-256-GCM | Video, admin/viewer auth, actual storage path, hard cap, retention YAML |
| Full project `.tar.gz.age` | Config, auth hashes, code, service templates, compose, YAML | Video, rollback snapshots |

Video cần lưu riêng nếu quan trọng. Backup nên lưu off-host; mật khẩu giải mã lưu riêng. Export lại sau mỗi lần đổi camera/quota/mode. Backup passphrase mất thì không thể giải mã bằng admin password.

### 11.2. Export trên host cũ

Configuration → phần Backup/Restore → nhập backup password tối thiểu 12 ký tự → Export Configuration → nhập Mini NVR Admin password. Lưu file `mini-nvr-YYYY-MM-DD.nvrbackup`. File là JSON chứa ciphertext, không phải registry JSON plaintext. AES-256-GCM, PBKDF2-HMAC-SHA256 600.000 vòng, salt/nonce riêng; file sai mật khẩu/tamper bị từ chối. Không upload backup chứa credential lên GitHub.

### 11.3. Restore trên host mới

1. Clone tag source đã biết tương thích; cài dependencies và Fresh Install (mục 4). Chọn storage path/hard cap/retention mới và tạo viewer/admin password mới. Hard cap mới phải >= quota tổng đã export.
2. Chọn **N** tại Hikvision preset. Registry và recording directory đích cần trống; không để ID/path trùng video ngoài registry.
3. Truy cập Web mới, Configuration → chọn file `.nvrbackup` (UI giới hạn <500 KB), nhập backup password cũ → Import Configuration → xác nhận hộp thoại RESTORE và nhập admin password **của host mới**.
4. Backend validate và tạo lại path, sync mode. Có thể trả pending khi MediaMTX chưa sync xong. Nếu mode cũ là HD/BOTH, restore có thể bật ghi HD ngay; kiểm tra đủ băng thông/disk trước. Không tự động lấy lại video cũ.
5. Xem `status.sh`, Test SD/HD và Live, Recording; chờ có segment rồi thử Playback, forecast. Export backup mới khi mọi thứ ổn.

Import vào registry đã có dữ liệu là merge, không phải replace: ID đã có phải cùng SD/HD URL; ID mới không được trùng API path hoặc thư mục video ngoài registry. Tổng quota không bị giảm trên registry đã có, quota từng camera cũ được giữ; mode imported có thể thay đổi. Registry trống nhận quota trong backup. Quota vượt hard cap, mode không hợp lệ hoặc storage an toàn không đủ sẽ bị từ chối. Không sửa ciphertext thủ công. Không dùng Import để đổi RTSP URL khác cho ID cũ; dùng Edit có kiểm soát.

Host mới cần kết nối RTSP được (DNS, route, NAT, ACL, username/password). Nếu hai host cùng ghi trong lúc test, DVR phải chịu thêm kết nối và băng thông. Có thể dừng stack cũ sau khi xác nhận migration, hoặc thực hiện trong maintenance window để tránh ghi đôi. Backup `.nvrbackup` không đảm bảo recovery nếu DVR từ xa không còn truy cập được.

### 11.4. Full project backup bằng age

```bash
apt install -y age
BASE=/home/binh/mini-nvr
cd "$BASE"
# Giữ MediaMTX chạy; chỉ dừng backend để config snapshot nhất quán hơn.
(
  set -e
  systemctl stop mini-nvr
  trap 'systemctl start mini-nvr' EXIT
  bash backup-project.sh "/root/mini-nvr-project-$(date +%F-%H%M%S).tar.gz.age"
)
```

Copy file đã mã hóa ra thiết bị khác. Không lưu vào web root/recording folder. Có thể dùng public recipient thay vì passphrase (tạo age key riêng, bảo vệ private key):

```bash
bash backup-project.sh /mounted-backup/mini-nvr-unique.tar.gz.age --recipient age1YOUR_PUBLIC_RECIPIENT
```

Thay đường dẫn/recipient thực. Output phải chưa tồn tại, thư mục đích đã tồn tại; kiểm tra mount và free space. Lệnh chạy khi backend còn hoạt động không tạo transactional snapshot. Không có cron backup tự động trong release này.

Kiểm tra nội dung backup bằng `age -d /path/file.tar.gz.age | tar -tzf -` trong terminal tin cậy. Nếu cần khôi phục thủ công, giải nén vào thư mục cách ly quyền `700`, không ghi đè runtime; review absolute paths, compose và service template trước. Phương án restore sang host khác được ưu tiên là Fresh Install + `.nvrbackup`; không có `restore.sh` một lệnh hay tính năng import full tar trực tiếp.

## 12. Chuyển thư mục cài đặt

Không `mv /home/binh/camera-backup /home/binh/mini-nvr` khi stack đang tồn tại: Docker bind mounts, cron và systemd chứa absolute paths. `--project-dir` chỉ chọn target, không tự relocate.

Quy trình: Export config trên project cũ, backup video quan trọng, kiểm tra mount, lấy source riêng; Fresh Install vào `/home/binh/mini-nvr` hoặc path mới (recording directory trống), chấp nhận `REPLACE` sau khi sẵn sàng gián đoạn ghi hình, chọn preset N, Import config. Kiểm tra project mới và ghi hình, giữ project cũ cùng video nếu cần xem hoặc rollback thủ công. Không trỏ storage mới vào thư mục recording cũ có dữ liệu. Không chạy hai instance trên một host; tên container/port/service/cron cố định.

## 13. Vận hành và troubleshooting

```bash
BASE=/home/binh/mini-nvr
(cd "$BASE" && bash status.sh)
systemctl is-active mini-nvr cron
journalctl -u mini-nvr -n 80 --no-pager
journalctl -t camera-backup --since '15 minutes ago' --no-pager
docker stats mediamtx camera-webui --no-stream
ss -lntp | grep -E ':(8554|8888|9996|9997|8088|8091)\b' || true
```

Log MediaMTX có thể chứa thông tin source. Dùng `status.sh` có che URL credential thông thường; vẫn kiểm tra/redact trước khi chia sẻ bất kỳ log nào.

| Triệu chứng | Kiểm tra / xử lý |
|---|---|
| 502 từ Nginx | Backend port 8091 và log systemd; xác minh MediaMTX/API nếu lỗi Live/Playback |
| 401 | Tài khoản `viewer`, password Basic Auth, trình duyệt cache credential |
| 403 khi thao tác quản trị | Admin password khác viewer; gửi qua UI hợp lệ |
| MediaMTX online nhưng 0/0 | Registry trống hoặc sai state path, mục 6.5 |
| Camera OFF/HD idle | On-demand chưa được xem, có thể bình thường; Test SD/HD |
| Camera SD Recording nhưng not ready | Test DNS/route/remote RTSP port, credentials, channel, stream encryption và codec |
| Live iPhone OK nhưng MP4 lỗi | Dùng HLS VOD hoặc MP4 Range, thử Blob 1 phút; kiểm tra HEVC/audio compatibility |
| Playback không có file | Chọn đúng camera, SD/HD, ngày giờ; chờ segment hoàn tất; kiểm tra quota/retention |
| Forecast chưa có | Chờ đủ mẫu segment; xem Recording mode và bitrate thực |
| Storage guard SAFETY STOP | Kiểm tra mount, df, hard cap, log; không tự bật lại khi chưa an toàn |
| `RTNETLINK answers: Invalid argument` | Lỗi probe cũ v2.2; v2.6 dùng `ss -Hltn "sport = :PORT"`; xem mục 2.3 |

Với Hikvision, kiểm tra RTSP TCP từ host tới port DVR thực tế (ví dụ 15554). Chỉ truy cập hợp pháp camera của mình. Nếu DVR bật Stream Encryption không tương thích MediaMTX, cần kiểm tra cấu hình/giải pháp của thiết bị, cân nhắc tác động bảo mật trước khi thay đổi. H.265 không đồng nghĩa mọi browser có thể phát MP4. Không thay transcoding toàn hệ thống chỉ vì một browser lỗi.

### Khởi động lại thành phần khi cần

```bash
# Backend (không chủ động restart MediaMTX):
systemctl restart mini-nvr
# Web UI:
(cd "$BASE/webui" && docker compose -p camera-webui restart webui)
```

Restart MediaMTX sẽ gián đoạn ghi hình và Live. Chỉ làm khi xác định cần thiết, mount và free disk đã an toàn. Sau khi xử lý safety stop, chạy `(cd "$BASE" && docker compose up -d mediamtx)` rồi kiểm tra backend sync và recording. Nếu muốn dừng ghi một camera, dùng OFF; không kill process riêng. Nếu muốn ngừng cả hệ thống, làm theo mục 14.

## 14. Gỡ cài đặt an toàn

> **Mặc định giữ tất cả video và config.** V2.6 chưa có `uninstall.sh`. Các bước dưới đây là quy trình thủ công dành riêng Mini NVR. Không dùng `docker system prune -a`, `docker volume prune`, xóa toàn bộ `/var/lib/docker`, gỡ Docker/cron/FFmpeg khỏi host dùng chung. Không chạy lệnh xóa trên thư mục chưa xác minh.

### 14.1. Backup và xác định đúng instance

Trước khi dừng: Export `.nvrbackup`, tải video quan trọng, tùy chọn full project backup. Lưu đường dẫn storage và kiểm tra mount.

```bash
# Root, thay đúng project đang chạy.
BASE=/home/binh/mini-nvr
ls -ld "$BASE" "$BASE/config" "$BASE/webui"
test -f "$BASE/.fresh-nvr" && echo 'Dynamic project marker found'
systemctl show mini-nvr -p ExecStart
cat /etc/cron.d/camera-backup
docker inspect mediamtx camera-webui \
  --format '{{.Name}}{{range .Mounts}}{{println}}{{.Source}} -> {{.Destination}}{{end}}'
python3 - "$BASE" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])/'config/storage.json'
d=json.loads(p.read_text())
print('Recording directory:', d['recordings']); print('Expected mount:',d['mount'])
PY
```

Xác nhận các service/cron/container đều thuộc project đang gỡ. Nếu mount chỉ sang project khác, DỪNG. Nếu cài đặt dang dở thiếu một số file, kiểm tra từng thành phần còn tồn tại; không giả định path từ ví dụ đúng. Không gỡ service/container cùng tên nhưng do ứng dụng khác quản lý.

### 14.2. Chỉ dừng tạm thời (có thể chạy lại)

Nếu chỉ bảo trì và chưa muốn gỡ, stop service backend, stop hai container NVR, giữ file registrations/config/recordings. Cần ngăn cron chạy trong thời gian muốn đóng băng video (guard vẫn có thể xóa file dù container dừng); chuyển riêng cron NVR vào thư mục backup, chờ lock. Không dừng cả cron daemon.

```bash
# Sau khi đã xác minh instance ở 14.1.
systemctl stop mini-nvr.service
(cd "$BASE/webui" && docker compose -p camera-webui stop)
(cd "$BASE" && docker compose stop)
```

Nếu muốn giữ nguyên hiện trạng dữ liệu, tiếp tục bước vô hiệu hóa cron ở 14.3. Muốn start lại sau bảo trì: kiểm tra mount/disk, phục hồi đúng cron file đã lưu (nếu đã chuyển), chạy `docker compose up -d` tại `$BASE`, `docker compose -p camera-webui up -d` tại `$BASE/webui`, rồi `systemctl start mini-nvr`. Stop đơn thuần không bảo đảm dừng qua reboot do restart policy và systemd enable.

### 14.3. Gỡ service và container, giữ dữ liệu

Chỉ làm khi đã quyết định ngừng Mini NVR. Chạy trong cùng phiên root với `BASE` đã xác nhận. Đoạn sau lưu cron trước khi bỏ đăng ký và chờ tác vụ cleanup đang chạy thoát. Dừng toàn bộ ghi hình; không xóa video.

```bash
# Root; chỉ thực hiện sau mục 14.1.
BASE=/home/binh/mini-nvr
umask 077
UNINSTALL_BACKUP=$(mktemp -d /root/mini-nvr-uninstall-XXXXXX)
printf '%s\n' "$BASE" > "$UNINSTALL_BACKUP/project-path"

(
  set -e
  systemctl disable --now mini-nvr.service
  # Dừng recording và web trước khi bỏ safety guard.
  (cd "$BASE/webui" && docker compose -p camera-webui down)
  (cd "$BASE" && docker compose down)
  # Dừng nếu container còn tồn tại hoặc Docker không phản hồi.
  remaining=$(docker ps -a --format '{{.Names}}')
  if grep -Exq 'mediamtx|camera-webui' <<< "$remaining"; then
    echo 'NVR containers still exist; stop and investigate.' >&2
    exit 1
  fi
  if [ -f /etc/cron.d/camera-backup ]; then
    mv /etc/cron.d/camera-backup "$UNINSTALL_BACKUP/camera-backup.cron"
  fi
  # Chờ cleanup đang chạy xong; cron cũ có thể đã xóa file trước khi dừng.
  flock /run/camera-backup.lock -c true
)
```

Không thêm `-v` hoặc `--rmi all` vào `docker compose down`. Docker bind-mounted recordings không bị xóa bởi down. Nếu Compose file thiếu nhưng đã xác minh chính xác container NVR, có thể `docker stop mediamtx camera-webui` và `docker rm mediamtx camera-webui` cho các container thực sự tồn tại. Không dùng lệnh remove toàn bộ container. Nếu một service chưa từng cài (partial install), bỏ qua bước tương ứng sau khi xác minh, không coi lỗi nào cũng vô hại.

Chỉ khi block trên thành công, bỏ đăng ký systemd và tmpfiles; giữ bản sao:

```bash
# Vẫn trong phiên root ở trên, sau khi đã dừng stack.
for f in /etc/systemd/system/mini-nvr.service /etc/tmpfiles.d/mini-nvr.conf; do
  if [ -f "$f" ]; then mv "$f" "$UNINSTALL_BACKUP/"; fi
done
systemctl daemon-reload
systemctl reset-failed mini-nvr.service 2>/dev/null || true
printf 'Uninstall registrations saved at %s\n' "$UNINSTALL_BACKUP"
```

Không cần xóa runtime cache/lock bằng tay; systemd thường dọn runtime khi service stop, `/run` là dữ liệu tạm. Không xóa lock khi còn process sử dụng. Không xóa Docker image mặc định vì có thể được ứng dụng khác dùng.

### 14.4. Kiểm tra đã gỡ

```bash
docker ps -a --filter name=mediamtx --filter name=camera-webui
systemctl status mini-nvr --no-pager || true
test ! -e /etc/cron.d/camera-backup && echo 'NVR cron removed'
ss -lntp | grep -E ':(8554|8888|9996|9997|8088|8091)\b' || true
ls -ld "$BASE" "$BASE/config" "$BASE/recordings" 2>/dev/null || true
```

Mong muốn không còn container NVR, unit Mini NVR không còn active/loaded, cron riêng đã bỏ; port có thể do dịch vụ khác sử dụng, cần xác định owner nếu vẫn xuất hiện. Video và config vẫn nằm trên đĩa. UniFi/MongoDB và cron hệ thống không bị gỡ. Legacy state v2.1 ở ngoài project cũng chưa bị xóa, cần kiểm tra và lưu riêng nếu có.

### 14.5. Giữ hoặc xóa dữ liệu sau uninstall

**Khuyến nghị:** Giữ project cũ root-only, giữ video trên storage hoặc sao lưu sang ổ khác; Fresh Install tiếp theo dùng project và recording directory khác, rồi Import. Không chỉ đổi tên project nếu có mount con, external storage, bind mount còn hoạt động hoặc chưa gỡ service.

Nếu đã gỡ hoàn toàn và muốn lưu project dưới tên khác, trước hết dùng `findmnt` và kiểm tra toàn bộ mount point bên dưới; không đổi tên thư mục có mount đang hoạt động. Nếu mount/video nằm ngoài project, rename không di chuyển dữ liệu ngoài. Giữ bản backup mã hóa ở thiết bị khác trước khi xóa.

**Xóa video vĩnh viễn là lựa chọn riêng, không phải bước bắt buộc.** Để tránh xóa nhầm cả ổ dữ liệu dùng chung, tài liệu không cung cấp lệnh `rm -rf` tự động cho project/recording directory. Sau khi xác nhận không còn service ghi, đã sao lưu và xác minh đường dẫn chính xác bằng `findmnt -T <recording-directory>` cùng `du -sh <recording-directory>`, chỉ xóa các thư mục video NVR đã xác định bằng công cụ quản lý file hoặc lệnh xóa thủ công có xác nhận. Không xóa mount root, không format ổ, không xóa đường dẫn chứa dữ liệu ứng dụng khác. Config/backup plaintext chứa credential: giữ quyền root-only hoặc xóa riêng sau khi không còn nhu cầu khôi phục. Xóa file thông thường không bảo đảm secure erase trên SSD/eMMC.

### 14.6. Cài lại sau khi đã gỡ

Dùng source từ GitHub, Fresh Install với project và recording directory trống, sau đó Import `.nvrbackup` (mục 4 và 11). Không dùng `install.sh` trực tiếp vào project đã uninstall nếu container/cron đã bị gỡ; nó là upgrade/resume installer, không tự tạo lại hạ tầng bị thiếu. Nếu muốn dùng lại chính xác path cũ, cần lưu/di chuyển project cũ an toàn sau khi xác nhận không có mount và video cần giữ, hoặc dùng path mới. Không xóa data chỉ để vượt qua điều kiện installer.

## 15. Kiểm thử và giới hạn

Chạy trên source checkout riêng, ưu tiên host/VM lab. Không chạy test tải nặng trên NVR đang hoạt động nếu CPU/disk hạn chế.

```bash
for s in *.sh; do bash -n "$s" || break; done
python3 -m py_compile *.py
# Optional: node đã được cài
node --check web/nvr.js
bash selftest-paths.sh
python3 selftest-dynamic.py
python3 selftest-config.py
python3 selftest-aspect.py
python3 selftest-v25.py
python3 selftest-v26.py
python3 selftest.py
python3 selftest.py --hevc
```

Tests dùng thư mục/video mẫu và mock MediaMTX API; kiểm tra Range 206, HLS VOD qua hai segment, decode H.264/H.265, delete protection, quota persistence, registry, backup/tamper/collision, authentication và path/port probe. Cần FFmpeg build có encoder libx264/libx265 để chạy video tests. Kết quả test không thay thế việc kiểm tra trên HA1 hoặc Safari thật.

Các giới hạn v2.6: một instance/host, port cố định, không event recording, không tự cài Docker, Bulk Add chỉ hỗ trợ Hikvision, không GUI factory reset/backup scheduler, không CLI import `.nvrbackup`, không automated uninstall/one-command restore. Audio relay tối đa một stream Live/host; HLS VOD dùng segment đã hoàn thành, dừng nếu audio layout thay đổi. MP4 tương thích giới hạn một segment, không ghép clip dài. H.265 vẫn phụ thuộc client. Upgrade legacy YAML không tự migrate. Các bài kiểm thử dùng mẫu và API mô phỏng, chưa thử Live relay trên Hikvision thật hoặc iPhone Safari.

### Kết quả kiểm thử v2.6 trong môi trường phát triển

- `selftest-v26.py`: PASS H.265 với audio G711 µ-law, G711 A-law, AAC và không audio; giải mã HLS nhiều segment qua HTTP; MP4 tương thích AAC; file tải gốc giữ nguyên byte; lịch qua nửa đêm/chuyển tháng và SD/HD; phát hiện thay đổi audio; Smart Audio AAC/no audio và tương thích trạng thái API. G711 mẫu dùng container MOV để tạo track PCM.
- `selftest.py` (H.264 và HEVC), `selftest-v25.py`, `selftest-aspect.py`, `selftest-config.py`, `selftest-dynamic.py`, `selftest-paths.sh`: PASS.
- Python/JavaScript/Bash: kiểm tra cú pháp PASS. Kiểm thử Chromium bị chặn điều hướng (`ERR_BLOCKED_BY_ADMINISTRATOR`), chưa nghiệm thu UI hoặc AAC live relay với DVR thật. Không có xác nhận hoạt động trên Safari/HA1 cho phiên bản này.
