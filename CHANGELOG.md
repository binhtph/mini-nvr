# Changelog Mini NVR

Các mục dưới đây ghi thay đổi theo phiên bản. Bằng chứng kiểm thử và phạm vi nghiệm thu được ghi riêng theo môi trường. [TEST-RESULTS.md](TEST-RESULTS.md)

## v3.3.0

- **Trực tiếp / Live View** — Live SD/HD tiếp tục khi kết thúc MOT và POST. Bỏ công tắc Tự giữ kết nối HD. Camera dùng chung nguồn RTSP cho luồng đang xem và ghi, đồng thời nhả nguồn OnDemand sau khi người xem cuối rời và không còn cần ghi. / Keep SD and HD live through MOT and POST. Remove the manual HD hold switch, share the RTSP source between viewers and recording, and release OnDemand sources after the last viewer leaves and event recording no longer needs them.
- **Bố cục / Layout** — Camera còn trên khung giữ phiên xem và Audio thông minh khi đổi bố cục. Thu nhỏ cửa sổ vẫn giữ phiên đang xem. / Keep active players and Smart Audio for cameras retained during layout changes. Minimizing the window preserves the viewing session.
- **Lịch sử sao lưu / Backup history** — Bỏ các dòng trống do kiểm tra đích tự động. Tạm dừng tải lên vẫn giữ cập nhật trạng thái và tự dọn theo chính sách. / Exclude automatic destination checks from task history and totals. Pausing uploads preserves status checks and configured cleanup.
- **Ảnh sự kiện / Event snapshots** — Thêm Chụp sau (giây) trong Camera & Ghi hình → Nguồn sự kiện. Chọn 0–120 giây kể từ lúc sự kiện bắt đầu, mặc định 0. / Add Capture after (seconds) under Cameras & Recording → Event sources. Set 0–120 seconds from the event start, default 0.

## v3.2.3

- **Lịch sử sao lưu / Backup history** — Các tab hiển thị tổng số tác vụ của đích đang chọn. Bộ lọc trạng thái tìm trên toàn bộ lịch sử và tải 50 dòng mỗi trang. / Tabs show totals for the selected destination. Status filters search the full history and fetch 50 rows per page.
- **Giữ HD trên Live / Keep HD connected while viewing** — Công tắc trong Bộ lọc nâng cao thay cho tùy chọn ở từng camera. Mini NVR giữ luồng HD qua POST khi đang xem ô HD ở chế độ SD + Event HD. Lựa chọn được lưu theo trình duyệt, và lượt giữ được nhả khi ẩn tab hoặc dừng Live. / The Live filter switch replaces the per-camera option. It remembers the browser preference and holds visible SD + Event HD streams through POST, releasing the hold when the tab is hidden or Live stops.

## v3.2.2

- **Giao diện / UI** — Hệ thống → Tổng quan hiện “N/A · No compatible sensor” ở chế độ EN khi thiếu cảm biến nhiệt độ. Đổi VI/EN và làm mới trạng thái đều cập nhật đúng. / System Overview displays the English unavailable-sensor note after a language switch or status refresh.
- **Phát lại bản sao / Archive playback** — Báo đóng kết nối HTTP khi stream bản sao để lượt tải cả clip sau Range mở kết nối mới. Áp dụng cho SMB, NAS, S3 và các đích dùng chung đường phát lại. / Notify HTTP clients that the streaming connection closes so the next download opens a fresh connection. [PR #51](https://github.com/binhtph/mini-nvr/pull/51)

## v3.2.1

- **Ảnh sự kiện / Event JPEG** — Bỏ qua khung hình khởi động và gói lỗi, chờ một keyframe giải mã được trước khi tạo JPEG. Dùng chung cho MANUAL, Software Motion và ảnh chụp trực tiếp. / Skip startup frames and corrupt packets, then wait for a decodable keyframe before creating the JPEG. Applies to manual events, Software Motion and on-demand snapshots.

## v3.2.0

- **MediaMTX** — Nâng lên 1.22.1 cho Docker, Home Assistant App và Standalone cài mới. Với Standalone đang chạy, nâng MediaMTX riêng trong cửa sổ bảo trì. / Bump MediaMTX to 1.22.1 for Docker, Home Assistant App and new Standalone installs. Upgrade MediaMTX separately during maintenance on an existing Standalone host. [Triển khai / Deployment](DEPLOYMENT.md#nâng-riêng-mediamtx-trên-standalone--standalone-mediamtx-upgrade)

## v3.1.5

- **Tự dọn bản sao / Automatic archive cleanup** — Lọc camera và loại clip trước khi lấy lô 100. Kiểm tra lại tuổi, quota, chế độ xóa và bảo vệ trước khi thực hiện. Tác vụ xóa cũ thiếu dấu xác nhận được xét theo chính sách tự dọn hiện tại. Xem trước và xác nhận lại yêu cầu xóa thủ công cũ. / Filter before taking the batch and recheck age, quota, deletion mode and protection at execution. Old jobs without a recorded confirmation follow the current cleanup policy. Preview and confirm those manual requests again.
- **Sao lưu / Backup** — Kiểm tra bộ lọc và quota trước khi upload, giữ tác vụ khi tạm dừng và đưa tác vụ lỗi quyền vào hàng đợi lại sau khi cấp quyền Google Drive. / Revalidate the upload scope and quota, preserve paused jobs and retry authorization failures after reconnecting Drive.
- **Xem lại / Playback** — Phát hoặc tải clip đã xác minh trong khi cùng đích upload clip khác. Tự dọn một clip chỉ chặn đọc chính clip đó. / Play or download verified clips while the same destination uploads another clip. Cleanup can run alongside playback of a different clip.
- **Giao diện / UI** — Màu xanh dương cho tiến độ upload trên thẻ đích và Lịch sử tác vụ. Màu đỏ cho lỗi HTTP trong Xem lại. / Consistent blue upload status in cards and job history, and red HTTP errors in Playback.

## v3.1.4

- **Thanh bên / Sidebar** — Mini NVR, MediaMTX và vòng đếm ngược 16 px nằm trên một hàng khi mở thanh bên. Bấm tên dịch vụ để mở nút khởi động lại tương ứng trong Hệ thống. Bấm vòng để làm mới ngay. / Put Mini NVR, MediaMTX and the 16 px countdown ring on one row in the expanded sidebar. Select a service to open its restart controls or select the ring to refresh immediately.
- **Thanh tài nguyên / Resource strip** — Khi thanh bên thu gọn hoặc trên mobile, chỉ hiện CPU, RAM, nhiệt độ và dung lượng lưu trữ. / The collapsed and mobile views show only CPU, RAM, temperature and storage.
- **VI/EN** — Hoàn thiện bản dịch trong bộ lọc Live, Ảnh sự kiện, Tích hợp, Lưu trữ, kết quả khởi động lại và trạng thái Diagnostics. Báo cáo Diagnostics giữ nội dung gốc. / Complete translations in Live filters, Event snapshots, Integrations, Storage, restart results and Diagnostics status. Diagnostic reports retain their original text.

## v3.1.3

- **Thanh bên / Sidebar** — Hiển thị riêng trạng thái Mini NVR và MediaMTX. Khi mở sidebar, vòng đếm ngược cho phép làm mới ngay bằng chuột hoặc bàn phím. / Show separate Mini NVR and MediaMTX states. The expanded sidebar includes a clickable countdown that refreshes status immediately.
- **Phiên Admin / Admin session** — Chọn tự khóa sau 30, 60 hoặc 90 phút không thao tác, hoặc tắt tự khóa khi không thao tác. Giới hạn tuyệt đối 8 giờ vẫn áp dụng. / Choose a 30, 60 or 90 minute idle lock or disable the idle lock. Sessions still end after 8 hours.
- **VI/EN** — Bổ sung bản dịch cho menu bên trái, kiểm tra ISAPI, thông tin hệ thống và các nhãn cài đặt. / Complete translations for sidebar entries, ISAPI checks, system information and settings labels.

- **Trực tiếp / Live View** — Giữ lựa chọn SD/HD của trình duyệt sau khi tải lại. Camera thiếu HD dùng luồng SD. / Preserve the browser's SD/HD selection across reloads and use SD for cameras without HD.
- **Kiểm tra Google Drive / Google Drive connection check** — Trả thành công hoặc thất bại ngay trong giao diện, không thêm dòng vào hàng đợi, lịch sử hoặc chuông thông báo. / Show success or failure directly without adding queue, history or notification entries.
- **Lịch sử sao lưu / Backup history** — Giữ log upload thành công khi bản sao còn ở đích. Tự dọn khi xác nhận bản sao đã bị xóa, đưa vào thùng rác hoặc không còn. Xóa lịch sử đã kết thúc xóa dòng tác vụ và giữ clip cùng biên nhận xác minh. / Keep successful upload history while the copy exists. Delete matching history after confirmed removal. Clearing completed history preserves clips and verification receipts.
- **Thử lại upload / Upload retries** — Lỗi còn đủ điều kiện tự thử lại và vẫn có nút Thử lại. Tác vụ tùy chọn được bỏ qua khi clip hết tuổi, ngoài cửa sổ quota của bản sao mới hơn hoặc đã mất ở kho local đang hoạt động. Đích bắt buộc tiếp tục bảo vệ clip local. / Eligible failures retry automatically and keep manual Retry. Obsolete optional uploads are skipped. Required destinations retain local clip protection.

## v3.1.2

- **Điều hướng / Navigation:** nhấp số camera để mở Cấu hình camera, CPU/RAM/nhiệt độ để mở Tổng quan, hoặc dung lượng để mở Ổ ghi. / Resource shortcuts open camera settings, system overview or the recording disk.
- **Trực tiếp / Live View:** thêm công tắc riêng cho Phóng to, Kết nối lại và Nhật ký. Công tắc và bộ lọc thông tin camera lưu riêng trên mỗi trình duyệt. / Expand, Reconnect and Logs have a separate preference from camera information.
- **Mật khẩu / Passwords:** Admin vẫn bắt buộc nhập và có thể đặt mật khẩu ngắn. **Cài đặt chung** có một ô đổi Viewer dùng phiên Admin hiện tại. / Admin credentials remain required and can be short. A single Viewer password field in General Settings uses the current Admin session.
- **Sao lưu cấu hình / Configuration backup:** cho phép xuất và nhập bản không mã hóa khi để trống mật khẩu. Bản mã hóa hiện có vẫn mở bằng mật khẩu cũ. / Passwordless configuration backup is optional. Existing encrypted backups still use their original passwords.
- **Viewer:** Standalone cho phép mở trang xem trực tiếp khi Viewer để trống và giữ lựa chọn khi nâng cấp. HAOS chỉ dùng tài khoản Home Assistant ở Ingress. / Standalone keeps the optional open-viewing mode across upgrades. HAOS Ingress uses Home Assistant accounts.

## v3.1.1

- **Trực tiếp / Live View:** trình duyệt nhớ lựa chọn hiện thông tin camera trong Bộ lọc nâng cao. Các nút Phóng to, Kết nối lại và Nhật ký vẫn thao tác được khi ẩn thông tin. / Advanced filters remember the camera information preference. Expand, Reconnect and Logs still work with camera information hidden.
- **Nguồn sự kiện / Event sources:** trạng thái nằm bên phải. Nhấp vào nguồn đang bật để sửa. / Status appears on the right. Select an active source to edit it.
- **Sao lưu / Backup:** chia cài đặt đích thành Kết nối, Camera & loại clip và Chính sách lưu. Thẻ đích ước tính số ngày dựa trên các clip gần đây và cấu hình đã lưu. Trạng thái hiện **Đang tải lên** hoặc **Tạm dừng tải lên**. / Destination settings group connection, clip selection and retention. Destination cards estimate backup coverage and show upload or pause status.
- **Hệ thống / System:** hiển thị phiên bản đang chạy của Mini NVR Backend và MediaMTX trong Quản lý dịch vụ. / Service Management shows the running Mini NVR Backend and MediaMTX versions.

## v3.1.0

- Rút gọn nút thêm camera và nguồn sự kiện thành **+ Thêm**. Từng nguồn sự kiện có menu **Sửa**, **Tắt nguồn**, **Kiểm tra** và **Xóa**. Nguồn đã tắt có thể **Khôi phục** với cấu hình cũ.
- Software Motion chạy tối đa hai nguồn đồng thời, vẫn giữ các giới hạn tài nguyên hiện hành.
- Thiết kế thẻ đích sao lưu theo Soft Flat với trạng thái kết nối, tiến trình, quota và menu ba chấm. Cài đặt mở trong hộp thoại giữa màn hình. Lịch sử có bộ lọc theo đích, danh sách thu gọn trên mobile và menu dọn tác vụ. Bỏ mục **Bản ghi và bản sao hiện có** khỏi cấu hình đích.
- **Làm mới** và **Xóa bản ghi** của trang lưu trữ chỉ xuất hiện ở tab **Ổ ghi**. Trong **Xem lại**, nút **Làm mới** nằm cạnh **Nguồn phát lại** và danh sách sự kiện có thông báo khi trống.

## v3.0.5.2

- Chọn nguồn ngay trong tab **Nguồn sự kiện** để dùng nút **Kiểm tra nguồn**.
- Thêm nút **Hủy** cho form thêm đích sao lưu và xác nhận bỏ bản nháp đã nhập.
- Đổi tên nút tải lại lịch sử tác vụ thành **Làm mới**.
- Bỏ dòng đường dẫn và trạng thái quota ở tab **Ổ ghi**. Cảnh báo Storage Guard vẫn hiện khi kho ghi gặp lỗi.

## v3.0.5.1

- Đưa ba nút thêm camera vào thanh dưới tab Camera. Bên trái hiển thị tổng số camera, số trực tuyến và số đang ghi.
- Viewer thấy đúng trạng thái MQTT Discovery và có thể làm mới trạng thái. Phiên Admin vẫn cần thiết để đọc hoặc sửa cấu hình broker.

## v3.0.5

- Sửa chồng chữ trong danh sách sự kiện, thêm thumbnail từ ảnh đã lưu và hai nút tải bản gốc/MP4 + AAC.
- Live có 1, 4, 9 và 12 ô. Font và cỡ chữ tùy chỉnh theo nhóm, dùng tài nguyên cục bộ.
- Live đổi icon vuông Dừng sang tam giác Phát theo trạng thái và giữ bố cục khi kết nối lại.
- Thu gọn nút làm mới, ẩn thao tác thêm Camera trong tab Nguồn sự kiện, và tô trạng thái kho video.
- MQTT Discovery có công tắc và icon làm mới ở dòng tiêu đề, nút lưu cạnh ô mật khẩu.

## v3.0.4

- **Camera & Ghi hình (cây luồng nét đứt):** bỏ tab `Chi tiết luồng`; bỏ cột `SD / HD` thay bằng `Codec`, đổi tiêu đề `Chế độ` → `Ghi hình`, bỏ tiền tố `CH` ở cột `Kênh`, bổ sung cột `Sự kiện / Nguồn` và `Thao tác`, bỏ `Xem log` khỏi menu `⋯`; mỗi camera rẽ nhánh nét đứt xuống các luồng con cấu hình (`SD`, `HD`) kèm chấm trạng thái xanh/xám, thông số luồng và nút icon **Reconnect** + **Nhật ký** theo từng luồng. / Removed the `Stream Details` tab; replaced `SD / HD` with `Codec`, renamed `Mode` → `Recording`, dropped the `CH` prefix in `Channel`, added `Event / Source` and `Actions` columns, and removed `View logs` from the `⋯` menu; each camera row now expands with dashed tree branches to its configured streams (`SD`, `HD`) with status dots, stream stats, and compact icon buttons for per-stream **Reconnect** and **Logs**.
- **Lưu trữ & Sao lưu → Ổ ghi (rẽ nhánh từng luồng):** bảng `Ước tính thời gian lưu` bổ sung các cột `Tệp`, `Dung lượng`, `File cập nhật` (chuyển từ `Chi tiết luồng`) và rẽ nhánh nét đứt xuống từng luồng con của camera để theo dõi dung lượng và thời gian ghi từng luồng trực tiếp. / Enhanced the `Storage Forecast` table in **Storage → Disk** with dashed-branch per-stream child rows and moved `Files`, `Size`, and `Last update` columns there.
- **Xem lại (Playback):** đổi màu **Sự kiện** sang màu **hồng** đồng bộ trên timeline, chú thích và lịch ngày; bỏ các nút tải segment bên dưới timeline; thêm cột `Tải` với nút icon tải xuống trực tiếp trên từng dòng ở tab **Tệp ghi**, và thay chữ `Ready` / `Pending` / tên đích ở cột `Trạng thái` bằng hệ thống **icon trực quan** (ổ đĩa xanh cho kho cục bộ, đồng hồ chờ, Drive, NAS, S3). / Switched **Event** highlights to **pink** across timeline, legend, and calendar; removed the redundant download buttons below the timeline; added a per-row icon **Download** column in **Segments** and replaced `Ready` / `Pending` / destination labels in **Status** with crisp **disk / pending / Drive / NAS / S3** icons.

## v3.0.3

- **Sửa thông báo phiên bản mới & rút gọn pill sidebar:** khắc phục lỗi lặp thông báo và không tự ẩn sau khi nâng cấp (tự đồng bộ `VERSION` trong `install.sh` trước khi restart backend và trong `UpdateChecker`, tự xóa cảnh báo `update:*` lỗi thời khỏi `localStorage` khi phiên bản chạy đã mới hơn/bằng bản phát hành); rút gọn thông báo dưới chân sidebar thành dạng `↑ vX.Y.Z ×` với nút `×` bỏ qua bản cập nhật bền vững theo phiên. / Fixed repeated/sticky update alerts after upgrading (`install.sh` syncs `VERSION` before restarting backend, `UpdateChecker` re-reads on-disk `VERSION`, and UI prunes obsolete `update:*` bell alerts upon upgrade); simplified the sidebar update pill to `↑ vX.Y.Z ×` with persistent version dismissal.
- **Sửa ước tính Bitrate & Retention (`Ước tính thời gian lưu`):** không để một camera offline hoặc Event HD đang rảnh làm trống toàn bộ thống kê hệ thống (`Đang thu thập` / `—` / `Chưa đủ dữ liệu`), bổ sung fallback nhiều khung thời gian (`30m → 6h → 24h → toàn bộ clip ≥10s`), và đưa cột `File gần nhất` từ danh sách camera sang bảng **Ước tính thời gian lưu**. / Fixed host bitrate, daily/yearly projection, retention and quota-full metrics getting stuck on "Collecting" / "Insufficient data" when any single stream lacks recent 30-minute samples, added multi-window fallback sampling, and moved the **Latest clip** column into the storage forecast table.
- **Trực tiếp (Live View):** sắp xếp 3 nút điều hướng trên từng khung camera (**Reload**, **Logs**, **Phóng 1 cam**) thành 1 cột dọc bên phải; bổ sung nút **Toàn màn hình** thuần video (ẩn toàn bộ thanh công cụ/OSD trong chế độ fullscreen, thoát bằng phím tắt trình duyệt `Esc`). / Arranged each tile's three action buttons (**Reconnect**, **Logs**, **Expand 1-cam**) in a vertical right-side column and added a video-only **Fullscreen** button hiding all UI controls until browser exit (`Esc`).
- **Xem lại (Playback):** bỏ hoàn toàn tab **Thư viện sự kiện** (`pb-gallery`); đưa các nút tải segment xuống ngay bên dưới **Timeline** (tô màu chữ xanh lá/xanh dương theo loại tệp); bỏ nút `Chọn` trong tab **Tệp ghi**, hiển thị icon **SD (xanh lá) / HD (xanh dương)** khớp timeline với các dòng thu gọn vừa khung không cần cuộn ngang, bấm trực tiếp vào dòng để nhảy mốc thời gian. / Removed the **Event Gallery** tab, moved color-coded segment download buttons directly below the timeline, and made **Segments** compact single-click rows with timeline-matched SD/HD color badges and no horizontal scrolling.
- **Lưu trữ & Sao lưu:** bỏ tab **Tự dọn** (`st-retention`); trên các đích sao lưu/Google Drive bỏ nút `Sao lưu video mới` và nút `Tiếp tục`/`Tạm dừng`, chỉ giữ nút gạt bật/tắt gọn. / Removed the **Retention** tab and removed redundant backup toggle buttons (`Sao lưu video mới`, `Tiếp tục`/`Tạm dừng`), keeping only the switch per destination.
- **Xác nhận Admin (60 phút & icon mắt):** tăng thời lượng phiên Admin không thao tác từ `30 phút` lên **`60 phút`** ở cả backend lẫn UI; thay nút `Hiện mật khẩu` bằng nút biểu tượng con mắt bật/tắt ngay trong ô nhập mật khẩu. / Increased Admin inactivity timeout from 30 to **60 minutes** (`3600s`) and replaced the reveal button text with an inline eye icon toggle.
- **Camera & Ghi hình + Chi tiết luồng:** bỏ tab **Chế độ ghi**, đưa chọn chế độ ghi hình (`SD liên tục`, `HD liên tục`…), biểu tượng con mắt xem/ẩn **RTSP SD/HD** (qua endpoint Admin riêng `POST /nvr/cameras/details`), **Test SD**, **Test HD** và **Giữ kết nối luồng HD** vào trong hộp thoại **Sửa camera**; bỏ cột `Chi tiết` và `File gần nhất` khỏi bảng Camera, thêm cột `Giữ kết nối HD`; chuyển bảng **Trạng thái camera** từ **Hệ thống → Tổng quan** sang tab **Chi tiết luồng** trong **Camera & Ghi hình**. / Removed the **Recording Modes** tab and integrated recording mode, Admin-only RTSP SD/HD eye reveal (`POST /nvr/cameras/details`), **Test SD/HD**, and **Keep HD connected** into the **Edit Camera** dialog; replaced Camera table **Details/Latest clip** with **Keep HD connected**; moved **Camera status** from System Overview to the **Stream Details** tab under Cameras & Recording; unified `SD liên tục` / `HD liên tục` labels.
- **Tích hợp → Home Assistant (MQTT):** đưa trạng thái `Đã lưu mật khẩu` / `Password saved` thành `placeholder` ngay bên trong ô Mật khẩu, bỏ dòng gợi ý `MQTT thường: 1883 · TLS: 8883`, tự động chuyển cổng `1883 ↔ 8883` khi gạt nút **TLS**, và bỏ mục **Thông báo** / **Lịch sử thông báo** thừa khỏi trang Tích hợp. / Moved the saved-password indicator into the MQTT Password `placeholder`, removed the static port hint line, auto-switched the port (`1883 ↔ 8883`) when toggling TLS, and removed the redundant Notifications / Notification History panels from Integrations.

## v3.0.2

- Khớp hoàn toàn **100% phong cách Soft Flat demo** trên cả 3 nền tảng (Standalone, Docker Compose, Home Assistant OS App) từ bảng màu, cỡ chữ `13px`, nút bấm/ô nhập không viền, khoảng đệm đến bố cục từng màn hình mà vẫn bảo toàn 100% tính năng:
  - **Đầu trang tinh gọn & Chuông thông báo:** giữ `mini nvr`, tên máy chủ và phiên bản hiện tại ở góc trái; hiển thị **huy hiệu phiên bản mới (`↑ x.y.z`) ngay cạnh phiên bản hiện tại** (mở thẳng GitHub Release) khi có bản stable mới; bỏ đồng hồ ngày/giờ trên header; bổ sung **chuông thông báo** cạnh icon Admin lưu các cảnh báo quan trọng (bản mới, lỗi Storage Guard/API/backup, quá tải CPU/nhiệt độ) có thể xóa từng mục hoặc xóa tất cả trong khi thông báo tức thời vẫn hiện popup như cũ; giữ nguyên 1 hàng `48px` trên mobile.
  - **Trực tiếp, Xem lại, Camera & Lưu trữ giống demo 100%:** bỏ dòng chữ dưới chân **Trực tiếp**, đổi nút **Dừng / Kết nối lại** (bấm dừng toàn bộ camera rồi bấm lại để kết nối lại luồng) và **Audio thông minh** sang icon gọn; gộp thẳng **lịch bản ghi** vào duy nhất ô chọn ngày của **Xem lại** (bỏ nút Lịch riêng); gộp thao tác phụ của **Camera** vào menu **3 chấm (`⋯`)**; nâng cấp **Lưu trữ & Sao lưu** hiển thị `x / y GiB · ước tính z ngày`, 5 ô thống kê gọn trong **Ổ ghi** (`Bitrate ghi hình`, `Dung lượng/ngày & năm`, `Retention dự kiến`, `Đến ngưỡng dung lượng (nếu không xóa)`, `Tuổi bản ghi cũ nhất`), **thanh tiến trình upload ngay trên từng đích sao lưu** và **bỏ thẻ Dung lượng kho sao lưu trùng lặp trong Hệ thống**.
  - **Loại bỏ rườm rà & trùng lặp:** ẩn thanh footer thừa dưới đáy trang, bỏ các mũi tên `<details>`, bỏ icon thừa trên nút bấm và đoạn giải thích dài; chuyển form thêm/sửa camera, ONVIF Wizard, Bulk Add, Event Source và Xóa bản ghi sang hộp thoại `<dialog>` gọn; gộp **Cài đặt chung** thành 1 khối `.form-row` phẳng đồng bộ trực tiếp Sáng/Tối/Hệ thống, 3 màu nhấn, tỷ lệ khung hình, mặc định Live, đổi mật khẩu Admin và sao lưu cấu hình mã hóa; gộp **Tích hợp** thành 1 màn hình thống nhất (MQTT Discovery + Generic Camera URLs + Thông báo); gộp **Đích sao lưu + Lịch sử tác vụ** (có chip lọc `Tất cả / Đang chờ / Lỗi / Xong`) trong tab **Sao lưu** (3 tab: `Ổ ghi · Sao lưu · Tự dọn`); **Xem lại** dùng bố cục 2 cột (Player + Timeline bên trái, Sự kiện / Tệp ghi bên phải).
  - **Tài nguyên hệ thống:** đổi nhãn `Video / quota` → `Lưu trữ`, hiển thị RAM gọn theo `%` và lưu trữ 1 dòng (`x/y GiB`) với thanh Xanh/Vàng/Đỏ ở chân sidebar; tự động đưa dải tài nguyên `#mobileStats` xuống dưới cả khi **thu nhỏ trên mobile (`≤ 720px`)** lẫn khi **thu gọn sidebar trên desktop**. / Refined the Soft Flat Web UI across all three platforms to match the approved demo pixel-for-pixel (colors, `13px` typography, borderless inputs/buttons/panels, zero redundant button icons/footer/accordions/prose): compact single-row `48px` header with hostname, current version and inline update badge (`↑ x.y.z`) beside it (no clock), modal dialogs for add/edit/ONVIF/bulk/event/delete forms, 1-card `.form-row` General Settings, 2-column Playback, 3-tab Storage (`Disk · Backup · Retention`) combining Backup Destinations + Job History with filter chips, unified 1-screen Integrations, and bottom host resource strip shown on both mobile (`≤ 720px`) and collapsed desktop rail.

## v3.0.1

- Hợp nhất toàn bộ giao diện Web UI đúng chuẩn bố cục **6 màn hình · sub-tab gạch chân** của bản demo Soft Flat trên cả 3 nền tảng (Standalone, Docker Compose, Home Assistant OS App), chấm dứt tình trạng phân tán tính năng giữa các tab cũ mà vẫn giữ nguyên **100% chức năng**:
  - **GIÁM SÁT:** **Live View** (`Live View`), **Xem lại** (`Timeline & Phát lại` · `Thư viện sự kiện`).
  - **QUẢN LÝ:** **Camera & Ghi hình** (`Danh sách camera` · `Chế độ ghi` · `Sự kiện & Ảnh chụp`), **Lưu trữ & Sao lưu** (`Dung lượng & Quota` · `Đích sao lưu` · `Lịch sử tác vụ` · `Retention & Backup`), **Tích hợp** (`Home Assistant` · `Thông báo`), **Hệ thống** (`Tổng quan` · `Nhật ký` · `Chẩn đoán` · `Cài đặt chung`).
- Chuyển các thẻ/bảng trong Web UI sang **mặt phẳng Soft Flat không viền** (`--panel` trên nền `--bg`), gom **TÀI NGUYÊN / RESOURCES** (CPU, RAM, Nhiệt độ, Lưu trữ Xanh/Vàng/Đỏ) gọn vào chân sidebar trên desktop (bỏ dải `#summary` lặp bên dưới), và thay thanh menu mobile thành **thanh 6 tab cố định dưới đáy màn hình** + khối tài nguyên gọn trên mobile (`≤ 680 px`). / Consolidated the entire Web UI into the exact **6-screen + underline sub-tab Soft Flat architecture** from the approved demo across all three platforms without hiding any feature, switched panels/tables to borderless flat surfaces, kept host **RESOURCES** in the desktop sidebar footer (removing the duplicate bottom strip), and replaced mobile grid navigation with a **fixed 6-item bottom tab bar**.

## v3.0.0

- Thiết kế lại toàn bộ Web UI theo phong cách **Soft Flat** trên cả 3 nền tảng (Standalone, Docker Compose, Home Assistant OS App): bề mặt phẳng gọn, bo góc nhẹ, không đổ bóng/gradient nặng, thanh điều hướng chia 2 nhóm (**GIÁM SÁT / MONITORING** và **QUẢN LÝ / MANAGEMENT**) trên desktop và lưới 6 nút trên mobile; giữ nguyên toàn bộ 100% tính năng, 6 mục chính và 6 nhóm cấu hình. / Redesigned the entire Web UI in a **Soft Flat** style across all three platforms (Standalone, Docker Compose, Home Assistant OS App): clean flat surfaces, soft rounded corners without heavy shadows or gradients, two-group sidebar (**MONITORING** and **MANAGEMENT**) on desktop and 6-tab grid on mobile, preserving 100% of existing features, views and 6 configuration groups.
- Bổ sung bộ chọn **3 màu nhấn** (**Đơn sắc / Xanh / Hổ phách**) trên thanh đầu trang cùng chế độ **Sáng / Tối / Hệ thống**, chuyển đổi tức thì không làm tải lại luồng live. / Added a **3-accent selector** (**Monochrome / Blue / Amber**) alongside **Light / Dark / System** themes, switching live without reloading camera iframes.
- Bổ sung bảng **TÀI NGUYÊN / RESOURCES** dưới chân sidebar và đồng bộ thanh **Xanh / Vàng / Đỏ** theo ngưỡng thật (CPU/RAM/Lưu trữ: xanh `< 70%`, vàng `≥ 70%`, đỏ `≥ 85%`; Nhiệt độ CPU/SoC: xanh `< 70°C`, vàng `≥ 70°C`, đỏ `≥ 80°C`) ở cả sidebar lẫn dải tổng quan. / Added a sidebar **RESOURCES** monitor with synchronized **Green / Amber / Red** threshold meters (CPU/RAM/Storage: `< 70%` green, `≥ 70%` amber, `≥ 85%` red; CPU/SoC Temp: `< 70°C` green, `≥ 70°C` amber, `≥ 80°C` red) in both the sidebar and summary strip.
- Bổ sung phản hồi nhấn nút **Soft Flat tactile press** (lún nhẹ + gợn phẳng tại điểm chạm, hỗ trợ bàn phím `Space`/`Enter` và tôn trọng `prefers-reduced-motion`). / Added tactile button press feedback (subtle press compression and flat tap pulse at pointer/keyboard focus, respecting `prefers-reduced-motion`).

## v2.9.12

- Tự phát hiện bản phát hành ổn định mới hơn trên `binhtph/mini-nvr` từ một kiểm tra nền có cache và backoff, hiển thị banner VI/EN theo nền tảng (Standalone, Docker, HAOS kèm trạng thái catalog) và nút mở GitHub Release; không tự cài hoặc restart. / Cached background GitHub Release check shows a VI/EN banner with platform-specific upgrade guidance (including HAOS catalog status) without auto-installing or restarting.
- Google Drive lưu clip mới theo `camNN/YYYY/MM/DD/<tên-file-local>` theo thời điểm ghi và múi giờ cấu hình, giữ tên file gốc và giữ nguyên clip cũ; khi bật tự dọn bản sao, dọn an toàn các thư mục rỗng do Mini NVR tạo từ lá lên cha (`DD → MM → YYYY → camNN`) theo đúng chế độ xóa. / Google Drive stores new clips as `camNN/YYYY/MM/DD/<local-filename>` using the recording timestamp and configured timezone, keeps legacy clips intact, and safely prunes empty Mini NVR folders leaf-to-parent when automatic cleanup is enabled.
- Lịch sử tác vụ dùng SQLite WAL, chỉ mục phù hợp, giao dịch ngắn ngoài `media_api`, phân trang và tách rõ lỗi khóa DB (503), truy vấn DB (500), lỗi đích (409) và HTTP 504 ở UI; giảm yêu cầu trùng, hỗ trợ backoff và giữ bảng gần nhất khi lỗi. / Task history uses SQLite WAL, targeted indexes, short transactions outside `media_api`, pagination, distinct DB/destination/504 errors, single-flight coalesced polling, and backoff while keeping the last loaded table on error.
- Ngăn worker đưa job của đích đã gỡ trở lại hàng đợi và bổ sung thao tác Admin **Dọn tác vụ mất đích** (xem trước → xác nhận) để hủy đúng job đang chờ bị mất đích rồi ẩn bằng **Xóa lịch sử đã kết thúc**. / Prevent removed-destination jobs from being re-queued and add Admin **Clean orphaned jobs** (preview → confirm) to cancel stale queued jobs for removed destinations.

## v2.9.11

- Standalone tự cài gói còn thiếu; giữ môi trường Python của phiên bản cũ cho rollback. Script chọn phiên bản hỗ trợ nâng cấp theo tag và hạ về snapshot tương ứng.
- Clip Google Drive mới lưu theo luồng camera và tháng ghi. Clip cũ giữ nguyên vị trí.
- Lịch sử sao lưu hiện tên clip, SHA-256 và tiến độ. Dọn mục đã kết thúc bằng một nút, giữ việc đang xử lý và việc lỗi để thử lại.

## v2.9.10.2

- Hướng dẫn URI Google Drive khi truy cập từ LAN, nhận URI HTTPS phù hợp từ JSON và chỉ rõ địa chỉ cần mở để cấp quyền. Đích hiện có giữ URI đã lưu. / Drive setup explains LAN callback limits, selects a matching registered HTTPS URI from OAuth JSON and identifies the page from which to authorize.

## v2.9.10.1

- FRESH Standalone tự cài thư viện Google Drive, S3-compatible và SMB 3 sau khi xác nhận và kiểm tra kho ghi. Host Standalone đã cài có tùy chọn bổ sung thư viện. / Standalone FRESH installs archive provider dependencies. Existing installations can opt in.
- Thêm **Giữ kết nối luồng HD** theo camera ở chế độ **SD + Event HD**. Mặc định tắt. Khi bật, Live HD giữ nguồn sau POST, ghi HD vẫn dừng và REC SD tiếp tục. / Optional per-camera HD connection keeps Live HD running after POST while HD recording stops and continuous SD recording continues.

## v2.9.10

- Sửa Google Drive qua HA Ingress bằng callback HTTPS cùng nguồn tại /local/. Mục Google Drive có link tải tệp callback và hướng dẫn cài. Giữ luồng cấp quyền trên listener trực tiếp. / HA Ingress OAuth includes a callback file download and setup instructions.
- Web UI đồng nhất trên Standalone, Docker Compose và Home Assistant App. Nút Lưu cấu hình nằm cuối từng đích sao lưu. Hộp thoại Admin có nút hiện/ẩn mật khẩu. / Consistent backup destination forms and an Admin password visibility toggle.
- Gói cấu hình mã hóa phục hồi camera, MQTT, đích sao lưu và các tích hợp trên host mới. Mật khẩu Admin và Viewer theo host đích. Bản ghi sao lưu riêng. / Portable encrypted settings and integration credentials across platforms.

[Hướng dẫn cập nhật và chuyển máy](docs/USER-GUIDE.vi.md) · [English](docs/USER-GUIDE.en.md)

## v2.9.9

- Sao lưu nhiều đích NAS, SMB 3, S3-compatible và Google Drive, có xác minh SHA-256. Chọn nguồn và phát bản sao từ xa bằng MP4 Range. / Multi-destination backup and verified remote playback.
- Đích bắt buộc giữ clip local đến khi mọi bản sao được xác minh. Chuẩn bị retention trước khi bật chính sách trên Standalone có cấu hình MediaMTX cũ. / Required destinations protect local clips. Prepare retention first on applicable Standalone upgrades.
- Drive nhập OAuth JSON, dùng lại thư mục đã liên kết và chia clip mới theo luồng, ví dụ `cam01/` và `cam01hd/`. / Google Drive OAuth import, folder reuse and per-stream folders.
- Nút bật/tạm dừng sao lưu, lịch sử theo tên kho, trạng thái màu, dọn mục đã kết thúc, nhãn VI/EN và nút gạt đồng nhất. / Updated backup controls, history, labels and toggles.
- FRESH kiểm tra runtime, cổng và kho ghi trước khi cài gói. Quota gợi ý tính theo dung lượng khả dụng và phần dự trữ. / FRESH validates the host and storage before installing packages and suggests a quota that fits.

[Sao lưu và phát lại](docs/ARCHIVE-STORAGE.vi.md) · [English](docs/ARCHIVE-STORAGE.en.md)

## v2.9.8

- ONVIF Wizard liệt kê lại giao diện LAN trên Standalone khi systemd chặn `AF_NETLINK`. Giữ bộ lọc IPv4 riêng và giới hạn systemd hiện có. / ONVIF Wizard restores LAN interface discovery under the existing Standalone systemd restrictions.
- Cài mới Standalone trên Debian/Ubuntu tự cài `python3-paho-mqtt` nếu thiếu, sau khi người dùng xác nhận `FRESH`. / Standalone fresh installs add missing MQTT support after `FRESH` confirmation.

## v2.9.7

- Live khôi phục tiêu đề VI/EN. Thu gọn nút 1/4/8 ô, SD/HD và phân trang. Dùng cỡ chữ nhất quán, chú thích dịu và footer 10 px. Thanh phần cứng ở cuối trang với RAM và Video / quota.
- Enter trong trường mật khẩu gửi form đăng nhập Admin. Hủy và Escape đóng hộp thoại.
- Nút Smart Audio nổi màu xanh khi AAC relay bật. Live Auto vẫn có thể nhận audio gốc của camera.
- Home Assistant App xử lý PID 0 của MediaMTX đã dừng. Admin có thể xác minh trạng thái hiện tại và đóng tác vụ chưa xác định trước khi gửi lệnh restart mới. Backend tính thời gian chờ và hiển thị log bảo trì trong App.

## v2.9.6

- Live ưu tiên video trên mobile, gom các điều khiển và phân trang. Playback đặt camera và ngày cạnh player. Sáu nhóm cấu hình giữ bản nháp khi chuyển nhóm.
- MQTT Discovery đọc lại host, port, username và TLS trong phiên Admin. Password có chỉ báo, thao tác thay/xóa riêng và được giữ khi sửa trường khác. Đổi TLS giữ nguyên port. Installation ID, topic và entity được giữ.
- NAS và S3 có form riêng, dùng cùng hàng đợi sao lưu hiện có. Retention và Notification Center lưu độc lập với đích video. Thêm lịch sử lần thành công và lỗi cho các lần giao nhận mới.
- Installation, first playback, per-feature setup and recovery for all three deployments. [Tiếng Việt](docs/FEATURES.vi.md) · [English](docs/FEATURES.en.md)

## v2.9.5

- MQTT Discovery đưa các entity hệ thống và camera vào cùng device Mini NVR. Giữ installation ID, `unique_id`, topic khám phá, trạng thái và availability. Tên entity mới có mã camera để phân biệt trong cùng device. [Nâng cấp và kiểm tra automation](docs/INTEGRATIONS.md#nâng-cấp-lên-v295--upgrade-to-v295)

## v2.9.4

- MQTT Discovery hỗ trợ MQTT thường và MQTT qua TLS trên cả ba nền tảng. Nút **Dùng TLS** độc lập với cổng và mặc định bật cho cấu hình đã lưu. [Thiết lập MQTT](docs/INTEGRATIONS.md)

## v2.9.3

- Home Assistant App hỗ trợ ghi hình lên ổ Media riêng với `recording_storage`. Storage Guard dừng ghi và chặn xóa khi mount đã chọn mất hoặc không ghi được.
- Quản trị viên Home Assistant có thể bật **Show in sidebar** để tài khoản HA thường xem Mini NVR qua Ingress. Các tác vụ quản trị NVR vẫn yêu cầu đăng nhập Mini NVR Admin.
- Tài liệu MQTT Discovery phân biệt TLS của Discovery với cổng MQTT 1883 thường dùng cho Event Provider. [Home Assistant](docs/HOME-ASSISTANT.md) · [MQTT](docs/INTEGRATIONS.md)

## v2.9.2.2

- Docker và Home Assistant App tự bật WebRTC và dùng Auto khi trình duyệt chưa lưu giao thức. Docker publish UDP 8189 cùng địa chỉ với Web UI. App dùng IP host từ Supervisor và có tùy chọn `webrtc_hosts`.
- Standalone giữ HLS khi cài mới. Script `standalone-webrtc.py` nhận nhiều `--lan-ip` để phục vụ LAN và VPN cùng lúc. [Thiết lập WebRTC](docs/SMART-LIVE.md)
- Bản phát hành gồm bản sửa phục hồi Smart Audio và ba trạng thái AUD của ứng viên v2.9.2.1.

## v2.9.2.1 (ứng viên)

- Live View hiện AUD xám khi luồng có track âm thanh và chưa phát tiếng, AUD xanh khi đang phát tiếng, và ẩn badge với luồng chỉ có video. Rê chuột lên AUD để xem codec nguồn của luồng SD hoặc HD đang xem.
- Smart Audio thử phục hồi phiên AAC của đúng luồng sau khi MediaMTX đóng và mở lại đường camera. Khi RTSP chưa sẵn sàng, quá trình khôi phục thử lại trong giới hạn 20 giây và giữ mức âm lượng cùng trạng thái tắt tiếng. Journal ghi lý do relay dừng, gồm trường hợp FFmpeg thoát với mã 0.
- Smart Live báo riêng lỗi WHEP, ICE và tình trạng đã kết nối ICE nhưng chưa có khung hình. Standalone có lệnh chuẩn bị override để bật WebRTC trên IP LAN/VPN do quản trị viên chọn. [Smart Live](docs/SMART-LIVE.md)

## v2.9.2

- Home Assistant nhận các entity chỉ đọc qua MQTT TLS. REC SD/HD dùng thời điểm cập nhật segment. Generic Camera dùng endpoint ảnh và video đã xác thực. [Thiết lập HA](docs/INTEGRATIONS.md)
- Smart Live bổ sung Auto và WebRTC. Trình phát kiểm tra frame đã giải mã trước khi báo thành công và chuyển HLS khi Auto gặp lỗi. [Smart Live](docs/SMART-LIVE.md)
- Camera Wizard kiểm tra hai luồng RTSP trước khi lưu. Event Gallery liên kết ảnh sự kiện với clip HD hoặc SD dự phòng. [Camera và gallery](docs/OPERATIONS.md)
- Notification Center hỗ trợ webhook và ntfy. Retention có dry-run, bảo vệ clip và kiểm tra định danh volume trước khi xóa. Hàng đợi NAS/S3 đọc lại bản sao để đối chiếu SHA-256. [Retention và backup video](docs/OPERATIONS.md)

## v2.9.2-rc.1

Bản thử nghiệm trong lab / Lab candidate. Adds TLS MQTT discovery, WHEP with a decoded-frame deadline, ONVIF profile preview, event stills and gallery, notification history, retention dry-run and verified NAS/S3 clip archives. Operator configuration enables outbound traffic, snapshot capture and automatic deletion. See TEST-RESULTS.md for the release gates.

## v2.9.1

- Thêm `nvr-backup.py` cho Standalone để tạo, liệt kê, xóa và phục hồi snapshot cục bộ theo ID hoặc phiên bản. Phục hồi tạo thêm snapshot dự phòng của runtime hiện tại. [Hướng dẫn](DEPLOYMENT.md#quản-lý-snapshot-standalone)

## v2.9.0

- Đóng gói Standalone, Docker và Home Assistant App từ nền v2.9.0-rc.1.
- Sửa redirect phiên Live HLS để trình duyệt giữ đúng host và cổng truy cập khi Docker ánh xạ cổng khác.
- Mở rộng regression Standalone để kiểm tra Header/Footer sau cài và rollback, đồng thời thử nâng cấp từ bản beta.3 đang dùng trên HA1.
- Thêm hướng dẫn VI/EN từ cài đặt đến bản ghi đầu tiên. Kiểm tra ZIP theo Git tree và chạy Quick Start qua trình duyệt với luồng RTSP tổng hợp.
- Xác minh image AMD64/ARM64 có thể pull ẩn danh. Nghiệm thu App v2.9.0 trên HAOS AMD64 gồm Ingress, nâng cấp, rollback, restore sạch, ghi SD/EVENT HD và kho chỉ đọc. [Kết quả v2.9.0](TEST-RESULTS.md#nghiệm-thu-v290)

## v2.9.0-rc.1 — ứng viên phát hành

- Đồng bộ phiên bản ứng viên giữa VERSION, Header, Footer và manifest Web UI.
- Dùng cùng engine, cấu hình và định dạng dữ liệu như beta.3. Phạm vi nghiệm thu theo từng nền tảng được ghi trong báo cáo kiểm thử. [TEST-RESULTS.md](TEST-RESULTS.md#nghiệm-thu-v290-rc1)

- Regression Standalone và fixture container AMD64/ARM64 đạt. Đã kiểm tra nâng cấp, recreate và rollback Docker AMD64 với dữ liệu tổng hợp.
- Tại thời điểm phát hành RC, nghiệm thu Supervisor trên HAOS ghi **NOT RUN** và catalog tiếp tục dùng beta.3. Lượt kiểm tra sau đó đạt cài App, Ingress, nâng cấp, rollback và restore trên HAOS AMD64 sạch. [Nghiệm thu Supervisor bổ sung](TEST-RESULTS.md#nghiệm-thu-supervisor-bổ-sung-cho-v290-rc1)

## v2.9.0-beta.3 — prerelease — 03/12/2026 (giờ Việt Nam)

- Thêm nút VI / EN cạnh nút theme. Đổi ngôn ngữ tại chỗ, lưu lựa chọn riêng và giữ phiên live hiện tại.
- Trên Home Assistant, bản cài mới lưu video tại `/media/mini-nvr`. Backup chỉ chọn App dùng dữ liệu khôi phục trong `/data`. Runtime beta.1 đã dùng thư mục recordings con vẫn đọc cùng kho video.
- Diagnostics container báo lỗi mount chưa sẵn sàng, sai định danh hoặc chỉ đọc. Storage Guard chặn ghi hình và cleanup khi mount không đạt.
- Phát hành ZIP cùng SHA-256 và hai image Docker, Home Assistant App cho AMD64 và ARM64. App Store đặt beta.3 ở mức `experimental`. [Release beta.3](https://github.com/binhtph/mini-nvr/releases/tag/v2.9.0-beta.3)
- Nghiệm thu HAOS VM đạt Ingress, live, ghi hình, playback và kiểm kê backup riêng App. Trên ha2 Supervised, restore cấu hình và ghi SD/EVENT HD đạt với image có sẵn. Restore trên HAOS sạch và pull khi máy đích chưa có image là **NOT RUN**. [Kết quả HAOS và Supervised](TEST-RESULTS.md)
- HA1 đã nâng cấp Standalone từ `v2.8.3.1`. Kiểm tra sau nâng cấp xác minh version, mount, Storage Guard, trạng thái ghi, Event Provider và snapshot rollback về `v2.8.3.1`. Theo dõi 24 giờ và EVENT HD tự nhiên của CAM09 là **NOT RUN** cho beta.3. [Kết quả HA1 production](TEST-RESULTS.md#ha1-production-sau-nâng-cấp-v290-beta3--03122026)

## v2.9.0-beta.1 — candidate trong lab

Thêm Docker và Home Assistant build target, adapter storage và giám sát tiến trình, frontend timezone IANA, endpoint liveness/readiness/storage/camera, JPEG snapshot theo yêu cầu và quy trình kiểm tra image native. Tích hợp catalog trong repo ha-addons trên nhánh feature.

## v2.8.3.1 — Diagnostics 1.2

Thêm **System → Diagnostics** để Admin chạy và đọc báo cáo Quick. CLI nhận diện runtime, hiển thị OnDemand riêng và tổng hợp HLS timestamp, recorder late sample cùng lỗi timestamp khác theo từng path.

## v2.8.3 — 02/12/2026 — `b3b50eb`

- Thêm Reconnect thủ công theo stream SD/HD và nút mở log lọc đúng path. Giữ nguyên Recording Mode khi yêu cầu reconnect. Ghi nhận lỗi phục hồi cấu hình và yêu cầu xác minh riêng HLS/recording.
- Thêm tổng hợp HLS timestamp, recorder late sample và lỗi timestamp khác trong mẫu log MediaMTX được tải. CAM10 từng phục hồi sau tái kết nối RTSP theo bàn giao. Nguyên nhân gốc và độ ổn định dài hạn còn mở.
- Thêm nhiệt độ CPU/SoC từ sysfs và đồng bộ Header/Footer theo `VERSION` trong installer và UI. Installer giữ maintenance lock qua vòng đời nâng cấp. Diagnostics 1.1 giống snapshot v2.8.2 đang dùng để đóng gói.

## v2.8.2 — 02/12/2026 — `c49446a`, cập nhật repo `e89137f`

- Thêm System Logs có giới hạn và redaction, menu theme, hostname động, biểu tượng tài nguyên, chỉ báo RTSP/OnDemand và quan sát lỗi HLS riêng trong Live View. Làm rõ quota mềm, hard cap và dung lượng trống trong UI.
- Commit hậu tag `e89137f` sửa `status.sh` và `web/index.html`. Dùng đúng commit hoặc đúng ZIP khi đối chiếu lịch sử.

## v2.8.1 — 02/12/2026 — `3f7a86d`

- Thêm Diagnostics 1.1 và thao tác Admin restart Backend/MediaMTX có xác nhận, maintenance lock, hàng đợi và xác minh trạng thái sau restart. Luồng backup/rollback giữ cơ chế snapshot.

## v2.8.0 — 02/12/2026 — `c54e2b9`

- Hiện đại hóa UI, theme, sidebar, trạng thái tác vụ, chống gửi trùng và trải nghiệm mobile. Bản này có quy trình UI-only lịch sử và giữ engine 2.7.3.1.

## v2.7.3.1 — 01/12/2026 — `d2341a0`, cập nhật repo `d8b750c`

- Sửa vòng lặp đóng/mở RTSP path SD khi Software Motion và Event/Fallback đổi trạng thái. Tách nhu cầu giữ đầu vào detector khỏi cờ `record`. Chỉ PATCH giá trị thay đổi, dùng cùng chính sách cho apply và reconcile. Commit hậu tag `d8b750c` sửa `status.sh`.
- Chat [Sửa mapping Software Motion](https://chatgpt.com/c/6b0eb4fd-d370-83ec-85d6-5e4dc776a697) ghi lại triệu chứng FFmpeg EOF và quyết định dùng SD để detect, có thể ghi HD theo Event Mode. Bản triển khai của quyết định này được đối chiếu với `server.py` và README mục 14.

## v2.7.3 đến v2.3

| Phiên bản | Thay đổi đã đưa vào source |
| --- | --- |
| v2.7.3 (`4cfe63f`) | Smart Playback Auto SD→HD→SD theo coverage, calendar/timeline hai luồng, bỏ qua hoặc dừng tại gap, giữ lựa chọn SD/HD thủ công và download theo file. |
| v2.7.2 (`fc4c8f8`) | Event đa giao thức, Software Motion, Manual Recording, cấu hình nguồn riêng và fixture kiểm thử provider. |
| v2.7.1 (`7f84efd`) | Kiểm tra ISAPI chỉ đọc, readiness theo motion/center/schedule và fallback khi provider chưa sẵn sàng. |
| v2.7 (`19a408c`) | Các mode ghi theo VMD, post-recording, heartbeat, lịch sử, nhiều nguồn ISAPI cô lập và luồng backup/restore đầy đủ hơn. |
| v2.6 (`2574925`) | Smart Audio, HLS Audio, recording calendar, remux tương thích khi tải hoặc phát. |
| v2.5 (`383a4ab`) | Admin/session, bảo vệ thao tác xóa và live audio, công cụ di chuyển storage. |
| v2.4 (`11dc4aa`, `6b9ebe7`, `4aee50d`) | Aspect ratio, bulk camera management, hotfix hiển thị và vận hành HD nhiều camera. |
| v2.3 (`f7175b4`) | Mốc lịch sử Git sớm nhất trong checkout, với registry động, recording/playback, quản lý quota và triển khai qua shell. |

Các mốc tiếp theo và thiết kế ban đầu của Diagnostics 1.2 được lưu trong [ROADMAP.md](ROADMAP.md).
