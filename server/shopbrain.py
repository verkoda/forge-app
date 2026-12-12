#!/usr/bin/env python3
"""SHOP BRAIN single-user, same-origin SQLite API. No third-party dependencies."""
import argparse
import datetime as dt
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from bambu import Monitor

MAX_BODY = 1024 * 1024
ROOT = Path(__file__).resolve().parent.parent
COLLECTIONS = ("tasks", "projects", "prints", "purchases", "events", "inbox")
TOKEN_RE = re.compile(r"[0-9a-f]{64}")

def valid_state(state):
    if not isinstance(state, dict) or state.get("version") != 2:
        return False
    if set(state) - {"version", "focus", "settings", *COLLECTIONS}:
        return False
    if not isinstance(state.get("focus", ""), str):
        return False
    settings = state.get("settings")
    if not isinstance(settings, dict) or set(settings) - {"location", "lat", "lon", "clientId", "calendarIds"}:
        return False
    if not isinstance(settings.get("location", ""), str):
        return False
    for field, limit in (("lat", 90), ("lon", 180)):
        value = settings.get(field)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not -limit <= value <= limit:
            return False
    for key in COLLECTIONS:
        rows = state.get(key)
        if not isinstance(rows, list) or len(rows) > 10000:
            return False
        ids = set()
        for row in rows:
            if not isinstance(row, dict):
                return False
            ident, title = row.get("id"), row.get("title")
            if not isinstance(ident, str) or not 0 < len(ident) <= 256 or ident in ids:
                return False
            if not isinstance(title, str) or not title.strip() or len(title) > 1000:
                return False
            ids.add(ident)
            if any(not isinstance(v, (str, int, float, bool, type(None))) for v in row.values()):
                return False
    return True

def connect(path):
    db = sqlite3.connect(str(path), timeout=10)
    db.execute("PRAGMA busy_timeout=10000")
    db.execute("PRAGMA synchronous=FULL")
    return db

def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with connect(path) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, state TEXT NOT NULL, updated TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS revisions (revision INTEGER PRIMARY KEY, state TEXT NOT NULL, updated TEXT NOT NULL)")
    os.chmod(path, 0o600)

def snapshot(db):
    row = db.execute("SELECT revision,state,updated FROM workspace WHERE id=1").fetchone()
    return {"revision": row[0], "state": json.loads(row[1]), "updated": row[2]} if row else {"revision": 0, "state": None, "updated": None}

def write_state(path, revision, state):
    if type(revision) is not int or revision < 0 or not valid_state(state):
        raise ValueError("Invalid workspace or revision")
    # The calendar bridge key is never part of a workspace.
    state = dict(state)
    state["settings"] = {k:v for k,v in state["settings"].items() if k in ("location","lat","lon")}
    encoded = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(encoded.encode("utf-8")) > MAX_BODY - 4096:
        raise ValueError("Workspace is too large")
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        current = snapshot(db)
        if current["revision"] != revision:
            return False, current
        new = revision + 1
        now = dt.datetime.now(dt.timezone.utc).isoformat()
        db.execute("INSERT INTO workspace VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,state=excluded.state,updated=excluded.updated", (new, encoded, now))
        db.execute("INSERT INTO revisions VALUES(?,?,?)", (new, encoded, now))
        db.execute("DELETE FROM revisions WHERE revision <= ?", (new - 100,))
        return True, {"revision": new, "state": state, "updated": now}

def system_status(path):
    """Read-only operational metrics; unavailable readings are null."""
    out = {"sampled": dt.datetime.now(dt.timezone.utc).isoformat(),
           "cpu_load": None, "cpu_cores": os.cpu_count(), "ram_used_pct": None,
           "ram_available_mib": None, "storage_free_gib": None,
           "storage_used_pct": None, "temperature_c": None,
           "power_flags": None, "revision": None, "database_ok": False}
    try:
        out["cpu_load"] = round(os.getloadavg()[0], 2)
    except (OSError, AttributeError):
        pass
    try:
        fields = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            name, value = line.split(":", 1)
            fields[name] = int(value.split()[0])
        total, available = fields["MemTotal"], fields["MemAvailable"]
        out["ram_used_pct"] = round(100 * (total - available) / total)
        out["ram_available_mib"] = round(available / 1024)
    except (OSError, ValueError, KeyError, ZeroDivisionError):
        pass
    try:
        disk = shutil.disk_usage(path.parent)
        out["storage_free_gib"] = round(disk.free / 1024**3, 1)
        out["storage_used_pct"] = round(100 * disk.used / disk.total)
    except (OSError, ZeroDivisionError):
        pass
    try:
        temp = float(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
        if -20 <= temp <= 130:
            out["temperature_c"] = round(temp, 1)
    except (OSError, ValueError):
        pass
    try:
        command = shutil.which("vcgencmd")
        if command:
            value = subprocess.run([command, "get_throttled"], capture_output=True, text=True, timeout=2, check=True).stdout.strip()
            match = re.fullmatch(r"throttled=0x([0-9a-fA-F]+)", value)
            if match:
                out["power_flags"] = int(match.group(1), 16)
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    try:
        with connect(path) as db:
            row = db.execute("SELECT revision FROM workspace WHERE id=1").fetchone()
        out["revision"] = row[0] if row else 0
        out["database_ok"] = True
    except sqlite3.Error:
        pass
    return out

class Handler(BaseHTTPRequestHandler):
    server_version = "ShopBrain/0.3"
    def setup(self):
        super().setup()
        self.connection.settimeout(15)
    def log_message(self, fmt, *args):
        # Never log paths, tokens, or personal calendar/task data.
        return
    def send_bytes(self, status, payload, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(payload)
    def send_json(self, status, payload):
        self.send_bytes(status, json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8"), "application/json; charset=utf-8")
    def role(self):
        token = self.headers.get("Authorization", "")
        if not token.startswith("Bearer "):
            return ""
        supplied = token[7:]
        if not TOKEN_RE.fullmatch(supplied):
            return ""
        if hmac.compare_digest(supplied, self.server.write_token):
            return "write"
        if hmac.compare_digest(supplied, self.server.read_token):
            return "read"
        return ""
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/health":
            return self.send_json(200, {"service":"shopbrain","api":1})
        if path == "/api/printer":
            if not self.role():
                return self.send_json(401, {"error":"Unauthorized"})
            monitor = getattr(self.server, "printer", None)
            return self.send_json(200, (monitor or Monitor()).snapshot())
        if path == "/api/system":
            if not self.role():
                return self.send_json(401, {"error":"Unauthorized"})
            return self.send_json(200, system_status(self.server.database))
        if path == "/api/workspace":
            if not self.role():
                return self.send_json(401, {"error":"Unauthorized"})
            with connect(self.server.database) as db:
                return self.send_json(200, snapshot(db))
        files = {"/":("index.html","text/html; charset=utf-8"),"/index.html":("index.html","text/html; charset=utf-8"),"/version.json":("version.json","application/json")}
        if path not in files:
            return self.send_json(404, {"error":"Not found"})
        filename, mime = files[path]
        try:
            return self.send_bytes(200, (ROOT / filename).read_bytes(), mime)
        except OSError:
            return self.send_json(503, {"error":"Application files unavailable"})
    def do_PUT(self):
        if urlsplit(self.path).path != "/api/workspace":
            return self.send_json(404, {"error":"Not found"})
        if self.role() != "write":
            return self.send_json(403, {"error":"Write access required"})
        if self.headers.get("Content-Type","").split(";")[0].strip() != "application/json":
            return self.send_json(415, {"error":"JSON required"})
        try:
            size = int(self.headers.get("Content-Length","0"))
            if size <= 0 or size > MAX_BODY:
                return self.send_json(413, {"error":"Invalid request size"})
            body = self.rfile.read(size)
            if len(body) != size:
                raise ValueError("Incomplete body")
            req = json.loads(body)
            if not isinstance(req, dict):
                raise ValueError("Invalid request")
            ok, data = write_state(self.server.database, req.get("revision"), req.get("state"))
            return self.send_json(200 if ok else 409, data)
        except (ValueError, TypeError, UnicodeError, OverflowError):
            return self.send_json(400, {"error":"Invalid workspace"})
        except sqlite3.Error:
            return self.send_json(503, {"error":"Database unavailable"})

def backup(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Do not copy a live WAL database as a plain file.
    if destination.exists():
        raise ValueError("Backup destination already exists")
    with connect(source) as src, sqlite3.connect(destination) as dst:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Backup integrity check failed")
    os.chmod(destination, 0o600)

def main():
    os.umask(0o077)
    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--backup", type=Path)
    args = p.parse_args()
    initialize(args.db)
    if args.backup:
        backup(args.db, args.backup)
        return
    read = os.environ.get("SHOPBRAIN_READ_TOKEN","")
    write = os.environ.get("SHOPBRAIN_WRITE_TOKEN","")
    if not TOKEN_RE.fullmatch(read) or not TOKEN_RE.fullmatch(write) or read == write:
        p.error("Configure distinct 64-character hex read and write tokens")
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    httpd.database, httpd.read_token, httpd.write_token = args.db, read, write
    httpd.printer = Monitor()
    httpd.printer.start()
    try:
        httpd.serve_forever()
    finally:
        httpd.printer.stop()
        httpd.server_close()

if __name__ == "__main__":
    main()
