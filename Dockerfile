ARG BUILDPLATFORM
FROM --platform=$BUILDPLATFORM golang:1.27-alpine3.24@sha256:73ccbb50bd7aee45389a12248d61e76f144a841429551fd6208201b535b09868 AS stream-build
ENV CGO_ENABLED=0
RUN apk add --no-cache git
WORKDIR /src
RUN git clone --depth 1 --branch v1.22.1 --single-branch https://github.com/bluenviron/mediamtx.git . && \
    test "$(git rev-parse HEAD)" = 1ac538a05a29c3050c46f159c56f1dbf57bfbb25 && \
    go generate ./... && go mod verify
COPY deploy/mediamtx/recorder.patch /tmp/recorder.patch
COPY deploy/mediamtx/camera_clock*.go internal/recorder/
RUN git apply --check /tmp/recorder.patch && git apply /tmp/recorder.patch && git diff --check && \
    printf %s v1.22.1-nvr.1 > internal/core/VERSION && \
    go test -count=1 ./internal/recorder ./internal/protocols/rtsp ./internal/stream
ARG TARGETARCH
RUN GOOS=linux GOARCH="$TARGETARCH" go build -trimpath -buildvcs=false -o /mediamtx .

FROM bluenviron/mediamtx:1.22.1@sha256:6f34ff2cb70de9822abf090b51e9a99cebf90f763b764e2364931df9cc27219a AS stream
COPY --from=stream-build /mediamtx /mediamtx

FROM debian:bookworm-slim AS archive-deps
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv ca-certificates && \
    python3 -m venv /tmp/nvr-archive && /tmp/nvr-archive/bin/pip install --no-deps --only-binary=:all: \
    --target /opt/nvr-archive-deps smbprotocol==1.17.0 pyspnego==0.12.0 \
    boto3==1.39.0 botocore==1.39.0 s3transfer==0.13.0 jmespath==1.0.1
FROM debian:bookworm-slim AS common
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-cryptography python3-paho-mqtt python3-dateutil python3-urllib3 python3-websocket python3-google-auth-oauthlib ffmpeg nginx-light supervisor tini curl tzdata apache2-utils ca-certificates util-linux && rm -rf /var/lib/apt/lists/* /etc/nginx/sites-enabled/default
COPY --from=archive-deps /opt/nvr-archive-deps /opt/nvr-archive-deps
ENV PYTHONPATH=/opt/nvr-archive-deps
COPY --from=stream /mediamtx /usr/local/bin/mediamtx
WORKDIR /opt/mini-nvr
COPY server.py cleanup.py status.sh VERSION nginx.conf ./
COPY nvr_features ./nvr_features
COPY web /usr/share/nginx/html
COPY web/index.html /opt/mini-nvr/index.template.html
RUN sed -i -E 's@error_log /var/log/nginx/error.log[^;]*;@error_log stderr warn;@' /etc/nginx/nginx.conf
COPY deploy/docker/platform_runtime.py deploy/docker/bootstrap.py deploy/docker/scheduler.py deploy/docker/supervisord.conf deploy/docker/mediamtx.yml ./
COPY deploy/docker/maintenance.py deploy/docker/service.py deploy/docker/diagnostics.py ./
ENV MINI_NVR_RUNTIME=docker
HEALTHCHECK --interval=30s --timeout=4s CMD curl -fsS http://127.0.0.1:8091/nvr/live-health || exit 1
ENTRYPOINT ["/usr/bin/tini","-g","--","python3","/opt/mini-nvr/bootstrap.py"]
FROM common AS homeassistant
ENV MINI_NVR_RUNTIME=homeassistant
COPY deploy/haos/mini-nvr-drive-oauth.html /opt/mini-nvr/mini-nvr-drive-oauth.html
ARG VERSION
LABEL io.hass.type="addon" io.hass.name="Mini NVR" io.hass.version=$VERSION org.opencontainers.image.version=$VERSION org.opencontainers.image.source="https://github.com/binhtph/mini-nvr"
FROM common AS docker
ARG VERSION
LABEL org.opencontainers.image.version=$VERSION org.opencontainers.image.source="https://github.com/binhtph/mini-nvr"
