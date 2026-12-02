#!/usr/bin/env bash
# 2.8.2 adds server-side maintenance; cannot deploy frontend alone.
echo 'Mini NVR 2.8.2 requires full upgrade: bash install.sh --project-dir /home/binh/mini-nvr' >&2
echo 'For rollback use installed backend/rollback.sh with the exact full-upgrade backup path.' >&2
exit 1
