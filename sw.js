// 앱 파일을 저장해 두고 인터넷 없이도 열리게 한다. 온라인이면 새 버전을 먼저 받는다.
const C='gagyebu-3',F=['./','manifest.json','font.woff2','icon-green-192.png','icon-green-512.png','icon-green-maskable.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(F.map(u=>new Request(u,{cache:'reload'})))).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('gagyebu-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET'||new URL(e.request.url).origin!==location.origin)return;
  if(e.request.mode==='navigate')e.respondWith((async()=>{const c=await caches.open(C),t=new AbortController(),h=setTimeout(()=>t.abort(),3000);
    try{const r=await fetch('./',{signal:t.signal,cache:'no-cache'});if(r.ok)await c.put('./',r.clone());else throw 0;return r}catch(_){return(await c.match('./'))||fetch(e.request)}finally{clearTimeout(h)}})());
  else e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request)));
});
