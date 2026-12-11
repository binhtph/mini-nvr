# Security boundaries

The public listener is Nginx. Docker direct access requires Basic Auth for the viewer. Ingress accepts connections from the Supervisor address and delegates viewer authentication to Home Assistant. Direct and Ingress listeners are independent. Mini NVR Admin cookie, Origin and CSRF checks still apply to privileged actions. On Standalone, deliberately leaving both Viewer prompts blank grants viewing access to clients that can reach the Web UI. Admin still requires a nonempty password. The webhook retains its per-source token.

MediaMTX control, RTSP, HLS upstream and the Python backend listen on loopback. The image needs no Docker socket, host network, privileged mode or Supervisor token. Supervisor's Unix socket is mode 0600. Administrative service operations have an allowlist and maintenance lock.

Protect /data and backups as secrets. Use mounted secret files for Docker first run. HA password options are sensitive. Do not put real passwords in compose, issues, screenshots or test output. Store encrypted backups outside the recording volume. Restrict access to container logs. The runtime and child processes currently share a container trust boundary. Acceptance requires checking redaction with synthetic credential markers, Ingress access denial outside Supervisor and preservation of CSRF for both listeners.
