# Mini NVR v2.7.2 — local test report / release candidate

Base: exact `mini-nvr-2.7.1.zip`. Version 2.7.2 adds seven provider choices, including Manual Only with an independent manual overlay. Tests use isolated temporary state, never the HA1 runtime or production credentials. The package is a candidate, not a production deployment. Local tests do not certify ONVIF interoperability or 24-hour stability on HA1.

## Executed test results

| Test | Result | Coverage and limitations |
|---|---|---|
| Python / Bash / JavaScript syntax | PASS | Compile all Python, `bash -n` scripts, `node --check` |
| Nginx configuration test | PASS | `nginx -t` on local config; initial unquoted regex detected and fixed; production proxy/ACL not exercised |
| `selftest-v272.py` — state machine | PASS | All 7 source types, exclusive mapping, active/inactive/post, fallback, generation invalidation, HA unknown, lease, manual overlay not canceling automatic recording |
| `selftest-v272.py` — webhook | PASS | Actual local HTTP route, valid token, invalid token/camera/timestamp, duplicate ID, rate limit, secret redaction; not actual HA/Nginx client |
| `selftest-v272.py` — ONVIF | PASS (simulated camera) | Actual curl SOAP over loopback: WSSE header, GetCapabilities, GetEventProperties, CreatePullPointSubscription, SetSynchronizationPoint, PullMessages, Renew (accelerated test interval), Unsubscribe, reference parameter and NAT override. No actual camera, TLS/HTTP Digest challenge, firmware compatibility or real subscription expiry test |
| `selftest-v272.py` — HA | PASS (simulated HA) | Real local WebSocket client/server: auth, subscribe, get_states, initial state, change, entity listing admin-only, one entity to two cameras; no actual Home Assistant server |
| `selftest-v272.py` — MQTT | PASS (callback mock) | Live ON/OFF path, retained ignore, exact topic, lease fallback; Paho package/broker unavailable in development environment; real MQTT connection, TLS, reconnect and ACL untested |
| `selftest-v272.py` — FFmpeg | PASS | Actual generated frames at 768×432/10fps scaled to 320×180/2fps grayscale; score math; full worker with real FFmpeg synthetic input substituted for RTSP, 2/3 confirmation, one worker semaphore, cancellation and child cleanup. Real CAM10 RTSP/CPU of new detector not tested here |
| `selftest-v272.py` — backup | PASS | AES-GCM encrypted backup with all 7 providers, restored disabled, fallback and credentials retained without public disclosure |
| `selftest-v271.py` | PASS | ISAPI health, unknown schedule, stale generation, active VMD override, independent source and fallback |
| `selftest-v27.py` | PASS | Repeat VMD, post, heartbeat, recording mode transitions mocked, history, restart, source identity |
| `selftest-multisource.py` | PASS | Legacy migration, multiple ISAPI namespaces, duplicate mapping rejection, encrypted restore, source lifecycle |
| `selftest-event-https.py` | PASS | Actual local mock DVR HTTPS/Digest/public-key pin, streaming multipart VMD and read-only health GETs |
| `selftest-ui.py` | PASS (mock DOM) | Chromium compact header, REC/WAIT/fallback, live iframe preserved, filters, sources, new provider controls, token generation, manual camera selector; not actual HLS network video |
| `selftest-v26.py` | PARTIAL / TIMEOUT | Actual HEVC+G711 µ-law, HEVC+G711 A-law, HEVC+AAC each passed HLS decode/compatible MP4/original preservation. Runner timed out after 200s during remaining cases; no claim of complete no-audio/cross-month/track-change regression for this run. Base v2.7.1 had passed this suite; rerun on development host with sufficient time. |
| `selftest-v25.py` | PASS | Auth/session/CSRF, camera deletion protections, mocked AAC relay, password invalidation |
| `selftest-aspect.py` | PASS | Aspect defaults, bulk mapping, export/import |
| `selftest-config.py` | PASS | Config, password, tamper, archive, import collision, permissions |
| `selftest-dynamic.py` | PASS | Registry, modes, restart, retention forecast |
| `selftest.py` | PASS | Actual H264 sample Range/HLS decode, deletion, quota, CSRF, auth, mocked recording mode |
| `selftest.py --hevc` | PASS | Actual HEVC sample Range/HLS decode, deletion, quota, CSRF, auth, mocked recording mode |
| `selftest-paths.sh` | PASS | Paths and actual local TCP listener |
| `selftest-backup-archive.py` | PASS | Staging extractor, permissions, traversal/symlink/video rejection |
| `selftest-lifecycle.py` | PASS (mock systemctl/age) | Snapshot, stop/resume, staged restore, excludes recordings; real age encryption, Docker/systemd install/rollback not exercised |

## Reproduce tests

From extracted release directory on a disposable development host with Python, cryptography, FFmpeg/FFprobe, curl, OpenSSL, Node, Nginx, and optional Playwright Chromium/websocket-client/websockets:

```bash
python3 -m py_compile *.py
for f in *.sh; do bash -n "$f" || exit; done
node --check web/nvr.js
python3 selftest-v272.py
python3 selftest-v271.py
python3 selftest-v27.py
python3 selftest-multisource.py
python3 selftest-event-https.py
python3 selftest-ui.py
python3 selftest-v26.py  # allow several minutes
python3 selftest-v25.py
python3 selftest-aspect.py
python3 selftest-config.py
python3 selftest-dynamic.py
python3 selftest.py
python3 selftest.py --hevc
bash selftest-paths.sh
python3 selftest-backup-archive.py
sudo python3 selftest-lifecycle.py
```

The HA local server test skips when the optional `websockets` test server package is absent. `selftest-v272.py` expects the websocket client package for the HA local integration test. Test fixtures only; never run tests against deployed state. MQTT mock is deliberately not presented as broker integration. `selftest-lifecycle.py` uses temporary paths and fake systemctl/age; root is required by the backup scripts.

## Pending / known limits

- All 21 acceptance cases A01–A21 are in README §12.11. Real HA1 fresh/upgrade/resume/rollback/uninstall, actual age, actual cameras/ONVIF, HA/MQTT networks, real Nginx authorization/access, storage guard with a mounted SD, Safari, and 24h load remain untested here. Back up before testing. No actual SSH or repository push performed.
- ONVIF uses fixed explicit topic/item/source selectors, SOAP 1.2, WSSE and Digest retry, and no discovery or vendor-specific dialects. No auto clock skew adjustment; test NTP. Endpoint NAT override is explicit and only rewrites to configured origin. Actual camera may not support this dialect. Connection alone does not establish motion capability.
- HA entity list is available after a configured source connects; entity states/attributes are not exported to UI. Existing source mapping is exclusive. AND/OR/failover across automatic providers is deferred (HA template/automation can aggregate and send one external state). Manual overlay is implemented in Settings, not tile-level controls.
- SWM algorithm is pixel difference, distinct from HA1's previous `scene` test. Shared backend resource quota increased to CPUQuota=150%, MemoryMax=384M, TasksMax=96; one FFmpeg worker, nice, RSS and available memory guards. No independent per-worker hard CPU cgroup. Monitor actual host; rollback/disable if recording or UniFi performance degrades. No HD prebuffer, no AI classification.
- HTTP webhook and MQTT need periodic live state to avoid stale state; webhook replay cache is memory-only. Use trusted network/TLS/VPN, not public NAT. Real broker/client test needed. Optional packages can be missing; provider fails to SD, not installation failure unless optional apt installation explicitly requested and fails.
- Existing ISAPI schedule behavior is unchanged: unknown/unsupported XML is not READY, fallback SD while idle; valid VMD still triggers. Actual schedule XML of the target DVR remains unverified.
- Existing retention/quota and REC evidence semantics preserved. No guarantee of video file from event marker; no prebuffer; actual recorder and mount must be checked.
