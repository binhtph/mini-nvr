# Kiểm thử Mini NVR

## Lab 2026-12-19 · MediaMTX v1.22.1-nvr.1, chưa phát hành

Mini NVR v3.4.1 tại `3012470`, MediaMTX upstream `1ac538a`, Ubuntu 24.04 WSL2 AMD64. [Hướng dẫn build và lệnh thử](deploy/mediamtx/README.md). Dùng RTSP/TCP tổng hợp và recorder fMP4 thật. Không dùng camera hay thông tin xác thực production.

| Bài thử | Kết quả | Bằng chứng |
|---|---|---|
| v1.22.1 gốc, lệch RTP độc lập | FAIL | Lần đối chứng cuối loại 217 mẫu video và 219 mẫu audio, 6 lần báo drift. Lần trước loại 179 video và 245 audio, một đoạn 8 giây có track video báo 132,032 giây. |
| H.264 và H.265, mỗi loại ghép lần lượt AAC 16 kHz, G.711 A-law và μ-law 8 kHz | PASS | 6 tổ hợp × 7 mode gồm OFF, SD, HD, BOTH, EVENT_SD, EVENT_HD và SD_EVENT_HD. Thêm một nguồn H.265 chỉ có video ở BOTH. 50 path ghi trong giai đoạn hoạt động. |
| Segment 60 giây | PASS | 100 file hoàn tất, 196 lần gây lệch, 0 mẫu trễ, 0 reset do drift. Chênh thời lượng track tối đa 0,218 giây. DTS tăng trên 74.900 cặp video và 60.322 cặp audio trong file. |
| Build sạch, segment 8 giây | PASS | 400 file hoàn tất, 196 lần gây lệch, 0 mẫu trễ, 0 reset do drift. Chênh thời lượng track tối đa 0,129 giây. Kiểm tra OFF không tạo file, feed MANUAL, đang ghi sau 10 giây POST, trở về chờ sau 17 giây với POST đặt 15 giây. |
| HA App 3.4.1 trong Docker AMD64, binary thay qua bind mount chỉ đọc | PASS | Hai HD 1080p liên tiếp, mỗi file 900 gói HEVC, lần lượt 950 và 939 gói AAC. Hai SD 768×432 có 941 và 939 gói AAC. Hai file chỉ video không sinh track âm thanh. SHA-256 của 6/6 bản tải gốc khớp file trên đĩa. |
| MP4 Range, Chrome và Edge trên Windows | PASS | Đo Web Audio sau giải mã tại player của App lab, HD 879 Hz và SD 445 Hz, tương ứng nguồn 880 Hz và 440 Hz. Không đánh giá bằng tai. |
| Go và Python | PASS | `go test -count=1 ./internal/recorder ./internal/protocols/rtsp ./internal/stream`. Chạy `python3 -B` với selftest-mediamtx.py, selftest-recording-demand.py, selftest-multisource.py, selftest-v273.py và selftest-advanced.py. |
| Image MediaMTX và stage stream AMD64 | PASS | Cả hai trả về v1.22.1-nvr.1. SHA-256 binary build sạch `72ff1f8fc1785db18e13231cc4b38b6c3209c81457c3f7f0b025a3c62d056205`. |
| ARM64 | Build PASS, runtime NOT RUN | Cross-compile Linux AArch64, SHA-256 `bcab1ff7bf6049232017a7d1c8789d2666b54214ac5ffc91d565817083ccef35`. |

Kiểm tra DTS tăng và bước dưới 0,5 giây trong cả 500 file bằng ffprobe. Mỗi file có video được giải mã, kiểm tra tần số riêng nếu có audio. Chênh thời lượng track không phải phép đo độ trễ môi/hình. Chưa thử mất gói thật, camera vật lý H8C, cam10 chưa xác nhận model, C1C hay đầu ghi thật với bản vá. Không suy ra nguyên nhân tại nguồn khi thiếu capture RTSP cùng thời điểm. HAOS Supervisor, cài hoặc nâng cấp Standalone, toàn bộ Docker Compose và production đều NOT RUN. Không sửa file cũ.

## v3.4.1

Baseline v3.4.0 (dd7c83a). Kỳ vọng: tự đóng tác vụ trước reboot khi xác minh đủ điều kiện, Admin mở khóa tác vụ unknown, giữ nguyên khóa khi job đang chạy hoặc dịch vụ chưa sẵn sàng; không restart hay đổi mode trong lúc mở khóa. JSON lỗi tạm thời không làm mất Live, chỉ có một cảnh báo offline sau ba lỗi và tự xóa khi phục hồi. Kiểm tra phiên bản theo yêu cầu dùng worker hiện có, chống trùng và tôn trọng backoff, đúng VI/EN. Giữ nguyên MediaMTX 1.22.1.

- Windows Chrome và Edge: PASS selftest-ui-v281.py (fixture JSON lỗi, cảnh báo và phục hồi, VI/EN, nút phiên bản, bảo trì). Python selftest-update-check.py PASS với GitHub mock.
- Regression: selftest-v281.py, selftest-ui-v281.py, selftest-update-check.py; bài Standalone v340 mô phỏng dấu thời gian job trước boot với systemd và MediaMTX thật. [CI](https://github.com/binhtph/mini-nvr/actions/workflows/regression.yml).
- Nâng cấp và rollback từ v3.4.0: Standalone AMD64/ARM64, Docker và HAOS AMD64 Supervisor. [Build](https://github.com/binhtph/mini-nvr/actions/workflows/build-images.yml) · [Release](https://github.com/binhtph/mini-nvr/actions/workflows/release.yml).
- Production và HAOS ARM64 Supervisor: NOT RUN cho bản vá.

[Lịch sử v3.4.0](https://github.com/binhtph/mini-nvr/releases/tag/v3.4.0). Kết quả nghiệm thu gắn với SHA của bản phát hành.
