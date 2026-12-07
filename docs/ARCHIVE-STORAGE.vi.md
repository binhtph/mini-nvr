# Sao lưu video nhiều đích và phát lại từ xa

Đăng nhập **Mini NVR Admin**, mở **Cấu hình → Lưu trữ & sao lưu → Đích sao lưu video** và bấm **Đọc danh sách đích**. Thêm từng đích với tên riêng. Lưu khi **Sao lưu video mới** còn tắt, kiểm tra kết nối, rồi bật sao lưu. Bỏ trống bộ lọc camera hoặc loại clip để chọn tất cả. Đích mới nhận các segment hoàn tất từ khi bật. Dùng **Sao lưu bản ghi hiện có** để xem trước theo camera và khoảng giờ rồi xác nhận backfill.

| Đích | Cài đặt |
|---|---|
| NAS mount | Đưa mount NFS/SMB vào namespace của backend. Điền điểm mount và đúng `SOURCE` của `findmnt`. Docker cần bind mount riêng. HA App dùng kho mà Supervisor và manifest đã cấp. |
| SMB 3 | Điền host, cổng, share, thư mục con đã tạo, tài khoản và domain nếu cần. Share cần hỗ trợ mã hóa SMB 3 và tài khoản cần có quyền phù hợp trên thư mục dành riêng. |
| S3-compatible | Dùng endpoint HTTPS, region, bucket đã tạo và prefix riêng. Nhập access key, secret key và session token nếu có. Chọn Path, Virtual host hoặc Auto theo dịch vụ. CA riêng phải có ở đường dẫn mà backend đọc được. Cấp quyền ListBucket trên prefix, GetObject và PutObject. Cấp quyền xóa tương ứng chỉ nếu dùng chức năng xóa. |
| Google Drive | Chuẩn bị OAuth như bên dưới. Cấp quyền cho riêng các file ứng dụng có thể truy cập bằng `drive.file`. |

### Google Drive tự vận hành

1. Bật Drive API trong Google Cloud, cấu hình consent và tạo OAuth client kiểu **Web application**. Nhập redirect URI tuyệt đối với đúng host, HTTPS, cổng và prefix truy cập. Ví dụ `https://nvr.example.invalid/nvr/archive/oauth`. Với HA Ingress, dùng URL truy cập ổn định thực sự chuyển được callback về đúng backend. Nếu URL Ingress theo phiên thay đổi, dùng một hostname HTTPS qua reverse proxy có xác thực cho OAuth và tiếp tục xem video qua Ingress. Với máy headless, mở cùng hostname này từ trình duyệt của người quản trị.
2. Điền client ID, client secret và redirect URI trong form. Để trống folder ID khi muốn tạo thư mục mới. Folder ID có sẵn chỉ dùng được nếu OAuth client đã có quyền `drive.file` đối với thư mục đó.
3. Bấm **Kết nối Google Drive**, mở liên kết Google trong cùng trình duyệt đã đăng nhập Admin và cấp quyền offline. Quay lại Mini NVR và đọc lại danh sách để xem tài khoản và thư mục. Dùng cùng tài khoản khi reconnect. Muốn chuyển sang tài khoản khác, thêm đích mới. Token bị thu hồi thì kết nối lại. Việc thu hồi quyền toàn tài khoản thực hiện riêng trong tài khoản Google và ảnh hưởng các đích dùng cùng OAuth client. [Google OAuth cho ứng dụng web](https://developers.google.com/identity/protocols/oauth2/web-server)

Docker/App có thư viện cần thiết trong image. Trên Standalone, Google Drive cần `python3-google-auth-oauthlib`, xóa S3 có điều kiện cần boto3/botocore `1.39.0` trở lên, SMB trực tiếp cần `smbprotocol==1.17.0` và `pyspnego==0.12.0` trên Python của backend. Nếu cài wheel vào thư mục riêng cho Standalone, đặt `PYTHONPATH` đến thư mục root quản lý trong systemd drop-in của `mini-nvr.service`. Áp dụng dependency trong cửa sổ bảo trì đã duyệt. Khi chưa có thư viện, provider tương ứng không xuất hiện trong form.

### Dung lượng, phát lại và xóa

- Footer và Hệ thống đọc dữ liệu cache. Dung lượng tài khoản Drive, filesystem NAS hoặc share SMB được hiển thị riêng với số byte Mini NVR quản lý, quota ứng dụng và pending. S3 không báo được tổng dung lượng hay dung lượng còn trống của bucket. Số liệu cũ được đánh dấu. Chọn đích ở footer để mở thẻ tương ứng.
- Trong **Phát lại**, chọn **Nguồn phát lại**, camera và khoảng giờ. **Auto** ưu tiên local khi có bản ghi và dùng bản sao đã xác minh cho clip chỉ còn trên remote. Dùng **MP4 Range** để phát một segment, seek hoặc tải MP4 gốc. Nguồn chỉ định báo lỗi nếu không đọc được. Trình duyệt cần codec phù hợp. Với clip local, vẫn dùng được HLS và chế độ tương thích cũ.
- **Tạm dừng sao lưu** giữ khả năng phát lại. **Ngắt sử dụng** loại quyền truy cập của đích. **Gỡ cấu hình đích** giữ video remote và lịch sử đã có trong SQLite. Ba thao tác này không xóa video. Đổi tên hoặc xoay khóa cùng kho giữ định danh kho. Dùng đích mới khi chuyển kho để theo dõi riêng.
- Tuổi và quota được cấu hình riêng theo đích. Chọn rõ chế độ xóa trước khi bật tự dọn. Khi xóa thủ công, xem trước tên đích, camera, khoảng giờ và số file. Tối đa 500 bản sao mỗi lượt. Drive Trash vẫn có thể chiếm quota. S3 có versioning có thể giữ các version cũ dù đã đặt delete marker. Khi SDK không hỗ trợ xóa có điều kiện và không có version ID cố định, hệ thống từ chối xóa. Object Lock vẫn được tôn trọng.
- Video, snapshot cấu hình Standalone và backup chỉ App của Supervisor có vòng đời riêng. Sao lưu kho video bằng chính sách riêng. Giữ bản sao cấu hình và SQLite cần thiết. Tệp credential chỉ dành cho backend và cần được bảo vệ như secret khi sao lưu toàn runtime. Luồng phát Range đi trực tiếp qua backend, không ghi cache video vào `/data`.

### Giữ bản local đến khi sao lưu đủ đích

Kết nối và bật sao lưu, rồi chọn **Đích sao lưu bắt buộc**. Chính sách áp dụng cho clip cũ và mới trong phạm vi. Chuẩn SD có thể chọn riêng. Với luồng HD, chọn cả HD lẫn EVENT HD vì lịch sử sự kiện cũ có thể đã hết hạn. Clip chưa đủ bằng chứng vẫn được giữ khi hết tuổi hoặc quá quota. Storage Guard có thể dừng ghi nếu phần dung lượng an toàn đã cạn. Tạm dừng hoặc ngắt kết nối giữ điều kiện bảo vệ. Phạm vi và định danh kho được khóa sau khi bật. Video legacy không thể backup bằng adapter hiện tại, ví dụ `.ts`, vẫn được giữ nếu nằm trong phạm vi này.

Docker, Home Assistant App và Standalone cài mới dùng MediaMTX `recordDeleteAfter: 0s`. Với Standalone nâng cấp từ bản có xóa native, chạy `sudo python3 prepare-archive-retention.py --project-dir /path/to/runtime` từ checkout để xem trước. Trong cửa sổ bảo trì của máy cần chuẩn bị, dừng MediaMTX bằng `docker compose stop mediamtx` trong thư mục runtime, chạy lại lệnh thêm `--apply`, rồi chạy `docker compose up -d --force-recreate mediamtx` tại runtime. Script giữ bản cấu hình cũ trong `backups/`. Nếu có tuổi xóa theo từng path hoặc override tuổi trong Compose, chuẩn hóa cấu hình trước. Mini NVR kiểm tra cấu hình trên đĩa và Control API trước khi bật đích bắt buộc.

Xem báo cáo test cho trạng thái Drive thật, NAS và S3. Phát từ remote dùng MP4 Range theo segment. Tái dựng catalog từ kho remote và bộ nhớ đệm remux vẫn chưa có.

### Kiểm tra trên lab

1. Dùng camera RTSP tổng hợp và kho thử riêng. Với NAS đã mount, chạy `findmnt -n -o TARGET,SOURCE,FSTYPE,OPTIONS -T /mnt/nvr-lab` trong cùng namespace của backend. Trên HAOS, thêm Network Storage loại **Media** trong Home Assistant rồi chọn đúng đường dẫn đã map vào App. Chỉ thử mất mount hoặc chế độ chỉ đọc trên kho lab.
2. Thêm ba đích, tắt tự dọn và bật sao lưu. Ghi ít nhất hai segment. Chờ segment cũ hoàn tất và kiểm tra **Hệ thống** hiện từng đích, số byte NVR và không còn pending cho clip. Trên Drive, kiểm tra account và folder sau consent, rồi xác minh một lần tải lên nữa sau khi khởi động lại App.
3. Chọn từng đích trong **Phát lại**, mở **MP4 Range**, tua và tải segment. Trên HAOS, thực hiện qua Ingress. Trong DevTools kiểm tra `206` khi trình duyệt gửi `Range`, đích thực tế qua `X-NVR-Source` và video tiếp tục chạy sau khi tua. Thử lại sau khi bỏ riêng bản local cũ của fixture để xác nhận timeline còn clip.
4. Đăng nhập Admin và dùng **Xem trước xóa bản sao** cho một camera và khoảng giờ hẹp. Xác minh đúng một đích thay đổi. Giữ một đích khác để kiểm tra Auto fallback. Với backup chỉ App, restore vào HAOS lab sạch, xác minh lại catalog và credential reference. Hai lần thử phải dùng kho lab, vì dữ liệu của kho remote nằm ngoài backup chỉ App.
