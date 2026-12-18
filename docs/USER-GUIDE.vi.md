# Mini NVR · Sử dụng

[README](../README.md) · [Cài đặt](INSTALL.vi.md) · [Sao lưu video](ARCHIVE-STORAGE.vi.md) · [Scripts](SCRIPTS.md)

[Camera](#camera) · [Live](#live) · [Ghi và sự kiện](#events) · [Xem lại](#playback) · [Ổ ghi](#storage) · [Home Assistant](#ha) · [Hệ thống](#system)

Các bước dùng chung cho cả ba nền tảng. Viewer xem hình và bản ghi. Chọn biểu tượng tài khoản → Đăng nhập Admin để thay đổi cấu hình. Với Ingress, tài khoản Home Assistant cho quyền vào giao diện, Admin Mini NVR vẫn cần mật khẩu riêng.

## Camera

1. Vào **Camera & Ghi hình → Camera → Thêm**. Đặt tên dễ tìm, kênh, RTSP SD và HD nếu có. Ví dụ SD `rtsp://camera.example.invalid:554/stream2`, HD `rtsp://camera.example.invalid:554/stream1`. Thay bằng địa chỉ của nhà sản xuất. Chọn OFF để chỉ thử xem. Nếu hình méo, đặt tỷ lệ riêng của SD/HD.
2. **Tìm ONVIF** → Giao diện LAN → chọn mạng camera → Tìm camera ONVIF. Nếu multicast bị chặn, nhập trực tiếp URL device service trong LAN. Nhập tài khoản ONVIF, Kiểm tra profile và lưu ở OFF. Với DVR Hikvision, **Thêm hàng loạt** tạo các kênh từ mẫu. Kiểm tra số kênh và luồng phụ trước khi lưu.
3. Kiểm tra từng luồng trên Live. Nếu không có hình, thử H.264, kiểm tra quyền RTSP, đường dẫn và mạng từ máy ghi. Dùng menu ⋯ để sửa hoặc lưu trữ camera và khôi phục khi cần. Đổi chế độ ghi không xóa clip cũ. Kho vẫn áp dụng quota.

## Live

Trong **Trực tiếp**, chọn 1/4/9/12 ô, trang, SD/HD và Auto, WebRTC hoặc HLS. Bộ lọc giới hạn nguồn và trạng thái, ẩn thông tin hoặc nút điều khiển độc lập. Lựa chọn trình duyệt có thể ghi đè mặc định chung. Phóng to để kiểm tra một camera. Dùng nút dừng để đóng Live, nút phát để kết nối lại.

- Chỉ các ô trên trang đang xem cần player. Đổi số ô giữ lại phiên tương thích. Thu nhỏ trình duyệt vẫn có thể dùng mạng. Khi đóng phiên, cho phép thời gian chờ của WebRTC/HLS. Ghi hình và phát hiện chuyển động vẫn có thể cần RTSP.
- Auto thử WebRTC và có thể chuyển HLS nếu ICE thất bại. Docker và App hỗ trợ WebRTC sẵn. Với Standalone, cấu hình [IP LAN/VPN](SCRIPTS.md). Ingress chuyển tiếp tín hiệu nhưng trình duyệt cần đường UDP 8189 đến host. Nếu đen hình, thử HLS và kiểm tra IP quảng bá, định tuyến, firewall.
- Smart Audio nhận diện âm thanh. AUD xám khi có audio chưa bật, xanh khi bật, biến mất nếu dò không thấy audio. Kiểm tra codec qua tooltip. Nhấn loa khi trình duyệt yêu cầu tương tác.

<a id="events"></a>
## Ghi hình và sự kiện

Ở **Camera & Ghi hình**, chọn SD, HD hoặc SD + HD để ghi liên tục. Event SD và Event HD ghi theo sự kiện. SD + Event HD ghi SD liên tục và bổ sung HD khi có sự kiện. Cần URL HD hợp lệ để dùng HD. Kiểm tra chế độ dự phòng khi nguồn mất kết nối. Trở về OFF để dừng ghi.

Mở **Nguồn sự kiện → Thêm**. Đặt tên, nhà cung cấp, mapping theo ID, thời gian ghi thêm POST (ví dụ 30 giây), heartbeat và retry. Lưu, chọn chế độ Event trên camera, tạo chuyển động và kiểm tra MOT → POST → chờ. Nếu mất tín hiệu, kiểm tra mapping, heartbeat và quyền. Dùng ⋯ để kiểm tra, tắt hoặc khôi phục nguồn.

| Provider | Cấu hình thử và cách kiểm tra |
|---|---|
| ISAPI | Origin HTTPS của DVR, tài khoản được phép đọc sự kiện, `cam01=1`. Kiểm tra motion, lịch và Notify Surveillance Center ở DVR. |
| ONVIF PullPoint | Endpoint device/event service, topic và boolean item phù hợp với camera. Một camera có thể dùng `cam01=*`. Với nhiều camera điền source token từng camera. |
| Software Motion | Dùng một luồng SD, mapping `cam01=SD`. Bật Event Mode rồi quan sát MOT và tải CPU. Có tối đa hai worker đồng thời trên host. |
| HA WebSocket | Nhập origin HA và token trong form riêng. Lưu, mở Edit khi đã kết nối và map `cam01=binary_sensor.motion`. Đổi trạng thái entity thử. |
| MQTT Event Provider | Nhập `mqtt://broker.example.invalid:1883`, tài khoản, payload ON/OFF và `cam01=lab/motion`. Nguồn phát gửi trạng thái định kỳ, kể cả lúc idle. Retained bị bỏ qua. |
| Webhook | Tạo token trong form, map `cam01=event`. Sender trong LAN/VPN gửi heartbeat và state có timestamp, ID theo hợp đồng webhook. |
| Manual | Map `cam01=manual`, chọn Event Mode, dùng **Manual start/stop** trên camera lab để tạo một sự kiện. |

Webhook dùng POST JSON đến `/nvr/events/webhook/SOURCE_ID` với header `X-NVR-Event-Token`. Thay timestamp bằng giây Unix hiện tại (sai lệch tối đa 60 giây) và ID mới cho mỗi lần gửi. Dùng `pulse` cho xung đơn hoặc `active`, `inactive` cho trạng thái.

```json
{"camera":"cam01","state":"pulse","timestamp":0,"id":"sample_001"}
```

**Ảnh sự kiện** ở cuối tab nguồn. Bật chụp, đặt độ trễ theo giây, ngày và MiB rồi lưu. Tạo sự kiện mới, kiểm tra ảnh trong Xem lại. Nếu ảnh xám trong khi Live rõ, thử trễ 1–2 giây và kiểm tra keyframe. Tắt chụp để ngừng tạo ảnh.

<a id="playback"></a>
## Xem lại

Chọn camera, ngày theo múi giờ máy ghi, SD/HD hoặc Auto và nguồn phát. Chọn một vạch đã ghi hoặc Gần nhất. Sự kiện lọc theo nhà cung cấp, Tệp ghi cho phép chọn và tải clip. HLS dùng playlist. MP4 Range đọc từng phần, Blob tải cả clip vào bộ nhớ. Đoạn Pending có thể chưa đóng. Khi trống, kiểm tra ngày, bộ lọc và kho. Khi gặp 503, thử bản local hoặc kiểm tra đích và quyền truy cập. Dừng để giải phóng phiên.

<a id="storage"></a>
## Ổ ghi và sao lưu

Trong **Lưu trữ & Sao lưu → Ổ ghi**, đối chiếu đường dẫn, dung lượng trống, file được bảo vệ và dự báo theo bitrate. Admin đặt quota tổng, ví dụ 10 GiB dưới giới hạn cài đặt 20 GiB, rồi giới hạn từng camera nếu cần. Giảm quota có thể dọn clip ngay. Xuất clip cần lưu trước khi áp dụng. Xóa bản ghi cần kiểm tra đúng camera, loại và khoảng thời gian trước khi xác nhận.

Khi Storage Guard báo lỗi, kiểm tra mount đúng thiết bị, quyền ghi, dung lượng và bind. Khôi phục ổ trước khi bật lại ghi. **Sao lưu → Thêm đích** dùng cho clip hoàn tất mới. Mỗi đích có quota riêng. Xem [NAS, SMB, S3, Drive, lịch sử và phục hồi](ARCHIVE-STORAGE.vi.md).

<a id="ha"></a>
## Home Assistant

Trong **Tích hợp → Home Assistant · MQTT Discovery**, nhập broker HA, tài khoản, mật khẩu và cổng. Ví dụ `broker.example.invalid`, 1883 trên LAN tin cậy hoặc 8883 với TLS và CA hợp lệ. TLS không tự đổi cổng. Bật Discovery, làm mới và kiểm tra thiết bị Mini NVR cùng entity camera trong HA → MQTT. Nếu Offline, kiểm tra DNS, listener, ACL và chứng chỉ. Để trống mật khẩu khi sửa để giữ bí mật cũ. Trước khi chuyển broker, tắt Discovery khi broker cũ còn truy cập được, đợi xóa retained rồi cấu hình lại. MQTT Event Provider là đầu vào riêng.

Trong HA thêm **Generic Camera** bằng tài khoản Viewer trên cổng trực tiếp. Dùng `http://HOST:8088/nvr/snapshot/cam01.jpg` và `http://HOST:8088/live/cam01/index.m3u8`. Kiểm tra ảnh và video từ mạng của HA. Gỡ integration khi không dùng.

<a id="system"></a>
## Hệ thống

- Trong **Hệ thống → Tổng quan → Mini NVR Backend**, chọn **Kiểm tra phiên bản mới** để đọc bản stable mới nhất. Khi tác vụ bảo trì cũ chưa rõ kết quả, Admin dùng **Kiểm tra để mở khóa**. Hệ thống đóng tác vụ sau khi kiểm tra dịch vụ, không khởi động lại.

- **Tổng quan** hiển thị phiên bản backend và MediaMTX. Đọc **Nhật ký** theo nguồn, khoảng thời gian và mức lỗi. Che URL và thông tin riêng trước khi chia sẻ. Chạy **Chẩn đoán → Quick** để kiểm tra ổ và dịch vụ. Khởi động lại MediaMTX ngắt xem và ghi.
- **Cài đặt chung** chỉnh giao diện, tỷ lệ hình, mặc định Live, mật khẩu và tự khóa Admin sau 30/60/90 phút hoặc không khóa do chờ. Phiên vẫn hết hạn sau 8 giờ. Đăng xuất sau khi dùng. Trên Ingress, HA quản lý quyền xem.
- **Sao lưu cấu hình** → Xuất backup, dùng mật khẩu mã hóa vì tệp có thông tin đăng nhập camera và tích hợp. Trên máy mới, cài đặt và chuẩn bị ổ trước, xuất cấu hình hiện tại rồi Nhập backup. Xem các mục bỏ qua, kiểm tra lại mount, OAuth, MQTT, quyền Admin/Viewer riêng và clip thử. Không kèm video. Dùng bản xuất trước để hoàn tác.

### Cảnh báo nâng cao

Chuông hiển thị thông báo trong ứng dụng. Với bộ gửi webhook hoặc ntfy đã cấu hình, quy tắc cũ vẫn chạy nền. Giao diện hiện tại không có form tạo quy tắc này. Trên Standalone, quản trị viên có quyền máy chủ có thể sao lưu rồi bổ sung mục bên dưới trong `config/advanced.json` khi backend đã dừng. Giữ các mục khác và quyền 0600. Không chỉnh tệp bên trong App. Thay URL bằng HTTPS riêng, đặt `enabled` thành true và bật lại backend. Thử một sự kiện, kiểm tra đầu nhận. Khoảng cách tối thiểu trong ví dụ là 60 giây. Đặt lại false để tắt.

```json
{"notifications":{"alerts":{"kind":"webhook","enabled":false,"url":"https://alerts.example.invalid/nvr","types":["event","offline","recovery"],"cooldown":60}}}
```
