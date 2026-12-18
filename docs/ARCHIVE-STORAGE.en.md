# Multi-destination video backup and remote playback

[README](../README.md) · [Mini NVR](USER-GUIDE.en.md) · [Scripts](SCRIPTS.md)

Sign in as **Mini NVR Admin** and open **Storage & Backup → Backup**. The **Video backup destinations** list loads automatically. Each saved destination has an expandable row with its name and provider icon. Select **+ Add destination** to choose a provider and name the destination. New destinations start with backup disabled. Save the destination and use **Test connection** from the card’s three-dot menu. Use the menu to start or pause uploads. Existing NAS and S3 destinations appear in the same list and retain their saved settings.

Open the destination’s **Settings**. Use **Cameras & clip types** to set filters and **Retention policy** to set quota and cleanup options. Empty filters match all recordings. Search cameras by ID or name. The quota estimate uses completed MP4 size for the selected cameras and types in the past 24 hours and requires a sufficient sample for every selected camera. A newly enabled destination queues completed segments from that point forward.

Each destination card shows **Estimated backup coverage** from recent clips in the saved scope. The estimate uses the tightest limit from the configured quota, managed backup size plus provider free space when current measurements are available, and maximum age when automatic cleanup is enabled.

| Destination | Setup |
|---|---|
| Mounted NAS | Mount NFS or SMB in the backend's filesystem namespace. Enter the exact mount point and `SOURCE` reported by `findmnt`. Docker needs a bind mount. The HA App uses mounts exposed by Supervisor and its manifest. |
| Direct SMB 3 | Enter host, port, share, an existing subdirectory, username, password and optional domain. Use an encrypted SMB 3 share and an account scoped to the archive directory. |
| S3-compatible | Use an HTTPS endpoint, region, existing bucket and private prefix. Enter a key pair and session token if necessary. Choose Path, Virtual host, or Auto addressing and provide a trusted CA bundle where needed. Grant ListBucket scoped to the prefix, GetObject and PutObject. Grant delete permissions only for the selected deletion mode. |
| Google Drive | Configure OAuth below. Access is scoped to files authorized to the app through `drive.file`. |

On Standalone, `mini-nvr.service` uses `ProtectSystem=strict`. If your NAS mount is outside the service's writable paths, add only that mount through `sudo systemctl edit mini-nvr.service`. For example, for `/mnt/nvr-archive`:

```ini
[Service]
ReadWritePaths=-/mnt/nvr-archive
```

Apply the drop-in and restart the backend in your maintenance window. Verify the mount, its NFS/SMB source and its write access in the service's namespace before enabling backups.

### Self-hosted Google Drive

**Connect Google Drive** opens Google's sign-in and consent page. The OAuth client identifies Mini NVR to Google. Offline access lets the backend continue backing up after the browser closes.

#### Create an OAuth client in Google Cloud

1. **Enable the Drive API.** Select or create a Google Cloud project. Open **APIs & Services → Library → Google Drive API** and select **Enable**. Use this project for the remaining steps. [Enable the Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com)
2. **Configure the consent screen.** Open **Google Auth Platform → Branding**. Select **Get started** if this is your first setup. Enter an **App name**, such as `Mini NVR Backup`, select a **User support email**, and add **Developer contact information**. Save the settings. If Google asks for app URLs or **Authorized domains**, use a website and domain you control. [Configure branding](https://support.google.com/cloud/answer/15549049)
3. **Choose who can grant access.** In **Audience**, select **External** for personal Gmail or a Drive account outside your Workspace organization. While the app is in **Testing**, go to **Test users → Add users** and add the Google account that will authorize Drive. **Internal** limits authorization to members of the same Workspace or Cloud Identity organization. [Configure the audience](https://support.google.com/cloud/answer/15549945)
4. **Declare the Drive scope.** Open **Data Access → Add or remove scopes**, select `https://www.googleapis.com/auth/drive.file`, and save. Mini NVR uses this scope to create files and access files authorized for the app. Google classifies it as **Non-sensitive**. [Configure scopes](https://developers.google.com/workspace/guides/configure-oauth-consent) · [Drive API scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
5. **Create the client and save its secret.** In **Clients → Create client**, choose **Web application** and give it a name. Add the callback for each host under **Authorized redirect URIs**, following the table below. Select **Create**, then **Download JSON** or save the **Client ID** and **Client secret** to a secret store. Google shows the full secret at creation. If you lose it, create a replacement secret and update the destinations that use that client. [Create an OAuth client](https://developers.google.com/workspace/guides/create-credentials) · [Manage client secrets](https://support.google.com/cloud/answer/15549257)

#### Register a redirect URI for each host

One Web OAuth client can hold several redirect URIs. Replace the sample hostnames with the addresses your browser actually uses to open Mini NVR.

| Environment | Example authorized redirect URI |
|---|---|
| Standalone through HTTPS | `https://nvr-standalone.example.net/nvr/archive/oauth` |
| Docker through HTTPS | `https://nvr-docker.example.net/nvr/archive/oauth` |
| Home Assistant App through Ingress | `https://ha.example.net:8123/local/mini-nvr-drive-oauth.html` |
| Home Assistant App through an HTTPS reverse proxy | `https://nvr-ha.example.net/nvr/archive/oauth` |
| Lab on the same machine as the browser | `http://localhost:32770/nvr/archive/oauth` |

Google matches the scheme, hostname, port, path, case, and trailing slash. Use HTTPS with a valid hostname. Loopback addresses such as `localhost` have an HTTP exception. For new destinations, Mini NVR suggests a callback from the current HTTPS hostname or localhost address, including the port and path prefix. Compare the suggestion with **Authorized redirect URIs** in Google Cloud. [Redirect URI rules](https://support.google.com/cloud/answer/15549257)

#### Connect Google Drive from HA Ingress

The Home Assistant Ingress cookie uses `SameSite=Strict`. When Google redirects directly to `/api/hassio_ingress/…/nvr/archive/oauth`, the browser omits the cookie and Supervisor returns **401 Unauthorized**. The callback page under `/local/` receives the code from Google and submits it to the active Mini NVR session as a same-origin request. [Ingress cookie](https://github.com/home-assistant/frontend/blob/dev/src/data/hassio/ingress.ts)

1. In the Google Drive settings in Mini NVR opened through Ingress, select **Download Drive callback file**. Copy the downloaded `mini-nvr-drive-oauth.html` into `www` inside the Home Assistant configuration directory and keep its filename. If you just created `www`, restart Home Assistant Core to enable `/local/`. Keep your OAuth JSON and passwords outside `www`. [HTML source](../deploy/haos/mini-nvr-drive-oauth.html) · [Home Assistant static files](https://www.home-assistant.io/integrations/http/#hosting-files)
2. Add the page's exact HTTPS address to **Authorized redirect URIs** on the Web OAuth client. Include the port if applicable. For example, use `https://ha.example.net:8123/local/mini-nvr-drive-oauth.html`. Set this value as the **OAuth redirect URI** on the saved Drive destination and save it.
3. Open **Mini NVR** from the Home Assistant sidebar at the same HTTPS address. Sign in as Mini NVR Admin, keep the Home Assistant tab open, and select **Connect Google Drive**. When the authorization window shows **Drive connected**, return to Mini NVR and select **Refresh destinations**. You can leave the Mini NVR direct web port disabled.

#### Connect through the direct web listener

1. In the Mini NVR App **Configuration** tab, set `direct_web: true`, set `viewer_password`, enable a host port for `8088/tcp` under **Network**, then save and restart the App. [Mini NVR App](INSTALL.en.md#home-assistant-app)
2. Point an authenticated HTTPS reverse proxy at that direct port. Keep the backend port on your LAN or VPN and retain Viewer authentication. For example, if you open Mini NVR at `https://nvr-ha.example.net/`, add `https://nvr-ha.example.net/nvr/archive/oauth` to **Authorized redirect URIs** on the same OAuth client. Set that URI on the saved Drive destination. Enter it manually or download a fresh JSON after updating the URI in Google Cloud. [Google web-server OAuth](https://developers.google.com/identity/protocols/oauth2/web-server)
3. Open Mini NVR at the registered HTTPS address, sign in as Viewer and Mini NVR Admin, and select **Connect Google Drive** to start a new authorization. After connecting, you can return to Ingress. Authorize each Mini NVR instance separately when sharing a client and Drive account.

#### Use an External client for ongoing backups

With **External → Testing**, refresh tokens for Drive access expire **seven days** after consent. To remove the seven-day limit for newly issued tokens, complete **Branding**, then select **Audience → Publish app**, confirm, and check that **Publishing status** shows **In production**. Reauthorize the existing Mini NVR destination with the same Google account. A refresh token can still expire if access is revoked or after six months of inactivity. [Audience and publishing status](https://support.google.com/cloud/answer/15549945) · [Refresh token expiration](https://developers.google.com/identity/protocols/oauth2#expiration)

If **Publish app** is disabled, read the message beside the button. Confirm the active project and your edit access, save the required **Branding** fields, review the scope in **Data Access**, and reload **Audience**. If Google requests verification, open **Verification Center** for the specific branding or data access requirements. Google manages **Publishing status** and **Verification status** separately. [Branding and verification](https://support.google.com/cloud/answer/15549049) · [Verification exceptions](https://support.google.com/cloud/answer/13464323)

#### Configure Mini NVR and test the first clip

**Opening Mini NVR on a LAN IP or short hostname?** Open its registered HTTPS domain or import the OAuth JSON to select an eligible URI. Mini NVR prefers a saved URI listed for the client, a URI matching the current page, or the sole registered URI for the current hostname. Choose manually when several candidates remain ambiguous. Start consent on the Web UI address matching the saved URI so the browser can return the correct cookie. HA Ingress continues to use its separate callback under `/local/`.

On Standalone or Docker with SSH access, forward the port from **the computer running the browser** with `ssh -N -L 127.0.0.1:18088:127.0.0.1:8088 user@NVR_HOST` (replace `8088` if the listener uses another port). Register exactly `http://localhost:18088/nvr/archive/oauth` in Google Cloud, then open `http://localhost:18088/` to connect. Keep the SSH session open until Google returns to Mini NVR.

1. Sign in as Mini NVR Admin and open **Configuration → Storage & Backup → Add backup destination → Google Drive**. Select **Import OAuth settings from JSON** to fill in the Google Cloud settings, or enter the **OAuth client ID**, **OAuth client secret**, and **OAuth redirect URI**. For a shared client, choose the URI registered for this host. Keep the JSON file in a private store because it contains the secret. Mini NVR receives the fields when you select **Save settings**.
2. Name the destination. Leave **Drive folder ID** blank for Mini NVR to create a folder. To use an existing folder, the OAuth client needs `drive.file` access to it. Select **Save settings**.
3. Open the saved destination and select **Connect Google Drive** to open Google's consent page in a new tab. Allow pop-ups if your browser blocks it. Select the intended Drive account and review the permissions before consenting. Return to Mini NVR. The button shows ✓ **Online** when the connection check succeeds, or × with the error or disconnected status. Select **Refresh destinations** to see the account and folder. Once connected, select **Back up new recordings** so the button shows **Enabled**. Wait for a new clip to finish and check **Job history** for a **Done** job and its SHA-256.

Mini NVR stores new Google Drive clips under `camNN/YYYY/MM/DD/<local-filename>` using the clip's recording start time and configured timezone (for example `cam01/2026/12/01/2026-12-01_12-00-00.mp4`). New uploads keep the local basename and extension while still relying on Drive file IDs, `appProperties`, SHA-256, and the SQLite catalog for deduplication, retries, and SD/HD/EVENT HD stream separation. Existing clips and folders stay in place and remain playable.

To reauthorize, open the saved destination and use the same Google account. Mini NVR keeps the linked **Drive folder ID**, including when you leave that field blank while saving changes. If the linked folder is missing or inaccessible, the connection reports an error. Add a destination for a different account or a separate video archive. Drive folders with the same name have distinct IDs.

| Symptom | What to check |
|---|---|
| `redirect_uri_mismatch` | Compare the URI in Mini NVR with **Authorized redirect URIs** for the correct Client ID. |
| `Access blocked` in Testing | Check that the signed-in account is in **Test users**. For Internal apps, check that the account belongs to the selected organization. |
| The browser reaches Mini NVR but connection fails | Restart authorization from the registered callback hostname in the same browser with an active Mini NVR Admin session. |
| The destination shows **Needs authorization** | Use **Connect Google Drive** to grant access again with the associated account. Check for Testing mode if the issue repeats after seven days. |

Docker Compose and Home Assistant App images include the provider libraries. Standalone FRESH on Debian/Ubuntu installs Drive support through APT and sets up a dedicated Python environment in the runtime for S3 and SMB. The host needs access to APT repositories and PyPI.

On an existing Standalone host, run this from a checkout containing this change during a maintenance window. Substitute the current runtime path. The installer takes a snapshot and restarts the backend and web UI.

```bash
sudo bash ./install.sh --project-dir /path/to/mini-nvr
```

Then open **Add backup destination** and check for Google Drive, S3-compatible and SMB 3. MediaMTX and the recording volume keep their current configuration. Provision these libraries again on a different host through FRESH or the option above.

New Google Drive clips go into `camNN/YYYY/MM/DD/<local-filename>` using the recording timestamp and configured timezone. Existing clips stay in place. **Job history** shows filenames, progress, verified SHA-256, and pagination when needed. **Auto-refresh history** polls gently with single-flight coalescing and exponential backoff on errors while keeping the last loaded table visible on HTTP 504 or backend errors. **Clear completed history** deletes completed, cancelled, and expired task rows while preserving recordings and verification receipts. Successful upload history remains until manually cleared or until the remote copy is confirmed missing or removed. Eligible failed uploads retry after a delay and retain **Retry**. Optional uploads are skipped if the clip ages out, has disappeared from healthy local storage, or falls outside the quota window occupied by newer verified copies. A newer clip can wait for space held by older copies. If any queued rows show **Destination no longer configured**, use **Clean orphaned jobs** (preview → confirm) to cancel only queued jobs whose destination no longer exists, then delete them with **Clear completed history**.

When **Automatic archive cleanup** is enabled for Google Drive, after verifying clip deletion Mini NVR safely prunes empty Mini NVR-owned folders leaf-to-parent (`DD → MM → YYYY → camNN`) using the configured delete mode (Trash or permanent). It never deletes recursively, never removes the configured root folder, unowned folders, non-empty folders, or folders with active uploads, and skips/records status on permission, timeout, or incomplete listing errors. Automatic cleanup rechecks scope, age, quota, deletion mode and protection immediately before deletion. Old queued deletes with no recorded confirmation source follow the current automatic cleanup policy. Preview and confirm those manual requests again.

When the quota is full, uploads wait for space. If automatic cleanup is enabled and enough older copies can be removed, one new clip can temporarily go over quota so Mini NVR can verify it before deleting older copies.

### Capacity, playback, and deletion

- Open **System → Overview** to see local storage and each backup destination. Local storage shows the recording path, recorded video, quota, free space, and Storage Guard status. Destination cards show connection status, managed bytes, quota, pending backups, and provider capacity where available. Stale samples are marked.
- In **Configuration → Storage & Backup → Job history**, the **Destination** column shows the storage provider and destination name. Hover over the name to see its ID. Select **Remove from history** on a completed or cancelled job to clear that entry from the list. Recordings, SHA-256 receipts, and active jobs are retained.
- In **Playback**, select a source, camera and time. Auto uses local clips when available, and verified remote copies for remote-only clips. Use **MP4 Range** to play, seek or download individual remote segments. Explicit source selection fails clearly if the source is unavailable. Playback depends on browser codec support. The existing local HLS and compatibility modes remain available for local clips.
- You can play or download a verified copy while the same destination uploads another clip. **Pause uploads** lets the current upload finish and stops new uploads from starting. Use **Disconnect** in the **Connection** tab or card menu. Removing a configuration leaves remote files and catalog history in place. Renaming or rotating credentials for the same location keeps storage identity. Add a destination for a new storage location.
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
4. Restore an App-only backup onto a clean HAOS lab and verify the catalog and credential references. Use the isolated remote storage for both installations. Remote objects are outside the App-only backup.
