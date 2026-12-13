"""Opt-in FORGE Link worker: Google Sheets -> scoped local purchase API."""
import datetime as dt
import json
import math
import os
import re
import time
import uuid
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

COMMAND_HEADER = ["request_id","action","title","cost_usd","retailer","product_url","quest_id","notes"]
RECEIPT_HEADER = ["request_id","result","revision","record_id","processed_utc","message"]
LIMIT = 2001
INTERVAL = 30
LOCAL_CAPTURE = "http://127.0.0.1:8765/api/capture/purchases"

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def parse_command(row):
    if len(row) > len(COMMAND_HEADER):
        raise ValueError("Unexpected columns")
    rid, action, title, cost, retailer, url, project, notes = list(row) + [""]*(8-len(row))
    if not isinstance(rid,str) or str(uuid.UUID(rid)) != rid:
        raise ValueError("Canonical UUID required")
    if action != "add_purchase":
        raise ValueError("Unsupported action")
    fields = [title,retailer,url,project,notes]
    if not all(isinstance(x,str) and not x.startswith("=") for x in fields):
        raise ValueError("Use literal text, not formulas")
    if not 0 < len(title.strip()) <= 240 or len(retailer)>120 or len(url)>1200 or len(project)>256:
        raise ValueError("Invalid text length")
    if type(cost) not in (int,float) or not math.isfinite(cost) or not 0 <= cost <= 1000000 or round(cost,2)!=cost:
        raise ValueError("Enter verified numeric USD total, or use manual capture")
    if url:
        parsed=urlsplit(url)
        if parsed.scheme not in ("https","http") or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Invalid product URL")
    detail="\n".join(x for x in (("Retailer: "+retailer.strip()) if retailer.strip() else "",("Product: "+url.strip()) if url.strip() else "",notes.strip()) if x)
    if len(detail)>2000:
        raise ValueError("Combined notes exceed 2000 characters")
    return {"request_id":rid,"title":title.strip(),"cost":cost,"project":project,"notes":detail}

def local_capture(token,payload):
    req=Request(LOCAL_CAPTURE,data=json.dumps(payload,allow_nan=False).encode(),
                headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
    try:
        resp=urlopen(req,timeout=12)
    except HTTPError as e:
        resp=e
    with resp:
        status=resp.status
        body=json.loads(resp.read(65536))
    if status in (200,201):
        if body.get("request_id")!=payload["request_id"] or not body.get("purchase_id") or type(body.get("revision")) is not int:
            raise RuntimeError("Invalid Core receipt")
        return ["duplicate" if body.get("duplicate") else "saved",body["revision"],body["purchase_id"],"Need to buy"]
    if status in (400,409,413):
        return ["rejected","","",str(body.get("error","Core rejected command"))[:200]]
    raise RuntimeError("Core capture unavailable or unauthorized")

class Sheets:
    def __init__(self,session,sheet_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,200}",sheet_id):
            raise ValueError("Invalid spreadsheet ID")
        self.session=session
        self.root="https://sheets.googleapis.com/v4/spreadsheets/"+sheet_id+"/values/"
    def read(self,range_name):
        r=self.session.get(self.root+quote(range_name,safe=""),
                           params={"valueRenderOption":"FORMULA"},timeout=15)
        r.raise_for_status()
        return r.json().get("values",[])
    def append_receipt(self,row):
        r=self.session.post(self.root+quote("Receipts!A:F",safe="")+":append",
                            params={"valueInputOption":"RAW","insertDataOption":"OVERWRITE"},
                            json={"values":[row]},timeout=15)
        r.raise_for_status()
    def status(self,state,last_success="",error=""):
        r=self.session.put(self.root+quote("Status!B3:B6",safe=""),
                           params={"valueInputOption":"RAW"},
                           json={"values":[[state],[now()],[last_success],[error]]},timeout=15)
        r.raise_for_status()

def poll(sheets,capture):
    commands=sheets.read("Commands!A1:H"+str(LIMIT))
    receipts=sheets.read("Receipts!A1:F"+str(LIMIT))
    if not commands or commands[0]!=COMMAND_HEADER or not receipts or receipts[0]!=RECEIPT_HEADER:
        raise RuntimeError("Mailbox headers changed")
    if len(commands)>=LIMIT or len(receipts)>=LIMIT:
        raise RuntimeError("Mailbox capacity reached; archive after reconciliation")
    known={r[0] for r in receipts[1:] if r and isinstance(r[0],str)}
    # Preflight duplicate IDs before executing anything: conflicting rows are unsafe.
    seen=set()
    for row in commands[1:]:
        if not row or not any(x!="" for x in row):
            continue
        if not isinstance(row[0],str) or not row[0]:
            raise RuntimeError("Command missing request ID")
        if row[0] in seen:
            raise RuntimeError("Duplicate command row; reconcile mailbox")
        seen.add(row[0])
    for row in commands[1:]:
        if not row or not any(x!="" for x in row) or row[0] in known:
            continue
        rid=row[0]
        try:
            payload=parse_command(row)
        except (ValueError,TypeError,OverflowError):
            outcome=["rejected","","","Invalid command; review protocol and use a new UUID"]
        else:
            outcome=capture(payload)  # network/authorization failure: retry same UUID later
        result,revision,record_id,message=outcome
        sheets.append_receipt([rid,result,revision,record_id,now(),message])
        known.add(rid)

def main():
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    token=os.environ.get("SHOPBRAIN_CAPTURE_TOKEN","")
    if not re.fullmatch(r"[0-9a-f]{64}",token):
        raise SystemExit("Configure existing scoped capture token")
    creds=service_account.Credentials.from_service_account_file(
        os.environ["FORGE_LINK_CREDENTIALS"],
        scopes=["https://www.googleapis.com/auth/spreadsheets"])
    sheets=Sheets(AuthorizedSession(creds),os.environ["FORGE_LINK_SHEET_ID"])
    last_success=""
    while True:
        try:
            poll(sheets,lambda p:local_capture(token,p))
            last_success=now()
            sheets.status("connected",last_success)
        except Exception as e:
            # Do not log exception bodies, tokens, command content or URLs.
            print("FORGE Link poll failed: "+type(e).__name__,flush=True)
            try:
                sheets.status("error",last_success,"Poll failed; inspect local service log")
            except Exception:
                pass
        time.sleep(INTERVAL)

if __name__=="__main__":
    main()
