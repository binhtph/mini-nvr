# Milestones đa nền tảng

| Mốc | Phạm vi và điều kiện |
|---|---|
| A — đang thực hiện | Tương thích Standalone, Docker, App, Storage Guard, Ingress và CI/CD. Candidate đã có build local và kiểm thử Ingress mô phỏng. Docker recreate và vòng đời Standalone đã PASS trong lab AMD64. Còn chờ nghiệm thu HAOS trước khi kích hoạt catalog. |
| B | MQTT Discovery opt-in, LWT/TLS, retained cleanup, installation ID, entity chỉ đọc, CPU/cgroup/inode và status latency. Giữ MQTT event provider độc lập. |
| C | WebRTC/WHEP experimental, first-frame và audio capability, fallback HLS một lần. Test H265/G711/AAC, Windows, Safari, VPN và Ingress. |
| D | ONVIF discovery do Admin kích hoạt, giới hạn phạm vi/tải, wizard, event snapshot và gallery có quota/retention. |
| E | Notification có cooldown/dedup, external storage và remote backup có xác minh integrity. |

Mỗi mốc sau A dùng nhánh riêng sau khi baseline mới đạt regression.

## Các mốc phát hành đa nền tảng

| Phiên bản | Trạng thái |
|---|---|
| `v2.8.3.1` | Baseline đã gắn tag, gồm Diagnostics 1.2 trên CLI và Web UI. |
| `v2.9.0-beta.1` | Candidate local của Milestone A. Theo dõi build, regression và phạm vi lab trong [TEST-RESULTS.md](TEST-RESULTS.md). |
| `v2.9.0-beta.2` | Mốc dự kiến cho các sửa lỗi xác nhận trong đợt nghiệm thu HAOS. |
| `v2.9.0-rc.1` | Mốc dự kiến khi regression của cả ba cách triển khai và upgrade/rollback đạt yêu cầu. |
| `v2.9.0` | Mốc stable dự kiến sau nghiệm thu release candidate và phê duyệt phát hành. |

# Trạng thái v2.8.3.1

Diagnostics 1.2 đã được đưa vào CLI và Web UI. Hạng mục tiếp theo là nghiệm thu HA1, so sánh Quick tại checkout/runtime và System → Diagnostics, sau đó theo dõi CAM09 HD, CAM10 và soak. Kế hoạch ban đầu được lưu bên dưới.

# Roadmap Mini NVR

Baseline là v2.8.3. **v2.8.3.1 / Diagnostics 1.2** đang ở giai đoạn lập kế hoạch. Phạm vi đề xuất gồm `status.sh`, fixture kiểm thử CLI, version và tài liệu phát hành. Hành vi của backend, UI, recording, event, playback và storage tiếp tục theo v2.8.3.

## P0 — Xác định đúng runtime

1. Tôn trọng `--project-dir` khi người dùng cung cấp. Xác thực thư mục tuyệt đối canonical, marker `.fresh-nvr`, `VERSION` và `config/storage.json`. Nếu override sai, báo lỗi đầu vào rõ ràng.
2. Khi chạy bản đã cài, thử thư mục thực của script. Từ checkout, lấy ứng viên từ cấu hình hiệu lực của `mini-nvr.service`, ưu tiên đường dẫn `--config` đang chạy hoặc được systemd cấu hình. Xác minh marker và quan hệ đường dẫn trước khi dùng. Có thể dùng cron làm tín hiệu đối chiếu, tránh chọn ngầm nếu ứng viên bất nhất hoặc có nhiều runtime.
3. In nguồn phát hiện, phiên bản diagnostics, `VERSION` runtime và trạng thái xác minh. Khi thiếu bằng chứng, hướng dẫn `--project-dir` và đánh dấu `SKIP` cho kiểm tra phụ thuộc runtime. Giữ kết quả của kiểm tra host/API độc lập. Duy trì mã thoát tổng hợp 0 khi PASS, 1 khi WARN và 2 khi FAIL.
4. Kiểm thử explicit override, gọi từ runtime/checkout/directories khác, path không tồn tại, systemd thiếu quyền, unit tùy chỉnh, đường dẫn mâu thuẫn và runtime thiếu config. Các fixture dùng cây tạm và lệnh giả lập.

## P0 — Phân loại stream theo bằng chứng

| Điều kiện | Kết quả dự kiến |
| --- | --- |
| Path có xác nhận ready/online | `ONLINE`. Ghi riêng tình trạng recording và file gần nhất. |
| API trả `IDLE`, `onDemand=true`, `record=false` | `ONDEMAND` khi Quick. Deep ghi thêm kết quả probe và thời lượng. |
| Path được yêu cầu chạy, API hợp lệ, `onDemand=false`, thiếu ready | `OFFLINE`. Ghi rõ policy đang yêu cầu stream và dữ liệu xác nhận. |
| Status API timeout, lỗi hoặc thiếu dữ liệu cần thiết | `UNKNOWN` cho stream và lỗi API riêng. Giữ kết quả health nếu nhận được. |
| HD không cấu hình hoặc path đã archive | `UNAVAILABLE` hoặc `ARCHIVED`. Bỏ qua probe theo điều kiện hiện hành, báo riêng nếu mode yêu cầu luồng chưa có. |

Quick giữ tính thụ động với stream. Deep giữ probe tuần tự có timeout, chụp trạng thái trước probe và ghi nếu probe có thể đánh thức OnDemand. Hồi quy gồm giữ SD của Software Motion, Event HD đang chuyển trạng thái, ghi mới chưa đủ bằng chứng, và trạng thái HLS riêng.

## P1 — Báo cáo timestamp theo path

- Từ mẫu log MediaMTX có giới hạn, đếm `path closing`, HLS timestamp, recorder late sample và timestamp khác. Nhận dạng path chính xác `camNN`/`camNNhd` từ nhãn phù hợp, giữ dòng thiếu path trong nhóm chung. Định nghĩa thứ tự phân loại để mỗi dòng thuộc một nhóm timestamp.
- In cửa sổ, giới hạn dòng, số dòng thực thu, trạng thái nguồn log và thời điểm đầu/cuối khi phân tích được. Phân biệt mẫu có 0 lỗi với log thiếu quyền/không đọc được. Giữ trích đoạn có giới hạn, redaction và file báo cáo quyền 0600.
- Dùng nhãn và ngưỡng hiện hành của System Logs làm tham chiếu khi phù hợp. Fixture gồm HLS DTS/PTS, late sample, dòng nhiễu, path gần nhau và log lỗi quyền/timeout. CLI chỉ thu thập và báo cáo, mọi thao tác khắc phục do quản trị viên quyết định.

## Điều kiện nghiệm thu

- Chạy đủ ma trận CLI bằng fixture Linux, full regression và kiểm tra version nhất quán. Staging xác nhận Quick từ checkout và runtime cùng nhận diện một bản cài, lỗi thật vẫn hiện, mẫu timestamp có phạm vi rõ ràng và `ONDEMAND` không bị gộp với `OFFLINE`.
- Duyệt diff, xác minh ZIP/checksum, diễn tập install/rollback trước khi phát hành. Chủ dự án quyết định lần nghiệm thu HA1. Dùng [TEST-RESULTS.md](TEST-RESULTS.md) để theo dõi mốc 24 giờ của v2.8.3 và riêng từng candidate.
- Nếu timeout `/nvr/status` lặp lại hoặc CAM09 HD mất clip, mở phân tích riêng với timestamp, thời gian phản hồi, mode/provider/path và video thực tế trước khi đề xuất sửa engine.
