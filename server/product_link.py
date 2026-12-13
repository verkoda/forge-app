"""Validation shared by FORGE Link and the scoped Core endpoint."""
import re
from urllib.parse import urlsplit


def validate_product(retailer, url):
    if not isinstance(retailer, str) or not isinstance(url, str):
        raise ValueError("Retailer and URL must be text")
    if len(retailer)>120 or re.search(r'[\x00-\x1f\x7f]',retailer):
        raise ValueError("Invalid retailer")
    if not url:
        return
    if len(url)>1200 or re.search(r'[\s\x00-\x1f\x7f\\<>"\x27]',url):
        raise ValueError("Invalid product URL")
    try:
        u=urlsplit(url)
        host=u.hostname or ""
        port=u.port
    except ValueError:
        raise ValueError("Invalid product URL") from None
    if (u.scheme not in ("http","https") or u.username is not None or u.password is not None
            or port not in (None,80,443) or "." not in host or len(host)>253
            or not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]+",host.split(".")[-1])
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",x) for x in host.split("."))
            or host.endswith((".local",".localhost",".internal",".lan"))):
        raise ValueError("Use a public HTTP or HTTPS product URL without credentials")
