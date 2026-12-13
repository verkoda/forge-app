import os, ssl, socket, secrets, tempfile, threading, contextlib, unittest, json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from PIL import Image, ImageDraw
import bridge, mini, screens

NOW = datetime(2026, 12, 13, 16, 20)
STATE = dict(
    projects=[
        dict(
            id="q",
            title="Workbench",
            hyperfixation=True,
            missions='[{"id":"m","title":"Mount the shelf"}]',
        )
    ],
    tasks=[
        dict(id="first", title="Mark the pilot holes", project="q", mission="m"),
        dict(id="bad", title="Unknown mission", project="q", mission="missing"),
        dict(id="done", title="Finished", done=True),
        dict(id="o", title="Orphan", stage="Later", project="missing"),
        *[
            dict(id=str(i), title=title, stage="Now")
            for i, title in enumerate(
                [
                    "Label bins",
                    "Charge batteries",
                    "Order more filament",
                    "Measure the workbench",
                    "Sort fasteners",
                ]
            )
        ],
    ],
)
SYSTEM = dict(
    database_ok=True,
    temperature_c=48.3,
    codex=dict(
        sampled=NOW.timestamp(),
        windows={
            "fiveHour": dict(remaining=25, reset=NOW.timestamp() + 7200),
            "weekly": dict(remaining=9, reset=NOW.timestamp() + 172800),
        },
    ),
)
PRINTER = dict(
    fresh=True,
    state="RUNNING",
    progress=47,
    remaining_min=43,
    layer=21,
    total_layers=83,
)


def sample(page, offset=0):
    return screens.render_page(page, offset, STATE, SYSTEM, PRINTER, NOW)


class Pages(unittest.TestCase):
    def test_pages(self):
        before = deepcopy(STATE)
        for page in screens.PAGES:
            img, index, count = sample(page)
            self.assertEqual(img.size, (320, 240))
            self.assertEqual(len(img.crop((0, 202, 320, 240)).getcolors()), 1)
            self.assertEqual(index, 0)
            self.assertEqual(count, 2 if page == "loose" else 1)
        self.assertEqual(STATE, before)

    def test_lists(self):
        self.assertEqual(
            [t["id"] for t in screens.open_loose(STATE)], ["0", "1", "2", "3", "4", "o"]
        )
        self.assertEqual(sample("loose", 97)[1:], (1, 2))
        self.assertEqual(screens.mission(STATE)[0], "Mount the shelf")
        name, tasks = screens.mission(dict(STATE, focus="bad"))
        self.assertEqual((name, [t["id"] for t in tasks]), ("Unsorted tasks", ["bad"]))
        for size in (0, 1, 4, 5, 100):
            state = dict(
                projects=[],
                tasks=[dict(id=str(i), title="Very long " * 100) for i in range(size)],
            )
            for page in ("loose", "overview", "quest"):
                img, index, pages = screens.render_page(page, 99, state, {}, {}, NOW)
                if page == "loose":
                    self.assertEqual(pages, max(1, (size + 3) // 4))
                self.assertEqual(index, pages - 1)
                self.assertEqual(len(img.crop((0, 202, 320, 240)).getcolors()), 1)

    def test_freshness(self):
        self.assertEqual(
            screens.printer_data(PRINTER, NOW)[1:4], ("47%", "17:03", "21 / 83")
        )
        self.assertEqual(
            screens.printer_data(dict(PRINTER, fresh=False), NOW)[0], "Unavailable"
        )
        self.assertEqual(
            screens.reset_info(SYSTEM["codex"], "fiveHour", NOW),
            (25, "18:20", screens.AMBER),
        )
        self.assertEqual(
            screens.reset_info(SYSTEM["codex"], "weekly", NOW)[2], screens.CORAL
        )
        for key in ("weekly", "fiveHour"):
            for v in (None, {}, dict(SYSTEM["codex"], sampled=0)):
                self.assertIsNone(screens.reset_info(v, key, NOW)[0])
        with patch("screens.fetch", side_effect=OSError):
            for name in screens.PAGES:
                self.assertTrue(screens.snapshot_page(name, 0)[0].info["offline"])

    def test_read_only(self):
        with patch("mini.Path.read_text", return_value="dummy"), patch(
            "mini.build_opener"
        ) as op:
            op.return_value.open.return_value.__enter__.return_value.read.return_value = (
                b"{}"
            )
            for route in ("printer", "system", "workspace"):
                mini.fetch(route)
                req = op.return_value.open.call_args.args[0]
                self.assertEqual(
                    (req.get_method(), req.data, req.full_url),
                    ("GET", None, "http://127.0.0.1:8765/api/" + route),
                )
            with self.assertRaises(ValueError):
                mini.fetch("workspace/modify")
            self.assertEqual(op.return_value.open.call_count, 3)

    def test_protocol(self):
        for request in [
            b"MINI 302 edit 0\n",
            b"MINI 302 overview 1\n",
            b"MINI 302 loose -1\n",
            b"MINI 301 printer 0\n",
            b"MINI 302 device 0 extra\n",
            b"MINI 302\n",
        ]:
            self.assertIsNone(bridge.parse(request))
        self.assertEqual(bridge.parse(b"MINI 301\n"), (301, None, 0, True))
        for name in screens.PAGES:
            self.assertEqual(
                bridge.parse(f"MINI 302 {name} 0\n".encode()), (302, name, 0, False)
            )


class Transport(unittest.TestCase):
    def exchange(self, request, wrong=False):
        key = secrets.token_bytes(32)
        server = bridge.context(key)
        client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        client.check_hostname = False
        client.verify_mode = ssl.CERT_NONE  # PSK-only socketpair fixture
        client.maximum_version = ssl.TLSVersion.TLSv1_2
        client.set_ciphers("PSK-AES128-GCM-SHA256")
        client.set_psk_client_callback(
            lambda hint: ("forge-mini", secrets.token_bytes(32) if wrong else key)
        )
        a, b = socket.socketpair()
        a.settimeout(5)
        b.settimeout(5)
        errors = []

        def listen():
            try:
                with server.wrap_socket(a, server_side=True) as conn:
                    bridge.serve(conn)
            except Exception as exc:
                errors.append(exc)

        worker = threading.Thread(target=listen)
        worker.start()
        try:
            with client.wrap_socket(b) as sock, sock.makefile("rb") as stream:
                sock.sendall(request)
                header = stream.readline()
                count = (
                    int(header.split()[1]) if header.startswith(b"UPDATE ") else 77312
                )
                data = stream.read(count)
                sock.sendall(b"OK\n")
        finally:
            worker.join(6)
        if errors:
            raise errors[0]
        return header, data

    def test_transport(self):
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), patch(
            "bridge.snapshot_page", side_effect=sample
        ), patch("bridge.snapshot", return_value=sample("overview")[0]):
            with self.assertRaises(ssl.SSLError):
                self.exchange(b"MINI 301\n", True)
            self.assertFalse(Path("last-frame.txt").exists())
            header, data = self.exchange(b"MINI 301\n")
            self.assertEqual(header, b"FRAME\n")
            self.assertEqual(data, mini.packet(sample("overview")[0])[6:-4])
            header, data = self.exchange(b"MINI 302 loose 1\n")
            self.assertEqual((header, len(data)), (b"FRAME 1 2\n", 77312))
            Path("release").write_text("302")
            firmware = b"\xe9" + bytes(9000)
            Path("firmware-302.bin").write_bytes(firmware)
            self.assertEqual(self.exchange(b"MINI 301\n"), (b"UPDATE 9001\n", firmware))
            self.assertEqual(self.exchange(b"MINI 302 system 0\n")[0], b"FRAME 0 1\n")
            Path("release").write_text("303")
            Path("firmware-303.bin").write_bytes(firmware)
            self.assertEqual(self.exchange(b"MINI 302 device 0\n")[0], b"FRAME 0 1\n")
            self.assertEqual(
                self.exchange(b"MINI 302 overview 0 poll\n")[0], b"UPDATE 9001\n"
            )
            Path("release").write_text("301")
            self.assertEqual(self.exchange(b"MINI 301\n")[0], b"FRAME\n")
