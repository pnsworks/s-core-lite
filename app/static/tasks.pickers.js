/* Công việc: ô chọn và trợ lý soạn thẻ (tách từ tasks.js). Biến dùng chung: window.__TK */
(() => {
 'use strict';
 /*<chung>*/
 const TK = window.__TK; if (!TK || TK.__p3) return; TK.__p3 = true;
 const {$, E, say, S, ACTOR, TEAM_LABEL, whoLabel, foldVi, getComboList, removeComboItem, blankHandoff, HANDOFF_TEMPLATE, HANDOFF_PLACEHOLDER, api,
  load, loadProjects, matchProjectId, aiSelectOptions, assistantAgentOptions, projectChoices, getDraftsList, saveTaskDraft,
  scheduleSaveDraft, draftsBannerHtml, formTagSummaryHtml, formProjectSummaryHtml, stepRow, autoResizeAll, ensureModal, linkLines, statusSelectOptions,
  autoResize, formTagListHtml} = TK;
 function readSteps(...a) { return TK.readSteps.apply(this, a); }
 function openTaskLabelManager(...a) { return TK.openTaskLabelManager.apply(this, a); }
 function saveDialog(...a) { return TK.saveDialog.apply(this, a); }
 function loadLog(...a) { return TK.loadLog.apply(this, a); }
 function ghCardLoad(...a) { return TK.ghCardLoad.apply(this, a); }
 Object.assign(TK, {openDialog, formWhoListHtml, formPrioritySummaryHtml, formWhoSummaryHtml, formPickRow, formProjectListHtml});
 /*</chung>*/
 /* một hàng chọn dùng chung kiểu menu chung (dấu tích bên trái, chữ cùng cỡ) cho Dự án, Ưu tiên, Phụ trách */
 function formPickRow(val, label, isSel, textStyle, extraCls) {
  return '<div class="uni-pop-row uni-select-item tk-form-tag-item' + (isSel ? ' is-selected' : '') + (extraCls ? ' ' + extraCls : '') + '" data-val="' + E(val) + '">' +
   '<span class="uni-check">' + (isSel ? '<svg class="ico"><use href="#i-check"/></svg>' : '') + '</span>' +
   '<span class="uni-item-text"' + (textStyle ? ' style="' + textStyle + '"' : '') + '>' + label + '</span>' +
   '</div>';
 }

 function formProjectListHtml(pId) {
  const cur = String(pId || '').trim().toLowerCase();
  let projs = projectChoices(cur);
  /* Đội AI không được làm S Core nên ẩn khỏi ô chọn khi Phụ trách là Đội AI (trừ khi thẻ đang chọn sẵn) */
  const whoNow = String((document.querySelector('#tk-f-who') || {}).value || '').trim().toLowerCase();
  if (whoNow === 'đội ai' || whoNow === 'doi ai' || whoNow === 'đội ai (tự chọn)') projs = projs.filter(p => String(p.id || '').toLowerCase() !== BRAND.CORE_ID || String(p.id || '').toLowerCase() === cur);
  let html = formPickRow('', CHU.khongThuocDuAnNao, !cur);
  html += projs.map(p => {
   const isSel = p.id.toLowerCase() === cur || (p.ten || '').toLowerCase() === cur;
   return formPickRow(p.id, E(p.ten || p.id) + (p.mat ? CHU.matThuMuc : ''), isSel);
  }).join('');
  return html;
 }

 function formPrioritySummaryHtml(pri) {
  const v = String(pri || 'thuong').toLowerCase();
  if (v === 'cao') {
   return '<span class="tk-form-tag-label"><span class="tk-tag-name-txt" style="color:var(--red);font-weight:600;">Cao</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>';
  }
  if (v === 'thap') {
   return ('<span class="tk-form-tag-label"><span class="tk-tag-name-txt" style="color:var(--muted);">' + CHU.thap2 + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>');
  }
  return ('<span class="tk-form-tag-label"><span class="tk-tag-name-txt">' + CHU.thuong + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>');
 }

 function formPriorityListHtml(pri) {
  const v = String(pri || 'thuong').toLowerCase();
  const items = [
   {val: 'cao', label: 'Cao', color: 'var(--red)'},
   {val: 'thuong', label: CHU.thuong, color: 'var(--text)'},
   {val: 'thap', label: CHU.thap2, color: 'var(--muted)'}
  ];
  return items.map(it => {
   const isSel = it.val === v;
   return formPickRow(it.val, it.label, isSel, it.val === 'cao' ? 'color:var(--red)' : '');
  }).join('');
 }

 function formWhoSummaryHtml(who) {
  const cur = String(who || '').trim();
  const curClean = (cur.toLowerCase() === 'đội ai (tự chọn)' || cur.toLowerCase() === 'doi ai (tu chon)' || foldVi(cur) === 'chu so huu') ? (foldVi(cur) === 'chu so huu' ? '' : 'Đội AI') : cur;   /* Chủ sở hữu không còn là phụ trách; việc cũ gán Chủ sở hữu hiện Chưa ai nhận */
  if (!curClean) {
   return ('<span class="tk-form-tag-label"><span class="tk-tag-name-txt" style="color:var(--muted);">' + CHU.chuaAiNhan2 + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>');
  }
  return '<span class="tk-form-tag-label"><span class="tk-tag-name-txt">' + E(whoLabel(curClean)) + '</span></span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>';
 }

 function formWhoListHtml(who) {
  const cur = String(who || '').trim();
  const curClean = (cur.toLowerCase() === 'đội ai (tự chọn)' || cur.toLowerCase() === 'doi ai (tu chon)' || foldVi(cur) === 'chu so huu') ? (foldVi(cur) === 'chu so huu' ? '' : 'Đội AI') : cur;   /* Chủ sở hữu không còn là phụ trách; việc cũ gán Chủ sở hữu hiện Chưa ai nhận */
  const actives = Array.isArray(S.aiActiveMembers) ? S.aiActiveMembers : [];

  let html = formPickRow('', CHU.chuaAiNhan2, !curClean);

  html += formPickRow('Đội AI', E(TEAM_LABEL), curClean.toLowerCase() === 'đội ai');

  actives.forEach(name => {
   if (name.toLowerCase() === 'đội ai' || name.toLowerCase() === 'chủ sở hữu') return;
   const isSel = name.toLowerCase() === curClean.toLowerCase();
   html += formPickRow(name, E(name), isSel);
  });

  const known = ['đội ai', 'chủ sở hữu'].concat(actives.map(x => String(x).toLowerCase()));
  if (curClean && known.indexOf(curClean.toLowerCase()) < 0) {
   html += formPickRow(curClean, E(curClean), true);
  }

  return html;
 }

 function adjustDropdownPosition(detailsEl) {
  const pop = detailsEl.querySelector('.tk-form-labelpop');
  if (!pop) return;
  const rect = detailsEl.getBoundingClientRect();
  const modal = detailsEl.closest('.modal-body') || detailsEl.closest('.modal') || document.body;
  const modalRect = modal.getBoundingClientRect();
  const spaceBelow = modalRect.bottom - rect.bottom;
  const spaceAbove = rect.top - modalRect.top;

  if (spaceBelow < 230 && spaceAbove > 180) {
   detailsEl.classList.add('tk-dropup');
  } else {
   detailsEl.classList.remove('tk-dropup');
   if (spaceBelow < 250 && modal.scrollHeight > modal.clientHeight) {
    modal.scrollBy({ top: 250 - spaceBelow + 24, behavior: 'smooth' });
   }
  }
 }

 function closeOtherFormDropdowns(modalEl, activeDetails) {
  modalEl.querySelectorAll('.tk-form-labelmenu[open]').forEach(d => {
   if (d !== activeDetails) d.open = false;
  });
 }

 function setupFormTagPicker(modalEl) {
  const details = modalEl.querySelector('#tk-form-tag-details');
  if (!details) return;
  const btn = modalEl.querySelector('#tk-form-tag-btn');
  const searchInp = modalEl.querySelector('#tk-form-tag-search');
  const listEl = modalEl.querySelector('#tk-form-tag-list');
  const hiddenInp = modalEl.querySelector('#tk-f-cat');

  const updatePicked = (val) => {
   if (hiddenInp) hiddenInp.value = val;
   if (btn) btn.innerHTML = formTagSummaryHtml(val);
   details.open = false;
   if (listEl) listEl.innerHTML = formTagListHtml(val, '');
   if (searchInp) searchInp.value = '';
   if (hiddenInp) hiddenInp.dispatchEvent(new Event('change', {bubbles: true}));
   if (typeof window.tkSyncTagLockByProject === 'function') window.tkSyncTagLockByProject(true);
   if (typeof window.tkCheckDirty === 'function') window.tkCheckDirty();
   if (typeof scheduleSaveDraft === 'function') scheduleSaveDraft();
  };

  if (btn) {
   btn.addEventListener('click', e => {
    if (details.classList.contains('is-disabled')) {
     e.preventDefault();
     e.stopPropagation();
    }
   });
  }

  details.addEventListener('toggle', () => {
   if (details.open && details.classList.contains('is-disabled')) {
    details.open = false;
    return;
   }
   if (details.open) {
    closeOtherFormDropdowns(modalEl, details);
    adjustDropdownPosition(details);
    if (listEl && hiddenInp) listEl.innerHTML = formTagListHtml(hiddenInp.value, '');
    if (searchInp) {
     searchInp.value = '';
     setTimeout(() => searchInp.focus(), 60);
    }
   }
  });

  if (searchInp) {
   searchInp.addEventListener('input', () => {
    if (listEl && hiddenInp) listEl.innerHTML = formTagListHtml(hiddenInp.value, searchInp.value);
   });
  }

  if (listEl) {
   listEl.addEventListener('click', e => {
    const row = e.target.closest('.tk-form-tag-item');
    if (!row) return;
    const val = row.dataset.val !== undefined ? row.dataset.val : '';
    updatePicked(val);
   });
  }

  const manageBtn = details.querySelector('[data-tk-open-labels]');
  if (manageBtn) {
   manageBtn.addEventListener('click', e => {
    e.stopPropagation();
    details.open = false;
    openTaskLabelManager();
   });
  }
 }

 function setupFormCustomPickers(modalEl) {
  setupFormTagPicker(modalEl);

  /* Dự án và Nhãn phân loại chọn độc lập nhau (không khóa chéo) */
  const syncTagLockByProject = () => {
   const tagDetails = modalEl.querySelector('#tk-form-tag-details');
   const tagBtn = modalEl.querySelector('#tk-form-tag-btn');
   if (tagDetails) tagDetails.classList.remove('is-disabled');
   if (tagBtn) { tagBtn.removeAttribute('aria-disabled'); tagBtn.removeAttribute('tabindex'); }
   const projDetails = modalEl.querySelector('#tk-form-project-details');
   const projBtn = modalEl.querySelector('#tk-form-project-btn');
   if (projDetails) projDetails.classList.remove('is-disabled');
   if (projBtn) { projBtn.removeAttribute('aria-disabled'); projBtn.removeAttribute('tabindex'); }
  };
  window.tkSyncTagLockByProject = syncTagLockByProject;
  syncTagLockByProject();

  if (!modalEl._hasPickerDocClick) {
   modalEl._hasPickerDocClick = true;
   document.addEventListener('click', (e) => {
    if (!e.target.closest('.tk-form-labelmenu')) {
     modalEl.querySelectorAll('.tk-form-labelmenu[open]').forEach(d => { d.open = false; });
    }
   });
  }

  // 2. Dự án picker
  const projDetails = modalEl.querySelector('#tk-form-project-details');
  if (projDetails) {
   const projBtn = modalEl.querySelector('#tk-form-project-btn');
   const projInp = modalEl.querySelector('#tk-f-project');
   const projList = projDetails.querySelector('.uni-labelmenu-list');

   const updateProj = (val) => {
    if (projInp) projInp.value = val;
    if (projBtn) projBtn.innerHTML = formProjectSummaryHtml(val);
    projDetails.open = false;
    if (projList) projList.innerHTML = formProjectListHtml(val);
    syncTagLockByProject(true);
    if (projInp) projInp.dispatchEvent(new Event('change', {bubbles: true}));
    if (typeof window.tkCheckDirty === 'function') window.tkCheckDirty();
    if (typeof scheduleSaveDraft === 'function') scheduleSaveDraft();
   };

   if (projBtn) {
    projBtn.addEventListener('click', e => {
     if (projDetails.classList.contains('is-disabled')) {
      e.preventDefault();
      e.stopPropagation();
     }
    });
   }

   projDetails.addEventListener('toggle', () => {
    if (projDetails.open && projDetails.classList.contains('is-disabled')) {
     projDetails.open = false;
     return;
    }
    if (projDetails.open) {
     closeOtherFormDropdowns(modalEl, projDetails);
     adjustDropdownPosition(projDetails);
     loadProjects().then(() => { if (projList && projDetails.open) projList.innerHTML = formProjectListHtml(projInp ? projInp.value : ''); });
    }
   });

   projDetails.addEventListener('click', (e) => {
    const manageProjBtn = e.target.closest('[data-tk-open-projects]');
    if (manageProjBtn) {
     e.preventDefault();
     e.stopPropagation();
     projDetails.open = false;
     if (typeof TK.openProjectNameManager === 'function') TK.openProjectNameManager();
     return;
    }
    const item = e.target.closest('.tk-form-tag-item');
    if (item && item.dataset) {
     e.preventDefault();
     updateProj(item.dataset.val || '');
    }
   });
  }

  // 3. Ưu tiên picker
  const priDetails = modalEl.querySelector('#tk-form-pri-details');
  if (priDetails) {
   const priBtn = modalEl.querySelector('#tk-form-pri-btn');
   const priInp = modalEl.querySelector('#tk-f-pri');
   const priList = priDetails.querySelector('.uni-labelmenu-list');

   const updatePri = (val) => {
    if (priInp) priInp.value = val;
    if (priBtn) priBtn.innerHTML = formPrioritySummaryHtml(val);
    priDetails.open = false;
    if (priList) priList.innerHTML = formPriorityListHtml(val);
    if (priInp) priInp.dispatchEvent(new Event('change', {bubbles: true}));
    if (typeof window.tkCheckDirty === 'function') window.tkCheckDirty();
    if (typeof scheduleSaveDraft === 'function') scheduleSaveDraft();
   };

   priDetails.addEventListener('toggle', () => {
    if (priDetails.open) {
     closeOtherFormDropdowns(modalEl, priDetails);
     adjustDropdownPosition(priDetails);
    }
   });

   priDetails.addEventListener('click', (e) => {
    const item = e.target.closest('.tk-form-tag-item');
    if (item && item.dataset) {
     e.preventDefault();
     updatePri(item.dataset.val || 'thuong');
    }
   });
  }

  // 4. Chủ sở hữu / AI / Đội AI picker
  const whoDetails = modalEl.querySelector('#tk-form-who-details');
  if (whoDetails) {
   const whoBtn = modalEl.querySelector('#tk-form-who-btn');
   const whoInp = modalEl.querySelector('#tk-f-who');
   const whoList = whoDetails.querySelector('.uni-labelmenu-list');
   const teamRoles = modalEl.querySelector('#tk-team-roles');

   const updateWho = (val) => {
    if (whoInp) whoInp.value = val;
    if (whoBtn) whoBtn.innerHTML = formWhoSummaryHtml(val);
    whoDetails.open = false;
    if (whoList) whoList.innerHTML = formWhoListHtml(val);
    if (teamRoles) {
     const curSt = (modalEl.querySelector('#tk-f-status')?.value || '').trim();
     const isTeam = curSt !== 'xong' && (val.toLowerCase() === 'đội ai' || val.toLowerCase() === 'doi ai' || val.toLowerCase() === 'đội ai (tự chọn)');
     teamRoles.classList.toggle('hidden', !isTeam);
    }
    { const pl = modalEl.querySelector('#tk-form-project-details .uni-labelmenu-list'), pi = modalEl.querySelector('#tk-f-project'); if (pl) pl.innerHTML = formProjectListHtml(pi ? pi.value : ''); }
    if (whoInp) whoInp.dispatchEvent(new Event('change', {bubbles: true}));
    if (typeof window.tkCheckDirty === 'function') window.tkCheckDirty();
    if (typeof scheduleSaveDraft === 'function') scheduleSaveDraft();
   };

   whoDetails.addEventListener('toggle', () => {
    if (whoDetails.open) {
     closeOtherFormDropdowns(modalEl, whoDetails);
     adjustDropdownPosition(whoDetails);
    }
   });

   whoDetails.addEventListener('click', (e) => {
    const item = e.target.closest('.tk-form-tag-item');
    if (item && item.dataset) {
     e.preventDefault();
     updateWho(item.dataset.val || '');
    }
   });
  }
 }

 function openDialog(task, opts = {}) {
  const isCreateNew = !task || !task.id;
  if (isCreateNew) {
   S.activeDraftId = null;
  } else if (!opts.fromUrl && !opts.fromPop) {
   window.scmUrl?.setOverlay('cv', String(task.id), {push: true});
  }
  const drafts = (isCreateNew && !opts.reopen && !opts.readonly) ? getDraftsList() : [];
  const t = task || {id: 0, code: '', title: '', description: '', goal: '', category: '', priority: 'thuong', status: opts.status || 'cho_lam', assignee: '', ai_do: '', ai_review: '', handoff: '', steps: [], links: [], archived: false, updated_at: '', events: []};
  const m = ensureModal();
  S.lastFocus = document.activeElement;
  const snapshot = {
   title: t.title || '',
   description: t.description || '',
   goal: t.goal || '',
   project: t.project || '',
   category: t.category || '',
   priority: t.priority || 'thuong',
   status: t.status || 'cho_lam',
   assignee: t.assignee || '',
   ai_do: t.ai_do || '',
   ai_review: t.ai_review || '',
   question: t.question || '',
   steps: JSON.stringify(t.steps || []),
   links: JSON.stringify((t.links || []).map(l => (l.label ? l.label + ' | ' : '') + l.target))
  };
  S.dialog = {id: t.id, updated_at: t.updated_at, archived: t.archived, origStatus: t.status, snapshot, is_team: t.is_team, has_worktree: t.has_worktree, assignee: t.assignee, opts};
  S.tpl = null;
  const curStatus = opts.reopen ? 'lam_do' : (opts.forceStatus || t.status);
  const rawProject = t.project || (t.category ? matchProjectId(t.category) : '') || (t.id ? '' : (S.project !== '__none__' && S.project || ''));
  const projRow = rawProject && (S.projects || []).find(p => String(p.id || '').toLowerCase() === String(rawProject).toLowerCase());
  const curProject = (projRow && projRow.mat_thu_muc) ? '' : rawProject;
  snapshot.project = curProject;
  const sn = $('#tk-snack'); if (sn) sn.classList.add('hidden');  // mở thẻ khác thì tắt thanh Hoàn tác để không che nút
  const showReopenBox = t.id && (opts.reopen || t.status === 'xong' || (t.status === 'cho_duyet' && !t.question));
  const sameAi = !!(t.ai_do && t.ai_review && String(t.ai_do).toLowerCase() === String(t.ai_review).toLowerCase());
  const isCurTeam = t.assignee && (t.assignee.toLowerCase() === 'đội ai' || t.assignee.toLowerCase() === 'doi ai' || t.assignee.toLowerCase() === 'đội ai (tự chọn)');
  const showTeamRoles = curStatus !== 'xong' && (isCurTeam || !!t.ai_do || !!t.ai_review);
  const statusHtml = t.id
   ? ('<div class="form-row"><label for="tk-f-status">' + CHU.trangThai + '</label><select id="tk-f-status">') + statusSelectOptions(curStatus, t.status) + '</select></div>'
   : '';
  m.innerHTML =
   '<section class="modal" role="dialog" aria-modal="true" aria-labelledby="tk-modal-title">' +
   '<div class="modal-head"><div><div class="eyebrow">' + (t.id ? E(t.code) : CHU.theCvMoi) + '</div><h2 id="tk-modal-title">' + (t.id ? (opts.reopen ? CHU.moLaiSuaThemCongViec : CHU.chiTietCongViec) : CHU.congViec4) + ('</h2></div><button class="icon-btn" type="button" data-tk="close" aria-label="' + CHU.dong2 + '"><svg class="ico"><use href="#i-x"/></svg></button></div>') +
   '<form id="tk-form" novalidate autocomplete="off"><div class="modal-body">' +
   draftsBannerHtml(drafts) +
   (showReopenBox ? ('<div class="form-row tk-reopen-banner"><label for="tk-f-reopen"><svg class="ico"><use href="#i-rotate-ccw"/></svg> ' + CHU.canSuaThemMoLaiViec) + ((t.is_team || t.has_worktree) ? CHU.ghiYeuCauDeAiTu : window.liteLanguage.select(" (ghi nội dung cần sửa để tự thêm thành bước mới &amp; chuyển sang Làm dở)", " (describe the change to add it as a step and move the task to Incomplete)")) + '</label><input id="tk-f-reopen" maxlength="300" autocomplete="off" placeholder="' + ((t.is_team || t.has_worktree) ? CHU.viDuDoiTenThanhThu : CHU.viDuBoNutXoaLogo) + '"></div>' : '') +
   ('<div class="form-row"><label for="tk-f-title">' + CHU.tieuDe2 + '</label><textarea id="tk-f-title" rows="1" maxlength="160" required autocomplete="off" placeholder="' + CHU.viecCanLamNganGon + '">') + E(t.title) + '</textarea></div>' +
   '<div class="tk-grid">' +
   ('<div class="form-row"><label for="tk-f-project">' + CHU.duAn + ' <small style="font-weight:normal;color:var(--muted);">' + CHU.tuyChon + '</small></label><input type="hidden" id="tk-f-project" value="') + E(curProject || '') + '"><details class="uni-labelmenu tk-form-labelmenu" id="tk-form-project-details"><summary class="uni-labelbtn tk-form-labelbtn" id="tk-form-project-btn">' + formProjectSummaryHtml(curProject) + '</summary><div class="uni-labelmenu-pop tk-form-labelpop"><div class="uni-labelmenu-list">' + formProjectListHtml(curProject) + '</div><div class="uni-labelmenu-foot"><button type="button" class="uni-bar-manage" data-tk-open-projects><svg class="ico"><use href="#i-sliders"/></svg> ' + CHU.quanLyTenDuAn + '</button></div></div></details></div>' +
   '<div class="form-row">' +
   ('<label>' + CHU.nhanPhanLoai + ' <small style="font-weight:normal;color:var(--muted);">' + CHU.tuyChon + '</small></label>') +
   '<input type="hidden" id="tk-f-cat" value="' + E(t.category || '') + '">' +
   '<details class="uni-labelmenu tk-form-labelmenu" id="tk-form-tag-details">' +
   '<summary class="uni-labelbtn tk-form-labelbtn" id="tk-form-tag-btn">' +
   formTagSummaryHtml(t.category) +
   '</summary>' +
   '<div class="uni-labelmenu-pop tk-form-labelpop">' +
   ('<input type="text" class="uni-labelmenu-search" id="tk-form-tag-search" placeholder="' + CHU.timKiem + '" autocomplete="off">') +
   '<div class="uni-labelmenu-list" id="tk-form-tag-list">' +
   formTagListHtml(t.category) +
   '</div>' +
   '<div class="uni-labelmenu-foot">' +
   ('<button type="button" class="uni-bar-manage" data-tk-open-labels><svg class="ico"><use href="#i-sliders"/></svg> ' + CHU.quanLyNhanCongViec + '</button>') +
   '</div></div></details>' +
   '<div id="tk-cat-similar-hint" class="tk-cat-similar-hint hidden" style="display:none;"><!-- Ẩn gợi ý --></div>' +
   '</div>' +
   ('<div class="form-row"><label for="tk-f-pri">' + CHU.uuTien + '</label><input type="hidden" id="tk-f-pri" value="') + E(t.priority || 'thuong') + '"><details class="uni-labelmenu tk-form-labelmenu" id="tk-form-pri-details"><summary class="uni-labelbtn tk-form-labelbtn" id="tk-form-pri-btn">' + formPrioritySummaryHtml(t.priority) + '</summary><div class="uni-labelmenu-pop tk-form-labelpop"><div class="uni-labelmenu-list">' + formPriorityListHtml(t.priority) + '</div></div></details></div>' +
   ('<div class="form-row"><label for="tk-f-who">' + CHU.phuTrach2 + '</label><input type="hidden" id="tk-f-who" value="') + E(t.assignee || '') + '"><details class="uni-labelmenu tk-form-labelmenu" id="tk-form-who-details"><summary class="uni-labelbtn tk-form-labelbtn" id="tk-form-who-btn">' + formWhoSummaryHtml(t.assignee) + '</summary><div class="uni-labelmenu-pop tk-form-labelpop"><div class="uni-labelmenu-list">' + formWhoListHtml(t.assignee) + '</div></div></details></div>' +
   (t.id ? statusHtml : '') + '</div>' +
   '<div class="tk-team-roles-wrap' + (showTeamRoles ? '' : ' hidden') + '" id="tk-team-roles">' +
   '<div class="tk-team-roles-grid">' +
   ('<div class="form-row"><label for="tk-f-ai-do">' + CHU.aiLam2 + '</label><select id="tk-f-ai-do">') + aiSelectOptions(t.ai_do, S.aiLamNames) + '</select></div>' +
   ('<div class="form-row"><label for="tk-f-ai-review">' + CHU.aiRaSoat2 + ' <small class="tk-ai-same-warn') + (sameAi ? '' : ' hidden') + ('" id="tk-ai-same-warn">' + CHU.nenKhacAiLam + '</small></label><select id="tk-f-ai-review">') + aiSelectOptions(t.ai_review, S.aiRevNames) + '</select></div>' +
   '</div></div>' +
   '<div class="form-row' + (curStatus === 'cho_duyet' || t.question ? '' : ' hidden') + ('" id="tk-row-q"><label for="tk-f-q">' + CHU.cauHoiChoOwnerAiCan + '</label><textarea id="tk-f-q" rows="2" maxlength="1500" placeholder="' + CHU.cauHoiHoacDieuCanOwner + '">') + E(t.question || '') + '</textarea></div>' +
   (t.id && t.question ? ('<div class="form-row"><label for="tk-f-a">' + CHU.cauTraLoiCuaOwner + '</label><textarea id="tk-f-a" rows="3" maxlength="2000" placeholder="') + ((t.is_team || t.has_worktree) ? CHU.vietCauTraLoiLuuXong2 : CHU.vietCauTraLoiLuuXong) + '"></textarea></div>' : '') +
   (t.id ? '' : ('<details class="tk-extra"><summary>' + CHU.themChiTietNeuCan + '</summary>')) +
   ('<div class="form-row"><label for="tk-f-desc">' + CHU.moTa2 + '</label><textarea id="tk-f-desc" rows="2" maxlength="4000" placeholder="' + CHU.themChiTietNeuCan + '">') + E(t.description) + '</textarea></div>' +
   ('<div class="form-row"><label for="tk-f-goal">' + CHU.mucTieu2 + '</label><textarea id="tk-f-goal" rows="2" maxlength="2000" placeholder="' + CHU.ketQuaCanDatDuoc + '">') + E(t.goal) + '</textarea></div>' +
   (t.lite_sample ? (t.links || []).filter(l => /^\/api\/ai-read\?id=lite_demo_v1_[0-8]$/.test(l.target))
     .map(l => '<a target="_blank" rel="noopener" href="' + E(l.target) + '">' + E(l.label) + '</a>').join(' · ') : '') +
   ('<div class="form-row"><label for="tk-f-links">' + CHU.lienKetVaTepLienQuan + '</label><textarea id="tk-f-links" rows="2" placeholder="' + CHU.huongDanDuongDanDuAn + '">') + E(linkLines(t.links)) + '</textarea></div>' +
   ('<div class="form-row"><label>' + CHU.cacBuoc + '</label><div class="tk-steps" id="tk-steps">') + (t.steps.length ? t.steps.map(stepRow).join('') : '') + '</div><div class="helper tk-step-warn hidden" id="tk-step-warn">' + (t.id && t.status === 'dang_lam' && t.assignee ? E(t.assignee) + CHU.dangGiuViecNayDoiThu : CHU.giuNut9ChamBenTrai) + ('</div><div><button type="button" class="mini-btn" data-tk="step-add"><svg class="ico"><use href="#i-plus"/></svg> ' + CHU.themBuoc + '</button></div></div>') +
   (t.id ? '' : '</details>') +
   (t.id ? ('<div class="form-row"><div class="tk-handoff-tools"><label for="tk-f-hand">' + CHU.ghiChuBanGiao + ' <small class="helper">' + CHU.aiTuGhiKhiXongViec + '</small></label></div><textarea id="tk-f-hand" rows="10" maxlength="8000" readonly class="tk-f-hand-readonly" placeholder="') + E(HANDOFF_PLACEHOLDER) + '">' + E(t.handoff) + '</textarea></div>' : '') +
   (t.id ? ('<div class="form-row hidden" id="tk-oldhand-row"><details class="tk-oldhand"><summary id="tk-oldhand-sum">' + CHU.banGiaoTruocDay2 + '</summary><div id="tk-oldhand" class="tk-oldhand-list"></div></details></div>') : '') +
   (t.id ? ('<div class="form-row hidden" id="tk-git-row"><label>' + CHU.thayDoiCuaViecNay + '</label><div class="tk-gh-list" id="tk-git-card"></div></div>') : '') +
   (t.id ? ('<div class="form-row"><label>' + CHU.nhatKy + '</label><div class="tk-log" id="tk-log"><span class="helper scm-wait">' + CHU.dangTai + '</span></div></div>') : '') +
   '</div>' +
   '<div class="tk-actions"><button type="button" class="secondary hidden" id="tk-btn-cancel" data-tk="close">' + CHU.huy + '</button><button type="submit" class="primary hidden" id="tk-btn-submit">' + (t.id ? CHU.luu : CHU.themCongViec) + '</button></div>' +
   '</form></section>';
  m.classList.remove('hidden');
  window.updateLayoutMeasurements?.();
  autoResizeAll(m);
  setTimeout(() => autoResizeAll(m), 30);
  const form = $('#tk-form');
  form.addEventListener('submit', e => { e.preventDefault(); if (opts.readonly) return; saveDialog(); });
  const getFormSnapshot = () => {
   const steps = [...form.querySelectorAll('#tk-steps .tk-step')].map(r => ({
    t: (r.querySelector('textarea, input[type=text]')?.value || '').trim(),
    done: !!r.querySelector('input[type=checkbox]')?.checked
   })).filter(s => s.t);
   return JSON.stringify({
    title: (form.querySelector('#tk-f-title')?.value || '').trim(),
    project: (form.querySelector('#tk-f-project')?.value || '').trim(),
    cat: (form.querySelector('#tk-f-cat')?.value || '').trim(),
    pri: form.querySelector('#tk-f-pri')?.value || '',
    who: (form.querySelector('#tk-f-who')?.value || '').trim(),
    ai_do: (form.querySelector('#tk-f-ai-do')?.value || '').trim(),
    ai_rev: (form.querySelector('#tk-f-ai-review')?.value || '').trim(),
    st: form.querySelector('#tk-f-status')?.value || '',
    q: (form.querySelector('#tk-f-q')?.value || '').trim(),
    a: (form.querySelector('#tk-f-a')?.value || '').trim(),
    reopen: (form.querySelector('#tk-f-reopen')?.value || '').trim(),
    desc: (form.querySelector('#tk-f-desc')?.value || '').trim(),
    goal: (form.querySelector('#tk-f-goal')?.value || '').trim(),
    hand: (form.querySelector('#tk-f-hand')?.value || '').trim(),
    links: (form.querySelector('#tk-f-links')?.value || '').trim(),
    steps: steps
   });
  };
  let initSnap = t.id ? getFormSnapshot() : '';
  const checkDirty = () => {
   const btn = form.querySelector('#tk-btn-submit');
   if (!btn || opts.readonly) return;
   if (!t.id) {
    const hasContent = !!(
     (form.querySelector('#tk-f-title')?.value || '').trim() ||
     (form.querySelector('#tk-f-desc')?.value || '').trim() ||
     (form.querySelector('#tk-f-goal')?.value || '').trim() ||
     [...form.querySelectorAll('#tk-steps .tk-step')].some(r => (r.querySelector('textarea, input[type=text]')?.value || '').trim())
    );
    btn.classList.toggle('hidden', !hasContent);
    form.querySelector('#tk-btn-cancel')?.classList.toggle('hidden', !hasContent);      /* Hủy hiện cùng nút Lưu */
   } else {
    const curSnap = getFormSnapshot();
    btn.classList.toggle('hidden', curSnap === initSnap);
    form.querySelector('#tk-btn-cancel')?.classList.toggle('hidden', curSnap === initSnap);
   }
  };
  window.tkCheckDirty = checkDirty;
  window.tkResetDirtySnapshot = () => {
   initSnap = getFormSnapshot();
   const btn = form.querySelector('#tk-btn-submit');
   if (btn) btn.classList.add('hidden');
   form.querySelector('#tk-btn-cancel')?.classList.add('hidden');
  };
  window.tkSaveBeforeRun = async () => {
   if (!S.dialog || !S.dialog.id || !$('#tk-form')) return {ok: true};
   const title = ($('#tk-f-title')?.value || '').trim();
   if (!title) { say(CHU.canNhapTieuDe, true); return {ok: false}; }
   const body = {
    title,
    status: ($('#tk-f-status') ? $('#tk-f-status').value : 'cho_lam'),
    priority: ($('#tk-f-pri') ? $('#tk-f-pri').value : 'thuong'),
    project: ($('#tk-f-project') ? $('#tk-f-project').value.trim() : ''),
    category: ($('#tk-f-cat') ? $('#tk-f-cat').value.trim() : ''),
    assignee: ($('#tk-f-who') ? $('#tk-f-who').value.trim() : ''),
    ai_do: ($('#tk-f-ai-do') || {}).value || '',
    ai_review: ($('#tk-f-ai-review') || {}).value || '',
    description: ($('#tk-f-desc') ? $('#tk-f-desc').value : ''),
    goal: ($('#tk-f-goal') ? $('#tk-f-goal').value : ''),
    handoff: ($('#tk-f-hand') ? $('#tk-f-hand').value : ''),
    question: ($('#tk-f-q') || {}).value || '',
    steps: readSteps(),
    links: ($('#tk-f-links') ? $('#tk-f-links').value.split('\n').map(x => x.trim()).filter(Boolean) : []),
    actor: ACTOR
   };
   const reopenBox = $('#tk-f-reopen');
   if (reopenBox && reopenBox.value.trim()) {
    body.new_step = reopenBox.value.trim();
    reopenBox.value = '';
   }
   const ansBox = $('#tk-f-a');
   if (ansBox && ansBox.value.trim()) {
    body.answer = ansBox.value.trim();
    ansBox.value = '';
   }
   try {
    const res = await api('/api/tasks/' + S.dialog.id, {method: 'PUT', body: JSON.stringify(body)});
    if (res && res.task) {
     S.dialog.updated_at = res.task.updated_at;
    }
    window.tkResetDirtySnapshot();
    S.sig = '';
    await load(false);
    return {ok: true};
   } catch (err) {
    say(CHU.khongLuuDuocThayDoi + (err.message || ''), true);
    return {ok: false, error: err.message};
   }
  };
  form.addEventListener('input', e => {
   if (e.target && e.target.tagName === 'TEXTAREA') autoResize(e.target);
   checkDirty();
   scheduleSaveDraft();
  });
  form.addEventListener('change', () => { checkDirty(); scheduleSaveDraft(); });
  const extraDet = m.querySelector('details.tk-extra');
  if (extraDet) {
   extraDet.addEventListener('toggle', () => {
    if (extraDet.open) setTimeout(() => autoResizeAll(extraDet), 20);
   });
  }
  const stSel = $('#tk-f-status'), qRow = $('#tk-row-q');
  if (stSel && qRow) stSel.addEventListener('change', () => qRow.classList.toggle('hidden', stSel.value !== 'cho_duyet' && !$('#tk-f-q').value.trim()));
  const aiDoSel = $('#tk-f-ai-do'), aiRevSel = $('#tk-f-ai-review'), sameWarn = $('#tk-ai-same-warn');
  const syncAiSameWarn = () => {
   if (aiDoSel && aiRevSel && sameWarn) {
    const same = !!(aiDoSel.value && aiRevSel.value && aiDoSel.value.toLowerCase() === aiRevSel.value.toLowerCase());
    sameWarn.classList.toggle('hidden', !same);
   }
  };
  if (aiDoSel) aiDoSel.addEventListener('change', syncAiSameWarn);
  if (aiRevSel) aiRevSel.addEventListener('change', syncAiSameWarn);
  const whoSel = $('#tk-f-who'), teamBox = $('#tk-team-roles');
  const syncTeamBox = () => {
   if (!whoSel || !teamBox) return;
   const val = whoSel.value.trim().toLowerCase();
   const curSt = (stSel ? stSel.value : curStatus || '').trim();
   const isTeam = curSt !== 'xong' && (val === 'đội ai' || val === 'doi ai' || val === 'đội ai (tự chọn)');
   teamBox.classList.toggle('hidden', !isTeam);
  };
  if (whoSel) whoSel.addEventListener('change', syncTeamBox);
  if (stSel) stSel.addEventListener('change', syncTeamBox);
  setupFormCustomPickers(m);
  setupCombos(m);
  if (opts.readonly) {  // xem việc trong Thùng rác bằng đúng cửa sổ chi tiết, chỉ đọc
   form.closest('.modal').classList.add('tk-readonly');
   form.querySelectorAll('.tk-reopen-banner').forEach(r => r.remove());
   form.querySelectorAll('input, select, textarea').forEach(x => { x.disabled = true; });
   form.querySelectorAll('.tk-step-grip, .tk-step button, [data-tk="step-add"], [data-tk="hand-template"], [data-tk="hand-stopped"], .tk-combo-arrow, .tk-step-warn').forEach(x => { x.style.display = 'none'; });
   const roActs = form.querySelector('.tk-actions'); if (roActs) roActs.remove();   /* hộp xem chỉ đọc, không có nút ở chân hộp; chuyển, khôi phục, xóa nằm ở menu ba chấm của dòng */
   setTimeout(() => { const c = m.querySelector('[data-tk="close"]'); if (c) c.focus(); }, 40);
  }
  setupAssistant(m);
  setTimeout(() => { const f = opts.openAssistant ? $('#tk-assistant-input') : (opts.reopen ? $('#tk-f-reopen') : (opts.focusQuestion ? $('#tk-f-q') : (opts.focusHandoff ? $('#tk-f-hand') : $('#tk-f-title')))); if (f) f.focus(); }, 30);
  if (opts.focusHandoff && blankHandoff(t.handoff)) { $('#tk-f-hand').value = HANDOFF_TEMPLATE; }
  if (t.id) {
   const cCv = window.scmSwr?.get('cv_active');
   const cachedFull = (cCv && cCv.id === String(t.id) && cCv.task) ? cCv.task : null;
   if (Array.isArray(t.events)) {
    TK.renderTaskEvents?.(t);
   } else if (cachedFull && Array.isArray(cachedFull.events)) {
    TK.renderTaskEvents?.(cachedFull);
   }
   if (!opts.fromCache) {
    const toSave = Array.isArray(t.events) ? t : Object.assign({}, t, {
     events: (cachedFull && cachedFull.events) || [],
     old_handoffs: (cachedFull && cachedFull.old_handoffs) || []
    });
    window.scmSwr?.set('cv_active', {
     id: String(t.id),
     sig: JSON.stringify([t.updated_at, t.status, t.title, t.handoff, t.question, (t.steps || []).length, (toSave.events || []).length, (toSave.old_handoffs || []).length, t.archived, t.deleted]),
     task: toSave
    });
    loadLog(t.id);
   }
   ghCardLoad(t);
  }
  window.scmSnap?.schedule();
 }
 function setupAssistant(modalEl) {
  const assistInput = modalEl.querySelector('#tk-assistant-input');
  if (typeof window.enhanceSelectToDropdown === 'function') window.enhanceSelectToDropdown(modalEl.querySelector('#tk-assistant-agent'));   /* menu chung thay menu gốc của hệ điều hành */
  const assistBtn = modalEl.querySelector('#tk-btn-assistant-draft');
  const assistStopBtn = modalEl.querySelector('#tk-btn-assistant-stop');
  const assistStatus = modalEl.querySelector('#tk-assistant-status');
  const sensBanner = modalEl.querySelector('#tk-sensitive-banner');
  if (!assistBtn || !assistInput) return;

  const stopDraft = () => {
   if (window._tkDraftAbortCtrl) {
    try { window._tkDraftAbortCtrl.abort(); } catch (_) {}
    window._tkDraftAbortCtrl = null;
    if (assistStatus) {
     assistStatus.innerHTML = ('<svg class="ico"><use href="#i-square"/></svg> ' + CHU.daDungSoanTheTheoY);
     assistStatus.className = 'helper';
     assistStatus.classList.remove('hidden');
    }
   }
  };

  const doDraft = async () => {
   const prompt = assistInput.value.trim();
   if (!prompt) {
    if (assistStatus) { assistStatus.textContent = CHU.hayNhapMoTaCongViec; assistStatus.className = 'helper tk-err'; assistStatus.classList.remove('hidden'); }
    assistInput.focus();
    return;
   }
   window._tkDraftAbortCtrl = new AbortController();
   assistBtn.disabled = true;
   assistBtn.classList.add('hidden');
   if (assistStopBtn) {
    assistStopBtn.classList.remove('hidden');
    assistStopBtn.disabled = false;
   }
   assistInput.disabled = true;
   const assistAgentSel = modalEl.querySelector('#tk-assistant-agent');
   if (assistAgentSel) assistAgentSel.disabled = true;
   if (assistStatus) {
    assistStatus.innerHTML = ('<svg class="ico tk-hg tk-hg-spin" aria-hidden="true"><use href="#i-hourglass"></use></svg> ' + CHU.dangNhoAiSoanTheDoc);
    assistStatus.className = 'helper';
    assistStatus.classList.remove('hidden');
   }
   try {
    const chosenAgent = (modalEl.querySelector('#tk-assistant-agent')?.value || localStorage.getItem('tk_assistant_agent') || 'codex').trim().toLowerCase();
    try { localStorage.setItem('tk_assistant_agent', chosenAgent); } catch (e) {}
    const cat = (modalEl.querySelector('#tk-f-cat') ? modalEl.querySelector('#tk-f-cat').value.trim() : '') || BRAND.CORE;
    const res = await api('/api/agent/assistant/draft', {
     method: 'POST',
     body: JSON.stringify({prompt, category: cat, agent: chosenAgent}),
     signal: window._tkDraftAbortCtrl.signal
    });
    const draft = res.draft;
    if (draft) {
     if (draft.title && modalEl.querySelector('#tk-f-title')) modalEl.querySelector('#tk-f-title').value = draft.title;
     if (draft.goal && modalEl.querySelector('#tk-f-goal')) modalEl.querySelector('#tk-f-goal').value = draft.goal;
     if (draft.category && modalEl.querySelector('#tk-f-cat')) {
      modalEl.querySelector('#tk-f-cat').value = draft.category;
      const tagBtn = modalEl.querySelector('#tk-form-tag-btn');
      if (tagBtn) tagBtn.innerHTML = formTagSummaryHtml(draft.category);
      window.tkSyncTagLockByProject?.(true);
     }
     /* không tự chọn Phụ trách theo gợi ý của AI; giữ mặc định như tạo tay (Chưa ai nhận), Chủ sở hữu chọn tùy ý */
     if (Array.isArray(draft.steps) && draft.steps.length) {
      const stepsWrap = modalEl.querySelector('#tk-steps');
      if (stepsWrap) {
       stepsWrap.innerHTML = draft.steps.map(s => stepRow({t: s, done: false})).join('');
      }
     }
     if (draft.is_sensitive && sensBanner) {
      sensBanner.innerHTML = ('<strong><svg class="ico" style="color:var(--amber)"><use href="#i-alert"/></svg> ' + CHU.viecNhayCamCanRaSoat + '</strong> ') + E((draft.sensitive_reasons || []).join(', ') || CHU.chamVungNhayCam) + CHU.hayKiemTraKyCacBuoc;
      sensBanner.classList.remove('hidden');
     } else if (sensBanner) {
      sensBanner.classList.add('hidden');
     }
     const extraDetails = modalEl.querySelector('details.tk-extra');
     if (extraDetails) extraDetails.open = true;
     autoResizeAll(modalEl);
     setTimeout(() => autoResizeAll(modalEl), 30);
     if (assistStatus) {
      assistStatus.textContent = CHU.daSoanXongBanNhapOwner;
      assistStatus.className = 'helper tk-ok';
     }
     window.tkCheckDirty?.();
     saveTaskDraft();
    }
   } catch (err) {
    if (err && (err.name === 'AbortError' || String(err.message || '').includes('aborted') || !window._tkDraftAbortCtrl)) {
     if (assistStatus) {
      assistStatus.innerHTML = ('<svg class="ico"><use href="#i-square"/></svg> ' + CHU.daDungSoanTheTheoY);
      assistStatus.className = 'helper';
      assistStatus.classList.remove('hidden');
     }
    } else {
     if (assistStatus) {
      assistStatus.innerHTML = '<svg class="ico" style="color:var(--amber)"><use href="#i-alert"/></svg> ' + E(err.message || CHU.loiKhiSoanThe);
      assistStatus.className = 'helper tk-err';
     }
    }
   } finally {
    window._tkDraftAbortCtrl = null;
    assistBtn.disabled = false;
    assistBtn.classList.remove('hidden');
    if (assistStopBtn) {
     assistStopBtn.classList.add('hidden');
     assistStopBtn.disabled = true;
    }
    assistInput.disabled = false;
    if (assistAgentSel) assistAgentSel.disabled = false;
   }
  };
  assistBtn.addEventListener('click', doDraft);
  if (assistStopBtn) assistStopBtn.addEventListener('click', stopDraft);
  assistInput.addEventListener('keydown', e => { if (e.isComposing || e.keyCode === 229) return; if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); doDraft(); } });
 }
 function setupCombos(modalEl) {
  const closeAll = except => modalEl.querySelectorAll('.tk-combo-menu').forEach(el => { if (el !== except) el.classList.add('hidden'); });
  ['cat'].forEach(kind => {
   const wrap = modalEl.querySelector('[data-combo="' + kind + '"]'); if (!wrap) return;
   const inp = wrap.querySelector('input'), arrow = wrap.querySelector('.tk-combo-arrow'), menu = wrap.querySelector('.tk-combo-menu');
   const hintEl = modalEl.querySelector('#tk-cat-similar-hint');
   const checkSimilar = () => {
    if (!hintEl) return;
    const val = inp.value.trim();
    if (val.length >= 2) {
     const fv = foldVi(val);
     const all = getComboList('cat');
     const match = all.find(c => {
      const fc = foldVi(c);
      return fc === fv && c !== val;
     }) || all.find(c => {
      const fc = foldVi(c);
      return fc.startsWith(fv) && fc !== fv;
     });
     if (match && match.toLowerCase() !== val.toLowerCase()) {
      hintEl.innerHTML = ('<span class="hint-txt"><svg class="ico"><use href="#i-lightbulb"/></svg> ' + CHU.giongNhan + '</span> <button type="button" class="mini-btn tk-cat-match-btn" data-cat="') + E(match) + ('" title="' + CHU.bamDeDungNhanNay + '">') + E(match) + '</button>';
      hintEl.classList.remove('hidden');
      const btn = hintEl.querySelector('.tk-cat-match-btn');
      if (btn) {
       btn.onclick = () => {
        inp.value = match;
        hintEl.classList.add('hidden');
        menu.classList.add('hidden');
        inp.dispatchEvent(new Event('change', {bubbles: true}));
        checkDirty();
       };
      }
     } else {
      hintEl.classList.add('hidden');
     }
    } else {
     hintEl.classList.add('hidden');
    }
   };
   const paint = (filterByInput = false) => {
    const all = getComboList(kind);
    const q = filterByInput ? inp.value.trim().toLowerCase() : '';
    const list = q ? all.filter(x => x.toLowerCase().includes(q)) : all;
    let itemsHtml = '';
    if (kind === 'cat' && (!q || CHU.khongPhanLoai.includes(q) || CHU.chuaPhanLoai.includes(q) || CHU.chuaGanNhan.includes(q))) {
     itemsHtml += ('<div class="tk-combo-item tk-combo-item-none"><button type="button" class="tk-combo-pick" data-combo-val="" style="color:var(--muted);font-style:italic;">' + CHU.khongGanNhan2 + '</button></div>');
    }
    const rawTags = (Array.isArray(S.tags) && S.tags.length) ? S.tags : [];
    itemsHtml += list.map(v => {
     const tagObj = rawTags.find(t => foldVi(t.name) === foldVi(v));
     const dotColor = tagObj ? tagObj.color : 'var(--accent)';
     return '<div class="tk-combo-item"><i class="tk-combo-tag-dot" style="background:' + E(dotColor) + ';"></i><button type="button" class="tk-combo-pick" data-combo-val="' + E(v) + '">' + E(v) + '</button><button type="button" class="tk-combo-del" data-combo-del="' + E(v) + CHU.titleAnGoiYNayAria + E(v) + '"><svg class="ico"><use href="#i-x"/></svg></button></div>';
    }).join('');
    if (kind === 'cat') {
     itemsHtml += ('<div class="tk-combo-foot"><button type="button" class="mini-btn tk-btn-combo-manage" data-tk-modal-manage-tags><svg class="ico"><use href="#i-sliders"/></svg> ' + CHU.quanLyNhan2 + '</button></div>');
    }
    menu.innerHTML = itemsHtml || ('<div class="tk-combo-empty">' + CHU.goTenNhanMoiLuuLa + '</div>');
   };
   const open = (filterByInput = false) => { closeAll(menu); paint(filterByInput); menu.classList.remove('hidden'); };
   inp.addEventListener('focus', () => { open(false); checkSimilar(); });
   inp.addEventListener('click', () => { open(false); checkSimilar(); });
   inp.addEventListener('input', e => { if (e.isTrusted) open(true); checkSimilar(); });
   arrow.addEventListener('click', e => {
    e.preventDefault(); e.stopPropagation();
    if (!menu.classList.contains('hidden')) { menu.classList.add('hidden'); }
    else { inp.focus(); open(false); }
   });
   menu.addEventListener('mousedown', e => e.preventDefault()); // giữ focus trên input khi bấm menu
   menu.addEventListener('click', e => {
    e.stopPropagation();
    const manageBtn = e.target.closest('[data-tk-modal-manage-tags]');
    if (manageBtn) {
     openTaskLabelManager();
     menu.classList.add('hidden');
     return;
    }
    const del = e.target.closest('[data-combo-del]');
    if (del) {
     const val = del.dataset.comboDel;
     removeComboItem(kind, val);
     paint(false);
     say(CHU.daAnGoiY2 + val + '"');
     return;
    }
    const pick = e.target.closest('[data-combo-val]');
    if (pick) {
     inp.value = pick.dataset.comboVal !== undefined ? pick.dataset.comboVal : '';
     menu.classList.add('hidden');
     if (hintEl) hintEl.classList.add('hidden');
     inp.dispatchEvent(new Event('change', {bubbles: true}));
     checkDirty();
    }
   });
  });
  modalEl.addEventListener('click', e => {
   if (!e.target.closest('.tk-combo')) closeAll(null);
  });
 }
})();
