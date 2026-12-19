# Mini NVR 3.4.1 · Installation and maintenance

[README](../README.md) · [User guide](USER-GUIDE.en.md) · [Scripts](SCRIPTS.md)

Choose one deployment. Each section covers layout, installation, upgrade, recovery and removal.

| Platform | When to use it | Start here |
|---|---|---|
| [Standalone](#standalone) | Dedicated Ubuntu host with systemd and sudo | [Linux media](#linux) |
| [Docker Compose](#docker-compose) | Existing container host with persistent volumes | [Linux media](#linux) |
| [Home Assistant App](#home-assistant-app) | HAOS amd64 / aarch64, Supervisor, Ingress | [Install from catalog](#home-assistant-app) |

Use a 64-bit machine, stable power, synchronized clock, wired network where possible and an RTSP camera reachable from the recorder. Start with one H.264 stream. Add cameras gradually while checking CPU, temperature, RAM and disk throughput. Each continuous 1 Mbit/s uses about 10.8 GB/day. Add simultaneous streams and reserve space for events, system data and protected clips. Prefer an SSD or high-endurance card.

Restrict access to trusted LAN/VPN clients. Replace examples. Keep passwords out of Git and shell history. Back up configuration and video separately. Allow recording downtime for image or disk changes.

## Linux

Examples use Ubuntu Server 24.04 and Bash. Install [Docker Engine and the Compose plugin](https://docs.docker.com/engine/install/ubuntu/) for your architecture, keeping Docker packages from one source. Verify the host first.

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl unzip git python3 util-linux iproute2
sudo systemctl enable --now docker
sudo docker info --format '{{.Architecture}}'
sudo docker compose version
lsblk -o NAME,SIZE,MODEL,FSTYPE,UUID,MOUNTPOINTS
df -h /
```

1. Attach the disk to the host or pass it through to the VM. Identify the ext4 partition by size and UUID. For a new empty disk, create a GPT partition and format it as ext4 with Linux Disks first. Formatting destroys data. Never select the system disk or reformat existing recordings.
2. Keep the current mount on upgrades. For a new disk run these commands and add one line to [fstab](https://man7.org/linux/man-pages/man5/fstab.5.html), replacing the sample UUID.

```bash
sudo mkdir -p /mnt/nvr
sudo cp -a /etc/fstab "/etc/fstab.before-nvr-$(date +%s)"
sudoedit /etc/fstab
```

```fstab
UUID=REPLACE_WITH_EXT4_UUID /mnt/nvr ext4 defaults,noatime,nofail 0 2
```

3. Proceed only with the expected UUID, `rw`, at least 3 GiB free on root and room for the quota plus at least 2 GiB on media. `nofail` allows boot without the disk. Always verify the mount before creating directories or starting Compose.

```bash
sudo systemctl daemon-reload
sudo mount /mnt/nvr
mountpoint /mnt/nvr && findmnt -T /mnt/nvr -o TARGET,SOURCE,UUID,OPTIONS
df -h / /mnt/nvr
```

### Get the Linux distribution

Use a new directory per release. Continue only after SHA-256 verification succeeds. Use Git instead of ZIP for the interactive version selector.

```bash
V=3.4.1
mkdir -p "$HOME/nvr-src/$V" && cd "$HOME/nvr-src/$V"
URL="https://github.com/binhtph/mini-nvr/releases/download/v$V"
curl -fSLO "$URL/mini-nvr-$V.zip" &&
curl -fSLO "$URL/SHA256SUMS" &&
sha256sum --strict -c SHA256SUMS &&
unzip -q "mini-nvr-$V.zip" && cd mini-nvr && cat VERSION
```

```bash
git clone --branch v3.4.1 https://github.com/binhtph/mini-nvr.git mini-nvr-src
cd mini-nvr-src
```

## Standalone

The host runs the backend under systemd, Storage Guard via cron, and Nginx and MediaMTX in Docker. Use one instance because service names and ports are fixed. Run from trusted source outside the runtime.

```text
/opt/mini-nvr/
  backend/                 mini-nvr.service · 127.0.0.1:8091
  webui/                   camera-webui · TCP 8088
  .env, docker-compose.yml, mediamtx.yml   mediamtx · API 127.0.0.1:9997
  config/                  JSON
  backups/                 snapshots
/mnt/nvr/recordings/       → /recordings
```

### Fresh install

```bash
RT=/opt/mini-nvr
mountpoint -q /mnt/nvr && sudo bash ./fresh-install.sh --project-dir "$RT"
```

1. Confirm the empty target and type `FRESH`. Select `/mnt/nvr/recordings` on the mounted disk, e.g. 20 GiB and `48h` if it fits. The default runtime directory uses the system disk and a 30-minute age limit.
2. After confirmation, the installer adds missing cron, HTTPS, password, FFmpeg, Paho MQTT, WebSocket, encryption, copy and backup dependencies. Set separate `viewer` and Admin passwords. An empty Viewer password allows viewing by anyone who can reach the port.
3. Open `http://HOST:8088`, sign in as `viewer` and use the account icon for Admin. WebRTC is optional, see [LAN/VPN commands](SCRIPTS.md). Test the [first clip](#check).

### Backup, upgrade from 3.4.0 and rollback

Set `RT` to the existing runtime and use its actual mount. Save the encrypted backup outside it and keep its password separately. Confirm API availability, then run from new source. Do not repeat FRESH.

```bash
RT=/opt/mini-nvr
command -v age >/dev/null || sudo apt-get install -y age
if sudo test -f "$RT/docker-compose.override.yml"; then
  sudo cp -a "$RT/docker-compose.override.yml" "/root/nvr-override-$(date +%s).yml"
fi
sudo bash "$RT/backup-project.sh" "/root/nvr-$(date +%Y%m%d-%H%M%S).tar.gz.age" &&
curl -fsS --max-time 5 http://127.0.0.1:9997/v3/info &&
sudo bash ./install.sh --project-dir "$RT"
sudo python3 "$RT/nvr-backup.py" --project-dir "$RT" list
sudo bash "$RT/status.sh" --stdout-only
```

Standalone uses `ghcr.io/binhtph/mini-nvr:mediamtx-1.22.1-nvr.1` on AMD64 and ARM64. Docker and the Home Assistant App include the same patched recorder. For an older managed image, including upstream 1.22.1, the installer preflights the local or downloaded image, validates config, saves Compose and recreates MediaMTX only as needed. Overrides are retained. Failed readiness triggers a rollback attempt. An up-to-date MediaMTX keeps its sessions. Review custom images manually. Keep old images until rollback is no longer needed.

To revert, choose the `installer` ID for the previous version and confirm `RESTORE`. Repeat the [clip check](#check). To remove the service, use the second action separately and confirm `UNINSTALL`. Preserve the runtime and media until your backups are verified.

```bash
sudo python3 "$RT/nvr-backup.py" --project-dir "$RT" rollback SNAPSHOT_ID
```

```bash
sudo bash "$RT/uninstall.sh"
```

## Docker Compose

One `nvr` container runs Nginx, backend, MediaMTX and scheduler. The `mini-nvr_config` volume supplies `/data` and host media mounts at `/recordings`. The Linux example uses the published image. Keep the project name across source directories.

### First start

In the downloaded source, create configuration outside the repository. Create password files on first install only. Replace the example IP with the host address and use different passwords.

```bash
D="$HOME/.config/mini-nvr"
umask 077
mkdir -p "$D"
mountpoint -q /mnt/nvr && sudo mkdir -p /mnt/nvr/recordings
for role in admin viewer; do
  read -rsp "$role password: " pw && echo
  [[ -n "$pw" ]] && printf '%s\n' "$pw" > "$D/$role"
  unset pw
done
cat > "$D/runtime.env" <<EOF
RECORDINGS_DIR=/mnt/nvr/recordings
ADMIN_PASSWORD_FILE=$D/admin
VIEWER_PASSWORD_FILE=$D/viewer
NVR_BIND_IP=192.0.2.10
NVR_WEBRTC_HOSTS=192.0.2.10
TZ=Asia/Ho_Chi_Minh
EOF
cat > "$D/image.yaml" <<'EOF'
services:
  nvr:
    image: ghcr.io/binhtph/mini-nvr:3.4.1
EOF
```

Define `dc` in each Bash session from the source directory. TCP 8088 and UDP 8189 bind one IP. `NVR_WEBRTC_HOSTS` takes comma-separated IPs. Each advertised IP must actually route to the UDP port.

```bash
D="$HOME/.config/mini-nvr"
dc() {
  sudo docker compose -p mini-nvr --env-file "$D/runtime.env" \
    -f deploy/docker/compose.yaml -f "$D/image.yaml" "$@"
}
mountpoint -q /mnt/nvr && dc config --quiet && dc pull nvr && dc up -d --no-build
dc ps
```

Open `http://HOST:8088` as `viewer` with its password and sign in as Admin from the account icon. Verify [recording and playback](#check). On Docker Desktop, share bind paths with the Linux VM. A Docker-managed named volume is separate from a Windows media directory.

### Upgrade, rollback and removal

1. Verify the running project, volume name, video directory and secrets. Keep their existing values. Export settings in the UI and back up the stopped volume. Store the tar containing secrets in encrypted storage.

```bash
umask 077
sudo docker volume inspect mini-nvr_config --format '{{.Name}}' &&
dc stop &&
sudo docker run --rm -v mini-nvr_config:/data:ro alpine:3.22 tar -C /data -czf - . > "$D/config-$(date +%s).tgz"
```

2. Check `tar -tzf FILE.tgz >/dev/null`, save the old image file and set `image.yaml` to tag `3.4.1`. Repeat `dc pull nvr` and `mountpoint -q /mnt/nvr && dc up -d --no-build`. Check existing cameras and a new clip.
3. Roll back to the previous tag and matching configuration. To restore data, stop the container, extract into a new unused volume and add the override below. Substitute `FILE.tgz` and check the mount before starting. Keep the override for future runs.

```bash
dc stop
RESTORED="mini-nvr-restore-$(date +%s)"
sudo docker volume create "$RESTORED" &&
sudo docker run --rm -i -v "$RESTORED:/data" alpine:3.22 tar -C /data -xzf - < "$D/FILE.tgz" &&
printf 'volumes:\n  config:\n    external: true\n    name: %s\n' "$RESTORED" > "$D/restore.yaml" &&
mountpoint -q /mnt/nvr && dc -f "$D/restore.yaml" up -d --no-build
```

4. Remove services with `dc down` using the same Compose files. Retain the volume, secrets and recordings. Omit `-v`.

## Home Assistant App

Supervisor manages `ghcr.io/binhtph/mini-nvr-ha`. Ingress uses internal port 8099. Configuration is in `/data`, video defaults to `/media/mini-nvr`. Existing libraries may use a nested `recordings` folder. Do not run Linux installers on HAOS.

1. Use an HA administrator account. For separate media, attach an SSD to the host/VM. Under **Settings → System → Storage**, add [Local disk storage](https://www.home-assistant.io/common-tasks/os/#local-disk-storage) as **Media** named `camera` if available. Review formatting warnings. Leave `recording_storage` empty without that disk.
2. Open **Settings → Apps → App Store → ⋮ → Repositories**, add `https://github.com/binhtph/ha-addons`, refresh and install **Mini NVR** (experimental). In **Configuration**, set a real Admin password and the following options.

```yaml
admin_password: "REPLACE_WITH_PRIVATE_PASSWORD"
viewer_password: ""
direct_web: false
quota_gib: 20
recording_storage: ""
timezone: "Asia/Ho_Chi_Minh"
log_level: info
webrtc_hosts: ""
```

3. For the mounted Media disk use `recording_storage: camera` to select `/media/camera/mini-nvr`. Changing storage leaves old clips in place. Save, enable Start on boot and Show in sidebar and select Start → Open Web UI. HA supplies Viewer access through Ingress. Sign in as Mini NVR Admin to configure. Direct access requires Viewer credentials, `direct_web` and port mapping in Network.
4. Test the [first clip](#check). Under **Settings → System → Backups** make a manual backup selecting only the Mini NVR App. Download it and retain decryption details before Update. Select Media separately or back up videos independently. Retest Ingress and recording after updating.
5. Use Supervisor Restore with the matching App backup to roll back. On a new machine re-add the repository, restore the App and attach matching media before starting. After verifying backups use Stop → Uninstall for removal. Preserve Media.

<a id="check"></a>
## Verify every deployment

1. Check MediaMTX API in **System → Overview** and verify path, capacity and Storage Guard in **Storage & Backup → Recording storage**. Stop here on a storage mismatch.
2. As Admin use **Cameras & Recording → Camera → Add**. Enter a name and replace `rtsp://camera.example.invalid:554/stream1` with your test SD source. Save in OFF, then check moving video in **Live View**.
3. Choose continuous SD, wait at least two minutes and open **Playback**. Pick camera, date and a completed segment. Play to the end. Repeat after a scheduled restart. Return to OFF after testing if desired. [Continue configuration](USER-GUIDE.en.md).
