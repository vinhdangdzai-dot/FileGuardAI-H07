(() => {
  'use strict';
  const settings = {timeZone:'Asia/Ho_Chi_Minh', calendar:'gregory', numberingSystem:'latn'};
  const format = new Intl.DateTimeFormat('en-GB', {
    ...settings, day:'2-digit', month:'2-digit', year:'numeric',
    hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23'
  });
  const weekday = new Intl.DateTimeFormat(document.documentElement.lang === 'en' ? 'en-GB' : 'vi-VN',
    {...settings, weekday:'long'});
  const fields = value => {
    const source = typeof value === 'string' && /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/.test(value)
      ? value.replace(' ', 'T') + 'Z' : value;
    if (source === null || source === undefined || source === '') return null;
    const date = new Date(source);
    if (!Number.isFinite(date.getTime())) return null;
    const parts = Object.fromEntries(format.formatToParts(date).map(({type,value}) => [type,value]));
    return {date: `${parts.day}/${parts.month}/${parts.year}`,
      time: `${parts.hour}:${parts.minute}:${parts.second}`, weekday: weekday.format(date), iso: date.toISOString()};
  };
  window.cgsVietnamTime = (value, part = 'datetime') => {
    const result = fields(value);
    if (!result) return '—';
    return part === 'datetime' ? result.date + ' - ' + result.time : result[part];
  };
  const relative = new Intl.RelativeTimeFormat(document.documentElement.lang, {numeric:'auto'});
  window.cgsVietnamRelative = (value, now = Date.now()) => {
    const seconds = Math.trunc((new Date(value).getTime() - now) / 1000);
    if (!Number.isFinite(seconds)) return '—';
    if (Math.abs(seconds) >= 86400) return relative.format(Math.trunc(seconds / 86400), 'day');
    if (Math.abs(seconds) >= 3600) return relative.format(Math.trunc(seconds / 3600), 'hour');
    if (Math.abs(seconds) >= 60) return relative.format(Math.trunc(seconds / 60), 'minute');
    return relative.format(seconds, 'second');
  };
  const clock = document.getElementById('vietnam-clock');
  if (!clock) return;
  const day = clock.querySelector('[data-clock-day]');
  const time = clock.querySelector('time');
  const tick = () => {
    const now = fields(new Date());
    day.textContent = now.weekday + ', ' + now.date;
    time.dateTime = now.iso;
    time.textContent = now.time;
  };
  tick();
  setInterval(tick, 1000);
})();
