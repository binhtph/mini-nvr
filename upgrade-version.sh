#!/usr/bin/env bash
# Pull a requested release tag from origin, sync clean repo checkout, and install into Standalone runtime.
set -euo pipefail
umask 077

usage() {
  printf 'Cách dùng: sudo bash %s [--project-dir /duong/dan/runtime] [--version <phien-ban|latest>]\n' "${0##*/}"
  echo 'Chạy từ thư mục repo đã clone để tự pull đúng tag từ origin và cài đặt vào runtime Standalone.'
}

STAGE_DIR=""
cleanup() {
  if [[ -n ${STAGE_DIR:-} && -d $STAGE_DIR ]]; then
    rm -rf -- "$STAGE_DIR"
  fi
}

main() {
  local project_args=() requested="" repo="" SRC="" repo_uid="" repo_owner=""
  local entered="" version="" latest_stable="" recent_versions="" branch="" head_short=""
  local direction="" tag="" commit="" short_commit="" origin_main=""

  while [[ $# -gt 0 ]]; do
    case "$1" in
      -h|--help)
        usage
        return 0
        ;;
      --project-dir)
        [[ $# -ge 2 ]] || { usage >&2; return 1; }
        project_args=(--project-dir "$2")
        shift 2
        ;;
      --project-dir=*)
        project_args=(--project-dir "${1#--project-dir=}")
        shift
        ;;
      -v|--version)
        [[ $# -ge 2 ]] || { usage >&2; return 1; }
        requested=$2
        shift 2
        ;;
      --version=*)
        requested=${1#--version=}
        shift
        ;;
      -*)
        printf 'Tùy chọn không hợp lệ: %s\n' "$1" >&2
        usage >&2
        return 1
        ;;
      *)
        if [[ -n $requested ]]; then
          usage >&2
          return 1
        fi
        requested=$1
        shift
        ;;
    esac
  done

  if [[ $EUID != 0 ]]; then
    printf 'Hãy chạy với quyền root: sudo bash %s\n' "${0##*/}" >&2
    return 1
  fi

  SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
  if [[ ! -f "$SRC/project-path.sh" ]]; then
    SRC=$(git -c safe.directory='*' rev-parse --show-toplevel 2>/dev/null) || {
      echo 'Hãy cd vào checkout Mini NVR đã clone trước khi chạy script.' >&2
      return 1
    }
  fi
  repo=$(git -c safe.directory='*' -C "$SRC" rev-parse --show-toplevel 2>/dev/null) || {
    echo 'Không xác định được thư mục Git repository Mini NVR.' >&2
    return 1
  }

  repo_uid=$(stat -c '%u' "$repo" 2>/dev/null || echo 0)
  repo_owner=$(stat -c '%U' "$repo" 2>/dev/null || echo root)

  run_git() {
    if [[ $EUID == 0 && $repo_uid != 0 && -n $repo_owner && $repo_owner != UNKNOWN ]] && command -v sudo >/dev/null 2>&1 && id -u "$repo_owner" >/dev/null 2>&1; then
      sudo -u "$repo_owner" -H git -c "safe.directory=$repo" -C "$repo" "$@"
    else
      git -c "safe.directory=$repo" -C "$repo" "$@"
    fi
  }

  # Use the same path selection and validation as the Standalone installer.
  source "$SRC/project-path.sh"
  if [[ ${#project_args[@]} -gt 0 ]]; then
    select_project upgrade "${project_args[@]}"
  else
    select_project upgrade
  fi
  [[ -f "$BASE/.fresh-nvr" && -r "$BASE/VERSION" ]] || {
    echo 'Không tìm thấy runtime Standalone hiện có tại đường dẫn đã chọn.' >&2
    return 1
  }

  local previous
  previous=$(cat -- "$BASE/VERSION")

  if ! run_git fetch --quiet origin --tags >/dev/null 2>&1; then
    echo 'Cảnh báo: không kết nối được origin để cập nhật tag mới; dùng dữ liệu Git hiện có.' >&2
  fi
  run_git fetch --quiet origin +refs/heads/main:refs/remotes/origin/main >/dev/null 2>&1 || true

  local tag_summary tags_list
  tags_list=$(run_git for-each-ref --format='%(refname:strip=2)' 'refs/tags/v*' 2>/dev/null || true)
  tag_summary=$(python3 - "$tags_list" <<'PYTAGS'
import re
import sys

def parse_ver(tag):
    raw = tag[1:] if tag.startswith("v") else tag
    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+){1,3})(?:-(beta|rc)\.([0-9]+))?", raw)
    if not m:
        return None
    nums, phase, idx = m.groups()
    parts = tuple(map(int, nums.split(".")))
    rank = (parts + (0,) * (4 - len(parts)), {"beta": 0, "rc": 1, None: 2}[phase], int(idx or 0))
    return rank, raw, phase is None

items = []
for line in sys.argv[1].splitlines():
    parsed = parse_ver(line.strip())
    if parsed:
        items.append(parsed)
items.sort(key=lambda x: x[0], reverse=True)
stable = next((ver for _, ver, is_stable in items if is_stable), "")
latest = stable or (items[0][1] if items else "")
recent = ", ".join(ver for _, ver, _ in items[:5])
print(latest)
print(recent)
PYTAGS
  )
  latest_stable=$(printf '%s\n' "$tag_summary" | sed -n '1p')
  recent_versions=$(printf '%s\n' "$tag_summary" | sed -n '2p')

  branch=$(run_git symbolic-ref --quiet --short HEAD 2>/dev/null || echo 'detached')
  head_short=$(run_git rev-parse --short HEAD 2>/dev/null || echo '?')
  printf 'Repo: %s (%s @ %s)\n' "$repo" "$branch" "$head_short"
  printf 'Runtime: %s\nPhiên bản hiện tại: %s\n' "$BASE" "$previous"
  if [[ -n $recent_versions ]]; then
    printf 'Các phiên bản trên origin: %s\n' "$recent_versions"
  fi

  if [[ -n $requested ]]; then
    entered=$requested
  elif [[ -n $latest_stable ]]; then
    IFS= read -r -p "Nhập phiên bản cần cài (ví dụ 3.0.2, hoặc 'latest' / Enter = $latest_stable): " entered || return 1
  else
    IFS= read -r -p 'Nhập phiên bản cần cài (ví dụ 3.0.2): ' entered || return 1
  fi

  entered=${entered//[[:space:]]/}
  if [[ -z $entered || ${entered,,} == latest ]]; then
    [[ -n $latest_stable ]] || {
      echo 'Không xác định được phiên bản mới nhất trên origin. Hãy nhập số phiên bản cụ thể.' >&2
      return 1
    }
    version=$latest_stable
  else
    version=${entered#v}
  fi

  if [[ ! $version =~ ^[0-9]+(\.[0-9]+){1,3}(-(beta|rc)\.[0-9]+)?$ ]]; then
    echo 'Số phiên bản không hợp lệ.' >&2
    return 1
  fi

  # Only a snapshot carries the matching state needed for a supported downgrade.
  direction=$(python3 - "$previous" "$version" <<'PYVER'
import re
import sys

def order(value):
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+){1,3})(?:-(beta|rc)\.([0-9]+))?", value)
    if not match:
        raise SystemExit("Invalid runtime version")
    numbers, phase, index = match.groups()
    parts = tuple(map(int, numbers.split(".")))
    return parts + (0,) * (4 - len(parts)), {"beta": 0, "rc": 1, None: 2}[phase], int(index or 0)

print("downgrade" if order(sys.argv[2]) < order(sys.argv[1]) else "install")
PYVER
  )
  if [[ $direction == downgrade ]]; then
    printf 'Phiên bản đích %s thấp hơn bản đang chạy %s -> hạ phiên bản từ snapshot runtime (giữ nguyên repo).\n' "$version" "$previous"
    exec python3 "$BASE/nvr-backup.py" --project-dir "$BASE" rollback "$version"
  fi

  tag=v$version
  STAGE_DIR=$(mktemp -d -t mini-nvr-upgrade.XXXXXXXX)
  trap cleanup EXIT

  if ! run_git fetch --quiet origin "refs/tags/$tag:refs/tags/$tag" 2>/dev/null; then
    printf 'Không lấy được tag %s từ origin. Kiểm tra phiên bản hoặc kết nối Git.\n' "$tag" >&2
    return 1
  fi
  commit=$(run_git rev-parse --verify "refs/tags/$tag^{commit}")
  short_commit=${commit:0:7}

  run_git archive "$commit" | tar -xf - -C "$STAGE_DIR"
  [[ -f "$STAGE_DIR/install.sh" && -f "$STAGE_DIR/VERSION" && "$(cat -- "$STAGE_DIR/VERSION")" == "$version" ]] || {
    echo 'Tag thiếu installer Standalone hoặc VERSION không khớp.' >&2
    return 1
  }
  if [[ -f "$STAGE_DIR/UI-SHA256SUMS" ]]; then
    (cd "$STAGE_DIR" && sha256sum -c UI-SHA256SUMS >/dev/null) || {
      echo 'Kiểm tra UI-SHA256SUMS của bản tải về thất bại.' >&2
      return 1
    }
  fi

  if [[ -z $(run_git status --porcelain 2>/dev/null) ]]; then
    origin_main=$(run_git rev-parse --verify --quiet refs/remotes/origin/main 2>/dev/null || true)
    if [[ $branch == main && -n $origin_main && $commit == "$origin_main" ]] && run_git merge-base --is-ancestor HEAD "$commit" 2>/dev/null; then
      run_git merge --ff-only --quiet "$commit"
      printf 'Đã pull nhánh main về %s (%s).\n' "$tag" "$short_commit"
    else
      run_git checkout --quiet --detach "refs/tags/$tag"
      printf 'Đã pull và chuyển repo về %s (%s).\n' "$tag" "$short_commit"
    fi
  else
    printf 'Cảnh báo: repo đang có thay đổi cục bộ chưa commit — giữ nguyên checkout và vẫn cài bản sạch từ tag %s.\n' "$tag" >&2
  fi

  local old_snap mtx_before mtx_after snap health_ok=0 health_out="" storage_msg="" attempt retries=${NVR_HEALTH_RETRIES:-15}
  old_snap=$(readlink -e "$BASE/backups/latest" 2>/dev/null || true)
  mtx_before=$(docker inspect -f '{{.State.StartedAt}}' mediamtx 2>/dev/null || true)

  printf 'Cài %s từ commit %s vào %s\n' "$tag" "$commit" "$BASE"
  bash "$STAGE_DIR/install.sh" --project-dir "$BASE"
  [[ "$(cat -- "$BASE/VERSION")" == "$version" ]] || {
    echo 'VERSION sau cài không khớp. Kiểm tra kết quả installer và snapshot.' >&2
    return 1
  }
  printf 'VERSION=%s\n' "$(cat -- "$BASE/VERSION")"

  systemctl is-active mini-nvr.service || {
    echo 'Dịch vụ mini-nvr.service không ở trạng thái active sau khi cài.' >&2
    return 1
  }

  for ((attempt = 1; attempt <= retries; attempt++)); do
    if health_out=$(curl -fsS --max-time 5 http://127.0.0.1:8091/nvr/health 2>/dev/null); then
      if storage_msg=$(python3 -c 'import json,sys; ok=json.load(sys.stdin).get("storageOK"); print("Storage Guard:", ok); sys.exit(ok is not True)' <<<"$health_out" 2>/dev/null); then
        printf '%s\n' "$storage_msg"
        health_ok=1
        break
      fi
    fi
    if (( attempt < retries )); then
      sleep 1
    fi
  done
  if [[ $health_ok != 1 ]]; then
    [[ -n $storage_msg ]] && printf '%s\n' "$storage_msg" >&2
    echo 'Kiểm tra /nvr/health hoặc Storage Guard thất bại sau khi cài.' >&2
    return 1
  fi

  mtx_after=$(docker inspect -f '{{.State.StartedAt}}' mediamtx 2>/dev/null || true)
  snap=$(readlink -e "$BASE/backups/latest" 2>/dev/null || true)
  if [[ -n $mtx_before && -n $mtx_after && -n $snap && $snap != "$old_snap" &&
        -f "$snap/mediamtx.after" && -f "$snap/mediamtx.before" ]]; then
    cmp "$snap/mediamtx.after" "$BASE/docker-compose.yml" || return 1
    curl -fsS --max-time 5 http://127.0.0.1:8091/nvr/ready >/dev/null || return 1
    echo 'MediaMTX đã nâng cấp và API đã phục hồi.'
  elif [[ -z $mtx_before || "$mtx_after" != "$mtx_before" ]]; then
    echo 'MediaMTX StartedAt thay đổi ngoài dự kiến hoặc không đọc được.' >&2
    return 1
  else
    echo 'MediaMTX giữ nguyên phiên chạy.'
  fi
  if [[ -z $snap || "$(dirname -- "$snap")" != "$BASE/backups" || "$snap" == "$old_snap" ]]; then
    printf 'Snapshot mới sau cài không hợp lệ (latest=%s, trước=%s).\n' "${snap:-<rỗng>}" "${old_snap:-<rỗng>}" >&2
    return 1
  fi
  python3 "$BASE/nvr-backup.py" --project-dir "$BASE" list |
    awk -F '\t' -v id="${snap##*/}" -v version="$previous" '
      NR == 1 || $1 == id { print }
      $1 == id && $2 == version && $3 == "installer" { ok=1 }
      END { if (!ok) exit 1 }' || {
    printf 'Không xác minh được snapshot %s (phiên bản %s, loại installer).\n' "${snap##*/}" "$previous" >&2
    return 1
  }

  printf 'Phiên bản sau cài: %s\n' "$version"
}

main "$@"
