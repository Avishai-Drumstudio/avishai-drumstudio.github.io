// תום – service worker: מעטפת מהירה + התראות
const V='tom-v31',SHELL=['./','index.html','manifest.webmanifest','icon-192.png','apple-touch-icon.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V&&k!=='tom-cfg').map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
 e.respondWith(caches.open(V).then(c=>fetch(e.request,{cache:'no-cache'}).then(r=>{if(r.ok)c.put(e.request,r.clone());return r}).catch(()=>c.match(e.request,{ignoreSearch:true}))))});
async function cfg(){try{const r=await (await caches.open('tom-cfg')).match('cfg');return r?await r.json():{}}catch(e){return{}}}
self.addEventListener('push',e=>{e.waitUntil((async()=>{let title='תום',body='יש לך הודעה חדשה',tag='tom',mid='';
 try{const c=await cfg();if(c.k){const r=await fetch(c.api+'?a=feed&limit=10&k='+encodeURIComponent(c.k)+'&since='+encodeURIComponent(c.seen||''));const j=await r.json();
  let m=(j.items||[]).filter(x=>x.from!=='me');if(!m.length){const j2=await (await fetch(c.api+'?a=feed&limit=10&k='+encodeURIComponent(c.k))).json();m=(j2.items||[]).filter(x=>x.from!=='me').slice(-1)}if(m.length){const last=m[m.length-1];body=last.text.slice(0,180);tag='tom-'+last.id;mid=last.id;if(m.length>1)title='תום ('+m.length+')'}}}catch(err){}
 await self.registration.showNotification(title,{body,tag,icon:'icon-192.png',badge:'icon-192.png',data:{url:'./#chat',id:mid}})})())});
self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil((async()=>{const mid=(e.notification.data||{}).id||'';try{const cc=await caches.open('tom-cfg');await cc.put('goto',new Response(String(Date.now())));await cc.put('gotoid',new Response(String(mid)))}catch(x){}const cs=await clients.matchAll({type:'window',includeUncontrolled:true});
 for(const c of cs){if('focus' in c){c.postMessage({open:'chat',id:mid});c.postMessage('open-chat');return c.focus()}}const c=await cfg();return clients.openWindow('./?k='+encodeURIComponent(c.k||'')+'#chat')})())});
