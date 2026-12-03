# Mini NVR — hướng dẫn làm việc

## Phiên bản và môi trường hiện tại

- Bản bàn giao **2.9.0** dùng hai target Docker và Home Assistant App từ cùng Dockerfile. Catalog giữ mức `experimental`. RC đã công bố dưới dạng prerelease. Nghiệm thu Supervisor trên HAOS sạch được ghi riêng trong báo cáo của bản bàn giao. [Prerelease RC](https://github.com/binhtph/mini-nvr/releases/tag/v2.9.0-rc.1) · [TEST-RESULTS.md](TEST-RESULTS.md)
- `v2.8.3.1` là baseline đối chiếu và phiên bản rollback của lần nâng cấp HA1. Diagnostics 1.2 đã có trên CLI và Web UI từ baseline này. Engine nền là **2.7.3.1**, MediaMTX **1.21.4**. [ROADMAP.md](ROADMAP.md)
- Chủ dự án đã nâng cấp HA1 production lên beta.3 theo mô hình Standalone ngày 03/12/2026. Kiểm tra ngay sau nâng cấp và các mục `NOT RUN` của HA1 được ghi riêng với kết quả HAOS VM và ha2 Supervised. [TEST-RESULTS.md](TEST-RESULTS.md#ha1-production-sau-nâng-cấp-v290-beta3--03122026)

## Workspace và phạm vi

- Làm việc trực tiếp trong Git repository `D:\ChatGPT\mini-nvr`. Nhánh `main` theo dõi `origin/main` trên GitHub. Kiểm tra `git status` trước khi cập nhật bằng `git pull --ff-only`. Chỉ commit, gắn tag, push, merge hoặc publish khi chủ dự án phê duyệt.
- HA1 là production. Mọi install, restart, reconnect, đổi mode, restore hoặc rollback ở đó do quản trị viên thực hiện trong cửa sổ được duyệt. Audit được phép đối chiếu chỉ đọc. Deep diagnostics có thể kích hoạt kết nối OnDemand.
- Kiểm tra Standalone, Docker và Home Assistant riêng. Dùng lab được chỉ định cho các phép thử mount, restore và recording. Phân biệt HAOS VM, Home Assistant Supervised và fixture Docker trong báo cáo.
- Duy trì hành vi và tương thích dữ liệu hiện có. Bảo toàn Software Motion Stability Hotfix, Recording Engine, Event Engine, Smart Playback và Storage Guard. Mọi thay đổi chức năng cần có phạm vi được chủ dự án duyệt.
- Lấy đường dẫn và thông tin host từ cấu hình hoặc môi trường đã xác minh. Tránh thêm hostname, IP hay runtime path riêng của một máy vào logic. Dùng stack hiện tại và chỉ thêm dependency khi chức năng thực sự cần.
- Giữ credential, RTSP URL có xác thực, cookie, token, private key, cấu hình nhạy cảm, bản ghi và log thô ngoài Git, ZIP phát hành và output chia sẻ. Xem lại nội dung đã redaction trước khi chia sẻ. Dùng dữ liệu giả trong fixture.

## Quy trình thay đổi và release

1. Chốt base commit/tag và phạm vi. Đọc [ARCHITECTURE.md](ARCHITECTURE.md), [KNOWN-ISSUES.md](KNOWN-ISSUES.md) và phần liên quan trong README. Ghi kỳ vọng hồi quy trước khi sửa.
2. Giữ diff tập trung. Review `git diff --check`, danh sách tệp, diff với baseline và bất biến recording/event/playback/storage. Kiểm tra dữ liệu cũ, nhánh lỗi, thao tác đồng thời và khả năng rollback nếu chúng thuộc phạm vi thay đổi.
3. Chạy các nhóm regression trong [TEST-RESULTS.md](TEST-RESULTS.md) trên môi trường Linux cô lập. Ghi lệnh, commit, môi trường, kết quả và phạm vi mock, media tổng hợp hoặc thiết bị thật. Ghi riêng những test bị chặn.
4. Trước khi gắn tag, đồng bộ `VERSION`, Header `releaseVersion`, Footer `footerVersion`, README, changelog và test report của bản mới. Kiểm tra HTML source và HTML sau install. Engine nền và phiên bản Diagnostics có vòng đời riêng.
5. Review diff và kết quả test lần cuối, rồi tạo ZIP/checksum từ commit đã duyệt. Kiểm thử install và rollback ở staging. Khi có quyết định phát hành, thực hiện theo [DEPLOYMENT.md](DEPLOYMENT.md) và lưu kết quả nghiệm thu production tách khỏi kết quả staging.
