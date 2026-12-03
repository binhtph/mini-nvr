# Vấn đề đang theo dõi — Mini NVR

## Phạm vi v2.9.2

- Camera Wizard cần dịch vụ ONVIF Media và hai profile RTSP để xác nhận SD/HD. Khi multicast không đi qua mạng container, nhập địa chỉ ONVIF IPv4 riêng của camera và kiểm tra lại các profile. [Camera Wizard](docs/OPERATIONS.md)
- Smart Live phụ thuộc codec mà trình duyệt giải mã được và đường mạng từ trình duyệt tới ICE candidate của MediaMTX. Khi VPN hoặc HA Ingress chỉ chuyển HTTP, Auto có thể chuyển sang HLS. Safari trên thiết bị Apple thật chưa được nghiệm thu cho candidate. [Smart Live](docs/SMART-LIVE.md)
- Retention phân loại EVENT HD theo lịch sử sự kiện đang giữ. Khi đổi ổ, quản trị viên cần kiểm tra mount, chạy dry-run và xác nhận volume mới trước khi áp dụng retention. [Hướng dẫn vận hành](docs/OPERATIONS.md)

Nghiệm thu v2.9.0 đã xác nhận cài, Ingress, nâng cấp, rollback và restore qua Supervisor trên HAOS sạch AMD64. Nghiệm thu Supervisor trên HAOS ARM64 ghi **NOT RUN**, cùng kết quả Docker Desktop bind thư mục Windows ghi **FAIL**. Catalog ở mức `experimental`. Các quan sát production bên dưới thuộc HA1 chạy beta.3. [TEST-RESULTS.md](TEST-RESULTS.md)

## HA1 production

| Hạng mục | Trạng thái và bằng chứng | Điều kiện để kết luận |
| --- | --- | --- |
| CAM10 EZVIZ, HLS timestamp | Trước beta.3, HLS đã phục hồi sau tái kết nối RTSP và lỗi chưa tái hiện trong một mẫu 10 phút ngày 02/12/2026. Sau nâng cấp, CAM10 ở `EVENT_SD` với `EVT RDY`. Nguyên nhân gốc còn mở. | Khi lỗi tái diễn, ghi `cam10` hoặc `cam10hd`, thời điểm, trạng thái RTSP/HLS, lỗi timestamp và trạng thái recorder. Nếu quản trị viên duyệt reconnect, đối chiếu HLS, Software Motion, clip mới và playback sau thao tác. |
| CAM09 HD, `path is closing` khi chuyển Event Recording | Quick ngày 02/12/2026 ghi 4 lần `cam09hd` đóng path trong mẫu 10 phút. Mẫu chưa đủ để gắn từng lần đóng với event hoặc xác nhận mất clip. Sau nâng cấp, CAM09 ở `SD_EVENT_HD`, `REC SD` và `EVT RDY`. Bài EVENT HD tự nhiên của CAM09 trên beta.3 là **NOT RUN** theo quyết định của chủ dự án. | Khi có đợt kiểm thử được duyệt, đối chiếu mode, pha event, cờ `record` và `sourceOnDemand`, thời điểm path đóng và các đoạn SD/HD. Kiểm tra playback qua biên chuyển trạng thái. |
| `/nvr/status` timeout | Quick trước beta.3 từng ghi `TimeoutError`. Socket và `/nvr/health` đạt trong cùng lượt kiểm tra. Lượt đọc status qua SSH sau nâng cấp chưa thu được kết quả. Web UI hiển thị trạng thái camera. Endpoint có thể scan kho video và gọi MediaMTX. Nguyên nhân timeout cũ còn mở. | Nếu lặp lại, đo riêng latency health/status và ghi tải máy, kích thước dữ liệu, trạng thái storage và MediaMTX cùng thời điểm. Trong container, watchdog dùng `/nvr/live-health`. |
| Nhiệt độ HA1 | Hai mẫu trước nâng cấp khoảng 74–75°C. Web UI hiển thị 71°C khi kiểm tra sau nâng cấp. Các phép đo tại từng thời điểm chưa đủ để đánh giá xu hướng. | Khi có đợt theo dõi được duyệt, ghi sensor CPU/SoC, tải, mức idle/peak và dấu hiệu throttling. Mốc 70/80°C là ngưỡng hiển thị trên UI. |
| Theo dõi 24 giờ sau nâng cấp | **NOT RUN** cho beta.3 theo quyết định của chủ dự án. Báo cáo production ghi kết quả tại thời điểm kiểm tra sau nâng cấp. | Nếu có đợt theo dõi mới, ghi thời gian bắt đầu/kết thúc, phiên bản, health, ghi hình và sự cố trong kỳ. [TEST-RESULTS.md](TEST-RESULTS.md) |

Diagnostics 1.2 đã bổ sung nhận diện runtime khi chạy từ checkout, xử lý cảnh báo sai về storage và cron từng gặp ở 1.1. Dùng `--project-dir` đã xác minh nếu CLI chưa nhận diện được runtime. Quyền của systemd sandbox có thể giới hạn kiểm tra bind từ Web, khi đó cần đối chiếu với CLI trên host. Phân loại các systemd unit lỗi ngoài Mini NVR theo phạm vi host. [Báo cáo Diagnostics](TEST-RESULTS.md)

## HAOS và Home Assistant Supervised

- **HAOS VM beta.3.** Ingress, live, ghi hình, playback và kiểm kê backup chỉ chọn App đã đạt. Restore trên VM sạch và pull khi máy đích chưa có image là **NOT RUN** theo phạm vi beta.3. Cài mới độc lập, nâng cấp, rollback, backup có chọn Media, kiểm tra kho thiếu hoặc gắn lại và media chỉ đọc trên HAOS còn **NOT RUN**. Bài media chỉ đọc trên Docker có kết quả riêng. [TEST-RESULTS.md](TEST-RESULTS.md)
- **ha2 Supervised.** Restore đã qua kiểm tra cấu hình và ghi hình, dùng image có sẵn. Lần cài App catalog từng gặp `/nvr/ready` HTTP 503 khi root còn 2,89 GiB. MediaMTX đã chạy lại khi root còn 3,21 GiB và Storage Guard báo OK. Khi ghi hình bị chặn, kiểm tra dung lượng, mount và bind trước khi cân nhắc restart. [TEST-RESULTS.md](TEST-RESULTS.md)
- Generic Camera và restart dịch vụ trên HAOS vẫn thiếu bằng chứng nghiệm thu beta.3. Kernel journal của host không khả dụng từ container theo cấu hình hiện tại. MediaMTX dùng RTSP unicast trên bridge. ONVIF multicast discovery nằm trong mốc D. [ROADMAP.md](ROADMAP.md)
