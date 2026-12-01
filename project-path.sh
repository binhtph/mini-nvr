#!/usr/bin/env bash
# Source from installer; project path must be dedicated and canonical.
select_project() {
  local mode=$1 default=/opt/mini-nvr selected
  shift
  if [[ $mode == upgrade && ! -f "$default/.fresh-nvr" && -f /home/binh/mini-nvr/.fresh-nvr ]]; then
    default=/home/binh/mini-nvr
  elif [[ $mode == upgrade && ! -f "$default/.fresh-nvr" && -f /home/binh/camera-backup/.fresh-nvr ]]; then
    default=/home/binh/camera-backup
  fi
  case $# in
    0) read -rp "Installation directory [$default]: " selected; selected=${selected:-$default} ;;
    2) [[ $1 == --project-dir ]] || { echo 'Usage: script [--project-dir /absolute/path]' >&2; return 1; }; selected=$2 ;;
    *) echo 'Usage: script [--project-dir /absolute/path]' >&2; return 1 ;;
  esac
  [[ $selected =~ ^/[a-zA-Z0-9_./-]+$ && $selected != / && $selected == "$(realpath -m -- "$selected")" ]] || { echo 'Project path must be an absolute, canonical path without spaces or symlinks' >&2; return 1; }
  case "$selected" in /bin|/boot|/dev|/etc|/home|/lib|/lib64|/media|/mnt|/opt|/proc|/root|/run|/sbin|/srv|/sys|/tmp|/usr|/var|/etc/*|/dev/*|/proc/*|/sys/*|/run/*|/usr/*|/boot/*|/bin/*|/sbin/*|/lib/*|/lib64/*|/var/lib/docker|/var/lib/docker/*) echo 'Choose a dedicated project directory' >&2; return 1;; esac
  [[ $selected != "$SRC" && $SRC != "$selected/"* && $selected != "$SRC/"* ]] || { echo 'Keep the installer checkout separate from the installed project directory' >&2; return 1; }
  BASE=$selected
}
tcp_listeners() {
  ss -Hltn "sport = :$1" || { echo "TCP listener check failed for port $1" >&2; return 1; }
}
