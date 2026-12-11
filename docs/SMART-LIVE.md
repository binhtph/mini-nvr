# Smart Live

Trong **Trực tiếp → Bộ lọc nâng cao**, dùng **Hiện thông tin camera** để hiện hoặc ẩn tên, trạng thái luồng và các nhãn SD, HD, REC, sự kiện và audio trên từng ô, kể cả khi xem toàn màn hình. Lựa chọn được lưu trên trình duyệt và áp dụng ngay cho video đang phát. Dùng **Hiện nút điều khiển camera** để bật hoặc tắt riêng các nút Phóng to, Kết nối lại và Nhật ký. Khi bật, các nút xuất hiện lúc rê chuột, lấy tiêu điểm bằng bàn phím hoặc dùng màn hình cảm ứng. Trình duyệt lưu hai lựa chọn riêng.

In **Live View → Advanced filters**, use **Show camera information** to toggle the camera name, stream status and the SD, HD, recording, event and audio labels on each tile, including in full screen. The browser remembers the setting and applies it to the currently playing video. Use **Show camera controls** to toggle Expand, Reconnect and Logs independently. When enabled, these controls appear on hover, on keyboard focus and on touchscreens. The browser remembers each preference separately.

**VI** Chọn SD hoặc HD rồi chọn giao thức ngay cạnh. Standalone mặc định HLS. Docker và Home Assistant App mặc định Auto nếu trình duyệt chưa lưu lựa chọn. Auto thử WebRTC qua WHEP, chờ kết nối ICE, rồi chờ khung hình đã giải mã và thời gian phát tiến. WHEP có tối đa 14 giây. ICE và khung hình đầu tiên có tối đa 12 giây cho mỗi bước. Khi một bước lỗi, Auto đóng phiên và chuyển HLS một lần. Nếu đang phát rồi đứng hình 8 giây, Auto cũng chuyển sang HLS. WebRTC ép buộc hiển thị lỗi để chẩn đoán. Smart Audio dùng đường HLS/AAC có sẵn khi người xem bấm nút. Ghi hình giữ codec gốc.

**EN** Choose SD or HD and select a transport beside it. Standalone defaults to HLS. Docker and Home Assistant App default to Auto when the browser has no saved choice. Auto tries WHEP, waits for ICE to connect, then waits for decoded frames and an advancing media clock. WHEP has up to 14 seconds, then ICE and the first advancing frames have up to 12 seconds each. A failed step releases the session and switches to HLS once. A stall after playback starts uses an eight-second timeout. Forced WebRTC shows the failure. Smart Audio switches to the existing HLS/AAC path on request. Recordings retain their original codec.

## Standalone trên LAN/VPN

**VI** Từ checkout, chuẩn bị override cho IP của **máy chạy Mini NVR** trên LAN hoặc VPN mà trình duyệt dùng. Script chỉ kiểm tra và tạo tệp, có thể chạy trước cửa sổ bảo trì. Nó giữ cấu hình MediaMTX hiện có và yêu cầu xem lại nếu runtime đã có override khác.

**EN** From the checkout, stage the override using the **Mini NVR host's** private LAN or VPN address that the browser can reach. The script validates and writes the override. It preserves the existing MediaMTX settings and stops if the runtime already has a different override.

Đặt `RUNTIME_DIR` thành runtime đã cài và `NVR_LAN_IP` thành IP đã chọn của máy chạy Mini NVR. Set `RUNTIME_DIR` to the installed runtime and `NVR_LAN_IP` to the selected address of that host.

```bash
ip -br -4 address show up
sudo python3 standalone-webrtc.py --project-dir "$RUNTIME_DIR" --lan-ip "$NVR_LAN_IP"
```

**VI** Lệnh trên dùng sau khi chạy `fresh-install.sh`, từ thư mục source hoặc ZIP đã giải nén. Khi xem từ cả LAN và VPN, lặp `--lan-ip` với IP thứ hai của máy NVR. Script quảng bá các IP đã chọn và dùng listener UDP chung `:8189`. Giới hạn UDP 8189 trong LAN/VPN bằng firewall đang dùng. Nếu đã có override khác, sao lưu và rà soát nội dung trước khi sửa các giá trị WebRTC.

**EN** Run the command from the source or extracted release after `fresh-install.sh`. Repeat `--lan-ip` for each reachable NVR address when viewers use both LAN and VPN. The script advertises the selected addresses and uses the shared UDP listener `:8189`. Restrict that port to the intended networks. Back up and review any existing custom override before editing its WebRTC settings.

**VI** Trong cửa sổ bảo trì, áp dụng bằng lệnh dưới. MediaMTX có thể được tạo lại, khiến live và ghi hình gián đoạn trong lúc kết nối lại. Nginx chuyển signaling tới loopback 8889. Trình duyệt phải đến được UDP 8189 trên IP đã chọn. Thử một luồng SD H.264 trước và kiểm tra nhãn WebRTC OK.

**EN** Apply during maintenance. Recreating MediaMTX can interrupt live viewing and recording while sources reconnect. Nginx proxies signaling to loopback port 8889. The browser must reach UDP 8189 on the selected address. Start with an H.264 SD stream and wait for the WebRTC OK label.

```bash
cd "$RUNTIME_DIR"
sudo docker compose -f docker-compose.yml -f docker-compose.override.yml up -d --no-deps mediamtx
```

Để bỏ cấu hình này, lưu `docker-compose.override.yml` vào thư mục backup riêng rồi chạy lệnh trên với riêng `-f docker-compose.yml` trong cửa sổ bảo trì. To roll back the override, move it into a private backup directory and recreate MediaMTX with only the base Compose file during maintenance.

**Audio thông minh / Smart Audio.** AUD xám khi luồng có track âm thanh và chưa phát tiếng, xanh khi đang phát tiếng, và ẩn với luồng chỉ có video. Rê chuột lên AUD để xem codec nguồn của luồng SD hoặc HD đang xem. Khi phiên AAC mất, Mini NVR mở lại cùng luồng và giữ âm lượng cùng trạng thái tắt tiếng. Nếu RTSP chưa sẵn sàng, Mini NVR thử lại trong giới hạn 20 giây. Nếu phiên mới tiếp tục chạy qua lần keepalive tiếp theo, một sự cố sau đó có thể được khôi phục riêng. Trình duyệt có thể yêu cầu bấm biểu tượng loa để phát tiếng lại.

AUD is gray when an audio track is detected but silent, green during audio playback, and hidden on video-only streams. Hover over AUD to see the selected SD or HD stream's source codec. If the AAC relay is lost, Mini NVR reopens the same stream with the previous volume and mute state. It retries for up to 20 seconds while RTSP is unavailable. A successful keepalive on the new relay allows another recovery if the source drops again. The browser may require unmuting the player.

**Docker Compose.** Mặc định publish TCP 8088 và UDP 8189 trên loopback. Đặt `NVR_BIND_IP` thành IP LAN/VPN của host để máy khác truy cập. Nếu mở trên nhiều interface, đặt `NVR_BIND_IP=0.0.0.0`, khai báo `NVR_WEBRTC_HOSTS` bằng danh sách IP host phân cách bằng dấu phẩy và giới hạn cổng bằng firewall. Compose defaults to loopback for both listeners. `NVR_BIND_IP` selects the bind address, and `NVR_WEBRTC_HOSTS` overrides advertised IPv4 addresses. Recreate the container after changing these values.

**Home Assistant App.** Supervisor publish UDP 8189. App tự lấy địa chỉ IPv4 đang kết nối của host qua `/network/info`. Điền `webrtc_hosts` bằng danh sách IPv4 phân cách dấu phẩy nếu cần IP VPN cụ thể hoặc địa chỉ khác với kết quả tự dò, rồi khởi động lại App. Ingress chuyển WHEP qua HTTP. Trình duyệt kết nối UDP trực tiếp tới IP được quảng bá. The App publishes UDP 8189 and discovers the host IPv4 addresses from Supervisor. Set `webrtc_hosts` to override discovery, then restart the App. Ingress serves HTTP signaling and the browser sends media traffic directly to the advertised host. [Supervisor API](https://contributors.home-assistant.io/apps/supervisor-api/) · [MediaMTX browser playback](https://mediamtx.org/docs/read/web-browsers)
