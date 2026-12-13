"""Build 302 pages. The board paints its own footer and live device metrics."""

from datetime import datetime, timedelta
from functools import lru_cache
import json
from PIL import Image, ImageDraw, ImageFont
from mini import allowance, fetch, focus, FONT

PAGES = ("overview", "loose", "system", "codex", "quest", "printer", "device")
BG, PANEL, WHITE, MINT, GREY, AMBER, CORAL = (
    "#071410",
    "#10291f",
    "#f4fff8",
    "#72f9a5",
    "#a2bdb0",
    "#ffc16c",
    "#ff8173",
)


@lru_cache(maxsize=24)
def font(size):
    return ImageFont.truetype(FONT, size)


def open_loose(state):
    ids = {p["id"] for p in state["projects"]}
    return sorted(
        (
            t
            for t in state["tasks"]
            if not t.get("done") and t.get("project") not in ids
        ),
        key=lambda t: {"Now": 0, "Next": 1, "Later": 2}.get(t.get("stage"), 3),
    )


def mission(state):
    project = next(
        (
            p
            for p in state["projects"]
            if p.get("hyperfixation") is True and p.get("status") != "Done"
        ),
        None,
    )
    if not project:
        return "No active quest", []
    try:
        raw = json.loads(project.get("missions") or "[]")
    except (TypeError, ValueError):
        raw = []
    titles = {}
    for entry in raw if isinstance(raw, list) else []:
        if (
            isinstance(entry, dict)
            and isinstance(entry.get("id"), str)
            and entry["id"]
            and isinstance(entry.get("title"), str)
            and entry["title"].strip()
        ):
            titles.setdefault(entry["id"], entry["title"])
    tasks = [
        t
        for t in state["tasks"]
        if t.get("project") == project["id"] and not t.get("done")
    ]
    if not tasks:
        return project["title"], []

    def group(t):
        return t.get("mission") if t.get("mission") in titles else None

    groups = {k: [] for k in [*titles, None]}
    for task in tasks:
        groups[group(task)].append(task)
    active = next((t for t in tasks if t["id"] == state.get("focus")), None)
    key = group(active) if active else next(k for k, v in groups.items() if v)
    return titles.get(key, "Unsorted tasks"), sorted(
        groups[key], key=lambda t: t is not active
    )


def reset_info(sample, key, now):
    value, stamp = allowance(sample, key, now)
    if value is not None:
        when = datetime.fromtimestamp(sample["windows"][key]["reset"], now.tzinfo)
        stamp = when.strftime("%H:%M" if when.date() == now.date() else "%a %H:%M")
    tint = (
        GREY
        if value is None
        else CORAL if value <= 10 else AMBER if value <= 25 else MINT
    )
    return value, stamp, tint


def printer_data(d, now):
    if d.get("fresh") is not True:
        return "Unavailable", "—", "—", "—", GREY
    state = d.get("state")
    label = {
        "IDLE": "Idle",
        "FINISH": "Print complete",
        "RUNNING": "Printing",
        "FAILED": "Failed",
        "PAUSE": "Paused",
        "PREPARE": "Preparing",
        "INIT": "Starting",
        "SLICING": "Slicing",
    }.get(state, "Unavailable")
    tint = CORAL if state == "FAILED" else AMBER if state == "PAUSE" else MINT
    progress = d.get("progress")
    pct = f"{progress:.0f}%" if type(progress) in (int, float) else "—"
    eta = "—"
    mins = d.get("remaining_min")
    if state == "RUNNING" and type(mins) in (int, float) and 0 <= mins < 100000:
        try:
            base = datetime.fromisoformat(
                d["sampled"].replace("Z", "+00:00")
            ).astimezone(now.tzinfo)
        except (KeyError, AttributeError, ValueError):
            base = now
        eta = (base + timedelta(minutes=mins)).strftime("%H:%M")
    layers = " / ".join(
        str(d[k]) if d.get(k) is not None else "—" for k in ("layer", "total_layers")
    )
    return label, pct, eta, layers, tint


def render_page(page, offset, state, system, printer, now):
    if page not in PAGES:
        raise ValueError("Unknown screen")
    image = Image.new("RGB", (320, 240), BG)
    draw = ImageDraw.Draw(image)

    def label(x, y, text, size=17, color=WHITE, width=296, right=False):
        face = font(size)
        text = " ".join(str(text).split())[:128]
        if face.getlength(text) > width:
            while text and face.getlength(text + "…") > width:
                text = text[:-1]
            text += "…"
        draw.text((x, y), text, font=face, fill=color, anchor="rt" if right else "lt")

    def button(left, right, text):
        draw.rounded_rectangle((left, 5, right, 37), 6, PANEL)
        draw.text(
            ((left + right) // 2, 21), text, font=font(15), fill=MINT, anchor="mm"
        )

    def row(y, name, value, tint=WHITE):
        label(12, y, name, 16, GREY, 135)
        label(308, y, value, 17, tint, 158, True)

    def gauge(i, detail=False):
        key, name = (("fiveHour", "5H"), ("weekly", "WK"))[i]
        left, stamp, tint = reset_info(system.get("codex"), key, now)
        y = (54 + i * 75) if detail else (113 + i * 25)
        label(12, y, ("5 hours", "Weekly")[i] if detail else name, 15, GREY)
        label(
            140 if detail else 94,
            y,
            "—" if left is None else f"{left}%",
            19,
            tint,
            65,
            True,
        )
        label(
            308,
            y,
            ("Reset " if detail and left is not None else "") + stamp,
            15,
            WHITE,
            150 if detail else 100,
            True,
        )
        x, w, h = (12, 296, 10) if detail else (104, 95, 7)
        top = y + (32 if detail else 4)
        draw.rounded_rectangle((x, top, x + w - 1, top + h - 1), 3, "#305043")
        if left:
            n = max(1, round(w * left / 100))
            draw.rounded_rectangle(
                (x, top, x + n - 1, top + h - 1), min(3, n // 2), tint
            )

    pages = 1
    index = 0
    offline = (
        state is None
        if page in ("overview", "quest", "loose")
        else not system if page in ("system", "codex", "device") else not printer
    )
    if page in PAGES[3:]:
        button(6, 82, "‹  Back")
        label(
            308,
            12,
            {
                "codex": "Codex remaining",
                "quest": "Current mission",
                "printer": "Bambu A1",
                "device": "FORGE Mini",
            }[page],
            19,
            MINT,
            216,
            True,
        )
    status, pct, eta, layers, tint = printer_data(printer, now)
    if page == "overview":
        label(12, 8, "FORGE   /   MINI", 14, MINT)
        label(308, 5, now.strftime("%H:%M"), 20, WHITE, 80, True)
        title, task = (
            focus(state) if state else ("Core offline", "Waiting for workspace")
        )
        label(12, 33, title, 22, MINT)
        words = task.split()
        line = ""
        while words and font(17).getlength((line + " " + words[0]).strip()) <= 296:
            line = (line + " " + words.pop(0)).strip()
        label(12, 59, line or " ".join(words))
        if line and words:
            label(12, 78, " ".join(words))
        draw.rectangle((0, 98, 319, 163), fill=PANEL)
        label(12, 100, "CODEX LEFT", 11, MINT)
        label(308, 100, "RESETS", 11, GREY, 100, True)
        gauge(0)
        gauge(1)
        label(12, 176, "A1", 16, GREY)
        text = (
            f"{status}  {pct}   ETA {eta}"
            if printer.get("fresh") and printer.get("state") == "RUNNING"
            else status
        )
        label(308, 175, text, 17, tint, 260, True)
    elif page in ("loose", "quest"):
        if page == "loose":
            title, items = "Loose ends", open_loose(state) if state else []
            label(12, 10, title, 23, MINT)
            label(
                308,
                13,
                f"{len(items)} open" if state else "Offline",
                16,
                GREY,
                150,
                True,
            )
            start, limit = 47, 4
        else:
            title, items = mission(state) if state else ("Core offline", [])
            label(12, 49, title, 19)
            start, limit = 79, 3
        pages = max(1, (len(items) + limit - 1) // limit)
        index = min(max(0, offset), pages - 1)
        for i, item in enumerate(items[index * limit : (index + 1) * limit]):
            y = start + i * 32
            draw.ellipse((13, y + 5, 19, y + 11), fill=MINT)
            label(29, y, item["title"], 18, WHITE, 279)
        if not items:
            label(
                12,
                105,
                "No unfinished tasks" if state else "Workspace unavailable",
                18,
                GREY,
            )
        if pages > 1:
            label(12, 181, "Swipe up / down", 14, GREY)
            label(308, 181, f"{index+1} / {pages}", 14, MINT, 140, True)
    elif page == "codex":
        gauge(0, True)
        gauge(1, True)
    elif page == "printer":
        for i, (k, v) in enumerate(
            zip(("State", "Progress", "ETA", "Layer"), (status, pct, eta, layers))
        ):
            row(55 + i * 36, k, v, tint if not i else WHITE)
    else:
        if page == "system":
            label(12, 11, "System", 22, MINT)
            button(201, 313, "Refresh now")
            health = {True: "Online", False: "Database error"}.get(
                system.get("database_ok"), "Unavailable"
            )
            row(54, "Core", health, MINT if health == "Online" else AMBER)
            temp = system.get("temperature_c")
            row(
                84,
                "Pi temperature",
                f"{temp:.1f} °C" if type(temp) in (int, float) else "Unavailable",
            )
        else:
            row(54, "Board", "ESP32-2432S028")
            row(84, "Display", "320 × 240")
        # The ESP32 paints these values locally after successful frame receipt.
        for i, name in enumerate(("Wi-Fi signal", "Frame age", "Version / build")):
            label(12, 117 + i * 29, name, 16, GREY)
    image.info["offline"] = offline
    return image, index, pages


def snapshot_page(page, offset):
    if page not in PAGES:
        raise ValueError("Unknown screen")

    def get(route):
        try:
            return fetch(route) or {}
        except (OSError, ValueError):
            return {}

    state = (
        get("workspace").get("state")
        if page in ("overview", "loose", "quest")
        else None
    )
    system = get("system") if page in ("overview", "system", "codex", "device") else {}
    printer = get("printer") if page in ("overview", "printer") else {}
    return render_page(page, offset, state, system, printer, datetime.now())
