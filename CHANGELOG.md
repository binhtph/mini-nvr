# Mini NVR

## 3.4.0

- Standalone tự nâng image MediaMTX do bộ cài quản lý lên 1.22.1. Kiểm tra mount, cấu hình, phiên bản và API. Giữ override WebRTC, khôi phục Compose khi đổi image thất bại. Việc đổi image sẽ ngắt Live và ghi hình trong thời gian ngắn.
- Storage Guard chờ Docker khởi động trước khi kiểm tra bind. Nếu Docker còn chuyển trạng thái, bỏ lượt dọn đó. Vẫn dừng khi sai mount hoặc bind.
- Sau ba lần API không phản hồi liên tiếp, Standalone kiểm tra lại ổ ghi và container trước khi thử phục hồi. Không tự khởi động container đã dừng hay khởi động lại máy chủ.
- Bổ sung kiểm tra gói phụ thuộc, giữ override trong bản sao dự án. Docker và Home Assistant tiếp tục dùng MediaMTX 1.22.1.
- Tổ chức lại tài liệu cài đặt, sử dụng và tra cứu script theo nền tảng.

[Lịch sử đến 3.3.0](https://github.com/binhtph/mini-nvr/blob/v3.3.0/CHANGELOG.md)
