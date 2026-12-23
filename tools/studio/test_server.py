"""Runs the server against a fake Google (in memory). No real data is touched."""
import hashlib, json, os, sys, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit, parse_qs
KEY = "muse-key"
os.environ.update(SHEET_ID="S", CALENDAR_ID="calendar@example.com", FIREBASE_PROJECT="p", OWNERS="owner@example.com", ORIGINS="https://app", API_KEY_SHA256=hashlib.sha256(KEY.encode()).hexdigest(),
                  G_SHEET="http://127.0.0.1:9101", G_CAL="http://127.0.0.1:9101", POLL_SEC="3600")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import server as S
H = ["id", "סוג", "תאריך", "מקום", "לקוח/זוג", "מחיר", 'מע"מ', "סטטוס תשלום", "מחליף", "תוספת מרחק"]
DATA = [H, ["g1", "חתונה", "2026-12-01", "אולם", "א", "1200", '+ מע"מ', "ממתין", "", "100"], ["g2", "חתונה", "2027-01-05", "גן", "ב", "1400", '+ מע"מ', "עתידי", "", ""], ["g3", "חתונה", "2026-12-02", "x", "ג", "1000", "ללא", "שולם", "", ""], ["g4", "חתונה", "2027-01-06", "x", "ד", "1000", "ללא", "עתידי", "רועי", ""]]
RQ = [["upd-1", "עדכון", "g1", "מחיר", "1300", "", "ממתין"]]; CALLS = []; FLAKY = [0]


class G(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def go(s, m):
        n = int(s.headers.get("Content-Length") or 0); b = json.loads(s.rfile.read(n)) if n else None; u = unquote(s.path); CALLS.append((m, u, b)); st, r = 200, {}
        if FLAKY[0]: FLAKY[0] -= 1; st = 503
        elif "/events" in u: r = {"items": [{"summary": "רופא", "start": {"dateTime": "2027-01-07T10:00:00+02:00"}}] if "2027-01-07T00" in u and "timeMin=2027-01-07" in u else []} if m == "GET" else {"id": "e1"}
        elif ":append" in u: RQ.extend(b["values"])
        elif ":clear" in u: pass
        elif m == "GET" and "נתונים" in u: r = {"values": DATA}
        elif m == "GET" and "בקשות" in u: r = {"values": RQ}
        d = json.dumps(r).encode(); s.send_response(st); s.send_header("Content-Length", str(len(d))); s.end_headers(); s.wfile.write(d)
    do_GET = lambda s: s.go("GET"); do_POST = lambda s: s.go("POST"); do_PUT = lambda s: s.go("PUT"); do_PATCH = lambda s: s.go("PATCH"); do_DELETE = lambda s: s.go("DELETE")


S.bearer = lambda: "T"
def fake(t):
    if t == "good": return {"email": "owner@example.com", "email_verified": True, "exp": time.time() + 999}
    if t == "friend": return {"email": "friend@example.com", "email_verified": True, "exp": time.time() + 999}
    if t == "unver": return {"email": "owner@example.com", "email_verified": False}
    raise ValueError
REAL = S.verify; S.verify = fake
for h, p in ((G, 9101), (S.H, 9102)): threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", p), h).serve_forever, daemon=True).start()


def call(path, body=None, tok="good", hdr=None, m=None):
    r = urllib.request.Request("http://127.0.0.1:9102" + path, data=None if body is None else json.dumps(body).encode(), method=m or ("GET" if body is None else "POST"), headers={**({"Authorization": "Bearer " + tok} if tok else {}), "Origin": "https://app", **(hdr or {})})
    try:
        with urllib.request.urlopen(r) as x: return x.status, json.loads(x.read() or b"null"), x.headers
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"null"), e.headers
def tool(n, **a):
    c, j, _ = call("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": n, "arguments": a}}, tok=KEY); r = j["result"]; t = r["content"][0]["text"]
    return (r["isError"], t if r["isError"] else json.loads(t))
bad = 0
def ok(n, x):
    global bad; bad += not x; print("PASS" if x else "FAIL", n)


ok("health open", call("/health", tok=None)[0] == 200)
for t in (None, "junk", "friend", "unver"): ok(f"app refused: {t}", call("/inbox", tok=t)[0] == 401)
try: REAL("a.b.c"); ok("forged token refused by real verifier", False)
except Exception: ok("forged token refused by real verifier", True)
ok("muse key cannot use app door", call("/sheet", {"m": "GET", "p": "/values/נתונים!A1:B2"}, tok=KEY)[0] == 401); ok("app token cannot use muse door", call("/mcp", {}, tok="good")[0] == 401)
c, j, h = call("/inbox"); ok("inbox", j["values"] == RQ and h["Access-Control-Allow-Origin"] == "https://app"); ok("no cors for strangers", call("/inbox", hdr={"Origin": "https://evil"})[2].get("Access-Control-Allow-Origin") is None)
n = len(CALLS); t0 = time.time(); [call("/inbox") for _ in range(20)]; ok(f"cached inbox ({(time.time() - t0) / 20 * 1000:.0f} ms)", len(CALLS) == n)
sh = lambda m, p, b=None: call("/sheet", {"m": m, "p": p, "b": b}); cal = lambda m, p, b=None: call("/cal", {"m": m, "p": p, "b": b})
for p in ("/values/אחר!A1:B2", "/values/../x", "?fields=x&y", "/values/נתונים!A1?x=1"): ok("sheet blocked " + p, sh("GET", p)[0] == 400)
for m, p in (("GET", "/calendars/other@x/events"), ("POST", "/calendars/primary/acl"), ("DELETE", "/calendars/primary/events"), ("GET", "/calendars/primary/events/../acl"), ("PUT", "/calendars/primary/events/a")): ok(f"cal blocked {m} {p}", cal(m, p)[0] == 400)
CALLS.clear(); r = sh("PUT", "/values/נתונים!A1?valueInputOption=RAW", {"values": [["a"], ["b"]], "replaceAll": True})[1]; ok("replace writes then clears tail", r["status"] == 200 and [(x[0], x[1].split("/")[-1].split("?")[0]) for x in CALLS] == [("PUT", "נתונים!A1"), ("POST", "נתונים!A3:Z:clear")])
CALLS.clear(); cal("POST", "/calendars/primary/events?sendUpdates=none", {"summary": "x", "attendees": [{"email": "a@b"}]}); ok("no guests, right calendar", "attendees" not in CALLS[0][2] and "/calendars/calendar@example.com/events" in CALLS[0][1])
FLAKY[0] = 2; ok("read survives google hiccup", sh("GET", "/values/נתונים!A1:Z9")[1]["status"] == 200)
FLAKY[0] = 1; CALLS.clear(); r = cal("POST", "/calendars/primary/events", {"summary": "x"})[1]; ok("event creation never retried (no duplicates)", r["status"] == 503 and len(CALLS) == 1)
ok("tools list", [t["name"] for t in call("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, tok=KEY)[1]["result"]["tools"]] == list(S.TOOLS)); ok("X-API-Key works", call("/mcp", {"id": 1, "method": "ping"}, tok=None, hdr={"X-API-Key": KEY})[0] == 200)
ok("gigs", [g["id"] for g in tool("studio_gigs", **{"from": "2027-01-01", "to": "2027-01-31"})[1]["gigs"]] == ["g2", "g4"])
d = tool("studio_check_dates", dates=["2027-01-05", "2027-01-06", "2027-01-07"])[1]["dates"]; ok("dates: busy / sub plays / calendar event", [x["playing"] for x in d] == [True, False, False] and d[2]["google_calendar"][0]["title"] == "רופא" and d[2]["note"])
o = tool("studio_owed")[1]; ok("owed 1300*1.18 = 1534", o["total"] == 1534 and [g["id"] for g in o["gigs"]] == ["g1"])
n = len(RQ); e, r = tool("studio_request", action="עדכון", gig_id="g2", changes={"מחיר": 1500, "הערות": "=IMPORT()"}, note="בדיקה"); ok("request is pending, two rows", not e and len(RQ) == n + 2 and {x[6] for x in RQ[n:]} == {"ממתין"} and RQ[n][0] == RQ[n + 1][0])
ok("raw append (no formulas)", any(":append?valueInputOption=RAW" in x[1] for x in CALLS)); ok("status", tool("studio_request_status", request_ids=[r["request_id"], "zz"])[1]["not_found"] == ["zz"]); ok("app sees it at once", call("/inbox")[1]["values"][-1][0] == r["request_id"])
e, r = tool("studio_request", action="עדכון", gig_id="g2", changes={"מחיר": 1700}, avishai_told_me=True); ok("direct edit when he said so", not e and RQ[-1][6] == "מאושר במיוז"); ok("muse sees it at once", [g["מחיר"] for g in tool("studio_gigs", **{"from": "2027-01-05", "to": "2027-01-05"})[1]["gigs"]] == ["1700"])
e, r = tool("studio_request", action="הוספה", changes={"סוג": "חתונה", "תאריך": "2027-02-02"}, avishai_told_me=True); ok("new gig blocks the date at once", tool("studio_check_dates", dates=["2027-02-02"])[1]["dates"][0]["playing"])
e, r = tool("studio_request", action="מחיקה", gig_id="g2", avishai_told_me=True); ok("deleting still waits for his tap", RQ[-1][6] == "ממתין"); ok("refused: told_me as text", tool("studio_request", action="מחיקה", gig_id="g2", avishai_told_me="true")[0])
for n_, a in (("unknown gig", dict(action="עדכון", gig_id="zz", changes={"מחיר": "1"})), ("unknown field", dict(action="עדכון", gig_id="g2", changes={"סטטוס": "מאושר"})), ("bad date", dict(action="הוספה", changes={"סוג": "חתונה", "תאריך": "5.1.27"})), ("extra arg", dict(action="מחיקה", gig_id="g2", status="מאושר"))): ok("refused: " + n_, tool("studio_request", **a)[0])
e, r = tool("studio_request", action="הוספה", changes={"סוג": "חתונה", "תאריך": "2027-03-03", "מחיר": 1000}, avishai_told_me=True); gid = r["gig_id"]
e2, r2 = tool("studio_request", action="עדכון", gig_id=gid, changes={"מחיר": 1400}, avishai_told_me=True); ok("new gig can be updated at once", not e and not e2 and gid.startswith("mz-") and [g["מחיר"] for g in tool("studio_gigs", **{"from": "2027-03-03", "to": "2027-03-03"})[1]["gigs"]] == ["1400"])
ok("bank: not set yet", tool("studio_bank_message", gig_ids=["g1"])[0])
ok("bank: muse cannot set it", call("/bank", {"bank": {"account": "1"}}, tok=KEY)[0] == 401)
ok("bank: app sets it", call("/bank", {"bank": {"owner": "אבישי", "bank": "פועלים 12", "branch": "600", "account": "123456", "bit": ""}, "text": ""})[0] == 200)
e, r = tool("studio_bank_message", gig_ids=["g1"], name="דני"); ok("bank message", not e and "123456" in r["message"] and "דני" in r["message"] and r["total"] == 1534 and "ביט" not in r["message"])
ok("bank: only owed gigs", tool("studio_bank_message", gig_ids=["g3"])[0])
for _ in range(25): call("/inbox", tok="junk")
ok("brute force blocked", call("/inbox", tok="junk")[0] == 429)
print("ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
