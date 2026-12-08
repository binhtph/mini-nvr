#!/usr/bin/env bash
# Run the Standalone installer from a release tag without switching the source checkout.
set -euo pipefail
umask 077

usage() {
  printf 'Cách dùng: sudo bash %s [--project-dir /duong/dan/runtime]\n' "${0##*/}"
  echo 'Có thể chạy script từ thư mục source đã clone nếu lưu script ở nơi khác.'
}

if [[ ${1-} == --help || ${1-} == -h ]]; then
  usage
  exit 0
fi
[[ $EUID == 0 ]] || { usage >&2; exit 1; }

SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
if [[ ! -f "$SRC/project-path.sh" ]]; then
  SRC=$(git rev-parse --show-toplevel 2>/dev/null) || {
    echo 'Hãy cd vào checkout Mini NVR đã clone trước khi chạy script.' >&2
    exit 1
  }
fi
repo=$(git -C "$SRC" rev-parse --show-toplevel)
# Use the same path selection and validation as the Standalone installer.
source "$SRC/project-path.sh"
select_project upgrade "$@"
[[ -f "$BASE/.fresh-nvr" && -r "$BASE/VERSION" ]] || {
  echo 'Không tìm thấy runtime Standalone hiện có tại đường dẫn đã chọn.' >&2
  exit 1
}
previous=$(cat -- "$BASE/VERSION")
printf 'Runtime: %s\nPhiên bản hiện tại: %s\n' "$BASE" "$previous"
IFS= read -r -p 'Nhập phiên bản cần cài (ví dụ 2.9.10.2): ' entered || exit 1
version=${entered#v}
if [[ ! $version =~ ^[0-9]+(\.[0-9]+){1,3}(-(beta|rc)\.[0-9]+)?$ ]]; then
  echo 'Số phiên bản không hợp lệ.' >&2
  exit 1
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
    return parts + (0,) * (4-len(parts)), {"beta": 0, "rc": 1, None: 2}[phase], int(index or 0)

print("downgrade" if order(sys.argv[2]) < order(sys.argv[1]) else "install")
PYVER
)
if [[ "$direction" == downgrade ]]; then
  exec python3 "$BASE/nvr-backup.py" --project-dir "$BASE" rollback "$version"
fi

tag=v$version
stage=$(mktemp -d -t mini-nvr-upgrade.XXXXXXXX)
ref="refs/mini-nvr-upgrade/${stage##*/}"
cleanup() {
  git -C "$repo" update-ref -d "$ref" >/dev/null 2>&1 || true
  rm -rf -- "$stage"
}
trap cleanup EXIT

if ! git -C "$repo" fetch --quiet --no-tags --no-write-fetch-head --refmap= \
    origin "refs/tags/$tag:$ref"; then
  printf 'Không lấy được tag %s từ origin. Kiểm tra phiên bản hoặc kết nối Git.\n' "$tag" >&2
  exit 1
fi
commit=$(git -C "$repo" rev-parse --verify "$ref^{commit}")
git -C "$repo" archive "$commit" | tar -xf - -C "$stage"
[[ -f "$stage/install.sh" && -f "$stage/VERSION" && "$(cat -- "$stage/VERSION")" == "$version" ]] || {
  echo 'Tag thiếu installer Standalone hoặc VERSION không khớp.' >&2
  exit 1
}

printf 'Cài %s từ commit %s vào %s\n' "$tag" "$commit" "$BASE"
bash "$stage/install.sh" --project-dir "$BASE"
[[ "$(cat -- "$BASE/VERSION")" == "$version" ]] || {
  echo 'VERSION sau cài không khớp. Kiểm tra kết quả installer và snapshot.' >&2
  exit 1
}
printf 'Phiên bản sau cài: %s\n' "$version"
