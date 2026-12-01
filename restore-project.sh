#!/usr/bin/env bash
# Decrypt full age snapshot to a NEW private staging directory; never overwrite runtime.
set -Eeuo pipefail
umask 077
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ $EUID == 0 && $# == 2 ]] || { echo 'Usage: sudo bash restore-project.sh /path/backup.tar.gz.age /new/private/stage'; exit 1; }
command -v age >/dev/null || { echo 'Install age first'; exit 1; }
[[ -f "$1" && "$2" == /* && ! -e "$2" && "$2" == "$(realpath -m "$2")" && -d "$(dirname "$2")" ]] || { echo 'Backup must exist, stage must be a new canonical path'; exit 1; }
STAGE=$2; mkdir -m 700 "$STAGE"; trap 'rm -rf -- "$STAGE"' ERR
age -d "$1" | python3 "$SRC/unpack-project-backup.py" "$STAGE"
trap - ERR
printf 'Staged at %s. No service modified. Review .env, storage mount, credentials and compose; restore ONLY into a dedicated stopped/empty runtime project, then run resume-install.sh from release. Prefer Web encrypted import when migrating to a new host.\n' "$STAGE"
