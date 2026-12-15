import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from shopbrain import Handler, initialize, connect, snapshot, write_state, backup

READ = "a" * 64
WRITE = "b" * 64

def sample():
    return {"version":2,"focus":"","tasks":[{"id":"t1","title":"Test task","done":False}],
            "projects":[],"prints":[],"purchases":[],"events":[],"inbox":[],
            "settings":{"location":"Garage","lat":35.0,"lon":-92.0}}

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "workspace.sqlite3"
        initialize(self.path)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.database = self.path
        self.server.read_token, self.server.write_token = READ, WRITE
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:" + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def request(self, path="/api/workspace", token=None, body=None):
        headers = {}
        if token:
            headers["Authorization"] = "Bearer " + token
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = Request(self.base + path, data=data, headers=headers, method="PUT" if body is not None else "GET")
        try:
            response = urlopen(req, timeout=3)
        except HTTPError as err:
            response = err
        with response as r:
            return r.status, json.loads(r.read())

    def test_read_and_write_roles(self):
        self.assertEqual(self.request()[0], 401)
        self.assertEqual(self.request(token="x"*64)[0], 401)
        self.assertEqual(self.request(token=READ)[1]["revision"], 0)
        req = {"revision":0,"state":sample()}
        self.assertEqual(self.request(token=READ, body=req)[0], 403)
        status, body = self.request(token=WRITE, body=req)
        self.assertEqual((status,body["revision"]),(200,1))
        self.assertEqual(self.request(token=READ)[1]["state"]["tasks"][0]["title"],"Test task")

    def test_conflict_does_not_overwrite(self):
        self.assertTrue(write_state(self.path,0,sample())[0])
        a = sample()
        a["tasks"][0]["title"] = "Saved first"
        self.assertEqual(self.request(token=WRITE,body={"revision":1,"state":a})[0],200)
        b = sample()
        b["tasks"][0]["title"] = "Stale edit"
        status, body = self.request(token=WRITE,body={"revision":1,"state":b})
        self.assertEqual(status,409)
        self.assertEqual(body["state"]["tasks"][0]["title"],"Saved first")
        self.assertEqual(self.request(token=READ)[1]["revision"],2)

    def test_invalid_data(self):
        s = sample()
        s["settings"]["calendarKey"] = "never sync keys"
        self.assertEqual(self.request(token=WRITE,body={"revision":0,"state":s})[0],400)
        s = sample()
        s["tasks"].append(copy.deepcopy(s["tasks"][0]))
        self.assertEqual(self.request(token=WRITE,body={"revision":0,"state":s})[0],400)
        self.assertEqual(self.request(token=READ)[1]["revision"],0)

    def test_quest_mission_fields_preserved_in_version_two_workspace(self):
        state = sample()
        state["projects"] = [{"id":"quest1","title":"Quest","status":"In work",
                              "missions":json.dumps([{"id":"mission1","title":"Mission"}])}]
        state["tasks"][0].update({"project":"quest1","mission":"mission1"})
        state["tasks"].append({"id":"old","title":"Legacy linked task","project":"quest1","done":True})
        state["tasks"].append({"id":"loose","title":"Loose end","project":"","notes":"Keep this","done":False})
        status, saved = self.request(token=WRITE, body={"revision":0,"state":state})
        self.assertEqual(status,200)
        self.assertEqual(saved["state"],state)
        self.assertEqual(self.request(token=READ)[1]["state"],state)
        changed = copy.deepcopy(state)
        changed["tasks"][0]["done"] = True
        self.assertEqual(self.request(token=WRITE,body={"revision":1,"state":changed})[0],200)
        self.assertEqual(self.request(token=WRITE,body={"revision":1,"state":state})[0],409)
        self.assertEqual(self.request(token=READ)[1]["state"],changed)

    def test_persistence_and_backup(self):
        write_state(self.path,0,sample())
        initialize(self.path)
        with connect(self.path) as db:
            self.assertEqual(snapshot(db)["revision"],1)
        dest=Path(self.tmp.name)/"backup.sqlite3"
        backup(self.path,dest)
        with connect(dest) as db:
            self.assertEqual(snapshot(db)["state"],sample())

    def test_system_status_requires_authentication(self):
        self.assertEqual(self.request("/api/system")[0], 401)
        status, metrics = self.request("/api/system", token=READ)
        self.assertEqual(status, 200)
        self.assertTrue(metrics["database_ok"])
        self.assertEqual(metrics["revision"], 0)
        self.assertIn("sampled", metrics)
        self.assertIn("power_flags", metrics)
        self.assertNotIn("state", metrics)
        self.assertNotIn("token", metrics)
        self.assertEqual(self.request("/api/system", token=WRITE)[0], 200)

    def test_printer_status_requires_authentication(self):
        self.assertEqual(self.request("/api/printer")[0], 401)
        status, payload = self.request("/api/printer", token=READ)
        self.assertEqual(status, 200)
        self.assertEqual(payload["connection"], "not_configured")
        self.assertFalse(payload["fresh"])

    def pair_request(self, path, body, token=None):
        headers = {"Content-Type":"application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        try:
            r = urlopen(Request(self.base + path, data=json.dumps(body).encode(), headers=headers, method="POST"), timeout=3)
        except HTTPError as e:
            r = e
        with r:
            return r.status, json.load(r)

    def test_device_pair_single_use_and_permissions(self):
        bridge = {"url":"https://script.google.com/macros/s/test/exec","key":"c"*64}
        self.assertEqual(self.pair_request("/api/pair/start", {"bridge":bridge}, READ)[0],403)
        self.assertEqual(self.pair_request("/api/pair/start", {"bridge":bridge}, WRITE)[0],200)
        self.assertEqual(self.request("/api/pair/status")[0],401)
        status = self.request("/api/pair/status",READ)[1]
        self.assertTrue(status["active"])
        self.assertNotIn("bridge",status)
        self.assertNotIn("token",status)
        code = status["code"]
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":"0"*32})[0],403)
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":code}),(200,{"token":WRITE,"bridge":bridge}))
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":code})[0],403)
        self.assertFalse(self.request("/api/pair/status",READ)[1]["active"])

    def test_device_pair_expiry_cancel_and_replacement(self):
        self.assertEqual(self.pair_request("/api/pair/start", {"bridge":None}, WRITE)[0],200)
        first = self.request("/api/pair/status",READ)[1]["code"]
        self.assertEqual(self.pair_request("/api/pair/start", {"bridge":None}, WRITE)[0],200)
        second = self.request("/api/pair/status",READ)[1]["code"]
        self.assertNotEqual(first,second)
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":first})[0],403)
        self.server.device_pair["expires"] = -1
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":second})[0],403)
        self.assertEqual(self.pair_request("/api/pair/start", {"bridge":None}, WRITE)[0],200)
        self.assertEqual(self.pair_request("/api/pair/cancel", {}, READ)[0],403)
        self.assertEqual(self.pair_request("/api/pair/cancel", {}, WRITE)[0],200)
        self.assertFalse(self.request("/api/pair/status",READ)[1]["active"])

    def test_remote_pair_is_private_single_use_and_preserves_existing_access(self):
        self.assertEqual(self.request(token=WRITE, body={"revision":0,"state":sample()})[0],200)
        path = "/api/pair/start-remote"
        self.assertEqual(self.pair_request(path, {})[0],403)
        self.assertEqual(self.pair_request(path, {}, READ)[0],403)
        self.assertEqual(self.pair_request(path, {"unexpected":True}, WRITE)[0],400)
        status, ticket = self.pair_request(path, {}, WRITE)
        self.assertEqual(status,200)
        self.assertEqual(ticket["remaining"],600)
        self.assertNotIn("token",ticket)
        self.assertRegex(ticket["code"],r"^[0-9a-f]{32}$")
        self.assertEqual(self.request("/api/pair/status",READ),(200,{"active":False}))
        self.assertEqual(self.request("/api/pair/status",WRITE),(200,{"active":False}))
        self.assertEqual(self.request("/api/pair/status")[0],401)
        self.assertEqual(self.request(token=WRITE)[1]["revision"],1)
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":"0"*32})[0],403)
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":ticket["code"]}),(200,{"token":WRITE,"bridge":None}))
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":ticket["code"]})[0],403)
        self.assertEqual(self.request(token=WRITE)[1]["state"],sample())

    def test_remote_pair_expiration_replacement_and_cancel(self):
        path = "/api/pair/start-remote"
        first = self.pair_request(path, {}, WRITE)[1]["code"]
        self.assertEqual(self.pair_request("/api/pair/start", {"bridge":None}, WRITE)[0],200)
        tv = self.request("/api/pair/status",READ)[1]["code"]
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":first})[0],403)
        second = self.pair_request(path, {}, WRITE)[1]["code"]
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":tv})[0],403)
        self.server.device_pair["expires"] = -1
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":second})[0],403)
        third = self.pair_request(path, {}, WRITE)[1]["code"]
        self.assertEqual(self.pair_request("/api/pair/cancel", {}, READ)[0],403)
        self.assertEqual(self.pair_request("/api/pair/cancel", {}, WRITE)[0],200)
        self.assertEqual(self.pair_request("/api/pair/redeem", {"code":third})[0],403)
        self.assertEqual(self.request(token=WRITE)[0],200)

    def test_forge_icons_and_manifest(self):
        for size in (180, 192, 512):
            with urlopen(self.base + "/forge-icon-" + str(size) + ".png", timeout=3) as r:
                self.assertEqual(r.headers.get_content_type(), "image/png")
                data = r.read()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(int.from_bytes(data[16:20], "big"), size)
                self.assertEqual(int.from_bytes(data[20:24], "big"), size)
        with urlopen(self.base + "/forge-icon.svg", timeout=3) as r:
            self.assertEqual(r.headers.get_content_type(), "image/svg+xml")
        with urlopen(self.base + "/forge.webmanifest", timeout=3) as r:
            self.assertEqual(r.headers.get_content_type(), "application/manifest+json")
            self.assertEqual(json.load(r)["start_url"], "/?view=companion")

    def test_desktop_install_route(self):
        with urlopen(self.base + "/desktop/", timeout=3) as r:
            self.assertEqual(r.headers.get_content_type(), "text/html")
            html = r.read().decode()
            self.assertIn("FORGE Desktop", html)
            self.assertIn("/forge-desktop.webmanifest", html)
        with urlopen(self.base + "/forge-desktop.webmanifest", timeout=3) as r:
            self.assertEqual(r.headers.get_content_type(), "application/manifest+json")
            manifest = json.load(r)
            self.assertEqual(manifest["name"], "FORGE Desktop")
            self.assertEqual(manifest["id"], "/desktop/")
            self.assertEqual(manifest["start_url"], "/desktop/")
            self.assertEqual(manifest["scope"], "/desktop/")
        with urlopen(self.base + "/forge.webmanifest", timeout=3) as r:
            self.assertEqual(json.load(r)["id"], "/?view=companion")

    def test_public_shell_worker_and_live_api_cache_policy(self):
        with urlopen(self.base + "/forge-sw.js", timeout=3) as r:
            self.assertEqual(r.headers.get_content_type(), "text/javascript")
            self.assertEqual(r.headers.get("Cache-Control"), "no-store")
            self.assertIn(b"forge-public-shell-v1", r.read())
        for path in ("/version.json", "/?view=companion", "/forge-icon-192.png?v=0.7.9"):
            with urlopen(self.base + path, timeout=3) as r:
                self.assertEqual(r.headers.get("Cache-Control"), "no-store")
        for path in ("/api/workspace", "/api/printer", "/api/pair/status"):
            with urlopen(Request(self.base + path, headers={"Authorization":"Bearer " + WRITE}), timeout=3) as r:
                self.assertEqual(r.headers.get("Cache-Control"), "no-store")

    def test_hd_walnut_public_asset(self):
        with urlopen(self.base + "/forge-walnut-hd-v1.webp", timeout=3) as r:
            self.assertEqual(r.headers.get_content_type(), "image/webp")
            self.assertEqual(r.headers.get("Cache-Control"), "no-store")
            data = r.read()
            self.assertEqual(data[:4], b"RIFF")
            self.assertEqual(data[8:12], b"WEBP")
            self.assertLess(len(data), 200000)
            self.assertGreater(len(data), 100000)

    def test_private_files_not_served(self):
        self.assertEqual(self.request("/server/shopbrain.py")[0],404)
        self.assertEqual(self.request("/.git/config")[0],404)
        self.assertEqual(self.request("/workspace.sqlite3")[0],404)

if __name__ == "__main__":
    unittest.main()
