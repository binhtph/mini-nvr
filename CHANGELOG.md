# Mini NVR

## 3.4.2

- Tích hợp MediaMTX v1.22.1-nvr.1 trên Standalone, Docker và Home Assistant App.
- Ổn định timestamp ghi fMP4 cho H.264/H.265, AAC và G.711 khi đồng hồ RTSP nhảy hoặc trôi.

## 3.4.1

- Tự đóng tác vụ bảo trì cũ sau reboot khi đã xác minh tiến trình bảo trì kết thúc, dịch vụ và ổ ghi sẵn sàng. Admin có thể dùng Kiểm tra để mở khóa trên cả ba nền tảng.
- Thử lại khi đọc trạng thái thất bại. Chỉ báo Backend offline sau ba lần lỗi liên tiếp, gộp cảnh báo và xóa khi phục hồi.
- Thêm Kiểm tra phiên bản mới / Check new version trong Hệ thống, dùng bộ kiểm tra bản phát hành hiện có với giới hạn truy vấn.
- Sửa bản dịch tiếng Anh ở kết quả kiểm tra stream không có âm thanh.

## 3.4.0

- Standalone tự nâng image MediaMTX do bộ cài quản lý lên 1.22.1. Kiểm tra mount, cấu hình, phiên bản và API. Giữ override WebRTC, khôi phục Compose khi đổi image thất bại. Việc đổi image sẽ ngắt Live và ghi hình trong thời gian ngắn.
- Storage Guard chờ Docker khởi động trước khi kiểm tra bind. Nếu Docker còn chuyển trạng thái, bỏ lượt dọn đó. Vẫn dừng khi sai mount hoặc bind.
- Sau ba lần API không phản hồi liên tiếp, Standalone kiểm tra lại ổ ghi và container trước khi thử phục hồi. Không tự khởi động container đã dừng hay khởi động lại máy chủ.
- Bổ sung kiểm tra gói phụ thuộc, giữ override trong bản sao dự án. Docker và Home Assistant tiếp tục dùng MediaMTX 1.22.1.
- Tổ chức lại tài liệu cài đặt, sử dụng và tra cứu script theo nền tảng.

[Lịch sử đến 3.3.0](https://github.com/binhtph/mini-nvr/blob/v3.3.0/CHANGELOG.md)
