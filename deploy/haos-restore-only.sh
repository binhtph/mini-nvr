#!/usr/bin/env bash
set -euo pipefail
work=$(mktemp -d "$RUNNER_TEMP/mini-nvr-haos-XXXXXX")
camera_name="nvr-haos-camera-$GITHUB_RUN_ID"
cleanup() {
  for pidfile in "$work"/*.pid; do
    if [[ -f "$pidfile" ]]; then kill "$(cat "$pidfile")" || true; fi
  done
  docker rm -f "$camera_name" >/dev/null 2>&1 || true
}
trap cleanup EXIT
candidate=2.9.0
digest=sha256:a6ba54f6efa6e9b1b51393ab82ec554f5a3a51416c5190ac6b45d12c173f7a1d
baseline=2.9.0-beta.3
baseline_digest=sha256:872715345edf540de4cece250c76b98a460bea2b6afda5bd9d854d7cec7f191b
image=ghcr.io/binhtph/mini-nvr-ha
source_ssh=22221
target_ssh=22222
source_web=18123
target_web=18124
app_name=mini_nvr_handoff_lab
slug=local_mini_nvr_handoff_lab
app_path=/mnt/data/supervisor/apps/local/$app_name
backup_path=/mnt/data/supervisor/backup

test -c /dev/kvm
sudo chmod a+rw /dev/kvm
sudo apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=20 update -qq
sudo apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=20 install -y --no-install-recommends qemu-system-x86 qemu-utils ovmf dosfstools mtools ffmpeg >/dev/null
cd "$work"
ova=haos_ova-18.4.qcow2.xz
curl -fsSL --retry 3 --max-time 240 -o "$ova" "https://github.com/home-assistant/operating-system/releases/download/18.4/$ova"
echo "756ec485b1b153099ca53e88a5eebd63a801d56b791afe5c6d63ef94a35dc02d  $ova" | sha256sum -c
xz -d "$ova"
ssh-keygen -q -t ed25519 -N '' -f guest.key
truncate -s 8M seed.img
mkfs.vfat -n CONFIG seed.img
mcopy -i seed.img guest.key.pub ::authorized_keys
umask 077
openssl rand -hex 24 > admin

boot() {
  local name=$1 ssh_port=$2 web_port=$3
  qemu-img create -q -f qcow2 -F qcow2 -b "$work/haos_ova-18.4.qcow2" "$name.qcow2"
  cp /usr/share/OVMF/OVMF_VARS_4M.fd "$name.fd"
  qemu-system-x86_64 -machine q35,accel=kvm -cpu host -smp 2 -m 3072 \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
    -drive "if=pflash,format=raw,file=$name.fd" \
    -drive "if=virtio,format=qcow2,file=$name.qcow2" \
    -device qemu-xhci -drive if=none,id=seed,format=raw,file=seed.img,readonly=on \
    -device usb-storage,drive=seed \
    -nic "user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:$ssh_port-:22222,hostfwd=tcp:127.0.0.1:$web_port-:8123" \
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
supervisor_post() {
  local port=$1 endpoint=$2 caller=${3:-hassio_cli}
  guest "$port" "token=\$(docker exec '$caller' printenv SUPERVISOR_TOKEN); test -n \"\$token\"; " \
    "curl -fsS --max-time 180 -H \"Authorization: Bearer \$token\" -H 'Content-Type: application/json' -d @- http://172.30.32.2$endpoint"
}
start_app() {
  local port=$1 state
  state=$(guest "$port" "ha apps info $slug --raw-json" | jq -r '.data.state')
  if [[ "$state" != started ]]; then
    if ! supervisor_post "$port" "/addons/$slug/start" <<< '{}' > app-start.json; then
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
  guest "$port" "docker logs --tail 12 app_$slug 2>&1" | grep -iE 'mount|storage|invalid|fatal|not found|error' || true
  return 1
}
set_manifest() {
  local port=$1 version=$2
  sed -E "s/^slug: .+/slug: $app_name/;s/^version: .+/version: \"$version\"/" catalog.yaml |
    guest "$port" "mkdir -p $app_path; cat > $app_path/config.yaml"
  guest "$port" 'ha store reload >/dev/null'
}
create_lab_user() {
  local port=$1 web_port=$2
  openssl rand -hex 24 > "ha-password-$web_port"
  jq -n --rawfile pass "ha-password-$web_port" --arg client_id "http://127.0.0.1:$web_port/" \
    '{client_id:$client_id,name:"Mini NVR lab owner",username:"nvr_lab_owner",language:"en",password:($pass|gsub("[[:space:]]";""))}' |
    curl -fsS --max-time 20 -H 'Content-Type: application/json' -d @- "http://127.0.0.1:$web_port/api/onboarding/users" > "ha-code-$web_port.json"
  {
    printf 'ONBOARDING = "%s"\n' "$(base64 -w0 "ha-code-$web_port.json")"
    printf 'CLIENT_ID = "http://127.0.0.1:%s/"\n' "$web_port"
    cat "$GITHUB_WORKSPACE/deploy/haos-lab-auth.py"
  } | guest "$port" 'docker exec -i homeassistant python3 -' > "ha-user-$web_port"
  grep -Eq '^[a-f0-9]{32}$' "ha-user-$web_port"
  echo 'PASS HA Core owner sign-in'
}
client() {
  local ssh_port=$1 web_port=$2 version=$3 command=$4
  guest "$ssh_port" "ha apps info $slug --raw-json" |
    jq -er '.data.ingress_url' > "prefix-$web_port"
  jq -n --arg user_id "$(cat "ha-user-$web_port")" '{user_id:$user_id}' |
    supervisor_post "$ssh_port" /ingress/session homeassistant |
    jq -er '.data.session' > "session-$web_port"
  python3 "$GITHUB_WORKSPACE/deploy/haos-lab-client.py" "$work" "$web_port" "$version" "$command"
}
verify_image() {
  local port=$1 expected=$2 expected_digest=$3 app
  guest "$port" "docker image inspect $image:$expected --format '{{json .RepoDigests}}'" |
    jq -e --arg ref "$image@$expected_digest" 'index($ref) != null' >/dev/null
  app=$(find_app "$port")
  [[ "$(guest "$port" "docker exec '$app' cat /opt/mini-nvr/VERSION")" == "$expected" ]]
  echo "PASS running App $image:$expected $expected_digest"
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

curl -fsSL "https://raw.githubusercontent.com/binhtph/ha-addons/1547237c81b04490cf57e9c3dcbdd5a5a08fcf05/mini-nvr/config.yaml" > catalog.yaml
boot source "$source_ssh" "$source_web"
boot target "$target_ssh" "$target_web"
wait_vm "$source_ssh" "$source_web"
wait_vm "$target_ssh" "$target_web"
echo 'PASS two clean HAOS OVA instances'

find_app() {
  guest "$1" "docker ps --format '{{.Names}}' | grep -E '^(app|addon)_$slug$'"
}
run_fixture() {
  local app
  app=$(find_app "$1")
  guest "$1" "docker exec -i '$app' python3 - '$2'" < "$GITHUB_WORKSPACE/deploy/haos-cold-fixture.py"
}

set_manifest "$source_ssh" "$baseline"
guest "$source_ssh" "ha store apps install $slug >/dev/null"
jq -n --rawfile secret admin '{options:{admin_password:($secret|gsub("[[:space:]]";"")),quota_gib:2,direct_web:false,timezone:"Etc/UTC",log_level:"info"}}' |
  supervisor_post "$source_ssh" "/addons/$slug/options" | jq -e '.result == "ok"' >/dev/null
start_app "$source_ssh"
verify_image "$source_ssh" "$baseline" "$baseline_digest"
run_fixture "$source_ssh" seed
guest "$source_ssh" 'tar -C /mnt/data/supervisor/media/mini-nvr -cf - cam01' > media-fixture.tar
backup "$source_ssh" before-update
set_manifest "$source_ssh" "$candidate"
guest "$source_ssh" "ha apps update $slug >/dev/null"
start_app "$source_ssh"
verify_image "$source_ssh" "$candidate" "$digest"
run_fixture "$source_ssh" reattached
echo "PASS Supervisor update from $baseline to $candidate preserves App configuration and media"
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
