#!/usr/bin/env bash
# Dependencies supplied by supported Debian/Ubuntu distributions. Docker Engine is a prerequisite.
set -euo pipefail
packages=()
command -v rsync >/dev/null || packages+=(rsync)
command -v cron >/dev/null || packages+=(cron)
command -v age >/dev/null || packages+=(age)
[[ -s /etc/ssl/certs/ca-certificates.crt ]] || packages+=(ca-certificates)
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then packages+=(ffmpeg); fi
if ! command -v htpasswd >/dev/null; then packages+=(apache2-utils); fi
if ! command -v curl >/dev/null; then packages+=(curl); fi
if ! command -v openssl >/dev/null; then packages+=(openssl); fi
/usr/bin/python3 -c 'from cryptography.hazmat.primitives.ciphers.aead import AESGCM' 2>/dev/null || packages+=(python3-cryptography)
/usr/bin/python3 -c 'import paho.mqtt.client' 2>/dev/null || packages+=(python3-paho-mqtt)
/usr/bin/python3 -c 'import websocket' 2>/dev/null || packages+=(python3-websocket)
if (( ${#packages[@]} )); then
  apt-get update
  apt-get install -y --no-install-recommends "${packages[@]}"
fi
/usr/bin/python3 -c 'import paho.mqtt.client, websocket; from cryptography.hazmat.primitives.ciphers.aead import AESGCM'
