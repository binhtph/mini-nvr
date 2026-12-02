## Candidate đa nền tảng

Source trên nhánh phát triển là `2.9.0-beta.3`, base `v2.8.3.1`. Build hai target từ cùng Dockerfile. Kiểm tra Standalone, Docker và Home Assistant riêng. Dùng lab được chỉ định cho mọi phép thử mount, restore và recording. Chỉ push, merge hoặc publish khi chủ dự án phê duyệt.

# Mini NVR — hướng dẫn làm việc

Phiên bản source là **v2.8.3.1**, engine nền **2.7.3.1**, MediaMTX **1.21.4**. Đợt tiếp quản ngày 02/12/2026 chỉ audit và chuẩn hóa tài liệu. Trạng thái Diagnostics 1.2 nằm trong [ROADMAP.md](ROADMAP.md).

## Workspace và phạm vi

- Làm việc trực tiếp trong Git repository `D:\ChatGPT\mini-nvr`. Nhánh `main` theo dõi `origin/main` trên GitHub. Kiểm tra `git status` trước khi cập nhật bằng `git pull --ff-only`. Chủ dự án quyết định việc commit, tag và push.
- HA1 là production. Mọi install, restart, reconnect, đổi mode, restore hoặc rollback ở đó do quản trị viên thực hiện trong cửa sổ được duyệt. Audit được phép đối chiếu chỉ đọc. Deep diagnostics có thể kích hoạt kết nối OnDemand.
- Duy trì hành vi và tương thích dữ liệu hiện có. Bảo toàn Software Motion Stability Hotfix, Recording Engine, Event Engine, Smart Playback và Storage Guard. Mọi thay đổi chức năng cần có phạm vi được chủ dự án duyệt.
- Lấy đường dẫn và thông tin host từ cấu hình hoặc môi trường đã xác minh. Tránh thêm hostname, IP hay runtime path riêng của một máy vào logic. Dùng stack hiện tại và chỉ thêm dependency khi chức năng thực sự cần.
- Giữ credential, RTSP URL có xác thực, cookie, token, private key, cấu hình nhạy cảm, bản ghi và log thô ngoài Git, ZIP phát hành và output chia sẻ. Xem lại nội dung đã redaction trước khi chia sẻ. Dùng dữ liệu giả trong fixture.

## Quy trình thay đổi và release

1. Chốt base commit/tag và phạm vi. Đọc [ARCHITECTURE.md](ARCHITECTURE.md), [KNOWN-ISSUES.md](KNOWN-ISSUES.md) và phần liên quan trong README. Ghi kỳ vọng hồi quy trước khi sửa.
2. Giữ diff tập trung. Review `git diff --check`, danh sách tệp, diff với baseline và bất biến recording/event/playback/storage. Kiểm tra dữ liệu cũ, nhánh lỗi, thao tác đồng thời và khả năng rollback nếu chúng thuộc phạm vi thay đổi.
3. Chạy các nhóm regression trong [TEST-RESULTS.md](TEST-RESULTS.md) trên môi trường Linux cô lập. Ghi lệnh, commit, môi trường, kết quả và phạm vi mock, media tổng hợp hoặc thiết bị thật. Ghi riêng những test bị chặn.
4. Trước khi gắn tag, đồng bộ `VERSION`, Header `releaseVersion`, Footer `footerVersion`, README, changelog và test report của bản mới. Kiểm tra HTML source và HTML sau install. Engine nền và phiên bản Diagnostics có vòng đời riêng.
5. Review diff và kết quả test lần cuối, rồi tạo ZIP/checksum từ commit đã duyệt. Kiểm thử install và rollback ở staging. Khi có quyết định phát hành, thực hiện theo [DEPLOYMENT.md](DEPLOYMENT.md) và lưu kết quả nghiệm thu production tách khỏi kết quả staging.
