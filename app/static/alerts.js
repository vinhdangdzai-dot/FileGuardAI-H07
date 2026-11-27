/* Local polling only; no browser/provider API key and no authorization decisions. */
(() => {
  'use strict';
  const root = document.getElementById('alert-live');
  if (!root) return;
  const status = document.getElementById('alert-live-status');
  const container = document.getElementById('alert-live-items');
  let cursor = null, failures = 0, shown = [];
  const toggle = document.getElementById('alert-pause');
  let paused = false;
  const overview = document.getElementById('download-overview');
  let nextOverview = 0;
  toggle.hidden = false;
  toggle.addEventListener('click', () => {
    paused = !paused;
    toggle.setAttribute('aria-pressed', String(paused));
    toggle.textContent = paused ? toggle.dataset.resume : toggle.dataset.pause;
  });
  async function poll() {
    if (document.hidden || paused) { setTimeout(poll, 5000); return; }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 4000);
    try {
      const url = root.dataset.feed + (cursor === null ? '' : '?after=' + cursor);
      const response = await fetch(url, {credentials:'same-origin', redirect:'error', signal:controller.signal, headers:{Accept:'application/json'}});
      if (!response.ok) throw new Error('unavailable');
      const data = await response.json();
      if (!Number.isSafeInteger(data.cursor) || !Array.isArray(data.items)) throw new Error('invalid');
      if (paused) return;
      const updated = new Date();
      const time = document.getElementById('alert-update-time');
      time.dateTime = updated.toISOString();
      time.textContent = window.cgsVietnamTime(updated);
      time.title = window.cgsVietnamRelative(updated);
      status.textContent = data.new_count + ' ' + window.cgsText('nhóm cảnh báo mới') + ' · ' + (data.enabled ? window.cgsText('Đang theo dõi') : window.cgsText('Thông báo đã tắt'));
      const now = Date.now(); shown = shown.filter(time => now - time < 60000);
      for (const item of data.items) {
        if (shown.length >= 3) break;
        if (!Number.isSafeInteger(item.id) || !Number.isSafeInteger(item.last_event_id)) continue;
        const link = document.createElement('a');
        link.href = '/dashboard/events/' + item.last_event_id;
        link.textContent = window.cgsText('Cảnh báo') + ' #' + item.id + ' · ' + window.cgsText('Ưu tiên') + ' ' + (item.priority === 'high' ? window.cgsText('cao') : window.cgsText('trung bình')) + ' · ' + window.cgsText('Xem sự kiện');
        if (item.message) {
          link.textContent = item.message.code + ' · ' + item.message.title + ' · ' + window.cgsText('Xem sự kiện');
        }
        const paragraph = document.createElement('p'); paragraph.append(link); container.prepend(paragraph);
        while (container.children.length > 3) container.lastChild.remove();
        shown.push(now);
      }
      cursor = data.cursor; failures = 0;
      if (overview && Date.now() >= nextOverview) {
        nextOverview = Date.now() + 60000;
        const result = await fetch(overview.dataset.url, {redirect:'error', signal:controller.signal, cache:'no-store'});
        if (result.ok && !paused) {
          const fragment = new DOMParser().parseFromString(await result.text(), 'text/html');
          if (fragment.querySelector('.soc-kpi')) overview.replaceChildren(...fragment.body.children);
        }
      }
    } catch (_) {
      failures += 1;
      status.textContent = window.cgsText('Chưa cập nhật được cảnh báo. Có thể mở trang quản lý; hệ thống sẽ thử lại.');
    } finally {
      clearTimeout(timer);
      setTimeout(poll, Math.min(60000, 5000 * 2 ** Math.min(failures, 4)));
    }
  }
  poll();
})();
