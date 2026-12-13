# LS Makeover AI Agent - WhatsApp receptionist (Flask)
# Free stack: Python + Flask + SQLite + Meta WhatsApp Cloud API
import os, re, sqlite3, threading, time, hmac, hashlib, json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, render_template_string, redirect, session

DB = os.path.join(os.path.dirname(__file__), "salon.db")
TZ = ZoneInfo("Asia/Kolkata")
ADMIN_PASSCODE = os.environ.get("ADMIN_PASSCODE", "lsmakeover2026")
WA_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.environ.get("PHONE_NUMBER_ID", "")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "lsverify")
OWNER_NUMBER = os.environ.get("OWNER_NUMBER", "")   # e.g. 919822828819 (no +)
GRAPH = "https://graph.facebook.com/v20.0"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")

# ---------- database ----------
def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS bookings(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, phone TEXT, service TEXT, date TEXT, time TEXT,
            status TEXT DEFAULT 'new', created_at TEXT, notes TEXT);
        CREATE TABLE IF NOT EXISTS chats(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT, direction TEXT, text TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS flow(phone TEXT PRIMARY KEY, step TEXT, data TEXT);
        """)
        defaults = {
            "salon_name": "LS Makeover Beauty Salon and Academy",
            "address": "Chhatrapati Capital, K.S.K Chowk, College Road, Mitra Nagar, Datta Nagar, Beed 431122",
            "phone": "+91 78228 28819",
            "hours": "Mon-Sun: 10:00 AM - 8:00 PM",
            "greeting": "Namaskar! LS Makeover Beauty Salon and Academy, Beed madhe aaple swagat ahe.",
            "services": "Bridal Makeup | Haircut & Styling | Facial & Cleanup | Hair Spa | Keratin & Smoothening | Manicure-Pedicure | Makeup Academy Courses",
            "prices": "Rates yet ahet - Lalita madam tumhala personally sagla sangtil. Booking sathi 'booking' liha.",
            "offers": "Navin offers regular Instagram ani WhatsApp var yayt. 'offers' lihun check kara.",
            "maps": "https://maps.google.com/?q=LS+makeover+beauty+Salon+and+academy+Beed",
        }
        for k, v in defaults.items():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
init_db()

def get_setting(key):
    with db() as c:
        r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else ""

def set_setting(key, value):
    with db() as c:
        c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

def now_str():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M")

# ---------- whatsapp send ----------
def send_wa(to, text):
    if not (WA_TOKEN and PHONE_NUMBER_ID):
        return False
    import requests
    url = f"{GRAPH}/{PHONE_NUMBER_ID}/messages"
    r = requests.post(url, headers={"Authorization": f"Bearer {WA_TOKEN}"},
        json={"messaging_product": "whatsapp", "to": to,
              "type": "text", "text": {"body": text}}, timeout=15)
    return r.ok

def log_chat(phone, direction, text):
    with db() as c:
        c.execute("INSERT INTO chats(phone,direction,text,created_at) VALUES(?,?,?,?)",
                  (phone, direction, text, now_str()))

# ---------- language + reply engine ----------
def detect_lang(t):
    if re.search(r"[\u0900-\u097F]", t):
        if re.search(r"काय|आहे|करा|साठी|किंमत|वेळ|नमस्कार", t): return "mr"
        return "hi"
    l = t.lower()
    if re.search(r"\bnamaskar\b|\bkay\b|\bahe\b|\bliha\b|\bsang\b|\bkuthe\b|\bkiti\b|\bkimva\b|\btumcha\b|\baaple\b|\baapla\b", l): return "mr"
    if re.search(r"\bkya\b|\bhai\b|\bkitne\b|\bkarein\b|\blikhein\b|\bdein\b|\bdekh\b|\bnaam\b", l): return "hi"
    return "en"

REPLIES = {
 "mr": {
   "greet": "Namaskar! 🌸 LS Makeover Beauty Salon and Academy, Beed madhe aaple swagat ahe. Mi aapli madat karu shakto:\n1️⃣ Services bagha\n2️⃣ Rates vichara\n3️⃣ Booking kara\n4️⃣ Location\n5️⃣ Academy courses\nKay pahije sang!",
   "services": "Aapli services:\n{services}\nKashibhi service sathi 'booking' liha 💌",
   "prices": "{prices}",
   "hours": "Salon timing: {hours}\nAali, aapan tumcha divas khas karnar 💐",
   "location": "Aapla salon:\n{address}\nMap: {maps}",
   "offers": "{offers}",
   "ask_name": "Chan! Aaple nav ka sangal?",
   "ask_service": "Konti service pahije? He aahet: {services}",
   "ask_date": "Kontya divas sathi? (dd/mm)",
   "ask_time": "Kitya veli? (sarkh 11:00 AM)",
   "ask_phone": "Aapla phone number dina, confirmation sathi.",
   "done": "Booking noted ✅\n{summary}\nLalita madam confirmation karatil, dhanyawad! 🌸",
   "handoff": "Ha prashna Lalita madam la pathavla ahe, te vyaktich lagech uttar detil 🙏",
   "fallback": "Samajla nahi 😅 'services', 'price', 'booking', 'location' kimva 'hours' liha."
 },
 "hi": {
   "greet": "Namaste! 🌸 LS Makeover Beauty Salon and Academy, Beed me aapka swagat hai. Main aapki madad kar sakti hoon:\n1️⃣ Services dekhein\n2️⃣ Rate poochein\n3️⃣ Booking karein\n4️⃣ Location\n5️⃣ Academy courses\nKya chahiye?",
   "services": "Hamari services:\n{services}\nKisi bhi service ke liye 'booking' likhein 💌",
   "prices": "{prices}",
   "hours": "Salon timing: {hours}\nAaiye, aapka din khaas banayenge 💐",
   "location": "Hamara salon:\n{address}\nMap: {maps}",
   "offers": "{offers}",
   "ask_name": "Great! Aapka naam kya hai?",
   "ask_service": "Kaunsi service chahiye? Ye hain: {services}",
   "ask_date": "Kis din ke liye? (dd/mm)",
   "ask_time": "Kitne baje? (jaise 11:00 AM)",
   "ask_phone": "Confirmation ke liye aapka phone number dein.",
   "done": "Booking noted ✅\n{summary}\nLalita ma'am confirm karke batayengi, dhanyavaad! 🌸",
   "handoff": "Ye sawal Lalita ma'am ko bhej diya hai, wo khud jaldi reply karengi 🙏",
   "fallback": "Samajh nahi aaya 😅 'services', 'price', 'booking', 'location' ya 'hours' likhein."
 },
 "en": {
   "greet": "Hello! 🌸 Welcome to LS Makeover Beauty Salon and Academy, Beed. I can help with:\n1️⃣ Services\n2️⃣ Rates\n3️⃣ Booking\n4️⃣ Location\n5️⃣ Academy courses\nWhat would you like?",
   "services": "Our services:\n{services}\nTo book, just type 'booking' 💌",
   "prices": "{prices}",
   "hours": "Salon hours: {hours}\nCome in, we'll make your day special 💐",
   "location": "You'll find us at:\n{address}\nMap: {maps}",
   "offers": "{offers}",
   "ask_name": "Lovely! What's your name?",
   "ask_service": "Which service? Here's the list: {services}",
   "ask_date": "Which date? (dd/mm)",
   "ask_time": "What time? (e.g. 11:00 AM)",
   "ask_phone": "Your phone number for confirmation, please.",
   "done": "Booking noted ✅\n{summary}\nLalita ma'am will confirm shortly, thank you! 🌸",
   "handoff": "I've passed this to Lalita ma'am, she'll reply to you personally soon 🙏",
   "fallback": "Didn't catch that 😅 type 'services', 'price', 'booking', 'location' or 'hours'."
 },
}

def reply(lang, key, **kw):
    subs = {k: get_setting(v) for k, v in
            {"services":"services","prices":"prices","hours":"hours","address":"address",
             "maps":"maps","offers":"offers"}.items()}
    return REPLIES[lang][key].format(**{**subs, **kw})

def start_or_step_flow(phone, text):
    with db() as c:
        row = c.execute("SELECT step, data FROM flow WHERE phone=?", (phone,)).fetchone()
    step, data = (row["step"], json.loads(row["data"])) if row else (None, {})
    lang = data.get("lang", "en")
    if step == "name":
        data["name"] = text; step = "service"
        return reply(lang, "ask_service", services=get_setting("services")), step, data
    if step == "service":
        data["service"] = text; step = "date"
        return reply(lang, "ask_date"), step, data
    if step == "date":
        data["date"] = text; step = "time"
        return reply(lang, "ask_time"), step, data
    if step == "time":
        data["time"] = text; step = "phone"
        return reply(lang, "ask_phone"), step, data
    if step == "phone":
        data["phone"] = text
        with db() as c:
            c.execute("INSERT INTO bookings(name,phone,service,date,time,created_at) VALUES(?,?,?,?,?,?)",
                      (data.get("name",""), data["phone"], data.get("service",""),
                       data.get("date",""), data.get("time",""), now_str()))
            c.execute("DELETE FROM flow WHERE phone=?", (phone,))
        summary = f"{data.get('service','')} | {data.get('date','')} {data.get('time','')}"
        return reply(lang, "done", summary=summary), None, {}
    return None, None, data

def save_flow(phone, step, data):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO flow(phone,step,data) VALUES(?,?,?)",
                  (phone, step, json.dumps(data)))

def answer(phone, text):
    lang = detect_lang(text); t = text.lower()
    flow_reply, step, data = start_or_step_flow(phone, text)
    if flow_reply:
        if step:
            data["lang"] = lang
            save_flow(phone, step, data)
        return flow_reply, step, data
    if any(k in t for k in ("book", "booking", "बुक", "बुकिंग")):
        with db() as c:
            c.execute("INSERT OR REPLACE INTO flow(phone,step,data) VALUES(?,?,?)",
                      (phone, "name", json.dumps({"lang": lang})))
        return reply(lang, "ask_name"), "name", {"lang": lang}
    if any(k in t for k in ("hi", "hello", "namaste", "namaskar", "start", "हाय", "नमस्कार")):
        return reply(lang, "greet"), None, {}
    if "service" in t or "सेवा" in t:
        return reply(lang, "services"), None, {}
    if "price" in t or "rate" in t or "किंमत" in t or "रेट" in t:
        return reply(lang, "prices"), None, {}
    if "hour" in t or "timing" in t or "वेळ" in t:
        return reply(lang, "hours"), None, {}
    if "location" in t or "address" in t or "पत्ता" in t or "कुठे" in t:
        return reply(lang, "location"), None, {}
    if "offer" in t or "ऑफर" in t:
        return reply(lang, "offers"), None, {}
    if any(k in t for k in ("academy", "course", "कोर्स", "अकादमी")):
        return get_setting("services"), None, {}
    with db() as c:
        c.execute("INSERT INTO bookings(name,phone,service,notes,created_at) VALUES(?,?,?,?,?)",
                  ("", phone, "", f"Owner attention: {text}", now_str()))
    return reply(lang, "handoff"), None, {}

# ---------- webhook ----------
@app.get("/webhook")
def verify():
    if request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge", "")
    return "forbidden", 403

@app.post("/webhook")
def incoming():
    sig = request.headers.get("X-Hub-Signature-256", "")
    if WA_TOKEN:
        expected = "sha256=" + hmac.new(WA_TOKEN.encode(), request.get_data(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return "bad signature", 403
    data = request.get_json(silent=True) or {}
    for entry in data.get("entry", []):
        for ch in entry.get("changes", []):
            for m in ch.get("value", {}).get("messages", []):
                if m.get("type") == "text":
                    phone, text = m["from"], m["text"]["body"]
                    log_chat(phone, "in", text)
                    out, step, flowdata = answer(phone, text)
                    if send_wa(phone, out):
                        log_chat(phone, "out", out)
    return jsonify({"status": "ok"})

# ---------- daily report ----------
def daily_report():
    if not OWNER_NUMBER: return
    today = now_str()[:10]
    with db() as c:
        nb = c.execute("SELECT COUNT(*) n FROM bookings WHERE date(created_at)=?", (today,)).fetchone()["n"]
        ch = c.execute("SELECT COUNT(*) n FROM chats WHERE date(created_at)=? AND direction='in'", (today,)).fetchone()["n"]
        pend = c.execute("SELECT COUNT(*) n FROM bookings WHERE status='new'").fetchone()["n"]
    msg = (f"LS Makeover - daily report ({today})\n"
           f"New bookings today: {nb}\nCustomer messages: {ch}\nPending to confirm: {pend}\n\n"
           f"Admin dashboard madhe sagla bagha 🌸")
    send_wa(OWNER_NUMBER, msg)

def scheduler():
    while True:
        n = datetime.now(TZ)
        target = n.replace(hour=21, minute=0, second=0, microsecond=0)
        if target <= n: target += timedelta(days=1)
        time.sleep(max(1, (target - n).total_seconds()))
        if datetime.now(TZ).hour == 21:
            daily_report()

# ---------- admin + landing ----------
BASE = "<style>body{font-family:Georgia,serif;background:#fff7f8;color:#4a2b34;margin:0;padding:2rem}"
BASE += "h1,h2{color:#b76e79}table{border-collapse:collapse;width:100%}td,th{border:1px solid #e8c9cf;padding:8px}"
BASE += "input,textarea{width:100%;padding:6px}button{background:#b76e79;color:#fff;border:0;padding:8px 14px;border-radius:6px}</style>"

LANDING = BASE + """
<div style="text-align:center;padding:3rem 1rem">
  <h1 style="font-size:2.6rem">{{salon_name}}</h1>
  <p style="font-size:1.2rem">Beauty • Bridal Makeup • Academy — Beed</p>
  <a href="https://wa.me/{{phone|replace('+','')|replace(' ','')}}"><button>WhatsApp us</button></a>
</div>
<h2>Services</h2><p>{{services|replace('|',' • ')}}</p>
<h2>Hours</h2><p>{{hours}}</p>
<h2>Visit us</h2><p>{{address}}<br>{{phone}}</p>
"""

LOGIN = BASE + "<h1>Admin login</h1><form method='post' action='/admin/login'><input name='passcode' type='password'><button>Go</button></form>"

ADMIN = BASE + """
<h1>LS Makeover - Admin</h1>
<p><a href="/">Public page</a></p>
<h2>Bookings</h2>
<table><tr><th>Name</th><th>Phone</th><th>Service</th><th>Date</th><th>Time</th><th>Status</th><th>Set</th></tr>
{% for r in rows %}<tr><td>{{r['name']}}</td><td>{{r['phone']}}</td><td>{{r['service']}}</td>
<td>{{r['date']}}</td><td>{{r['time']}}</td><td>{{r['status']}}</td>
<td><form method='post' action='/admin/booking/{{r['id']}}'>
<button name='status' value='confirmed'>confirm</button>
<button name='status' value='done'>done</button>
<button name='status' value='cancelled'>cancel</button></form></td></tr>{% endfor %}</table>
<h2>Recent chats</h2>
<table><tr><th>When</th><th>Phone</th><th>Dir</th><th>Text</th></tr>
{% for c in chats %}<tr><td>{{c['created_at']}}</td><td>{{c['phone']}}</td><td>{{c['direction']}}</td><td>{{c['text']}}</td></tr>{% endfor %}</table>
<h2>Settings</h2>
{% for s in settings %}<form method='post' action='/admin/setting/{{s['key']}}'>
<p><b>{{s['key']}}</b></p><textarea name='value'>{{s['value']}}</textarea><button>Save</button></form>{% endfor %}
"""

@app.get("/")
def landing():
    return render_template_string(LANDING, **{k: get_setting(k) for k in
        ("salon_name","address","phone","hours","services")})

def auth():
    return session.get("admin") == ADMIN_PASSCODE

@app.get("/admin", defaults={"p": ""})
@app.get("/admin/<p>")
def admin(p):
    if not auth() and p != "login":
        return redirect("/admin/login")
    if p == "login":
        return render_template_string(LOGIN)
    with db() as c:
        rows = c.execute("SELECT * FROM bookings ORDER BY id DESC LIMIT 100").fetchall()
        chats = c.execute("SELECT * FROM chats ORDER BY id DESC LIMIT 100").fetchall()
        settings = c.execute("SELECT * FROM settings").fetchall()
    return render_template_string(ADMIN, rows=rows, chats=chats, settings=settings)

@app.post("/admin/login")
def login():
    if request.form.get("passcode") == ADMIN_PASSCODE:
        session["admin"] = ADMIN_PASSCODE
    return redirect("/admin")

@app.post("/admin/booking/<int:bid>")
def booking_status(bid):
    if not auth(): return redirect("/admin/login")
    with db() as c:
        c.execute("UPDATE bookings SET status=? WHERE id=?", (request.form["status"], bid))
    return redirect("/admin")

@app.post("/admin/setting/<key>")
def setting(key):
    if not auth(): return redirect("/admin/login")
    set_setting(key, request.form["value"])
    return redirect("/admin")

threading.Thread(target=scheduler, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
