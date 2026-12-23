"""Runs the gateway against a FAKE WhatsApp. Never touches the real one."""
import base64, email, hashlib, json, os, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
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
        CALLS.append("POST " + s.path); raw = s.rfile.read(int(s.headers["Content-Length"]))
        if s.path == "/send/file":
            m = email.message_from_bytes(b"Content-Type: " + s.headers["Content-Type"].encode() + b"\r\n\r\n" + raw); b = {}
            for x in m.get_payload():
                n = x.get_param("name", header="content-disposition"); b[n] = x.get_payload(decode=True)
                if n == "file": b["fn"] = raw.split(b'filename="')[1].split(b'"')[0].decode()
            b = {k: v if k in ("file", "fn") else v.decode() for k, v in b.items()}
        else: b = json.loads(raw)
        if F["mode"] == "400": return s.r(400, {})
        SENT.append(b)
        if F["mode"] == "500": return s.r(500, {})
        MSG.append({"id": "M%d" % len(SENT), "is_from_me": True, "content": b["message"]} if "message" in b else
                   {"id": "M%d" % len(SENT), "is_from_me": True, "content": b.get("caption") or "x", "media_type": "document", "filename": b["fn"], "file_length": len(b["file"]) - (F["mode"] == "cut")}); s.r(200, {"results": {"message_id": "M%d" % len(SENT)}})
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
ok("only two tools", [t["name"] for t in http({"id": 1, "method": "tools/list"})[1]["result"]["tools"]] == ["whatsapp_send", "whatsapp_send_pdf"])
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
# --- PDF ---
def mk(n=0): h = b"%PDF-1.4\n" + b"%" + b"x" * n + b"\n"; return h + b"xref\n0 1\ntrailer<<>>\nstartxref\n%d\n%%%%EOF\n" % len(h)
b64 = lambda d: base64.b64encode(d).decode(); NAME = "חשבונית מס 300002 - סודי.pdf"; CAP = "כיתוב סודי\nתודה"
pdf = lambda to, d, k, fn=NAME, **x: call("whatsapp_send_pdf", chat_jid=to, filename=fn, pdf_base64=d if isinstance(d, str) else b64(d), idempotency_key=k, **x)
def fresh(mode, **x): os.remove(D + "/state.json"); start(mode, **x); SENT.clear(); MSG.clear()
fresh("self"); ok("pdf, test mode: someone else refused", "מצב בדיקה" in pdf(MIA, mk(), "p-0000001")["ERR"] and not SENT)
A = mk(90000); r = pdf(ME, A, "p-0000002", caption=CAP)
ok("pdf sent once: exact bytes, Hebrew name, caption, message_id after seen", r.get("message_id") == "M1" and SENT == [{"phone": ME, "caption": CAP, "file": A, "fn": NAME}])
ok("pdf same key: not sent again", pdf(ME, A, "p-0000002", caption=CAP).get("message_id") == "M1" and len(SENT) == 1)
ok("pdf same key, other file / name / caption / text: refused", all("הודעה אחרת" in x["ERR"] for x in (pdf(ME, mk(5), "p-0000002", caption=CAP), pdf(ME, A, "p-0000002", "b.pdf", caption=CAP), pdf(ME, A, "p-0000002"), send(ME, "a", "p-0000002"))) and len(SENT) == 1)
start("self"); ok("pdf idempotency survives restart", pdf(ME, A, "p-0000002", caption=CAP).get("message_id") == "M1" and len(SENT) == 1)
fresh("chats"); ok("pdf without caption", pdf(MIA, mk(), "p-0000003").get("message_id") == "M1" and "caption" not in SENT[0]); SENT.clear()
ok("pdf bad recipients refused", all("ERR" in pdf(x, mk(), "p-0000004") for x in ("1@g.us", "status@broadcast", "5@newsletter", "9@bot", "972500000002", "972599999999@s.whatsapp.net")) and not SENT)
c = b64(mk(3000)); ok("not a pdf / cut / letters missing in the middle / bad base64 / url refused", all("ERR" in pdf(MIA, x, "p-0000005") for x in (b"MZ evil", c[:-40], c[:400] + c[2400:], "@@@", "", "https://x.co/a.pdf")) and not SENT)
ok("bad file names refused", all("ERR" in pdf(MIA, mk(), "p-0000006", x) for x in ("a.exe", "a.pdf.exe", "../a.pdf", 'a".pdf', "a\r\nX: 1.pdf", "a\u202efdp.pdf", ".pdf", "a" * 120 + ".pdf")) and not SENT)
ok("caption too long / extra args refused", "ERR" in pdf(MIA, mk(), "p-0000007", caption="א" * 1001) and "ERR" in pdf(MIA, mk(), "p-0000007", file_url="http://x") and not SENT)
ok("3 MB passes, more refused", "message_id" in pdf(MIA, mk(3 * 2**20 - 200), "p-0000008") and "ERR" in pdf(MIA, mk(3 * 2**20 + 9), "p-0000009") and len(SENT) == 1)
def early():
    import socket; k = socket.create_connection(("127.0.0.1", 8799), 5); k.sendall(b"POST /mcp HTTP/1.1\r\nHost: x\r\nX-API-Key: bad\r\nContent-Length: 4000000\r\n\r\n"); d = k.recv(100); k.close(); return b" 401 " in d
ok("wrong key: refused before the file is read", early())
SENT.clear(); R = []; T = [threading.Thread(target=lambda: R.append(pdf(MIA, A, "p-par0001"))) for _ in range(5)]; [t.start() for t in T]; [t.join() for t in T]
ok("5 parallel pdf calls with one key = one file", len(SENT) == 1 and len(R) == 5)
fresh("chats"); [send(MIA, "ת%d" % i, "m-t%06d" % i) for i in range(3)]; [pdf(MIA, mk(i), "m-p%06d" % i) for i in range(2)]
ok("rate limit shared by texts and files", len(SENT) == 5 and "5 הודעות בדקה" in pdf(MIA, mk(9), "m-p000009")["ERR"])
fresh("chats")
for md, k in (("hide", "p-hide001"), ("cut", "p-cut0001")): F["mode"] = md; r = pdf(MIA, mk(), k); F["mode"] = "ok"; ok("pdf %s in chat: no message_id" % md, "message_id" not in r and r["state"] == "sent_unverified")
F["mode"] = "500"; r = pdf(MIA, mk(1), "p-err0001"); F["mode"] = "ok"; ok("pdf unclear failure: same key never resends", r["state"] == "unknown" and pdf(MIA, mk(1), "p-err0001")["state"] == "unknown" and len(SENT) == 3)
P.terminate(); P.wait(); LOG.close(); t = open(D + "/log").read() + open(D + "/state.json").read()
ok("log: only time, recipient hash, key, result", not any(x in t or json.dumps(x)[1:-1] in t for x in ("בדיקה", "מקביל", "נעלם", "סודי", "PDF-1.4", b64(A)[:40], ME.split("@")[0], MIA.split("@")[0], KEY)) and '"key": "k-0000002"' in t)
ok("only 4 GOWA calls ever used", set(CALLS) <= {"GET chats", "GET chat", "POST /send/message", "POST /send/file"})
print("ALL PASS" if not bad else "FAILED %d" % bad)
