# Roadmap Mini NVR

## Milestones đa nền tảng

| Mốc | Phạm vi và điều kiện |
|---|---|
| A — đã phát hành v2.9.0 | Standalone, Docker và Home Assistant App đã qua CI của tag. Kiểm thử Docker recreate chạy trên AMD64 và ARM64. App có trên catalog ở mức `experimental`. Phạm vi nghiệm thu thực tế và các bài còn mở được ghi bên dưới. |
| B | MQTT Discovery opt-in, LWT/TLS, retained cleanup, installation ID, entity chỉ đọc, CPU/cgroup/inode và status latency. Giữ MQTT event provider độc lập. |
| C | WebRTC/WHEP experimental, first-frame và audio capability, fallback HLS một lần. Test H265/G711/AAC, Windows, Safari, VPN và Ingress. |
| D | ONVIF discovery do Admin kích hoạt, giới hạn phạm vi/tải, wizard, event snapshot và gallery có quota/retention. |
| E | Notification có cooldown/dedup, external storage và remote backup có xác minh integrity. |

B–E được tích hợp trong **v2.9.2** trên baseline snapshot Standalone v2.9.1. Kết quả từng nhóm, phạm vi trình duyệt và kiến trúc được ghi theo môi trường. [Nghiệm thu v2.9.2](TEST-RESULTS.md#nghiệm-thu-v292)

- B cần MQTT broker và HA thật, TLS, LWT, HA restart, retained cleanup và hai installation ID độc lập. Generic Camera phải hiển thị ảnh và live.
- C cần frame tiến thật qua WHEP, fallback HLS đúng một lần, SD/HD và Smart Audio, thử direct/Ingress và mất UDP.
- D cần wizard xác nhận mapping trên fixture, gallery và ảnh đúng sự kiện, EVENT HD phát được trong lúc SD tiếp tục ghi.
- E cần notification queue, retry sau restart, dry-run retention, bảo vệ mount và khôi phục clip đúng checksum qua cả NAS và S3.

Điều kiện phát hành gồm migration/rollback ba profile, restore Supervisor sạch với đúng digest, kiểm tra pull ẩn danh hai kiến trúc và ghi kết quả theo môi trường.

## Các mốc phát hành đa nền tảng

| Phiên bản | Trạng thái |
|---|---|
| `v2.8.3.1` | Baseline đã gắn tag, gồm Diagnostics 1.2 trên CLI và Web UI. |
| `v2.9.0-beta.1` | Candidate local của Milestone A. Kết quả build, regression và lab được lưu trong [TEST-RESULTS.md](TEST-RESULTS.md). |
| `v2.9.0-beta.2` | Phiên bản fixture trong lab dùng để diễn tập nâng cấp và rollback của beta.1. |
| `v2.9.0-beta.3` | Prerelease đã phát hành ngày 03/12/2026 theo giờ Việt Nam. GHCR có image AMD64 và ARM64 cho Docker và Home Assistant. Catalog ở mức `experimental`. HA1 đã nâng cấp Standalone. [Release beta.3](https://github.com/binhtph/mini-nvr/releases/tag/v2.9.0-beta.3) |
| `v2.9.0-rc.1` | Prerelease. Regression Standalone và Docker, hai target image AMD64/ARM64 và lab rollback Docker đạt. Lượt bổ sung đạt cài App, Ingress, nâng cấp, rollback và restore qua Supervisor trên HAOS AMD64 sạch. [Nghiệm thu Supervisor](TEST-RESULTS.md#nghiệm-thu-supervisor-bổ-sung-cho-v290-rc1) |
| `v2.9.0` | Stable. ZIP và image AMD64/ARM64 đã xác minh. Nghiệm thu HAOS AMD64 gồm cài App, Ingress, nâng cấp, rollback và restore sạch. Catalog ở mức `experimental`. [Bản phát hành](https://github.com/binhtph/mini-nvr/releases/tag/v2.9.0) · [Kết quả](TEST-RESULTS.md#nghiệm-thu-v290) |
| `v2.9.1` | Bản snapshot Standalone. Nghiệm thu nâng cấp từ v2.9.0 và rollback trên lab, cùng build image cho AMD64/ARM64. [Bản phát hành](https://github.com/binhtph/mini-nvr/releases/tag/v2.9.1) · [Kết quả](TEST-RESULTS.md#nghiệm-thu-v291) |

## Nghiệm thu beta.3 và các bài còn mở

- **HAOS VM — PASS.** Ingress, live SD/HD, ghi hình và playback trên hai camera thật. Backup Supervisor chỉ chọn Mini NVR chứa cấu hình khôi phục và không có video.
- **ha2 Supervised ARM64 — PASS.** Restore cấu hình hai camera, mapping và Event Provider. H8C duy trì REC SD trong lúc ghi EVENT HD và phát được clip mới. Tag và digest khớp GHCR. Supervisor dùng image có sẵn khi restore.
- **HA1 production — PASS kiểm tra sau nâng cấp.** Phiên bản beta.3, mount kho video, Storage Guard, trạng thái ghi và Event Provider đã được xác minh. Snapshot rollback chứa `2.8.3.1`. Theo dõi 24 giờ và EVENT HD tự nhiên của CAM09 được bỏ qua theo quyết định của chủ dự án, ghi `NOT RUN`.
- **HAOS — NOT RUN.** Restore trên VM sạch và pull khi máy đích chưa có image được bỏ qua cho beta.3. Cài mới độc lập, nâng cấp và rollback HAOS, backup toàn hệ thống có chọn Media, kiểm tra timeline khi thiếu kho cũ và sau khi gắn lại, cùng phép thử media chỉ đọc trên HAOS vẫn chưa chạy.

Chi tiết theo từng môi trường và các vấn đề đang theo dõi nằm trong [TEST-RESULTS.md](TEST-RESULTS.md) và [KNOWN-ISSUES.md](KNOWN-ISSUES.md).

## Diagnostics 1.2 — thiết kế ban đầu

`v2.8.3.1` đã phát hành với Diagnostics 1.2 trên CLI và Web UI. Phần dưới lưu thiết kế và tiêu chí kiểm thử ban đầu. Kết quả thực tế nằm trong báo cáo của từng phiên bản. [TEST-RESULTS.md](TEST-RESULTS.md)

### P0 — Xác định đúng runtime

1. Tôn trọng `--project-dir` khi người dùng cung cấp. Xác thực thư mục tuyệt đối canonical, marker `.fresh-nvr`, `VERSION` và `config/storage.json`. Nếu override sai, báo lỗi đầu vào rõ ràng.
2. Khi chạy bản đã cài, thử thư mục thực của script. Từ checkout, lấy ứng viên từ cấu hình hiệu lực của `mini-nvr.service`, ưu tiên đường dẫn `--config` đang chạy hoặc được systemd cấu hình. Xác minh marker và quan hệ đường dẫn trước khi dùng. Có thể dùng cron làm tín hiệu đối chiếu, tránh chọn ngầm nếu ứng viên bất nhất hoặc có nhiều runtime.
3. In nguồn phát hiện, phiên bản diagnostics, `VERSION` runtime và trạng thái xác minh. Khi thiếu bằng chứng, hướng dẫn `--project-dir` và đánh dấu `SKIP` cho kiểm tra phụ thuộc runtime. Giữ kết quả của kiểm tra host/API độc lập. Duy trì mã thoát tổng hợp 0 khi PASS, 1 khi WARN và 2 khi FAIL.
4. Kiểm thử explicit override, gọi từ runtime/checkout/directories khác, path không tồn tại, systemd thiếu quyền, unit tùy chỉnh, đường dẫn mâu thuẫn và runtime thiếu config. Các fixture dùng cây tạm và lệnh giả lập.

### P0 — Phân loại stream theo bằng chứng

| Điều kiện | Kết quả dự kiến |
| --- | --- |
| Path có xác nhận ready/online | `ONLINE`. Ghi riêng tình trạng recording và file gần nhất. |
| API trả `IDLE`, `onDemand=true`, `record=false` | `ONDEMAND` khi Quick. Deep ghi thêm kết quả probe và thời lượng. |
| Path được yêu cầu chạy, API hợp lệ, `onDemand=false`, thiếu ready | `OFFLINE`. Ghi rõ policy đang yêu cầu stream và dữ liệu xác nhận. |
| Status API timeout, lỗi hoặc thiếu dữ liệu cần thiết | `UNKNOWN` cho stream và lỗi API riêng. Giữ kết quả health nếu nhận được. |
| HD không cấu hình hoặc path đã archive | `UNAVAILABLE` hoặc `ARCHIVED`. Bỏ qua probe theo điều kiện hiện hành, báo riêng nếu mode yêu cầu luồng chưa có. |

Quick giữ tính thụ động với stream. Deep giữ probe tuần tự có timeout, chụp trạng thái trước probe và ghi nếu probe có thể đánh thức OnDemand. Hồi quy gồm giữ SD của Software Motion, Event HD đang chuyển trạng thái, ghi mới chưa đủ bằng chứng, và trạng thái HLS riêng.

### P1 — Báo cáo timestamp theo path

- Từ mẫu log MediaMTX có giới hạn, đếm `path closing`, HLS timestamp, recorder late sample và timestamp khác. Nhận dạng path chính xác `camNN`/`camNNhd` từ nhãn phù hợp, giữ dòng thiếu path trong nhóm chung. Định nghĩa thứ tự phân loại để mỗi dòng thuộc một nhóm timestamp.
- In cửa sổ, giới hạn dòng, số dòng thực thu, trạng thái nguồn log và thời điểm đầu/cuối khi phân tích được. Phân biệt mẫu có 0 lỗi với log thiếu quyền/không đọc được. Giữ trích đoạn có giới hạn, redaction và file báo cáo quyền 0600.
- Dùng nhãn và ngưỡng hiện hành của System Logs làm tham chiếu khi phù hợp. Fixture gồm HLS DTS/PTS, late sample, dòng nhiễu, path gần nhau và log lỗi quyền/timeout. CLI chỉ thu thập và báo cáo, mọi thao tác khắc phục do quản trị viên quyết định.

### Điều kiện nghiệm thu Diagnostics 1.2

- Chạy đủ ma trận CLI bằng fixture Linux, full regression và kiểm tra version nhất quán. Staging xác nhận Quick từ checkout và runtime cùng nhận diện một bản cài, lỗi thật vẫn hiện, mẫu timestamp có phạm vi rõ ràng và `ONDEMAND` không bị gộp với `OFFLINE`.
- Duyệt diff, xác minh ZIP/checksum, diễn tập install/rollback trước khi phát hành. Chủ dự án quyết định phạm vi nghiệm thu HA1. Ghi kết quả production theo phiên bản thực tế. [TEST-RESULTS.md](TEST-RESULTS.md)
- Nếu timeout `/nvr/status` lặp lại hoặc CAM09 HD mất clip, mở phân tích riêng với timestamp, thời gian phản hồi, mode/provider/path và video thực tế trước khi đề xuất sửa engine.
