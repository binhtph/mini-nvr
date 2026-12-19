#!/usr/bin/env bash
set -euo pipefail
umask 077
scripts=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "$RUNNER_TEMP/mini-nvr-haos-XXXXXX")
camera_name="nvr-haos-camera-$GITHUB_RUN_ID"
ice_tap=nvr-ice-test
ice_host=192.168.253.1
ice_address=192.168.253.2
ice_mac=52:54:00:10:20:22
ice_tap_added=false
cleanup() {
  for pidfile in "$work"/*.pid; do
    if [[ -f "$pidfile" ]]; then kill "$(cat "$pidfile")" || true; fi
  done
  docker rm -f "$camera_name" >/dev/null 2>&1 || true
  if $ice_tap_added; then ip link del "$ice_tap" || true; fi
}
trap cleanup EXIT
candidate=${NVR_HA_VERSION:?}
baseline=3.4.0
baseline_digest=sha256:5bf62016a41c77ca3ab24db1c02b5c547958f66c516c4c4c2669ff5476eb1a64
image=ghcr.io/binhtph/mini-nvr-ha
source_ssh=25221
target_ssh=25222
source_web=19123
target_web=19124
app_name=mini_nvr_handoff_lab
slug=local_mini_nvr_handoff_lab
app_path=/mnt/data/supervisor/apps/local/$app_name
backup_path=/mnt/data/supervisor/backup
supervisor_socket=/run/supervisor/supervisor/core/supervisor.sock
app_api="http://supervisor/addons/$slug"
dedicated_media=false
if grep -Fxq "version: \"$candidate\"" "$scripts/catalog.yaml" &&
   grep -q '^  recording_storage:' "$scripts/catalog.yaml"; then
  dedicated_media=true
fi

test -c /dev/kvm
cd "$work"
ova=haos_ova-18.4.qcow2.xz
curl -fsSL --retry 3 --max-time 240 -o "$ova" "https://github.com/home-assistant/operating-system/releases/download/18.4/$ova"
echo "756ec485b1b153099ca53e88a5eebd63a801d56b791afe5c6d63ef94a35dc02d  $ova" | sha256sum -c
xz -d "$ova"
ssh-keygen -q -t ed25519 -N '' -f guest.key
truncate -s 8M seed.img
mkfs.vfat -n CONFIG seed.img
mcopy -i seed.img guest.key.pub ::authorized_keys
if $dedicated_media; then
  truncate -s 4G camera.img
  printf 'label: gpt\nstart=2048, type=linux\n' | sfdisk camera.img >/dev/null
  mkfs.ext4 -q -L nvr-test-camera -E offset=1048576 camera.img 4092M
fi
umask 077
openssl rand -hex 24 > admin

boot() {
  local name=$1 ssh_port=$2 web_port=$3
  local forwards="hostfwd=tcp:127.0.0.1:$ssh_port-:22222,hostfwd=tcp:127.0.0.1:$web_port-:8123,hostfwd=tcp:127.0.0.1:$((web_port+100))-:80"
  local extra_nic=()
  if [[ "$name" == source ]]; then
    extra_nic=(-nic "tap,model=virtio-net-pci,ifname=$ice_tap,script=no,downscript=no,mac=$ice_mac")
  fi
  local extra_disk=()
  if [[ "$name" == target ]] && $dedicated_media; then
    extra_disk=(-drive if=virtio,format=raw,file=camera.img)
  fi
  qemu-img create -q -f qcow2 -F qcow2 -b "$work/haos_ova-18.4.qcow2" "$name.qcow2"
  cp /usr/share/OVMF/OVMF_VARS_4M.fd "$name.fd"
  qemu-system-x86_64 -machine q35,accel=kvm -cpu host -smp 2 -m 3072 \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
    -drive "if=pflash,format=raw,file=$name.fd" \
    -drive "if=virtio,format=qcow2,file=$name.qcow2" \
    -device qemu-xhci -drive if=none,id=seed,format=raw,file=seed.img,readonly=on \
    -device usb-storage,drive=seed \
    -nic "user,model=virtio-net-pci,$forwards" "${extra_nic[@]}" "${extra_disk[@]}" \
    -display none -serial "file:$name-serial.log" -daemonize -pidfile "$name.pid"
}
guest() {
  local port=$1
  shift
  ssh -o BatchMode=yes -o ConnectTimeout=5 -o LogLevel=ERROR -o StrictHostKeyChecking=accept-new \
    -o UserKnownHostsFile="$work/known_hosts" -i "$work/guest.key" -p "$port" root@127.0.0.1 "$@"
}
wait_vm() {
  local port=$1 web_port=$2
  for attempt in {1..145}; do
    if guest "$port" 'ha info --raw-json' > "ha-$port.json" 2>/dev/null &&
       jq -e '.data.hassos == "18.4" and .data.state == "running" and (.data.homeassistant | test("^[0-9]"))' "ha-$port.json" >/dev/null &&
       curl -fsS --max-time 3 "http://127.0.0.1:$web_port/" >/dev/null 2>&1; then
      jq -c '.data | {arch,hassos,supervisor,homeassistant,machine}' "ha-$port.json"
      return
    fi
    sleep 3
  done
  return 1
}
start_app() {
  local port=$1 state
  state=$(guest "$port" "ha apps info $slug --raw-json" | jq -r '.data.state')
  if [[ "$state" != started ]]; then
    if ! guest "$port" "ha apps start $slug" > app-start.json; then
      echo "Start API did not return success; checking container state"
    fi
  fi
  for attempt in {1..45}; do
    state=$(guest "$port" "ha apps info $slug --raw-json" 2>/dev/null | jq -r '.data.state' || true)
    if [[ "$state" == started ]]; then
      echo "PASS Supervisor App state started"
      return 0
    fi
    sleep 3
  done
  echo "Supervisor state after start: $state"
  guest "$port" "docker ps -a --format '{{.Names}} {{.Status}}' | grep -F '$slug' || true"
  echo "Inspect private VM logs locally if needed."
  return 1
}
set_manifest() {
  local port=$1 version=$2
  python3 - "$app_name" "$version" "$port" "$source_ssh" "$baseline" "$scripts/catalog.yaml" <<'PY' |
import json, sys
from pathlib import Path
slug,version,port,source,baseline,candidate_manifest=sys.argv[1:]
lines=Path("catalog.yaml" if version==baseline else candidate_manifest).read_text().splitlines()
for line in lines:
    if line.startswith("slug: "): line="slug: "+slug
    if line.startswith("version: "): line="version: "+json.dumps(version)
    if port==source and version==baseline and line=='  admin_password: ""':
        line="  admin_password: "+json.dumps(Path("admin").read_text().strip())
    print(line)
PY
    guest "$port" "umask 077; mkdir -p $app_path; cat > $app_path/config.yaml"
  guest "$port" 'ha store reload >/dev/null'
}
verify_image() {
  local port=$1 expected=$2 expected_digest=$3 app
  guest "$port" "docker image inspect $image:$expected --format '{{json .RepoDigests}}'" |
    jq -e --arg ref "$image@$expected_digest" 'index($ref) != null' >/dev/null
  app=$(find_app "$port")
  [[ "$(guest "$port" "docker exec '$app' cat /opt/mini-nvr/VERSION")" == "$expected" ]]
  echo "PASS running App $image:$expected $expected_digest"
  if [[ "$expected" == "$candidate" ]]; then
    guest "$port" "docker exec '$app' curl -fsS http://127.0.0.1:9997/v3/info" |
      jq -e '.version == "v1.22.1-nvr.1"' >/dev/null
    echo 'PASS HAOS running MediaMTX v1.22.1-nvr.1'
  fi
}
backup() {
  local port=$1 name=$2 backup_slug path
  if ! guest "$port" "ha backups new --name $name --filename $name.tar --app $slug --raw-json" > "$name.json"; then
    jq -r '.message // .error // "Supervisor backup creation failed"' "$name.json" || true
    return 1
  fi
  backup_slug=$(jq -er '.data.slug' "$name.json")
  path=$(guest "$port" "find $backup_path -maxdepth 1 -type f \\( -name '$name.tar' -o -name '$backup_slug.tar' \\)")
  [[ "$path" == "$backup_path/"*.tar ]]
  guest "$port" "cat '$path'" > "$name.tar"
  echo "PASS Supervisor created App-only archive"
  printf '%s' "$backup_slug" > "$name.slug"
}
restore() {
  local port=$1 name=$2 backup_slug
  backup_slug=$(cat "$name.slug")
  guest "$port" "cat > $backup_path/$backup_slug.tar" < "$name.tar"
  guest "$port" "ha backups reload >/dev/null; ha backups restore $backup_slug --app $slug >/dev/null"
  if [[ "$(guest "$port" "ha apps info $slug --raw-json" | jq -r '.data.state')" != started ]]; then
    start_app "$port"
  fi
}

curl -fsSL "https://raw.githubusercontent.com/binhtph/ha-addons/8a0abdde28a2a32e57bb08abb14dca909f7859e5/mini-nvr/config.yaml" > catalog.yaml
ip tuntap add dev "$ice_tap" mode tap
ice_tap_added=true
ip addr add "$ice_host/24" dev "$ice_tap"
ip link set "$ice_tap" up
boot source "$source_ssh" "$source_web"
boot target "$target_ssh" "$target_web"
wait_vm "$source_ssh" "$source_web"
wait_vm "$target_ssh" "$target_web"
echo 'PASS two clean HAOS OVA instances'
ice_interface=$(guest "$source_ssh" "ha network info --raw-json" | jq -er --arg mac "$ice_mac" '.data.interfaces[] | select(((.mac // "") | ascii_downcase) == $mac) | .interface')
[[ "$ice_interface" =~ ^[a-zA-Z0-9_-]+$ ]]
guest "$source_ssh" "ha network update '$ice_interface' --ipv4-method static --ipv4-address '$ice_address/24' --ipv6-method disabled >/dev/null"
timeout 15 ping -c 5 -W 2 "$ice_address" >/dev/null
echo 'PASS isolated HAOS media link without QEMU UDP NAT'

find_app() {
  guest "$1" "docker ps --format '{{.Names}}' | grep -E '^(app|addon)_$slug$'"
}
run_fixture() {
  local app
  app=$(find_app "$1")
  guest "$1" "docker exec -i '$app' sh -c 'umask 077; cat > /tmp/haos-cold-fixture.py'" < "$scripts/haos-cold-fixture.py"
  guest "$1" "docker exec -i '$app' python3 /tmp/haos-cold-fixture.py '$2'" < "$work/admin"
}

set_manifest "$source_ssh" "$baseline"
guest "$source_ssh" "ha store apps install $slug >/dev/null"
start_app "$source_ssh"
verify_image "$source_ssh" "$baseline" "$baseline_digest"
run_fixture "$source_ssh" seed
guest "$source_ssh" 'tar -C /mnt/data/supervisor/media/mini-nvr -cf - cam01' > media-fixture.tar
backup "$source_ssh" before-update
echo 'Waiting for the reviewed candidate digest'
for attempt in {1..1200}; do
  if [[ -s "${NVR_DIGEST_FILE:?}" ]]; then break; fi
  sleep 3
done
digest=$(cat "${NVR_DIGEST_FILE:?}")
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
set_manifest "$source_ssh" "$candidate"
guest "$source_ssh" "ha apps update $slug >/dev/null"
start_app "$source_ssh"
verify_image "$source_ssh" "$candidate" "$digest"
run_fixture "$source_ssh" reattached
echo "PASS Supervisor update from $baseline to $candidate preserves App configuration and media"
if $dedicated_media; then
  printf '%s' '{"ingress_panel":true}' |
    guest "$source_ssh" "curl -fsS --unix-socket '$supervisor_socket' -H 'Content-Type: application/json' -d @- '$app_api/options'" |
    jq -e '.result == "ok"' >/dev/null
  export NVR_TEST_VIEWER=1
fi
active_web=$(/usr/bin/python3 "$scripts/haos-lab-auth.py" "$work" "$slug" "$((source_web+100))" "$source_web")
/usr/bin/python3 "$scripts/haos-lab-client.py" "$work" "$active_web" "$candidate" smoke
backup "$source_ssh" cold-restore

python3 - <<'PY'
import tarfile
from pathlib import Path, PurePosixPath
assert Path("cold-restore.tar").stat().st_size < 2000000
with tarfile.open("cold-restore.tar") as backup:
    outer = backup.getmembers()
    addon = next(m for m in outer if "local_mini_nvr_handoff_lab" in m.name and m.isfile())
    with tarfile.open(fileobj=backup.extractfile(addon), mode="r:*") as data:
        names = {PurePosixPath(m.name).name for m in data.getmembers()}
        assert {"cameras.json", "settings.json"} <= names
        assert not any(n.endswith((".mp4", ".m4s", ".ts", ".mkv")) for n in names)
    assert not any("media" in PurePosixPath(m.name).parts for m in outer)
print("PASS App-only backup holds config; excludes video")
PY

set_manifest "$target_ssh" "$candidate"
guest "$target_ssh" "if docker image inspect '$image:$candidate' >/dev/null 2>&1; then exit 1; fi; test ! -d /mnt/data/supervisor/media/mini-nvr"
echo 'PASS destination has no App image and no old media before restore'
restore_start=$(guest "$target_ssh" 'date +%s')
restore "$target_ssh" cold-restore
verify_image "$target_ssh" "$candidate" "$digest"
run_fixture "$target_ssh" restored
guest "$target_ssh" 'tar -C /mnt/data/supervisor/media/mini-nvr -xf -' < media-fixture.tar
run_fixture "$target_ssh" reattached
restore_end=$(guest "$target_ssh" 'date +%s')
events=$(guest "$target_ssh" "docker events --since $restore_start --until $restore_end --filter type=image --filter event=pull --format '{{.Actor.Attributes.name}}'")
if grep -Fq "$image:$candidate" <<< "$events"; then
  echo 'PASS Docker recorded the image pull during restore'
else
  echo 'Image absent before restore and exact GHCR digest present after restore; backup contains configuration only'
fi
echo "PASS Supervisor cold restore to separate HAOS AMD64 with digest $digest"

docker run -d --name "$camera_name" -p 127.0.0.1:18554:8554 bluenviron/mediamtx:1.21.4 >/dev/null
for attempt in {1..20}; do
  if timeout 3 bash -c ': < /dev/tcp/127.0.0.1/18554' 2>/dev/null; then break; fi
  sleep 1
done
timeout 3 bash -c ': < /dev/tcp/127.0.0.1/18554'
for stream in sd hd; do
  size=160x96
  [[ "$stream" == sd ]] || size=320x192
  ffmpeg -nostdin -loglevel error -re -f lavfi -i "testsrc2=size=$size:rate=10" \
    -c:v libx264 -threads 1 -g 10 -bf 0 -f rtsp -rtsp_transport tcp "rtsp://127.0.0.1:18554/$stream" \
    > "$stream.log" 2>&1 &
  echo "$!" > "$stream.pid"
done
for stream in sd hd; do
  for attempt in {1..10}; do
    if timeout 6 ffprobe -v error -rtsp_transport tcp -analyzeduration 1500000 -probesize 32768 -select_streams v:0 \
         -show_entries stream=codec_name -of csv=p=0 "rtsp://127.0.0.1:18554/$stream" 2>/dev/null |
         grep -qx h264; then break; fi
    if [[ "$attempt" == 10 ]]; then echo "Fixture RTSP $stream did not become ready"; exit 1; fi
    sleep 1
  done
done
echo 'PASS both synthetic H.264 RTSP sources ready'
run_fixture "$target_ssh" record
browser_status=0
if [[ -n "${NVR_BROWSER_PYTHON:-}" ]]; then
  source_app=$(find_app "$source_ssh")
  guest "$source_ssh" "docker port '$source_app' 8189/udp" | grep -Eq ':8189$'
  guest "$source_ssh" "docker exec '$source_app' curl -fsS http://127.0.0.1:9997/v3/config/global/get" |
    jq -e --arg ip "$ice_address" '.webrtc == true and .webrtcIPsFromInterfaces == false and (.webrtcAdditionalHosts | index($ip) != null)' >/dev/null
  "$NVR_BROWSER_PYTHON" "$scripts/test-ingress-live.py" "$work" "$active_web" "$ice_address" || browser_status=$?
fi

guest "$source_ssh" 'ha backups new --name full-media-check --filename full-media-check.tar --homeassistant-exclude-database >/dev/null'
guest "$source_ssh" "cat '$backup_path/full-media-check.tar'" > full-media-check.tar
python3 - <<'PY'
import json
import tarfile
from pathlib import PurePosixPath

with tarfile.open("full-media-check.tar") as backup:
    assert json.load(backup.extractfile("./backup.json"))["type"] == "full"
    media_file = next(item for item in backup if PurePosixPath(item.name).name in {"media.tar", "media.tar.gz"})
    with tarfile.open(fileobj=backup.extractfile(media_file), mode="r:*") as media:
        assert any(PurePosixPath(item.name).parts[-3:] == ("mini-nvr", "cam01", "2026-01-02_00-00-10-000000_+0000.mp4") for item in media)
print("PASS full Supervisor backup includes a local recording in the Media archive")
PY

set_manifest "$source_ssh" "$baseline"
restore "$source_ssh" before-update
verify_image "$source_ssh" "$baseline" "$baseline_digest"
run_fixture "$source_ssh" reattached
echo "PASS Supervisor rollback from $candidate to $baseline via pre-update backup"

media_dir=/mnt/data/supervisor/media/mini-nvr
guest "$target_ssh" "ha apps stop $slug >/dev/null && mount -o bind '$media_dir' '$media_dir' && mount -o remount,bind,ro '$media_dir'"
start_app "$target_ssh"
run_fixture "$target_ssh" readonly
guest "$target_ssh" "ha apps stop $slug >/dev/null && umount '$media_dir'"
start_app "$target_ssh"
run_fixture "$target_ssh" reattached

if $dedicated_media; then
  app_options() {
    guest "$target_ssh" "curl -fsS --unix-socket '$supervisor_socket' '$app_api/info'" |
      jq --arg media "$1" '{options:(.data.options | .recording_storage=$media)}' |
      guest "$target_ssh" "curl -fsS --unix-socket '$supervisor_socket' -H 'Content-Type: application/json' -d @- '$app_api/options'" |
      jq -e '.result == "ok"' >/dev/null
  }
  uuid=$(guest "$target_ssh" 'blkid -s UUID -o value /dev/disk/by-label/nvr-test-camera')
  [[ "$uuid" =~ ^[a-f0-9-]+$ ]]
  guest "$target_ssh" "ha mounts add camera --type disk --usage media --uuid '$uuid' >/dev/null"
  guest "$target_ssh" 'ha mounts info --raw-json' | jq -e '
    any(.data.mounts[]; .name == "camera" and .type == "disk" and .state == "active" and .user_path == "/media/camera")' >/dev/null
  app_options camera
  guest "$target_ssh" "ha apps restart '$slug' >/dev/null"
  run_fixture "$target_ssh" dedicated-record
  boot_id=$(guest "$target_ssh" 'cat /proc/sys/kernel/random/boot_id')
  guest "$target_ssh" 'ha host reboot >/dev/null'
  for attempt in {1..80}; do
    running_id=$(guest "$target_ssh" 'cat /proc/sys/kernel/random/boot_id' 2>/dev/null || true)
    if [[ -n "$running_id" && "$running_id" != "$boot_id" ]]; then break; fi
    sleep 3
  done
  [[ -n "$running_id" && "$running_id" != "$boot_id" ]]
  wait_vm "$target_ssh" "$target_web"
  start_app "$target_ssh"
  run_fixture "$target_ssh" dedicated-play
  echo 'PASS HAOS host reboot: Supervisor remounted the dedicated disk and retained both clips'
  legacy_clip="$media_dir/cam01/2026-01-02_00-00-10-000000_+0000.mp4"
  legacy_sha=$(guest "$target_ssh" "sha256sum '$legacy_clip'")
  run_fixture "$target_ssh" dedicated-delete-plan
  # Supervisor deliberately refuses a normal removal with active recording handles.
  guest "$target_ssh" 'umount -l /mnt/data/supervisor/media/camera'
  target_app=$(find_app "$target_ssh")
  for attempt in {1..30}; do
    if guest "$target_ssh" "docker exec '$target_app' supervisorctl -c /opt/mini-nvr/supervisord.conf status mediamtx || true" |
      grep -Eq '(STOPPED|EXITED)'; then break; fi
    sleep 1
  done
  guest "$target_ssh" 'ha mounts delete camera >/dev/null'
  run_fixture "$target_ssh" dedicated-blocked
  [[ "$(guest "$target_ssh" "sha256sum '$legacy_clip'")" == "$legacy_sha" ]]
  guest "$target_ssh" "ha mounts add camera --type disk --usage media --uuid '$uuid' >/dev/null"
  guest "$target_ssh" "ha apps restart '$slug' >/dev/null"
  run_fixture "$target_ssh" dedicated-play
  app_options ""
  guest "$target_ssh" "ha apps restart '$slug' >/dev/null"
  run_fixture "$target_ssh" reattached
  echo 'PASS selected disk reattached and previous default library still playable'
fi
if grep -Fxq "version: \"$candidate\"" "$scripts/catalog.yaml"; then
  run_fixture "$target_ssh" maintenance
fi
exit "$browser_status"
