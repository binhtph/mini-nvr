# Mini NVR

Mini NVR biến máy Linux, máy chạy Docker hoặc Home Assistant thành đầu ghi cho camera RTSP. Bạn có thể xem trực tiếp, tìm đoạn ghi theo thời gian hoặc sự kiện và quản lý bản sao từ trình duyệt trên điện thoại hay máy tính.

![Giao diện Camera và Ghi hình với dữ liệu mô phỏng](docs/overview.png)

## Điểm nổi bật

- Xem nhiều camera qua WebRTC hoặc HLS, chuyển SD/HD và nghe âm thanh khi cần.
- Ghi liên tục, theo chuyển động hoặc kết hợp SD liên tục với HD theo sự kiện.
- Xem lại trên dòng thời gian, tìm ảnh sự kiện và tải clip từ ổ ghi hoặc bản sao.
- Giới hạn dung lượng, kiểm tra ổ ghi bằng Storage Guard và sao lưu sang NAS, SMB, S3 hoặc Google Drive.
- Kết nối Home Assistant qua MQTT Discovery và quản lý quyền Viewer, Admin.

## Tài liệu · Documentation

| Bạn cần làm gì? | Tiếng Việt | English |
|---|---|---|
| Chuẩn bị ổ ghi, cài mới, nâng cấp, khôi phục và gỡ | [Cài đặt theo nền tảng](docs/INSTALL.vi.md) | [Installation](docs/INSTALL.en.md) |
| Thêm camera, ghi hình, xem lại và cấu hình tích hợp | [Hướng dẫn sử dụng](docs/USER-GUIDE.vi.md) | [User guide](docs/USER-GUIDE.en.md) |
| Thiết lập đích sao lưu và phát lại từ xa | [Sao lưu video](docs/ARCHIVE-STORAGE.vi.md) | [Video backup](docs/ARCHIVE-STORAGE.en.md) |
| Tra lệnh, cấu trúc ứng dụng và xử lý sự cố | [Tra cứu script](docs/SCRIPTS.md) | [Architecture](ARCHITECTURE.md) |

[Bản phát hành](https://github.com/binhtph/mini-nvr/releases) · [Thay đổi](CHANGELOG.md) · [Bảo mật](SECURITY.md) · [Kiểm thử](TEST-RESULTS.md)
