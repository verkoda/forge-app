"""Opt-in FORGE Link worker: Google Sheets -> scoped local purchase API."""
import datetime as dt
import json
import math
import os
import re
import time
import uuid
from pathlib import Path
from product_link import validate_product
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError

COMMAND_HEADER = ["request_id","action","title","cost_usd","retailer","product_url","quest_id","notes"]
RECEIPT_HEADER = ["request_id","result","revision","record_id","processed_utc","message"]
LIMIT = 2001
INTERVAL = 30
LOCAL_CAPTURE = "http://127.0.0.1:8765/api/capture/purchases"

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def canonical(value):
    try:
        return isinstance(value,str) and len(value)==36 and str(uuid.UUID(value))==value
    except ValueError:
        return False


def parse_command(row):
    if not isinstance(row, list) or len(row) > len(COMMAND_HEADER):
        raise ValueError("Unexpected columns")
    rid, action, title, cost, retailer, url, project, notes = list(row) + [""]*(8-len(row))
    if not canonical(rid):
        raise ValueError("Canonical UUID required")
    if action != "add_purchase":
        raise ValueError("Unsupported action")
    fields = [title,retailer,url,project,notes]
    if not all(isinstance(x,str) and not x.lstrip().startswith("=") and not re.search(r"[\x00-\x08\x0b-\x1f\x7f]",x) for x in fields):
        raise ValueError("Use literal text, not formulas")
    if not 0 < len(title.strip()) <= 240 or len(retailer)>120 or len(url)>1200 or len(project)>256:
        raise ValueError("Invalid text length")
    if type(cost) not in (int,float) or not 0 <= cost <= 1000000 or not math.isfinite(cost) or round(cost,2)!=cost:
        raise ValueError("Enter verified numeric USD total, or use manual capture")
    validate_product(retailer,url)
    if len(notes)>2000:
        raise ValueError("Notes exceed 2000 characters")
    return {"request_id":rid,"title":title.strip(),"cost":cost,"project":project,
            "retailer":retailer,"product_url":url,"notes":notes}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def local_capture(token,payload):
    req=Request(LOCAL_CAPTURE,data=json.dumps(payload,allow_nan=False).encode(),
                headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
    try:
        resp=build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=12)
    except HTTPError as e:
        resp=e
    with resp:
        status=resp.status
        body=json.loads(resp.read(65536))
    if status in (200,201):
        if body.get("request_id")!=payload["request_id"] or body.get("purchase_id")!="stray-"+payload["request_id"] or body.get("status")!="Need to buy" or type(body.get("revision")) is not int:
            raise RuntimeError("Invalid Core receipt")
        return ["duplicate" if body.get("duplicate") else "saved",body["revision"],body["purchase_id"],"Need to buy"]
    if status==409 and body.get("error")=="Initialize workspace first":
        raise RuntimeError("Core not initialized")
    if status in (400,409,413):
        return ["rejected","","",str(body.get("error","Core rejected command"))[:200]]
    raise RuntimeError("Core capture unavailable or unauthorized")

def literal_rows(rows):
    result=[]
    for entry in rows:
        row=[]
        for cell in entry.get("values",[]):
            value=cell.get("userEnteredValue",{})
            row.append(next(iter(value.values()),"") if "formulaValue" not in value else "=formula")
        while row and row[-1]=="":
            row.pop()
        result.append(row)
    while result and not result[-1]:
        result.pop()
    return result


class Sheets:
    def __init__(self,session,sheet_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,200}",sheet_id):
            raise ValueError("Invalid spreadsheet ID")
        self.session=session
        self.root="https://sheets.googleapis.com/v4/spreadsheets/"+sheet_id+"/values/"
    def read(self,range_name):
        # Read only literal input. Formula results, including array spills,
        # must never become executable requests or confirmations.
        r=self.session.get(self.root.removesuffix("/values/"),
            params={"ranges":range_name,"fields":"sheets(data(rowData(values(userEnteredValue))))"},
            timeout=15)
        r.raise_for_status()
        rows=r.json()["sheets"][0]["data"][0].get("rowData",[])
        return literal_rows(rows)

    def receipt(self,index,row):
        # Each append-only command owns the same row on Receipts. Retrying
        # a timed-out acknowledgement cannot append a second receipt.
        r=self.session.put(self.root+quote(f"Receipts!A{index}:F{index}",safe=""),
                           params={"valueInputOption":"RAW"},json={"values":[row]},timeout=15)
        r.raise_for_status()

    def status(self,state,last_success="",error=""):
        r=self.session.put(self.root+quote("Status!B3:B6",safe=""),
                           params={"valueInputOption":"RAW"},
                           json={"values":[[state],[now()],[last_success],[error]]},timeout=15)
        r.raise_for_status()


class MailboxError(RuntimeError):
    pass


def poll(sheets,capture):
    commands=sheets.read(f"Commands!A1:I{LIMIT+1}")
    receipts=sheets.read(f"Receipts!A1:F{LIMIT+1}")
    if not commands or commands[0]!=COMMAND_HEADER or not receipts or receipts[0]!=RECEIPT_HEADER:
        raise MailboxError("Mailbox headers changed")
    if len(commands)>LIMIT or len(receipts)>LIMIT:
        raise MailboxError("Mailbox full. Reconcile and archive.")
    if len(receipts)>len(commands):
        raise MailboxError("Orphan receipt. Check mailbox rows.")
    pending=[]
    recent=[]
    first={}
    conflicts=set()
    for index,row in enumerate(commands[1:],2):
        if not any(v!="" for v in row):
            if index<=len(receipts) and receipts[index-1]:
                raise MailboxError("Receipt without command at row "+str(index))
            continue
        rid=row[0] if canonical(row[0]) else f"invalid-row-{index}"
        if first.setdefault(rid,row)!=row:
            conflicts.add(rid)
        existing=receipts[index-1] if index<=len(receipts) else []
        if existing:
            if len(existing)!=6 or existing[0]!=rid or existing[1] not in ("saved","duplicate","rejected"):
                raise MailboxError("Receipts misaligned. Check row "+str(index))
            if existing[1]!="rejected" and (type(existing[2]) is not int or existing[2]<1 or existing[3]!="stray-"+rid):
                raise MailboxError("Invalid confirmation at row "+str(index))
            recent.append(existing)
        else:
            pending.append((index,rid,row))
    for index,rid,row in pending[:5]:
        try:
            if rid in conflicts:
                raise ValueError("Conflicting commands share this UUID")
            payload=parse_command(row)
        except (ValueError,TypeError,OverflowError) as error:
            outcome=["rejected","","",str(error)[:160]]
        else:
            outcome=capture(payload)
        result,revision,record_id,message=outcome
        receipt=[rid,result,revision,record_id,now(),message]
        sheets.receipt(index,receipt)
        recent.append(receipt)
    recent.sort(key=lambda r:str(r[4]))
    return {"pending":max(0,len(pending)-5),
            "recent":[{"id":r[0],"result":r[1],"revision":r[2],"time":str(r[4])[:40],
                       "message":str(r[5])[:160]} for r in recent[-5:][::-1]]}


def connect_sheet():
    from google.oauth2 import service_account
    from google.auth import crypt
    from google.auth.transport.requests import AuthorizedSession
    key=Path(os.environ["CREDENTIALS_DIRECTORY"])/"signer"
    signer=crypt.RSASigner.from_string(key.read_bytes())
    creds=service_account.Credentials(signer,os.environ["FORGE_LINK_EMAIL"],
        "https://oauth2.googleapis.com/token",scopes=["https://www.googleapis.com/auth/spreadsheets"])
    session=AuthorizedSession(creds,refresh_timeout=15)
    session.trust_env=False
    return Sheets(session,os.environ["FORGE_LINK_SHEET_ID"])


def cycle(sheets,capture,state):
    try:
        if sheets.read("Status!A1:B2")!=[["key","value"],["protocol","forge-link/1"]]:
            raise MailboxError("Invalid mailbox protocol")
        state.update(poll(sheets,capture))
        stamp=now()
        sheets.status("connected",stamp)
        state.update(state="connected",last_success=stamp,error="")
    except Exception as error:
        reason=str(error) if isinstance(error,MailboxError) else "Mailbox or Core unavailable. Retrying."
        state.update(state="error",pending=None,error=reason)
        print("FORGE Link poll failed: "+type(error).__name__,flush=True)
        try:
            sheets.status("error",state.get("last_success",""),reason)
        except Exception:
            pass
    state["heartbeat"]=now()


def main():
    token=os.environ.get("SHOPBRAIN_CAPTURE_TOKEN","")
    if not re.fullmatch(r"[0-9a-f]{64}",token):
        raise SystemExit("Configure scoped capture token")
    target=Path("/var/lib/forge-link/status.json")
    try:
        previous=json.loads(target.read_text())
        state={"last_success":previous.get("last_success",""),"recent":previous.get("recent",[])}
    except (OSError,ValueError,AttributeError):
        state={}
    try:
        sheets=connect_sheet()
    except Exception:
        raise SystemExit("Mailbox authentication configuration unavailable") from None
    while True:
        cycle(sheets,lambda p:local_capture(token,p),state)
        tmp=target.with_suffix(".tmp")
        tmp.write_text(json.dumps(state,ensure_ascii=False))
        tmp.chmod(0o640)
        tmp.replace(target)
        time.sleep(INTERVAL)

if __name__=="__main__":
    main()
