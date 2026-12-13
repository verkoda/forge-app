"""Run locally on the signed-in Mac. Uses the read-only Codex app-server RPC."""
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
from urllib.request import build_opener, HTTPRedirectHandler, Request

from codex_usage import summary


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def timeout(*_):
    raise TimeoutError()


def read_windows(executable):
    proc = subprocess.Popen([executable, "app-server"], text=True, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(25)
    try:
        for msg in (dict(id=1, method="initialize", params={"clientInfo": {"name": "shopbrain_usage", "version": "1"}}),
                    dict(method="initialized"), dict(id=2, method="account/rateLimits/read")):
            print(json.dumps(msg), file=proc.stdin, flush=True)
            if "id" not in msg:
                continue
            for line in proc.stdout:
                response = json.loads(line)
                if response.get("id") == msg["id"]:
                    if "error" in response:
                        raise RuntimeError()
                    if msg["id"] == 2:
                        return summary(response["result"])
                    break
            else:
                raise RuntimeError()
    finally:
        signal.alarm(0)
        proc.stdin.close()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()


def main():
    cfg = Path.home()/".config/shopbrain/usage.json"
    if cfg.is_symlink() or cfg.stat().st_mode & 0o077:
        raise PermissionError()
    settings = json.loads(cfg.read_text())
    if not re.fullmatch(r"https://[a-z0-9-]+\.[a-z0-9-]+\.ts\.net", settings["origin"]):
        raise ValueError()
    data = read_windows(settings["codex"])
    req = Request(settings["origin"] + "/api/system/codex", data=json.dumps(data).encode(),
                  headers={"Authorization": "Bearer "+settings["key"], "Content-Type": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Usage update failed:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
