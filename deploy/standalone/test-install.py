"""Exercise the interactive installer on an empty GitHub-hosted VM."""
import base64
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
import urllib.error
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


def running_mediamtx():
    for _ in range(20):
        try:
            with urllib.request.urlopen("http://127.0.0.1:9997/v3/info", timeout=2) as response:
                return json.load(response)["version"]
        except OSError:
            time.sleep(1)
    raise AssertionError("MediaMTX Control API did not recover")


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


def fresh(source, runtime, open_viewer=False):
    child = pexpect.spawn("bash", [str(source / "fresh-install.sh"), "--project-dir", str(runtime)],
                          encoding="utf-8", timeout=420)
    viewer = '' if open_viewer else secrets.token_urlsafe(24)
    admin = secrets.token_hex(2) if open_viewer else secrets.token_urlsafe(24)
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
    if open_viewer:
        with urllib.request.urlopen("http://127.0.0.1:8088/", timeout=5) as response:
            assert response.status == 200
        request = urllib.request.Request("http://127.0.0.1:8088/nvr/auth/login",
                                         json.dumps({"adminPassword": admin}).encode(),
                                         {"Content-Type": "application/json", "X-NVR-Action": "1"})
        with urllib.request.urlopen(request, timeout=5) as response:
            assert json.load(response)["ok"]
        for invalid in ("", None):
            try:
                with urllib.request.urlopen(urllib.request.Request(
                    request.full_url, json.dumps({"adminPassword": invalid}).encode(),
                    {"Content-Type": "application/json", "X-NVR-Action": "1"}), timeout=5):
                    raise AssertionError("Empty Admin password accepted")
            except urllib.error.HTTPError as error:
                assert error.code == 403
        print("PASS Standalone Viewer without a login and short Admin password")
    return admin


def check_viewer_change(admin):
    root = "http://127.0.0.1:8088"
    headers = {"Content-Type": "application/json", "X-NVR-Action": "1"}
    login = urllib.request.Request(root + "/nvr/auth/login",
                                   json.dumps({"adminPassword": admin}).encode(), headers)
    with urllib.request.urlopen(login, timeout=5) as response:
        assert json.load(response)["ok"]
        headers["Cookie"] = response.headers["Set-Cookie"].split(";", 1)[0]

    def check_http(expected):
        for _ in range(20):
            try:
                with urllib.request.urlopen(root + "/", timeout=3) as response:
                    code = response.status
            except urllib.error.HTTPError as error:
                code = error.code
            if code == expected:
                return
            time.sleep(.25)
        raise AssertionError(f"Standalone Viewer expected HTTP {expected}, got {code}")

    password = secrets.token_hex(2)
    for value, expected in [(password, 401), ("", 200)]:
        request = urllib.request.Request(root + "/nvr/config/viewer-password",
                                         json.dumps({"newPassword": value}).encode(), headers)
        with urllib.request.urlopen(request, timeout=20) as response:
            assert json.load(response)["ok"]
        check_http(expected)
        if value:
            encoded = base64.b64encode(("viewer:" + value).encode()).decode()
            with urllib.request.urlopen(urllib.request.Request(
                root + "/", headers={"Authorization": "Basic " + encoded}), timeout=5) as response:
                assert response.status == 200
            headers["Authorization"] = "Basic " + encoded
    print("PASS Standalone Viewer password update after upgrade and after Nginx reload")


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
    if os.geteuid() != 0 or mode not in {"candidate", "v341", "v340", "v330", "v323", "v322", "v315", "v314", "v312", "v311", "baseline", "beta3", "v291", "v294", "v295", "v296", "v297", "v298", "v299", "v2910", "v29101", "v29102", "v2911", "v2912", "v300", "v301", "v302", "v303", "v304", "v305", "v3051", "v3052"}:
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
    admin = fresh(initial, runtime, open_viewer=mode == "candidate")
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
        assert running_mediamtx() == "v1.22.1-nvr.1"
        # Exercise the installed cron entry against a real running container.
        # Only systemd startup timing is simulated. A premature stop changes StartedAt.
        stamp = ["docker", "inspect", "-f", "{{.State.StartedAt}}", "mediamtx"]
        before = subprocess.check_output(stamp)
        with tempfile.TemporaryDirectory() as scratch:
            shim = Path(scratch) / "systemctl"
            shim.write_text("#!/bin/sh\nif [ ! -f \"$0.ready\" ]; then touch \"$0.ready\"; echo activating; else echo active; fi\n")
            shim.chmod(0o700)
            guard = subprocess.run(["/usr/bin/python3", runtime / "backend/cleanup.py",
                                    "--config", runtime / "config/storage.json"],
                                   env=dict(os.environ, PATH=scratch + ":" + os.environ["PATH"]),
                                   check=True, capture_output=True, text=True, timeout=45)
            assert Path(str(shim) + ".ready").exists() and "Safety guard OK" in guard.stdout
        assert subprocess.check_output(stamp) == before and running_mediamtx() == "v1.22.1-nvr.1"
        exercise_webrtc(candidate, runtime)
        current_id = subprocess.check_output(["docker", "inspect", "-f", "{{.Id}}", "mediamtx"])
        subprocess.run(["bash", candidate / "install.sh", "--project-dir", runtime], check=True)
        with urllib.request.urlopen("http://127.0.0.1:8088/", timeout=5) as response:
            assert response.status == 200
        print("PASS Standalone open Viewer survives an upgrade")
        assert subprocess.check_output(["docker", "inspect", "-f", "{{.Id}}", "mediamtx"]) == current_id
        check_viewer_change(admin)
        exercise_snapshots(runtime)
    if mode != "candidate":
        (runtime / "recordings/preservation.fixture").write_bytes(secrets.token_bytes(128))
        expected = persisted(runtime)
        project = runtime / "docker-compose.yml"
        override = runtime / "docker-compose.override.yml"
        if mode == "v330":
            # Reproduce an existing Standalone runtime updated through several releases.
            project.write_text(project.read_text().replace("mediamtx:1.22.1", "mediamtx:1.21.4"))
            override.write_text("services:\n  mediamtx:\n    environment:\n      MTX_WEBRTC: 'yes'\n      MTX_WEBRTCADDITIONALHOSTS: '192.0.2.1,192.0.2.2'\n")
            subprocess.run(["docker", "compose", "up", "-d", "mediamtx"], cwd=runtime, check=True)
            assert running_mediamtx() == "v1.21.4"
            old_override = override.read_bytes()
        original_project = project.read_bytes()
        if mode == "v330":
            # Force a failed readiness check only after a real image switch.
            with tempfile.TemporaryDirectory() as scratch:
                damaged = Path(scratch) / "source"
                shutil.copytree(candidate, damaged, ignore=shutil.ignore_patterns(".git", "baseline"))
                helper = damaged / "deploy/standalone/mediamtx-upgrade.py"
                helper.write_text(helper.read_text().replace("    wait_ready(root, mount, TARGET)",
                                  '    raise SystemExit("simulated readiness failure")'))
                failed = subprocess.run(["bash", damaged / "install.sh", "--project-dir", runtime],
                                        capture_output=True, text=True)
                assert failed.returncode and "simulated readiness failure" in failed.stderr
                assert running_mediamtx() == "v1.21.4"
                assert project.read_bytes() == original_project and override.read_bytes() == old_override
                assert persisted(runtime) == expected
                health()
        original_version = running_mediamtx()
        if mode == "v341":
            assert original_version == "v1.22.1"
        discovery = runtime / "config/mqtt-discovery.json"
        mqtt_baselines = {"v341", "v340", "v330", "v323", "v322", "v315", "v314", "v312", "v311", "v294", "v295", "v296", "v297", "v298", "v299", "v2910", "v29101", "v29102", "v2911", "v2912", "v300", "v301", "v302", "v303", "v304", "v305", "v3051", "v3052"}
        if mode in mqtt_baselines:
            discovery.write_text(json.dumps({"enabled":False, "host":"broker.example.invalid",
                                             "port":1883, "tls":False, "id":secrets.token_hex(16)}))
            old_discovery = discovery.read_bytes()
        if mode == "v340":
            boot = next(int(line.split()[1]) for line in Path('/proc/stat').read_text().splitlines()
                        if line.startswith('btime '))
            job_file = runtime / "config/web-service-job.json"
            job_file.write_text(json.dumps(dict(id=secrets.token_hex(12), target='mediamtx',
                                  state='unknown', created=boot-120, updated=boot-60)))
            before = subprocess.check_output(["docker", "inspect", "-f", "{{.State.StartedAt}}", "mediamtx"])
        subprocess.run(["bash", candidate / "install.sh", "--project-dir", runtime], check=True)
        verify(runtime, candidate)
        if mode == "v340":
            for _ in range(45):
                if json.loads(job_file.read_text())['state'] == 'acknowledged':
                    break
                time.sleep(1)
            else:
                subprocess.run(["systemctl", "list-units", "--all", "--plain", "--no-legend",
                                "mini-nvr-web-maintenance-*"], check=False)
                print("Maintenance state:", json.loads(job_file.read_text())['state'])
                raise AssertionError("Pre-boot maintenance job remained locked")
            assert subprocess.check_output(["docker", "inspect", "-f", "{{.State.StartedAt}}", "mediamtx"]) != before
            print("PASS upgrade closes verified pre-boot job using real systemd, Docker and API")
        assert persisted(runtime) == expected
        assert running_mediamtx() == "v1.22.1-nvr.1"
        if mode == "v330":
            assert override.read_bytes() == old_override
            with urllib.request.urlopen("http://127.0.0.1:9997/v3/config/global/get", timeout=3) as response:
                assert json.load(response)["webrtcAdditionalHosts"] == ["192.0.2.1", "192.0.2.2"]
        if mode in mqtt_baselines:
            assert discovery.read_bytes() == old_discovery
        if mode in ({"beta3", "v291"} | mqtt_baselines):
            previous = (initial / "VERSION").read_text().strip()
            selector = (runtime / "backups/latest").resolve().name if mode in {"v330", "v341"} else f"v{previous}"
            subprocess.run([sys.executable, runtime / "nvr-backup.py", "rollback", selector],
                           input="RESTORE\n", text=True, check=True)
        else:
            subprocess.run(["bash", runtime / "backend/rollback.sh", runtime / "backups/latest"], check=True)
        verify(runtime, initial)
        assert running_mediamtx() == original_version
        assert project.read_bytes() == original_project
        if mode == "v330":
            assert override.read_bytes() == old_override
        assert persisted(runtime) == expected
        if mode in mqtt_baselines:
            assert discovery.read_bytes() == old_discovery
