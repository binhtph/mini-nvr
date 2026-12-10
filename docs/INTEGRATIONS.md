# Home Assistant and Mini NVR

## MQTT Discovery

**EN** Open **Integrations → Home Assistant · MQTT Discovery**. Enter the broker hostname and a dedicated broker account. Turn **Use TLS** off for plain MQTT on a trusted network, typically port `1883`. Turn it on for an encrypted listener, typically `8883`. Set the actual listener port if the broker uses a custom port. TLS requires a certificate that matches the broker hostname and chains to a CA trusted by Mini NVR. Existing Discovery settings retain TLS after upgrade.

**VI** Vào **Tích hợp → Home Assistant · MQTT Discovery**. Nhập tên máy chủ MQTT và tài khoản dành riêng cho Mini NVR. Tắt **Dùng TLS** khi dùng MQTT thường trong mạng tin cậy, thường là cổng `1883`. Bật tùy chọn này cho listener mã hóa, thường là `8883`. Nếu broker dùng cổng khác, nhập cổng thực tế. Chứng chỉ TLS phải khớp tên máy chủ và do CA mà Mini NVR tin cậy cấp. Cấu hình Discovery cũ tiếp tục dùng TLS sau khi nâng cấp.

**EN** Allow read access to `homeassistant/status` and write access to this installation's discovery and state topics. Turn on **Enable Discovery** at the top of the panel and check the connection with **Refresh MQTT status**. Use **Save settings** beside the password field after editing an enabled configuration. Home Assistant must use the same broker and default discovery prefix. To change host, port or TLS, turn off **Enable Discovery** first and keep the old listener available until status is `disabled` so Mini NVR can clear its retained topics. Preserve the installation ID when migrating and stop the old instance first. Event Provider has its own MQTT settings.

**VI** Cấp quyền đọc `homeassistant/status` và ghi các topic discovery, trạng thái của Mini NVR. Gạt **Bật Discovery** ở đầu khung và kiểm tra kết nối qua icon **Làm mới trạng thái MQTT**. Khi sửa cấu hình đang bật, dùng **Lưu cấu hình** cạnh ô mật khẩu. Tích hợp MQTT của HA cần dùng cùng broker và prefix discovery mặc định. Trước khi đổi máy chủ, cổng hoặc TLS, gạt **Bật Discovery** sang tắt. Giữ listener cũ hoạt động đến khi trạng thái là `disabled` để Mini NVR dọn các topic đã lưu. Khi chuyển máy, giữ installation ID và dừng bản cũ trước. Event Provider có cấu hình MQTT riêng.

REC SD/HD combines the configured recorder flag with fresh, nonempty segment evidence from the existing quota scan. Missing or stale telemetry is unknown. REC SD/HD dùng cờ ghi thực tế cùng mtime của segment có dữ liệu trong vòng ba phút. Telemetry thiếu hoặc cũ hiển thị unknown. CPU is sampled over an interval, memory is bytes, and inode capacity depends on the filesystem. CPU tính theo khoảng lấy mẫu, RAM theo byte, inode tùy filesystem.

### Nâng cấp lên v2.9.5 / Upgrade to v2.9.5

**VI** Giữ Discovery bật trên broker hiện tại trong lúc nâng cấp. Khi Mini NVR kết nối lại, nó đăng lại cấu hình MQTT trên các topic cũ và giữ `unique_id` của từng entity. Home Assistant chuyển telemetry camera vào device Mini NVR hiện có. Tên hiển thị mới có mã camera, ví dụ `cam01 rec sd`.

**EN** Leave Discovery enabled on the current broker during the upgrade. Mini NVR republishes configuration on its original topics when it reconnects and keeps each entity's `unique_id`. Home Assistant moves the camera telemetry to the existing Mini NVR device. The new display names include the camera's code, such as `cam01 rec sd`.

**VI** Rà automation và template đang chọn device camera cũ. Trong Automation Editor, chọn đúng entity camera dưới device Mini NVR hoặc dùng trigger **Trạng thái** với entity ID cũ. Với template dùng `device_entities()`, tham chiếu entity camera cụ thể khi quy tắc chỉ áp dụng cho một camera. Chạy thử automation sau khi lưu.

**EN** Review automations and templates that select an old camera device. In the Automation Editor, select the intended camera entity under Mini NVR or use a **State** trigger with the existing entity ID. For templates using `device_entities()`, reference the specific camera entity when the rule applies to one camera. Test the automation after saving.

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
