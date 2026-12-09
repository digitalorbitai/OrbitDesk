#!/usr/bin/env python3
"""orbitDesk demo — stdlib-only local MVP.

desk.digitalorbit.ca/demo intended. No secrets in code; config via env.
SQLite locally; schema mirrors a straightforward Postgres port (see schema.sql).
"""
import hmac, html, json, os, re, smtplib, sqlite3, sys, threading, time
from email.message import EmailMessage
from collections import defaultdict, deque
from datetime import datetime, timedelta, date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
TZ = ZoneInfo("America/Toronto")
DB_PATH = os.environ.get("DATABASE_PATH", str(ROOT / "orbitdesk_demo.db"))
DEMO_PHONE_NUMBER = os.environ.get("DEMO_PHONE_NUMBER", "+1-XXX-XXX-XXXX")
VAPI_ASSISTANT_ID = os.environ.get("VAPI_ASSISTANT_ID", "REPLACE_WITH_VAPI_ASSISTANT_ID")
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
ADMIN_COOKIE = "orbitdesk_admin"
SOURCE = "desk.digitalorbit.ca/demo"
NOTIFY_EMAIL = os.environ.get("NOTIFY_EMAIL", "hello@digitalorbit.ca")
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "465"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASS = os.environ.get("SMTP_PASS", "")
SMTP_FROM = os.environ.get("SMTP_FROM", "") or SMTP_USER or NOTIFY_EMAIL
LEADS_URL = "https://desk.digitalorbit.ca/mission-control/leads"

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads(
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 name TEXT NOT NULL, business_name TEXT NOT NULL, email TEXT NOT NULL,
 phone_e164 TEXT NOT NULL, consent INTEGER NOT NULL DEFAULT 0,
 source TEXT NOT NULL, demo_number TEXT NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_leads_phone ON leads(phone_e164, id DESC);
CREATE TABLE IF NOT EXISTS bookings(
 id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id INTEGER,
 caller_phone TEXT, service TEXT, starts_at TEXT NOT NULL,
 timezone TEXT NOT NULL DEFAULT 'America/Toronto', status TEXT NOT NULL DEFAULT 'demo_booked',
 created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS calls(
 id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id INTEGER, caller_phone TEXT,
 demo_number TEXT, source TEXT, summary TEXT, transcript TEXT,
 booking_json TEXT, raw_json TEXT, created_at TEXT NOT NULL,
 vapi_call_id TEXT, notified_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS idx_calls_vapi_id ON calls(vapi_call_id) WHERE vapi_call_id IS NOT NULL;
"""

def now_iso():
    return datetime.now(TZ).isoformat()

def db(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(calls)")}
    for col in ("vapi_call_id", "notified_at"):
        if col not in cols:
            conn.execute(f"ALTER TABLE calls ADD COLUMN {col} TEXT")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_calls_vapi_id "
                 "ON calls(vapi_call_id) WHERE vapi_call_id IS NOT NULL")
    return conn

def normalize_phone(raw):
    """Normalize to E.164. Bare 10-digit / 11-digit-1 numbers assumed North American."""
    if not raw:
        raise ValueError("phone is required")
    s = str(raw).strip()
    digits = re.sub(r"\D", "", s)
    if s.startswith("+"):
        if not (8 <= len(digits) <= 15):
            raise ValueError("invalid phone number")
        return "+" + digits
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+" + digits
    if 8 <= len(digits) <= 15:
        return "+" + digits
    raise ValueError("invalid phone number")

def create_lead(data, path=None):
    name = str(data.get("name", "")).strip()
    business = str(data.get("business_name") or data.get("businessName") or "").strip()
    email = str(data.get("email", "")).strip().lower()
    consent = data.get("consent") in (True, "true", "on", "yes", 1, "1")
    if not name or not business:
        raise ValueError("name and business name are required")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise ValueError("valid email is required")
    if not consent:
        raise ValueError("consent is required")
    phone = normalize_phone(data.get("phone"))
    ts = now_iso()
    with db(path) as conn:
        cur = conn.execute(
            "INSERT INTO leads(name,business_name,email,phone_e164,consent,source,demo_number,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (name, business, email, phone, 1, SOURCE, DEMO_PHONE_NUMBER, ts, ts))
        lead_id = cur.lastrowid
    return {"id": lead_id, "name": name, "business_name": business,
            "email": email, "phone_e164": phone, "demo_phone_number": DEMO_PHONE_NUMBER}

def latest_lead_by_phone(phone_raw, path=None):
    try:
        phone = normalize_phone(phone_raw)
    except ValueError:
        return None
    with db(path) as conn:
        row = conn.execute(
            "SELECT * FROM leads WHERE phone_e164=? ORDER BY id DESC LIMIT 1", (phone,)).fetchone()
    return dict(row) if row else None

def extract_caller(payload):
    """Tolerate Vapi assistant-request shape variants."""
    msg = payload.get("message", payload) if isinstance(payload, dict) else {}
    candidates = [
        msg.get("call", {}).get("customer", {}).get("number") if isinstance(msg.get("call"), dict) else None,
        msg.get("customer", {}).get("number") if isinstance(msg.get("customer"), dict) else None,
        payload.get("call", {}).get("customer", {}).get("number") if isinstance(payload.get("call"), dict) else None,
        payload.get("customer", {}).get("number") if isinstance(payload.get("customer"), dict) else None,
        msg.get("from"), payload.get("from"), payload.get("caller_phone"), payload.get("phone"),
    ]
    return next((c for c in candidates if c), None)

def assistant_request_response(payload, path=None):
    caller = extract_caller(payload)
    lead = latest_lead_by_phone(caller, path) if caller else None
    if lead:
        variables = {"business_name": lead["business_name"], "owner_name": lead["name"],
                     "lead_id": str(lead["id"]), "is_personalized": "true",
                     "timezone": "America/Toronto"}
    else:
        variables = {"business_name": "our demo business", "owner_name": "",
                     "lead_id": "", "is_personalized": "false",
                     "timezone": "America/Toronto"}
    return {"assistantId": VAPI_ASSISTANT_ID,
            "assistantOverrides": {"variableValues": variables}}

SLOT_HOURS = [9, 10, 11, 13, 14, 15, 16]

def dummy_slots(day, path=None):
    """Weekday dummy slots in Toronto time; booked slots removed."""
    if isinstance(day, str):
        day = date.fromisoformat(day)
    if day.weekday() >= 5:
        return []
    with db(path) as conn:
        booked = {r[0] for r in conn.execute(
            "SELECT starts_at FROM bookings WHERE starts_at LIKE ?", (day.isoformat() + "%",))}
    slots = []
    for h in SLOT_HOURS:
        dt = datetime(day.year, day.month, day.day, h, 0, tzinfo=TZ)
        if dt.isoformat() not in booked:
            slots.append({"starts_at": dt.isoformat(),
                          "label": dt.strftime("%A, %B %-d at %-I:%M %p %Z")})
    return slots

def check_availability(params, path=None):
    raw = params.get("date") or params.get("day")
    day = date.fromisoformat(raw) if raw else datetime.now(TZ).date() + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return {"date": day.isoformat(), "timezone": "America/Toronto",
            "available_slots": dummy_slots(day, path), "demo_only": True}

def book_demo(params, path=None):
    starts = params.get("starts_at") or params.get("start_time") or params.get("slot")
    if not starts and params.get("date") and params.get("time"):
        # Fallback for callers/tools that send date + time instead of starts_at.
        day = date.fromisoformat(str(params["date"]).strip())
        t = str(params["time"]).strip().upper().replace(".", "")
        parsed = None
        for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I %p", "%I:%M%p", "%I%p"):
            try:
                parsed = datetime.strptime(t, fmt); break
            except ValueError:
                continue
        if parsed is None:
            raise ValueError("time must be like 10:00 or 2:00 PM")
        dt = datetime(day.year, day.month, day.day, parsed.hour, parsed.minute, tzinfo=TZ)
    elif starts:
        dt = datetime.fromisoformat(str(starts).replace("Z", "+00:00"))
    else:
        raise ValueError("starts_at is required (or date and time)")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    dt = dt.astimezone(TZ)
    if dt.weekday() >= 5 or dt.hour not in SLOT_HOURS or dt.minute != 0:
        raise ValueError("slot is not in the dummy calendar")
    with db(path) as conn:
        if conn.execute("SELECT 1 FROM bookings WHERE starts_at=?", (dt.isoformat(),)).fetchone():
            raise ValueError("slot already booked")
        cur = conn.execute(
            "INSERT INTO bookings(lead_id,caller_phone,service,starts_at,created_at) VALUES(?,?,?,?,?)",
            (params.get("lead_id") or None, params.get("caller_phone") or params.get("phone"),
             params.get("service", "Demo appointment"), dt.isoformat(), now_iso()))
        bid = cur.lastrowid
    return {"booking_id": bid, "starts_at": dt.isoformat(), "timezone": "America/Toronto",
            "status": "demo_booked", "demo_only": True,
            "label": dt.strftime("%A, %B %-d at %-I:%M %p %Z")}

def send_email(subject, body, to=None):
    """Reusable notification sender. Returns True if sent, False if SMTP
    is not configured. Raises on SMTP errors (caller logs + swallows)."""
    if not (SMTP_HOST and SMTP_USER and SMTP_PASS):
        print("notify: SMTP not configured (set SMTP_HOST/SMTP_USER/SMTP_PASS); "
              f"skipping email '{subject}'", file=sys.stderr, flush=True)
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_FROM
    msg["To"] = to or NOTIFY_EMAIL
    msg.set_content(body)
    if SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15)
    else:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15)
        if SMTP_PORT == 587:
            server.starttls()
    with server:
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)
    return True

def _fmt_duration(seconds):
    try:
        seconds = int(float(seconds))
    except (TypeError, ValueError):
        return None
    m, sec = divmod(seconds, 60)
    return f"{m} min {sec} sec" if m else f"{sec} sec"

def notify_call(call_row_id, caller, lead, summary, booking, duration_s, path=None):
    """Email NOTIFY_EMAIL about a demo call. Never raises."""
    try:
        when = datetime.now(TZ).strftime("%A, %B %-d, %Y at %-I:%M %p %Z")
        lines = [f"A call just came in to the orbitDesk demo number {DEMO_PHONE_NUMBER}.", "",
                 f"Caller: {caller or 'unknown'}",
                 f"Time (Toronto): {when}"]
        dur = _fmt_duration(duration_s)
        if dur:
            lines.append(f"Duration: {dur}")
        if lead:
            lines += ["", "Matched demo lead:",
                      f"  Name: {lead['name']}",
                      f"  Business: {lead['business_name']}",
                      f"  Email: {lead['email']}",
                      f"  Phone: {lead['phone_e164']}"]
        else:
            lines += ["", "No matching demo lead (caller had not filled the demo form)."]
        if booking:
            lines += ["", f"Demo booking: {json.dumps(booking)}"]
        if summary:
            lines += ["", "Call summary:", str(summary)]
        lines += ["", f"View leads: {LEADS_URL}"]
        who = lead["business_name"] if lead else (caller or "unknown caller")
        if send_email(f"orbitDesk demo call — {who}", "\n".join(lines)):
            with db(path) as conn:
                conn.execute("UPDATE calls SET notified_at=? WHERE id=?",
                             (now_iso(), call_row_id))
            print(f"notify: emailed {NOTIFY_EMAIL} for call row {call_row_id}",
                  file=sys.stderr, flush=True)
    except Exception as e:  # notification must never break the webhook
        print(f"notify: failed for call row {call_row_id}: {e!r}",
              file=sys.stderr, flush=True)


def store_end_of_call(payload, path=None):
    msg = payload.get("message", payload) if isinstance(payload, dict) else {}
    caller = extract_caller(payload)
    lead = latest_lead_by_phone(caller, path) if caller else None
    analysis = msg.get("analysis", {}) if isinstance(msg.get("analysis"), dict) else {}
    summary = msg.get("summary") or analysis.get("summary") or payload.get("summary", "")
    transcript = msg.get("transcript") or payload.get("transcript", "")
    booking = msg.get("booking") or payload.get("booking")
    call_obj = msg.get("call") if isinstance(msg.get("call"), dict) else {}
    vapi_call_id = (call_obj.get("id") or msg.get("callId")
                    or payload.get("callId") or payload.get("call_id"))
    duration_s = (msg.get("durationSeconds") or msg.get("duration_seconds")
                  or call_obj.get("durationSeconds"))
    caller_e164 = None
    if caller:
        try:
            caller_e164 = normalize_phone(caller)
        except ValueError:
            caller_e164 = str(caller)
    with db(path) as conn:
        if vapi_call_id:
            existing = conn.execute(
                "SELECT id FROM calls WHERE vapi_call_id=?", (str(vapi_call_id),)).fetchone()
            if existing:  # webhook retry — already stored + notified
                return {"stored": True, "call_id": existing[0],
                        "lead_id": lead["id"] if lead else None, "duplicate": True}
        cur = conn.execute(
            "INSERT INTO calls(lead_id,caller_phone,demo_number,source,summary,transcript,booking_json,raw_json,created_at,vapi_call_id) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (lead["id"] if lead else None, caller_e164,
             DEMO_PHONE_NUMBER, SOURCE, summary, transcript,
             json.dumps(booking) if booking else None,
             json.dumps(payload)[:200000], now_iso(),
             str(vapi_call_id) if vapi_call_id else None))
        cid = cur.lastrowid
    # Notify in background so a slow/failing SMTP server can't break the webhook.
    threading.Thread(target=notify_call, daemon=True,
                     args=(cid, caller_e164, lead, summary, booking, duration_s, path)).start()
    return {"stored": True, "call_id": cid, "lead_id": lead["id"] if lead else None}

def list_leads(demo_number=None, source=None, path=None):
    q = """SELECT l.*, (SELECT COUNT(*) FROM calls c WHERE c.lead_id=l.id) AS call_count,
           (SELECT MAX(created_at) FROM calls c WHERE c.lead_id=l.id) AS last_call_at
           FROM leads l WHERE 1=1"""
    args = []
    if demo_number:
        q += " AND l.demo_number=?"; args.append(demo_number)
    if source:
        q += " AND l.source=?"; args.append(source)
    q += " ORDER BY l.id DESC LIMIT 500"
    with db(path) as conn:
        return [dict(r) for r in conn.execute(q, args)]

# --- rate limiting (in-memory, per process) ---
_hits = defaultdict(deque)
def rate_limited(key, limit, window):
    now = time.time(); dq = _hits[key]
    while dq and dq[0] < now - window:
        dq.popleft()
    if len(dq) >= limit:
        return True
    dq.append(now); return False

PAGE_CSS = """body{font-family:Inter,system-ui,sans-serif;background:#080F20;color:#F1F5FC;margin:0}
.wrap{max-width:640px;margin:0 auto;padding:32px 20px}h1{font-size:2rem;line-height:1.15}
.card{background:#152745;border:1px solid #263f66;border-radius:16px;padding:24px}
label{display:block;margin:14px 0 6px;color:#B8CEEF}input{width:100%;box-sizing:border-box;padding:12px;border-radius:10px;border:1px solid #35507c;background:#0E1A32;color:#F1F5FC}
button{margin-top:20px;width:100%;padding:14px;border:0;border-radius:10px;background:linear-gradient(90deg,#367EE9,#7159E8);color:#fff;font-weight:700;cursor:pointer}
.muted{color:#9FAFC8}.num{font-size:1.8rem;font-weight:800;color:#8DB8FF}
table{width:100%;border-collapse:collapse;font-size:.9rem}td,th{padding:8px;border-bottom:1px solid #263f66;text-align:left;vertical-align:top}
@media(max-width:600px){h1{font-size:1.5rem}.wrap{padding:20px 14px}table{font-size:.78rem}}"""

DEMO_PAGE = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>orbitDesk Demo — Digital Orbit</title><style>{PAGE_CSS}</style></head><body>
<div class="wrap"><p class="muted">Digital Orbit · orbitDesk</p>
<h1>Hear your AI receptionist answer for your business.</h1>
<p class="muted">Fill this in, then call the demo number from the phone you enter — the agent will greet callers with your business name and can book on a dummy calendar. Demo only; no real appointment is created.</p>
<div class="card"><form id="f">
<label>Your name<input name="name" required autocomplete="name"></label>
<label>Business name<input name="business_name" required autocomplete="organization"></label>
<label>Email<input name="email" type="email" required autocomplete="email"></label>
<label>Phone (call from this number)<input name="phone" type="tel" required autocomplete="tel"></label>
<label><input name="consent" type="checkbox" required style="width:auto"> I agree to be contacted about this demo.</label>
<button>Reveal my demo number</button><p id="msg" class="muted"></p></form>
<div id="reveal" hidden><p>Call now from your phone:</p><p class="num" id="num"></p>
<p class="muted">You can call anytime — even days later. We match your caller ID to your business name.</p></div>
</div></div><script>
document.getElementById('f').addEventListener('submit',async e=>{{e.preventDefault();
const d=Object.fromEntries(new FormData(e.target));d.consent=!!d.consent;
const r=await fetch('/api/leads',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(d)}});
const j=await r.json();
if(!r.ok){{document.getElementById('msg').textContent=j.error||'Something went wrong.';return;}}
document.getElementById('num').textContent=j.demo_phone_number;
document.getElementById('reveal').hidden=false;e.target.hidden=true;}});
</script></body></html>"""

def dashboard_page(leads):
    rows = "".join(
        f"<tr><td>{html.escape(str(l['created_at']))}</td><td>{html.escape(l['name'])}</td>"
        f"<td>{html.escape(l['business_name'])}</td><td>{html.escape(l['email'])}</td>"
        f"<td>{html.escape(l['phone_e164'])}</td><td>{l['call_count']}</td>"
        f"<td>{html.escape(str(l['last_call_at'] or '—'))}</td></tr>" for l in leads)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mission Control — orbitDesk demo leads</title><style>{PAGE_CSS}</style></head><body>
<div class="wrap" style="max-width:1100px"><p class="muted">Mission Control · orbitDesk</p>
<h1>Demo leads</h1><p class="muted">Source: {html.escape(SOURCE)} · Demo number: {html.escape(DEMO_PHONE_NUMBER)}</p>
<div class="card" style="overflow-x:auto"><table><tr><th>Created</th><th>Name</th><th>Business</th>
<th>Email</th><th>Phone</th><th>Calls</th><th>Last call</th></tr>{rows or '<tr><td colspan=7>No leads yet.</td></tr>'}
</table></div></div></body></html>"""

def login_page(error=False):
    msg = '<p style="color:#ff9c9c">That token was not accepted. Try again.</p>' if error else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mission Control — sign in</title><style>{PAGE_CSS}</style></head><body>
<div class="wrap"><p class="muted">Mission Control · orbitDesk</p>
<h1>Demo leads</h1>
<p class="muted">Enter the admin token once — this browser will stay signed in for 30 days.</p>
<div class="card"><form method="post" action="/mission-control/leads">
<label>Admin token<input name="token" type="password" required autocomplete="current-password" autofocus></label>
{msg}<button>Sign in</button></form></div></div></body></html>"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_body(self, code, body, ctype="application/json", headers=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)
    def admin_cookie_header(self):
        return (f"{ADMIN_COOKIE}={ADMIN_TOKEN}; Max-Age={30*24*3600}; "
                "Path=/; HttpOnly; Secure; SameSite=Lax")
    def redirect_leads(self, qs=None):
        keep = {k: v[0] for k, v in (qs or {}).items() if k != "token" and v}
        loc = "/mission-control/leads" + ("?" + urlencode(keep) if keep else "")
        self.send_body(303, "", "text/plain",
                       {"Location": loc, "Set-Cookie": self.admin_cookie_header()})
    def send_json(self, code, obj): self.send_body(code, json.dumps(obj))
    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(min(length, 1_000_000)) if length else b"{}"
        try: return json.loads(raw or b"{}")
        except json.JSONDecodeError: return {}
    def token_ok(self, value):
        return bool(ADMIN_TOKEN and value
                    and hmac.compare_digest(str(value), ADMIN_TOKEN))
    def cookie_token(self):
        for part in self.headers.get("Cookie", "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == ADMIN_COOKIE:
                return value
        return ""
    def admin_ok(self, qs):
        if not ADMIN_TOKEN: return True
        return (self.token_ok(self.headers.get("X-Admin-Token"))
                or self.token_ok(qs.get("token", [""])[0])
                or self.token_ok(self.cookie_token()))
    def do_GET(self):
        u = urlparse(self.path); qs = parse_qs(u.query)
        if u.path in ("/", "/demo"):
            self.send_body(200, DEMO_PAGE, "text/html; charset=utf-8")
        elif u.path in ("/health", "/healthz"):
            self.send_json(200, {"ok": True})
        elif u.path == "/api/mission-control/leads":
            if not self.admin_ok(qs): return self.send_json(401, {"error": "unauthorized"})
            self.send_json(200, {"leads": list_leads(qs.get("demo_number", [None])[0],
                                                     qs.get("source", [None])[0])})
        elif u.path == "/mission-control/leads":
            if ADMIN_TOKEN and self.token_ok(qs.get("token", [""])[0]):
                return self.redirect_leads(qs)
            if not self.admin_ok(qs):
                return self.send_body(401, login_page(), "text/html; charset=utf-8")
            self.send_body(200, dashboard_page(list_leads(
                qs.get("demo_number", [None])[0], qs.get("source", [None])[0])),
                "text/html; charset=utf-8")
        else:
            self.send_json(404, {"error": "not found"})
    def do_POST(self):
        u = urlparse(self.path); ip = (self.headers.get("X-Forwarded-For","").split(",")[0].strip() or self.client_address[0])
        try:
            if u.path == "/mission-control/leads":
                if rate_limited(f"admin-login:{ip}", 20, 3600):
                    return self.send_body(429, login_page(True), "text/html; charset=utf-8")
                length = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(min(length, 100_000)).decode("utf-8", "replace") if length else ""
                token = parse_qs(raw).get("token", [""])[0]
                if not ADMIN_TOKEN or self.token_ok(token):
                    return self.redirect_leads()
                return self.send_body(401, login_page(True), "text/html; charset=utf-8")
            elif u.path == "/api/leads":
                if rate_limited(f"lead:{ip}", 10, 3600):
                    return self.send_json(429, {"error": "too many submissions, try later"})
                self.send_json(201, create_lead(self.read_json()))
            elif u.path == "/api/vapi/assistant-request":
                if rate_limited(f"webhook:{ip}", 120, 60):
                    return self.send_json(429, {"error": "rate limited"})
                self.send_json(200, assistant_request_response(self.read_json()))
            elif u.path == "/api/vapi/end-of-call":
                self.send_json(200, store_end_of_call(self.read_json()))
            elif u.path in ("/api/tools/check-availability", "/api/tools/book-demo-appointment"):
                payload = self.read_json()
                params = payload.get("parameters") or payload.get("arguments") or payload
                if isinstance(params, str): params = json.loads(params)
                fn = check_availability if "check" in u.path else book_demo
                self.send_json(200, fn(params))
            else:
                self.send_json(404, {"error": "not found"})
        except ValueError as e:
            self.send_json(400, {"error": str(e)})
        except Exception as e:  # keep webhook from hanging; generic fallback for assistant-request
            if u.path == "/api/vapi/assistant-request":
                self.send_json(200, assistant_request_response({}))
            else:
                self.send_json(500, {"error": "internal error"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8091"))
    db().close()
    print(f"orbitDesk demo on http://127.0.0.1:{port}/demo")
    host = os.environ.get("HOST", "127.0.0.1")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
