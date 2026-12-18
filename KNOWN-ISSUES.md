# Giới hạn vận hành

- Trạng thái D trong kernel và cổng còn bị giữ sau khi Docker báo exited cần xử lý ở host. Đổi image không giải phóng thread đã kẹt. [Chẩn đoán](docs/SCRIPTS.md#api-offline)
- Khi đổi image MediaMTX, Live và ghi hình có thể gián đoạn. Đóng ứng dụng, kiểm tra dung lượng trống và giữ image cũ để rollback. Không dùng tùy chỉnh tag hoặc override image với nâng cấp tự động.
- Phát WebRTC qua Ingress vẫn cần đường truyền UDP tới host. Dùng HLS nếu mạng không cho phép.
- App-only backup không chứa Media. Bản xuất cấu hình không chứa video. [Phục hồi theo nền tảng](docs/INSTALL.vi.md)
- Kết quả trên Linux, HAOS AMD64 và trình duyệt Chromium không thay thế kiểm tra trên HAOS ARM64 hay Safari. [Biên bản](TEST-RESULTS.md)
