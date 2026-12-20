import json,os,secrets,hashlib,threading,urllib.request,sys,time
c=json.load(open('/root/.wa_config.json'))
KEY=secrets.token_urlsafe(32)
os.environ.update(UPSTREAM_URL=c['url'].rstrip('/')+'/mcp',UPSTREAM_USER=c['user'],UPSTREAM_PASS=c['password'],
  API_KEY_SHA256=hashlib.sha256(KEY.encode()).hexdigest(),PORT='8791',RATE_PER_MIN='30',RATE_BURST=os.environ.get('TB','100'))
sys.path.insert(0,'.');import ro_proxy as P
from http.server import ThreadingHTTPServer
srv=ThreadingHTTPServer(('127.0.0.1',8791),P.H);threading.Thread(target=srv.serve_forever,daemon=True).start()
def call(body,key=KEY):
    d=json.dumps(body).encode();h={'Content-Type':'application/json'}
    if key:h['X-API-Key']=key
    try:
        r=urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8791/mcp',data=d,headers=h),timeout=60);return r.status,r.read().decode()
    except urllib.error.HTTPError as e:return e.code,e.read().decode()
tc=lambda n,a:{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":n,"arguments":a}}
res=[]
def chk(label,code_body,expect_ok,expect_upstream_delta):
    b=P.STATS['upstream_calls']
    code,body=code_body()
    d=P.STATS['upstream_calls']-b
    ok=('"error"' not in body[:400]) and code==200
    passed=(ok==expect_ok) and d==expect_upstream_delta
    res.append(passed);print(('PASS' if passed else 'FAIL'),label,code,'upstream+%d'%d,body[:110].replace('\n',' ') if not expect_ok else '(content hidden)')
code,body=call(tc('whatsapp_app',{'action':'status'}));print('status isError:', '"isError": true' in body or '"isError":true' in body, 'logged_in' in body or 'connected' in body.lower())
chk('read: status',lambda:call(tc('whatsapp_app',{'action':'status'})),True,1)
chk('read: list_chats',lambda:call(tc('whatsapp_chat',{'action':'list_chats','limit':2})),True,1)
chk('read: list_contacts',lambda:call(tc('whatsapp_chat',{'action':'list_contacts'})),True,1)
chk('read: get_messages',lambda:call(tc('whatsapp_chat',{'action':'get_messages','chat_jid':'972532854507@s.whatsapp.net','limit':1})),True,1)
chk('block: whatsapp_send',lambda:call(tc('whatsapp_send',{'action':'text','phone':'972532854507','message':'x'})),False,0)
chk('block: archive',lambda:call(tc('whatsapp_chat',{'action':'archive','chat_jid':'x@s.whatsapp.net','archived':True})),False,0)
chk('block: logout',lambda:call(tc('whatsapp_app',{'action':'logout'})),False,0)
chk('block: message tool (read/delete/edit)',lambda:call(tc('whatsapp_message',{'action':'mark_read'})),False,0)
chk('block: group',lambda:call(tc('whatsapp_group',{'action':'list'})),False,0)
chk('block: device_id override',lambda:call(tc('whatsapp_chat',{'action':'list_chats','device_id':'other'})),False,0)
chk('block: extra arg',lambda:call(tc('whatsapp_app',{'action':'status','phone':'1'})),False,0)
chk('block: other method',lambda:call({"jsonrpc":"2.0","id":1,"method":"resources/list"}),False,0)
chk('block: batch',lambda:call([tc('whatsapp_send',{'action':'text'})]),False,0)
chk('block: no key',lambda:call(tc('whatsapp_app',{'action':'status'}),key=None),False,0)
chk('block: wrong key',lambda:call(tc('whatsapp_app',{'action':'status'}),key='nope'),False,0)
code,body=call({"jsonrpc":"2.0","id":1,"method":"tools/list"});print('tools/list:',[t['name']+':'+','.join(t['inputSchema']['properties']['action']['enum']) for t in json.loads(body)['result']['tools']])
# rate limit
P.BURST=5;P._buckets.clear();codes=[call({"jsonrpc":"2.0","id":1,"method":"ping"})[0] for _ in range(15)]
print('rate limit after burst:', 429 in codes, codes.count(429))
print('ALL PASS' if all(res) else 'SOME FAILED')
