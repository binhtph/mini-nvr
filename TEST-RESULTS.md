# Mini NVR v2.7 Unified — development test results

| Test | Result | Scope |
|---|---|---|
| Python compilation / Bash syntax / JS syntax | PASS | all source files |
| selftest-v27.py | PASS | VMD repeated, post timeout, heartbeat, fallback, original calendar |
| selftest-multisource.py | PASS | legacy source load, two independent sources with channel 1, isolated failure, duplicate mapping prevention, encrypted backup restore disabled, credential handling |
| selftest-event-https.py | PASS | local TLS pin, curl Digest challenge, split XML stream |
| selftest-v26.py | PASS | real sample H265+G711 A/µ-law, AAC/no audio, HLS remux/decode, compatible download, calendar |
| selftest-v25.py | PASS | admin session, delete protections, mocked AAC relay |
| selftest-aspect.py / selftest-config.py / selftest-dynamic.py | PASS | registry, aspect, encrypted config/tamper, auth, quota forecast |
| selftest.py / selftest.py --hevc | PASS | real sample H264/HEVC, Range, HLS decode, delete/CSRF |
| selftest-paths.sh | PASS | path selection, real local TCP listener |
| selftest-backup-archive.py | PASS | private staged extraction, reject path traversal, absolute path, symlink, video |
| selftest-lifecycle.py | PASS | mock age/systemctl, isolated snapshot, resume, video exclusion, stage restore |
| selftest-ui.py | PASS | Chromium inline DOM with mock API: 8-camera layout, header badges, fallback, refresh keeps iframe, filters, source list |

Not tested: Docker/systemd on a real Linux host; actual age encryption/decryption (age not installed in test environment); full multi-source real DVR Event Recording; actual HLS Live/Playback browser decode and Safari/iPhone. Source build is a field-test release, not a production warranty. The original release's real audio and Event recording acceptance on HA1 should be repeated after upgrade.
