#!/usr/bin/env python3
"""Exercise upgrade-version.sh against a temporary Git bare origin and mock runtime."""
import contextlib
import hashlib
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import tempfile


def pick_nonroot_account():
    if os.geteuid() != 0:
        info = pwd.getpwuid(os.geteuid())
        return info.pw_uid, info.pw_gid
    for candidate in ("ubuntu", "binh", "nobody"):
        try:
            info = pwd.getpwnam(candidate)
            if info.pw_uid != 0:
                return info.pw_uid, info.pw_gid
        except KeyError:
            continue
    for info in pwd.getpwall():
        if 1000 <= info.pw_uid < 60000:
            return info.pw_uid, info.pw_gid
    return 0, 0


def chown_tree(path: Path, uid: int, gid: int):
    if os.geteuid() != 0 or uid == 0:
        return
    for root, dirs, files in os.walk(path):
        os.chown(root, uid, gid)
        for name in dirs:
            os.chown(Path(root) / name, uid, gid)
        for name in files:
            os.chown(Path(root) / name, uid, gid)


def git_run(repo: Path, *args: str, check: bool = True, input_text=None):
    return subprocess.run(
        ["git", "-c", f"safe.directory={repo}", "-C", str(repo), *args],
        check=check,
        text=True,
        input=input_text,
        capture_output=True,
    )


def setup_mock_bin(mock_bin: Path):
    mock_bin.mkdir(exist_ok=True)
    os.chmod(mock_bin, 0o755)
    (mock_bin / "systemctl").write_text(
        "#!/usr/bin/env bash\n"
        "state=${MOCK_SERVICE_STATE:-active}\n"
        "printf '%s\\n' \"$state\"\n"
        "[[ $state == active ]]\n",
        encoding="utf-8",
        newline="\n",
    )
    (mock_bin / "curl").write_text(
        "#!/usr/bin/env bash\n"
        "ok=${MOCK_STORAGE_OK:-true}\n"
        "printf '{\"ok\":true,\"storageOK\":%s}\\n' \"$ok\"\n",
        encoding="utf-8",
        newline="\n",
    )
    (mock_bin / "docker").write_text(
        "#!/usr/bin/env bash\n"
        "if [[ ${MOCK_MTX_CHANGE:-0} == 1 && -n ${MOCK_MTX_FILE:-} ]]; then\n"
        "  if [[ -f $MOCK_MTX_FILE ]]; then\n"
        "    echo '2026-12-08T09:59:59Z'\n"
        "  else\n"
        "    touch \"$MOCK_MTX_FILE\"\n"
        "    echo '2026-12-08T01:00:00Z'\n"
        "  fi\n"
        "else\n"
        "  echo '2026-12-08T01:00:00Z'\n"
        "fi\n",
        encoding="utf-8",
        newline="\n",
    )
    for name in ("systemctl", "curl", "docker"):
        os.chmod(mock_bin / name, 0o755)


@contextlib.contextmanager
def temp_workspace():
    tmp = Path(tempfile.mkdtemp(prefix="nvr-upgrade-test-"))
    os.chmod(tmp, 0o755)
    try:
        yield tmp
    finally:
        if os.geteuid() != 0:
            subprocess.run(["sudo", "-n", "rm", "-rf", str(tmp)], check=False)
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def commit_release(work: Path, src_dir: Path, version: str):
    (work / "VERSION").write_text(f"{version}\n", encoding="utf-8", newline="\n")
    (work / "README.md").write_text(f"Mini NVR {version}\n", encoding="utf-8", newline="\n")
    shutil.copy2(src_dir / "project-path.sh", work / "project-path.sh")
    shutil.copy2(src_dir / "upgrade-version.sh", work / "upgrade-version.sh")
    web = work / "web"
    web.mkdir(exist_ok=True)
    for name in ("index.html", "nvr.css", "nvr.js"):
        (web / name).write_text(f"/* {name} {version} */\n", encoding="utf-8", newline="\n")
    sums = []
    for rel in ("web/index.html", "web/nvr.css", "web/nvr.js"):
        digest = hashlib.sha256((work / rel).read_bytes()).hexdigest()
        sums.append(f"{digest}  {rel}")
    (work / "UI-SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    (work / "install.sh").write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "umask 022\n"
        "SRC=$(cd -- \"$(dirname -- \"${BASH_SOURCE[0]}\")\" && pwd -P)\n"
        "BASE=''\n"
        "while [[ $# -gt 0 ]]; do\n"
        "  case \"$1\" in --project-dir) BASE=$2; shift 2 ;; *) exit 1 ;; esac\n"
        "done\n"
        "prev=$(cat -- \"$BASE/VERSION\")\n"
        "if [[ ${MOCK_SKIP_SNAP:-0} != 1 ]]; then\n"
        "  mkdir -p \"$BASE/backups\"\n"
        "  snap=$(mktemp -d \"$BASE/backups/20261208-160000-XXXXXX\")\n"
        "  chmod 755 \"$snap\"\n"
        "  printf '%s\\n' \"$prev\" > \"$snap/VERSION\"\n"
        "  ln -sfn \"$snap\" \"$BASE/backups/latest\"\n"
        "fi\n"
        "cp \"$SRC/VERSION\" \"$BASE/VERSION\"\n"
        "echo \"Installed mock $(cat -- \"$BASE/VERSION\") into $BASE\"\n",
        encoding="utf-8",
        newline="\n",
    )
    os.chmod(work / "install.sh", 0o755)
    git_run(work, "add", ".")
    git_run(
        work,
        "-c", "user.name=mini-nvr-test",
        "-c", "user.email=test@example.invalid",
        "commit", "-m", f"Release {version}",
    )
    git_run(
        work,
        "-c", "user.name=mini-nvr-test",
        "-c", "user.email=test@example.invalid",
        "tag", "-a", f"v{version}", "-m", f"v{version}",
    )


def run_upgrade(repo: Path, mock_bin: Path, args: list[str], input_text: str = "", check: bool = True, extra_env=None):
    merged = {
        "PATH": f"{mock_bin}:{os.environ['PATH']}",
        "NVR_HEALTH_RETRIES": "1",
    }
    if extra_env:
        merged.update(extra_env)
    env = {**os.environ, **merged}
    script_cmd = ["bash", str(repo / "upgrade-version.sh"), *args]
    if os.geteuid() == 0:
        cmd = script_cmd
    else:
        env_pairs = [f"{k}={v}" for k, v in merged.items()]
        cmd = ["sudo", "-n", "env", *env_pairs, *script_cmd]
    return subprocess.run(
        cmd,
        cwd=repo,
        env=env,
        input=input_text,
        text=True,
        capture_output=True,
        check=check,
        timeout=30,
    )


def main():
    if os.geteuid() != 0:
        probe = subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=5)
        if probe.returncode != 0:
            print("SKIP selftest-upgrade-version: requires root or passwordless sudo -n")
            return

    src_dir = Path(__file__).resolve().parent
    owner_uid, owner_gid = pick_nonroot_account()

    with temp_workspace() as tmp:

        mock_bin = tmp / "mock-bin"
        setup_mock_bin(mock_bin)

        origin = tmp / "origin.git"
        subprocess.run(["git", "init", "--bare", "-b", "main", str(origin)], check=True, capture_output=True)

        seed = tmp / "seed"
        subprocess.run(["git", "clone", str(origin), str(seed)], check=True, capture_output=True)
        git_run(seed, "checkout", "-B", "main")
        commit_release(seed, src_dir, "2.9.11")
        git_run(seed, "push", "-u", "origin", "main", "--tags")
        commit_release(seed, src_dir, "2.9.12")
        git_run(seed, "push", "origin", "main", "--tags")
        git_run(seed, "checkout", "-B", "beta-branch")
        commit_release(seed, src_dir, "2.9.13-beta.1")
        git_run(seed, "push", "origin", "v2.9.13-beta.1")

        repo = tmp / "repo"
        subprocess.run(["git", "clone", "-b", "main", str(origin), str(repo)], check=True, capture_output=True)
        git_run(repo, "reset", "--hard", "v2.9.11")
        git_run(repo, "tag", "-d", "v2.9.12", "v2.9.13-beta.1")
        os.chmod(origin, 0o755)
        chown_tree(origin, owner_uid, owner_gid)
        chown_tree(repo, owner_uid, owner_gid)

        runtime = tmp / "runtime"
        runtime.mkdir()
        (runtime / "backups").mkdir()
        (runtime / ".fresh-nvr").write_text("", encoding="utf-8")
        (runtime / "VERSION").write_text("2.9.11\n", encoding="utf-8")
        rollback_log = tmp / "rollback.log"
        rollback_log.write_text("", encoding="utf-8")
        os.chmod(rollback_log, 0o644)
        (runtime / "nvr-backup.py").write_text(
            "import argparse\n"
            "from pathlib import Path\n"
            "p = argparse.ArgumentParser()\n"
            "p.add_argument('--project-dir', type=Path, required=True)\n"
            "p.add_argument('action')\n"
            "p.add_argument('rest', nargs='*')\n"
            "a = p.parse_args()\n"
            "if a.action == 'list':\n"
            "    print('ID\\tVERSION\\tTYPE')\n"
            "    for d in sorted((a.project_dir / 'backups').iterdir()):\n"
            "        if d.is_dir() and not d.is_symlink():\n"
            "            ver = (d / 'VERSION').read_text(encoding='utf-8').strip()\n"
            "            print(f'{d.name}\\t{ver}\\tinstaller')\n"
            "else:\n"
            f"    with open({str(rollback_log)!r}, 'a', encoding='utf-8') as f:\n"
            "        f.write(f'--project-dir {a.project_dir} {a.action} ' + ' '.join(a.rest) + '\\n')\n",
            encoding="utf-8",
        )

        # 1. Interactive Enter defaults to latest stable (2.9.12, skipping 2.9.13-beta.1),
        #    fast-forwards main, preserves non-root repo ownership, and passes post-install checks.
        res1 = run_upgrade(repo, mock_bin, ["--project-dir", str(runtime)], input_text="\n")
        assert (runtime / "VERSION").read_text(encoding="utf-8").strip() == "2.9.12", res1.stdout + res1.stderr
        assert "VERSION=2.9.12" in res1.stdout
        assert "Storage Guard: True" in res1.stdout
        assert "MediaMTX giữ nguyên phiên chạy." in res1.stdout
        assert "\t2.9.11\tinstaller" in res1.stdout
        assert git_run(repo, "symbolic-ref", "--short", "HEAD").stdout.strip() == "main"
        assert (repo / "VERSION").read_text(encoding="utf-8").strip() == "2.9.12"
        if owner_uid != 0:
            assert (repo / ".git" / "HEAD").stat().st_uid == owner_uid
            assert (repo / "VERSION").stat().st_uid == owner_uid

        # 2. Explicit --version 2.9.11 when runtime is 2.9.11 detaches repo cleanly and passes post-install checks.
        (runtime / "VERSION").write_text("2.9.11\n", encoding="utf-8")
        res2 = run_upgrade(repo, mock_bin, ["--project-dir", str(runtime), "--version", "2.9.11"])
        assert (runtime / "VERSION").read_text(encoding="utf-8").strip() == "2.9.11", res2.stdout + res2.stderr
        assert "VERSION=2.9.11" in res2.stdout
        assert (repo / "VERSION").read_text(encoding="utf-8").strip() == "2.9.11"
        assert git_run(repo, "rev-parse", "HEAD").stdout.strip() == git_run(repo, "rev-parse", "v2.9.11^{commit}").stdout.strip()

        # 3. Dirty checkout preserves local changes while still pulling and installing v2.9.12.
        (repo / "README.md").write_text("local HA1 note\n", encoding="utf-8")
        (repo / "local-untracked.txt").write_text("keep-me\n", encoding="utf-8")
        if os.geteuid() == 0 and owner_uid != 0:
            os.chown(repo / "README.md", owner_uid, owner_gid)
            os.chown(repo / "local-untracked.txt", owner_uid, owner_gid)
        res3 = run_upgrade(repo, mock_bin, ["--project-dir", str(runtime), "--version", "latest"])
        assert (runtime / "VERSION").read_text(encoding="utf-8").strip() == "2.9.12", res3.stdout + res3.stderr
        assert (repo / "README.md").read_text(encoding="utf-8") == "local HA1 note\n"
        assert (repo / "local-untracked.txt").read_text(encoding="utf-8") == "keep-me\n"
        assert "giữ nguyên checkout" in res3.stderr

        # 4. Downgrade routes cleanly to nvr-backup.py rollback without changing dirty repo.
        run_upgrade(repo, mock_bin, ["--project-dir", str(runtime), "--version", "v2.9.11"])
        assert "--project-dir" in rollback_log.read_text(encoding="utf-8")
        assert "rollback 2.9.11" in rollback_log.read_text(encoding="utf-8")
        assert (repo / "README.md").read_text(encoding="utf-8") == "local HA1 note\n"

        # 5. Negative post-install verification failures fail cleanly.
        (runtime / "VERSION").write_text("2.9.11\n", encoding="utf-8")
        res_guard = run_upgrade(
            repo, mock_bin, ["--project-dir", str(runtime), "--version", "2.9.12"],
            check=False, extra_env={"MOCK_STORAGE_OK": "false"},
        )
        assert res_guard.returncode != 0 and "Storage Guard" in res_guard.stderr

        (runtime / "VERSION").write_text("2.9.11\n", encoding="utf-8")
        res_mtx = run_upgrade(
            repo, mock_bin, ["--project-dir", str(runtime), "--version", "2.9.12"],
            check=False, extra_env={"MOCK_MTX_CHANGE": "1", "MOCK_MTX_FILE": str(tmp / "mtx-seen")},
        )
        assert res_mtx.returncode != 0 and "MediaMTX StartedAt" in res_mtx.stderr

        (runtime / "VERSION").write_text("2.9.11\n", encoding="utf-8")
        res_snap = run_upgrade(
            repo, mock_bin, ["--project-dir", str(runtime), "--version", "2.9.12"],
            check=False, extra_env={"MOCK_SKIP_SNAP": "1"},
        )
        assert res_snap.returncode != 0 and "Snapshot mới sau cài" in res_snap.stderr

        # 6. Missing tag and invalid version fail cleanly without mutating runtime VERSION.
        (runtime / "VERSION").write_text("2.9.12\n", encoding="utf-8")
        res_bad = run_upgrade(repo, mock_bin, ["--project-dir", str(runtime), "--version", "bad..ver"], check=False)
        assert res_bad.returncode != 0
        res_missing = run_upgrade(repo, mock_bin, ["--project-dir", str(runtime), "--version", "2.9.99"], check=False)
        assert res_missing.returncode != 0
        assert (runtime / "VERSION").read_text(encoding="utf-8").strip() == "2.9.12"

    print("PASS upgrade-version.sh: pull/install, owner preservation, post-install checks, failure detection, downgrade")


if __name__ == "__main__":
    main()
