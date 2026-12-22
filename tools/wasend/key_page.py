# Cloud Shell only: a page (web preview, owner only) with one copy button for ~/wasend-key.txt. Stops by itself after 20 minutes.
import re,os,json,threading
from http.server import *
K=list(dict.fromkeys([open(os.path.expanduser('~/wasend-key.txt')).read().strip()]))
P='''<!doctype html><html dir=rtl lang=he><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>מפתחות</title><style>body{font:18px -apple-system,sans-serif;background:#111;color:#fff;padding:24px;max-width:480px;margin:auto}button{display:block;width:100%%;padding:24px;margin:18px 0;font:700 20px -apple-system,sans-serif;border:0;border-radius:18px;background:#2f7cf6;color:#fff}button.ok{background:#1e9e55}</style><h2>מפתח השליחה ליורם</h2><p>לוחצים, חוזרים ליורם, ״חיבור״, מדביקים.</p><button data-i=0>העתק מפתח שליחה</button><p id=m></p><script>const K=%s;document.querySelectorAll('button').forEach(b=>{const t=b.textContent;b.onclick=async()=>{const k=K[b.dataset.i];let ok=true;try{await navigator.clipboard.writeText(k)}catch(e){const a=document.createElement('textarea');a.value=k;document.body.append(a);a.select();a.setSelectionRange(0,999);ok=document.execCommand('copy');a.remove()}document.querySelectorAll('button').forEach(x=>x.className='');b.className=ok?'ok':'';document.getElementById('m').textContent=ok?'✓ הועתק: '+'מפתח שליחה':'ההעתקה נכשלה'}})</script></html>'''%json.dumps(K)
class H(BaseHTTPRequestHandler):
    def do_GET(s):
        b=P.encode(); ok=s.path.split('?')[0]=='/'
        s.send_response(200 if ok else 404); s.send_header('content-type','text/html; charset=utf-8'); s.send_header('cache-control','no-store'); s.end_headers()
        if ok: s.wfile.write(b)
    def log_message(s,*a): pass
threading.Timer(1200,lambda:os._exit(0)).start()
HTTPServer(('127.0.0.1',8080),H).serve_forever()
