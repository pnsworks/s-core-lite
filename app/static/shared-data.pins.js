/* Kho dữ liệu chung: ghim, kéo thả, điều khiển trang (tách từ shared-data.js). Biến dùng chung: window.__SD */
(() => {
 'use strict';
 /*<chung>*/
 const SD = window.__SD; if (!SD || SD.__p5) return; SD.__p5 = true;
 const {$, call, say, L, shared, syncUnlinkedSet, loadLabels, card, pinCollapsed, renderAiLogs, renderShared, resetPages,
  rerenderLists, initCustomSelects, updateMcpBanner, toolShow, teamSync, actKeepLoad, autoLoad, updateBackupSummary, restoreBkTabs} = SD;
 /*</chung>*/
 /* ---------- ghim bài ---------- */
 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-pin]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  const id = b.dataset.pin, item = state.items.find(x => x.id === id); if (!item) return;
  const next = !item.pinned;
  try {
   const res = await call('/api/items/' + encodeURIComponent(id) + '/' + (next ? 'pin' : 'unpin'), {method: 'POST', body: '{}'});
   if (res && res.item) Object.assign(item, res.item); else { item.pinned = next ? 1 : 0; item.pinned_at = next ? new Date().toISOString() : null; }
   for (const pin of (res && res.pins) || []) { const cached = state.items.find(x => x.id === pin.id); if (cached) Object.assign(cached, pin); }
   rerenderLists();
   if (typeof loadAll === 'function') {
     await loadAll();
     rerenderLists();
   }
   say(next ? CHU.daGhimTepLenDauDanh : CHU.daBoGhim);
  } catch (err) { say(CHU.khongGhimDuoc + err.message, true); }
 }, true);

 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-pin-lock]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  const item = state.items.find(x => x.id === b.dataset.pinLock); if (!item) return;
  const next = !item.pin_locked;
  try {
   await call('/api/items/' + encodeURIComponent(item.id) + (next ? '/pin-lock' : '/pin-unlock'), {method: 'POST', body: '{}'});
   item.pin_locked = next ? 1 : 0;
   rerenderLists();
   if (typeof loadAll === 'function') loadAll().catch(() => {});
   say(next ? CHU.daKhoaViTriGhim : CHU.daMoKhoaViTriGhim);
  } catch (err) { say(CHU.khongDoiDuocKhoaGhim + err.message, true); }
 }, true);

 /* ---------- Nhấn giữ rồi kéo để đổi vị trí ----------
 Theo chuẩn dnd-kit / SortableJS: giữ 250ms, lệch tối đa 5px thì mới tính là giữ; thẻ nhấc lên, thẻ khác trượt chỗ (FLIP 200ms);
 tự cuộn khi gần mép; rê vào số trang 0,6 giây thì sang trang; thả là lưu; Esc hủy. */
 const SORT = {delay: 250, tolerance: 5, anim: 200, edge: 80, maxScroll: 18, pageHover: 600, inset: 0.2};
 const SORT_SEL = ['#shared-data-list', '#item-list', '#tk-ai-item-list'].map(s => s + ' > .uni-card.is-pinned[data-card]').join(',');   /* chỉ kéo đổi chỗ trong nhóm đã ghim; danh sách thường xếp theo Sửa/Tạo mới nhất, cũ nhất */
 const SORT_SKIP = 'button,a,input,textarea,select,summary,details,label,[data-pin-lock],.uni-menu-pop';
 let sortSt = null, sortGuardUntil = 0;

 async function saveOrder(orderIds) {   /* chỉ lưu thứ tự nhóm đã ghim (pin_order); danh sách thường không còn thứ tự thủ công. Gộp vào thứ tự ghim toàn kho vì danh sách đang lọc chỉ là một phần */
  const num = v => v == null ? 2147483647 : Number(v), str = v => String(v || '');
  const active = state.items.filter(x => x.type === 'Skill' && (x.status || 'active') === 'active');
  const gPins = active.filter(x => x.pinned).sort((a, b) => num(a.pin_order) - num(b.pin_order) || str(b.pinned_at).localeCompare(str(a.pinned_at)) || a.id.localeCompare(b.id));
  const merge = (glob, subset) => { const set = new Set(subset); let i = 0; return glob.map(x => set.has(x.id) ? subset[i++] : x.id); };
  const pinSet = new Set(gPins.map(x => x.id));
  const pin_ids = merge(gPins, orderIds.filter(id => pinSet.has(id)));
  try {
   if (pin_ids.length) await call('/api/pins/order', {method: 'POST', body: JSON.stringify({ids: pin_ids})});
   const byId = new Map(state.items.map(x => [x.id, x]));
   pin_ids.forEach((id, i) => { const it = byId.get(id); if (it) it.pin_order = i; });
   return true;
  } catch (err) { say(CHU.chuaLuuDuocThuTu + err.message, true); return false; }
 }
 function sortGroups(host) {   /* thứ tự đang hiện trên màn hình: nhóm ghim và nhóm thường (trang hiện tại) */
  const ctx = (window.__sortCtx || {})[host.id]; if (!ctx) return null;
  const cards = [...host.querySelectorAll(':scope > .uni-card[data-card]')];
  const domPins = cards.filter(c => c.classList.contains('is-pinned')).map(c => c.dataset.card);
  const domOthers = cards.filter(c => !c.classList.contains('is-pinned')).map(c => c.dataset.card);
  const pinsAll = ctx.all.filter(x => x.pinned).map(x => x.id);
  const pins = pinsAll.length === domPins.length && domPins.every(id => pinsAll.includes(id)) ? domPins : pinsAll;
  const unpinned = ctx.list.map(x => x.id), start = ((pagerState[ctx.pkey] || 1) - 1) * ctx.size;
  const slice = unpinned.slice(start, start + domOthers.length);
  if (slice.length !== domOthers.length || !domOthers.every(id => slice.includes(id))) return null;
  return {ctx, pins, others: unpinned.slice(0, start).concat(domOthers, unpinned.slice(start + domOthers.length))};
 }

 function sortScrollParent(el) {
  for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
   const o = getComputedStyle(p).overflowY;
   if ((o === 'auto' || o === 'scroll') && p.scrollHeight > p.clientHeight + 1) return p;
  }
  return null;
 }

 function sortLayoutRect(el) {   /* khung của thẻ ở chỗ nó sẽ đứng sau khi trượt xong */
  const r = el.getBoundingClientRect(), t = getComputedStyle(el).transform;
  if (!t || t === 'none') return r;
  const m = new DOMMatrixReadOnly(t);
  return {left: r.left - m.m41, right: r.right - m.m41, top: r.top - m.m42, bottom: r.bottom - m.m42, width: r.width, height: r.height};
 }

 function sortCleanup(st) {
  clearTimeout(st.timer); clearTimeout(st.pressTimer); cancelAnimationFrame(st.raf);
  if (st.card) st.card.classList.remove('sort-press', 'sort-placeholder');
  if (st.ghost) st.ghost.remove();
  document.documentElement.classList.remove('is-sorting');
  try { if (st.card && st.card.hasPointerCapture && st.card.hasPointerCapture(st.pid)) st.card.releasePointerCapture(st.pid); } catch (e) {}
 }

 function sortActivate() {
  const st = sortSt; if (!st || st.phase !== 'pending') return;
  if (!st.card.isConnected) { sortCleanup(st); sortSt = null; return; }
  st.phase = 'active'; st.timer = null;
  const r = st.card.getBoundingClientRect(); st.r0 = r;
  const g = st.card.cloneNode(true); g.removeAttribute('data-card'); g.classList.remove('sort-press'); g.classList.add('sort-ghost');
  g.style.cssText = 'position:fixed;left:' + r.left + 'px;top:' + r.top + 'px;width:' + r.width + 'px;height:' + r.height + 'px;margin:0;z-index:10050;pointer-events:none;';
  document.body.appendChild(g); st.ghost = g;
  st.card.classList.remove('sort-press'); st.card.classList.add('sort-placeholder');
  document.documentElement.classList.add('is-sorting');
  try { st.card.setPointerCapture(st.pid); } catch (e) {}
  st.lastSwap = 0; st.raf = requestAnimationFrame(sortFrame);
 }

 function sortFlipMove(st, target) {   /* đổi chỗ thẻ đang kéo với thẻ đích, các thẻ khác trượt êm sang chỗ mới (FLIP)
 tách hẳn 5 bước đọc/ghi, không xen kẽ đọc-ghi-đọc như trước (mỗi lần xen kẽ ép trình duyệt tính lại layout một lần, càng nhiều thẻ càng giật).
 Theo đúng cách dnd-kit/SortableJS: đọc vị trí CŨ của tất cả thẻ, di chuyển DOM, đọc vị trí MỚI của tất cả thẻ, ghi transform đảo ngược cho tất cả,
 ép tính layout lại MỘT LẦN DUY NHẤT cho cả lô, rồi mới ghi hiệu ứng cho tất cả. */
  const host = st.host, cards = [...host.querySelectorAll(':scope > .uni-card')];
  const first = new Map(cards.map(c => [c, c.getBoundingClientRect()]));   /* 1) đọc vị trí cũ, tất cả thẻ */
  const after = !!(st.card.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING);
  host.insertBefore(st.card, after ? target.nextSibling : target);
  const last = new Map(cards.map(c => [c, c.getBoundingClientRect()]));   /* 2) đọc vị trí mới, tất cả thẻ (chưa ghi gì nên không ép layout) */
  const moving = [];
  for (const c of cards) {   /* 3) ghi transform đảo ngược cho thẻ cần trượt (chỉ ghi, không đọc lại nên không ép layout) */
   if (c === st.card) continue;
   const f = first.get(c), l = last.get(c), dx = f.left - l.left, dy = f.top - l.top;
   if (dx || dy) { c.style.transition = 'none'; c.style.transform = 'translate(' + dx + 'px,' + dy + 'px)'; moving.push(c); }
  }
  if (moving.length) {
   moving[0].offsetHeight;   /* 4) ép tính layout lại một lần duy nhất cho cả lô */
   for (const c of moving) { c.style.transition = 'transform ' + SORT.anim + 'ms cubic-bezier(.2,0,0,1)'; c.style.transform = ''; }   /* 5) ghi để chạy hiệu ứng */
   setTimeout(() => moving.forEach(c => { c.style.transition = ''; }), SORT.anim + 40);
  }
  st.moved = true;
 }

 async function sortGoPage(st, page) {   /* chuyển thẻ đang kéo sang trang khác: đầu trang nếu đi tới, cuối trang nếu quay lui */
  const g = sortGroups(st.host); if (!g || st.card.classList.contains('is-pinned')) return;
  const cur = pagerState[g.ctx.pkey] || 1; if (page === cur) return;
  const size = g.ctx.size, others = g.others.filter(id => id !== st.id);
  let pos = page > cur ? (page - 1) * size : page * size - 1;
  pos = Math.max(0, Math.min(pos, others.length)); others.splice(pos, 0, st.id);
  st.busy = true;
  const ok = await saveOrder(g.pins.concat(others));
  if (!sortSt || sortSt !== st) return;
  if (!ok) { sortEnd(false); return; }
  pagerState[g.ctx.pkey] = page; rerenderLists(); st.moved = true;
  const el = [...st.host.querySelectorAll(':scope > .uni-card[data-card]')].find(c => c.dataset.card === st.id);
  if (!el) { sortEnd(false); return; }
  st.card = el; el.classList.add('sort-placeholder'); st.busy = false; st.hoverBtn = null;
 }

 function sortFrame() {
  const st = sortSt; if (!st || st.phase !== 'active') return;
  st.raf = requestAnimationFrame(sortFrame);
  if (!st.card.isConnected) {   /* danh sách vẽ lại giữa chừng: tìm lại đúng thẻ, không có thì hủy */
   const el = [...st.host.querySelectorAll(':scope > .uni-card[data-card]')].find(c => c.dataset.card === st.id);
   if (!el) { sortEnd(false); return; }
   st.card = el; el.classList.add('sort-placeholder');
  }
  st.ghost.style.transform = 'translate3d(' + (st.x - st.sx) + 'px,' + (st.y - st.sy) + 'px,0) scale(1.02)';
  /* tự cuộn khi kéo gần mép trên/dưới, càng sát mép càng nhanh */
  const sp = sortScrollParent(st.host), box = sp ? sp.getBoundingClientRect() : {top: 0, bottom: window.innerHeight};
  const dTop = st.y - Math.max(0, box.top), dBot = Math.min(window.innerHeight, box.bottom) - st.y;
  let v = 0; if (dTop < SORT.edge) v = -(SORT.edge - Math.max(0, dTop)) / SORT.edge; else if (dBot < SORT.edge) v = (SORT.edge - Math.max(0, dBot)) / SORT.edge;
  if (v) { const dy = v * SORT.maxScroll; if (sp) sp.scrollTop += dy; else window.scrollBy(0, dy); }
  if (st.busy) return;
  const now = Date.now(), pinned = st.card.classList.contains('is-pinned');
  /* rê vào số trang một lúc thì sang trang đó */
  const under = document.elementFromPoint(st.x, st.y), pb = under && under.closest ? under.closest('[data-pager-page]') : null;
  if (pb && !pb.disabled && !pinned) {
   if (st.hoverBtn !== pb) { st.hoverBtn = pb; st.hoverAt = now; }
   else if (now - st.hoverAt > SORT.pageHover) { st.hoverBtn = null; sortGoPage(st, Number(pb.dataset.pagerPage) || 1); return; }
  } else st.hoverBtn = null;
  if (now - st.lastSwap < 80) return;
  /* thẻ đích: thẻ cùng nhóm (ghim / thường), không khóa vị trí, con trỏ nằm trong phần giữa của thẻ */
  for (const c of st.host.querySelectorAll(':scope > .uni-card[data-card]')) {
   if (c === st.card || c.classList.contains('is-pinned') !== pinned || c.dataset.pinLocked === '1') continue;
   const r = sortLayoutRect(c), ix = r.width * SORT.inset, iy = r.height * SORT.inset;   /* vị trí đích, bỏ qua phần đang trượt, để không đổi qua đổi lại */
   if (st.x >= r.left + ix && st.x <= r.right - ix && st.y >= r.top + iy && st.y <= r.bottom - iy) { st.lastSwap = now; sortFlipMove(st, c); break; }
  }
 }

 function sortEnd(commit) {
  const st = sortSt; if (!st) return; sortSt = null;
  if (st.phase === 'pending') { sortCleanup(st); return; }
  cancelAnimationFrame(st.raf); sortGuardUntil = Date.now() + 350;
  const done = async ok => {
   sortCleanup(st);
   if (ok && st.moved) {
    const g = sortGroups(st.host);
    if (g && await saveOrder(g.pins.concat(g.others))) { rerenderLists(); say(CHU.daLuuViTri); return; }
   }
   if (st.moved) rerenderLists();   /* hủy: vẽ lại đúng thứ tự đã lưu */
  };
  if (!commit || !st.ghost) { done(false); return; }
  const r = st.card.getBoundingClientRect();   /* thả: thẻ bay vào đúng chỗ rồi mới lưu */
  st.ghost.style.transition = 'transform 160ms cubic-bezier(.2,0,0,1),box-shadow 160ms ease';
  st.ghost.style.transform = 'translate3d(' + (r.left - st.r0.left) + 'px,' + (r.top - st.r0.top) + 'px,0) scale(1)';
  setTimeout(() => done(true), 170);
 }

 document.addEventListener('pointerdown', e => {
  if (sortSt || e.button !== 0 || !e.isPrimary) return;
  if (window.isDragSelecting && window.isDragSelecting()) return;
  const t = e.target; if (!t || !t.closest) return;
  const card = t.closest(SORT_SEL);
  if (!card || card.dataset.pinLocked === '1' || t.closest(SORT_SKIP)) return;
  const st = sortSt = {phase: 'pending', card, host: card.parentElement, id: card.dataset.card, pid: e.pointerId, sx: e.clientX, sy: e.clientY, x: e.clientX, y: e.clientY};
  st.pressTimer = setTimeout(() => { if (sortSt === st && st.phase === 'pending') card.classList.add('sort-press'); }, 90);
  st.timer = setTimeout(sortActivate, SORT.delay);
 }, true);
 document.addEventListener('pointermove', e => {
  const st = sortSt; if (!st || e.pointerId !== st.pid) return;
  st.x = e.clientX; st.y = e.clientY;
  if (st.phase === 'pending' && Math.hypot(st.x - st.sx, st.y - st.sy) > SORT.tolerance) { sortCleanup(st); sortSt = null; }
 }, true);
 document.addEventListener('pointerup', e => { if (sortSt && e.pointerId === sortSt.pid) sortEnd(true); }, true);
 document.addEventListener('pointercancel', e => { if (sortSt && e.pointerId === sortSt.pid) sortEnd(false); }, true);
 document.addEventListener('keydown', e => { if (e.key === 'Escape' && sortSt && sortSt.phase === 'active') { e.preventDefault(); e.stopPropagation(); sortEnd(false); } }, true);
 document.addEventListener('touchmove', e => { if (sortSt && sortSt.phase === 'active' && e.cancelable) e.preventDefault(); }, {passive: false, capture: true});
 document.addEventListener('contextmenu', e => { if (sortSt && sortSt.phase === 'active') e.preventDefault(); }, true);
 document.addEventListener('selectstart', e => { if (sortSt) e.preventDefault(); }, true);
 document.addEventListener('dragstart', e => { if (sortSt) e.preventDefault(); }, true);
 document.addEventListener('click', e => { if (Date.now() < sortGuardUntil) { e.preventDefault(); e.stopPropagation(); } }, true);

 document.addEventListener('click', e => {   /* thu gọn / mở rộng nhóm đã ghim */
  const t = e.target.closest && e.target.closest('[data-pin-toggle]'); if (!t) return;
  e.preventDefault(); e.stopPropagation();
  try { localStorage.setItem('scmPinCollapsed', pinCollapsed() ? '0' : '1'); } catch (err) { /* không bắt buộc */ }
  resetPages(); rerenderLists();
 }, true);

 /* ---------- Kho dữ liệu chung controls, page hooks ---------- */
 document.addEventListener('click', e => { const t = e.target.closest && e.target.closest('[data-section-filter]'); if (t) { shared.section = t.dataset.sectionFilter; pagerState.shared = 1; renderShared(); } });
 let sharedTimer = null;
 const sq = $('#shared-data-search'); if (sq) sq.addEventListener('input', e => { clearTimeout(sharedTimer); sharedTimer = setTimeout(() => { shared.q = e.target.value; pagerState.shared = 1; renderShared(); }, 120); });
 const ss = $('#shared-data-sort'); if (ss) { ss.addEventListener('change', e => { shared.sort = e.target.value; pagerState.shared = 1; renderShared(); }); }
 function afterPage(p) {
  initCustomSelects();
  if (p === 'shared-data') { const c = $('#crumb-current'); if (c) c.textContent = window.liteLanguage.select('Kho dữ liệu chung','Shared data'); renderShared(); loadLabels().then(renderShared); }
  if (p === 'tasks') { renderAiLogs(); }
  const px = $('#create-proxmox-mcp'); if (px) px.classList.toggle('hidden', p !== 'Tool');
  const lb = $('#list-label-bar'); if (lb) lb.classList.toggle('hidden', p !== 'Skill');
  if (p === 'Tool') updateMcpBanner(); else { const mb = $('#mcp-banner'); if (mb) mb.classList.add('hidden'); }
  if (p === 'Tool') toolShow();
  teamSync();
  if (p === 'backups') { restoreBkTabs?.(); updateBackupSummary(); window.loadFullBackups?.(); autoLoad(); }
  if (p === 'activity') { actKeepLoad(); }
  window.scmSnap?.schedule();
 }
 const origSetPage = window.setPage;
 window.setPage = function (p) { origSetPage(p); afterPage(p); };
 if (state.page && state.page !== 'overview' && state.page !== 'tasks') {
  if (state._loadedOnce) {
   if (state.page === 'Skill' || state.page === 'Tool') renderItems();
   else if (state.page === 'archive') renderArchive();
   else if (state.page === 'trash') renderTrash();
  }
  afterPage(state.page);
  window.scmRestoreContentScroll?.();
 }
 const origLoadAll = window.loadAll;
 window.loadAll = async function () { await origLoadAll(); await loadLabels(); await syncUnlinkedSet(); rerenderLists(); window.scmRestoreContentScroll?.(); };
 /* lúc trang vừa mở, lần nạp đầu chạy trước khi bọc loadAll nên danh sách Chưa liên kết không được lấy (nút ghi 0 và bấm không ăn dù có 63 tệp); lấy ngay một lần ở đây */
 syncUnlinkedSet().then(() => rerenderLists()).catch(() => {});
 const origRender = window.render;
 window.render = function () {
  origRender();
  teamSync();
  if (!L.loaded && !L.loading) { L.loading = true; loadLabels().then(() => { L.loading = false; origRender(); if (state.page === 'shared-data') renderShared(); window.scmRestoreContentScroll?.(); }); }
  else if (state.page === 'shared-data') renderShared();
 };
 teamSync(); setTimeout(teamSync, 600); setTimeout(teamSync, 2000);

 /* Sự kiện bấm xác nhận gán nhãn gợi ý trên thẻ bài */
 document.addEventListener('click', async e => {
  const pill = e.target.closest && e.target.closest('[data-apply-tag]');
  if (!pill) return;
  e.stopPropagation();
  e.preventDefault();
  const tagId = pill.dataset.applyTag;
  const itemId = pill.dataset.applyItem;
  const tagName = pill.dataset.applyName;
  try {
   pill.disabled = true;
   await api('/api/item-tags', {
    method: 'POST',
    body: JSON.stringify({ item_id: itemId, tag_id: tagId })
   });
   toast(CHU.daGanNhan + tagName + CHU.choTep);
   await loadLabels();
   rerenderLists();
  } catch (err) {
   toast(CHU.khongGanDuocNhan + err.message, true);
   pill.disabled = false;
  }
 });

 /* bấm x trên nhãn gợi ý thì bỏ riêng nhãn đó, không gợi ý lại cho thẻ này */
 document.addEventListener('click', e => {
  const x = e.target.closest && e.target.closest('[data-dismiss-tag]');
  if (!x) return;
  e.stopPropagation();
  e.preventDefault();
  window.scmDismissTagSuggestion?.(x.dataset.dismissItem, x.dataset.dismissTag);
  rerenderLists();
 });

})();
