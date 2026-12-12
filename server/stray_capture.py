#!/usr/bin/env python3
"""Local Stray tool. Accepts structured JSON on stdin; never prints credentials."""
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def main():
    config = Path.home()/".config/shopbrain/capture.json"
    if config.is_symlink() or stat.S_IMODE(config.stat().st_mode)&0o077:
        raise ValueError("Capture config must be private and not a symlink")
    cfg=json.loads(config.read_text())
    origin=cfg["origin"].rstrip("/")
    url=urlsplit(origin)
    if url.scheme!="https" or not url.hostname or url.username or url.password or url.path or url.query or url.fragment:
        raise ValueError("Use private Tailscale HTTPS origin")
    token=cfg["token"]
    if not re.fullmatch(r"[0-9a-f]{64}",token):
        raise ValueError("Invalid capture token")
    if len(sys.argv)!=2 or sys.argv[1] not in ("projects","purchase"):
        raise ValueError("Use projects or purchase")
    project_list=sys.argv[1]=="projects"
    body=None if project_list else sys.stdin.buffer.read(16385)
    if body is not None:
        if len(body)>16384:
            raise ValueError("Capture too large")
        json.loads(body)
    headers={"Authorization":"Bearer "+token,"Accept":"application/json"}
    if body is not None:
        headers["Content-Type"]="application/json"
    request=Request(origin+("/api/capture/projects" if project_list else "/api/capture/purchases"),
                    data=body,headers=headers,method="GET" if project_list else "POST")
    try:
        with build_opener(NoRedirect()).open(request,timeout=15) as response:
            result=json.loads(response.read(262144))
        print(json.dumps(result,ensure_ascii=False))
    except HTTPError as exc:
        print(json.dumps({"error":"Capture rejected","http_status":exc.code}))
        sys.exit(1)

if __name__=="__main__":
    try:
        main()
    except Exception:
        print(json.dumps({"error":"Capture unavailable; verify private connection and configuration. No save confirmed."}))
        sys.exit(1)
