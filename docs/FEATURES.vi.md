# Mini NVR 3.0.2 · Hướng dẫn theo tính năng

[Bắt đầu từ cài đặt](USER-GUIDE.vi.md) · [English](FEATURES.en.md)

Các mục dưới đây dùng chung cho Standalone, Docker Compose và Home Assistant App. Giao diện **Soft Flat v3.0.2** tinh gọn theo đúng bản demo với **6 màn hình** trong 2 nhóm: **GIÁM SÁT** (Trực tiếp, Xem lại) và **QUẢN LÝ** (Camera & Ghi hình, Lưu trữ & Sao lưu, Tích hợp, Hệ thống); đầu trang 1 hàng hiển thị tên máy chủ, phiên bản hiện tại và huy hiệu phiên bản mới (`↑ x.y.z`) ngay bên cạnh; bảng **TÀI NGUYÊN** (CPU, RAM, Nhiệt độ, Lưu trữ) với ngưỡng **Xanh / Vàng / Đỏ** (`<70%` / `≥70%` / `≥85%`; nhiệt độ `<70°C` / `≥70°C` / `≥80°C`) nằm ở chân sidebar desktop và tự đưa xuống dưới khi thu gọn sidebar hoặc trên mobile (`≤720px` kèm thanh 6 tab cố định dưới đáy); **3 màu nhấn** (**Đơn sắc / Xanh / Hổ phách**) và hộp thoại modal gọn thay cho các khối xổ xuống cũ. Viewer có thể xem Live, Playback và Thư viện sự kiện. Đăng nhập **Admin Mini NVR** để thay đổi cấu hình, xem lịch sử tác vụ, chạy Chẩn đoán và quản lý bản sao.

## Camera, ONVIF và Wizard

Trong **Camera & Ghi hình → Camera → Thêm camera** (hộp thoại modal), điền tên, kênh, RTSP SD và RTSP HD nếu camera có luồng chính. Ví dụ dùng `rtsp://camera.example.invalid/Streaming/Channels/102` và cùng địa chỉ với đuôi `101`. Chọn **OFF / On Demand** cho camera thử trước khi lưu. Tên hiển thị có thể đổi. Mapping, Playback và dữ liệu cũ dùng ID được cấp như `cam01`. Mở Live ở từng chất lượng để xác nhận có hình. Nếu offline, kiểm tra profile, quyền RTSP và kết nối từ runtime.

Với camera hỗ trợ ONVIF, mở **Camera & Ghi hình → Tìm ONVIF**, đọc giao diện LAN, chọn đúng giao diện và tìm camera. Nhập endpoint dịch vụ ONVIF, tài khoản camera, kiểm tra độ phân giải SD/HD, đặt tên và lưu ở OFF. Docker bridge hoặc HA có thể chặn multicast. Khi đó nhập endpoint IPv4 riêng trực tiếp. Với DVR Hikvision có thể dùng **Thêm hàng loạt**, chọn các kênh cụ thể và kiểm tra từng kênh. Để dừng ghi chọn **OFF**. Thao tác **Archive camera** ngừng Live và giữ clip để phát lại. Restore một camera bắt đầu ở OFF.

## Live, Smart Audio và hiển thị

Viewer mở **Live View**, chọn 1/4/8 ô, SD/HD, giao thức và trang ‹ / ›. Chỉ các ô của trang hiện tại mở player. **Dừng** đóng Live của trình duyệt. Với một ô, chọn **Audio thông minh**, cho phép phát tiếng trong player và nghe thử. AUD xám nghĩa là đã thấy track, xanh khi đang phát âm thanh, và ẩn khi không phát hiện track. Rê chuột để xem codec. Hãy thử SD H.264 nếu HD không giải mã được. **Hệ thống → Cài đặt chung** có mặc định Live riêng cho trình duyệt, tỷ lệ hiển thị toàn hệ thống (Admin) và đổi mật khẩu Admin. Chọn Original / Auto để trở về tỷ lệ nguồn.

- **Standalone** mặc định HLS khi cài mới. Dùng `standalone-webrtc.py --project-dir "$RUNTIME_DIR" --lan-ip "$NVR_LAN_IP"` từ source để chuẩn bị override. Có thể lặp `--lan-ip` cho VPN. Rà Compose rồi áp dụng trong cửa sổ bảo trì.
- **Compose** và **App** mặc định Auto trên trình duyệt mới. Ingress chuyển signaling WHEP qua HTTP. Trình duyệt cần đường UDP 8189 tới địa chỉ LAN/VPN đã quảng bá. Compose dùng `NVR_WEBRTC_HOSTS`, App dùng `webrtc_hosts`. ICE thất bại hoặc khung hình đứng sẽ làm Auto chuyển sang HLS. Chọn HLS để tiếp tục xem. Hướng dẫn áp dụng theo nền tảng ở [Smart Live](SMART-LIVE.md).

## Ghi hình, nguồn sự kiện và ảnh

Admin vào **Camera & Ghi hình → Chế độ ghi** để bật/đổi mode từng camera (OFF, SD, HD, Both, Event SD, Event HD, SD + Event HD) và vào **Camera & Ghi hình → Sự kiện & Ảnh chụp** để quản lý nguồn sự kiện / chụp ảnh sự kiện. Chọn **+ Add source**, đặt tên, provider, mapping và thời gian post-recording, lưu rồi quay lại **Chế độ ghi → SD + Event HD → Apply**. So sánh REC SD trước, trong và sau sự kiện. Khi HD đã đóng segment, chọn **Xem lại → Timeline & Phát lại → HD** và mở clip mới. `READY` cho biết nguồn sẵn sàng, `REC` cần bằng chứng segment mới, `FB` báo fallback.

| Provider | Cấu hình thử và cách kiểm tra |
|---|---|
| ISAPI | Origin HTTPS của DVR, tài khoản được phép đọc sự kiện, `cam01=1`. Kiểm tra motion, lịch và Notify Surveillance Center ở DVR. |
| ONVIF PullPoint | Endpoint device/event service, topic và boolean item phù hợp với camera. Một camera có thể dùng `cam01=*`. Với nhiều camera điền source token từng camera. |
| Software Motion | Dùng một luồng SD, mapping `cam01=SD`. Bật Event Mode rồi quan sát MOT và tải CPU. Có tối đa hai worker đồng thời trên host. |
| HA WebSocket | Nhập origin HA và token trong form riêng. Lưu, mở Edit khi đã kết nối và map `cam01=binary_sensor.motion`. Đổi trạng thái entity thử. |
| MQTT Event Provider | Nhập `mqtt://broker.example.invalid:1883`, tài khoản, payload ON/OFF và `cam01=lab/motion`. Nguồn phát gửi trạng thái định kỳ, kể cả lúc idle. Retained bị bỏ qua. |
| Webhook | Tạo token trong form, map `cam01=event`. Sender trong LAN/VPN gửi heartbeat và state có timestamp, ID theo hợp đồng webhook. |
| Manual | Map `cam01=manual`, chọn Event Mode, dùng **Manual start/stop** trên camera lab để tạo một sự kiện. |

Xem mẫu payload/heartbeat ở [phần Event Provider](../README.md#126-home-assistant-websocket-không-cần-ha-cài-trên-ha1). Muốn dừng ghi HD do sự kiện, chuyển camera sang **SD** rồi tắt nguồn nếu các camera khác không cần nó. Tắt nguồn trong khi vẫn ở Event Mode có thể kích hoạt ghi SD dự phòng.

**Event Snapshot** mặc định tắt. Vào **Camera & Ghi hình → Nguồn sự kiện → Ảnh sự kiện**, bật chụp ảnh, đặt số ngày và MiB rồi lưu. **Chụp sau (giây)** nhận giá trị 0–120, tính từ khi sự kiện bắt đầu. Mặc định 0 giữ thời điểm chụp như trước. Ảnh nằm trên ổ ghi. Viewer mở **Xem lại → Thư viện sự kiện**, chọn camera và khoảng tối đa 24 giờ. Gallery ưu tiên clip HD giao thời điểm sự kiện, sau đó SD. Nếu clip còn mở hoặc đã bị dọn, hãy kiểm tra timeline. Tắt tùy chọn chụp để ngừng tạo ảnh mới.

## Playback và bản ghi đầu tiên

Trong **Xem lại → Timeline & Phát lại**, chọn camera, ngày và SD/HD. Chọn đoạn đã hoàn thành trên timeline. **Play HLS** phát được nhiều đoạn; **MP4 Range** mở segment gốc. **Auto** ưu tiên HD đang phủ thời điểm và dùng SD khi cần. Mở **Tùy chọn phát lại** để đổi khoảng xem hoặc bỏ qua khoảng trống. Thử tải file gốc rồi mở một đoạn giữa file. Với iPhone, thử HLS hoặc tải MP4 + AAC. Chuyển mã audio giữ nguyên codec video. Kiểm tra SD H.264 nếu thiết bị không giải mã được HD. **Stop** dừng player.

## Ổ ghi, Storage Guard và retention

Admin mở **Lưu trữ & Sao lưu → Ổ ghi** (hoặc liên kết **Quota / Storage Guard** trong tab **Sao lưu**). Kiểm tra đường dẫn, dung lượng trống, Storage Guard, ước tính thời gian lưu và đặt quota tổng/từng camera hoặc mở hộp thoại **Xóa bản ghi…**. Quota riêng bằng 0 dùng giới hạn tổng. Hạ quota có thể làm cleanup xóa clip cũ. Khi mất mount, khôi phục đúng ổ trước khi chạy lại dịch vụ. Standalone dùng mount do installer chọn. Compose bind thư mục đã có vào `/recordings`. App dùng `/media/mini-nvr` hoặc Media riêng do Supervisor gắn, ví dụ `recording_storage: camera`. [Ổ Media của App](HOME-ASSISTANT.md)

Trong **Lưu trữ & Sao lưu → Retention & Backup**, chọn **Retention → Đọc cấu hình** để quản lý tuổi, dung lượng và dung lượng trống theo camera/loại. Ví dụ `{"autoRetention":false,"retention":[{"camera":"cam01","type":"sd","days":14}]}`. Dùng `event_hd` cho HD theo lịch sử sự kiện còn lưu. Lưu, chạy **Retention dry-run**, đọc lý do và file được bảo vệ. Chỉ **Gắn retention với kho hiện tại** sau khi xác nhận đúng mount. **Áp dụng retention** có thể xóa ngay. Để ngừng lịch riêng, lưu `autoRetention:false`; quota và chính sách MediaMTX vẫn có hiệu lực.

## Đích sao lưu video

Trong **Lưu trữ & Sao lưu → Đích sao lưu**, mở từng đích đã lưu hoặc chọn **Thêm đích sao lưu**, và mở **Lưu trữ & Sao lưu → Lịch sử tác vụ** để theo dõi hàng đợi, tiến độ, dọn lịch sử đã kết thúc hoặc dọn tác vụ mất đích. Các đích NAS/S3 cũ hiện trong cùng danh sách. [Hướng dẫn sao lưu nhiều đích và phát từ xa](ARCHIVE-STORAGE.vi.md) · [Tạo OAuth client cho Google Drive](ARCHIVE-STORAGE.vi.md#tạo-oauth-client-trong-google-cloud)

### NAS/S3 trên bản v2.9.8

Ở **Lưu trữ & Sao lưu → Đích sao lưu**, mở NAS hoặc S3, bấm **Đọc cấu hình**, chọn đích mới hoặc ID đã lưu. Đổi đích giữ kho ghi hiện tại và clip cũ tại chỗ. Chỉ bật đích khi muốn sao lưu clip mới đã hoàn tất. Dùng ID riêng khi thay nơi lưu để đối chiếu lịch sử và khôi phục từ đích cũ. Có thể giới hạn camera bằng danh sách ID cách nhau bằng dấu phẩy. Để trống áp dụng cho tất cả camera.

| Đích | Điều kiện và trường cần điền |
|---|---|
| NAS | Mount NFS/SMB trước. Điền ví dụ ID `nas-lab`, mount `/mnt/nvr-archive`, source lấy từ `findmnt -n -o SOURCE --mountpoint /mnt/nvr-archive` trong namespace backend. Standalone dùng mount Linux. Compose cần bind thêm đúng mount vào container. App cần Media mạng mà Supervisor đã map và backend thấy đúng NFS/CIFS source. |
| S3-compatible | Điền ID `objects`, endpoint `https://s3.example.invalid`, bucket đã tạo, region, Access Key và Secret Access Key. Dùng CA tin cậy, quyền kiểm tra bucket và đọc/ghi object. Standalone cần boto3 khi bật S3. Prefix cố định là `mini-nvr/`; key clip là `mini-nvr/<sha256>.mp4`. Giữ trống hai ô khóa khi sửa cùng đích để giữ khóa đã lưu. Nhập lại khóa khi đổi endpoint. |

Lưu với **Bật** bỏ chọn để chuẩn bị đích; **Kiểm tra đích** trên NAS kiểm tra mount, source, quyền ghi bằng tệp thử riêng. Trên S3, nút này kiểm tra truy cập bucket. Bật đích, tạo clip lab mới, mở **Lịch sử tác vụ**, đối chiếu `done`, SHA-256 sau khi đọc lại và mở thử clip khôi phục. Hàng đợi thử lại khi đích lỗi. Sau khi sửa kết nối, dùng **Thử lại** ở job failed. Bỏ chọn **Bật** rồi lưu để dừng đích. Clip trên kho ghi vẫn chịu quota/retention riêng.

Khôi phục một clip ra file mới trong thư mục staging. Trỏ `ARCHIVE_TOOL` đến `$RUNTIME_DIR/backend/nvr_features/archive.py` trên Standalone hoặc `/opt/mini-nvr/nvr_features/archive.py` trong container. `CONFIG` là file `config/advanced.json` của runtime hoặc `/data/config/advanced.json`. Chạy bằng tài khoản có quyền đọc cấu hình trong runtime.

```bash
python3 "$ARCHIVE_TOOL" --config "$CONFIG" restore objects --sha256 "$DIGEST" --output "$STAGE/restored.mp4"
sha256sum "$STAGE/restored.mp4"
ffprobe -v error -show_streams "$STAGE/restored.mp4"
```

## Home Assistant, MQTT và Generic Camera

Admin mở **Tích hợp → Home Assistant · MQTT Discovery**. Dùng cùng broker với HA, prefix `homeassistant`, tài khoản có quyền đọc `homeassistant/status` và publish topic của instance. Ví dụ host `broker.example.invalid`, port `1883`, TLS tắt trong LAN tin cậy. Với TLS, nhập port listener, thường `8883`, bật **TLS** và kiểm tra tên host khớp chứng chỉ. Kiểm tra cổng trước khi lưu. Gạt **Bật Discovery** ở đầu khung, đợi **Đã kết nối** rồi kiểm tra entity REC của camera trong device Mini NVR ở HA. Đổi theme, F5 rồi mở lại form để kiểm tra host và username. Ô password trống và có chỉ báo khi mật khẩu đã lưu. Nhập mật khẩu mới để thay hoặc chọn **Xóa mật khẩu** để xóa, rồi bấm **Lưu cấu hình** cạnh ô mật khẩu.

Nếu Offline, kiểm tra DNS từ runtime, port, CA, ACL và tài khoản broker. Để tắt hoặc đổi listener, gạt **Bật Discovery** sang tắt, để broker cũ hoạt động đến khi dọn xong và báo **Đã tắt** rồi mới sửa host/port/TLS. Giữ installation ID khi chuyển máy và dừng instance cũ. MQTT Event Provider trong **Camera & Ghi hình → Sự kiện & Ảnh chụp** nhận dữ liệu độc lập. [Entity và automation](INTEGRATIONS.md)

Để thêm **Generic Camera** trong HA cần quyền thêm integration và listener trực tiếp có Basic Auth. Điền Still Image URL `http://<nvr-host>:8088/nvr/snapshot/cam01.jpg` và Stream Source `http://<nvr-host>:8088/live/cam01/index.m3u8` trên mạng tin cậy hoặc dùng origin HTTPS có xác thực. Nhập tài khoản Viewer ở trường xác thực. Compose mặc định bind loopback. App cần bật direct web và map cổng LAN riêng. URL phiên Ingress không áp dụng cho Generic Camera. Kiểm tra ảnh và live trong HA; gỡ entry Generic Camera khi muốn dừng.

## Notification Center, Diagnostics và khôi phục

- **Tích hợp → Thông báo → Notification Center → Đọc cấu hình**. Admin có thể gửi cảnh báo qua webhook hoặc ntfy. Ví dụ tối thiểu `{"notifications":{"lab":{"kind":"webhook","enabled":false,"url":"https://alerts.example.invalid/nvr","types":["offline","recovery"],"cooldown":120}}}`. Thay URL bằng đích lab, bật và lưu. Bấm **Lịch sử tác vụ**, chọn đích, **Kiểm tra đích**, kiểm tra đầu nhận và hàng đợi. Khi nhận lỗi, kiểm tra HTTPS/CA và token. Giữ ID, đổi `enabled` về false để dừng gửi. Lịch sử và các rule khác vẫn truy cập được.
- **Hệ thống → Chẩn đoán → Diagnostics 1.2 → Chạy Quick**. Đối chiếu mount, Storage Guard, path SD/HD và segment mới. OnDemand IDLE có thể bình thường. Standalone có CLI `bash "$RUNTIME_DIR/status.sh" --project-dir "$RUNTIME_DIR" --stdout-only`. Container/App dùng báo cáo theo profile. Deep có thể đánh thức camera. Che token, mật khẩu, URL RTSP và địa chỉ riêng trước khi chia sẻ.
- **Lưu trữ & Sao lưu → Retention & Backup → Backup & Restore** trao đổi cấu hình camera đã mã hóa. Snapshot Standalone phục hồi phiên bản và cấu hình; Supervisor backup chỉ App giữ `/data`; cả hai cần bản sao video riêng. Xem lệnh tạo/list/rollback snapshot, backup volume Compose và restore App trong [hướng dẫn cài đặt](USER-GUIDE.vi.md). Sau restore kiểm tra mount, provider, REC SD và một clip HD mới. Muốn phục hồi clip cũ, gắn lại kho video đã kiểm định.
