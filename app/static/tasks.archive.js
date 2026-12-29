/* Công việc: Lưu trữ, Thùng rác, chọn nhiều (tách từ tasks.js). Biến dùng chung: window.__TK */
(() => {
 'use strict';
 /*<chung>*/
 const TK = window.__TK; if (!TK || TK.__p5) return; TK.__p5 = true;
 const {$, E, say, S, ago, ACTOR, STATUS, STATUS_NAME, STATUS_TRANSITIONS, foldVi, blankHandoff, GOAL_TPL, HANDOFF_TEMPLATE, api, copyText,
   render, openTab, openDialog, load, visibleTasks, renameAct, moveTask, confirmBox,
  getDraftsList, saveDraftsList, readSteps, scheduleSaveDraft, draftsBannerHtml, loadDraftIntoForm, stepRow, autoResizeAll, autoResize, ghTabLoad,
  ghClose, ghOpen, ghToggleFile, closeDialog, archiveDialog, cvMsg, trashDialog, showTrash} = TK;
 function openTaskLabelManager(...a) { return TK.openTaskLabelManager.apply(this, a); }
 function switchSubview(...a) { return TK.switchSubview.apply(this, a); }
 const TK_LIST_PAGE_SIZE = 25;
 function resetListPages() { if (typeof pagerState !== 'undefined') { pagerState['tk-archive'] = 1; pagerState['tk-trash'] = 1; } }
 Object.assign(TK, {renderSelBar, renderTaskArchive, listAllHtml, rowPick, showArchive, TK_LIST_PAGE_SIZE, resetListPages});
 /*</chung>*/
 /* Lưu trữ đồng bộ với Thùng rác: nút trên thanh, màn danh sách, Xem chỉ đọc, Đưa về bảng, Vào Thùng rác */
 async function showArchive() {
  S.view = 'archive'; S.selectMode = false; S.sel.clear();
  if (S.subview !== 'board' && TK.switchSubview) TK.switchSubview('board', false);
  if (TK.syncTaskHash) TK.syncTaskHash();
  const prevLoaded = !!S._archLoaded;
  const prevSig = prevLoaded ? JSON.stringify((S.archList || []).map(t => [t.id, t.updated_at, t.status])) : '';
  if (!prevLoaded) { S.archLoading = true; }
  render();
  try {
   const req = api('/api/tasks?archived=1');
   const d = await (window.scmTopProgress?.wrap(req) || req);
   const nextSig = JSON.stringify((d.tasks || []).map(t => [t.id, t.updated_at, t.status]));
   S.archList = d.tasks; S.archivedCount = d.tasks.length; S._archLoaded = true; S.archLoading = false;
   S.view = 'archive'; S.selectMode = false; S.sel.clear();
   window.scmSwr?.set('tasks_arch', d.tasks);
   if (!prevLoaded || prevSig !== nextSig || S._renderedView !== 'archive') render();
  }
  catch (e) { S.archLoading = false; say(CHU.khongMoDuocLuuTruCv + e.message, true); }
 }
 function renderTaskArchive() {
  const board = $('#tk-board'); if (!board) return;
  board.className = '';
  if ((S.archLoading && !S._archLoaded) || !Array.isArray(S.archList)) { board._awmHtml = ''; board.innerHTML = '<div class="loading">' + CHU.dangTai + '</div>'; return; }
  const all = S.archList || [], list = visibleTasks(all);
  const size = TK_LIST_PAGE_SIZE;
  const page = (typeof pageSlice === 'function') ? pageSlice('tk-archive', list, size) : list;
  const stLabel = k => (STATUS.find(s => s[0] === k) || [k, k])[1];
  if (!board.querySelector('#tk-arch-list')) {
   board._awmHtml = '';
   board.innerHTML = '<div class="tk-trash"><div id="tk-arch-list"></div><div id="tk-arch-pager"></div></div>';
  }
  const nextListHtml = listAllHtml(list) +
   (list.length ? page.map(t => '<div class="tk-trash-row' + (S.sel.has(t.id) ? ' tk-row-sel' : '') + '">' + rowPick(t) + '<div class="tk-trash-main" data-tk="arch-open" data-id="' + t.id + '"><strong>' + E(t.title) + '</strong><small>' + E([t.code, t.category, stLabel(t.status), CHU.luuTru3 + ago(t.updated_at)].filter(Boolean).join(' · ')) + '</small></div>' +
    ('<details class="uni-menu"><summary class="mini-btn uni-more" aria-label="' + CHU.thaoTac + '" title="' + CHU.thaoTac + '"><svg class="ico"><use href="#i-more"/></svg></summary><div class="uni-menu-pop"><button type="button" class="mini-btn" data-tk="arch-back" data-id="') + t.id + ('"><svg class="ico"><use href="#i-undo"/></svg> ' + CHU.chuyenVeBangCongViec + '</button><button type="button" class="mini-btn danger" data-tk="arch-trash" data-id="') + t.id + ('"><svg class="ico"><use href="#i-trash"/></svg> ' + CHU.chuyenVaoThungRacCv + '</button></div></details></div>')).join('') :
    '<div class="empty-state"><div class="empty-icon"><svg class="ico"><use href="#i-archive"/></svg></div><h3>' + (all.length ? CHU.khongCoCvNaoKhopBo : CHU.luuTruCvTrong) + '</h3>' + (all.length ? ('<p>' + CHU.doiHoacBoBoLocDe + '</p><button class="mini-btn" type="button" data-tk="clear">' + CHU.boLoc + '</button>') : ('<p>' + CHU.luuTruCvMoTa + '</p>')) + '</div>');
  const listEl = $('#tk-arch-list');
  if (listEl && (!window.scmSwr || !window.scmSwr.sameDom(listEl, nextListHtml))) listEl.innerHTML = nextListHtml;
  if (typeof renderPager === 'function') renderPager('tk-archive', '#tk-arch-pager', list.length, size, true);
  window.scmRestoreContentScroll?.();
  window.scmSnap?.schedule();
 }
 if (typeof pagerRenderers !== 'undefined') {
  pagerRenderers['tk-archive'] = () => { if (S.view === 'archive') renderTaskArchive(); };
 }
 /* thông báo có nút Hoàn tác cho thẻ: 'restore' = lấy lại từ Thùng rác (về đúng chỗ cũ), 'unarchive' = đưa khỏi Lưu trữ về bảng */
 function undoSay(msg, ids, how) {
  window.toast(msg, false, CHU.hoanTac, async () => {
   const r = await bulkRun(ids, id => how === 'restore'
    ? api('/api/tasks/' + id + '/restore', {method: 'POST', body: JSON.stringify({actor: ACTOR})})
    : api('/api/tasks/' + id, {method: 'PUT', body: JSON.stringify({archived: false, actor: ACTOR})}));
   S.sig = ''; if (S.view === 'archive' || S.view === 'trash') { try { await (S.view === 'trash' ? showTrash() : showArchive()); } catch (e) { /* bỏ qua */ } }
   await load(false);
   say(r.bad.length ? r.bad.length + CHU.cvKhongChuyenDuoc : CHU.daHoanTac, r.bad.length > 0 && !r.ok.length);
  });
 }
 async function archiveBack(id) {
  try { await api('/api/tasks/' + id, {method: 'PUT', body: JSON.stringify({archived: false, actor: ACTOR})}); say(cvMsg(CHU.chuyenCvVeBangCongViec, [id])); await showArchive(); S.sig = ''; await load(false); }
  catch (e) { say(cvMsg(CHU.khongChuyenDuocCvVeBangCongViec, [id]) + e.message, true); }
 }
 async function archiveToTrash(id) {
  try {
   await api('/api/tasks/' + id + '/trash', {method: 'POST', body: JSON.stringify({actor: ACTOR})}); await showArchive(); S.sig = ''; await load(false);
   undoSay(cvMsg(CHU.chuyenCvVaoThungRacCv, [id]), [id], 'restore');
  } catch (e) { say(cvMsg(CHU.khongChuyenDuocCvVaoThungRacCv, [id]) + e.message, true); }
 }
 async function restoreFromTrash(id) {
  try { const wasArch = ((S.trashList || []).find(x => String(x.id) === String(id)) || {}).archived; await api('/api/tasks/' + id + '/restore', {method: 'POST', body: JSON.stringify({actor: ACTOR})}); say(cvMsg(wasArch ? CHU.khoiPhucCvVeLuuTruCv : CHU.khoiPhucCvVeBang, [id])); await showTrash(); S.sig = ''; await load(false); }
  catch (e) { say(cvMsg(CHU.khongKhoiPhucDuocCv, [id]) + e.message, true); }
 }
 async function purgeFromTrash(ids) {
  if (!ids.length) return;
  const title = CHU.xacNhanViecXoaVinhVien;
  const one = ids.length === 1 ? (S.trashList || []).find(x => String(x.id) === String(ids[0])) : null;
  const subtitle = ids.length === 1
   ? (one && one.code ? CHU.thaoTacNaySeXoaVinh + one.code + CHU.chacChanTiepTucXoa : CHU.thaoTacNaySeXoaVinh3)
   : CHU.thaoTacNaySeXoaVinh + ids.length + CHU.cvChacChanTiepTucXoa;
  const ok = typeof window.customConfirm === 'function'
   ? await window.customConfirm({
       icon: 'trash',
       title,
       subtitle,
       tone: 'danger',
       destructive: true,
       confirmLabel: CHU.dongY
     })
   : (typeof window.confirmDialog === 'function' ? await window.confirmDialog({title, message: subtitle, confirmLabel: CHU.dongY}) : false);
  if (!ok) return;
  try {
   for (const id of ids) await api('/api/tasks/' + id + '/purge', {method: 'POST', body: JSON.stringify({confirm: true, actor: ACTOR})});
   say(cvMsg(CHU.xoaVinhVienCvNhan, ids)); await showTrash(); S.sig = ''; await load(false);
  } catch (e) { say(CHU.khongXoaVinhVienDuoc + e.message, true); }
 }
 async function purgeAllFromTrash() {
  const ids = (S.trashList || []).map(t => t.id);
  if (!ids.length) return;
  const title = CHU.xacNhanViecXoaVinhVien;
  const subtitle = CHU.thaoTacNaySeXoaVinh + ids.length + CHU.cvChacChanTiepTucXoa;
  const ok = typeof window.customConfirm === 'function'
   ? await window.customConfirm({
       icon: 'trash',
       title,
       subtitle,
       tone: 'danger',
       destructive: true,
       confirmLabel: CHU.dongY
     })
   : (typeof window.confirmDialog === 'function' ? await window.confirmDialog({title, message: subtitle, confirmLabel: CHU.dongY}) : false);
  if (!ok) return;
  try {
   for (const id of ids) await api('/api/tasks/' + id + '/purge', {method: 'POST', body: JSON.stringify({confirm: true, actor: ACTOR})});
   say(CHU.daDonSachThungRacCv); await showTrash(); S.sig = ''; await load(false);
  } catch (e) { say(CHU.khongXoaVinhVienDuoc + e.message, true); }
 }
 function trapTab(e) {  // giữ phím Tab trong hộp thoại
  const m = $('#tk-modal .modal'); if (!m) return;
  const items = [...m.querySelectorAll('button, input, select, textarea, summary, [tabindex]')].filter(x => !x.disabled && x.tabIndex >= 0 && x.getClientRects().length > 0 && !(x.tagName !== 'SUMMARY' && x.closest('details:not([open])')));
  if (!items.length) return;
  const first = items[0], last = items[items.length - 1];
  if (!m.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
  else if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
 }
 /* ---------- chọn tất cả ---------- */
 function toggleSel(id) { if (S.sel.has(id)) S.sel.delete(id); else S.sel.add(id); if (!S.sel.size) S.selectMode = false; render(); }
 function renderSelBar() {
  const oldBar = $('#tk-selbar'); if (oldBar) oldBar.classList.add('hidden');
  const bBar = $('#tk-board-selbar');
  const btn = $('#tk-select-btn');
  if (S.view === 'trash' || S.view === 'archive') { if (bBar) bBar.classList.add('hidden'); if (btn) { btn.classList.remove('tk-select-active'); btn.setAttribute('aria-pressed', 'false'); } return renderListBar(); }   /* */
  if (S.view !== 'board') { if (bBar) bBar.classList.add('hidden'); if (btn) { btn.classList.remove('tk-select-active'); btn.setAttribute('aria-pressed', 'false'); } return; }
  if (btn) { btn.classList.add('tk-select-active'); btn.setAttribute('aria-pressed', 'true'); }
  if (!bBar) return;
  const vis = visibleTasks(), selVis = vis.filter(t => S.sel.has(t.id)), n = S.sel.size;
  const st = !selVis.length ? 'none' : selVis.length === vis.length && vis.length > 0 ? 'all' : 'part';
  const okN = [...S.sel].map(id => S.tasks.find(x => String(x.id) === String(id))).filter(x => x && x.status === 'cho_duyet' && !x.question && !x.archived && !x.has_pending_review && !(x.steps_total && x.steps_done < x.steps_total)).length;   /* thẻ còn bước chưa tick hoặc còn gợi ý rà soát chưa xử lý không tính vào lô chốt */
  if (!S.selectMode) { bBar.innerHTML = '<div class="tk-list-all" data-tk="board-all">' + pickBtn('none', 'board-all', null, CHU.chonTatCa) + ('<span>' + CHU.chonTatCa + '</span></div>'); bBar.classList.remove('hidden'); return; }
  const actions = n ? '<div class="tk-board-sel-actions">' + (okN ? ('<button type="button" class="mini-btn tk-btn-approve" data-tk="sel-confirm"><svg class="ico"><use href="#i-check"/></svg> ' + CHU.chotXong2 + ' ' + okN + '</button>') : '') + ('<button type="button" class="mini-btn" data-tk="sel-archive"><svg class="ico"><use href="#i-archive"/></svg> ' + CHU.luuTruCv + '</button><button type="button" class="mini-btn danger tk-danger" data-tk="sel-trash"><svg class="ico"><use href="#i-trash"/></svg> ' + CHU.xoa + '</button></div>') : '';
  bBar.innerHTML = actions + '<div class="tk-list-all' + (n ? ' is-active' : '') + '" data-tk="board-all">' + pickBtn(st, 'board-all', null, st === 'all' ? CHU.boChonTatCa : CHU.chonTatCa) + '<span>' + (n ? CHU.daChon + n : CHU.chonTatCa) + '</span></div>';
  bBar.classList.remove('hidden');
 }
 async function bulkRun(ids, fn) {
  const ok = [], bad = [];
  for (const id of ids) { try { await fn(id); ok.push(id); } catch (e) { bad.push(id); } }
  return {ok, bad};
 }
 async function bulkConfirm() {
  const picked = [...S.sel].map(id => S.tasks.find(x => String(x.id) === String(id))).filter(Boolean);
  /* chỉ chốt thẻ ở Chờ Chủ sở hữu duyệt, không có câu hỏi, đã tick đủ bước, không còn gợi ý rà soát chưa xử lý; thẻ khác tự bỏ qua, không hỏi và không nói lý do (nằm nguyên cột cũ). Thông báo chỉ báo số đã chốt. */
  const ready = picked.filter(x => x.status === 'cho_duyet' && !x.question && !x.archived && !x.has_pending_review && !(x.steps_total && x.steps_done < x.steps_total));
  if (!ready.length) return;   /* nút Chốt Xong chỉ hiện khi có thẻ chốt được nên không có thẻ thì không làm gì */
  let done = 0;
  for (const x of ready) { if (await moveTask(x.id, 'xong')) done++; }   /* cùng đường với nút ✓ Chốt Xong ở từng thẻ: ghi Chủ sở hữu đã chốt xong */
  S.selectMode = false; S.sel.clear(); S.sig = ''; await load(false);
  if (done) say(CHU.daChotXong + done + ' CV.');   /* done chỉ đếm thẻ chốt thật sự thành công; thẻ lỗi đã có thông báo lỗi riêng, thẻ bấm Hủy thì nằm nguyên */
 }
 async function bulkTrash() {
  const ids = [...S.sel]; if (!ids.length) return;
  const r = await bulkRun(ids, id => api('/api/tasks/' + id + '/trash', {method: 'POST', body: JSON.stringify({actor: ACTOR})}));
  S.selectMode = false; S.sel.clear(); S.sig = ''; await load(false);
  if (r.bad.length) say(r.bad.length + CHU.cvKhongChuyenDuoc, true);
  if (r.ok.length) undoSay(cvMsg(CHU.chuyenCvVaoThungRacCv, r.ok), r.ok, 'restore');
 }
 async function bulkArchive() {
  const ids = [...S.sel]; if (!ids.length) return;
  const r = await bulkRun(ids, id => api('/api/tasks/' + id, {method: 'PUT', body: JSON.stringify({archived: true, actor: ACTOR})}));
  S.selectMode = false; S.sel.clear(); S.sig = ''; await load(false);
  if (r.bad.length) say(r.bad.length + CHU.cvKhongChuyenDuoc, true);
  if (r.ok.length) undoSay(cvMsg(CHU.chuyenCvVaoLuuTruCv, r.ok), r.ok, 'unarchive');
 }

 /* chọn nhiều trong Lưu trữ và Thùng rác (ô tích từng dòng, chọn tất cả, thanh hành động), dùng lại ô tích và thanh chọn của Chọn nhiều trên bảng */
 function listRows() { return S.view === 'trash' ? visibleTasks(S.trashList || []) : S.view === 'archive' ? visibleTasks(S.archList || []) : []; }
 function listSelIds() { const ok = new Set(listRows().map(t => t.id)); return [...S.sel].filter(id => ok.has(id)); }
 function pickBtn(st, tk, id, label) {
  return '<button type="button" class="tk-col-pick tk-col-pick-' + st + '" data-tk="' + tk + '"' + (id != null ? ' data-id="' + id + '"' : '') + ' aria-pressed="' + (st === 'all' ? 'true' : st === 'part' ? 'mixed' : 'false') + '" title="' + label + '" aria-label="' + label + '"><span class="tk-pick"></span></button>';
 }
 function rowPick(t) { const on = S.sel.has(t.id); return pickBtn(on ? 'all' : 'none', 'list-pick', t.id, on ? CHU.boChonCvNay : CHU.chonCvNay); }
 function listAllHtml(rows, extraRight) {
  if (!rows.length) return extraRight ? '<div class="tk-list-bar tk-list-bar-full">' + extraRight + '</div>' : '';
  const n = listSelIds().length, st = !n ? 'none' : n === rows.length ? 'all' : 'part';
  const actions = n ? (S.view === 'trash'
   ? ('<button type="button" class="mini-btn" data-tk="list-restore">' + CHU.khoiPhuc + '</button><button type="button" class="mini-btn danger tk-danger" data-tk="list-purge">' + CHU.xoaVinhVien + '</button>')
   : ('<button type="button" class="mini-btn" data-tk="list-back">' + CHU.chuyenVeBangCongViec + '</button><button type="button" class="mini-btn danger tk-danger" data-tk="list-trash">' + CHU.chuyenVaoThungRacCv + '</button>')) : '';
  return '<div class="tk-list-bar"><div class="tk-list-all' + (n ? ' is-active' : '') + '" data-tk="list-all">' + pickBtn(st, 'list-all', null, st === 'all' ? CHU.boChonTatCa : CHU.chonTatCa) + '<span>' + (n ? CHU.daChon + n : CHU.chonTatCa) + '</span></div>' + actions + (extraRight || '') + '</div>';
 }
 function renderListBar() {
  const bar = $('#tk-selbar');
  if (bar) bar.classList.add('hidden');
 }
 async function bulkRestore() {
  const ids = listSelIds(); if (!ids.length) return;
  const archIds = ids.filter(id => ((S.trashList || []).find(x => String(x.id) === String(id)) || {}).archived);   // thẻ vào thùng rác từ lưu trữ thì khôi phục về lưu trữ CV
  const r = await bulkRun(ids, id => api('/api/tasks/' + id + '/restore', {method: 'POST', body: JSON.stringify({actor: ACTOR})}));
  S.sel.clear(); await showTrash(); S.sig = ''; await load(false);
  const okArch = r.ok.filter(id => archIds.includes(id)).length;
  const okMsg = !r.ok.length ? '' : !okArch ? cvMsg(CHU.khoiPhucCvVeBang, r.ok) : okArch === r.ok.length ? cvMsg(CHU.khoiPhucCvVeLuuTruCv, r.ok)
   : cvMsg(CHU.khoiPhucCvBangVaLuuTru, r.ok).split('{b}').join(r.ok.length - okArch).split('{a}').join(okArch);
  say([okMsg, r.bad.length ? r.bad.length + CHU.cvKhongKhoiPhucDuoc : ''].filter(Boolean).join(', '), r.bad.length > 0 && !r.ok.length);
 }
 async function bulkUnarchive() {
  const ids = listSelIds(); if (!ids.length) return;
  const r = await bulkRun(ids, id => api('/api/tasks/' + id, {method: 'PUT', body: JSON.stringify({archived: false, actor: ACTOR})}));
  S.sel.clear(); await showArchive(); S.sig = ''; await load(false);
  say([r.ok.length ? cvMsg(CHU.chuyenCvVeBangCongViec, r.ok) : '', r.bad.length ? r.bad.length + CHU.cvKhongChuyenDuoc : ''].filter(Boolean).join(', '), r.bad.length > 0 && !r.ok.length);
 }
 async function bulkArchiveToTrash() {
  const ids = listSelIds(); if (!ids.length) return;
  const r = await bulkRun(ids, id => api('/api/tasks/' + id + '/trash', {method: 'POST', body: JSON.stringify({actor: ACTOR})}));
  S.sel.clear(); await showArchive(); S.sig = ''; await load(false);
  if (r.bad.length) say(r.bad.length + CHU.cvKhongChuyenDuoc, true);
  if (r.ok.length) undoSay(cvMsg(CHU.chuyenCvVaoThungRacCv, r.ok), r.ok, 'restore');
 }
 window.refreshTasksPage = async function () {
  S.sig = '';
  await load(false);
  if (typeof loadAll === 'function') await loadAll();
  if (typeof renderAiItems === 'function') renderAiItems();
  if (typeof window.teamReload === 'function') await window.teamReload();
  const gw = $('#tk-git-wrap');
  if (typeof ghTabLoad === 'function' && gw && !gw.closest('.hidden')) await ghTabLoad();
 };
 /* ---------- sự kiện ---------- */
 document.addEventListener('click', async e => {
  if (window.isDragSelecting && window.isDragSelecting()) return;
  const chip = e.target.closest('[data-tk-tag-chip]');
  if (chip) {
   const val = chip.dataset.tkTagChip;
   if (val === '__none__') S.catNone = false;
   else S.selectedTags.delete(foldVi(val));
   resetListPages();
   return render();
  }
  const clrTags = e.target.closest('[data-tk-clear-tags]');
  if (clrTags) {
   S.selectedTags.clear();
   S.catNone = false;
   S.cat = '';
   resetListPages();
   return render();
  }
  const chkTag = e.target.closest('input[data-tk-tag-name]');
  if (chkTag) {
   const val = foldVi(chkTag.dataset.tkTagName);
   if (chkTag.checked) S.selectedTags.add(val);
   else S.selectedTags.delete(val);
   S.tagMenuOpen = true;
   resetListPages();
   return render();
  }
  const chkNone = e.target.closest('input[data-tk-tag-none]');
  if (chkNone) {
   S.catNone = chkNone.checked;
   S.tagMenuOpen = true;
   resetListPages();
   return render();
  }
  const popMenu = document.querySelector('.tk-toolbar .uni-labelmenu[open]');
  if (popMenu && !popMenu.contains(e.target)) {
   popMenu.removeAttribute('open');
   S.tagMenuOpen = false;
  }
  const proj = e.target.closest('[data-tk-project]');
  if (proj) return openTab({cat: proj.dataset.tkProject});
  const opener = e.target.closest('[data-tk-open]');
  if (opener) return (TK.openTaskById ? TK.openTaskById(opener.dataset.tkOpen) : openTab({id: opener.dataset.tkOpen, keepPage: true}));
  const act = e.target.closest('[data-tk]');
  if (act) {
   const k = act.dataset.tk;
   if (k === 'rename-ok') return renameAct(act, true);
   if (k === 'rename-skip') return renameAct(act, false);
   if (k === 'new') return openDialog(null);
   if (k === 'open-assistant') return openDialog(null, {openAssistant: true});
   if (k === 'refresh') {
    if (typeof window.refreshTasksPage === 'function') await window.refreshTasksPage();
    return say(CHU.daTaiLai2);
   }
   if (k === 'gh-open') return ghOpen(act.dataset.hash, act.dataset.repo);
   if (k === 'gh-refresh') return ghTabLoad();
   if (k === 'gitv-close') return ghClose();
   if (k === 'gf-toggle') return ghToggleFile(act);
   if (k === 'close') return closeDialog();
   if (k === 'col-more') { S.open[act.dataset.col] = (Number(S.open[act.dataset.col]) || 0) + 10; return render(); }
   if (k === 'col-less') { S.open[act.dataset.col] = 0; return render(); }
   if (k === 'arch-view') { if (S.view === 'archive') { S.view = 'board'; S.sel.clear(); if (TK.syncTaskHash) TK.syncTaskHash(); return render(); } return showArchive(); }
   if (k === 'arch-open') { try { const d = await api('/api/tasks/' + act.dataset.id); S.lastFocus = act; openDialog(d.task, {readonly: 'archive'}); } catch (e) { say(CHU.khongMoDuoc2 + e.message, true); } return; }
   if (k === 'arch-back') return archiveBack(Number(act.dataset.id));
   if (k === 'arch-trash') return archiveToTrash(Number(act.dataset.id));
   if (k === 'trash-view') { if (S.view === 'trash') { S.view = 'board'; S.sel.clear(); if (TK.syncTaskHash) TK.syncTaskHash(); return render(); } return showTrash(); }
   if (k === 'card-pick') { S.selectMode = true; S.sel.clear(); S.sel.add(Number(act.dataset.id)); return render(); }
   if (k === 'select-mode') { S.selectMode = !S.selectMode; S.sel.clear(); if (S.selectMode && S.view !== 'board') { S.view = 'board'; if (TK.syncTaskHash) TK.syncTaskHash(); } return render(); }
   if (k === 'board-all') { const vis = visibleTasks(); if (vis.length > 0 && vis.every(t => S.sel.has(t.id))) vis.forEach(t => S.sel.delete(t.id)); else vis.forEach(t => S.sel.add(t.id)); S.selectMode = S.sel.size > 0; return render(); }
   if (k === 'sel-all') { visibleTasks().forEach(t => S.sel.add(t.id)); return render(); }
   if (k === 'sel-col') { const ts = visibleTasks().filter(t => t.status === act.dataset.col), full = ts.length > 0 && ts.every(t => S.sel.has(t.id)); ts.forEach(t => { if (full) S.sel.delete(t.id); else S.sel.add(t.id); }); S.selectMode = S.sel.size > 0; return render(); }
   if (k === 'sel-none') { S.sel.clear(); return render(); }
   if (k === 'sel-confirm') return bulkConfirm();
   if (k === 'sel-trash') return bulkTrash();
   if (k === 'sel-archive') return bulkArchive();
   if (k === 'trash') return trashDialog();
   if (k === 'restore') return restoreFromTrash(act.dataset.id);
   if (k === 'purge') return purgeFromTrash([act.dataset.id]);
   if (k === 'purge-all') return purgeAllFromTrash();
   if (k === 'list-pick') { const id = Number(act.dataset.id); if (S.sel.has(id)) S.sel.delete(id); else S.sel.add(id); return render(); }
   if (k === 'list-all') { const rows = listRows(); if (listSelIds().length === rows.length) rows.forEach(t => S.sel.delete(t.id)); else rows.forEach(t => S.sel.add(t.id)); return render(); }
   if (k === 'list-restore') return bulkRestore();
   if (k === 'list-purge') return purgeFromTrash(listSelIds());
   if (k === 'list-back') return bulkUnarchive();
   if (k === 'list-trash') return bulkArchiveToTrash();
   if (k === 'trash-open') { try { const d = await api('/api/tasks/' + act.dataset.id); S.lastFocus = act; openDialog(d.task, {readonly: true}); } catch (e) { say(CHU.khongMoDuoc2 + e.message, true); } return; }
   if (k === 'quick-approve') { e.stopPropagation(); const ok = await moveTask(act.dataset.id, 'xong'); return ok ? say(CHU.daChotXong + 'CV-' + act.dataset.id) : undefined; }
   if (k === 'quick-apply') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    const curT = S.tasks.find(x => x.id === tid);
    if (curT && curT.has_pending_review) {
     const ask = curT.code + CHU.conDeXuatRaSoatTu;
     const ok = typeof window.customConfirm === 'function'
      ? await window.customConfirm({icon: 'info', title: CHU.conDeXuatRaSoatChua, subtitle: ask, tone: 'neutral', confirmLabel: CHU.dongY})
      : await confirmBox(ask);
     if (!ok) return;
    }
    try {
     const r = await fetch('/api/agent/worktree/apply', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({task_id: tid})
     });
     const res = await r.json();
     if (r.ok) {
      say(res.need_restart ? CHU.daApDungVaoBanChinh : CHU.daApDungThayDoiThanh);
      S.sig = '';
      await load(false);
     } else {
      say(res.error || CHU.khongTheApDung, true);
     }
    } catch (err) {
     say(err.message || CHU.khongTheApDung, true);
    }
    return;
   }
   if (k === 'quick-discard') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    const ok = typeof window.appConfirm === 'function' ? await window.appConfirm({icon: 'trash', title: CHU.boThayDoiBanLamViec, subtitle: CHU.boToanBoThayDoiTrong2 + tid + CHU.seBiXoaBoBanCo, tone: 'danger', destructive: true, confirmLabel: CHU.dongY}) : false;
    if (!ok) return;
    try {
     const r = await fetch('/api/agent/worktree/discard', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({task_id: tid})
     });
     if (r.ok) {
      say(CHU.daXoaBanLamViecRieng2);
      S.sig = '';
      await load(false);
     } else {
      const res = await r.json();
      say(res.error || CHU.khongTheBoBanLamViec, true);
     }
    } catch (err) {
     say(err.message, true);
    }
    return;
   }
   if (k === 'toggle-inline-reopen') {
    e.stopPropagation();
    const tid = act.dataset.id;
    const box = document.getElementById('tk-reopen-box-' + tid);
    if (box) {
     box.classList.toggle('hidden');
     if (!box.classList.contains('hidden')) {
      const inp = box.querySelector('input');
      if (inp) inp.focus();
     }
    }
    return;
   }
   if (k === 'submit-inline-reopen') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    const box = document.getElementById('tk-reopen-box-' + tid);
    const inp = box ? box.querySelector('input') : null;
    const val = inp ? inp.value.trim() : '';
    if (!val) { return say(CHU.vuiLongNhapNoiDungCan, true); }
    try {
     const r = await fetch('/api/tasks/' + tid + '/sua_them', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({yeu_cau: val, actor: 'Chủ sở hữu'})
     });
     const res = await r.json();
     if (r.ok) {
      say(res.message || CHU.daGuiYeuCauSuaThem);
      S.sig = '';
      await load(false);
     } else {
      say(res.error || CHU.khongTheGuiYeuCauSua, true);
     }
    } catch (err) {
     say(err.message, true);
    }
    return;
   }
   if (k === 'skip-review') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    try {
     const r = await fetch('/api/tasks/' + tid + '/skip_notice', {method: 'POST', headers: {'Content-Type': 'application/json'}});
     if (r.ok) {
      say(CHU.daBoQuaLuuYRa);
      S.sig = '';
      await load(false);
     } else {
      const res = await r.json();
      say(res.error || CHU.khongThucHienDuoc, true);
     }
    } catch (err) {
     say(err.message, true);
    }
    return;
   }
   if (k === 'retry-review') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    try {
     const r = await fetch('/api/tasks/' + tid + '/retry_review', {method: 'POST', headers: {'Content-Type': 'application/json'}});
     if (r.ok) {
      say(CHU.daGuiYeuCauThuLai);
      S.sig = '';
      await load(false);
     } else {
      const res = await r.json();
      say(res.error || CHU.khongThucHienDuoc, true);
     }
    } catch (err) {
     say(err.message, true);
    }
    return;
   }
   if (k === 'answered') {      // Chủ sở hữu đã trả lời trong chat: câu hỏi thành dòng Nhật ký, thẻ hiện nút Chốt Xong
    e.stopPropagation();
    try { await api('/api/tasks/' + act.dataset.id + '/answered', {method: 'POST', body: '{}'}); S.sig = ''; await load(false); return say(CHU.daGhiNhanBanDaTra); }
    catch (err) { return say(CHU.khongGhiNhanDuoc + err.message, true); }
   }
   if (k === 'quick-confirm') {
    e.stopPropagation();
    try { await api('/api/tasks/' + act.dataset.id + '/confirm', {method: 'POST', body: '{}'}); S.sig = ''; await load(false); return say(CHU.daChotXong + 'CV-' + act.dataset.id); }
    catch (err) { return say(CHU.khongChotXongDuoc + err.message, true); }
   }
   if (k === 'quick-reopen') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    const t = S.tasks.find(x => x.id === tid);
    try { const d = await api('/api/tasks/' + tid); return openDialog(d.task, {reopen: true}); }
    catch (err) { if (t) return openDialog(t, {reopen: true}); }
    return;
   }
   if (k === 'quick-stop-agent') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    const ok = typeof window.appConfirm === 'function' ? await window.appConfirm({icon: 'warning', title: CHU.dungAiDangLam, subtitle: CHU.dungAiDangLamTrenThe + tid + CHU.seBiDungNgayBanCo, tone: 'danger', destructive: true, confirmLabel: CHU.dongY}) : false;
    if (!ok) return;
    try {
     const r = await fetch('/api/agent/stop', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({task_id: tid})
     });
     if (r.ok) {
      say(CHU.daGuiLenhDungAi);
      S.sig = '';
      await load(false);
     } else {
      const err = await r.json();
      say(err.error || CHU.khongDungDuoc, true);
     }
    } catch (err) {
     say(err.message, true);
    }
    return;
   }
   if (k === 'quick-revert') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    const ok = typeof window.appConfirm === 'function' ? await window.appConfirm({icon: 'undo', title: CHU.hoanTacThayDoiTrenBanChinh, subtitle: CHU.hoanTacThayDoiCuaCommit, tone: 'danger', destructive: true, confirmLabel: CHU.dongY}) : false;
    if (!ok) return;
    try {
     const r = await fetch('/api/agent/worktree/revert', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({task_id: tid})
     });
     const res = await r.json();
     if (r.ok) {
      say(res.need_restart ? CHU.daHoanTacThanhCongCan2 : CHU.daHoanTacThanhCong);
      S.sig = '';
      await load(false);
     } else {
      say(res.error || CHU.khongTheHoanTac, true);
     }
    } catch (err) {
     say(err.message || CHU.khongTheHoanTac, true);
    }
    return;
   }
   if (k === 'quick-add-quota') {
    e.stopPropagation();
    const tid = Number(act.dataset.id);
    const t = S.tasks.find(x => x.id === tid);
    let targetAi = 'codex';
    if (t && t.waiting_reason) {
     if (t.waiting_reason.includes('Antigravity: hết lượt')) targetAi = 'antigravity';
     else if (t.waiting_reason.includes('Claude: hết lượt')) targetAi = 'claude';
     else if (t.waiting_reason.includes('Codex: hết lượt')) targetAi = 'codex';
    }
    try {
     const memRes = await fetch('/api/tasks/ai-members?connect=1');
     const memData = await memRes.json();
     const mem = (memData.members || []).find(m => m.id.toLowerCase() === targetAi.toLowerCase()) || {};
     const curLim = (mem.limits && mem.limits.max_per_window) || 5;
     const newLim = curLim + 5;
     const r = await fetch('/api/tasks/ai-members/' + encodeURIComponent(targetAi) + '/limits', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({max_per_window: newLim})
     });
     if (r.ok) {
      say(CHU.daTangTranLuotCua + (mem.name || targetAi) + CHU.them5LuotThanh + newLim + ')');
      S.sig = '';
      await load(false);
     } else {
      const err = await r.json();
      say(err.error || CHU.khongTangDuocLuot, true);
     }
    } catch (err) {
     say(err.message, true);
    }
    return;
   }
   if (k === 'quick-add-claude') {
    e.stopPropagation();
    try {
     const r = await fetch('/api/agent/settings');
     const d = await r.json();
     const st = d.settings || {};
     const work = Array.isArray(st.team_work_agents) ? st.team_work_agents.slice() : ['Antigravity', 'Codex'];
     if (!work.some(w => w.toLowerCase() === 'claude')) {
      work.push('Claude');
     }
     const up = await fetch('/api/agent/settings', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({team_work_agents: work})
     });
     if (up.ok) {
      say(CHU.daThemClaudeVaoDanhSach);
      S.sig = '';
      await load(false);
     } else {
      say(CHU.khongThemDuocClaudeVaoDoi, true);
     }
    } catch (err) {
     say(err.message, true);
    }
    return;
   }
   if (k === 'open-labels') { openTaskLabelManager(); return; }
   if (k === 'clear') { S.q = ''; S.project = ''; S.cat = ''; S.selectedTags.clear(); S.catNone = false; S.pri = ''; S.who = ''; const si = $('#tk-search'), pj = $('#tk-project'), pr = $('#tk-pri'), wh = $('#tk-who'); if (si) si.value = ''; if (pj) pj.value = ''; if (pr) pr.value = ''; if (wh) wh.value = ''; resetListPages(); return render(); }
   if (k === 'draft-load') {
    const drafts = getDraftsList();
    const pickId = act.dataset.id || (drafts[0] && drafts[0].id);
    const found = drafts.find(x => x.id === pickId);
    if (found && found.data) {
     clearTimeout(TK._draftSaveTimer);
     TK._draftSaveTimer = null;
     S.activeDraftId = found.id;
     if (S.dialog) S.dialog.draftConsumed = false;
     loadDraftIntoForm(found.data);
     const banner = $('#tk-draft-banner');
     if (banner) {
      banner.outerHTML = draftsBannerHtml(drafts, false);
     }
    }
    return;
   }
   if (k === 'draft-clear') {
    e.preventDefault();
    e.stopPropagation();
    clearTimeout(TK._draftSaveTimer);
    TK._draftSaveTimer = null;
    const pickId = act.dataset.id || null;
    const wasActive = !pickId || (S.activeDraftId && S.activeDraftId === pickId);
    let list = getDraftsList();
    if (pickId) {
     list = list.filter(x => x.id !== pickId);
    } else if (S.activeDraftId) {
     list = list.filter(x => x.id !== S.activeDraftId);
    } else {
     list = [];
    }
    saveDraftsList(list);
    if (wasActive) {
     S.activeDraftId = null;
     if (S.dialog) S.dialog.draftConsumed = true;
     closeDialog(true);
     openDialog(null);
    } else {
     const banner = $('#tk-draft-banner');
     if (banner) {
      if (list.length) banner.outerHTML = draftsBannerHtml(list, true);
      else banner.remove();
     }
    }
    say(CHU.daXoaBanNhap);
    return;
   }
   if (k === 'draft-clear-all') {
    e.preventDefault();
    e.stopPropagation();
    clearTimeout(TK._draftSaveTimer);
    TK._draftSaveTimer = null;
    const hadActive = !!S.activeDraftId;
    saveDraftsList([]);
    S.activeDraftId = null;
    if (hadActive) {
     if (S.dialog) S.dialog.draftConsumed = true;
     closeDialog(true);
     openDialog(null);
    } else {
     const banner = $('#tk-draft-banner');
     if (banner) banner.remove();
    }
    say(CHU.daXoaTatCaBanNhap);
    return;
   }
   if (k === 'step-add') { const box = $('#tk-steps'); box.insertAdjacentHTML('beforeend', stepRow()); const inp = box.lastElementChild.querySelector('textarea, input[type=text]'); if (inp) { autoResize(inp); inp.focus(); } window.tkCheckDirty?.(); scheduleSaveDraft(); return; }
   if (k === 'step-del') { act.closest('.tk-step').remove(); window.tkCheckDirty?.(); scheduleSaveDraft(); return; }
   if (k === 'hand-stopped') {
    const ta = $('#tk-f-hand');
    const txt = CHU.daLamKhongRoAiDung;
    ta.value = (ta.value.trim() && !blankHandoff(ta.value) ? ta.value.trimEnd() + '\n\n' : '') + txt;
    ta.dispatchEvent(new Event('input', {bubbles: true}));
    return ta.focus();
   }
   if (k === 'goal-tpl') {
    const T = GOAL_TPL[act.dataset.tpl]; if (!T) return;
    const ta = $('#tk-f-goal'), box = $('#tk-steps'), det = $('.tk-extra');
    const goalNow = ta.value.trim(), stepsNow = readSteps().map(s => s.t).join('|');
    const lastGoal = S.tpl ? S.tpl.goal.trim() : '', lastSteps = S.tpl ? S.tpl.steps.join('|') : '';
    if ((goalNow && goalNow !== lastGoal) || (stepsNow && stepsNow !== lastSteps)) return say(CHU.daCoNoiDungXoaChu);
    ta.value = T.goal; ta.rows = Math.min(10, T.goal.split('\n').length + 1);
    box.innerHTML = T.steps.map(s => stepRow({t: s, done: false})).join('');
    S.tpl = T; if (det) det.open = true;
    autoResizeAll($('#tk-modal'));
    setTimeout(() => autoResizeAll($('#tk-modal')), 30);
    document.querySelectorAll('[data-tk="goal-tpl"]').forEach(b => b.setAttribute('aria-pressed', b === act ? 'true' : 'false'));
    ta.focus(); const pos = T.goal.indexOf('\n'); ta.setSelectionRange(pos, pos);
    window.tkCheckDirty?.();
    return;
   }
   if (k === 'hand-template') {
    const ta = $('#tk-f-hand');
    if (!blankHandoff(ta.value)) return say(CHU.ghiChuDaCoNoiDung);
    if (!/Dừng ở/.test(ta.value)) ta.value = (ta.value.trim() ? ta.value.trimEnd() + '\n\n' : '') + HANDOFF_TEMPLATE;
    window.tkCheckDirty?.();
    return ta.focus();
   }
   if (k === 'archive') return archiveDialog();
   if (k === 'copy-url') return copyText(location.origin + '/api/tasks?format=text', CHU.daSaoChepDuongDanDan);
   if (k === 'copy-list') { try { const r = await fetch('/api/tasks?format=text'); return copyText(await r.text(), CHU.daSaoChepDanhSachCv); } catch (err) { return say(CHU.khongLayDuocDanhSach, true); } }
   return;
  }
  const card = e.target.closest('#tk-board .tk-card');
  if (card) {
   if (S.selectMode) { toggleSel(Number(card.dataset.id)); return; }
   const t = S.tasks.find(x => x.id === Number(card.dataset.id));
   if (t) { try { const d = await api('/api/tasks/' + t.id); openDialog(d.task); } catch (err) { openDialog(t); } }
  }
 });
 document.addEventListener('submit', async e => {
  const f = e.target.closest && e.target.closest('.tk-quick'); if (!f) return;
  e.preventDefault();
  const inp = f.querySelector('input'); const title = inp.value.trim(); if (!title) return;
  inp.disabled = true;
  try {
   const body = {title, actor: ACTOR};
   if (S.project && S.project !== '__none__') body.project = S.project;
   if (S.cat && S.cat !== '__none__') body.category = S.cat;
   await api('/api/tasks', {method: 'POST', body: JSON.stringify(body)});
   inp.value = ''; inp.disabled = false;
   S.sig = ''; await load(false);
   const ni = document.querySelector('.tk-quick input'); if (ni) ni.focus();
   say(CHU.daThemCvVaoChoLam);
  } catch (err) { inp.disabled = false; say(CHU.khongThemDuoc + err.message, true); }
 });
 document.addEventListener('keydown', e => {
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === 'Enter' && e.target && e.target.closest && e.target.closest('.tk-inline-reopen')) {
   e.preventDefault();
   const box = e.target.closest('.tk-inline-reopen');
   const btn = box ? box.querySelector('[data-tk="submit-inline-reopen"]') : null;
   if (btn) btn.click();
   return;
  }
  if (e.key === 'Tab' && S.dialog) { trapTab(e); return; }
  if (e.key === 'Escape' && (S.dialog || S._cvLoadingId)) {
   if (document.querySelector('#action-dialog-backdrop:not(.hidden)') || document.getElementById('project-name-mgr') || document.getElementById('task-label-mgr')) return;   /* lớp trên đang mở thì Esc chỉ đóng lớp trên */
   const openFormMenu = document.querySelector('.tk-form-labelmenu[open]');
   if (openFormMenu) {
    e.stopPropagation();
    openFormMenu.open = false;
    return;
   }
   closeDialog();
   return;
  }
  if (e.key === 'Escape' && S.view !== 'board' && S.sel.size && !document.querySelector('.modal-backdrop:not(.hidden)')) { S.sel.clear(); render(); return; }
  if (e.key === 'Escape' && S.selectMode && !document.querySelector('.modal-backdrop:not(.hidden)')) { S.selectMode = false; S.sel.clear(); render(); return; }
  if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && (e.target.classList.contains('tk-card') || (e.target.hasAttribute && e.target.hasAttribute('data-tk-open')))) { e.preventDefault(); e.target.click(); }
 });
 document.addEventListener('input', e => {
  if (e.target.id === 'tk-search') { S.q = e.target.value; resetListPages(); render(); }
 });
 document.addEventListener('change', async e => {
  if (e.target.id === 'tk-project') { S.project = e.target.value; resetListPages(); render(); }
  if (e.target.id === 'tk-pri') { S.pri = e.target.value; resetListPages(); render(); }
  if (e.target.id === 'tk-who') { S.who = e.target.value; resetListPages(); render(); }
  if (e.target.id === 'tk-assistant-agent') {
   try { localStorage.setItem('tk_assistant_agent', e.target.value.toLowerCase()); } catch (_) {}
  }
 });
 document.addEventListener('dragstart', e => {
  const c = e.target.closest && e.target.closest('#tk-board .tk-card'); if (!c) return;
  const id = Number(c.dataset.id);
  const t = S.tasks.find(x => x.id === id);
  if (!t || t.archived) {
   e.preventDefault();
   return;
  }
  S.dragId = c.dataset.id; c.classList.add('tk-dragging');
  e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', c.dataset.id);
  const allowed = STATUS_TRANSITIONS[t.status] || [];
  document.querySelectorAll('#tk-board .tk-col').forEach(col => {
   const st = col.dataset.status;
   if (allowed.includes(st) && st !== t.status) {
    col.classList.add('tk-drop-allowed');
   } else if (!allowed.includes(st)) {
    col.classList.add('tk-drop-blocked');
   }
  });
 });
 document.addEventListener('dragend', () => {
  S.dragId = null;
  document.querySelectorAll('.tk-dragging,.tk-over,.tk-drop-allowed,.tk-drop-blocked').forEach(x => {
   x.classList.remove('tk-dragging', 'tk-over', 'tk-drop-allowed', 'tk-drop-blocked');
  });
 });
 function findDropCol(e) {
  const direct = e.target.closest && e.target.closest('#tk-board .tk-col');
  if (direct) return direct;
  const board = document.getElementById('tk-board');
  if (!board) return null;
  const br = board.getBoundingClientRect();
  if (e.clientX < br.left || e.clientX > br.right || e.clientY < br.top || e.clientY > br.bottom) return null;
  const cols = board.querySelectorAll('.tk-col');
  for (const c of cols) {
   const r = c.getBoundingClientRect();
   if (e.clientX >= r.left - 4 && e.clientX <= r.right + 4) return c;
  }
  return null;
 }
 document.addEventListener('dragover', e => {
  const col = findDropCol(e); if (!col || !S.dragId) return;
  const t = S.tasks.find(x => x.id === Number(S.dragId));
  if (!t) return;
  const targetStatus = col.dataset.status;
  const allowed = STATUS_TRANSITIONS[t.status] || [];
  if (!allowed.includes(targetStatus)) {
   e.dataTransfer.dropEffect = 'none';
   col.classList.remove('tk-over');
   return;
  }
  e.preventDefault();
  e.dataTransfer.dropEffect = 'move';
  document.querySelectorAll('.tk-over').forEach(x => { if (x !== col) x.classList.remove('tk-over'); });
  col.classList.add('tk-over');
 });
 document.addEventListener('drop', e => {
  const col = findDropCol(e); if (!col || !S.dragId) return;
  e.preventDefault();
  const id = S.dragId; S.dragId = null;
  document.querySelectorAll('.tk-dragging,.tk-over,.tk-drop-allowed,.tk-drop-blocked').forEach(x => {
   x.classList.remove('tk-dragging', 'tk-over', 'tk-drop-allowed', 'tk-drop-blocked');
  });
  const t = S.tasks.find(x => x.id === Number(id));
  if (!t) return;
  const targetStatus = col.dataset.status;
  const allowed = STATUS_TRANSITIONS[t.status] || [];
  if (!allowed.includes(targetStatus)) {
   say(CHU.khongTheChuyenTu + (STATUS_NAME[t.status] || t.status) + window.liteLanguage.select(" sang cột ", " to column ") + (STATUS_NAME[targetStatus] || targetStatus), true);
   return;
  }
  moveTask(id, targetStatus).then(ok => { if (ok && targetStatus === 'xong') say(CHU.daChotXong + 'CV-' + id); });
 });
})();
