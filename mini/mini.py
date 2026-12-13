"""Core read client, palette encoding and build 301 compatibility renderer."""

import json, struct
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import sys

if sys.platform == "darwin":

    FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
else:
    FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(route):
    if route not in ("workspace", "printer", "system"):
        raise ValueError("Unknown read route")
    key = Path("read.key").read_text().strip()
    req = Request(
        "http://127.0.0.1:8765/api/" + route,
        headers={"Authorization": "Bearer " + key},
        method="GET",
    )
    with build_opener(ProxyHandler({}), NoRedirect()).open(
        req, timeout=1.5
    ) as response:
        return json.load(response)


def focus(state):
    quest = next(
        (
            p
            for p in state["projects"]
            if p.get("hyperfixation") and p.get("status") != "Done"
        ),
        None,
    )
    tasks = [
        t
        for t in state["tasks"]
        if not t.get("done") and (not quest or t.get("project") == quest["id"])
    ]
    task = next((t for t in tasks if t["id"] == state.get("focus")), None)
    if not quest:
        return "Loose ends" if task else "No active quest", (task or {}).get(
            "title", "Choose a quest in FORGE"
        )
    try:
        missions = json.loads(quest.get("missions") or "[]")
        ordered = [t for m in missions for t in tasks if t.get("mission") == m["id"]]
    except (ValueError, TypeError, KeyError):
        ordered = []
    task = task or next(iter(ordered + tasks), {})
    return quest["title"], task.get("title") or quest.get("next") or "No next action"


def allowance(sample, key, now):
    if not isinstance(sample, dict) or not isinstance(sample.get("windows"), dict):
        return None, "Unavailable"
    stamp = sample.get("sampled")
    if type(stamp) not in (int, float) or not -120 <= now.timestamp() - stamp <= 900:
        return None, "Stale"
    window = sample["windows"].get(key)
    if not isinstance(window, dict):
        return None, "Unavailable"
    left, reset = window.get("remaining"), window.get("reset")
    if type(left) != int or not 0 <= left <= 100 or type(reset) not in (int, float):
        return None, "Unavailable"
    if reset <= now.timestamp():
        return None, "Updating"
    try:
        when = datetime.fromtimestamp(reset, now.tzinfo)
    except (ValueError, OverflowError, OSError):
        return None, "Unavailable"
    fmt = "%-I:%M %p" if when.date() == now.date() else "%a %-I:%M %p"
    return left, when.strftime(fmt)


def render(title, action, printer, now, codex=None):
    bg, green, white, grey = "#071410", "#72f9a5", "#f4fff8", "#a2bdb0"
    img = Image.new("RGB", (320, 240), bg)
    draw = ImageDraw.Draw(img)

    def label(x, y, text, size, color=white, width=294, anchor="lt"):
        font = ImageFont.truetype(FONT, size)
        if font.getlength(text) > width:
            while text and font.getlength(text + "…") > width:
                text = text[:-1]
            text += "…"
        draw.text((x, y), text, font=font, fill=color, anchor=anchor)

    label(12, 9, "FORGE   /   MINI", 14, green)
    label(308, 6, now.strftime("%-I:%M %p"), 21, white, anchor="rt")
    draw.line((12, 30, 308, 30), "#28503d")
    label(12, 38, title, 26, green)
    words = action.split()
    for size in range(20, 15, -1):
        font = ImageFont.truetype(FONT, size)
        lines = [""]
        for word in words:
            line = (lines[-1] + " " + word).strip()
            if lines[-1] and font.getlength(line) > 294:
                lines.append(word)
            else:
                lines[-1] = line
        if len(lines) <= 2:
            break
    if len(lines) == 2:
        choices = [
            (" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))
        ]
        lines = min(
            choices, key=lambda pair: max(map(font.getlength, pair)), default=lines
        )
    for i, line in enumerate(lines[:2]):
        label(12, 69 + i * 22, line + ("…" if i and len(lines) > 2 else ""), size)
    draw.rectangle((0, 116, 319, 201), "#10291f")
    label(12, 123, "CODEX LEFT", 13, green)
    label(308, 123, "RESETS", 13, grey, anchor="rt")
    for y, key, name in [(145, "fiveHour", "5H"), (175, "weekly", "WK")]:
        left, reset = allowance(codex, key, now)
        tint = (
            grey
            if left is None
            else "#ff8173" if left <= 10 else "#ffc16c" if left <= 25 else green
        )
        label(12, y + 2, name, 15, grey)
        label(97, y, "—" if left is None else f"{left}%", 20, tint, anchor="rt")
        draw.rounded_rectangle((106, y + 4, 191, y + 11), radius=3, fill="#305043")
        if left:
            length = max(1, round(86 * left / 100))
            draw.rounded_rectangle(
                (106, y + 4, 105 + length, y + 11),
                radius=min(3, length // 2),
                fill=tint,
            )
        label(308, y + 2, reset, 14, white if left is not None else grey, 108, "rt")
    state = printer.get("state") if printer.get("fresh") else None
    status = {
        "FINISH": "Print complete",
        "IDLE": "Idle",
        "PAUSE": "Paused",
        "FAILED": "Print failed",
        "RUNNING": "Printing",
        "SLICING": "Slicing",
        "PREPARE": "Preparing",
        "INIT": "Starting",
    }.get(state, "Unavailable")
    color = "#ffb663" if state in ("FAILED", "PAUSE") else green if state else grey
    label(12, 215, "BAMBU A1", 14, grey)
    if state == "RUNNING":
        mins, progress = printer.get("remaining_min"), printer.get("progress")
        if isinstance(progress, (float, int)):
            status = f"{progress:.0f}%"
        if isinstance(mins, (float, int)):
            status += f" · {int(mins)//60}h {int(mins)%60:02}m left"
    label(308, 212, status, 19, color, 210, "rt")
    img.info["offline"] = title == "Core offline"
    return img


def packet(img):
    indexed = img.quantize(256)
    colors = bytes(indexed.getpalette()).ljust(768, b"\0")
    palette = b"".join(
        struct.pack("<H", ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3))
        for r, g, b in struct.iter_unpack("BBB", colors)
    )
    return b"FMINI1" + palette + indexed.tobytes() + b"END!"


def snapshot():
    try:
        title, action = focus(fetch("workspace")["state"])
    except Exception:
        title, action = "Core offline", "Check FORGE connection"
    try:
        printer = fetch("printer")
    except Exception:
        printer = {}
    try:
        codex = fetch("system").get("codex")
    except Exception:
        codex = None
    return render(title, action, printer, datetime.now(), codex)
