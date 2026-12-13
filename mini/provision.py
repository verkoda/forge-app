import sys, time, serial, secrets, getpass, re, os

os.umask(0o077)
from pathlib import Path

app = Path.home() / "Library/Application Support/FORGE Mini"
app.mkdir(parents=True, exist_ok=True)
port, ssid, board = sys.argv[1:]
if not re.fullmatch("[0-9a-f]{12}", board):
    sys.exit("Expected lowercase eFuse ID")
if not 1 <= len(ssid.encode()) <= 32:
    sys.exit("Invalid SSID")
keyfile = app / "mini.psk"
if not keyfile.exists():
    with keyfile.open("x") as f:
        keyfile.chmod(0o600)
        f.write(secrets.token_hex(32))
key = keyfile.read_text().strip()
if not re.fullmatch("[0-9a-f]{64}", key):
    sys.exit("Invalid local PSK")
password = getpass.getpass("Wi-Fi password: ").encode()
if not 8 <= len(password) <= 63:
    sys.exit("Check Wi-Fi password length")
with serial.Serial(port, 115200, timeout=5, write_timeout=3, exclusive=True) as p:
    time.sleep(2)
    p.reset_input_buffer()
    p.write(b"WHO\n")
    if (
        p.read_until(b"FORGE-")[-6:] != b"FORGE-"
        or p.readline().strip() != board.encode()
    ):
        sys.exit("Check board ID")
    p.write(
        b"SET "
        + ssid.encode().hex().encode()
        + b" "
        + password.hex().encode()
        + b" "
        + key.encode()
        + b"\n"
    )
    if p.readline().strip() != b"SAVED":
        sys.exit("Settings not acknowledged")
    print("Saved", flush=True)
    for _ in range(25):
        line = p.readline().strip()
        if line.startswith((b"WIFI ", b"FRAME ", b"ERROR ", b"OTA ")):
            print(line, flush=True)
        if line.startswith(b"FRAME "):
            break
