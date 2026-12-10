"""Exercise the interactive installer on an empty GitHub-hosted VM."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import shutil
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


def exercise_webrtc(source, runtime):
    def live_config():
        for _ in range(15):
            try:
                with urllib.request.urlopen("http://127.0.0.1:9997/v3/config/global/get", timeout=2) as response:
                    return json.load(response)
            except OSError:
                time.sleep(1)
        raise AssertionError("MediaMTX Control API did not recover")

    addresses = ["192.168.253.11", "192.168.253.12"]
    compose = ["docker", "compose", "-f", "docker-compose.yml"]
    apply = ["up", "-d", "--no-deps", "mediamtx"]
    override = runtime / "docker-compose.override.yml"
    configured = []
    assert live_config()["webrtc"] is False
    try:
        for address in addresses:
            subprocess.run(["ip", "addr", "add", f"{address}/32", "dev", "lo"], check=True)
            configured.append(address)
        command = [sys.executable, source / "standalone-webrtc.py", "--project-dir", runtime]
        for address in addresses:
            command.extend(["--lan-ip", address])
        subprocess.run(command, check=True)
        subprocess.run(compose + ["-f", str(override)] + apply, cwd=runtime, check=True)
        settings = live_config()
        assert settings["webrtc"] is True and settings["webrtcLocalUDPAddress"] == ":8189"
        assert settings["webrtcAdditionalHosts"] == addresses
        print("PASS Standalone fresh install and two-address WebRTC override")
    finally:
        if override.exists():
            override.unlink()
            subprocess.run(compose + apply, cwd=runtime, check=True)
        for address in configured:
            subprocess.run(["ip", "addr", "del", f"{address}/32", "dev", "lo"], check=True)
    assert live_config()["webrtc"] is False
    health()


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


def paho_available():
    return subprocess.run(["/usr/bin/python3", "-c", "import paho.mqtt.client"],
                          stderr=subprocess.DEVNULL).returncode == 0


def verify(runtime, source):
    for installed, tracked in [("VERSION", "VERSION"), ("backend/server.py", "server.py"),
                               ("webui/html/nvr.js", "web/nvr.js")]:
        assert (runtime / installed).read_bytes() == (source / tracked).read_bytes(), installed
    if (source / "web/fonts").is_dir():
        for asset in (source / "web/fonts").iterdir():
            assert (runtime / "webui/html/fonts" / asset.name).read_bytes() == asset.read_bytes()
    version = (source / "VERSION").read_bytes().strip()
    markers = rb'id="(?:releaseVersion|footerVersion)">([^<]+)<'
    for html in (source / "web/index.html", runtime / "webui/html/index.html"):
        assert re.findall(markers, html.read_bytes()) == [version, version], html
    health()


def persisted(runtime):
    files = ["config/cameras.json", "webui/.htpasswd", "recordings/preservation.fixture"]
    hashes = [hashlib.sha256((runtime / item).read_bytes()).digest() for item in files]
    return hashes, json.loads((runtime / "config/mini-nvr.json").read_text())["adminHash"]


def exercise_snapshots(runtime):
    manager = runtime / "nvr-backup.py"
    backups = runtime / "backups"
    version = (runtime / "VERSION").read_text().strip()
    latest = (backups / "latest").resolve()

    def command(*args, answer="", success=True):
        result = subprocess.run([sys.executable, manager, *args], input=answer, text=True, capture_output=True)
        assert (result.returncode == 0) == success, result.stderr
        return result.stdout + result.stderr

    def create():
        before = set(backups.iterdir())
        command("create")
        created, = set(backups.iterdir()) - before
        return created

    with tempfile.TemporaryDirectory(dir=runtime / "config") as fixture:
        sample = Path(fixture) / "sample"
        sample.write_text("saved")
        first = create()
        duplicate = create()
        assert (backups / "latest").resolve() == latest
        assert f"{first.name}\t{version}\tmanual" in command("list")
        assert "Several snapshots" in command("restore", version, answer="RESTORE\n", success=False)
        command("delete", duplicate.name, success=False)
        assert duplicate.is_dir()
        command("delete", duplicate.name, answer="DELETE\n")
        assert not duplicate.exists()
        sample.write_text("changed")
        before = set(backups.iterdir())
        command("restore", first.name, answer="RESTORE\n")
        assert sample.read_text() == "saved"
        recovery, = [p for p in set(backups.iterdir()) - before if p.name.startswith("before-restore-")]
        command("rollback", recovery.name, answer="RESTORE\n")
        assert sample.read_text() == "changed"
        with tempfile.TemporaryDirectory(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=backups) as folder:
            broken = Path(folder)
            shutil.copytree(first, broken, dirs_exist_ok=True)
            (broken / "sha256").unlink()  # Exercise failure recovery with a legacy-format snapshot.
            paths = (broken / "paths").read_text().splitlines()
            (broken / str(paths.index(str(runtime / "backend/server.py")))).write_text("raise SystemExit(1)\n")
            result = command("restore", broken.name, answer="RESTORE\n", success=False)
            assert "The prior runtime was recovered" in result, result
            assert sample.read_text() == "changed"
        (first / "sha256").write_text("corrupt\n")
        assert "checksum" in command("restore", first.name, answer="RESTORE\n", success=False)
        assert sample.read_text() == "changed"
        health()
    print("PASS Standalone snapshot create, list, confirmed delete, restore/rollback by ID, recovery on failure, ambiguous version and checksum rejection")


if __name__ == "__main__":
    candidate = Path(__file__).resolve().parents[2]
    mode = sys.argv[1]
    if os.geteuid() != 0 or mode not in {"candidate", "baseline", "beta3", "v291", "v294", "v295", "v296", "v297", "v298", "v299", "v2910", "v29101", "v29102", "v2911", "v2912", "v300", "v301", "v302", "v303", "v304", "v305", "v3051", "v3052"}:
        sys.exit("Requires root on a disposable VM and a candidate or configured baseline argument")
    initial = candidate if mode == "candidate" else candidate / "baseline"
    runtime = Path(tempfile.mkdtemp(prefix="mini-nvr-install-", dir="/opt")) / "runtime"
    if mode == "candidate":
        quota = runpy.run_path(str(candidate / "deploy/standalone/fresh-storage.py"))
        gib = quota["GIB"]
        free = quota["available_bytes"]
        default = quota["default_cap"]
        assert str(default(free(3 * gib + gib // 2, 4 * gib, True), True)) == "0.5"
        assert str(default(free(3 * gib, 8 * gib, False), False)) == "6"
        assert str(default(free(4 * gib, 40 * gib, False), False)) == "20"
        for available in (free(3 * gib - 1, 40 * gib, False), free(4 * gib, 2 * gib + 1, False)):
            try:
                default(available, False)
            except ValueError:
                pass
            else:
                raise AssertionError("The installer accepted a volume below its free-space reserve")
        paho_before = paho_available()
        cancelled = subprocess.run(["bash", candidate / "fresh-install.sh", "--project-dir", runtime],
                                   input="CANCEL\n", text=True, capture_output=True, timeout=30)
        assert cancelled.returncode == 1 and "Fresh install: creates" in cancelled.stdout
        assert not runtime.exists() and paho_available() == paho_before
        invalid = subprocess.run(["bash", candidate / "fresh-install.sh", "--project-dir", runtime],
                                 input="FRESH\n\nNaN\n\n", text=True, capture_output=True, timeout=30)
        assert invalid.returncode == 1 and "Invalid hard cap" in invalid.stderr
        assert not runtime.exists() and paho_available() == paho_before
    fresh(initial, runtime)
    verify(runtime, initial)
    if mode == "candidate":
        assert paho_available(), "Fresh installer did not make Paho available to the system Python"
        archive_python, = runtime.glob("archive-python-*/bin/python3")
        subprocess.run([archive_python, "-c",
                        "import boto3, botocore, smbclient; from google_auth_oauthlib.flow import Flow; "
                        "assert boto3.__version__ == botocore.__version__ == '1.39.0'"], check=True)
        exec_start = subprocess.check_output(["systemctl", "show", "mini-nvr.service", "-p", "ExecStart"], text=True)
        assert str(archive_python) in exec_start, "Backend does not use the archive environment"
        unrelated = runtime.with_name("other-runtime")
        refused = subprocess.run(["bash", candidate / "fresh-install.sh", "--project-dir", unrelated],
                                 input="FRESH\n", text=True, capture_output=True, timeout=30)
        assert refused.returncode == 1 and "Existing Mini NVR" in refused.stderr and not unrelated.exists()
        print("PASS FRESH quota, cancellation, invalid quota and existing-instance refusal; confirmed install has Paho")
        exercise_webrtc(candidate, runtime)
        exercise_snapshots(runtime)
    if mode != "candidate":
        (runtime / "recordings/preservation.fixture").write_bytes(secrets.token_bytes(128))
        expected = persisted(runtime)
        discovery = runtime / "config/mqtt-discovery.json"
        mqtt_baselines = {"v294", "v295", "v296", "v297", "v298", "v299", "v2910", "v29101", "v29102", "v2911", "v2912", "v300", "v301", "v302", "v303", "v304", "v305", "v3051", "v3052"}
        if mode in mqtt_baselines:
            discovery.write_text(json.dumps({"enabled":False, "host":"broker.example.invalid",
                                             "port":1883, "tls":False, "id":secrets.token_hex(16)}))
            old_discovery = discovery.read_bytes()
        subprocess.run(["bash", candidate / "install.sh", "--project-dir", runtime], check=True)
        verify(runtime, candidate)
        assert persisted(runtime) == expected
        if mode in mqtt_baselines:
            assert discovery.read_bytes() == old_discovery
        if mode in ({"beta3", "v291"} | mqtt_baselines):
            previous = (initial / "VERSION").read_text().strip()
            subprocess.run([sys.executable, runtime / "nvr-backup.py", "rollback", f"v{previous}"],
                           input="RESTORE\n", text=True, check=True)
        else:
            subprocess.run(["bash", runtime / "backend/rollback.sh", runtime / "backups/latest"], check=True)
        verify(runtime, initial)
        assert persisted(runtime) == expected
        if mode in mqtt_baselines:
            assert discovery.read_bytes() == old_discovery
