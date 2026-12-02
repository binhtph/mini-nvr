# Candidate 2.9.0-beta.1

Cần bằng chứng lab cho image AMD64/ARM64, khởi động lại dịch vụ, HAOS Ingress thực, Generic Camera, backup/restore, upgrade và rollback. Chưa kích hoạt catalog manifest. `/nvr/status` vẫn có thể scan recording; watchdog dùng `/nvr/live-health`. Kernel journal không khả dụng trong container. MediaMTX dùng RTSP unicast trên bridge; ONVIF multicast discovery nằm trong mốc D. Khi mount không an toàn, kiểm tra lại volume trước khi restart MediaMTX.

# Theo dõi Mini NVR v2.8.3.1

Diagnostics 1.2 xử lý lựa chọn runtime từ checkout. Khi dịch vụ dừng và CLI chạy ngoài runtime, dùng --project-dir. Quyền của systemd sandbox có thể giới hạn kiểm tra bind của MediaMTX từ Web. Đối chiếu bằng CLI trên host. CAM09 HD, CAM10 timestamp, status timeout, nhiệt độ và soak vẫn cần bằng chứng thực tế.

# Vấn đề đang theo dõi — Mini NVR v2.8.3

| Vấn đề | Trạng thái và bằng chứng | Điều kiện để kết luận |
| --- | --- | --- |
| CAM10 EZVIZ, HLS timestamp | Đã thấy phục hồi sau tái kết nối RTSP theo bàn giao. Chat lúc 11:53 ngày 02/12/2026 ghi nhận mẫu 10 phút chưa xuất hiện lại lỗi. v2.8.3 có Reconnect thủ công và đếm lỗi trong mẫu log. Nguyên nhân gốc còn mở. | Khi lỗi tái diễn, ghi chính xác `cam10` hay `cam10hd`, thời điểm, trạng thái RTSP/HLS, timestamp lỗi và recorder. Nếu vận hành đã duyệt reconnect, xác minh HLS, Software Motion, clip mới và Playback sau thao tác. |
| CAM09 HD, `path is closing` khi chuyển Event Recording | Log Quick 12:16 ngày 02/12/2026 ghi 4 lần `cam09hd` đóng path trong mẫu 10 phút. Cơ chế bật ghi HD có thể đổi `sourceOnDemand`. Mẫu hiện có chưa đủ để gắn từng lần đóng với event hoặc xác nhận mất clip. | Tương quan mode, event, cờ `record`/`sourceOnDemand`, thời điểm path đóng và segment thực tế. Kiểm tra Playback qua biên chuyển trạng thái. |
| Diagnostics 1.1 báo FAIL từ checkout | Mặc định dùng thư mục chứa script. Log ở `/root/src/mini-nvr` ghi `FileNotFoundError` khi đọc storage và mismatch khi đối chiếu cron, trong khi health storage OK và cron báo `Safety guard OK`. Source giải thích được cơ chế báo sai hai mục này. | Chạy lại Quick với `--project-dir` trỏ runtime đã xác minh. So sánh bằng chứng cron/mount. Diagnostics 1.2 lập kế hoạch tự nhận diện runtime. |
| `/nvr/status` timeout | Log Quick ghi `TimeoutError`, socket và `/nvr/health` vẫn PASS, phần camera bị SKIP. Status còn thực hiện scan, đọc tài nguyên và gọi MediaMTX. Nguyên nhân timeout chưa xác định. | Đo riêng latency của health/status từ runtime đúng và ghi kích thước dữ liệu, tải, storage, MediaMTX/journal theo thời điểm. |
| Nhiệt độ HA1 | Chat lúc 11:53 ghi khoảng 74°C. Log Quick lúc 12:16 đọc `thermal_zone0` 75.0°C. Hai mẫu đo ở thời điểm khác nhau. | Lưu nhãn sensor CPU/SoC, nhiệt độ idle/peak, tải và dấu hiệu throttling trong soak. Mốc 70/80°C trên UI chỉ là ngưỡng hiển thị. |
| Nghiệm thu 24 giờ | Đang chờ. Uptime của host và container trong mẫu Quick chỉ là quan sát tại thời điểm lấy log. | Ghi đủ khoảng thời gian, kết quả chức năng và sự cố theo [TEST-RESULTS.md](TEST-RESULTS.md). |

Log Quick cũng báo failed systemd units ngoài Mini NVR. Phân loại riêng theo phạm vi host khi đánh giá dịch vụ NVR.
