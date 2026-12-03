FROM bluenviron/mediamtx:1.21.4 AS stream
FROM debian:bookworm-slim AS common
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-cryptography python3-paho-mqtt python3-boto3 python3-websocket ffmpeg nginx-light supervisor tini curl tzdata apache2-utils ca-certificates util-linux && rm -rf /var/lib/apt/lists/* /etc/nginx/sites-enabled/default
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
ARG VERSION
LABEL io.hass.type="addon" io.hass.name="Mini NVR" io.hass.version=$VERSION org.opencontainers.image.version=$VERSION org.opencontainers.image.source="https://github.com/binhtph/mini-nvr"
FROM common AS docker
ARG VERSION
LABEL org.opencontainers.image.version=$VERSION org.opencontainers.image.source="https://github.com/binhtph/mini-nvr"
