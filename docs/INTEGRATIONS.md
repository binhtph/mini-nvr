# Home Assistant and Mini NVR

## MQTT Discovery

**EN** In Configuration → Home Assistant MQTT Discovery enter the broker hostname, TLS port (usually 8883) and a dedicated broker account. The broker certificate must match the hostname and chain to a CA trusted by the backend. Allow read access to `homeassistant/status` and write access to this installation’s discovery and state topics. Enable Discovery and check MQTT status. Home Assistant's MQTT integration must use the same broker and the default discovery prefix. Disable and wait for status `disabled` before changing brokers. Keep the broker reachable until retained cleanup finishes. For a second independent NVR, configure discovery on its own fresh state. Preserve the installation ID when migrating an existing instance and stop the old instance first.

**VI** Vào Configuration → Home Assistant MQTT Discovery, nhập tên broker khớp chứng chỉ TLS, cổng (thường 8883) và tài khoản riêng. Backend phải tin cậy CA. Cho phép đọc topic `homeassistant/status`, ghi topic discovery và trạng thái của installation này. Bật Discovery rồi đọc trạng thái. Tích hợp MQTT của HA cần dùng cùng broker, prefix discovery mặc định. Trước khi đổi broker, tắt Discovery và đợi trạng thái `disabled` khi broker cũ còn kết nối được. Mỗi NVR độc lập cần state riêng. Khi chuyển máy, giữ installation ID và dừng máy cũ trước.

**VI** Nếu broker HA đang nghe MQTT thường ở cổng `1883`, Mini NVR Discovery cần thêm listener TLS trên cùng broker, thường ở `8883`. Discovery luôn dùng TLS kể cả khi đổi số cổng. Event Provider có cấu hình riêng và dùng được `mqtt://<broker>:1883`.

**EN** If the HA broker listens for plain MQTT on port `1883`, Mini NVR Discovery needs a TLS listener on the same broker, conventionally `8883`. Changing the Discovery port still uses TLS. The separately configured Event Provider supports `mqtt://<broker>:1883`.

REC SD/HD combines the configured recorder flag with fresh, nonempty segment evidence from the existing quota scan. Missing or stale telemetry is unknown. REC SD/HD dùng cờ ghi thực tế cùng mtime của segment có dữ liệu trong vòng ba phút. Telemetry thiếu hoặc cũ hiển thị unknown. CPU is sampled over an interval, memory is bytes, and inode capacity depends on the filesystem. CPU tính theo khoảng lấy mẫu, RAM theo byte, inode tùy filesystem.

## Generic Camera

| HA Generic Camera field | Value |
|---|---|
| Still Image URL | `https://NVR_HOST/nvr/snapshot/cam01.jpg` |
| Stream Source | `https://NVR_HOST/live/cam01/index.m3u8` |
| Authentication | Basic, viewer account |
| Verify SSL certificate | Enabled for HTTPS |

**EN** Replace the origin with your authenticated Mini NVR listener reachable from HA. Standalone normally listens on 8088. Compose publishes loopback by default and can use an authenticated LAN reverse proxy. For the HA App, enable the direct listener and map a LAN-only port. Configure credentials privately in Generic Camera. If your HA streaming client requires credentials in the stream URI, keep that URI in a HA secret. The JPEG is a still image. The playlist is live video and opening either can wake the camera.

**VI** Thay origin bằng listener Mini NVR có xác thực mà HA truy cập được. Standalone thường dùng 8088. Compose mặc định bind loopback, có thể đặt reverse proxy trong LAN. Với HA App, bật direct listener và ánh xạ cổng trong LAN. Điền tài khoản viewer riêng ở Generic Camera. Nếu client đòi credential trong URI stream, lưu URI trong HA secret. JPEG là ảnh tĩnh, playlist là video live. Cả hai có thể đánh thức luồng OnDemand. Dùng địa chỉ cố định thay cho URL phiên Ingress.

[Home Assistant MQTT](https://www.home-assistant.io/integrations/mqtt/) · [Generic Camera](https://www.home-assistant.io/integrations/generic/)
