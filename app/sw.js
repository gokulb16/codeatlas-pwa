// Only public app and catalog assets are cached. No profile or Ollama data.
const CACHE='codeatlas-hourly-__BUILD_ID__';
const ROOT=new URL('./',self.location.href);
const ASSETS=['./','./index.html','./style.css','./catalog.js','./app.js','./practice.js','./local-ai.js','./manifest.webmanifest','./icon-180.png','./icon-192.png','./icon-512.png','./catalog-snapshot.json'];
const absolute=p=>new URL(p,ROOT).href;
const FEED=absolute('./catalog-snapshot.json');
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS.map(p=>new Request(absolute(p),{cache:'reload'})))).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>(k.startsWith('codeatlas-hourly-')||k.startsWith('codeatlas-offline-'))&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(e.request.method!=='GET'||u.origin!==ROOT.origin||!u.pathname.startsWith(ROOT.pathname))return;
 const target=new URL(u.pathname,u.origin).href;
 if(target===FEED){
  e.respondWith((async()=>{const c=await caches.open(CACHE);
    try{const r=await fetch(e.request);if(!r.ok)throw Error('Feed unavailable');await c.put(FEED,r.clone());return r;}
    catch{const old=await c.match(FEED);if(!old)return new Response('Feed unavailable',{status:503});const headers=new Headers(old.headers);headers.set('x-codeatlas-cache','offline');return new Response(old.body,{status:200,headers})}
  })());return;
 }
 if(e.request.mode==='navigate'){e.respondWith(caches.open(CACHE).then(c=>c.match(absolute('./index.html'))).then(r=>r||fetch(e.request)));return}
 if(ASSETS.map(absolute).includes(target))e.respondWith(caches.open(CACHE).then(c=>c.match(target)).then(r=>r||fetch(e.request)));
});
