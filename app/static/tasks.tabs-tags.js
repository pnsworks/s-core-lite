/* Công việc: tab con và nhãn công việc (tách từ tasks.js). Biến dùng chung: window.__TK */
(() => {
 'use strict';
 /*<chung>*/
 const TK = window.__TK; if (!TK || TK.__p6) return; TK.__p6 = true;
 const {$, E, say, S, foldVi, api, buildPage, refreshAiAct, render, load, loadTagNames, refreshProjects, refreshCount, catOptions,
  confirmBox, formTagSummaryHtml, formTagListHtml, ghTabOpen} = TK;
 Object.assign(TK, {syncTaskTabs, openTaskLabelManager, openProjectNameManager, switchSubview, syncTaskHash});
 /*</chung>*/
 /* ---------- Chuyển đổi Sub-tab Bảng công việc / Đội AI / Nhật ký công việc AI / Lịch sử thay đổi ---------- */
 const SUBVIEWS = ['board', 'ai-team', 'ai-logs', 'git-history'];
 const VIEW_HASHES = ['archive', 'trash'];
 function viewFromHash() {
  const h = (location.hash || '').replace(/^#/, '');
  if (h === 'tasks/archive') return 'archive';
  if (h === 'tasks/trash') return 'trash';
  return 'board';
 }
 function subviewFromHash() {
  const h = (location.hash || '').replace(/^#/, '');
  if (h === 'tasks' || h === 'tasks/archive' || h === 'tasks/trash') return 'board';
  if (h.startsWith('tasks/')) {
   const sub = h.slice(6);
   if (SUBVIEWS.includes(sub)) return sub;
  }
  return '';
 }
 function hashForSubview(view) {
  if (view === 'board') {
   if (S.view === 'archive') return '#tasks/archive';
   if (S.view === 'trash') return '#tasks/trash';
  }
  return view && view !== 'board' ? '#tasks/' + view : '#tasks';
 }
 function syncTaskHash() {
  if (!S.visible) return;
  const h = hashForSubview(S.subview || 'board');
  const next = location.pathname + location.search + h;
  try { if (location.hash !== h) history.replaceState(null, '', next); } catch (e) {}
 }
 function syncTaskTabs() {
  const aiPanelOpen = Boolean($('#tk-board-wrap')?.classList.contains('tk-ai-panel-open'));
  document.querySelectorAll('.tk-subview-btn[data-tk-subview]').forEach(b => b.classList.toggle('active', b.dataset.tkSubview === S.subview && (b.dataset.tkSubview !== 'board' || (S.view === 'board' && !aiPanelOpen))));   /* chỉ một chỗ sáng: xem Lưu trữ/Thùng rác hoặc mở Sửa lời nhắc/Chi tiết kỹ thuật thì tab Kanban tắt */
  const ab = $('#tk-arch-btn'); if (ab) ab.classList.toggle('tk-view-active', S.subview === 'board' && S.view === 'archive');
  const tb = $('#tk-trash-btn'); if (tb) tb.classList.toggle('tk-view-active', S.subview === 'board' && S.view === 'trash');
 }
 async function switchSubview(view, updateHash = true) {
  if (!SUBVIEWS.includes(view)) view = 'board';
  S.subview = view;
  syncTaskTabs();
  const boardWrap = $('#tk-board-wrap'), teamSec = $('#team-section'), aiLogsWrap = $('#tk-ai-logs-wrap'), gitWrap = $('#tk-git-wrap');
  if (boardWrap) boardWrap.classList.toggle('hidden', view !== 'board');
  const aiBar = $('#ai-enter'); if (aiBar && view === 'board') aiBar.classList.toggle('hidden', S.view !== 'board');
  if (teamSec) teamSec.classList.toggle('hidden', view !== 'ai-team');
  if (aiLogsWrap) aiLogsWrap.classList.toggle('hidden', view !== 'ai-logs');
  if (gitWrap) gitWrap.classList.toggle('hidden', view !== 'git-history');
  if (updateHash && S.visible) {
   syncTaskHash();
  }
  if (typeof window.teamSync === 'function') window.teamSync();
  if (view === 'board') { requestAnimationFrame(() => { if (typeof window.tkAutoFitCols === 'function') window.tkAutoFitCols(); }); }
   if (view === 'git-history') { ghTabOpen(); return; }
  if (view === 'ai-logs') {
   if (typeof window.renderAiItems === 'function') window.renderAiItems();
   if (!state._loadedOnce && typeof loadAll === 'function') await loadAll();
   else if (typeof loadAll === 'function') loadAll();
   if (typeof window.renderAiItems === 'function') window.renderAiItems();
   window.scmRestoreContentScroll?.();
  }
 }
 document.addEventListener('click', async e => {
  const subviewBtn = e.target.closest && e.target.closest('[data-tk-subview]');
  if (subviewBtn) {
   const targetSub = subviewBtn.dataset.tkSubview;
   if (typeof window.__closeAiPanels === 'function') window.__closeAiPanels();
   const needRender = S.view !== 'board';
   if (needRender) { S.view = 'board'; S.sel.clear(); }
   await switchSubview(targetSub, true);
   if (needRender) render();
   return;
  }
 });

 /* ---------- gắn vào app.js mà không sửa app.js ---------- */
 const originalSetPage = window.setPage;
 if (typeof originalSetPage === 'function') {
  window.setPage = function (page) {
   const result = originalSetPage.apply(this, arguments);
   const show = page === 'tasks';
   const el = $('#tasks-page');
   if (el) el.classList.toggle('hidden', !show);
   S.visible = show;
   if (!show) { if (TK.resetFilters) TK.resetFilters(); }  /* rời tab Công việc thì xóa bộ lọc (gồm cả nhãn đã chọn) */
   if (page === 'overview') refreshCount();
   if (show) {
    buildPage();
    const sv = subviewFromHash();
    const vh = viewFromHash();
    if (sv) S.subview = sv;
    if (VIEW_HASHES.includes(vh)) { S.view = vh; S._fv = vh; }
    else if (sv) { S.view = 'board'; }
    if (!window.__scmBooting && !window.__scmUrlSyncing) window.scmUrl?.clearParam('doc');
    const si = $('#tk-search'), pr = $('#tk-pri'), pj = $('#tk-project'); if (si) si.value = S.q; if (pr) pr.value = S.pri; if (pj) pj.value = S.project;
    const crumb = $('#crumb-current'); if (crumb) crumb.textContent = window.liteLanguage.select('Công việc','Tasks');
    loadTagNames();
    load(false);
    switchSubview(S.subview || 'board', true);
    if (vh === 'archive') TK.showArchive?.();
    else if (vh === 'trash') TK.showTrash?.();
    else if (S.loaded && S.view === 'board' && (!S.subview || S.subview === 'board')) render();
   } else {
    if (typeof window.teamSync === 'function') window.teamSync();
    if (location.hash === '#tasks' || (location.hash || '').startsWith('#tasks/')) {
     try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {}
    }
   }
   return result;
  };
 }
 setInterval(() => { if (S.visible && !document.hidden && !S.dialog && !S.dragId) load(true); }, 15000);
 setInterval(() => { if (!S.visible && !document.hidden) refreshCount(); }, 60000);
 setInterval(() => { if (S.visible && !document.hidden && !S.dragId) refreshAiAct(); }, 5000);
 refreshAiAct();
 if (S.overviewLoaded && TK.renderOverview) TK.renderOverview(S.tasks);
 refreshCount();
 window.scmSyncTaskFromUrl = async function (opts = {}) {
  const cvId = window.scmUrl?.getParam('cv') || '';
  if (!cvId) {
   document.documentElement.classList.remove('boot-overlay');
   if ((S.dialog && S.dialog.id) || S._cvLoadingId) TK.closeDialog?.(true, {fromPop: true});
   return;
  }
  if ((S.dialog && String(S.dialog.id) === String(cvId)) || S._cvLoadingId === String(cvId)) {
   document.documentElement.classList.remove('boot-overlay');
   return;
  }
  const reqSeq = (S._cvReqSeq = (S._cvReqSeq || 0) + 1);
  S._cvLoadingId = String(cvId);
  const sigOfTask = t => JSON.stringify([t.updated_at, t.status, t.title, t.handoff, t.question, (t.steps || []).length, (t.events || []).length, (t.old_handoffs || []).length, t.archived, t.deleted]);
  const cCv = window.scmSwr?.get('cv_active');
  const hasCached = !!(cCv && cCv.id === String(cvId) && cCv.task);
  const cachedSig = hasCached ? (cCv.sig || sigOfTask(cCv.task)) : '';
  if (hasCached) {
   const ct = cCv.task;
   const cOpts = ct.deleted
    ? {readonly: true, fromUrl: !opts.fromPop, fromPop: !!opts.fromPop, fromCache: true}
    : ct.archived
     ? {readonly: 'archive', fromUrl: !opts.fromPop, fromPop: !!opts.fromPop, fromCache: true}
     : {fromUrl: !opts.fromPop, fromPop: !!opts.fromPop, fromCache: true};
   TK.openDialog?.(ct, cOpts);
  } else {
   const m = TK.ensureModal?.();
   if (m) {
    m.classList.remove('hidden');
    m.innerHTML = '<section class="modal" role="dialog" aria-modal="true" aria-labelledby="tk-modal-title">' +
     '<div class="modal-head"><div><div class="eyebrow">CV-' + E(cvId) + '</div><h2 id="tk-modal-title">' + CHU.chiTietCongViec + ('</h2></div><button class="icon-btn" type="button" data-tk="close" aria-label="' + CHU.dong2 + '"><svg class="ico"><use href="#i-x"/></svg></button></div>') +
     '<div class="loading">' + CHU.dangTai + '</div></section>';
   }
  }
  document.documentElement.classList.remove('boot-overlay');
  try {
   const req = api('/api/tasks/' + encodeURIComponent(cvId));
   const d = await (window.scmTopProgress?.wrap(req) || req);
   if (reqSeq !== S._cvReqSeq) return;
   S._cvLoadingId = null;
   const t = d && d.task;
   if (!t) throw new Error('CV not found');
   const nextSig = sigOfTask(t);
   window.scmSwr?.set('cv_active', { id: String(t.id), sig: nextSig, task: t });
   const dOpts = t.deleted
    ? {readonly: true, fromUrl: !opts.fromPop, fromPop: !!opts.fromPop}
    : t.archived
     ? {readonly: 'archive', fromUrl: !opts.fromPop, fromPop: !!opts.fromPop}
     : {fromUrl: !opts.fromPop, fromPop: !!opts.fromPop};
   if (hasCached && cachedSig === nextSig && S.dialog && String(S.dialog.id) === String(t.id) && $('#tk-form')) {
    TK.renderTaskEvents?.(t);
    S._cvApiLoaded = true;
    window.scmSnap?.schedule();
    return;
   }
   TK.openDialog?.(t, dOpts);
   S._cvApiLoaded = true;
  } catch (e) {
   if (reqSeq !== S._cvReqSeq) return;
   S._cvLoadingId = null;
   if (!hasCached) {
    TK.closeDialog?.(true, {fromPop: true});
    if (!opts.fromPop) window.scmUrl?.clearParam('cv');
   }
   say(CHU.khongMoDuoc2 + e.message, true);
  }
 };
 window.addEventListener('hashchange', () => {
  const sv = subviewFromHash();
  const vh = viewFromHash();
  if ((!sv && vh === 'board') || typeof window.setPage !== 'function') return;
  window.__scmUrlSyncing = true;
  try {
   S.subview = sv || 'board';
   if (!S.visible) { window.setPage('tasks'); return; }
   if (vh === 'archive') { switchSubview('board', false); if (S.view !== 'archive') TK.showArchive?.(); }
   else if (vh === 'trash') { switchSubview('board', false); if (S.view !== 'trash') TK.showTrash?.(); }
   else {
    if (S.view !== 'board') { S.view = 'board'; S.sel.clear(); render(); }
    switchSubview(S.subview, false);
   }
  } finally { window.__scmUrlSyncing = false; }
 });
 const sv0 = subviewFromHash();
 const vh0 = viewFromHash();
 if (sv0 && typeof window.setPage === 'function') {
  window.__scmBooting = true;
  try {
   S.subview = sv0;
   S.view = vh0;
   window.setPage('tasks');
  } finally { window.__scmBooting = false; }
 }
 else if ((location.hash || '').startsWith('#tasks')) { document.documentElement.classList.remove('route-boot'); }
 if (window.scmUrl?.getParam('cv')) { window.scmSyncTaskFromUrl({fromUrl: true}); }
 document.addEventListener('input', e => {
  const si = e.target.closest && e.target.closest('input[data-tk-tag-search]');
  if (si) {
   S.tagQuery = si.value;
   catOptions();
  const mInp = document.querySelector('#tk-f-cat');
  const mBtn = document.querySelector('#tk-form-tag-btn');
  const mList = document.querySelector('#tk-form-tag-list');
  if (mInp && mBtn) {
   mBtn.innerHTML = formTagSummaryHtml(mInp.value);
   if (mList) mList.innerHTML = formTagListHtml(mInp.value, '');
  }
   const ni = document.querySelector('input[data-tk-tag-search]');
   if (ni) { ni.focus(); ni.setSelectionRange(ni.value.length, ni.value.length); }
  }
 });
 document.addEventListener('toggle', e => {
  const d = e.target.closest && e.target.closest('.tk-toolbar .uni-labelmenu');
  if (d) S.tagMenuOpen = d.open;
  if (d && d.open && d.dataset.selectFor === 'tk-project') refreshProjects();
 }, true);

 /* ---------- Quản lý nhãn công việc riêng biệt (Task Tags) ---------- */
 const TASK_TAG_PALETTE = (window.SCM_LABEL_PALETTE && window.SCM_LABEL_PALETTE.length) ? window.SCM_LABEL_PALETTE : ['#8b5cf6'];
 let tlmColor = TASK_TAG_PALETTE[0], tlmQuery = '';   /* ô tìm kiếm trong hộp Quản lý nhãn công việc, giống nhãn tệp */

 function closeTaskLabelManager() {
  const el = document.getElementById('task-label-mgr');
  if (el) el.remove();
 }

 function renderTaskLabelManagerList() {
  const host = $('#tlm-list');
  if (!host) return;
  const all = Array.isArray(S.tags) ? S.tags : [], q = foldVi(tlmQuery.trim()), tags = q ? all.filter(t => foldVi(t.name).includes(q)) : all;
  host.innerHTML = tags.length ? tags.map(t => {
   const tkCnt = Number(t.task_count) || 0;
   return `<div class="lm-row" data-tlm-row="${E(t.id)}">` +
    `<input type="color" class="tlm-color lm-color" value="${E(t.color || '#8b5cf6')}" aria-label="${window.liteLanguage.select("Màu nhãn ", "Label color for ")}${E(t.name)}">` +
    `<input class="tlm-name lm-name" value="${E(t.name)}" maxlength="40" aria-label="${CHU.tenNhan}">` +
    `<span class="lm-count">${tkCnt} CV</span>` +
    `<button type="button" class="mini-btn danger" data-tlm-delete="${E(t.id)}" aria-label="${window.liteLanguage.select("Xóa nhãn ", "Delete label ")}${E(t.name)}">${CHU.xoa}</button>` +
    `</div>`;
  }).join('') : ('<p class="helper lm-empty">' + (all.length ? CHU.khongTimThayNhanPhanLoaiNao : CHU.chuaCoNhanCongViecNao) + '</p>');
 }

 async function openTaskLabelManager() {
  closeTaskLabelManager();
  await loadTagNames();
  const tags = Array.isArray(S.tags) ? S.tags : [];
  tlmColor = TASK_TAG_PALETTE[tags.length % TASK_TAG_PALETTE.length]; tlmQuery = '';
  const wrap = document.createElement('div');
  wrap.id = 'task-label-mgr';
  wrap.className = 'uni-modal-backdrop';
  wrap.innerHTML = `
   <div class="uni-modal" role="dialog" aria-modal="true" aria-labelledby="tlm-title">
    <div class="uni-modal-head">
     <div>
      <h2 id="tlm-title">${CHU.quanLyNhanCongViec}</h2>
      <p>${CHU.nhanDungDePhanLoaiThe}</p>
     </div>
     <button type="button" class="uni-x" data-tlm-close aria-label="${CHU.dong2}"><svg class="ico"><use href="#i-x"/></svg></button>
    </div>
    <div class="uni-modal-body">
     ${tags.length > (window.SCM_NGUONG_TIM_NHAN || 12) ? `<input type="text" id="tlm-search" class="lm-search" placeholder="${CHU.timKiem}" aria-label="${CHU.timKiem}" autocomplete="off">` : ''}
     <div id="tlm-list" class="lm-list"></div>
     <form id="tlm-new" class="lm-new" novalidate>
      <div class="lm-new-row">
       <input id="tlm-name" aria-label="${CHU.themNhanPhanLoaiMoi}" maxlength="40" placeholder="${CHU.viDuHaTangMang}" autocomplete="off">
       <button class="primary btn-add" type="submit" disabled><svg class="ico"><use href="#i-plus"/></svg> ${CHU.them}</button>
      </div>
      <div class="lm-palette" id="tlm-palette" role="radiogroup" aria-label="${CHU.mauNhan}">
       <label class="lm-swatch lm-custom" id="tlm-custom" title="${CHU.chonMauTuyChinh}">
        <input type="color" id="tlm-custom-color" value="#8b5cf6" aria-label="${CHU.mauTuyChinh2}">
        <span aria-hidden="true">+</span>
       </label>
       ${TASK_TAG_PALETTE.map(c => `<button type="button" role="radio" aria-checked="${c === tlmColor}" class="lm-swatch${c === tlmColor ? ' on' : ''}" data-color="${c}" style="--tag:${c}" aria-label="${window.liteLanguage.select("Màu ", "Color ")}${c}"></button>`).join('')}
      </div>
     </form>
    </div>
   </div>
  `;
  document.body.appendChild(wrap);
  renderTaskLabelManagerList();
  const sr = $('#tlm-search'); if (sr) sr.addEventListener('input', () => { tlmQuery = sr.value; renderTaskLabelManagerList(); });
  const n = $('#tlm-name');
  if (n) n.focus();
 }
 window.openTaskLabelManager = openTaskLabelManager;
 window.closeTaskLabelManager = closeTaskLabelManager;

 document.addEventListener('click', async e => {
  const t = e.target;
  if (!t || !t.closest) return;

  if (t.closest('[data-tlm-close]') || t.id === 'task-label-mgr') {
   closeTaskLabelManager();
   return;
  }

  const sw = t.closest('#task-label-mgr .lm-swatch:not(.lm-custom)');
  if (sw) {
   tlmColor = sw.dataset.color;
   document.querySelectorAll('#task-label-mgr .lm-swatch').forEach(b => {
    b.classList.toggle('on', b === sw);
    b.setAttribute('aria-checked', String(b === sw));
   });
   const cu = $('#tlm-custom');
   if (cu) cu.classList.remove('picked');
   return;
  }

  const del = t.closest('[data-tlm-delete]');
  if (del) {
   const id = del.dataset.tlmDelete;
   const tag = (Array.isArray(S.tags) ? S.tags : []).find(x => x.id === id);
   if (!tag) return;
   const cnt = Number(tag.task_count) || 0;
   const ok = typeof window.customConfirm === 'function'
    ? await window.customConfirm({icon: '⌫', title: CHU.xoaNhanCongViec2, subtitle: CHU.nhanPhanLoai2 + tag.name + CHU.seBiXoa + CHU.banCoChacChanTiepTuc2, tone: 'danger', confirmLabel: CHU.dongY, confirmIcon: '⌫'})
    : await confirmBox(CHU.xoaNhanCongViec + tag.name + CHU.seBiXoa);
   if (ok !== true) return;
   try {
    await api('/api/task-tags/' + encodeURIComponent(id), {method: 'DELETE'});
    await loadTagNames();
    await load(true);
    renderTaskLabelManagerList();
    catOptions();
    const mInp = document.querySelector('#tk-f-cat');
    const mBtn = document.querySelector('#tk-form-tag-btn');
    const mList = document.querySelector('#tk-form-tag-list');
    if (mInp) {
     if (foldVi(mInp.value) === foldVi(tag.name)) {
      mInp.value = '';
      if (typeof window.tkCheckDirty === 'function') window.tkCheckDirty();
     }
     if (mBtn) mBtn.innerHTML = formTagSummaryHtml(mInp.value);
     if (mList) mList.innerHTML = formTagListHtml(mInp.value, '');
    }
    say(CHU.daXoaNhanCv);
   } catch (err) {
    say(err.message, true);
   }
   return;
  }
 });

 document.addEventListener('change', async e => {
  const row = e.target.closest && e.target.closest('[data-tlm-row]');
  if (!row || !(e.target.matches('.tlm-name') || e.target.matches('.tlm-color'))) return;
  const id = row.dataset.tlmRow;
  const name = (row.querySelector('.tlm-name')?.value || '').trim();
  const color = row.querySelector('.tlm-color')?.value || '#8b5cf6';
  try {
   if (!name) throw Error(CHU.tenNhanPhanLoaiKhongDuocDeTrong);
   await api('/api/task-tags/' + encodeURIComponent(id), {method: 'PUT', body: JSON.stringify({name, color})});
   say(CHU.daLuuNhanCv);
  } catch (err) {
   say(err.message, true);
  }
  await loadTagNames();
  await load(true);
  renderTaskLabelManagerList();
  catOptions();
  const mInp = document.querySelector('#tk-f-cat');
  const mBtn = document.querySelector('#tk-form-tag-btn');
  const mList = document.querySelector('#tk-form-tag-list');
  if (mInp && mBtn) {
   mBtn.innerHTML = formTagSummaryHtml(mInp.value);
   if (mList) mList.innerHTML = formTagListHtml(mInp.value, '');
  }
 });

 document.addEventListener('input', e => {
  const t = e.target;
  if (!t || t.id !== 'tlm-custom-color') return;
  tlmColor = t.value;
  const cu = $('#tlm-custom');
  document.querySelectorAll('#task-label-mgr .lm-swatch').forEach(b => {
   b.classList.toggle('on', b === cu);
   b.setAttribute('aria-checked', String(b === cu));
  });
  if (cu) {
   cu.classList.add('picked');
   cu.style.setProperty('--tag', t.value);
  }
 });

 /* tên nhãn trùng thì ô nhập viền đỏ ngay khi gõ; bấm Thêm thì báo bằng thông báo của bộ, không gọi máy chủ (so không phân biệt hoa thường) */
 const tlmTrung = v => { const k = String(v || '').trim().toLocaleLowerCase('vi'); return !!k && (Array.isArray(S.tags) ? S.tags : []).some(t => String(t.name || '').trim().toLocaleLowerCase('vi') === k); };
 function tlmSyncAddBtn() { const i = $('#tlm-name'), b = document.querySelector('#tlm-new button[type="submit"]'); if (b) b.disabled = !(i && i.value.trim()); }
 function tlmBaoTrung() { const i = $('#tlm-name'); tlmSyncAddBtn(); if (!i) return false; const x = tlmTrung(i.value); i.classList.toggle('dup', x); i.setAttribute('aria-invalid', x ? 'true' : 'false'); return x; }
 document.addEventListener('input', e => { if (e.target && e.target.id === 'tlm-name') tlmBaoTrung(); });

 document.addEventListener('submit', async e => {
  if (!e.target.matches || !e.target.matches('#tlm-new')) return;
  e.preventDefault();
  const name = ($('#tlm-name')?.value || '').trim();
  if (!name) {
   say(CHU.nhapTenNhanPhanLoaiTruoc, true);
   return;
  }
  if (tlmBaoTrung()) { say(CHU.tenNhanCvDaTonTai, true); $('#tlm-name').focus(); return; }
  try {
   await api('/api/task-tags', {method: 'POST', body: JSON.stringify({name, color: tlmColor})});
   await loadTagNames();
   const ni = $('#tlm-name');
   if (ni) ni.value = '';
   tlmBaoTrung();
   tlmColor = TASK_TAG_PALETTE[(S.tags || []).length % TASK_TAG_PALETTE.length];
   renderTaskLabelManagerList();
   document.querySelectorAll('#task-label-mgr .lm-swatch').forEach(b => {
    const on = b.dataset.color === tlmColor;
    b.classList.toggle('on', on);
    b.setAttribute('aria-checked', String(on));
   });
   const cu = $('#tlm-custom');
   if (cu) cu.classList.remove('picked');
   catOptions();
   const mInp = document.querySelector('#tk-f-cat');
   const mBtn = document.querySelector('#tk-form-tag-btn');
   const mDetails = document.querySelector('#tk-form-tag-details');
   const mList = document.querySelector('#tk-form-tag-list');
   if (mInp && mBtn) {
    mInp.value = name;
    mBtn.innerHTML = formTagSummaryHtml(name);
    if (mDetails) mDetails.open = false;
    if (mList) mList.innerHTML = formTagListHtml(name, '');
    if (typeof window.tkCheckDirty === 'function') window.tkCheckDirty();
   }
   say(CHU.daThemNhanCv);
  } catch (err) {
   say(err.message, true);
  }
 });

  window.tkReloadAfterTags = async () => {
  await loadTagNames();
  await load(true);
  catOptions();
  const mInp = document.querySelector('#tk-f-cat');
  const mBtn = document.querySelector('#tk-form-tag-btn');
  const mList = document.querySelector('#tk-form-tag-list');
  if (mInp && mBtn) {
   mBtn.innerHTML = formTagSummaryHtml(mInp.value);
   if (mList) mList.innerHTML = formTagListHtml(mInp.value, '');
  }
 };

 /* ---------- Quản lý tên hiển thị dự án (giữ nguyên thư mục gốc và mã id) ---------- */
 let pmQuery = '';
 function closeProjectNameManager() {
  const el = document.getElementById('project-name-mgr');
  if (el) el.remove();
 }
 function renderProjectNameManagerList() {
  const host = $('#pm-list');
  if (!host) return;
  const all = typeof TK.projectChoices === 'function' ? TK.projectChoices('') : (Array.isArray(S.projects) ? S.projects : []);
  const q = foldVi(pmQuery.trim());
  const list = q ? all.filter(p => foldVi(p.ten || p.id).includes(q) || foldVi(p.id).includes(q)) : all;
  host.innerHTML = list.length ? list.map(p => (
   `<div class="lm-row" data-pm-row="${E(p.id)}">` +
   `<input class="pm-name lm-name" value="${E(p.ten || p.id)}" maxlength="80" aria-label="${CHU.tenHienThiDuAn} ${E(p.id)}">` +
   `<span class="lm-count">${E(p.id)}</span>` +
   `</div>`
  )).join('') : ('<p class="helper lm-empty">' + (all.length ? CHU.khongTimThayDuAnNao : CHU.chuaCoDuAnNao) + '</p>');
 }
 async function openProjectNameManager() {
  closeProjectNameManager();
  await refreshProjects();
  pmQuery = '';
  const all = typeof TK.projectChoices === 'function' ? TK.projectChoices('') : (Array.isArray(S.projects) ? S.projects : []);
  const wrap = document.createElement('div');
  wrap.id = 'project-name-mgr';
  wrap.className = 'uni-modal-backdrop';
  wrap.innerHTML = `
   <div class="uni-modal" role="dialog" aria-modal="true" aria-labelledby="pm-title">
    <div class="uni-modal-head">
     <div>
      <h2 id="pm-title">${CHU.quanLyTenDuAn}</h2>
      <p>${CHU.moTaQuanLyTenDuAn}</p>
     </div>
     <button type="button" class="uni-x" data-pm-close aria-label="${CHU.dong2}"><svg class="ico"><use href="#i-x"/></svg></button>
    </div>
    <div class="uni-modal-body">
     ${all.length > (window.SCM_NGUONG_TIM_NHAN || 12) ? `<input type="text" id="pm-search" class="lm-search" placeholder="${CHU.timKiem}" aria-label="${CHU.timKiem}" autocomplete="off">` : ''}
     <div id="pm-list" class="lm-list"></div>
    </div>
   </div>
  `;
  document.body.appendChild(wrap);
  renderProjectNameManagerList();
  const sr = $('#pm-search');
  if (sr) sr.addEventListener('input', () => { pmQuery = sr.value; renderProjectNameManagerList(); });
 }
 window.openProjectNameManager = openProjectNameManager;
 window.closeProjectNameManager = closeProjectNameManager;

 document.addEventListener('click', e => {
  const t = e.target;
  if (!t || !t.closest) return;
  if (t.closest('[data-pm-close]') || t.id === 'project-name-mgr') {
   closeProjectNameManager();
  }
 });
 document.addEventListener('keydown', e => {
  if (e.key !== 'Escape') return;
  if (document.querySelector('#action-dialog-backdrop:not(.hidden)')) return;   /* hộp xác nhận lớp 4 đang mở thì Esc chỉ đóng lớp 4 */
  if (document.getElementById('project-name-mgr')) {
   e.preventDefault();
   e.stopImmediatePropagation();
   closeProjectNameManager();
   return;
  }
  if (document.getElementById('task-label-mgr')) {
   e.preventDefault();
   e.stopImmediatePropagation();
   closeTaskLabelManager();
  }
 }, true);
 document.addEventListener('change', async e => {
  const t = e.target;
  if (!t || !t.matches || !t.matches('#project-name-mgr .pm-name')) return;
  const row = t.closest('[data-pm-row]');
  if (!row) return;
  const id = row.dataset.pmRow;
  const val = t.value.trim();
  if (!val) {
   say(CHU.tenDuAnKhongDuocDeTrong, true);
   renderProjectNameManagerList();
   return;
  }
  try {
   await api('/api/agent/projects/rename', {method: 'POST', body: JSON.stringify({id, ten: val})});
   await refreshProjects();
   renderProjectNameManagerList();
   const pInp = document.querySelector('#tk-f-project');
   const pBtn = document.querySelector('#tk-form-project-btn');
   const pList = document.querySelector('#tk-form-project-details .uni-labelmenu-list');
   if (pInp && pBtn && typeof TK.formProjectSummaryHtml === 'function') pBtn.innerHTML = TK.formProjectSummaryHtml(pInp.value);
   if (pList && typeof TK.formProjectListHtml === 'function') pList.innerHTML = TK.formProjectListHtml(pInp ? pInp.value : '');
   render();
   say(CHU.daLuuTenDuAn);
  } catch (err) {
   say(err.message, true);
   renderProjectNameManagerList();
  }
 });
 window.tkReload = () => { S.sig = ''; load(false); };
})();
