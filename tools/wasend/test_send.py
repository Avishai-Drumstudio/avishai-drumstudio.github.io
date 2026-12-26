"""Runs the gateway against a FAKE WhatsApp. Never touches the real one."""
import base64, email, hashlib, json, os, struct, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error, zlib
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
        if s.path in ("/send/file", "/send/image", "/send/sticker"):
            m = email.message_from_bytes(b"Content-Type: " + s.headers["Content-Type"].encode() + b"\r\n\r\n" + raw); b = {}
            for x in m.get_payload():
                n = x.get_param("name", header="content-disposition"); b[n] = x.get_payload(decode=True)
                if n in ("file", "image", "sticker"): b["kind"], b["ct"], b["file"] = n, x.get_content_type(), b.pop(n); b["fn"] = raw.split(b'filename="')[1].split(b'"')[0].decode()
            b = {k: v if k in ("file", "fn", "kind", "ct") else v.decode() for k, v in b.items()}
        else: b = json.loads(raw)
        if F["mode"] == "400": return s.r(400, {})
        if F["mode"] == "noopen": return s.r(500, {"message": "Failed to open image file 'x' for thumbnail generation"})
        SENT.append(b)
        if F["mode"] == "500": return s.r(500, {})
        MSG.append({"id": "M%d" % len(SENT), "is_from_me": True, "content": b["message"]} if "message" in b else
                   {"id": "M%d" % len(SENT), "is_from_me": True, "content": b.get("caption") or "x", "media_type": {"file": "document"}.get(b["kind"], b["kind"]) if F["mode"] != "othertype" else "video", "filename": b["fn"], "file_length": len(b["file"]) - (F["mode"] == "cut")}); s.r(200, {"results": {"message_id": "M%d" % len(SENT)}})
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
ok("only two tools", [t["name"] for t in http({"id": 1, "method": "tools/list"})[1]["result"]["tools"]] == ["whatsapp_send", "whatsapp_send_file"])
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
pdf = lambda to, d, k, fn=NAME, **x: call("whatsapp_send_file", chat_jid=to, file_type="pdf", filename=fn, file_base64=d if isinstance(d, str) else b64(d), idempotency_key=k, **x)
def fresh(mode, **x): os.remove(D + "/state.json"); start(mode, **x); SENT.clear(); MSG.clear()
fresh("self"); ok("pdf, test mode: someone else refused", "מצב בדיקה" in pdf(MIA, mk(), "p-0000001")["ERR"] and not SENT)
A = mk(90000); r = pdf(ME, A, "p-0000002", caption=CAP)
ok("pdf sent once: exact bytes, Hebrew name, caption, message_id after seen", r.get("message_id") == "M1" and SENT == [{"phone": ME, "caption": CAP, "file": A, "fn": NAME, "kind": "file", "ct": "application/pdf"}])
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
# --- image + sticker (small files built here by hand) ---
def ch(n, d): return struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d))
def png(w=4, h=3, x=b""): return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + ch(b"IDAT", zlib.compress(b"\0" * 15) + x) + ch(b"IEND", b"")
def jpg(w=4, h=3): return b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x0b\x08" + struct.pack(">HH", h, w) + b"\x01\x01\x11\x00\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + b"q" * 600 + b"\xff\xd9"
def webp(w=512, h=512, anim=False, n=100):
    c = lambda k, d: k + struct.pack("<I", len(d)) + d + b"\0" * (len(d) & 1)
    v = c(b"VP8L", b"\x2f" + struct.pack("<I", w - 1 | h - 1 << 14) + b"z" * n)
    b = b"WEBP" + (c(b"VP8X", bytes([2, 0, 0, 0]) + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")) + c(b"ANIM", b"\0" * 6) + c(b"ANMF", b"\0" * 16 + v) if anim else v)
    return b"RIFF" + struct.pack("<I", len(b)) + b
fil = lambda to, kind, fn, d, k, **x: call("whatsapp_send_file", chat_jid=to, file_type=kind, filename=fn, file_base64=d if isinstance(d, str) else b64(d), idempotency_key=k, **x)
fresh("self"); ok("image / sticker, test mode: someone else refused", "מצב בדיקה" in fil(MIA, "image", "a.png", png(), "f-0000001")["ERR"] and "מצב בדיקה" in fil(MIA, "sticker", "a.webp", webp(), "f-0000001")["ERR"] and not SENT)
fresh("chats", PER_MIN="60"); r = fil(MIA, "image", "תמונה סודי.png", png(), "f-0000002", caption=CAP)
ok("png sent once: exact bytes, caption, hd", r.get("message_id") == "M1" and SENT == [{"phone": MIA, "caption": CAP, "hd": "true", "kind": "image", "ct": "image/png", "file": png(), "fn": "file.png"}])
ok("image same key: not sent again; other file refused", fil(MIA, "image", "תמונה סודי.png", png(), "f-0000002", caption=CAP).get("message_id") == "M1" and "הודעה אחרת" in fil(MIA, "image", "תמונה סודי.png", png(5), "f-0000002", caption=CAP)["ERR"] and len(SENT) == 1)
SENT.clear(); r = fil(MIA, "image", "a.JPG", jpg(), "f-0000003"); ok("jpg sent", "message_id" in r and SENT[0]["ct"] == "image/jpeg" and SENT[0]["fn"] == "file.jpg")
SENT.clear(); r = fil(MIA, "sticker", "a.webp", webp(), "f-0000004"); ok("sticker sent as a sticker, no caption", "message_id" in r and SENT == [{"phone": MIA, "kind": "sticker", "ct": "image/webp", "file": webp(), "fn": "file.webp"}])
r = fil(MIA, "sticker", "a.webp", webp(anim=True), "f-0000005"); ok("animated sticker sent", "message_id" in r); SENT.clear()
ok("animated sticker: wrong size / too heavy refused", all("512x512" in fil(MIA, "sticker", "a.webp", x, "f-0000006")["ERR"] for x in (webp(300, 300, True), webp(anim=True, n=520000))))
ok("sticker with caption refused", "כיתוב" in fil(MIA, "sticker", "a.webp", webp(), "f-0000006", caption="x")["ERR"])
P2 = png(x=b"y" * 900)
ok("cut or damaged image / sticker refused", all("ERR" in fil(MIA, k, n, x, "f-0000007") for k, n, x in [("image", "a.png", y) for y in (P2[:-20], P2[:200] + P2[500:], b"\x89PNG\r\n\x1a\n", b"GIF89a", b"")] + [("image", "a.jpg", y) for y in (jpg()[:-30], b"\xff\xd8\xff\xd9", b"\xff\xd8\xff" + b"\xff" * 50 + b"\xff\xd9")] + [("sticker", "a.webp", y) for y in (webp()[:-20], webp()[:40] + webp()[60:], b"RIFF", b"RIFF\x04\0\0\0WEBP")]))
ok("type and file must match", all("ERR" in fil(MIA, k, n, x, "f-0000008") for k, n, x in (("image", "a.png", webp()), ("sticker", "a.webp", png()), ("pdf", "a.pdf", png()), ("image", "a.pdf", png()), ("sticker", "a.png", webp()), ("video", "a.mp4", png()), ("", "a.png", png()), ("image", "a.svg", b"<svg/>"))))
ok("huge picture refused, bad recipients refused, url refused", "ERR" in fil(MIA, "image", "a.png", png(60000, 60000), "f-0000009") and "ERR" in fil(MIA, "sticker", "a.webp", webp(4000, 4000), "f-0000009") and all("ERR" in fil(x, "sticker", "a.webp", webp(), "f-0000009") for x in ("1@g.us", "status@broadcast", "5@newsletter", "972599999999@s.whatsapp.net")) and "ERR" in fil(MIA, "image", "a.png", "https://x.co/a.png", "f-0000009"))
ok("nothing was sent by any refused call", not SENT)
MSG.clear(); F["mode"] = "othertype"; r = fil(MIA, "image", "a.png", png(), "f-0000010"); F["mode"] = "ok"; ok("other media type in chat: no message_id", "message_id" not in r and r["state"] == "sent_unverified")
F["mode"] = "noopen"; r = fil(MIA, "image", "a.png", png(), "f-0000011"); F["mode"] = "ok"; ok("picture WhatsApp could not open: clear 'not sent'", "לא נשלחה" in r.get("ERR", ""))
fresh("chats"); [send(MIA, "ת%d" % i, "n-t%06d" % i) for i in range(2)]; pdf(MIA, mk(), "n-p000001"); fil(MIA, "image", "a.png", png(), "n-i000001"); fil(MIA, "sticker", "a.webp", webp(), "n-s000001")
ok("rate limit shared by all types", len(SENT) == 5 and "5 הודעות בדקה" in fil(MIA, "sticker", "a.webp", webp(), "n-s000002")["ERR"])
P.terminate(); P.wait(); LOG.close(); t = open(D + "/log").read() + open(D + "/state.json").read()
ok("log: only time, recipient hash, key, result", not any(x in t or json.dumps(x)[1:-1] in t for x in ("בדיקה", "מקביל", "נעלם", "סודי", "PDF-1.4", b64(A)[:40], ME.split("@")[0], MIA.split("@")[0], KEY)) and '"key": "k-0000002"' in t)
ok("only 6 GOWA calls ever used", set(CALLS) <= {"GET chats", "GET chat", "POST /send/message", "POST /send/file", "POST /send/image", "POST /send/sticker"})
print("ALL PASS" if not bad else "FAILED %d" % bad)
