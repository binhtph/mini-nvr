# Multi-destination video backup and remote playback

Sign in as **Mini NVR Admin**, open **Configuration → Storage & Backup → Video backup destinations**, and select **Load destinations**. Add and name each destination, save with backup off, test the connection, and then enable new recording backup. Empty camera and type filters match all recordings. A new destination starts with completed segments. Use **Back up existing video** to preview and confirm a scoped backfill.

| Destination | Setup |
|---|---|
| Mounted NAS | Mount NFS or SMB in the backend's filesystem namespace. Enter the exact mount point and `SOURCE` reported by `findmnt`. Docker needs a bind mount. The HA App uses mounts exposed by Supervisor and its manifest. |
| Direct SMB 3 | Enter host, port, share, an existing subdirectory, username, password and optional domain. Use an encrypted SMB 3 share and an account scoped to the archive directory. |
| S3-compatible | Use an HTTPS endpoint, region, existing bucket and private prefix. Enter a key pair and session token if necessary. Choose Path, Virtual host, or Auto addressing and provide a trusted CA bundle where needed. Grant ListBucket scoped to the prefix, GetObject and PutObject. Grant delete permissions only for the selected deletion mode. |
| Google Drive | Configure OAuth below. Access is scoped to files authorized to the app through `drive.file`. |

### Self-hosted Google Drive

Enable the Drive API, configure consent, and create a **Web application** OAuth client. Register the exact browser-accessible HTTPS redirect URI, for example `https://nvr.example.invalid/nvr/archive/oauth`. Include any stable Ingress path in the registered URI. If the HA Ingress URL changes with the session, use a separate authenticated HTTPS reverse proxy endpoint for OAuth and keep using Ingress for playback. For a headless host, reach that same endpoint from your Admin browser.

Enter the client ID, client secret and redirect URI. Leave the folder ID blank to create a folder. An existing folder must already be accessible under the client's `drive.file` grant. Select **Connect Google Drive** and open the authorization link in the same browser with the active Mini NVR Admin session. Grant offline access and reload destinations. Reconnect with the same account to resume the same storage identity. Add a destination for a different account. Revoking the app in your Google account is separate from disconnecting one destination and can affect multiple destinations using the client. [Google web-server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server)

Container images include provider dependencies. Standalone needs `python3-google-auth-oauthlib` for Drive, boto3/botocore `1.39.0` or newer for S3 conditional deletion, and `smbprotocol==1.17.0` plus `pyspnego==0.12.0` for direct SMB. Install them for the backend Python. With dependencies in a dedicated root-managed directory, set `PYTHONPATH` in a `mini-nvr.service` systemd drop-in. Apply the dependency change during your approved maintenance window. The destination editor lists providers whose dependencies are available.

### Capacity, playback, and deletion

- The footer and System show cached values. Provider capacity, Mini NVR usage, app quota, and pending bytes are separate. S3 bucket total/free may be unavailable. Stale samples are marked.
- In **Playback**, select a source, camera and time. Auto uses local clips when available, and verified remote copies for remote-only clips. Use **MP4 Range** to play, seek or download individual remote segments. Explicit source selection fails clearly if the source is unavailable. Playback depends on browser codec support. The existing local HLS and compatibility modes remain available for local clips.
- Pause stops new uploads and keeps playback available. Disconnect removes operational access to the destination. Removing a configuration leaves remote files and catalog history in place. Renaming or rotating credentials for the same location keeps storage identity. Add a destination for a new storage location.
- Set retention and quota per destination and choose a deletion mode explicitly. Review the destination, camera, period and count before confirming deletion. Each preview covers up to 500 copies. Drive Trash can continue to count toward quota. A versioned S3 bucket can retain older versions behind a delete marker. Deletion fails closed when the SDK cannot conditionally delete and there is no fixed version ID. Object Lock is respected.
- Video archive, Standalone configuration snapshots and Supervisor App backups serve different purposes. Protect credential files and the operations database in full runtime backups. Archive Range responses stream through the authenticated backend and do not put video in `/data`.

### Retain local copies until required backups are verified

Connect the destination and enable backup, then select **Required backup destination**. The rule applies to existing and new clips in scope. SD can be selected on its own. Select both HD and EVENT HD for the HD stream because older event history may have expired. Missing verification protects clips past their retention age or quota. Storage Guard may stop recording if free space reaches its safety floor. Pause and disconnect preserve the requirement. The scope and storage identity are locked after activation. Legacy clips that the current adapters cannot upload, such as `.ts` segments, remain protected in that scope.

Docker, the Home Assistant App and fresh Standalone installations start MediaMTX with `recordDeleteAfter: 0s`. For an existing Standalone runtime with native age deletion, run `sudo python3 prepare-archive-retention.py --project-dir /path/to/runtime` from the checkout for a dry run. During a maintenance window, stop MediaMTX with `docker compose stop mediamtx` in the runtime directory, rerun the command with `--apply`, and recreate MediaMTX with `docker compose up -d --force-recreate mediamtx` from that directory. The helper keeps the previous configuration in `backups/`. Review custom path overrides or Compose age overrides before migration. Mini NVR checks persistent configuration and the live Control API before activating a required destination.

See the test report for provider validation. Remote playback streams individual MP4 segments. Rebuilding the catalog from remote objects and a remux cache remain unimplemented.

### Lab smoke test

1. Use a synthetic RTSP camera and dedicated test storage. For mounted NAS, run `findmnt -n -o TARGET,SOURCE,FSTYPE,OPTIONS -T /mnt/nvr-lab` in the backend's filesystem namespace. On HAOS, add Home Assistant **Media** Network Storage and select the path mapped into the App. Use only test mounts for the read-only and missing-mount checks.
2. Add three destinations, leave automatic cleanup off, and enable backup. Record at least two segments. Wait for the older segment to complete and check **System** for app usage and no pending upload for that clip. For Drive, verify the account and folder after consent, then confirm another upload after restarting the lab App.
3. In **Playback**, select each destination in turn. Play with **MP4 Range**, seek and download. On HAOS, test through Ingress. Use DevTools to confirm that a Range request returned `206` and the expected `X-NVR-Source`, and confirm that the video moves after seeking. Remove just the older local fixture segment and verify it remains on the timeline.
4. As Admin, use **Preview archive deletion** for a single camera and a short time window. Confirm that only the selected destination changes. Keep a second copy for the Auto fallback check. Restore an App-only backup onto a clean HAOS lab and verify the catalog and credential references. Use the isolated remote storage for both installations. Remote objects are outside the App-only backup.
