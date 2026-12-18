"""Isolated tests for cached background GitHub release checking and numeric version comparison."""

import json
from pathlib import Path
import threading
import time
from types import SimpleNamespace

from nvr_features.update_check import (
    HA_CATALOG_URL,
    RELEASES_API,
    UpdateChecker,
    compare_numeric,
    is_newer_stable,
    official_release_url,
    parse_catalog_version,
)


def run():
    assert compare_numeric('2.9.10.2', '2.9.10') > 0
    assert compare_numeric('2.9.11', '2.9.10.2') > 0
    assert compare_numeric('2.9.12', '2.9.12.0') == 0
    assert is_newer_stable('v2.9.11', '2.9.10.2')
    assert is_newer_stable('v2.9.10.2', '2.9.10')
    assert not is_newer_stable('v2.9.10.2', '2.9.11')
    assert not is_newer_stable('v2.9.12', '2.9.12')
    assert is_newer_stable('v2.9.12', '2.9.12-rc.1')
    assert not is_newer_stable('v2.9.12-beta.1', '2.9.11')
    assert not is_newer_stable('v2.9.11', '2.9.12-rc.1')
    assert official_release_url('v2.9.12', 'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.12')
    assert official_release_url('v2.9.12', 'https://evil.example/binhtph/mini-nvr/releases/tag/v2.9.12') is None
    assert official_release_url('v2.9.12', 'https://github.com/other/repo/releases/tag/v2.9.12') is None
    assert parse_catalog_version('name: Mini NVR\nversion: "2.9.12"\n') == '2.9.12'

    # 1. Filters drafts, prereleases, non-official links, and compares 4-part versions accurately.
    releases = [
        {'tag_name': 'v2.9.15', 'draft': True, 'prerelease': False, 'html_url': 'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.15'},
        {'tag_name': 'v2.9.14-rc.1', 'draft': False, 'prerelease': True, 'html_url': 'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.14-rc.1'},
        {'tag_name': 'v2.9.13', 'draft': False, 'prerelease': False, 'html_url': 'https://mirror.invalid/v2.9.13'},
        {'tag_name': 'v2.9.10.2', 'draft': False, 'prerelease': False, 'html_url': 'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.10.2'},
        {'tag_name': 'v2.9.12', 'draft': False, 'prerelease': False, 'html_url': 'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.12'},
    ]
    calls = []
    catalog_yaml = 'name: Mini NVR\nversion: "2.9.11"\n'

    def fetcher(url, headers, timeout):
        calls.append((url, dict(headers), timeout))
        if url == RELEASES_API:
            if headers.get('If-None-Match') == '"etag-1"':
                return 304, {}, b''
            return 200, {'ETag': '"etag-1"'}, json.dumps(releases).encode()
        if url == HA_CATALOG_URL:
            return 200, {}, catalog_yaml.encode()
        raise AssertionError(f'Unexpected URL {url}')

    for platform in ('standalone', 'docker'):
        checker = UpdateChecker('2.9.10.2', platform, fetcher=fetcher)
        snap = checker.check_once(now_monotonic=10.0, now_wall=1000.0)
        assert snap['status'] == 'update-available'
        assert snap['updateAvailable'] is True
        assert snap['latest'] == '2.9.12'
        assert snap['releaseUrl'] == 'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.12'
        assert snap['catalogReady'] is None

    # HAOS: catalog not updated yet -> catalogReady False; later catalog updated -> 304 refreshes catalogReady True.
    ha_checker = UpdateChecker('2.9.11', 'homeassistant', fetcher=fetcher)
    snap = ha_checker.check_once(now_monotonic=10.0, now_wall=1000.0)
    assert snap['updateAvailable'] is True and snap['catalogVersion'] == '2.9.11' and snap['catalogReady'] is False
    catalog_yaml = 'name: Mini NVR\nversion: "2.9.12"\n'
    snap = ha_checker.check_once(now_monotonic=2000.0, now_wall=2990.0)
    assert snap['catalogVersion'] == '2.9.12' and snap['catalogReady'] is True

    # Already on latest stable -> up-to-date.
    up_checker = UpdateChecker('2.9.12', 'standalone', fetcher=fetcher)
    snap = up_checker.check_once(now_monotonic=10.0, now_wall=1000.0)
    assert snap['status'] == 'up-to-date' and snap['updateAvailable'] is False and snap['releaseUrl'] is None

    # 2. Network loss & HTTP 429 must never report up-to-date and must back off cleanly.
    def failing_fetcher(url, headers, timeout):
        raise OSError('Network unreachable')

    err_checker = UpdateChecker('2.9.11', 'standalone', fetcher=failing_fetcher)
    snap = err_checker.check_once(now_monotonic=100.0, now_wall=1000.0)
    assert snap['status'] == 'unavailable' and snap['updateAvailable'] is False
    assert err_checker._next_check == 400.0  # first backoff = 300s

    def rate_limited(url, headers, timeout):
        return 429, {'Retry-After': '1200'}, b'rate limit'

    rl_checker = UpdateChecker('2.9.11', 'docker', fetcher=rate_limited)
    snap = rl_checker.check_once(now_monotonic=50.0, now_wall=1000.0)
    assert snap['status'] == 'unavailable' and snap['updateAvailable'] is False
    assert rl_checker._next_check == 1250.0

    # Single background worker, immediate manual request, coalescing and backoff.
    entered = threading.Event()
    release = threading.Event()
    manual_calls = []
    def manual_fetcher(url, headers, timeout):
        manual_calls.append(url)
        entered.set()
        assert release.wait(5)
        return 200, {}, json.dumps(releases).encode()
    manual = UpdateChecker('2.9.11', 'standalone', fetcher=manual_fetcher)
    thread = threading.Thread(target=manual.serve, kwargs={'initial_delay':60})
    thread.start()
    try:
        assert manual.request_check()['checking'] and entered.wait(5)
        for _ in range(5):
            assert manual.request_check()['checking']
        release.set()
        deadline=time.monotonic()+5
        while manual.snapshot()['checking'] and time.monotonic()<deadline: time.sleep(.02)
        assert manual.snapshot()['lastCheckOK'] is True and not manual.snapshot()['checking']
        assert manual.request_check()['retryAfter'] > 0
        assert manual_calls==[RELEASES_API]
    finally:
        release.set()
        manual.stop()
        thread.join(5)
    assert not thread.is_alive()
    backoff=UpdateChecker('2.9.11','docker',fetcher=rate_limited)
    backoff.check_once()
    response=backoff.request_check()
    assert not response['checking'] and response['retryAfter']>=1199 and response['lastCheckOK'] is False

    # snapshot() never invokes fetcher.
    before = len(calls)
    _ = ha_checker.snapshot()
    assert len(calls) == before

    # version_dir sync clears updateAvailable when on-disk VERSION catches up.
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        vfile = Path(tmp) / 'VERSION'
        vfile.write_text('3.0.1\n', encoding='utf-8')
        synced = UpdateChecker('3.0.1', 'standalone', fetcher=fetcher, version_dir=tmp)
        def fetcher_v302(url, headers, timeout):
            if url.endswith('/releases?per_page=15'):
                return 200, {}, json.dumps([
                    {'tag_name': 'v3.0.2', 'draft': False, 'prerelease': False,
                     'html_url': 'https://github.com/binhtph/mini-nvr/releases/tag/v3.0.2'},
                ]).encode('utf-8')
            return 404, {}, b''
        synced._fetcher = fetcher_v302
        snap = synced.check_once(now_monotonic=10.0, now_wall=1000.0)
        assert snap['updateAvailable'] is True and snap['current'] == '3.0.1' and snap['latest'] == '3.0.2'
        vfile.write_text('3.0.2\n', encoding='utf-8')
        synced._last_version_sync = 0.0
        snap2 = synced.snapshot()
        assert snap2['current'] == '3.0.2' and snap2['updateAvailable'] is False and snap2['status'] == 'up-to-date' and snap2['releaseUrl'] is None


if __name__ == '__main__':
    run()
    print('PASS update checker: 4-part version comparison, draft/prerelease filter, HAOS catalog check, cache/304 and 429/network backoff')
