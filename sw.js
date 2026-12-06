/* دواپيديا - service worker */
const V='onshelf-v40'; /* dwp-cats */
const CORE=[
  './','./index.html','./manifest.webmanifest','./icon.svg','./icon-192.png','./icon-512.png',
  './privacy.html','./quiz.html','./otc.html','./eda.html','./esaaf.html','./upd.js'
];
const OFF='<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>أوفلاين</title><body style="font-family:system-ui,Tahoma,sans-serif;background:#f4f7f6;color:#16302d;display:grid;place-items:center;height:100vh;margin:0;text-align:center;padding:24px"><div><div style="font-size:34px">📴</div><h2 style="margin:10px 0 6px;font-size:17px">محتاج نت أول مرة</h2><p style="margin:0;font-size:13px;color:#5d7671;line-height:1.7">القسم ده بيتحمّل أول مرة من النت وبعدها بيشتغل أوفلاين.<br>افتحه مرة واحدة وانت متصل.</p></div></body></html>';

self.addEventListener('install',e=>{
  e.waitUntil(caches.open(V).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()));
});

self.addEventListener('activate',e=>{
  e.waitUntil(
    caches.keys()
      .then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k))))
      .then(()=>self.clients.claim())
  );
});

self.addEventListener('fetch',e=>{
  const r=e.request;
  if(r.method!=='GET')return;
  const u=new URL(r.url);
  if(u.origin!==location.origin)return;
  if(/\/(data|prices|pharmacies)\.json$/.test(u.pathname))return;

  e.respondWith((async()=>{
    const hit=await caches.match(r,{ignoreSearch:true});
    if(hit)return hit;
    try{
      const res=await fetch(r);
      if(res&&res.ok&&res.type==='basic'){
        const c=await caches.open(V);
        await c.put(r,res.clone());
      }
      return res;
    }catch(err){
      if(r.mode==='navigate'){
        if(/\/(drug|quiz|otc|eda|esaaf)\.html$/.test(u.pathname)){
          return new Response(OFF,{status:200,headers:{'Content-Type':'text/html; charset=utf-8'}});
        }
        const shell=await caches.match('./index.html');
        if(shell)return shell;
      }
      return new Response('',{status:504,statusText:'Offline'});
    }
  })());
});
