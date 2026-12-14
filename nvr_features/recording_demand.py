"""Hold MediaMTX's OnDemand source for the recorder without reading RTP."""

from http.client import HTTPException, parse_headers
import re
import socket
import threading
import time


class RecordingDemand:
    def __init__(self, path, port=8554):
        if not re.fullmatch(r"cam[0-9]{2}(?:hd)?", path):
            raise ValueError("Invalid camera recording path")
        self.path = path
        self.port = port
        self.stopping = threading.Event()
        self.lock = threading.Lock()
        self.connection = None
        self.thread = threading.Thread(target=self._run, name="record-" + path, daemon=True)
        self.thread.start()

    def close(self):
        self.stopping.set()
        with self.lock:
            if self.connection is not None:
                try:
                    self.connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def _run(self):
        last_error = float("-inf")
        while not self.stopping.is_set():
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=3) as conn:
                    with self.lock:
                        if self.stopping.is_set():
                            return
                        self.connection = conn
                    self._hold(conn)
            except (OSError, HTTPException, ValueError) as exc:
                now = time.monotonic()
                if not self.stopping.is_set() and now - last_error >= 60:
                    print(f"Recording source {self.path}: {type(exc).__name__}; retrying", flush=True)
                    last_error = now
            finally:
                with self.lock:
                    self.connection = None
            if self.stopping.wait(2):
                return

    def _hold(self, conn):
        # MediaMTX registers the source reader at SETUP. Staying in pre-play
        # keeps it active for recording without subscribing to audio or video.
        url = f"rtsp://127.0.0.1:{self.port}/{self.path}"
        conn.settimeout(45)  # A cold OnDemand source can take longer than a local TCP dial.
        with conn.makefile("rb") as response:
            headers = self._request(conn, response, f"SETUP {url}/trackID=0", 1,
                                    "Transport: RTP/AVP/TCP;unicast;interleaved=0-1")
            session = headers.get("Session", "").partition(";")[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", session):
                raise ValueError("MediaMTX omitted the recording session ID")
            conn.settimeout(5)
            sequence = 2
            while not self.stopping.wait(5):
                self._request(conn, response, f"GET_PARAMETER {url}", sequence, f"Session: {session}")
                sequence += 1

    @staticmethod
    def _request(conn, response, request, sequence, extra_header):
        wire = (f"{request} RTSP/1.0\r\nCSeq: {sequence}\r\n"
                f"User-Agent: Mini NVR recorder\r\n{extra_header}\r\n\r\n")
        conn.sendall(wire.encode("ascii"))
        status = response.readline(256).split(maxsplit=2)
        if status[:2] != [b"RTSP/1.0", b"200"]:
            raise OSError("MediaMTX refused the RTSP recording session")
        headers = parse_headers(response)
        if headers.get("CSeq") != str(sequence):
            raise OSError("Unexpected RTSP response sequence")
        size = int(headers.get("Content-Length", "0"))
        if not 0 <= size <= 65536 or len(response.read(size)) != size:
            raise OSError("Invalid RTSP response length")
        return headers
