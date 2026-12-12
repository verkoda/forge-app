#!/usr/bin/env python3
"""Trusted, version-gated SHOP BRAIN release installer. Run via systemd as root."""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import time
from urllib.request import Request, urlopen

BASE = Path("/opt/shopbrain")
RELEASES = BASE / "releases"
CURRENT = BASE / "current"
MIRROR = BASE / "repository.git"
JOURNAL = BASE / "pending-deploy.json"
REJECTED = BASE / "rejected-commit"
BRANCH = "pi-server-v0.3"
SERVICE = "shopbrain.service"
ORIGIN = "http://127.0.0.1:8765"
SHA = re.compile(r"[0-9a-f]{40,64}")

def run(args, timeout=120, **kwargs):
    return subprocess.run(args, check=True, timeout=timeout, **kwargs)

def version(path):
    raw = json.loads((path / "version.json").read_text())["version"]
    if not isinstance(raw, str) or not re.fullmatch(r"\d+\.\d+\.\d+", raw):
        raise ValueError("Invalid release version")
    return tuple(map(int, raw.split(".")))

def checked_release(path):
    path = path.resolve(strict=True)
    if path.parent != RELEASES.resolve() or not path.is_dir():
        raise ValueError("Release outside approved directory")
    return path

def durable_replace(path, content):
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp, path)
    sync_dir(path.parent)

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def activate(path):
    path = checked_release(path)
    temp = BASE / ".current-next"
    temp.unlink(missing_ok=True)
    temp.symlink_to(path, target_is_directory=True)
    os.replace(temp, CURRENT)
    sync_dir(BASE)

def health(expected):
    token = os.environ.get("SHOPBRAIN_READ_TOKEN", "")
    if not re.fullmatch(r"[0-9a-f]{64}", token):
        raise RuntimeError("Read token unavailable")
    for _ in range(20):
        try:
            def get(path, auth=False):
                headers = {"Authorization": "Bearer " + token} if auth else {}
                with urlopen(Request(ORIGIN + path, headers=headers), timeout=2) as response:
                    return json.load(response)
            if (get("/api/health").get("service") == "shopbrain"
                and tuple(map(int,get("/version.json")["version"].split("."))) == expected
                and type(get("/api/workspace", True).get("revision")) is int):
                return True
        except Exception:
            pass
        time.sleep(1)
    return False

def restart():
    run(["systemctl", "restart", SERVICE], timeout=45)

def clear_journal():
    JOURNAL.unlink(missing_ok=True)
    sync_dir(BASE)

def rollback():
    info = json.loads(JOURNAL.read_text())
    old = checked_release(Path(info["previous"]))
    failed = info["candidate"]
    if not SHA.fullmatch(failed):
        raise ValueError("Invalid pending commit")
    activate(old)
    restart()
    if not health(version(old)):
        raise RuntimeError("Rollback health check failed; operator intervention required")
    durable_replace(REJECTED, failed + "\n")
    clear_journal()
    print("Previous release restored; candidate quarantined", flush=True)

def fetch_candidate():
    # The mirror's origin must be configured locally using a read-only credential.
    # Do not print git output, which may contain connection details.
    run(["git","--git-dir",str(MIRROR),"fetch","--no-tags","origin",
         "refs/heads/" + BRANCH + ":refs/shopbrain/approved"], timeout=90,
         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
         env={**os.environ,"GIT_TERMINAL_PROMPT":"0","GIT_CONFIG_NOSYSTEM":"1"})
    sha = run(["git","--git-dir",str(MIRROR),"rev-parse","refs/shopbrain/approved^{commit}"],
              capture_output=True,text=True).stdout.strip()
    if not SHA.fullmatch(sha):
        raise ValueError("Invalid candidate commit")
    return sha

def extract_candidate(sha):
    dest = RELEASES / sha
    if dest.exists():
        if dest.is_symlink() or not dest.is_dir():
            raise ValueError("Unsafe existing candidate directory")
        # Never remove the running release.
        if CURRENT.resolve() == dest.resolve():
            return dest
        shutil.rmtree(dest)
    temp = RELEASES / (".stage-" + sha)
    if temp.exists():
        shutil.rmtree(temp)
    temp.mkdir(mode=0o755)
    archive = BASE / ".candidate.tar"
    try:
        with archive.open("wb") as file:
            run(["git","--git-dir",str(MIRROR),"archive","--format=tar",sha],stdout=file)
        with tarfile.open(archive) as tar:
            for member in tar.getmembers():
                if not (member.isfile() or member.isdir()):
                    raise ValueError("Release archive contains unsupported file type")
            tar.extractall(temp, filter="data")
        # Root owns the release; service user can read but cannot modify it.
        for directory, dirs, files in os.walk(temp):
            os.chmod(directory, 0o755)
            for name in files:
                os.chmod(Path(directory) / name, 0o644)
        os.rename(temp, dest)
        sync_dir(RELEASES)
        return dest
    finally:
        archive.unlink(missing_ok=True)
        if temp.exists():
            shutil.rmtree(temp)

def validate(candidate):
    expected = ".".join(map(str, version(candidate)))
    html = (candidate / "index.html").read_text()
    if "const APP_VERSION='" + expected + "';" not in html:
        raise ValueError("Browser and release versions disagree")
    # Execute repository code only as the service user, with no secrets inherited.
    run(["runuser","-u","shopbrain","--","env","-i","PATH=/usr/bin:/bin",
         "PYTHONDONTWRITEBYTECODE=1","/usr/bin/python3","-m","unittest",
         "discover","-s","server","-v"],cwd=candidate,timeout=90)

def deploy():
    if not CURRENT.is_symlink():
        raise RuntimeError("Initial production release must be installed as current symlink")
    previous = checked_release(CURRENT)
    if JOURNAL.exists():
        rollback()
        return
    sha = fetch_candidate()
    if REJECTED.exists() and REJECTED.read_text().strip() == sha:
        return
    if previous.name == sha:
        return
    candidate = extract_candidate(sha)
    try:
        if version(candidate) <= version(previous):
            return
        validate(candidate)
    except Exception:
        durable_replace(REJECTED, sha + "\n")
        raise
    # Only code is rolled back. Releases must remain database-schema compatible.
    durable_replace(JOURNAL,json.dumps({"previous":str(previous),"candidate":sha})+"\n")
    try:
        activate(candidate)
        restart()
        if not health(version(candidate)):
            raise RuntimeError("Candidate health check failed")
    except Exception:
        rollback()
        raise
    clear_journal()
    REJECTED.unlink(missing_ok=True)
    print("SHOP BRAIN updated to " + ".".join(map(str,version(candidate))),flush=True)

def main():
    if os.geteuid() != 0:
        raise SystemExit("Updater must run as root")
    os.umask(0o077)
    with (BASE / ".deploy.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        deploy()

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Avoid leaking command arguments or credentials.
        print("Deployment failed: " + type(exc).__name__,file=sys.stderr)
        sys.exit(1)
