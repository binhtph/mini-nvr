'use strict';
// Keep the language catalog in this bundle so existing Standalone installers serve it.
const uiTranslations = new Map();
const uiPatterns = [];
function uiCatalog(rows, sourceLanguage) {
    for (const line of rows.trim().split('\n')) {
        const [source, translation] = line.split('|');
        if (!source || !translation) continue;
        const pair = sourceLanguage === 'vi' ? {vi:source,en:translation} : {en:source,vi:translation};
        const markers = [...source.matchAll(/\{(\d+)\}/g)];
        if (markers.length) {
            const escape = value => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
            const pattern = '^'+source.split(/\{\d+\}/).map(escape).join('([\\s\\S]*?)')+'$';
            uiPatterns.push({pattern:new RegExp(pattern),markers,pair});
        } else {
            uiTranslations.set(source,pair);
        }
    }
}
uiCatalog(`
Thiết lập thông báo, retention và backup|Notification, retention and archive settings
Đích sao lưu video|Video backup destinations
Dung lượng kho sao lưu|Backup storage capacity
Nguồn phát lại|Playback source
Kho cục bộ|Local storage
Còn trống|Free space
Đích mới|New destination
Tên đích|Destination name
Chưa có đích sao lưu. Đăng nhập Admin để thêm đích.|No backup destination. Sign in as Admin to add one.
Làm mới danh sách đích|Refresh destinations
Đăng nhập Admin để cấu hình đích sao lưu.|Sign in as Admin to configure backup destinations.
Đang tải danh sách đích…|Loading backup destinations…
Thêm đích sao lưu|Add backup destination
Mở cấu hình camera|Open camera settings
Mở tổng quan hệ thống|Open system overview
Mở ổ ghi|Open recording disk
Xem tác vụ|View tasks
Mọi đích|All destinations
Ngắt kết nối|Disconnect
Kết nối lại|Reconnect
Gỡ cấu hình|Remove configuration
Đã cập nhật đích sao lưu.|Backup destination updated.
Tải lên|Upload
Lọc theo đích|Filter by destination
Lọc trạng thái|Filter by status
Không có sự kiện trong khoảng thời gian này.|No events in this time range.
Không có sự kiện phù hợp với bộ lọc.|No events match the filter.
Không tải được danh sách sự kiện.|Could not load events.
Đang tải sự kiện…|Loading events…
Làm mới|Refresh
Rảnh|Idle
Rảnh · bản sao cuối {0}|Idle · last backup {0}
Đang chờ sao lưu {0} · {1}|Pending backups {0} · {1}
Bỏ lọc theo đích|Clear destination filter
Tùy chọn đích|Destination options
Tùy chọn lịch sử|History options
Cài đặt|Settings
Kết nối|Connection
Camera & loại clip|Cameras & clip types
Chính sách lưu|Retention policy
Đóng|Close
Tạm dừng tải lên|Pause uploads
Tiếp tục tải lên|Resume uploads
Drive còn trống|Drive free space
NAS còn trống|NAS free space
Quota Mini NVR|Mini NVR quota
Ước tính sao lưu|Estimated backup coverage
Khoảng {0} ngày|About {0} days
Dưới 0,1 ngày|Under 0.1 days
Chưa có giới hạn dung lượng|No capacity limit available
Dung lượng / SHA-256 / Lỗi|Size / SHA-256 / Error
& Ghi hình|& Recording
& Sao lưu|& Backup
Kiểm tra ISAPI|Check ISAPI
Kiểm tra profile|Check profiles
1 giờ|1 hour
6 giờ|6 hours
24 giờ|24 hours
5 phút|5 minutes
10 phút|10 minutes
15 phút|15 minutes
100 dòng|100 lines
200 dòng|200 lines
500 dòng|500 lines
API, Event Engine, Playback, Sao lưu|API, Event Engine, Playback, Backup
Camera — · Trực tuyến — · Đang ghi —|Cameras — · Online — · Recording —
Chi tiết xem lại|Playback details
Chuyển Ngôn Ngữ|Switch language
Chỉ áp dụng cho SD + Event HD.|Applies to SD + Event HD only.
Chọn nguồn và bấm Đọc log.|Select a source and choose Read logs.
Copy HD mẫu|Copy HD example
Copy SD mẫu|Copy SD example
Dung lượng theo camera|Storage by camera
Giới hạn|Limit
Home Assistant · MQTT Discovery|Home Assistant · MQTT Discovery
Kênh (1–64)|Channel (1–64)
Màu nhấn mặc định|Default accent
Nhiệt độ CPU · cảnh báo ≥70°C, cao ≥80°C|CPU temperature · warning ≥70°C, high ≥80°C
Quota ghi hình|Recording quota
RTSP, Live View, Recording · không ảnh hưởng khi nâng cấp UI|RTSP, Live View, Recording · unaffected by UI upgrades
Sự kiện sau|Next event
Sự kiện trước|Previous event
Thêm hàng loạt — Hikvision|Bulk add — Hikvision
Tài khoản MQTT|MQTT username
Tài nguyên|Resources
Tìm kiếm|Search
Tất cả mức|All levels
Từ (GMT+7)|From (GMT+7)
Đến (GMT+7)|To (GMT+7)
Xem trước và hủy tác vụ đang chờ của đích đã gỡ.|Preview and cancel queued jobs for removed destinations.
Xóa tác vụ đã hoàn tất, đã hủy hoặc hết hạn. Giữ các bản ghi và bản sao.|Delete completed, cancelled or expired jobs. Recordings and copies are kept.
Đích từ bản cũ|Legacy destination
Đích đã thay đổi. Hãy đọc lại danh sách.|The destination changed. Reload the list.
Cấu hình OAuth|OAuth settings
Cài đặt đích sao lưu|Backup destination settings
Nâng cao (OAuth, tốc độ, độ ưu tiên)|Advanced (OAuth, speed, priority)
Nâng cao (tốc độ, độ ưu tiên)|Advanced (speed, priority)
Chọn camera sao lưu|Select cameras to back up
Hiện thông tin camera|Show camera information
Hiện nút điều khiển camera|Show camera controls
Tìm camera theo mã hoặc tên…|Find a camera by ID or name…
Đã chọn {0} camera|{0} cameras selected
Tất cả camera|All cameras
Tất cả loại bản ghi|All recording types
Chưa đủ mẫu|Insufficient sample
Không có camera phù hợp.|No matching cameras.
Đang đọc mẫu bản ghi…|Reading recording samples…
Đặt quota để ước tính thời gian lưu.|Set a quota to estimate retention.
Chưa đủ clip hoàn chỉnh trong 24 giờ qua để ước tính.|There are not enough completed clips from the past 24 hours to estimate retention.
Ước tính từ clip đã chọn: khoảng {0} ngày với quota {1} GiB.|Estimate from selected clips: about {0} days with a {1} GiB quota.
~{0} MiB/ngày|~{0} MiB/day
Cách xóa khi tự dọn|Automatic cleanup deletion mode
Dọn theo quota và tuổi tối đa. Tạm dừng tải lên không tắt tự dọn.|Uses the quota and maximum age. Pausing uploads leaves cleanup enabled.
Giữ clip local đến khi mọi đích bắt buộc đã xác minh SHA-256.|Keep local clips until every required destination has verified SHA-256.
Tệp cấu hình OAuth (JSON)|OAuth settings file (JSON)
Tự điền Client ID, Secret và Redirect URI từ Google Cloud.|Fill in the Client ID, Secret and Redirect URI from Google Cloud.
Tải file JSON…|Upload JSON…
Mất kết nối|Disconnected
Nhập cấu hình OAuth từ JSON|Import OAuth settings from JSON
Đang đọc cấu hình OAuth…|Reading OAuth settings…
Chọn URI đã đăng ký|Select a registered redirect URI
Chọn callback sẽ dùng cho Mini NVR.|Choose the callback Mini NVR will use.
Mini NVR đã gợi ý callback theo địa chỉ Web UI. Đăng ký đúng URI này trong Google Cloud trước khi kết nối.|Mini NVR suggested a callback from the Web UI address. Register this exact URI in Google Cloud before connecting.
Google không chấp nhận callback từ địa chỉ LAN như IP hoặc tên máy ngắn. Mở Mini NVR bằng tên miền HTTPS đã đăng ký hoặc qua localhost, hay nhập file OAuth JSON để chọn URI đã đăng ký.|Google rejects callback addresses such as LAN IPs and short hostnames. Open Mini NVR on its registered HTTPS domain or through localhost, or import the OAuth JSON to select a registered URI.
Mở lại Mini NVR tại địa chỉ sau để kết nối Google Drive.|Reopen Mini NVR at the following address to connect Google Drive.
URI chuyển hướng cần dùng tên miền HTTPS hoặc localhost và đúng đường dẫn callback Mini NVR.|The redirect URI needs an HTTPS domain or localhost and the correct Mini NVR callback path.
URI của trang này chưa có trong danh sách JSON. Kiểm tra URI đã đăng ký trong Google Cloud.|This page's URI is missing from the JSON list. Check the registered redirect URIs in Google Cloud.
Đã đọc cấu hình OAuth. Kiểm tra URI rồi bấm Lưu cấu hình.|OAuth settings loaded. Review the redirect URI, then save.
Đã đọc ID và secret. Nhập URI chuyển hướng đã đăng ký với Google.|Client ID and secret loaded. Enter the redirect URI registered with Google.
Chọn file JSON của OAuth client kiểu Web application có client ID và secret.|Choose the JSON for a Web application OAuth client with a client ID and secret.
File JSON lớn hơn 64 KiB.|The JSON file is larger than 64 KiB.
Nhập hoặc chọn URI chuyển hướng trước khi lưu.|Enter or select a redirect URI before saving.
Thiết lập OAuth một lần. Sau khi lưu, chọn Kết nối Google Drive để đăng nhập Google và cấp quyền sao lưu.|Set up OAuth once. After saving, select Connect Google Drive to sign in to Google and grant backup access.
Phạm vi và chính sách sao lưu|Backup scope and policy
Kiểm tra kết nối|Test connection
Kết nối Google Drive|Connect Google Drive
Ngắt kết nối Google Drive|Disconnect Google Drive
Ngắt kết nối Google Drive?|Disconnect Google Drive?
Ngắt sử dụng|Disconnect
Gỡ cấu hình đích|Remove destination configuration
Đã đưa vào hàng đợi|Queued
Kết nối thành công|Connection succeeded
Kết nối thất bại|Connection failed
Sao lưu video mới|Back up new recordings
Tự dọn bản sao|Automatic archive cleanup
Tuổi tối đa (ngày)|Maximum age (days)
Quota Mini NVR (GiB)|Mini NVR quota (GiB)
Từ thời điểm|From date and time
Đến thời điểm|To date and time
Xem trước sao lưu|Preview backfill
Chỉ bỏ vào Thùng rác|Move to Trash
Xóa đúng phiên bản đã lưu|Delete the recorded object version
Xóa vĩnh viễn|Permanent delete
Ẩn object hiện tại|Delete current object (marker if versioned)
Không xóa tự động|No automatic deletion
Chưa có số liệu nhà cung cấp|Provider capacity unavailable
Dữ liệu cũ|Stale
Đang chờ sao lưu|Pending backup
Đích sao lưu bắt buộc|Required backup destination
Giữ clip local đến khi mọi đích bắt buộc đã xác minh. Tạm dừng hoặc ngắt kết nối vẫn giữ clip.|Keep local clips until every required destination has verified its copy. Pausing or disconnecting still keeps clips.
Xác nhận áp dụng sao lưu bắt buộc cho cả clip hiện có và clip mới trong phạm vi đã chọn?|Require verified backups for existing and new clips in the selected scope?
Chuẩn bị retention Standalone trước khi bật sao lưu bắt buộc.|Prepare Standalone retention before enabling required backups
Cấu hình MediaMTX đã đổi. Kiểm tra lại cấu hình xóa native trước khi bật sao lưu bắt buộc.|Standalone MediaMTX config changed; verify native deletion before enabling required backup
Tắt xóa native của MediaMTX trên mọi path trước khi bật sao lưu bắt buộc.|Required backup needs MediaMTX native deletion disabled on every path
Chọn cùng lúc HD và EVENT HD hoặc bỏ chọn cả hai khi sao lưu bắt buộc.|Required backup must include both HD and EVENT HD, or neither
Kết nối và bật sao lưu trước khi đặt đích bắt buộc.|Connect and enable backup before making the destination required
Phạm vi đích sao lưu bắt buộc đã được khóa.|Cannot remove or narrow an active required backup policy
Không thể gỡ đích sao lưu bắt buộc.|Cannot remove a required backup destination
Còn trống theo nhà cung cấp|Provider free space
Đã kết nối lại|Reconnected
Cho phép mở cửa sổ bật lên rồi bấm Kết nối Google Drive lại.|Allow pop-ups, then select Connect Google Drive again.
Không nhận được địa chỉ cấp quyền hợp lệ của Google.|Google authorization URL unavailable.
Đang chờ cấp quyền|Needs authorization
Mất kết nối|Disconnected
Đang kiểm tra kết nối|Checking connection
Phát video từ đích sao lưu|Play from backup destination
Bảo vệ bản sao|Protect backup copy
Bỏ bảo vệ bản sao|Unprotect backup copy
Tất cả bản sao của đích này|All copies owned by this destination
Loại bản ghi|Recording type
Chỉ đọc|Read-only
Đường dẫn mount|Mount path
Nguồn mount|Mount source
Thư mục con|Subdirectory
Vùng|Region
Tiền tố|Prefix
Đường dẫn CA|CA bundle path
Kiểu địa chỉ|Addressing style
Mã OAuth client|OAuth client ID
Bí mật OAuth client|OAuth client secret
URI chuyển hướng OAuth|OAuth redirect URI
ID thư mục Drive|Drive folder ID
Độ ưu tiên|Priority
Cách xóa|Delete mode
Giới hạn upload (KiB/s)|Upload limit (KiB/s)
Đọc cấu hình|Load settings
Lưu cấu hình|Save settings
Lưu quy tắc và các đích đã bật?|Save rules and enabled destinations?
Gắn retention với kho hiện tại|Bind retention to this volume
Lịch sử tác vụ|Job history
Hoàn tất|Done
Tạm dừng|Paused
Đã hủy|Cancelled
Đang chạy|Running
Đang chờ|Queued
Đã hết hạn|Expired
Đích không còn trong cấu hình|Destination no longer configured
Xóa lịch sử đã kết thúc|Clear completed history
Xóa các mục đã hoàn tất, đã hủy và hết hạn khỏi lịch sử?|Clear completed, cancelled, and expired jobs from history?
Tiến độ sao lưu|Backup progress
Tự làm mới lịch sử|Auto-refresh history
Xóa tác vụ này khỏi lịch sử?|Remove this job from history?
Bật|Enable
Bắt đầu|Start
Ngày|Date
Tên|Name
Từ|From
Từ ({0})|From ({0})
Đến|To
Đến ({0})|To ({0})
Sắp xếp|Sort
Hủy|Cancel
Kiểm tra đích|Test destination
Áp dụng retention|Apply retention
Thử lại|Retry
Giao diện LAN|LAN interfaces
Tìm camera ONVIF|Discover ONVIF devices
Kiểm tra profile SD/HD|Test SD/HD profiles
Lưu camera ở OFF|Save camera in OFF mode
Xem sự kiện|Show events
Chụp ảnh sự kiện|Capture event snapshots
Chụp sau (giây)|Capture after (seconds)
Lưu cài đặt ảnh|Save snapshot settings
Chưa có clip|Clip pending or expired
Chưa có sự kiện|No events in this interval
Đọc cấu hình MQTT trước khi lưu.|Load MQTT settings before saving.
Đã lưu mật khẩu|Password saved
Xóa mật khẩu đã lưu|Clear saved password
Lưu và bật Discovery|Save and enable discovery
Chưa cấu hình|Not configured
Đang dọn topic|Cleaning retained topics
GIÁM SÁT|MONITORING
QUẢN LÝ|MANAGEMENT
TÀI NGUYÊN|RESOURCES
Xem lại|Playback
Camera & Ghi hình|Cameras & Recording
Camera {0} · Trực tuyến {1} · Đang ghi {2}|Cameras {0} · Online {1} · Recording {2}
Lưu trữ & Sao lưu|Storage & Backup
Tích hợp|Integrations
Hệ thống|System
Timeline & Phát lại|Timeline & Playback
Thư viện sự kiện|Event Gallery
Danh sách camera|Cameras
Chế độ ghi|Recording Modes
Sự kiện & Ảnh chụp|Events & Snapshots
Dung lượng & Quota|Storage & Quota
Đích sao lưu|Backup Destinations
Retention & Backup|Retention & Backup
Thông báo|Notifications
Tổng quan|Overview
Nhật ký|Logs
Chẩn đoán|Diagnostics
Cài đặt chung|General Settings
Lưu trữ|Storage
Chưa có camera. Mở Camera & Ghi hình để thêm camera.|No cameras configured. Open Cameras & Recording to add one.
MQTT Event Provider nhận sự kiện ở mục Camera & Ghi hình → Sự kiện & Ảnh chụp. Discovery xuất entity sang Home Assistant.|MQTT Event Provider receives events under Cameras & Recording → Events & Snapshots. Discovery publishes entities to Home Assistant.
Đã kết nối|Online
Lỗi kết nối MQTT|MQTT offline or authentication failed
Tùy chọn phát lại|Playback options
Nhóm cấu hình|Settings group
Ghi hình & sự kiện|Recording & Events
Lưu trữ & sao lưu|Storage & Backup
Tích hợp HA|Home Assistant
Hiển thị|Display
Nâng cao|Advanced
Ổ ghi hiện tại|Current recording storage
Sao lưu video|Video backup
Chỉ sao lưu clip mới đã hoàn tất sau khi bật đích.|Newly completed clips are backed up after a destination is enabled.
Đích đã lưu|Saved destinations
Đích mới|New destination
Gỡ đích|Remove destination
Gỡ đích đã lưu? Giữ clip và lịch sử.|Remove this destination and keep clips and job history?
Lưu thay đổi trước khi kiểm tra.|Save changes before testing.
Bỏ thay đổi chưa lưu?|Discard unsaved changes?
ID đã tồn tại|ID already exists
Đã lưu|Saved
Đã bật|Enabled
Đã tắt|Disabled
Lỗi|Error
Thành công gần nhất|Last success
Lỗi gần nhất|Last error
Kiểm tra dry-run trước khi áp dụng.|Review the dry run before applying retention.
Gửi cảnh báo đến webhook hoặc ntfy theo quy tắc đã bật.|Send alerts to webhook or ntfy destinations using enabled rules.
Mặc định Live trên trình duyệt này|Live defaults for this browser
Số ô|Tiles
1 ô|1 tile
4 ô|4 tiles
9 ô|9 tiles
12 ô|12 tiles
Tải file gốc|Download original file
Bật Discovery|Enable Discovery
Font chữ & Cỡ chữ|Font & text size
Giao diện chung|General interface
Bảng dữ liệu|Data tables
Mã & số liệu|Codes & numbers
Sidebar & Tài nguyên|Sidebar & resources
Font chữ|Font
Cỡ chữ|Text size
Đặt lại mặc định|Reset defaults
Trang trước|Previous page
Trang sau|Next page
JPEG và HLS dùng tài khoản Viewer trên listener trực tiếp.|Use a viewer account on the direct listener for JPEG and HLS.
MQTT Event Provider nhận sự kiện ở mục Ghi hình & sự kiện. Discovery xuất entity sang Home Assistant.|MQTT Event Provider receives events in Recording & Events. Discovery publishes entities to Home Assistant.
Làm mới trạng thái MQTT|Refresh MQTT status
Bật Discovery|Enable discovery
Tắt Discovery|Disable discovery
Máy chủ MQTT|MQTT broker
Cổng MQTT|MQTT port
Dùng TLS|Use TLS
MQTT thường mặc định 1883. TLS mặc định 8883 và cần chứng chỉ hợp lệ. Dùng MQTT thường trong mạng tin cậy.|Plain MQTT defaults to 1883. TLS defaults to 8883 and requires a trusted certificate. Use plain MQTT on trusted networks.
Không nhận được frame|No advancing video frames
WHEP không phản hồi|WHEP did not respond
Không kết nối được ICE|ICE connection failed
WebRTC lỗi kết nối media|WebRTC media connection failed
ICE đã kết nối · chưa có frame|ICE connected · no video frames
Codec không tương thích|Incompatible codec
Kết nối WHEP thất bại|WHEP connection failed
WebRTC đang kết nối|Connecting WebRTC
Đang kết nối|Connecting
Camera sẵn sàng|Cameras ready
SD hoặc HD đang online|SD or HD is online
SD dùng luồng backup; HD chỉ kết nối khi cần nếu không ghi HD.|SD uses the substream. HD connects on demand unless it is recording.
Audio thông minh|Smart Audio
Đang đọc trạng thái…|Reading status…
Bộ lọc camera & chú giải|Camera filters and legend
Lọc camera|Filter cameras
Có audio (đã phát hiện)|Audio detected
Nguồn Event|Event source
Không gán nguồn|Unassigned
Theo nguồn Event|By event source
Áp dụng / Refresh filter|Apply / Refresh filter
SD/HD = kết nối · REC = file đang cập nhật · WAIT = đã bật ghi, chưa xác nhận · EVT RDY/DIS/CTR/SCH/?/ERR · MOT/POST · FB = SD dự phòng · AUD xanh = đang phát tiếng, AUD xám = có track, chưa phát tiếng.|SD/HD = connection · REC = file updating · WAIT = recording enabled, pending confirmation · EVT RDY/DIS/CTR/SCH/?/ERR · MOT/POST · FB = SD fallback · Green AUD = audio playing, gray AUD = audio track detected and silent.
{0} · Codec nguồn {1} · Âm thanh đang phát|{0} · Source codec {1} · Audio playing
{0} · Codec nguồn {1} · Âm thanh chưa phát|{0} · Source codec {1} · Audio not playing
Đang khôi phục âm thanh…|Restoring audio…
Nguồn RTSP {0} chưa sẵn sàng.|RTSP source {0} is not ready.
WebRTC chưa bật trên máy chủ|WebRTC is disabled on the server
← Trang trước|← Previous page
Trang sau →|Next page →
Trang {0}/{1} · {2} camera|Page {0}/{1} · {2} cameras
Chọn ngày, giờ hoặc nhấn trực tiếp vào vùng video trên timeline.|Choose a date and time or select a recording on the timeline.
Auto (HD ưu tiên)|Auto (prefer HD)
HLS VOD: audio AAC nếu có · File gốc không đổi|HLS VOD: AAC audio when available · Original file preserved
Ngày ({0})|Date ({0})
Giờ bắt đầu|Start time
{0} phút|{0} min
{0} giờ|{0} hr
{0} giây|{0} sec
{0} ngày|{0} days
▦ Lịch bản ghi|▦ Recording calendar
Gần nhất|Latest
Tháng này|This month
Đang ghi/chưa hoàn thành|Recording / Incomplete
Có event (không bảo đảm còn video)|Event exists (video may be unavailable)
Chưa sẵn sàng|Not ready
Không có dữ liệu|No data
Thời điểm đã chọn|Selected time
Khoảng xem|Playback window
Blob (1 phút)|Blob (1 minute)
Tải file gốc|Download original
Tải MP4 + AAC (tương thích)|Download MP4 + AAC (compatible)
Tỷ lệ hiển thị|Display aspect ratio
Tỷ lệ Playback|Playback aspect ratio
Theo cấu hình camera|Use camera settings
Events theo provider|Events by provider
Thời điểm nhận event tại HA1; không phải bằng chứng có recording. Chọn mốc để tìm video.|Time the event reached the host. Select the timestamp to look for a recording.
File có giao với event trong khung giờ và filter hiện tại. Tải từng file gốc (không cắt chính xác theo event).|Files overlap events within the current window and filter. Downloads contain the original files.
Danh sách segment trong khung giờ|Segments in the selected window
Thời lượng ước tính|Estimated duration
Trạng thái|Status
Video hiện có|Stored video
Filesystem còn trống|Filesystem free space
Root còn trống|Root filesystem free space
File được bảo vệ|Protected files
Ước tính thời gian lưu|Estimated retention
Dựa trên các segment đã hoàn thành trong 30 phút gần nhất; cần ít nhất 2 segment và 60 giây dữ liệu mỗi luồng ghi. Đây là dự báo, không phải thời hạn bảo đảm. Event Mode làm thay đổi bitrate theo chuyển động; dự báo chỉ phản ánh các luồng đang bật ghi.|Estimated from completed segments in the last 30 minutes. At least two segments and 60 seconds of data are needed per stream. Event mode changes the bitrate with motion. Only enabled recording streams are included.
Dung lượng/ngày|Storage per day
Retention dự kiến|Estimated retention
Đến ngưỡng dung lượng (nếu không xóa)|Time until storage limit (without deletion)
Tuổi bản ghi cũ nhất|Age of oldest recording
Tuổi video cũ nhất|Age of oldest video
Đến quota riêng|Time until camera quota
Retention bị giới hạn bởi quota tổng, quota camera, dung lượng an toàn và recordDeleteAfter. Khoảng trống video không được tính là video liên tục.|Retention depends on total and per-camera quotas, available safe storage, and recordDeleteAfter. Recording gaps are excluded.
Quota ghi hình · Chỉnh dung lượng|Recording quota · Edit limits
Chỉnh quota tổng và từng camera ngay tại đây. Quota mềm không vượt hard cap trong .env; 0 = không giới hạn riêng (SD + HD). Tăng hard cap hoặc đổi ổ đĩa cần quản trị qua SSH.|Set total and per-camera quotas here. The soft quota is capped by the configured hard limit. Zero removes the per-camera limit for SD and HD combined.
Tổng (GiB)|Total (GiB)
Tổng|Total
Giảm quota có thể tự động xóa video cũ. Cleanup mỗi 30 giây; cron bảo vệ cũ vẫn chạy.|Lowering the quota can automatically delete old video. Cleanup runs every 30 seconds.
Xóa bản ghi|Delete recordings
Chỉ xóa segment cũ đã hoàn thành. Giữ lại file mới nhất của mỗi path và file được sửa trong 180 giây gần đây.|Deletes only completed old segments. The newest file for each path and files modified in the last 180 seconds are kept.
Tất cả camera|All cameras
Phương thức|Method
Xóa video cũ nhất theo dung lượng|Delete oldest recordings to free space
Xóa theo khoảng thời gian|Delete by time range
Dung lượng cần giải phóng (GiB)|Space to free (GiB)
Từ ({0})|From ({0})
Đến ({0})|To ({0})
Xem trước|Preview
Nhập DELETE để xác nhận|Type DELETE to confirm
Xóa vĩnh viễn|Delete permanently
Live View và Recording độc lập. OFF chỉ dừng ghi, vẫn có thể xem trực tiếp. Mode được lưu ở backend và đồng bộ lại khi MediaMTX khởi động.|Live view stays available when recording is OFF. The backend saves the recording mode and syncs it when MediaMTX starts.
HD/Both có thể tăng mạnh băng thông và giảm thời gian lưu trữ. Event Mode chỉ áp dụng cho camera đã map ISAPI. Mất ISAPI → SD liên tục.|HD or Both can increase bandwidth and shorten retention. Event mode needs a mapped provider. Loss of the provider falls back to continuous SD recording.
Thực tế|Actual
Quản lý|Managed
Chọn mode|Select mode
Follow YAML = dừng đồng bộ tự động; không tự thay đổi mode đang chạy. File mediamtx.yml gốc không bị ghi đè.|Follow YAML stops automatic reconciliation. It preserves the running mode and the original mediamtx.yml.
Chưa cấu hình.|Not configured.
Manual sử dụng Event Mode hiện tại, không thay đổi mode; chỉ Admin.|Admin only. Manual triggers use the current event mode.
Test / reconnect nguồn đang chọn|Test / reconnect selected source
Nguồn / CH|Source / Channel
Kiểm tra|Check
Chi tiết|Details
Chỉ đọc ISAPI mỗi 5 phút/kênh. Không rõ hoặc tắt motion/center/lịch: SD dự phòng khi không có VMD. VMD nhận được vẫn kích hoạt ghi theo Event Mode. Không thay đổi cấu hình DVR.|ISAPI polls each channel every five minutes. If motion, center or schedule is off or unknown, SD is the fallback without VMD. A received VMD still triggers event recording. DVR settings are preserved.
Cấu hình Event Source|Event source settings
Nguồn mới|New source
Tối đa 8 nguồn event độc lập. Mỗi camera chỉ map một nguồn tự động; Manual có thể kích hoạt bổ sung. Không thay đổi cấu hình motion trên DVR. Bật Motion Detection / Notify Surveillance Center và lịch hoạt động tại DVR trước.|Up to eight independent event sources. Each camera can map to one automatic source plus manual triggering. Enable Motion Detection, Notify Surveillance Center and its schedule on the DVR first.
Tên nguồn|Source name
Post-recording (giây)|Post-recording (seconds)
Mapping camera=channel/entity/topic (phân cách dấu phẩy)|Mapping camera=channel/entity/topic (comma-separated)
Verify CA (an toàn)|Verify CA (secure)
Không verify (chỉ test)|Skip verification (test only)
Public-key pin nếu chọn pin|Public-key pin when pinning
Chỉ dùng mật khẩu DVR quyền xem sự kiện; không bỏ xác thực TLS trên mạng Internet nếu có thể. Khi sửa, để trống password để giữ mật khẩu đã lưu. Chọn Save để bật nguồn. Khi kết nối lỗi, các Event Mode ghi SD dự phòng.|Use a DVR credential scoped to reading events and keep TLS verification enabled. Leave the password blank to retain it when editing. Save to enable the source. If the connection fails, event modes fall back to SD.
Camera, tài khoản RTSP và quota lưu trong thư mục config/ của project. Thao tác quản trị yêu cầu phiên Admin; Login một lần, Logout khi hoàn tất. Chỉ truy cập qua SSH/VPN hoặc LAN tin cậy.|The project config directory stores cameras, RTSP credentials and quotas. Administrative actions require a Mini NVR Admin session. Use SSH, VPN or a trusted LAN.
Tên / Kênh|Name / Channel
Tỷ lệ SD / HD|SD / HD aspect ratio
Archive dừng ghi và Live, không xóa video. Camera vẫn hiện trong Playback/Storage. Retention của MediaMTX có thể không áp dụng sau khi xóa path; quota vẫn áp dụng. Restore camera bắt đầu ở OFF.|Archive stops recording and live view. The video remains available in Playback and Storage. Quotas still apply, even if MediaMTX retention no longer runs for that path. A restored camera starts in OFF.
Mặc định áp dụng cho các stream đặt “Theo mặc định”. Force 16:9/4:3 sửa tỷ lệ hiển thị, không sửa bản ghi. Crop cắt mép để lấp khung.|The global aspect ratio applies to streams using the default. Forced ratios change the display only. Crop fills the frame by trimming the edges.
Nhập RTSP của camera/NVR. SD bắt buộc, HD tùy chọn. Không đưa mật khẩu RTSP vào địa chỉ public. Ký tự đặc biệt trong username/password phải URL-encode.|Enter camera or NVR RTSP URLs. SD is required and HD is optional. Keep credentials private and URL-encode special characters.
Tên camera|Camera name
Kênh / ID|Channel / ID
Ghi hình|Recording
RTSP HD (tùy chọn)|RTSP HD (optional)
Theo mặc định|Use default
Copy RTSP SD mẫu|Copy sample SD RTSP URL
Copy RTSP HD mẫu|Copy sample HD RTSP URL
Tối đa 32 camera (khuyến nghị HA1 8 camera). Yêu cầu phiên Admin. Chỉ truy cập qua LAN tin cậy hoặc SSH/VPN. Tên và URL được lưu ở backend; không trả lại URL qua API trạng thái.|Up to 32 cameras. Requires an Admin session. Use a trusted LAN or SSH/VPN. Names and URLs are stored by the backend. The status API omits URLs.
Nhập tài khoản một lần và chọn các kênh thực tế. Tự tạo SD (/102) và HD (/101) theo từng kênh. Mặc định OFF để kiểm tra kết nối trước khi ghi. Chưa hỗ trợ tự dò kênh.|Enter credentials once and choose channels. SD (/102) and HD (/101) URLs are generated per channel. Recording defaults to OFF so you can verify connectivity first. Select channels manually.
Kênh (1–64, cách nhau bằng dấu phẩy)|Channels (1–64, comma-separated)
Sửa camera|Edit camera
Invalid HD connection preference.|Tùy chọn kết nối HD không hợp lệ.
Để trống URL nếu không muốn đổi. Không hiển thị mật khẩu RTSP cũ. Thay nguồn RTSP có thể làm gián đoạn ghi hình của camera này; video cũ vẫn mang cùng ID.|Leave the URLs blank to keep them. Saved passwords are hidden. Changing RTSP sources may interrupt recording. Existing clips retain the same camera ID.
Kênh|Channel
RTSP SD mới|New SD RTSP URL
RTSP HD mới|New HD RTSP URL
Mật khẩu mã hóa backup|Backup encryption password
Chọn file backup|Select backup file
Import có thể bật ghi SD/HD theo cấu hình được lưu và quota có thể dọn video. Kiểm tra băng thông và dung lượng trước khi xác nhận.|Import can enable saved SD/HD recording modes and quotas can remove video. Check bandwidth and capacity before confirming.
Chỉ đổi mật khẩu quản trị Mini NVR, không đổi mật khẩu viewer Nginx.|Changes the Mini NVR Admin password. Nginx viewer credentials are kept.
Mật khẩu mới|New password
Đổi mật khẩu Viewer|Change Viewer password
Để trống mật khẩu Viewer?|Use a blank Viewer password?
Đã lưu mật khẩu Viewer.|Viewer password saved.
Viewer riêng chỉ dùng khi bật truy cập trực tiếp.|Viewer credentials are used only for direct access.
Mật khẩu Viewer phải nằm trên một dòng và không quá 72 byte.|The Viewer password must be one line and at most 72 bytes.
Cần mật khẩu Viewer khi bật truy cập trực tiếp trên Home Assistant.|Home Assistant direct access requires a Viewer password.
Cần đăng nhập Admin để đổi mật khẩu Viewer.|Sign in as Admin to change the Viewer password.
Không lưu được mật khẩu Viewer.|Could not save the Viewer password.
Nhập lại|Confirm password
Quick kiểm tra host, storage, camera và log 10 phút gần nhất. Deep RTSP có thể chạy qua SSH.|Quick checks the host, storage, cameras and the last 10 minutes of logs. Run Deep RTSP checks over SSH.
Chạy Quick|Run Quick
Chưa chạy.|Not run.
Thông tin thật từ /proc, filesystem và MediaMTX Control API.|Data from /proc, the filesystem and the MediaMTX Control API.
Yêu cầu Admin. Chỉ khởi động lại dịch vụ được chọn.|Requires Admin. Only the selected service is restarted.
API, Event Engine, Playback · phiên Admin sẽ hết hiệu lực|API, Event Engine, Playback · Admin session will expire
RTSP, Live View, Recording · tất cả camera có thể gián đoạn|RTSP, Live View, Recording · all cameras may be interrupted
Đang kiểm tra trạng thái bảo trì…|Checking maintenance status…
Không tự retry. Khi backend không phản hồi, dùng SSH. Diagnostics:|The action will not retry automatically. Use SSH when the backend is unavailable. Diagnostics:
(báo cáo trong /tmp/).|(report in /tmp/).
Admin · đọc log gần đây; không thực thi lệnh tùy ý. Nội dung nhạy cảm được lọc.|Admin · read recent logs. Sensitive content is filtered.
Đọc log|Read logs
Nguồn|Source
Tất cả (bundle)|All (bundle)
Thời gian|Time range
Giới hạn / nguồn|Limit per source
{0} dòng|{0} lines
Camera / từ khóa|Camera / keyword
Chưa đọc log. Chọn nguồn và bấm Đọc log.|Select a source and click Read logs.
Log giới hạn theo thời gian, số dòng và dung lượng. Báo cáo status.sh nằm trong /tmp/ của host, lấy qua SSH. Nginx access log đang tắt theo cấu hình cũ.|Logs are limited by age, line count and size. Get status.sh reports from the host’s /tmp/ over SSH. Nginx access logging is disabled.
ONLINE = có stream; REC = cấu hình ghi bật và có file cập nhật trong 3 phút. IDLE là bình thường nếu On Demand.|ONLINE = stream available. REC = recording is enabled and a file updated within three minutes. IDLE is normal for on-demand streams.
Dung lượng|Size
File cập nhật|Last file update
Đăng nhập quyền quản trị một lần. Phiên hết hạn sau 60 phút không thao tác quản trị hoặc tối đa 8 giờ.|Sign in once as Admin. The session expires after 60 minutes of inactivity or eight hours total.
Mật khẩu quản trị|Admin password
Xác nhận|Confirm
Thu gọn / mở menu|Toggle navigation
Chọn theme|Choose theme
Chức năng|Functions
Đóng thông báo|Dismiss message
CPU temperature · cảnh báo tham khảo ≥70°C, cao ≥80°C|CPU temperature · warning ≥70°C, high ≥80°C
Khung trước|Previous window
Khung sau|Next window
Tháng trước|Previous month
Tháng sau|Next month
Chọn thời điểm phát|Select playback time
Cổng nhà|Front gate
Đang tìm vị trí…|Finding position…
Đang tải video…|Loading video…
Không có cảm biến CPU/SoC khả dụng hoặc backend offline|CPU/SoC sensor unavailable or backend offline
· Không có cảm biến phù hợp|· No compatible sensor
{0} · Ngưỡng cảnh báo tham khảo 70 / 80 °C|{0} · Warning thresholds 70 / 80 °C
HLS lỗi · xem System Logs|HLS error · see System Logs
HLS đang tải|HLS loading
{0} · Đang xử lý… {1}s|{0} · Working… {1}s
Ngày/giờ không hợp lệ trong múi giờ đã chọn|Invalid date or time in the selected time zone
Chọn đủ ngày và giờ|Select a date and time
Không lưu được phiên Admin (cookie bị chặn).|The Admin session could not be saved (cookie blocked).
Đã khóa quyền Admin. Quyền xem camera vẫn giữ nguyên.|Admin session locked. Viewing is still available.
Tự khóa phiên Admin|Admin idle timeout
30 phút|30 minutes
60 phút|60 minutes
90 phút|90 minutes
Không khóa khi không thao tác|No idle lock
Phiên Admin vẫn có giới hạn 8 giờ kể từ lúc đăng nhập.|The Admin session still ends 8 hours after sign-in.
Thời gian tự khóa phiên Admin được đặt trong Cài đặt chung.|Set the Admin idle timeout in General Settings.
Cần đăng nhập Admin để đổi thời gian khóa phiên.|Sign in as Admin to change the idle timeout.
Chọn thời gian khóa phiên Admin hợp lệ.|Select a valid Admin idle timeout.
Đã lưu thời gian khóa phiên Admin.|Admin idle timeout saved.
Đang dùng: {0}|Using: {0}
Chưa ghi nhận event|No event received
Chưa đủ dữ liệu|Insufficient data
Đang thu thập|Collecting data
{0}/ngày|{0}/day
Quota tổng|Total quota
Nhập tên và RTSP URL.|Enter a name and RTSP URL.
Thêm camera {0}? {1}|Add camera {0}? {1}
Bắt đầu ghi SD liên tục.|Start continuous SD recording.
Chỉ kết nối khi xem.|Connect only while viewing.
Đã lưu {0}|Saved {0}
Đã lưu: {0}|Saved: {0}
Đã lưu tỷ lệ mặc định: {0}|Default aspect ratio saved: {0}
Nhập đầy đủ hostname, tài khoản và các kênh.|Enter a hostname, credentials and channels.
Thêm {0} kênh Hikvision ở mode {1}?|Add {0} Hikvision channels in {1} mode?
Tắt audio relay|Disable audio relay
Đang kiểm tra audio…|Checking audio…
Live View đã dừng · Recording không bị ảnh hưởng|Live view stopped · Recording continues
Chọn camera hoặc SD/HD để xem lại.|Select a camera or SD/HD to resume viewing.
Chưa có trạng thái backend|No backend status
Đang ghi {0} (file cập nhật <3 phút) · Mode {1}|Recording {0} (file updated <3 min ago) · Mode {1}
Đã bật ghi, chưa xác nhận file mới · {0}|Recording enabled, pending a new file · {0}
Chưa biết trạng thái {0}|Unknown status {0}
Không bật ghi · Mode {0}|Recording disabled · Mode {0}
VMD vừa nhận (≤3s)|VMD just received (≤3s)
Yêu cầu ghi SD dự phòng: {0}|SD fallback requested: {0}
Không phát hiện audio|No audio detected
Chưa biết (stream idle/offline)|Unknown (stream idle or offline)
Không có camera phù hợp bộ lọc. Chọn All và áp dụng lại.|No cameras match. Select All and apply the filter again.
Chưa có camera. Mở Configuration để thêm camera.|No cameras configured. Open Configuration to add one.
Xem một camera|View one camera
Đang mở trình xem…|Opening viewer…
Camera thiếu HD sẽ dùng SD.|Cameras without HD use SD.
SD không tạo thêm luồng từ DVR nếu SD đang được ghi.|Live view reuses the SD stream while SD is recording.
AAC gốc · Nếu chưa có tiếng, nhấn biểu tượng loa trên player.|Original AAC · Use the speaker control to enable sound.
AAC relay · Bấm biểu tượng loa trên video để nghe. Chỉ chuyển mã audio; hình và bản ghi gốc không đổi.|AAC relay · Use the speaker control to enable sound. Only audio is transcoded.
Backend offline · chưa xác định|Backend offline · Unknown
Backend offline · trạng thái chưa xác định|Backend offline · Status unknown
Tối đa {0} GiB (hard cap) · còn trống {1}|Maximum {0} GiB (hard cap) · {1} free
Chưa có mode được Web UI quản lý.|No recording mode managed by the Web UI.
{0}: {1}. {2}Thay đổi có thể reconnect stream đang ghi. Tiếp tục?|{0}: {1}. {2}This change may reconnect the recording stream. Continue?
HD làm tăng băng thông và dung lượng. |HD increases bandwidth and storage use.
Đã lưu chế độ {0}|Saved mode {0}
Save nguồn HA, đợi Connected rồi Edit để tải entity list.|Save the HA source, wait until connected, then edit to load the entity list.
Một camera, ví dụ cam10=SD. Chỉ chạy khi chọn Event Mode; tối đa 2 worker chạy đồng thời trên host.|One camera, for example cam10=SD. Runs only in an event mode, with up to two concurrent workers per host.
HTTP(S) device_service hoặc event service. cam09=* chỉ cho một camera; nhiều camera dùng source token. CA/pin; NAT override chỉ khi cần.|Use an HTTP(S) device_service or event service. cam09=* is for a single camera. For multiple cameras, use source tokens. Verify with CA or pin and override NAT only when necessary.
http(s)://HA:8123 hoặc ws(s)://HA:8123; token dài hạn. cam10=binary_sensor.motion. Save không mapping rồi Edit khi connected để chọn entity. Không cần YAML.|Use http(s)://HA:8123 or ws(s)://HA:8123 and a long-lived token, for example cam10=binary_sensor.motion. Save without a mapping, then edit when connected to select an entity. YAML is optional.
mqtt(s)://broker:1883; cam10=topic/exact. Publish lại trạng thái mỗi 20s; bỏ qua retained.|Use mqtt(s)://broker:1883 and an exact topic such as cam10=topic/exact. Republish state every 20 seconds. Retained events are ignored.
cam10=event. Token ngẫu nhiên ≥32 ký tự. Sender heartbeat + state timestamp + id; chỉ LAN/VPN.|Example: cam10=event. Use a random token of at least 32 characters and send heartbeat, state timestamp and ID. Use LAN or VPN only.
cam10=manual. Event mode cho phép Admin trigger, không tự phát hiện.|Example: cam10=manual. In event mode an Admin can trigger events manually.
Token tạo mới; copy và lưu trước khi Save.|Token generated. Copy and store it before saving.
Đã copy token đang nhập.|Token copied.
Clipboard không khả dụng; copy thủ công rồi Save.|Clipboard unavailable. Copy manually, then save.
Đã gửi manual {0}|Manual request sent: {0}
Để trống giữ mật khẩu|Leave blank to keep password
Mật khẩu DVR|DVR password
{0}/{1} nguồn đã kết nối · {2} camera đã gán|{0}/{1} sources connected · {2} cameras mapped
Không có mapping hợp lệ|No valid mapping
Chờ kiểm tra|Waiting for check
Mapping ví dụ: cam01=1 hoặc cam10=binary_sensor.motion|Mapping example: cam01=1 or cam10=binary_sensor.motion
Không xác thực TLS; chỉ dùng test. Tiếp tục?|TLS verification is disabled. Continue testing?
Đã lưu Event Source. Chọn Event Mode và kiểm tra trạng thái.|Event source saved. Select an event mode and check its status.
Xóa nguồn, credentials và lịch sử event của nguồn này? Video giữ nguyên; Event Mode fallback SD.|Delete this source, its credentials and event history? Video is kept and event recording falls back to SD.
Tắt nguồn? Giữ cấu hình, Event Mode fallback SD.|Disable this source? Configuration is kept and event recording falls back to SD.
Đang reconnect; xem trạng thái nguồn trong danh sách.|Reconnecting. Check the source status in the list.
Đã cập nhật nguồn.|Source updated.
Đã yêu cầu kiểm tra các nguồn ISAPI. Kết quả cập nhật theo từng camera; nguồn mất kết nối sẽ kiểm tra khi kết nối lại.|ISAPI checks requested. Results update for each camera. Disconnected sources will be checked after reconnecting.
Áp dụng quota? Nếu vượt ngưỡng, video cũ sẽ bị xóa tự động.|Apply quota? Recordings over the limit will be deleted automatically.
Đã lưu quota. Cleanup sẽ thực thi theo chu kỳ.|Quota saved. Cleanup runs on schedule.
{0} file · {1} · {2} · xác nhận trong {3}s|{0} files · {1} · {2} · Confirm within {3}s
Không có file đủ điều kiện|No eligible files
Xóa vĩnh viễn các file trong bản xem trước?|Permanently delete the previewed files?
Đã xóa {0} file, {1}. File đã thay đổi được bỏ qua.|Deleted {0} files, {1}. Modified files were skipped.
{0} · {1} file · {2} sẵn sàng|{0} · {1} files · {2} ready
{0} · chưa thấy bản ghi|{0} · No recordings found
{0} · Có event|{0} · Event exists
Tháng {0}/{1}|Month {0}/{1}
Đang kiểm tra bản ghi…|Checking recordings…
{0} · {1} · {2} ngày có file ({3})|{0} · {1} · {2} days with files ({3})
Chưa có camera|No cameras configured
Đang tải timeline…|Loading timeline…
Có bản ghi {0} tại vị trí này|{0} recording available at this position
Khoảng trống — Auto sẽ dừng.|Gap — Auto will stop.
Khoảng trống — có segment kế tiếp.|Gap — A later segment is available.
Chưa tìm thấy video tại vị trí này|No video found at this position
{0} segment · timeline ước tính theo file|{0} segments · Timeline estimated from files
Tải file {0} gốc|Download original {0} file
Tải MP4 {0}|Download MP4 {0}
Chọn|Select
Không tải được HLS player; thử MP4 Range hoặc Blob.|Could not load the HLS player. Try MP4 Range or Blob.
Nhấn Play trên video để bắt đầu (trình duyệt có thể chặn autoplay).|Press Play to start. Your browser may block autoplay.
Đang lập playlist HLS VOD…|Building the HLS VOD playlist…
Trình duyệt không hỗ trợ HLS; thử MP4 Range hoặc Blob.|This browser does not support HLS. Try MP4 Range or Blob.
HLS lỗi: {0} · thử MP4 Range hoặc Blob.|HLS error: {0} · Try MP4 Range or Blob.
HLS VOD · {0} segment · {1} · khoảng trống được bỏ qua · {2}{3}|HLS VOD · {0} segments · {1} · Gaps skipped · {2}{3}
không có audio|No audio
không audio|No audio
Auto: hết khoảng phát đã chọn.|Auto: reached the end of the selected playback window.
Auto: đang tìm bản ghi tốt nhất…|Auto: finding the best recording…
Auto: không có bản ghi tiếp theo hoặc gặp khoảng trống.|Auto: no next recording or a gap was found.
Auto: khoảng phát không hợp lệ|Auto: invalid playback window
Trình duyệt không hỗ trợ HLS. Thử MP4 Range.|This browser does not support HLS. Try MP4 Range.
Auto HLS lỗi: {0} · chọn lại mốc hoặc MP4 Range.|Auto HLS error: {0} · Select a different time or try MP4 Range.
Không tìm thấy file hoàn thành trong khung giờ.|No completed file found in the time window.
MP4 Range · phát file gốc một segment (có audio nếu bản ghi có).|MP4 Range · Plays one original segment with its recorded audio.
Camera archived: dùng HLS hoặc MP4 Range.|Camera archived: use HLS or MP4 Range.
Không có file hoàn thành trong khung giờ.|No completed file in the time window.
Đang tải clip tương thích…|Loading compatible clip…
Clip vượt 32 MiB. Dùng MP4 Range hoặc HLS.|The clip exceeds 32 MiB. Use MP4 Range or HLS.
Blob · tối đa 1 phút.|Blob · Up to 1 minute.
Auto: lỗi phát video; chọn lại mốc hoặc MP4 Range.|Auto: playback error. Select another time or use MP4 Range.
Video error {0}. Thử phương thức khác hoặc tải file gốc.|Video error {0}. Try another method or download the original.
Đang phát: {0}|Playing: {0}
Archive camera trước, sau đó chọn Delete Camera để xóa vĩnh viễn.|Archive the camera before permanently deleting it.
Legacy — migrate trước|Legacy — migrate first
Lưu thay đổi? Đổi URL có thể reconnect camera, video cũ giữ nguyên ID.|Save changes? Updating the URL may reconnect the camera. Old recordings keep their ID.
Đã lưu; chờ MediaMTX đồng bộ.|Saved. Waiting for MediaMTX to sync.
Đã cập nhật camera.|Camera updated.
Archive {0}? Dừng ghi/live; giữ video cũ, quota vẫn áp dụng.|Archive {0}? Live and recording stop. Old clips are kept and quotas apply.
Restore {0} ở OFF?|Restore {0} with recording off?
Xóa vĩnh viễn {0} khỏi registry? Nếu muốn giữ video, hãy giữ camera ở Archive.|Permanently remove {0} from the registry? Keep the camera archived to retain its video.
XÓA TOÀN BỘ video của {0}? OK = cho phép xóa video; Cancel = chỉ xóa camera nếu không còn video.|DELETE ALL video for {0}? OK allows video deletion. Cancel removes the camera only if no video remains.
Nhập DELETE CAMERA để xác nhận:|Type DELETE CAMERA to confirm:
Đã xóa {0} · {1} file video.|Deleted {0} · {1} video files.
Kênh Hikvision phải từ 1–64.|Hikvision channel must be between 1 and 64.
Đã copy URL mẫu {0} (không chứa mật khẩu thật).|Copied sample {0} URL (no real credentials).
Copy URL mẫu {0}|Copy sample {0} URL
Đang kiểm tra {0} (tối đa 25s)...|Checking {0} (up to 25s)…
Không có track audio|No audio track
{0} · Audio Không có track audio|{0} · Audio No audio track
Kiểm tra phiên bản mới|Check new version
Đang kiểm tra phiên bản…|Checking for a new version…
Đang dùng phiên bản mới nhất ({0}).|You are using the latest version ({0}).
Có phiên bản mới {0}.|New version {0} is available.
Có phiên bản mới {0}; App Store chưa sẵn sàng.|New version {0} is available; the App Store is not ready yet.
Không kiểm tra được phiên bản. Thử lại sau.|Could not check for a new version. Try again later.
Phản hồi JSON không hợp lệ (HTTP {0}).|Invalid JSON response (HTTP {0}).
Đang thử đọc lại trạng thái…|Retrying status request…
Không hiển thị được trạng thái Backend|Could not display backend status
Kiểm tra dịch vụ hiện tại và đóng tác vụ trước nếu đã sẵn sàng?|Check current services and close the previous job if ready?
Chưa đọc được trạng thái dịch vụ.|Could not read service status.
Dịch vụ chưa sẵn sàng. Kiểm tra Storage Guard và log dịch vụ.|Service is not ready. Check Storage Guard and service logs.
Mật khẩu backup tối thiểu 12 ký tự.|Backup password must be at least 12 characters.
Hiện mật khẩu|Show password
Ẩn mật khẩu|Hide password
Gói mã hóa lưu camera, nguồn sự kiện, MQTT Discovery, đích sao lưu video, thông báo, retention và ảnh sự kiện. Khi chuyển máy, kiểm tra lại đường dẫn, broker và đích sao lưu trước khi bật tác vụ. Hãy sao lưu video riêng và dùng mật khẩu Admin, Viewer của host đích.|The encrypted backup saves cameras, event sources, MQTT Discovery, video backup destinations, notifications, retention and event snapshot settings. When moving hosts, verify paths, the broker and backup destinations before enabling jobs. Back up video separately and use the Admin and Viewer passwords of the target host.
Backup đã được mã hóa. Lưu file và mật khẩu ở hai nơi an toàn.|Backup encrypted. Keep the file and password in separate secure locations.
Chọn backup hợp lệ (<500 KB) và mật khẩu.|Select a valid backup (<500 KB) and enter the password.
RESTORE cấu hình? Có thể bật ghi HD, thay đổi mode và quota. Chỉ merge ID cùng nguồn; dùng registry trống cho host mới.|Restore configuration? This may enable HD recording and change modes or quotas. Only IDs with matching sources merge. Use an empty registry for a new host.
Đã khôi phục {0} camera, {1} nguồn sự kiện (tạm tắt), {2} đích sao lưu, {3} đích thông báo và {4} quy tắc retention.|Restored {0} cameras, {1} event sources (disabled), {2} backup destinations, {3} notification targets and {4} retention rules.
Bỏ qua {0} mục tích hợp đã có cấu hình trên host đích.|Skipped {0} integration items already configured on the target host.
MQTT Discovery đã khôi phục ở trạng thái tắt.|MQTT Discovery restored in the disabled state.
Cấu hình ảnh sự kiện đã khôi phục.|Event snapshot settings restored.
Nhập mật khẩu mới và nhập lại đúng.|Enter the new password twice.
Cần mật khẩu mới từ 1 đến 256 ký tự và xác nhận CHANGE.|Enter a new password of 1 to 256 characters and confirm CHANGE.
Đã đổi mật khẩu quản trị. Các phiên Admin cũ đã bị khóa.|Admin password changed. Previous sessions have been locked.
Chưa phản hồi|No response
Chưa xác định|Unknown
Đã tiếp nhận|Accepted
Đang xử lý|In progress
Thành công|Succeeded
Chưa thành công|Failed
Sẵn sàng|Ready
Dịch vụ|Service
Sẵn sàng. Chọn dịch vụ cần khởi động lại.|Ready. Select a service to restart.
Backend chưa phản hồi; đang chờ kiểm tra. {0}|Backend unavailable. Waiting for a check. {0}
Chưa đọc được trạng thái bảo trì.|Maintenance status is unavailable.
Đang xử lý yêu cầu bảo trì.|A maintenance request is in progress.
Tác vụ trước chưa rõ kết quả. Kiểm tra log bảo trì trước khi thử lại.|The previous restart could not be verified. Check the maintenance logs before retrying.
Đang chờ hết thời gian bảo trì: còn {0} giây.|Maintenance cooldown: {0} seconds remaining.
Kiểm tra để mở khóa|Check and unlock
Đã kiểm tra|Acknowledged
Đã kiểm tra dịch vụ hiện tại và đóng tác vụ chưa xác định.|Current service was checked and the unverified maintenance job was closed.
Kiểm tra dịch vụ hiện tại và đóng tác vụ trước nếu App đã sẵn sàng?|Check the current service and close the previous job if the App is ready?
Cần đăng nhập Admin để kiểm tra lại tác vụ bảo trì.|An Admin session is required to check maintenance.
Chưa đọc được trạng thái dịch vụ trong App.|Could not read the service status in the App.
Dịch vụ chưa sẵn sàng. Kiểm tra Storage Guard và log App.|Service is not ready. Check Storage Guard and the App logs.
API bảo trì không hỗ trợ|Maintenance API unsupported
Restart Backend? Event Engine, Playback và phiên Admin sẽ gián đoạn. Video đã lưu không bị chủ động xóa.|Restart Backend? Events, playback and the Admin session will be interrupted. Stored clips are kept.
Restart MediaMTX? TẤT CẢ camera Live View và Recording sẽ gián đoạn. Kiểm tra mount trước khi restart.|Restart MediaMTX? Live view and recording will be interrupted for all cameras. Check storage before restarting.
Không xác nhận được yêu cầu|Could not confirm the request
Đã tiếp nhận restart {0}; đang chờ dịch vụ phục hồi.|Restart request accepted for {0}. Waiting for service recovery.
Không xác nhận được restart {0}; kiểm tra qua SSH trước khi thử lại.|Could not confirm restart of {0}. Check via SSH before retrying.
Hết thời gian theo dõi restart {0}; kiểm tra qua SSH. Không tự gửi lại.|Timed out monitoring restart of {0}. Check via SSH. The request will not retry automatically.
{0} · Không gửi lại tự động; kiểm tra trạng thái tác vụ.|{0} · Check the maintenance status before retrying.
{0} · {1} · Không tự gửi lại.|{0} · {1} · The request is not retried automatically.
Reconnect {0}? Live View / ghi hình của stream này có thể gián đoạn ngắn. Không đổi Recording Mode. Tiếp tục?|Reconnect {0}? Live view and recording may briefly stop. Recording mode stays the same. Continue?
Không xác nhận được kết quả reconnect|Could not confirm the reconnect result
Kiểm tra stream; chỉ reconnect thủ công nếu lỗi kéo dài.|Check the stream and reconnect manually if the error persists.
Không phát hiện cụm lỗi trong mẫu này.|No error cluster was detected in the sample.
{0} · {1} dòng hiển thị · {2} phút · tối đa {3} dòng/nguồn|{0} · {1} lines shown · {2} minutes · up to {3} lines per source
Đang đọc log…|Reading logs…
Cần đăng nhập Admin.|Admin sign-in required.
Phiên Admin đã hết hạn.|Your Admin session has expired.
API log không hợp lệ|Invalid log API response
Không đọc được log: {0}|Could not read logs: {0}
Đang kiểm tra…|Checking…
Báo cáo chưa đầy đủ (giới hạn dung lượng).|Report truncated (size limit).
Bấm Đọc log để tải lựa chọn mới.|Click Read logs to apply the new selection.
Đọc một nguồn log trước khi bật Auto refresh.|Read one log source before enabling auto refresh.
Đã copy log đang hiển thị.|Displayed logs copied.
Trình duyệt chặn clipboard; dùng Download hoặc chọn văn bản để copy.|The browser blocked clipboard access. Download the logs or select the text to copy it.
Action không hợp lệ.|Invalid action.
Aspect Ratio không hợp lệ.|Invalid aspect ratio.
Archive camera trước khi xóa vĩnh viễn.|Archive the camera before deleting it permanently.
Bản ghi đã hết retention hoặc bị xóa.|The recording expired or was deleted.
Bản ghi đang thay đổi.|The recording is being updated.
Bản ghi không còn tồn tại.|The recording is unavailable.
Bản xem trước hết hạn. Tạo lại.|The preview expired. Generate a new preview.
Bật nguồn trước khi test.|Enable the source before testing.
Camera chưa có Main-stream.|This camera has no main stream.
Camera chưa thuộc registry động.|This camera is outside the managed registry.
Camera đã lưu trữ; khôi phục trước khi đổi mode.|Restore the archived camera before changing its mode.
Camera đã lưu trữ.|The camera is archived.
Camera đã map nguồn khác. Gỡ mapping cũ trước.|Remove the camera's existing source mapping first.
Camera hoặc khoảng thời gian không hợp lệ.|Invalid camera or time range.
Camera hoặc stream không tồn tại / đã archive.|Camera or stream unavailable or archived.
Camera hoặc tháng không hợp lệ.|Invalid camera or month.
Camera không hợp lệ.|Invalid camera.
Camera/stream không hợp lệ.|Invalid camera or stream.
Cần đăng nhập Admin để chạy Diagnostics.|Sign in as Admin to run Diagnostics.
Cần đăng nhập Admin để reconnect stream.|Sign in as Admin to reconnect the stream.
Cần đăng nhập Admin để restart dịch vụ.|Sign in as Admin to restart the service.
Cần đăng nhập Admin để xem log.|Sign in as Admin to view logs.
Cần mật khẩu quản trị Mini NVR.|Enter the Mini NVR Admin password.
Cần xác nhận {0}.|Confirmation required: {0}.
Chỉ hỗ trợ URL rtsp:// hoặc rtsps:// hợp lệ.|Enter a valid rtsp:// or rtsps:// URL.
Chờ ít nhất 20 giây giữa các lần reconnect.|Wait at least 20 seconds between reconnects.
Chọn 1–32 kênh khác nhau từ 1 đến 64.|Select 1–32 distinct channels between 1 and 64.
Chọn nguồn.|Select a source.
Chọn phương thức xóa.|Select a deletion method.
Cleanup đang chạy, thử lại sau.|Cleanup is running. Try again later.
Đang đọc log; thử lại sau.|Logs are being read. Try again later.
Diagnostics đang chạy.|Diagnostics is already running.
Định dạng backup không hợp lệ.|Invalid backup format.
Định dạng không hợp lệ.|Invalid format.
Dung lượng an toàn không đủ.|Insufficient safe storage capacity.
Endpoint không được có query.|The endpoint must not contain a query string.
Endpoint không hợp lệ.|Invalid endpoint.
Entity ID không hợp lệ.|Invalid entity ID.
File chưa hoàn thành.|The file is incomplete.
File rỗng.|The file is empty.
Giá trị cấu hình không hợp lệ.|Invalid configuration value.
Giới hạn log không hợp lệ.|Invalid log limit.
ID bản ghi không hợp lệ.|Invalid recording ID.
ID camera không hợp lệ.|Invalid camera ID.
JSON không hợp lệ.|Invalid JSON.
Origin không hợp lệ.|Invalid origin.
Sai mật khẩu quản trị.|Incorrect Admin password.
Quá nhiều lần thử; đợi 60 giây.|Too many attempts. Wait 60 seconds.
Timestamp (mẫu log đã tải, có giới hạn): HLS {0} · Recorder late {1} · Other {2}. {3}|Timestamps (bounded log sample): HLS {0} · Recorder late {1} · Other {2}. {3}
Đã xóa log khỏi giao diện.|Cleared the displayed logs.
Bản mới Mini NVR {0} (đang chạy {1})|New Mini NVR {0} available (running {1})
Standalone: nâng cấp bằng upgrade-version.sh hoặc gói ZIP trong cửa sổ bảo trì.|Standalone: upgrade with upgrade-version.sh or the release ZIP during maintenance.
Docker Compose: cập nhật tag image mới rồi recreate container.|Docker Compose: update the image tag and recreate the container.
Home Assistant OS: có thể cập nhật trong App Store.|Home Assistant OS: update available in the App Store.
Home Assistant OS: đã có trên GitHub, catalog chưa cập nhật.|Home Assistant OS: available on GitHub; catalog not updated yet.
Mở GitHub Release|Open GitHub Release
Ẩn thông báo phiên bản|Dismiss update notice
Máy chủ hoặc proxy phản hồi chậm (HTTP 504). Đang giữ bảng dữ liệu gần nhất.|The server or proxy timed out (HTTP 504). Keeping the last loaded table.
CSDL tác vụ đang bận (khóa SQLite). Thử lại sau giây lát.|Task database is busy (SQLite lock); try again shortly.
Lỗi truy vấn CSDL tác vụ; xem nhật ký hệ thống.|Task database query failed; check system journal.
Đã xóa {0} tác vụ đã kết thúc.|Deleted {0} completed jobs.
Không có tác vụ đã kết thúc để xóa.|No completed jobs to delete.
Dọn tác vụ mất đích|Clean orphaned jobs
Không có tác vụ đang chờ nào bị mất đích.|No queued jobs have missing destinations.
Tác vụ đang chờ có đích không còn trong cấu hình: {0}|Queued jobs with missing destinations: {0}
{0} tác vụ|{0} jobs
Xác nhận hủy tác vụ mất đích|Confirm cancel orphaned jobs
Đã chuyển {0} tác vụ mất đích sang Đã hủy. Dùng Xóa lịch sử đã kết thúc để xóa.|Moved {0} orphaned jobs to Cancelled. Use Clear completed history to delete them.
Trang {0}/{1} · {2} tác vụ|Page {0}/{1} · {2} jobs
GIÁM SÁT|MONITORING
QUẢN LÝ|MANAGEMENT
TÀI NGUYÊN|RESOURCES
Màu nhấn|Accent color
Đơn sắc|Monochrome
Xanh|Blue
Hổ phách|Amber
Lưu trữ|Storage
Nhiệt độ|Temperature
Làm mới trạng thái ngay|Refresh status now
Mở mục khởi động lại Backend|Open Backend restart controls
Mở mục khởi động lại MediaMTX|Open MediaMTX restart controls
Áp dụng|Apply
Ảnh sự kiện|Event snapshots
MQTT Discovery · 1 kho sao lưu|MQTT Discovery · 1 backup destination
MQTT Discovery · {0} kho sao lưu|MQTT Discovery · {0} backup destinations
· ước tính|· est.
Khởi động lại Backend|Restart Backend
Khởi động lại MediaMTX|Restart MediaMTX
Restart thành công; dịch vụ và API đã phục hồi. Kiểm tra camera/recording riêng.|Restart succeeded. The service and API have recovered. Check cameras and recording separately.
Hết thời gian theo dõi; kiểm tra trạng thái và log dịch vụ trước khi thử lại.|Monitoring timed out. Check the service status and logs before retrying.
Đang có bảo trì khác; không restart.|Another maintenance job is in progress. Restart skipped.
Đang restart và kiểm tra phục hồi.|Restarting and checking recovery.
Chưa xác nhận dịch vụ/API phục hồi trong thời gian kiểm tra; xem log bảo trì và trạng thái dịch vụ.|Service and API recovery could not be confirmed. Check maintenance logs and service status.
Restart không được xác nhận; xem log bảo trì và trạng thái dịch vụ.|Restart could not be confirmed. Check maintenance logs and service status.
Trực tiếp|Live View
Xem lại|Playback
Camera & Ghi hình|Cameras & Recording
Lưu trữ & Sao lưu|Storage & Backup
Tích hợp|Integrations
Hệ thống|System
Ổ ghi|Disk
Sao lưu|Backup
Tự dọn|Retention
Chế độ ghi|Recording modes
Nguồn sự kiện|Event sources
Tìm ONVIF|ONVIF Discovery
Thêm hàng loạt|Bulk Add
Thêm|Add
+ Thêm đích|+ Add destination
Thêm camera|Add Camera
Thêm nguồn|Add source
Sửa|Edit
Tắt nguồn|Disable source
Xóa|Delete
Xóa bản ghi…|Delete recordings…
Tất cả|All
Xong|Done
Lịch sử thông báo|Notification History
Giao diện mặc định|Default theme
Tối|Dark
Sáng|Light
Tỷ lệ khung hình mặc định|Default aspect ratio
Mặc định Live|Live defaults
Đổi mật khẩu Admin|Change Admin password
Sao lưu cấu hình|Configuration backup
Xuất backup|Export backup
Nhập backup|Import backup
Lưu|Save
Chạy Quick|Run Quick
Cài đặt chung|General Settings
Thiết bị & Hệ điều hành|Host & Operating System
Trạng thái camera|Camera Status
Sự kiện|Events
Tệp ghi|Segments
Tải file gốc|Download MP4
Bộ lọc nâng cao|Advanced filters
Tùy chọn phát lại|Playback options
Ổ ghi:|Recording disk:
Thu gọn / mở menu|Collapse / expand menu
Thu gọn menu|Collapse menu
Đổi ngôn ngữ|Switch language
Chọn theme|Select theme
← Trước|← Previous
Sau →|Next →
Nhập lại|Confirm password
Mật khẩu mã hóa (tùy chọn)|Encryption password (optional)
Xuất backup không mã hóa? File có thể chứa mật khẩu camera, thông tin tích hợp và token.|Export an unencrypted backup? The file can contain camera passwords, integration settings and tokens.
Đã xuất backup không mã hóa. Giữ file ở nơi riêng tư.|Unencrypted backup exported. Keep the file private.
Nhập mật khẩu để mở backup đã mã hóa.|Enter the password for the encrypted backup.
Chọn file backup dưới 500 KB.|Choose a backup file under 500 KB.
Xóa mật khẩu|Clear password
Cổng|Port
Đích sao lưu|Backup destinations
Tùy chọn|Options
Sửa camera|Edit camera
Lưu trữ camera|Archive camera
Khôi phục|Restore
Tên|Name
Kênh|Channel
Chế độ|Mode
Thu phóng|Zoom
File gần nhất|Latest clip
Thông báo quan trọng|Important notifications
Xóa tất cả|Clear all
Không có thông báo quan trọng.|No important notifications.
Xóa thông báo|Remove notification
Dừng Live|Stop Live
Phát lại Live|Resume Live
Dừng tất cả camera|Stop all cameras
Kết nối lại luồng|Reconnect streams
Kết nối lại|Reconnect
Lịch bản ghi|Recording calendar
Dung lượng/ngày & năm|Storage per day & year
Đến ngưỡng dung lượng|Time until storage limit
nếu không xóa|without deletion
Kiểm tra|Check
Tiếp tục|Resume
Phát|Play
Đang tải lên {0}%|Uploading {0}%
Không phát được bản sao.|Could not play this backup copy.
{0} / {1} GiB · ước tính {2}|{0} / {1} GiB · est. {2}
{0}/năm|{0}/year
Đang chờ {0}|Queued {0}
Lỗi {0}|Failed {0}
Hiển thị {0}–{1} / {2}|Showing {0}–{1} / {2}
↑ Bản mới {0} · GitHub|↑ New {0} · GitHub
Dừng tất cả camera trên màn hình|Stop all cameras on screen
Kết nối lại tất cả camera trên màn hình|Reconnect all cameras on screen
Chuyển SD / HD|Toggle SD / HD
Xem log|View logs
Toàn màn hình|Fullscreen
Bỏ qua bản cập nhật|Dismiss update
Chi tiết luồng|Stream Details
HD liên tục|Continuous HD
SD liên tục|Continuous SD
Luồng|Stream
Giờ|Time
Thời lượng|Duration
Bật|On
Tắt|Off
Đã lưu RTSP — bấm mắt để xem|RTSP saved — click eye icon to view
Hiện RTSP SD|Show RTSP SD
Ẩn RTSP SD|Hide RTSP SD
Hiện RTSP HD|Show RTSP HD
Ẩn RTSP HD|Hide RTSP HD
Chế độ ghi hình|Recording mode
Không thay đổi.|No changes made.
Ghi hình|Recording
Tải|Download
Đang ghi|Pending
Sự kiện / Nguồn|Event / Source
File cập nhật|Last update
Tải file {0}|Download {0}
Tắt đích {0}? Sẽ buộc dừng sao lưu, hủy toàn bộ tiến trình và xóa hết log lịch sử của đích này.|Disable {0}? This will stop backup, cancel all jobs and clear all history logs for this destination.
`, 'vi');
uiCatalog(`
Destination|Đích
Time|Thời gian
SHA-256 / Error|SHA-256 / Lỗi
Password|Mật khẩu
Camera IDs|ID camera
Access key|Khóa truy cập
Secret access key|Khóa bí mật
Session token|Token phiên
Bucket|Bucket lưu trữ
HTTPS endpoint|Điểm cuối HTTPS
Mount|Điểm gắn
Mount path|Đường dẫn mount
Mount source|Nguồn mount
Region|Vùng
Prefix|Tiền tố
Subdirectory|Thư mục con
Domain|Miền
Port|Cổng
Host|Máy chủ
CA bundle path|Đường dẫn CA
Addressing style|Kiểu địa chỉ
Virtual host|Máy chủ ảo
OAuth settings|Cấu hình OAuth
OAuth client ID|Mã OAuth client
OAuth client secret|Bí mật OAuth client
OAuth redirect URI|URI chuyển hướng OAuth
Drive folder ID|ID thư mục Drive
Priority|Độ ưu tiên
Delete mode|Cách xóa
All cameras|Tất cả camera
Archive source unavailable|Không đọc được nguồn sao lưu
Operation unavailable. Check destination, mount and private settings.|Không thực hiện được. Kiểm tra đích, điểm gắn và cấu hình riêng.
Task database is busy (SQLite lock); try again shortly.|CSDL tác vụ đang bận (khóa SQLite). Thử lại sau giây lát.
Task database query failed; check system journal.|Lỗi truy vấn CSDL tác vụ; xem nhật ký hệ thống.
Preview has expired or destination changed|Bản xem trước đã hết hạn hoặc đích đã thay đổi
Destination busy; try again|Đích đang bận tác vụ khác; thử lại sau
Archive playback is active; try again|Đang phát lại từ đích sao lưu; thử lại sau
Archive destination unavailable|Đích sao lưu không khả dụng
Use the Home Assistant Drive callback page under /local/ or connect from the direct Mini NVR address.|Dùng trang callback Drive trong /local/ của Home Assistant hoặc kết nối từ địa chỉ Mini NVR trực tiếp.
Install mini-nvr-drive-oauth.html in Home Assistant config/www and register its HTTPS URL in Google Cloud.|Chép mini-nvr-drive-oauth.html vào config/www của Home Assistant và đăng ký URL HTTPS của tệp trong Google Cloud.
Download Drive callback file|Tải tệp callback Drive
Confirm removal from backup history|Xác nhận xóa tác vụ khỏi lịch sử sao lưu
LAN interface|Giao diện LAN
ONVIF devices|Thiết bị ONVIF
ONVIF Camera Wizard|Trình cấu hình camera ONVIF
Notification Center|Trung tâm thông báo
Event Gallery|Thư viện sự kiện
Event Snapshot|Ảnh sự kiện
Retention|Chính sách lưu giữ
Retention dry-run|Xem trước dọn kho
Cron / cleanup|Cron / dọn kho
Quota (GiB)|Hạn mức (GiB)
Auto (platform)|Tự động (theo nền tảng)
Zoom|Thu phóng
Hostname / IPv4|Tên máy / IPv4
Bitrate|Tốc độ bit
Invalid MQTT TLS setting|Tùy chọn TLS không hợp lệ
Disable discovery and wait for retained cleanup before changing broker or TLS|Tắt Discovery và đợi dọn dữ liệu MQTT đã lưu trước khi đổi broker hoặc TLS
broker unavailable, MQTT transport or authentication failed|Không kết nối được broker. Kiểm tra cổng, TLS và tài khoản MQTT
Light|Sáng
Dark|Tối
System|Hệ thống
Theme|Giao diện
Theme: System|Giao diện: hệ thống
Theme: system|Giao diện: hệ thống
Theme: light|Giao diện: sáng
Theme: dark|Giao diện: tối
WORKSPACE|KHU VỰC LÀM VIỆC
Live View|Xem trực tiếp
Playback|Phát lại
Storage|Lưu trữ
Recording|Ghi hình
Configuration|Cấu hình
Admin Login|Đăng nhập Admin
Admin Logout|Đăng xuất Admin
Admin confirmation|Xác nhận Admin
Host CPU|CPU máy chủ
CPU Temp|Nhiệt độ CPU
SoC Temp|Nhiệt độ SoC
Stop|Dừng
All|Tất cả
Online|Trực tuyến
Recording enabled|Đã bật ghi hình
Event mode|Chế độ sự kiện
Event / Post|Sự kiện / Ghi thêm
Fallback / Offline|Dự phòng / Mất kết nối
All sources|Tất cả nguồn
Camera ID|ID camera
Stream|Luồng
Refresh|Làm mới
Skip gaps (Auto)|Bỏ qua khoảng trống (Auto)
▶ Play HLS|▶ Phát HLS
Original / Auto|Gốc / Tự động
Force 16:9|Ép 16:9
Force 4:3|Ép 4:3
Crop / Cover|Cắt để lấp khung
Event|Sự kiện
Provider|Nhà cung cấp
All providers|Tất cả nhà cung cấp
← Previous event|← Sự kiện trước
Next event →|Sự kiện sau →
Size|Dung lượng
Storage Overview|Tổng quan lưu trữ
Recording bitrate|Bitrate ghi hình
Apply quota|Áp dụng quota
Recording Management|Quản lý ghi hình
Unified Event Recording|Ghi hình theo sự kiện
Manual camera|Camera điều khiển thủ công
Duration (s)|Thời lượng (giây)
Manual start|Bắt đầu thủ công
Manual stop|Dừng thủ công
+ Add source|+ Thêm nguồn
Check ISAPI Configuration (all)|Kiểm tra tất cả cấu hình ISAPI
Motion DVR|Chuyển động DVR
Center|Trung tâm
Schedule|Lịch
Last Event|Sự kiện gần nhất
Detection FPS|FPS phát hiện
Changed pixel fraction|Tỷ lệ pixel thay đổi
Pixel delta|Chênh lệch pixel
Explicit NAT override|Cho phép NAT thủ công
ONVIF topic suffix|Hậu tố topic ONVIF
Boolean item|Mục Boolean
Source item|Mục nguồn
Active state/payload|Trạng thái / payload bật
Inactive state/payload|Trạng thái / payload tắt
HA entities (Edit after connected)|Entity HA (chỉnh sửa sau khi kết nối)
Add entity mapping|Thêm ánh xạ entity
Generate webhook token|Tạo token webhook
Copy entered token|Sao chép token
Software Motion|Phát hiện chuyển động phần mềm
Manual Only|Chỉ thủ công
Endpoint / Origin|Điểm cuối / Origin
Username|Tên đăng nhập
Password / Token|Mật khẩu / Token
Heartbeat timeout (s)|Thời gian chờ heartbeat (giây)
Reconnect delay (s)|Độ trễ kết nối lại (giây)
Self-signed + SHA256 pin|Tự ký + pin SHA256
Save Event Source|Lưu nguồn sự kiện
Disable source|Tắt nguồn
Delete source|Xóa nguồn
Configuration Management|Quản lý cấu hình
Display Settings|Cài đặt hiển thị
Global Aspect Ratio|Tỷ lệ mặc định
Save default|Lưu mặc định
Add Camera|Thêm camera
SD 24/7|SD liên tục
HD 24/7|HD liên tục
OFF / On Demand|Tắt ghi / Kết nối khi xem
SD Aspect Ratio|Tỷ lệ SD
HD Aspect Ratio|Tỷ lệ HD
Bulk Add — Hikvision DVR/NVR|Thêm hàng loạt — Hikvision DVR/NVR
RTSP port|Cổng RTSP
RTSP username|Tên đăng nhập RTSP
RTSP password|Mật khẩu RTSP
Add selected channels|Thêm kênh đã chọn
Save changes|Lưu thay đổi
Cancel|Hủy
Backup & Restore|Sao lưu & Khôi phục
Export encrypted backup|Xuất backup mã hóa
Import backup|Nhập backup
Change Admin Password|Đổi mật khẩu Admin
Change password|Đổi mật khẩu
Overview|Tổng quan
Uploads paused|Tạm dừng tải lên
Logs|Nhật ký
Diagnostics|Chẩn đoán
Host & services|Máy chủ & dịch vụ
Service Management|Quản lý dịch vụ
Restart Backend|Khởi động lại Backend
Restart MediaMTX|Khởi động lại MediaMTX
System Logs|Nhật ký hệ thống
Kernel / storage|Kernel / lưu trữ
Service restart|Khởi động lại dịch vụ
Level|Mức độ
Auto refresh 15s|Tự làm mới sau 15 giây
Copy|Sao chép
Download|Tải xuống
Camera status|Trạng thái camera
Path|Đường dẫn
Event / Source|Sự kiện / Nguồn
Files|Tệp
Actions|Thao tác
· Recording Engine 2.7.3.1 · {0} · Auto refresh 10s · LAN/VPN only|· Recording Engine 2.7.3.1 · {0} · Tự làm mới sau 10 giây · Chỉ LAN/VPN
System view|Giao diện hệ thống
System log output|Kết quả nhật ký hệ thống
Delete Camera|Xóa camera
Restore|Khôi phục
Archive|Lưu trữ camera
Edit|Sửa
Apply|Áp dụng
No audio|Không có audio
Connection failed|Kết nối thất bại
Site unavailable|Không truy cập được
UNKNOWN|CHƯA RÕ
UNAVAILABLE|KHÔNG KHẢ DỤNG
Connected|Đã kết nối
Disconnected|Mất kết nối
`, 'en');
uiPatterns.sort((a,b)=>b.pattern.source.length-a.pattern.source.length);
let uiLocale = 'vi';
const uiTextSources = new WeakMap();
const uiAttributes = ['title','aria-label','placeholder'];
const uiRaw = 'script, style, pre:not(#diagnosticsOutput), code, textarea, [data-no-translate], #logOutput';
function uiTranslate(value) {
    const raw = String(value);
    const trimmed = raw.trim();
    if (!trimmed) return raw;
    const pair = uiTranslations.get(trimmed);
    let result = pair?.[uiLocale];
    if (!pair) {
        for (const entry of uiPatterns) {
            const match = trimmed.match(entry.pattern);
            if (!match) continue;
            const values = Object.fromEntries(entry.markers.map((marker,i)=>[marker[1],match[i+1]]));
            result = entry.pair[uiLocale].replace(/\{(\d+)\}/g, (_,key)=>values[key] ?? '');
            break;
        }
    }
    return result === undefined ? raw : raw.replace(trimmed,()=>result);
}
function uiConfirm(value) { return window.confirm(uiTranslate(value)); }
function uiPrompt(value) { return window.prompt(uiTranslate(value)); }
function uiIsUserLabel(value) {
    const label = value.trim();
    if (!state.status) return false;
    const cameras = state.status.cameras || [];
    const sources = state.status.events?.sources || [];
    return cameras.some(c=>c.label===label || c.name===label) ||
        sources.some(source=>source.name===label || source.id===label) ||
        (state.status.archiveStorage||[]).some(destination=>destination.label===label);
}
function uiApplyString(node, key, initial=false) {
    const read = key ? node.getAttribute(key) : node.data;
    if (read === null || read === '') return;
    let fields = uiTextSources.get(node);
    const previous = fields?.get(key);
    const source = previous?.written === read ? previous.source : read;
    const staticText = previous?.written === read ? previous.staticText : initial;
    const translated = !staticText && uiIsUserLabel(source) ? source : uiTranslate(source);
    if (!fields) uiTextSources.set(node, fields = new Map());
    fields.set(key,{source,written:translated,staticText});
    if (translated === read) return;
    if (key) node.setAttribute(key,translated);
    else node.data = translated;
}
function uiTranslateTree(root, initial=false) {
    const element = root.nodeType===Node.ELEMENT_NODE ? root : root.parentElement;
    if (!element || element.closest(uiRaw)) return;
    if (root.nodeType===Node.TEXT_NODE) {
        uiApplyString(root,null,initial);
        return;
    }
    if (root.nodeType!==Node.ELEMENT_NODE) return;
    for (const key of uiAttributes) uiApplyString(root,key,initial);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT, {
        acceptNode(node) {
            return node.nodeType===Node.ELEMENT_NODE && node.matches(uiRaw) ?
                NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
        }
    });
    for (let node=walker.nextNode();node;node=walker.nextNode()) {
        if (node.nodeType===Node.TEXT_NODE) uiApplyString(node,null,initial);
        else for (const key of uiAttributes) uiApplyString(node,key,initial);
    }
}
function uiInitLanguage() {
    const button = $('uiLanguage');
    const select = locale => {
        uiLocale = locale;
        document.documentElement.lang = locale;
        button.dataset.locale = locale;
        button.querySelector('[data-lang="vi"]').classList.toggle('active',locale==='vi');
        button.querySelector('[data-lang="en"]').classList.toggle('active',locale==='en');
        button.setAttribute('aria-label',locale==='vi'?'Chuyển ngôn ngữ sang tiếng Anh':'Switch language to Vietnamese');
        button.title = button.getAttribute('aria-label');
    };
    select(uiPref('language')==='en'?'en':'vi');
    uiTranslateTree(document.body,true);
    button.onclick = () => {
        select(uiLocale==='vi'?'en':'vi');
        uiPref('language',uiLocale);
        uiTranslateTree(document.body);
        if(state.status?.update)renderUpdateNotice(state.status.update);
    };
    new MutationObserver(records => {
        for (const record of records) {
            if (record.type==='attributes') {
                if (!record.target.closest(uiRaw)) uiApplyString(record.target,record.attributeName);
            } else if (record.type==='characterData') {
                uiTranslateTree(record.target);
            } else {
                for (const child of record.addedNodes) uiTranslateTree(child);
            }
        }
    }).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:uiAttributes});
}

// UI helpers; recording policy remains unchanged.
const uiPending=new Map();
function uiPref(key,value){try{if(value!==undefined)localStorage.setItem('mini-nvr-ui-'+key,value);return localStorage.getItem('mini-nvr-ui-'+key);}catch{return null;}}
function uiTheme(){const selected=$('uiTheme').value;document.documentElement.dataset.theme=selected==='system'?(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'):selected;const b=$('uiThemeButton'),choice=document.querySelector('[data-theme-choice="'+selected+'"]');if(choice){b.replaceChildren(choice.querySelector('svg').cloneNode(true));b.setAttribute('aria-label','Theme: '+selected);b.title='Theme: '+selected;document.querySelectorAll('[data-theme-choice]').forEach(x=>x.setAttribute('aria-pressed',String(x===choice)));}document.querySelectorAll('[data-pref-theme]').forEach(x=>{const on=x.dataset.prefTheme===selected;x.classList.toggle('active',on);x.setAttribute('aria-pressed',String(on));});}
function uiApplyAccent(accent){const chosen=['mono','blue','amber'].includes(accent)?accent:'mono';document.documentElement.dataset.accent=chosen;uiPref('accent',chosen);document.querySelectorAll('[data-accent-choice]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.accentChoice===chosen)));document.querySelectorAll('[data-pref-accent]').forEach(b=>{const on=b.dataset.prefAccent===chosen;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});}
function uiInitPressFeedback(){
 const timers=new WeakMap();
 const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
 const trigger=(btn,x,y)=>{
   if(!btn||btn.disabled)return;
   btn.dataset.pressed='1';
   clearTimeout(timers.get(btn));
   timers.set(btn,setTimeout(()=>{delete btn.dataset.pressed;},140));
   if(reduced())return;
   const rect=btn.getBoundingClientRect();
   if(rect.width<=0||rect.height<=0)return;
   const ink=document.createElement('span');
   ink.className='tap-ink';ink.setAttribute('aria-hidden','true');
   const size=Math.max(rect.width,rect.height)*1.4;
   ink.style.width=ink.style.height=size+'px';
   ink.style.left=(typeof x==='number'&&(x||y)?x-rect.left:rect.width/2)+'px';
   ink.style.top=(typeof y==='number'&&(x||y)?y-rect.top:rect.height/2)+'px';
   btn.append(ink);
   ink.addEventListener('animationend',()=>ink.remove(),{once:true});
   setTimeout(()=>{if(ink.isConnected)ink.remove();},300);
 };
 document.addEventListener('pointerdown',e=>{const b=e.target.closest('button:not(:disabled)');if(b)trigger(b,e.clientX,e.clientY);});
 document.addEventListener('keydown',e=>{if(e.key!==' '&&e.key!=='Enter')return;const b=document.activeElement?.closest?.('button:not(:disabled)');if(b)trigger(b);});
}
function closeThemeMenu(){ $('uiThemeOptions').hidden=true;$('uiThemeButton').setAttribute('aria-expanded','false'); }
function initThemeMenu(t){const b=$('uiThemeButton');b.onclick=()=>{const opening=$('uiThemeOptions').hidden;$('uiThemeOptions').hidden=!opening;b.setAttribute('aria-expanded',String(opening));if(opening)$('uiThemeOptions').querySelector('[aria-pressed="true"]')?.focus();};document.querySelectorAll('[data-theme-choice]').forEach(x=>x.onclick=()=>{t.value=x.dataset.themeChoice;t.onchange();closeThemeMenu();b.focus();});document.addEventListener('click',e=>{if(!$('uiThemeMenu').contains(e.target))closeThemeMenu();});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('uiThemeOptions').hidden){closeThemeMenu();b.focus();}});}
const uiDismissedAlerts=new Set();
try{const raw=JSON.parse(localStorage.getItem('mini-nvr-ui-dismissed-alerts')||'[]');if(Array.isArray(raw))for(const k of raw.slice(0,50))uiDismissedAlerts.add(String(k));}catch{}
function uiSaveDismissed(){try{localStorage.setItem('mini-nvr-ui-dismissed-alerts',JSON.stringify([...uiDismissedAlerts].slice(-50)));}catch{}}
let uiAlerts=[];
try{const raw=JSON.parse(localStorage.getItem('mini-nvr-ui-alerts')||'[]');if(Array.isArray(raw))uiAlerts=raw.slice(0,30);}catch{}
function uiSaveAlerts(){try{localStorage.setItem('mini-nvr-ui-alerts',JSON.stringify(uiAlerts.slice(0,30)));}catch{}}
function cmpVersion(a,b){
 const parse=v=>{
  const m=String(v||'').trim().match(/^v?(\d+(?:\.\d+){1,3})(?:-(beta|rc)\.(\d+))?$/);
  if(!m)return null;
  const nums=m[1].split('.').map(Number);
  while(nums.length<4)nums.push(0);
  const pre=m[2]?(m[2]==='beta'?[0,Number(m[3])]:[1,Number(m[3])]):[2,0];
  return {nums,pre};
 };
 const pa=parse(a),pb=parse(b);
 if(!pa||!pb)return 0;
 for(let i=0;i<4;i++){if(pa.nums[i]!==pb.nums[i])return pa.nums[i]>pb.nums[i]?1:-1;}
 if(pa.pre[0]!==pb.pre[0])return pa.pre[0]>pb.pre[0]?1:-1;
 if(pa.pre[1]!==pb.pre[1])return pa.pre[1]>pb.pre[1]?1:-1;
 return 0;
}
function uiPruneObsoleteUpdateAlerts(currentVer,keepKey=null){
 const before=uiAlerts.length;
 uiAlerts=uiAlerts.filter(a=>{
  const k=String(a?.key||'');
  if(!k.startsWith('update:'))return true;
  if(keepKey&&k===keepKey)return true;
  const v=k.slice(7);
  if(currentVer&&cmpVersion(v,currentVer)<=0)return false;
  return Boolean(keepKey)&&k===keepKey;
 });
 if(uiAlerts.length!==before){uiSaveAlerts();uiRenderAlerts();}
}
function uiRenderAlerts(){
 const badge=$('uiBellBadge'),list=$('uiBellList'),clearBtn=$('uiBellClear');
 if(!badge||!list)return;
 const unread=uiAlerts.filter(a=>!a.read).length;
 badge.hidden=unread===0;
 badge.textContent=unread>9?'9+':String(unread);
 if(clearBtn)clearBtn.disabled=uiAlerts.length===0;
 list.replaceChildren();
 if(!uiAlerts.length){
  const empty=document.createElement('div');empty.className='bell-empty';empty.textContent='Không có thông báo quan trọng.';
  list.append(empty);return;
 }
 for(const a of uiAlerts){
  const row=document.createElement('div');row.className='bell-item';row.dataset.tone=a.tone||'warn';
  const dot=document.createElement('span');dot.className='bell-item-dot';dot.setAttribute('aria-hidden','true');
  const body=document.createElement('div');body.className='bell-item-body';
  const title=document.createElement('div');title.className='bell-item-title';title.textContent=a.title;
  body.append(title);
  if(a.detail){const det=document.createElement('div');det.className='bell-item-detail';det.textContent=a.detail;body.append(det);}
  const foot=document.createElement('div');foot.className='bell-item-foot';
  const tm=document.createElement('span');tm.textContent=wall(a.time);foot.append(tm);
  if(a.url&&/^https:\/\/github\.com\/binhtph\/mini-nvr\/releases\/tag\/v[0-9]+(?:\.[0-9]+){1,3}$/.test(a.url)){
   const link=document.createElement('a');link.href=a.url;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Mở GitHub Release';
   foot.append(link);
  }
  body.append(foot);
  const del=document.createElement('button');del.type='button';del.className='bell-item-del';del.textContent='×';
  del.setAttribute('aria-label','Xóa thông báo');del.title='Xóa thông báo';
  del.onclick=e=>{e.stopPropagation();uiRemoveAlert(a.id);};
  row.append(dot,body,del);
  list.append(row);
 }
}
function uiAddAlert({key,title,detail='',tone='warn',url=''}){
 if(!title)return;
 const k=key||`${tone}:${title}`;
 if(uiDismissedAlerts.has(k))return;
 const now=Math.floor(Date.now()/1000);
 const existing=uiAlerts.find(a=>a.key===k);
 if(existing){
  if(existing.title===title&&existing.detail===detail&&existing.url===url&&existing.tone===tone)return;
  existing.title=title;existing.detail=detail;existing.tone=tone;existing.url=url;
 }else{
  uiAlerts.unshift({id:String(now)+'-'+Math.random().toString(36).slice(2,7),key:k,title,detail,tone,url,time:now,read:false});
  if(uiAlerts.length>30)uiAlerts.length=30;
 }
 uiSaveAlerts();uiRenderAlerts();
}
function uiClearAlertKey(key){if(uiDismissedAlerts.delete(key))uiSaveDismissed();}
function uiRemoveAlert(id){
 const item=uiAlerts.find(a=>a.id===id);
 if(item?.key){
  uiDismissedAlerts.add(item.key);
  uiSaveDismissed();
 }
 uiAlerts=uiAlerts.filter(a=>a.id!==id);
 uiSaveAlerts();uiRenderAlerts();
}
function uiClearAllAlerts(){
 for(const a of uiAlerts)if(a.key)uiDismissedAlerts.add(a.key);
 uiSaveDismissed();
 uiAlerts=[];uiSaveAlerts();uiRenderAlerts();
}
function closeBellMenu(){if($('uiBellPanel'))$('uiBellPanel').hidden=true;if($('uiBellBtn'))$('uiBellBtn').setAttribute('aria-expanded','false');}
function initBellMenu(){
 const btn=$('uiBellBtn'),panel=$('uiBellPanel'),clearBtn=$('uiBellClear');
 if(!btn||!panel)return;
 uiRenderAlerts();
 btn.onclick=e=>{
  e.stopPropagation();
  const opening=panel.hidden;
  closeThemeMenu();
  panel.hidden=!opening;
  btn.setAttribute('aria-expanded',String(opening));
  if(opening&&uiAlerts.some(a=>!a.read)){
   for(const a of uiAlerts)a.read=true;
   uiSaveAlerts();uiRenderAlerts();
  }
 };
 if(clearBtn)clearBtn.onclick=e=>{e.stopPropagation();uiClearAllAlerts();};
 document.addEventListener('click',e=>{if($('uiBellMenu')&&!$('uiBellMenu').contains(e.target))closeBellMenu();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden){closeBellMenu();btn.focus();}});
}
function temperatureValue(s){const t=s?.cpuTemperature;return t&&typeof t.celsius==='number'&&Number.isFinite(t.celsius)?t:null;}
function temperatureTone(t){return !t?'unknown':t.celsius>=80?'bad':t.celsius>=70?'warn':'ok';}
function renderTemperature(s){
 const t=temperatureValue(s),label=t?.kind==='soc'?'SoC Temp':'Nhiệt độ',txt=t?t.celsius.toFixed(1)+' °C':'—',w=t?Math.min(100,Math.max(0,t.celsius/95*100))+'%':'0%',tone=temperatureTone(t);
 const e=document.querySelector('[data-metric="temperature"]');
 if(e){e.dataset.tone=tone;e.title=t?`${t.sensor} · Ngưỡng cảnh báo tham khảo 70 / 80 °C`:'Không có cảm biến CPU/SoC khả dụng hoặc backend offline';}
 if($('tempLabel'))$('tempLabel').textContent=label;
 if($('summaryTemp'))$('summaryTemp').textContent=txt;
 if($('tempBar'))$('tempBar').style.width=w;
 const me=document.querySelector('[data-m-metric="temperature"]');
 if(me)me.dataset.tone=tone;
 if($('mTempLabel'))$('mTempLabel').textContent=label;
 if($('mTempVal'))$('mTempVal').textContent=txt;
 if($('mTempBar'))$('mTempBar').style.width=w;
}
function temperatureMetric(s){const t=temperatureValue(s),e=hostMetric(t?.kind==='soc'?'SoC temperature':'CPU temperature',t?t.celsius.toFixed(1)+' °C':'N/A',t?`${t.sensor} · Warn ≥70°C / High ≥80°C`:'Không có cảm biến phù hợp');e.classList.add('temperature-detail');e.dataset.tone=temperatureTone(t);return e;}
function metricTone(key,value){
 const tone=value==null||!Number.isFinite(value)?'unknown':value>=85?'bad':value>=70?'warn':'ok';
 const e=document.querySelector('[data-metric="'+key+'"]');if(e)e.dataset.tone=tone;
 const me=document.querySelector('[data-m-metric="'+key+'"]');if(me)me.dataset.tone=tone;
}
function updateSidebarStats(s){
 if(!s){
  if($('mCpuVal'))$('mCpuVal').textContent='—';
  if($('mCpuBar'))$('mCpuBar').style.width='0%';
  if($('mRamVal'))$('mRamVal').textContent='—';
  if($('mRamBar'))$('mRamBar').style.width='0%';
  if($('mStoreVal'))$('mStoreVal').textContent='—';
  if($('mStoreBar'))$('mStoreBar').style.width='0%';
  sidebarServiceStatus('sbBackend','offline');
  sidebarServiceStatus('sbMediaMTX','unknown');
  return;
 }
 const cpuTxt=s.cpu===null?'—':Math.round(s.cpu)+'%';
 const ramPct=s.ram?.total?percent(s.ram.used,s.ram.total):null;
 const ramTxt=ramPct===null?'—':Math.round(ramPct)+'%';
 const ramTitle=bytes(s.ram.used)+' / '+bytes(s.ram.total);
 const storeTxt=s.storageOK?`${(s.totalBytes/GIB).toFixed(1)}/${s.settings.totalGiB} GiB`:'MOUNT ERROR';
 const storePct=s.storageOK?percent(s.totalBytes,s.settings.totalGiB*GIB):100;
 if($('summaryCpu'))$('summaryCpu').textContent=cpuTxt;
 if($('summaryRam')){$('summaryRam').textContent=ramTxt;$('summaryRam').title=ramTitle;}
 if($('summaryStorage'))$('summaryStorage').textContent=storeTxt;
 if($('mCpuVal'))$('mCpuVal').textContent=cpuTxt;
 if($('mCpuBar'))$('mCpuBar').style.width=(s.cpu||0)+'%';
 if($('mRamVal')){$('mRamVal').textContent=ramTxt;$('mRamVal').title=ramTitle;}
 if($('mRamBar'))$('mRamBar').style.width=(ramPct||0)+'%';
 if($('mStoreVal'))$('mStoreVal').textContent=storeTxt;
 if($('mStoreBar'))$('mStoreBar').style.width=storePct+'%';
 sidebarServiceStatus('sbBackend','online');
 sidebarServiceStatus('sbMediaMTX',s.api===true?'online':s.api===false?'offline':'unknown');
}
function sidebarServiceStatus(id,status){
 const row=$(id);
 if(row.dataset.state===status)return;
 row.dataset.state=status;
 $(row.getAttribute('aria-describedby')).textContent={online:'Online',offline:'Mất kết nối',unknown:'Chưa xác định'}[status];
}
function streamDot(st){
 const state=st?.state||'UNKNOWN';
 const kind=state==='ONLINE'?'online':state==='IDLE'?'idle':state==='OFFLINE'?'offline':'unknown';
 const d=document.createElement('span');d.className='camera-dot '+kind;
 d.title=(st?.path||'')+': '+state;d.setAttribute('role','img');d.setAttribute('aria-label',d.title);
 return d;
}
function cameraDot(c,quality){const streams=quality?[c?.streams?.[quality==='hd'?1:0]]:(c?.streams||[]);const states=streams.map(x=>x?.state||'UNKNOWN');let kind=states.includes('ONLINE')?'online':states.includes('UNKNOWN')||!states.length?'unknown':states.includes('IDLE')?'idle':states.includes('OFFLINE')?'offline':'unknown';const d=document.createElement('span');d.className='camera-dot '+kind;d.title=quality?quality.toUpperCase()+': '+states.join('/'):'SD / HD: '+states.join(' / ');d.setAttribute('role','img');d.setAttribute('aria-label',d.title);return d;}
function markLivePlayer(frame,label){
 frame._logObserver?.disconnect();
 const doc=frame.contentDocument, msg=doc?.getElementById('message'), video=doc?.getElementById('video');
 if(!msg||!video)return;
 if(frame._liveSound){
   video.muted=frame._liveSound.muted;
   video.volume=frame._liveSound.volume;
   frame._liveSound=null;
 }
 const updateAudio=watchLiveAudio(frame,video,msg);
 const render=()=>{
   const error=msg.textContent.trim();
   const state=error?'error':video.readyState>=2?'playing':'loading';
   label.dataset.player=state;
   label.textContent=error?'HLS lỗi · xem System Logs':state==='playing'?'HLS OK':'HLS đang tải';
   label.title=error||label.textContent;
   updateAudio();
 };
 const observer=new MutationObserver(render);
 observer.observe(msg,{childList:true,subtree:true,characterData:true});
 frame._logObserver=observer;
 for(const event of ['playing','loadeddata','waiting','error'])video.addEventListener(event,render);
 render();
}

function uiNav(value){document.documentElement.classList.toggle('nav-collapsed',value);$('uiNavToggle').setAttribute('aria-expanded',String(!value));}
function uiUpdateTasks(){const el=$('uiTasks');if(!el)return;el.hidden=!uiPending.size;el.textContent=[...uiPending.values()].map(x=>`${x.label} · Đang xử lý… ${Math.floor((Date.now()-x.start)/1000)}s`).join('\n');}
function uiBusyButton(b,key){if(uiPending.has(key)){b.dataset.uiBusy='1';b.setAttribute('aria-busy','true');b.setAttribute('aria-disabled','true');}else{delete b.dataset.uiBusy;b.removeAttribute('aria-busy');b.removeAttribute('aria-disabled');}}
function uiSyncBusy(key){document.querySelectorAll('button[data-ui-action]').forEach(b=>{if(b.dataset.uiAction===key)uiBusyButton(b,key);});uiUpdateTasks();}
function uiWrap(b,key,label){if(!b)return;const fn=b.onclick;if(!fn)return;b.dataset.uiAction=key;uiBusyButton(b,key);b.onclick=function(ev){if(uiPending.has(key))return;const resultLabel=label||b.textContent.trim();uiPending.set(key,{label:resultLabel,start:Date.now()});uiSyncBusy(key);let result;try{result=fn.call(this,ev);}catch(e){uiPending.delete(key);uiSyncBusy(key);throw e;}const finish=()=>{uiPending.delete(key);uiSyncBusy(key);};if(result&&typeof result.then==='function')return Promise.resolve(result).finally(finish);finish();return result;};}
function initTypography(){
 const families={
   system:['Hệ thống','var(--system-font)'],inter:['Inter','"NVR Sans", var(--system-font)'],
   dejavu:['DejaVu Sans','"NVR DejaVu", var(--system-font)'],
   mono:['Monospace','"NVR DejaVu Mono", var(--system-mono)']
 };
 const sections=[
   ['general','Giao diện chung','--ui-font','--ui-size',[12,13,14,15],13],
   ['table','Bảng dữ liệu','--table-font','--table-size',[11,12,13,14],12],
   ['mono','Mã & số liệu','--mono-font','--mono-size',[11,12,13],12],
   ['resources','Sidebar & Tài nguyên',null,'--resource-size',[11,12,13],12]
 ];
 const group=$('uiTypography'),root=document.documentElement.style,preferences=[];
 function picker(host,id,label,options,key,initial,property,value){
   const wrap=archiveText('label',label),input=document.createElement('select');
   input.id=id;wrap.htmlFor=id;wrap.append(input);host.append(wrap);
   addOptions(input,options);
   const stored=uiPref(key);
   input.value=[...input.options].some(option=>option.value===stored)?stored:String(initial);
   if(input.value===stored)root.setProperty(property,value(stored));
   input.onchange=()=>{root.setProperty(property,value(input.value));uiPref(key,input.value);};
   preferences.push({input,key,property,initial});
 }
 const grid=document.createElement('div');grid.className='typography-grid';group.append(grid);
 for(const [key,title,font,size,sizes,initial] of sections){
   const section=document.createElement('div');section.append(archiveText('strong',title));grid.append(section);
   if(font)picker(section,'font-'+key,'Font chữ',Object.entries(families).map(([name,[label]])=>[name,label]),
                   'font-'+key,'system',font,v=>v==='system'&&key==='mono'?'var(--system-mono)':families[v][1]);
   picker(section,'size-'+key,'Cỡ chữ',sizes.map(n=>[String(n),n+' px']),
          'size-'+key,initial,size,v=>v+'px');
 }
 group.append(button('Đặt lại mặc định',()=>{
   for(const {input,key,property,initial} of preferences){
     input.value=String(initial);root.removeProperty(property);
     try{localStorage.removeItem('mini-nvr-ui-'+key);}catch{}
   }
 }));
}
function uiInit(){
 initTypography();
 const curVer=$('releaseVersion').textContent.trim();
 $('footerVersion').textContent=curVer;
 uiPruneObsoleteUpdateAlerts(curVer);
 const t=$('uiTheme');const pref=uiPref('theme');t.value=['system','light','dark'].includes(pref)?pref:'system';uiTheme();t.onchange=()=>{uiPref('theme',t.value);uiTheme();};initThemeMenu(t);initBellMenu();uiApplyAccent(uiPref('accent'));document.querySelectorAll('[data-accent-choice]').forEach(b=>b.onclick=()=>uiApplyAccent(b.dataset.accentChoice));document.querySelectorAll('[data-pref-theme]').forEach(b=>b.onclick=()=>{t.value=b.dataset.prefTheme;t.onchange();});document.querySelectorAll('[data-pref-accent]').forEach(b=>b.onclick=()=>uiApplyAccent(b.dataset.prefAccent));uiInitPressFeedback();const media=matchMedia('(prefers-color-scheme: dark)');if(media.addEventListener)media.addEventListener('change',uiTheme);else media.addListener(uiTheme);uiNav(uiPref('collapsed')==='1'||(uiPref('collapsed')===null&&matchMedia('(max-width:720px)').matches));$('uiNavToggle').onclick=()=>{const c=!document.documentElement.classList.contains('nav-collapsed');uiNav(c);uiPref('collapsed',c?'1':'0');};$('uiDismiss').onclick=()=>notice('');
 // Dialogs & popovers
 const modalMap=[['openAddCamModal','addCamDialog'],['openOnvifModal','onvifDialog'],['openBulkModal','bulkDialog'],['openDeleteModal','deleteDialog']];
 for(const [btnId,dlgId] of modalMap){const btn=$(btnId),dlg=$(dlgId);if(btn&&dlg)btn.onclick=()=>dlg.showModal();}
 document.querySelectorAll('[data-close-dialog]').forEach(b=>b.onclick=()=>$(b.dataset.closeDialog)?.close());
 document.querySelectorAll('dialog:not(#adminDialog)').forEach(d=>d.addEventListener('click',e=>{if(e.target===d)d.close();}));
 const popovers=[['liveFilterMoreBtn','liveFilterPopover'],['pbOptsBtn','pbOptsPanel']];
 const closePopovers=()=>{for(const [bId,pId] of popovers){if($(pId))$(pId).hidden=true;if($(bId))$(bId).setAttribute('aria-expanded','false');}};
 for(const [bId,pId] of popovers){const b=$(bId),p=$(pId);if(!b||!p)continue;b.onclick=e=>{e.stopPropagation();const open=p.hidden;closePopovers();p.hidden=!open;b.setAttribute('aria-expanded',String(open));};}
 document.addEventListener('click',e=>{for(const [bId,pId] of popovers){const wrap=$(bId)?.closest('.popover-wrap');if(wrap&&wrap.contains(e.target))return;}closePopovers();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closePopovers();});
 if($('liveFilter'))$('liveFilter').onchange=()=>rebuildLiveNav();
 for(const [id,key] of [['liveTileInfo','live-tile-info'],['liveTileActions','live-tile-actions']]){
  const control=$(id);
  control.checked=uiPref(key)!=='0';
  const apply=()=>$('liveGrid').classList.toggle('hide-'+key,!control.checked);
  apply();
  control.onchange=()=>{
   uiPref(key,control.checked?'1':'0');
   apply();
  };
 }
 if($('pbTabEvents')&&$('pbTabSegments')){
  const setPbSide=which=>{$('pbTabEvents').classList.toggle('active',which==='events');$('pbTabSegments').classList.toggle('active',which==='segments');$('pbEventsPane').hidden=which!=='events';$('pbSegmentsPane').hidden=which!=='segments';$('pbProvider').hidden=which!=='events';};
  $('pbTabEvents').onclick=()=>setPbSide('events');$('pbTabSegments').onclick=()=>setPbSide('segments');
 }
 const syncPbZoomBtns=()=>{const v=$('zoom')?.value;document.querySelectorAll('[data-pb-zoom]').forEach(b=>b.classList.toggle('active',b.dataset.pbZoom===v));};
 document.querySelectorAll('[data-pb-zoom]').forEach(b=>b.onclick=()=>{if(!$('zoom'))return;$('zoom').value=b.dataset.pbZoom;syncPbZoomBtns();$('zoom').onchange();});
 if($('zoom'))$('zoom').addEventListener('change',syncPbZoomBtns);
 document.querySelectorAll('[data-job-filter] [data-jf]').forEach(btn=>btn.onclick=()=>{
  const panel=btn.closest('[data-jobs]');if(!panel)return;
  panel._selectJobFilter?.(btn.dataset.jf);
 });
 // Wrap only explicit actions; Stop, navigation and selection stay interruptible.
 for(const id of ['adminSession','liveAudio','refreshTimeline','playVod','playBlob','refreshStorage','refreshSystem','saveQuota','previewDelete','commitDelete','manualStart','manualStop','eventSave','eventCheck','eventTokenCopy','addCamera','bulkAdd','saveEdit','copySD','copyHD','exportConfig','changeAdmin'])uiWrap($(id),'static:'+id);
 const player=$('player'),mediaStatus=$('uiMediaStatus');const showMedia=text=>{mediaStatus.textContent=text;mediaStatus.hidden=!text;};for(const event of ['loadstart','waiting','stalled','seeking'])player.addEventListener(event,()=>{if(state.playlist||state.abort||state.hls)showMedia(event==='seeking'?'Đang tìm vị trí…':'Đang tải video…');});for(const event of ['playing','canplay','seeked','error','emptied','ended'])player.addEventListener(event,()=>showMedia(''));setInterval(uiUpdateTasks,1000);
}

const $=id=>document.getElementById(id), GIB=1024**3; let CAMS=[], LIVE=[], cameraSignature=null; let ALL_LIVE=[];
const state={tab:'live',cam:'cam01',layout:1,quality:'sd',live:true,status:null,windowStart:0,windowEnd:0,selected:Date.now()/1000-120,rows:[],eventRows:[],generation:0,playlist:null,hls:null,blob:null,abort:null,deletePlan:null};
const pad=n=>String(n).padStart(2,'0');
const configuredZone=document.querySelector('meta[name="nvr-timezone"]')?.content;
const zoneLabel=configuredZone||'GMT+7';
const clockFormat=new Intl.DateTimeFormat('en-GB',{timeZone:configuredZone||'Etc/GMT-7',hourCycle:'h23',
    year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'});
function vnParts(t){
    const p=Object.fromEntries(clockFormat.formatToParts(t*1000).map(({type,value})=>[type,value]));
    return {date:`${p.year}-${p.month}-${p.day}`,time:`${p.hour}:${p.minute}:${p.second}`};
}
const wall=t=>{if(t==null)return '—';const p=vnParts(t);return `${p.date} ${p.time}`;};
const iso=t=>new Date(t*1000).toISOString();
function localEpoch(date,time){
    const requested=date+'T'+(time.length===5?time+':00':time);
    const utc=Date.parse(requested+'Z')/1000;
    if(Number.isFinite(utc)){
        // Try the offsets on both sides of a possible DST transition.
        for(const sample of [utc-86400,utc,utc+86400]){
            const wallTime=vnParts(sample);
            const offset=Date.parse(wallTime.date+'T'+wallTime.time+'Z')/1000-sample;
            const candidate=vnParts(utc-offset);
            if(candidate.date+'T'+candidate.time===requested) return utc-offset;
        }
    }
    throw Error('Ngày/giờ không hợp lệ trong múi giờ đã chọn');
}
function dateTimeEpoch(s){if(!s)throw Error('Chọn đủ ngày và giờ');return localEpoch(...s.split('T'));}
function bytes(n){if(!Number.isFinite(n))return '—';return n>=GIB*1024?`${(n/(GIB*1024)).toFixed(2)} TiB`:n>=GIB?`${(n/GIB).toFixed(2)} GiB`:n>=1024**2?`${(n/1024**2).toFixed(1)} MiB`:`${(n/1024).toFixed(1)} KiB`;}
function percent(n,d){return d?Math.max(0,Math.min(100,n/d*100)):0;}
function notice(s,bad=false,recordAlert=true){$('notice').hidden=!s;$('notice').textContent=s;$('notice').className=bad?'bad':'';if(s&&bad&&recordAlert)uiAddAlert({key:'err:'+s,title:s,tone:'bad'});}
async function api(path,body,signal){const options={cache:'no-store',signal};if(body!==undefined){options.method='POST';options.headers={'Content-Type':'application/json','X-NVR-Action':'1'};options.body=JSON.stringify(body);}const r=await fetch('/nvr/'+path,options);let j;try{j=await r.json();}catch{const err=Error(r.ok?'Phản hồi JSON không hợp lệ (HTTP '+r.status+').':'HTTP '+r.status);err.status=r.status;throw err;}if(!r.ok){if(r.status===403&&body?.adminPassword===true)adminIndicator(false);const error=new Error(j.error||'HTTP '+r.status);error.status=r.status;throw error;}return j;}
let adminPending=null;
const eyeOpenSvg='<svg aria-hidden="true" class="ui-icon i-sm" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>';
const eyeClosedSvg='<svg aria-hidden="true" class="ui-icon i-sm" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-10-8-10-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 10 8 10 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';
function setEyeToggle(btn,input,visible,showLabel,hideLabel){
 if(!btn||!input)return;
 input.type=visible?'text':'password';
 btn.innerHTML=visible?eyeClosedSvg:eyeOpenSvg;
 const lbl=uiTranslate(visible?hideLabel:showLabel);
 btn.setAttribute('aria-label',lbl);
 btn.title=lbl;
 btn.setAttribute('aria-pressed',String(visible));
}
function showAdminPassword(visible){
 setEyeToggle($('adminReveal'),$('adminInput'),visible,'Hiện mật khẩu','Ẩn mật khẩu');
}
$('adminReveal').onclick=()=>showAdminPassword($('adminInput').type==='password');
function adminIndicator(active){
 const wasActive=$('adminSession').dataset.active==='1';
 if(active&&!wasActive&&state.tab==='integrations')queueMicrotask(()=>mqttDiscovery(undefined,true));
 const label=active?'Admin Logout':'Admin Login';
 if($('adminSessionText'))$('adminSessionText').textContent=label;else $('adminSession').textContent=label;
 $('adminSession').title=label;$('adminSession').setAttribute('aria-label',label);
 $('adminSession').dataset.active=active?'1':'0';
 if(!active){
  $('diagnosticsStatus').textContent='Chưa chạy.';$('diagnosticsReport').textContent='';
  clearOperations();clearMqttForm();$('wizPass').value='';invalidatePreview();
  if(wasActive)clearArchiveDrafts();
 }
 else if(!wasActive)syncMqttControls();
 if(wasActive!==active&&state.tab==='storage'&&state.subtabs?.storage==='st-backup')prepareArchiveSettings();
}
let savedAdminIdleMinutes=60;
function renderAdminIdleMinutes(minutes,force=false){
 if(![0,30,60,90].includes(minutes))return;
 const field=$('adminIdleMinutes');
 if(force||field.value===String(savedAdminIdleMinutes))field.value=String(minutes);
 savedAdminIdleMinutes=minutes;
}
async function sessionStatus(){try{const r=await api('auth/status',{});renderAdminIdleMinutes(r.idleMinutes);adminIndicator(r.active);return r.active;}catch(e){adminIndicator(false);notice(e.message,true);return false;}}
let adminActivityTimer,lastAdminActivity=-Infinity;
function trackAdminActivity(event){
 if(!event.isTrusted||document.hidden||$('adminSession').dataset.active!=='1'||adminActivityTimer)return;
 const delay=Math.max(0,15000-(performance.now()-lastAdminActivity));
 adminActivityTimer=setTimeout(()=>{
  adminActivityTimer=null;
  if(document.hidden||$('adminSession').dataset.active!=='1')return;
  lastAdminActivity=performance.now();
  api('auth/activity',{}).then(result=>{if(result.active===false)sessionStatus();},()=>{});
 },delay);
}
for(const event of ['pointerdown','keydown','input','wheel'])document.addEventListener(event,trackAdminActivity,{capture:true,passive:true});
function askAdmin(){
 return new Promise(resolve=>{
  const dialog=$('adminDialog'),input=$('adminInput');
  input.value='';showAdminPassword(false);dialog.returnValue='cancel';
  dialog.addEventListener('close',()=>{
   const value=dialog.returnValue==='ok'?input.value:null;
   input.value='';showAdminPassword(false);resolve(value);
  },{once:true});
  dialog.showModal();input.focus();
 });
}
$('adminCancel').onclick=()=>$('adminDialog').close('cancel');
// Existing call sites use a truthy marker only. Password goes to auth/login once; cookie is HttpOnly.
function adminPassword(){if(adminPending)return adminPending;adminPending=(async()=>{if(await sessionStatus())return true;const value=await askAdmin();if(!value)return null;try{await api('auth/login',{adminPassword:value});if(!await sessionStatus())throw Error('Không lưu được phiên Admin (cookie bị chặn).');return true;}catch(e){notice(e.message,true);return null;}})().finally(()=>{adminPending=null;});return adminPending;}
$('adminSession').onclick=async()=>{if(await sessionStatus()){try{await api('auth/logout',{});adminIndicator(false);notice('Đã khóa quyền Admin. Quyền xem camera vẫn giữ nguyên.');}catch(e){notice(e.message,true);}}else if(await adminPassword() && state.tab==='integrations')await mqttDiscovery();};
$('saveAdminIdle').onclick=async()=>{
 const button=$('saveAdminIdle'),minutes=Number($('adminIdleMinutes').value);
 button.disabled=true;
 try{
  if(!await adminPassword())return;
  const result=await api('auth/idle-timeout',{minutes});
  renderAdminIdleMinutes(result.idleMinutes,true);
  notice('Đã lưu thời gian khóa phiên Admin.');
 }catch(error){notice(error.message,true);}
 finally{button.disabled=false;}
};
sessionStatus();setInterval(sessionStatus,60000);
function button(txt,fn,key){const b=document.createElement('button');b.textContent=txt;b.onclick=fn;if(key)uiWrap(b,key,txt);return b;}
function dangerButton(txt,fn,key){const b=button(txt,fn,key);b.classList.add('danger');return b;}
function cell(tr,v){const c=document.createElement('td');if(v instanceof Node)c.append(v);else c.textContent=v;tr.append(c);return c;}
function pill(txt,kind=''){const s=document.createElement('span');s.className='pill '+kind;s.textContent=txt;return s;}
function addOptions(select,list){for(const [v,t] of list){const o=document.createElement('option');o.value=v;o.textContent=t;select.append(o);}}
function hostMetric(label,value,small=''){const d=document.createElement('div');d.className='kv-row';const l=document.createElement('span');l.className='muted';l.textContent=label;const v=document.createElement('span');v.className='mono';const s=document.createElement('strong');s.textContent=value;const k=document.createElement('small');k.className='muted';k.textContent=small?' · '+small:'';v.append(s,k);d.append(l,v);return d;}
function cameraInfo(c){return state.status?.cameras.find(x=>x.name===c);}
const ASPECTS=['auto','16:9','4:3','crop'];
function effectiveAspect(c,quality){const raw=cameraInfo(c)?.[quality==='hd'?'aspectRatioHD':'aspectRatioSD'];return ASPECTS.includes(raw)?raw:(state.status?.settings?.defaultAspectRatio||'auto');}
function aspectLabel(r){return ({auto:'Original', '16:9':'16:9','4:3':'4:3',crop:'Crop'})[r]||'Original';}
function applyLiveAspect(frame,ratio){
 // Same-origin Nginx /live/ iframe. CSS only; does not change RTSP or recording.
 try{
  const doc=frame.contentDocument;if(!doc?.head)return;
  let style=doc.getElementById('mini-nvr-aspect');if(!style){style=doc.createElement('style');style.id='mini-nvr-aspect';doc.head.append(style);}
  const bg='html, body { background: #020508 !important; }';
  if(ratio==='auto'){style.textContent=bg;return;}
  const dims=ratio==='4:3'?[133.333333,75]:[177.777778,56.25];
  style.textContent=ratio==='crop'?'video { position:absolute !important;inset:0 !important;margin:auto !important;width:100% !important;height:100% !important;max-width:none !important;max-height:none !important;object-fit:cover !important; }':`video { position:absolute !important;inset:0 !important;margin:auto !important;width:min(100vw,${dims[0]}vh) !important;height:min(100vh,${dims[1]}vw) !important;max-width:none !important;max-height:none !important;object-fit:fill !important; }`;
  style.textContent=bg+style.textContent;
 }catch(e){console.warn('Mini NVR: không áp dụng được tỷ lệ iframe',e.name);}
}
function applyPlaybackAspect(){const v=$('player');const selected=$('pbAspect').value;const ratio=selected==='inherit'?effectiveAspect($('pbCam').value,state.playingQuality||selectedRow()?.quality||($('pbQuality').value==='hd'?'hd':'sd')):selected;v.dataset.aspect=ratio;$('pbAspectHint').textContent='Đang dùng: '+aspectLabel(ratio);}
$('pbAspect').onchange=applyPlaybackAspect;
function cameraLabel(c){return cameraInfo(c)?.label||c.toUpperCase();}
function syncCameraList(s){
 const next=s.cameras.map(c=>c.name); const signature=JSON.stringify(s.cameras.map(c=>[c.name,c.label,c.channel,c.hasHD,c.archived])); if(signature===cameraSignature)return; cameraSignature=signature; ALL_LIVE=s.cameras.filter(c=>!c.archived).map(c=>c.name); LIVE=[...ALL_LIVE];
 const oldPb=$('pbCam').value,oldDelete=$('deleteCamera').value; CAMS=next;
 $('pbCam').replaceChildren();$('deleteCamera').replaceChildren();addOptions($('deleteCamera'),[['all','All cameras']]);$('liveCameras').replaceChildren();
 for(const c of CAMS){addOptions($('pbCam'),[[c,`${c} · ${cameraLabel(c)}`]]);addOptions($('deleteCamera'),[[c,cameraLabel(c)]]);}
 rebuildLiveNav(false);
 if(!LIVE.includes(state.cam))state.cam=LIVE[0]||'';
 if(CAMS.includes(oldPb))$('pbCam').value=oldPb;
 if(oldDelete==='all'||CAMS.includes(oldDelete))$('deleteCamera').value=oldDelete;
 quotaInitialized=false;$('quotaRows').replaceChildren();
 if(state.tab==='live')renderLive();if(state.tab==='playback')loadTimeline();
}
function streamTrackNames(stream){
 return (stream?.tracks||[]).map(track=>typeof track==='string'?track:(track?.codec||track?.name||''));
}
function sourceAudioCodecs(stream){
 return streamTrackNames(stream)
   .filter(track=>/^(Opus|FLAC|Vorbis|MPEG-4 Audio( LATM)?|MPEG-1\/2 Audio|AC-?3|Speex|G\.?(711|722|726)|L?PCM|AAC|MP2)$/i.test(track))
   .map(track=>track.replace(/^G(711|722|726)$/i,'G.$1').replace(/^MPEG-4 Audio$/i,'AAC'));
}
function isEvent(c){return ['EVENT_SD','EVENT_HD','SD_EVENT_HD'].includes(c?.managed);}
function recordingInfo(c,s=state.status){const active=[],waiting=[],unknown=[];for(const [i,k] of ['SD','HD'].entries()){const x=c.streams[i];if(!x||x.state==='UNAVAILABLE')continue;if(x.record==null)unknown.push(k);else if(x.record){if(x.online&&x.recent&&s?.storageOK)active.push(k);else waiting.push(k);}}return {active,waiting,unknown};}
function eventInfo(c,e){const health=e?.health||{},st=health.state||'UNKNOWN';if(!isEvent(c))return {label:'EVT OFF',kind:'off',detail:'Mini NVR Event Mode OFF',fallback:false};let label='EVT ?',kind='warn';if(!e?.connected){label='EVT ERR';kind='bad';}else if(st==='DVR_OFF'){label='EVT DIS';kind='bad';}else if(st==='CENTER_OFF'){label='EVT CTR';kind='bad';}else if(st==='SCHEDULE_OFF'){label='EVT SCH';kind='warn';}else if(st==='READY'){label='EVT RDY';kind='idle';}const fallback=e?.fallback??(!e?.connected||(!e?.active&&st!=='READY'));const detail=[label,e?.sourceName,health.reason,e?.lastMotion?'Last Event: '+wall(e.lastMotion):'Chưa ghi nhận event'].filter(Boolean).join(' · ');return {label,kind,detail,fallback};}
function eventText(c,e){const v=eventInfo(c,e);return v.label+(isEvent(c)&&e?.connected&&e.active?' · '+(e.phase==='VMD'?'MOT':'POST'):'')+(v.fallback?' · FALLBACK SD':'');}
function actualRecordText(c,s){const r=recordingInfo(c,s);return [r.active.length?'REC '+r.active.join('+'):'',r.waiting.length?'WAIT '+r.waiting.join('+'):'',r.unknown.length?'? '+r.unknown.join('+'):''].filter(Boolean).join(' · ')||'REC OFF';}
function rebuildLiveNav(apply=true){const s=state.status;if(!s)return;const filter=$('liveFilter').value,source=$('liveSource').value;const rows=ALL_LIVE.map(cameraInfo).filter(Boolean).filter(c=>{const e=s.events?.cameras?.[c.name],ss=c.streams;if(source!=='all'&&(source==='none'?!!e:e?.sourceId!==source))return false;return filter==='all'||filter==='online'&&ss.some(x=>x.online)||filter==='record'&&recordingInfo(c,s).active.length>0||filter==='event'&&isEvent(c)||filter==='motion'&&isEvent(c)&&e?.active>0||filter==='audio'&&ss.some(hasAudio)||filter==='error'&&(isEvent(c)&&eventInfo(c,e).fallback||ss.some(x=>x.state==='OFFLINE'||x.state==='UNKNOWN'));});if($('liveGroup').value==='source')rows.sort((a,b)=>(s.events?.cameras?.[a.name]?.sourceName||'~').localeCompare(s.events?.cameras?.[b.name]?.sourceName||'~')||a.name.localeCompare(b.name));LIVE=rows.map(c=>c.name);$('liveCameras').replaceChildren();for(const c of rows){const b=button(c.label,()=>{state.cam=c.name;state.live=true;renderLive();});b.id='live-'+c.name;$('liveCameras').append(b);}if(!LIVE.includes(state.cam))state.cam=LIVE[0]||'';updateLiveNav(s);if(apply&&state.tab==='live')renderLive();}
function updateLiveNav(s){const rows=s.cameras.filter(c=>!c.archived),ev=s.events||{};const old=$('liveSource').value;const items=[['all','All sources'],['none','Không gán nguồn'],...(ev.sources||[]).map(x=>[x.id,x.name])];if(JSON.stringify([...$('liveSource').options].map(o=>[o.value,o.textContent]))!==JSON.stringify(items)){$('liveSource').replaceChildren();addOptions($('liveSource'),items);$('liveSource').value=items.some(x=>x[0]===old)?old:'all';}const count=(i)=>rows.filter(c=>c.streams?.[i]?.record&&c.streams[i]?.recent&&c.streams[i]?.online&&s.storageOK).length;const event=rows.filter(isEvent);$('liveSummary').textContent=`REC SD ${count(0)} · REC HD ${count(1)} · Event ${event.length} · Event/Post ${event.filter(c=>ev.cameras?.[c.name]?.active>0).length} · Fallback ${event.filter(c=>eventInfo(c,ev.cameras?.[c.name]).fallback).length} · Sources ${(ev.sources||[]).filter(x=>x.connected).length}/${(ev.sources||[]).length}`;for(const c of rows){const b=$('live-'+c.name);if(!b)continue;const dot=cameraDot(c),idSpan=document.createElement('span');idSpan.className='mono';idSpan.textContent=c.name;const nameSpan=document.createElement('span');nameSpan.textContent=c.label;b.replaceChildren(dot,idSpan,nameSpan);b.title=c.label+' · '+c.streams.map(x=>x.state).join(' / ')+(ev.cameras?.[c.name]?' · '+ev.cameras[c.name].sourceName:'');}}
$('applyLiveFilter').onclick=()=>rebuildLiveNav();
function durationText(s){if(!Number.isFinite(s))return 'Chưa đủ dữ liệu'; if(s<60)return Math.floor(s)+' giây';if(s<3600)return (s/60).toFixed(1)+' phút';if(s<86400)return (s/3600).toFixed(1)+' giờ';return (s/86400).toFixed(1)+' ngày';}
function renderForecast(s){
 const f=s.forecast||{};
 $('forecastRate').textContent=Number.isFinite(f.bytesPerSecond)?(f.bytesPerSecond*8/1e6).toFixed(3)+' Mbps':'Đang thu thập';
 $('forecastDays').textContent=Number.isFinite(f.bytesPerSecond)?bytes(f.bytesPerSecond*86400)+'/ngày':'—';
 if($('forecastYear'))$('forecastYear').textContent=Number.isFinite(f.bytesPerSecond)?bytes(f.bytesPerSecond*86400*365)+'/năm':'';
 $('forecastHistory').textContent=durationText(f.estimatedRetentionSeconds);
 $('forecastFull').textContent=durationText(f.untilQuotaSeconds);
 $('forecastActual').textContent=durationText(f.historySeconds);
 $('forecastRows').replaceChildren();
 for(const c of s.cameras){
  const tr=document.createElement('tr');
  cell(tr,c.label);
  cell(tr,c.bytesPerSecond==null?'Đang thu thập':(c.bytesPerSecond*8/1000).toFixed(0)+' Kbps');
  const configured=c.hasHD?c.streams.slice(0,2):c.streams.slice(0,1);
  const totalFiles=configured.reduce((a,x)=>a+(x?.files||0),0);
  const fCell=cell(tr,String(totalFiles));fCell.className='num';
  const bCell=cell(tr,bytes(c.bytes));bCell.className='num';
  const lastTs=Math.max(c.streams?.[0]?.last||0,c.streams?.[1]?.last||0);
  const lastCell=cell(tr,lastTs?relativeAge(lastTs):'—');lastCell.className='muted';if(lastTs)lastCell.title=wall(lastTs);
  cell(tr,durationText(c.historySeconds));
  cell(tr,durationText(c.estimatedRetentionSeconds));
  cell(tr,c.quotaGiB?durationText(c.untilQuotaSeconds):'Quota tổng');
  $('forecastRows').append(tr);
  configured.forEach((x,idx)=>{
   if(!x)return;
   const sub=document.createElement('tr');
   sub.className='stream-child'+(idx===configured.length-1?' tree-last':'');
   const nameTd=cell(sub,'');nameTd.className='tree-cell';
   const lbl=document.createElement('span');lbl.className='mono';lbl.textContent=x.path;
   nameTd.append(streamDot(x),' ',lbl);
   const dash1=cell(sub,'—');dash1.className='muted';
   const sf=cell(sub,String(x.files??0));sf.className='num';
   const sb=cell(sub,bytes(x.bytes));sb.className='num';
   const sl=cell(sub,x.last?wall(x.last):'—');sl.className='mono num';
   for(let i=0;i<3;i++){const d=cell(sub,'—');d.className='muted';}
   $('forecastRows').append(sub);
  });
 }
}
$('addCamera').onclick=async()=>{const label=$('newLabel').value.trim(),channel=$('newChannel').value.trim(),sd=$('newSD').value.trim(),hd=$('newHD').value.trim(),mode=$('newMode').value;if(!label||!sd){notice('Nhập tên và RTSP URL.',true);return;}if(!uiConfirm('Thêm camera '+label+'? '+(mode==='SD'?'Bắt đầu ghi SD liên tục.':'Chỉ kết nối khi xem.')))return;const password=await adminPassword();if(!password)return;$('addCamera').disabled=true;try{const r=await api('cameras/add',{label,channel,sd,hd,mode,aspectRatioSD:$('newAspectSD').value,aspectRatioHD:$('newAspectHD').value,confirm:'ADD',adminPassword:password});for(const id of ['newLabel','newChannel','newSD','newHD'])$(id).value='';$('addCamDialog')?.close();notice('Đã lưu '+r.name+(r.pending?' · MediaMTX sẽ thử đồng bộ lại.':' · Kiểm tra trạng thái kết nối.'));await refreshStatus();}catch(e){notice(e.message,true);}finally{$('addCamera').disabled=false;}};
async function saveGlobalAspect(){
 const sel=$('globalAspect'),key='static:globalAspect';
 if(!sel||uiPending.has(key))return;
 const value=sel.value,prev=state.status?.settings?.defaultAspectRatio||'auto';
 uiPending.set(key,{label:uiTranslate('Tỷ lệ khung hình mặc định'),start:Date.now()});
 sel.dataset.uiBusy='1';sel.setAttribute('aria-busy','true');uiUpdateTasks();
 try{
  const password=await adminPassword();
  if(!password){sel.value=prev;displayDirty=false;return;}
  await api('config/display',{defaultAspectRatio:value,confirm:'DISPLAY',adminPassword:password});
  displayDirty=false;notice('Đã lưu tỷ lệ mặc định: '+aspectLabel(value));await refreshStatus();
 }catch(e){sel.value=prev;displayDirty=false;notice(e.message,true);}
 finally{delete sel.dataset.uiBusy;sel.removeAttribute('aria-busy');uiPending.delete(key);uiUpdateTasks();}
}
$('bulkAdd').onclick=async()=>{const host=$('bulkHost').value.trim(),port=Number($('bulkPort').value),username=$('bulkUser').value,password=$('bulkPass').value,raw=$('bulkChannels').value.split(',').map(s=>s.trim()),mode=$('bulkMode').value;if(!host||!username||!password||raw.some(x=>!/^\d+$/.test(x))){notice('Nhập đầy đủ hostname, tài khoản và các kênh.',true);return;}const channels=raw.map(Number);if(!uiConfirm('Thêm '+channels.length+' kênh Hikvision ở mode '+mode+'?'))return;const admin=await adminPassword();if(!admin)return;$('bulkAdd').disabled=true;try{const r=await api('cameras/bulk',{host,port,username,password,channels,mode,aspectRatioSD:$('bulkAspectSD').value,aspectRatioHD:$('bulkAspectHD').value,confirm:'BULK ADD',adminPassword:admin});$('bulkDialog')?.close();notice('Đã lưu '+r.count+' camera: '+r.names.join(', ')+(r.pending?' · Chờ MediaMTX đồng bộ.':''));await refreshStatus();}catch(e){notice(e.message,true);}finally{$('bulkPass').value='';$('bulkAdd').disabled=false;}};
const opsEditors=document.querySelectorAll('[data-editor],[data-dest-editor]');
let opsEpoch=0;
function opField(panel,key){return panel.querySelector('[data-'+key+']');}
function clearOperations(){
 opsEpoch++;
 for(const panel of opsEditors){
   panel._settings=null;panel._dirty=false;
   for(const field of panel.querySelectorAll('input,textarea,select')){field.value='';if(field.type==='checkbox')field.checked=false;}
   const fieldset=panel.querySelector('fieldset');
   if(fieldset)fieldset.disabled=true;
   if(opField(panel,'json'))opField(panel,'json').disabled=true;
   opField(panel,'save').disabled=true;opField(panel,'badge').textContent='';
 }
 for(const panel of document.querySelectorAll('[data-jobs]')){
   panel._abortHistory?.();panel._historySignature='';panel._historyOffset=0;
   panel.querySelector('tbody').replaceChildren();opField(panel,'target')?.replaceChildren();const res=opField(panel,'result');if(res)res.textContent='';
   const st=opField(panel,'history-status');if(st){st.textContent='';st.hidden=true;}
   const op=opField(panel,'orphan-preview');if(op){op.hidden=true;op.replaceChildren();}
   const pg=opField(panel,'pager');if(pg){pg.hidden=true;pg.replaceChildren();}
 }
 if($('retentionRows'))$('retentionRows').replaceChildren();
}
function fillTarget(panel,cfg){
 for(const field of panel.querySelectorAll('[data-field]')){
   const key=field.dataset.field;
   if(key==='enabled')field.checked=!!cfg.enabled;
   else if(key==='cameras')field.value=(cfg.cameras||[]).join(',');
   else if(field.type==='password'){field.value='';field.placeholder=cfg[key]?uiTranslate('Đã lưu'):'—';}
   else field.value=cfg[key]||'';
 }
 opField(panel,'badge').textContent=cfg.enabled?'Đã bật':'Đã tắt';
 opField(panel,'remove').disabled=false;
 opField(panel,'result').textContent='';
 panel._dirty=false;
}
function renderOpEditor(panel,r){
 panel._settings=r;panel._dirty=false;
 const scope=panel.dataset.editor||panel.dataset.destEditor;
 if(panel.dataset.destEditor){
   const target=r.config.archives[panel._name];
   panel.querySelector('fieldset').disabled=!target;
   if(!target){opField(panel,'result').textContent='Đích đã thay đổi. Hãy đọc lại danh sách.';return;}
   fillTarget(panel,target);
 }else{
   opField(panel,'json').disabled=false;opField(panel,'json').value=JSON.stringify(r.config,null,2);
   const on=scope==='notifications'?Object.values(r.config.notifications).some(t=>t.enabled):r.config.autoRetention;
   opField(panel,'badge').textContent=on?'Đã bật':'Đã tắt';
 }
 opField(panel,'save').disabled=false;
}
async function editOperations(panel,save,remove=false){
 if(panel._busy || (!save && panel._dirty && !uiConfirm('Bỏ thay đổi chưa lưu?')))return;
 panel._busy=true;
 try{
   if(!await adminPassword())return;
   const epoch=opsEpoch, scope=panel.dataset.editor||panel.dataset.destEditor;
   const name=panel._name;
   const data={action:save?'save-section':'section',scope};
   if(save){
     if(!panel._settings || !uiConfirm(remove?'Gỡ đích đã lưu? Giữ clip và lịch sử.':'Lưu quy tắc và các đích đã bật?'))return;
     if(panel.dataset.destEditor){
       const targets=panel._settings.config.archives;
       if(!Object.hasOwn(targets,name))throw Error(uiTranslate('Đích đã thay đổi. Hãy đọc lại danh sách.'));
       const target={...targets[name],kind:scope};
       for(const field of panel.querySelectorAll('[data-field]')){
         const key=field.dataset.field;
         if(key==='enabled')target.enabled=field.checked;
         else if(key==='cameras')target.cameras=field.value.split(',').map(c=>c.trim()).filter(Boolean);
         else if(field.type!=='password'||field.value)target[key]=field.value;
       }
       data.config={archives:{...targets,[name]:target}};
       if(remove)delete data.config.archives[name];
     }else data.config=JSON.parse(opField(panel,'json').value);
     Object.assign(data,{revision:panel._settings.revision,confirm:'SAVE'});
   }
   panel.inert=true;
   const r=await api('advanced',data);
   if(epoch!==opsEpoch || $('adminSession').dataset.active!=='1')return;
   if(remove)await loadArchives(null);
   else renderOpEditor(panel,r);
 }catch(e){opField(panel,'badge').textContent='Lỗi';notice(e.message,true);}
 finally{panel.inert=false;panel._busy=false;}
}
async function opRequest(data,render){
 if(!await adminPassword())return;
 const epoch=opsEpoch;
 try{const r=await api('advanced',data);if(epoch===opsEpoch)render(r);}
 catch(e){notice(e.message,true);}
}
for(const panel of opsEditors){
 opField(panel,'read').onclick=()=>editOperations(panel,false);
 opField(panel,'save').onclick=()=>editOperations(panel,true);
 panel.addEventListener('input',()=>{panel._dirty=true;});
 if(!panel.dataset.destEditor)continue;
 opField(panel,'remove').onclick=()=>editOperations(panel,true,true);

}
const archiveJobStates={
 done:['Hoàn tất','ok'],paused:['Tạm dừng','warn'],failed:['Lỗi','bad'],
 cancelled:['Đã hủy',''],queued:['Đang chờ',''],running:['Đang chạy',''],expired:['Đã hết hạn','']
};
function historyPanel(panel,r){
 const kind=panel.dataset.jobs,list=opField(panel,'target'),selected=list?.value||'';
 const archive=kind==='archive';
 const destinations=new Map((r.archiveDestinations??state.status?.archiveStorage??[]).map(target=>[target.id,target]));
 const displayName=id=>{
   if(!archive)return id;
   const target=destinations.get(id);
   if(!target)return id;
   const provider=target.kind==='nas'?'NAS':archiveProviders[target.kind];
   return provider+' · '+target.label;
 };
 if(list){
   list.replaceChildren();const names=kind==='archive'?r.archives:r.notifications;
   addOptions(list,names.map(n=>[n,displayName(n)]));if(names.includes(selected))list.value=selected;
 }
 panel._jobCounts=r.counts??(Number.isInteger(r.total)?{all:r.total}:null);
 const rows=panel.querySelector('tbody');rows.replaceChildren();
 for(const job of r.jobs){
   const tr=document.createElement('tr');
   tr.dataset.jobState=job.state||'';
   tr.dataset.jobDest=job.dest||'';
   const status=archive&&archiveJobStates[job.state];
   const stamp=wall(job.created);
   const time=cell(tr,(archive?stamp?.slice(11):stamp)||'—');
   if(archive){time.title=stamp||'';time.className='mono';}
   const target=cell(tr,displayName(job.dest)||'—');
   if(archive){
     target.title=job.dest;
     if(destinations.has(job.dest))target.setAttribute('data-no-translate','');
     else target.prepend(archiveText('span','Đích không còn trong cấu hình'),' · ');
   }
   const camera=job.payload.camera||job.payload.path;
   const label=archive&&camera?cameraInfo(camera.replace(/hd$/,''))?.label:'';
   const item=cell(tr,camera?(label?camera+' · '+label:camera):job.payload.type||'—');
   if(archive&&job.payload.file){
     const filename=archiveText('div',job.payload.file);
     filename.setAttribute('data-no-translate','');
     filename.className='job-clip';
     filename.style.overflowWrap='anywhere';
     item.append(filename);
   }
   const stateCell=cell(tr,archive&&Number.isInteger(job.progress)?pill(`Đang tải lên ${job.progress}%`,'job-uploading'):(status?pill(...status):job.state||'—'));
   const size=archive&&Number.isFinite(job.payload.size)?bytes(job.payload.size):'';
   const detail=cell(tr,[size,job.error,job.digest].filter(Boolean).join(' · ')||'—');
   if(archive){detail.className='job-detail mono';detail.title=detail.textContent;if(job.error)detail.classList.add('job-error');}
   const actions=cell(tr,'');
   if(archive&&(job.payload.file||size||job.error||job.digest)){
    const more=document.createElement('details');more.className='job-detail-mobile';
    more.append(archiveText('summary','Chi tiết'));
    if(job.payload.file)more.append(archiveText('div',job.payload.file));
    if(detail.textContent!=='—'){const info=archiveText('div',detail.textContent);info.className='mono';more.append(info);}
    actions.append(more);
   }
   if(job.state==='failed')actions.append(button('Thử lại',()=>opRequest({action:'retry',kind,id:job.id,...panel._historyQuery()},panel._renderHistory)));
   rows.append(tr);
 }
 if(archive){
   archiveDelivery=r.delivery||{};
   archiveActiveJobs.clear();
   panel._syncDestinations(r.archiveDestinations||[...destinations.values()]);
   for(const job of r.archiveUploads||[]){
     if(job.dest&&!archiveActiveJobs.has(job.dest))archiveActiveJobs.set(job.dest,job);
   }
   syncArchiveRowMetrics();
 }
 applyJobFilter(panel);
 if(list&&opField(panel,'result')){
   const report=()=>{
     const base='delivery/'+kind+'/'+list.value+'/',last=r.delivery?.[base+'success'],error=r.delivery?.[base+'error'];
     opField(panel,'result').textContent=uiTranslate('Thành công gần nhất')+' '+wall(last?.time)+' · '+uiTranslate('Lỗi gần nhất')+' '+(error?wall(error.time)+' '+error.error:'—');
   };
   list.onchange=report;report();
 }
 if(r.monitorError)notice(r.monitorError,true);
}
function applyJobFilter(panel){
 const f=panel._jobFilter||'all';
 const isArchive=panel.dataset.jobs==='archive';
 const counts={all:0,queued:0,failed:0,done:0};
 for(const tr of panel.querySelectorAll('tbody tr')){
  const st=tr.dataset.jobState||'', dest=tr.dataset.jobDest||'';
  const group=st==='queued'||st==='running'?'queued':st==='failed'?'failed':['done','cancelled','expired'].includes(st)?'done':'';
  const picked=panel._archiveDestination;
  const destMatch=!isArchive||!picked||dest===picked;
  if(destMatch){counts.all++;if(group)counts[group]++;}
  const stateMatch=f==='all'||f===group;
  tr.hidden=!(destMatch&&stateMatch);
 }
 if(isArchive){
  for(const item of panel.querySelectorAll('[data-job-filter] [data-jf]')){
   const label={all:'Tất cả',queued:'Đang chờ',failed:'Lỗi',done:'Xong'}[item.dataset.jf];
   const count=panel._jobCounts?.[item.dataset.jf]??counts[item.dataset.jf];
   item.replaceChildren(archiveText('span',label));
   if(count)item.append(archiveText('small',` (${count})`));
  }
 }
}
function historyErrorText(err){
 if(err?.status===504||/^HTTP 504\b/.test(err?.message||''))return uiTranslate('Máy chủ hoặc proxy phản hồi chậm (HTTP 504). Đang giữ bảng dữ liệu gần nhất.');
 if(err?.status===503)return uiTranslate('CSDL tác vụ đang bận (khóa SQLite). Thử lại sau giây lát.');
 if(err?.status===500)return uiTranslate('Lỗi truy vấn CSDL tác vụ; xem nhật ký hệ thống.');
 return uiTranslate(err?.message||'HTTP error');
}
for(const panel of document.querySelectorAll('[data-jobs]')){
 const kind=panel.dataset.jobs,limit=50;
 panel._historyOffset=0;
 panel._historyQuery=()=>({limit,offset:panel._historyOffset,...panel._destinationQuery?.(),...panel._jobFilterQuery?.()});
 const statusEl=document.createElement('p');statusEl.className='history-status';statusEl.dataset.historyStatus='';statusEl.setAttribute('role','status');statusEl.hidden=true;
 const orphanBox=document.createElement('div');orphanBox.className='orphan-preview';orphanBox.dataset.orphanPreview='';orphanBox.hidden=true;
 const pager=document.createElement('div');pager.className='history-pager';pager.dataset.pager='';pager.hidden=true;
 const tableWrap=panel.querySelector('.tablewrap');
 tableWrap.before(statusEl,orphanBox);
 tableWrap.after(pager);
 const setStatus=(text,tone='')=>{statusEl.textContent=text||'';statusEl.dataset.tone=tone;statusEl.hidden=!text;};
 const renderPager=r=>{
   const total=Number.isInteger(r.total)?r.total:(r.jobs?.length||0);
   const pageSize=Number.isInteger(r.limit)?r.limit:limit;
   const offset=Number.isInteger(r.offset)?r.offset:panel._historyOffset;
   if(total<=pageSize&&offset===0){pager.hidden=true;pager.replaceChildren();return;}
   const pages=Math.max(1,Math.ceil(total/pageSize));
   const page=Math.floor(offset/pageSize)+1;
   const prev=button('‹',()=>{panel._historyOffset=Math.max(0,offset-pageSize);loadHistory(true,true);});
   prev.className='btn-sm icon-btn';prev.setAttribute('aria-label','Trang trước');
   prev.disabled=offset<=0;
   const next=button('›',()=>{panel._historyOffset=offset+pageSize;loadHistory(true,true);});
   next.className='btn-sm icon-btn';next.setAttribute('aria-label','Trang sau');
   next.disabled=!(r.hasMore??(offset+pageSize<total));
   const endIdx=Math.min(total,offset+(r.jobs?.length||pageSize));
   const info=archiveText('span',`Hiển thị ${offset+1}–${endIdx} / ${total}`);
   pager.replaceChildren(info,prev,next);
   pager.hidden=false;
 };
 const render=r=>{
   if(Number.isInteger(r.offset)&&r.offset>0&&Number.isInteger(r.total)&&r.offset>=r.total){
     panel._historyOffset=Math.max(0,Math.floor((r.total-1)/limit)*limit);
     loadHistory(true,true);
     return;
   }
   const signature=JSON.stringify(r);
   if(panel._historySignature!==signature){
     panel._historySignature=signature;
     historyPanel(panel,r);
     renderPager(r);
   }
 };
 panel._renderHistory=render;
 let controller=null,manualBusy=false,reqSeq=0,lastClick=0,timer=0,backoff=0,running=false,auto=null;
 const abortCurrent=()=>{
   clearTimeout(timer);timer=0;
   if(controller){controller.abort();controller=null;}
 };
 panel._abortHistory=abortCurrent;
 const scheduleNext=()=>{
   clearTimeout(timer);timer=0;
   if(!auto||!auto.checked||!panel._followHistory||panel.inert||document.hidden||!panel.getClientRects().length||
      $('adminSession').dataset.active!=='1')return;
   const delay=backoff?Math.min(30000,5000*2**(backoff-1)):(running?2500:6000);
   timer=setTimeout(()=>loadHistory(false),delay);
 };
 async function loadHistory(manual,force=false){
   if(manual){
     const now=Date.now();
     if(!force&&(controller||manualBusy||now-lastClick<250))return;
     lastClick=now;
     manualBusy=true;
     try{
       if(!await adminPassword())return;
     }finally{manualBusy=false;}
     panel._followHistory=true;
   }else{
     if(controller||manualBusy||!auto?.checked||!panel._followHistory||panel.inert||document.hidden||!panel.getClientRects().length||
        $('adminSession').dataset.active!=='1')return;
   }
   abortCurrent();
   const epoch=opsEpoch,seq=++reqSeq;
   const ac=new AbortController();controller=ac;
   try{
     const r=await api('advanced',{action:'history',kind,...panel._historyQuery()},ac.signal);
     if(epoch!==opsEpoch||seq!==reqSeq||ac.signal.aborted)return;
     backoff=0;
     running=Boolean(r.jobs?.some(j=>j.state==='running'));
     if(statusEl.dataset.tone==='bad')setStatus('');
     render(r);
   }catch(err){
     if(err?.name==='AbortError'||epoch!==opsEpoch||seq!==reqSeq)return;
     backoff=Math.min(4,backoff+1);
     setStatus(historyErrorText(err),'bad');
     if(manual)notice(historyErrorText(err),true);
   }finally{
     if(controller===ac)controller=null;
     scheduleNext();
   }
 }
 panel._scheduleHistory=()=>{backoff=0;scheduleNext();};
 panel._autoLoadHistory=()=>{if($('adminSession').dataset.active==='1'){panel._followHistory=true;loadHistory(false);}};
 opField(panel,'history').onclick=()=>loadHistory(true);
 if(kind==='archive'){
   const controls=opField(panel,'history').parentElement;
   const select=opField(panel,'destination');
   panel._archiveDestination='';
   panel._destinationQuery=()=>panel._archiveDestination?{destination:panel._archiveDestination}:{};
   panel._jobFilterQuery=()=>({jobFilter:panel._jobFilter||'all'});
   panel._selectJobFilter=filter=>{
     if((panel._jobFilter||'all')===filter)return;
     panel._jobFilter=filter;
     panel._historyOffset=0;
     panel._historySignature='';
     for(const b of panel.querySelectorAll('[data-jf]')){
       const selected=b.dataset.jf===filter;
       b.classList.toggle('active',selected);
       b.setAttribute('aria-pressed',String(selected));
     }
     applyJobFilter(panel);
     loadHistory(true,true);
   };
   panel._syncDestinations=(targets)=>{
     const options=[['','Mọi đích'],...targets.map(t=>[t.id,archiveDestinationName(t.kind,t.label)])];
     const signature=JSON.stringify(options);
     if(signature===select.dataset.options)return;
     select.dataset.options=signature;
     select.replaceChildren();
     addOptions(select,options);
     for(const option of Array.from(select.options).slice(1))option.setAttribute('data-no-translate','');
     select.value=panel._archiveDestination;
     if(select.selectedIndex<0)panel._selectDestination('');
   };
   panel._selectDestination=(id)=>{
     panel._archiveDestination=id;
     panel._jobCounts=null;
     select.value=id;
     const label=select.selectedOptions[0]?.textContent;
     const filter=opField(panel,'active-destination');
     filter.hidden=!id||!label;
     filter.firstElementChild.textContent=label||'';
     for(const control of document.querySelectorAll('.dest-view-jobs'))control.setAttribute('aria-pressed',String(control.dataset.destination===id));
     panel._historyOffset=0;
     panel._historySignature='';
     applyJobFilter(panel);
     loadHistory(true,true);
   };
   select.onchange=()=>panel._selectDestination(select.value);
   opField(panel,'clear-destination').onclick=()=>panel._selectDestination('');

   const menu=rowMenu(controls,'history','archive');
   menu.panel.classList.add('history-menu');
   auto=archiveField(menu.panel,'','Tự làm mới lịch sử','checkbox',true);
   auto.setAttribute('role','switch');
   auto.addEventListener('change',()=>{
     if(auto.checked){panel._followHistory=true;scheduleNext();}
     else abortCurrent();
   });
   const clearBtn=menu.item('Xóa lịch sử đã kết thúc',async()=>{
     if(!uiConfirm('Xóa các mục đã hoàn tất, đã hủy và hết hạn khỏi lịch sử?'))return;
     abortCurrent();
     panel.inert=true;
     try{
       await opRequest({action:'clear-archive-history',kind,confirm:'CLEAR',...panel._historyQuery(),offset:0},r=>{
         panel._historyOffset=0;
         render(r);
         if(Number.isInteger(r.deleted)){
           setStatus(r.deleted>0?`Đã xóa ${r.deleted} tác vụ đã kết thúc.`:'Không có tác vụ đã kết thúc để xóa.',r.deleted>0?'ok':'');
         }
       });
     }finally{panel.inert=false;scheduleNext();}
   },'archive-history-clear',true);
   const orphanBtn=menu.item('Dọn tác vụ mất đích',async()=>{
     abortCurrent();
     await opRequest({action:'archive-orphan-preview',kind},r=>{
       if(!r.total){
         orphanBox.hidden=true;orphanBox.replaceChildren();
         setStatus('Không có tác vụ đang chờ nào bị mất đích.');
         return;
       }
       const heading=archiveText('div',`Tác vụ đang chờ có đích không còn trong cấu hình: ${r.total}`);
       const list=document.createElement('ul');
       for(const item of r.destinations||[]){
         const li=document.createElement('li');
         const id=document.createElement('code');id.setAttribute('data-no-translate','');id.textContent=item.dest;
         li.append(id,document.createTextNode(' · '),archiveText('span',`${item.count} tác vụ`));
         list.append(li);
       }
       const actRow=document.createElement('div');actRow.className='controls';
       const confirmBtn=dangerButton('Xác nhận hủy tác vụ mất đích',async()=>{
         panel.inert=true;
         try{
           await opRequest({action:'archive-orphan-cancel',kind,token:r.token,confirm:'CANCEL ORPHANS'},res=>{
             orphanBox.hidden=true;orphanBox.replaceChildren();
             setStatus(`Đã chuyển ${res.cancelled} tác vụ mất đích sang Đã hủy. Dùng Xóa lịch sử đã kết thúc để ẩn.`,'ok');
           });
         }finally{panel.inert=false;}
         await loadHistory(true,true);
       });
       const cancelBtn=button('Hủy',()=>{orphanBox.hidden=true;orphanBox.replaceChildren();});
       actRow.append(confirmBtn,cancelBtn);
       orphanBox.replaceChildren(heading,list,actRow);
       orphanBox.hidden=false;
     });
   });
   const describe=(button,text)=>{
     button.setAttribute('aria-label',button.textContent);
     button.append(archiveText('small',text));
   };
   describe(orphanBtn,'Xem trước và hủy tác vụ đang chờ của đích đã gỡ.');
   describe(clearBtn,'Xóa tác vụ đã hoàn tất, đã hủy hoặc hết hạn. Giữ các bản ghi và bản sao.');
   const divider=document.createElement('hr');divider.className='cam-menu-sep';
   menu.panel.append(orphanBtn,divider,clearBtn);
 }
 if(opField(panel,'test'))opField(panel,'test').onclick=()=>{
   const name=opField(panel,'target')?.value;
   if(name)opRequest({action:kind==='archive'?'test-archive':'test',kind,name},r=>{if(r.jobs)render(r);else if(opField(panel,'result'))opField(panel,'result').textContent='OK';});
 };
}
let wizardToken='';
async function wizard(action) {
 if (!await adminPassword()) return;
 try {
   if(action==='interfaces'){
     const {interfaces}=await api('wizard/interfaces',{});
     $('wizInterface').replaceChildren(); addOptions($('wizInterface'),Object.entries(interfaces)); return;
   }
   if(action==='discover'){
     const {devices}=await api('wizard/discover',{interface:$('wizInterface').value});
     $('wizFound').replaceChildren();addOptions($('wizFound'),devices.map(x=>[x,x]));
     if(devices.length)$('wizUrl').value=devices[0];return;
   }
   if(action==='preview'){
     $('wizSave').disabled=true; wizardToken=''; $('wizMapping').textContent='';
     const result=await api('wizard/preview',{url:$('wizUrl').value,username:$('wizUser').value,password:$('wizPass').value});
     wizardToken=result.token; $('wizMapping').textContent=Object.entries(result.profiles)
       .map(([q,v])=>q.toUpperCase()+' '+v.width+' × '+v.height).join(' / ');
     $('wizSave').disabled=false;return;
   }
   if(action==='save' && wizardToken && uiConfirm('Lưu camera ở OFF')){
     const result=await api('wizard/save',{token:wizardToken,confirm:'ADD',label:$('wizLabel').value});
     $('onvifDialog')?.close();notice(result.name);wizardToken='';$('wizSave').disabled=true;await refreshStatus();
   }
 } catch(error){notice(error.message,true);} finally {if(action==='preview')$('wizPass').value='';}
}
$('wizInterfaces').onclick=()=>wizard('interfaces');$('wizDiscover').onclick=()=>wizard('discover');
$('wizFound').onchange=()=>{$('wizUrl').value=$('wizFound').value;invalidatePreview();};
function invalidatePreview(){wizardToken='';$('wizSave').disabled=true;$('wizMapping').textContent='';}
for(const id of ['wizUrl','wizUser','wizPass'])$(id).oninput=invalidatePreview;
$('wizPreview').onclick=()=>wizard('preview');$('wizSave').onclick=()=>wizard('save');
if($('gallerySave'))$('gallerySave').onclick=async()=>{
 const delay=$('galleryDelay');
 if(!delay.reportValidity()||!await adminPassword())return;
 try{await api('gallery/config',{enabled:$('galleryOn').checked,days:Number($('galleryDays').value),mib:Number($('galleryMib').value),delaySeconds:delay.valueAsNumber});snapshotDirty=false;notice('OK');}
 catch(error){notice(error.message,true);}
};
let mqttLoaded=false, mqttDirty=false, mqttEpoch=0, mqttBusy=false, mqttEnabled=false;
function syncMqttControls(){
 const admin=$('adminSession').dataset.active==='1';
 const summary=state.status?.mqttDiscovery;
 $('mqttToggle').hidden=!admin&&typeof summary?.enabled!=='boolean';
 $('mqttSettings').hidden=!admin;
 if(!admin||!mqttBusy)$('mqttEnabled').checked=admin?mqttEnabled:summary?.enabled===true;
 $('mqttEnabled').disabled=!admin||mqttBusy||!mqttLoaded;
 $('mqttSave').hidden=!admin||!mqttEnabled||!mqttDirty;
 $('mqttSave').disabled=mqttBusy;$('mqttRefresh').disabled=mqttBusy;
 if(!admin)mqttStatus(summary?.status||'unknown');
}
function clearMqttForm(){
 mqttEpoch++;mqttLoaded=false;mqttDirty=false;mqttEnabled=false;
 for(const id of ['mqttHost','mqttUser','mqttPass'])$(id).value='';
 $('mqttPass').placeholder='Password';
 $('mqttPort').value='8883';$('mqttTls').checked=true;$('mqttClear').checked=false;
 if($('adminSession').dataset.active==='1')mqttStatus('unknown');
 syncMqttControls();
}
function mqttStatus(value){
 const states={online:['Đã kết nối','ok'],disabled:['Đã tắt',''],unconfigured:['Chưa cấu hình',''],
   connecting:['Đang kết nối',''],cleaning:['Đang dọn topic',''],unknown:['Chưa xác định','']};
 const badge=$('mqttState');
 if(badge.dataset.state===value)return;
 const [label,tone]=states[value]||['Lỗi kết nối MQTT','bad'];
 badge.dataset.state=value;badge.textContent=label;badge.className='pill '+tone;
}
$('mqttPanel').addEventListener('input',e=>{
 if(fieldsToEnable().includes(e.target.id)){mqttDirty=true;syncMqttControls();}
});
$('mqttTls').addEventListener('change',()=>{
 const cur=$('mqttPort').value.trim();
 if($('mqttTls').checked){if(!cur||cur==='1883')$('mqttPort').value='8883';}
 else{if(!cur||cur==='8883')$('mqttPort').value='1883';}
});
async function mqttDiscovery(enabled, background=false) {
 if(mqttBusy || (background && $('adminSession').dataset.active!=='1'))return;
 mqttBusy=true;syncMqttControls();
 try {
   if(!background && !await adminPassword())return;
   const epoch=mqttEpoch;
   const data=enabled===undefined?{}:{enabled};
   if(enabled){
     if(!mqttLoaded){notice('Đọc cấu hình MQTT trước khi lưu.',true);return;}
     Object.assign(data,{host:$('mqttHost').value.trim(),port:Number($('mqttPort').value),
       tls:$('mqttTls').checked,username:$('mqttUser').value});
     if($('mqttClear').checked)data.clearPassword=true;
     if($('mqttPass').value)data.password=$('mqttPass').value;
   }
   const fields=['mqttHost','mqttPort','mqttTls','mqttUser','mqttPass','mqttClear'];
   if(enabled!==undefined)for(const id of fields)$(id).disabled=true;
   const cfg=await api('integration/mqtt',data);
   if(epoch!==mqttEpoch || $('adminSession').dataset.active!=='1')return;
   mqttStatus(cfg.status);
   mqttEnabled=cfg.enabled===true;
   if(state.status)state.status.mqttDiscovery={enabled:mqttEnabled,status:cfg.status};
   $('mqttPass').placeholder=cfg.passwordSet?'Đã lưu mật khẩu':'Password';
   if(!mqttDirty || enabled===true){
     $('mqttHost').value=cfg.host||'';$('mqttUser').value=cfg.username||'';
     $('mqttTls').checked=cfg.tls!==false;$('mqttPort').value=cfg.port??(cfg.tls===false?1883:8883);
     $('mqttPass').value='';$('mqttClear').checked=false;mqttDirty=false;
   }
   mqttLoaded=true;
 }catch(error){mqttStatus('error');if(!background)notice(error.message,true);}
 finally{mqttBusy=false;for(const field of fieldsToEnable())$(field).disabled=false;syncMqttControls();}
}
function fieldsToEnable(){return ['mqttHost','mqttPort','mqttTls','mqttUser','mqttPass','mqttClear'];}
$('mqttRefresh').onclick=()=>$('adminSession').dataset.active==='1'?mqttDiscovery():refreshStatus();
$('mqttEnabled').onchange=()=>mqttDiscovery($('mqttEnabled').checked);
$('mqttSave').onclick=()=>mqttDiscovery(true);
setInterval(()=>{if(!document.hidden && state.tab==='integrations' && $('mqttPanel').getClientRects().length)mqttDiscovery(undefined,true);},10000);
let audioRelay=null,audioFrame=null,audioGeneration=0,audioBusy=false;
function updateAudioButton(){
 const button=$('liveAudio');
 const label=audioRelay?'Tắt audio relay':audioBusy?'Đang kiểm tra audio…':'Audio thông minh';
 button.disabled=audioBusy||!state.live||(!audioRelay&&(state.layout!==1||!LIVE.includes(state.cam)));
 if($('liveAudioText'))$('liveAudioText').textContent=label;else button.textContent=label;
 button.title=label;button.setAttribute('aria-label',label);
 button.classList.toggle('audio-active',!!audioRelay);
}
const expandIconSvg='<svg aria-hidden="true" class="ui-icon i-sm" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>';
function updateStopLiveButton(){
 const btn=$('stopLive'),fsBtn=$('liveFullscreen');if(!btn)return;
 const stopped=!state.live;
 btn.dataset.stopped=stopped?'1':'0';
 $('stopLiveIconStop').toggleAttribute('hidden',stopped);
 $('stopLiveIconPlay').toggleAttribute('hidden',!stopped);
 const tip=stopped?'Phát lại Live':'Dừng Live';
 btn.title=tip;btn.setAttribute('aria-label',tip);
 if(fsBtn)fsBtn.disabled=!state.live||!LIVE.length;
}
function stopAudioRelay(){audioGeneration++;audioBusy=false;audioFrame=null;const r=audioRelay;audioRelay=null;if(r){clearInterval(r.timer);api('audio/stop',{token:r.token}).catch(()=>{});}updateAudioButton();}
function setLiveAudioPlaying(frame,playing){
 if(frame._liveAudioPlaying===playing)return;
 frame._liveAudioPlaying=playing;
 const flags=frame.closest('.tile')?.querySelector('.tile-status');
 if(flags)renderTileStatus(flags);
}
function clearLiveAudio(frame){
 frame._liveAudioWatcher?.abort();
 setLiveAudioPlaying(frame,false);
}
function setLiveSource(frame,src,sound=null){
 clearLiveAudio(frame);
 frame._logObserver?.disconnect();
 frame._liveSound=sound;
 frame.src=src;
}
function watchLiveAudio(frame,video,message){
 clearLiveAudio(frame);
 const watcher=new AbortController();
 frame._liveAudioWatcher=watcher;
 const {signal}=watcher;
 const update=()=>{
   if(signal.aborted||!frame.isConnected||frame.contentDocument!==video.ownerDocument)return;
   let playing=false;
   if(!video.paused&&!video.ended&&!video.muted&&video.volume>0&&video.readyState>=3&&!message?.textContent.trim()){
     playing=video.srcObject?.getAudioTracks
       ? video.srcObject.getAudioTracks().some(track=>track.enabled&&!track.muted&&track.readyState==='live')
       : video.webkitAudioDecodedByteCount>0||Array.from(video.audioTracks||[]).some(track=>track.enabled);
   }
   setLiveAudioPlaying(frame,playing);
 };
 for(const event of ['loadeddata','playing','timeupdate','volumechange','pause','waiting','emptied','ended','error']){
   video.addEventListener(event,update,{signal});
 }
 update();
 return update;
}
const rtcPlayers = new Map();
function clearRtc() {
 for (const close of [...rtcPlayers.values()]) close();
}
function liveCodecOK(stream) {
 const tracks = streamTrackNames(stream).join(' ');
 const videoCaps = window.RTCRtpReceiver?.getCapabilities?.('video');
 const audioCaps = window.RTCRtpReceiver?.getCapabilities?.('audio');
 const supports = (caps,names) => !caps || caps.codecs.some(c=>names.includes(c.mimeType.toLowerCase()));
 if (/H265|HEVC/i.test(tracks) && !supports(videoCaps,['video/h265'])) return false;
 if (/H264|AVC/i.test(tracks) && !supports(videoCaps,['video/h264'])) return false;
 if (/MPEG-4 Audio|AAC/i.test(tracks) && !supports(audioCaps,['audio/mp4a-latm','audio/mpeg4-generic'])) return false;
 if (/G711/i.test(tracks) && !supports(audioCaps,['audio/pcma','audio/pcmu'])) return false;
 return !/opus/i.test(tracks) || supports(audioCaps,['audio/opus']);
}
async function startRtc(frame, path, stream, mode, label, loading, options) {
 const controller = new AbortController();
 let pc, session, monitor, signalingTimer, closed=false;
 const endpoint = new URL('rtc/'+path+'/whep',document.baseURI);
 function close() {
   if (closed) return;
   closed=true; rtcPlayers.delete(frame); controller.abort(); clearInterval(monitor); clearTimeout(signalingTimer);
   clearLiveAudio(frame);
   if (pc) {pc.onconnectionstatechange=null; pc.close();}
   if (session) fetch(session,{method:'DELETE',keepalive:true}).catch(()=>{});
 }
 function fail(reason) {
   if (closed) return;
   close(); loading.remove(); label.textContent=reason;
   if (mode==='auto' && frame.isConnected) {
     const note=document.createElement('span'); note.className='hls-state'; note.textContent=reason;
     label.after(note); setLiveSource(frame,'/live/'+path+'/?autoplay=true&muted=true');
   }
 }
 rtcPlayers.set(frame,close);
 try {
   const {webrtcEnabled}=await options;
   if(closed||!frame.isConnected)return;
   if(webrtcEnabled===false)return fail('WebRTC chưa bật trên máy chủ');
   if (!window.RTCPeerConnection || !liveCodecOK(stream)) return fail('Codec không tương thích');
   label.textContent='WebRTC đang kết nối';
   const doc=frame.contentDocument, video=doc.createElement('video');
   doc.body.style.cssText='margin:0;background:black;height:100vh;display:grid;place-items:center';
   video.style.cssText='width:100%;height:100%;object-fit:contain';
   video.autoplay=true; video.playsInline=true; video.muted=true; video.controls=true;
   doc.body.replaceChildren(video);
   applyLiveAspect(frame,effectiveAspect(frame.dataset.camera,frame.dataset.quality));
   pc=new RTCPeerConnection();
   const iceConnected=()=>['connected','completed'].includes(pc.iceConnectionState);
   const media=new MediaStream(); video.srcObject=media;
   watchLiveAudio(frame,video);
   pc.ontrack=e=>{media.addTrack(e.track);video.play().catch(()=>{});};
   pc.onconnectionstatechange=()=>{
     if(pc.connectionState==='failed')fail(iceConnected()?'WebRTC lỗi kết nối media':'Không kết nối được ICE');
   };
   pc.addTransceiver('video',{direction:'recvonly'}); pc.addTransceiver('audio',{direction:'recvonly'});
   let frames=0;
   if (video.requestVideoFrameCallback) {
     const onFrame=()=>{if(!closed){frames++;video.requestVideoFrameCallback(onFrame);}};
     video.requestVideoFrameCallback(onFrame);
   }
   await pc.setLocalDescription(await pc.createOffer());
   if (pc.iceGatheringState!=='complete') await new Promise(resolve=>{
     const timer=setTimeout(done,1800);
     function done(){clearTimeout(timer);pc.removeEventListener('icegatheringstatechange',check);resolve();}
     function check(){if(pc.iceGatheringState==='complete')done();}
     pc.addEventListener('icegatheringstatechange',check);
   });
   if(closed)return;
   signalingTimer=setTimeout(()=>fail('WHEP không phản hồi'),14000);
   const res=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/sdp'},
      body:pc.localDescription.sdp, signal:controller.signal, redirect:'error'});
   if(res.status!==201)return fail('WHEP HTTP '+res.status);
   const location=res.headers.get('Location')||'';
   const id=new URL(location,endpoint).pathname.match(/\/whep\/([a-zA-Z0-9-]{1,64})$/);
   if(!id)throw Error();
   session=endpoint.href+'/'+id[1];
   await pc.setRemoteDescription({type:'answer',sdp:await res.text()});
   if(closed)return;
   clearTimeout(signalingTimer);
   const negotiatedAt=performance.now();
   let iceAt, lastFrameAt, previousTime=-1, previousFrames=0;
   monitor=setInterval(()=>{
     const now=performance.now();
     if(document.hidden){
       // Browsers can suspend frame presentation in a minimized window.
       if(lastFrameAt===undefined)iceAt=now;
       else lastFrameAt=now;
       return;
     }
     if(!iceConnected()){
       if(now-(lastFrameAt??iceAt??negotiatedAt)>(lastFrameAt===undefined?12000:8000)){
         fail('Không kết nối được ICE');
       }
       return;
     }
     iceAt??=now;
     const decoded=frames||video.getVideoPlaybackQuality?.().totalVideoFrames||0;
     if(decoded>=2&&video.videoWidth>0&&previousTime>=0&&video.currentTime>previousTime&&decoded>previousFrames){
       lastFrameAt=now;
       loading.remove();
       if(label.textContent!=='WebRTC OK')label.textContent='WebRTC OK';
     }
     previousTime=video.currentTime;
     previousFrames=decoded;
     if(now-(lastFrameAt??iceAt)>(lastFrameAt===undefined?12000:8000)){
       fail(lastFrameAt===undefined?'ICE đã kết nối · chưa có frame':'Không nhận được frame');
     }
   },250);
 } catch {fail('Kết nối WHEP thất bại');}
}
const defaultLayout=Number(uiPref('defaultLayout'));
state.layout=[6,8].includes(defaultLayout)?9:[1,4,9,12].includes(defaultLayout)?defaultLayout:1;
if([6,8].includes(defaultLayout))uiPref('defaultLayout',String(state.layout));
state.quality=uiPref('defaultQuality')==='hd'?'hd':'sd';
$('defaultLayout').value=String(state.layout);$('defaultQuality').value=state.quality;
$('defaultProtocol').value=uiPref('liveProtocol')||'default';
const saveLiveDefaults=event=>{
 if(event.target.id==='defaultQuality'){
  state.quality=event.target.value;uiPref('defaultQuality',state.quality);
 }
 uiPref('defaultLayout',$('defaultLayout').value);
 const protocol=$('defaultProtocol').value;uiPref('liveProtocol',protocol==='default'?'':protocol);
 notice('Đã lưu');
};
for(const id of ['defaultLayout','defaultQuality','defaultProtocol'])$(id).onchange=saveLiveDefaults;
function updateQualityButton(cams=[]){
 const btn=$('liveQuality');if(!btn)return;
 const hasHD=cams.some(c=>cameraInfo(c)?.hasHD);
 const quality=hasHD?state.quality:'sd';
 btn.textContent=quality.toUpperCase();
 btn.dataset.quality=quality;
 btn.disabled=!hasHD;
 const tip=quality==='hd'?'HD · Chuyển SD / HD':(hasHD?'SD · Chuyển SD / HD':'SD');
 btn.title=tip;btn.setAttribute('aria-label',tip);
}
updateQualityButton();
$('liveProtocol').value=uiPref('liveProtocol')||document.querySelector('meta[name="nvr-live-protocol"]')?.content||'hls';
$('liveProtocol').onchange=()=>{uiPref('liveProtocol',$('liveProtocol').value);renderLive();};
function stopLive(){clearRtc();stopAudioRelay();state.live=false;updateAudioButton();updateStopLiveButton();$('liveGrid').replaceChildren();const d=document.createElement('div');d.className='empty';d.textContent='Live View đã dừng · Recording không bị ảnh hưởng';$('liveGrid').append(d);$('liveHint').textContent='Chọn camera hoặc SD/HD để xem lại.';}
function livePage(){const size=state.layout,idx=Math.max(0,LIVE.indexOf(state.cam));return {page:Math.floor(idx/size),size,total:Math.max(1,Math.ceil(LIVE.length/size))};}
function renderPagination(){const {page,size,total}=livePage();$('livePager').hidden=total<=1;$('livePageInfo').textContent=`${page+1}/${total}`;$('livePrev').disabled=page===0;$('liveNext').disabled=page+1>=total;}
function changeLivePage(delta){const {page,size,total}=livePage();const n=page+delta;if(n<0||n>=total)return;state.cam=LIVE[n*size];state.live=true;renderLive();}
$('livePrev').onclick=()=>changeLivePage(-1);$('liveNext').onclick=()=>changeLivePage(1);
function statusFlag(text,kind,detail){const n=document.createElement('span');n.className='tile-flag '+kind;n.textContent=text;n.title=detail;n.setAttribute('aria-label',detail);return n;}
function renderTileStatus(el){const c=cameraInfo(el.dataset.camera),e=state.status?.events?.cameras?.[el.dataset.camera];el.replaceChildren();if(!c){el.append(statusFlag('?','warn','Chưa có trạng thái backend'));return;}
 for(const [i,k] of ['SD','HD'].entries()){const st=c.streams[i],online=st?.state||'UNKNOWN';el.append(statusFlag(k,online==='ONLINE'?'ok':online==='IDLE'?'idle':online==='OFFLINE'?'bad':online==='UNKNOWN'?'warn':'off',k+' stream: '+online));}
 const r=recordingInfo(c),mode=c.managed||'YAML';if(r.active.length)el.append(statusFlag('REC '+r.active.join('+'),'rec','Đang ghi '+r.active.join(' + ')+' (file cập nhật <3 phút) · Mode '+mode));if(r.waiting.length)el.append(statusFlag('WAIT '+r.waiting.join('+'),'warn','Đã bật ghi, chưa xác nhận file mới · '+mode));if(r.unknown.length)el.append(statusFlag('REC ?','warn','Chưa biết trạng thái '+r.unknown.join('+')));if(!r.active.length&&!r.waiting.length&&!r.unknown.length)el.append(statusFlag('REC OFF','off','Không bật ghi · Mode '+mode));
 const ev=eventInfo(c,e);el.append(statusFlag(ev.label,ev.kind,ev.detail));if(isEvent(c)&&e?.provider&&e.provider!=='isapi')el.append(statusFlag(providerLabels[e.provider]||'EVT','idle',e.provider));if(e?.manual)el.append(statusFlag('MANUAL','motion','Manual event active'));if(isEvent(c)&&e?.connected&&e.active&&!e.manual)el.append(statusFlag(e.phase==='VMD'?'MOT':'POST','motion',e.phase==='VMD'?'VMD vừa nhận (≤3s)':'Post-recording '+Math.ceil(e.active)+'s'));if(ev.fallback)el.append(statusFlag('FB','warn','Yêu cầu ghi SD dự phòng: '+ev.detail));
 const quality=el.dataset.quality==='hd'?'HD':'SD';
 const codecs=sourceAudioCodecs(c.streams[quality==='HD'?1:0]);
 if(codecs.length){
   const audioPlaying=el.closest('.tile')?.querySelector('iframe')?._liveAudioPlaying===true;
   const audioState=audioPlaying?'Âm thanh đang phát':'Âm thanh chưa phát';
   el.append(statusFlag('AUD',audioPlaying?'ok':'off',`${quality} · Codec nguồn ${codecs.join(', ')} · ${audioState}`));
 }
}
function renderLive(reloadFrame=null){if(state.tab!=='live')return;renderPagination();if(!LIVE.length){clearRtc();stopAudioRelay();$('liveGrid').textContent=ALL_LIVE.length?'Không có camera phù hợp bộ lọc. Chọn All và áp dụng lại.':'Chưa có camera. Mở Camera & Ghi hình để thêm camera.';updateAudioButton();updateStopLiveButton();return;}for(const c of LIVE){const b=$('live-'+c);b.classList.toggle('active',c===state.cam);}document.querySelectorAll('[data-layout]').forEach(b=>{if(b.tagName==='BUTTON')b.classList.toggle('active',Number(b.dataset.layout)===state.layout);});
const {page,size}=livePage();const cams=LIVE.slice(page*size,page*size+size);updateQualityButton(cams);updateAudioButton();updateStopLiveButton();
if(!state.live)return stopLive();const grid=$('liveGrid');grid.dataset.layout=cams.length===1?'1':state.layout;
const protocol=$('liveProtocol').value;
const qualityFor=c=>state.quality==='hd'&&cameraInfo(c)?.hasHD?'hd':'sd';
const frames=[...grid.querySelectorAll('iframe')];
if(!reloadFrame&&grid.dataset.protocol===protocol&&frames.length===cams.length&&
   frames.every((frame,i)=>frame.dataset.camera===cams[i]&&frame.dataset.quality===qualityFor(cams[i])))return;
const retained=new Map(frames.filter(f=>f!==reloadFrame&&cams.includes(f.dataset.camera)&&
  f.dataset.quality===qualityFor(f.dataset.camera)).map(f=>[f.dataset.camera,f.closest('.tile')]));
const keptOrder=cams.filter(c=>retained.has(c));
const reset=!frames.length||grid.dataset.protocol!==protocol||
  (!grid.moveBefore&&[...retained.keys()].some((c,i)=>c!==keptOrder[i]));
if(reset){
 clearRtc();stopAudioRelay();grid.replaceChildren();retained.clear();
}else{
 for(const frame of frames){
  if(retained.has(frame.dataset.camera))continue;
  if(frame===audioFrame)stopAudioRelay();
  rtcPlayers.get(frame)?.();
  clearLiveAudio(frame);
  frame._logObserver?.disconnect();
  frame.closest('.tile').remove();
 }
}
grid.dataset.protocol=protocol;
let cursor=grid.firstElementChild, liveOptions;
for(const c of cams){
 const kept=retained.get(c);
 if(kept){
  if(kept!==cursor)grid.moveBefore(kept,cursor);
  cursor=kept.nextElementSibling;
  continue;
 }
 const quality=qualityFor(c);const tile=document.createElement('div');tile.className='tile';const h=document.createElement('div');h.className='tilehead';const label=document.createElement('span');label.className='tile-camera-label';const camTxt=document.createElement('span');camTxt.textContent=`${c.toUpperCase()} · ${cameraLabel(c)}`;label.append(cameraDot(cameraInfo(c),quality),camTxt);const playerLabel=document.createElement('span');playerLabel.className='hls-state';playerLabel.dataset.player='loading';playerLabel.textContent='HLS đang tải';label.append(playerLabel);const full=button('',()=>{state.cam=c;state.layout=1;renderLive();});full.innerHTML=expandIconSvg;full.setAttribute('aria-label','Xem một camera');full.title='Xem một camera';const flags=document.createElement('span');flags.className='tile-status';flags.dataset.camera=c;flags.dataset.quality=quality;const actions=document.createElement('span');actions.className='stream-actions';actions.append(reconnectButton(c+(quality==='hd'?'hd':''),true),cameraLogButton(c+(quality==='hd'?'hd':''),true));h.append(label,flags,actions,full);renderTileStatus(flags);const iframe=document.createElement('iframe');iframe.title=c+' live';iframe.dataset.camera=c;iframe.dataset.quality=quality;const loading=document.createElement('span');loading.className='ui-viewer-loading';loading.textContent='Đang mở trình xem…';tile.append(loading);iframe.addEventListener('load',()=>{loading.remove();applyLiveAspect(iframe,effectiveAspect(c,iframe.dataset.quality));markLivePlayer(iframe,playerLabel);});const path=c+(quality==='hd'?'hd':'');
if(protocol==='hls')iframe.src='/live/'+path+'/?autoplay=true&muted=true';iframe.allow='autoplay; fullscreen';iframe.allowFullscreen=true;tile.append(h,iframe);grid.insertBefore(tile,cursor);
 if(protocol!=='hls'){
  liveOptions??=api('live-options').catch(()=>({}));
  startRtc(iframe,path,cameraInfo(c)?.streams[quality==='hd'?1:0],protocol,playerLabel,loading,liveOptions);
 }
}$('liveHint').textContent=state.quality==='hd'?'Camera thiếu HD sẽ dùng SD.':'SD không tạo thêm luồng từ DVR nếu SD đang được ghi.';}
for(const b of document.querySelectorAll('button[data-layout]'))b.onclick=()=>{state.layout=Number(b.dataset.layout);state.live=true;renderLive();};
$('liveQuality').onclick=()=>{
 const quality=state.quality==='sd'?'hd':'sd';
 state.quality=quality;$('defaultQuality').value=quality;uiPref('defaultQuality',quality);
 state.live=true;renderLive();
};$('stopLive').onclick=()=>{if(state.live){stopLive();}else{state.live=true;renderLive();}};
if($('liveFullscreen'))$('liveFullscreen').onclick=async()=>{
 const grid=$('liveGrid');
 try{
  if(document.fullscreenElement||document.webkitFullscreenElement){await(document.exitFullscreen?.()||document.webkitExitFullscreen?.());}
  else if(grid.requestFullscreen){await grid.requestFullscreen();}
  else if(grid.webkitRequestFullscreen){grid.webkitRequestFullscreen();}
  else{notice('Trình duyệt không hỗ trợ Fullscreen.',true);}
 }catch(e){notice(e.message||'Không bật được toàn màn hình.',true);}
};
async function openLiveAudio(frame,generation,previousSound){
 const result=await api('audio/start',{camera:frame.dataset.camera,quality:frame.dataset.quality});
 if(generation!==audioGeneration||!frame.isConnected){
   if(result.token)api('audio/stop',{token:result.token}).catch(()=>{});
   return;
 }
 rtcPlayers.get(frame)?.();
 setLiveSource(frame,`/live/${result.path}/?autoplay=true&muted=${previousSound?.muted??false}`,previousSound);
 refreshStatus();
 if(result.native){
   $('liveHint').textContent='AAC gốc · Nếu chưa có tiếng, nhấn biểu tượng loa trên player.';
   return;
 }
 const relay={token:result.token,canRecover:!previousSound,checking:false};
 relay.timer=setInterval(()=>keepLiveAudio(frame,generation,relay),15000);
 audioRelay=relay;
 $('liveHint').textContent='AAC relay · Bấm biểu tượng loa trên video để nghe. Chỉ chuyển mã audio; hình và bản ghi gốc không đổi.';
}
async function recoverLiveAudio(frame,generation,sound){
 let retryUntil;
 while(generation===audioGeneration&&frame.isConnected){
   try{
     await openLiveAudio(frame,generation,sound);
     return;
   }catch(error){
     if(error.status!==503)throw error;
     const now=performance.now();
     retryUntil??=now+20000;
     if(now+2000>=retryUntil)throw error;
   }
   await new Promise(resolve=>setTimeout(resolve,2000));
 }
}
async function keepLiveAudio(frame,generation,relay){
 if(audioRelay!==relay||relay.checking)return;
 relay.checking=true;
 try{
   await api('audio/keepalive',{token:relay.token});
   // Allow another recovery only after the new session has survived a keepalive.
   relay.canRecover=true;
 }catch(error){
   if(audioRelay!==relay)return;
   if(error.status!==409||!relay.canRecover){
     notice(error.message,true); renderLive(frame); return;
   }
   const video=frame.contentDocument?.querySelector('video');
   clearInterval(relay.timer);
   audioRelay=null;
   audioBusy=true; updateAudioButton();
   clearLiveAudio(frame);
   $('liveHint').textContent='Đang khôi phục âm thanh…';
   try{
     await recoverLiveAudio(frame,generation,{muted:video?.muted??true,volume:video?.volume??1});
   }catch(failure){
     if(generation===audioGeneration){notice(failure.message,true);renderLive(frame);}
   }finally{
     if(generation===audioGeneration){audioBusy=false;updateAudioButton();}
   }
 }finally{relay.checking=false;}
}
$('liveAudio').onclick=async()=>{
 if(audioRelay){renderLive(audioFrame);return;}
 if(audioBusy||state.layout!==1||!state.live)return;
 const frame=$('liveGrid').querySelector('iframe');
 if(!frame)return;
 const generation=++audioGeneration;
 audioFrame=frame;
 audioBusy=true; updateAudioButton();
 try{await openLiveAudio(frame,generation);}
 catch(error){if(generation===audioGeneration)notice(error.message,true);}
 finally{if(generation===audioGeneration){audioBusy=false;updateAudioButton();}}
};
let openRowMenuId=null;
let positionOpenRowMenu=null;
const TAB_DEFAULTS={cameras:'cam-list',storage:'st-overview',system:'systemOverview'};
state.subtabs={...TAB_DEFAULTS};
function selectSubtab(tab,value){
 if(tab==='system'){systemView(value);return;}
 const bar=document.querySelector(`[data-subtab="${tab}"]`);
 if(!bar)return;
 const buttons=[...bar.querySelectorAll('[data-sub]')];
 const selected=buttons.some(b=>b.dataset.sub===value)?value:TAB_DEFAULTS[tab];
 if(tab==='cameras'&&state.subtabs[tab]!==selected)closeRowMenus();
 state.subtabs[tab]=selected;
 uiPref('subtab-'+tab,selected);
 if(state.tab===tab){try{sessionStorage.setItem('nvr-active-subtab',selected);}catch{}}
 const section=$(tab);
 if(section){
  for(const p of section.querySelectorAll(':scope > [data-subpanel]'))p.hidden=p.dataset.subpanel!==selected;
 }
 for(const b of buttons){
  const on=b.dataset.sub===selected;
  b.classList.toggle('active',on);
  b.setAttribute('aria-pressed',String(on));
 }
 for(const jp of document.querySelectorAll('[data-jobs]')){
  const owner=jp.closest('[data-subpanel]')?.dataset.subpanel;
  if(state.tab===tab&&owner&&owner===selected)jp._scheduleHistory?.();
  else jp._abortHistory?.();
 }
 if(state.tab===tab){
  if(tab==='cameras'&&selected==='cam-events')loadGallerySettings();
  if(tab==='storage'&&selected==='st-backup')prepareArchiveSettings();
 }
}
let snapshotDirty=false;
function applyGallerySettings(settings){
 if(snapshotDirty || !settings)return;
 $('galleryOn').checked=settings.enabled;$('galleryDays').value=settings.days;$('galleryMib').value=settings.mib;
 $('galleryDelay').value=settings.delaySeconds??0;
}
async function loadGallerySettings(){try{applyGallerySettings(await api('gallery/settings'));}catch(e){notice(e.message,true);}}
for(const id of ['galleryOn','galleryDays','galleryMib','galleryDelay'])$(id).oninput=()=>{snapshotDirty=true;};
let displayDirty=false;
$('globalAspect').onchange=()=>{displayDirty=true;saveGlobalAspect();};
const quotaDrafts=new Map();
$('quotaRows').addEventListener('input',e=>quotaDrafts.set(e.target.id,e.target.value));
$('totalQuota').addEventListener('input',e=>quotaDrafts.set(e.target.id,e.target.value));
for(const b of document.querySelectorAll('[data-subtab] [data-sub]')){
 b.onclick=()=>selectSubtab(b.closest('[data-subtab]').dataset.subtab,b.dataset.sub);
}
for(const t of ['cameras','storage']){
 const saved=uiPref('subtab-'+t);
 selectSubtab(t,saved||TAB_DEFAULTS[t]);
}
if($('storageOverview'))$('storageOverview').onclick=()=>switchTab('storage','st-overview');
function switchTab(tab,sub=null){
 const same=tab===state.tab&&!sub;
 if(same)return;
 if(tab!==state.tab){
  if(state.tab==='live'){clearRtc();stopAudioRelay();$('liveGrid').replaceChildren();}
  if(state.tab==='playback'){stopPlayback();closeCalendar();}
  for(const jp of document.querySelectorAll('[data-jobs]'))jp._abortHistory?.();
 }
 closeRowMenus();
 state.tab=tab;
 try{sessionStorage.setItem('nvr-active-tab',tab);}catch{}
 document.querySelectorAll('.tab').forEach(x=>x.hidden=x.id!==tab);
 document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===tab));
 if(tab==='system')systemView(sub||state.subtabs.system||'systemOverview');
 else if(TAB_DEFAULTS[tab])selectSubtab(tab,sub||state.subtabs[tab]);
 if(tab==='integrations'){
  if($('adminSession').dataset.active==='1')mqttDiscovery(undefined,true);
 }
 if(tab==='live')renderLive();
 if(tab==='playback')loadTimeline();
 if(tab==='cameras'||tab==='storage'||tab==='integrations'||tab==='system')refreshStatus();
 if(tab==='system')refreshServiceJob();
}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{switchTab(b.dataset.tab);if(matchMedia('(max-width:720px)').matches)uiNav(true);});
for(const shortcut of document.querySelectorAll('[data-resource-tab]')){
 shortcut.onclick=()=>{
  const tab=shortcut.dataset.resourceTab;
  switchTab(tab,TAB_DEFAULTS[tab]);
  $(tab).querySelector('.page-title').focus({preventScroll:true});
  window.scrollTo(0,0);
 };
}
function streamState(s){return pill(s.state,s.state==='ONLINE'?'ok':s.state==='OFFLINE'?'bad':s.state==='UNKNOWN'?'warn':'');}
function recState(s){return s.record===null||s.record===undefined?pill('UNKNOWN','warn'):!s.record?pill('OFF'):s.online&&s.recent&&state.status?.storageOK?pill('REC','ok'):pill('WAIT','warn');}
let refreshing=false,quotaInitialized=false,statusFailures=0,statusNotice=null;
function renderUpdateNotice(u){
 const wrap=$('sbUpdateWrap'),hdr=$('headerUpdate'),dismissBtn=$('sbUpdateDismiss');
 const urlOK=/^https:\/\/github\.com\/binhtph\/mini-nvr\/releases\/tag\/v[0-9]+(?:\.[0-9]+){1,3}$/.test(u?.releaseUrl||'');
 const avail=Boolean(u&&u.status==='update-available'&&u.updateAvailable===true&&u.latest&&urlOK&&cmpVersion(u.latest,u.current)>0);
 const noteText=!avail?'':u.platform==='docker'
  ?'Docker Compose: cập nhật tag image mới rồi recreate container.'
  :u.platform==='homeassistant'
  ?(u.catalogReady===true?'Home Assistant OS: có thể cập nhật trong App Store.':'Home Assistant OS: đã có trên GitHub, catalog chưa cập nhật.')
  :'Standalone: nâng cấp bằng upgrade-version.sh hoặc gói ZIP trong cửa sổ bảo trì.';
 if(!avail){
  uiPruneObsoleteUpdateAlerts(u?.current||$('releaseVersion')?.textContent?.trim()||'',null);
  if(wrap)wrap.hidden=true;
  if(hdr){hdr.hidden=true;hdr.removeAttribute('href');hdr.textContent='';hdr.removeAttribute('title');hdr.removeAttribute('aria-label');}
  return;
 }
 const alertKey='update:'+u.latest;
 uiPruneObsoleteUpdateAlerts(u.current,alertKey);
 const pillDismissed=uiPref('dismissed-update')===u.latest;
 if(pillDismissed){
  uiPruneObsoleteUpdateAlerts(u.current,null);
  if(wrap)wrap.hidden=true;
  if(hdr){hdr.hidden=true;hdr.removeAttribute('href');hdr.textContent='';hdr.removeAttribute('title');hdr.removeAttribute('aria-label');}
  return;
 }
 if(!hdr)return;
 hdr.href=u.releaseUrl;
 hdr.textContent=`↑ v${u.latest}`;
 const fullTip=`${uiTranslate(`Bản mới Mini NVR ${u.latest} (đang chạy ${u.current})`)} · ${uiTranslate(noteText)}`;
 hdr.title=fullTip;
 hdr.setAttribute('aria-label',fullTip);
 hdr.hidden=false;
 if(wrap)wrap.hidden=false;
 if(dismissBtn)dismissBtn.onclick=e=>{
  e.preventDefault();e.stopPropagation();
  uiPref('dismissed-update',u.latest);
  uiDismissedAlerts.add(alertKey);
  uiSaveDismissed();
  uiPruneObsoleteUpdateAlerts(u.current,null);
  renderUpdateNotice(state.status?.update);
 };
 uiAddAlert({key:alertKey,title:`Bản mới Mini NVR ${u.latest} (đang chạy ${u.current})`,detail:noteText,tone:'ok',url:u.releaseUrl});
}
function renderCameraStatus(total='—',online='—',recording='—'){
 $('cameraStatus').textContent=`Camera ${total} · Trực tuyến ${online} · Đang ghi ${recording}`;
 const count=online==='—'?'—':`${online}/${total}`;
 $('summaryOnline').textContent=count;
}
const statusRefreshPeriod=10000;
let statusRefreshTimer,nextStatusRefresh=performance.now()+statusRefreshPeriod;
function renderStatusCountdown(){
 const button=$('sbStatusRefresh');
 button.disabled=refreshing;
 if(!button.getClientRects().length)return;
 const remaining=Math.max(0,nextStatusRefresh-performance.now());
 button.querySelector('.sb-refresh-ring').style.setProperty('--status-fill',(refreshing?0:100*remaining/statusRefreshPeriod)+'%');
}
function clearStatusAlerts(){
 const keys=['backend-offline','backend-render-error','err:HTTP 200'];
 for(const key of keys)uiClearAlertKey(key);
 const remaining=uiAlerts.filter(a=>!keys.includes(a.key));
 if(remaining.length!==uiAlerts.length){uiAlerts=remaining;uiSaveAlerts();uiRenderAlerts();}
 if(statusNotice!==null&&$('notice').textContent===uiTranslate(statusNotice))notice('');
 statusNotice=null;
}
async function refreshStatus(){
 if(refreshing)return;
 clearTimeout(statusRefreshTimer);
 refreshing=true;
 renderStatusCountdown();
 let validResponse=false;
 try{const s=await api('status');
 if(!s||!Array.isArray(s.cameras)||!s.settings||!s.ram||typeof s.api!=='boolean'||typeof s.storageOK!=='boolean')throw Error('Phản hồi JSON không hợp lệ (HTTP 200).');
 validResponse=true;const oldDisplay=state.status?.settings?.defaultAspectRatio;state.status=s;if($('adminSession').dataset.active!=='1')syncMqttControls();renderUpdateNotice(s.update);syncCameraList(s);archiveSummary(s.archiveStorage||[]);if(!displayDirty && oldDisplay!==s.settings.defaultAspectRatio)$('globalAspect').value=s.settings.defaultAspectRatio||'auto';$('displayCurrent').textContent='Đã lưu: '+aspectLabel(s.settings.defaultAspectRatio);for(const f of $('liveGrid').querySelectorAll('iframe')){const ratio=effectiveAspect(f.dataset.camera,f.dataset.quality);if(f.dataset.appliedAspect!==ratio){applyLiveAspect(f,ratio);f.dataset.appliedAspect=ratio;}}applyPlaybackAspect();$('host').textContent=s.host||'—';document.title='Mini NVR'+(s.host?' · '+s.host:'');if($('clock'))$('clock').textContent=wall(s.time)+' '+zoneLabel;$('apiState').textContent=s.api?'MediaMTX online':'Control API unavailable';$('apiState').className='pill '+(s.api?'ok':'bad');$('liveAlert').hidden=s.api&&s.storageOK;$('liveAlert').textContent=!s.storageOK?'Storage Guard · MOUNT ERROR':!s.api?'Control API unavailable':'';const activeCams=s.cameras.filter(c=>!c.archived),count=activeCams.filter(c=>c.streams.some(x=>x.online)).length,recCount=activeCams.filter(c=>c.streams.some(x=>x.record&&x.online&&x.recent&&s.storageOK)).length;$('cpuBar').style.width=(s.cpu||0)+'%';$('ramBar').style.width=percent(s.ram.used,s.ram.total)+'%';$('storeBar').style.width=percent(s.totalBytes,s.settings.totalGiB*GIB)+'%';if($('liveMeta'))$('liveMeta').textContent=s.api?`${count}/${activeCams.length} camera online · ${recCount} REC`:'Control API unavailable';renderCameraStatus(activeCams.length,s.api?count:undefined,s.api?recCount:undefined);renderStorageMeta(s);if($('integrationsMeta'))$('integrationsMeta').textContent=`MQTT Discovery · ${(s.archiveStorage||[]).length} kho sao lưu`;if($('systemMeta')){const up=Math.floor((s.uptime||0)/60);$('systemMeta').textContent=`Uptime ${Math.floor(up/1440)}d ${Math.floor(up%1440/60)}h ${up%60}m · ${s.api?'MediaMTX online':'API offline'}`;}if(!s.storageOK)uiAddAlert({key:'storage-mount',title:'Storage Guard · MOUNT ERROR',detail:s.storagePath||'',tone:'bad'});else uiClearAlertKey('storage-mount');if(!s.api)uiAddAlert({key:'api-offline',title:'Control API unavailable',tone:'bad'});else uiClearAlertKey('api-offline');if(s.cpu!=null&&s.cpu>=85)uiAddAlert({key:'cpu-high',title:`CPU ${Math.round(s.cpu)}%`,tone:'warn'});else uiClearAlertKey('cpu-high');const tVal=temperatureValue(s);if(tVal&&tVal.celsius>=80)uiAddAlert({key:'temp-high',title:`CPU ${tVal.celsius.toFixed(1)} °C`,tone:'warn'});else uiClearAlertKey('temp-high');uiClearAlertKey('backend-offline');metricTone('cpu',s.cpu);renderTemperature(s);metricTone('ram',s.ram.total?percent(s.ram.used,s.ram.total):null);metricTone('storage',s.storageOK?percent(s.totalBytes,s.settings.totalGiB*GIB):100);metricTone('camera',s.api?(count===activeCams.length?0:85):null);updateLiveNav(s);document.querySelectorAll('.tile-camera-label').forEach(e=>{const f=e.closest('.tile')?.querySelector('iframe');if(f)e.querySelector('.camera-dot')?.replaceWith(cameraDot(cameraInfo(f.dataset.camera),f.dataset.quality));});
document.querySelectorAll('.tile-status').forEach(renderTileStatus);updateSidebarStats(s);renderStorage(s);renderSystem(s);renderEventStatus(s);renderForecast(s);renderConfig(s);
 statusFailures=0;clearStatusAlerts();
 }catch(e){
 statusFailures=validResponse?0:statusFailures+1;
 if(validResponse){
  uiAddAlert({key:'backend-render-error',title:'Không hiển thị được trạng thái Backend',tone:'bad'});
 }else if(statusFailures>=3){
 $('liveAlert').hidden=false;$('liveAlert').textContent='Backend offline';$('apiState').textContent='Backend offline';$('apiState').className='pill bad';state.status=null;if($('adminSession').dataset.active!=='1')syncMqttControls();renderCameraStatus();uiAddAlert({key:'backend-offline',title:'Backend offline',detail:e.message||'',tone:'bad'});renderTemperature(null);updateSidebarStats(null);const tempDetail=$('hostDetails').querySelector('.temperature-detail');if(tempDetail)tempDetail.replaceWith(temperatureMetric(null));document.querySelectorAll('[data-metric],[data-m-metric]').forEach(e=>e.dataset.tone='unknown');$('summaryCpu').textContent='—';$('summaryRam').textContent='—';$('summaryStorage').textContent='—';for(const id of ['cpuBar','ramBar','tempBar','storeBar'])if($(id))$(id).style.width='0%';document.querySelectorAll('.camera-dot').forEach(e=>{e.className='camera-dot unknown';e.title='Backend offline · chưa xác định';e.setAttribute('aria-label',e.title);});$('liveSummary').textContent='Backend offline · trạng thái chưa xác định';document.querySelectorAll('.tile-status').forEach(renderTileStatus);
 }
 statusNotice=validResponse?'Không hiển thị được trạng thái Backend':statusFailures<3?'Đang thử đọc lại trạng thái…':e.message;
 notice(statusNotice,validResponse||statusFailures>=3,false);
 }finally{
 refreshing=false;
 const delay=statusFailures>0&&statusFailures<3?2000:statusRefreshPeriod;
 nextStatusRefresh=performance.now()+delay;
 statusRefreshTimer=setTimeout(refreshStatus,delay);
 renderStatusCountdown();
}}
function renderStorageMeta(s){
 const meta=$('storageMeta');
 meta.textContent=s.storageOK?`${(s.totalBytes/GIB).toFixed(1)} / ${s.settings.totalGiB} GiB`:'Storage Guard · MOUNT ERROR';
 if(s.storageOK&&Number.isFinite(s.forecast?.estimatedRetentionSeconds)){
  meta.append(' · ước tính ',durationText(s.forecast.estimatedRetentionSeconds));
 }
}
function renderStorage(s){if($('currentStore'))$('currentStore').textContent=s.storagePath+' · '+bytes(s.storageDisk?.free)+' · Storage Guard '+(s.storageOK?'OK':'UNSAFE');$('storageUsed').textContent=bytes(s.totalBytes);$('diskFree').textContent=bytes(s.storageDisk?.free);$('rootFree').textContent=bytes(s.rootDisk.free);$('protectedFiles').textContent=`${s.protectedCount}/${s.fileCount}`;$('hardCap').textContent=`Tối đa ${s.hardGiB} GiB (hard cap) · còn trống ${bytes(s.storageDisk?.free)}`;$('storageBars').replaceChildren();const max=Math.max(1,...s.cameras.map(c=>c.bytes));for(const c of s.cameras){const d=document.createElement('div');d.className='storagebar';const a=document.createElement('span');a.textContent=c.label;const bar=document.createElement('div');for(let i=0;i<2;i++){const e=document.createElement('i');e.className=i?'hd':'sd';e.style.width=percent(c.streams?.[i]?.bytes||0,max)+'%';bar.append(e);}const v=document.createElement('span');v.textContent=bytes(c.bytes);d.append(a,bar,v);$('storageBars').append(d);}
if(!quotaInitialized){$('totalQuota').value=quotaDrafts.get('totalQuota')??s.settings.totalGiB;$('totalQuota').max=s.hardGiB;for(const c of s.cameras){const tr=document.createElement('tr');cell(tr,c.label);cell(tr,'—').id='sdbytes-'+c.name;cell(tr,'—').id='hdbytes-'+c.name;cell(tr,'—').id='totalbytes-'+c.name;const input=document.createElement('input');input.type='number';input.min='0';input.max=s.hardGiB;input.step='0.01';input.id='quota-'+c.name;input.value=quotaDrafts.get(input.id)??c.quotaGiB;cell(tr,input);$('quotaRows').append(tr);}quotaInitialized=true;}for(const c of s.cameras){$('sdbytes-'+c.name).textContent=bytes(c.streams?.[0]?.bytes||0);$('hdbytes-'+c.name).textContent=bytes(c.streams?.[1]?.bytes||0);$('totalbytes-'+c.name).textContent=bytes(c.bytes);}}
function localStorageMetric(s){
 const card=hostMetric('Kho cục bộ',s.storageOK?`${bytes(s.totalBytes)} / ${s.settings.totalGiB} GiB`:'MOUNT ERROR');
 card.id='systemLocalStorage';
 const detail=card.querySelector('small');
 detail.append(' · ',s.storagePath||'—',' · ',archiveText('span','Còn trống'),' '+bytes(s.storageOK?s.storageDisk?.free:null));
 const guard=archiveText('span',s.storageOK?'OK':'MOUNT ERROR');
 guard.className='storage-guard-state '+(s.storageOK?'ok':'bad');
 detail.append(' · Storage Guard ',guard);
 return card;
}
function renderSystem(s){const up=Math.floor(s.uptime/60);$('hostDetails').replaceChildren(hostMetric('RAM',bytes(s.ram.used),`${bytes(s.ram.available)} available / ${bytes(s.ram.total)}`),hostMetric('CPU',s.cpu===null?'—':s.cpu+'%',`${s.cores} logical cores`),temperatureMetric(s),hostMetric('Hostname',s.host),hostMetric('Swap',bytes(s.swap.used),`Total ${bytes(s.swap.total)}`),hostMetric('Load 1/5/15',s.load.map(x=>x.toFixed(2)).join(' / ')),hostMetric('Uptime',`${Math.floor(up/1440)}d ${Math.floor(up%1440/60)}h ${up%60}m`),hostMetric('Root disk free',bytes(s.rootDisk.free),`Total ${bytes(s.rootDisk.total)}`),localStorageMetric(s));}
let editingSource=null;
const providerLabels={isapi:'ISAPI',software:'SWM',onvif:'ONVIF',homeassistant:'HA',mqtt:'MQTT',webhook:'HOOK',manual:'MANUAL'};
const providerHelp={isapi:'HTTPS origin DVR; cam01=1.',software:'Một camera, ví dụ cam10=SD. Chỉ chạy khi chọn Event Mode; tối đa 2 worker chạy đồng thời trên host.',onvif:'HTTP(S) device_service hoặc event service. cam09=* chỉ cho một camera; nhiều camera dùng source token. CA/pin; NAT override chỉ khi cần.',homeassistant:'http(s)://HA:8123 hoặc ws(s)://HA:8123; token dài hạn. cam10=binary_sensor.motion. Save không mapping rồi Edit khi connected để chọn entity. Không cần YAML.',mqtt:'mqtt(s)://broker:1883; cam10=topic/exact. Publish lại trạng thái mỗi 20s; bỏ qua retained.',webhook:'cam10=event. Token ngẫu nhiên ≥32 ký tự. Sender heartbeat + state timestamp + id; chỉ LAN/VPN.',manual:'cam10=manual. Event mode cho phép Admin trigger, không tự phát hiện.'};
function providerForm(){const p=$('eventProvider').value;$('providerHelp').textContent=providerHelp[p];for(const [id,show] of Object.entries({extraFps:p==='software',extraThreshold:p==='software',extraDelta:p==='software',extraROI:p==='software',extraNat:p==='onvif',extraTopic:p==='onvif',extraItem:p==='onvif',extraSourceItem:p==='onvif',extraOn:['mqtt','homeassistant'].includes(p),extraOff:['mqtt','homeassistant'].includes(p),extraEntity:p==='homeassistant',extraEntityCam:p==='homeassistant',eventEntityMap:p==='homeassistant'}))$(id).hidden=!show;$('providerOptions').hidden=!['software','onvif','mqtt','homeassistant'].includes(p);for(const [id,show] of Object.entries({eventUrl:['isapi','onvif','mqtt','homeassistant'].includes(p),eventUser:['isapi','onvif','mqtt'].includes(p),eventPass:!['software','manual'].includes(p),eventTLS:['isapi','onvif'].includes(p),eventPin:['isapi','onvif'].includes(p)}))$(id).closest('label').hidden=!show;$('eventTokenGenerate').hidden=p!=='webhook';$('eventTokenCopy').hidden=p!=='webhook';$('eventHookPath').textContent=p==='webhook'&&editingSource?'/nvr/events/webhook/'+editingSource:'';}
$('eventProvider').onchange=()=>{const mqtt=$('eventProvider').value==='mqtt';$('eventOn').value=mqtt?'ON':'on';$('eventOff').value=mqtt?'OFF':'off';providerForm();};
$('eventEntityMap').onclick=()=>{const c=$('eventEntityCam').value,e=$('eventEntity').value;if(!c||!e){notice('Save nguồn HA, đợi Connected rồi Edit để tải entity list.',true);return;}const entries=$('eventMapping').value.split(',').map(x=>x.trim()).filter(x=>x&&!x.startsWith(c+'='));entries.push(c+'='+e);$('eventMapping').value=entries.join(', ');};
$('eventTokenGenerate').onclick=()=>{$('eventPass').value=Array.from(crypto.getRandomValues(new Uint8Array(32)),x=>x.toString(16).padStart(2,'0')).join('');notice('Token tạo mới; copy và lưu trước khi Save.');};
$('eventTokenCopy').onclick=async()=>{try{await navigator.clipboard.writeText($('eventPass').value);notice('Đã copy token đang nhập.');}catch(e){$('eventPass').type='text';$('eventPass').select();notice('Clipboard không khả dụng; copy thủ công rồi Save.');}};
async function manualAction(action){const admin=await adminPassword();if(!admin)return;try{await api('events/manual',{camera:$('manualCamera').value,action,seconds:Number($('manualSeconds').value),adminPassword:admin});notice('Đã gửi manual '+action);refreshStatus();}catch(e){notice(e.message,true);}}
$('manualStart').onclick=()=>manualAction('start');$('manualStop').onclick=()=>manualAction('stop');
function eventForm(d={}){editingSource=d.id||null;$('eventProvider').value=d.provider||'isapi';$('eventProvider').disabled=!!editingSource;$('eventFps').value=d.fps||2;$('eventThreshold').value=d.threshold||.03;$('eventDelta').value=d.pixelDelta||20;$('eventROI').value=(d.roi||[0,0,100,100]).join(',');$('eventNat').checked=!!d.nat;$('eventTopic').value=d.topic||'CellMotionDetector/Motion';$('eventItem').value=d.item||'IsMotion';$('eventSourceItem').value=d.sourceItem||'VideoSourceConfigurationToken';$('eventOn').value=d.on||'on';$('eventOff').value=d.off||'off';$('eventEntity').replaceChildren();addOptions($('eventEntity'),(d.entities||[]).map(e=>[e,e]));$('eventEntityCam').replaceChildren();addOptions($('eventEntityCam'),(state.status?.cameras||[]).filter(c=>!c.archived).map(c=>[c.name,c.label]));$('eventPass').type='password';$('eventEditInfo').textContent=editingSource?'Editing: '+(d.name||editingSource):'Nguồn mới';$('eventName').value=d.name||'';$('eventUrl').value=d.url||'';$('eventUser').value=d.username||'';$('eventPass').value='';$('eventPass').placeholder=d.passwordSet?'Để trống giữ mật khẩu':'Mật khẩu DVR';$('eventTLS').value=d.tls||'verify';$('eventPin').value=d.pin||'';$('eventPost').value=d.post||30;$('eventHeartbeat').value=d.heartbeat||35;$('eventRetry').value=d.retry||3;$('eventMapping').value=Object.entries(d.mapping||{}).map(([c,ch])=>c+'='+ch).join(', ');providerForm();}
async function editSource(id){const admin=await adminPassword();if(!admin)return;try{eventForm(await api('events/details',{id,adminPassword:admin}));$('eventDialog')?.showModal();}catch(e){notice(e.message,true);}}
let eventSourcesSignature=null;
function renderEventSources(sources){
 const signature=JSON.stringify(sources.map(src=>[
  src.id,src.name,src.provider,src.enabled,src.connected,src.message,src.lastMessage,
  src.score,src.workerCPU,src.workerRSS,src.mapping
 ]));
 if(signature===eventSourcesSignature)return;
 eventSourcesSignature=signature;
 const reopen=openRowMenuId?.startsWith('event:')?openRowMenuId:null;
 if(reopen)closeRowMenus();
 const list=$('eventSources');
 list.replaceChildren();
 for(const src of sources){
  const row=document.createElement('div');
  row.className='event-source-row list-row';
  const edit=()=>editSource(src.id);
  const main=src.enabled?button('',edit,'source-edit:'+src.id):document.createElement('div');
  main.className='event-source-main';
  const info=document.createElement('span');
  const name=archiveText('strong',src.name+' · '+(providerLabels[src.provider]||'ISAPI'));
  const status=String(src.message||'').trim();
  const connecting=/^(connecting|reconnecting)$/i.test(status);
  const details=archiveText('small',src.enabled?[
   /^(connected|offline|disabled|connecting|reconnecting)$/i.test(status)?'':status,
   src.lastMessage?'Last: '+wall(src.lastMessage):'',
   src.score!=null?'Score '+src.score:'',
   src.workerCPU!=null?'CPU '+src.workerCPU+'%':'',
   src.workerRSS!=null?'RSS '+(src.workerRSS/1048576).toFixed(1)+' MiB':''
  ].filter(Boolean).join(' · '):'');
  details.hidden=!details.textContent;
  info.append(name,details);
  if(src.enabled){
   const map=archiveText('small',Object.entries(src.mapping||{}).map(([c,ch])=>c+'='+ch).join(', ')||'Không có mapping hợp lệ');
   info.append(map);
  }
  const badge=pill(!src.enabled?'Đã tắt':src.connected?'Đã kết nối':connecting?'Đang kết nối':'Mất kết nối',
   !src.enabled?'':src.connected?'ok':connecting?'warn':'bad');
  badge.classList.add('dest-connection');
  main.append(info,badge);
  row.append(main);
  list.append(row);
  const menu=rowMenu(row,'event',src.id);
  if(src.enabled){
   menu.panel.append(
    menu.item('Sửa',edit,'source-edit:'+src.id),
    menu.item('Tắt nguồn',()=>eventAction('disable',src.id),'source-disable:'+src.id),
    menu.item('Kiểm tra',()=>eventAction('test',src.id),'source-test:'+src.id)
   );
  }else{
   menu.panel.append(menu.item('Khôi phục',()=>eventAction('enable',src.id),'source-enable:'+src.id));
  }
  menu.panel.append(menu.item('Xóa',()=>eventAction('delete',src.id),'source-delete:'+src.id,true));
  menu.restore(reopen);
 }
}
function renderEventStatus(s){const e=s.events||{},sources=e.sources||[];
 renderEventSources(sources);
 const mc=$('manualCamera'),old=mc.value;const choices=s.cameras.filter(c=>!c.archived&&isEvent(c)).map(c=>[c.name,c.label]);if(JSON.stringify([...mc.options].map(o=>[o.value,o.textContent]))!==JSON.stringify(choices)){mc.replaceChildren();addOptions(mc,choices);if([...mc.options].some(o=>o.value===old))mc.value=old;}$('eventStatus').textContent=`${sources.filter(x=>x.connected).length}/${sources.length} nguồn đã kết nối · ${Object.keys(e.mapping||{}).length} camera đã gán`;$('eventActive').textContent='Active: '+(Object.entries(e.active||{}).map(([c,t])=>c+' '+Math.ceil(t)+'s').join(', ')||'—');const table=$('eventHealthRows');table.replaceChildren();for(const [id,cam] of Object.entries(e.cameras||{})){const c=cameraInfo(id),h=cam.health||{},tr=document.createElement('tr');cell(tr,c?.label||id);cell(tr,cam.sourceName+' / '+cam.channel);cell(tr,h.motion===true?'ON':h.motion===false?'OFF':'?');cell(tr,h.center===true?'ON':h.center===false?'OFF':'?');cell(tr,h.schedule||'UNKNOWN');cell(tr,h.checkedAt?wall(h.checkedAt):'—');cell(tr,cam.lastMotion?wall(cam.lastMotion):'—');cell(tr,eventText(c,cam));cell(tr,h.reason||'Chờ kiểm tra');table.append(tr);}}
$('eventNew').onclick=()=>{eventForm();$('eventDialog')?.showModal();};
$('eventSave').onclick=async()=>{const mapping={},provider=$('eventProvider').value;for(const item of $('eventMapping').value.split(',').filter(x=>x.trim())){const m=item.trim().match(/^(cam[0-9]{2})\s*=\s*(.+)$/);if(!m||m[1] in mapping||(provider==='isapi'&&!/^\d+$/.test(m[2]))){notice('Mapping ví dụ: cam01=1 hoặc cam10=binary_sensor.motion',true);return;}mapping[m[1]]=provider==='isapi'?Number(m[2]):m[2].trim();}const tls=$('eventTLS').value;if(tls==='insecure'&&['isapi','onvif'].includes(provider)&&!uiConfirm('Không xác thực TLS; chỉ dùng test. Tiếp tục?'))return;const admin=await adminPassword();if(!admin)return;try{const r=await api('events/config',{id:editingSource,provider,enabled:true,name:$('eventName').value.trim(),url:$('eventUrl').value.trim(),username:$('eventUser').value,password:$('eventPass').value,tls,pin:$('eventPin').value.trim(),post:Number($('eventPost').value),heartbeat:Number($('eventHeartbeat').value),retry:Number($('eventRetry').value),mapping,fps:Number($('eventFps').value),threshold:Number($('eventThreshold').value),pixelDelta:Number($('eventDelta').value),roi:$('eventROI').value.split(',').map(Number),nat:$('eventNat').checked,topic:$('eventTopic').value,item:$('eventItem').value,sourceItem:$('eventSourceItem').value,on:$('eventOn').value,off:$('eventOff').value,confirm:'SAVE EVENT',adminPassword:admin});eventForm(await api('events/details',{id:r.id,adminPassword:admin}));notice('Đã lưu Event Source. Chọn Event Mode và kiểm tra trạng thái.');await refreshStatus();}catch(e){notice(e.message,true);}finally{$('eventPass').value='';$('eventPass').type='password';}};
async function eventAction(action,id){
 if(action==='delete'&&!uiConfirm('Xóa nguồn, credentials và lịch sử event của nguồn này? Video giữ nguyên; Event Mode fallback SD.'))return;
 if(action==='disable'&&!uiConfirm('Tắt nguồn? Giữ cấu hình, Event Mode fallback SD.'))return;
 const admin=await adminPassword();
 if(!admin)return;
 try{
  await api('events/config',{id,action,confirm:'SAVE EVENT',adminPassword:admin});
  notice(action==='test'?'Đang reconnect; xem trạng thái nguồn trong danh sách.':'Đã cập nhật nguồn.');
  await refreshStatus();
 }catch(e){notice(e.message,true);}
}
$('eventCheck').onclick=async()=>{const admin=await adminPassword();if(!admin)return;try{await api('events/config',{action:'check',confirm:'SAVE EVENT',adminPassword:admin});notice('Đã yêu cầu kiểm tra các nguồn ISAPI. Kết quả cập nhật theo từng camera; nguồn mất kết nối sẽ kiểm tra khi kết nối lại.');await refreshStatus();}catch(e){notice(e.message,true);}};
eventForm();
$('saveQuota').onclick=async()=>{if(!uiConfirm('Áp dụng quota? Nếu vượt ngưỡng, video cũ sẽ bị xóa tự động.'))return;const password=await adminPassword();if(!password)return;try{await api('quotas',{adminPassword:password,totalGiB:Number($('totalQuota').value),cameraGiB:Object.fromEntries(CAMS.map(c=>[c,Number($('quota-'+c).value)])),confirm:'APPLY'});quotaDrafts.clear();notice('Đã lưu quota. Cleanup sẽ thực thi theo chu kỳ.');refreshStatus();}catch(e){notice(e.message,true);}};
$('refreshStorage').onclick=refreshStatus;
$('refreshSystem').onclick=refreshStatus;
function invalidateDelete(){state.deletePlan=null;$('deletePreview').hidden=true;$('deleteConfirm').value='';$('commitDelete').disabled=true;}
$('deleteMethod').onchange=()=>{$('deleteOldest').hidden=$('deleteMethod').value!=='oldest';$('deleteRange').hidden=$('deleteMethod').value!=='range';invalidateDelete();};
for(const id of ['deleteCamera','deleteQuality','deleteGiB','deleteStart','deleteEnd'])$(id).onchange=invalidateDelete;
$('previewDelete').onclick=async()=>{invalidateDelete();try{let data={camera:$('deleteCamera').value,quality:$('deleteQuality').value,method:$('deleteMethod').value,gib:Number($('deleteGiB').value)};if(data.method==='range'){data.start=iso(dateTimeEpoch($('deleteStart').value));data.end=iso(dateTimeEpoch($('deleteEnd').value));}const p=await api('delete/preview',data);state.deletePlan=p;$('deletePreview').hidden=false;$('deleteInfo').textContent=`${p.count} file · ${bytes(p.bytes)} · ${p.count?wall(p.first)+' → '+wall(p.last):'Không có file đủ điều kiện'} · xác nhận trong ${p.expiresIn}s`;}catch(e){notice(e.message,true);}};
$('deleteConfirm').oninput=()=>{$('commitDelete').disabled=!state.deletePlan?.count||$('deleteConfirm').value!=='DELETE';};$('commitDelete').onclick=async()=>{const p=state.deletePlan;if(!p||!uiConfirm('Xóa vĩnh viễn các file trong bản xem trước?'))return;const password=await adminPassword();if(!password)return;$('commitDelete').disabled=true;try{const r=await api('delete/commit',{token:p.token,confirm:$('deleteConfirm').value,adminPassword:password});$('deleteDialog')?.close();notice(`Đã xóa ${r.count} file, ${bytes(r.bytes)}. File đã thay đổi được bỏ qua.`);invalidateDelete();refreshStatus();}catch(e){notice(e.message,true);invalidateDelete();}};
const pbPath=()=> $('pbCam').value+($('pbQuality').value==='hd'?'hd':'');
const autoMode=()=>$('pbQuality').value==='auto';
const pbPaths=()=>autoMode()?[$('pbCam').value,...(cameraInfo($('pbCam').value)?.hasHD?[$('pbCam').value+'hd']:[])]:[pbPath()];
const rowQuality=p=>p.endsWith('hd')?'hd':'sd';
const pbPref=(key,value)=>{try{if(value!==undefined)localStorage.setItem('mini-nvr-pb-'+key,value);else return localStorage.getItem('mini-nvr-pb-'+key);}catch{}};
const savedQuality=pbPref('quality');if(['auto','sd','hd'].includes(savedQuality))$('pbQuality').value=savedQuality;
$('skipGaps').checked=pbPref('skip')!=='false';$('skipGaps').onchange=()=>{stopPlayback();pbPref('skip',String($('skipGaps').checked));renderTimeline();};
function chosenFile(){return selectedRow()||((!autoMode()||$('skipGaps').checked)?nextRow():null);}
function sortRows(rows){return rows.sort((a,b)=>a.start-b.start||Number(b.quality==='hd')-Number(a.quality==='hd'));}
function filteredEvents(){const v=$('pbProvider').value;return state.eventRows.filter(e=>v==='all'||(e.provider||'isapi')===v);}
function moveEvent(dir){const e=dir<0?[...filteredEvents()].reverse().find(e=>e.start<state.selected-.5):filteredEvents().find(e=>e.start>state.selected+.5);if(e){stopPlayback();setSelected(Math.max(state.windowStart,e.start));}}
$('prevEvent').onclick=()=>moveEvent(-1);$('nextEvent').onclick=()=>moveEvent(1);$('pbProvider').onchange=renderTimeline;

function setSelected(t,center=false){if(state.playlist||state.smart||state.abort)stopPlayback();state.selected=Math.round(t);const p=vnParts(state.selected);$('pbDate').value=p.date;$('pbTime').value=p.time;if($('pbPageMeta'))$('pbPageMeta').textContent=`${$('pbCam').value||'—'} · ${p.date}`;if(center||state.selected<state.windowStart||state.selected>=state.windowEnd)calcWindow();else renderTimeline();}
function calcWindow(){const size=Number($('zoom').value)*3600;const day=localEpoch(vnParts(state.selected).date,'00:00:00');state.windowStart=size===86400?day:day+Math.floor((state.selected-day)/size)*size;state.windowEnd=state.windowStart+size;return loadTimeline();}

const archiveProviders={nas:'NAS · NFS/SMB',smb:'SMB 3',s3:'S3-compatible',drive:'Google Drive'};
const archiveForms={
 nas:[['mount','Mount path'],['source','Mount source']],
 smb:[['host','Host'],['port','Port','number',445],['share','Share'],['directory','Subdirectory'],['username','Username'],['password','Password','password'],['domain','Domain']],
 s3:[['endpoint','HTTPS endpoint'],['region','Region'],['bucket','Bucket'],['prefix','Prefix'],['accessKey','Access key','password'],['secretKey','Secret access key','password'],['sessionToken','Session token','password'],['caFile','CA bundle path'],['addressingStyle','Addressing style',[['path','Path'],['virtual','Virtual host'],['auto','Auto']]]],
 drive:[['clientId','OAuth client ID'],['clientSecret','OAuth client secret','password'],['redirectUri','OAuth redirect URI'],['folderId','Drive folder ID']]
};
const archiveModes={nas:[['permanent','Xóa vĩnh viễn']],smb:[['permanent','Xóa vĩnh viễn']],drive:[['trash','Chỉ bỏ vào Thùng rác'],['permanent','Xóa vĩnh viễn']],s3:[['marker','Ẩn object hiện tại'],['permanent','Xóa đúng phiên bản đã lưu']]};
const archiveStatusText={connected:'Đã kết nối',disconnected:'Mất kết nối',checking:'Đang kiểm tra kết nối',error:'Lỗi', 'needs-authorization':'Đang chờ cấp quyền','read-only':'Chỉ đọc'};
function archiveField(parent,name,label,type='text',value=''){
 const wrap=document.createElement('label');wrap.textContent=label;
 const input=document.createElement(Array.isArray(type)?'select':'input');input.name=name;
 if(Array.isArray(type))addOptions(input,type);else input.type=type;
 if(type==='checkbox')input.checked=Boolean(value);else if(value!=='')input.value=value;
 if(type==='password')input.autocomplete='new-password';
 wrap.append(input);parent.append(wrap);return input;
}
function archiveText(tag,text){const entry=document.createElement(tag);entry.textContent=text;return entry;}
const uiGlyphs={
 audioFile:'M4 3h10l4 4v6M14 3v5h5M4 3v17h7m4-4v4a2 2 0 1 1-2-2h2l5-1v-5z',
 nas:'M4 4h16v7H4zm0 9h16v7H4zM7 7.5h.1m-.1 9h.1M11 7.5h6m-6 9h6',
 smb:'M8 3h8v5H8zM3 16h7v5H3zm11 0h7v5h-7zM12 8v4m-6 4v-4h12v4',
 s3:'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3Zm0 0 2 13c.2 1.2 2.8 2 6 2s5.8-.8 6-2l2-13M5 13c1.5 1.3 4 2 7 2s5.5-.7 7-2',
 drive:'M8 4h7l7 12-3.5 5h-13L2 15zm0 0 7 12m-9.5 5L15 4m0 12h7',
 add:'M12 5v14M5 12h14',
 video:'M4 6h12a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1Zm13 4 4-3v10l-4-3',
 play:'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18Zm-2 5 6 4-6 4Z',
 filter:'M4 5h16l-6 7v6l-4 2v-8Z',
 display:'M3 4h18v12H3Zm9 12v4m-4 0h8',
 settings:'M4 6h16M4 12h16M4 18h16M9 4v4m6 2v4m-5 2v4',
 event:'m13 2-9 12h7l-1 8 10-12h-7Z',
 list:'M9 5h12M9 12h12M9 19h12M4 5h.1M4 12h.1M4 19h.1',
 clock:'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18Zm0 4v5l3 2',
 gauge:'M4 18a9 9 0 1 1 16 0ZM12 14l4-4',
 trash:'M4 6h16M9 6V3h6v3M6 6l1 14h10l1-14m-8 4v6m4-6v6',
 record:'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18Zm0 6a3 3 0 1 1 0 6 3 3 0 0 1 0-6Z',
 scan:'M8 4H4v4m12-4h4v4M4 16v4h4m12-4v4h-4M8 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0',
 image:'M3 4h18v16H3Zm1 12 5-5 4 4 3-3 4 4M15 8h.1',
 backup:'M7 7a5 5 0 0 1 9-.8A5 5 0 0 1 18 16h-2m-8 0H6a4.5 4.5 0 0 1 1-9Zm5 6v8m-3-3 3 3 3-3',
 home:'m3 10 9-7 9 7m-2-1v12H5V9m4 12v-7h6v7',
 bell:'M5 16h14l-2-3V9a5 5 0 0 0-10 0v4Zm5 3a2 2 0 0 0 4 0',
 lock:'M5 10h14v11H5Zm3 0V7a4 4 0 0 1 8 0v3m-4 4v3',
 disk:'M4 6h16a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1Zm0 8h16a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-3a1 1 0 0 1 1-1Zm3-5h.01M7 16.5h.01',
 download:'M12 3v12m0 0-4-4m4 4 4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2',
 reconnect:'M21 12a9 9 0 1 1-2.64-6.36M21 3v6h-6',
 logs:'M4 6h16M4 12h16M4 18h10'
};
function uiIcon(kind){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 const path=document.createElementNS(svg.namespaceURI,'path');
 svg.classList.add('ui-heading-icon');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
 svg.dataset.icon=kind;
 path.setAttribute('d',uiGlyphs[kind]);svg.append(path);
 return svg;
}
function archiveIcon(kind){
 const svg=uiIcon(kind);
 svg.classList.add('archive-icon');svg.dataset.provider=kind;
 return svg;
}
function googleRedirectHost(hostname){
 const host=hostname.replace(/\.$/,'');
 return ['localhost','127.0.0.1','[::1]'].includes(host)||
  (host.includes('.')&&!/^[\d.]+$/.test(host)&&
   !/\.(?:localhost|local|lan|internal|test|invalid|home\.arpa)$/i.test(host)&&!/(?:^|\.)googleusercontent\.com$/i.test(host));
}
function googleRedirect(value){
 if(typeof value!=='string'||value.length>2048||!/^https?:\/\//.test(value)||
    value!==value.trim()||/[\u0000-\u0020\\]|\/\.\.(?:\/|$)/.test(value))return false;
 try{
  const uri=new URL(value);
  const local=uri.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(uri.hostname);
  return (uri.protocol==='https:'||local)&&googleRedirectHost(uri.hostname)&&
   !uri.username&&!uri.password&&!uri.search&&!uri.hash&&
   (/\/nvr\/archive\/oauth$/.test(uri.pathname)||uri.protocol==='https:'&&uri.pathname===driveHaCallback);
 }catch{return false;}
}
const driveIngressError='Use the Home Assistant Drive callback page under /local/ or connect from the direct Mini NVR address.';
const driveHaCallback='/local/mini-nvr-drive-oauth.html';
const driveRelayHelp='Install mini-nvr-drive-oauth.html in Home Assistant config/www and register its HTTPS URL in Google Cloud.';
function driveIngressUrl(value){
 // Match paths even when the Ingress proxy prefixes quoted API URLs in this bundle.
 try{return /\/api\/hassio_ingress\//.test(decodeURIComponent(new URL(value).pathname));}catch{return false;}
}
function suggestedDriveRedirect(){
 const ingress=driveIngressUrl(document.baseURI);
 const uri=ingress?new URL(driveHaCallback,location.origin):new URL('nvr/archive/oauth',document.baseURI);
 return googleRedirect(uri.href)&&!driveIngressUrl(uri.href)?uri.href:'';
}
function registeredDriveRedirect(redirects,current,suggested){
 const exact=[current,suggested].find(uri=>redirects.includes(uri));
 if(exact||driveIngressUrl(document.baseURI))return exact||suggested;
 // A registered HTTPS endpoint can match the browser hostname even when the current page uses HTTP.
 const sameHost=redirects.filter(uri=>new URL(uri).hostname===location.hostname);
 if(sameHost.length===1)return sameHost[0];
 return suggested||(redirects.length===1?redirects[0]:'');
}
function driveDirectPage(callback){
 if(!googleRedirect(callback)||driveIngressUrl(callback))return '';
 const uri=new URL(callback);
 if(uri.pathname===driveHaCallback)return '';
 uri.pathname=uri.pathname.slice(0,-'nvr/archive/oauth'.length);
 return uri.href;
}
function addGoogleClientImport(parent,{clientId,clientSecret,redirectUri},suggested){
 const importBox=document.createElement('div');importBox.className='archive-oauth-box';
 const label=archiveText('label','Tải file JSON…');
 label.className='btn archive-oauth-import';
 const fileInput=document.createElement('input');fileInput.type='file';fileInput.accept='.json,application/json';
 fileInput.setAttribute('aria-label','Nhập cấu hình OAuth từ JSON');
 label.append(fileInput);
 importBox.append(archiveText('strong','Tệp cấu hình OAuth (JSON)'),
  archiveText('small','Tự điền Client ID, Secret và Redirect URI từ Google Cloud.'),label);
 parent.append(importBox);
 const candidates=archiveField(parent,'','Chọn URI đã đăng ký',[]);candidates.removeAttribute('name');
 candidates.closest('label').hidden=true;
 const result=archiveText('p','');result.className='archive-oauth-result';result.setAttribute('role','status');parent.append(result);
 const loaded='Đã đọc cấu hình OAuth. Kiểm tra URI rồi bấm Lưu cấu hình.';
 candidates.onchange=()=>{
  redirectUri.value=candidates.value;
  result.textContent=candidates.value?loaded:'Chọn callback sẽ dùng cho Mini NVR.';
 };
 redirectUri.addEventListener('input',()=>{candidates.value=redirectUri.value;});
 let selection=0;
 fileInput.onchange=async()=>{
  const file=fileInput.files[0];
  fileInput.value='';
  if(!file)return;
  const attempt=++selection;
  delete fileInput.dataset.reading;
  if(file.size>65536){result.textContent='File JSON lớn hơn 64 KiB.';return;}
  fileInput.dataset.reading='1';
  result.textContent='Đang đọc cấu hình OAuth…';
  let client;
  try{client=JSON.parse((await file.text()).replace(/^\uFEFF/,'')).web;}catch{}
  if(attempt!==selection||!fileInput.isConnected)return;
  delete fileInput.dataset.reading;
  const valid=value=>typeof value==='string'&&value.trim()&&value.length<=2048&&!/[\u0000-\u001f]/.test(value);
  if(!valid(client?.client_id)||!valid(client?.client_secret)){
   result.textContent='Chọn file JSON của OAuth client kiểu Web application có client ID và secret.';
   return;
  }
  const registered=Array.isArray(client.redirect_uris)?client.redirect_uris:[];
  const hasIngress=registered.some(driveIngressUrl);
  const redirects=[...new Set(registered.filter(uri=>googleRedirect(uri)&&!driveIngressUrl(uri)))];
  const chosen=registeredDriveRedirect(redirects,redirectUri.value,suggested);
  clientId.value=client.client_id.trim();clientSecret.value=client.client_secret;
  if(redirects.length||hasIngress)redirectUri.value=chosen;
  const missing=redirects.length>0&&chosen&&!redirects.includes(chosen);
  candidates.replaceChildren();
  candidates.closest('label').hidden=redirects.length<2&&!missing;
  if(!candidates.closest('label').hidden){
   addOptions(candidates,[['','—'],...redirects.map(uri=>[uri,uri])]);
   candidates.value=missing?'':chosen;
  }
  result.textContent=hasIngress&&!redirects.length?driveIngressError:
   missing?'URI của trang này chưa có trong danh sách JSON. Kiểm tra URI đã đăng ký trong Google Cloud.':
   !redirects.length&&!redirectUri.value?'Đã đọc ID và secret. Nhập URI chuyển hướng đã đăng ký với Google.':
   redirectUri.value?loaded:'Chọn callback sẽ dùng cho Mini NVR.';
  clientId.dispatchEvent(new Event('input',{bubbles:true}));
 };
}
for(const heading of document.querySelectorAll('[data-heading-icon]')){
 heading.prepend(uiIcon(heading.dataset.headingIcon));
}
function archiveCameraOptions(){return (state.status?.cameras||[]).map(c=>[c.name,c.label]);}
const archiveSource=document.createElement('select');archiveSource.id='pbArchiveSource';
const archiveSourceLabel=archiveText('label','Nguồn phát lại');archiveSourceLabel.append(archiveSource);
($('pbQuality').closest('label')||$('pbQuality')).after(archiveSourceLabel);
addOptions(archiveSource,[['auto','Auto'],['local','Kho cục bộ']]);archiveSourceLabel.hidden=true;
archiveSource.onchange=()=>{stopPlayback();state.rows=[];renderTimeline();loadTimeline();};
const archiveEditor=document.createElement('section');archiveEditor.className='archive-destinations';archiveEditor.id='archiveDestinations';
const archiveEditorHead=document.createElement('div');archiveEditorHead.className='panel-head';
const archiveEditorTitle=archiveText('h3','Đích sao lưu');archiveEditorTitle.className='panel-title';
archiveEditorHead.append(archiveEditorTitle);
archiveEditor.append(archiveEditorHead);
document.querySelector('[data-subpanel="st-backup"]').prepend(archiveEditor);
const archiveOverviewList=document.createElement('div');archiveOverviewList.className='archive-overview-list';archiveOverviewList.hidden=true;
const archiveItems=document.createElement('div');
const archiveListStatus=archiveText('p','');archiveListStatus.setAttribute('role','status');
const archiveSettingsDialog=document.createElement('dialog');archiveSettingsDialog.className='archive-settings-dialog';
const archiveSettingsDialogTitle=archiveText('h3','');archiveSettingsDialogTitle.id='archiveSettingsDialogTitle';
archiveSettingsDialog.setAttribute('aria-labelledby',archiveSettingsDialogTitle.id);
const archiveSettingsDialogHead=document.createElement('div');archiveSettingsDialogHead.className='panel-head';
const archiveSettingsDialogClose=button('×',()=>dismissArchiveSettings());
archiveSettingsDialogClose.className='icon-btn';archiveSettingsDialogClose.title='Đóng';
archiveSettingsDialogClose.setAttribute('aria-label','Đóng');
const archiveSettingsHeading=document.createElement('div');
archiveSettingsHeading.append(archiveText('small','Cài đặt đích sao lưu'),archiveSettingsDialogTitle);
archiveSettingsDialogHead.append(archiveSettingsHeading,archiveSettingsDialogClose);
const archiveSettingsDialogBody=document.createElement('div');archiveSettingsDialogBody.className='archive-settings-dialog-body';
const archiveFormHost=document.createElement('div');
const archiveResult=archiveText('p','');archiveResult.setAttribute('role','status');
archiveSettingsDialogBody.append(archiveFormHost,archiveResult);
archiveSettingsDialog.append(archiveSettingsDialogHead,archiveSettingsDialogBody);
archiveEditor.append(archiveSettingsDialog);
const archiveToast=$('uiNoticeWrap');
const archiveToastHome=archiveToast.parentNode;
archiveSettingsDialog.addEventListener('close',()=>{
 if(archiveToast.parentNode===archiveSettingsDialog)archiveToastHome.append(archiveToast);
});
archiveSettingsDialog.addEventListener('cancel',e=>{e.preventDefault();dismissArchiveSettings();});
const archiveAddBtn=button('+ Thêm đích',()=>{if(!archiveLoadPending&&canLeaveArchive())openArchiveRow('');});
archiveAddBtn.className='btn-sm primary';
archiveAddBtn.title='Thêm đích sao lưu';
archiveAddBtn.setAttribute('aria-label','Thêm đích sao lưu');
archiveAddBtn.hidden=true;
archiveEditorHead.append(archiveAddBtn);
archiveEditor.append(archiveListStatus,archiveOverviewList,archiveItems);
const legacyArchivePanels=new Map([...opsEditors].filter(panel=>panel.dataset.destEditor).map(panel=>[panel.dataset.destEditor,panel]));
let archiveSettings=null;
let archiveSelection=null;
const archiveRows=new Map();
const archiveStorageMap=new Map();
const archiveActiveJobs=new Map();
let archiveDelivery={};
let archiveLoadSequence=0;
let archiveLoadPending=false;
let archiveLoadTarget=null;
let archiveSummaryKey='';
function clearArchiveDrafts(){
 archiveLoadSequence++;archiveLoadPending=false;archiveLoadTarget=null;archiveSettings=null;archiveSelection=null;
 archiveSettingsDialog.close();archiveRows.clear();archiveItems.replaceChildren();archiveFormHost.replaceChildren();
 archiveListStatus.textContent='';archiveResult.textContent='';archiveAddBtn.hidden=true;
 renderArchiveOverview(state.status?.archiveStorage||[]);
}
function prepareArchiveSettings(){
 const active=$('adminSession').dataset.active==='1';
 archiveAddBtn.hidden=!active;
 if(!active){
  archiveListStatus.textContent='Đăng nhập Admin để cấu hình đích sao lưu.';
  renderArchiveOverview(state.status?.archiveStorage||[]);
 }else{
  if(!archiveSettings&&!archiveLoadPending)loadArchives();
  document.querySelector('[data-jobs="archive"]')?._autoLoadHistory?.();
 }
}
function archiveStatusTone(status){
 return status==='connected'?'ok':(status==='error'||status==='disconnected')?'bad':status==='needs-authorization'?'warn':'';
}
function archiveDestinationName(kind,label){
 const provider=kind==='nas'?'NAS':archiveProviders[kind]||kind;
 return provider+' · '+label;
}
function archiveStatusPill(status){
 const badge=pill(archiveStatusText[status]||'—',archiveStatusTone(status));
 badge.classList.add('dest-connection');
 badge.hidden=!status;
 return badge;
}
function populateArchiveMeta(metaWrap,row,activeJob,target){
 metaWrap.replaceChildren();
 const job=activeJob||row?.activeJob||null;
 const id=row?.id||target?.id||'';
 if(job&&Number.isFinite(job.progress)){
  const progress=archiveText('strong',`Đang tải lên ${job.progress}%`);
  progress.className='job-uploading';
  const line=archiveText('div','');line.className='dest-row-meta';
  line.append(progress);
  if(job.file){
   const file=archiveText('small',job.file);
   file.setAttribute('data-no-translate','');
   file.className='dest-upload-file mono';
   line.append(file);
  }
  const bar=document.createElement('div');bar.className='prog-line';bar.setAttribute('role','progressbar');
  bar.setAttribute('aria-label','Tải lên');
  bar.setAttribute('aria-valuemin','0');bar.setAttribute('aria-valuemax','100');bar.setAttribute('aria-valuenow',String(job.progress));
  const fill=document.createElement('div');fill.className='prog-fill';fill.style.width=Math.max(0,Math.min(100,job.progress))+'%';
  bar.append(fill);
  metaWrap.append(line,bar);
 }else if(id){
  const paused=target?.managed&&!target.backup_enabled;
  const base='delivery/archive/'+id+'/';
  const lastOk=archiveDelivery[base+'success'], lastErr=archiveDelivery[base+'error'];
  const line=archiveText('div','');line.className='dest-row-meta';
  if(paused)line.textContent='Uploads paused';
  else if(lastErr&&(!lastOk||lastErr.time>=lastOk.time))line.textContent=`Lỗi gần nhất ${wall(lastErr.time).slice(11,16)} · ${lastErr.error||''}`.trim();
  else if(lastOk?.time)line.textContent=`Rảnh · bản sao cuối ${wall(lastOk.time).slice(11,16)}`;
  else line.textContent='Rảnh';
  metaWrap.append(line);
 }
 if(!row)return;
 const metrics=document.createElement('div');metrics.className='dest-capacity';
 const metric=(label,value)=>{
  const line=document.createElement('div');
  line.append(archiveText('span',label),' ',archiveText('strong',value));
  metrics.append(line);
 };
 metric('Quota Mini NVR',bytes(row.managedBytes)+(row.quotaBytes?' / '+bytes(row.quotaBytes):''));
 const estimate=row.backupEstimate;
 if(estimate){
  const days=estimate.days;
  const coverage=Number.isFinite(days)?
   days>0&&days<0.1?'Dưới 0,1 ngày':`Khoảng ${days.toFixed(1)} ngày`:
   estimate.dailyBytes?'Chưa có giới hạn dung lượng':'Chưa đủ mẫu';
  metric('Ước tính sao lưu',coverage);
 }
 if(row.capacity?.free!=null){
  const kind=row.kind||target?.kind;
  const label=kind==='drive'?'Drive còn trống':kind==='nas'||kind==='smb'?'NAS còn trống':'Còn trống theo nhà cung cấp';
  metric(label,bytes(row.capacity.free));
 }else metric('Chưa có số liệu nhà cung cấp','');
 const foot=document.createElement('div');foot.className='dest-row-meta dest-queue-meta';
 if(row.pending)foot.append(archiveText('span',`Đang chờ sao lưu ${row.pending} · ${bytes(row.pendingBytes)}`));
 if(row.required)foot.append(pill('Đích sao lưu bắt buộc','warn'));
 if(row.stale)foot.append(pill('Dữ liệu cũ','warn'));
 if(row.updatedAt){const updated=archiveText('span',wall(row.updatedAt));updated.className='mono';foot.append(updated);}
 metaWrap.append(metrics,foot);
}
function syncArchiveRowMetrics(){
 for(const [id,entry] of archiveRows){
  if(!id||!entry.metaWrap)continue;
  const row=archiveStorageMap.get(id);
  if(entry.statusPill){
   const st=entry.target?.disconnected?'disconnected':row?.status;
   entry.statusPill.hidden=!st;
   if(st){
    entry.statusPill.textContent=archiveStatusText[st]||'—';
    entry.statusPill.className='pill dest-connection '+archiveStatusTone(st);
   }
  }
  populateArchiveMeta(entry.metaWrap,row,archiveActiveJobs.get(id),entry.target);
 }
 renderArchiveOverview(state.status?.archiveStorage||[]);
}
function renderArchiveOverview(rows){
 const hasAdminRows=archiveRows.size>0;
 archiveOverviewList.hidden=hasAdminRows||!rows.length;
 if(archiveOverviewList.hidden){archiveOverviewList.replaceChildren();return;}
 archiveOverviewList.replaceChildren();
 for(const row of rows){
  const card=document.createElement('div');card.id='archive-summary-'+row.id;card.className='archive-summary-card';
  const head=document.createElement('div');head.className='dest-row-head';
  const title=document.createElement('div');title.className='dest-row-title';
  title.append(archiveIcon(row.kind),archiveText('strong',archiveDestinationName(row.kind,row.label||row.id)));
  head.append(title,archiveStatusPill(row.status));
  const metaWrap=document.createElement('div');
  populateArchiveMeta(metaWrap,row,archiveActiveJobs.get(row.id));
  card.append(head,metaWrap);
  archiveOverviewList.append(card);
 }
}
function archiveSummary(rows){
 archiveSourceLabel.hidden=!rows.length;
 archiveStorageMap.clear();
 for(const row of rows){
  archiveStorageMap.set(row.id,row);
  if(row.status==='error'||row.status==='needs-authorization'){
   uiAddAlert({key:`archive:${row.id}:${row.status}`,title:`${row.label||row.id}: ${archiveStatusText[row.status]||row.status}`,tone:row.status==='error'?'bad':'warn'});
  }else{
   uiClearAlertKey(`archive:${row.id}:error`);uiClearAlertKey(`archive:${row.id}:needs-authorization`);
  }
 }
 const key=JSON.stringify(rows);
 if(key!==archiveSummaryKey){
  archiveSummaryKey=key;
  const chosen=archiveSource.value;
  archiveSource.replaceChildren();addOptions(archiveSource,[['auto','Auto'],['local','Kho cục bộ'],...rows.map(row=>[row.id,row.label])]);
  archiveSource.value=[...archiveSource.options].some(o=>o.value===chosen)?chosen:'auto';
 }
 syncArchiveRowMetrics();
 const card=archiveFormHost.querySelector('.archive-connection-card');
 if(card)card.updateStatus(archiveStorageMap.get(card.dataset.destination)?.status);
}
async function archiveRequest(action,fields={}){return api('advanced',{action,...fields});}
async function loadArchives(name=archiveSelection){
 const sequence=++archiveLoadSequence;
 archiveLoadPending=true;
 archiveLoadTarget=name;
 archiveListStatus.textContent='Đang tải danh sách đích…';
 try{
  const result=await archiveRequest('archive-settings');if(sequence!==archiveLoadSequence)return;
  archiveSettings=result;archiveListStatus.textContent='';renderArchiveDestinations(archiveLoadTarget);
 }catch(e){if(sequence===archiveLoadSequence)archiveListStatus.textContent=e.message;}
 finally{if(sequence===archiveLoadSequence)archiveLoadPending=false;}
}
function canLeaveArchive(){
 const legacy=archiveFormHost.querySelector('[data-dest-editor]');
 if(archiveFormHost.inert||legacy?._busy)return false;
 const dirty=legacy?._dirty||archiveFormHost.querySelector('form')?.dataset.dirty==='1';
 return !dirty||uiConfirm('Bỏ thay đổi chưa lưu?');
}
function dismissArchiveSettings(){
 if(!canLeaveArchive())return;
 if(archiveLoadTarget===archiveSelection)archiveLoadTarget=null;
 openArchiveRow(null);
}
function openArchiveRow(id){
 const row=archiveRows.get(id);
 if(id!==null&&!row)return;
 archiveSelection=id;
 if(!row){
  archiveSettingsDialog.close();
  archiveFormHost.replaceChildren();archiveResult.textContent='';
  return;
 }
 archiveSettingsDialogTitle.textContent=row.target?archiveDestinationName(row.target.kind,row.target.label||id):'Thêm đích sao lưu';
 archiveSettingsDialogBody.scrollTop=0;
 renderArchiveEditor(row.target);
 if(!archiveSettingsDialog.open)archiveSettingsDialog.showModal();
}
async function archiveCheck(target,report=(message,error)=>notice(message,error,target.kind!=='drive')){
 const id=target.id;
 if(!target.managed){
  const legacy=legacyArchivePanels.get(target.kind);
  if(archiveSelection===id&&legacy?._dirty){report('Lưu thay đổi trước khi kiểm tra.',true);return;}
  await opRequest({action:'test-archive',name:id},()=>report('Kiểm tra kết nối · OK'));
  return;
 }
 try{
  const result=await archiveRequest('archive-check',{name:id,confirm:'archive-check'});
  if(target.kind!=='drive'){report('Đã đưa vào hàng đợi');return;}
  report(result.ok===true?'Kết nối thành công':'Kết nối thất bại',result.ok!==true);
 }catch(err){report(target.kind==='drive'?'Kết nối thất bại':err.message,true);}
}
async function changeArchiveDestination(target,action){
 if(!canLeaveArchive())return;
 if(action==='archive-remove'&&!uiConfirm(uiTranslate('Gỡ cấu hình đích')+' · '+target.label+'?'))return;
 if(action==='archive-disconnect'&&!uiConfirm(target.kind==='drive'?'Ngắt kết nối Google Drive?':uiTranslate('Ngắt sử dụng')+' · '+target.label+'?'))return;
 archiveFormHost.inert=true;
 try{
  await archiveRequest(action,{name:target.id,confirm:action});
  if(action!=='archive-resume')archiveActiveJobs.delete(target.id);
  notice('Đã cập nhật đích sao lưu.');
  await loadArchives(action==='archive-remove'?null:archiveSelection);
  document.querySelector('[data-jobs="archive"]')?._autoLoadHistory?.();
 }catch(err){if(archiveSettingsDialog.open)archiveResult.textContent=err.message;else notice(err.message,true);}
 finally{archiveFormHost.inert=false;}
}
function renderArchiveDestinations(name){
 archiveRows.clear();archiveItems.replaceChildren();archiveSelection=null;
 archiveFormHost.replaceChildren();archiveResult.textContent='';
 for(const target of archiveSettings.destinations){
  const id=target.id;
  const item=document.createElement('details');item.className='archive-destination';
  if(id)item.id='archive-summary-'+id;
  const summary=document.createElement('summary');
  const header=document.createElement('div');header.className='dest-row-head';
  const title=document.createElement('div');title.className='dest-row-title';
  title.append(archiveIcon(target?.kind||'add'),archiveText('strong',target?archiveDestinationName(target.kind,target.label||id):'Thêm đích sao lưu'));
  header.append(title);
  summary.append(header);
  let statusPill=null,metaWrap=null;
  if(target){
   const actions=document.createElement('div');actions.className='dest-row-actions';
   const row=archiveStorageMap.get(id);
   statusPill=archiveStatusPill(target.disconnected?'disconnected':row?.status);
   actions.append(statusPill);
   const menu=rowMenu(actions,'archive',id);
   const edit=()=>{
    if(archiveSelection!==id&&canLeaveArchive())openArchiveRow(id);
    if(archiveSelection===id)archiveSettingsDialogClose.focus({preventScroll:true});
   };
   const check=menu.item('Kiểm tra kết nối',()=>archiveCheck(target),'archive-check:'+id);
   menu.panel.append(menu.item('Cài đặt',edit),check);
   if(target.managed){
    const on=Boolean(target.backup_enabled);
    const pause=menu.item(on?'Tạm dừng tải lên':'Tiếp tục tải lên',()=>changeArchiveDestination(target,on?'archive-pause':'archive-resume'),'archive-pause:'+id);
    const disconnect=target.disconnected?
     menu.item('Kết nối lại',edit):
     menu.item('Ngắt kết nối',()=>changeArchiveDestination(target,'archive-disconnect'),'archive-disconnect:'+id);
    const remove=menu.item('Gỡ cấu hình',()=>changeArchiveDestination(target,'archive-remove'),'archive-remove:'+id,true);
    remove.disabled=Boolean(target.required);
    const divider=document.createElement('hr');divider.className='cam-menu-sep';
    menu.panel.append(pause,disconnect,divider,remove);
   }
   header.append(actions);
   metaWrap=document.createElement('div');
   populateArchiveMeta(metaWrap,row,archiveActiveJobs.get(id),target);
   const body=document.createElement('div');body.className='dest-row-body';
   const jobs=button('Xem tác vụ',e=>{
    e.preventDefault();e.stopPropagation();
    const history=document.querySelector('[data-jobs="archive"]');
    history._selectDestination(id);
    history.scrollIntoView({block:'start'});
   });
   jobs.className='btn-sm dest-view-jobs';
   jobs.dataset.destination=id;
   jobs.setAttribute('aria-pressed',String(document.querySelector('[data-jobs="archive"]')?._archiveDestination===id));
   body.append(metaWrap,jobs);
   summary.append(body);
  }
  summary.onclick=e=>{
   e.preventDefault();
   if(e.target.closest('.dest-row-actions,.dest-view-jobs')||!canLeaveArchive())return;
   summary.focus();
   openArchiveRow(id);
  };
  item.append(summary);archiveItems.append(item);archiveRows.set(id,{item,target,statusPill,metaWrap});
 }
 archiveRows.set('',{target:null});
 renderArchiveOverview(state.status?.archiveStorage||[]);
 document.querySelector('[data-jobs="archive"]')?._syncDestinations(archiveSettings.destinations);
 if(name!==null&&archiveRows.has(name))openArchiveRow(name);
 else openArchiveRow(null);
}
const archiveClipTypes=[['sd','SD'],['hd','HD'],['event_hd','EVENT HD']];
function archiveScopeEditor(panel,config,onChange){
 const cameras=new Set(config.cameras||[]);
 const types=new Set(config.types||[]);
 const heading=document.createElement('div');heading.className='archive-section-head';
 const count=archiveText('span','');count.className='muted';
 heading.append(archiveText('strong','Chọn camera sao lưu'),count);
 const search=document.createElement('input');search.type='search';
 search.placeholder='Tìm camera theo mã hoặc tên…';search.setAttribute('aria-label',search.placeholder);
 const list=document.createElement('div');list.className='archive-camera-list';
 list.setAttribute('role','group');list.setAttribute('aria-label','Chọn camera sao lưu');
 const empty=archiveText('small','Không có camera phù hợp.');empty.className='muted archive-camera-empty';
 const rows=archiveCameraOptions().map(([id,name])=>{
  const row=document.createElement('label');row.className='archive-camera-option';
  const check=document.createElement('input');check.type='checkbox';check.checked=cameras.has(id);check.disabled=Boolean(config.required);
  check.onchange=()=>{if(check.checked)cameras.add(id);else cameras.delete(id);updateCount();onChange();};
  const label=document.createElement('span');
  const idLabel=archiveText('code',id);const nameLabel=archiveText('span',name);
  nameLabel.setAttribute('data-no-translate','');
  label.append(idLabel,' ',nameLabel);
  const rate=archiveText('small','');rate.className='archive-camera-rate muted';
  row.append(check,label,rate);list.append(row);
  return {id,row,rate,query:(id+' '+name).toLocaleLowerCase()};
 });
 list.append(empty);
 search.onkeydown=event=>{if(event.key==='Enter')event.preventDefault();};
 search.oninput=()=>{
  const query=search.value.trim().toLocaleLowerCase();
  for(const item of rows)item.row.hidden=!item.query.includes(query);
  empty.hidden=rows.some(item=>!item.row.hidden);
 };
 search.oninput();
 function updateCount(){count.textContent=cameras.size?`Đã chọn ${cameras.size} camera`:'Tất cả camera';}
 updateCount();
 const chips=document.createElement('div');chips.className='archive-clip-types';
 chips.setAttribute('role','group');chips.setAttribute('aria-label','Loại bản ghi');
 const allTypes=archiveText('small','Tất cả loại bản ghi');allTypes.className='muted';allTypes.hidden=types.size>0;
 for(const [id,label] of archiveClipTypes){
  const chip=button(label,()=>{
   if(types.has(id))types.delete(id);else types.add(id);
   chip.setAttribute('aria-pressed',String(types.has(id)));
   allTypes.hidden=types.size>0;onChange();
  });
  chip.type='button';chip.disabled=Boolean(config.required);
  chip.setAttribute('aria-pressed',String(types.has(id)));chips.append(chip);
 }
 panel.append(heading,search,list,archiveText('strong','Loại bản ghi'),chips,allTypes);
 return {cameras,types,rows};
}
function archiveConnectionCard(target){
 const card=document.createElement('div');card.className='archive-connection-card';
 card.dataset.destination=target.id;
 const heading=document.createElement('div');heading.className='archive-section-head';
 const badge=archiveStatusPill();heading.append(archiveText('strong',target.kind==='nas'?'NAS':archiveProviders[target.kind]),badge);
 const identity={drive:[target.accountName,target.folderName],nas:[target.source,target.mount],
  smb:[target.host,target.share],s3:[target.bucket,target.prefix]}[target.kind];
 const summary=archiveText('div',identity.filter(Boolean).join(' · '));summary.className='muted';
 summary.hidden=!summary.textContent;summary.setAttribute('data-no-translate','');
 const actions=document.createElement('div');actions.className='archive-connection-actions';
 const feedback=archiveText('small','');feedback.className='muted';feedback.setAttribute('role','status');feedback.hidden=true;
 const check=button('Kiểm tra kết nối',async()=>{
  check.disabled=true;
  try{
   await archiveCheck(target,(message,error)=>{
    if(card.isConnected){
     feedback.textContent=message;feedback.hidden=false;feedback.classList.toggle('job-error',Boolean(error));
    }
    if(target.kind==='drive'){
     if(card.isConnected&&archiveSettingsDialog.open)archiveSettingsDialog.append(archiveToast);
     notice(message,error,false);
    }
   });
  }finally{check.disabled=false;}
 }, 'archive-editor-check:'+target.id);
 const disconnect=button('Ngắt kết nối',()=>changeArchiveDestination(target,'archive-disconnect'));
 check.type=disconnect.type='button';
 if(target.kind==='drive')disconnect.setAttribute('aria-label','Ngắt kết nối Google Drive');
 actions.append(check,disconnect);
 let connect=null;
 if(target.kind==='drive'){
  connect=button('Kết nối Google Drive',()=>connectArchiveDrive(target));
  connect.type='button';connect.className='archive-drive-connect';
  actions.append(connect);
 }
 card.updateStatus=status=>{
  status=status||(target.disconnected?'disconnected':'checking');
  badge.textContent=archiveStatusText[status]||'—';
  badge.className='pill dest-connection '+archiveStatusTone(status);
  badge.hidden=false;
  disconnect.hidden=status==='disconnected'||Boolean(connect&&status==='needs-authorization');
  if(connect)connect.hidden=['connected','read-only'].includes(status);
 };
 card.updateStatus(target.disconnected?'disconnected':archiveStorageMap.get(target.id)?.status);
 card.append(heading,summary,actions,feedback);
 return card;
}
function renderArchiveEditor(target){
 archiveFormHost.replaceChildren();
 archiveResult.textContent='';
 if(target&&!target.managed){
  const legacy=legacyArchivePanels.get(target.kind);
  if(!legacy)return;
  const check=button('Kiểm tra kết nối',()=>archiveCheck(target),'archive-editor-check:'+target.id);
  check.className='btn-sm';
  archiveFormHost.append(check,legacy);legacy.hidden=false;legacy._name=target.id;
  legacy._settings=null;legacy._dirty=false;legacy.querySelector('fieldset').disabled=true;
  for(const field of legacy.querySelectorAll('[data-field]')){
   if(field.type==='checkbox')field.checked=false;
   else field.value='';
  }
  opField(legacy,'badge').textContent='';opField(legacy,'result').textContent='';
  editOperations(legacy,false);
  return;
 }
 const toolbar=document.createElement('div');toolbar.className='controls';
 if(!target)archiveFormHost.append(toolbar);
 const kind=target?null:archiveField(toolbar,'kind','Provider',archiveSettings.providers.map(id=>[id,archiveProviders[id]]),archiveSettings.providers[0]);
 const providerIcon=kind?archiveIcon(kind.value):null;
 if(providerIcon)toolbar.prepend(providerIcon);
 const form=document.createElement('form');form.className='archive-form';archiveFormHost.append(form);
 const fields=document.createElement('div');form.append(fields);
 const tabs=document.createElement('div');tabs.className='subtabs archive-editor-tabs';tabs.setAttribute('role','group');
 tabs.setAttribute('aria-label','Cài đặt');
 form.prepend(tabs);form.id='archiveDestinationForm';
 const panels=['Kết nối','Camera & loại clip','Chính sách lưu'].map(label=>{
  const panel=document.createElement('div');
  const toggle=button(label,()=>selectArchiveEditor(panel));
  toggle.type='button';tabs.append(toggle);fields.append(panel);
  return {toggle,panel};
 });
 const [connectionPanel,cameraPanel,retentionPanel]=panels.map(entry=>entry.panel);
 function selectArchiveEditor(active){
  if(active!==connectionPanel)loadEstimate();
  for(const {toggle,panel} of panels){
   const selected=panel===active;
   panel.hidden=!selected;
   toggle.classList.toggle('active',selected);
   toggle.setAttribute('aria-pressed',String(selected));
  }
 }
 form.addEventListener('invalid',event=>{
  const owner=panels.find(entry=>entry.panel.contains(event.target));
  if(owner)selectArchiveEditor(owner.panel);
  const disclosure=event.target.closest('details');
  if(disclosure)disclosure.open=true;
 },true);
 form.oninput=e=>{
  if(!e.target.name)return;
  form.dataset.dirty='1';
  archiveResult.textContent='';
 };
 let scope,samples=null,loadingSamples=false,renderEstimate=()=>{};
 function loadEstimate(){
  if(loadingSamples||samples!==null)return;
  loadingSamples=true;
  archiveRequest('archive-estimate').then(result=>{samples=result.dailyBytes||{};},()=>{samples={};})
   .finally(()=>{loadingSamples=false;renderEstimate();});
 }
 function editFields(){
  const config=target||{kind:kind.value};
  for(const {panel} of panels){panel.replaceChildren();panel.className='archive-editor-panel';}
  const label=archiveField(connectionPanel,'label','Tên đích','text',config.label||'');label.required=true;label.maxLength=80;
  if(target)connectionPanel.append(archiveConnectionCard(target));
  const options=document.createElement('details');options.className='archive-options archive-connection-options';
  const provider=document.createElement('div');provider.className='archive-provider-fields';
  options.append(archiveText('summary',config.kind==='drive'?'Nâng cao (OAuth, tốc độ, độ ưu tiên)':'Nâng cao (tốc độ, độ ưu tiên)'),provider);
  options.open=!target;
  connectionPanel.append(options);
  const providerFields={};
  for(const [key,title,type,initial] of archiveForms[config.kind]){
   const input=archiveField(provider,key,title,type,config[key]??initial??'');
   if(type==='password'&&config.secretSet?.[key])input.placeholder=uiTranslate('Đã lưu mật khẩu');
   providerFields[key]=input;
  }
  if(config.kind==='drive'){
   const suggested=suggestedDriveRedirect();
   if(!target)providerFields.redirectUri.value=suggested;
   addGoogleClientImport(provider,providerFields,suggested);
   provider.prepend(provider.querySelector('.archive-oauth-box'));
   if(driveIngressUrl(document.baseURI)){
    const download=archiveText('a','Download Drive callback file');
    download.className='btn';download.href='/nvr/archive/drive-oauth-file';
    provider.append(download,archiveText('p',driveRelayHelp));
   }else if(!target){
    provider.append(archiveText('p',suggested?'Mini NVR đã gợi ý callback theo địa chỉ Web UI. Đăng ký đúng URI này trong Google Cloud trước khi kết nối.':
     'Google không chấp nhận callback từ địa chỉ LAN như IP hoặc tên máy ngắn. Mở Mini NVR bằng tên miền HTTPS đã đăng ký hoặc qua localhost, hay nhập file OAuth JSON để chọn URI đã đăng ký.'));
   }
  }
  const limits=document.createElement('div');limits.className='archive-field-grid';
  const rate=archiveField(limits,'rateKiBs','Giới hạn upload (KiB/s)','number',config.rateKiBs||0);rate.min=0;rate.max=1048576;
  const priority=archiveField(limits,'priority','Priority','number',config.priority??100);priority.min=0;priority.max=1000;
  provider.append(limits);

  scope=archiveScopeEditor(cameraPanel,config,()=>{form.dataset.dirty='1';renderEstimate();});
  const quotaFields=document.createElement('div');quotaFields.className='archive-field-grid';
  const quota=archiveField(quotaFields,'quota','Quota Mini NVR (GiB)','number',config.quotaBytes?config.quotaBytes/GIB:0);quota.min=0;quota.step='any';
  const days=archiveField(quotaFields,'days','Tuổi tối đa (ngày)','number',config.days||0);days.min=0;days.max=36500;
  const estimate=archiveText('div','');estimate.className='archive-policy-estimate muted';estimate.setAttribute('role','status');
  retentionPanel.append(quotaFields,estimate);
  const policySwitch=(key,label,hint,on)=>{
   const toggle=archiveField(retentionPanel,key,label,'checkbox',on);
   const wrap=toggle.parentElement;
   const captions=document.createElement('span');
   captions.append(archiveText('strong',label),archiveText('small',hint));
   wrap.className='archive-policy-option';wrap.replaceChildren(captions,toggle);
   return toggle;
  };
  const cleanup=policySwitch('autoCleanup','Tự dọn bản sao',
   'Dọn theo quota và tuổi tối đa. Tạm dừng tải lên không tắt tự dọn.',config.autoCleanup);
  const required=policySwitch('required','Đích sao lưu bắt buộc',
   'Giữ clip local đến khi mọi đích bắt buộc đã xác minh SHA-256.',config.required);
  required.disabled=Boolean(config.required)||!config.backup_enabled;
  const deleteMode=archiveField(retentionPanel,'deleteMode','Cách xóa khi tự dọn',
   [['','Không xóa tự động'],...archiveModes[config.kind]],config.deleteMode||'');
  const syncCleanup=()=>{cleanup.disabled=!deleteMode.value;if(cleanup.disabled)cleanup.checked=false;};
  deleteMode.onchange=syncCleanup;syncCleanup();
  renderEstimate=()=>{
   const selectedTypes=scope.types.size?[...scope.types]:archiveClipTypes.map(([id])=>id);
   const perCamera=id=>selectedTypes.reduce((sum,type)=>sum+(samples?.[id]?.[type]||0),0);
   for(const {id,rate:caption} of scope.rows){
    const daily=perCamera(id);
    caption.textContent=daily>0?`~${Math.ceil(daily/1048576)} MiB/ngày`:samples===null?'—':'Chưa đủ mẫu';
   }
   const selectedCameras=scope.cameras.size?[...scope.cameras]:scope.rows.map(row=>row.id);
   const rates=selectedCameras.map(perCamera);
   const capacity=Number(quota.value);
   estimate.textContent=!capacity?'Đặt quota để ước tính thời gian lưu.':
    samples===null?'Đang đọc mẫu bản ghi…':
    !rates.length||rates.some(value=>value<=0)?'Chưa đủ clip hoàn chỉnh trong 24 giờ qua để ước tính.':
    `Ước tính từ clip đã chọn: khoảng ${(capacity*GIB/rates.reduce((total,rate)=>total+rate,0)).toFixed(1)} ngày với quota ${capacity} GiB.`;
  };
  quota.addEventListener('input',renderEstimate);
  renderEstimate();
 }
 if(kind){
  let previousKind=kind.value;
  kind.onchange=()=>{
   if(!canLeaveArchive()){kind.value=previousKind;return;}
   previousKind=kind.value;
   delete form.dataset.dirty;
   providerIcon.firstElementChild.setAttribute('d',uiGlyphs[kind.value]);
   providerIcon.dataset.icon=kind.value;
   providerIcon.dataset.provider=kind.value;
   editFields();
  };
 }
 editFields();
 selectArchiveEditor(connectionPanel);
 const save=archiveText('button','Lưu cấu hình');save.type='submit';
 form.onsubmit=async e=>{
  e.preventDefault();
  if(form.querySelector('input[type=file][data-reading]'))return;
  const data={kind:target?.kind||kind.value,cameras:[...scope.cameras],types:[...scope.types]};
  const redirect=form.elements.namedItem('redirectUri');
  if(redirect){
   const uri=redirect.value.trim();
   const error=!uri?'Nhập hoặc chọn URI chuyển hướng trước khi lưu.':
    uri!==target?.redirectUri&&driveIngressUrl(uri)?driveIngressError:
    uri!==target?.redirectUri&&!googleRedirect(uri)?'URI chuyển hướng cần dùng tên miền HTTPS hoặc localhost và đúng đường dẫn callback Mini NVR.':'';
   if(error){
    selectArchiveEditor(connectionPanel);
    const details=redirect.closest('details.archive-options');if(details)details.open=true;
    redirect.focus();archiveResult.textContent=error;
    return;
   }
  }
  save.disabled=true;archiveFormHost.inert=true;
  try{
   for(const input of fields.querySelectorAll('input[name],select[name]')){
    if(input.name==='quota')data.quotaBytes=Math.round(Number(input.value)*GIB);
    else data[input.name]=input.type==='checkbox'?input.checked:input.type==='number'?Number(input.value):input.value;
   }
   if(data.required&&!target?.required&&!uiConfirm('Xác nhận áp dụng sao lưu bắt buộc cho cả clip hiện có và clip mới trong phạm vi đã chọn?'))return;
   const response=await archiveRequest('archive-save',{name:target?.id||'',config:data});await loadArchives(response.id);
  }catch(e){archiveResult.textContent=e.message;}finally{save.disabled=false;archiveFormHost.inert=false;}
 };
 const footer=document.createElement('div');footer.className='archive-settings-dialog-footer';
 const cancel=button(target?'Đóng':'Hủy',dismissArchiveSettings);
 cancel.type='button';
 save.className='primary';save.setAttribute('form',form.id);
 footer.append(cancel,save);
 if(!target){archiveFormHost.append(footer);return;}
 archiveFormHost.append(footer);
}
async function connectArchiveDrive(target){
 const ingress=driveIngressUrl(document.baseURI);
 const relay=location.protocol==='https:'&&target.redirectUri===location.origin+driveHaCallback;
 if((ingress?!relay:target.redirectUri.endsWith(driveHaCallback))||driveIngressUrl(target.redirectUri)){
  archiveResult.textContent=driveIngressError;
  return;
 }
 if(!ingress){
  const page=driveDirectPage(target.redirectUri);
  if(!page||new URL(page).origin!==location.origin){
   archiveResult.textContent=page?
    uiTranslate('Mở lại Mini NVR tại địa chỉ sau để kết nối Google Drive.')+' '+page:
    'URI chuyển hướng cần dùng tên miền HTTPS hoặc localhost và đúng đường dẫn callback Mini NVR.';
   return;
  }
 }
 const popup=window.open('about:blank','_blank');
 if(!popup){archiveResult.textContent='Cho phép mở cửa sổ bật lên rồi bấm Kết nối Google Drive lại.';return;}
 popup.opener=null;
 archiveResult.textContent='';archiveFormHost.inert=true;
 try{
  if(relay){
   const page=await fetch(driveHaCallback,{cache:'no-store',redirect:'error'}).catch(()=>null);
   if(!page?.ok||!(await page.text()).includes('id="mini-nvr-drive-relay"'))throw Error(driveRelayHelp);
  }
  const result=await archiveRequest('archive-oauth',{name:target.id});
  const url=new URL(result.authorizationUrl,location.origin);
  if(url.origin!=='https://accounts.google.com'||url.pathname!=='/o/oauth2/v2/auth'||url.username||url.password)
   throw Error('Không nhận được địa chỉ cấp quyền hợp lệ của Google.');
  if(relay){
   const state=url.searchParams.get('state');
   if(url.searchParams.get('redirect_uri')!==target.redirectUri||!/^[A-Za-z0-9_-]{43}$/.test(state||''))
    throw Error('Không nhận được địa chỉ cấp quyền hợp lệ của Google.');
   popup.sessionStorage.setItem('mini-nvr-drive:'+state,new URL('nvr/archive/oauth',document.baseURI).pathname);
  }
  popup.location.replace(url.href);
 }catch(e){popup.close();archiveResult.textContent=e.message;}finally{archiveFormHost.inert=false;}
}

function archiveURL(row,source=archiveSource.value,download=false){
 return '/nvr/archive/file/'+row.id+'?'+new URLSearchParams({source,download:download?'1':'0'});
}
function archiveRecordingActions(row){
 const wrapper=document.createElement('span');
 wrapper.append(button('Chọn',()=>setSelected(row.start)));
 const copy=row.copies?.find(item=>item.managed&&item.id===archiveSource.value);
 if(copy&&$('adminSession').dataset.active==='1')wrapper.append(button(copy.protected?'Bỏ bảo vệ bản sao':'Bảo vệ bản sao',async()=>{
  try{await archiveRequest('archive-protect',{name:copy.id,id:row.id,protected:!copy.protected});await loadTimeline();}
  catch(e){message(e.message);}
 }));
 return wrapper;
}
async function playArchive(row, desired=archiveSource.value, failed=new Set()){
 const {id,signal}=startPlayback(), requested=archiveSource.value;
 const fallback=()=>{
  if(requested!=='auto'||id!==state.generation)return false;
  const other=row.copies?.find(copy=>!failed.has(copy.id));
  if(!other)return false;
  playArchive(row,other.id,failed);return true;
 };
 try{
  const response=await fetch(archiveURL(row,desired),{method:'HEAD',signal,cache:'no-store'});
  if(!response.ok)throw Error('HTTP '+response.status);
  if(id!==state.generation)return;
  const actual=response.headers.get('X-NVR-Source');
  if(!actual)throw Error('Archive source unavailable');
  const name=row.copies?.find(copy=>copy.id===actual)?.label||actual;
  state.playingQuality=row.quality;$('playingQuality').textContent=row.quality.toUpperCase();applyPlaybackAspect();
  state.playlist={segments:[{start:row.start,offset:0,duration:row.duration}]};
  const v=$('player');
  v.addEventListener('loadedmetadata',()=>{if(id===state.generation){try{v.currentTime=Math.max(0,Math.min(v.duration-.1,state.selected-row.start));}catch{}playVideo(v);}},{once:true,signal});
  v.addEventListener('error',()=>{
   if(id!==state.generation)return;
   failed.add(actual);
   if(!fallback())message('Không phát được bản sao.',true);
  },{once:true,signal});
  v.src=archiveURL(row,actual);v.load();message(name+' · MP4 Range · '+(row.codec||''));
 }catch(e){failed.add(desired);if(id===state.generation&&!fallback())message(e.message,true);}
}
let timelineReq=0;
let calMonth='',calReq=0,calDays={},calEventDays=[],calPath='',timelineKey='';
function closeCalendar(){$('pbCalendar').hidden=true;$('openCalendar').setAttribute('aria-expanded','false');$('pbDate')?.setAttribute('aria-expanded','false');calReq++;}
function toggleCalendar(){if(!$('pbCalendar').hidden){closeCalendar();return;}calMonth=($('pbDate').value||vnParts(Date.now()/1000).date).slice(0,7);$('pbCalendar').hidden=false;$('openCalendar').setAttribute('aria-expanded','true');$('pbDate')?.setAttribute('aria-expanded','true');loadCalendar();}
function renderCalendar(){
 const [y,m]=calMonth.split('-').map(Number), grid=$('calGrid');grid.replaceChildren();
 for(const d of ['T2','T3','T4','T5','T6','T7','CN']){const cell=document.createElement('span');cell.className='calendar-weekday';cell.textContent=d;grid.append(cell);}
 const offset=(new Date(Date.UTC(y,m-1,1)).getUTCDay()+6)%7,days=new Date(Date.UTC(y,m,0)).getUTCDate();
 for(let i=0;i<offset;i++)grid.append(document.createElement('span'));
 for(let d=1;d<=days;d++){const date=`${y}-${pad(m)}-${pad(d)}`,entry=calDays[date],b=document.createElement('button');b.type='button';b.className='calendar-day';b.textContent=d;b.classList.toggle('selected-day',date===$('pbDate').value);b.classList.toggle('has-recording',!!entry?.playable);b.classList.toggle('pending-day',!!entry&&!entry.playable);b.classList.toggle('has-event',calEventDays.includes(date));if(entry){const dots=document.createElement('span');dots.className='cal-dots';for(const q of ['sd','hd'])if(entry[q]){const dot=document.createElement('i');dot.className='dot '+(entry[q].playable?(q==='hd'?'blue':'green'):'amber');dots.append(dot);}if(calEventDays.includes(date)){const dot=document.createElement('i');dot.className='dot event';dots.append(dot);}b.append(dots);b.classList.add('multi-dots');}b.title=entry?`${date} · ${entry.count} file · ${entry.playable} sẵn sàng`:`${date} · chưa thấy bản ghi`;if(calEventDays.includes(date))b.title+=' · Có event';b.setAttribute('aria-label',b.title);b.setAttribute('aria-pressed',String(date===$('pbDate').value));b.onclick=()=>{stopPlayback();const t=entry?.first??localEpoch(date,'00:00:00');setSelected(t,true);closeCalendar();};grid.append(b);}
 $('calMonth').textContent=`Tháng ${m}/${y}`;
}
async function loadCalendar(){if($('pbCalendar').hidden||state.tab!=='playback')return;const paths=pbPaths(),month=calMonth,id=++calReq,key=paths.join(',')+'|'+month+'|'+archiveSource.value;if(calPath!==key){calDays={};calEventDays=[];calPath=key;renderCalendar();}$('calInfo').textContent='Đang kiểm tra bản ghi…';try{const results=await Promise.all(paths.map(path=>api('calendar?'+new URLSearchParams({path,month,source:archiveSource.value}))));if(id!==calReq)return;calDays={};calEventDays=[...new Set(results.flatMap(r=>r.eventDays||[]))];results.forEach((r,i)=>{for(const [day,entry] of Object.entries(r.days)){const d=calDays[day]??={count:0,playable:0,first:null};d[rowQuality(paths[i])]=entry;d.count+=entry.count;d.playable+=entry.playable;if(entry.first!=null)d.first=d.first==null?entry.first:Math.min(d.first,entry.first);}});renderCalendar();$('calInfo').textContent=`${cameraLabel($('pbCam').value)} · ${$('pbQuality').value.toUpperCase()} · ${Object.keys(calDays).length} ngày có file (${zoneLabel})`;}catch(e){if(id===calReq){calDays={};calEventDays=[];renderCalendar();$('calInfo').textContent=e.message;}}}
function shiftMonth(n){const [y,m]=calMonth.split('-').map(Number),d=new Date(Date.UTC(y,m-1+n,1));calMonth=`${d.getUTCFullYear()}-${pad(d.getUTCMonth()+1)}`;loadCalendar();}
$('openCalendar').onclick=e=>{e.stopPropagation();toggleCalendar();};
$('pbDate').addEventListener('click',e=>{e.preventDefault();e.stopPropagation();toggleCalendar();});
document.addEventListener('click',e=>{if(!$('pbCalendar').hidden&&!$('pbDateWrap')?.contains(e.target))closeCalendar();});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('pbCalendar').hidden)closeCalendar();});
$('calPrev').onclick=()=>shiftMonth(-1);$('calNext').onclick=()=>shiftMonth(1);$('calToday').onclick=()=>{calMonth=vnParts(Date.now()/1000).date.slice(0,7);loadCalendar();};
let playbackEventsState='idle';
function renderPlaybackEventsMessage(events){
 const message=$('pbEventsMessage');
 let text='';
 if(!events.length){
  if(playbackEventsState==='loading')text='Đang tải sự kiện…';
  if(playbackEventsState==='error')text='Không tải được danh sách sự kiện.';
  if(playbackEventsState==='ready')text=state.eventRows.length?'Không có sự kiện phù hợp với bộ lọc.':'Không có sự kiện trong khoảng thời gian này.';
 }
 if(message.textContent!==uiTranslate(text))message.textContent=text;
 message.hidden=!text;
}
async function loadTimeline(){
 if(state.tab!=='playback')return;
 if(!CAMS.length){
  timelineReq++;timelineKey='';state.rows=[];state.eventRows=[];playbackEventsState='idle';
  renderTimeline();$('timelineInfo').textContent='Chưa có camera';closeCalendar();
  return;
 }
 if(!state.windowEnd){calcWindow();return;}
 const id=++timelineReq;
 const c=cameraInfo($('pbCam').value);
 if($('pbPageMeta'))$('pbPageMeta').textContent=`${c?.label||$('pbCam').value||'—'} · ${$('pbDate').value||vnParts(state.selected).date}`;
 $('pbQuality').querySelector('[value=hd]').disabled=!c?.hasHD;
 if(!c?.hasHD&&$('pbQuality').value==='hd')$('pbQuality').value='auto';
 applyPlaybackAspect();loadCalendar();
 const paths=pbPaths(),a=state.windowStart,b=state.windowEnd,key=paths.join(',')+'|'+a+'|'+b+'|'+archiveSource.value;
 playbackEventsState='loading';
 if(timelineKey!==key){
  timelineKey=key;state.rows=[];state.eventRows=[];
  renderTimeline();$('timelineInfo').textContent='Đang tải timeline…';
 }else renderPlaybackEventsMessage(filteredEvents());
 try{
  const query=path=>new URLSearchParams({path,start:iso(a),end:iso(b),source:archiveSource.value});
  const [groups,events]=await Promise.all([
   Promise.all(paths.map(path=>api('timeline?'+query(path)))),
   api('events/history?'+query(paths[0])+'&thumbnails=1').catch(()=>null)
  ]);
  if(id!==timelineReq||state.tab!=='playback')return;
  state.rows=sortRows(groups.flatMap((rows,i)=>rows.map(r=>({...r,path:paths[i],quality:rowQuality(paths[i])}))));
  playbackEventsState=Array.isArray(events)?'ready':'error';
  state.eventRows=Array.isArray(events)?events:[];
  const old=$('pbProvider').value;
  $('pbProvider').replaceChildren();
  addOptions($('pbProvider'),[['all','All providers'],...[...new Set(state.eventRows.map(e=>e.provider||'isapi'))].sort().map(p=>[p,p.toUpperCase()])]);
  if([...$('pbProvider').options].some(o=>o.value===old))$('pbProvider').value=old;
  renderTimeline();
  if(!state.playlist)applyPlaybackAspect();
 }catch(e){
  if(id!==timelineReq||state.tab!=='playback')return;
  state.rows=[];state.eventRows=[];playbackEventsState='error';
  renderTimeline();$('timelineInfo').textContent=e.message;
 }
}
function selectedRow(){return state.rows.filter(r=>r.playable&&r.start<=state.selected&&r.start+Math.max(r.duration,1)>state.selected).sort((a,b)=>Number(b.quality==='hd')-Number(a.quality==='hd')||b.start-a.start)[0]||null;}
function nextRow(){return state.rows.find(r=>r.playable&&r.start>=state.selected)||null;}
function segStatusIcon(kind,title,cls){
 const s=document.createElement('span');
 s.className='seg-st-icon'+(cls?' '+cls:'');
 s.title=uiTranslate(title);
 s.setAttribute('aria-label',s.title);
 s.setAttribute('role','img');
 s.append(uiIcon(kind));
 return s;
}
let eventListSignature='';
function renderEventRows(events,windowStart){
 renderPlaybackEventsMessage(events);
 const list=$('eventRows'),camera=$('pbCam').value,label=cameraLabel(camera);
 const shown=events.slice(0,180);
 const signature=JSON.stringify([camera,label,windowStart,shown]);
 if(signature!==eventListSignature){
   eventListSignature=signature;
   const rows=shown.map(event=>{
     const row=document.createElement('button');
     row.type='button';row.className='ev-row';
     row.onclick=()=>setSelected(Math.max(windowStart,event.start));
     const body=document.createElement('span');body.className='ev-label';
     if(typeof event.image==='string'&&/^[a-f0-9]{32}\.jpg$/.test(event.image)){
       const img=document.createElement('img');img.className='ev-thumbnail';
       img.alt='';img.loading='lazy';img.width=72;img.height=40;
       img.onerror=()=>img.remove();
       img.src=new URL('nvr/gallery/'+event.image,document.baseURI).href;
       body.append(img);
     }
     const text=document.createElement('span');text.className='ev-text';
     const time=archiveText('span',vnParts(event.start).time);time.className='mono num';
     const name=archiveText('span',camera+' · '+label);name.className='muted';
     text.append(time,name);body.append(text);
     const duration=Math.max(0,Math.round(event.end-event.start));
     row.append(body,pill((event.provider||'isapi').toUpperCase()+(duration?' · '+duration+'s':'')));
     return row;
   });
   list.replaceChildren(...rows);
 }
 let selected=-1;
 for(let i=0;i<shown.length;i++)
   if(selected<0||Math.abs(shown[i].start-state.selected)<Math.abs(shown[selected].start-state.selected))selected=i;
 for(let i=0;i<list.children.length;i++)list.children[i].classList.toggle('active',i===selected);
}
function segmentDownload(href,label,quality,icon){
 const link=document.createElement('a');
 link.className='seg-dl-btn '+quality;link.href=href;
 link.title=label;link.setAttribute('aria-label',label);
 link.onclick=e=>e.stopPropagation();
 link.onkeydown=e=>e.stopPropagation();
 link.append(uiIcon(icon));
 return link;
}
function renderTimeline(){const a=state.windowStart,b=state.windowEnd,span=b-a;if(!span)return;const headLabel=$('tlHeadLabel');$('tickLayer').replaceChildren();for(let i=0;i<=6;i++){const t=document.createElement('span');t.className='tick';t.style.left=`${i/6*100}%`;t.textContent=vnParts(a+i/6*span).time.slice(0,5);$('tickLayer').append(t);}if(headLabel)$('tickLayer').append(headLabel);$('rangesLayer').replaceChildren();for(const r of state.rows){const start=Math.max(a,r.start),end=Math.min(b,r.start+Math.max(1,r.duration));if(end<=start)continue;const d=document.createElement('i');d.className='range '+(autoMode()?r.quality:'single '+r.quality)+(r.playable?'':' pending');d.title=[r.quality.toUpperCase(),...(r.remote?[]:[uiTranslate('Kho cục bộ')]),...(r.copies||[]).map(copy=>copy.label)].join(' · ');d.style.left=percent(start-a,span)+'%';d.style.width=Math.max(.15,percent(end-start,span))+'%';$('rangesLayer').append(d);}$('eventLayer').replaceChildren();const evs=filteredEvents();for(const e of evs){const start=Math.max(a,e.start),end=Math.min(b,Math.max(e.end,e.start+1));if(end<=start)continue;const d=document.createElement('i');d.className='event-range';d.style.left=percent(start-a,span)+'%';d.style.width=Math.max(.15,percent(end-start,span))+'%';$('eventLayer').append(d);}renderEventRows(evs,a);const pos=state.playlist?.segments?.length&&Number.isFinite($('player').currentTime)?[...state.playlist.segments].reverse().find(x=>$('player').currentTime>=x.offset):null;const cursorTime=pos?pos.start+Math.min(pos.duration,Math.max(0,$('player').currentTime-pos.offset)):state.selected;const pct=percent(cursorTime-a,span);$('cursor').style.left=pct+'%';if(headLabel){headLabel.style.left=Math.max(4,Math.min(96,pct))+'%';headLabel.textContent=vnParts(cursorTime).time.slice(0,5);}$('timeline').setAttribute('aria-valuemax',String(span));$('timeline').setAttribute('aria-valuenow',String(Math.max(0,Math.min(span,state.selected-a))));$('timeline').setAttribute('aria-valuetext',wall(state.selected));$('chosenTime').textContent=wall(state.selected);const row=selectedRow();$('chosenHint').textContent=row?'Có bản ghi '+row.quality.toUpperCase()+' tại vị trí này':nextRow()?(autoMode()&&!$('skipGaps').checked?'Khoảng trống — Auto sẽ dừng.':'Khoảng trống — có segment kế tiếp.'):'Chưa tìm thấy video tại vị trí này';$('timelineInfo').textContent=`${state.rows.length} segment`;$('segmentRows').replaceChildren();for(const r of state.rows.slice(0,180)){const tr=document.createElement('tr');tr.className='seg-row'+(row&&row.id===r.id?' active':'');tr.dataset.playable=r.playable?'1':'0';tr.tabIndex=0;tr.title=wall(r.start);tr.onclick=()=>setSelected(r.start);tr.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setSelected(r.start);}};const badge=document.createElement('span');badge.className='seg-stream '+r.quality;const ic=document.createElement('i');ic.className='seg-stream-icon';ic.setAttribute('aria-hidden','true');const qt=document.createElement('span');qt.textContent=r.quality.toUpperCase();badge.append(ic,qt);cell(tr,badge);const tTd=cell(tr,vnParts(r.start).time);tTd.className='mono num';const dTd=cell(tr,`${Math.round(r.duration)}s · ${bytes(r.bytes)}`);dTd.className='mono num';const stWrap=document.createElement('span');stWrap.className='seg-st-wrap';if(!r.remote){if(r.playable)stWrap.append(segStatusIcon('disk','Kho cục bộ','ok'));else stWrap.append(segStatusIcon('clock','Đang ghi','warn'));}if(r.copies?.length){for(const copy of r.copies){const kind=copy.kind||archiveStorageMap.get(copy.id)?.kind||'nas';const g=uiGlyphs[kind]?kind:'nas';stWrap.append(segStatusIcon(g,copy.label,'remote'));}}const copy=r.copies?.find(item=>item.managed&&item.id===archiveSource.value);if(copy&&$('adminSession').dataset.active==='1'){const pb=document.createElement('button');pb.type='button';pb.className='seg-prot-btn';pb.textContent=copy.protected?'🔓':'🔒';const lbl=copy.protected?'Bỏ bảo vệ bản sao':'Bảo vệ bản sao';pb.title=lbl;pb.setAttribute('aria-label',lbl);pb.onclick=async e=>{e.stopPropagation();try{await archiveRequest('archive-protect',{name:copy.id,id:r.id,protected:!copy.protected});await loadTimeline();}catch(err){message(err.message);}};stWrap.append(pb);}cell(tr,stWrap);const dlTd=cell(tr,'');if(r.playable){
 const actions=document.createElement('span');actions.className='seg-downloads';
 const filePath=path=>new URL('nvr/file/'+r.id+path,document.baseURI).href;
 actions.append(segmentDownload(r.remote?archiveURL(r,archiveSource.value,true):filePath('?download=1'),'Tải file gốc',r.quality,'download'));
 if(!r.remote)actions.append(segmentDownload(filePath('/compatible'),'Tải MP4 + AAC (tương thích)',r.quality,'audioFile'));
 dlTd.append(actions);
 }else{dlTd.textContent='—';dlTd.className='muted';}$('segmentRows').append(tr);}}
$('timeline').onclick=e=>{const rect=$('track').getBoundingClientRect();const x=Math.max(0,Math.min(.999999,(e.clientX-rect.left)/rect.width));setSelected(state.windowStart+x*(state.windowEnd-state.windowStart));};$('timeline').onkeydown=e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();setSelected(state.selected+(e.key==='ArrowLeft'?-60:60));}};
for(const id of ['pbCam','pbQuality'])$(id).onchange=()=>{stopPlayback();if(id==='pbQuality')pbPref('quality',$('pbQuality').value);$('pbAspect').value='inherit';applyPlaybackAspect();state.rows=[];state.eventRows=[];playbackEventsState='loading';renderTimeline();loadTimeline();};for(const id of ['pbDate','pbTime'])$(id).onchange=()=>{try{setSelected(localEpoch($('pbDate').value,$('pbTime').value),true);}catch(e){notice(e.message,true);}};$('zoom').onchange=()=>{stopPlayback();calcWindow();};$('refreshTimeline').onclick=loadTimeline;$('latest').onclick=()=>setSelected(Date.now()/1000-120,true);$('prevWindow').onclick=()=>setSelected(state.selected-(state.windowEnd-state.windowStart),true);$('nextWindow').onclick=()=>setSelected(state.selected+(state.windowEnd-state.windowStart),true);
function stopPlayback(reset=true){if(reset)state.smart=null;state.playingQuality=null;$('playingQuality').textContent='—';state.generation++;if(state.abort){state.abort.abort();state.abort=null;}if(state.hls){state.hls.destroy();state.hls=null;}const v=$('player');v.pause();v.removeAttribute('src');v.load();if(state.blob){URL.revokeObjectURL(state.blob);state.blob=null;}state.playlist=null;$('playingTime').textContent='—';message('');}
function startPlayback(){stopPlayback();applyPlaybackAspect();state.abort=new AbortController();return {id:state.generation,signal:state.abort.signal};}
function message(txt,error=false){
 const output=$('pbMessage');
 output.classList.toggle('playback-error',error||/^HTTP [45]\d\d\b/.test(txt));
 output.textContent=txt;
}
let hlsLoading=null;
function loadHlsLibrary(path=pbPath()){if(window.Hls)return Promise.resolve();if(!hlsLoading)hlsLoading=new Promise((resolve,reject)=>{const script=document.createElement('script');script.src='/live/'+path+'/hls.min.js';script.onload=resolve;script.onerror=()=>{hlsLoading=null;script.remove();reject(Error('Không tải được HLS player; thử MP4 Range hoặc Blob.'));};document.head.append(script);});return hlsLoading;}
function playVideo(v){const id=state.generation;v.play().catch(()=>{if(id===state.generation)message('Nhấn Play trên video để bắt đầu (trình duyệt có thể chặn autoplay).');});}
$('playVod').onclick=async()=>{const row=chosenFile();if(row?.remote)return playArchive(row);if(archiveSource.value!=='auto'&&archiveSource.value!=='local'){message('Không tìm thấy file hoàn thành trong khung giờ.');return;}if(autoMode())return playSmart();const {id,signal}=startPlayback();message('Đang lập playlist HLS VOD…');try{const p=await api('playlist',{path:pbPath(),start:iso(state.selected),minutes:Number($('pbMinutes').value)},signal);if(id!==state.generation)return;state.playlist=p;state.playingQuality=rowQuality(pbPath());$('playingQuality').textContent=state.playingQuality.toUpperCase();applyPlaybackAspect();const v=$('player');if(v.canPlayType('application/vnd.apple.mpegurl')){v.addEventListener('loadedmetadata',()=>{if(id===state.generation){try{v.currentTime=p.seek;}catch{}playVideo(v);}},{once:true});v.src=p.url;v.load();}else {await loadHlsLibrary();if(id!==state.generation)return;if(!window.Hls?.isSupported())throw Error('Trình duyệt không hỗ trợ HLS; thử MP4 Range hoặc Blob.');const h=new Hls({startPosition:p.seek,maxBufferLength:90,maxMaxBufferLength:120});state.hls=h;h.on(Hls.Events.ERROR,(_,d)=>{if(d.fatal&&id===state.generation)message('HLS lỗi: '+d.details+' · thử MP4 Range hoặc Blob.');});h.on(Hls.Events.MANIFEST_PARSED,()=>{if(id===state.generation)playVideo(v);});h.loadSource(p.url);h.attachMedia(v);}message(`HLS VOD · ${p.segments.length} segment · ${p.videoOnly?'không có audio':'AAC audio'} · khoảng trống được bỏ qua · ${p.codec}${p.truncated?' · dừng tại điểm đổi codec/audio; chọn thời gian tiếp theo để xem tiếp':''}`);}catch(e){if(id===state.generation)message(e.message);}};
function playSmart(){stopPlayback();const run={cam:$('pbCam').value,end:state.selected+Number($('pbMinutes').value)*60,skip:$('skipGaps').checked,step:null,busy:false};state.smart=run;return smartLoad(run,state.selected);}
async function smartLoad(run,at){if(state.smart!==run)return;if(at>=run.end-.001){stopPlayback();message('Auto: hết khoảng phát đã chọn.');return;}stopPlayback(false);run.step=null;run.busy=true;state.abort=new AbortController();const id=state.generation,signal=state.abort.signal;message('Auto: đang tìm bản ghi tốt nhất…');try{const p=await api('smart/step',{camera:run.cam,start:iso(at),end:iso(run.end),skip:run.skip},signal);if(id!==state.generation||state.smart!==run)return;if(p.done){stopPlayback();message('Auto: không có bản ghi tiếp theo hoặc gặp khoảng trống.');return;}if(!(p.end>at)||!(p.cut>p.seek))throw Error('Auto: khoảng phát không hợp lệ');state.playlist=p;state.playingQuality=p.quality.toLowerCase();$('playingQuality').textContent='AUTO → '+p.quality;applyPlaybackAspect();const v=$('player');const ready=()=>{if(id!==state.generation||state.smart!==run)return;run.step=p;run.busy=false;playVideo(v);};if(v.canPlayType('application/vnd.apple.mpegurl')){v.addEventListener('loadedmetadata',()=>{if(id===state.generation){try{v.currentTime=p.seek;}catch{}ready();}},{once:true,signal});v.src=p.url;v.load();}else{await loadHlsLibrary(p.path);if(id!==state.generation)return;if(!window.Hls?.isSupported())throw Error('Trình duyệt không hỗ trợ HLS. Thử MP4 Range.');const h=new Hls({startPosition:p.seek,maxBufferLength:30,maxMaxBufferLength:45});state.hls=h;h.on(Hls.Events.ERROR,(_,d)=>{if(d.fatal&&id===state.generation){stopPlayback();message('Auto HLS lỗi: '+d.details+' · chọn lại mốc hoặc MP4 Range.');}});h.on(Hls.Events.MANIFEST_PARSED,ready);h.loadSource(p.url);h.attachMedia(v);}message(`Auto → ${p.quality} · ${p.codec} · ${p.videoOnly?'không audio':'AAC audio'}${p.skipped>0?' · bỏ qua '+p.skipped.toFixed(1)+'s':''}`);}catch(e){if(id===state.generation){stopPlayback();message('Auto: '+e.message);}}}
function smartAdvance(ended=false){const run=state.smart,p=run?.step;if(!run||run.busy||!p)return;const t=$('player').currentTime;if(!ended&&t+0.02<p.cut)return;run.busy=true;run.step=null;$('player').pause();smartLoad(run,p.next??p.end);}
$('player').addEventListener('ended',()=>smartAdvance(true));
$('player').addEventListener('timeupdate',()=>smartAdvance());
$('playFile').onclick=()=>{const r=chosenFile();if(!r){message('Không tìm thấy file hoàn thành trong khung giờ.');return;}if(r.remote)return playArchive(r);const {id}=startPlayback();state.playingQuality=r.quality;$('playingQuality').textContent=r.quality.toUpperCase();applyPlaybackAspect();state.playlist={segments:[{start:r.start,offset:0,duration:r.duration}]};const v=$('player');v.addEventListener('loadedmetadata',()=>{if(id===state.generation){try{v.currentTime=Math.max(0,Math.min(v.duration-.1,state.selected-r.start));}catch{}playVideo(v);}},{once:true});if(archiveSource.value==='auto'&&r.copies?.length)v.addEventListener('error',()=>{if(id===state.generation)playArchive(r);},{once:true,signal:state.abort.signal});v.src='/nvr/file/'+r.id;v.load();message('MP4 Range · phát file gốc một segment (có audio nếu bản ghi có).');};
$('playBlob').onclick=async()=>{const remote=chosenFile();if(remote?.remote)return playArchive(remote);if(archiveSource.value!=='auto'&&archiveSource.value!=='local')return;if(cameraInfo($('pbCam').value)?.archived){message('Camera archived: dùng HLS hoặc MP4 Range.');return;}const r=chosenFile();if(!r){message('Không có file hoàn thành trong khung giờ.');return;}const {id,signal}=startPlayback();state.playingQuality=r.quality;$('playingQuality').textContent=r.quality.toUpperCase();applyPlaybackAspect();const controller=state.abort;const start=Math.max(r.start,state.selected);const params=new URLSearchParams({path:r.path,start:iso(start),duration:'60',format:'mp4'});message('Đang tải clip tương thích…');try{const response=await fetch('/api/get?'+params,{signal,cache:'no-store'});if(!response.ok)throw Error('HTTP '+response.status);const reader=response.body.getReader(),chunks=[];let size=0;while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>32*1024**2){controller.abort();throw Error('Clip vượt 32 MiB. Dùng MP4 Range hoặc HLS.');}chunks.push(value);}if(id!==state.generation)return;state.blob=URL.createObjectURL(new Blob(chunks,{type:'video/mp4'}));state.playlist={segments:[{start,offset:0,duration:60}]};$('player').src=state.blob;$('player').load();playVideo($('player'));message('Blob · tối đa 1 phút.');}catch(e){if(id===state.generation)message(e.message);}};
$('stopPlayback').onclick=stopPlayback;$('player').addEventListener('error',()=>{if(state.smart&&($('player').getAttribute('src')||state.hls)){stopPlayback();message('Auto: lỗi phát video; chọn lại mốc hoặc MP4 Range.');return;}if($('player').getAttribute('src')||state.hls)message(`Video error ${$('player').error?.code||''}. Thử phương thức khác hoặc tải file gốc.`);});$('player').addEventListener('timeupdate',()=>{const t=$('player').currentTime;const list=state.playlist?.segments||[];const r=[...list].reverse().find(x=>t>=x.offset);if(r){const at=r.start+Math.min(r.duration,Math.max(0,t-r.offset));$('playingTime').textContent='Đang phát: '+wall(at);if(at>=state.windowStart&&at<state.windowEnd)$('cursor').style.left=percent(at-state.windowStart,state.windowEnd-state.windowStart)+'%';}});
window.addEventListener('pagehide',()=>{if(audioRelay){const r=audioRelay;clearInterval(r.timer);audioRelay=null;fetch('/nvr/audio/stop',{method:'POST',headers:{'Content-Type':'application/json','X-NVR-Action':'1'},body:JSON.stringify({token:r.token}),keepalive:true}).catch(()=>{});}audioGeneration++;audioBusy=false;audioFrame=null;clearRtc();$('liveGrid').replaceChildren();stopPlayback();});window.addEventListener('pageshow',e=>{if(e.persisted&&state.tab==='live')renderLive();});

let uiConfigSignature=null;
function relativeAge(ts){
 if(!Number.isFinite(ts))return '—';
 const sec=Math.max(0,Math.floor(Date.now()/1000-ts));
 if(sec<60)return sec+' giây';
 const min=Math.floor(sec/60);
 if(min<60)return min+' phút';
 const hr=Math.floor(min/60);
 if(hr<48)return hr+' giờ';
 return Math.floor(hr/24)+' ngày';
}
function modeDisplay(c){
 if(c.archived)return ['ARCHIVED','warn'];
 const m=c.managed||'YAML';
 const map={OFF:['OFF',''],SD:['SD liên tục','ok'],HD:['HD liên tục','ok'],BOTH:['SD + HD','ok'],EVENT_SD:['Event SD','ok'],EVENT_HD:['Event HD','ok'],SD_EVENT_HD:['SD + Event HD','ok'],YAML:['YAML','']};
 return map[m]||[m,'ok'];
}
function closeRowMenus(){
 openRowMenuId=null;
 positionOpenRowMenu=null;
 document.querySelectorAll('.cam-menu-panel').forEach(p=>{p.hidden=true;});
 document.querySelectorAll('.cam-menu-btn').forEach(b=>b.setAttribute('aria-expanded','false'));
}
if(!window._camMenuWired){
 window._camMenuWired=true;
 document.addEventListener('click',e=>{if(!e.target.closest('.cam-menu-btn,.cam-menu-panel'))closeRowMenus();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closeRowMenus();});
 const position=()=>positionOpenRowMenu?.();
 window.addEventListener('resize',position);
 window.addEventListener('scroll',position,true);
}
function rowMenu(parent,kind,id){
 const key=kind+':'+id;
 const menuBtn=document.createElement('button');
 menuBtn.type='button';menuBtn.className='icon-btn btn-sm cam-menu-btn';
 menuBtn.setAttribute('data-'+(kind==='camera'?'cam':kind)+'-menu',id);
 const label=kind==='archive'?'Tùy chọn đích':kind==='history'?'Tùy chọn lịch sử':'Tùy chọn';
 menuBtn.title=label;menuBtn.setAttribute('aria-label',label);menuBtn.setAttribute('aria-expanded','false');
 menuBtn.innerHTML='<svg aria-hidden="true" class="ui-icon i-sm" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24"><circle cx="6" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="18" cy="12" r="1"/></svg>';
 const panel=document.createElement('div');
 panel.className='cam-menu-panel';panel.hidden=true;
 const item=(label,run,action,danger=false)=>(danger?dangerButton:button)(label,()=>{
  closeRowMenus();
  menuBtn.focus({preventScroll:true});
  return run();
 },action);
 const positionMenu=()=>{
  const r=menuBtn.getBoundingClientRect();
  if(!menuBtn.isConnected||r.bottom<=0||r.top>=innerHeight){closeRowMenus();return;}
  panel.hidden=false;
  const ph=panel.offsetHeight||180;
  const top=(r.bottom+4+ph>window.innerHeight-12)?Math.max(12,r.top-ph-4):(r.bottom+4);
  panel.style.top=top+'px';
  panel.style.right=Math.max(8,window.innerWidth-r.right)+'px';
  menuBtn.setAttribute('aria-expanded','true');
  openRowMenuId=key;
  positionOpenRowMenu=positionMenu;
 };
 menuBtn.onclick=e=>{
  e.stopPropagation();
  const wasOpen=!panel.hidden;
  closeRowMenus();
  if(!wasOpen)positionMenu();
 };
 parent.append(menuBtn,panel);
 return {panel,item,restore:reopen=>{if(reopen===key)positionMenu();}};
}
function renderConfig(s){
 const sig=JSON.stringify(s.cameras.map(c=>{const ev=s.events?.cameras?.[c.name];return [c.name,c.label,c.channel,c.hasHD,c.archived,c.dynamic,c.managed,effectiveAspect(c.name,'sd'),effectiveAspect(c.name,'hd'),Boolean(s.events?.mapping?.[c.name]),ev?.sourceName,ev?.connected,ev?.active,ev?.phase,ev?.lastMotion,ev?.health?.state,c.streams.map(x=>[x.path,x.state,x.record,x.online,x.recent,x.tracks])];}));
 if(sig===uiConfigSignature)return;
 const reopen=openRowMenuId?.startsWith('camera:')?openRowMenuId:null;
 uiConfigSignature=sig;
 if(reopen)closeRowMenus();
 $('configRows').replaceChildren();
 for(const c of s.cameras){
  const tr=document.createElement('tr');
  const idTd=cell(tr,'');
  const dot=cameraDot(c);
  const idTxt=document.createElement('span');idTxt.className='mono';idTxt.textContent=c.name;
  idTd.append(dot,' ',idTxt);
  cell(tr,c.label);
  const chTd=cell(tr,String(c.channel??'—'));chTd.className='num';
  const codecTd=cell(tr,'—');codecTd.className='muted';
  cell(tr,pill(...modeDisplay(c)));
  const e=s.events?.cameras?.[c.name];
  const evText=(e?.sourceName||'—')+' · '+eventText(c,e)+(e?.lastMotion?' · VMD '+wall(e.lastMotion):'');
  const evTd=cell(tr,evText);evTd.className='muted';evTd.style.fontSize='12px';evTd.style.whiteSpace='normal';evTd.style.maxWidth='230px';

  const actTd=cell(tr,'');actTd.style.textAlign='right';
  const {panel,item,restore}=rowMenu(actTd,'camera',c.name);
  if(c.dynamic){
   if(!c.archived){
    panel.append(item('Sửa camera',()=>openEdit(c)));
    const sep=document.createElement('hr');sep.className='cam-menu-sep';panel.append(sep);
    panel.append(item('Lưu trữ camera',()=>archive(c,'ARCHIVE'),'archive:'+c.name));
    panel.append(item('Xóa…',()=>notice('Archive camera trước, sau đó chọn Delete Camera để xóa vĩnh viễn.'),undefined,true));
   }else{
    panel.append(item('Khôi phục',()=>archive(c,'RESTORE'),'restore:'+c.name));
    panel.append(item('Delete Camera',()=>deleteCamera(c),'delete:'+c.name,true));
   }
  }else{
   const legacy=document.createElement('div');legacy.className='muted';legacy.style.padding='4px 10px';legacy.textContent='Legacy — migrate trước';
   panel.append(legacy,item('Sửa camera',()=>openEdit(c)));
  }
  $('configRows').append(tr);
  restore(reopen);

  const configured=c.hasHD?c.streams.slice(0,2):c.streams.slice(0,1);
  configured.forEach((x,idx)=>{
   if(!x)return;
   const sub=document.createElement('tr');
   sub.className='stream-child'+(idx===configured.length-1?' tree-last':'');
   const pathTd=cell(sub,'');pathTd.className='tree-cell';
   const pTxt=document.createElement('span');pTxt.className='mono';pTxt.textContent=x.path;
   pathTd.append(streamDot(x),' ',pTxt);
   const qBadge=document.createElement('span');qBadge.className='seg-stream '+(idx===1?'hd':'sd');
   const qIc=document.createElement('i');qIc.className='seg-stream-icon';qIc.setAttribute('aria-hidden','true');
   const qTxt=document.createElement('span');qTxt.textContent=idx===1?'HD':'SD';
   qBadge.append(qIc,qTxt);
   cell(sub,qBadge);
   cell(sub,'');
   const codecs=(x.tracks||[]).map(t=>typeof t==='string'?t:t.codec||'track').join(', ')||'—';
   const cTd=cell(sub,codecs);cTd.className='mono';cTd.style.fontSize='11.5px';
   cell(sub,recState(x));
   cell(sub,'');
   const sActTd=cell(sub,'');sActTd.style.textAlign='right';
   if(!c.archived&&x.state!=='UNAVAILABLE'){
    const acts=document.createElement('span');acts.className='stream-inline-actions';
    acts.append(reconnectButton(x.path,true),cameraLogButton(x.path,true));
    sActTd.append(acts);
   }
   $('configRows').append(sub);
  });
 }
}
let editCameraId=null,editOrig=null;
function editModeChoices(c,hasHD){
 const mapped=Boolean(state.status?.events?.mapping?.[c.name]||['EVENT_SD','EVENT_HD','SD_EVENT_HD'].includes(c.managed));
 return [
  ...(c.dynamic?[]:[['YAML','Follow YAML']]),
  ['OFF','OFF'],
  ['SD','SD liên tục'],
  ...(hasHD?[['HD','HD liên tục'],['BOTH','SD + HD']]:[]),
  ...(mapped?[['EVENT_SD','Event SD'],...(hasHD?[['EVENT_HD','Event HD'],['SD_EVENT_HD','SD + Event HD']]:[])]:[]),
 ];
}
function syncEditHdControls(){
 if(!editOrig)return;
 const hasHD=Boolean(editOrig.hasHD||$('editHD').value.trim());
 const cur=$('editMode').value;
 $('editMode').replaceChildren();
 addOptions($('editMode'),editModeChoices(editOrig.cameraObj,hasHD));
 $('editMode').value=[...$('editMode').options].some(o=>o.value===cur)?cur:(editOrig.mode||'OFF');
 $('editTestHD').disabled=!editOrig.hasHD||editOrig.archived;
}
async function loadEditDetails(interactive){
 if(!editOrig||!editOrig.dynamic||editOrig.detailsLoaded)return true;
 if(interactive&&!await adminPassword())return false;
 if(!interactive&&$('adminSession').dataset.active!=='1')return false;
 const targetId=editOrig.camera;
 try{
  const d=await api('cameras/details',{camera:targetId});
  if(!editOrig||editOrig.camera!==targetId)return false;
  editOrig.detailsLoaded=true;
  editOrig.sd=d.sd||'';
  editOrig.hd=d.hd||'';
  if(!$('editSD').value)$('editSD').value=editOrig.sd;
  if(!$('editHD').value)$('editHD').value=editOrig.hd;
  return true;
 }catch(e){
  if(interactive)notice(e.message,true);
  return false;
 }
}
async function toggleEditUrl(btn,input,showLbl,hideLbl){
 const showing=input.type==='password';
 if(showing&&editOrig?.dynamic&&!editOrig.detailsLoaded){
  if(!await loadEditDetails(true))return;
 }
 setEyeToggle(btn,input,showing,showLbl,hideLbl);
}
$('editSdReveal').onclick=()=>toggleEditUrl($('editSdReveal'),$('editSD'),'Hiện RTSP SD','Ẩn RTSP SD');
$('editHdReveal').onclick=()=>toggleEditUrl($('editHdReveal'),$('editHD'),'Hiện RTSP HD','Ẩn RTSP HD');
$('editHD').addEventListener('input',syncEditHdControls);
async function runEditTest(quality){
 if(!editOrig)return null;
 const out=$('editTestResult');
 if(out){out.hidden=false;out.textContent=uiTranslate('Đang kiểm tra {0} (tối đa 25s)...',editOrig.camera+' '+quality.toUpperCase());}
 const msg=await testSaved(editOrig.cameraObj,quality);
 if(out&&msg){out.hidden=false;out.textContent=msg;}
}
$('editTestSD').onclick=()=>runEditTest('sd');
$('editTestHD').onclick=()=>runEditTest('hd');
uiWrap($('editTestSD'),'static:editTestSD');
uiWrap($('editTestHD'),'static:editTestHD');
function openEdit(c){
 editCameraId=c.name;
 const curMode=c.managed||(c.dynamic?'OFF':'YAML');
 editOrig={camera:c.name,cameraObj:c,dynamic:Boolean(c.dynamic),archived:Boolean(c.archived),label:c.label,channel:String(c.channel??''),mode:curMode,aspectSD:c.aspectRatioSD||'inherit',aspectHD:c.aspectRatioHD||'inherit',hasHD:Boolean(c.hasHD),detailsLoaded:false,sd:'',hd:''};
 $('editId').textContent=c.name;
 $('editLabel').value=c.label;
 $('editChannel').value=c.channel;
 $('editSD').value='';$('editHD').value='';
 $('editSD').placeholder=c.dynamic?uiTranslate('Đã lưu RTSP — bấm mắt để xem'):'Legacy YAML';
 $('editHD').placeholder=c.dynamic?(c.hasHD?uiTranslate('Đã lưu RTSP — bấm mắt để xem'):'rtsp://...'):'Legacy YAML';
 setEyeToggle($('editSdReveal'),$('editSD'),false,'Hiện RTSP SD','Ẩn RTSP SD');
 setEyeToggle($('editHdReveal'),$('editHD'),false,'Hiện RTSP HD','Ẩn RTSP HD');
 $('editAspectSD').value=c.aspectRatioSD||'inherit';
 $('editAspectHD').value=c.aspectRatioHD||'inherit';
 $('editMode').replaceChildren();
 addOptions($('editMode'),editModeChoices(c,Boolean(c.hasHD)));
 $('editMode').value=[...$('editMode').options].some(o=>o.value===curMode)?curMode:'OFF';
 $('editMode').disabled=Boolean(c.archived);
 for(const id of ['editLabel','editChannel','editSD','editHD','editAspectSD','editAspectHD','editSdReveal','editHdReveal'])$(id).disabled=!c.dynamic||Boolean(c.archived);
 $('editTestSD').disabled=Boolean(c.archived);
 $('editTestHD').disabled=!c.hasHD||Boolean(c.archived);
 if($('editTestResult')){$('editTestResult').hidden=true;$('editTestResult').textContent='';}
 $('editCamDialog')?.showModal();
 if(c.dynamic&&$('adminSession').dataset.active==='1')loadEditDetails(false);
}
function closeEdit(){
 editCameraId=null;editOrig=null;
 $('editSD').value='';$('editHD').value='';
 setEyeToggle($('editSdReveal'),$('editSD'),false,'Hiện RTSP SD','Ẩn RTSP SD');
 setEyeToggle($('editHdReveal'),$('editHD'),false,'Hiện RTSP HD','Ẩn RTSP HD');
 if($('editTestResult')){$('editTestResult').hidden=true;$('editTestResult').textContent='';}
 $('editCamDialog')?.close();
}
$('cancelEdit').onclick=closeEdit;
$('editCamDialog')?.addEventListener('close',()=>{
 editCameraId=null;editOrig=null;
 $('editSD').value='';$('editHD').value='';
 setEyeToggle($('editSdReveal'),$('editSD'),false,'Hiện RTSP SD','Ẩn RTSP SD');
 setEyeToggle($('editHdReveal'),$('editHD'),false,'Hiện RTSP HD','Ẩn RTSP HD');
});
$('saveEdit').onclick=async()=>{
 if(!editCameraId||!editOrig)return;
 const orig=editOrig;
 const label=$('editLabel').value,channel=$('editChannel').value;
 const aspectSD=$('editAspectSD').value,aspectHD=$('editAspectHD').value;
 const sdRaw=$('editSD').value,hdRaw=$('editHD').value;
 const sdChanged=orig.dynamic&&(orig.detailsLoaded?sdRaw!==orig.sd:Boolean(sdRaw));
 const hdChanged=orig.dynamic&&(orig.detailsLoaded?hdRaw!==orig.hd:Boolean(hdRaw));
 const metaChanged=orig.dynamic&&(label.trim()!==orig.label||channel.trim()!==orig.channel||sdChanged||hdChanged||aspectSD!==orig.aspectSD||aspectHD!==orig.aspectHD);
 const newMode=$('editMode').value,modeChanged=newMode!==orig.mode;
 if(!metaChanged&&!modeChanged){closeEdit();notice('Không thay đổi.');return;}
 const hdMode=['HD','BOTH','EVENT_HD','SD_EVENT_HD'].includes(newMode);
 const msg=modeChanged
  ?`${orig.camera.toUpperCase()}: ${newMode}. ${hdMode?'HD làm tăng băng thông và dung lượng. ':''}Lưu thay đổi camera?`
  :'Lưu thay đổi? Đổi URL có thể reconnect camera, video cũ giữ nguyên ID.';
 if(!uiConfirm(msg))return;
 const password=await adminPassword();if(!password)return;
 try{
  let pending=false;
  if(metaChanged){
   const r=await api('cameras/edit',{camera:orig.camera,label,channel,sd:sdChanged?sdRaw:'',hd:hdChanged?hdRaw:'',aspectRatioSD:aspectSD,aspectRatioHD:aspectHD,confirm:'EDIT',adminPassword:password});
   pending=pending||Boolean(r.pending);
  }
  if(modeChanged){
   await api('mode',{camera:orig.camera,mode:newMode,confirm:'APPLY',acceptHD:hdMode,adminPassword:password});
  }
  closeEdit();
  notice(pending?'Đã lưu; chờ MediaMTX đồng bộ.':'Đã cập nhật camera.');
  await refreshStatus();
 }catch(e){notice(e.message,true);}
};
async function archive(c,action){if(!uiConfirm(action==='ARCHIVE'?'Archive '+c.label+'? Dừng ghi/live; giữ video cũ, quota vẫn áp dụng.':'Restore '+c.label+' ở OFF?'))return;const password=await adminPassword();if(!password)return;try{const r=await api('cameras/archive',{camera:c.name,confirm:action,adminPassword:password});notice(action+' '+c.name+(r.pending?' · Chờ MediaMTX đồng bộ.':' · OK'));await refreshStatus();}catch(e){notice(e.message,true);}}
async function deleteCamera(c){if(!uiConfirm('Xóa vĩnh viễn '+c.label+' khỏi registry? Nếu muốn giữ video, hãy giữ camera ở Archive.'))return;const erase=uiConfirm('XÓA TOÀN BỘ video của '+c.label+'? OK = cho phép xóa video; Cancel = chỉ xóa camera nếu không còn video.');if(uiPrompt('Nhập DELETE CAMERA để xác nhận:')!=='DELETE CAMERA')return;const admin=await adminPassword();if(!admin)return;try{const r=await api('cameras/delete',{camera:c.name,confirm:'DELETE CAMERA',deleteRecordings:erase,adminPassword:admin});notice(`Đã xóa ${c.name} · ${r.deletedFiles} file video.`);await refreshStatus();}catch(e){notice(e.message,true);}}
async function copyTemplate(quality){const channel=$('newChannel').value.trim()||'1';if(!/^\d+$/.test(channel)||Number(channel)<1||Number(channel)>64){notice('Kênh Hikvision phải từ 1–64.',true);return;}const url=`rtsp://USERNAME:PASSWORD@HOST:554/Streaming/Channels/${Number(channel)*100+(quality==='sd'?2:1)}`;try{if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(url);else{const t=document.createElement('textarea');t.value=url;t.style.position='fixed';t.style.opacity='0';document.body.append(t);t.select();const ok=document.execCommand('copy');t.remove();if(!ok)throw Error('copy');}notice('Đã copy URL mẫu '+quality.toUpperCase()+' (không chứa mật khẩu thật).');}catch{uiPrompt('Copy URL mẫu '+quality.toUpperCase()+':',url);}}
$('copySD').onclick=()=>copyTemplate('sd');$('copyHD').onclick=()=>copyTemplate('hd');
async function testSaved(c,quality){const password=await adminPassword();if(!password)return null;notice('Đang kiểm tra '+c.name+' '+quality.toUpperCase()+' (tối đa 25s)...');try{const r=await api('cameras/test',{camera:c.name,quality,adminPassword:password});const v=r.video;const summary=`${c.name} ${quality.toUpperCase()}: ${v.codec_name} · ${v.width} × ${v.height} · FPS ${v.r_frame_rate} · SAR ${v.sample_aspect_ratio||'N/A'} · DAR ${v.display_aspect_ratio||'N/A'} · Audio ${r.audio?.length?r.audio.map(a=>a.codec_name+' '+(a.sample_rate||'?')+' Hz').join(', '):'Không có track audio'}`;notice(summary);return summary;}catch(e){notice(e.message,true);return e.message;}}
$('exportConfig').onclick=async()=>{
 const field=$('backupPassword'),password=field.value;
 if(password&&password.length<12){notice('Mật khẩu backup tối thiểu 12 ký tự.',true);field.focus();return;}
 if(!password&&!uiConfirm('Xuất backup không mã hóa? File có thể chứa mật khẩu camera, thông tin tích hợp và token.'))return;
 if(!await adminPassword())return;
 try{
  const payload={backupPassword:password};
  if(!password)payload.confirm='EXPORT UNENCRYPTED';
  const backup=await api('config/export',payload);
  const unencrypted=backup.format==='mini-nvr-unencrypted-v1';
  const url=URL.createObjectURL(new Blob([JSON.stringify(backup)],{type:'application/json'}));
  const link=document.createElement('a');
  link.href=url;link.download='mini-nvr-'+new Date().toISOString().slice(0,10)+(unencrypted?'-unencrypted':'')+'.nvrbackup';
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
  field.value='';
  notice(unencrypted?'Đã xuất backup không mã hóa. Giữ file ở nơi riêng tư.':'Backup đã được mã hóa. Lưu file và mật khẩu ở hai nơi an toàn.');
 }catch(error){notice(error.message,true);}
};
$('importConfig').onclick=()=>{$('importFile').value='';$('importFile').click();};
$('importFile').onchange=async()=>{
 const file=$('importFile').files[0],pass=$('backupPassword').value;
 if(!file)return;
 if(file.size>500000){$('importFile').value='';notice('Chọn file backup dưới 500 KB.',true);return;}
 try{
  const backup=JSON.parse(await file.text());
  if(backup?.format==='mini-nvr-encrypted-v1'&&pass.length<12){
   notice('Nhập mật khẩu để mở backup đã mã hóa.',true);$('backupPassword').focus();return;
  }
  if(!uiConfirm('RESTORE cấu hình? Có thể bật ghi HD, thay đổi mode và quota. Chỉ merge ID cùng nguồn; dùng registry trống cho host mới.'))return;
  if(!await adminPassword())return;
  const r=await api('config/import',{backup,backupPassword:pass,confirm:'RESTORE'});
  $('backupPassword').value='';$('importFile').value='';
  quotaInitialized=false;$('quotaRows').replaceChildren();
  if(r.archiveDestinationsRestored)clearArchiveDrafts();
  if(r.mqttDiscoveryRestored)clearMqttForm();
  const skipped=(r.eventSourcesSkipped||0)+(r.archiveDestinationsSkipped||0)+(r.notificationsSkipped||0)+
   (r.retentionSkipped||0)+Number(Boolean(r.mqttDiscoverySkipped))+Number(Boolean(r.eventGallerySkipped));
  const messages=[
   "Đã khôi phục "+r.count+" camera, "+(r.eventSourcesRestored||0)+" nguồn sự kiện (tạm tắt), "+
    (r.archiveDestinationsRestored||0)+" đích sao lưu, "+(r.notificationsRestored||0)+" đích thông báo và "+(r.retentionRestored||0)+" quy tắc retention.",
   r.mqttDiscoveryRestored?'MQTT Discovery đã khôi phục ở trạng thái tắt.':'',
   r.eventGalleryRestored?'Cấu hình ảnh sự kiện đã khôi phục.':'',
   skipped?"Bỏ qua "+skipped+" mục tích hợp đã có cấu hình trên host đích.":"",
   r.pending?'Chờ đồng bộ.':''
  ];
  notice(messages.filter(Boolean).map(uiTranslate).join(' '));
  await refreshStatus();
 }catch(e){notice(e.message,true);}
};
$('changeViewer').onclick=async()=>{
 const field=$('newViewerPassword'),password=field.value;
 if(!password&&!uiConfirm('Để trống mật khẩu Viewer?'))return;
 if(!await adminPassword())return;
 try{
  await api('config/viewer-password',{newPassword:password});
  field.value='';
  notice('Đã lưu mật khẩu Viewer.');
 }catch(error){notice(error.message,true);}
};
uiWrap($('changeViewer'),'static:changeViewer');
$('changeAdmin').onclick=async()=>{const p=$('newAdminPassword').value;if(!p||p!==$('confirmAdminPassword').value){notice('Nhập mật khẩu mới và nhập lại đúng.',true);return;}const old=await adminPassword();if(!old)return;try{await api('config/password',{newPassword:p,confirm:'CHANGE',adminPassword:old});await sessionStatus();notice('Đã đổi mật khẩu quản trị. Các phiên Admin cũ đã bị khóa.');}catch(e){notice(e.message,true);}finally{$('newAdminPassword').value='';$('confirmAdminPassword').value='';}};


// Service maintenance: one request, no automatic retry; poll safe persistent job
// status even when backend restarts and loses the Admin session.
let serviceJobData=null,serviceBusy=false,serviceReading=false,serviceReachable=false;
const servicePending=j=>['queued','running','unknown'].includes(j?.state);
async function serviceApi(path,body){const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),12000);try{return await api(path,body,controller.signal);}finally{clearTimeout(timer);}}
function serviceBlockReason(){
 if(!serviceReachable)return 'Chưa đọc được trạng thái bảo trì.';
 if(serviceJobData?.state==='unknown')return 'Tác vụ trước chưa rõ kết quả. Kiểm tra log bảo trì trước khi thử lại.';
 if(serviceBusy||servicePending(serviceJobData))return 'Đang xử lý yêu cầu bảo trì.';
 const remaining=serviceJobData?.cooldownSeconds;
 return remaining>0?`Đang chờ hết thời gian bảo trì: còn ${remaining} giây.`:'';
}
function drawServiceJob(){
 const j=serviceJobData,reason=serviceBlockReason();
 $('viewerPasswordSettings').hidden=!(serviceReachable&&j?.viewerPasswordEditable);
 $('restartBackend').disabled=!!reason;$('restartMediaMTX').disabled=!!reason;
 const messageBox=$('serviceBlockReason');
 messageBox.textContent=reason;messageBox.hidden=!reason;
 $('serviceAcknowledge').hidden=!(serviceReachable&&j?.canAcknowledge);
 $('serviceAcknowledge').disabled=serviceBusy;
 $('serviceBackendVersion').textContent=(serviceReachable&&j?.backendVersion)||'—';
 $('serviceMtxVersion').textContent=(serviceReachable&&j?.mediamtxVersion)||'—';
 const backend=$('serviceBackendState'),mtx=$('serviceMtxState');backend.textContent=serviceReachable?'Online':'Chưa phản hồi';backend.className='pill '+(serviceReachable?'ok':'bad');
 const m=state.status?.api;mtx.textContent=m===true?'API online':m===false?'API offline':'Chưa xác định';mtx.className='pill '+(m===true?'ok':m===false?'bad':'');
 const names={backend:'Backend',mediamtx:'MediaMTX'},states={queued:'Đã tiếp nhận',running:'Đang xử lý',succeeded:'Thành công',failed:'Chưa thành công',unknown:'Chưa xác định',acknowledged:'Đã kiểm tra',idle:'Sẵn sàng'};
 const output=$('serviceJobStatus');
 if(j&&j.state!=='idle'){
  output.replaceChildren(names[j.target]||'Dịch vụ',' · ',states[j.state]||'Chưa xác định');
  if(j.message)output.append(' — ',j.message);
 }else{
  output.textContent=reason?'':'Sẵn sàng. Chọn dịch vụ cần khởi động lại.';
 }
 $('serviceJobStatus').dataset.state=j?.state||'idle';
}
async function refreshServiceJob(){if(serviceReading)return;serviceReading=true;try{const j=await serviceApi('system/services');if(!['idle','queued','running','succeeded','failed','unknown','acknowledged'].includes(j.state))throw Error('API bảo trì không hỗ trợ');serviceJobData=j;serviceReachable=true;}catch{serviceReachable=false;}finally{serviceReading=false;drawServiceJob();}}
async function restartService(target){
 if(serviceBlockReason())return;
 serviceBusy=true;drawServiceJob();
 try{
  const label=target==='backend'?'Backend':'MediaMTX';
  if(!uiConfirm(target==='backend'?'Restart Backend? Event Engine, Playback và phiên Admin sẽ gián đoạn. Video đã lưu không bị chủ động xóa.':'Restart MediaMTX? TẤT CẢ camera Live View và Recording sẽ gián đoạn. Kiểm tra mount trước khi restart.'))return;
  const admin=await adminPassword();if(!admin)return;
  const previousId=serviceJobData?.id;let acceptedId=null;
  try{const j=await serviceApi('system/restart',{target,confirm:'RESTART '+target.toUpperCase()});if(!j.id||j.target!==target)throw Error('Không xác nhận được yêu cầu');serviceJobData=j;acceptedId=j.id;drawServiceJob();notice('Đã tiếp nhận restart '+label+'; đang chờ dịch vụ phục hồi.');}
  catch(e){
   notice(e.message+' · Không gửi lại tự động; kiểm tra trạng thái tác vụ.',true);
   if([400,403,409].includes(e.status)){await refreshServiceJob();return;}
  }
  const until=Date.now()+240000;
  // No repeated POST even if transport dropped. In the ambiguous response case,
  // adopt only a new job of the requested target, never a previous success.
  while(Date.now()<until){await refreshServiceJob();const j=serviceJobData;
   if(!acceptedId&&j?.id&&j.id!==previousId&&j.target===target)acceptedId=j.id;
   if(acceptedId&&j?.id===acceptedId&&!['queued','running'].includes(j.state)){
    notice(j.message||j.state,j.state!=='succeeded');if(target==='backend'&&j.state==='succeeded')await sessionStatus();await refreshStatus();return;
   }
   if(!acceptedId&&serviceReachable&&Date.now()>=until-225000&&!servicePending(j)){notice('Không xác nhận được restart '+label+'; kiểm tra qua SSH trước khi thử lại.',true);return;}
   await new Promise(resolve=>setTimeout(resolve,3000));
  }
  notice('Hết thời gian theo dõi restart '+label+'; kiểm tra qua SSH. Không tự gửi lại.',true);
 }finally{serviceBusy=false;drawServiceJob();}
}
$('checkNewVersion').onclick=async()=>{
 const button=$('checkNewVersion'),result=$('versionCheckResult');
 button.disabled=true;result.hidden=false;result.textContent='Đang kiểm tra phiên bản…';
 try{
  let update=await serviceApi('system/version',{});
  const deadline=Date.now()+25000;
  while(update.checking&&Date.now()<deadline){
   await new Promise(resolve=>setTimeout(resolve,1000));
   update=await serviceApi('system/version');
  }
  if(update.checking||update.lastCheckOK!==true||!update.latest)throw Error('Version check unavailable');
  renderUpdateNotice(update);
  if(state.status)state.status.update=update;
  result.textContent=update.updateAvailable
   ?(update.platform==='homeassistant'&&update.catalogReady!==true
      ?'Có phiên bản mới '+update.latest+'; App Store chưa sẵn sàng.'
      :'Có phiên bản mới '+update.latest+'.')
   :'Đang dùng phiên bản mới nhất ('+update.current+').';
 }catch{result.textContent='Không kiểm tra được phiên bản. Thử lại sau.';}
 finally{button.disabled=false;}
};
$('serviceAcknowledge').onclick=async()=>{
 const job=serviceJobData;
 if(serviceBusy||!serviceReachable||!job?.canAcknowledge)return;
 serviceBusy=true;drawServiceJob();
 try{
  if(!uiConfirm('Kiểm tra dịch vụ hiện tại và đóng tác vụ trước nếu đã sẵn sàng?') || !await adminPassword())return;
  await serviceApi('system/maintenance/acknowledge',{id:job.id,confirm:'ACKNOWLEDGE MAINTENANCE'});
 }catch(error){notice(error.message,true);}
 finally{await refreshServiceJob();serviceBusy=false;drawServiceJob();}
};
function openServiceControls(headingId,buttonId){
 switchTab('system','systemOverview');
 const heading=$(headingId),button=$(buttonId);
 const target=button.disabled?heading:button;
 target.focus({preventScroll:true});
 heading.closest('.service-row').scrollIntoView({block:'nearest'});
}
$('sbBackend').onclick=()=>openServiceControls('serviceBackendHeading','restartBackend');
$('sbMediaMTX').onclick=()=>openServiceControls('serviceMtxHeading','restartMediaMTX');
$('restartBackend').onclick=()=>restartService('backend');$('restartMediaMTX').onclick=()=>restartService('mediamtx');
uiWrap($('restartBackend'),'service:backend');uiWrap($('restartMediaMTX'),'service:mediamtx');
setInterval(()=>{if(state.tab==='system'&&!serviceBusy)refreshServiceJob();},3000);

// Manual per-path recovery. No automatic POST/reconnect on playback errors.
let reconnectBusy=false;
function reconnectButton(path,compact=false){const b=button('',()=>reconnectStream(path));if(compact)b.append(uiIcon('reconnect'));else b.textContent='Reconnect';uiWrap(b,'stream:reconnect','Reconnect '+path);b.title='Reconnect '+path+' (Admin)';b.setAttribute('aria-label',b.title);return b;}
function cameraLogButton(path,compact=false){const b=button('',()=>openCameraLogs(path));if(compact)b.append(uiIcon('logs'));else b.textContent='Logs';b.title='Logs '+path;b.setAttribute('aria-label',b.title);return b;}
async function reconnectStream(path){if(reconnectBusy)return;reconnectBusy=true;try{if(!uiConfirm('Reconnect '+path+'? Live View / ghi hình của stream này có thể gián đoạn ngắn. Không đổi Recording Mode. Tiếp tục?'))return;if(!await adminPassword())return;const j=await api('cameras/reconnect',{path,confirm:'RECONNECT '+path});if(j.path!==path||!['online','ondemand','unverified'].includes(j.state))throw Error('Không xác nhận được kết quả reconnect');notice(path+' · '+j.message,j.state==='unverified');
 if(j.state!=='unverified'&&state.tab==='live'){for(const f of $('liveGrid').querySelectorAll('iframe')){if(f.dataset.camera+(f.dataset.quality==='hd'?'hd':'')!==path)continue;stopAudioRelay();setLiveSource(f,`/live/${path}/?autoplay=true&muted=true`);}}
 await refreshStatus();}catch(e){notice(path+' · '+e.message+' · Không tự gửi lại.',true);}finally{reconnectBusy=false;}}
async function openCameraLogs(path){switchTab('system');systemView('systemLogsView');$('logSource').value='mediamtx';$('logMinutes').value='10';$('logLines').value='500';$('logLevel').value='all';$('logSearch').value=path;$('logSource').onchange();await loadLogs(true);}
function matchesLog(line,search){if(!search)return true;if(/^cam[0-9]{2}(?:hd)?$/.test(search))return new RegExp('\\b'+search+'\\b','i').test(line);return line.toLowerCase().includes(search);}
function timestampSummary(snapshot,search){const out=$('timestampSummary');out.hidden=true;out.textContent='';if(!snapshot)return;const sec=snapshot.sections.find(x=>x.source==='mediamtx'&&x.ok);if(!sec)return;let hls=0,late=0,other=0;for(const line of String(sec.text||'').split('\n')){if(!matchesLog(line,search))continue;if(/sample timestamp is impossible to handle/i.test(line))hls++;else if(/received too late, discarding/i.test(line))late++;else if(/DTS is greater than PTS|non.monotonic|timestamp.*(?:error|invalid)/i.test(line))other++;}out.hidden=false;out.dataset.tone=hls||late>=10||other?'warn':'ok';out.textContent=`Timestamp (mẫu log đã tải, có giới hạn): HLS ${hls} · Recorder late ${late} · Other ${other}. ${hls||late>=10||other?'Kiểm tra stream; chỉ reconnect thủ công nếu lỗi kéo dài.':'Không phát hiện cụm lỗi trong mẫu này.'}`;}
const logNames={backend:'Backend',mediamtx:'MediaMTX',webui:'Nginx / Web UI',cron:'Cron / cleanup',kernel:'Kernel / storage',maintenance:'Service restart'};
let logSnapshot=null,logBusy=false,logKey=null,logEpoch=0;
function logParams(){return {source:$('logSource').value,minutes:Number($('logMinutes').value),lines:Number($('logLines').value)};}
function logLevel(line){if(/\b(?:ERR|ERROR|FATAL|CRIT|PANIC)\b|out of memory|DTS is greater|I\/O error/i.test(line))return 'error';if(/\b(?:WAR|WARN|WARNING)\b/i.test(line))return 'warn';if(/\b(?:INF|INFO|NOTICE)\b/i.test(line))return 'info';return 'other';}
function renderLogs(){const out=$('logOutput'),scroll=out.scrollTop,filter=$('logLevel').value,search=$('logSearch').value.toLowerCase().trim();out.replaceChildren();let count=0;timestampSummary(logSnapshot,search);if(!logSnapshot){out.textContent='—';return;}const frag=document.createDocumentFragment();for(const section of logSnapshot.sections){const title=document.createElement('div');title.className='log-heading';title.textContent=(logNames[section.source]||section.source)+(section.ok?'':' · unavailable')+(section.truncated?' · truncated':'');frag.append(title);for(const line of String(section.text||'').split('\n')){if(!line)continue;const level=logLevel(line);if(section.ok&&((filter!=='all'&&filter!==level)||!matchesLog(line,search)))continue;const row=document.createElement('div');row.className='log-line '+(section.ok?level:'error');row.textContent=line;frag.append(row);count++;}}out.append(frag);out.scrollTop=scroll;$('logMeta').textContent=`${wall(logSnapshot.time)} · ${count} dòng hiển thị · ${logSnapshot.minutes} phút · tối đa ${logSnapshot.lines} dòng/nguồn`;}
async function loadLogs(interactive){if(logBusy)return;const params=logParams();if(!interactive&&(!$('logAuto').checked||state.tab!=='system'||document.querySelector('.log-panel').hidden||params.source==='all'||logKey!==JSON.stringify(params)))return;const generation=logEpoch;logBusy=true;$('loadSystemLogs').disabled=true;$('loadSystemLogs').setAttribute('aria-busy','true');$('logMeta').textContent='Đang đọc log…';try{if(interactive){if(!await adminPassword())throw Error('Cần đăng nhập Admin.');}else if($('adminSession').dataset.active!=='1'){ $('logAuto').checked=false;throw Error('Phiên Admin đã hết hạn.'); }const j=await api('system/logs',params);if(!Array.isArray(j.sections))throw Error('API log không hợp lệ');if(generation!==logEpoch||JSON.stringify(params)!==JSON.stringify(logParams())||$('adminSession').dataset.active!=='1')return;logSnapshot=j;logKey=JSON.stringify(params);renderLogs();$('copySystemLogs').disabled=false;$('downloadSystemLogs').disabled=false;}catch(e){if(generation!==logEpoch)return;$('logAuto').checked=false;$('logMeta').textContent='Không đọc được log: '+e.message;logSnapshot=null;logKey=null;timestampSummary(null,'');$('logOutput').textContent='—';$('copySystemLogs').disabled=true;$('downloadSystemLogs').disabled=true;}finally{logBusy=false;$('loadSystemLogs').disabled=false;$('loadSystemLogs').removeAttribute('aria-busy');}}
function systemView(view){
 const valid=['systemOverview','systemLogsView','systemDiagnostics','systemSettings'];
 const selected=valid.includes(view)?view:'systemOverview';
 state.subtabs.system=selected;
 if(state.tab==='system'){try{sessionStorage.setItem('nvr-active-subtab',selected);}catch{}}
 document.querySelectorAll('#system .system-overview').forEach(e=>e.hidden=selected!=='systemOverview');
 document.querySelector('#system .log-panel').hidden=selected!=='systemLogsView';
 $('diagnosticsPanel').hidden=selected!=='systemDiagnostics';
 $('systemSettingsPanel').hidden=selected!=='systemSettings';
 for(const id of valid){
  $(id).classList.toggle('active',id===selected);
  $(id).setAttribute('aria-pressed',String(id===selected));
 }
}
for(const id of ['systemOverview','systemLogsView','systemDiagnostics','systemSettings']) $(id).onclick=()=>systemView(id);
$('runDiagnostics').onclick=async()=>{
    const button=$('runDiagnostics'), status=$('diagnosticsStatus'), output=$('diagnosticsReport');
    button.disabled=true;
    try{
        if(!await adminPassword()) return;
        status.textContent='Đang kiểm tra…';
        output.textContent='';
        const report=await api('system/diagnostics',{});
        if($('adminSession').dataset.active==='1'){
            status.textContent=report.truncated?'Báo cáo chưa đầy đủ (giới hạn dung lượng).\n':'';
            output.textContent=report.text;
        }
    }catch(error){
        status.textContent=error.message;
    }finally{
        button.disabled=false;
    }
};
$('loadSystemLogs').onclick=()=>loadLogs(true);uiWrap($('loadSystemLogs'),'static:logs');for(const id of ['logSearch','logLevel'])$(id).oninput=renderLogs;
for(const id of ['logSource','logMinutes','logLines'])$(id).onchange=()=>{logEpoch++;$('logAuto').checked=false;logSnapshot=null;logKey=null;timestampSummary(null,'');$('logOutput').textContent='—';$('logMeta').textContent='Bấm Đọc log để tải lựa chọn mới.';$('copySystemLogs').disabled=true;$('downloadSystemLogs').disabled=true;};
$('logAuto').onchange=()=>{if($('logAuto').checked&&(!logSnapshot||$('logSource').value==='all')){$('logAuto').checked=false;notice('Đọc một nguồn log trước khi bật Auto refresh.');}};
$('copySystemLogs').onclick=async()=>{try{await navigator.clipboard.writeText($('logOutput').innerText);notice('Đã copy log đang hiển thị.');}catch{notice('Trình duyệt chặn clipboard; dùng Download hoặc chọn văn bản để copy.',true);}};
$('downloadSystemLogs').onclick=()=>{if(!logSnapshot)return;const stamp=vnParts(Date.now()/1000);const a=document.createElement('a'),url=URL.createObjectURL(new Blob([$('logOutput').innerText+'\n'],{type:'text/plain;charset=utf-8'}));a.href=url;a.download='mini-nvr-system-'+stamp.date+'-'+stamp.time.replace(/:/g,'')+'.log';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
setInterval(()=>{if(!document.hidden)loadLogs(false);},15000);
$('adminSession').addEventListener('click',()=>{if($('adminSession').dataset.active==='1'){logEpoch++;$('logAuto').checked=false;logSnapshot=null;logKey=null;timestampSummary(null,'');$('logOutput').textContent='—';$('logMeta').textContent='Đã xóa log khỏi giao diện.';$('copySystemLogs').disabled=true;$('downloadSystemLogs').disabled=true;}});

uiInit();uiInitLanguage();setSelected(state.selected,true);const today=vnParts(Date.now()/1000);$('deleteStart').value=today.date+'T00:00';$('deleteEnd').value=today.date+'T'+today.time.slice(0,5);let resumeTab='live',resumeSub=null;
try{if(performance.getEntriesByType('navigation')[0]?.type==='reload'){resumeTab=sessionStorage.getItem('nvr-active-tab')||'live';resumeSub=sessionStorage.getItem('nvr-active-subtab');}}catch{}
if(['playback','cameras','storage','integrations','system'].includes(resumeTab))switchTab(resumeTab,resumeSub);else renderLive();
$('sbStatusRefresh').onclick=()=>refreshStatus();
refreshStatus();
setInterval(renderStatusCountdown,1000);
setInterval(()=>{if(state.tab==='playback')loadTimeline();},30000);
