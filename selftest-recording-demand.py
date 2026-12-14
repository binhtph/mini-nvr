#!/usr/bin/env python3
"""Loopback fixture verifies RTSP source demand without starting media playback."""

from http.client import parse_headers
from socketserver import StreamRequestHandler, ThreadingTCPServer
from threading import Event, Thread

from nvr_features.recording_demand import RecordingDemand


setup = Event()
retired = Event()
keepalive = Event()
requests = []


class RTSP(StreamRequestHandler):
    def handle(self):
        for raw in self.rfile:
            request = raw.decode("ascii").strip()
            headers = parse_headers(self.rfile)
            requests.append((request, headers["CSeq"]))
            if len(requests) == 1:
                # A cold source may be unavailable initially. The recorder retries.
                self.wfile.write(b"RTSP/1.0 503 Unavailable\r\nCSeq: 1\r\n\r\n")
                return
            if request.startswith("SETUP"):
                assert request.endswith("/cam09hd/trackID=0 RTSP/1.0")
                assert headers["Transport"] == "RTP/AVP/TCP;unicast;interleaved=0-1"
                self.wfile.write(b"RTSP/1.0 200 OK\r\nCSeq: 1\r\nSession: fixture123;timeout=60\r\n\r\n")
                setup.set()
            elif request.startswith("GET_PARAMETER"):
                assert headers["Session"] == "fixture123"
                self.wfile.write(b"RTSP/1.0 200 OK\r\nCSeq: 2\r\n\r\n")
                keepalive.set()
            else:
                raise AssertionError(f"Recorder started unexpected request {request!r}")
        retired.set()


with ThreadingTCPServer(("127.0.0.1", 0), RTSP) as httpd:
    Thread(target=httpd.serve_forever, daemon=True).start()
    demand = RecordingDemand("cam09hd", port=httpd.server_address[1])
    try:
        assert setup.wait(6)
        assert keepalive.wait(7)
        assert [request.split()[0] for request, _ in requests] == ["SETUP", "SETUP", "GET_PARAMETER"]
    finally:
        demand.close()
        demand.thread.join(3)
        httpd.shutdown()
    assert retired.wait(2) and not demand.thread.is_alive()
    print("PASS recorder SETUP retry, keepalive and release without RTP or PLAY")
