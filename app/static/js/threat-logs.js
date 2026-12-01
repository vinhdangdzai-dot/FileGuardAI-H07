(() => {
  'use strict';
  const drawer = document.getElementById('event-drawer');
  document.addEventListener('click', async event => {
    const copy = event.target.closest('[data-copy-path]');
    if (copy) {
      const path = copy.parentElement.querySelector('[data-copy-value]');
      try {
        await navigator.clipboard.writeText(path.textContent);
        copy.textContent = copy.dataset.copied;
      } catch {
        const selection = window.getSelection();
        const range = document.createRange();
        range.selectNodeContents(path);
        selection.removeAllRanges();
        selection.addRange(range);
        if (document.execCommand('copy')) {
          copy.textContent = copy.dataset.copied;
          selection.removeAllRanges();
        }
      }
      return;
    }
    const trigger = event.target.closest('[data-event-preview]');
    if (!trigger) return;
    if (typeof drawer?.showModal !== 'function') {
      location.assign(trigger.dataset.eventUrl);
      return;
    }
    const row = trigger.closest('tr');
    for (const field of row.querySelectorAll('[data-event-field]')) {
      const target = drawer.querySelector('[data-detail="' + field.dataset.eventField + '"]');
      if (!target) continue;
      const badges = [...field.querySelectorAll('.status')];
      target.textContent = badges.length
        ? badges.map(badge => badge.textContent).join(' · ')
        : field.textContent.trim();
    }
    drawer.querySelector('[data-detail-link]').href = trigger.dataset.eventUrl;
    drawer.showModal();
  });
})();
