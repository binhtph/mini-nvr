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
