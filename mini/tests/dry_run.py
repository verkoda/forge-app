"""Exercise the actual shell scripts using local temporary directories and no network."""

import tempfile, os, subprocess, shutil, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
    home = Path(d)
    repo = home / "mini"
    repo.mkdir()
    for source in ROOT.glob("*"):
        if source.is_file() and source.suffix in (".py", ".sh", ".service"):
            shutil.copy(source, repo)
    shutil.copytree(ROOT / "src", repo / "src")
    build = repo / ".pio/build/cyd"
    build.mkdir(parents=True)
    binary = build / "firmware.bin"
    binary.write_bytes(b"\xe9" + bytes(1024))
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    tools = home / "tools"
    tools.mkdir()
    for name, commands in {
        "ssh": 'shift 3; cd "$HOME"; if [ "$#" -eq 1 ]; then bash -c "$1"; else "$@"; fi',
        "scp": 'shift 3; dest="$2"; cp "$1" "$HOME/${dest#*:}"',
        "pio": 'test "$1" = run',
        "flock": "exit 0",
        "systemctl": "exit 0",
        "sha256sum": 'exec shasum -a 256 "$@"',
        "stat": "echo 1",
    }.items():
        script = tools / name
        script.write_text("#!/bin/bash\nset -eu\n" + commands + "\n")
        script.chmod(0o700)
    # Test publisher independently. Renderer deployment is never invoked here.
    live = home / ".local/share/forge-mini"
    live.mkdir(parents=True)
    (live / "screens.py").write_text("# fixture")
    (live / "release").write_text("301")
    import time

    (live / "last-frame.txt").write_text(f"{int(time.time())} 301 frame\n")

    def run(*args):
        return subprocess.run(
            ["bash", "publish.sh", *args],
            cwd=repo,
            env={
                "HOME": d,
                "MINI_PI": "fixture",
                "PATH": str(tools) + ":/usr/bin:/bin",
            },
        ).returncode

    assert run("--offer", "302", "mismatch") != 0
    assert (live / "release").read_text() == "301"
    assert run("--offer", "302", digest) == 0
    assert (live / "release").read_text().strip() == "302"
    assert (live / "firmware-302.bin").read_bytes() == binary.read_bytes()
    assert run("--offer", "302", digest) != 0
    assert run("--withdraw") == 0 and not (live / "release").exists()
    print("Local-only OTA digest, offer, replay and withdrawal checks passed")
