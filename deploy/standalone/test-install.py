"""Exercise the interactive installer on an empty GitHub-hosted VM."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request

import pexpect


def health():
    for attempt in range(15):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8091/nvr/health", timeout=3) as response:
                if json.load(response).get("storageOK") is True:
                    return
        except OSError:
            pass
        time.sleep(1)
    raise AssertionError("Standalone storage health did not recover")


def fresh(source, runtime):
    child = pexpect.spawn("bash", [str(source / "fresh-install.sh"), "--project-dir", str(runtime)],
                          encoding="utf-8", timeout=420)
    viewer, admin = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    for prompt, value in [
        ("Type FRESH to continue:", "FRESH"), ("Recording directory [", ""),
        ("Safety hard cap GiB [", "0.1"), ("Maximum recording age", ""),
        ("New password:", viewer), ("Re-type new password:", viewer),
        ("[y/N]:", "n"), ("Admin password:", admin), ("Confirm password:", admin),
    ]:
        # Pexpect exceptions include terminal buffers. Keep sensitive input out of CI logs.
        match = child.expect_exact([prompt, pexpect.EOF, pexpect.TIMEOUT])
        if match:
            child.close(force=True)
            raise RuntimeError(f"Fresh installer stopped before prompt {prompt}")
        child.sendline(value)
    if child.expect([pexpect.EOF, pexpect.TIMEOUT]) != 0:
        child.close(force=True)
        raise RuntimeError("Fresh installer timed out")
    child.close()
    assert child.exitstatus == 0, "Fresh installer failed"


def verify(runtime, source):
    for installed, tracked in [("VERSION", "VERSION"), ("backend/server.py", "server.py"),
                               ("webui/html/nvr.js", "web/nvr.js")]:
        assert (runtime / installed).read_bytes() == (source / tracked).read_bytes(), installed
    version = (source / "VERSION").read_bytes().strip()
    markers = rb'id="(?:releaseVersion|footerVersion)">([^<]+)<'
    for html in (source / "web/index.html", runtime / "webui/html/index.html"):
        assert re.findall(markers, html.read_bytes()) == [version, version], html
    health()


def persisted(runtime):
    files = ["config/cameras.json", "webui/.htpasswd", "recordings/preservation.fixture"]
    hashes = [hashlib.sha256((runtime / item).read_bytes()).digest() for item in files]
    return hashes, json.loads((runtime / "config/mini-nvr.json").read_text())["adminHash"]


if __name__ == "__main__":
    candidate = Path(__file__).resolve().parents[2]
    mode = sys.argv[1]
    if os.geteuid() != 0 or mode not in {"candidate", "baseline", "beta3"}:
        sys.exit("Requires root on a disposable VM and a baseline, beta3 or candidate argument")
    initial = candidate if mode == "candidate" else candidate / "baseline"
    runtime = Path(tempfile.mkdtemp(prefix="mini-nvr-install-", dir="/opt")) / "runtime"
    fresh(initial, runtime)
    verify(runtime, initial)
    if mode != "candidate":
        (runtime / "recordings/preservation.fixture").write_bytes(secrets.token_bytes(128))
        expected = persisted(runtime)
        subprocess.run(["bash", candidate / "install.sh", "--project-dir", runtime], check=True)
        verify(runtime, candidate)
        assert persisted(runtime) == expected
        subprocess.run(["bash", runtime / "backend/rollback.sh", runtime / "backups/latest"], check=True)
        verify(runtime, initial)
        assert persisted(runtime) == expected
