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
candidate=2.9.0-rc.1
digest=sha256:bbf2787da0dc6159160be3c91ae872ed910e5cf94b283faba67d984904c78cd3
image=ghcr.io/binhtph/mini-nvr-ha
source_ssh=22221
source_web=18080
source_legacy_web=18123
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
  local name=$1 ssh_port=$2 web_port=$3 legacy_web_port=$4
  qemu-img create -q -f qcow2 -F qcow2 -b "$work/haos_ova-18.4.qcow2" "$name.qcow2"
  cp /usr/share/OVMF/OVMF_VARS_4M.fd "$name.fd"
  qemu-system-x86_64 -machine q35,accel=kvm -cpu host -smp 2 -m 3072 \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
    -drive "if=pflash,format=raw,file=$name.fd" \
    -drive "if=virtio,format=qcow2,file=$name.qcow2" \
    -device qemu-xhci -drive if=none,id=seed,format=raw,file=seed.img,readonly=on \
    -device usb-storage,drive=seed \
    -nic "user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:$ssh_port-:22222,hostfwd=tcp:127.0.0.1:$web_port-:80,hostfwd=tcp:127.0.0.1:$legacy_web_port-:8123" \
    -display none -serial "file:$name-serial.log" -daemonize -pidfile "$name.pid"
}
guest() {
  local port=$1
  shift
  ssh -o BatchMode=yes -o ConnectTimeout=5 -o LogLevel=ERROR -o StrictHostKeyChecking=accept-new \
    -o UserKnownHostsFile="$work/known_hosts" -i "$work/guest.key" -p "$port" root@127.0.0.1 "$@"
}
wait_vm() {
  local port=$1 web_port=$2 legacy_web_port=$3
  for attempt in {1..145}; do
    if guest "$port" 'ha info --raw-json' > "ha-$port.json" 2>/dev/null &&
       jq -e '.data.hassos == "18.4" and .data.state == "running" and (.data.homeassistant | test("^[0-9]"))' "ha-$port.json" >/dev/null &&
       { curl -fsS --max-time 3 "http://127.0.0.1:$web_port/" >/dev/null 2>&1 ||
         curl -fsS --max-time 3 "http://127.0.0.1:$legacy_web_port/" >/dev/null 2>&1; }; then
      jq -c '.data | {arch,hassos,supervisor,homeassistant,machine}' "ha-$port.json"
      return
    fi
    sleep 3
  done
  echo 'HAOS Supervisor or initial web listener did not become ready'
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
set_core_power() {
  local port=$1 action=$2 expected=$3 running
  for attempt in {1..45}; do
    running=$(guest "$port" "docker inspect homeassistant --format '{{.State.Running}}'" 2>/dev/null || true)
    if [[ "$running" == "$expected" ]]; then
      echo "PASS Core power state after $action"
      return
    fi
    if [[ "$action" == stop && "$running" != true ]]; then
      sleep 3
      continue
    fi
    guest "$port" "ha core $action" > "core-$action.log" 2>&1 || true
    sleep 3
  done
  grep -Ei 'job group|Error:|context deadline' "core-$action.log" 2>/dev/null | tail -4 || true
  echo "Core did not settle after $action"
  return 1
}

wait_core_auth() {
  local web_port code
  for attempt in {1..60}; do
    for web_port in "$@"; do
      code=$(curl -sS --max-time 4 -o auth-response.json -w '%{http_code}' \
        "http://127.0.0.1:$web_port/auth/providers" 2>/dev/null || true)
      if [[ "$code" == 200 ]] &&
         jq -e '(if type == "object" then .providers else . end) | any(.[]; .type == "homeassistant")' auth-response.json >/dev/null 2>&1; then
        echo "PASS HA Core authentication endpoint ready through forwarded port $web_port" >&2
        printf '%s\n' "$web_port"
        return
      fi
      if (( attempt % 15 == 0 )); then
        echo "Waiting for Core auth on forwarded port $web_port (HTTP $code)" >&2
      fi
    done
    sleep 3
  done
  echo 'HA Core authentication endpoint did not become ready on either forwarded port' >&2
  return 1
}

create_lab_user() {
  local port=$1 core_image
  core_image=$(guest "$port" "docker inspect homeassistant --format '{{.Config.Image}}'")
  set_core_power "$port" stop false
  if [[ "$(guest "$port" "docker inspect homeassistant --format '{{.State.Running}}'")" != false ]]; then
    echo 'Core is still running'
    return 1
  fi
  {
    printf 'LAB_PASSWORD = "%s"\n' "$(openssl rand -hex 24)"
    cat "$GITHUB_WORKSPACE/deploy/haos-lab-auth.py"
  } | guest "$port" "docker run --rm -i --network none --volumes-from homeassistant --entrypoint python3 '$core_image' -" > ha-user
  grep -Eq '^[a-f0-9]{32}$' ha-user
  echo 'PASS isolated HA Core owner state prepared through the HA auth manager'
  set_core_power "$port" start true
}
client() {
  local ssh_port=$1 web_port=$2 version=$3 command=$4
  guest "$ssh_port" "ha apps info $slug --raw-json" |
    jq -er '.data.ingress_url' > "prefix-$web_port"
  jq -n --arg user_id "$(cat ha-user)" '{user_id:$user_id}' |
    supervisor_post "$ssh_port" /ingress/session homeassistant |
    jq -er '.data.session' > "session-$web_port"
  python3 "$GITHUB_WORKSPACE/deploy/haos-lab-client.py" "$work" "$web_port" "$version" "$command"
}
verify_image() {
  local port=$1 expected=$2 expected_digest=$3
  guest "$port" "docker image inspect $image:$expected --format '{{json .RepoDigests}}'" |
    jq -e --arg ref "$image@$expected_digest" 'index($ref) != null' >/dev/null
  echo "PASS image $image:$expected $expected_digest"
}
backup() {
  local port=$1 name=$2 backup_slug path
  guest "$port" "ha backups new --name $name --filename $name --app $slug --raw-json" > "$name.json"
  backup_slug=$(jq -er '.data.slug' "$name.json")
  path=$(guest "$port" "find $backup_path -maxdepth 1 -type f \\( -name '$name.tar' -o -name '$backup_slug.tar' \\)")
  [[ "$path" == "$backup_path/"*.tar ]]
  guest "$port" "cat '$path'" > "$name.tar"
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
boot source "$source_ssh" "$source_web" "$source_legacy_web"
wait_vm "$source_ssh" "$source_web" "$source_legacy_web"
create_lab_user "$source_ssh"
active_web=$(wait_core_auth "$source_web" "$source_legacy_web")
set_manifest "$source_ssh" "$candidate"
guest "$source_ssh" "ha store apps install $slug >/dev/null"
jq -n --rawfile secret admin '{options:{admin_password:($secret|gsub("[[:space:]]";"")),quota_gib:2,direct_web:false,timezone:"Etc/UTC",log_level:"info"}}' |
  supervisor_post "$source_ssh" "/addons/$slug/options" | jq -e '.result == "ok"' >/dev/null
start_app "$source_ssh"
verify_image "$source_ssh" "$candidate" "$digest"
client "$source_ssh" "$active_web" "$candidate" smoke
echo "PASS HAOS Supervisor Ingress with a configured lab owner for $candidate"
