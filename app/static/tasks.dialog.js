/* Công việc: hộp thoại sửa / thêm (tách từ tasks.js). Biến dùng chung: window.__TK */
(() => {
 'use strict';
 /*<chung>*/
 const TK = window.__TK; if (!TK || TK.__p2) return; TK.__p2 = true;
 const {$, E, say, S, STATUS, STATUS_TRANSITIONS, foldVi, oneLine} = TK;
 function readSteps(...a) { return TK.readSteps.apply(this, a); }
 function formPrioritySummaryHtml(...a) { return TK.formPrioritySummaryHtml.apply(this, a); }
 function formWhoSummaryHtml(...a) { return TK.formWhoSummaryHtml.apply(this, a); }
 function formPickRow(...a) { return TK.formPickRow.apply(this, a); }
 Object.assign(TK, {getDraftsList, saveDraftsList, saveTaskDraft, scheduleSaveDraft, draftsBannerHtml, loadDraftIntoForm, formTagSummaryHtml,
  formProjectSummaryHtml, stepRow, autoResizeAll, ensureModal, linkLines, statusSelectOptions, autoResize, formTagListHtml});
 /*</chung>*/
 /* ---------- hộp thoại sửa / thêm ---------- */
 const DRAFTS_KEY = 'scm_task_drafts_v2';
 const DRAFT_LEGACY_KEY = 'scm_task_draft_v1';

 function getDraftsList() {
  let list = [];
  try {
   const raw = localStorage.getItem(DRAFTS_KEY);
   if (raw) list = JSON.parse(raw);
  } catch (_) {}
  if (!Array.isArray(list)) list = [];
  try {
   const legRaw = localStorage.getItem(DRAFT_LEGACY_KEY);
   if (legRaw) {
    localStorage.removeItem(DRAFT_LEGACY_KEY);
    if (!list.length) {
     const leg = JSON.parse(legRaw);
     if (leg && (leg.title || leg.desc || leg.assistant_input)) {
      list.push({
       id: 'd_' + (leg.saved_at || Date.now()),
       title: leg.title || leg.assistant_input || CHU.banNhap,
       time: new Date(leg.saved_at || Date.now()).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}),
       saved_at: leg.saved_at || Date.now(),
       data: leg
      });
      saveDraftsList(list);
     }
    }
   }
  } catch (_) {}
  return list;
 }

 function saveDraftsList(list) {
  try {
   localStorage.setItem(DRAFTS_KEY, JSON.stringify(list.slice(0, 10)));
   localStorage.removeItem(DRAFT_LEGACY_KEY);
  } catch (_) {}
 }

 function hasDraftContent() {
  const m = $('#tk-modal');
  if (!m) return false;
  const title = (m.querySelector('#tk-f-title')?.value || '').trim();
  const desc = (m.querySelector('#tk-f-desc')?.value || '').trim();
  const goal = (m.querySelector('#tk-f-goal')?.value || '').trim();
  const assist = (m.querySelector('#tk-assistant-input')?.value || '').trim();
  const hasSteps = [...m.querySelectorAll('#tk-steps .tk-step')].some(r => (r.querySelector('textarea, input[type=text]')?.value || '').trim());
  return !!(title || desc || goal || assist || hasSteps);
 }

 function saveTaskDraft() {
  if (!S.dialog || S.dialog.id || S.dialog.opts?.readonly || S.dialog.draftConsumed) return;
  const m = $('#tk-modal');
  if (!m) return;
  const form = m.querySelector('#tk-form');
  if (!form) return;
  if (!hasDraftContent()) {
   if (S.activeDraftId) {
    const list = getDraftsList().filter(x => x.id !== S.activeDraftId);
    saveDraftsList(list);
   }
   return;
  }

  const draftData = {
   assistant_input: (form.querySelector('#tk-assistant-input')?.value || '').trim(),
   assistant_agent: form.querySelector('#tk-assistant-agent')?.value || '',
   title: (form.querySelector('#tk-f-title')?.value || '').trim(),
   status: form.querySelector('#tk-f-status')?.value || 'cho_lam',
   priority: form.querySelector('#tk-f-pri')?.value || 'thuong',
   project: (form.querySelector('#tk-f-project')?.value || '').trim(),
   category: (form.querySelector('#tk-f-cat')?.value || '').trim(),
   assignee: (form.querySelector('#tk-f-who')?.value || '').trim(),
   ai_do: (form.querySelector('#tk-f-ai-do')?.value || '').trim(),
   ai_review: (form.querySelector('#tk-f-ai-review')?.value || '').trim(),
   desc: (form.querySelector('#tk-f-desc')?.value || '').trim(),
   goal: (form.querySelector('#tk-f-goal')?.value || '').trim(),
   links: (form.querySelector('#tk-f-links')?.value || '').trim(),
   steps: readSteps(),
   saved_at: Date.now()
  };

  const list = getDraftsList();
  const dTitle = draftData.title || draftData.assistant_input || CHU.banNhapMoi;
  let curId = S.activeDraftId;
  if (!curId) {
   const dup = list.find(x => (x.title || '').trim() === dTitle.trim());
   curId = dup ? dup.id : ('d_' + Date.now());
  }
  S.activeDraftId = curId;
  const nowStr = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
  const idx = list.findIndex(x => x.id === curId);
  const entry = { id: curId, title: dTitle, time: nowStr, saved_at: Date.now(), data: draftData };
  if (idx >= 0) list[idx] = entry;
  else list.unshift(entry);
  saveDraftsList(list);
 }

 TK._draftSaveTimer = null;
 function scheduleSaveDraft() {
  if (S.dialog && S.dialog.draftConsumed) return;
  clearTimeout(TK._draftSaveTimer);
  TK._draftSaveTimer = setTimeout(() => {
   TK._draftSaveTimer = null;
   saveTaskDraft();
  }, 250);
 }

 function draftsBannerHtml(drafts, keepOpen = false) {
  if (!drafts || !drafts.length) return '';
  const clearAllBtn = drafts.length > 1
   ? ('<button type="button" class="mini-btn danger tk-danger" data-tk="draft-clear-all">' + CHU.xoaTatCa + '</button>')
   : '';
  const activeDraft = S.activeDraftId ? drafts.find(x => x.id === S.activeDraftId) : null;
  const activeBadge = activeDraft
   ? ('<span class="tk-draft-using"><svg class="ico"><use href="#i-check"/></svg> ' + CHU.dangSoan + ' ') + E(oneLine((activeDraft.title || activeDraft.data?.title || CHU.banNhap).trim(), 24)) + '</span>'
   : '';
  const toggleBtn = ('<span class="mini-btn tk-draft-toggle-btn">' + CHU.xemDanhSach + '<span class="tk-draft-collapse-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span></span>');
  const rowsHtml = drafts.map((d, idx) => {
   const label = (d.title || d.data?.title || d.data?.assistant_input || CHU.banNhap).trim();
   const isActive = S.activeDraftId && S.activeDraftId === d.id;
   return '<div class="tk-draft-item' + (isActive ? ' is-active' : '') + '">' +
    '<div class="tk-draft-info" data-tk="draft-load" data-id="' + d.id + '">' +
    '<span class="tk-draft-idx">' + (idx + 1) + '.</span>' +
    '<strong class="tk-draft-title">' + E(oneLine(label, 68)) + '</strong>' +
    '</div>' +
    '<div class="tk-draft-btns">' +
    (d.time ? ('<small class="tk-draft-time">' + CHU.luc + ' ') + E(d.time) + '</small>' : '') +
    (isActive
     ? ('<span class="tk-draft-using"><svg class="ico"><use href="#i-check"/></svg> ' + CHU.dangSoan2 + '</span>')
     : '<button type="button" class="mini-btn primary" data-tk="draft-load" data-id="' + d.id + ('">' + CHU.dungNhap + '</button>')) +
    '<button type="button" class="mini-btn danger tk-danger" data-tk="draft-clear" data-id="' + d.id + ('">' + CHU.xoa + '</button>') +
    '</div></div>';
  }).join('');
  return '<details class="tk-draft-banner" id="tk-draft-banner"' + (keepOpen ? ' open' : '') + '>' +
   '<summary class="tk-draft-head">' +
   ('<span class="tk-draft-sum-left"><span class="tk-draft-title-line"><svg class="ico" aria-hidden="true"><use href="#i-clipboard"/></svg><span>' + CHU.banNhapThemCongViecChua + '<strong>') + drafts.length + '</strong>)</span></span>' + activeBadge + '</span>' +
   '<span class="tk-draft-sum-right">' + toggleBtn + clearAllBtn + '</span>' +
   '</summary>' +
   '<div class="tk-draft-list">' + rowsHtml + '</div>' +
   '</details>';
 }

 function loadDraftIntoForm(draftData) {
  if (!draftData) return;
  const form = $('#tk-form');
  if (!form) return;
  if (draftData.title !== undefined && $('#tk-f-title')) $('#tk-f-title').value = draftData.title;
  if (draftData.desc !== undefined && $('#tk-f-desc')) $('#tk-f-desc').value = draftData.desc;
  if (draftData.goal !== undefined && $('#tk-f-goal')) $('#tk-f-goal').value = draftData.goal;
  if (draftData.category !== undefined && $('#tk-f-cat')) {
   $('#tk-f-cat').value = draftData.category;
   const btn = $('#tk-form-tag-btn');
   if (btn) btn.innerHTML = formTagSummaryHtml(draftData.category);
  }
  if (draftData.project !== undefined && $('#tk-f-project')) {
   $('#tk-f-project').value = draftData.project;
   const btn = $('#tk-form-project-btn');
   if (btn) btn.innerHTML = formProjectSummaryHtml(draftData.project);
  }
  if (draftData.priority !== undefined && $('#tk-f-pri')) {
   $('#tk-f-pri').value = draftData.priority;
   const btn = $('#tk-form-pri-btn');
   if (btn) btn.innerHTML = formPrioritySummaryHtml(draftData.priority);
  }
  if (draftData.who !== undefined && $('#tk-f-who')) {
   $('#tk-f-who').value = draftData.who;
   const btn = $('#tk-form-who-btn');
   if (btn) btn.innerHTML = formWhoSummaryHtml(draftData.who);
  }
  if (draftData.assignee !== undefined && $('#tk-f-who')) {
   const isTeamNoDo = (draftData.assignee === 'Đội AI' || draftData.assignee === 'Đội AI (tự chọn)') && !draftData.ai_do;
   const whoVal = isTeamNoDo ? '' : draftData.assignee;
   $('#tk-f-who').value = whoVal;
   const btn = $('#tk-form-who-btn');
   if (btn) btn.innerHTML = formWhoSummaryHtml(whoVal);
  }
  if (draftData.ai_do !== undefined && $('#tk-f-ai-do')) $('#tk-f-ai-do').value = draftData.ai_do;
  if (draftData.ai_review !== undefined && $('#tk-f-ai-review')) $('#tk-f-ai-review').value = draftData.ai_review;
  if (draftData.links !== undefined && $('#tk-f-links')) $('#tk-f-links').value = draftData.links;
  if (draftData.assistant_input !== undefined && $('#tk-assistant-input')) $('#tk-assistant-input').value = draftData.assistant_input;
  if (draftData.assistant_agent !== undefined && $('#tk-assistant-agent')) $('#tk-assistant-agent').value = draftData.assistant_agent;
  if (Array.isArray(draftData.steps)) {
   const box = $('#tk-steps');
   if (box) box.innerHTML = draftData.steps.map(stepRow).join('');
  }
  const det = $('#tk-modal details.tk-extra');
  if (det && (draftData.desc || draftData.goal || draftData.links || (draftData.steps && draftData.steps.length))) {
   det.open = true;
  }
  const whoSel = $('#tk-f-who'), teamWrap = $('#tk-team-roles');
  if (whoSel && teamWrap) teamWrap.classList.toggle('hidden', whoSel.value !== 'Đội AI');
  window.tkSyncTagLockByProject?.(true);
  autoResizeAll($('#tk-modal'));
  window.tkCheckDirty?.();
  say(CHU.daDienBanNhapBamThem);
 }

 function ensureModal() {
  let m = $('#tk-modal');
  if (m) return m;
  m = document.createElement('div');
  m.id = 'tk-modal'; m.className = 'modal-backdrop tk-modal hidden';
  document.body.appendChild(m);
  m.addEventListener('click', e => {
   if (e.target === m) {
    const modalBox = m.querySelector('.modal');
    if (modalBox) {
     modalBox.classList.remove('tk-shake');
     void modalBox.offsetWidth;
     modalBox.classList.add('tk-shake');
    }
   }
  });
  return m;
 }
 function stepRow(step = {t: '', done: false}) {
  return ('<div class="tk-step"><span class="tk-step-grip" role="button" tabindex="0" aria-label="' + CHU.keoDeDoiThuTuBuoc + '" title="' + CHU.giuVaKeoDeDoiThu + '"><svg viewBox="0 0 18 18" width="18" height="18" aria-hidden="true" focusable="false"><g fill="currentColor"><circle cx="4" cy="4" r="1.6"/><circle cx="9" cy="4" r="1.6"/><circle cx="14" cy="4" r="1.6"/><circle cx="4" cy="9" r="1.6"/><circle cx="9" cy="9" r="1.6"/><circle cx="14" cy="9" r="1.6"/><circle cx="4" cy="14" r="1.6"/><circle cx="9" cy="14" r="1.6"/><circle cx="14" cy="14" r="1.6"/></g></svg></span><input type="checkbox" aria-label="' + CHU.daXong2 + '"') + (step.done ? ' checked' : '') + ('><textarea rows="1" maxlength="300" placeholder="' + CHU.motBuocNhoViDuViet + '">') + E(step.t) + ('</textarea><button type="button" class="mini-btn" data-tk="step-del" aria-label="' + CHU.boBuocNay + '"><svg class="ico"><use href="#i-x"/></svg></button></div>');
 }
 function linkLines(links) {
  return (links || []).map(l => (l.label ? l.label + ' | ' : '') + l.target).join('\n');
 }
 function statusSelectOptions(curStatus, origStatus) {
  const allowedKeys = STATUS_TRANSITIONS[origStatus] || STATUS_TRANSITIONS[curStatus] || STATUS.map(s => s[0]);
  const keys = new Set(allowedKeys);
  keys.add(curStatus);
  return STATUS.filter(s => keys.has(s[0]))
   .map(s => '<option value="' + s[0] + '"' + (curStatus === s[0] ? ' selected' : '') + '>' + E(s[1]) + '</option>')
   .join('');
 }
 function autoResize(el) {
  if (!el || typeof el.getBoundingClientRect !== 'function') return;
  if (el.offsetParent === null && !el.offsetHeight) return;
  el.style.height = 'auto';
  let minH = 38;
  let maxH = 0;
  if (el.id === 'tk-assistant-input') { minH = 36; maxH = 200; }
  else if (el.id === 'tk-f-hand') { minH = 44; maxH = 380; }
  else if (el.id === 'tk-f-links') { minH = 38; maxH = 200; }
  else if (el.closest && el.closest('.tk-step')) { minH = 38; }
  const scrollH = el.scrollHeight;
  const targetH = Math.max(scrollH + 2, minH);
  if (maxH && targetH > maxH) {
   el.style.height = maxH + 'px';
   el.style.overflowY = 'auto';
  } else {
   el.style.height = targetH + 'px';
   el.style.overflowY = 'hidden';
  }
 }
 function autoResizeAll(root) {
  const container = root || document.getElementById('tk-modal');
  if (!container) return;
  container.querySelectorAll('textarea').forEach(autoResize);
 }
 function formTagSummaryHtml(cat) {
  const c = String(cat || '').trim();
  if (!c) {
   return ('<span class="tk-form-tag-label"><span class="tk-tag-name-txt" style="color:var(--muted);">' + CHU.khongGanNhanPhanLoai + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>');
  }
  const tag = (Array.isArray(S.tags) ? S.tags : []).find(x => foldVi(x.name) === foldVi(c));
  const color = tag ? tag.color : '#8b5cf6';
  return '<span class="tk-form-tag-label" style="--tag:' + E(color) + ';"><i class="tk-tag-dot" style="background:' + E(color) + ';"></i> <span class="tk-tag-name-txt">' + E(c) + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>';
 }

 function formTagListHtml(cat, qStr = '') {
  const curVal = String(cat || '').trim();
  const q = String(qStr || '').trim().toLowerCase();
  const qFold = foldVi(q);

  const open = {};
  (S.tasks || []).forEach(t => {
   if (t.archived) return;
   const c = (t.category || '').trim();
   if (c) {
    const f = foldVi(c);
    open[f] = (open[f] || 0) + 1;
   }
  });

  const tags = Array.isArray(S.tags) ? S.tags : [];
  const filtered = tags.filter(t => {
   if (!q) return true;
   return t.name.toLowerCase().includes(q) || foldVi(t.name).includes(qFold);
  });

  let html = '';
  if (!q || CHU.khongGanNhan.includes(q) || CHU.chuaGanNhan.includes(q) || CHU.khongCoNhan.includes(q)) {
   const isSel = !curVal;
   html += formPickRow('', CHU.khongGanNhanPhanLoai, isSel);
  }

  html += filtered.map(t => {
   const isSel = foldVi(t.name) === foldVi(curVal);
   const count = open[foldVi(t.name)] || 0;
   return '<div class="uni-pop-row uni-select-item tk-form-tag-item' + (isSel ? ' is-selected' : '') + '" data-val="' + E(t.name) + '" style="--tag:' + E(t.color || '#8b5cf6') + ';" title="' + E(t.name) + '">' +
    '<span class="uni-check">' + (isSel ? '<svg class="ico"><use href="#i-check"/></svg>' : '') + '</span>' +
    '<i style="background:' + E(t.color || '#8b5cf6') + ';"></i>' +
    '<span class="uni-item-text">' + E(t.name) + '</span>' +
    '<b>' + count + '</b>' +
    '</div>';
  }).join('');

  if (!html) {
   html = ('<small class="helper" style="padding:10px 14px;display:block;">' + CHU.khongTimThayNhanPhanLoaiNao + '</small>');
  }
  return html;
 }

 function formProjectSummaryHtml(pId) {
  const cur = String(pId || '').trim().toLowerCase();
  const projs = Array.isArray(S.projects) && S.projects.length ? S.projects : [
   {id: BRAND.CORE_ID, ten: BRAND.CORE},
   {id: 'thu-nghiem-doi-ai', ten: 'Thu-Nghiem-Doi-AI'},
   {id: 'cleanyourtv', ten: 'CleanYourTV'}
  ];
  const p = projs.find(x => !x.mat_thu_muc && (x.id.toLowerCase() === cur || (x.ten || '').toLowerCase() === cur));
  if (!cur || !p) {
   return ('<span class="tk-form-tag-label"><span class="tk-tag-name-txt" style="color:var(--muted);">' + CHU.khongThuocDuAnNao + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>');
  }
  return '<span class="tk-form-tag-label"><span class="tk-tag-name-txt">' + E(p.ten || p.id) + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>';
 }
})();
