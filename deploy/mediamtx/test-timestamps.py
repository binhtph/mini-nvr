#!/usr/bin/env python3
"""Real MediaMTX RTSP timestamp-step regression (isolated Linux lab, synthetic media).

Run with --baseline to demonstrate the defect in the unmodified upstream binary.
Otherwise use --binary with a patched build. No production endpoints are used.
"""
import argparse
from array import array
import sys
import collections
import contextlib
import json
from pathlib import Path
import re
import socket
import socketserver
import struct
import subprocess
import tempfile
import threading
import time
from urllib.request import urlopen

PROFILES = {
    "h264-aac": ("libx264", "h264", "aac", 16000),
    "h265-aac": ("libx265", "hevc", "aac", 16000),
    "h264-g711": ("libx264", "h264", "pcm_alaw", 8000),
    "h265-g711": ("libx265", "hevc", "pcm_alaw", 8000),
    "h264-mulaw": ("libx264", "h264", "pcm_mulaw", 8000),
    "h265-mulaw": ("libx265", "hevc", "pcm_mulaw", 8000),
    "h265-video": ("libx265", "hevc", None, None),
}
# Signed steps model a timestamp discontinuity, not lost RTP packets.
STEPS = {0: ((17, -65.536), (36, 131.072)),
         2: ((8, 131.072), (26, -65.536))}


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def api(port, route):
    with urlopen(f"http://127.0.0.1:{port}/v3/{route}", timeout=5) as response:
        return json.load(response)


def wait_for(check, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if result := check():
                return result
        except (OSError, KeyError):
            pass
        time.sleep(0.25)
    raise AssertionError("Fixture did not reach the expected state")


class TimestampProxy(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, origin):
        self.origin = origin
        self.steps = collections.Counter()
        self.lock = threading.Lock()
        super().__init__(("127.0.0.1", 0), ProxyConnection)


class ProxyConnection(socketserver.BaseRequestHandler):
    def handle(self):
        source = socket.create_connection(("127.0.0.1", self.server.origin), timeout=5)
        source.settimeout(None)
        source.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        profile = [None]
        started = [None]
        applied = set()
        stamp_times = {}

        def upload():
            try:
                while packet := self.request.recv(65536):
                    match = re.search(rb"DESCRIBE rtsp://[^/ ]+/([a-z0-9-]+)", packet)
                    if match:
                        profile[0] = match[1].decode().rsplit("-", 1)[0]
                    source.sendall(packet)
            except OSError:
                pass
            finally:
                with contextlib.suppress(OSError):
                    source.shutdown(socket.SHUT_WR)

        thread = threading.Thread(target=upload, daemon=True)
        thread.start()
        buffer = bytearray()
        try:
            while block := source.recv(65536):
                buffer.extend(block)
                while buffer:
                    if buffer[0] == 36:  # interleaved RTSP/TCP frame
                        if len(buffer) < 4:
                            break
                        length = 4 + int.from_bytes(buffer[2:4], "big")
                        if len(buffer) < length:
                            break
                        packet = bytes(buffer[:length])
                        del buffer[:length]
                        channel = packet[1]
                        track = channel & ~1
                        if track in STEPS and profile[0] in PROFILES:
                            if started[0] is None:
                                started[0] = time.monotonic()
                            rate = 90000 if track == 0 else PROFILES[profile[0]][3]
                            offset = 0
                            elapsed = time.monotonic() - started[0]
                            if channel % 2 == 0 and len(packet) >= 16:
                                # All fragments of an access unit share the same shift.
                                stamp = packet[8:12]
                                if stamp_times.get(track, (None,))[0] != stamp:
                                    stamp_times[track] = (stamp, elapsed)
                                elapsed = stamp_times[track][1]
                            for trigger, step in STEPS[track]:
                                if elapsed >= trigger and rate:
                                    offset += round(rate * step) * (-1 if profile[0].startswith("h265") else 1)
                                    if (track, trigger) not in applied:
                                        applied.add((track, trigger))
                                        with self.server.lock:
                                            self.server.steps[(profile[0], track, trigger)] += 1
                            if offset:
                                packet = bytearray(packet)
                                if channel % 2 == 0 and len(packet) >= 16:
                                    stamp = struct.unpack_from("!I", packet, 8)[0]
                                    struct.pack_into("!I", packet, 8, (stamp + offset) & 0xffffffff)
                                elif channel % 2 == 1:
                                    # Keep sender RTP/NTP reports consistent with the stepped clock.
                                    pos = 4
                                    while pos + 4 <= len(packet):
                                        size = 4 * (struct.unpack_from("!H", packet, pos + 2)[0] + 1)
                                        if pos + size > len(packet):
                                            break
                                        if packet[pos + 1] == 200 and size >= 20:
                                            stamp = struct.unpack_from("!I", packet, pos + 16)[0]
                                            struct.pack_into("!I", packet, pos + 16,
                                                             (stamp + offset) & 0xffffffff)
                                        pos += size
                        self.request.sendall(packet)
                    else:
                        end = buffer.find(b"\r\n\r\n")
                        if end < 0:
                            break
                        header = bytes(buffer[:end + 4])
                        match = re.search(rb"(?im)^Content-Length:\s*(\d+)", header)
                        length = end + 4 + (int(match[1]) if match else 0)
                        if len(buffer) < length:
                            break
                        self.request.sendall(buffer[:length])
                        del buffer[:length]
        except OSError:
            pass
        finally:
            source.close()


def config(work, rtsp_port, api_port, segment, paths="{}"):
    return f"""logLevel: info
api: yes
apiAddress: 127.0.0.1:{api_port}
rtsp: yes
rtspAddress: 127.0.0.1:{rtsp_port}
rtspTransports: [tcp]
rtmp: no
hls: no
webrtc: no
srt: no
moq: no
playback: no
pathDefaults:
  rtspTransport: tcp
  sourceOnDemand: no
  sourceOnDemandCloseAfter: 2s
  recordPath: {work}/recordings/%path/%Y-%m-%d_%H-%M-%S-%f_%z
  recordFormat: fmp4
  recordPartDuration: 500ms
  recordSegmentDuration: {segment}s
  recordDeleteAfter: 0s
paths: {paths}
"""


def probe(path, check_clock=True):
    result = subprocess.run([
        "ffprobe", "-v", "error", "-count_packets", "-show_entries",
        "stream=id,codec_type,codec_name,sample_rate,nb_read_packets,duration:packet=codec_type,dts_time",
        "-of", "json", str(path),
    ], capture_output=True, check=True, timeout=20)
    result = json.loads(result.stdout)
    if check_clock:
        # Test sources have no B frames. Check decode order independently of
        # the nominal MP4 duration or the existence of a track header.
        previous = {}
        assert result.get("packets"), path.name
        for packet in result["packets"]:
            track = packet["codec_type"]
            dts = float(packet["dts_time"])
            if track in previous:
                delta = dts - previous[track]
                assert 0 < delta < 0.5, (path.parent.name, path.name, track, delta)
            previous[track] = dts
    return result["streams"]


def media_sources(work, origin, profiles, processes):
    for profile in profiles:
        encoder, _, audio, rate = PROFILES[profile]
        for quality, size, fps, tone in (("sd", "160x96", 10, 440),
                                         ("hd", "320x180", 15, 880)):
            media = work / f"{profile}-{quality}.nut"
            args = ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi",
                    "-i", f"testsrc2=size={size}:rate={fps}"]
            if audio:
                args += ["-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate={rate}"]
            args += ["-t", "8", "-c:v", encoder, "-preset", "ultrafast", "-threads", "1",
                     "-g", str(fps), "-bf", "0"]
            if encoder == "libx265":
                args += ["-x265-params", "pools=1:frame-threads=1:log-level=error"]
            else:
                args += ["-tune", "zerolatency"]
            args += ["-c:a", audio, "-ar", str(rate), "-ac", "1"] if audio else ["-an"]
            subprocess.run([*args, str(media)], check=True, stderr=subprocess.DEVNULL)
            processes.append(subprocess.Popen([
                "ffmpeg", "-nostdin", "-v", "error", "-re", "-stream_loop", "-1",
                "-i", str(media), "-c", "copy", "-f", "rtsp", "-rtsp_transport", "tcp",
                f"rtsp://127.0.0.1:{origin}/{profile}-{quality}",
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--origin", required=True, type=Path)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--segment-seconds", default=8, type=int)
    args = parser.parse_args()
    if args.segment_seconds < 6:
        parser.error("Use at least 6 seconds for the segment test")
    work = Path(tempfile.mkdtemp(prefix="nvr-timestamp-", dir="/var/tmp"))
    print("LAB", work, flush=True)
    processes = []
    logs = []
    app = None
    proxy = None
    recorder = None

    def start_binary(binary, name, text):
        cfg = work / (name + ".yml")
        cfg.write_text(text)
        log = (work / (name + ".log")).open("wb")
        logs.append(log)
        process = subprocess.Popen([str(binary.resolve()), str(cfg)], stdout=log, stderr=subprocess.STDOUT)
        processes.append(process)
        return process

    try:
        origin, origin_api, rtsp, recorder_api = [free_port() for _ in range(4)]
        start_binary(args.origin, "origin", config(work, origin, origin_api, args.segment_seconds,
                                                   '{"~^.*$": {"source": "publisher"}}'))
        wait_for(lambda: api(origin_api, "info"))
        profiles = ("h265-aac", "h264-g711") if args.baseline else tuple(PROFILES)
        media_sources(work, origin, profiles, processes)
        wait_for(lambda: len([x for x in api(origin_api, "paths/list")["items"] if x["online"]])
                 == len(profiles) * 2)
        proxy = TimestampProxy(origin)
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        proxy_port = proxy.server_address[1]
        if args.baseline:
            entries = {f"cam{i:02}hd": {"source": f"rtsp://127.0.0.1:{proxy_port}/{profile}-hd",
                                       "sourceOnDemand": False, "record": True}
                       for i, profile in enumerate(profiles, 1)}
            recorder = start_binary(args.binary, "recorder", config(work, rtsp, recorder_api,
                            args.segment_seconds, json.dumps(entries)))
            wait_for(lambda: api(recorder_api, "info"))
            time.sleep(44)
            stop_process(recorder)
            log = (work / "recorder.log").read_text(errors="replace")
            late = sum("received too late" in row for row in log.splitlines())
            drift = sum("detected drift" in row for row in log.splitlines())
            for file in sorted((work / "recordings").glob("*/*.mp4")):
                print("BASELINE_CLIP", file.parent.name, file.name, probe(file, check_clock=False), flush=True)
            print("LATE_TRACKS", collections.Counter(re.findall(r"sample of track (\d+) received too late", log)))
            print("BASELINE", "late", late, "drift", drift, "steps", dict(proxy.steps), flush=True)
            assert all(f"sample of track {i} received too late" in log for i in (1, 2)), \
                "Expected reproduction on video and audio"
            return
        recorder = start_binary(args.binary, "recorder", config(work, rtsp, recorder_api,
                                                               args.segment_seconds))
        wait_for(lambda: api(recorder_api, "info"))
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        import server
        server.MTX = f"http://127.0.0.1:{recorder_api}/v3"
        print("MEDIAMTX", api(recorder_api, "info")["version"], flush=True)
        modes = ("OFF", "SD", "HD", "BOTH", "EVENT_SD", "EVENT_HD", "SD_EVENT_HD")
        state = work / "state"
        state.mkdir()
        registry = {}
        matrix = {}
        for profile in profiles:
            for mode in modes if profile != "h265-video" else ("BOTH",):
                name = f"cam{len(registry)+1:02}"
                registry[name] = {"label": f"{profile} {mode}",
                                  "sd": f"rtsp://127.0.0.1:{proxy_port}/{profile}-sd",
                                  "hd": f"rtsp://127.0.0.1:{proxy_port}/{profile}-hd", "mode": mode}
                matrix[name] = (profile, mode)
        (state / "cameras.json").write_text(json.dumps(registry))
        recordings = work / "recordings"
        recordings.mkdir()
        app = server.NVR({"recordings": str(recordings), "mount": "/", "state": str(state),
                          "cache": str(work / "cache"), "hardGiB": 4, "fresh": True,
                          "lock": str(work / "storage.lock"), "adminHash": ""})
        factory = server.RecordingDemand
        server.RecordingDemand = lambda path: factory(path, port=rtsp)
        event_cams = {c: m for c, (_, m) in matrix.items() if m in server.EVENT_MODES}
        # Separate feeds by profile to stay within real provider mapping limits.
        feeds = []
        for profile in profiles:
            mapped = {c: "motion" for c in event_cams if matrix[c][0] == profile}
            if mapped:
                feed = server.ExternalFeed(app, f"test{len(feeds)}", "manual")
                feed.cfg = feed.build({"mapping": mapped, "post": 15})
                app.events.feeds[feed.id] = feed
                feeds.append((feed, mapped))
        app.reconcile_cameras()

        def flag(path):
            return api(recorder_api, "config/paths/get/" + path)["record"]

        idle = {c: server.MODES[app.events.desired(c, mode)] for c, (_, mode) in matrix.items()}
        for c, pair in idle.items():
            assert tuple(flag(p) for p in (c, c + "hd")) == pair, (c, pair)
        assert all(idle[c] == ((True, False) if mode == "SD_EVENT_HD" else (False, False))
                   for c, mode in event_cams.items())
        for feed, mapped in feeds:
            for c in mapped:
                feed.signal(c, True, feed.generation)
        for c, mode in event_cams.items():
            app.apply_mode(c, app.events.desired(c, mode))
        active = {c: server.MODES[app.events.desired(c, mode)] for c, (_, mode) in matrix.items()}
        assert all(active[c] == server.MODES[{"EVENT_SD": "SD", "EVENT_HD": "HD",
                                             "SD_EVENT_HD": "BOTH"}[m]]
                   for c, m in event_cams.items())
        expected = {p: matrix[c] for c, pair in active.items() for p, rec in zip((c, c+"hd"), pair) if rec}
        print("ACTIVE", len(expected), "paths", flush=True)
        wait_for(lambda: set(expected) <= {x["name"] for x in api(recorder_api, "paths/list")["items"]
                                           if x["online"]}, 40)
        time.sleep(max(48, args.segment_seconds * 2 + 12))
        post_start = time.time()
        for feed, mapped in feeds:
            for c in mapped:
                feed.signal(c, False, feed.generation)
        for c, mode in event_cams.items():
            app.apply_mode(c, app.events.desired(c, mode))
        assert all(flag(p) for p in expected)
        time.sleep(10)
        assert all(flag(p) for p in expected), "recording ended before POST"
        time.sleep(7)
        for c, mode in event_cams.items():
            app.apply_mode(c, app.events.desired(c, mode))
        for c, pair in idle.items():
            assert tuple(flag(p) for p in (c, c+"hd")) == pair, (c, pair)
        assert not app.recording_sources
        for c, mode in event_cams.items():
            p = c if mode == "EVENT_SD" else c + "hd"
            files = list((recordings / p).glob("*.mp4"))
            assert files and max(f.stat().st_mtime for f in files) >= post_start + 10, (p, "POST file")
        # Closing the fixture finalizes the last continuous segments.
        stop_process(recorder)
        # Stop the synthetic source processes before CPU-intensive checks.
        for process in reversed(processes[:-1]):
            stop_process(process)
        results = []
        checked = 0
        max_skew = 0
        for path, (profile, mode) in expected.items():
            files = sorted((recordings / path).glob("*.mp4"))
            assert len(files) >= 3, (path, profile, mode, "too few segments", len(files))
            _, video_codec, audio_codec, sample_rate = PROFILES[profile]
            # Include startup (faults fall in the first 60-second segment).
            # The last file may be short due to the deliberate recorder stop.
            for index, file in enumerate(files[:-1]):
                checked += 1
                streams = probe(file)
                video = next(s for s in streams if s["codec_type"] == "video")
                assert video["codec_name"] == video_codec and int(video.get("nb_read_packets", 0)) > 0, (path, file.name, streams)
                duration = float(video["duration"])
                minimum = args.segment_seconds - (2 if index == 0 else 1)
                assert minimum <= duration <= args.segment_seconds + 2, (path, file.name, streams)
                assert int(video["nb_read_packets"]) >= minimum * (15 if path.endswith("hd") else 10) - 2
                audio = next((s for s in streams if s["codec_type"] == "audio"), None)
                decode = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "1",
                          "-i", str(file), "-map", "0:v:0", "-f", "null", "-"]
                if audio_codec:
                    assert audio and audio["codec_name"] == ("aac" if audio_codec == "aac" else "pcm_s16be"), (path, streams)
                    assert int(audio["sample_rate"]) == sample_rate and int(audio.get("nb_read_packets", 0)) > 0, (path, streams)
                    skew = abs(float(audio["duration"]) - duration)
                    max_skew = max(max_skew, skew)
                    assert skew < (2 if index == 0 else 1), (path, file.name, streams)
                    decode += ["-map", "0:a:0", "-ac", "1", "-f", "s16le", "pipe:1"]
                else:
                    assert audio is None
                decoded = subprocess.run(decode, check=True, capture_output=True, timeout=45)
                if audio_codec:
                    samples = array("h")
                    samples.frombytes(decoded.stdout)
                    assert len(samples) >= minimum * sample_rate, (path, file.name, len(samples))
                    tone = 880 if path.endswith("hd") else 440
                    crossings = sum(l < 0 <= r for l, r in zip(samples, samples[1:]))
                    assert abs(crossings * sample_rate / len(samples) - tone) < 20, (path, file.name)
            results.append((path, profile, mode, len(files)))
        for c, pair in active.items():
            for p, rec in zip((c, c+"hd"), pair):
                if not rec:
                    assert not list((recordings / p).glob("*.mp4")), (p, "unexpected recording")
        log = (work / "recorder.log").read_text(errors="replace")
        print("CHECKED", checked, "MAX_SKEW", round(max_skew, 3), "STEPS", sum(proxy.steps.values()), flush=True)
        late = collections.Counter(re.findall(r"\[path (cam\d+(?:hd)?)\].*received too late", log))
        drift = log.count("detected drift")
        print("LATE", dict(late), "DRIFT", drift, flush=True)
        assert drift == 0 and not late, "late samples or recorder clock resets"
        for profile in profiles:
            paths = sum(p == profile for p, _ in expected.values())
            for track, steps in STEPS.items():
                if track == 0 or PROFILES[profile][2]:
                    assert all(proxy.steps[profile, track, t] == paths for t, _ in steps), (profile, track, paths)
        for row in results:
            print("PASS", *row, flush=True)
        print("PASS", len(results), "recorded paths; all camera modes and codec combinations", flush=True)
    finally:
        if app is not None:
            for source in app.recording_sources.values():
                source.close()
        for process in reversed(processes):
            stop_process(process)
        if proxy:
            proxy.shutdown()
            proxy.server_close()
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
