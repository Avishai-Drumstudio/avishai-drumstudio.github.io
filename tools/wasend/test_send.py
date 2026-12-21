"""Runs the gateway against a FAKE WhatsApp. Never touches the real one."""
import hashlib, json, os, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
from http.server import *
from urllib.parse import unquote
ME, MIA = "972500000001", "972500000002"; SENT, CALLS, MSG = [], [], []; F = {"mode": "ok"}
class G(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def r(s, c, o): d = json.dumps(o).encode(); s.send_response(c); s.send_header("Content-Length", str(len(d))); s.end_headers(); s.wfile.write(d)
    def do_GET(s):
        CALLS.append("GET " + s.path.split("?")[0].split("/")[1])
        if s.path.startswith("/chats"): return s.r(200, {"results": {"data": [{"jid": ME + "@s.whatsapp.net", "name": "אני"}, {"jid": MIA + "@s.whatsapp.net", "name": "מיה"}, {"jid": "1@g.us", "name": "ק"}]}})
        s.r(200, {"results": {"data": MSG if F["mode"] != "hide" else []}})
    def do_POST(s):
        CALLS.append("POST " + s.path); b = json.loads(s.rfile.read(int(s.headers["Content-Length"])))
        if F["mode"] == "400": return s.r(400, {"code": "X"})
        SENT.append(b); 
        if F["mode"] == "500": return s.r(500, {"code": "X"})
        MSG.append({"id": "M%d" % len(SENT), "is_from_me": True, "content": b["message"]}); s.r(200, {"results": {"message_id": "M%d" % len(SENT)}})
g = ThreadingHTTPServer(("127.0.0.1", 0), G); threading.Thread(target=g.serve_forever, daemon=True).start()
KEY = "test-key"; D = tempfile.mkdtemp(); LOG = open(D + "/log", "w"); P = None
def start(mode, **x):
    global P
    if P: P.terminate(); P.wait()
    P = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "send_gate.py")], stderr=LOG, env=dict(os.environ, UPSTREAM="http://127.0.0.1:%d" % g.server_port, UPSTREAM_USER="u", UPSTREAM_PASS="p", SELF_NUMBER=ME, RECIPIENTS=mode, API_KEY_SHA256=hashlib.sha256(KEY.encode()).hexdigest(), STATE_SALT="s" * 40, STATE_FILE=D + "/state.json", PORT="8799", VERIFY_SEC="2", **dict({"MIN_GAP_SEC": "0"}, **x))); time.sleep(.7)
def http(b, key=KEY, path="/mcp"):
    try: r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8799" + path, json.dumps(b).encode(), {"X-API-Key": key} if key else {})); return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, None
def call(n, **a):
    c, r = http({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": n, "arguments": a}})
    if c != 200 or "error" in r: return {"ERR": str(c)}
    t = r["result"]["content"][0]["text"]; return {"ERR": t} if r["result"]["isError"] else json.loads(t)
prep = lambda to, t: call("whatsapp_prepare", to=to, text=t)
send = lambda i, to, t, ok=True: call("whatsapp_send", draft_id=i, to=to, text=t, avishai_approved=ok)
bad = 0
def ok(l, c):
    global bad; bad += not c; print("PASS" if c else "FAIL", l)
start("self")
ok("no key / wrong key = 401", http({}, None)[0] == 401 and http({}, "x")[0] == 401); ok("other paths = 404", http({}, path="/send/message")[0] == 404)
ok("test mode: another person refused", "מצב בדיקה" in prep(MIA, "היי").get("ERR", ""))
d = prep("050-000-0001", "בדיקה\nשורה 2"); ok("prepare sends nothing, shows name+text", d.get("sent") is False and d["to"] == ME and d["recipient_name"] == "אני" and d["text"] == "בדיקה\nשורה 2" and not SENT)
i = d["draft_id"]
ok("no approval = refused", "ERR" in send(i, ME, "בדיקה\nשורה 2", False)); ok("changed text refused", "שונים" in send(i, ME, "בדיקה")["ERR"]); ok("changed recipient refused", "שונים" in send(i, MIA, "בדיקה\nשורה 2")["ERR"]); ok("still nothing sent", not SENT)
r = send(i, ME, "בדיקה\nשורה 2"); ok("sent once, confirmed in chat", r.get("confirmed_in_chat") is True and len(SENT) == 1 and SENT[0] == {"phone": ME + "@s.whatsapp.net", "message": "בדיקה\nשורה 2"})
ok("same draft again refused", "כבר טופלה" in send(i, ME, "בדיקה\nשורה 2")["ERR"]); ok("same text, new draft refused", "כפילות" in prep(ME, " בדיקה שורה 2 ")["ERR"])
start("self"); ok("duplicate protection survives restart", "כפילות" in prep(ME, "בדיקה\nשורה 2")["ERR"] and call("whatsapp_send_status", draft_id=i)["state"] == "נשלח ואומת בצ'אט")
os.remove(D + "/state.json"); start("chats"); SENT.clear(); MSG.clear()
ok("live mode: stranger refused", "אין לאבישי צ'אט" in prep("972509999999", "היי")["ERR"])
for x in ("1@g.us", "status@broadcast", "5@newsletter", "9@bot", "מיה", MIA + "," + ME, "123"): ok("bad recipient refused: " + x, "ERR" in prep(x, "היי"))
ok("empty / too long / control chars refused", all("ERR" in prep(MIA, t) for t in (" ", "א" * 2001, "a\x00b"))); ok("extra argument refused", "ERR" in call("whatsapp_prepare", to=MIA, text="a", image="x"))
ok("no other tools", all("ERR" in call(t) for t in ("whatsapp_delete", "whatsapp_message", "whatsapp_chat")) and [t["name"] for t in http({"id": 1, "method": "tools/list"})[1]["result"]["tools"]] == ["whatsapp_prepare", "whatsapp_send", "whatsapp_send_status"])
d = prep(MIA, "מקביל"); R = []; T = [threading.Thread(target=lambda: R.append(send(d["draft_id"], MIA, "מקביל"))) for _ in range(6)]; [t.start() for t in T]; [t.join() for t in T]; ok("6 parallel sends = one message", len(SENT) == 1 and sum("ERR" not in x for x in R) == 1)
time.sleep(6); start("chats")
F["mode"] = "500"; d = prep(MIA, "לא ידוע"); r = send(d["draft_id"], MIA, "לא ידוע"); ok("unclear failure: unknown, not retried", r["state"] == "לא ידוע" and "כפילות" in prep(MIA, "לא ידוע")["ERR"])
F["mode"] = "400"; d = prep(MIA, "סירוב"); r = send(d["draft_id"], MIA, "סירוב"); F["mode"] = "ok"; ok("clear refusal: may prepare again", "לא נשלחה" in r["ERR"] and "draft_id" in prep(MIA, "סירוב"))
F["mode"] = "hide"; d = prep(MIA, "נעלם"); r = send(d["draft_id"], MIA, "נעלם"); F["mode"] = "ok"; ok("not seen in chat: not reported as confirmed", r["confirmed_in_chat"] is False and "לא לשלוח שוב" in r["note"])
d = prep(MIA, "רביעי"); send(d["draft_id"], MIA, "רביעי"); ok("limit per person", "לאותו אדם" in prep(MIA, "חמישי")["ERR"])
d = prep(ME, "ח"); send(d["draft_id"], ME, "ח"); ok("limit per 10 minutes", "10 דקות" in prep(ME, "ט")["ERR"])
os.remove(D + "/state.json"); start("chats", MIN_GAP_SEC="5"); d = prep(MIA, "א1"); send(d["draft_id"], MIA, "א1"); ok("gap between messages", "שניות" in prep(MIA, "א2")["ERR"])
P.terminate(); P.wait(); LOG.close(); t = open(D + "/log").read() + open(D + "/state.json").read()
ok("log + state: no text, number or key", not any(x in t or json.dumps(x)[1:-1] in t for x in ("בדיקה", "מקביל", "א1", ME, MIA, KEY, "מיה"))); ok("only 3 upstream calls used", set(CALLS) == {"GET chats", "GET chat", "POST /send/message"})
print("ALL PASS" if not bad else "FAILED %d" % bad)
