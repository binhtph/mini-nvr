#!/usr/bin/env bash
set -euo pipefail
umask 077

# Called under the installer lock after the project has been validated.
base=$1
[[ $EUID == 0 && -d "$base" && "$(realpath -e -- "$base")" == "$base" &&
   "$(stat -c '%u:%a' -- "$base")" == 0:700 ]] || {
  echo 'Archive dependencies require a private root-owned Mini NVR project.' >&2
  exit 1
}
identity=$(sha256sum -- "$0")
target=$base/archive-python-${identity:0:16}
if [[ -e "$target" || -L "$target" ]]; then
  [[ ! -L "$target" && "$(stat -c '%u:%a' -- "$target")" == 0:700 ]]
  "$target/bin/python3" -c 'import boto3, botocore, smbclient; from google_auth_oauthlib.flow import Flow'
  printf '%s/bin/python3\n' "$target"
  exit
fi

packages=()
/usr/bin/python3 -c 'import ensurepip' 2>/dev/null || packages+=(python3-venv)
/usr/bin/python3 -c 'from google_auth_oauthlib.flow import Flow' 2>/dev/null || packages+=(python3-google-auth-oauthlib)
if (( ${#packages[@]} )); then
  apt-get update >&2
  apt-get install -y --no-install-recommends "${packages[@]}" >&2
fi

stage=$(mktemp -d "$base/.archive-python.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
/usr/bin/python3 -m venv --system-site-packages "$stage"
# Match the S3 and SMB pins in the Docker and HA App builds.
"$stage/bin/python3" -m pip --disable-pip-version-check install --only-binary=:all: \
  boto3==1.39.0 botocore==1.39.0 s3transfer==0.13.0 jmespath==1.0.1 \
  smbprotocol==1.17.0 pyspnego==0.12.0 >&2
"$stage/bin/python3" -c 'import boto3, botocore, smbclient; from google_auth_oauthlib.flow import Flow'
mv -T -- "$stage" "$target"
trap - EXIT
printf '%s/bin/python3\n' "$target"
