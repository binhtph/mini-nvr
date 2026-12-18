# Kiểm thử Mini NVR

## v3.4.0

Baseline v3.3.0 (`a91e5cc`). Yêu cầu hồi quy gồm nâng MediaMTX 1.21.4 lên 1.22.1, giữ override và kho ghi, cài lại không ngắt luồng khi đã đúng phiên bản, rollback khi API lỗi, phục hồi có giới hạn và tôn trọng Storage Guard.

| Môi trường | Kiểm tra | Kết quả |
|---|---|---|
| Windows, Python 3.14 | Cú pháp Python, selftest-mediamtx.py với fcntl và statvfs giả lập, Docker và API mock | PASS |
| Chrome, Windows | Mở Camera & Ghi hình với 10 camera mô phỏng, chụp ảnh README | PASS |
| Ubuntu Standalone | Cài mới, nâng từ 3.3.0, lỗi readiness, rollback | [CI theo commit](https://github.com/binhtph/mini-nvr/actions/workflows/regression.yml) |
| Docker và App | Build, upgrade, smoke | [CI theo commit](https://github.com/binhtph/mini-nvr/actions/workflows/build-images.yml) |
| HAOS Supervisor | Ingress, ghi hình, backup, restore | Xem workflow phát hành theo tag |
| Phần cứng | Kernel kẹt lock_sock, HAOS ARM64 và máy production | NOT RUN |

Lệnh tái hiện trong [quy trình kiểm thử](docs/RELEASE-PROCESS.md). Kết quả CI chỉ có giá trị cho commit đã chạy. [Biên bản các bản đến 3.3.0](https://github.com/binhtph/mini-nvr/blob/v3.3.0/TEST-RESULTS.md)
