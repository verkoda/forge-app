"""Optional read-only A1 telemetry with a one-shot status request. No printer control or cloud credentials."""
import datetime as dt
import ipaddress
import json
import math
import os
import re
import ssl
import threading
import time

def number(value, low, high):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
        return n if math.isfinite(n) and low <= n <= high else None
    except (ValueError, TypeError, OverflowError):
        return None

def text(value, limit=160):
    return value[:limit] if isinstance(value, str) else ""

def merge(old, new):
    for key, value in new.items():
        if isinstance(value, dict):
            if not isinstance(old.get(key), dict):
                old[key] = {}
            merge(old[key], value)
        else:
            old[key] = value

def request_full_status(client, serial, reasons):
    """Request one read-only snapshot after the broker accepts our subscription."""
    if not reasons or any(reason.is_failure for reason in reasons):
        return False
    result = client.publish("device/"+serial+"/request",
                            json.dumps({"pushing":{"sequence_id":"0","command":"pushall"}}),
                            qos=0, retain=False)
    return result.rc == 0

class Monitor:
    def __init__(self, clock=time.monotonic):
        self.lock = threading.Lock()
        self.clock = clock
        self.data = {}
        self.last = None
        self.sampled = None
        self.connected = False
        self.status = "not_configured"
        self.client = None

    def connection(self, connected, status):
        with self.lock:
            self.connected = connected
            self.status = status
            # Do not carry a previous session's partial state into a new job.
            if connected:
                self.data = {}
                self.last = None
                self.sampled = None

    def ingest(self, payload):
        if len(payload) > 262144:
            return
        try:
            report = json.loads(payload).get("print")
        except (ValueError, TypeError, AttributeError, UnicodeError):
            return
        if not isinstance(report, dict):
            return
        allowed = {"gcode_state","subtask_name","gcode_file","task_id","subtask_id",
                   "mc_percent","mc_remaining_time","layer_num","total_layer_num",
                   "nozzle_temper","nozzle_target_temper","bed_temper","bed_target_temper",
                   "print_error","ams","spd_lvl","hms"}
        fields = {k:v for k,v in report.items() if k in allowed}
        if not fields:
            return
        with self.lock:
            # When a new print ID appears, do not inherit old job values.
            state = text(fields.get("gcode_state")).upper()
            old_state = text(self.data.get("gcode_state")).upper()
            changed = any(fields.get(k) not in (None,"","0",0,self.data.get(k)) and self.data.get(k) not in (None,"","0",0) for k in ("task_id","subtask_id"))
            if changed or (state in ("RUNNING","PREPARE") and old_state in ("IDLE","FINISH","FAILED")):
                for key in ("subtask_name","gcode_file","mc_percent","mc_remaining_time","layer_num","total_layer_num","print_error","hms"):
                    self.data.pop(key, None)
            merge(self.data, fields)
            self.last = self.clock()
            self.sampled = dt.datetime.now(dt.timezone.utc).isoformat()

    def snapshot(self):
        with self.lock:
            fresh = self.connected and self.last is not None and self.clock()-self.last <= 45
            d = self.data
            state = text(d.get("gcode_state")).upper()
            state = state if state in ("IDLE","RUNNING","PAUSE","FINISH","FAILED","PREPARE","SLICING","INIT") else "UNKNOWN"
            active = state in ("RUNNING","PAUSE","PREPARE","SLICING","INIT")
            ams = d.get("ams") if isinstance(d.get("ams"),dict) else {}
            active_tray = text(str(ams.get("tray_now","")),8)
            trays = []
            for unit in ams.get("ams",[]) if isinstance(ams.get("ams"),list) else []:
                if not isinstance(unit,dict):
                    continue
                for tray in unit.get("tray",[]) if isinstance(unit.get("tray"),list) else []:
                    if not isinstance(tray,dict):
                        continue
                    uid, tid = str(unit.get("id","")), str(tray.get("id",""))
                    if not uid.isdigit() or not tid.isdigit() or int(uid)>16 or int(tid)>3:
                        continue
                    index = int(uid)*4+int(tid)
                    color = text(tray.get("tray_color"),8)
                    trays.append({"slot":index+1,"material":text(tray.get("tray_type"),40),
                                  "color":("#"+color[:6]) if re.fullmatch(r"[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?",color) else None,
                                  "active":active_tray==str(index)})
            return {"model":"Bambu Lab A1","connection":("online" if fresh else "stale" if self.connected and self.last is not None else self.status),
                    "fresh":fresh,"sampled":self.sampled,"state":state if fresh else "UNKNOWN",
                    "job":(text(d.get("subtask_name")) or text(d.get("gcode_file")).rsplit("/",1)[-1]) if fresh and (active or state in ("FINISH","FAILED")) else "",
                    "progress":number(d.get("mc_percent"),0,100) if fresh and (active or state in ("FINISH","FAILED")) else None,
                    "remaining_min":number(d.get("mc_remaining_time"),0,10080) if fresh and active else None,
                    "layer":number(d.get("layer_num"),0,100000) if fresh and active else None,
                    "total_layers":number(d.get("total_layer_num"),1,100000) if fresh and active else None,
                    "nozzle_c":number(d.get("nozzle_temper"),0,400) if fresh else None,
                    "nozzle_target_c":number(d.get("nozzle_target_temper"),0,400) if fresh else None,
                    "bed_c":number(d.get("bed_temper"),0,150) if fresh else None,
                    "bed_target_c":number(d.get("bed_target_temper"),0,150) if fresh else None,
                    "print_error":number(d.get("print_error"),0,2**32-1) if fresh else None,
                    "ams":trays[:16] if fresh else []}

    def start(self):
        host = os.environ.get("SHOPBRAIN_BAMBU_HOST","")
        serial = os.environ.get("SHOPBRAIN_BAMBU_SERIAL","")
        code = os.environ.get("SHOPBRAIN_BAMBU_CODE","")
        cert = os.environ.get("SHOPBRAIN_BAMBU_CERT","")
        if not any((host,serial,code,cert)):
            return
        try:
            ip = ipaddress.ip_address(host)
            if not ip.is_private or not re.fullmatch(r"[A-Za-z0-9]{8,40}",serial) or not code or not cert:
                raise ValueError("Invalid private printer configuration")
            # Trust only the independently verified local printer certificate.
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.check_hostname = False
            context.verify_mode = ssl.CERT_REQUIRED
            context.load_verify_locations(cafile=cert)
            if hasattr(ssl,"VERIFY_X509_PARTIAL_CHAIN"):
                context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
            import paho.mqtt.client as mqtt
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
            client.username_pw_set("bblp",code)
            client.tls_set_context(context)
            client.tls_insecure_set(True)  # IP hostname mismatch only; CERT_REQUIRED remains enabled.
            topic = "device/"+serial+"/report"
            def connected(c, userdata, flags, reason_code, properties):
                if reason_code.is_failure:
                    self.connection(False,"authentication_or_connection_failed")
                    return
                self.connection(True,"waiting_for_report")
                c.subscribe(topic,qos=0)
            def subscribed(c, userdata, mid, reasons, properties):
                # SUBACK precedes the request so the full report is not missed.
                # Exactly one request per successful report subscription; no control commands.
                if not reasons or any(reason.is_failure for reason in reasons):
                    self.connection(False,"authentication_or_connection_failed")
                    return
                request_full_status(c, serial, reasons)
            def disconnected(c, userdata, flags, reason_code, properties):
                self.connection(False,"offline")
            def message(c, userdata, msg):
                if msg.topic == topic:
                    self.ingest(msg.payload)
            client.on_connect = connected
            client.on_subscribe = subscribed
            client.on_disconnect = disconnected
            client.on_message = message
            client.reconnect_delay_set(min_delay=3,max_delay=60)
            self.connection(False,"connecting")
            client.connect_async(host,8883,keepalive=30)
            client.loop_start()
            self.client = client
        except ImportError:
            self.connection(False,"mqtt_dependency_missing")
        except Exception:
            self.connection(False,"configuration_or_tls_error")

    def stop(self):
        if self.client:
            self.client.disconnect()
            self.client.loop_stop()
