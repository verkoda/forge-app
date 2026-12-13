"""Private Mini frame endpoint. Python 3.13+, OpenSSL PSK, Pi user service."""

import ssl, socket, subprocess, json, time, re
from pathlib import Path
from mini import packet, snapshot
from screens import snapshot_page, PAGES


def parse(request):
    legacy = re.fullmatch(rb"MINI (301)\n", request)
    if legacy:
        return 301, None, 0, True
    modern = re.fullmatch(
        rb"MINI ([1-9][0-9]{0,8}) ([a-z]+) ([0-9]{1,5})( poll)?\n", request
    )
    if not modern:
        return None
    build, screen, index, poll = modern.groups()
    page = screen.decode("ascii")
    if (
        int(build) < 302
        or page not in PAGES
        or (int(index) and page not in ("loose", "quest"))
    ):
        return None
    return int(build), page, int(index), bool(poll)


def lan():
    links = json.loads(
        subprocess.check_output(["ip", "-j", "-4", "addr", "show", "dev", "wlan0"])
    )
    return next(
        a["local"] for d in links for a in d["addr_info"] if a["scope"] == "global"
    )


def serve(client):
    with client.makefile("rb") as source:
        request = source.readline(48)
        selected = parse(request)
        if not selected:
            return
        build, page, index, scheduled = selected
        release = Path("release")
        target = int(release.read_text().strip()) if release.exists() else 0
        if scheduled and target > build:
            data = Path(f"firmware-{target}.bin").read_bytes()
            if not data.startswith(b"\xe9") or len(data) > 1310720:
                raise ValueError("firmware")
            client.settimeout(120)
            client.sendall(f"UPDATE {len(data)}\n".encode())
            for start in range(0, len(data), 4096):
                client.sendall(data[start : start + 4096])
            kind = "update"
        else:
            if page is None:
                header = b"FRAME\n"
                image = snapshot()
            else:
                image, index, count = snapshot_page(page, index)
                header = f"FRAME {index} {count}\n".encode()
            kind = "offline" if image.info["offline"] else "frame"
            client.sendall(header + packet(image)[6:-4])
        if source.readline(8) == b"OK\n":
            Path("last-frame.tmp").write_text(f"{int(time.time())} {build} {kind}\n")
            Path("last-frame.tmp").replace("last-frame.txt")
            print("Acknowledged", build, kind, flush=True)


def context(key):
    if len(key) != 32:
        raise ValueError("Expected 32-byte PSK")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    ctx.set_ciphers("PSK-AES128-GCM-SHA256:PSK-AES256-GCM-SHA384")
    ctx.set_psk_server_callback(
        lambda identity: key if identity == "forge-mini" else b""
    )
    return ctx


def main():
    ctx = context(bytes.fromhex(Path("mini.psk").read_text().strip()))
    addr = lan()
    with socket.create_server((addr, 8766)) as server:
        server.settimeout(20)
        while True:
            try:
                conn, _ = server.accept()
            except TimeoutError:
                if lan() != addr:
                    return
                continue
            with conn:
                conn.settimeout(10)
                try:
                    with ctx.wrap_socket(conn, server_side=True) as client:
                        serve(client)
                except (OSError, ValueError) as exc:
                    print(
                        "Request ended:",
                        type(exc).__name__,
                        getattr(exc, "reason", ""),
                        flush=True,
                    )


if __name__ == "__main__":
    main()
