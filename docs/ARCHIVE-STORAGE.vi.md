# Sao lưu video nhiều đích và phát lại từ xa

[README](../README.md) · [Mini NVR](USER-GUIDE.vi.md) · [Scripts](SCRIPTS.md)

Đăng nhập **Mini NVR Admin** và mở **Lưu trữ & Sao lưu → Sao lưu**. Danh sách **Đích sao lưu video** tự tải. Mỗi đích đã lưu có một mục xổ xuống với tên và biểu tượng nhà cung cấp. Bấm **+ Thêm đích** để chọn nhà cung cấp và đặt tên. Đích mới mặc định tắt sao lưu. Sau khi lưu, dùng menu ba chấm trên thẻ đích để kiểm tra rồi bật sao lưu. Các đích NAS/S3 từ bản cũ xuất hiện trong cùng danh sách và tiếp tục dùng cấu hình đã lưu.

Mở **Cài đặt** của đích. Dùng **Camera & loại clip** để chọn nguồn và **Chính sách lưu** để đặt quota và cách dọn bản sao. Bỏ trống bộ lọc camera hoặc loại bản ghi để chọn tất cả. Gõ mã hoặc tên để tìm camera. Ước lượng quota dùng dung lượng clip MP4 đã hoàn chỉnh của các camera và loại đã chọn trong 24 giờ qua. Mỗi camera được chọn cần có đủ mẫu. Đích mới nhận các segment hoàn tất từ khi bật.

Thẻ đích hiển thị **Ước tính sao lưu** theo clip gần đây trong phạm vi đã lưu. Số ngày tính theo giới hạn thấp nhất từ quota, tổng dung lượng bản sao Mini NVR và chỗ trống của đích nếu có số liệu mới, và tuổi tối đa khi đã bật tự dọn.

| Đích | Cài đặt |
|---|---|
| NAS mount | Đưa mount NFS/SMB vào namespace của backend. Điền điểm mount và đúng `SOURCE` của `findmnt`. Docker cần bind mount riêng. HA App dùng kho mà Supervisor và manifest đã cấp. |
| SMB 3 | Điền host, cổng, share, thư mục con đã tạo, tài khoản và domain nếu cần. Share cần hỗ trợ mã hóa SMB 3 và tài khoản cần có quyền phù hợp trên thư mục dành riêng. |
| S3-compatible | Dùng endpoint HTTPS, region, bucket đã tạo và prefix riêng. Nhập access key, secret key và session token nếu có. Chọn Path, Virtual host hoặc Auto theo dịch vụ. CA riêng phải có ở đường dẫn mà backend đọc được. Cấp quyền ListBucket trên prefix, GetObject và PutObject. Cấp quyền xóa tương ứng chỉ nếu dùng chức năng xóa. |
| Google Drive | Chuẩn bị OAuth như bên dưới. Cấp quyền cho riêng các file ứng dụng có thể truy cập bằng `drive.file`. |

Trên Standalone, `mini-nvr.service` dùng `ProtectSystem=strict`. Nếu mount NAS nằm ngoài các đường dẫn đã được cấp quyền ghi, thêm riêng mount đó qua `sudo systemctl edit mini-nvr.service`. Ví dụ với mount `/mnt/nvr-archive`:

```ini
[Service]
ReadWritePaths=-/mnt/nvr-archive
```

Áp dụng drop-in và khởi động lại backend trong cửa sổ bảo trì. Kiểm tra đúng mount, nguồn NFS/SMB và quyền ghi trong namespace của dịch vụ trước khi bật sao lưu.

### Google Drive tự vận hành

Nút **Kết nối Google Drive** mở trang đăng nhập và cấp quyền của Google. OAuth client định danh Mini NVR với Google. Quyền truy cập ngoại tuyến cho phép backend tiếp tục sao lưu sau khi trình duyệt đã đóng.

#### Tạo OAuth client trong Google Cloud

1. **Bật Drive API.** Chọn hoặc tạo một project trong Google Cloud Console. Mở **APIs & Services → Library → Google Drive API**, bấm **Enable**. Dùng cùng project ở các bước tiếp theo. [Bật Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com)
2. **Cấu hình màn hình cấp quyền.** Mở **Google Auth Platform → Branding**. Chọn **Get started** nếu đây là lần đầu cấu hình. Điền **App name** (ví dụ `Mini NVR Backup`), chọn **User support email** và nhập **Developer contact information**. Lưu cấu hình. Nếu Google yêu cầu URL ứng dụng hoặc **Authorized domains**, dùng website và tên miền bạn quản lý. [Cấu hình Branding](https://support.google.com/cloud/answer/15549049)
3. **Chọn tài khoản được cấp quyền.** Trong **Audience**, chọn **External** cho Gmail cá nhân hoặc khi tài khoản Drive ở ngoài tổ chức Workspace. Khi app ở **Testing**, vào **Test users → Add users** và thêm địa chỉ Google sẽ đăng nhập Drive. **Internal** giới hạn quyền cho người dùng cùng tổ chức Workspace hoặc Cloud Identity. [Cấu hình Audience](https://support.google.com/cloud/answer/15549945)
4. **Khai báo quyền Drive.** Vào **Data Access → Add or remove scopes**, chọn `https://www.googleapis.com/auth/drive.file` và lưu. Đây là scope Mini NVR sử dụng để tạo file và truy cập các file đã được cấp cho ứng dụng. Google xếp scope này vào nhóm **Non-sensitive**. [Cấu hình scope](https://developers.google.com/workspace/guides/configure-oauth-consent) · [Quyền Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
5. **Tạo client và lưu secret.** Trong **Clients → Create client**, chọn **Web application** và đặt tên. Thêm callback của từng máy ở **Authorized redirect URIs**, theo bảng bên dưới. Bấm **Create** rồi tải **Download JSON** hoặc lưu ngay **Client ID** và **Client secret** vào kho bí mật. Google hiển thị đầy đủ secret khi tạo. Nếu mất secret, tạo secret thay thế và cập nhật các đích dùng client đó. [Tạo OAuth client](https://developers.google.com/workspace/guides/create-credentials) · [Quản lý client secret](https://support.google.com/cloud/answer/15549257)

#### Đăng ký redirect URI cho từng máy

Một OAuth client kiểu Web có thể chứa nhiều URI. Thay các hostname mẫu bằng địa chỉ thực tế mà trình duyệt dùng để mở Mini NVR.

| Môi trường | Ví dụ Authorized redirect URI |
|---|---|
| Standalone qua HTTPS | `https://nvr-standalone.example.net/nvr/archive/oauth` |
| Docker qua HTTPS | `https://nvr-docker.example.net/nvr/archive/oauth` |
| Home Assistant App qua Ingress | `https://ha.example.net:8123/local/mini-nvr-drive-oauth.html` |
| Home Assistant App qua reverse proxy HTTPS | `https://nvr-ha.example.net/nvr/archive/oauth` |
| Lab chạy trên chính máy có trình duyệt | `http://localhost:32770/nvr/archive/oauth` |

Google so khớp scheme, hostname, cổng, đường dẫn, chữ hoa/thường và dấu gạch chéo cuối URI. Dùng HTTPS với hostname hợp lệ. Loopback như `localhost` có ngoại lệ cho HTTP. Khi thêm đích mới, Mini NVR gợi ý callback từ hostname HTTPS hoặc localhost đang mở, gồm cổng và prefix nếu có. Đối chiếu gợi ý với **Authorized redirect URIs** trong Google Cloud. [Quy tắc redirect URI](https://support.google.com/cloud/answer/15549257)

#### Kết nối Google Drive từ HA Ingress

Home Assistant đặt cookie Ingress là `SameSite=Strict`. Khi Google chuyển hướng thẳng vào `/api/hassio_ingress/…/nvr/archive/oauth`, trình duyệt không gửi cookie đó và Supervisor trả **401 Unauthorized**. Trang callback trong `/local/` nhận mã từ Google rồi gửi mã bằng một yêu cầu cùng nguồn về đúng phiên Mini NVR. [Cookie Ingress](https://github.com/home-assistant/frontend/blob/dev/src/data/hassio/ingress.ts)

1. Trong mục Google Drive của Mini NVR mở qua Ingress, bấm **Tải tệp callback Drive** và chép tệp tải về vào thư mục `www` bên trong thư mục cấu hình Home Assistant. Giữ nguyên tên `mini-nvr-drive-oauth.html`. Nếu vừa tạo thư mục `www`, khởi động lại Home Assistant Core để bật `/local/`. Giữ JSON OAuth và mật khẩu ngoài `www`. [Tệp HTML trong source](../deploy/haos/mini-nvr-drive-oauth.html) · [Tệp tĩnh của Home Assistant](https://www.home-assistant.io/integrations/http/#hosting-files)
2. Thêm địa chỉ HTTPS chính xác của trang vào **Authorized redirect URIs** trên OAuth Web client. Giữ cổng nếu có. Ví dụ `https://ha.example.net:8123/local/mini-nvr-drive-oauth.html`. Trong đích Drive đã lưu, thay **URI chuyển hướng OAuth** bằng địa chỉ này và lưu.
3. Mở **Mini NVR** từ thanh bên Home Assistant tại cùng địa chỉ HTTPS. Đăng nhập Mini NVR Admin, giữ tab Home Assistant mở và bấm **Kết nối Google Drive**. Khi cửa sổ cấp quyền hiện **Drive connected**, quay lại Mini NVR và bấm **Làm mới danh sách đích**. Cổng web trực tiếp của Mini NVR có thể để tắt.

#### Kết nối qua cổng web trực tiếp

1. Trong phần **Configuration** của Mini NVR App, bật `direct_web: true`, đặt `viewer_password`, bật cổng host cho `8088/tcp` trong **Network**, rồi lưu và khởi động lại App. [Mini NVR App](INSTALL.vi.md#home-assistant-app)
2. Trỏ reverse proxy HTTPS có xác thực đến cổng trực tiếp đó. Giữ cổng backend trong LAN/VPN và giữ xác thực Viewer. Ví dụ, nếu mở Mini NVR tại `https://nvr-ha.example.net/`, thêm `https://nvr-ha.example.net/nvr/archive/oauth` vào **Authorized redirect URIs** của cùng OAuth client. Dùng URI này cho đích Drive đã lưu. Có thể nhập trực tiếp hoặc tải lại JSON sau khi cập nhật URI trong Google Cloud. [Google OAuth cho ứng dụng web](https://developers.google.com/identity/protocols/oauth2/web-server)
3. Mở Mini NVR qua đúng địa chỉ HTTPS đã đăng ký, đăng nhập Viewer và Mini NVR Admin rồi bấm **Kết nối Google Drive** để bắt đầu lần cấp quyền mới. Khi đã kết nối, có thể quay lại Ingress để dùng Mini NVR. Mỗi máy cấp quyền riêng, kể cả khi dùng chung client và tài khoản Drive.

#### Vận hành lâu dài với External

Trong **External → Testing**, refresh token cấp cho quyền Drive hết hạn sau **7 ngày** kể từ lúc cấp quyền. Để bỏ giới hạn 7 ngày cho token mới, hoàn thiện **Branding** rồi vào **Audience → Publish app**, xác nhận và kiểm tra **Publishing status** đã hiện **In production**. Sau đó, mở đích Drive trong Mini NVR và cấp quyền lại bằng cùng tài khoản. Refresh token vẫn có thể mất hiệu lực khi bị thu hồi hoặc để sáu tháng không sử dụng. [Trạng thái Audience](https://support.google.com/cloud/answer/15549945) · [Thời hạn refresh token](https://developers.google.com/identity/protocols/oauth2#expiration)

Nếu **Publish app** bị mờ, đọc thông báo cạnh nút. Kiểm tra đúng project và quyền chỉnh sửa, lưu đủ trường **Branding** được yêu cầu, kiểm tra scope trong **Data Access**, rồi tải lại **Audience**. Nếu Google yêu cầu xác minh, mở **Verification Center** để xem yêu cầu cụ thể về thương hiệu hoặc quyền truy cập. **Publishing status** và **Verification status** được quản lý riêng. [Quản lý Branding và xác minh](https://support.google.com/cloud/answer/15549049) · [Các trường hợp miễn xác minh](https://support.google.com/cloud/answer/13464323)

#### Nhập cấu hình vào Mini NVR và thử clip đầu tiên

**Đang mở Mini NVR bằng IP LAN hoặc tên máy ngắn?** Hãy mở địa chỉ HTTPS có tên miền đã đăng ký trong OAuth Web client, hoặc nhập JSON để chọn URI hợp lệ. Mini NVR ưu tiên URI đã lưu nếu khớp danh sách của client, URI khớp trang hiện tại hoặc URI đăng ký duy nhất cùng hostname. Với nhiều URI khác nhau mà không có lựa chọn rõ, chọn thủ công. Bắt đầu cấp quyền từ chính địa chỉ Web UI tương ứng với URI đã lưu để trình duyệt gửi đúng cookie khi Google chuyển hướng. Cấu hình HA Ingress tiếp tục dùng callback riêng dưới `/local/`.

Trên Standalone hoặc Docker có quyền SSH, có thể chuyển tiếp cổng từ **máy chạy trình duyệt** bằng `ssh -N -L 127.0.0.1:18088:127.0.0.1:8088 user@NVR_HOST` (đổi `8088` nếu listener dùng cổng khác). Đăng ký chính xác `http://localhost:18088/nvr/archive/oauth` trong Google Cloud, rồi mở `http://localhost:18088/` để kết nối. Giữ phiên SSH mở đến khi Google trả về Mini NVR.

1. Đăng nhập Mini NVR Admin, mở **Cấu hình → Lưu trữ & sao lưu → Thêm đích sao lưu → Google Drive**. Chọn **Nhập cấu hình OAuth từ JSON** để điền từ file Google Cloud, hoặc nhập **Mã OAuth client**, **Bí mật OAuth client** và **URI chuyển hướng OAuth**. Nếu danh sách URI trong JSON thuộc nhiều máy, chọn URI đã đăng ký cho máy này. Giữ file JSON trong kho riêng vì nó chứa secret. Mini NVR nhận các trường cấu hình khi bạn bấm **Lưu cấu hình**.
2. Đặt tên đích. Để trống **ID thư mục Drive** để Mini NVR tạo thư mục mới. Nếu dùng thư mục có sẵn, OAuth client cần quyền `drive.file` với thư mục đó. Bấm **Lưu cấu hình**.
3. Mở đích vừa lưu và bấm **Kết nối Google Drive** để mở thẳng trang cấp quyền trong tab mới. Cho phép cửa sổ bật lên nếu trình duyệt chặn. Chọn đúng tài khoản Drive và kiểm tra quyền trước khi đồng ý. Trở về Mini NVR. Thẻ trong tab **Kết nối** hiển thị trạng thái, tài khoản và thư mục đã lưu. Khi đã kết nối, chọn **Tiếp tục tải lên** từ menu ba chấm của đích. Chờ một clip mới hoàn tất và kiểm tra **Lịch sử tác vụ** có mục **Hoàn tất** cùng SHA-256.

Mini NVR tạo cây thư mục `camNN/YYYY/MM/DD/` theo mã camera, thời điểm ghi clip và múi giờ đã cấu hình (ví dụ `cam01/2026/12/01/<tên-file-local>`). Clip mới giữ đúng tên file local, vẫn dùng Drive file ID, `appProperties`, SHA-256 và SQLite catalog để nhận diện, retry và phân biệt SD/HD/EVENT HD khi trùng tên. Những clip và thư mục cũ giữ nguyên vị trí và vẫn phát lại bình thường từ nguồn Drive.

Để cấp quyền lại, mở đúng đích đã lưu và dùng cùng tài khoản Google. Mini NVR giữ thư mục đã gắn theo **ID thư mục Drive**, kể cả khi để trống trường này lúc lưu lại cấu hình. Nếu thư mục đã gắn bị mất hoặc tài khoản không truy cập được, kết nối sẽ báo lỗi. Tạo đích mới khi muốn dùng tài khoản khác hoặc kho video riêng. Hai thư mục trùng tên trên Drive vẫn có ID riêng.

| Hiện tượng | Cách kiểm tra |
|---|---|
| `redirect_uri_mismatch` | So khớp URI trong Mini NVR với **Authorized redirect URIs** của đúng Client ID. |
| `Access blocked` khi dùng Testing | Kiểm tra tài khoản đang đăng nhập với danh sách **Test users**. Với Internal, kiểm tra tài khoản thuộc tổ chức đã chọn. |
| Callback về Mini NVR nhưng kết nối lỗi | Bắt đầu lại từ hostname callback đã đăng ký, dùng cùng trình duyệt và phiên Mini NVR Admin còn hiệu lực. |
| Đích báo **Đang chờ cấp quyền** | Mở **Kết nối Google Drive** và cấp quyền lại bằng tài khoản đã gắn với đích. Kiểm tra trạng thái Testing nếu lỗi lặp lại sau 7 ngày. |

Docker Compose và Home Assistant App có sẵn thư viện trong image. FRESH trên Debian/Ubuntu cài thư viện Drive qua APT và tạo môi trường Python riêng trong runtime cho S3 và SMB. Host cần truy cập kho APT và PyPI.

Với Standalone đã cài, chạy từ checkout có thay đổi này trong cửa sổ bảo trì. Thay đường dẫn bằng runtime hiện tại. Installer tạo snapshot và khởi động lại backend/Web UI.

```bash
sudo bash ./install.sh --project-dir /path/to/mini-nvr
```

Sau đó mở **Thêm đích sao lưu** và kiểm tra Google Drive, S3-compatible và SMB 3. MediaMTX và kho video tiếp tục dùng cấu hình cũ. Khi chuyển sang host mới, cài lại thư viện bằng FRESH hoặc tùy chọn trên.

Các clip Google Drive mới lưu theo cây `camNN/YYYY/MM/DD/<tên-file-local>` theo thời điểm ghi và múi giờ cấu hình. Clip và thư mục cũ giữ nguyên vị trí. Lịch sử tác vụ hiển thị tên clip, tiến độ, SHA-256 sau xác minh và phân trang khi danh sách dài. Bật **Tự làm mới lịch sử** để cập nhật định kỳ (giãn chu kỳ và backoff khi lỗi, giữ bảng gần nhất nếu gặp HTTP 504 hoặc lỗi backend). **Xóa lịch sử đã kết thúc** xóa các dòng hoàn tất, đã hủy và hết hạn khỏi cơ sở dữ liệu, giữ clip và biên nhận xác minh. Nếu không xóa thủ công, dòng upload thành công được giữ khi bản sao còn trên đích và tự dọn khi đã xác nhận bản sao mất hoặc đã bị dọn. Tác vụ lỗi còn đủ điều kiện vẫn có **Thử lại** và tự thử sau thời gian chờ. Với đích tùy chọn, clip quá tuổi, đã mất ở kho local đang hoạt động hoặc bị loại khỏi cửa sổ quota bởi các bản sao mới hơn sẽ được bỏ qua. Khi quota thiếu chỗ vì còn clip cũ, tác vụ chờ có dung lượng. Nếu còn tác vụ `Đang chờ` báo **Đích không còn trong cấu hình**, bấm **Dọn tác vụ mất đích** để xem trước ID đích và số dòng rồi xác nhận chuyển sang **Đã hủy**, sau đó xóa bằng **Xóa lịch sử đã kết thúc**.

Khi **Tự dọn bản sao** bật trên Google Drive, sau khi xác minh clip đã được dọn khỏi thư mục, Mini NVR kiểm tra và dọn các thư mục rỗng do Mini NVR tạo theo thứ tự từ lá lên cha (`DD → MM → YYYY → mã camera`) theo đúng chế độ xóa đã chọn (Trash hoặc xóa vĩnh viễn). Hệ thống không xóa đệ quy, không xóa thư mục gốc đã chọn, thư mục không thuộc Mini NVR, thư mục còn file/thư mục con hoặc đang có upload; nếu gặp lỗi quyền, timeout hoặc danh sách chưa đọc hết sẽ bỏ qua và ghi trạng thái. Các tác vụ tự dọn kiểm tra lại phạm vi, tuổi, quota, chế độ xóa và trạng thái bảo vệ ngay trước khi xóa. Tác vụ xóa cũ chưa ghi rõ nguồn xác nhận được xét theo chính sách tự dọn hiện tại. Nếu đó là yêu cầu xóa thủ công, hãy xem trước và xác nhận lại.

Khi hết quota, upload chờ có đủ chỗ. Nếu tự dọn đang bật và đủ bản sao cũ có thể dọn, Mini NVR có thể cho một clip mới vượt quota tạm thời, xác minh clip mới rồi mới dọn bản cũ.

## Dung lượng, phát lại và xóa

- Mở **Hệ thống → Tổng quan** để xem kho cục bộ và từng đích sao lưu. Kho cục bộ hiện đường dẫn, video đã ghi, quota, dung lượng còn trống và Storage Guard. Thẻ đích hiển thị trạng thái kết nối, dung lượng do Mini NVR quản lý, quota, hàng đợi và số liệu từ nhà cung cấp nếu có. Số liệu cũ được đánh dấu.
- Trong **Cấu hình → Lưu trữ & sao lưu → Lịch sử tác vụ**, cột **Đích** hiện loại kho và tên đích. Rê chuột lên tên để xem ID. Chọn **Xóa khỏi lịch sử** trên mục đã hoàn tất hoặc đã hủy để dọn danh sách. Clip, biên nhận SHA-256 và tác vụ còn hiệu lực được giữ nguyên.
- Trong **Phát lại**, chọn **Nguồn phát lại**, camera và khoảng giờ. **Auto** ưu tiên local khi có bản ghi và dùng bản sao đã xác minh cho clip chỉ còn trên remote. Dùng **MP4 Range** để phát một segment, seek hoặc tải MP4 gốc. Nguồn chỉ định báo lỗi nếu không đọc được. Trình duyệt cần codec phù hợp. Với clip local, vẫn dùng được HLS và chế độ tương thích cũ.
- Có thể phát hoặc tải xuống bản sao đã xác minh trong lúc đích đang tải lên clip khác. **Tạm dừng tải lên** dừng việc bắt đầu clip tiếp theo và để clip đang gửi hoàn tất. Chọn **Ngắt kết nối** trong tab **Kết nối** hoặc menu ba chấm để ngắt đích. **Gỡ cấu hình đích** giữ video remote và lịch sử đã có trong SQLite. Đổi tên hoặc xoay khóa cùng kho giữ định danh kho. Dùng đích mới khi chuyển kho để theo dõi riêng.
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
4. Với backup chỉ App, restore vào HAOS lab sạch, xác minh lại catalog và credential reference. Hai lần thử phải dùng kho lab, vì dữ liệu của kho remote nằm ngoài backup chỉ App.
