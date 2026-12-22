"""Runs the gateway against a FAKE WhatsApp. Never touches the real one."""
import hashlib, json, os, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
from http.server import *
ME, MIA = "972500000001@s.whatsapp.net", "972500000002@s.whatsapp.net"; SENT, CALLS, MSG = [], [], []; F = {"mode": "ok"}
class G(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def r(s, c, o): d = json.dumps(o).encode(); s.send_response(c); s.send_header("Content-Length", str(len(d))); s.end_headers(); s.wfile.write(d)
    def do_GET(s):
        CALLS.append("GET " + s.path.split("?")[0].split("/")[1])
        if s.path.startswith("/chats"): return s.r(200, {"results": {"data": [{"jid": ME}, {"jid": MIA}, {"jid": "1@g.us"}]}})
        s.r(200, {"results": {"data": MSG if F["mode"] != "hide" else []}})
    def do_POST(s):
        CALLS.append("POST " + s.path); b = json.loads(s.rfile.read(int(s.headers["Content-Length"])))
        if F["mode"] == "400": return s.r(400, {})
        SENT.append(b)
        if F["mode"] == "500": return s.r(500, {})
        MSG.append({"id": "M%d" % len(SENT), "is_from_me": True, "content": b["message"]}); s.r(200, {"results": {"message_id": "M%d" % len(SENT)}})
g = ThreadingHTTPServer(("127.0.0.1", 0), G); threading.Thread(target=g.serve_forever, daemon=True).start()
KEY = "test-key"; D = tempfile.mkdtemp(); LOG = open(D + "/log", "w"); P = None
def start(mode, **x):
    global P
    if P: P.terminate(); P.wait()
    P = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "send_gate.py")], stderr=LOG, env=dict(os.environ, UPSTREAM="http://127.0.0.1:%d" % g.server_port, UPSTREAM_USER="u", UPSTREAM_PASS="p", SELF_NUMBER=ME.split("@")[0], RECIPIENTS=mode, API_KEY_SHA256=hashlib.sha256(KEY.encode()).hexdigest(), STATE_SALT="s" * 40, STATE_FILE=D + "/state.json", PORT="8799", VERIFY_SEC="2", **x)); time.sleep(.7)
def http(b, key=KEY, path="/mcp"):
    try: r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8799" + path, json.dumps(b).encode(), {"X-API-Key": key} if key else {})); return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, None
def call(n, **a):
    c, r = http({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": n, "arguments": a}})
    if c != 200 or "error" in r: return {"ERR": str(c) + (r and r.get("error", {}).get("message", "") or "")}
    t = r["result"]["content"][0]["text"]; return {"ERR": t} if r["result"]["isError"] else json.loads(t)
send = lambda to, t, k: call("whatsapp_send", chat_jid=to, text=t, idempotency_key=k)
bad = 0
def ok(l, c):
    global bad; bad += not c; print("PASS" if c else "FAIL", l)
start("self")
ok("no key / wrong key = 401", http({}, None)[0] == 401 and http({}, "x")[0] == 401); ok("other paths = 404", http({}, path="/send/message")[0] == 404)
ok("only one tool", [t["name"] for t in http({"id": 1, "method": "tools/list"})[1]["result"]["tools"]] == ["whatsapp_send"])
ok("test mode: someone else refused, nothing sent", "מצב בדיקה" in send(MIA, "היי", "k-0000001")["ERR"] and not SENT)
r = send(ME, "בדיקה\nשורה 2", "k-0000002"); ok("sent once, message_id only after seen in chat", r.get("message_id") == "M1" and r["state"] == "delivered_to_chat" and SENT == [{"phone": ME, "message": "בדיקה\nשורה 2"}])
r = send(ME, "בדיקה\nשורה 2", "k-0000002"); ok("same key again: not sent again", len(SENT) == 1 and r.get("message_id") == "M1" and "לא נשלח שוב" in r["note"])
ok("same key, other text: refused", "הודעה אחרת" in send(ME, "אחר", "k-0000002")["ERR"] and len(SENT) == 1)
start("self"); ok("idempotency survives restart", send(ME, "בדיקה\nשורה 2", "k-0000002").get("message_id") == "M1" and len(SENT) == 1)
os.remove(D + "/state.json"); start("chats"); SENT.clear(); MSG.clear()
for x in ("1@g.us", "status@broadcast", "5@newsletter", "9@bot", "972500000003@s.whatsapp.net,1@g.us", "מיה", "972500000002", "0@s.whatsapp.net"): ok("bad recipient refused: " + x, "ERR" in send(x, "היי", "k-bad-0001"))
ok("not an existing chat: refused", "צ'אט קיים" in send("972599999999@s.whatsapp.net", "היי", "k-x000001")["ERR"])
ok("empty / too long / control chars / bad key refused", all("ERR" in send(MIA, t, "k-t000001") for t in (" ", "א" * 2001, "a\x00b")) and "ERR" in send(MIA, "a", "short") and not SENT)
blk = [call(t, chat_jid=MIA, action="delete") for t in ("whatsapp_message", "whatsapp_chat", "whatsapp_delete")] + [call("whatsapp_send", chat_jid=MIA, text="a", idempotency_key="k-y000001", media="x")]
ok("delete/edit/archive/media/extra args blocked before GOWA", all("ERR" in x for x in blk) and not SENT)
ok("other methods blocked", "error" in http({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})[1] and "error" in http([{"method": "tools/call"}])[1])
R = []; T = [threading.Thread(target=lambda: R.append(send(MIA, "מקביל", "k-par0001"))) for _ in range(6)]; [t.start() for t in T]; [t.join() for t in T]
ok("6 parallel calls with one key = one message", len(SENT) == 1)
for i in range(4): send(MIA, "ר%d" % i, "k-rate%04d" % i)
ok("rate limit 5 per minute", len(SENT) == 5 and "5 הודעות בדקה" in send(MIA, "שישי", "k-rate0099")["ERR"])
os.remove(D + "/state.json"); start("chats", PER_MIN="100"); SENT.clear(); MSG.clear()
for i in range(60): send(MIA, "ש%d" % i, "k-h%06d" % i)
ok("rate limit 60 per hour", len(SENT) == 60 and "60 הודעות בשעה" in send(MIA, "x", "k-h999999")["ERR"])
os.remove(D + "/state.json"); start("chats"); SENT.clear(); MSG.clear()
F["mode"] = "hide"; r = send(MIA, "נעלם", "k-hide0001"); F["mode"] = "ok"; ok("not seen in chat: no message_id", "message_id" not in r and r["state"] == "sent_unverified")
F["mode"] = "500"; r = send(MIA, "תקלה", "k-err00001"); F["mode"] = "ok"; ok("unclear failure: unknown, same key never resends", r["state"] == "unknown" and send(MIA, "תקלה", "k-err00001")["state"] == "unknown" and len(SENT) == 2)
F["mode"] = "400"; ok("clear refusal reported", "לא נשלחה" in send(MIA, "סירוב", "k-ref00001")["ERR"]); F["mode"] = "ok"
P.terminate(); P.wait(); LOG.close(); t = open(D + "/log").read() + open(D + "/state.json").read()
ok("log: only time, recipient hash, key, result", not any(x in t or json.dumps(x)[1:-1] in t for x in ("בדיקה", "מקביל", "נעלם", ME.split("@")[0], MIA.split("@")[0], KEY)) and '"key": "k-0000002"' in t)
ok("only 3 GOWA calls ever used", set(CALLS) <= {"GET chats", "GET chat", "POST /send/message"})
print("ALL PASS" if not bad else "FAILED %d" % bad)
