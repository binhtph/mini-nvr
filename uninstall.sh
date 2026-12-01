#!/usr/bin/env bash
# Installed runtime helper. Keep all files/video, remove only verified NVR registrations.
set -Eeuo pipefail
umask 077
BASE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ $EUID == 0 && -f "$BASE/.fresh-nvr" ]] || { echo 'Run installed uninstall.sh as root'; exit 1; }
exec 9>/run/mini-nvr-maintenance.lock; flock -n 9 || exit 1
for spec in "mediamtx|$BASE/mediamtx.yml => /mediamtx.yml" "camera-webui|$BASE/webui/.htpasswd => /etc/nginx/.htpasswd"; do
  c=${spec%%|*}; expected=${spec#*|}
  if docker inspect "$c" >/dev/null 2>&1; then
    docker inspect "$c" --format '{{range .Mounts}}{{println .Source "=>" .Destination}}{{end}}' | grep -Fxq "$expected" || { echo "Container $c belongs to another project"; exit 1; }
  fi
done
for f in /etc/cron.d/camera-backup /etc/systemd/system/mini-nvr.service; do
  [[ ! -f "$f" ]] || grep -Fq "$BASE/" "$f" || { echo "Foreign registration: $f"; exit 1; }
done
printf 'Stop and remove Mini NVR containers, service and guard only. Keep project %s, storage, config, credentials, backups.\n' "$BASE"
read -rp 'Type UNINSTALL to proceed: ' ack; [[ $ack == UNINSTALL ]] || exit 1
B=$(mktemp -d "$BASE/backups/uninstall-XXXXXX")
for f in /etc/cron.d/camera-backup /etc/systemd/system/mini-nvr.service /etc/tmpfiles.d/mini-nvr.conf; do [[ ! -f "$f" ]] || cp -a "$f" "$B/"; done
if systemctl is-active --quiet mini-nvr.service; then systemctl stop mini-nvr.service; fi
exec 8>/run/camera-backup.lock; flock -w 30 8 || { echo "Storage guard busy; retry"; exit 1; }
for c in mediamtx camera-webui; do if docker inspect "$c" >/dev/null 2>&1; then docker rm -f "$c"; fi; done
rm -f /etc/cron.d/camera-backup
flock -u 8; exec 8>&-
systemctl disable mini-nvr.service 2>/dev/null || true
rm -f /etc/systemd/system/mini-nvr.service /etc/tmpfiles.d/mini-nvr.conf
systemctl daemon-reload
printf 'Uninstalled registrations; saved at %s. Data and project retained. Reinstall using source resume-install.sh.\n' "$B"
