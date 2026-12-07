"""Calculate Standalone recording headroom before a fresh install."""

from decimal import Decimal, InvalidOperation
import os
import shutil
import sys


GIB = 1024**3


def available_bytes(root_free, video_free, same_device):
    if root_free < 3 * GIB:
        return 0
    limit = video_free - 2 * GIB
    if same_device:
        limit = min(limit, root_free - 3 * GIB)
    return max(0, limit)


def default_cap(available, internal):
    hundredths = min(100 if internal else 2000, available * 100 // GIB)
    if hundredths < 5:
        raise ValueError('Not enough free space for a 0.05 GiB recording quota')
    return Decimal(hundredths) / 100


def main(path, mount, quota=None):
    free = available_bytes(shutil.disk_usage('/').free, shutil.disk_usage(path).free,
                           os.stat(path).st_dev == os.stat('/').st_dev)
    if quota is None:
        print(default_cap(free, mount == '/'))
        return
    try:
        cap = Decimal(quota)
    except InvalidOperation:
        raise ValueError('Invalid hard cap') from None
    if not cap.is_finite() or not Decimal('0.05') <= cap <= 100000:
        raise ValueError('Invalid hard cap')
    if cap * GIB > free:
        raise ValueError('Not enough free space for requested hard cap')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
