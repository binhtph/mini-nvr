"""Cached background GitHub Release checker for Mini NVR (read-only, never auto-installs)."""

import json
from pathlib import Path
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


OFFICIAL_REPO = 'binhtph/mini-nvr'
RELEASES_API = 'https://api.github.com/repos/binhtph/mini-nvr/releases?per_page=15'
HA_CATALOG_URL = 'https://raw.githubusercontent.com/binhtph/ha-addons/main/mini-nvr/config.yaml'
RELEASE_TAG_PREFIX = 'https://github.com/binhtph/mini-nvr/releases/tag/'
STABLE_TAG_RE = re.compile(r'^v?([0-9]+(?:\.[0-9]+){1,3})$')
CURRENT_VERSION_RE = re.compile(r'^v?([0-9]+(?:\.[0-9]+){1,3})(?:-(beta|rc)\.([0-9]+))?$')
CATALOG_VERSION_RE = re.compile(r'(?m)^version:\s*["\']?([0-9]+(?:\.[0-9]+){1,3})["\']?\s*$')
BACKOFF_SECONDS = (300, 900, 2700, 7200, 21600)


class _StrictGitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        if parsed.scheme != 'https' or parsed.netloc not in ('api.github.com', 'github.com', 'raw.githubusercontent.com', 'objects.githubusercontent.com'):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _pad_parts(raw):
    parts = [int(part) for part in raw.split('.')]
    while len(parts) < 4:
        parts.append(0)
    return tuple(parts)


def parse_version(raw, *, allow_prerelease=False):
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    pattern = CURRENT_VERSION_RE if allow_prerelease else STABLE_TAG_RE
    match = pattern.fullmatch(text)
    if not match:
        return None
    base = _pad_parts(match[1])
    pre = None
    if allow_prerelease and match.lastindex and match[2]:
        pre = (0 if match[2] == 'beta' else 1, int(match[3]))
    return (match[1], base, pre)


def compare_numeric(left, right):
    a = _pad_parts(left)
    b = _pad_parts(right)
    return (a > b) - (a < b)


def is_newer_stable(candidate_tag, current_version):
    cand = parse_version(candidate_tag, allow_prerelease=False)
    curr = parse_version(current_version, allow_prerelease=True)
    if cand is None or curr is None:
        return False
    _, cand_base, _ = cand
    _, curr_base, curr_pre = curr
    if cand_base > curr_base:
        return True
    if cand_base == curr_base and curr_pre is not None:
        return True
    return False


def official_release_url(tag_name, html_url=None):
    parsed = parse_version(tag_name, allow_prerelease=False)
    if parsed is None:
        return None
    tag = tag_name.strip()
    if not tag.startswith('v'):
        tag = 'v' + tag
    canonical = RELEASE_TAG_PREFIX + tag
    if html_url is not None:
        u = urlsplit(str(html_url).strip())
        if u.scheme != 'https' or u.netloc.lower() != 'github.com' or u.query or u.fragment:
            return None
        if u.path.rstrip('/') != f'/{OFFICIAL_REPO}/releases/tag/{tag}':
            return None
    return canonical


def read_current_version(base_dir):
    base = Path(base_dir)
    for candidate in (base / 'VERSION', base.parent / 'VERSION'):
        try:
            text = candidate.read_text(encoding='utf-8').strip()
            if parse_version(text, allow_prerelease=True) is not None:
                return text
        except OSError:
            continue
    return '0.0.0'


def parse_catalog_version(yaml_text):
    if not isinstance(yaml_text, str):
        return None
    match = CATALOG_VERSION_RE.search(yaml_text)
    return match[1] if match else None


def _default_fetcher(url, headers, timeout):
    req = Request(url, headers=headers, method='GET')
    opener = build_opener(_StrictGitHubRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read(524288)
    except HTTPError as err:
        try:
            body = err.read(65536)
        except Exception:
            body = b''
        return err.code, dict(err.headers.items()) if err.headers else {}, body


class UpdateChecker:
    """Single background GitHub release checker with caching, timeout and backoff."""

    def __init__(self, current_version, platform, *, fetcher=None, cache_ttl=6 * 3600, timeout=6, version_dir=None):
        self.current = str(current_version or '0.0.0').strip()
        self.platform = platform if platform in {'standalone', 'docker', 'homeassistant'} else 'standalone'
        self._fetcher = fetcher or _default_fetcher
        self._cache_ttl = max(60, int(cache_ttl))
        self._timeout = max(1, float(timeout))
        self._version_dir = Path(version_dir) if version_dir else None
        self._last_version_sync = time.monotonic()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._requested = False
        self._checking = False
        self._manual_after = 0.0
        self._etag = None
        self._failures = 0
        self._next_check = 0.0
        self._state = {
            'current': self.current,
            'latest': None,
            'status': 'checking',
            'updateAvailable': False,
            'releaseUrl': None,
            'platform': self.platform,
            'catalogVersion': None,
            'catalogReady': None,
            'checkedAt': None,
            'lastCheckOK': None,
        }

    def _sync_current_version_locked(self, *, force=False):
        if self._version_dir is None:
            return
        now = time.monotonic()
        if not force and now - self._last_version_sync < 5.0:
            return
        self._last_version_sync = now
        disk_ver = read_current_version(self._version_dir)
        if disk_ver == '0.0.0' and self.current != '0.0.0':
            return
        if disk_ver != self.current:
            self.current = disk_ver
            self._state['current'] = disk_ver
            latest = self._state.get('latest')
            if latest:
                newer = is_newer_stable(latest, self.current)
                self._state['updateAvailable'] = newer
                if not newer:
                    self._state['status'] = 'up-to-date'
                    self._state['releaseUrl'] = None
                    self._state['catalogVersion'] = None
                    self._state['catalogReady'] = None

    def snapshot(self):
        with self._lock:
            self._sync_current_version_locked()
            return self._snapshot_locked()

    def _snapshot_locked(self):
        now = time.monotonic()
        return dict(self._state, checking=self._checking or self._requested,
                    retryAfter=max(0, int(max(self._manual_after,
                                               self._next_check if self._failures else 0) - now + 0.999)))

    def request_check(self):
        """Wake the existing worker; coalesce requests and honor rate-limit backoff."""
        with self._lock:
            now = time.monotonic()
            if not self._checking and not self._requested and now >= self._manual_after and (
                    not self._failures or now >= self._next_check):
                self._requested = True
                self._wake.set()
            return self._snapshot_locked()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def _rate_limit_delay(self, headers, now_wall):
        lowered = {str(k).lower(): str(v).strip() for k, v in (headers or {}).items()}
        retry_after = lowered.get('retry-after')
        if retry_after and retry_after.isdigit():
            return max(60, min(86400, int(retry_after)))
        reset_at = lowered.get('x-ratelimit-reset')
        if reset_at and reset_at.isdigit():
            delta = int(reset_at) - int(now_wall)
            if delta > 0:
                return max(60, min(86400, delta + 5))
        return None

    def _check_ha_catalog(self, target_version):
        try:
            status, _, body = self._fetcher(
                HA_CATALOG_URL,
                {'User-Agent': f'mini-nvr/{self.current}', 'Accept': 'text/plain'},
                self._timeout,
            )
        except (OSError, URLError, ValueError):
            return None, False
        if status != 200:
            return None, False
        catalog_ver = parse_catalog_version(body.decode('utf-8', errors='replace'))
        if catalog_ver is None:
            return None, False
        return catalog_ver, compare_numeric(catalog_ver, target_version) >= 0

    def _pick_latest_stable(self, releases):
        if not isinstance(releases, list):
            return None
        best = None
        for item in releases:
            if not isinstance(item, dict):
                continue
            if item.get('draft') or item.get('prerelease'):
                continue
            tag = item.get('tag_name')
            parsed = parse_version(tag, allow_prerelease=False)
            if parsed is None:
                continue
            url = official_release_url(tag, item.get('html_url'))
            if url is None:
                continue
            ver_str, ver_base, _ = parsed
            if best is None or ver_base > best[0]:
                best = (ver_base, ver_str, url)
        return best

    def check_once(self, *, now_monotonic=None, now_wall=None):
        mono = time.monotonic() if now_monotonic is None else now_monotonic
        wall = time.time() if now_wall is None else now_wall
        with self._lock:
            self._sync_current_version_locked(force=True)
            headers = {
                'Accept': 'application/vnd.github+json',
                'User-Agent': f'mini-nvr/{self.current}',
            }
            if self._etag:
                headers['If-None-Match'] = self._etag

        try:
            status, resp_headers, body = self._fetcher(RELEASES_API, headers, self._timeout)
        except (OSError, URLError, ValueError):
            return self._record_error(mono, wall, None)

        if status == 304:
            need_catalog = None
            with self._lock:
                self._failures = 0
                if (self.platform == 'homeassistant' and self._state['updateAvailable']
                        and self._state['latest'] and not self._state['catalogReady']):
                    need_catalog = self._state['latest']
            cat_result = self._check_ha_catalog(need_catalog) if need_catalog else None
            with self._lock:
                if cat_result is not None and self._state['latest'] == need_catalog:
                    self._state['catalogVersion'], self._state['catalogReady'] = cat_result
                    delay = 1800 if not cat_result[1] else self._cache_ttl
                else:
                    delay = self._cache_ttl
                self._state['checkedAt'] = wall
                self._state['lastCheckOK'] = True
                self._state['status'] = 'update-available' if self._state['updateAvailable'] else 'up-to-date'
                self._next_check = mono + delay
                return dict(self._state)

        if status in (403, 429) or status >= 500 or status != 200:
            delay = self._rate_limit_delay(resp_headers, wall) if status in (403, 429) else None
            return self._record_error(mono, wall, delay)

        try:
            payload = json.loads(body.decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            return self._record_error(mono, wall, None)
        if not isinstance(payload, list):
            return self._record_error(mono, wall, None)

        best = self._pick_latest_stable(payload)
        etag = None
        for k, v in (resp_headers or {}).items():
            if str(k).lower() == 'etag' and isinstance(v, str) and v.strip():
                etag = v.strip()
                break

        latest_ver = best[1] if best else None
        release_url = best[2] if best else None
        with self._lock:
            self._sync_current_version_locked(force=True)
            newer = bool(latest_ver and is_newer_stable(latest_ver, self.current))

        cat_ver = None
        cat_ready = None
        if newer and self.platform == 'homeassistant':
            cat_ver, cat_ready = self._check_ha_catalog(latest_ver)

        with self._lock:
            newer = bool(latest_ver and is_newer_stable(latest_ver, self.current))
            self._failures = 0
            if etag:
                self._etag = etag
            self._state.update({
                'latest': latest_ver,
                'status': 'update-available' if newer else 'up-to-date',
                'updateAvailable': newer,
                'releaseUrl': release_url if newer else None,
                'catalogVersion': cat_ver if newer else None,
                'catalogReady': cat_ready if newer else None,
                'checkedAt': wall,
                'lastCheckOK': True,
            })
            delay = 1800 if (newer and self.platform == 'homeassistant' and not cat_ready) else self._cache_ttl
            self._next_check = mono + delay
            return dict(self._state)

    def _record_error(self, mono, wall, explicit_delay):
        with self._lock:
            idx = min(self._failures, len(BACKOFF_SECONDS) - 1)
            delay = explicit_delay if explicit_delay is not None else BACKOFF_SECONDS[idx]
            self._failures += 1
            self._state.update(lastCheckOK=False, checkedAt=wall)
            self._next_check = mono + delay
            if not self._state['updateAvailable']:
                self._state.update({
                    'status': 'unavailable',
                    'updateAvailable': False,
                    'releaseUrl': None,
                    'checkedAt': wall,
                })
            return dict(self._state)

    def serve(self, initial_delay=3.0):
        self._wake.wait(max(0, initial_delay))
        while not self._stop.is_set():
            with self._lock:
                self._wake.clear()
                now = time.monotonic()
                due = self._requested or now >= self._next_check
                if due:
                    self._requested = False
                    self._checking = True
                wait_for = max(0, self._next_check - now)
            if due:
                try:
                    self.check_once(now_monotonic=now)
                except Exception:
                    self._record_error(now, time.time(), None)
                finally:
                    with self._lock:
                        self._checking = False
                        self._manual_after = time.monotonic() + 60
                continue
            self._wake.wait(wait_for)
