# Kiểm thử Mini NVR

## v3.3.0 — Live SD/HD qua MOT/POST và nâng cấp

Baseline v3.2.3 (606f343). Thay đổi chức năng đã được kiểm tra trên PR #54 (e649717), merge 98eaa80.

- **PASS · Windows, MediaMTX API giả lập** — selftest-v2731.py chạy Event SD, Event HD và SD + Event HD với camera động và legacy. Xác nhận MOT/POST chỉ đổi cờ ghi, không bật tắt OnDemand ở path do sự kiện điều khiển. Reconcile không tạo thêm demand, fallback vẫn ghi SD và Storage Guard chặn ghi.
- **PASS · Windows, RTSP loopback giả lập** — selftest-recording-demand.py xác nhận retry sau phản hồi lỗi, SETUP và keepalive qua GET_PARAMETER, rồi giải phóng kết nối khi dừng ghi. Phiên điều khiển chỉ gửi RTSP và không gọi PLAY.
- **PASS · Windows, Chrome và Edge với API giả lập** — selftest-ui.py xác nhận đã bỏ công tắc HD. Đổi 1/4/9/12 ô giữ iframe của camera còn trên khung. Đổi bố cục khi Audio thông minh đang bật giữ phiên audio cùng ô. Tab ở nền giữ nguyên player, Stop và pagehide giải phóng player.
- **PASS · Ubuntu AMD64, MediaMTX v1.22.1 và Chrome, nguồn RTSP tổng hợp** — HLS SD/HD và WebRTC HD dùng cùng player qua MOT/POST. Mỗi luồng dùng một kết nối RTSP tới nguồn. Đóng trình duyệt cuối nhả nguồn sau thời gian chờ. Event HD ghi được khi không có người xem, SD ghi xuyên suốt, HD kết thúc sau POST và VOD giải mã đủ 7 clip HD. Storage Guard chặn ghi khi mất mount. [Job MediaMTX trên PR #54](https://github.com/binhtph/mini-nvr/actions/runs/49207279949/job/151378511426)
- **Nghiệm thu theo tag** — Workflow phát hành kiểm tra lại source ZIP và checksum, Standalone cài mới/nâng từ v3.2.3/rollback, Docker Compose AMD64 và ARM64, pull công khai cả hai image. Image HAOS được kiểm tra vòng đời Supervisor trên VM AMD64 trước khi công bố và cập nhật catalog. Xem kết quả trên GitHub Actions và release notes. Vòng đời Supervisor HAOS ARM64 và HA1 production nằm ngoài phạm vi của lab phát hành.

## 2026-12-14 — Lịch sử sao lưu khi tạm dừng và độ trễ ảnh sự kiện

- **PASS · SQLite trên Windows, provider giả lập** — Kiểm tra dung lượng tự động vẫn cập nhật trạng thái đích đã tạm dừng và tự dọn vẫn được lên lịch. Lịch sử cùng bộ đếm loại cả dòng kiểm tra tự động cũ lẫn mới, giữ kết quả kiểm tra thủ công và tác vụ clip lỗi. Không tạo thêm lần kiểm tra tự động khi lần trước còn chờ.
- **PASS · Python trên Windows, đồng hồ và chụp ảnh giả lập** — Độ trễ lưu được qua tải lại cấu hình. Cấu hình cũ mặc định 0 giây, từ chối giá trị ngoài 0–120. Sự kiện ngắn vẫn được chụp khi đến hạn, đổi độ trễ không tạo ảnh lần hai trong cùng phiên backend.

- **PASS · Chrome và Edge trên Windows, API giả lập** — selftest-ui-language.py kiểm tra nhãn VI/EN, giữ giá trị đang sửa khi tải lại cấu hình và khôi phục giá trị đã lưu sau F5.

## v3.2.3 — Bộ đếm lịch sử sao lưu và tự giữ HD trên Live

Baseline v3.2.2 (ad834d4), nhánh codex/live-hd-history.

- **PASS · SQLite trên Windows, dữ liệu tổng hợp** — Bài test_history_totals trong selftest-archive-destinations.py xác nhận 2.649 tác vụ của một đích, tải 50 dòng mỗi trang, đếm theo trạng thái trên toàn bộ lịch sử và tìm được tác vụ lỗi cũ ở ngoài trang đầu. Tác vụ ẩn, thông báo và dữ liệu của đích khác được loại khỏi bộ đếm của đích đang chọn.
- **PASS · Microsoft Edge và Chrome trên Windows, API giả lập** — selftest-ui.py trên Edge kiểm tra công tắc Live HD ở 390 px, ghi nhớ sau refresh theo hồ sơ trình duyệt, đổi trang camera, ẩn/hiện tab và Stop. selftest-ui-archives.py trên Chrome kiểm tra bộ đếm ở 390 px, lọc được lỗi ngoài trang đầu và giữ các xử lý HTTP 503/504.
- **PASS · MediaMTX giả lập trên Windows** — selftest-v2731.py kiểm tra camera legacy và dynamic, ghi HD qua MOT/POST, REC SD và fallback, reconcile, Storage Guard, nhiều lượt xem, yêu cầu đến trễ và hết hạn của lượt giữ. Hai bài backend này mô phỏng primitive quyền tệp Linux để chạy trên Windows.
- **CI · MediaMTX v1.22.1 AMD64 và Chromium** — Bước Verify Live HLS across POST chạy selftest-live-hd-post.py với RTSP tổng hợp. Kiểm tra video tiếp tục trên cùng phiên HLS, SD tiếp tục ghi, HD kết thúc sau POST và giải mã playlist VOD. Xem kết quả của đúng commit trong GitHub Actions.
- **Nghiệm thu phát hành** — Workflow Publish reviewed candidate kiểm tra Standalone, Docker AMD64/ARM64, Ingress và vòng đời Supervisor trên HAOS AMD64. Đối chiếu kết quả trong release notes.

## v3.2.2 — Bản dịch trạng thái nhiệt độ và tải clip sau Range

- **FAIL → PASS · WSL2 AMD64, Chromium và Microsoft Edge, API giả lập** — selftest-ui-language.py tái hiện dòng tiếng Việt trong EN khi thiếu cảm biến trên main sau PR #51. Ứng viên dịch đúng khi mở Hệ thống → Tổng quan, đổi VI/EN và làm mới số liệu. Hồi quy nhiệt độ CPU/SoC qua selftest-ui-v283.py cũng PASS trên Chromium.
- **FAIL → PASS · WSL2 AMD64, MediaMTX 1.22.1, clip SD tổng hợp** — v3.2.1 lỗi 12/12 lần trên mỗi đích SMB, NFS và MinIO S3 khi dùng cùng HTTP client gọi Range rồi tải. Sau PR #51, đạt 72/72 cặp, gồm 36 trực tiếp và 36 qua Nginx. Mỗi bản tải về đều khớp SHA-256. HEAD và Range ngoài tệp cũng đạt. [PR #51](https://github.com/binhtph/mini-nvr/pull/51)
- Đối chiếu CI của commit gắn tag, ZIP, hai image và bài Supervisor HAOS AMD64 trong release notes. Phép thử WSL và CI dùng dữ liệu lab. Triển khai HA1 và vòng đời Supervisor HAOS ARM64 nằm ngoài phạm vi.

## v3.2.1 — JPEG sự kiện

- **FAIL · baseline v3.2.0, HAOS thật, MediaMTX v1.22.1** — H8C Live SD/HLS chạy 768×432. JPEG MANUAL 640×360 lúc 22:58:36 vẫn xám khi mở riêng.
- **PASS · WSL2 AMD64, FFmpeg 6.1** — selftest-camera-gallery.py tái hiện khung đầu GOP xám bằng H.264 tổng hợp. Đường chụp v3.2.1 thu được chi tiết hồng ngoại đơn sắc ở keyframe kế tiếp và từ chối JPEG thiếu dấu mở. Hồi quy Gallery, Storage Guard và lựa chọn clip hiện có chạy cùng bộ test.
- Điều kiện công bố stable là JPEG mới từ MANUAL và Software Motion trên H8C thật qua HAOS, cùng CI của commit phát hành. Xem release notes để đối chiếu kết quả nghiệm thu sau cùng.

## Nghiệm thu v3.2.0 — MediaMTX 1.22.1

Baseline Mini NVR v3.1.5 (`1c02e34`), MediaMTX 1.21.4. Các bài hồi quy ứng viên dùng RTSP test pattern và ổ ghi riêng.

- **PASS · WSL2 AMD64** — `mediamtx --validate-conf=/mediamtx.yml` đạt với cấu hình Docker/App. Hai target Docker và Home Assistant App build thành công trên AMD64.
- **PASS · WSL2 AMD64, Chromium** — `selftest-live-hd-post.py` xác nhận MediaMTX v1.22.1 qua Control API. Phiên HLS HD tiếp tục qua hết POST cùng source và muxer. SD tiếp tục tạo segment, HD dừng ghi sau POST và FFmpeg giải mã đủ 7 clip HD qua playlist VOD. Luồng đối chứng trở lại OnDemand. Storage Guard chặn ghi khi mount thiếu.
- **PASS · Docker App fixture AMD64** — `deploy/docker/test-readonly-media.sh` xác nhận Media chỉ đọc báo Storage Guard UNSAFE và không ghi video vào `/data`.
- **FAIL · H8C thật trên HAOS, v3.1.5** — Live SD qua HLS hoạt động, nhưng JPEG gốc từ Gallery và ảnh mới qua `/nvr/snapshot/cam01.jpg` đều xám dù trình duyệt giải mã được JPEG 640×360. Quan sát chỉ đọc ảnh và luồng. Đây là hiện tượng đã tái hiện trên bản đang cài.
- **NOT RUN · H8C thật trên ứng viên v3.2.0** — Kiểm tra lại JPEG mới và ảnh sự kiện khi có runtime ứng viên nối camera H8C. Bài HAOS Supervisor CI kiểm tra giải mã ảnh màu với camera mô phỏng. Kết quả của fixture không xác nhận đã sửa lỗi H8C.

## Đọc bản sao đồng thời với upload và dọn clip

Mốc đối chiếu v3.1.4, commit 163ce683. WSL2 Linux AMD64, HTTP loopback với SQLite và đích sao lưu giả lập.

- **PASS** selftest-archive-destinations.py. Cùng đích trả HEAD 200, GET Range 206 và tải đúng toàn bộ clip đã xác minh khi upload clip khác đang chạy. Clip đang upload chỉ xuất hiện sau khi xác minh. Lưu cấu hình cùng kết nối, giữ credential, bật bảo vệ và tạm dừng/tiếp tục ngay trong lúc upload. Đổi thư mục Drive chờ upload xong. Đọc clip khác khi đang dọn và trì hoãn xóa đúng clip đang đọc, kể cả khi đích tạm dừng tải lên. Xung đột tạm thời giữ số lần thử và trạng thái đích.
- **PASS** selftest-advanced.py, selftest-required-archive.py, selftest-config-transfer.py và selftest-ui-archives.py. Hồi quy queue, giới hạn lưu, bằng chứng SHA-256 theo từng đích, Storage Guard, chuyển cấu hình và giao diện sao lưu.
- **NOT RUN** Drive/NAS/S3 thực tế, HAOS Supervisor và HA1 production cho thay đổi này.

## Kiểm thử cục bộ v3.1.5 — Chính sách cloud và màu trạng thái

Mốc đối chiếu v3.1.4. Fixture SQLite và HTTP loopback trên WSL2 AMD64, dùng clip tổng hợp hoặc dữ liệu mẫu.

- **PASS** selftest-archive-destinations.py. Lọc camera và loại clip trước lô 100. Tác vụ cũ kiểm tra lại bật/tắt tự dọn, tuổi, quota, bảo vệ và chế độ Thùng rác/xóa vĩnh viễn. Giữ công việc khi tạm dừng, từ chối upload ngoài phạm vi hiện tại và chờ quota khi không đủ bản cũ có thể dọn. Phát hiện bản sao cloud mất vẫn giữ biên nhận SHA-256.
- **PASS** selftest-ui-archives.py. Chữ đang tải lên cùng màu xanh dương ở thẻ đích và Lịch sử tác vụ. HTTP 503 trong Xem lại có màu đỏ và màu lỗi được xóa khi dừng. Kiểm tra chiều rộng 360, 390 và 1440 px bằng API giả lập.
- **NOT RUN** Google Drive, NAS, S3 thật, HAOS Supervisor và HA1 production cho bản vá này.

## Hàng trạng thái thu gọn và bản dịch EN v3.1.4

Mốc đối chiếu v3.1.3. Kiểm tra cục bộ trên WSL2 với API giả lập và video tổng hợp.

- **PASS** Chromium và Edge (selftest-ui-mobile.py). Ba điều khiển cùng hàng trên sidebar mở. Vòng 16 px không chứa chữ hoặc số, Enter làm mới mà vẫn giữ iframe Live. Hai tên dịch vụ mở đúng mục trong System Overview và không gửi yêu cầu restart. Kiểm tra ở 360, 390, 768 và 1440 px. Thanh tài nguyên khi thu gọn chỉ có CPU, RAM, nhiệt độ và lưu trữ.
- **PASS** Chromium và Edge (selftest-ui-language.py). Kiểm tra Apply, Event snapshots, số đích sao lưu, cả nhãn và đơn vị thời gian ước tính, nút và kết quả restart, trạng thái Diagnostics. Báo cáo Diagnostics gốc không đổi khi chuyển VI/EN.
- **PASS** Chromium (selftest-ui-v281.py và selftest-ui-v283.py). Hồi quy xác nhận Admin, khóa thao tác song song, phục hồi trạng thái restart, Diagnostics và reconnect trên fixture.

## Trạng thái dịch vụ trên thanh bên v3.1.3

- **PASS** Chromium và Edge, 360×800 đến 1440×900 với trạng thái giả lập và video chuyển động tổng hợp. Phân biệt MediaMTX mất kết nối với Mini NVR mất kết nối, kiểm tra đếm ngược và bấm Enter để cập nhật ngay. Phiên phát vẫn giữ khi làm mới số liệu.
- **PASS** Vòng đếm ngược chỉ hiện khi sidebar mở. Thanh tài nguyên dưới màn hình trên mobile và khi thu gọn sidebar giữ đủ ba lối tắt, không chứa vòng đếm ngược.

## Khóa phiên Admin và bản dịch v3.1.3

- **PASS** HTTP loopback trên WSL2 AMD64. Thử mặc định 60 phút, lựa chọn 30/90 phút và tắt khóa khi không thao tác. Thiết lập giữ sau khởi tạo lại. Cập nhật định kỳ MQTT, lịch sử và nhật ký không làm mới phiên. Thao tác có xác thực gia hạn cửa sổ chờ, giữ giới hạn tuyệt đối 8 giờ và xác minh CSRF.
- **PASS** Chromium và Edge với API giả lập. Đổi VI/EN để kiểm tra sidebar và nút Kiểm tra ISAPI. Lưu thiết lập khóa Admin qua bàn phím, tải lại và kiểm tra nhãn theo hai ngôn ngữ. Tên camera do người dùng đặt vẫn giữ nguyên.

## Sao lưu video v3.1.3

- **PASS** WSL2 AMD64 với SQLite và kho giả lập. Xóa thật dòng kết thúc, giữ tác vụ còn thử lại, biên nhận SHA-256 và khóa chống upload trùng. Giữ log thành công khi bản sao còn tồn tại dù log đã cũ. Lỗi mạng không được coi là xóa bản sao.
- **PASS** Retry sau lần lỗi thứ sáu khi còn quota, hoãn khi quota còn đầy bởi bản cũ, bỏ qua bản quá tuổi hoặc ngoài cửa sổ quota, và hủy khi backend xác nhận clip đã mất trên kho local đang hoạt động. Storage Guard từ chối mount lỗi, tác vụ không bị hủy vì mất mount. Giữ ID tác vụ khi chính sách bắt buộc cần xử lý lại.
- **NOT RUN** Google Drive/NAS thực tế, Safari và HA1 production cho các thay đổi sao lưu này.

## Kiểm tra kết nối Google Drive trực tiếp

Ứng viên v3.1.3 dựa trên v3.1.2. WSL2 AMD64, nhà cung cấp giả lập.

- **PASS** Backend trả kết quả Drive trực tiếp khi đích đang tạm dừng hoặc khi tác vụ sao lưu giữ khóa đích. Hai yêu cầu đồng thời chỉ phát một kiểm tra. Hết quyền và lỗi kết nối đều trả thất bại, không lộ nội dung lỗi riêng tư của nhà cung cấp.
- **PASS** Không thêm hoặc đổi các dòng tác vụ trong SQLite khi bấm kiểm tra. Hồi quy sao lưu, thử lại, dọn lịch sử và Remote Playback đạt.
- **PASS** Chromium và Edge ở 360, 390 và 1440 px. Chỉ hiện Kết nối thành công hoặc Kết nối thất bại dưới nút và trong thông báo nổi trên popup. Lịch sử tác vụ và chuông thông báo không có mục mới.
- **NOT RUN** Kiểm tra trực tiếp với tài khoản Google Drive thật, HAOS Supervisor thật và HA1 production cho bản vá này.

## Lưu lựa chọn SD/HD trên Trực tiếp

Ứng viên v3.1.3 dựa trên v3.1.2. WSL2 AMD64, API và luồng HLS giả lập.

- **FAIL trên tag v3.1.2** Chromium mở SD sau tải lại dù Mặc định Live đã lưu HD. Khi chưa có danh sách camera, bộ điều khiển đã ghi đè HD trong phiên.
- **PASS với bản vá** Chromium và Edge qua URL trực tiếp và đường dẫn Ingress giả lập. Chọn HD ở Cài đặt chung rồi mở Live, xác nhận nút hiển thị HD và tile chọn luồng HD ngay cũng như sau tải lại. Đổi SD/HD từ thanh Live rồi tải lại vẫn giữ lựa chọn.
- **PASS với bản vá** Camera chỉ có SD dùng SD mà vẫn giữ lựa chọn HD. Sang trang có camera HD, luồng HD được chọn lại.
- **NOT RUN với bản vá** HAOS Supervisor thật và HA1 production.

## Điều hướng tài nguyên, nút Live và cập nhật mật khẩu Viewer

Ứng viên v3.1.2 dựa trên v3.1.1. Kiểm tra cục bộ trên WSL2 AMD64.

- **PASS** Chromium và Edge, 360, 390, 768 và 1440 px. Ba vùng tài nguyên mở đúng Camera, Tổng quan và Ổ ghi, kể cả khi trước đó đang mở tab con khác. Thử sidebar mở, thu gọn, thao tác bàn phím và chạm.
- **PASS** Chromium và Edge với video tổng hợp. Công tắc nút điều khiển và thông tin camera hoạt động riêng, không tạo lại trình phát và giữ lựa chọn sau tải lại ở VI/EN.
- **PASS** Chromium và Edge với API giả lập. Một ô đổi Viewer dùng phiên Admin hiện tại, ẩn khi chỉ dùng Ingress. HTTP loopback từ chối đổi Viewer khi chưa có phiên Admin, chấp nhận Admin một ký tự và từ chối giá trị trống.
- **PASS** Nginx cô lập dùng cấu hình Standalone. Viewer trống trả HTTP 200, cấu hình có mật khẩu trả 401 khi không có xác thực. Kiểm tra đổi mật khẩu trực tiếp, chuyển từ có mật khẩu sang mở và ngược lại, phục hồi cấu hình khi thử reload lỗi.
- **PASS** Docker AMD64. Viewer ngắn và trống, Admin ngắn, đổi Viewer qua API, mật khẩu cũ bị từ chối và mật khẩu mới giữ sau recreate.
- **PASS** image Home Assistant AMD64. Fixture Ingress chạy khi thiếu Viewer và từ chối đổi Viewer khi chưa bật cổng trực tiếp. Cổng trực tiếp nhận Viewer mới và lưu qua recreate.
- **PASS** HTTP loopback và trình duyệt. Backup không mã hóa cần xác nhận xuất, nhập được khi không có mật khẩu, giữ nguyên kiểm tra quyền Admin. Backup mã hóa cũ vẫn cần đúng mật khẩu.
- **NOT RUN** Cài mới và nâng cấp Standalone toàn trình trên VM trống, Supervisor trên HAOS thật và HA1 production cho các thay đổi này. Bài cài mới và nâng cấp Standalone toàn trình nằm trong `deploy/standalone/test-install.py candidate`.

## Tinh chỉnh giao diện Trực tiếp, Nguồn sự kiện và đích sao lưu

Ứng viên v3.1.1 dựa trên v3.1.0. Các bài hồi quy cục bộ chạy trên WSL2 AMD64 với camera, API và nhà cung cấp giả lập.

- **PASS** Chromium và Edge, 360×800, 390×844, 768×1024 và 1440×900. Bật hoặc tắt thông tin từng ô qua Bộ lọc nâng cao bằng bàn phím, kiểm tra video tổng hợp tiếp tục phát, tải lại để xác nhận lựa chọn đã lưu và thử toàn màn hình.
- **PASS** Chromium và Edge. Trạng thái nguồn sự kiện nằm bên phải, nhấp vào nguồn đang bật mở đúng cấu hình. Menu nguồn tắt vẫn có Khôi phục và Xóa.
- **PASS** Chromium, 360, 390 và 1440 px. Popup đích hiện giữa màn hình, có thẻ kết nối, tìm camera, nút loại clip và ước lượng quota từ mẫu. Kiểm tra payload khi lưu, OAuth JSON, callback Ingress giả lập, lịch sử và nhãn Đang tải lên.
- **PASS** hồi quy SQLite và archive với NAS/Drive giả lập. Bài mẫu dung lượng phân biệt SD, HD và EVENT HD, bỏ clip được bảo vệ và clip ngoài cửa sổ mẫu.
- **PASS** WSL2 AMD64, Chromium và API giả lập, VI/EN. Thẻ đích báo khoảng 7,5 ngày với quota 15 GiB và mẫu 2 GiB/ngày, và báo chưa đủ mẫu cho đích thiếu dữ liệu. `selftest-advanced.py` kiểm tra phạm vi camera và loại clip, giới hạn dung lượng và tuổi tối đa, và ngừng dùng mẫu khi Storage Guard báo kho không an toàn. `selftest-archive-destinations.py` và checksum UI đều đạt.
- **PASS** Chromium và Edge với video tổng hợp. Nút Phóng to, Kết nối lại và Nhật ký giữ vị trí, nhận hover, focus hoặc thao tác cảm ứng khi ẩn thông tin camera. Kiểm tra lưới một và chín ô.
- **PASS** Chromium với API giả lập. Thẻ đích hiện Tạm dừng tải lên / Uploads paused sau khi tạm dừng và bỏ nhãn khi tiếp tục.
- **PASS** API loopback và Chromium/Edge giả lập. Quản lý dịch vụ hiện riêng phiên bản Backend và MediaMTX, cập nhật khi API trả phiên bản mới, và hiện dấu gạch nếu MediaMTX chưa trả phiên bản. Hồi quy điều khiển khởi động lại vẫn đạt.
- **NOT RUN cục bộ** HAOS Supervisor và HA1 production. Kiểm tra phiên bản thực tế trong Docker AMD64/ARM64 và qua HAOS Ingress nằm trong CI và workflow của tag.

## Nguồn sự kiện và giao diện Sao lưu · v3.1.0

Baseline v3.0.5.2. Kiểm thử cục bộ trên WSL2 AMD64 bằng API giả lập hoặc video tổng hợp.

| Hạng mục | Kết quả |
|---|---|
| Chromium và Edge · Camera, Nguồn sự kiện, Live | **PASS.** Menu ba chấm chọn đúng ID qua bàn phím. Nguồn đã tắt chỉ có Khôi phục và Xóa. Form chỉnh sửa chỉ có thao tác lưu. Luồng Live, MQTT Viewer/Admin và tài nguyên qua tiền tố Ingress qua hồi quy. |
| Chromium · Đích sao lưu và lịch sử | **PASS.** Khung 360, 390 và 1440 px, VI/EN. Kiểm tra mở và đóng hộp thoại cài đặt giữa màn hình, hủy bản nháp, ba tab, lưu cấu hình, tạm dừng/tiếp tục tải, chọn đích và dọn lịch sử. Bài OAuth dùng callback và tài khoản giả lập. |
| Chromium và Edge · Xem lại | **PASS.** Nút Làm mới nằm trong nhóm chọn nguồn. Khoảng thời gian trống hiện thông báo VI/EN. Lỗi truy vấn sự kiện có thông báo riêng và danh sách hiện lại khi tải thành công. |
| Chromium · Ổ ghi | **PASS.** Làm mới và Xóa bản ghi nằm giữa thanh tab và dải số liệu. Cả hai ẩn khi mở Sao lưu. Cảnh báo mount và Storage Guard vẫn hiển thị. |
| Event Engine · hai nguồn Software Motion | **PASS.** Hai tiến trình FFmpeg cùng xử lý video tổng hợp. Lấy đủ hai slot, trả slot khi tắt một nguồn, giữ cấu hình khi khôi phục, và kiểm tra fallback SD. Nguồn RTSP được thay bằng video tổng hợp trong bài này. |
| Kho tác vụ SQLite | **PASS.** Kiểm tra lọc theo đích, phân trang, giữ tác vụ đang chạy hoặc có thể thử lại, SHA-256 và trạng thái sau khi dọn lịch sử. |
| Phạm vi môi trường | **NOT RUN cục bộ** HAOS Supervisor, camera thật, Safari và HA1 production. CI kiểm tra Standalone, Docker Compose và image App riêng. Nghiệm thu Supervisor AMD64 phải qua workflow của tag. |

## Kiểm tra nguồn và giao diện lưu trữ · v3.0.5.2

- **PASS** WSL2 AMD64, Chromium và Edge với API giả lập. Chọn được nguồn đang bật mà không cần mở form sửa và gửi lệnh kiểm tra đúng ID, kể cả nguồn đang offline. Nút bị khóa khi không còn nguồn đang bật.
- **PASS** Hủy form đích mới bằng bàn phím và trên mobile; giữ bản nháp khi từ chối xác nhận hủy, trở về danh sách khi xác nhận, không có lệnh lưu từ thao tác hủy. Lịch sử tải lại qua nút **Làm mới** ở VI/EN.
- **PASS** Bỏ dòng đường dẫn/quota ở tab **Ổ ghi**. Tiêu đề vẫn báo lỗi mount khi Storage Guard báo kho không an toàn. **NOT RUN** trên HA1 production và Safari/iPhone.

## Thanh Camera và trạng thái MQTT của Viewer · v3.0.5.1

- **PASS** WSL2 AMD64, Chromium và Edge với dữ liệu giả lập. Kiểm tra vị trí ba nút thêm camera ở desktop/mobile 360 px, điều khiển bằng bàn phím, số camera trực tuyến và đang ghi, SD/HD được tính một lần, camera lưu trữ được loại khỏi bộ đếm. Kiểm tra cả trạng thái mất API và Storage Guard.
- **PASS** Viewer thấy Discovery đang kết nối, làm mới trạng thái và giữ được trạng thái sau khi đăng xuất Admin. API trạng thái chỉ trả cờ bật/tắt và trạng thái kết nối. Cả đọc cấu hình riêng và tắt Discovery bằng phiên Viewer đều bị từ chối.
- **PASS** Mosquitto cô lập trên loopback với MQTT thường và TLS. Giữ tương thích cấu hình, kiểm tra kết nối, retained topics và cleanup. **NOT RUN** trên HA1 production và Safari/iPhone.

## Playback, lưới Live và tùy biến UI · v3.0.5

- WSL2 AMD64, Chromium, dữ liệu tổng hợp. PASS danh sách 180 sự kiện, thumbnail có ảnh/mất ảnh/tắt chụp, focus và nhảy timeline, tải gốc và MP4 + AAC, cột Luồng/Trạng thái, lưới 1/4/9/12 và fullscreen, chuyển tab Camera, màu Storage Guard, biểu tượng Làm mới, tùy biến style không thay iframe và MQTT.
- PASS hồi quy Playback H.264/HEVC, gallery, MediaMTX 1.21.4 với luồng tổng hợp, và UI tại 360/390/768/1440 px. Font local qua đường dẫn trực tiếp và tiền tố Ingress đã kiểm tra bằng fixture Chromium; smoke image kiểm tra WOFF2 qua listener Ingress của App.
- PASS kiểm tra checksum UI và font, bash -n, Python compileall và selftest-paths.sh. Bài lịch sử selftest-ui-deploy.py gọi installer UI 2.8 cũ và bị từ chối đúng như chính sách full upgrade hiện hành. Workflow loại bài lịch sử này.
- Nút Dừng/Phát lại Live có nhãn VI/EN, kiểm tra bàn phím và số iframe trên trang hiện tại bằng fixture Chromium/Edge. MQTT kiểm tra icon làm mới, lưu cạnh ô mật khẩu ở 360 px, kiểu công tắc dùng chung với Đích sao lưu và trở lại trạng thái cũ khi broker trả lỗi.
- Rollback Standalone kiểm tra snapshot trước khi có font và snapshot chứa font, với dịch vụ giả lập ở WSL2.
- Không dùng camera thật, HA1 hay Safari/iPhone thật.

## Hoàn thiện Soft Flat UI khớp 100% demo (3 nền tảng) · v3.0.2

Baseline `ce08321` (`v3.0.1`). Kiểm tra trên WSL2 Ubuntu 24.04.5 LTS AMD64 (`MiniNVR-Beta1-Lab`) với Chromium (Playwright), FFmpeg, Docker Engine và fixture mock/lab cô lập.

| Hạng mục | Phương pháp và kết quả |
| --- | --- |
| Khớp 100% màu sắc, chữ `13px`, nút bấm, layout & hộp thoại modal | **PASS (Chromium mock + đối chiếu 10 ảnh chụp).** Toàn bộ 9 bộ kiểm thử giao diện (`selftest-ui.py`, `selftest-ui-archives.py`, `selftest-ui-language.py`, `selftest-ui-mobile.py`, `selftest-ui-v273.py`, `selftest-ui-v28.py`, `selftest-ui-v281.py`, `selftest-ui-v282.py`, `selftest-ui-v283.py`) đều đạt ở `360×800`, `390×844`, `768×1024` và `1440×900` (VI/EN và Ingress fixture): đầu trang 1 hàng `48px` giữ tên máy chủ + phiên bản + `#headerUpdate` (`↑ x.y.z`, bỏ đồng hồ ngày/giờ), ẩn thanh footer thừa (`<footer class="sr-only">`), bỏ icon thừa trên nút và khối `<details>`, gộp `Cài đặt chung` vào 1 thẻ `.form-row`, `Xem lại` 2 cột, `Lưu trữ` 3 tab (`Ổ ghi · Sao lưu · Tự dọn`), `Tích hợp` 1 màn hình thống nhất, đổi `Video / quota` → `Lưu trữ`, và hiển thị dải tài nguyên `#mobileStats` ở đáy cả trên mobile (`≤ 720px`) lẫn khi thu gọn sidebar desktop (`html.nav-collapsed`) với `scrollWidth === innerWidth`. |
| Kiểm tra trực quan 10 ảnh chụp thực tế | **PASS.** Đã chụp và rà soát trực tiếp `v302-live-dark.png` (kèm `#headerUpdate` cạnh `3.0.2`), `v302-live-light-blue.png`, `v302-overload-red.png` (ngưỡng Vàng/Đỏ + thanh `#mobileStats` khi thu gọn sidebar desktop), `v302-playback.png`, `v302-cameras.png`, `v302-storage-backup.png`, `v302-integrations.png`, `v302-system-overview.png`, `v302-system-settings.png` (khớp bản demo `Cài đặt chung`) và `v302-mobile-360.png`. |
| Hồi quy Python, shell, checksum & packaging | **PASS.** `UI-SHA256SUMS`, `bash -n *.sh deploy/*/*.sh`, `python3 -m compileall -q .`, `selftest-paths.sh`, các bộ `selftest-*.py` backend và kiểm tra đóng gói `deploy/release/package.py`. |
| Standalone, Docker Compose & HAOS Supervisor AMD64 | Chạy trên CI GitHub Actions của PR/tag `v3.0.2` với baseline nâng cấp/rollback `v3.0.1` (ma trận Standalone gồm `v301` commit `ce08321c`, image đa kiến trúc `linux/amd64` + `linux/arm64`, Edge Quick Start, HA Core + ONVIF và KVM HAOS Supervisor AMD64 nâng cấp/cold restore/rollback từ `v3.0.1`). |
| Phạm vi chưa chạy cục bộ | **NOT RUN:** HA1 production (chủ dự án nâng cấp thủ công sau khi phát hành); HAOS ARM64 Supervisor (runner CI không có KVM ARM64). |

## Hợp nhất 6 màn hình Soft Flat theo demo (3 nền tảng) · v3.0.1

Baseline `bbc0217` (`v3.0.0`). Kiểm tra trên WSL2 Ubuntu 24.04.5 LTS AMD64 (`MiniNVR-Beta1-Lab`) với Chromium (Playwright), FFmpeg, Docker Engine và fixture mock/lab cô lập.

| Hạng mục | Phương pháp và kết quả |
| --- | --- |
| Bố cục 6 màn hình · sub-tab gạch chân · bảo toàn 100% tính năng | **PASS (Chromium mock).** Toàn bộ 9 bộ kiểm thử giao diện (`selftest-ui.py`, `selftest-ui-archives.py`, `selftest-ui-language.py`, `selftest-ui-mobile.py`, `selftest-ui-v273.py`, `selftest-ui-v28.py`, `selftest-ui-v281.py`, `selftest-ui-v282.py`, `selftest-ui-v283.py`) đều đạt ở `360×800`, `390×844`, `768×1024` và `1440×900` (VI/EN và Ingress fixture): hợp nhất về đúng 6 mục (**Live View**, **Xem lại**, **Camera & Ghi hình**, **Lưu trữ & Sao lưu**, **Tích hợp**, **Hệ thống**) với sub-tab gạch chân, khôi phục tab/sub-tab sau tải lại trang, giữ đủ 38 `[data-heading-icon]`, switch checkbox, danger button, Smart Audio, Dual-lane Playback, Event Gallery, Archive/Orphan UI và thanh 6 tab cố định dưới đáy + `#mobileStats` ở mobile với `scrollWidth === innerWidth`. |
| Mặt phẳng Soft Flat không viền, 3 màu nhấn & thanh tài nguyên | **PASS (Playwright DOM + kiểm tra ảnh).** Rà soát ảnh chụp `v301-live-dark.png`, `v301-live-light-blue.png`, `v301-overload-red.png`, `v301-playback.png`, `v301-cameras.png`, `v301-storage-backup.png`, `v301-integrations.png`, `v301-system.png` và `v301-mobile-360.png`: các card/bảng dùng mặt phẳng phẳng không viền trên nền `--bg`, `TÀI NGUYÊN` nằm gọn trong chân sidebar desktop với ngưỡng Xanh/Vàng/Đỏ đúng chuẩn (không còn dải `#summary` lặp bên dưới), đổi 3 màu nhấn và Light/Dark/System không tải lại live `iframe`. |
| Hồi quy Python, shell, checksum & packaging | **PASS.** `UI-SHA256SUMS`, `bash -n *.sh deploy/*/*.sh`, `python3 -m compileall -q .`, `selftest-paths.sh`, `selftest-update-check.py`, `selftest-advanced.py`, `selftest-archive-destinations.py`, `selftest-config.py`, `selftest-config-transfer.py`, `selftest-platform.py`, `selftest-required-archive.py`, `selftest-temperature.py`, `selftest-upgrade-version.py` và kiểm tra đóng gói `deploy/release/package.py`. |
| Standalone, Docker Compose & HAOS Supervisor AMD64 | Chạy trên CI GitHub Actions của PR/tag `v3.0.1` với baseline nâng cấp/rollback `v3.0.0` (ma trận Standalone gồm `v300`, image đa kiến trúc `linux/amd64` + `linux/arm64`, Edge Quick Start, HA Core + ONVIF và KVM HAOS Supervisor AMD64 nâng cấp/cold restore/rollback từ `v3.0.0`). |
| Phạm vi chưa chạy cục bộ | **NOT RUN:** HA1 production (chủ dự án nâng cấp thủ công sau khi phát hành); HAOS ARM64 Supervisor (runner CI không có KVM ARM64). |

## Giao diện Soft Flat (3 nền tảng) · v3.0.0

Baseline `334a91a` (sau `v2.9.12` / `330e335`). Kiểm tra trên WSL2 Ubuntu 24.04.5 LTS AMD64 (`MiniNVR-Beta1-Lab`) với Chromium (Playwright), FFmpeg và fixture mock/lab cô lập.

| Hạng mục | Phương pháp và kết quả |
| --- | --- |
| Giao diện Soft Flat & bảo toàn 100% tính năng | **PASS (Chromium mock).** Toàn bộ 9 bộ kiểm thử giao diện (`selftest-ui.py`, `selftest-ui-archives.py`, `selftest-ui-language.py`, `selftest-ui-mobile.py`, `selftest-ui-v273.py`, `selftest-ui-v28.py`, `selftest-ui-v281.py`, `selftest-ui-v282.py`, `selftest-ui-v283.py`) đều đạt ở `360×800`, `390×844`, `768×1024` và `1440×900` (cả VI/EN và Ingress fixture): giữ trọn 6 tab (`GIÁM SÁT` / `QUẢN LÝ`), 6 nhóm cấu hình, 38 `[data-heading-icon]`, switch checkbox, danger button, Smart Audio, Dual-lane Playback và Archive/Orphan UI; không tràn ngang (`scrollWidth === innerWidth`). |
| 3 màu nhấn, thanh tài nguyên Xanh/Vàng/Đỏ & phản hồi nhấn | **PASS (Playwright DOM + kiểm tra ảnh).** Kiểm chứng đổi **Đơn sắc / Xanh / Hổ phách** (`data-accent`) và **Sáng / Tối / Hệ thống** (`data-theme`) không tải lại `iframe` live; bảng `TÀI NGUYÊN` ở chân sidebar và dải `#summary` hiển thị đúng ngưỡng Xanh (`<70%` / `<70°C`), Vàng (`≥70%` / `≥70°C`) và Đỏ (`≥85%` / `≥80°C`); thao tác nhấn kích hoạt `data-pressed="1"` và `.tap-ink` (giữ nguyên `classList` nút); rà soát ảnh chụp Dark, Overload, Light+Blue, Playback và Mobile `360px`. |
| Hồi quy Python, shell, đường dẫn & packaging | **PASS.** `py_compile`, `compileall`, `bash -n *.sh`, `sha256sum -c UI-SHA256SUMS`, `selftest-paths.sh`, `selftest-upgrade-version.py`, `selftest-update-check.py`, `selftest-advanced.py`, `selftest-archive-destinations.py`, `selftest-config.py`, `selftest-config-transfer.py`, `selftest-platform.py`, `selftest-required-archive.py`, `selftest-temperature.py` và `selftest.py`. |
| Standalone, Docker Compose & HAOS Supervisor AMD64 | Chạy trên CI GitHub Actions của PR/tag `v3.0.0` (ma trận Standalone gồm `v2912`, image đa kiến trúc `linux/amd64` + `linux/arm64`, Edge Quick Start, HA Core + ONVIF và KVM HAOS Supervisor AMD64 nâng cấp/cold restore/rollback từ `v2.9.12`). |
| Phạm vi chưa chạy cục bộ | **NOT RUN:** HA1 production (chủ dự án nâng cấp thủ công sau khi phát hành); HAOS ARM64 Supervisor (runner CI không có KVM ARM64). |

## Tự báo bản mới, Drive theo ngày/dọn rỗng, sửa 504/OperationalError và dọn job mất đích · v2.9.12

Baseline `41f50ec` (`v2.9.11`). Kiểm tra trên WSL2 Ubuntu 24.04.5 LTS AMD64 (`MiniNVR-Beta1-Lab`), MediaMTX `1.21.4`, Docker Engine, FFmpeg và Chromium (Playwright), sử dụng media tổng hợp và provider mock/lab cô lập.

| Hạng mục | Phương pháp và kết quả |
| --- | --- |
| Tái hiện 504 / `OperationalError` trên `v2.9.11` | **Tái hiện có bằng chứng.** DB tạm `25.000` job: `v2.9.11` dùng `journal_mode=delete`, `timeout=5s`, `EXPLAIN QUERY PLAN` cho `history` là `SCAN jobs` + `USE TEMP B-TREE FOR ORDER BY`, `clear-archive-history` quét lại toàn bộ `20.000` dòng đã ẩn (`19,6 ms` khi lặp). `monitor()` giữ transaction ghi SQLite qua `media_api()` chậm (`6,2s`), khiến `clear` đồng thời trả **HTTP 500 `{"error": "Lỗi backend; xem journal."}`** (`Request failed: OperationalError`) sau `5,05s`, và `history` dưới khóa `EXCLUSIVE` >5s cũng gặp `OperationalError` sau `5,01s`. UI poll mỗi `1s` không backoff/debounce và `BlockingIOError`/`OSError` gộp chung HTTP 409. |
| Sửa lịch sử tác vụ & phân trang (`2.9.12`) | **PASS.** Bật `journal_mode=WAL`, `busy_timeout=15000`, thêm chỉ mục (`jobs_history_id`, `jobs_history_state`, `jobs_history_kind`, `jobs_clear_finished`, `jobs_cleanup_age`, `jobs_orphan_state`), tách mọi lời gọi `media_api`/`storage_ok` ra ngoài transaction SQLite. `EXPLAIN QUERY PLAN` dùng `SEARCH jobs USING INDEX` (không còn `SCAN jobs` / `TEMP B-TREE`), `history` còn `3,8 ms`, lặp `clear` còn `0,9 ms` (`hidden=0`), và 7 lời gọi đồng thời trong lúc `monitor()` chạy đều trả **HTTP 200 trong 35,8–47,5 ms**. Tách lỗi HTTP 503 (`SQLite lock`), 500 (`query failed`), 409 (`destination`) và UI giữ bảng cũ khi lỗi 504/503 (`selftest-advanced.py`, `selftest-ui-archives.py`). |
| Tự phát hiện bản mới | **PASS (mock).** `selftest-update-check.py` và `selftest-ui-archives.py` (360/390/1440 px + Ingress fixture): so phiên bản số `2.9.10.2 < 2.9.11 < 2.9.12`, bỏ draft/prerelease, cache ETag/304, backoff khi lỗi mạng/429 mà không báo nhầm đã mới nhất, kiểm tra đường dẫn nâng cấp Standalone/Docker/HAOS (`catalogReady` true/false) và link chính thức `binhtph/mini-nvr` trên VI/EN. |
| Drive tên gốc, cây ngày & dọn rỗng | **PASS (mock Drive API).** `selftest-archive-destinations.py`: lưu `camNN/YYYY/MM/DD/<tên-file-local>` theo timestamp ghi và múi giờ cấu hình (kể cả sát nửa đêm), retry sau mất phản hồi, trùng tên giữa SD/HD/EVENT HD không ghi đè, phát Range và xóa được cả clip cũ root/stream/tháng, dọn thư mục rỗng từ lá lên cha đúng `deleteMode` (bỏ qua khi có file người dùng, có subfolder, `nextPageToken`, lỗi 403 hoặc đang upload, không xóa root) và lần ghi sau tạo lại cây thư mục. **NOT RUN** trên tài khoản Google Drive thật (không có credential lab được cấp quyền trong lượt kiểm thử này). |
| Job kẹt sau gỡ đích | **PASS (lab/mock).** `selftest-archive-destinations.py` và `selftest-ui-archives.py`: tái hiện worker nhận việc ngay trước `archive-remove` → chuyển `cancelled` (`DestinationRemoved`), không đưa lại `queued`; thêm đích mới cùng tên không nhận job cũ; Tạm dừng/Ngắt kết nối giữ hàng đợi; Admin **Dọn tác vụ mất đích** (xem trước → xác nhận) hủy đúng job chờ mất đích, giữ nguyên SQLite, `archive_copies` và clip, rồi ẩn bằng **Xóa lịch sử đã kết thúc**. |
| Hồi quy Python & Chromium UI | **PASS.** Toàn bộ `selftest*.py` (bao gồm `selftest.py --hevc`, `selftest-live-hd-post.py`, `selftest-required-archive.py`, `selftest-paths.sh`, `test-retention.py`, `selftest-ui*.py`), `py_compile`, `compileall`, `bash -n`, `UI-SHA256SUMS` và `package.py` đạt. `status.sh` Quick CLI đạt trên thư mục cô lập. |
| Docker Compose & App fixture AMD64 | **PASS (lab AMD64).** Build `docker` & `homeassistant`, `smoke.sh`, `test-readonly-media.sh`, `test-ingress.sh`, `test-first-recording.sh`, `test-upgrade.sh` (nâng từ `v2.9.11` và rollback về `v2.9.11`), và recreate container giữ volume `/data` + `operations.sqlite3` WAL (`archive_copies`, lịch sử, dọn job mất đích). Kết quả build ARM64, nâng cấp Standalone từ `v2.9.11` và HAOS AMD64 Supervisor chạy riêng trong CI GitHub Actions của PR/tag. |
| Phạm vi chưa chạy | **NOT RUN:** HA1 production (theo quy tắc không tự cài/restart/chỉnh DB); Google Drive OAuth thật (thiếu quyền/credential lab); HAOS ARM64 Supervisor (runner CI không có KVM ARM64). |

## Standalone và lịch sử sao lưu · v2.9.11

- PASS trên WSL2 AMD64 với fixture Drive và Chromium. Kiểm tra thư mục tháng, dùng lại thư mục, phát clip cũ, tên tệp, tiến độ cập nhật, công tắc tự làm mới, giữ SHA-256, dọn các mục đã kết thúc và thử lại khi lỗi.
- PASS regression Storage Guard và bảo vệ bản sao bắt buộc bằng dữ liệu tổng hợp.
- Kiểm tra Standalone cài gói qua APT/PyPI, Docker và HAOS Supervisor ghi riêng trong CI phát hành. Cấp quyền Google thật và dữ liệu camera thật không chạy trên lab cục bộ.

## URI chuyển hướng Google Drive · v2.9.10.2

Baseline `64fa0cd` (v2.9.10.1). Kiểm tra trên WSL2 Linux AMD64 với Chromium và dữ liệu tổng hợp.

| Hạng mục | Kết quả |
| --- | --- |
| Đích mới trên LAN | **PASS** · Tên ngắn và IP LAN có hướng dẫn trong UI. URI IP bị chặn khi lưu, JSON có nhiều URI không rõ lựa chọn yêu cầu chọn tay. JSON có một URI hợp lệ tự điền. |
| HTTPS trực tiếp và loopback | **PASS** · Điền đúng URI với hostname, cổng tùy chỉnh, tiền tố reverse proxy, localhost và IPv6 loopback. Khi trang đang dùng HTTP, JSON có một URI đăng ký trùng hostname được ưu tiên. Cấp quyền giả lập mở được từ đúng origin. Bắt đầu từ origin khác hiển thị đúng địa chỉ cần mở, không tạo phiên OAuth. |
| HA Ingress | **PASS** · Fixture Chromium gợi ý relay HTTPS dưới `/local/`, từ chối URI trỏ thẳng vào Ingress, giữ hành vi callback cùng origin và cookie. |
| Dữ liệu và giao diện | **PASS** · Đích đã lưu giữ URI, nhập JSON giữ secret ngoài Web Storage, VI/EN và regressions quản lý đích. `selftest-ui-archives.py`, `selftest-archive-destinations.py`, `selftest-config-transfer.py`, checksum UI và kiểm tra cú pháp. |
| Phạm vi chưa kiểm tại lab cục bộ | **NOT RUN** · OAuth consent trên tài khoản Google thật và HA1 production. Kết quả Supervisor và build phát hành ghi riêng theo workflow của tag. |

## Live HD qua POST · v2.9.10.1 · 07/12/2026

Baseline `8a48ca5`. Lab WSL2 Linux AMD64 chạy Docker Engine và **MediaMTX 1.21.4 AMD64**. Mini NVR dùng UI và backend thật qua proxy HTTP loopback. RTSP H.264 do FFmpeg phát, tín hiệu bật/tắt sự kiện tổng hợp đi qua Event Engine với POST 15 giây. Chạy `python3 selftest-live-hd-post.py` trong môi trường có Docker, FFmpeg và Playwright Chromium.

| Hạng mục | Kết quả |
| --- | --- |
| Live View HD qua hết POST | **PASS** · Chromium mở HLS trước sự kiện. Cùng phần tử video chạy từ 17,3 → 19,6 → 23,1 giây qua mốc hết POST. MediaMTX giữ nguyên thời điểm online của nguồn RTSP và thời điểm tạo HLS muxer. Log không ghi đóng path HD của camera đã bật tùy chọn. |
| Đối chứng OnDemand | **PASS** · Camera thứ hai để mặc định có HD OnDemand lúc chờ. Khi hết POST, config trả về OnDemand và log MediaMTX ghi đóng path HD của camera đối chứng. |
| REC SD, EVENT HD và Playback | **PASS** · Các segment SD nối tiếp từ trước sự kiện đến sau POST. HD ghi trong sự kiện, qua POST rồi tắt recorder. Sau thời gian bảo vệ segment cuối, FFmpeg đọc luồng VOD của Mini NVR và giải mã hết 7 segment HD, gồm segment cuối. |
| Lưu lựa chọn và cấu hình cũ | **PASS** · Bật bằng phím Space, reload trình duyệt, nạp lại cấu hình backend và reconcile vẫn giữ lựa chọn. Tắt công tắc trả về OnDemand. `selftest-v2731.py` kiểm tra file cấu hình cũ, cả camera registry và camera YAML. |
| Chính sách ghi và bảo vệ kho | **PASS** · Khi lab mô phỏng mount mất, ghi SD/HD bị chặn và thiết lập giữ nguồn HD vẫn được áp dụng. `selftest-v2731.py` dùng API mock để xác nhận HD chỉ PATCH `record` khi kết thúc POST, đồng thời kiểm tra Software Motion, fallback và các mode khác. |
| Regression | **PASS** · `selftest-multisource.py`, `selftest-dynamic.py`, `selftest-config-transfer.py`, `selftest.py`, `selftest-aspect.py`, `selftest-platform.py`, `selftest-config.py`, `selftest-ui-language.py`, kiểm tra checksum UI và `git diff --check`. |
| Môi trường bổ sung | **NOT RUN** · HAOS Supervisor/Ingress, HA1, WebRTC, camera/DVR thật và ARM64 cho bản vá này. |

## Multi-destination Backup · ứng viên cục bộ · 07/12/2026

Baseline `v2.9.8`, commit `19d4bf68417b2d65b14bdaca97877b3bd9859f6a`. Kết quả dưới đây áp dụng cho diff cục bộ trên Linux AMD64, với camera, tài khoản và kho thử cô lập. Hai image lab dùng `VERSION=2.9.8` từ baseline.

| Hạng mục | Môi trường và kết quả |
| --- | --- |
| Cấu hình cũ, SQLite và ba đích | **PASS** · `python3 selftest-archive-destinations.py`: giữ job cũ, NAS bị giữ trong I/O vẫn tiếp tục xử lý cloud, thử mất phản hồi sau ghi và phục hồi job khi khởi động lại, định danh không đổi khi đổi tên/credential. Provider trong bài này là mock. |
| Phát lại, seek và xóa theo đích | **PASS** · cùng self-test, HTTP loopback với MP4 tổng hợp: remote-only, Range thường/suffix/416, ffmpeg giải mã hai frame, Auto fallback, cố định nguồn, hai luồng đọc cùng một bản sao, xóa chờ hết reader rồi chỉ tác động đích đã chọn. Xác thực trực tiếp của Nginx được kiểm trong bài smoke riêng. |
| NAS và SMB | **PASS** · NFSv4 thật trên VM Ubuntu Standalone xác minh upload và SHA-256. Fixture riêng với Samba SMB 3 mã hóa kiểm tra upload, đọc lại SHA-256, Range, capacity và xóa đúng scope. `selftest-platform.py` và `selftest-advanced.py` kiểm tra nhận diện mount, mount sai/thay thế/mất/chỉ đọc và các bất biến trên fixture. **NOT RUN** · CIFS mount thật và mount NAS qua Supervisor trong đợt này. |
| S3-compatible | **PASS** · MinIO TLS với CA tạm và versioning: upload, retry, read-back SHA-256, Range và xóa đúng version. Boto3 1.39.0 trong image cũng qua xóa có điều kiện trên bucket không versioning, giữ nguyên object bị thay thế hoặc nằm ngoài namespace. **NOT RUN** · AWS/R2 thật và kiểm tra Object Lock/restore-required end-to-end. |
| Google Drive | **PASS** · OAuth mock kiểm tra state, phiên Admin, callback sau logout và credential tách riêng. Lab Docker AMD64 đã qua cấp quyền trên Google thật, sao lưu một clip tổng hợp, đối chiếu SHA-256 và phát qua Mini NVR. **NOT RUN** · hết hạn/làm mới token có chủ đích, thu hồi quyền, giới hạn quota và Trash/xóa trên Drive thật. |
| Giao diện | **PASS** · Chromium trên WSL2, `selftest-ui-archives.py` ở 360/390/1440 px với API mock. Kiểm tra mục xổ xuống, bàn phím, icon theo nhà cung cấp, lưu NAS cũ qua đúng ID và lưu đích Drive với secret đã có. Các phần OAuth và chính sách thu gọn mặc định. `selftest-ui-mobile.py` ở 360/390/768/1440 px với video fixture. `selftest-ui-language.py` kiểm tra VI/EN, theme, bàn phím và Live. |
| Icon tiêu đề và nhập OAuth JSON | **PASS** · Chromium trên WSL2 ở 360/390/1440 px với dữ liệu giả. Kiểm tra icon tiêu đề tĩnh và động, file Web OAuth hợp lệ, file Desktop/hỏng/quá giới hạn, callback duy nhất và chọn giữa nhiều callback. Secret dùng trường mật khẩu, giữ folder ID, không ghi Web Storage và chỉ gửi các trường của biểu mẫu khi bấm Lưu. **NOT RUN** · nhập JSON thật và cấp quyền lại trên HAOS cho thay đổi UI này. |
| Tải danh sách và gợi ý callback | **PASS** · Chromium với API mock. Admin vào **Lưu trữ & sao lưu** tự thấy danh sách, mỗi đích thu gọn. Viewer không gọi API cấu hình, sau khi có phiên Admin danh sách tự tải. Đích Drive mới tự điền callback cho HTTPS có cổng/prefix và loopback IPv4/IPv6. Đã kiểm tra địa chỉ HTTP trên LAN, HTTPS dùng IP thô, Ingress theo phiên, giữ URI của đích đã lưu và chọn URI từ JSON khi danh sách có nhiều host. **NOT RUN** · cấp quyền thật với URI gợi ý mới trên nhiều host và HAOS. |
| Bố cục footer NAS/S3 trước khi chuyển vào Tổng quan | **PASS** · Chromium ở 360/390/1440 px kiểm tra nhãn, dung lượng clip, quota, trạng thái lỗi/dữ liệu cũ và liên kết đến thẻ **Hệ thống** với API mock. Trên bản sao VM Ubuntu Standalone AMD64, giao diện thật hiển thị riêng NFSv4 và MinIO TLS, cả hai đã kết nối và có một bản sao 26.822 byte với SHA-256 khớp. Footer hiển thị `26.2 KiB / 3.00 GiB` cho NAS và `26.2 KiB / 2.00 GiB` cho S3. Thẻ NAS có dung lượng trống, thẻ S3 báo nhà cung cấp chưa có số liệu. Đã đối chứng trạng thái lỗi của đích có đường dẫn nằm ngoài namespace và mount chỉ đọc. NFS chỉ ghi được sau khi cấp `ReadWritePaths` cho riêng mount lab. SHA-256 clip mẫu `0c0356262737e1f2b7991788dfe5d7923943b3171ca2290a043894a4a52e05cf`. **NOT RUN** · S3 AWS/R2 và lượt thử footer trên HAOS. |
| Trạng thái kho trong Hệ thống → Tổng quan | **PASS** · Chromium với API mock ở 360/390/1440 px. Footer không có nút trạng thái kho. Tổng quan hiện chi tiết kho local và các đích NAS/S3/SMB/Drive, gồm dung lượng, quota, kết nối và hàng đợi. Đã kiểm tra đổi sang Logs, cập nhật trạng thái khi đang xem Logs, kho local khi danh sách đích trống và trạng thái mất mount. Nguồn phát lại S3 vẫn có trong bộ chọn Playback. |
| Hồi quy backend | **PASS** · `selftest.py`, `selftest-v2731.py`, `selftest-v283.py`, `selftest-camera-gallery.py`, `selftest-config.py`, `selftest-backup-archive.py`, `selftest-discovery.py`. Bao gồm playback local, Software Motion, ONVIF/Gallery, cấu hình, snapshot cấu hình và MQTT. |
| Docker và Home Assistant App | **PASS** · Docker recreate, Ingress proxy fixture, build/smoke AMD64 và ARM64 qua CI #28. Restore chỉ App và phát clip remote-only qua Supervisor HAOS AMD64 đã chạy riêng bên dưới. **NOT RUN** · Supervisor HAOS ARM64. |
| Standalone | **PASS** · các self-test Linux và nâng cấp từ tag v2.9.8 trên VM Ubuntu KVM. **NOT RUN** · cài mới ứng viên và rollback trong lượt VM này. |
| Điều kiện bảo vệ dữ liệu | **PASS trên lab** · các đường xóa local chỉ chọn clip khi mọi đích bắt buộc có bằng chứng SHA-256 đúng identity. MediaMTX được cấu hình không xóa native. Xem bài đối chứng và phạm vi kiểm thử bên dưới. |

Bài kiểm tra đích sao lưu dùng video tổng hợp và vùng lưu trữ riêng của lab. Xem kết quả Drive và HAOS AMD64 bên dưới, cùng [hướng dẫn VI](docs/ARCHIVE-STORAGE.vi.md) và [hướng dẫn EN](docs/ARCHIVE-STORAGE.en.md).

### Bảo vệ bản local trước khi đủ bản sao · 07/12/2026

| Kiểm tra | Kết quả |
| --- | --- |
| MediaMTX 1.21.4 thật · Linux AMD64 | **PASS** · `selftest-required-archive.py --mediamtx /path/to/lab/mediamtx` xác nhận đối chứng xóa file mẫu khi bật tuổi native ở mặc định hoặc ở một path riêng. Cấu hình chuyển sang tuổi native bằng 0 giữ file qua hai lần khởi động. API báo 0 dưới dạng chuỗi rỗng với MediaMTX 1.21.4. |
| Cleanup và bằng chứng SQLite · Linux AMD64 | **PASS** · `python3 selftest-required-archive.py` kiểm tra hai đích theo camera/luồng, không chấp nhận proof của identity khác, bảo vệ khi pause/disconnect, khi thiếu hoặc hỏng DB, khi đã có preview cũ, khi còn lease, khi quá tuổi và khi vượt hard quota. Bản sao từng được xác minh nhưng đã xóa từ remote vẫn là bằng chứng giao. Sau khi đích cuối xác minh, cleanup xóa file cũ và giữ file mới nhất. Bài thử dùng tệp/SQLite thật, adapter và lệnh dừng host được giả lập. |
| Mọi đường xóa của ứng dụng | **PASS** · kiểm tra xóa thủ công, quota, xóa camera, advanced retention và cron trên fixture. Job hết hạn từ cấu hình best effort được đưa lại vào queue khi thành bắt buộc. Hồi quy `selftest.py`, `selftest-v2731.py`, `selftest-v283.py`, `selftest-platform.py`, `selftest-dynamic.py`, `selftest-config.py`, `selftest-advanced.py` và `selftest-archive-destinations.py` đạt. |
| Docker và Home Assistant App · AMD64 | **PASS** · build hai target. Docker recreate giữ volume. Override tuổi native qua biến môi trường bị loại bỏ, Control API vẫn báo 0. Smoke App dùng Ingress proxy fixture. |
| UI | **PASS** · `selftest-ui-archives.py`, `selftest-ui-language.py` và checksum tài nguyên. Kiểm tra bằng Chromium với API giả lập. |
| Cài đặt thực tế | **PASS** · cài v2.9.8, nâng cấp Standalone, chạy helper và xác minh bảo vệ clip trong VM KVM AMD64. **NOT RUN** · cài mới ứng viên, rollback, Supervisor HAOS thật và ARM64. |

Standalone cài mới hoặc đã chuẩn bị áp dụng giới hạn tuổi qua Mini NVR. Standalone nâng cấp có thiết lập native cũ cần chạy quy trình chuẩn bị trong [hướng dẫn VI](docs/ARCHIVE-STORAGE.vi.md#giữ-bản-local-đến-khi-sao-lưu-đủ-đích) trước khi bật đích bắt buộc. Phạm vi HD bắt buộc bao gồm cả HD và EVENT HD. Chưa có thao tác bỏ bảo vệ theo phạm vi, manifest phục hồi catalog ở remote hoặc cache/remux.

### Standalone v2.9.8 → ứng viên · VM Ubuntu KVM · 07/12/2026

Ubuntu 24.04.5 LTS AMD64 chạy systemd trong VM QEMU/KVM riêng. Docker Engine 29.1.3, Compose 2.40.3, MediaMTX 1.21.4. Cài baseline từ tag `v2.9.8` (`19d4bf68417b2d65b14bdaca97877b3bd9859f6a`), sau đó dùng `install.sh` từ checkout ứng viên. Ứng viên giữ `VERSION=2.9.8`. Đối chiếu SHA-256 backend và module bảo vệ đã cài với checkout. Helper kiểm thử có SHA-256 bắt đầu `4f701bffe298`.

| Bước nghiệm thu | Kết quả |
| --- | --- |
| Cài baseline và nâng cấp Standalone | **PASS** · Storage Guard báo OK, cấu hình camera và SHA-256 clip H.264/fMP4 tổng hợp giữ nguyên. `install.sh` giữ nguyên thời điểm bắt đầu của container MediaMTX và tuổi native 30 phút. |
| Chuẩn bị retention và recreate MediaMTX | **PASS** · dry run giữ nguyên YAML, `--apply` bị chặn khi MediaMTX còn chạy. Sau khi dừng MediaMTX, helper lưu YAML cũ, chuyển tuổi 1.800 giây vào cleanup Mini NVR và đặt tuổi native bằng 0. Sau recreate, Control API báo zero ở mặc định và các path, clip quá tuổi native cũ vẫn còn nguyên. |
| Xác minh một trong hai đích | **PASS** · cấu hình qua Admin hai đích bắt buộc với hai bucket riêng trên MinIO TLS thật trong VM. Bucket thứ hai chưa tồn tại và job báo `NoSuchBucket`. Với 1/2 dấu xác minh trong SQLite, chạy cleanup bằng khóa cron và chạy `docker compose restart mediamtx`. Clip cũ vẫn còn và SHA-256 không đổi. Preview xóa thủ công chọn 0 clip. |
| Xác minh đủ hai đích | **PASS** · tạo bucket thứ hai, job retry và ghi dấu `sha256-readback`. Tải trực tiếp cả hai object từ MinIO để đối chiếu SHA-256 với clip mẫu. Sau khi đã có 2/2 dấu xác minh, cleanup xóa clip quá tuổi và giữ lại clip local mới nhất. Storage Guard vẫn báo OK. |
| Phạm vi khác | **NOT RUN** · cài mới ứng viên, rollback, ARM64 và Supervisor HAOS thật. Hai đích là hai bucket trên cùng máy MinIO, dữ liệu là fixture tổng hợp. |

### Restore chỉ App có archive · HAOS AMD64 · 07/12/2026

Hai VM HAOS 18.4 mới trên QEMU/KVM, Core và Supervisor 2026.12.0. Image App build từ commit `cdf8bc7ceab1414a997923adb5a0488f1edca180`, giữ `VERSION=2.9.8`. Registry chỉ mở trong lab, manifest digest `sha256:191b842cbd1961600ef092f2c3c152bc3a62ef6493793528e0d89a899ea3bffb`.

| Bài thử | Kết quả |
| --- | --- |
| Backup chỉ App qua Supervisor | **PASS** · App nguồn sao lưu clip H.264 tổng hợp đến MinIO TLS và ghi nhận `sha256-readback`. Archive backup chứa cấu hình camera, chính sách archive, credential tham chiếu và SQLite jobs/catalog. Kiểm kê không thấy video hoặc mục Media. |
| Restore lạnh và bằng chứng đã giao | **PASS** · VM đích chưa có image ứng viên và kho chứa video cũ trước restore. Sau restore, digest khớp registry riêng, cấu hình REC SD + EVENT HD, mapping provider và chính sách đích bắt buộc trở lại. Job hoàn tất, credential riêng và bản ghi checksum đã xác minh vẫn dùng được. Timeline local của khoảng thời gian thử trống, timeline theo đích MinIO hiện clip cũ. |
| Phát clip chỉ còn trên remote qua Ingress | **PASS sau khi khởi động lại Supervisor của VM đích** · phiên HA Ingress thật nhận HTTP 503 ban đầu vì Supervisor chưa nhận diện route đã restore. Sau khi làm mới Supervisor, phiên Ingress trả đúng đích, HTTP 206 cho Range, checksum MP4 khớp và FFmpeg giải mã được hai khung hình. Mã App giữ nguyên. |
| Ghi clip mới sau restore | **PASS** · SD online và ghi trước, trong, sau sự kiện thử. Clip EVENT HD mới và clip SD phát qua MP4 Range 206, ảnh trong Gallery trỏ đúng clip. |
| Ngoài phạm vi | Supervisor HAOS ARM64, Google Drive trên HAOS, full backup có Media và rollback HAOS cho commit này chưa được xác nhận trong lượt thử này. Kết quả CI Docker/App ARM64 là bài container riêng. |

### Google Drive thật · Docker AMD64 trên WSL2 · 07/12/2026

Lab cục bộ dùng Mini NVR `2.9.8` từ ứng viên PR #28 và image ID `sha256:0051e021bba746109444a94bcd9e075e7356038be50d7cd1d13c55871bf1f57b`. Chủ dự án cấp quyền OAuth trên Google bằng tài khoản lab. Phép thử backfill chọn đúng một clip H.264/fMP4 tổng hợp, 31.359 byte.

| Bài thử | Kết quả |
| --- | --- |
| OAuth và sao lưu | **PASS** · Sau callback, đích đã kết nối và có thư mục riêng trên Drive. Preview chọn một clip và job ghi dấu `sha256-readback` trong SQLite. |
| Đối chiếu SHA-256 | **PASS** · Clip local, dấu xác minh trong SQLite và toàn bộ dữ liệu trả từ nguồn Drive đều có SHA-256 `8998d5f604e2c5cece5c53d3c457afe36eb1f09e078d1db5ce63a0d812827c04`. |
| Đọc qua Viewer khi clip vắng khỏi kho local | **PASS** · Tạm chuyển clip mẫu ra khỏi thư mục camera. Nguồn Drive trả HTTP 200 bản đầy đủ và HTTP 206 với `Content-Range: bytes 1024-1151/31359`. 128 byte khớp bản đầy đủ, FFmpeg giải mã 30 khung hình video. Clip mẫu đã được đặt lại chỗ cũ và SHA-256 giữ nguyên. |
| Phát trong Web UI | **PASS** · Tab **Phát lại** hiện một segment khi chọn riêng nguồn Google Drive. **MP4 Range** nhận H.264, hiển thị video 160 × 96 và phát đến hết clip 3,1 giây, không báo lỗi media. |
| Ngoài phạm vi | **NOT RUN** · Chủ động làm hết hạn token để thử refresh, thu hồi OAuth, vượt quota, Trash/xóa tự động và Google Drive trên ARM64 hoặc HAOS. |

### Nhập OAuth JSON và kết nối Drive trực tiếp · 07/12/2026

| Bài thử | Kết quả |
| --- | --- |
| Nhập OAuth JSON trên Docker AMD64/WSL2 | **PASS** · Chủ dự án nhập tệp JSON và lưu cấu hình đích trên UI commit `8b61f7f`. API Admin xác nhận đích đã lưu. |
| Cấp quyền trên đích vừa cấu hình | **PASS khi thử lại** · Lần đầu API chưa nhận refresh token. Với nút mới, chủ dự án thấy callback `Drive connected`. API Admin xác nhận đã lưu quyền ngoại tuyến và giao diện chuyển từ × **Mất kết nối** sang ✓ **Đã kết nối**. |
| Sao lưu một clip và đối chiếu SHA-256 | **PASS** · Docker AMD64/WSL2 với Google Drive thật. Preview và backfill chọn đúng một clip SD H.264 tổng hợp, 31.359 byte. Job hoàn tất và SQLite ghi `sha256-readback` cho tài khoản và thư mục hiện tại. Bản local, biên nhận và dữ liệu đọc lại có cùng SHA-256 `8998d5f604e2c5cece5c53d3c457afe36eb1f09e078d1db5ce63a0d812827c04`. Kho local giữ nguyên. |
| Phát lại từ đích Drive này | **PASS** · Viewer nhận HTTP 200 cho HEAD và GET đầy đủ, HTTP 206 với `Content-Range: bytes 1024-1151/31359` và đúng nguồn Drive. FFmpeg giải mã 30 khung hình. Web UI **Phát lại → MP4 Range** chọn rõ nguồn Drive, phát H.264 160 × 96 đến hết 3,1 giây, không báo lỗi media. |
| Nút cấp quyền một bước và trạng thái kết nối | **PASS (mock)** · `selftest-ui-archives.py` trên Chromium ở 360/390/1440 px kiểm tra ✓, × và nhãn VI/EN cập nhật theo API. Tại 390 px, nhấn Enter trên nút mở thẳng trang cấp quyền giả lập trong tab tách opener. Bài cấp quyền Google thật trên Docker AMD64/WSL2 ở trên. |
| Kết nối lại và giữ thư mục đã gắn | **PASS** · `selftest-archive-destinations.py` giữ ID khi lưu với ô thư mục trống, ngắt rồi cấp quyền lại, báo lỗi nếu thư mục đã gắn mất quyền và giữ khả năng đổi sang ID cụ thể. Với cả lần tạo thư mục bị mất phản hồi và lần thử lại sau khởi động lại, Mini NVR dùng chung một ID và thư mục chỉ sinh một lần trong mô phỏng Drive. |
| Đối chiếu bản vá với thư mục Drive thật | **PASS** · Docker AMD64/WSL2 chạy bản vá với cấu hình thử cô lập. Hai callback giữ cùng ID thư mục và chỉ gọi Drive để đọc tài khoản/thư mục. Trao đổi mã OAuth được mô phỏng bằng quyền của đích lab đã cấp trước đó. **NOT RUN** · cấp quyền mới qua trình duyệt sau bản vá backend. |

### Lịch sử sao lưu, ngôn ngữ và checkbox · 07/12/2026

| Bài thử | Kết quả |
| --- | --- |
| Lịch sử tác vụ sao lưu | **PASS** · `selftest-advanced.py` nâng SQLite cũ tại chỗ và giữ cấu hình, ID, biên nhận và khóa chống lặp. Chỉ loại mục đã hoàn tất hoặc đã hủy khỏi danh sách. Tác vụ đang chờ, đang chạy, tạm dừng, lỗi và lịch sử thông báo vẫn còn. |
| Hiển thị VI/EN, trạng thái và thao tác xác nhận | **PASS (mock API)** · Chromium 360/390/1440 px hiển thị đúng loại/tên NAS, Drive, S3 và nhãn thay thế cho đích đã gỡ. Ô chọn tiếp tục dùng ID. Hoàn tất màu xanh, tạm dừng màu vàng. Đổi ngôn ngữ và thử hủy/xác nhận xóa mục khỏi danh sách. |
| Checkbox | **PASS (mock API)** · Chromium 360/390/1440 px xác nhận các ô thường, ô sinh từ form sao lưu và hai ô MQTT cùng kích thước. Test bàn phím cho Dùng TLS và Xóa mật khẩu đã lưu. Lựa chọn TLS vẫn giữ cổng người dùng nhập. |

### Nút sao lưu, thư mục theo luồng và nút gạt · 07/12/2026

| Bài thử | Kết quả |
| --- | --- |
| Bật hoặc tạm dừng sao lưu | **PASS** · API và Chromium fixture xác nhận đích mới mặc định tắt. Một nút hiển thị ▶ **Đã bật** màu xanh hoặc Ⅱ **Tạm dừng** màu vàng trong VI/EN và giữ focus khi dùng bàn phím. Lưu cấu hình đích giữ trạng thái sao lưu hiện tại. |
| Thư mục Google Drive theo luồng | **PASS (mock Drive API)** · Tạo đúng nhánh `cam01/`, `cam01hd/` và `cam02/`. Thử lại qua khởi động lại sau khi mất phản hồi tạo thư mục vẫn dùng chung ID. Clip cũ ở gốc và clip mới ở thư mục con đều đọc được Range. Tác vụ xóa từ chối thư mục bị chuyển ra ngoài đích. **NOT RUN** · tải clip lên thư mục con trên Drive thật. |
| Đối chiếu clip cũ trên Drive thật | **PASS** · Hai adapter kiểm tra cùng ID thư mục và SHA-256, rồi cùng từ chối phát clip đã ở Thùng rác. **NOT RUN** · đọc Range trên Drive thật với clip cũ còn khả dụng. |
| Nút gạt và nút xóa/gỡ | **PASS (mock API)** · Chromium ở 360/390/1440 px xác nhận các nút gạt cùng kích thước, thao tác MQTT bằng bàn phím và nút xóa có icon × với nền đỏ nhạt. |
| Nút ngắt Google Drive cạnh tài khoản | **PASS (mock API)** · Chromium ở 360/390/1440 px kiểm tra icon × cạnh tài khoản và thư mục, nhãn hỗ trợ VI/EN và xác nhận ngắt. Sau khi ngắt, dòng tài khoản và thư mục vẫn hiển thị, icon × biến mất. NAS giữ thao tác ngắt hiện có. |

### Ứng viên v2.9.9 · Drive và baseline nâng cấp

- **PASS · Google Drive thật, Docker AMD64/WSL2.** Adapter ứng viên dùng phiên OAuth lab đã có và thư mục thử riêng. Hai clip tổng hợp vào `cam01/` và `cam01hd/`, 31.359 byte mỗi clip. SHA-256 đọc lại khớp `8998d5f604e2c5cece5c53d3c457afe36eb1f09e078d1db5ce63a0d812827c04`. Range 128 byte khớp clip local. Khởi tạo lại backend và thử lại giữ nguyên ID, mỗi thư mục còn đúng một clip thử.
- Mốc nâng cấp và rollback là `v2.9.8`. CI chạy FRESH trên máy sạch và kiểm tra hủy, quota thiếu dung lượng, quota không hợp lệ và từ chối thay thế runtime đang hoạt động. Docker Compose và Supervisor dùng manifest baseline đã pin theo digest.

## Kiểm thử v2.9.10.1

- PASS trong container Debian 12 và Ubuntu 24.04 AMD64, cài các thư viện thật và nhận diện NAS, S3, SMB, Drive. Debian xác nhận chạy lại trình cài dependency thành công. CI kiểm thử FRESH và rollback trên VM riêng.

## Kiểm thử bản vá v2.9.10

### Hậu kiểm v2.9.9 · Callback Google Drive trên HAOS

Thay đổi cục bộ trên baseline `db5d7c2`. Các bài fixture kiểm tra bản vá. Kết quả HAOS do chủ dự án xác nhận trên bản đã cài.

- **PASS · WSL2 AMD64, Python** — `python3 selftest-archive-destinations.py` xác nhận callback qua `/local/` giữ định danh đích và thư mục hiện có. API từ chối Origin khác, phiên Admin hết hiệu lực, Admin khác phiên khởi tạo, cookie trình duyệt sai và dùng lại mã. Luồng OAuth trực tiếp vẫn qua regression với Drive giả lập.
- **PASS · WSL2 AMD64, Chromium** — `python selftest-ui-archives.py` mô phỏng Ingress trong iframe với cookie `SameSite=Strict`. Trang `/local/` thực hiện callback cùng nguồn có cookie Ingress, xóa query khỏi thanh địa chỉ và chỉ gửi mã một lần. Nhập JSON bỏ URI Ingress cũ và gợi ý callback mới.
- **FAIL · HAOS thật, HA Ingress** — Google chuyển hướng về callback qua Ingress và Supervisor trả `401 Unauthorized`.
- **PASS · HAOS thật, Nginx Proxy Manager** — ngày 07/12/2026, chủ dự án xác nhận callback HTTPS cố định qua proxy tới cổng web trực tiếp `8088` trả `Drive connected`. Biên bản đã ẩn hostname và tham số OAuth. Kiến trúc VM chưa được xác nhận trong lần kiểm tra này.
- **NOT RUN · HAOS thật với bản vá Ingress** — cài ứng viên trên lab, đặt HTML trong `www`, đăng ký URL HTTPS `/local/mini-nvr-drive-oauth.html` và xác nhận cấp quyền Google thật khi mở Mini NVR từ sidebar.
- **NOT RUN · HAOS thật sau khi kết nối** — sao lưu clip mới, đối chiếu SHA-256 và phát lại từ Drive.

### Bản vá cục bộ · Sao lưu cấu hình chuyển host và hộp thoại Admin

- **PASS · WSL2 AMD64, hai runtime cô lập** — `python3 selftest-config-transfer.py` kiểm tra xuất/nhập AES-GCM với đích NAS/S3/SMB/Drive, token Drive, MQTT Discovery, MQTT Event Provider, thông báo, retention và ảnh sự kiện. Fixture xác minh giữ mật khẩu Admin của host đích, đọc gói v1, từ chối sai mật khẩu, giữ nhóm tích hợp sẵn có và yêu cầu Storage Guard đã chuẩn bị cho đích bắt buộc. MediaMTX và nhà cung cấp từ xa được giả lập.
- **PASS · WSL2 AMD64, Mosquitto loopback** — `python selftest-discovery.py` chạy MQTT thường và TLS, xác minh công bố Discovery và dọn retained topic. **PASS · Chromium** — `python selftest-ui-archives.py` xác minh hiện/ẩn mật khẩu bằng chuột và bàn phím, hủy không gửi mật khẩu và Enter đăng nhập.
- **NOT RUN · Chuyển sang HAOS hoặc host production** — chưa nhập thử gói mới với broker, NAS, S3, SMB hay tài khoản Drive thật trên host đích.

## Nghiệm thu v2.9.8

Baseline phát hành `v2.9.7`. Regression của mã vá trên `e2a97c3` đạt 8/8 job. Dò ONVIF đã qua lab Linux với giới hạn systemd và camera tổng hợp. Bài cài Paho trên Ubuntu 24.04 AMD64 dùng APT thật đạt các nhánh xác nhận, hủy, có sẵn thư viện và lỗi APT. [CI mã vá](https://github.com/binhtph/mini-nvr/actions/runs/47503862246) · [ONVIF](https://github.com/binhtph/mini-nvr/pull/25) · [FRESH](https://github.com/binhtph/mini-nvr/pull/26)

Nghiệm thu bản phát hành dùng VM Ubuntu và image native AMD64/ARM64 cho regression, cùng VM Supervisor HAOS AMD64 cho cài, nâng cấp, restore sạch và rollback. Kết quả theo commit, checksum ZIP và digest image được ghi trong biên bản kèm release. HA1 production v2.9.8 và Supervisor HAOS ARM64 nằm ngoài đợt nghiệm thu này.

## HA1 production sau nâng cấp lên v2.9.7

Ngày 05/12/2026 lúc 13:18 (GMT+7), chủ dự án cung cấp Diagnostics 1.2 Quick sau khi tự nâng cấp Standalone trên HA1. Báo cáo ghi **OVERALL: FAIL**, với **27 PASS, 13 WARN, 1 FAIL, 2 SKIP, 2 INFO**. Lỗi duy nhất được Diagnostics xếp FAIL là timeout của API trạng thái backend. Lượt đọc bổ sung sau đó lấy được trạng thái từng luồng và danh mục snapshot.

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Phiên bản runtime và dịch vụ | PASS | Runtime `VERSION=2.9.7`. Backend, Web UI, MediaMTX và cron đang chạy. Backend health báo `ok=true`. |
| Mount, bind và Storage Guard | PASS | `storageOK=true`. Mount kho ghi đúng cấu hình và bind thực tế của MediaMTX khớp device/inode. Cleanup cron báo `Safety guard OK` trong 5 phút gần nhất. Kho ghi còn 9,60 GiB với hard quota 20 GiB. |
| API trạng thái backend | PASS khi đọc lại | Lượt Quick ban đầu báo `TimeoutError` và bỏ qua mục camera. Yêu cầu đọc trực tiếp `/nvr/status` với timeout 60 giây sau đó trả đủ trạng thái từng luồng. |
| REC SD và HD tại thời điểm đọc lại | PASS cho các luồng có file gần đây | CAM02, CAM07, CAM08 và CAM09 SD cùng CAM01 và CAM06 HD báo `ONLINE`, `record=True`, `recent=True`. CAM10 ở `EVENT_SD` cũng có SD gần đây. CAM11 SD được ghi riêng bên dưới. |
| EVENT HD và playback CAM09 | NOT RUN | CAM09 ở `SD_EVENT_HD`. Lượt đọc lại thấy SD `record=True`, `recent=True` và HD `ONLINE`, `record=True`, `recent=False`. Mốc `last` của HD khoảng 13:28:02 (GMT+7). Chưa xác minh clip EVENT HD mới phát được hoặc REC SD liên tục xuyên suốt sự kiện. |
| CAM09 HD đóng path | WARN | Có 5 lần `path closing` trong mẫu log 10 phút. Chưa có mốc sự kiện và bằng chứng segment để xác định ảnh hưởng. |
| CAM11 RTSP và CAM08 recorder | WARN | CAM11 SD báo `ONLINE`, `record=True`, `recent=False`, mốc `last` khoảng 10:54:04 (GMT+7). Mẫu Quick trước đó có 83 lỗi CAM11 SD, gồm RTSP 404 lặp lại. CAM08 có một lỗi DTS không tăng đơn điệu trong lượt Quick và SD có file gần đây khi đọc lại. |
| Snapshot installer trước nâng cấp | PASS | `backups/latest` trỏ tới `20261205-131004-S1cRn9`. Kết quả `nvr-backup.py list` xác nhận đúng ID, phiên bản rollback **v2.9.5** và loại `installer`. |
| Thử rollback | NOT RUN | Phạm vi lượt kiểm tra là chỉ đọc. |

### HA1 production sau cập nhật commit `cc28ad0`

Ngày 05/12/2026, chủ dự án cập nhật Standalone từ bản phát hành `v2.9.7` lên commit `cc28ad0` và cung cấp kết quả cài đặt cùng lượt kiểm tra chỉ đọc sau cập nhật. Runtime mang phiên bản `2.9.7`. [Commit cập nhật](https://github.com/binhtph/mini-nvr/commit/cc28ad0f419e4e5047fe29b0d5e50783d7f268c6)

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Cập nhật Standalone và backend | PASS | Checkout đúng `cc28ad0`, installer hoàn tất và backend báo `active`. Hai lượt thăm dò cổng 8091 bị từ chối lúc dịch vụ khởi động. Lượt đọc health sau cài đã thành công. Kiểm tra cấu hình Nginx đạt và container Web UI đã khởi động. |
| Storage Guard | PASS | Health trả `storageOK=true` sau cập nhật. |
| Tệp bản vá ONVIF Wizard | PASS | `cmp` xác nhận tệp runtime khớp với checkout và trả `ONVIF_PATCH=OK`. |
| Liệt kê giao diện LAN trong ONVIF Wizard | PASS | Ảnh Web UI HA1 sau cập nhật hiển thị giao diện LAN có địa chỉ IPv4 và tiền tố `/24` trong danh sách. |
| Tìm camera ONVIF | PASS | Cùng ảnh cho thấy danh sách kết quả có ít nhất một camera và ô **ONVIF URL** đã nhận địa chỉ dịch vụ của camera. |
| Thư viện MQTT | PASS | `/usr/bin/python3` import được `paho.mqtt.client` và in `PAHO=OK`. |
| Kết nối MQTT Discovery sau cập nhật | PASS | Chủ dự án xác nhận Web UI HA1 báo **Đã kết nối** sau cập nhật lên `cc28ad0`. |
| Snapshot của lần cập nhật | PASS (installer báo đã tạo) | Installer in ID `20261205-160249-1oCjKc`. Chưa đối chiếu `VERSION` bên trong snapshot hoặc thử rollback. |

## Ứng viên v2.9.7 · 05/12/2026

Baseline v2.9.6. Test ứng viên dùng dữ liệu tổng hợp và môi trường cô lập.

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| UI Chromium trên WSL AMD64 | PASS | 360, 390, 768 và 1440 px. Thanh phần cứng cuối trang, Live VI/EN, cỡ chữ thống nhất, phân trang bằng bàn phím, video tiếp tục khi đổi ngôn ngữ/theme, resize và polling. |
| Admin và Smart Audio | PASS | Chromium mock API. Enter gửi đăng nhập, Hủy và Escape đóng form. Nút đổi màu khi relay bật và trở về màu thường khi tắt. |
| Runtime Home Assistant App AMD64, Docker fixture | PASS | Ingress giả lập có API thật, dữ liệu lab, supervisord thật. Xác minh Admin, restart Backend và MediaMTX, thời gian chờ, log bảo trì, đóng tác vụ chưa xác định và khởi động MediaMTX đã dừng. |
| Standalone thật, Docker đa kiến trúc và Supervisor trên HAOS AMD64 | Chờ CI theo commit/tag | Xem biên bản nghiệm thu phát hành. Bao gồm nâng cấp và rollback về v2.9.6. |
| HA1 production, HAOS ARM64 và Safari thiết bị Apple | NOT RUN | Các môi trường này ngoài lượt nghiệm thu lab. |

## Vòng kiểm thử v2.9.6 · 05/12/2026

Baseline chức năng là v2.9.5. Dữ liệu camera và broker trong các lượt thử dưới đây là fixture lab. [PR nguồn và các lượt CI](https://github.com/binhtph/mini-nvr/pull/23/checks)

| Môi trường và bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Chromium, WSL2 AMD64, Live responsive | PASS | Cùng fixture 10 camera và video tổng hợp có frame chuyển động. Mép trên tile đầu ở 360/390/768/1440 px lần lượt từ 876/861/529/374 px còn 209/204/174/131 px. Kiểm tra không tràn ngang, đổi VI/EN, theme, resize, polling, cùng phần tử video và thời gian phát tiến. Sáu nhóm cấu hình mở được ở 360 px. |
| MQTT Discovery, hồi quy v2.9.5 và bản sửa | PASS | Chromium với API fixture tái hiện host trống khi mở form cũ dù đọc thủ công lấy lại được. Bản sửa đọc khi mở, giữ draft khi polling và chuyển nhóm. Mosquitto thật trên loopback kiểm tra thường/TLS, birth và dọn retained. Nạp lại cấu hình từ file giữ username, secret, cổng và installation ID; API chỉ báo đã lưu mật khẩu. |
| Standalone, Ubuntu 24.04 AMD64 cô lập | PASS | CI ở commit c28a7be đã cài mới, tạo/khôi phục snapshot, nâng từ v2.9.5 và rollback bằng installer snapshot. [Regression](https://github.com/binhtph/mini-nvr/actions/runs/47452171344) |
| NFS và S3, Ubuntu AMD64 | PASS | NFS lab và MinIO HTTPS với clip tổng hợp. Kiểm tra ghi/đọc lại, khôi phục có SHA-256, NAS chỉ đọc/mất mount và S3 offline, giữ nguyên clip local. [Image CI](https://github.com/binhtph/mini-nvr/actions/runs/47452171338) |
| HA1 production, Safari trên thiết bị Apple, Supervisor trên HAOS ARM64 | NOT RUN | Bộ kiểm thử release chạy trên lab. Docker ARM64 và HAOS AMD64 được ghi riêng trong biên bản release theo digest. |

## Ứng viên v2.9.5

Kỳ vọng nâng cấp tại chỗ từ v2.9.4 trên cùng broker. Telemetry hệ thống và camera chuyển vào device Mini NVR hiện có, giữ nguyên từng `unique_id`, topic và entity ID đã lưu trong Home Assistant. Kiểm tra riêng automation theo entity, device trigger và tham chiếu chỉ dùng device ID cũ.

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| MQTT thường và TLS | PASS | `selftest-discovery.py` trên WSL2 AMD64 dùng Mosquitto thật, xác minh kết nối hai giao thức, REC, birth và dọn retained. |
| Nâng cấp MQTT v2.9.4 → v2.9.5 | PASS | Home Assistant Core 2026.12.0 và Mosquitto thật trên WSL2 AMD64. Hai camera chuyển vào device Mini NVR cũ. Registry ID, entity ID đã đổi tên, `unique_id` và tập topic retained đều khớp. |
| Automation Home Assistant | PASS | Trigger trạng thái và trigger device của binary sensor theo UUID entity vẫn chạy sau reload. Template chỉ gọi `device_entities()` bằng ID camera cũ hết khớp sau khi HA bỏ device riêng. Chọn lại device Mini NVR hoặc chọn entity tương ứng khôi phục automation. |
| CI đa nền tảng và nghiệm thu image | NOT RUN | Chờ kiểm thử theo tag và digest. |
| HA1 production ở giai đoạn ứng viên | NOT RUN | Nghiệm thu ứng viên dùng lab. Kết quả sau nâng cấp được ghi riêng trong mục HA1 production bên dưới. |

## HA1 production sau nâng cấp lên v2.9.5

Ngày 04/12/2026 lúc 14:31 (GMT+7), chủ dự án cung cấp Diagnostics 1.2 Quick và danh sách snapshot sau khi tự nâng Standalone từ v2.9.3 lên v2.9.5. Kết quả kiểm tra chỉ đọc ghi 58 PASS, 5 WARN, 0 FAIL và tổng trạng thái WARN.

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Phiên bản runtime và dịch vụ | PASS | `VERSION=2.9.5`. Backend, Web UI, MediaMTX và cron đang chạy. MediaMTX có uptime 19 giờ tại thời điểm đọc. |
| Mount, bind và Storage Guard | PASS | Mount kho ghi khớp cấu hình, bind MediaMTX khớp device/inode và `storageOK=true`. Cleanup cron báo Safety Guard OK. Ổ hệ thống còn 4,92 GiB, kho ghi còn 9,95 GiB và đang dùng 18,82/20 GiB quota. |
| Ghi liên tục SD và HD | PASS | REC SD ở CAM02, CAM07, CAM08, CAM09 và CAM11, cùng REC HD ở CAM01 và CAM06, đều báo `record=True` và `recent=True`. |
| Event Provider CAM09 | PASS | ISAPI kết nối, báo `READY`, `phase=IDLE` và `fallback=False`. REC SD có segment mới. |
| EVENT HD và playback CAM09 | NOT RUN | Luồng HD báo `record=False` khi sự kiện ở `IDLE`. Lượt Quick chỉ quan sát trạng thái và log. |
| CAM09 HD đóng path | WARN | Ba lần `path closing` trong mẫu log 10 phút bao trùm thời điểm nâng cấp. Cần đối chiếu với thời điểm sự kiện và kết nối OnDemand để xác định nguyên nhân. |
| CAM11 timestamp và RTSP | WARN | Mẫu log 10 phút có 4 lỗi và 643 cảnh báo MediaMTX, gồm 641 mẫu đến trễ bị loại, RTSP timeout, EOF và mất gói RTP. CAM11 có segment SD gần đây. Kiểm tra chất lượng phát lại **NOT RUN**. |
| Dịch vụ cấp host | WARN | Diagnostics ghi nhận các systemd unit Proxmox thất bại. |
| Snapshot installer trước nâng cấp | PASS | `backups/latest` trỏ đến `20261204-143004-Kft77M`. `nvr-backup.py list` xác nhận snapshot loại `installer` chứa v2.9.3. |
| Thử rollback về v2.9.3 | NOT RUN | Chỉ đối chiếu con trỏ và phiên bản snapshot. |

## Ứng viên v2.9.4

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| MQTT Discovery và cấu hình cũ | PASS | `selftest-discovery.py` trên WSL2 AMD64 dùng Mosquitto thật với hai listener riêng. Xác minh MQTT thường và TLS, cổng mặc định 1883/8883, cấu hình cũ thiếu trường TLS, kiểm tra tên chứng chỉ, từ chối đổi giao thức khi topic retained còn tồn tại, REC SD, birth và dọn topic. |
| Web UI MQTT Discovery | PASS | `selftest-ui-language.py` chạy Chromium với API mock. Kiểm tra nhãn VI/EN, TLS mặc định, đổi cổng gợi ý bằng bàn phím, giữ cổng tùy chỉnh và tải lại cấu hình MQTT thường. |
| Home Assistant Core và MQTT Discovery | PASS | `deploy/haos/test-core.sh` trên Docker WSL2 AMD64 chạy Home Assistant Core, MediaMTX và Mosquitto thật. REC SD lên `on` qua cả TLS và MQTT thường. Installation ID giữ nguyên khi đổi listener. Entity được dọn khi tắt. |
| CI và nghiệm thu image | NOT RUN | Chờ regression đa nền tảng, build/pull hai kiến trúc và nghiệm thu App theo đúng digest. |
| Broker HA của người dùng và HA1 production | NOT RUN | Các phép thử MQTT ở trên dùng broker lab. |

## Ứng viên v2.9.3

Lab ngày 04/12/2026 dùng HAOS 18.4 AMD64, Supervisor và Core 2026.12.0, image App build tại chỗ, ổ ext4 riêng và luồng RTSP H.264 tổng hợp. Các bài thử production và bài kiểm tra image GHCR theo digest được ghi riêng.

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| HAOS Media riêng, REC SD và EVENT HD | PASS | Supervisor mount ổ theo UUID tại `/media/camera`. SD online và ghi trước, trong và sau sự kiện. Clip mới của hai luồng nằm trên ổ riêng, trả HTTP 206 và giải mã được khung hình. Sự kiện có ảnh và liên kết clip HD trong Gallery. |
| HAOS reboot và gắn lại ổ | PASS | Boot ID đổi. Supervisor tự mount lại ổ riêng. Cả clip REC SD và EVENT HD còn phát được sau reboot và sau khi gắn lại ổ. |
| Mất mount trong lúc ghi | PASS | Storage Guard báo UNSAFE, dừng MediaMTX, từ chối lệnh xóa đã xem trước với HTTP 503. Diagnostics vẫn chạy. Không có clip xuất hiện dưới mount bị tháo hoặc trong `/data`. |
| Sidebar HA và phân quyền | PASS | Tài khoản thuộc `system-users` thấy panel, mở Mini NVR qua Ingress và nhận HTTP 403 khi gửi yêu cầu đổi chế độ ghi. Home Assistant Admin mở Ingress và đăng nhập Mini NVR Admin thành công. |
| MQTT Discovery và cổng 1883 | PASS (lab) | `selftest-discovery.py` chạy trên Mosquitto TLS thật, xác minh entity REC, birth, retained cleanup và disable. Listener plaintext 1883 trên lab không thương lượng TLS. |
| Broker HA của người dùng | NOT RUN | Chưa xác minh giao thức và cấu hình listener 1883 từ Mini NVR App trên đúng host. |
| Hồi quy Python và UI | PASS (lab) | Các self-test backend, Event, Storage Guard và Diagnostics chạy trên WSL AMD64. Hồi quy Chromium dùng API mock cho UI, gồm VI/EN, AUD, playback và mobile. |
| Staging GHCR, ARM64 và vòng đời phát hành | NOT RUN | Chờ CI và bài Supervisor với image theo digest, gồm clean restore, nâng cấp và rollback. |
| HA1 production | NOT RUN | Phạm vi v2.9.3 hiện chỉ gồm lab. |

## Kiểm thử v2.9.2.2

## HA1 production sau khi áp dụng override trên v2.9.2.1

Diagnostics Quick ngày 03/12/2026 do chủ dự án chạy sau khi áp dụng override. Báo cáo có `PASS=57`, `WARN=1`, `FAIL=0`. Cảnh báo thuộc các systemd unit khác của host.

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Cấu hình ICE LAN và Tailscale | PASS | API Control trả `webrtc=true` và đủ hai IPv4 đã chọn. `ss` thấy UDP `*:8189` và signaling TCP `127.0.0.1:8889`. |
| Ghi liên tục và Storage Guard | PASS | `storageOK=True`, mount và bind đúng, Storage Guard vừa chạy. CAM01 HD, CAM02 SD, CAM06 HD, CAM07 SD, CAM08 SD và CAM09 SD đều có `record=True` cùng file mới tại thời điểm đọc. |
| Live WebRTC từ trình duyệt trên cả hai mạng | NOT RUN | Báo cáo chỉ có cấu hình và listener. Bài nghiệm thu cần xác nhận `WebRTC OK` và hình tiến trên một máy LAN và một máy Tailscale. |
| CAM09 EVENT HD tự nhiên và playback | NOT RUN | ISAPI báo `READY` và `IDLE` tại thời điểm đọc. SD có file mới. Chưa có mẫu sự kiện HD mới hoặc kết quả phát clip trong báo cáo này. |

## Kiểm thử ứng viên v2.9.2.1

Phạm vi là checkout sau commit `e3a202a`, trên lab WSL2 AMD64. Docker dùng MediaMTX 1.21.4, luồng H.264/G.711 tổng hợp và Chrome.

| Bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| AUD, Smart Audio và WebRTC | PASS | Image 2.9.2 gốc tái hiện AUD xanh trên HLS bỏ G.711. Ứng viên xác nhận badge chưa xanh trước relay, hiện khi giải mã AAC, tắt ở mức volume 0 và báo chưa phát tiếng khi quay về HLS không tiếng. Thay đổi thật trên path MediaMTX làm RTSP đóng, sau đó Web UI gọi lại audio/start và phát AAC với âm lượng cũ. Bài test mô phỏng WebRTC tắt, xác nhận thông báo và fallback HLS. Các lượt WHEP thật, chặn UDP/signaling, VI/EN, ghi SD, phát và tải MP4 cũng đạt. |
| Standalone nâng cấp 2.9.2 → 2.9.2.1 và rollback | PASS | Cài thật trên fixture WSL2/systemd, kiểm tra VERSION, Header/Footer, Storage Guard và SHA-256 của mediamtx.yml. Override chỉ có hiệu lực sau khi tạo lại riêng MediaMTX. HTTP 8889 bind loopback, UDP 8189 bind đúng IP của lab. Bỏ override đưa WebRTC về trạng thái ban đầu, sau đó snapshot restore về 2.9.2. |
| Hồi quy Event và Storage Guard | PASS | Self-test Audio/Admin, Software Motion qua idle/motion/post/fallback, nhiều nguồn ISAPI và MQTT Discovery trên Mosquitto TLS thật trong lab. |
| Home Assistant Ingress | PASS | Fixture proxy trong Docker trên AMD64. Assets, Admin, HLS live, VOD, MP4 Range và snapshot đạt. |
| HA1 production 2.9.2.1, Supervisor HAOS và ARM64 | NOT RUN | Báo cáo HA1 bên dưới thuộc 2.9.2. |

Bản cập nhật trạng thái Live View đã qua test bố cục tám ô trên Chromium và Quick Start với Chrome/MediaMTX trên Docker AMD64. `selftest-ui.py` kiểm tra tooltip VI/EN, codec riêng của SD/HD và ẩn AUD khi danh sách track cập nhật còn video. `deploy/docker/test-first-recording.sh` kiểm tra luồng SD chỉ có video, AUD xám trên HLS HD có G.711 và AUD xanh khi relay AAC phát tiếng. Tooltip vẫn hiển thị G.711 của nguồn. Với WHEP HTTP 201 và UDP 8189 bị chặn, Auto phát HLS và báo ICE chưa kết nối. Hồi quy ghi SD, phát clip và tải MP4 đạt. Ảnh HA1 do chủ dự án cung cấp ghi nhận phiên 2.9.2.1 trước cập nhật này đang fallback HLS trên tám luồng HD. Nguyên nhân kết nối media trên HA1 chưa được xác minh.

Hồi quy Smart Audio trên Docker WSL2 AMD64 dùng publisher RTSP tổng hợp. `deploy/docker/test-first-recording.sh` dừng publisher HD đến khi yêu cầu mở lại AAC thất bại, rồi khởi động lại publisher. Baseline `89aa43d` **FAIL** vì hết thời gian chờ phiên AAC mới. Bản sửa **PASS** bước khôi phục trên Chrome, gồm phiên mới, âm lượng `0.5`, trạng thái mở tiếng, AAC được giải mã và AUD xanh. `selftest-ui.py` **PASS** cho tooltip VI/EN và luồng chỉ có video. Smart Audio sau RTSP reconnect trên HA1 **NOT RUN**.

## HA1 production v2.9.2, lúc 15:28 ngày 03/12/2026

- Báo cáo Quick do chủ dự án chạy có 10 camera, 20 path, `storageOK=True`, `FAIL=0`. Cam01 HD, cam06 HD, cam02 SD, cam07 SD, cam08 SD, cam09 SD và cam10 SD có cờ ghi cùng file mới gần thời điểm đọc.
- CAM09 ở `SD_EVENT_HD`, ISAPI `READY`/IDLE và SD ghi. HD có mốc file gần đây. Mẫu Quick chưa xác minh nội dung clip EVENT HD.
- MediaMTX có `webrtc=false`. Hai yêu cầu WHEP báo upstream từ chối kết nối. Kho video dùng 19,56/20 GiB. CAM10 có 1.405 cảnh báo mẫu đến muộn ở recorder trong 1.500 dòng log cuối. Tín hiệu file gần đây xác nhận có ghi tại thời điểm đọc, còn tính liên tục của clip cần kiểm tra riêng.

# Nghiệm thu v2.9.2

Tag `v2.9.2` trỏ tới `70883091f6dc3b8e646be388dfae31859136431e`. ZIP tải từ GitHub có SHA-256 `da30adeef32a611474d48be5c2f2864799c11ffd8b135d19dc26b98041c74646`. Nội dung cả 125 tệp khớp từng blob của tag. [PR nguồn](https://github.com/binhtph/mini-nvr/pull/15) · [CI tag](https://github.com/binhtph/mini-nvr/actions/runs/47054185923)

| Nền tảng và bài kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Standalone AMD64 | PASS | Ubuntu 24.04, cài mới, nâng từ v2.9.1, kiểm tra dữ liệu sau nâng cấp và rollback. Regression trên các baseline cũ cũng đạt. |
| Docker và App AMD64/ARM64 | PASS | Build native, smoke, recreate, nâng và rollback Compose, media chỉ đọc, fixture Ingress. Hai index có revision khớp commit và pull ẩn danh được cả hai kiến trúc. Docker `sha256:1d902e550f4daf7aa24d74718ec943e9081a419afe2c7f67c25c9475baf9c41b` và App `sha256:06d3c80b4b8fa593279c42631182dca53383ed684ee202098fb34208f53eb6a2`. |
| Home Assistant Integration | PASS | HA Core 2026.12.0, Mosquitto TLS, LWT khi NVR dừng, khôi phục REC sau reconnect, registry ổn định qua restart Core và dọn retained khi tắt. Chrome hiển thị video tiến trong Generic Camera card của tài khoản lab. |
| Smart Live | PASS | Chrome và Edge trên AMD64 giải mã frame WHEP từ RTSP H.264 tổng hợp, giữ live khi đổi VI/EN, fallback khi signaling lỗi và khi chặn UDP, ghi/phát/tải clip. Trên HAOS chỉ forward HTTP, một WHEP 201 rồi HLS phát dưới đúng prefix Ingress. |
| Camera & Events | PASS | Fixture multicast WS-Discovery và SOAP xác thực, chọn main/sub và probe hai publisher RTSP. Sau restore HAOS, event thủ công tạo JPEG và clip HD đúng camera trong gallery. SD vẫn ghi trước, trong và sau sự kiện. Hai clip mới đúng kích thước SD/HD và mỗi clip giải mã được hai frame khác nhau. |
| Advanced NVR | PASS | Webhook/ntfy, lọc và cooldown, retry sau restart; retention dry-run, clip bảo vệ, sai mount, mount chỉ đọc và lock. NFS và MinIO TLS kiểm tra upload gián đoạn, credential sai, checksum sai, retry tránh trùng và phát lại video đã restore. |
| HAOS AMD64, upgrade và restore lạnh | PASS | Hai VM OVA 18.4, Supervisor 2026.11.0. Cài 2.9.1 rồi nâng đúng digest App 2.9.2, kiểm tra Ingress và clip cũ. Backup chỉ App có cấu hình và loại video. Khi restore, VM đích chưa có image và media; sau restore mapping/provider đúng, timeline trống, gắn lại kho cũ thì clip phát được. Backup toàn hệ thống có clip trong Media. |
| HAOS AMD64, rollback và kho chỉ đọc | PASS | Restore backup trước nâng cấp đưa runtime từ 2.9.2 về 2.9.1 và index `sha256:da8cb89bfc3bb22af5a9f0e98809e58874194a9dbf41dc88884f1d62788afa92`. Provider và playback clip cũ đạt. VM đích dùng media chỉ đọc báo Storage Guard UNSAFE trong Diagnostics; không có MP4 dưới /data. |
| HAOS ARM64, Safari và HA1 production | NOT RUN | HAOS Supervisor dùng VM AMD64. Chrome và Edge dùng Linux AMD64. HA1 tiếp tục ở 2.9.1, EVENT HD tự nhiên của CAM09 vẫn NOT RUN. |

**Catalog chính thức — PASS.** Sau khi validator đối chiếu manifest và PR catalog được merge, một VM HAOS 18.4 AMD64 thứ ba thêm repository, cài Mini NVR từ App Store và chạy đúng digest App ở trên. Tài khoản HA của lab mở được phiên Supervisor Ingress. Phiên bản UI, đăng nhập Admin và Storage Guard đều đạt. Lệnh start của HA CLI có lần hết thời gian chờ; sau đó Supervisor xác nhận App đã started và các bài Ingress đạt. [PR catalog #6](https://github.com/binhtph/ha-addons/pull/6) · [CI catalog](https://github.com/binhtph/ha-addons/actions/runs/47057185291)

# Nghiệm thu v2.9.2-rc.1

Checkpoint `dcbb894` trên nhánh tích hợp. Baseline v2.9.1 là `e0ad37b`. Các bài dưới đây dùng lab và media tổng hợp. [Baseline](https://github.com/binhtph/mini-nvr/actions/runs/47033551274) · [Regression RC](https://github.com/binhtph/mini-nvr/actions/runs/47036409553) · [Image và archive](https://github.com/binhtph/mini-nvr/actions/runs/47036409610)

| Hạng mục | Kết quả | Bằng chứng và giới hạn |
|---|---|---|
| Standalone AMD64 | PASS | Ubuntu 24.04 runner. Cài mới, nâng từ v2.9.1 rồi rollback, kiểm tra runtime, health và dữ liệu fixture. Ba job baseline cũ và candidate cũng đạt. |
| Docker và App image AMD64/ARM64 | PASS | Build hai target trên runner native, recreate, mount chỉ đọc và fixture Ingress. Kiểm thử Chromium dùng AMD64. |
| MQTT Discovery | PASS | Mosquitto TLS thật, kiểm tra installation ID, evidence REC, birth, xóa retained topic của camera và khi disable. |
| Smart Live direct | PASS | Hai luồng RTSP H.264 tổng hợp. Chrome nhận frame WHEP tiến, giữ iframe khi đổi VI/EN, khi chặn signaling tự phát HLS và chỉ POST WHEP một lần. |
| Camera và gallery | PASS | Fixture SOAP kiểm tra main/sub và camera trùng. Gallery kiểm tra clip HD, fallback SD, thiếu clip và hết hạn ảnh. |
| Thông báo và retention | PASS | HTTP receiver trên loopback, cooldown, chọn camera, queue sau restart, retry, dry-run theo loại clip và bảo vệ file. Đây là fixture metadata cho retention. |
| NAS và S3 | PASS | NFSv3 mount thật và MinIO qua HTTPS trên runner AMD64. Clip H.264 tổng hợp, đọc lại đúng SHA-256, khôi phục byte-for-byte, retry không tạo clip trùng, từ chối checksum sai và S3 credentials sai. |
| HA Core 2026.12.0, Mosquitto thật, WSL2 AMD64 | PASS | Discovery qua TLS, REC SD lên `on` sau khi có segment mới, giữ nguyên entity sau restart Core và xóa entity khi tắt Discovery. Generic Camera trả JPEG qua API xác thực và giải mã được hai frame HLS khác nhau từ endpoint của HA camera card. |
| Camera Wizard, mạng Docker riêng trên WSL2 AMD64 | PASS | WS-Discovery multicast, SOAP xác thực, hai publisher RTSP H.264 tổng hợp. Kiểm tra preview main/sub, lưu OFF, sau đó bật ghi SD. |
| HA Core 2026.12.0, LWT và dashboard thật | PASS | Trên WSL2 AMD64, khi dừng NVR, entity về unavailable. Khi NVR chạy lại, installation ID giữ nguyên và REC SD trở lại on. Đăng nhập HA bằng Chrome 158 và xác nhận video có chiều rộng và thời gian phát tăng ngay trong thẻ picture-entity ở chế độ live. Lượt trước trên Chromium Headless Shell không phát được video trên card. |
| HAOS 18.4 AMD64, nâng cấp và Ingress | PASS | Hai VM QEMU/KVM độc lập, Supervisor 2026.11.0. Cài v2.9.1, tạo backup chỉ App, nâng lên RC, xác nhận cấu hình và clip cũ. Qua phiên Ingress của tài khoản HA trong lab đã xác nhận phiên bản, Admin và Storage Guard. |
| HAOS 18.4 AMD64, restore lạnh RC | PASS | App-only backup chứa cấu hình và không có clip. VM đích ban đầu thiếu cả image và media. Sau restore, index digest `sha256:379c4fd5e678fd36168656af9f133072d7dee52a5a19da4ba6a6711ef1aef2e7` khớp GHCR. Mapping SD/EVENT HD và provider khôi phục đúng, timeline trống đến khi gắn kho cũ; clip mẫu trả MP4 Range 206. [CI của tag RC](https://github.com/binhtph/mini-nvr/actions/runs/47036912129) |
| HAOS RC, sự kiện sau restore | PASS | Sau khi đăng nhập bằng tài khoản Admin đã tạo trên VM nguồn, SD vẫn ghi trước, trong và sau sự kiện thủ công. Hai clip mới phát qua MP4 Range. Gallery trả JPEG và trỏ tới clip HD. Bản backup toàn hệ thống chứa clip mẫu trong Media. |
| Smart Live qua Supervisor Ingress trên HAOS RC | PASS | Trên VM chỉ forward HTTP, Chrome nhận đúng một phản hồi WHEP 201 dưới prefix của phiên Ingress. Auto chuyển sang HLS dưới cùng prefix, video có frame và thời gian phát tiếp tục tăng. |
| Rollback Supervisor và media chỉ đọc trên RC | PASS | Restore backup trước nâng cấp đưa App về đúng digest v2.9.1; provider và clip mẫu còn dùng được. Ở VM thứ hai, Diagnostics báo lỗi khi media chỉ đọc, không xuất hiện MP4 trong /data và clip mẫu phát được sau khi gắn lại media đọc/ghi. |
| Chrome và Edge, Docker AMD64 | PASS | Hai lượt Quick Start độc lập trên commit `c0bc063`. Mỗi browser hiển thị frame WebRTC, chuyển HLS khi chặn signaling hoặc UDP, ghi SD, phát và tải clip thật từ hai RTSP tổng hợp. [CI trình duyệt](https://github.com/binhtph/mini-nvr/actions/runs/47050785090/job/144061884135) |
| Safari trên thiết bị Apple thật | NOT RUN | Lab dùng Linux AMD64 và hai trình duyệt Chromium. |

# Nghiệm thu v2.9.1

Tag `v2.9.1` trỏ tới commit `e0ad37b259affb4adeb855de771061a7cb1888a2`. Đã đối chiếu 98 tệp trong ZIP với blob Git. [CI của tag](https://github.com/binhtph/mini-nvr/actions/runs/47024290132)

| Hạng mục | Kết quả | Phạm vi |
| --- | --- | --- |
| Standalone AMD64 | PASS | WSL2 lab chạy systemd và Docker thật. Cài baseline từ ZIP v2.9.0, dùng `install.sh` nâng cấp v2.9.1, đối chiếu Header/Footer, chạy `exercise_snapshots()` và rollback theo ID về v2.9.0. Health và SHA-256 tệp giả trong kho ghi khớp sau rollback. |
| Docker và App AMD64/ARM64 | PASS | CI build native, regression, Quick Start qua Chrome và pull ẩn danh hai kiến trúc. OCI index App `sha256:da8cb89bfc3bb22af5a9f0e98809e58874194a9dbf41dc88884f1d62788afa92`. [CI](https://github.com/binhtph/mini-nvr/actions/runs/47024290132) |
| HAOS AMD64 cập nhật, Ingress, restore sạch và rollback | PASS | Hai VM OVA 18.4 trên WSL2/KVM, Core 2026.12.0 và Supervisor 2026.11.0. Cập nhật v2.9.0 → v2.9.1, chạy Ingress với tài khoản Home Assistant thật trong lab, dùng backup chỉ chọn App và restore khi VM đích chưa có image hay Media. Cấu hình và clip cũ được xác minh, hai RTSP tổng hợp ghi SD/EVENT HD mới và phát MP4 Range. Restore backup trước nâng cấp đưa App về đúng digest v2.9.0. |
| Backup toàn hệ thống và kho chỉ đọc trên HAOS AMD64 | PASS | Bản backup toàn hệ thống chứa clip mẫu ở Media. Kho chỉ đọc làm Diagnostics báo lỗi lưu trữ. Tệp video không rơi vào `/data` và clip cũ phát lại sau khi gắn lại kho đọc/ghi. |
| Manifest catalog | PASS | CI xác nhận App v2.9.1 và hai kiến trúc. Phạm vi diff chỉ gồm Mini NVR. [PR catalog](https://github.com/binhtph/ha-addons/pull/5) |
| Supervisor trên HAOS ARM64 | NOT RUN | CI đã build, kiểm thử container và pull image ARM64. |
| HA1 production | PASS | Sau diễn tập rollback về `2.9.0`, chủ dự án đã nâng lại lên `2.9.1`. Kiểm tra chỉ đọc xác nhận mount, bind, Storage Guard, trạng thái REC SD và phiên bản trong snapshot mới. EVENT HD của CAM09 vẫn **NOT RUN**. |

## HA1 production sau nâng cấp v2.9.1

- **PASS** kiểm tra chỉ đọc do chủ dự án thực hiện. Runtime báo `2.9.1`, endpoint health báo `storageOK=true` và snapshot được kiểm tra có ID `20261203-101928-ynHgWy`, chứa `VERSION` là `2.9.0`.
- **PASS** diễn tập rollback production theo xác nhận của chủ dự án. HA1 được phục hồi từ `2.9.1` về `2.9.0` bằng snapshot `20261203-101928-ynHgWy`. Chủ dự án thực hiện rollback để diễn tập quy trình phục hồi.
- **PASS** kiểm tra chỉ đọc sau rollback do chủ dự án thực hiện. Runtime báo `2.9.0`, mount kho video khớp mount đã ghi nhận, bind MediaMTX khớp device/inode và Storage Guard báo `storageOK=true`. Cả 20 luồng SD/HD báo `ONLINE` tại thời điểm kiểm tra.
- **PASS** trạng thái ghi tại thời điểm đọc. CAM02, CAM07, CAM08 và CAM09 có SD `record=true`, `online=true` và `recent=true`. CAM01 và CAM06 có cùng tín hiệu trên luồng HD liên tục. CAM09 giữ mode `SD_EVENT_HD` và đang ghi SD. Tất cả camera báo `event_active=0`, với CAM09 HD và CAM10 Event SD đều chưa ghi tại thời điểm đọc.
- **NOT RUN** xác minh ghi và playback clip EVENT HD mới của CAM09 trong sự kiện tự nhiên, cũng như tính liên tục của REC SD xuyên suốt sự kiện. Lượt kiểm tra chỉ đọc trạng thái tại một thời điểm.

### Kiểm tra chỉ đọc sau khi nâng lại v2.9.1

- **PASS** theo output do chủ dự án cung cấp. Runtime báo `2.9.1`, mount kho video khớp cấu hình, `MEDIAMTX_BIND_OK=True` và Storage Guard báo `true`.
- **PASS** tín hiệu REC SD tại thời điểm đọc cho CAM02, CAM07, CAM08 và CAM09. Cả bốn luồng SD có `record=True`, `online=True` và `recent=True`. CAM09 giữ mode `SD_EVENT_HD`. CAM10 có `recent=True` và `record=False` tại thời điểm đọc.
- **PASS** kiểm tra phiên bản có trong snapshot mới. Snapshot `20261203-104428-IXB0AG` chứa `VERSION` là `2.9.0`.
- **NOT RUN** kiểm tra ghi và phát clip EVENT HD mới của CAM09, cùng tính liên tục của REC SD xuyên suốt sự kiện tự nhiên. Output lần này chỉ gồm các luồng SD.

Các kết quả v2.9.0 và xác nhận rollback dưới đây thuộc những lượt trước.

## Snapshot Standalone trước khi chốt phiên bản

Ngày 03/12/2026. Checkout làm việc dựa trên `87de94d0b158f0c39b39feaf24fdfd235dbb6c76`. Bản đang phát triển giữ `VERSION` 2.9.0 trong lượt kiểm thử. Video và cấu hình dùng trong lab là fixture.

| Hạng mục | Kết quả | Phạm vi |
| --- | --- | --- |
| Standalone trên WSL2 AMD64 | PASS | Chạy `bash install.sh --project-dir "$RUNTIME_DIR"` trên runtime fixture đang chạy 2.8.3.1. Kiểm tra health và VERSION sau nâng cấp. Chạy `exercise_snapshots()` trong `deploy/standalone/test-install.py` với systemd và Docker thật. `list`, `create`, xóa có xác nhận, restore và rollback theo ID, từ chối phiên bản trùng, checksum sai và khóa đang giữ đều đạt. |
| Snapshot installer cũ và phục hồi khi lỗi | PASS | `nvr-backup.py rollback v2.8.3.1` chọn snapshot installer hợp lệ khi phiên bản là duy nhất. Đối chiếu runtime, service và SHA-256 của tệp giả trong kho ghi. Ca ép lỗi backend bằng snapshot fixture xác nhận tự phục hồi runtime trước thao tác. |
| Regression backup và storage | PASS | `bash -n`, `selftest-paths.sh`, `selftest-lifecycle.py`, `selftest-backup-archive.py`, `selftest-config.py`, `selftest-platform.py`, `selftest-diagnostics.py`. Các self-test dùng fixture hoặc mock tùy phép thử. |
| Cập nhật HAOS qua Supervisor | PASS | VM OVA 18.4 AMD64 trên WSL2/KVM, Core 2026.12.0 và Supervisor 2026.11.0. `ha apps update` từ beta.3 lên image công khai `2.9.0`, digest `sha256:a6ba54f6efa6e9b1b51393ab82ec554f5a3a51416c5190ac6b45d12c173f7a1d`. App chạy, kho ghi sẵn sàng, camera và Event Provider fixture được giữ, clip tổng hợp cũ vẫn phát qua MP4 Range. |
| Rollback HAOS | NOT RUN | Lượt này chỉ kiểm tra cập nhật App theo phạm vi đã chốt. |

**Kết quả bổ sung — Rollback HAOS PASS.** Chủ dự án xác nhận đã chạy rollback thành công trong một lượt riêng. Phiên bản đích và digest chưa được cung cấp cho biên bản này.

Chủ dự án báo HA1 đã nâng cấp Standalone lên v2.9.0 thành công và quyết định bỏ qua rollback, ghi **NOT RUN**. Kết quả này do chủ dự án cung cấp. Toàn bộ thao tác kiểm thử ở trên diễn ra trong lab.

# Nghiệm thu v2.9.0

Tag `v2.9.0` trỏ tới commit `4db6bb04c0238ecf9a97e303a933acdcb5714185`. CI của tag đạt 8 job. ZIP đối chiếu từng tệp với blob Git và xác nhận VERSION, Header/Footer cùng checksum Web UI. [CI của tag](https://github.com/binhtph/mini-nvr/actions/runs/47006027419)

| Hạng mục | Kết quả | Phạm vi |
| --- | --- | --- |
| Linux và Standalone AMD64 | PASS | Cài thật trên VM Ubuntu 24.04. Cài mới, nâng cấp từ v2.8.3.1 và v2.9.0-beta.3 rồi rollback bằng snapshot. Đối chiếu health, VERSION, Header/Footer và dữ liệu fixture. Self-tests, Diagnostics Quick và kiểm tra cú pháp đạt. |
| Docker và Home Assistant App image AMD64/ARM64 | PASS | Hai target build trên runner native. Recreate, media chỉ đọc và Ingress mô phỏng trong CI container. Pull ẩn danh cả hai kiến trúc từ GHCR theo đúng tag/digest và đối chiếu revision với Git. |
| Quick Start trên Docker Compose Linux AMD64 | PASS | Chrome dùng hai RTSP tổng hợp riêng. Đăng nhập, thêm camera SD/HD, xem live, đổi VI/EN trong lúc xem, bật REC SD, phát qua MP4 Range và tải bản ghi đầu tiên. Bản trước sửa tái hiện redirect HLS qua cổng nội bộ. Bản sửa giữ đúng origin khi ánh xạ cổng. Docker Desktop AMD64 cũng đạt cùng luồng với volume Linux riêng. |
| Docker Desktop AMD64 | PASS | Build từ ZIP tại commit 011c32f4892d1cea3884772d913ed7449d01b4f1, nâng cấp beta.3 → 2.9.0, recreate, rồi rollback beta.3 với volume cấu hình mới khôi phục từ tar. Đối chiếu trạng thái sẵn sàng, mapping fixture, settings, hash Admin và tệp đánh dấu kho video. |
| Compose bind thư mục Windows | FAIL | Bài phụ trên Docker Desktop dừng ở bước tạo container khi bind thư mục tạm của Windows. Bài Compose được nghiệm thu trên Linux. |
| HAOS 18.4 AMD64, Home Assistant Core 2026.12.0, Supervisor 2026.11.0 | PASS | Cài App đúng tag/digest trên VM mới, tạo phiên Home Assistant chính thức rồi mở Ingress. Kiểm tra Header/Footer, CSS/JS, Mini NVR Admin và kho ghi. [Ingress](https://github.com/binhtph/mini-nvr/actions/runs/47007257207) |
| Catalog Home Assistant, HAOS AMD64 | PASS | Thêm repository `binhtph/ha-addons` từ App Store của VM mới. Catalog báo `2.9.0`, Supervisor cài đúng digest và mở được Ingress. Hai PR catalog giới hạn trong thư mục `mini-nvr/`. [CI cài từ catalog](https://github.com/binhtph/mini-nvr/actions/runs/47009046835) · [Manifest](https://github.com/binhtph/ha-addons/pull/3) · [Changelog App](https://github.com/binhtph/ha-addons/pull/4) |
| HAOS AMD64, nâng cấp và rollback | PASS | Nâng cấp beta.3 lên v2.9.0 qua Supervisor và restore backup trước cập nhật về đúng digest beta.3. Cấu hình camera, mapping, Event Provider và clip cũ vẫn dùng được. [Vòng đời Supervisor](https://github.com/binhtph/mini-nvr/actions/runs/47007246881) |
| HAOS AMD64, backup riêng App và restore sạch | PASS | Backup có cấu hình và không có video. VM đích chưa có image App và kho video cũ. Sau restore xác nhận đúng digest, SD/HD, mode `SD_EVENT_HD` và provider READY. Timeline trống trước khi gắn lại media. Clip cũ phát được sau khi gắn lại. [Restore sạch](https://github.com/binhtph/mini-nvr/actions/runs/47007246881) |
| HAOS AMD64, ghi mới sau restore | PASS | Hai RTSP H.264 tổng hợp. Kiểm tra REC SD trước, trong và sau khi bật sự kiện thủ công. Clip SD và EVENT HD mới trả MP4 Range 206. [Ghi sau restore](https://github.com/binhtph/mini-nvr/actions/runs/47007246881) |
| HAOS AMD64, backup toàn hệ thống và media chỉ đọc | PASS | Backup toàn hệ thống có chọn Media chứa clip mẫu cục bộ. Kho chỉ đọc làm Diagnostics 1.2 báo Storage Guard UNSAFE. Không ghi rơi vào `/data`. Gắn lại kho đọc/ghi thì phát được clip cũ. [Media và Storage Guard](https://github.com/binhtph/mini-nvr/actions/runs/47007246881) |
| Supervisor trên HAOS ARM64 | NOT RUN | Build, pull và fixture container ARM64 đã chạy. Cần lặp lại cài App, Ingress và restore Supervisor trên HAOS ARM64 sạch nếu cần nghiệm thu nền tảng này. [Hướng dẫn lab](docs/HOME-ASSISTANT.md#haos-acceptance-in-an-isolated-lab) |
| Thiết bị iPhone và camera thật | NOT RUN | Lượt v2.9.0 dùng Chrome và RTSP tổng hợp. Khi cần kiểm model cụ thể, lặp lại Live SD/HD và Playback trên iPhone qua Ingress hoặc LAN với camera lab. |
| HA1 production | NOT RUN | Lần triển khai HA1 được ghi nhận gần nhất là beta.3. |

Bài Quick Start có thể chạy bằng `bash deploy/docker/test-first-recording.sh` từ checkout với image `mini-nvr:docker` đã build. Kiểm tra đường chuyển v2.8.3.1 và beta.3 dùng full installer, cùng driver `deploy/standalone/test-install.py`. CI giữ `selftest-ui-deploy.py` cho installer chỉ cập nhật UI của v2.8 ngoài nhóm nghiệm thu v2.9.0. [PR nguồn](https://github.com/binhtph/mini-nvr/pull/8) · [CI của tag](https://github.com/binhtph/mini-nvr/actions/runs/47006027419)

Các lượt HAOS v2.9.0 dùng VM OVA x86_64 dùng một lần và image `ghcr.io/binhtph/mini-nvr-ha:2.9.0` với OCI index `sha256:a6ba54f6efa6e9b1b51393ab82ec554f5a3a51416c5190ac6b45d12c173f7a1d`. Quy trình nâng cấp và restore dùng các lệnh `ha store apps install`, `ha apps update`, `ha backups new --app` và `ha backups restore --app`. Image v2.9.0 vắng trên VM đích trước restore và đúng digest xuất hiện sau restore. Video và cấu hình thử nghiệm chỉ nằm trong lab.

## Kiểm kê gói bàn giao

- Giữ tests, fixture mã nguồn, kho mẫu trong tài liệu, workflow và changelog. Không có tệp LICENSE được Git theo dõi trong baseline để mang sang gói.
- Đã tải gói từ release draft và đối chiếu 97 tệp với tag. SHA-256 của `mini-nvr-2.9.0.zip` là `94117459799a07550cd9f661ba5c95d431392bd6db316aec7579ae60f760d0df`.
- Không có tệp tạm, cache, log, bản ghi hay backup nào được Git theo dõi cần xóa. `mini-nvr-2.8.3.1.zip`, `mini-nvr-haos-2.9.0-beta.1-lab.zip` và `mini-nvr-haos-2.9.0-beta.2-lab.zip` ở checkout là gói cũ giữ để đối chiếu. Log chẩn đoán, backup và cache Python là dữ liệu cục bộ. Các tệp này vẫn nằm trên đĩa và đứng ngoài ZIP bàn giao.
- `python3 deploy/release/package.py --output-dir artifacts/package` kiểm kê ZIP theo Git tree, kiểm tra tín hiệu credential, đồng bộ VERSION/Header/Footer và đối chiếu SHA-256 Web UI. Khi thư mục đầu ra đã có gói, chọn thư mục mới. [Quy trình đóng gói](docs/RELEASE-PROCESS.md#build-an-auditable-zip)

## Nghiệm thu Supervisor bổ sung cho v2.9.0-rc.1

- **PASS Ingress.** Cài RC trên HAOS AMD64 mới, đăng nhập Home Assistant bằng tài khoản lab, mở Ingress và xác nhận Admin, phiên bản và kho ghi. [Ingress RC](https://github.com/binhtph/mini-nvr/actions/runs/47005359078)
- **PASS cài mới và restore lạnh.** Hai VM QEMU AMD64 chạy HAOS 18.4, Core 2026.12.0 và Supervisor 2026.11.0. VM nguồn chạy đúng image `ghcr.io/binhtph/mini-nvr-ha:2.9.0-rc.1`. Backup chỉ chọn Mini NVR, có registry và cấu hình App và không có video.
- **PASS khôi phục dữ liệu và kho media.** VM đích chưa có image Mini NVR và không có media cũ. Sau restore, image khớp digest OCI `sha256:bbf2787da0dc6159160be3c91ae872ed910e5cf94b283faba67d984904c78cd3`. Camera fixture và ánh xạ nguồn sự kiện được phục hồi. Timeline không hiện clip cũ khi kho trống. Sau khi gắn lại media tổng hợp, clip cũ trả MP4 Range 206. [Run Supervisor restore](https://github.com/binhtph/mini-nvr/actions/runs/46969591742)
- **PASS ghi mới sau restore.** Dùng hai nguồn RTSP H.264 tổng hợp trên HAOS AMD64. Kiểm tra REC SD trước, trong và sau khi kích hoạt sự kiện thủ công. Clip SD và EVENT HD mới đều phát qua MP4 Range 206. [Run ghi hình sau Supervisor restore](https://github.com/binhtph/mini-nvr/actions/runs/47003465734)
- **PASS nâng cấp và rollback qua Supervisor.** Trên cùng loại VM, nâng cấp từ beta.3 lên RC giữ cấu hình SD + EVENT HD, Event Provider và kho video. Restore bản backup riêng App trước nâng cấp đưa phiên bản về beta.3, đúng digest, và vẫn phát clip cũ. Lượt này cũng lặp lại restore sạch và ghi SD/EVENT HD sau restore. [Run Supervisor upgrade và rollback](https://github.com/binhtph/mini-nvr/actions/runs/47003819119)

Kết quả dưới đây ghi theo bản và môi trường đã kiểm tra trước đó.

# Nghiệm thu v2.9.0-rc.1

| Môi trường | Kết quả | Bằng chứng |
| --- | --- | --- |
| Linux và Standalone | PASS | Regression engine, Diagnostics và Chromium. Cài mới RC, nâng cấp từ v2.8.3.1 và rollback snapshot, kiểm tra lại health, phiên bản và dữ liệu fixture. |
| Docker và Home Assistant App image | PASS | Hai target build trên runner AMD64 và ARM64. Kiểm thử container gồm Docker recreate, media chỉ đọc và Ingress mô phỏng. |
| Docker Desktop AMD64 | PASS | Nâng cấp từ image beta.3 trên GHCR sang RC build từ commit ứng viên, recreate và rollback về beta.3. Sau rollback, volume cấu hình mới được khôi phục từ tar trước nâng cấp. Readiness, fingerprint camera/settings/Admin và tệp mẫu trên volume video riêng được kiểm tra ở mỗi bước. |
| Supervisor trên HAOS ở thời điểm phát hành RC | NOT RUN | Khi công bố RC chưa có VM sạch. Xem lượt nghiệm thu bổ sung ở trên để biết các mục đã chạy sau đó. |

Các lượt kiểm thử trước khi cập nhật báo cáo dùng commit ứng viên 4b2cdb4cc607f1c2a1cb1e9faf4dc32a07b233a5. Kết quả beta.3 bên dưới giữ nguyên môi trường và phiên bản. [CI Linux và Standalone](https://github.com/binhtph/mini-nvr/actions/runs/46948045732) · [CI AMD64 và ARM64](https://github.com/binhtph/mini-nvr/actions/runs/46948057632)

# Candidate 2.9.0-beta.3 — 02/12/2026

### App trên HAOS VM — Ingress và hai camera test

- **PASS Ingress.** Trong phiên Chrome đã đăng nhập trên HAOS VM do người dùng xác định, đường dẫn sidebar Mini NVR mở giao diện trong iframe Ingress qua HTTPS. Header và Footer hiển thị `2.9.0-beta.3`, nút VI/EN xuất hiện và mục Hệ thống hiển thị dữ liệu backend, MediaMTX API online và storage Mounted. Ổ root và storage hiện 4.68 GiB trống tại thời điểm quan sát.
- **PASS live SD/HD.** Sau khi chủ dự án xác nhận hai camera test, Chrome hiển thị hình và `HLS OK` trên cả H8C (`cam01`) và C1C (`cam02`) ở hai chất lượng qua Ingress. MediaMTX online, camera sẵn sàng 2/2.
- **PASS H8C ghi SD + EVENT HD.** Trước thử, H8C ở `SD_EVENT_HD`, `REC SD`, provider `EVT RDY`. Kích hoạt `MANUAL` 60 giây lúc 23:13:53 ngày 02/12/2026 theo giờ Việt Nam. H8C báo `REC SD+HD` trong lúc thử rồi trở về `REC SD`, `Event/Post 0`; C1C giữ `REC HD`. Các đoạn SD liền kề trên timeline bắt đầu lúc 23:13:07, 23:14:10 và 23:15:14, đều `Ready`. Đối chiếu liên tục dựa trên trạng thái ghi và timeline ước tính từ tệp.
- **PASS playback qua MP4 Range.** H8C phát SD qua mốc sự kiện (23:13:52 đến 23:13:56). Đoạn EVENT HD bắt đầu lúc 23:13:54, dài khoảng 59,9 giây, chuyển từ `Pending` sang `Ready` rồi phát đến ít nhất 23:14:03. C1C phát bản ghi HD từ mốc chọn 23:13:53 và đồng hồ phát tiến đến ít nhất 23:13:58.
- **Quan sát timeline.** Mốc `MANUAL` đứng trước thời điểm bắt đầu tệp HD khoảng một giây theo giờ hiển thị. Chọn tệp HD trong danh sách segment để xác nhận playback của chính sự kiện. Chỉ tạo một lần ghi sự kiện trên H8C, giữ cấu hình và dữ liệu hiện có.

### Backup riêng App trên HAOS VM

- **PASS kiểm kê backup Supervisor.** Bản backup Supervisor, tạo lúc 23:21 ngày 02/12/2026 theo giờ Việt Nam, có dung lượng 10.240 byte. Metadata ghi `partial`, một App `cad69782_mini_nvr` phiên bản `2.9.0-beta.3` và danh sách thư mục rỗng. Kiểm kê lớp ngoài cùng và hai gói lồng của App và Supervisor xác nhận không có mục Media, thư mục video hoặc tệp video.
- **PASS đối chiếu cấu hình trong backup với Ingress đang truy cập.** Backup có `cameras.json`, `registry-recovery.json`, `settings.json`, cấu hình runtime và Event Provider. Cả H8C (`cam01`) và C1C (`cam02`) đều có khai báo SD/HD. Mode lần lượt là `SD_EVENT_HD` và `HD`. Provider software được bật với mapping `cam01=SD`. Quota tổng 2 GiB và cấu hình kho video trỏ `/media/mini-nvr`. Ingress trên VM hiện tại hiển thị hai camera online, H8C `REC SD` và `EVT RDY`, C1C `REC HD`, provider `SWM` và mapping `cam01=SD`. Đối chiếu chỉ đọc, không ghi lại cấu hình hay kích hoạt sự kiện mới.

### Restore App trên ha2 — Home Assistant Supervised ARM64

- **PASS đối chiếu cấu hình sau restore.** Chủ dự án đã thực hiện restore. Kiểm tra trực tiếp qua Ingress của App `cad69782_mini_nvr` xác nhận App `2.9.0-beta.3`. Bảng Configuration có H8C (`cam01`, kênh 1) và C1C (`cam02`, kênh 1), cả hai là `MANAGED` và có `SD + HD`. Live View báo `ONLINE / ONLINE` cho cả hai và MediaMTX online. Đối chiếu theo ID, kênh và loại luồng, không in URL RTSP.
- **PASS mode ghi và Event Provider sau restore.** Bảng Recording báo H8C `SD_EVENT_HD · EVT RDY` và `REC SD`, C1C mode `HD` và `REC HD`. Provider `H8C · SWM` báo `Connected`, mapping `cam01=SD`, `1/1 sources connected · 1 cameras mapped` và các mode đã đồng bộ. Các kết quả khớp với cấu hình kiểm kê trong backup. Toàn bộ kiểm tra chỉ đọc.
- **PASS H8C tiếp tục ghi SD khi kích hoạt EVENT HD sau restore.** Trên ha2, kích hoạt một sự kiện `MANUAL` 60 giây lúc 23:39:11 ngày 02/12/2026 theo giờ Việt Nam. H8C hiển thị `REC SD+HD`, `MANUAL`, `Event/Post 1` rồi tự trở về `REC SD`, `Event/Post 0`, `Fallback 0`. Timeline SD có hai đoạn `Ready` bắt đầu lúc 23:38:32 và 23:39:32, mỗi đoạn khoảng 60 giây, nối với đoạn SD mới bắt đầu lúc 23:40:32. MP4 Range phát đoạn SD qua mốc bắt đầu sự kiện. Kiểm tra tính liên tục dựa trên timeline ước tính và trạng thái ghi quan sát được.
- **PASS playback clip EVENT HD mới sau restore.** Chọn đúng segment HD bắt đầu lúc 23:39:12, muộn hơn mốc `MANUAL` khoảng một giây theo giờ hiển thị. Segment dài 60,0 giây, chuyển từ `Pending` sang `Ready`. MP4 Range qua Ingress hiển thị hình H8C và thời gian phát tiến đến 23:39:22 (0:10/1:00). Giữ nguyên cấu hình và dữ liệu có sẵn.
- **PASS tag và digest image sau restore.** SSH xác nhận host `ha2` (`aarch64`) và container `app_cad69782_mini_nvr` đang `running`, dùng `ghcr.io/binhtph/mini-nvr-ha:2.9.0-beta.3` trên `linux/arm64`. Đã đọc metadata bằng `docker container inspect` và `docker image inspect` theo image ID của chính container. GHCR trả OCI index có cả `linux/amd64` và `linux/arm64`. SHA-256 tính từ nội dung index và manifest ARM64 khớp digest do GHCR trả về.
  - **OCI index của tag**, khớp `RepoDigests` trên ha2: `sha256:872715345edf540de4cece250c76b98a460bea2b6afda5bd9d854d7cec7f191b`.
  - **Manifest `linux/arm64`** trong index: `sha256:4e5eadf5982a112fb15b871ad905654461717f00bd3f110b78b1113785082641`.
  - **Config digest của manifest ARM64**, khớp image ID container đang chạy: `sha256:ed79e316e020563facb5928eb4c5c2e5c32eb2094afa462f38fcc19dcc942cec`.
- **PASS đối chiếu log lúc restore. Supervisor dùng image beta.3 đã có trên ha2.** Theo giờ Việt Nam ngày 02/12/2026, Supervisor 2026.11.0 ghi `Downloading docker image` cho beta.3 lúc 22:12:59. App catalog đã chạy lúc 22:23:52 với cùng image ID ARM64. Lần restore bản backup này diễn ra từ 23:29:58 đến 23:30:47. Supervisor ghi `Attaching to` image beta.3 lúc 23:30:15 và khởi động App restore với cùng image ID. Log trong cửa sổ restore không có `Restore/Install of image` hay `Downloading docker image` cho App này. Docker events cũng không có sự kiện image beta.3 trong cửa sổ đó. Nhánh restore chỉ gọi import hoặc pull khi thiếu image local. [Mã restore của Supervisor 2026.11.0](https://github.com/home-assistant/supervisor/blob/2026.11.0/supervisor/apps/app.py#L1564-L1583)
- App được xác minh sau restore có slug `cad69782_mini_nvr`. Kết quả lịch sử của App catalog `77be1eeb_mini_nvr` ghi riêng bên dưới. Đối chiếu image và log chỉ đọc. Chủ dự án quyết định bỏ qua bài restore beta.3 trên HAOS VM sạch, bao gồm phép thử pull khi máy đích chưa có image. Bài gắn lại kho video sau restore vẫn chưa chạy.

### App từ catalog trên ha2 — Home Assistant Supervised ARM64

- **PASS catalog và Ingress.** App `77be1eeb_mini_nvr` đã có trong Supervisor ở phiên bản `2.9.0-beta.3`. Image thực tế là `ghcr.io/binhtph/mini-nvr-ha:2.9.0-beta.3`, OCI index digest `sha256:872715345edf540de4cece250c76b98a460bea2b6afda5bd9d854d7cec7f191b`. Đã cấu hình và khởi động App chính thức với registry rỗng. Sau khi mở **Open Web UI** trong Chrome, Ingress hiển thị trang Live View, nút VI/EN và Header/Footer đúng beta.3.
- **Recording readiness bị chặn.** Root còn 2.89 GiB. Storage Guard dừng MediaMTX theo ngưỡng 3 GiB, `/nvr/ready` trả HTTP 503 trong khi container healthy và Ingress vẫn mở được. Live camera, recording và playback thực tế **NOT RUN** trong lần thử này.
- Kho video lồng của Mini NVR Lab đã tồn tại trước thử và vẫn hiện diện sau thử. Supervisor báo Lab `unknown` ngay từ đầu, với source local còn trong store. Không thay đổi App Lab hay cấu hình camera.
- **Kiểm tra lại ha2.** Root còn 3.21 GiB và MediaMTX đã chạy trước khi thực hiện dọn cache hay restart. `/nvr/ready` trả HTTP 200 với `ready: true` và `storageOK: true`. Control API phản hồi, registry App chính thức vẫn rỗng và bốn chu kỳ Storage Guard gần nhất báo OK. Lần kiểm tra này chỉ đọc.

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| VI/EN desktop, mobile, bàn phím và theme | PASS | Chromium fixture trên Linux. Cả hai ngôn ngữ ở 360/390 px, toast động, tên camera fixture nguyên văn, giữ nguyên iframe live và giữ theme/ngôn ngữ qua reload. |
| Regression Linux | PASS | Các suite trong workflow đã chạy bằng BuildKit Linux với Chromium và FFmpeg. Bài HEVC, path fixture và checksum UI đạt. |
| Standalone cài mới | PASS | Installer chạy trên Ubuntu 24.04 WSL lab với systemd và Docker riêng. Backend, JS, VERSION và storage health đạt. |
| Standalone nâng cấp và rollback | PASS | Từ `52a7301cbcd8784e14087ee20c6f8a65c91cf43c` lên beta.3 và rollback. Registry fixture, admin hash, viewer hash và tệp kiểm tra được đối chiếu. |
| Container App với media chỉ đọc | PASS | Docker Desktop AMD64. Backend liveness đạt, Storage Guard báo UNSAFE, Diagnostics ghi rõ mount bị chặn và không có video dưới `/data`. |
| HAOS Ingress | PASS | Chrome đã đăng nhập tải được Web UI beta.3 và dữ liệu trạng thái backend trên HAOS VM. |
| HAOS cài mới độc lập, nâng cấp và rollback | NOT RUN | Dùng App beta.3 đã được người dùng cài trên VM. |
| HAOS live SD/HD, ghi và playback trên hai camera | PASS | H8C ghi SD và clip EVENT HD mới. C1C ghi HD. Playback hai camera qua MP4 Range. |
| Backup riêng App qua Supervisor HAOS | PASS | Kiểm kê backup 10.240 byte và hai gói lồng. Có cấu hình khôi phục của hai camera và provider. Không có Media hoặc tệp video. |
| Backup toàn hệ thống chọn Media qua Supervisor HAOS | NOT RUN | Chưa kiểm tra nội dung archive toàn hệ thống có chọn Media. |
| Cấu hình sau restore riêng App trên ha2 Supervised | PASS | Đối chiếu trực tiếp qua Ingress của `cad69782_mini_nvr`. Hai camera có SD/HD, mode ghi khớp backup và provider software `Connected`, mapping `cam01=SD`. |
| Restore riêng App trên HAOS sạch | NOT RUN | Chủ dự án quyết định bỏ qua đối với beta.3. Kết quả restore trên ha2 Supervised được ghi riêng. |
| Ghi SD liên tục và playback EVENT HD mới sau restore trên ha2 Supervised | PASS | Kích hoạt một sự kiện H8C 60 giây, đối chiếu ba đoạn SD liền kề và phát clip HD mới qua MP4 Range. |
| Tag và digest image đang chạy sau restore trên ha2 Supervised | PASS | Tag beta.3 và `RepoDigests` khớp OCI index trên GHCR. Image ID khớp config digest của manifest `linux/arm64`. |
| Nguồn image khi restore trên ha2 Supervised | PASS | Supervisor dùng image beta.3 có sẵn. Log ghi lần pull trước restore, attach khi restore và image ID trùng App catalog. |
| Pull trong restore khi máy đích chưa có image | NOT RUN | Thuộc bài restore HAOS VM sạch được bỏ qua đối với beta.3. Lần restore trên ha2 sử dụng cache. |
| Kho video sau restore | NOT RUN | Chưa kiểm tra timeline khi thiếu kho cũ hoặc gắn lại kho. |
| Media không ghi được trên HAOS | NOT RUN | Bài Docker media chỉ đọc được ghi ở hàng riêng. |

Kiểm thử HAOS VM dùng hai camera thật đã được chỉ định. Regression, browser smoke và kiểm thử media chỉ đọc trên Docker dùng fixture. Báo cáo không chứa mật khẩu, RTSP URL có xác thực, log hệ thống đầy đủ hoặc bản sao backup.

## HA1 production sau nâng cấp v2.9.0-beta.3 — 03/12/2026

Chủ dự án thực hiện backup ngoài HA1 và nâng cấp Standalone từ `2.8.3.1`. Kiểm tra sau nâng cấp lúc 00:38 theo giờ Việt Nam chỉ dùng SSH và Web UI để đọc trạng thái. Không kích hoạt sự kiện, restart hay rollback trong lượt kiểm tra.

| Hạng mục production | Kết quả | Bằng chứng |
| --- | --- | --- |
| Runtime và phiên bản | PASS | `VERSION`, Header và Footer đều là `2.9.0-beta.3`. SHA-256 của backend, Storage Guard và JavaScript khớp ZIP phát hành. MediaMTX `1.21.4` đang chạy và giữ nguyên mốc khởi động so với trước nâng cấp. |
| Mount và Storage Guard | PASS | `/mnt/sdcard/recordings` nằm trên ext4 đọc/ghi. Mount marker, cấu hình Storage Guard và device/inode của bind MediaMTX đều khớp. Backend báo `storageOK=true`. Root trống 5,03 GiB và kho video trống 9,95 GiB. Journal từ khi backend khởi động sau nâng cấp có 4 lượt `Safety guard OK` và 0 lượt `SAFETY STOP`. |
| Trạng thái ghi và Event Provider | PASS | Web UI báo 10/10 camera sẵn sàng, 4 luồng `REC SD`, 2 luồng `REC HD`, 3/3 nguồn sự kiện kết nối và 0 fallback. CAM09 ở `SD_EVENT_HD`, `REC SD` và `EVT RDY`. CAM10 ở `EVENT_SD` và `EVT RDY`. `Event/Post` bằng 0 tại thời điểm quan sát. |
| Kiểm tra snapshot rollback về v2.8.3.1 | PASS | `backups/latest` trỏ đến `backups/20261203-003433-VqDoZU`. Snapshot chứa `2.8.3.1`, manifest khớp installer, có registry, settings và dấu trạng thái dịch vụ. SHA-256 của backend trong snapshot khớp tag `v2.8.3.1`. |
| Theo dõi HA1 trong 24 giờ | NOT RUN | Chủ dự án quyết định bỏ qua đợt theo dõi 24 giờ sau nâng cấp beta.3. |
| EVENT HD tự nhiên của CAM09 | NOT RUN | Chủ dự án quyết định bỏ qua kiểm tra REC SD xuyên suốt sự kiện tự nhiên và playback clip EVENT HD mới trên HA1. |

# Candidate 2.9.0-beta.1 — trạng thái lab

## Home Assistant Supervised trên ARM64 — 02/12/2026

- **PASS cài mới.** Supervisor 2026.11.0 trên Armbian OS 26.11.0 đã build và cài `local_mini_nvr_lab` từ nguồn local. Supervisor báo bản `2.9.0-beta.1` đang chạy và backend trả `ready: true`, `storageOK: true`. Host báo `hassos: null` và `supported: false`.
- **PASS Ingress trên Chrome.** Mở Mini NVR Lab từ đường dẫn sidebar của Home Assistant với phiên đã đăng nhập. Trang hiển thị Header/Footer beta.1 và camera fixture. Bài HTTP từ container Supervisor xác minh assets, quyền viewer/Admin, cookie, Live HLS, VOD, MP4 Range và snapshot JPEG bằng media tổng hợp. Listener nội bộ từ chối request loopback không đến từ địa chỉ Supervisor.
- **PASS backup và restore cùng phiên bản.** Supervisor tạo partial backup `9050a0eb` với App lab và image local. Sau khi đổi tên camera fixture, restore App với `--homeassistant=false` đưa registry về trạng thái trước đó. Fingerprint registry, settings và Admin hash khớp. Hai tệp MP4 trên media có cùng checksum sau restore. Backend đạt readiness và storage health.
- **PASS nâng cấp qua Supervisor.** Gói fixture `2.9.0-beta.2` dùng implementation beta.1 và chỉ đổi version. Supervisor nhận bản cập nhật, nâng cấp thành công, Header khớp version mới và backend sẵn sàng. Fingerprint cấu hình và checksum hai MP4 đều khớp baseline.
- **PASS rollback qua Supervisor.** Đưa nguồn local beta.1 trở lại và restore partial backup `9050a0eb`. Supervisor import image beta.1 từ backup, báo App đang chạy ở beta.1 và không có update chờ. Header/Footer, readiness, storage health, fingerprint cấu hình và checksum hai MP4 đều khớp. Chạy lại Ingress fixture sau rollback và xác nhận Live HLS, VOD, MP4 Range và snapshot JPEG đều PASS.
- Nghiệm thu trên HAOS vẫn cần lab HAOS. Chưa kiểm tra camera thật hoặc ứng dụng HA trên điện thoại trong đợt này.

## Regression Standalone trên Linux — 02/12/2026

Candidate trong working tree của nhánh `feature/multi-platform-ha-app`, base `52a7301`. BuildKit Linux/AMD64 chạy source candidate với `MINI_NVR_RUNTIME=standalone`, Chromium, Playwright và FFmpeg. **PASS theo exit code** cho 27 suite `selftest*.py` thuộc workflow regression, thêm `python3 selftest.py --hevc` và `bash selftest-paths.sh`. Workflow loại bộ installer UI lịch sử `selftest-ui-deploy.py`. Kết quả gồm fixture, UI với API mô phỏng và media tổng hợp.

### Sau reboot Windows

Docker Desktop Engine 29.10.1 chạy thành công probe `/bin/true`. **PASS recreate** với `deploy/docker/smoke.sh` trên Git Bash (chuyển đường dẫn bind sang dạng Windows) và với named volume Linux. Cả hai lần khởi động đạt readiness, Web UI yêu cầu xác thực và fingerprint của admin hash, registry, settings khớp sau khi thay container. Bài named volume kiểm tra thêm tệp marker trong recordings. Nguyên nhân gốc của trạng thái Created trước reboot chưa được xác định.

**PASS cài mới, nâng cấp và rollback Standalone** trên Ubuntu 24.04 WSL 2 AMD64, PID 1 là systemd, Docker Engine riêng 29.1.3 và Compose 2.40.3. Chạy `python3 deploy/standalone/test-install.py candidate`, gỡ đăng ký instance lab, rồi chạy cùng driver với `baseline`. Cài mới candidate đạt health và khớp VERSION, backend, Web UI. Cài baseline v2.8.3.1, nâng cấp lên candidate rồi rollback từ snapshot đều đạt storage health. Registry fixture rỗng, admin hash, tệp xác thực viewer và tệp mẫu trong recordings khớp qua hai lần chuyển phiên bản. Header/Footer trong HTML đã cài khớp VERSION của candidate và baseline sau rollback. Đã gỡ đăng ký dịch vụ Mini NVR lab và giữ runtime, backup trong distro.

## Docker Desktop và Home Assistant App — 02/12/2026

- **PASS build Linux/AMD64 và Linux/ARM64** cho target `docker` và `homeassistant` trên Docker Desktop 29.10.1 với Buildx 0.39.0. ARM64 chạy giả lập. BuildKit xác nhận binary MediaMTX v1.21.4 và Nginx có module `http_sub` trên AMD64.
- **PASS Ingress fixture trong BuildKit Linux/AMD64 và ARM64 giả lập.** Bootstrap thực nạp cấu hình với hai mount lab, các dịch vụ khởi động, `/nvr/ready` trả `ready: true` và `storageOK: true`, và Nginx trả 403 cho loopback với ACL mặc định. Sau khi cho phép riêng loopback trong bản cấu hình của phép thử, client mô phỏng Supervisor kiểm tra assets, từ chối viewer chạy Diagnostics, cookie Admin có cờ Secure với HTTPS và dùng prefix Ingress, logout thu hồi phiên, Live HLS tải được media segment với cookie và với tham số dự phòng, VOD init/media, MP4 Range 206 và snapshot JPEG. Nguồn RTSP và recording là media tổng hợp. Fixture dùng listener thật với quyền truy cập loopback tạm thời và mô phỏng header của Supervisor.
- Recreate đã PASS sau reboot. Bài Ingress mô phỏng IP Supervisor trên Docker bridge vẫn chờ.
- **HAOS chờ nghiệm thu.** Cần kiểm tra cài App qua Supervisor, phát hình trên trình duyệt và HA mobile, camera thật, backup/restore và nâng cấp/rollback. Manifest catalog vẫn ở dạng `config.yaml.in`.

Đã thêm hai job matrix Standalone trên Ubuntu VM dùng một lần. Một job cài mới candidate. Job còn lại cài mới từ commit v2.8.3.1, nâng cấp rồi rollback bằng snapshot của installer. Các bước đối chiếu VERSION, backend, Web UI và storage health ở từng phiên bản, cùng checksum registry, tệp xác thực viewer, admin hash và tệp mẫu qua hai lần chuyển phiên bản. Registry của fixture này rỗng. Đã kiểm tra cú pháp driver trên Windows. Hai kịch bản đã PASS trong WSL lab. Kết quả CI hosted của candidate vẫn chờ.

Kiểm tra bổ sung trên workstation đã PASS cú pháp Python/Bash/JavaScript, parse YAML cho workflows/Compose/MediaMTX/manifest App, kiểm tra quyền khai báo, hai hình PNG, phiên bản Header/Footer và SHA-256 UI. Node VM kiểm tra timezone mặc định, America/New_York và Asia/Kathmandu. Các phép kiểm này chạy trên source hoặc fixture.

Baseline Mini NVR `52a7301` và ha-addons `8ab3644` khớp remote main khi bắt đầu. Baseline Diagnostics fixture đã chạy lại ở Windows. Full regression Linux của đúng baseline đã PASS tại [run 46819752674](https://github.com/binhtph/mini-nvr/actions/runs/46819752674).

Candidate đã chạy `selftest-platform.py` và `selftest-diagnostics.py` trên Windows với mountinfo, filesystem và log fixture. Regression Linux của candidate đã chạy như ghi ở trên. Vòng đời Standalone đã PASS trên WSL lab AMD64. `deploy/docker/smoke.sh` kiểm tra recreate và config. `deploy/docker/test-ingress.sh` dùng listener thật với client mô phỏng Supervisor, synthetic FFmpeg và HLS/MP4. [Checklist HAOS](docs/HOME-ASSISTANT.md).

# Mini NVR v2.8.3.1 — Diagnostics 1.2

Linux regression chạy trên GitHub Actions ở nhánh candidate. Xem kết quả theo commit trong workflow Mini NVR regression. Các ca Diagnostics dùng runtime tạm, mẫu log, mock subprocess và HTTP loopback. UI dùng Chromium với API mô phỏng. Các suite video chạy FFmpeg trên media tổng hợp. Chưa nghiệm thu runtime HA1 và soak 24 giờ của bản này.

# Kết quả audit tiếp quản — Mini NVR v2.8.3

Ngày 02/12/2026 (UTC+07). Baseline `b3b50eb10cb4038a021b691fd9a0ade216135c2a`. Phần đầu ghi kết quả đợt tiếp quản. Báo cáo release gốc và lịch sử được giữ ở dưới.

## Đối chiếu GitHub, ZIP và HA1

| Đối tượng | Bằng chứng | Kết luận |
| --- | --- | --- |
| GitHub | `git ls-remote` trả cùng SHA cho `HEAD`, `refs/heads/main` và `refs/tags/v2.8.3`. | Khớp commit checkout chính thức. |
| Checkout chính thức | 56 tệp tracked khớp byte với blob Git của `HEAD` tại thời điểm audit. | Đối chiếu hoàn tất tại nguồn. |
| ZIP và bản giải nén | 54 tệp ZIP trùng bản giải nén và blob repo tương ứng. `BASELINE-SHA256SUMS` và `selftest-ui-deploy.py` chỉ có trong repo. ZIP SHA-256 là `3bf7ad875d5805efff87f1de2217d1fd929d3707bdb1a60e06d8815113b9da75`. | ZIP kiểm kê được và phần giao khớp từng byte. |
| Manifest và version | `UI-SHA256SUMS` 3 mục và `UNCHANGED-FROM-V282-SHA256SUMS` 41 mục đều khớp. `VERSION`, Header và Footer ở source là `2.8.3`. `status.sh` giữ nội dung từ `e89137f`. | Xác nhận ở source. Manifest cũ dùng để tham chiếu lịch sử. |
| HA1, Quick 12:16:57 | Báo cáo chạy từ source checkout `/root/src/mini-nvr`, in `VERSION 2.8.3`. Log cho thấy MediaMTX `1.21.4`, 20 runtime path, backend/cron/Docker active, Web UI trả 401 khi chưa xác thực, health và storage health OK. | Quan sát thực tế tại một thời điểm. `VERSION` trong báo cáo lấy theo source checkout. |
| HA1, đối chiếu trực tiếp | SSH đã tới được HA1. Xác thực không tương tác của tài khoản khả dụng bị từ chối. | Chưa lấy được commit trên HA1, `VERSION` của runtime, checksum các tệp đã cài hoặc HTML Header/Footer sau install. Quy trình đối chiếu chỉ đọc nằm trong [DEPLOYMENT.md](DEPLOYMENT.md). |

Nguồn lịch sử gồm Git, README, báo cáo test gốc và các chat ChatGPT [Giải pháp lưu Hikvision từ xa](https://chatgpt.com/c/6b0be09d-683c-83ec-b676-68464194076c) và [Sửa mapping Software Motion](https://chatgpt.com/c/6b0eb4fd-d370-83ec-85d6-5e4dc776a697). Công cụ không trả nội dung tệp đính kèm trong các lượt chat đó. Log HA1 12:16 được đọc từ tệp có sẵn trong workspace.

## Kiểm tra chạy trong đợt tiếp quản

| Nhóm | Môi trường và kết quả |
| --- | --- |
| Python | PASS, biên dịch cú pháp trong bộ nhớ 29 tệp `.py` của ZIP và Python nhúng trong `status.sh` trên Windows. |
| Shell | PASS `bash -n` cho các script của ZIP qua Git Bash. `selftest-paths.sh` dừng với `Unexpected valid symlink` trên Git Bash/Windows. Cần chạy lại ở Linux để kiểm chứng ngữ nghĩa symlink. |
| JavaScript | PASS, Node VM parse `web/nvr.js`. |
| Engine theo source | PASS, AST c?a 11 h?m tr?ng y?u gi? nguy?n t? tag `v2.7.3.1`, g?m SD keepalive, apply/reconcile, Software Motion worker, quy?t ??nh event, Smart Playback step, quota v? guard. `cleanup.py` tr?ng t?ng byte. ??y l? ??i chi?u t?nh. |
| Python functional | Chặn bởi Windows thiếu `fcntl` khi thử `temperature`, `v2731`, `v283`, `v282`, `v271`, `aspect`, `multisource`, `dynamic`, `config`, `v27`. `backup-archive` dừng do thiếu `os.O_NOFOLLOW`. Cần Linux để đánh giá chức năng. |
| Browser và media tổng hợp | Chưa chạy trong đợt này. Cần Playwright Chromium và FFmpeg/ffprobe trên môi trường test. |
| HA1, mẫu có sẵn | Quick `PASS=22`, `WARN=2`, `FAIL=3`, `SKIP=2`, `INFO=2`. Ba FAIL là status timeout, storage config và cleanup cron. Camera diagnostics bị skip do status API timeout. Có 4 lần `cam09hd` đóng path trong mẫu 10 phút, `thermal_zone0` 75.0°C. |

## Ma trận hồi quy Linux trước release

Chạy từ checkout hoặc bundle test cô lập. Fixture dùng tệp tạm và dịch vụ test. Repo có thêm `selftest-ui-deploy.py` của quy trình v2.8 UI-only, xem như kiểm tra lịch sử riêng khi bundle và đường triển khai tương thích.

| Nhóm | Bộ test và tiêu chí |
| --- | --- |
| Syntax và release | `python3 -m py_compile *.py`, `bash -n` từng `.sh`, `node --check web/nvr.js`, diff review, manifest, `VERSION`/Header/Footer. |
| Recording, storage, bảo mật | `selftest.py` thường và `--hevc`, `selftest-dynamic.py`, `selftest-v25.py`, `selftest-config.py`, `selftest-aspect.py`. Kiểm tra quota/guard, dữ liệu cũ, HTTP Range/HLS, quyền và tệp đang ghi. |
| Event và stability hotfix | `selftest-v27.py`, `selftest-v271.py`, `selftest-v272.py`, `selftest-v2731.py`, `selftest-multisource.py`, `selftest-event-https.py`. Kiểm tra provider, namespace, post/fallback và SD keepalive qua đổi `record`. |
| Playback và audio | `selftest-v26.py`, `selftest-v273.py`. Dùng media tổng hợp thật để kiểm tra SD/HD, lịch, gap, remux và audio. |
| Backup và vòng đời | `selftest-paths.sh`, `selftest-backup-archive.py`, `selftest-lifecycle.py`. Diễn tập cài/rollback cùng mount thật ở staging để kiểm chứng tích hợp. |
| Quản trị và diagnostics | `selftest-v281.py`, `selftest-v282.py`, `selftest-v283.py`, `selftest-temperature.py`. Dùng loopback và mock theo báo cáo từng test. Diagnostics 1.2 cần fixture riêng theo [ROADMAP.md](ROADMAP.md). |
| UI fixture | Chạy `selftest-ui.py`, `selftest-ui-v273.py`, `selftest-ui-v28.py`, `selftest-ui-v281.py`, `selftest-ui-v282.py`, `selftest-ui-v283.py` bằng Playwright Chromium. API/player thử bằng fixture. |

## Nghiệm thu HA1 24 giờ — đang chờ

Sau khi quản trị viên xác nhận đúng runtime, ghi mốc bắt đầu/kết thúc và phiên bản. Chụp Quick đầu kỳ, khi có sự cố và cuối kỳ. Theo dõi health/status latency, CPU/RAM/swap/nhiệt độ, restart/OOM, storage mount và cron guard. Kiểm tra dung lượng thực, quota và file recording mới trong kỳ.

- Xác minh 10 camera và 20 path theo cấu hình. Mở Live View SD/HD có chủ đích, phân biệt OnDemand idle, RTSP online và HLS phát được.
- CAM10 Software Motion qua idle, motion và post-recording, kiểm tra `sourceOnDemand=false` của SD, độ ổn định worker, clip mới và Playback. Nếu quản trị viên thực hiện Reconnect, ghi path đích, kết quả phục hồi và tình trạng camera còn lại.
- CAM09 HD qua chuyển Event Recording. Ghi timestamp, mode, event phase, path closing và clip ở biên trước/sau chuyển đổi. Kiểm tra Playback thủ công và Smart Playback có gap và chuyển SD/HD.
- Xác nhận playback trên trình duyệt dùng thực tế, gồm Safari/iPhone nếu nằm trong môi trường vận hành. Báo rõ các thiết bị chưa thử.
- Ghi sự cố, thời gian, ảnh hưởng tới live/recording và hành động vận hành. Chốt trạng thái 24 giờ khi có đủ bằng chứng chức năng, dịch vụ và storage cho toàn kỳ. Ghi riêng mọi ca chưa thử hoặc hồi quy chưa xử lý.

---


# Mini NVR v2.8.3 — Test report

Baseline: exact mini-nvr-2.8.2.zip. Reconnect API, CPU/SoC sysfs metric, per-stream actions, timestamp summary, version synchronization, installer lock lifecycle. No change to existing recording, event, playback, quota or cleanup algorithms. Diagnostic status.sh identical to standalone 1.1.

| Executed on final source | Result |
|---|---|
| selftest-temperature.py | PASS — temporary simulated sysfs; ARM CPU/SoC, x86 hwmon, missing/invalid sensors, hottest CPU, unrelated sensors excluded |
| selftest-v283.py | PASS — real loopback HTTP Admin/CSRF; mock MediaMTX; path allowlist, locks, storage guard, cooldown, restoration, ambiguous response, failed restore, OnDemand |
| selftest-ui-v283.py | PASS — Chromium mock, temperature values/thresholds/SoC label, version, confirmation, one-flight, selected iframe only, camera log exact match, timestamp count, errors, mobile |
| selftest-ui-v282.py | PASS — Chromium theme, status, log filter, mobile |
| selftest-v272.py | PASS — real synthetic FFmpeg and provider regression |
| selftest-v273.py | PASS — real synthetic media and smart playback |
| selftest-v2731.py | PASS — mock hotfix and recording/motion policy regression |
| selftest-v281.py | PASS — service maintenance mock and real loopback auth |
| selftest-v282.py | PASS — bounded subprocess, redaction, real loopback auth/CSRF |
| py_compile / node --check / bash -n | PASS |

Test scope: no live HA1, real MediaMTX reconnect, real Docker/systemd integration, actual CPU sensor values, Safari/iPhone or 24h soak. Reconnect uses two PATCH changes (temporary close timeout and restoration) based on MediaMTX v1.21.4 source; may interrupt target twice. If restoration cannot be verified, reports failure, no retry; temporary close timeout may remain. Does not automatically remediate timestamp errors. Logs count only loaded bounded samples; no new background collector. No thermal throttling control or notification. No change to status.sh. Historical reports below refer to earlier releases.

---

# Mini NVR v2.8.2 — Test report

Baseline: exact mini-nvr-2.8.1.zip. Changes: three UI files, new read-only system logs functions/route in server.py, version/docs, update message and tests. No changes to existing recording/event/playback policy, installer, status.sh or nginx. Old SHA manifests are historical; new unchanged manifest compares actual files against 2.8.1.

| Executed | Result |
|---|---|
| selftest-v282.py | PASS — real subprocess bounds/timeout/redaction and actual loopback HTTP Admin/CSRF, mocked log commands, invalid input, bundle and single-flight |
| selftest-ui-v282.py | PASS — Chromium fixture: dynamic hostname, theme dropdown, no iframe reload, metric colors, status dots, simulated HLS error, Admin log viewer, filter/text safety and 390px viewport |
| selftest-ui-v28.py | PASS — updated test clicks visible theme menu, old UI behavior retained |
| selftest-ui-v281.py | PASS — mock restart lifecycle and mobile (rerun after System subnav) |
| selftest-ui-v273.py | PASS — mock Smart Playback |
| selftest-ui.py | PASS — mock Live View filters and status |
| selftest-v281.py | PASS — actual local auth, mocked restart/service command |
| selftest-v2731.py | PASS — Software Motion hotfix regression, mock MediaMTX |
| selftest-v272.py | PASS — actual synthetic FFmpeg, local HA/ONVIF/webhook tests, MQTT mock |
| selftest-v273.py | PASS — actual generated media, SD/HD transition, HLS HTTP, cleanup fallback |
| selftest-v271.py | PASS — read-only ISAPI health mock |
| node --check / py_compile / bash -n | PASS |

Limits: no HA1 Docker/systemd/journal real integration, no actual camera HLS, no Safari/iPhone. Log redaction best effort; inspect before sharing. Web log reader depends on permissions/log retention. No hard cap change, new audit trail, host /tmp access or Web status.sh execution. Not a fix for CAM10 HLS 404 itself. Status.sh byte-identical to original Diagnostics 1.1. No production services restarted.

---

Historical v2.8.1 report follows.

# Mini NVR v2.8.1 — development test report

Source: extracted Mini NVR 2.8 ZIP plus exact standalone Diagnostics 1.1 `status.sh`. New maintenance API/helper and UI only; recording/event/playback implementation retained.

| Executed test | Result and scope |
|---|---|
| selftest-v281.py | PASS — real loopback HTTP, Admin-only session, CSRF/Origin, allowlist/confirmation, 202 and persisted 0600 state, duplicate/cooldown, mocked systemd/Docker restart and health, unsafe storage rejection, maintenance lock, stale/ambiguous requests fail closed |
| selftest-ui-v281.py | PASS — Chromium mock API: confirmation, both buttons blocked, duplicate POST prevented, temporary backend 502 and recovery, Admin session reset, external job and mobile layout |
| selftest-ui-v28.py | PASS — UI/theme/drafts/mobile/double-click regression, mock API |
| selftest-ui-v273.py | PASS — Smart Playback mock browser regression |
| selftest-v2731.py | PASS — CAM10 software input lifecycle, mock MediaMTX |
| selftest-v25.py | PASS — Admin auth and audio/delete security regression |
| selftest-v272.py | PASS — provider tests, local SOAP/HA/webhook, actual synthetic FFmpeg, MQTT mock |
| selftest-v273.py | PASS — generated actual video, HLS, HD/SD transitions and cleanup fallback |
| Syntax / ZIP / unchanged manifest | PASS — see package checks |

**Not tested:** actual systemd transient job dispatch from HA1 unit sandbox, real Docker restart, storage bind after real restart, production installer/rollback on HA1, Safari/iPhone and 24h operation. Host commands mocked, no production service changed. Diagnostics exact source retained, local CLI syntax tested; previous Diagnostics test report is not a new HA1 run. No guarantee zero gap on restart. The old v2.8 UI-only deploy test is not included as that procedure is no longer supported for 2.8.1.

---

# Historical test results (v2.8 and previous engines)

# Mini NVR v2.8 — UI/UX Release Candidate test report

Baseline: `mini-nvr-2.7.3.1.zip`. Actual checks executed in development container:

| Test | Result / scope |
|---|---|
| Node syntax / Bash syntax | PASS (nvr.js, upgrade-ui.sh) |
| HTML original IDs | PASS, all 217 original IDs retained; 225 unique total |
| Literal api()/fetch() call multisets | PASS, unchanged; not a proof of complete semantic equivalence |
| Original `selftest-ui.py` | PASS, test opens newly collapsed filter disclosure before use; mock API/iframe |
| `selftest-ui-v273.py` | PASS, mock Auto Playback SD-HD-SD, calendar, timeline, download, strict gaps |
| `selftest-ui-v28.py` | PASS, Chromium mock API/DOM/localStorage; dark/light, sidebar, no theme-triggered API or iframe replacement, async spinner, duplicate click guard, error message, draft preservation, 390px mobile without horizontal document overflow |
| `selftest-ui-deploy.py` | PASS, simulated Docker/stat/curl and actual temporary file copies, explicit rollback, custom status.sh retained, backend mismatch rejected |
| `selftest-v2731.py` | PASS, original hotfix regression with mock MediaMTX API |
| `selftest-v271.py` | PASS, original health checks/fallback |
| `selftest-multisource.py` | PASS, source isolation/config backup |
| `selftest-v272.py` | PASS, event provider regression; local SOAP/HA/webhook, real synthetic FFmpeg, MQTT mock |
| `selftest-v273.py` | PASS, real generated media/ffprobe, Smart Playback backend |
| SHA-256 unchanged files | PASS, baseline manifest includes server.py, nginx.conf, installers, cleanup, original status.sh and other original scripts |

Scope limits: no production HA1 access, no live DVR or EZVIZ access, no real Safari/iPhone, no real Docker mount upgrade in this environment. Browser uses mock API and blank iframe (no actual streaming). Storage persistence test uses a localStorage stub because direct browser navigation in development environment is restricted. Dynamic rows may still rebuild on genuine data/registry changes. Elapsed task feedback is based on the existing handler promise, not exact remote job progress. No claim all possible operations were browser-end-to-end tested. User-side acceptance required. No change to engine version or new event/recording features.

---

# Historical engine test results (v2.7.3/2.7.3.1)

# Mini NVR v2.7.3 RC — Test Results

Source: extracted `mini-nvr-2.7.2.zip`, modified playback backend/UI only, preserved installer/service/event provider/recording logic. Version 2.7.3. Development environment, temporary generated video and local mock services; no production camera/HA1 credentials or files used. No claim of production certification.

## Automated test results (actual runs)

| Test command | Result | Evidence / coverage |
|---|---|---|
| `python -m py_compile *.py`, `bash -n` all shell files, `node --check web/nvr.js` | PASS | Syntax |
| `python selftest-v273.py` | PASS | H264/G711 + HEVC/AAC files generated by FFmpeg; actual loopback HTTP `/nvr/smart/step`; exact SD→HD→SD cut/seek, HD-only, SD-only, no recordings, strict gap/skip, corrupt/pending exclusion, duration limit, invalid requests, cleanup fallback; HEVC AAC HLS init/media fetched and decoded |
| `python selftest-ui-v273.py` | PASS (mock) | Chromium DOM, auto default, both lanes, HD download, calendar SD+HD dots, provider filter, SD→HD→SD with fake player, Stop, manual HD, strict gap |
| `python selftest-v272.py` | PASS | All provider configs; real local HTTP webhook, simulated ONVIF SOAP/HA WebSocket, MQTT callback mock, real synthetic FFmpeg Software Motion, encrypted backup/import |
| `python selftest-v271.py` | PASS | ISAPI health/fallback/stale check and source isolation |
| `python selftest-v27.py` | PASS | VMD repeat/post/heartbeat and history |
| `python selftest-multisource.py` | PASS | Source namespace, migration, isolation |
| `python selftest-event-https.py` | PASS | Local simulated HTTPS/Digest/TLS pin and event health |
| `python selftest-ui.py` | PASS (mock) | Live/status, compact layout, providers and UI regression |
| `python selftest-v26.py` | PASS | HEVC G711 µ-law, A-law, AAC, no audio; HLS decode and compatible MP4, original preservation; GMT+7 cross-month calendar, codec/audio layout change, smart audio bypass |
| `python selftest-v25.py` | PASS | Admin/session, security and smart audio regression |
| `python selftest-aspect.py` | PASS | Aspect ratio settings and migration |
| `python selftest-config.py` | PASS | Config/export/import and security |
| `python selftest-dynamic.py` | PASS | Dynamic registry/modes/forecast |
| `python selftest-backup-archive.py` | PASS | Archive safety |
| `python selftest-lifecycle.py` | PASS (mock) | Backup/restore workflow with mock systemctl/age |
| `python selftest.py` | PASS | H264 HTTP Range/HLS actual media, quota, protected deletion, CSRF |
| `python selftest.py --hevc` | PASS | HEVC HTTP Range/HLS actual media, quota, protected deletion, CSRF |
| `bash selftest-paths.sh` | PASS | Shell project path and listener |

18 regression/new script invocations exited 0 (including separate H264 and HEVC runs and shell path test); syntax checks separately. Nginx config and installation scripts unchanged from v2.7.2, Nginx runtime was not rerun in this environment. After final smart step and UI refinements, reran v273 HTTP/media test, smart Chromium test, and existing UI regression, all passed. See README section 13.5 for 16 real-device acceptance cases and section 12.11 for prior event engine cases.

## Remaining acceptance / known limits

- HA1 upgrade/fresh install/resume/rollback on actual Docker/systemd, real age encryption, SD card actual recording integrity, live camera network loss and multi-viewer performance: not tested here. Installer code unchanged, existing mocked lifecycle regression passed.
- Real ONVIF device, Home Assistant server, MQTT broker and actual camera ISAPI: not retested on hardware. MQTT callbacks mocked, SOAP/HA local simulated. No new provider in this release.
- Real browser playback SD/HD switching, Safari/iPhone HEVC/AAC/native HLS, Chromium HLS library loading, autoplay, rebuffer duration and HD boundary accuracy: not tested with real devices. New mock player verifies state machine, actual HLS media fetched and decoded separately, not seamless playback.
- Auto opens one HLS session per selected file, potentially rebuffering even within same quality; limited exact probes, approximate timeline; no guarantee of every frame during transition. Manual SD/HD unchanged, MP4 Range/Blob are single-file/clip methods. If a file disappears after planning, playback may error; refresh/select again. No automatic decode-failure fallback.
- No bulk ZIP or exact event clip extraction / cross-resolution MP4 merge; file-level downloads, provider-filtered links only (up to 180). No new storage/database/transcoding. No per-worker quota change. No real HA1 CPU/thermal data for this release. Monitor before production.

## Reproduce

Extract ZIP in a separate development directory. Install ffmpeg/ffprobe, Python dependencies from README, optionally Playwright Chromium, Node for syntax. Do not run media fixture suites against production recording directories. All tests use temporary files or mocks. Commands:

```bash
python3 -m py_compile *.py
for f in *.sh; do bash -n "$f" || exit; done
node --check web/nvr.js
python3 selftest-v273.py
python3 selftest-ui-v273.py
python3 selftest-v272.py
python3 selftest-v271.py
python3 selftest-v27.py
python3 selftest-multisource.py
python3 selftest-event-https.py
python3 selftest-ui.py
python3 selftest-v26.py
python3 selftest-v25.py
python3 selftest-aspect.py
python3 selftest-config.py
python3 selftest-dynamic.py
python3 selftest-backup-archive.py
python3 selftest-lifecycle.py
python3 selftest.py
python3 selftest.py --hevc
bash selftest-paths.sh
```

## v2.7.3.1 hotfix — current release verification

Derived from original v2.7.3 ZIP. The earlier v2.7.3 report above is historical, not a claim of rerunning every test for this hotfix.

Executed in this build (all exit 0):
- `python3 -m py_compile server.py selftest-v2731.py`
- `python3 selftest-v2731.py`: dynamic and legacy paths, EVENT_SD/EVENT_HD/SD_EVENT_HD, idle/motion/post/fallback, no sourceOnDemand patch on detector SD across these states, no duplicate PATCH, mode exit, provider disable, unaffected other camera, dynamic storage guard.
- `python3 selftest-v27.py`, `selftest-dynamic.py`, `selftest-v271.py`, `selftest-multisource.py`, `selftest-v272.py`, `selftest-v273.py`, `selftest-config.py`: regression tests exit 0 (local fixtures/mocks and actual FFmpeg media). Optional dependency skips, if present, are listed below.

MediaMTX API in lifecycle tests is mocked; not proof of actual RTSP PID persistence. No live HA1 upgrade, real MediaMTX executable, real remote cameras, UI browser regression, or 24-hour soak run in this build. Advanced FFmpeg diagnostics are deferred. Acceptance: README section 14.
No optional test skips reported in selftest-v272.py.
