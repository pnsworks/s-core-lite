/* Kho dữ liệu chung: bộ lọc và menu chọn (tách từ shared-data.js). Biến dùng chung: window.__SD */
(() => {
 'use strict';
 /*<chung>*/
 const SD = window.__SD; if (!SD || SD.__p1) return; SD.__p1 = true;
 const {$, esc, call, say, PALETTE, L, shared, F, FL, DAY, ymd, rangeOf, rangeOn, inRange, I, cleanTitle, tagsOf, sectionOf, loadLabels,
  labelsHtml, renderLabelBar, aiLogsState, renderAiLogs, renderShared, applyFilters, countWith} = SD;
 function updateMcpBulk(...a) { return SD.updateMcpBulk.apply(this, a); }
 function closeLabelManager(...a) { return SD.closeLabelManager.apply(this, a); }
 function openLabelManager(...a) { return SD.openLabelManager.apply(this, a); }
 Object.assign(SD, {resetPages, rerenderLists});
 /*</chung>*/
 /* ---------- filters: Công cụ, Lưu trữ, Thùng rác, Nhật ký ---------- */
 const kindOf = x => /proxmox/i.test(x.name) ? 'Proxmox' : /home\s*assistant/i.test(x.name) ? 'Home Assistant' : CHU.khac;
 window.itemExtraFilter = x => {
  if (state.type === 'Tool') return true; /* trang Công cụ & kết nối không còn bộ lọc phụ */
  if (state.onlyNew) {
   const isNewFn = window.isItemNew || (() => false);
   if (!isNewFn(x)) return false;
  }
  return !rangeOn(FL.list) || inRange(FL.list, x.updated_at);
 };
 function syncListToolbar() {
  { const tb = document.querySelector('#list-page .toolbar'); if (tb) { const isT = state.type === 'Tool', few = isT && state.items.filter(x => x.type === 'Tool').length <= 10;
    tb.classList.toggle('tool-simple', isT); tb.classList.toggle('tool-few', few);
    if (few && state.query) { state.query = ''; const s = $('#search'); if (s) s.value = ''; } } }
  const isTool = state.type === 'Tool', kind = $('#tool-kind'), st = $('#tool-state'), wh = $('#list-when');
  const lfn = $('#list-filter-new'), lcn = $('#list-count-new');
  const lfu = $('#list-filter-unclassified'), lcu = $('#list-count-unclassified');
  const lfl = $('#list-filter-unlinked');
  if (!isTool && !state._loadedOnce) {
   if (lfn) lfn.classList.remove('hidden');
   if (lfu) lfu.classList.remove('hidden');
   if (lfl) lfl.classList.remove('hidden');
   try {
    const fc = JSON.parse(localStorage.getItem('scm_filter_counts_v1') || '{}');
    const m = fc['list:' + state.skillTab];
    if (m) {
     if (m.unclassified !== undefined) window.scmSetFilterCount?.(lfu, lcu, m.unclassified, CHU.coNTepChuaPhanLoai);
     if (m.unlinked !== undefined) window.scmSetFilterCount?.(lfl, $('#list-count-unlinked'), m.unlinked, CHU.coNTepChuaLienKet);
     if (m.new !== undefined) window.scmSetFilterCount?.(lfn, lcn, m.new, CHU.coNTepMoi);
     document.documentElement.classList.remove('filter-counts-pending');
    } else {
     document.documentElement.classList.add('filter-counts-pending');
    }
   } catch (e) {}
   return;
  }
  if (lfn) {
   lfn.classList.toggle('hidden', isTool);
   if (!isTool) {
    const isNewFn = window.isItemNew || (() => false);
    const tabDocs = state.items.filter(x => x.type === 'Skill' && sectionOf(x) === state.skillTab);
    const tabNewCount = tabDocs.filter(isNewFn).length;
    const tabNewShow = countWith(tabDocs, state.query, state.sort, FL.list, {onlyNew: true});   /* số hiện trên nút = số kết quả nếu bấm */
    if (tabNewCount === 0 && state.onlyNew) state.onlyNew = false;
    lfn.classList.toggle('has-new', tabNewShow > 0);
    lfn.classList.toggle('active', !!state.onlyNew);
    window.scmSetFilterCount?.(lfn, lcn, tabNewShow, CHU.coNTepMoi);
   }
  }
  if (lfu) {
   lfu.classList.toggle('hidden', isTool);
   if (!isTool) {
    const tabDocs = state.items.filter(x => x.type === 'Skill' && sectionOf(x) === state.skillTab);
    const tabUnclassCount = tabDocs.filter(x => tagsOf(x.id).length === 0).length;
    const tabUnclassShow = countWith(tabDocs, state.query, state.sort, FL.list, {unclassified: true});
    if (tabUnclassCount === 0 && F.unclassified) F.unclassified = false;
    lfu.classList.toggle('has-new', tabUnclassShow > 0);
    lfu.classList.toggle('active', !!F.unclassified);
    window.scmSetFilterCount?.(lfu, lcu, tabUnclassShow, CHU.coNTepChuaPhanLoai);
   }
  }
  if (lfl) {
   lfl.classList.toggle('hidden', isTool);
   const unlinkedCnt = SD.unlinkedSet ? SD.unlinkedSet.size : 0;
   if (SD._unlinkedLoaded && unlinkedCnt === 0 && F.unlinked) F.unlinked = false;
   lfl.classList.toggle('active', !!F.unlinked);
   if (!isTool) {   /* chỉ đếm tệp chưa liên kết của tab đang xem, theo các bộ lọc khác đang bật */
    const tabDocs2 = state.items.filter(x => x.type === 'Skill' && sectionOf(x) === state.skillTab);
    const unlCnt = countWith(tabDocs2, state.query, state.sort, FL.list, {unlinked: true});
    const lcl = $('#list-count-unlinked');
    if (SD._unlinkedLoaded) window.scmSetFilterCount?.(lfl, lcl, unlCnt, CHU.coNTepChuaLienKet);
    else lfl.removeAttribute('title');
    if (!state.query && !rangeOn(FL.list) && !L.selected.size && !F.nolabel && !F.unclassified && !F.unlinked && !state.onlyNew) {
     const fc = {unclassified: lcu ? (lcu.dataset.count ?? lcu.textContent) : '', new: lcn ? (lcn.dataset.count ?? lcn.textContent) : ''};
     if (SD._unlinkedLoaded) {
      fc.unlinked = unlCnt;
      document.documentElement.classList.remove('filter-counts-pending');
     }
     window.scmSaveFilterCounts?.('list:' + state.skillTab, fc);
    } else if (SD._unlinkedLoaded) {
     document.documentElement.classList.remove('filter-counts-pending');
    }
   }
  }
  if (kind) {
   kind.classList.toggle('hidden', !isTool); if (st) st.classList.toggle('hidden', !isTool);
   if (isTool) {
    const kinds = [...new Set(state.items.filter(x => x.type === 'Tool').map(kindOf))].sort();
    if (FL.tool.kind !== 'all' && !kinds.includes(FL.tool.kind)) FL.tool.kind = 'all';
    kind.innerHTML = ('<option value="all">' + CHU.tatCaLoaiCongCu + '</option>') + kinds.map(k => `<option value="${esc(k)}">${esc(k)}</option>`).join('');
    kind.value = FL.tool.kind;
   }
  }
  if (st) st.value = FL.tool.state;
  if (wh && wh.value !== FL.list.when) wh.value = FL.list.when;
 }
 window.itemFiltersOn = () => false;
 window.fitEditor = () => {
  const t = $('#item-content'); if (!t || t.offsetParent === null) return;
  const m = t.closest('.modal');
  const st = m ? m.scrollTop : 0;
  t.style.height = 'auto'; t.style.height = Math.max(300, t.scrollHeight + 4) + 'px';
  if (m && m.scrollTop !== st) m.scrollTop = st;
 };
 { const ic = $('#item-content'); if (ic) ic.addEventListener('input', window.fitEditor);
   const pv = $('#skill-preview-toggle'); if (pv) pv.addEventListener('click', () => setTimeout(window.fitEditor, 60)); }
 const prevRenderItems = window.renderItems;
 window.renderItems = function () { syncListToolbar(); updateMcpBulk(); return prevRenderItems(); };
 const catOf = x => x.type === 'Tool' ? 'tool' : sectionOf(x);
 window.pageFilter = (kind, arr) => {
  const f = FL[kind], bar = $('#' + kind + '-toolbar'); if (bar) bar.classList.toggle('hidden', !arr.length);
  const q = foldVi(f.q.trim());
  return window.smartSearch(arr, f.q, x => cleanTitle(x.name) + ' ' + (x.description || ''), x => f.cat === 'all' || catOf(x) === f.cat);
 };
 window.actExtra = () => {
  let s = ''; if (FL.act.group !== 'all') s += '&group=' + encodeURIComponent(FL.act.group);
  const [a, b] = rangeOf(FL.act); if (a) s += '&since=' + encodeURIComponent(new Date(a).toISOString()); if (b) s += '&until=' + encodeURIComponent(new Date(b).toISOString());
  return s;
 };
 function syncFilterControls() {
  const set = (id, v) => { const el = $(id); if (el && el.value !== v) el.value = v; };
  set('#tool-state', FL.tool.state); set('#shared-cat', shared.section);
  for (const [key, pre] of [['shared', 'shared'], ['list', 'list'], ['tasks', 'tk-ai'], ['act', 'activity']]) {
   set('#' + pre + '-when', FL[key].when); set('#' + pre + '-from', FL[key].from); set('#' + pre + '-to', FL[key].to);
   const rb = $('#' + pre + '-range'); if (rb) rb.classList.toggle('hidden', FL[key].when !== 'custom');
  }
  for (const k of ['archive', 'trash']) { set('#' + k + '-search', FL[k].q); set('#' + k + '-cat', FL[k].cat); }
  set('#sort', state.sort); set('#shared-data-sort', shared.sort); set('#tk-ai-sort', aiLogsState.sort);
  set('#activity-group', FL.act.group);
 }
 function resetFilters() {
  state.onlyNew = false;
  shared.onlyNew = false;
  F.nolabel = false; F.unclassified = false; F.unlinked = false; FL.shared.when = 'any'; FL.list.when = 'any'; FL.tasks.when = 'any'; FL.tool.kind = 'all'; FL.tool.state = 'all';
  FL.archive.q = FL.trash.q = ''; FL.archive.cat = FL.trash.cat = 'all'; FL.act.group = 'all'; FL.act.when = 'any';
  for (const k of ['shared', 'list', 'tasks', 'act']) { FL[k].from = ''; FL[k].to = ''; }
  /* rời trang hoặc đổi tab thì mọi bộ lọc về mặc định: tất cả, Sửa gần đây, nhãn trống, ô tìm kiếm trống */
  L.aiSel.clear(); L.aiNone = false; aiLogsState.q = ''; aiLogsState.sort = 'updated';
  L.selected.clear(); L.barQuery = '';
  state.query = ''; shared.q = ''; state.sort = 'updated'; shared.sort = 'updated'; shared.section = 'all';   /* danh mục của Kho dữ liệu chung cũng về Tất cả danh mục */
  for (const id of ['#search', '#shared-data-search', '#tk-ai-search']) { const el = $(id); if (el && el.value) el.value = ''; }
  syncFilterControls();
 }
 window.scmResetFilters = resetFilters;   /* setSkillTab (đổi giữa Dự án, Kiến thức, Hướng dẫn, Quy tắc, Kỹ năng) gọi để bộ lọc không mang sang tab khác */
 const prevSetPageForFilters = window.setPage;
 window.setPage = function (p) { if (p !== state.page) resetFilters(); return prevSetPageForFilters(p); };
 const onChange = (id, fn) => { const el = $(id); if (el) el.addEventListener('change', e => fn(e.target.value)); };
 const redoLists = () => { resetPages(); rerenderLists(); };
 onChange('#shared-cat', v => { shared.section = v; pagerState.shared = 1; renderShared(); });
 const readCount = (el, fallback = 0) => el ? (Number(el.dataset.count ?? parseInt(el.textContent, 10)) || 0) : fallback;
 const sfn = $('#shared-filter-new');
 if (sfn) sfn.addEventListener('click', () => {
  const count = readCount($('#shared-count-new'));
  if (count === 0 && !shared.onlyNew) return;
  shared.onlyNew = !shared.onlyNew;
  pagerState.shared = 1;
  renderShared();
 });
 const sfu = $('#shared-filter-unclassified');
 if (sfu) sfu.addEventListener('click', () => {
  const count = readCount($('#shared-count-unclassified'));
  if (count === 0 && !F.unclassified) return;
  F.unclassified = !F.unclassified;
  pagerState.shared = 1;
  renderShared();
 });
 const sfl = $('#shared-filter-unlinked');
 if (sfl) sfl.addEventListener('click', () => {
  const count = readCount($('#shared-count-unlinked'), SD.unlinkedSet.size);
  if (count === 0 && !F.unlinked) return;
  F.unlinked = !F.unlinked;
  pagerState.shared = 1;
  renderShared();
 });
 const lfn = $('#list-filter-new');
 if (lfn) lfn.addEventListener('click', () => {
  const count = readCount($('#list-count-new'));
  if (count === 0 && !state.onlyNew) return;
  state.onlyNew = !state.onlyNew;
  const key = "items-" + state.type + (state.type === "Skill" ? "-" + state.skillTab : "");
  if (typeof pagerState !== 'undefined') pagerState[key] = 1;
  renderItems();
 });
 const lfu = $('#list-filter-unclassified');
 if (lfu) lfu.addEventListener('click', () => {
  const count = readCount($('#list-count-unclassified'));
  if (count === 0 && !F.unclassified) return;
  F.unclassified = !F.unclassified;
  const key = "items-" + state.type + (state.type === "Skill" ? "-" + state.skillTab : "");
  if (typeof pagerState !== 'undefined') pagerState[key] = 1;
  renderItems();
 });
 const lfl = $('#list-filter-unlinked');
 if (lfl) lfl.addEventListener('click', () => {
  const count = readCount($('#list-count-unlinked'), SD.unlinkedSet.size);
  if (count === 0 && !F.unlinked) return;
  F.unlinked = !F.unlinked;
  const key = "items-" + state.type + (state.type === "Skill" ? "-" + state.skillTab : "");
  if (typeof pagerState !== 'undefined') pagerState[key] = 1;
  renderItems();
 });
 /* gắn bằng ủy quyền sự kiện ở document. Ô của Nhật ký công việc AI được dựng sau khi trang tải xong (buildPage), gắn lúc tải trang thì không tìm thấy ô nên bộ lọc không ăn */
 const onWhen = (key, pre, rerender) => {
  document.addEventListener('change', e => {
   const t = e.target, id = t && t.id; if (!id) return;
   if (id === pre + '-when') {
    FL[key].when = t.value;
    if (t.value === 'custom' && !FL[key].from && !FL[key].to) { FL[key].to = ymd(new Date()); FL[key].from = ymd(new Date(Date.now() - 7 * DAY)); }
    syncFilterControls(); rerender();
   } else if (id === pre + '-from' || id === pre + '-to') {
    FL[key][id === pre + '-from' ? 'from' : 'to'] = t.value;
    if (FL[key].from && FL[key].to && FL[key].from > FL[key].to) { const x = FL[key].from; FL[key].from = FL[key].to; FL[key].to = x; }
    syncFilterControls(); rerender();
   }
  });
 };
 onWhen('shared', 'shared', () => { pagerState.shared = 1; renderShared(); });
 onWhen('list', 'list', redoLists);
 onWhen('tasks', 'tk-ai', () => renderAiLogs());
 let aiTimer = null;
 document.addEventListener('input', e => {
  if (!e.target || e.target.id !== 'tk-ai-search') return;
  const v = e.target.value; clearTimeout(aiTimer);
  aiTimer = setTimeout(() => { aiLogsState.q = v; pagerState['items-Skill-tasks'] = 1; renderAiLogs(); }, 120);
 });
 document.addEventListener('change', e => {
  if (!e.target || e.target.id !== 'tk-ai-sort') return;
  aiLogsState.sort = e.target.value; pagerState['items-Skill-tasks'] = 1; renderAiLogs();
 });
 onChange('#tool-kind', v => { FL.tool.kind = v; redoLists(); });
 onChange('#tool-state', v => { FL.tool.state = v; redoLists(); });
 for (const k of ['archive', 'trash']) {
  const fn = k === 'archive' ? () => renderArchive() : () => renderTrash();
  const si = $('#' + k + '-search'); if (si) si.addEventListener('input', e => { FL[k].q = e.target.value; pagerState[k] = 1; fn(); });
  onChange('#' + k + '-cat', v => { FL[k].cat = v; pagerState[k] = 1; fn(); });
 }
 const technicalBox = $('#activity-include-technical');
 if (technicalBox) technicalBox.addEventListener('change', e => { if (!e.target.checked && FL.act.group === 'pns') { FL.act.group = 'all'; syncFilterControls(); } }, true);
 onChange('#activity-group', v => {
  FL.act.group = v;
  if (v === 'pns' && technicalBox && !technicalBox.checked) { technicalBox.checked = true; window.setActivityTechnicalFilter(technicalBox); return; }
  window.reloadActivity();
 });
 onWhen('act', 'activity', () => window.reloadActivity());

 /* ---- custom select dropdowns: đồng bộ nền thẻ trắng / surface-2 như Nhãn thay vì menu đen macOS ---- */
 function enhanceSelectToDropdown(selectEl) {
  if (!selectEl || selectEl.dataset.customEnhanced === '1') return;
  selectEl.dataset.customEnhanced = '1';
  selectEl.classList.add('uni-hidden-native-select');

  const menu = document.createElement('details');
  menu.className = 'uni-labelmenu uni-select-menu';
  if (selectEl.classList.contains('hidden') || selectEl.style.display === 'none') {
   menu.classList.add('hidden');
  }
  if (selectEl.id) menu.dataset.selectFor = selectEl.id;

  const summary = document.createElement('summary');
  summary.className = 'uni-labelbtn';
  const labelSpan = document.createElement('span');
  labelSpan.className = 'uni-select-label';
  const caret = document.createElement('span');
  caret.className = 'uni-caret';
  caret.setAttribute('aria-hidden', 'true');
  caret.innerHTML = I('chevron-down');
  summary.appendChild(labelSpan);
  summary.appendChild(caret);

  const pop = document.createElement('div');
  pop.className = 'uni-labelmenu-pop uni-select-pop';
  const list = document.createElement('div');
  list.className = 'uni-labelmenu-list';
  pop.appendChild(list);

  menu.appendChild(summary);
  menu.appendChild(pop);
  selectEl.insertAdjacentElement('afterend', menu);

  function syncOptions() {
   const allOpts = Array.from(selectEl.options || []);
   const opts = allOpts.filter(o => !o.hidden);
   const selIdx = selectEl.selectedIndex;
   const curOpt = opts.find(o => o.index === selIdx) || opts.find(o => o.value === selectEl.value) || opts[0];
   labelSpan.textContent = curOpt ? curOpt.text : '';

   list.innerHTML = opts.map(opt => {
    const isSel = opt.index === selIdx;
    return '<div class="uni-pop-row uni-select-item' + (isSel ? ' is-selected' : '') + (opt.dataset && opt.dataset.dim ? ' is-dim' : '') + '" data-val="' + esc(opt.value) + '" data-idx="' + opt.index + '">' +
     '<span class="uni-check">' + (isSel ? I('check') : '') + '</span>' +
     '<span class="uni-item-text">' + esc(opt.text) + '</span>' +
    '</div>';
   }).join('');
  }

  function adjustPosition() {
   if (getComputedStyle(pop).position !== 'absolute') return;
   const rect = menu.getBoundingClientRect();
   let left = 14;
   let right = document.documentElement.clientWidth - 14;
   for (let el = menu.parentElement; el && el !== document.body; el = el.parentElement) {
    if (!el.classList.contains('page') && getComputedStyle(el).overflowX === 'visible') continue;
    const box = el.getBoundingClientRect();
    if (!el.clientWidth) continue;
    left = Math.max(left, box.left + el.clientLeft);
    right = Math.min(right, box.left + el.clientLeft + el.clientWidth);
   }

   const width = pop.getBoundingClientRect().width;
   const preferredLeft = rect.left + width <= right ? rect.left : rect.right - width;
   const fittedLeft = Math.max(left, Math.min(preferredLeft, right - width));
   pop.style.left = (fittedLeft - rect.left) + 'px';
   pop.style.right = 'auto';
  }

  // Intercept property setters for value & selectedIndex so code changing select updates UI automatically
  const proto = HTMLSelectElement.prototype;
  const desc = Object.getOwnPropertyDescriptor(proto, 'value');
  if (desc && desc.set) {
   Object.defineProperty(selectEl, 'value', {
    get() { return desc.get.call(this); },
    set(v) {
     desc.set.call(this, v);
     syncOptions();
    },
    configurable: true
   });
  }
  const idxDesc = Object.getOwnPropertyDescriptor(proto, 'selectedIndex');
  if (idxDesc && idxDesc.set) {
   Object.defineProperty(selectEl, 'selectedIndex', {
    get() { return idxDesc.get.call(this); },
    set(v) {
     idxDesc.set.call(this, v);
     syncOptions();
    },
    configurable: true
   });
  }

  selectEl.addEventListener('change', syncOptions);

  menu.addEventListener('click', e => {
   const item = e.target.closest && e.target.closest('.uni-select-item');
   if (!item) return;
   const idx = Number(item.dataset.idx);
   if (!Number.isNaN(idx) && selectEl.selectedIndex !== idx) {
    selectEl.selectedIndex = idx;
    selectEl.dispatchEvent(new Event('change', { bubbles: true }));
   }
   menu.open = false;
   syncOptions();
  });

  menu.addEventListener('toggle', () => {
   if (menu.open) {
    document.querySelectorAll('details.uni-labelmenu[open]').forEach(d => {
     if (d !== menu) d.open = false;
    });
    adjustPosition();
    syncOptions();
   }
  });

  const optObserver = new MutationObserver(() => syncOptions());
  optObserver.observe(selectEl, { childList: true, subtree: true });

  const classObserver = new MutationObserver(() => {
   menu.classList.toggle('hidden', selectEl.classList.contains('hidden') || selectEl.style.display === 'none');
  });
  classObserver.observe(selectEl, { attributes: true, attributeFilter: ['class', 'style'] });

  syncOptions();
 }
 window.enhanceSelectToDropdown = enhanceSelectToDropdown;

 const initCustomSelects = () => {
  ['#shared-cat', '#shared-when', '#shared-data-sort', '#list-when', '#sort', '#tool-state', '#archive-cat', '#trash-cat', '#activity-group', '#activity-when'].forEach(sel => {
   const el = $(sel);
   if (el) enhanceSelectToDropdown(el);
  });
 };
 initCustomSelects();
 /* mọi ô chọn đơn (kể cả ô sinh sau) dùng menu chung. Loại trừ: data-native, ô chọn nhiều, ô nhỏ trong dòng bảng nhập dữ liệu. Ô chế độ giao diện cũng dùng menu chung (đồng bộ hình dạng). */
 const autoEnhanceSelects = root => {
  if (!root || root.nodeType !== 1) return;
  const list = root.matches('select') ? [root] : Array.from(root.querySelectorAll('select'));
  list.forEach(sel => {
   if (sel.hasAttribute('data-native') || sel.multiple || sel.size > 1 || sel.hasAttribute('data-bulk') || sel.closest('.imp-row')) return;
   enhanceSelectToDropdown(sel);
  });
 };
 autoEnhanceSelects(document.body);
 new MutationObserver(muts => { muts.forEach(m => m.addedNodes.forEach(n => autoEnhanceSelects(n))); }).observe(document.body, { childList: true, subtree: true });
 document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('[data-nolabel]'); if (!b) return;
  F.nolabel = !F.nolabel;
  redoLists(); renderLabelBar(currentBar());
 });
 function rerenderLists() { if (state.page === 'shared-data') renderShared(); else if (['Skill', 'Tool'].includes(state.page)) { renderItems(); renderArchive(); renderTrash(); } else if (state.page === 'archive') renderArchive(); else if (state.page === 'trash') renderTrash(); if (window.renderAiItems) window.renderAiItems(); if (typeof window.tkReloadAfterTags === 'function') window.tkReloadAfterTags(); window.scmRestoreContentScroll?.(); }
 function resetPages() { for (const k of Object.keys(pagerState)) if (k.startsWith('items-Skill') || k === 'shared') pagerState[k] = 1; }
 /* Đổi cỡ cửa sổ làm số cột đổi (2 sang 3 cột): dựng lại danh sách để mỗi trang vẫn đầy hàng */
 (() => { let last = '', t = 0; const cols = () => ['#shared-data-list', '#item-list', '#tk-ai-item-list', '#archive-list', '#trash-list'].map(s => { const h = document.querySelector(s); return h && h.offsetParent !== null ? gridPageSize(h) : '-'; }).join(','); window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { const k = cols(); if (last && k !== last) rerenderLists(); last = k; }, 250); }); setTimeout(() => { last = cols(); }, 1500); })();

 /* ---------- labels: interactions ---------- */
 const inAiLogs = el => !!(el && el.closest && el.closest('#tk-ai-logs-wrap'));   /* */
 const currentBar = () => state.page === 'shared-data' ? '#shared-label-bar' : state.page === 'tasks' ? '#tk-ai-label-bar' : '#list-label-bar';
 function refreshLabelsFor(itemId) {
  const item = state.items.find(x => x.id === itemId); if (!item) return;
  document.querySelectorAll(`[data-labels-for="${CSS.escape(itemId)}"]`).forEach(el => {
   const pop = el.querySelector('details.uni-pop');
   const wasOpen = pop?.open;
   const searchVal = pop?.querySelector('.uni-pop-search')?.value || '';
   const tmp = document.createElement('div'); tmp.innerHTML = labelsHtml(item, true);
   const next = tmp.firstElementChild; el.replaceWith(next);
   if (wasOpen) {
    const d = next.querySelector('details.uni-pop');
    if (d) {
     d.open = true;
     if (searchVal) {
      const sInp = d.querySelector('.uni-pop-search');
      if (sInp) {
       sInp.value = searchVal;
       const q = searchVal.trim().toLocaleLowerCase('vi');
       d.querySelectorAll('.uni-pop-row').forEach(r => r.classList.toggle('hidden', !!q && !r.textContent.toLocaleLowerCase('vi').includes(q)));
      }
     }
    }
   }
  });
 }
 document.addEventListener('change', async e => {
  const cb = e.target.closest && e.target.closest('input[data-assign]'); if (!cb) return;
  const itemId = cb.dataset.assign, tagId = cb.value;
  try {
   await call('/api/item-tags', {method: cb.checked ? 'POST' : 'DELETE', body: JSON.stringify({item_id: itemId, tag_id: tagId})});
   const tag = L.tags.find(t => t.id === tagId), list = (L.map.get(itemId) || []).filter(t => t.id !== tagId);
   if (cb.checked && tag) list.push({id: tag.id, name: tag.name, color: tag.color});
   list.sort((a, b) => a.name.localeCompare(b.name, 'vi')); L.map.set(itemId, list);
   if (tag) tag.item_count = Math.max(0, (Number(tag.item_count) || 0) + (cb.checked ? 1 : -1));
   refreshLabelsFor(itemId); renderLabelBar(currentBar());
   if (typeof window.renderAiItems === 'function') window.renderAiItems();
  } catch (err) { cb.checked = !cb.checked; say(err.message, true); }
 });
 document.addEventListener('keydown', async e => {
  if (e.key === 'Escape') {
   if (document.querySelector('#action-dialog-backdrop:not(.hidden)')) return;   /* hộp xác nhận đang mở thì Esc chỉ đóng hộp xác nhận */
   if (document.getElementById('label-mgr')) { e.preventDefault(); e.stopImmediatePropagation(); closeLabelManager(); }
   return;
  }
  const inp = e.target.closest && e.target.closest('input[data-new-label]'); if (!inp || e.key !== 'Enter') return;
  e.preventDefault(); const name = inp.value.trim(); if (!name) return; const itemId = inp.dataset.newLabel;
  try {
   const d = await call('/api/tags', {method: 'POST', body: JSON.stringify({name, color: PALETTE[L.tags.length % PALETTE.length]})});
   await call('/api/item-tags', {method: 'POST', body: JSON.stringify({item_id: itemId, tag_id: d.tag.id})});
   await loadLabels(); rerenderLists();
   if (typeof window.renderAiItems === 'function') window.renderAiItems();
   const pop = document.querySelector(`[data-labels-for="${CSS.escape(itemId)}"] details.uni-pop`); if (pop) pop.open = true;
   say(CHU.daTaoVaGanNhan + name + '”');
  } catch (err) { say(err.message, true); }
 });
 document.addEventListener('click', e => {
  const t = e.target; if (!t.closest) return;
  const chip = t.closest('button[data-tag-chip]');
  if (chip) {
   const id = chip.dataset.tagChip;
   if (typeof window.onTagChipClicked === 'function' && window.onTagChipClicked(id)) return;
   const selSet = inAiLogs(chip) ? L.aiSel : L.selected;   /* chip trên thẻ Nhật ký lọc theo bộ nhãn riêng */
   if (selSet.has(id)) selSet.delete(id); else selSet.add(id);
   resetPages(); rerenderLists(); return;
  }
  if (t.closest('[data-clear-labels]')) { if (inAiLogs(t)) { L.aiSel.clear(); L.aiNone = false; } else { L.selected.clear(); F.nolabel = false; } resetPages(); rerenderLists(); return; }
  if (t.closest('[data-open-labels]')) { L.barOpen = false; document.querySelectorAll('details.uni-labelmenu[open]').forEach(d => { d.open = false; }); openLabelManager(); return; }
  document.querySelectorAll('details.uni-pop[open], details.uni-menu[open], details.uni-labelmenu[open]').forEach(d => { if (!d.contains(t) || t.closest('.uni-menu-pop button, .uni-menu-pop a')) { d.open = false; if (d.classList.contains('uni-labelmenu') && d.closest('.uni-label-bar')) L.barOpen = false; } });
 });

 document.addEventListener('toggle', e => {
  const d = e.target;
  if (!d || !d.classList) return;
  if (d.classList.contains('uni-labelmenu') && d.closest('.uni-label-bar')) L.barOpen = d.open;
  if (d.classList.contains('uni-pop') && d.open) {
   const body = d.querySelector('.uni-pop-body');
   if (body) {
    const rect = d.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom;
    const spaceAbove = rect.top;
    if (spaceBelow < 310 && spaceAbove > spaceBelow) {
     body.classList.add('pop-up');
    } else {
     body.classList.remove('pop-up');
    }
    /* so với mép phải/trái của khung cuộn chứa menu (không chỉ cửa sổ): lấn qua mép phải thì nhảy sang trái nếu bên trái còn đủ chỗ */
    body.classList.remove('pop-right');
    let bound = {left: 0, right: window.innerWidth};
    for (let el = d.parentElement; el && el !== document.body; el = el.parentElement) {
     const cs = getComputedStyle(el);
     if (/(auto|scroll|hidden|clip)/.test(cs.overflowX + cs.overflowY)) { const r = el.getBoundingClientRect(); if (r.width > 0) { bound = {left: Math.max(0, r.left), right: Math.min(window.innerWidth, r.right)}; break; } }
    }
    const W = body.offsetWidth, M = 16, overRight = rect.left + W > bound.right - M, fitsLeft = rect.right - W >= bound.left + M;
    if (overRight && fitsLeft) body.classList.add('pop-right');
   }
  }
 }, true);
 document.addEventListener('change', e => {
  const cb = e.target.closest && e.target.closest('input[data-filter-tag]');
  if (!cb) return;
  const id = cb.dataset.filterTag;
  const ai = inAiLogs(cb);
  if (id === '__none__') {
   if (ai) L.aiNone = cb.checked; else F.nolabel = cb.checked;
  } else {
   const selSet = ai ? L.aiSel : L.selected;
   if (cb.checked) selSet.add(id); else selSet.delete(id);
  }
  resetPages();
  rerenderLists();
 });
 document.addEventListener('input', e => {
  const si = e.target.closest && e.target.closest('input[data-bar-search]');
  if (si) { L.barQuery = si.value; L.barFocusSearch = true; renderLabelBar(currentBar()); return; }
  const ps = e.target.closest && e.target.closest('input[data-pop-search]');
  if (ps) { const q = ps.value.trim().toLocaleLowerCase('vi'); ps.closest('.uni-pop-body').querySelectorAll('.uni-pop-row').forEach(r => r.classList.toggle('hidden', !!q && !r.textContent.toLocaleLowerCase('vi').includes(q))); }
 });
 /*<chung>*/
 Object.assign(SD, {initCustomSelects});
 /*</chung>*/
})();
