(() => {
  'use strict';
  const localePicker = document.getElementById('locale-picker');
  localePicker?.addEventListener('click', event => {
    const locale = event.target.closest('[data-locale-choice]')?.dataset.localeChoice;
    if (!['vi', 'en'].includes(locale)) return;
    localePicker.open = false;
    localePicker.querySelector('summary').focus();
    if (locale === document.documentElement.lang) return;
    const secure = location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = `cgs_locale=${locale}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
    location.reload();
  });
  localePicker?.addEventListener('keydown', event => {
    const summary = localePicker.querySelector('summary');
    if (event.target === summary && ['Enter', ' ', 'ArrowDown'].includes(event.key)) {
      event.preventDefault();
      localePicker.open = event.key === 'ArrowDown' || !localePicker.open;
      if (localePicker.open) localePicker.querySelector('[aria-current="true"]').focus();
    } else if (event.key === 'Escape' && localePicker.open) {
      event.preventDefault();
      localePicker.open = false;
      summary.focus();
    }
  });
  document.addEventListener('pointerdown', event => {
    if (localePicker?.open && !localePicker.contains(event.target)) localePicker.open = false;
  });
  const region=document.getElementById('toast-region');
  window.fileGuardToast=(message,tone='info')=>{
    if(!region || typeof message!=='string' || !message.trim()) return;
    const item=document.createElement('div');item.className=`soc-toast ${tone}`;item.setAttribute('role','status');item.textContent=message.slice(0,500);region.append(item);
    window.setTimeout(()=>item.remove(),5000);
  };
  document.addEventListener('fileguard:toast',event=>window.fileGuardToast(event.detail?.message,event.detail?.tone));
  if (document.body.classList.contains('management-shell')) {
    document.querySelectorAll('[data-toast-source="success"]').forEach(source => {
      window.fileGuardToast(source.textContent.trim(), 'success');
    });
  }
  const loading=document.getElementById('page-loading');
  document.querySelectorAll('[data-navigation-form]').forEach(form=>form.addEventListener('submit',()=>{if(loading) loading.hidden=false;}));
  window.addEventListener('pageshow',()=>{if(loading) loading.hidden=true;});
})();
