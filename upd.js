/* دواپيديا - تنبيه التحديث */
(function(){
  if(!('serviceWorker' in navigator))return;
  var had=!!navigator.serviceWorker.controller,shown=false;
  function show(){
    if(shown||!document.body)return;shown=true;
    var b=document.createElement('button');
    b.type='button';b.id='upd-bar';b.textContent='في تحديث جديد، اضغط للتحديث';
    b.setAttribute('style','position:fixed;left:12px;right:12px;bottom:84px;z-index:99999;background:#0f766e;color:#fff;border:0;border-radius:12px;padding:13px 16px;font:600 14px system-ui,Tahoma,sans-serif;box-shadow:0 6px 20px rgba(0,0,0,.3);cursor:pointer');
    b.onclick=function(){location.reload()};
    document.body.appendChild(b);
  }
  navigator.serviceWorker.addEventListener('controllerchange',function(){if(had)show();else had=true;});
  function chk(){try{navigator.serviceWorker.getRegistration().then(function(r){if(r)r.update().catch(function(){})}).catch(function(){})}catch(e){}}
  chk();
  document.addEventListener('visibilitychange',function(){if(document.visibilityState==='visible')chk()});
})();
