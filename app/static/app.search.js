/* tìm kiếm thông minh dùng chung + lịch sử tìm kiếm (lưu cơ sở dữ liệu) cho mọi ô tìm */
(function () {
 'use strict';
 /* ---------- 1. Tìm kiếm thông minh ----------
    Chuẩn hóa: bỏ dấu tiếng Việt, hoa/thường, dấu câu. Thử lần lượt (bậc nào có kết quả thì dừng):
    0 cụm chữ liền nhau; 1 đủ các từ, không cần đúng thứ tự; 2 dính/tách chữ (cleanyourtv = clean your tv, cv71 = cv-71);
    3 gõ Telex/VNI chưa bỏ dấu (tongr hopj, systems); 4 viết tắt chữ đầu (sf = System Flow);
    5 chịu gõ sai (thiếu, thừa, sai, đảo chữ cái; từ đang gõ dở cũng được);
    6 từ khóa dài từ 3 từ: khớp thiếu một từ. */
 const fold = s => String(s == null ? '' : s).toLocaleLowerCase('vi').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd');
 const norm = s => fold(s).replace(/[^a-z0-9]+/g, ' ').trim();
 const cache = new Map();
 function prep(text) {
  let c = cache.get(text);
  if (!c) { if (cache.size > 400) cache.clear(); c = { n: ' ' + norm(text) + ' ', w: null, c: null, i: null }; cache.set(text, c); }
  return c;
 }
 const wordsOf = c => c.w || (c.w = new Set(c.n.trim().split(' ')));
 const compactOf = c => c.c === null ? (c.c = c.n.replace(/ /g, '')) : c.c;
 const initialsOf = c => c.i === null ? (c.i = c.n.slice(0, 240).trim().split(' ').slice(0, 16).map(w => w[0]).join('')) : c.i;
 const telexTok = t => {
  if (t.length < 3) return t;
  let s = t.replace(/aa|ee|oo/g, m => m[0]).replace(/aw|ow|uw/g, m => m[0]).replace(/dd/g, 'd');
  if (/^[a-z]{3,}[sfrxjz1-5]$/.test(s)) s = s.slice(0, -1);
  return s;
 };
 /* khoảng cách sửa chữ (có đảo hai chữ cạnh nhau tính là một lỗi) nhỏ hơn hoặc bằng d */
 function within(a, b, d) {
  const la = a.length, lb = b.length;
  if (Math.abs(la - lb) > d) return false;
  let p2 = null, p1 = new Array(lb + 1), minPrev = 0;
  for (let j = 0; j <= lb; j++) p1[j] = j;
  for (let i = 1; i <= la; i++) {
   const c = new Array(lb + 1); c[0] = i; let min = i;
   for (let j = 1; j <= lb; j++) {
    const cost = a.charCodeAt(i - 1) === b.charCodeAt(j - 1) ? 0 : 1;
    let v = Math.min(p1[j] + 1, c[j - 1] + 1, p1[j - 1] + cost);
    if (i > 1 && j > 1 && a.charCodeAt(i - 1) === b.charCodeAt(j - 2) && a.charCodeAt(i - 2) === b.charCodeAt(j - 1)) v = Math.min(v, p2[j - 2] + 1);
    c[j] = v; if (v < min) min = v;
   }
   if (Math.min(min, minPrev) > d) return false;
   p2 = p1; p1 = c; minPrev = min;
  }
  return p1[lb] <= d;
 }
 const distOf = t => t.length < 4 ? 0 : (t.length < 7 ? 1 : 2);
 function fuzzyHas(c, t, last) {
  const d = distOf(t);
  if (!d) return false;
  for (const w of wordsOf(c)) {
   const near = w[0] === t[0] || w[1] === t[1] || w[w.length - 1] === t[t.length - 1];
   if (near && Math.abs(w.length - t.length) <= d && within(w, t, d)) return true;
   if (last && w.length > t.length && (w[0] === t[0] || w[1] === t[1]) && within(w.slice(0, t.length), t, d)) return true;
  }
  return false;
 }
 const hasTok = (c, t, last) => c.n.includes(t) || fuzzyHas(c, t, last);
 /* Lọc list theo từ khóa q. textFn(x) trả chữ để tìm (tên đứng đầu), pred(x) là các điều kiện lọc khác. */
 window.smartSearch = function (list, q, textFn, pred) {
  const base = pred ? list.filter(pred) : list.slice();
  const tokens = norm(q).split(' ').filter(Boolean);
  if (!tokens.length) return base;
  const cs = base.map(x => prep(textFn(x)));
  const pick = test => { const out = []; for (let i = 0; i < base.length; i++) if (test(cs[i])) out.push(base[i]); return out.length ? out : null; };
  const phrase = tokens.join(' '), qc = tokens.join(''), tt = tokens.map(telexTok), last = tokens.length - 1;
  return pick(c => c.n.includes(phrase))
   || pick(c => tokens.every(t => c.n.includes(t)))
   || (qc.length >= 3 ? pick(c => compactOf(c).includes(qc)) : null)
   || (tt.join(' ') !== phrase ? pick(c => tt.every(t => c.n.includes(t))) : null)
   || (tokens.length === 1 && qc.length >= 2 && qc.length <= 8 ? pick(c => initialsOf(c).includes(qc)) : null)
   || pick(c => tokens.every((t, i) => hasTok(c, t, i === last)))
   || (tokens.length >= 3 ? pick(c => tokens.filter((t, i) => hasTok(c, t, i === last)).length >= tokens.length - 1) : null)
   || [];
 };
 window.smartNorm = norm;

 /* ---------- 2. Lịch sử tìm kiếm: lưu cơ sở dữ liệu, không giới hạn số lần (có bản nhớ tạm trong trình duyệt) ---------- */
 const LKEY = 'scm.searchHistory.v2', OLDKEY = 'scm.searchHistory.v1', API = '/api/search-history', SHOW = 10, PAGE = 100, CACHE_MAX = 100, RENDER_MAX = 300;
 const IDS = new Set(['search', 'shared-data-search', 'archive-search', 'trash-search', 'activity-search', 'tk-search', 'tk-ai-search']);
 const SEC = { projects: CHU.duAn, knowledge: CHU.kienThuc, guides: CHU.huongDan, rules: CHU.quyTac, skills: CHU.kyNang };
 const labelOf = id => {
  if (id === 'search') { try { return state.page === 'Tool' ? CHU.congCuKetNoi : (SEC[state.skillTab] || CHU.kyNang); } catch (e) { return ''; } }
  return ({ 'shared-data-search': CHU.khoDuLieuChung, 'archive-search': CHU.luuTru, 'trash-search': CHU.thungRac, 'activity-search': CHU.nhatKyHoatDong2, 'tk-search': CHU.congViec4, 'tk-ai-search': CHU.nhatKyCongViecAi })[id] || '';
 };
 const readLocal = () => {
  try {
   let a = JSON.parse(localStorage.getItem(LKEY) || 'null');
   if (!Array.isArray(a)) { const o = JSON.parse(localStorage.getItem(OLDKEY) || '[]'); a = (Array.isArray(o) ? o : []).filter(s => typeof s === 'string').map(s => ({ text: s, box: '' })); }
   return a.filter(x => x && typeof x.text === 'string' && x.text.trim());
  } catch (e) { return []; }
 };
 let H = readLocal(), total = H.length, loading = null, seqSent = 0, seqApplied = 0, floorId = 0, maxSeen = 0;
 const deleted = new Set();   /* dòng Chủ sở hữu vừa xóa: trả lời cũ của máy chủ không được làm chúng hiện lại */     /* H: các dòng đã tải, mới nhất trước; total: tổng số dòng trên máy chủ */
 const writeLocal = () => { try { localStorage.setItem(LKEY, JSON.stringify(H.slice(0, CACHE_MAX).map(x => ({ id: x.id, text: x.text, box: x.box, created_at: x.created_at })))); } catch (e) {} };
 const hasMore = () => total > H.filter(x => x.id).length;
 const asItem = x => ({ id: x.id, text: x.text, box: x.box || '', created_at: x.created_at || '' });
 async function req(method, body, qs) {
  const seq = ++seqSent;
  const r = await fetch(API + (qs ? '?' + qs : ''), { method, headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined, cache: 'no-store', keepalive: !!body });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  const j = await r.json(); j._seq = seq; return j;
 }
 /* Nhận trang mới nhất từ máy chủ. Trả lời của yêu cầu gửi trước mà về muộn hơn thì bỏ; dòng vừa ghi mà trả lời chưa có thì giữ lại */
 function adoptHead(d, wrote) {
  if (!d || !Array.isArray(d.items)) return;
  if (d._seq) { if (d._seq < seqApplied) return; seqApplied = d._seq; }
  const raw = d.items.map(asItem), headMax = raw.length ? raw[0].id : 0, minId = raw.length ? raw[raw.length - 1].id : 0;
  maxSeen = Math.max(maxSeen, headMax);
  const head = raw.filter(x => x.id > floorId && !deleted.has(x.id));
  if (wrote && head.length) head[0]._fresh = Date.now();   /* dòng vừa ghi: nếu một trả lời cũ về muộn chưa có dòng này thì giữ lại trong 15 giây */
  const key = x => norm(x.text) + '|' + (x.box || ''), headKeys = new Set(head.map(key));
  const newer = H.filter(x => (!x.id || (x.id > headMax && x._fresh && Date.now() - x._fresh < 15000)) && !deleted.has(x.id) && !headKeys.has(key(x)));
  const tail = d.has_more ? H.filter(x => x.id && x.id < minId && x.id > floorId && !deleted.has(x.id)) : [];
  H = newer.concat(head, tail); total = d.total; writeLocal(); refreshUi();
 }
 let syncing = null;
 function sync() {
  if (syncing) return syncing;
  syncing = (async () => {
   try {
    const pending = H.filter(x => !x.id).reverse();      /* gửi bản chưa lên máy chủ, cũ nhất trước */
    let d = await req('GET', null, 'limit=' + PAGE);
    for (const p of pending) d = await req('POST', { action: 'add', text: p.text, box: p.box || '' });
    adoptHead(d, pending.length > 0);
   } catch (e) { /* máy chủ chưa hỗ trợ hoặc đang bận: dùng bản nhớ tạm */ }
   syncing = null;
  })();
  return syncing;
 }
 /* tải thêm các dòng cũ hơn (kéo xuống cuối, hoặc tải hết khi cần lọc) */
 function loadMore(size) {
  if (loading) return loading;
  const ids = H.filter(x => x.id).map(x => x.id);
  if (!ids.length || !hasMore()) return Promise.resolve();
  loading = (async () => {
   try {
    const d = await req('GET', null, 'limit=' + (size || PAGE) + '&before_id=' + Math.min(...ids));
    const have = new Set(H.map(x => x.id).filter(Boolean));
    H = H.concat(d.items.filter(x => !have.has(x.id) && x.id > floorId && !deleted.has(x.id)).map(asItem)); total = d.total;
   } catch (e) { total = H.filter(x => x.id).length; }
   loading = null; refreshUi();
  })();
  return loading;
 }
 async function loadAll() { while (hasMore()) { const n = H.length; await loadMore(1000); if (H.length === n) break; } }
 function remember(v, label) {
  v = String(v || '').trim().replace(/\s+/g, ' ');
  const nv = norm(v); if (nv.length < 2) return;
  label = label || '';
  /* Mỗi dòng gắn với ô đã tìm: cùng chữ ở ô khác vẫn là dòng riêng (giống quy tắc ở máy chủ) */
  const now = Date.now(), age = x => now - (x.created_at ? new Date(x.created_at).getTime() : now), last = H[0];
  if (last && (last.box || '') === label) {
   const nl = norm(last.text);
   if (nl === nv) {                                          /* tìm lại đúng chữ này: không nhân đôi, chỉ cập nhật giờ */
    last.text = v; last.created_at = new Date().toISOString(); writeLocal(); refreshUi();
    req('POST', { action: 'add', text: v, box: label }).then(d => adoptHead(d, true)).catch(() => {});
    return;
   }
   if (nl.startsWith(nv) && age(last) <= 60000) return;      /* đang gõ lùi */
  }
  H = H.filter(s => {
   if ((s.box || '') !== label) return true;
   const ns = norm(s.text);
   return !(ns === nv || (ns && nv.startsWith(ns) && age(s) <= 120000));   /* trùng, hoặc là phần đầu của chữ đang gõ dở */
  });
  H.unshift({ text: v, box: label, created_at: new Date().toISOString() }); writeLocal();
  req('POST', { action: 'add', text: v, box: label }).then(d => adoptHead(d, true)).catch(() => {});
 }
  function removeAt(i) {
  const it = H[i]; if (!it) return;
  H.splice(i, 1); if (it.id) { deleted.add(it.id); total = Math.max(0, total - 1); } writeLocal(); refreshUi();
  if (it.id) req('POST', { action: 'delete', id: it.id }).then(d => { total = d.total; refreshUi(); }).catch(() => {});
 }
 function clearAll() { floorId = Math.max(floorId, maxSeen, ...H.map(x => x.id || 0)); H = []; total = 0; writeLocal(); refreshUi(); req('POST', { action: 'clear' }).catch(() => {}); }

 let box = null, cur = null, active = -1, idleTimer = null, keep = false;
 const ico = id => '<svg class="ico"><use href="#' + id + '"/></svg>';
 const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
 function ensureBox() {
  if (box) return box;
  box = document.createElement('div'); box.id = 'ss-hist'; box.className = 'ss-hist hidden'; box.setAttribute('role', 'listbox'); box.appendChild(Object.assign(document.createElement('div'), {className: 'ss-hist-scroll'}));   /* lớp cuộn riêng, thanh cuộn nằm trong khung bo góc */
  box.addEventListener('mousedown', e => { e.preventDefault(); keep = true; setTimeout(() => { keep = false; }, 600); });   /* giữ con trỏ trong ô tìm, kể cả khi kéo thanh cuộn */
  box.addEventListener('click', e => {
   const del = e.target.closest('[data-ss-del]'), all = e.target.closest('[data-ss-all]'), row = e.target.closest('[data-ss-i]');
   if (all) { openAll(); return; }
   if (del) { removeAt(Number(del.dataset.ssDel)); return; }
   if (row) pick((H[Number(row.dataset.ssI)] || {}).text);
  });
  document.body.appendChild(box); return box;
 }
 function hide() { if (box) box.classList.add('hidden'); active = -1; }
 let view = [];   /* các vị trí trong H đang hiện ở danh sách */
 function suggest() {
  const nv = norm(cur ? cur.value : '');
  if (!nv) return H.slice(0, SHOW).map((x, i) => i);          /* ô trống: 10 lần tìm gần nhất */
  const label = labelOf(cur.id), idx = [];
  H.forEach((x, i) => { const nx = norm(x.text); if (nx !== nv && (' ' + nx).includes(' ' + nv)) idx.push(i); });   /* có từ bắt đầu bằng chữ đang gõ */
  idx.sort((p, q) => ((H[q].box || '') === label) - ((H[p].box || '') === label));   /* cùng ô lên trước, giữ thứ tự mới nhất trước */
  return idx.slice(0, SHOW);
 }
 function render() {
  if (!cur || !H.length || cur.offsetParent === null) { hide(); return; }
  view = suggest();
  if (!view.length) { hide(); return; }
  const b = ensureBox(), n = Math.max(total, H.length), typing = !!norm(cur.value);
  b.firstElementChild.innerHTML = '<div class="ss-hist-head"><span>' + (typing ? CHU.tuLichSuTimKiem : CHU.ganDay) + '</span></div>' +
   view.map((hi, pos) => {
    const s = H[hi], meta = [s.box, s.created_at ? (window.relative || (t => t))(s.created_at) : ''].filter(Boolean).join(' · ');
    return '<div class="ss-hist-row' + (pos === active ? ' active' : '') + '" data-ss-i="' + hi + '" role="option">' + ico('i-history') + '<span class="ss-hist-main"><span class="ss-hist-text">' + esc(s.text) + '</span>' + (meta ? '<span class="ss-hist-meta">' + esc(meta) + '</span>' : '') + '</span><button type="button" class="ss-hist-x" data-ss-del="' + hi + ('" aria-label="' + CHU.xoaDongNay + '" title="' + CHU.xoaDongNay + '">') + ico('i-x') + '</button></div>';
   }).join('') +
   '<button type="button" class="ss-hist-all" data-ss-all>' + ico('i-history') + ('<span>' + CHU.xemTatCaTimKiem) + (n > SHOW ? ' (' + n + ')' : '') + '</span></button>';
  b.classList.remove('hidden'); watchBox(); place();
 }
 function place() {
  if (!box || !cur || box.classList.contains('hidden')) return;
  if (cur.offsetParent === null) { hide(); return; }
  const r = cur.closest('.searchbox') ? cur.closest('.searchbox').getBoundingClientRect() : cur.getBoundingClientRect();
  if (window.innerHeight && (r.bottom < 0 || r.top > window.innerHeight)) { hide(); return; }
  const w = Math.min(Math.max(r.width, 160), window.innerWidth - 16);   /* rộng bằng đúng ô tìm kiếm (không ép tối thiểu 300px) */
  box.style.left = Math.max(8, Math.min(r.left, window.innerWidth - w - 8)) + 'px';
  box.style.top = (r.bottom + 6) + 'px';
  box.style.width = w + 'px';
 }
 let ro = null, roEl = null;   /* ô tìm kiếm hoặc thanh công cụ đổi kích thước (ví dụ bấm Thùng rác) thì khung tự co theo */
 function watchBox() {
  const el = cur && (cur.closest('.searchbox') || cur);
  if (!el || el === roEl || !window.ResizeObserver) return;
  if (ro) ro.disconnect(); else ro = new ResizeObserver(() => place());
  roEl = el; ro.observe(el); const tb = el.closest('.toolbar'); if (tb) ro.observe(tb);
 }
 function pick(text) {
  if (!text) return;
  let inp = cur && cur.offsetParent !== null ? cur : [...IDS].map(i => document.getElementById(i)).find(el => el && el.offsetParent !== null);
  if (!inp) return;
  inp.value = text; inp.dispatchEvent(new Event('input', { bubbles: true }));
  inp.focus(); try { inp.setSelectionRange(text.length, text.length); } catch (e) {}
  hide(); closeAll(); clearTimeout(idleTimer); inp._ssDirty = false; remember(text, labelOf(inp.id));
 }

 /* ----- cửa sổ "Xem tất cả tìm kiếm" ----- */
 let allEl = null, clearArm = null, loadingAll = false;
 const allOpen = () => !!allEl && !allEl.classList.contains('hidden');
 function ensureAll() {
  if (allEl) return allEl;
  allEl = document.createElement('div'); allEl.id = 'ss-all-modal'; allEl.className = 'modal-backdrop hidden';
  allEl.innerHTML = '<section class="modal ss-all" role="dialog" aria-modal="true" aria-labelledby="ss-all-title">' +
   ('<div class="modal-head"><div><h2 id="ss-all-title">' + CHU.lichSuTimKiem + '</h2></div><button class="icon-btn" type="button" data-ss-close aria-label="' + CHU.dong2 + '">') + ico('i-x') + '</button></div>' +
   '<div class="ss-all-tools"><div class="searchbox">' + ico('i-search') + ('<input id="ss-all-q" placeholder="' + CHU.timKiem + '" autocomplete="off"></div></div>') +
   '<div class="ss-all-list" id="ss-all-list"></div>' +
   ('<div class="modal-actions"><span class="ss-all-count" id="ss-all-count"></span><button class="danger-btn ss-all-clear" type="button" data-ss-clearall>' + CHU.xoaTatCa + '</button></div></section>');
  allEl.addEventListener('mousedown', e => { if (e.target === allEl) closeAll(); });
  allEl.addEventListener('input', e => { if (e.target.id === 'ss-all-q') renderAll(); });
  allEl.addEventListener('click', e => {
   if (e.target.closest('[data-ss-close]')) { closeAll(); return; }
   if (e.target.closest('[data-ss-clearall]')) {
    const b = e.target.closest('[data-ss-clearall]');
    if (clearArm) { clearTimeout(clearArm); clearArm = null; b.textContent = CHU.xoaTatCa; clearAll(); return; }
    b.textContent = CHU.bamLanNuaDeXoaHet; clearArm = setTimeout(() => { clearArm = null; b.textContent = CHU.xoaTatCa; }, 3000); return;
   }
   const del = e.target.closest('[data-ss-adel]'); if (del) { removeAt(Number(del.dataset.ssAdel)); return; }
   const row = e.target.closest('[data-ss-ai]'); if (row) pick((H[Number(row.dataset.ssAi)] || {}).text);
  });
  allEl.querySelector('#ss-all-list').addEventListener('scroll', e => {
   const l = e.target;
   if (!(document.getElementById('ss-all-q').value || '').trim() && l.scrollTop + l.clientHeight >= l.scrollHeight - 160) loadMore();
  }, { passive: true });
  document.body.appendChild(allEl); return allEl;
 }
 function renderAll() {
  if (!allOpen()) return;
  const q = (document.getElementById('ss-all-q') || {}).value || '', filtering = !!q.trim(), rel = window.relative || (s => s);
  const countEl = document.getElementById('ss-all-count'), listEl = document.getElementById('ss-all-list');
  if (filtering && hasMore() && !loadingAll) {      /* cần lọc trên toàn bộ: tải hết lịch sử về trước */
   loadingAll = true; loadAll().then(() => { loadingAll = false; renderAll(); });
  }
  const list = filtering ? window.smartSearch(H, q, x => x.text + ' ' + x.box) : H, shown = filtering ? list.slice(0, RENDER_MAX) : list;
  listEl.innerHTML = shown.length ? shown.map(x => {
   const i = H.indexOf(x);
   return '<div class="ss-all-row" data-ss-ai="' + i + '" role="button" tabindex="0">' + ico('i-history') + '<span class="ss-all-text">' + esc(x.text) + '</span>' + (x.box ? '<span class="ss-all-box">' + esc(x.box) + '</span>' : '') + '<span class="ss-all-time" title="' + esc(x.created_at ? new Date(x.created_at).toLocaleString(window.liteLanguage.locale) : '') + '">' + esc(x.created_at ? rel(x.created_at) : '') + '</span><button type="button" class="ss-hist-x" data-ss-adel="' + i + ('" aria-label="' + CHU.xoaDongNay + '" title="' + CHU.xoaDongNay + '">') + ico('i-x') + '</button></div>';
  }).join('') + (list.length > shown.length ? ('<div class="ss-all-empty">' + CHU.con2 + ' ') + (list.length - shown.length) + (' ' + CHU.dongNuaGoThemChuDe + '</div>') : '')
   : '<div class="ss-all-empty">' + (loadingAll ? CHU.dangTimTrenToanBoLich : (H.length ? CHU.khongTimThayKetQua : CHU.chuaCoLichSuTimKiem)) + '</div>';
  countEl.textContent = loadingAll ? CHU.dangTaiToanBoLichSu : (filtering ? list.length + '/' : '') + Math.max(total, H.length) + CHU.lanTim;
  const cb = allEl.querySelector('[data-ss-clearall]'); if (cb) cb.disabled = !H.length;
  if (!filtering && hasMore() && listEl.scrollHeight <= listEl.clientHeight + 10) loadMore();   /* danh sách chưa đầy khung thì tải tiếp */
 }
 function openAll() {
  hide(); keep = false; ensureAll(); allEl.classList.remove('hidden');
  const qi = document.getElementById('ss-all-q'); qi.value = ''; renderAll(); sync().then(renderAll); setTimeout(() => qi.focus(), 30);
 }
 function closeAll() { if (allEl) allEl.classList.add('hidden'); }
 function refreshUi() { if (box && !box.classList.contains('hidden')) render(); renderAll(); }

 const isHist = el => el && el.tagName === 'INPUT' && IDS.has(el.id);
 let lastSync = 0;
 document.addEventListener('focusin', e => {
  if (!isHist(e.target) || allOpen()) return;
  cur = e.target; active = -1;
  if (Date.now() - lastSync > 30000) { lastSync = Date.now(); sync(); }
  render();
 });
 document.addEventListener('focusout', e => {
  if (!isHist(e.target)) return;
  if (keep && !allOpen()) { const el = e.target; setTimeout(() => el.focus(), 0); return; }
  clearTimeout(idleTimer); if (e.target._ssDirty) { e.target._ssDirty = false; remember(e.target.value, labelOf(e.target.id)); } hide();
 });
 document.addEventListener('input', e => {
  if (!isHist(e.target)) return;
  cur = e.target; clearTimeout(idleTimer);
  if (!cur.value) { cur._ssDirty = false; active = -1; render(); return; }
  cur._ssDirty = true; render(); const el = cur, lbl = labelOf(el.id);
  idleTimer = setTimeout(() => { if (el._ssDirty) { el._ssDirty = false; remember(el.value, lbl); } }, 2500);
 });
 document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && allOpen()) { e.stopPropagation(); e.preventDefault(); closeAll(); return; }
  if (!isHist(e.target)) return;
  const open = box && !box.classList.contains('hidden'), n = view.length;
  if (e.key === 'Enter') { if (open && active >= 0 && view[active] !== undefined) { e.preventDefault(); pick((H[view[active]] || {}).text); } else { clearTimeout(idleTimer); e.target._ssDirty = false; remember(e.target.value, labelOf(e.target.id)); } return; }
  if (e.key === 'Escape' && open) { e.stopPropagation(); hide(); return; }
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
   if (!open) { if (!e.target.value) { cur = e.target; render(); } return; }
   e.preventDefault(); active = e.key === 'ArrowDown' ? (active + 1) % n : (active <= 0 ? n - 1 : active - 1); render();
  }
 }, true);
 const flushNow = () => { if (cur && cur._ssDirty && cur.value && cur.offsetParent !== null) { clearTimeout(idleTimer); cur._ssDirty = false; remember(cur.value, labelOf(cur.id)); } };
 window.addEventListener('pagehide', flushNow);
 document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') flushNow(); });
 window.addEventListener('resize', place);
 window.addEventListener('scroll', e => { if (box && e.target instanceof Node && box.contains(e.target)) return; place(); }, true);
 lastSync = Date.now(); sync();
})();

// Phân trang dùng chung (Cập nhật gần đây, Sao lưu đầy đủ)
var pagerState={},pagerRenderers={};
