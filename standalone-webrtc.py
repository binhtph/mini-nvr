#!/usr/bin/env python3
"""Stage the LAN-only WebRTC override for an installed Standalone runtime."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import tempfile


LAN_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")
)
OVERRIDE = "docker-compose.override.yml"
OTHER_OVERRIDES = ("compose.override.yaml", "compose.override.yml", "docker-compose.override.yaml")


def stage(runtime, addresses):
    addresses = list(dict.fromkeys(addresses))
    if not addresses or any(not isinstance(address, ipaddress.IPv4Address) or
                            not any(address in network for network in LAN_NETWORKS) for address in addresses):
        raise ValueError("Choose one or more private LAN or VPN IPv4 addresses.")
    if not runtime.is_absolute() or runtime.resolve() != runtime or not (runtime / ".fresh-nvr").is_file():
        raise ValueError("Choose the absolute path of an installed Standalone runtime.")
    interfaces = json.loads(subprocess.check_output(["ip", "-j", "-4", "address", "show", "up"]))
    local = {
        info["local"] for interface in interfaces for info in interface.get("addr_info", [])
        if "local" in info
    }
    if any(str(address) not in local for address in addresses):
        raise ValueError("Every selected IPv4 address must belong to an active interface on this host.")

    target = runtime / OVERRIDE
    if any(os.path.lexists(runtime / name) for name in OTHER_OVERRIDES) or target.is_symlink():
        raise ValueError("An operator-managed Compose override exists. Merge the WebRTC settings into it manually.")
    prefix = "# Mini NVR Standalone WebRTC override\n"
    env = {
        "MTX_WEBRTC": "true",
        "MTX_WEBRTCADDRESS": "127.0.0.1:8889",
        "MTX_WEBRTCENCRYPTION": "false",
        "MTX_WEBRTCLOCALUDPADDRESS": f"{addresses[0]}:8189" if len(addresses) == 1 else ":8189",
        "MTX_WEBRTCLOCALTCPADDRESS": "",
        "MTX_WEBRTCIPSFROMINTERFACES": "false",
        "MTX_WEBRTCADDITIONALHOSTS": ",".join(map(str, addresses)),
    }
    content = prefix + "services:\n  mediamtx:\n    environment:\n"
    content += "".join(f"      {key}: {json.dumps(value)}\n" for key, value in env.items())
    if target.exists() and (not target.is_file() or target.read_text() != content):
        raise ValueError("A different Compose override exists. Review it before changing WebRTC settings.")

    # Compose can interpolate the runtime's private settings. Keep rendered output in memory.
    result = subprocess.run(
        ["docker", "compose", "-f", "docker-compose.yml", "-f", "-", "config", "--format", "json"],
        cwd=runtime, input=content, text=True, capture_output=True, check=True,
    )
    service = json.loads(result.stdout)["services"].get("mediamtx", {})
    if service.get("network_mode") != "host":
        raise ValueError("The Standalone MediaMTX service must use host networking.")
    if not target.exists():
        with tempfile.NamedTemporaryFile(mode="w", dir=runtime, encoding="utf-8", delete=False) as output:
            output.write(content)
        pending = Path(output.name)
        try:
            os.link(pending, target)
        finally:
            pending.unlink()
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True, type=Path)
    parser.add_argument("--lan-ip", required=True, action="append", type=ipaddress.ip_address,
                        help="Reachable LAN or VPN address. Repeat for multiple networks.")
    args = parser.parse_args()
    try:
        target = stage(args.project_dir, args.lan_ip)
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"Unable to validate the local interface or Compose configuration (exit {error.returncode}).\n")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Staged {target}. Apply from the runtime during a maintenance window:")
    print("docker compose -f docker-compose.yml -f docker-compose.override.yml up -d --no-deps mediamtx")


if __name__ == "__main__":
    main()
