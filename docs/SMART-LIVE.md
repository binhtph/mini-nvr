# Smart Live

**VI** Chọn SD hoặc HD rồi chọn giao thức ngay cạnh. HLS là mặc định cho các máy đang chạy. Auto thử WebRTC qua WHEP, chờ kết nối ICE, rồi chờ khung hình đã giải mã và thời gian phát tiến. WHEP có tối đa 14 giây. ICE và khung hình đầu tiên có tối đa 12 giây cho mỗi bước. Khi một bước lỗi, Auto đóng phiên và chuyển HLS một lần. Nếu đang phát rồi đứng hình 8 giây, Auto cũng chuyển sang HLS. WebRTC ép buộc hiển thị lỗi để chẩn đoán. Smart Audio dùng đường HLS/AAC có sẵn khi người xem bấm nút. Ghi hình giữ codec gốc.

**EN** Choose SD or HD and select a transport beside it. HLS is the default. Auto tries WHEP, waits for ICE to connect, then waits for decoded frames and an advancing media clock. WHEP has up to 14 seconds, then ICE and the first advancing frames have up to 12 seconds each. A failed step releases the session and switches to HLS once. A stall after playback starts uses an eight-second timeout. Forced WebRTC shows the failure. Smart Audio switches to the existing HLS/AAC path on request. Recordings retain their original codec.

## Standalone trên LAN/VPN

**VI** Từ checkout, chuẩn bị override cho IP của **máy chạy Mini NVR** trên LAN hoặc VPN mà trình duyệt dùng. Script chỉ kiểm tra và tạo tệp, có thể chạy trước cửa sổ bảo trì. Nó giữ cấu hình MediaMTX hiện có và yêu cầu xem lại nếu runtime đã có override khác.

**EN** From the checkout, stage the override using the **Mini NVR host's** private LAN or VPN address that the browser can reach. The script validates and writes the override. It preserves the existing MediaMTX settings and stops if the runtime already has a different override.

Đặt `RUNTIME_DIR` thành runtime đã cài và `NVR_LAN_IP` thành IP đã chọn của máy chạy Mini NVR. Set `RUNTIME_DIR` to the installed runtime and `NVR_LAN_IP` to the selected address of that host.

```bash
ip -br -4 address show up
sudo python3 standalone-webrtc.py --project-dir "$RUNTIME_DIR" --lan-ip "$NVR_LAN_IP"
```

**VI** Trong cửa sổ bảo trì, áp dụng bằng lệnh dưới. MediaMTX có thể được tạo lại, khiến live và ghi hình gián đoạn trong lúc kết nối lại. Nginx chuyển signaling tới loopback 8889. Trình duyệt phải đến được UDP 8189 trên IP đã chọn. Thử một luồng SD H.264 trước và kiểm tra nhãn WebRTC OK.

**EN** Apply during maintenance. Recreating MediaMTX can interrupt live viewing and recording while sources reconnect. Nginx proxies signaling to loopback port 8889. The browser must reach UDP 8189 on the selected address. Start with an H.264 SD stream and wait for the WebRTC OK label.

```bash
cd "$RUNTIME_DIR"
sudo docker compose -f docker-compose.yml -f docker-compose.override.yml up -d --no-deps mediamtx
```

Để bỏ cấu hình này, lưu `docker-compose.override.yml` vào thư mục backup riêng rồi chạy lệnh trên với riêng `-f docker-compose.yml` trong cửa sổ bảo trì. To roll back the override, move it into a private backup directory and recreate MediaMTX with only the base Compose file during maintenance.

**Audio thông minh / Smart Audio.** AUD xám khi luồng có track âm thanh và chưa phát tiếng, xanh khi đang phát tiếng, và ẩn với luồng chỉ có video. Rê chuột lên AUD để xem codec nguồn của luồng SD hoặc HD đang xem. Khi phiên AAC mất, Mini NVR mở lại cùng luồng và giữ âm lượng cùng trạng thái tắt tiếng. Nếu RTSP chưa sẵn sàng, Mini NVR thử lại trong giới hạn 20 giây. Nếu phiên mới tiếp tục chạy qua lần keepalive tiếp theo, một sự cố sau đó có thể được khôi phục riêng. Trình duyệt có thể yêu cầu bấm biểu tượng loa để phát tiếng lại.

AUD is gray when an audio track is detected but silent, green during audio playback, and hidden on video-only streams. Hover over AUD to see the selected SD or HD stream's source codec. If the AAC relay is lost, Mini NVR reopens the same stream with the previous volume and mute state. It retries for up to 20 seconds while RTSP is unavailable. A successful keepalive on the new relay allows another recovery if the source drops again. The browser may require unmuting the player.

**Compose / HA** Image phục vụ signaling qua proxy có xác thực ở `rtc/<path>/whep`. Trình duyệt phải đến được địa chỉ/port ICE mà MediaMTX quảng bá. Ingress chỉ chuyển HTTP signaling. Configure ICE candidates and a reachable private media port on your LAN/VPN or use HLS. The default Compose manifest publishes only the HTTP listener to loopback. For H.265, AAC and G.711, browser and device support varies. Check the actual result printed beside the camera. [MediaMTX browser playback](https://mediamtx.org/docs/read/web-browsers)
