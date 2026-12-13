"""Private Codex window summaries. No prompts, account identifiers or billing data."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import tempfile
import time

WINDOWS = {300: "fiveHour", 10080: "weekly"}


def upload_key(write_key):
    return hmac.new(write_key.encode(), b"shopbrain/codex-usage/v1", hashlib.sha256).hexdigest()


def validate(data):
    if not isinstance(data, dict) or not data or set(data) - set(WINDOWS.values()):
        raise ValueError("Unknown window")
    for window in data.values():
        if not isinstance(window, dict) or set(window) != {"remaining", "reset"}:
            raise ValueError("Invalid fields")
        if type(window["remaining"]) is not int or not 0 <= window["remaining"] <= 100:
            raise ValueError("Invalid percentage")
        if type(window["reset"]) is not int or not 0 < window["reset"] < 10**11:
            raise ValueError("Invalid reset")
    return data


def summary(result):
    buckets = result.get("rateLimitsByLimitId")
    bucket = buckets.get("codex") if buckets else result.get("rateLimits")
    if not bucket or bucket.get("limitId") not in (None, "codex"):
        raise ValueError("No Codex bucket")
    data = {}
    for name in ("primary", "secondary"):
        window = bucket.get(name) or {}
        label = WINDOWS.get(window.get("windowDurationMins"))
        used = window.get("usedPercent")
        if label and type(used) is int and type(window.get("resetsAt")) is int:
            data[label] = dict(remaining=max(0, min(100, 100-used)), reset=window["resetsAt"])
    return validate(data)


def save(database, data):
    sample = {"windows": validate(data), "sampled": int(time.time())}
    target = Path(database).with_suffix(".codex.json")
    with tempfile.NamedTemporaryFile(dir=target.parent, mode="w", delete=False) as tmp:
        json.dump(sample, tmp)
    try:
        os.replace(tmp.name, target)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def load(database):
    try:
        sample = json.loads(Path(database).with_suffix(".codex.json").read_text())
        return {"windows": validate(sample["windows"]), "sampled": int(sample["sampled"])}
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return None
