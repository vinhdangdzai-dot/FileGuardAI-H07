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
    if (typeof drawer.showModal !== 'function') {
      location.assign(trigger.dataset.eventUrl);
      return;
    }
    const cells = trigger.closest('tr').cells;
    const values = {time:cells[0].textContent, ip:cells[2].textContent,
      path:cells[3].querySelector('[data-copy-value]').textContent, ids:cells[4].textContent,
      action:cells[5].textContent, source:cells[6].textContent, http:cells[7].textContent,
      reason:cells[9].textContent};
    for (const [key, value] of Object.entries(values)) {
      drawer.querySelector('[data-detail=' + key + ']').textContent = value;
    }
    drawer.querySelector('[data-detail-link]').href = trigger.dataset.eventUrl;
    drawer.showModal();
  });
})();
