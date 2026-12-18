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
assert change(original, "1.21.4", "1.22.1") == original.replace("1.21.4", "1.22.1")
for invalid in (original + original, original.replace("bluenviron", "custom"), original.replace("1.21.4", "latest")):
    try:
        change(invalid, "1.21.4", "1.22.1")
    except SystemExit:
        continue
    raise AssertionError("Unmanaged Compose was accepted")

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
