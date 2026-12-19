"""Standalone Control API failure handling. No real containers or storage."""
import copy
from pathlib import Path
import runpy
import tempfile
from unittest.mock import patch

from nvr_features import mediamtx_watchdog as monitor

upgrade = runpy.run_path(str(Path(__file__).parent / "deploy/standalone/mediamtx-upgrade.py"))
change = upgrade["change_image"]
original = "services:\n  mediamtx:\n    image: bluenviron/mediamtx:1.21.4 # pinned\n"
expected = "ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.1"
assert upgrade["IMAGE"] == expected
for old in ("bluenviron/mediamtx:1.21.4", "bluenviron/mediamtx:1.22.1",
            "ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.0"):
    assert upgrade["version_key"](upgrade["version_of"](old)) < upgrade["version_key"](upgrade["TARGET"])
    for quote in ("", "'", '"'):
        old_config = original.replace("bluenviron/mediamtx:1.21.4", quote + old + quote)
        assert change(old_config, old) == old_config.replace(old, expected)
assert upgrade["version_of"](expected) == upgrade["TARGET"]
assert upgrade["version_key"]("1.22.2") > upgrade["version_key"](upgrade["TARGET"])
assert (Path(__file__).parent / "fresh-install.sh").read_text().count(expected) == 2
for invalid in (original + original, original.replace("bluenviron", "custom"), original.replace("1.21.4", "latest")):
    try:
        change(invalid, "bluenviron/mediamtx:1.21.4")
    except SystemExit:
        continue
    raise AssertionError("Unmanaged Compose was accepted")
for bad in ("custom:1.22.1", "bluenviron/mediamtx:latest", expected + "-custom"):
    try:
        upgrade["version_of"](bad)
    except SystemExit:
        continue
    raise AssertionError("Custom image was accepted")

with (patch.object(monitor, "docker_state", side_effect=["activating"] * 4 + ["active"]),
      patch.object(monitor.time, "sleep") as wait,
      patch.object(monitor.subprocess, "check_output", return_value=b"123") as inspect_pid):
    assert monitor.recording_pid() == 123 and wait.call_count == 4
    inspect_pid.assert_called_once()

for transition in ("activating", "deactivating"):
    with (patch.object(monitor, "docker_state", return_value=transition),
          patch.object(monitor.time, "sleep"),
          patch.object(monitor.subprocess, "check_output") as inspect_pid):
        assert monitor.recording_pid() is None
        inspect_pid.assert_not_called()

with (patch.object(monitor, "docker_state", return_value="active"),
      patch.object(monitor.time, "sleep"),
      patch.object(monitor.subprocess, "check_output", side_effect=[TimeoutError(), b"456"])):
    assert monitor.recording_pid() == 456

with (patch.object(monitor, "docker_state", return_value="active"),
      patch.object(monitor.time, "sleep"),
      patch.object(monitor.subprocess, "check_output", side_effect=TimeoutError())):
    try:
        monitor.recording_pid()
    except TimeoutError:
        pass
    else:
        raise AssertionError("A persistent Docker failure must fail closed")

with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    state = base / "sample.json"
    service = {"Id": "fixture", "State": {"Status": "running", "Pid": 12, "StartedAt": "first"},
               "Mounts": [{"Destination": "/recordings", "Source": tmp},
                          {"Destination": "/mediamtx.yml", "Source": str(base / "mediamtx.yml")}]}

    def run(valid=True):
        monitor.probe(base, base, state, lambda: valid)

    with (patch.object(monitor, "inspect_service", return_value=service) as inspect,
          patch.object(monitor, "blocked", return_value=False) as blocked,
          patch.object(monitor, "healthy", return_value=False) as healthy,
          patch.object(monitor.time, "sleep"), patch.object(Path, "samefile", return_value=True),
          patch.object(monitor.subprocess, "run") as restart):
        run()
        run()
        restart.assert_not_called()
        healthy.return_value = True
        run()
        assert not state.exists()
        healthy.return_value = False
        run()
        run()
        blocked.return_value = True
        run()
        blocked.return_value = False
        run(valid=False)
        changed = copy.deepcopy(service)
        changed["State"]["Status"] = "exited"
        inspect.side_effect = [service, changed]
        run()
        inspect.side_effect = None
        restart.assert_not_called()
        healthy.side_effect = [False, False, True]
        run()
        assert restart.call_args.args[0] == ["docker", "restart", "--time", "10", "fixture"]
        healthy.side_effect = None
        for _ in range(4):
            run()
        restart.assert_called_once()
        state.with_suffix(".restart").unlink()
        service["State"]["Status"] = "exited"
        run()
        assert not state.exists()
        restart.assert_called_once()
print("PASS MediaMTX image selection, recovery confirmation, cooldown, blocked thread, storage and stop")
