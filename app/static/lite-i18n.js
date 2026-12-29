/* Presentation language only. Canonical IDs, saved content and permissions stay unchanged. */
(() => {
  const supported = new Set(['vi', 'en']);
  const params = new URLSearchParams(location.search);
  let saved = '';
  try { saved = localStorage.getItem('pnsworks.language') || ''; } catch {}
  const requested = params.get('lang');
  const lang = [requested, saved, window.LITE_DEFAULT_LANGUAGE, 'vi'].find(v => supported.has(v));
  const original = window.CHU;
  if (lang === 'en') window.CHU = Object.freeze({...original, ...window.LITE_EN});
  document.documentElement.lang = lang;
  if (lang === 'en') {
    // Only labels marked in the static template, before rendering workspace content.
    for (const node of document.querySelectorAll('[data-en]')) {
      const label = Array.from(node.childNodes).find(n => n.nodeType === 3 && n.data.trim());
      if (label) label.data = label.data.replace(/\S[\s\S]*\S|\S/, () => node.dataset.en);
    }
    for (const attr of ['title', 'aria-label', 'placeholder']) {
      for (const node of document.querySelectorAll('[data-en-' + attr + ']')) {
        node.setAttribute(attr, node.getAttribute('data-en-' + attr));
      }
    }
  }

  const select = (vi, en) => lang === 'en' ? en : vi;
  const isDefaultCommand = command => typeof command === 'string' &&
    [original.lenhChayViDuNodeNpx, window.LITE_EN.lenhChayViDuNodeNpx].includes(command);
  const eventLabel = value => lang === 'en' && Object.hasOwn(window.LITE_EVENTS_EN || {}, value)
    ? window.LITE_EVENTS_EN[value] : value;
  const actorLabel = value => ['Chủ sở hữu','Hệ thống','Đội AI'].includes(value) ? eventLabel(value) : value;
  function activityDetail(row) {
    const detail = row.detail || '';
    if (lang !== 'en') return detail;
    if (row.action === 'created') {
      try {
        const meta = JSON.parse(row.metadata_json || '{}');
        const prefix = 'Phát hiện tệp (.md) mới ngoài đĩa trong thư mục ' + meta.section + ': ';
        if (meta.source === 'file_sync' && detail.startsWith(prefix)) {
          return 'New Markdown file detected in ' + meta.section + ': ' + detail.slice(prefix.length);
        }
      } catch { return detail; }
    }
    if (['task_created','task_claimed','task_handoff'].includes(row.action)) {
      const match = /^Người thực hiện: ([^;]+); cột (.+)$/.exec(detail);
      if (match) return 'By ' + actorLabel(match[1]) + ' · ' + eventLabel(match[2]);
    }
    return detail;
  }
  window.liteLanguage = Object.freeze({code: lang, pagePrefix: select('Trang ', 'Page '), locale: select("vi-VN", "en-US"), select, isDefaultCommand, eventLabel, actorLabel, activityDetail, url(path) {
    const u = new URL(path, location.origin);
    if (u.origin === location.origin) u.searchParams.set('lang', lang);
    return u.pathname + u.search + u.hash;
  }});
  document.addEventListener('DOMContentLoaded', () => {
    const control = document.createElement('select');
    control.id = 'lite-language';
    control.setAttribute('aria-label', 'Ngôn ngữ / Language');
    control.add(new Option('Tiếng Việt', 'vi'));
    control.add(new Option('English', 'en'));
    control.value = lang;
    control.addEventListener('change', () => {
      // Do not discard an open task/profile editor to change presentation.
      if (document.querySelector('dialog[open] form, .modal-backdrop:not(.hidden), [contenteditable=true]:focus')) {
        control.value = lang;
        const message = select('Hãy lưu hoặc đóng biểu mẫu trước khi đổi ngôn ngữ.', 'Save or close the editor before changing language.');
        if (typeof window.toast === 'function') window.toast(message, true);
        else window.alert(message);
        return;
      }
      try { localStorage.setItem('pnsworks.language', control.value); } catch {}
      const u = new URL(location.href);
      u.searchParams.set('lang', control.value);
      location.assign(u.href);
    });
    const host = document.querySelector('.top-actions');
    if (host) {
      const wrapper = document.createElement('div');
      wrapper.className = 'theme-control';
      wrapper.innerHTML = '<svg class="ico theme-control-icon" aria-hidden="true"><use href="#i-globe"/></svg>';
      wrapper.append(control);
      host.prepend(wrapper);
    }
  });
})();
