# LiteNVR public documentation review

Reviewed the public config.yaml, README.md, DOCS.md and CHANGELOG.md in [litenvr_addon](https://github.com/binhtph/my_hass_addon_public_1/tree/main/litenvr_addon). The manifest describes Ingress, a watchdog, volume mappings and a timezone option. Its user documentation describes MQTT Discovery snapshots, Generic Camera, SMB and Google Drive backup. The review covers public descriptions only.

Mini NVR already provides multi-camera live, motion providers, quota, cleanup, playback and audio relay. For deployment, reuse its MediaMTX recording engine and existing Admin authorization. An HTTP watchdog checks backend liveness independently of camera readiness. Named mounts and fail-closed storage checks are particularly important on embedded hosts. An always-running snapshot transcoder would compete with Software Motion on HA1. Future snapshots should reuse decoded frames or use bounded on-demand work.

MQTT Discovery and remote storage introduce retained credentials/state, bandwidth, queue limits and deletion risks. Validate LWT, cleanup, TLS and restore separately. Preserve original recordings and Smart Audio. Test real browser frames and segment integrity before enabling experimental WebRTC. Do not incorporate private implementation, licensing, an alternate recording engine or an opaque runtime image.

[Home Assistant Ingress](https://contributors.home-assistant.io/apps/guides/ingress/) · [App configuration](https://contributors.home-assistant.io/apps/reference/configuration/) · [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/)
