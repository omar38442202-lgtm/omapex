/* OM Apex service worker: offline shell for the hosted site.
   Network first (a new build shows up immediately), cache fallback when offline. */
const V='omapex-202612081955';
const SHELL=['./','./index.html','./manifest.json','./version.json','./icons/icon-192.png','./icons/icon-512.png','./icons/icon-maskable-512.png'];
self.addEventListener('install',e=>{e.waitUntil(installSW())});
self.addEventListener('activate',e=>{e.waitUntil(activateSW())});
self.addEventListener('fetch',e=>{const req=e.request;
  if(req.method!=='GET')return;
  let u;try{u=new URL(req.url)}catch(err){return}
  if(u.origin!==location.origin)return;
  e.respondWith(handle(req))});
async function installSW(){const c=await caches.open(V);try{await c.addAll(SHELL)}catch(err){}await self.skipWaiting()}
async function activateSW(){const ks=await caches.keys();await Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)));await self.clients.claim()}
async function handle(req){const c=await caches.open(V);
  try{const r=await fetch(req,{cache:'no-cache'});if(r&&r.ok&&r.type!=='opaque'){c.put(req,r.clone()).catch(()=>{})}return r}
  catch(err){const hit=await c.match(req,{ignoreSearch:true});if(hit)return hit;
    if(req.mode==='navigate'){const idx=await c.match('./index.html');if(idx)return idx}
    return new Response('',{status:503,statusText:'offline'})}}
