"""Cloud Shell: connect like an MCP client through studio-link. Prints status codes and timings only, never the key."""
import json, os, time, urllib.request, urllib.error
U = "https://studio-link-665912766343.us-central1.run.app/send/mcp"; K = open(os.path.expanduser("~/wasend-key.txt")).read().strip()
def go(method, body=None, extra=None):
    h = {"X-API-Key": K, "Accept": "application/json, text/event-stream", "Content-Type": "application/json", "MCP-Protocol-Version": "2025-06-18"}; h.update(extra or {})
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(U, json.dumps(body).encode() if body is not None else None, h, method=method), timeout=30); d = r.read().decode(); c = r.status; ct = r.headers.get("Content-Type")
    except urllib.error.HTTPError as e: d = e.read().decode(); c = e.code; ct = e.headers.get("Content-Type")
    except Exception as e: d = type(e).__name__; c = "-"; ct = ""
    return c, ct, round(time.time() - t, 2), d[:160]
print("init   ", go("POST", {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "probe", "version": "1"}}}))
print("notif  ", go("POST", {"jsonrpc": "2.0", "method": "notifications/initialized"}))
c = go("POST", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}); print("list   ", c[:3], [t["name"] for t in json.loads(c[3] + "" if False else go("POST", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})[3] or "{}").get("result", {}).get("tools", [])] if c[0] == 200 else c)
print("GET    ", go("GET"))
print("DELETE ", go("DELETE"))
print("noAuth ", go("POST", {"jsonrpc": "2.0", "id": 1, "method": "initialize"}, {"X-API-Key": ""}))
print("bearer ", go("POST", {"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"X-API-Key": "", "Authorization": "Bearer " + K}))
for p in ("/.well-known/oauth-protected-resource/send/mcp", "/.well-known/oauth-protected-resource"):
    try: print(p, urllib.request.urlopen(U.rsplit("/send", 1)[0] + p, timeout=15).status)
    except urllib.error.HTTPError as e: print(p, e.code)
