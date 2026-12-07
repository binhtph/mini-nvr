# Camera Wizard, Event Gallery and advanced operations

## Camera and events / Camera và sự kiện

**EN** Sign in as Admin. In Configuration → Camera → ONVIF Camera Wizard, load the LAN interfaces, select one and press Discover. One WS-Discovery probe stays on the selected IPv4 subnet. For a bridged container, enter the device's private IPv4 ONVIF URL manually. Use a camera account, test the SD/HD profiles, review their resolutions and enter a label. Save in OFF mode, then test Live and assign a recording mode. Event Gallery filters the provider history for one camera and up to 24 hours. It offers an overlapping HD clip first, then SD fallback. Pending or expired clips have no play button. Opt in to event stills and set retention days and MiB in the same panel. Stills share the recording mount; the App-only Supervisor backup excludes them.

**VI** Đăng nhập Admin. Mở Configuration → Camera → ONVIF Camera Wizard, lấy danh sách giao diện LAN, chọn một giao diện và bấm Tìm camera ONVIF. Một gói WS-Discovery được gửi qua giao diện đã chọn. Khi multicast bị chặn ở Docker bridge, nhập URL ONVIF IPv4 riêng của camera. Điền tài khoản camera, kiểm tra hai profile, đối chiếu độ phân giải và nhập tên. Lưu camera ở OFF, mở Live rồi chọn mode ghi. Trong Event Gallery, lọc một camera, nguồn sự kiện và khoảng tối đa 24 giờ. Gallery ưu tiên clip HD giao với thời gian sự kiện, sau đó SD fallback; khi clip chưa sẵn sàng hoặc hết hạn sẽ hiển thị trạng thái. Bật chụp ảnh và đặt số ngày/MiB theo nhu cầu. Ảnh nằm trên mount video và nằm ngoài backup Supervisor chỉ chọn App.

## Operator configuration / Cấu hình quản trị

Admin opens Configuration → Advanced for notification rules or Storage & Backup for NAS, S3 and retention. Load and save the relevant section. The example below shows the complete **on-disk** schema. Each web editor accepts only its own fields. [English feature guide](FEATURES.en.md)

Admin mở Cấu hình → Nâng cao để sửa thông báo và Lưu trữ & sao lưu để sửa NAS, S3 hoặc retention. Đọc và lưu từng mục. Ví dụ dưới đây là schema đầy đủ của **tệp trên đĩa**. Mỗi form Web chỉ nhận phần tương ứng. [Hướng dẫn tiếng Việt](FEATURES.vi.md)

Place `advanced.json` in the backend state directory (`config/` in the Standalone runtime, `/data/config/` in the two images). Create with mode 0600 under the service account. Edit a private temporary file, validate with `python3 -m json.tool` directing output to /dev/null, then rename atomically. Reload takes about ten seconds. The following examples use reserved names and inactive targets. Choose a dedicated writable recording mount. Keep credentials in your private deployment configuration and encrypted backups.

Đặt `advanced.json` trong thư mục state của backend (Standalone dùng `config/` của runtime, hai image dùng `/data/config/`). Tạo tệp quyền 0600 thuộc tài khoản dịch vụ. Sửa bản tạm riêng, kiểm tra bằng `python3 -m json.tool FILE >/dev/null` rồi đổi tên nguyên tử; backend đọc lại khoảng mười giây sau. Dùng mount video riêng, giữ credential trong cấu hình triển khai và backup mã hóa.

```json
{
  "notifications": {
    "ops": {"kind":"webhook","enabled":false,"url":"https://alerts.example.invalid/nvr","types":["offline","recovery","event","storage_near_full","storage_error","backup_error"],"cameras":["cam01"],"cooldown":120},
    "phone": {"kind":"ntfy","enabled":false,"url":"https://ntfy.example.invalid/private-topic","token":"","types":["event","backup_error"],"cooldown":60}
  },
  "archives": {
    "nas": {"kind":"nas","enabled":false,"mount":"/mnt/nvr-archive","source":"nas.example.invalid:/exports/nvr","cameras":["cam01"]},
    "objects": {"kind":"s3","enabled":false,"endpoint":"https://s3.example.invalid","bucket":"nvr","region":"us-east-1","accessKey":"","secretKey":""}
  },
  "autoRetention": false,
  "retention": [{"camera":"cam01","type":"sd","days":14,"gib":8,"freeGiB":3},{"camera":"cam01","type":"event_hd","days":7,"gib":4}]
}
```

**EN** Mount the NFS export or SMB share before enabling NAS. Use the exact source from `findmnt -n -o SOURCE --mountpoint /mnt/nvr-archive` as seen inside the backend namespace. A container needs that mount passed through to it. HA App supports only locations its manifest and Supervisor expose. S3 requires HTTPS with a trusted certificate, an existing private bucket and list/get/put permission. Standalone can install python3-boto3 when enabling S3. Start with notifications only. Open Configuration → Advanced → Job history for alerts, or Storage & Backup → Job history for video, choose an enabled target and test it. Retry a failed job from its row. Webhook sends JSON, ntfy sends a short text message. Retries can redeliver an HTTP notification if the receiver accepts it before a connection breaks.

**VI** Mount NFS/SMB trước khi bật NAS. Dùng đúng SOURCE mà backend thấy qua `findmnt`; container cần được map mount này. App HA chỉ dùng được mount Supervisor và manifest cho phép. S3 cần HTTPS có CA tin cậy, bucket đã tạo và quyền list/get/put. Cài python3-boto3 trên Standalone khi dùng S3. Mở Cấu hình → Nâng cao (thông báo) hoặc Lưu trữ & sao lưu (video), đọc lịch sử, chọn đích đã bật và gửi thử. Có thể thử lại tác vụ lỗi. Webhook gửi JSON, ntfy gửi văn bản. Nếu đích đã nhận trước khi mất kết nối, thông báo có thể tới lại.

**Retention.** Start with Retention dry-run. Review identifiers, reasons and protected clips. Apply runs the same planner again under the cleanup lock. Enable automatic runs explicitly with `autoRetention`. Event HD classification uses available event history (up to seven days). Global quotas still apply. Prepared Standalone runtimes enforce their saved age in Mini NVR cleanup. Chạy dry-run, xem lý do từng clip và những clip đang bảo vệ trước khi bấm Áp dụng retention. Chọn `autoRetention` mới chạy tự động. Phân loại EVENT HD cần lịch sử sự kiện còn giữ. Hệ thống vẫn áp dụng quota tổng. Trên Standalone đã chuẩn bị, cleanup Mini NVR áp dụng giới hạn tuổi đã lưu. [Required backups EN](ARCHIVE-STORAGE.en.md) · [Sao lưu bắt buộc VI](ARCHIVE-STORAGE.vi.md)

Before applying deletion, select **Bind retention to this volume** on the intended recording mount. The volume marker and the copy in the backend state must match. Khi thay ổ, kiểm tra mount mới, chạy dry-run và bấm **Gắn retention với kho hiện tại** để cho phép áp dụng quy tắc lên đúng ổ.

**Legacy archive restore / Khôi phục video từ đích cũ.** The queue starts with newly completed clips after enabling a backend. History shows the SHA-256 after the remote copy is read back. A restore verifies the downloaded bytes and creates a new file. Choose a separate staging directory and play that file with a media player. Hàng đợi lấy clip mới sau khi bật đích. Chỉ báo hoàn tất sau khi đọc lại và đối chiếu SHA-256. Lấy digest ở lịch sử, khôi phục ra tệp mới tại thư mục staging rồi mở bằng trình phát. [Phát lại và sao lưu nhiều đích VI](ARCHIVE-STORAGE.vi.md) · [Remote playback and multi-destination backup EN](ARCHIVE-STORAGE.en.md)

```bash
python3 /path/to/nvr_features/archive.py --config /path/to/config/advanced.json test nas
python3 /path/to/nvr_features/archive.py --config /path/to/config/advanced.json restore nas --sha256 "$DIGEST" --output /path/to/staging/restored.mp4
ffprobe -v error -show_streams /path/to/staging/restored.mp4
```

For S3 use the configured backend name (e.g. `objects`). On Standalone the script is under `backend/nvr_features/`; in the images it is under `/opt/mini-nvr/nvr_features/`. Trong App/Docker chạy lệnh trong container với đích staging có quyền ghi. Sao lưu clip riêng với snapshot cấu hình và backup chỉ App của Supervisor.
