#!/usr/bin/env python3
"""FORGE Core single-user, same-origin SQLite API. No third-party dependencies."""
import argparse
import datetime as dt
import hmac
import hashlib
import math
import uuid
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
import shutil
import subprocess
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from bambu import Monitor
from product_link import validate_product
import codex_usage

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
        db.execute("CREATE TABLE IF NOT EXISTS capture_receipts (request_id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL)")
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
        return True, persist_workspace(db, revision, state, encoded)

def persist_workspace(db, revision, state, encoded):
    new = revision + 1
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    db.execute("INSERT INTO workspace VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,state=excluded.state,updated=excluded.updated", (new, encoded, now))
    db.execute("INSERT INTO revisions VALUES(?,?,?)", (new, encoded, now))
    db.execute("DELETE FROM revisions WHERE revision <= ?", (new - 100,))
    return {"revision": new, "state": state, "updated": now}

def capture_purchase(path, request):
    """Append one planned purchase atomically; never place an order."""
    if not isinstance(request, dict) or set(request) - {"request_id","title","cost","project","due","notes","retailer","product_url"}:
        raise ValueError("Invalid capture fields")
    rid = request.get("request_id")
    if not isinstance(rid,str) or str(uuid.UUID(rid)) != rid:
        raise ValueError("Canonical UUID required")
    title = request.get("title")
    cost = request.get("cost")
    project = request.get("project","")
    due = request.get("due","")
    notes = request.get("notes","")
    if not isinstance(title,str) or not 0 < len(title.strip()) <= 240:
        raise ValueError("Invalid title")
    if type(cost) not in (int,float) or not math.isfinite(cost) or not 0 <= cost <= 1000000 or round(cost,2) != cost:
        raise ValueError("Invalid USD total estimate")
    if not all(isinstance(v,str) for v in (project,due,notes)) or len(project)>256 or len(notes)>2000:
        raise ValueError("Invalid capture details")
    if due and (not re.fullmatch(r"\d{4}-\d{2}-\d{2}",due) or dt.date.fromisoformat(due).isoformat()!=due):
        raise ValueError("Invalid due date")
    item = {"id":"stray-"+rid,"title":title.strip(),"cost":round(cost,2),
            "project":project,"due":due,"notes":notes,"status":"Need to buy",
            "source":"Stray"}
    retailer,url=request.get("retailer",""),request.get("product_url","")
    validate_product(retailer,url)
    if retailer:
        item["retailer"]=retailer
    if url:
        item["product_url"]=url
    digest = hashlib.sha256(json.dumps(item,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT digest,receipt FROM capture_receipts WHERE request_id=?",(rid,)).fetchone()
        if old:
            if not hmac.compare_digest(digest,old[0]):
                return 409, {"error":"Request ID already used for different details"}
            return 200, {**json.loads(old[1]),"duplicate":True}
        current = snapshot(db)
        state = current["state"]
        if state is None:
            return 409, {"error":"Initialize workspace first"}
        if project and not any(p["id"]==project and p.get("status")!="Done" for p in state["projects"]):
            return 409, {"error":"Unknown or closed project"}
        if any(p["id"]==item["id"] for p in state["purchases"]):
            return 409, {"error":"Purchase ID already exists"}
        state["purchases"].append(item)
        if not valid_state(state):
            raise ValueError("Workspace limit reached")
        encoded=json.dumps(state,ensure_ascii=False,separators=(",",":"),allow_nan=False)
        if len(encoded.encode("utf-8")) > MAX_BODY-4096:
            raise ValueError("Workspace limit reached")
        saved=persist_workspace(db,current["revision"],state,encoded)
        receipt={"request_id":rid,"purchase_id":item["id"],"title":item["title"],
                 "cost":item["cost"],"status":item["status"],"revision":saved["revision"]}
        db.execute("INSERT INTO capture_receipts VALUES(?,?,?)",(rid,digest,json.dumps(receipt,ensure_ascii=False)))
        return 201, {**receipt,"duplicate":False}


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

# Ephemeral device transfer: one active, single-use ticket per server.
# No credentials or tickets are persisted in SQLite, backups or logs.
PAIR_LOCK = threading.Lock()
PAIR_TTL = 600
PAIR_RE = re.compile(r"[0-9a-f]{32}")

def active_pair(server):
    session = getattr(server, "device_pair", None)
    if session and session["expires"] <= time.monotonic():
        server.device_pair = None
        return None
    return session

def valid_pair_bridge(value):
    if value is None:
        return True
    return (isinstance(value, dict) and set(value) == {"url", "key"}
            and isinstance(value["url"], str)
            and bool(re.fullmatch(r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec", value["url"]))
            and isinstance(value["key"], str) and bool(TOKEN_RE.fullmatch(value["key"])))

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
    def capture_authorized(self):
        expected = getattr(self.server, "capture_token", "")
        supplied = self.headers.get("Authorization","")
        return bool(expected and TOKEN_RE.fullmatch(expected) and re.fullmatch(r"Bearer [0-9a-f]{64}",supplied) and hmac.compare_digest(supplied,"Bearer "+expected))
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/pair/status":
            if not self.role():
                return self.send_json(401, {"error":"Unauthorized"})
            with PAIR_LOCK:
                session = active_pair(self.server)
                result = {"active":False}
                # Remote tickets are returned only to the authorized initiating request.
                # Even a write-capable wall display must never publish a private code.
                if session and not session.get("remote", False):
                    result = {"active":True,"code":session["code"],"remaining":max(0, math.ceil(session["expires"]-time.monotonic()))}
            return self.send_json(200, result)
        if path == "/api/capture/projects":
            if not self.capture_authorized():
                return self.send_json(401, {"error":"Unauthorized"})
            try:
                with connect(self.server.database) as db:
                    state = snapshot(db)["state"]
                    projects = [{"id":p["id"],"title":p["title"]} for p in state["projects"] if p.get("status")!="Done"] if state else []
                    return self.send_json(200, {"initialized":state is not None,"projects":projects})
            except sqlite3.Error:
                return self.send_json(503, {"error":"Database unavailable"})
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
            status = system_status(self.server.database)
            try:
                with open("/var/lib/forge-link/status.json",encoding="utf-8",
                          opener=lambda path,flags:os.open(path,flags|os.O_NOFOLLOW|os.O_NONBLOCK)) as source:
                    status["link"] = json.loads(source.read(16384))
            except (OSError, ValueError, RecursionError):
                status["link"] = None
            status["codex"] = codex_usage.load(self.server.database)
            return self.send_json(200, status)
        if path == "/api/workspace":
            if not self.role():
                return self.send_json(401, {"error":"Unauthorized"})
            with connect(self.server.database) as db:
                return self.send_json(200, snapshot(db))
        files = {"/":("index.html","text/html; charset=utf-8"),"/desktop/":("index.html","text/html; charset=utf-8"),"/desktop":("index.html","text/html; charset=utf-8"),"/forge-desktop.webmanifest":("forge-desktop.webmanifest","application/manifest+json"),"/index.html":("index.html","text/html; charset=utf-8"),"/version.json":("version.json","application/json"),"/forge-sw.js":("forge-sw.js","text/javascript; charset=utf-8"),"/forge-walnut-hd-v1.webp":("forge-walnut-hd-v1.webp","image/webp"),"/forge-icon.svg":("forge-icon.svg","image/svg+xml"),"/forge-icon-180.png":("forge-icon-180.png","image/png"),"/forge-icon-192.png":("forge-icon-192.png","image/png"),"/forge-icon-512.png":("forge-icon-512.png","image/png"),"/forge.webmanifest":("forge.webmanifest","application/manifest+json"),"/vendor/jsQR.js":("vendor/jsQR.js","text/javascript; charset=utf-8"),"/vendor/qrcode.js":("vendor/qrcode.js","text/javascript; charset=utf-8")}
        if path not in files:
            return self.send_json(404, {"error":"Not found"})
        filename, mime = files[path]
        try:
            return self.send_bytes(200, (ROOT / filename).read_bytes(), mime)
        except OSError:
            return self.send_json(503, {"error":"Application files unavailable"})
    def pair_post(self, path):
        if path != "/api/pair/redeem" and self.role() != "write":
            return self.send_json(403, {"error":"Write access required"})
        if self.headers.get_content_type() != "application/json":
            return self.send_json(415, {"error":"JSON required"})
        try:
            size = int(self.headers.get("Content-Length","0"))
            if not 0 < size <= 4096:
                return self.send_json(413, {"error":"Invalid request size"})
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete request")
            req = json.loads(raw)
            if not isinstance(req, dict):
                raise ValueError("Invalid request")
        except (ValueError, TypeError, UnicodeError, RecursionError):
            return self.send_json(400, {"error":"Invalid pairing request"})
        with PAIR_LOCK:
            session = active_pair(self.server)
            if path == "/api/pair/start-remote":
                if req:
                    return self.send_json(400, {"error":"Invalid remote pairing request"})
                code = secrets.token_hex(16)
                self.server.device_pair = {"code":code, "expires":time.monotonic()+PAIR_TTL, "bridge":None, "remote":True}
                return self.send_json(200, {"ok":True,"code":code,"remaining":PAIR_TTL})
            if path == "/api/pair/start":
                if set(req) != {"bridge"} or not valid_pair_bridge(req["bridge"]):
                    return self.send_json(400, {"error":"Invalid calendar connection"})
                self.server.device_pair = {"code":secrets.token_hex(16), "expires":time.monotonic()+PAIR_TTL, "bridge":req["bridge"]}
                return self.send_json(200, {"ok":True,"remaining":PAIR_TTL})
            if path == "/api/pair/cancel":
                self.server.device_pair = None
                return self.send_json(200, {"ok":True})
            code = req.get("code")
            if (set(req) != {"code"} or not isinstance(code,str) or not PAIR_RE.fullmatch(code)
                    or not session or not hmac.compare_digest(code, session["code"])):
                return self.send_json(403, {"error":"Code invalid, expired or already used"})
            self.server.device_pair = None
            return self.send_json(200, {"token":self.server.write_token, "bridge":session["bridge"]})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path in ("/api/pair/start","/api/pair/start-remote","/api/pair/cancel","/api/pair/redeem"):
            return self.pair_post(path)
        if urlsplit(self.path).path == "/api/system/codex":
            auth = self.headers.get("Authorization", "")
            expected = "Bearer " + codex_usage.upload_key(self.server.write_token)
            if not auth.isascii() or not hmac.compare_digest(auth, expected):
                return self.send_json(401, {"error":"Unauthorized"})
            if self.headers.get_content_type() != "application/json":
                return self.send_json(415, {"error":"JSON required"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    return self.send_json(413, {"error":"Invalid request size"})
                codex_usage.save(self.server.database, json.loads(self.rfile.read(size)))
                return self.send_json(200, {"ok":True})
            except (ValueError, TypeError, RecursionError):
                return self.send_json(400, {"error":"Invalid usage"})
            except OSError:
                return self.send_json(503, {"error":"Usage unavailable"})
        if urlsplit(self.path).path != "/api/capture/purchases":
            return self.send_json(404, {"error":"Not found"})
        if not self.capture_authorized():
            return self.send_json(401, {"error":"Unauthorized"})
        if self.headers.get("Content-Type","").split(";")[0].strip() != "application/json":
            return self.send_json(415, {"error":"JSON required"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=16384:
                return self.send_json(413, {"error":"Invalid request size"})
            raw=self.rfile.read(size)
            if len(raw)!=size:
                raise ValueError("Incomplete request")
            status, receipt=capture_purchase(self.server.database,json.loads(raw))
            return self.send_json(status,receipt)
        except (ValueError,TypeError,AttributeError,OverflowError,UnicodeError):
            return self.send_json(400, {"error":"Invalid capture"})
        except sqlite3.Error:
            return self.send_json(503, {"error":"Database unavailable"})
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
    capture = os.environ.get("SHOPBRAIN_CAPTURE_TOKEN","")
    if capture and (not TOKEN_RE.fullmatch(capture) or capture in (read,write)):
        p.error("Capture token must be distinct 64-character hex")
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    httpd.capture_token = capture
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
