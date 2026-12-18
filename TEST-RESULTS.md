# Kiểm thử Mini NVR

## v3.4.1

Baseline v3.4.0 (dd7c83a). Kỳ vọng: tự đóng tác vụ trước reboot khi xác minh đủ điều kiện, Admin mở khóa tác vụ unknown, giữ nguyên khóa khi job đang chạy hoặc dịch vụ chưa sẵn sàng; không restart hay đổi mode trong lúc mở khóa. JSON lỗi tạm thời không làm mất Live, chỉ có một cảnh báo offline sau ba lỗi và tự xóa khi phục hồi. Kiểm tra phiên bản theo yêu cầu dùng worker hiện có, chống trùng và tôn trọng backoff, đúng VI/EN. Giữ nguyên MediaMTX 1.22.1.

- Windows Chrome và Edge: PASS selftest-ui-v281.py (fixture JSON lỗi, cảnh báo và phục hồi, VI/EN, nút phiên bản, bảo trì). Python selftest-update-check.py PASS với GitHub mock.
- Regression: selftest-v281.py, selftest-ui-v281.py, selftest-update-check.py; bài Standalone v340 mô phỏng dấu thời gian job trước boot với systemd và MediaMTX thật. [CI](https://github.com/binhtph/mini-nvr/actions/workflows/regression.yml).
- Nâng cấp và rollback từ v3.4.0: Standalone AMD64/ARM64, Docker và HAOS AMD64 Supervisor. [Build](https://github.com/binhtph/mini-nvr/actions/workflows/build-images.yml) · [Release](https://github.com/binhtph/mini-nvr/actions/workflows/release.yml).
- Production và HAOS ARM64 Supervisor: NOT RUN cho bản vá.

[Lịch sử v3.4.0](https://github.com/binhtph/mini-nvr/releases/tag/v3.4.0). Kết quả nghiệm thu gắn với SHA của bản phát hành.
