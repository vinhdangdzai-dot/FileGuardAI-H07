(() => {
  'use strict';
  const region=document.getElementById('toast-region');
  window.fileGuardToast=(message,tone='info')=>{
    if(!region || typeof message!=='string' || !message.trim()) return;
    const item=document.createElement('div');item.className=`soc-toast ${tone}`;item.setAttribute('role','status');item.textContent=message.slice(0,500);region.append(item);
    window.setTimeout(()=>item.remove(),5000);
  };
  document.addEventListener('fileguard:toast',event=>window.fileGuardToast(event.detail?.message,event.detail?.tone));
})();
