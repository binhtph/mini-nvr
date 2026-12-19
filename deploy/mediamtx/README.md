# Kiểm thử timestamp MediaMTX cho Mini NVR

Bản thử `v1.22.1-nvr.1` áp dụng cho recorder fMP4 khi kéo RTSP từ camera dùng timestamp tương đối. Bản vá dựa trên [MediaMTX v1.22.1](https://github.com/bluenviron/mediamtx/tree/1ac538a05a29c3050c46f159c56f1dbf57bfbb25). Dockerfile ở gốc repo build stage `stream` cho Standalone rồi chép chính binary đó vào hai target `docker` và `homeassistant`. CI nạp image thử trên runner, không cần push lên registry. Image Standalone `ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.1` chỉ được công bố từ workflow phát hành sau khi duyệt.

## Cách xử lý

Trong [recorder gốc](https://github.com/bluenviron/mediamtx/blob/1ac538a05a29c3050c46f159c56f1dbf57bfbb25/internal/recorder/format_fmp4_track.go), khi hai đồng hồ RTP tách xa nhau, mốc đầu segment có thể vượt DTS của một track. fMP4 không cho phép base time âm nên recorder loại mẫu của track đó. MP4 vẫn có thể khai báo codec trong header dù không còn gói tương ứng. Đây là cơ chế tái hiện trong lab. Muốn quy kết cho một camera cụ thể cần capture cùng thời điểm lỗi tại nguồn và recorder.

- `recorder.patch` ghi nhận thời gian đến bằng đồng hồ đơn điệu tại RTSP input. Mỗi lần ghi có chung mốc A/V. Mẫu đang chờ của track khác được tính khi chọn mốc đầu file.
- `camera_clock.go` xử lý từng track trước khi trích DTS của H.264/H.265 và tách các AU của AAC. Khi RTP nhảy xa so với thời gian thực, recorder nối tiếp bằng khoảng cách mẫu phù hợp và tạo lại mốc tuyệt đối tương ứng. Với độ trôi nhỏ kéo dài, recorder điều chỉnh dần. Giữ thứ tự trình chiếu B-frame và khoảng nghỉ thực khi cả RTP và thời gian đến cùng tiến.
- Không ghi đè PTS, NTP hay payload trên unit dùng chung của Live. Bỏ qua RTSP publisher, đường dùng thời gian tuyệt đối và Always Available. G.711 vẫn được MediaMTX đưa vào fMP4 dưới dạng PCM như trước. Không thêm transcode, không ghép audio khác nguồn, không thay đổi mode ghi, dữ liệu lịch sử hay retention.

## Tạo và chạy trong Linux lab

Dùng một máy cô lập có Bash, Git, Docker, Python 3.12, các thư viện Python của Mini NVR, FFmpeg và ffprobe. Cần encoder libx264, libx265, AAC, pcm_alaw và pcm_mulaw. Chạy từ thư mục gốc repo. Đặt thư mục tạm trên filesystem Linux đủ chỗ và cho phép thực thi. Bước build tải mã upstream, module Go và tài nguyên do upstream chỉ định.

```bash
set -euo pipefail
lab=$(mktemp -d /var/tmp/nvr-clock.XXXXXXXX)
bash deploy/mediamtx/build.sh "$lab/candidate"
base=bluenviron/mediamtx:1.22.1@sha256:6f34ff2cb70de9822abf090b51e9a99cebf90f763b764e2364931df9cc27219a
docker pull "$base"
cid=$(docker create "$base")
docker cp "$cid:/mediamtx" "$lab/original"
docker rm "$cid"
stock="$lab/original"
fixed="$lab/candidate/mediamtx"
suite=deploy/mediamtx/test-timestamps.py
python3 -u "$suite" --origin "$stock" --binary "$stock" --baseline
python3 -u "$suite" --origin "$stock" --binary "$fixed"
python3 -u "$suite" --origin "$stock" --binary "$fixed" --segment-seconds 60
NVR_LAB_MEDIAMTX="$fixed" python3 -u selftest-hd-audio-lab.py
```

`--baseline` thành công khi gây lại lỗi trên cả video và audio. Hai lượt còn lại kiểm tra OFF, SD, HD, BOTH, EVENT_SD, EVENT_HD, SD_EVENT_HD bằng API MediaMTX và logic mode của Mini NVR. Feed MANUAL mô phỏng tín hiệu bắt đầu và kết thúc sự kiện với POST 15 giây. Proxy loopback thay timestamp RTP và báo cáo RTCP của từng track ở giây 8, 17, 26, 36 theo hai chiều. Kiểm tra các file hoàn tất trước khi dừng, bỏ file biên cuối, kiểm tra DTS từng gói trong file, giải mã hình và đo âm mẫu. Thư mục LAB chứa media và log tổng hợp, không đưa vào Git.

Muốn kiểm tra trình duyệt, thêm `--playback-window` vào lệnh HA App. Trong 120 giây sau khi hiện `PLAYBACK_WINDOW`, chạy lệnh dưới đây trên máy có Playwright, Chrome và Edge. Thay đường dẫn bằng thư mục lab do lệnh in ra, có thể dùng đường dẫn chia sẻ WSL trên Windows. Chỉ dùng với fixture đang chạy trên loopback. Script đo phổ âm thanh trước bộ giảm âm nên không cần phát ra loa.

```bash
node deploy/mediamtx/test-playback.cjs /var/tmp/mini-nvr-hd-audio-example
```

## Kiểm tra tích hợp trên máy lab

Dùng Docker BuildKit. Lệnh đầu tạo image cho bài thử Standalone từ chính stage dùng cho hai target ứng dụng. Chỉ dùng tag này trong lab cô lập. Không cần đăng nhập GHCR để build. Thử trên máy trống, không chạy bộ cài Standalone trên máy đang ghi hình.

```bash
image=ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.1
docker build --target stream -t "$image" .
docker run --rm --network none "$image" --version
for target in docker homeassistant; do
  docker build --target "$target" --build-arg VERSION="$(cat VERSION)" -t "mini-nvr:$target" .
  docker run --rm --network none --entrypoint mediamtx "mini-nvr:$target" --version
done
NVR_LAB_HA_IMAGE=mini-nvr:homeassistant python3 -u selftest-hd-audio-lab.py
```

Cả ba lệnh kiểm tra phải trả về `v1.22.1-nvr.1`. Bài thử App dùng container cô lập với RTSP tổng hợp. Kiểm thử Supervisor thật vẫn cần chạy trên HAOS riêng. Chỉ dùng binary khác kiến trúc khi có môi trường tương ứng. Với `build.sh`, tham số thứ hai nhận `amd64` hoặc `arm64`, Go test chạy trên máy build.
