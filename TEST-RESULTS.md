# Mini NVR v2.7.1 — development test results

All 28 test/syntax commands in the v2.7.1 local regression run passed. Actual DVR, Docker/systemd installation and production playback are not simulated as successes.

| Test | Result | Scope |
|---|---|---|
| Python compilation / Bash syntax / JS syntax | PASS | Backend, scripts and UI |
| selftest-v271.py | PASS | Read-only Motion/Center/Schedule parser, disabled/unknown, partial schedule, stale results, manual check and late-response rejection, active VMD takes priority, source isolation, SD fallback, secret redaction |
| selftest-v27.py | PASS | Repeated VMD, post timeout, heartbeat, mode reconciliation via mocked API, separate calendar markers |
| selftest-multisource.py | PASS | Legacy migration, same channel across DVRs, isolated failure, duplicate mapping prevention, encrypted restore disabled, credential handling |
| selftest-event-https.py | PASS | Actual curl HTTPS public-key pin, Digest challenge, split XML stream and health GETs against local mock DVR |
| selftest-ui.py | PASS | Chromium DOM with mocked API: compact grid header, REC SD+HD/SD/WAIT HD, DVR OFF/READY, fallback, status refresh preserves iframe, filters, single camera full-width, source and health lists |
| selftest-v26.py | PASS | Actual sample HEVC + G711 A/µ-law, AAC, no audio; HLS audio/video decode; compatible MP4, original unchanged; calendar |
| selftest-v25.py | PASS | Admin session, delete protections, mocked AAC relay |
| selftest-aspect.py / selftest-config.py / selftest-dynamic.py | PASS | Registry, aspect, encrypted config/tamper, auth, quota forecast |
| selftest.py / selftest.py --hevc | PASS | Actual sample H264/HEVC, Range, HLS decode, delete/CSRF |
| selftest-paths.sh | PASS | Path selection, actual local TCP listener |
| selftest-backup-archive.py | PASS | Staged extraction, reject traversal, absolute paths, symlinks, video |
| selftest-lifecycle.py | PASS | Mock age/systemctl, isolated snapshot, staged restore, video exclusion |

## Known limits / acceptance required

- Read-only health API results on the real DS-7208HGHI-K1, including its schedule XML, have not been tested on HA1. Unknown schedule is deliberately not considered verified READY. Fallback SD continues while idle, but received valid VMD still triggers its configured event/post window. Continuous recording modes are unaffected. No PUT request is issued to the DVR.
- Configuration polling is best-effort per mapped camera; slow or many channels may take longer than five minutes. Results expire after ten minutes. No proof of actual event detection from configuration alone.
- REC indicators require valid storage, MediaMTX record enabled, online and file mtime within 180 seconds, not direct proof of every frame or recorder process. WAIT means enabled but unconfirmed.
- Chromium tests use mocked backend data and local DOM, not real RTSP/HLS network playback. Safari/iOS and actual multi-DVR live recording remain acceptance tests.
- Real Docker/systemd fresh install, upgrade, resume, uninstall/rollback and actual age encryption are not tested in this environment; scripts preserved from Unified and regression mock flow tested. Make/export a backup, verify mount, upgrade HA1 and confirm cameras/recording files/audio/event health. Pre-recording HD, ONVIF event and scheduled backup remain out of scope.
