"""Pi-native usage publisher. Install as /usr/local/bin/forge-usage.py."""
import json
import sys
from pathlib import Path
from urllib.request import Request, build_opener

sys.path.insert(0, "/opt/shopbrain/current/server")

from publish_usage import read_windows, NoRedirect

cfg = Path.home() / ".config/shopbrain/usage.json"

if cfg.is_symlink() or cfg.stat().st_mode & 0o077:
    raise PermissionError("Unsafe configuration")

settings = json.loads(cfg.read_text())
data = read_windows(settings["codex"])

req = Request(
    "http://127.0.0.1:8765/api/system/codex",
    data=json.dumps(data).encode(),
    headers={
        "Authorization": "Bearer " + settings["key"],
        "Content-Type": "application/json"
    }
)

with build_opener(NoRedirect()).open(
    req, timeout=15
) as response:
    if response.status != 200:
        raise RuntimeError("Upload failed")

print("FORGE Codex usage updated successfully.")
