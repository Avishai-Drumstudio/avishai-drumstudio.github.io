"""Cloud Shell, after install: one test message to Avishai himself, then a duplicate try and a blocked try. Prints results, never the key."""
import json, os, sys, time, urllib.request, urllib.error
U = "https://studio-link-665912766343.us-central1.run.app/send/mcp"; K = open(os.path.expanduser("~/wasend-key.txt")).read().strip(); ME = sys.argv[1] + "@s.whatsapp.net"
def call(name, args, key=K):
    b = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}).encode()
    try: r = json.loads(urllib.request.urlopen(urllib.request.Request(U, b, {"Content-Type": "application/json", "X-API-Key": key}), timeout=90).read())
    except urllib.error.HTTPError as e: return "HTTP %d" % e.code
    return r.get("error", {}).get("message") or r["result"]["content"][0]["text"]
k = "first-test-" + time.strftime("%Y%m%d%H%M%S"); t = "✅ בדיקת שליחה של יורם (רק אליך)"
print("1 send to self :", call("whatsapp_send", {"chat_jid": ME, "text": t, "idempotency_key": k}))
print("2 same key     :", call("whatsapp_send", {"chat_jid": ME, "text": t, "idempotency_key": k}))
print("3 delete       :", call("whatsapp_message", {"action": "delete", "chat_jid": ME}))
print("4 media arg    :", call("whatsapp_send", {"chat_jid": ME, "text": "x", "idempotency_key": k + "b", "image": "x"}))
print("5 group        :", call("whatsapp_send", {"chat_jid": "1@g.us", "text": "x", "idempotency_key": k + "c"}))
print("6 other person :", call("whatsapp_send", {"chat_jid": "972501234567@s.whatsapp.net", "text": "x", "idempotency_key": k + "d"}))
print("7 no key       :", call("whatsapp_send", {}, key="wrong"))
