#!/usr/bin/env bash
# Build the recorder candidate in a NEW directory. Does not install or start services.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
out=${1:?Usage: build.sh NEW_OUTPUT_DIR [amd64|arm64]}
arch=${2:-$(docker info --format '{{.Architecture}}')}
case "$arch" in
    amd64|x86_64) arch=amd64 ;;
    arm64|aarch64) arch=arm64 ;;
    *) echo 'Use amd64 or arm64' >&2; exit 2 ;;
esac
mkdir -- "$out"
out=$(cd -- "$out" && pwd)
src="$out/source"
git clone --depth 1 --branch v1.22.1 --single-branch \
    "${MTX_REPOSITORY:-https://github.com/bluenviron/mediamtx.git}" "$src"
test "$(git -C "$src" rev-parse HEAD)" = 1ac538a05a29c3050c46f159c56f1dbf57bfbb25
git -C "$src" apply --check "$here/recorder.patch"
git -C "$src" apply "$here/recorder.patch"
cp "$here/camera_clock.go" "$here/camera_clock_test.go" "$src/internal/recorder/"
git -C "$src" diff --check

docker run --rm -e CGO_ENABLED=0 -e TARGETARCH="$arch" \
    -v "$out:/lab" -w /lab/source \
    -v nvr-timestamp-go-mod:/go/pkg/mod \
    -v nvr-timestamp-go-cache:/root/.cache/go-build \
    golang:1.27-alpine3.24@sha256:73ccbb50bd7aee45389a12248d61e76f144a841429551fd6208201b535b09868 \
    sh -ec '
        go generate ./...
        printf %s v1.22.1-nvr.1 > internal/core/VERSION
        go mod verify
        go test -count=1 ./internal/recorder ./internal/protocols/rtsp ./internal/stream
        GOOS=linux GOARCH="$TARGETARCH" go build -trimpath -buildvcs=false -o /lab/mediamtx .
    '
(cd "$out" && sha256sum mediamtx)
