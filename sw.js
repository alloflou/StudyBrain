// Garde l'appli disponible hors ligne. data.json : réseau d'abord (nouveaux exercices), cache sinon.
const C='revisions-v3';
const CORE=['./','index.html','data.json','manifest.json','icon-180.png','icon-192.png','icon-512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  const r=e.request;if(r.method!=='GET')return;
  const u=new URL(r.url);
  if(u.origin!==location.origin&&!/fonts\.(googleapis|gstatic)\.com$/.test(u.hostname))return;
  const fresh=u.origin===location.origin&&(u.pathname.endsWith('data.json')||u.pathname.endsWith('/')||u.pathname.endsWith('index.html'));
  if(fresh){
    e.respondWith(fetch(r).then(res=>{const k=res.clone();caches.open(C).then(c=>c.put(u.pathname.endsWith('data.json')?'data.json':r,k));return res})
      .catch(()=>caches.match(u.pathname.endsWith('data.json')?'data.json':r).then(m=>m||caches.match('index.html'))));
    return;
  }
  e.respondWith(caches.match(r).then(m=>m||fetch(r).then(res=>{if(res.ok||res.type==='opaque'){const k=res.clone();caches.open(C).then(c=>c.put(r,k))}return res})));
});
