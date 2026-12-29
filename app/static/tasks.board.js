/* Công việc: tải dữ liệu, thẻ, kéo thả đổi trạng thái (tách từ tasks.js). Biến dùng chung: window.__TK */
(() => {
 'use strict';
 /*<chung>*/
 const TK = window.__TK; if (!TK || TK.__p1) return; TK.__p1 = true;
 const {$, E, say, S, agoCard, ago, ACTOR, STATUS, STATUS_NAME, STATUS_TRANSITIONS, TEAM_LABEL, whoLabel, foldVi, blankHandoff, api, oneLine,
  enhanceTaskFilters} = TK;
 function openDialog(...a) { return TK.openDialog.apply(this, a); }
 function formWhoListHtml(...a) { return TK.formWhoListHtml.apply(this, a); }
 function syncTaskTabs(...a) { return TK.syncTaskTabs.apply(this, a); }
 function renderSelBar(...a) { return TK.renderSelBar.apply(this, a); }
 function renderTrash(...a) { return TK.renderTrash.apply(this, a); }
 function renderTaskArchive(...a) { return TK.renderTaskArchive.apply(this, a); }
 function confirmBox(...a) { return TK.confirmBox.apply(this, a); }
 Object.assign(TK, {resetFilters, syncFilterInputs, projectOptions, whoOptions, refreshAiAct, aiHoldState, render, renderOverview, openTab, openTaskById, load, loadProjects, loadTagNames, matchProjectId, aiSelectOptions,
  assistantAgentOptions, refreshProjects, refreshCount, visibleTasks, projectChoices, renameAct, catOptions, moveTask});
 /*</chung>*/
 /* ---------- tải dữ liệu ---------- */
 function setCount(n) { const el = $('#nav-count-tasks'); if (el) window.scmSetCount ? window.scmSetCount(el, n, {unit: CHU.cvDonVi}) : (el.textContent = n); window.scmSaveNavCount?.('nav-count-tasks', n); }
 const STALE_MS = 4 * 3600 * 1000, OLD_MS = 7 * 24 * 3600 * 1000, SOFT_LIMIT = {dang_lam: 3, lam_do: 10, cho_duyet: 5}, WARN_TEXT = {dang_lam: CHU.nhieuViecDangLamNenXongBot, lam_do: CHU.nhieuViecLamDoNenXongBot, cho_duyet: CHU.nhieuViecChoDuyetNenDuyetBot};   /* số vàng báo khi vượt ngưỡng, khung chữ vàng chỉ khi vượt gấp đôi */
 /* hoạt động thật của AI (nhật ký phiên + System Flow) để thẻ AI giữ thủ công hiện đang làm hay quá hạn */
 S.aiAct = S.aiAct || {};
 const holdTruoc = mins => mins < 60 ? mins + ' ' + CHU.giuCvPhutTruoc : Math.floor(mins / 60) + ' ' + CHU.giuCvGioTruoc;   // 6 phút trước, 2 giờ trước
 const isAllStepsDone = t => {
  if (!t) return false;
  if (t.steps_all_done) return true;
  const st = Array.isArray(t.steps) ? t.steps : [];
  return st.length > 0 && st.every(s => s && s.done);
 };
 function isPrimaryManualCard(t, key) {
  const list = Array.isArray(S.tasks) ? S.tasks : [];
  const tUp = t.updated_at ? Date.parse(t.updated_at) : 0;
  for (let i = 0; i < list.length; i++) {
   const o = list[i];
   if (!o || o.id === t.id || o.status !== 'dang_lam' || o.archived || o.agent_running || o.is_team || o.ownership === 'doi_ai') continue;
   if (foldVi(String(o.assignee || '').trim()).replace(/[^a-z0-9]+/g, '') !== key) continue;
   if (isAllStepsDone(o)) continue;
   const oUp = o.updated_at ? Date.parse(o.updated_at) : 0;
   if (oUp > tUp || (oUp === tUp && Number(o.id) > Number(t.id))) return false;
  }
  return true;
 }
 function aiHoldState(t, actOverride) {
  if (!t || t.status !== 'dang_lam' || t.archived || t.agent_running || t.is_team || t.ownership === 'doi_ai') return null;
  const nm = String(t.assignee || '').trim();
  const key = foldVi(nm).replace(/[^a-z0-9]+/g, '');
  const actMap = actOverride || S.aiAct || {};
  if (!nm || !Object.prototype.hasOwnProperty.call(actMap, key)) return null;
  const act = actMap[key];
  const cardMs = t.updated_at ? Math.max(0, Date.now() - Date.parse(t.updated_at)) : Infinity;
  const hasAct = !!(act && act.age_sec != null);
  const actMs = hasAct ? Math.max(0, act.age_sec * 1000) : Infinity;
  const allDone = isAllStepsDone(t);
  const primary = !allDone && isPrimaryManualCard(t, key);
  /* chỉ xoay khi có tín hiệu lệnh thật (<90s) trên thẻ mới nhất chưa Chờ bàn giao; bỏ xoay miễn phí 10 phút */
  const live = primary && (hasAct ? actMs < 90000 : cardMs < 90000);
  const idleRefMs = (primary && hasAct) ? Math.min(cardMs, actMs) : cardMs;
  return {name: whoLabel(nm), live, mins: Math.max(1, Math.round(idleRefMs / 60000)), primary, allDone};
 }
 async function refreshAiAct() {
  try {
   const d = await api('/api/ai-activity');
   const before = JSON.stringify((S.tasks || []).filter(t => t.status === 'dang_lam').map(t => { const h = aiHoldState(t); return [t.id, h && h.live, h && h.mins]; }));
   S.aiAct = (d && d.ai) || {};
   window.scmSwr?.set('tasks_ai_act', S.aiAct);
   const after = JSON.stringify((S.tasks || []).filter(t => t.status === 'dang_lam').map(t => { const h = aiHoldState(t); return [t.id, h && h.live, h && h.mins]; }));
   if (before !== after && S.visible && !S.dialog && typeof render === 'function') render();
  } catch (e) { /* không có dữ liệu hoạt động thì thẻ giữ nguyên */ }
 }
 const isStale = t => t.status === 'dang_lam' && !t.archived && Date.now() - Date.parse(t.updated_at) > STALE_MS;
 const isOld = t => t.status === 'lam_do' && !t.archived && Date.now() - Date.parse(t.updated_at) > OLD_MS;
 function overviewRow(t) {
  const pill = t.archived ? CHU.luuTru : (STATUS_NAME[t.status] || t.status);
  const whoPrefix = (t.archived || t.status === 'xong') ? CHU.nguoiLam : t.status === 'cho_duyet' ? (t.question ? CHU.aiHoi : CHU.nguoiLam) : (t.status === 'lam_do' || t.status === 'cho_lam') ? 'giao cho' : CHU.dangGiu;
  return '<div class="recent-row" data-tk-open="' + t.id + '" tabindex="0" role="button"><div class="record-icon"><svg class="ico"><use href="#i-board"/></svg></div><div class="record-main"><strong>' + E(t.title) + '</strong><small>' +
   E([t.code, t.category, t.question ? CHU.hoi + oneLine(t.question, 60) : '', t.assignee ? whoPrefix + ': ' + whoLabel(t.assignee) : '', (t.archived || t.status === 'xong') ? (t.closed_label || '') : '', agoCard(t.updated_at), isStale(t) ? CHU.lauChuaCapNhat : isOld(t) ? CHU.lauChuaDong : ''].filter(Boolean).join(' · ')) + '</small></div><span class="status-pill">' + E(pill) + '</span></div>';
 }
 function renderOverview(tasksList, isFull = false) {
  const host = $('#tk-overview-list'); if (!host) return;
  if (tasksList && Array.isArray(tasksList)) {
   if (isFull || tasksList.some(t => t.archived)) {
    S.overviewTasks = tasksList.slice();
    S.overviewLoaded = true;
   } else {
    const prev = Array.isArray(S.overviewTasks) ? S.overviewTasks : (window.scmSwr?.get('ov_tasks_all') || []);
    const seen = new Set(tasksList.map(t => t.id));
    S.overviewTasks = tasksList.concat(prev.filter(t => t.archived && !seen.has(t.id)));
   }
  } else if (!S.overviewTasks) {
   const cachedAll = window.scmSwr?.get('ov_tasks_all');
   if (Array.isArray(cachedAll) && cachedAll.length) {
    S.overviewTasks = cachedAll.slice();
    S.overviewLoaded = true;
   } else if (S.tasks) {
    S.overviewTasks = S.tasks.slice();
   }
  }
  if (!S.loaded && !S.overviewLoaded) {
   window.scmRenderListLoading?.('#tk-overview-list', '#tk-overview-pager', CHU.dangTaiCongViec);
   return;
  }
  const all = (S.overviewTasks || []).sort((a, b) => (Date.parse(b.updated_at || b.created_at) || 0) - (Date.parse(a.updated_at || a.created_at) || 0) || (b.id || 0) - (a.id || 0));
  const size = 6;
  const visible = (typeof pageSlice === 'function') ? pageSlice('tk-overview', all, size) : all.slice(0, size);
  const nextOvHtml = all.length
   ? visible.map(overviewRow).join('')
   : ('<div class="tk-overview-empty">' + CHU.chuaCoCongViecNaoTrong + '</div>');
  if (!window.scmSwr || !window.scmSwr.sameDom(host, nextOvHtml)) host.innerHTML = nextOvHtml;
  if (typeof renderPager === 'function') {
   renderPager('tk-overview', '#tk-overview-pager', all.length, size, true);
  }
  window.scmRestoreContentScroll?.();
 }
 if (typeof pagerRenderers !== 'undefined') {
  pagerRenderers['tk-overview'] = () => renderOverview();
 }
 function applySummary(tasks) {
  S.overviewLoaded = true;
  const active = tasks.filter(t => !t.archived);
  const open = active.filter(t => t.status !== 'xong');
  setCount(open.length);
  renderOverview(tasks, tasks.some(t => t.archived));
 }
 async function openTaskById(id, opts = {}) {
  if (!id) return;
  const reqSeq = (S._cvReqSeq = (S._cvReqSeq || 0) + 1);
  try {
   const jobs = [api('/api/tasks/' + encodeURIComponent(id))];
   if (!S.projects || !S.projects.length) jobs.push(loadProjects());
   if (!S.tags || !S.tags.length) jobs.push(loadTagNames());
   const [d] = await Promise.all(jobs);
   if (reqSeq !== S._cvReqSeq) return;
   const t = d && d.task;
   if (!t) return;
   const dOpts = Object.assign(
    t.deleted ? {readonly: true} : t.archived ? {readonly: 'archive'} : {},
    opts
   );
   openDialog(t, dOpts);
  } catch (e) {}
 }
 function openTab(opts = {}) {
  if (opts.keepPage && opts.id) { openTaskById(opts.id); return; }
  S.view = 'board'; S._fv = 'board';   /* mở từ nơi khác không bị xóa bộ lọc vừa đặt */
  S.subview = 'board';
  if (opts.cat !== undefined) { resetFilters(); S.cat = opts.cat; }
  window.setPage('tasks');
  if (opts.id) openTaskById(opts.id);
 }
 async function load(quiet = false) {
  try {
   const req = api('/api/tasks?samples=1&archived=' + (S.archived ? 'all' : '0'));
   const d = await (!quiet ? (window.scmTopProgress?.wrap(req) || req) : req);
   S.error = '';
   applySummary(d.tasks);
   if (!quiet && !S.visible && typeof window.ovGreetRefresh === 'function') window.ovGreetRefresh();
   const sig = JSON.stringify([d.trash_count, d.archived_count, d.tasks.map(t => [t.id, t.updated_at, t.archived])]);
   const wasFromCache = S._fromCache;
   S._fromCache = false;
   S._apiLoadedOnce = true;
   if (quiet && S.loaded && sig === S.sig) return;
   const prevProjSig = JSON.stringify([S.projects || [], S.doiTen || []]);
   const prevTagSig = JSON.stringify(S.tags || []);
   await Promise.all([loadProjects(), loadTagNames()]);
   const projOrTagChanged = JSON.stringify([S.projects || [], S.doiTen || []]) !== prevProjSig || JSON.stringify(S.tags || []) !== prevTagSig;
   const skipRedraw = wasFromCache && S.loaded && sig === S.sig && !projOrTagChanged && S._renderedView === S.view && !!$('#tk-board')?.querySelector('.tk-col');
   S.tasks = d.tasks; S.counts = d.counts; S.categories = d.categories; S.trashCount = d.trash_count || 0; S.archivedCount = d.archived_count || 0; S.sig = sig; S.loaded = true; S.sel.forEach(id => { if (!S.tasks.some(t => t.id === id)) S.sel.delete(id); });
   if (!S.archived) {
    window.scmSwr?.set('tasks_main', {
     tasks: S.tasks, counts: S.counts, categories: S.categories,
     trashCount: S.trashCount, archivedCount: S.archivedCount,
     projects: S.projects || [], doiTen: S.doiTen || [], tags: S.tags || [], tagNames: S.tagNames || [], sig
    });
   }
   if (skipRedraw) { syncTaskTabs(); return; }
  } catch (e) {
   S._apiLoadedOnce = true;
   S.error = CHU.khongTaiDuocCongViec + e.message;
  }
  if (S.visible) render();
 }
 async function loadTagNames() {
  try {
   const d = await api('/api/task-tags');
   if (d && Array.isArray(d.tags)) {
    S.tags = d.tags;
    S.tagNames = d.tags.map(t => t.name);
    return;
   }
  } catch (e) {}
  S.tags = [];
  S.tagNames = [];
 }
 function whoSelectOptions(selectedVal) {
  const cur = String(selectedVal || '').trim();
  const curClean = (cur.toLowerCase() === 'đội ai (tự chọn)' || cur.toLowerCase() === 'doi ai (tu chon)' || foldVi(cur) === 'chu so huu') ? (foldVi(cur) === 'chu so huu' ? '' : 'Đội AI') : cur;   /* Chủ sở hữu không còn là phụ trách; việc cũ gán Chủ sở hữu hiện Chưa ai nhận */
  const actives = Array.isArray(S.aiActiveMembers) ? S.aiActiveMembers : [];
  const hiddens = S.aiHiddenMembers || [];

  let html = ('<option value="">' + CHU.chuaAiNhan2 + '</option>');
  html += '<option value="Đội AI"' + (curClean.toLowerCase() === 'đội ai' ? ' selected' : '') + '>' + E(TEAM_LABEL) + '</option>';

  actives.forEach(name => {
   if (name.toLowerCase() === 'đội ai' || name.toLowerCase() === 'chủ sở hữu') return;
   html += '<option value="' + E(name) + '"' + (name.toLowerCase() === curClean.toLowerCase() ? ' selected' : '') + '>' + E(name) + '</option>';
  });

  hiddens.forEach(name => {
   if (name.toLowerCase() === 'đội ai' || name.toLowerCase() === 'chủ sở hữu') return;
   html += '<option value="' + E(name) + '" class="tk-ai-hidden" style="color:var(--muted);opacity:0.6;"' + (name.toLowerCase() === curClean.toLowerCase() ? ' selected' : '') + '>' + E(name) + (' ' + CHU.daAn2 + '</option>');
  });

  const allKnown = ['đội ai', 'chủ sở hữu', ...actives.map(x => x.toLowerCase()), ...hiddens.map(x => x.toLowerCase())];
  if (curClean && !allKnown.includes(curClean.toLowerCase())) {
   html += '<option value="' + E(curClean) + '" selected>' + E(curClean) + '</option>';
  }
  return html;
 }
 function matchProjectId(category) {
  const c = String(category || '').trim().toLowerCase();
  if (!c) return BRAND.CORE_ID;
  const projs = Array.isArray(S.projects) && S.projects.length ? S.projects : [];
  const found = projs.find(p => !p.mat_thu_muc && (p.id.toLowerCase() === c || (p.ten || '').toLowerCase() === c || (c.includes('thu-nghiem') && p.id === 'thu-nghiem-doi-ai') || (c.includes('clean') && p.id === 'cleanyourtv')));
  return found ? found.id : '';
 }
 function aiSelectOptions(selectedVal, allowedList = null) {
  const cur = String(selectedVal || '').trim();
  let base = Array.isArray(S.aiMembers) ? S.aiMembers : [];
  if (Array.isArray(allowedList) && allowedList.length) {
   base = base.filter(n => allowedList.some(a => String(a).toLowerCase() === String(n).toLowerCase()));
  }
  const list = [...new Set([...base, ...(cur ? [cur] : [])])];
  return ('<option value="">' + CHU.chuaChon + '</option>') + list.map(n => '<option value="' + E(n) + '"' + (n.toLowerCase() === cur.toLowerCase() ? ' selected' : '') + '>' + E(n) + '</option>').join('');
 }
 const CLI_AGENTS = ['Codex', 'Antigravity', 'Claude'];
 function assistantAgentOptions(selectedVal) {
  let cur = String(selectedVal || localStorage.getItem('tk_assistant_agent') || 'Codex').trim().toLowerCase();
  const allowed = CLI_AGENTS.map(x => x.toLowerCase());
  if (!allowed.includes(cur)) cur = 'codex';
  let base = S.aiReady ? S.aiMembers.filter(n => allowed.includes(n.toLowerCase())) : CLI_AGENTS;
  const list = [...new Set(base)];
  return list.map(n => '<option value="' + E(n.toLowerCase()) + '"' + (n.toLowerCase() === cur ? ' selected' : '') + '>' + E(n) + '</option>').join('');
 }
 async function loadProjects() {
  try {
   const d = await api('/api/agent/projects');
   if (d && Array.isArray(d.projects)) S.projects = d.projects;
   S.doiTen = (d && Array.isArray(d.doi_ten)) ? d.doi_ten : [];
  } catch (e) {}
 }
 /* làm mới danh sách dự án rồi vẽ lại ô lọc và thanh đổi tên */
 async function refreshProjects() {
  await loadProjects();
  projectOptions(); renderRenameBar();
 }
 async function refreshCount() {
  try {
   const d = await api('/api/tasks?archived=0');
   applySummary(d.tasks);
  } catch (e) {}
 }

 /* ---------- vẽ bảng ---------- */
 function isMissingProject(pid) {
  const id = String(pid || '').trim().toLowerCase();
  if (!id) return false;
  const p = (S.projects || []).find(x => String(x.id || '').toLowerCase() === id);
  return !!(p && p.mat_thu_muc);
 }
 function taskProjectId(t) {
  let tProj = (t.project || '').trim().toLowerCase();
  if (!tProj) {
   const cat = (t.category || '').toLowerCase();
   const projs = S.projects || [];
   const matched = projs.find(p => !p.mat_thu_muc && (p.id.toLowerCase() === cat || (p.ten || '').toLowerCase() === cat || (cat.includes('thu-nghiem') && p.id === 'thu-nghiem-doi-ai') || (cat.includes('clean') && p.id === 'cleanyourtv')));
   tProj = matched ? matched.id : '';   /* không có dự án và nhãn không khớp dự án nào thì không thuộc dự án nào (trước đây mặc định S Core) */
  }
  if (isMissingProject(tProj)) return '';   /* dự án đã xóa thư mục tự động gom về Không thuộc dự án nào */
  return tProj;
 }
 function visibleTasks(src = S.tasks, opts = {}) {   /* opts.noTag = bỏ điều kiện nhãn (để đếm số việc của từng nhãn theo các bộ lọc còn lại) */
  const pass = t => {
   if (S.project) {
    const tp = taskProjectId(t);
    if (S.project === '__none__' ? tp !== '' : tp !== S.project.toLowerCase()) return false;
   }
   const hasTagFilter = S.catNone || (S.selectedTags && S.selectedTags.size > 0);
   if (opts.noTag) {
    /* không lọc theo nhãn */
   } else if (hasTagFilter) {
    const c = (t.category || '').trim();
    if (!c) {
     if (!S.catNone) return false;
    } else {
     if (!S.selectedTags || !S.selectedTags.has(foldVi(c))) return false;
    }
   } else if (S.cat) {
    if (S.cat === '__none__') {
     if ((t.category || '').trim()) return false;
    } else if (foldVi(t.category) !== foldVi(S.cat)) return false;
   }
   if (S.pri && (t.priority || 'thuong') !== S.pri) return false;
   if (S.who) {   /* Chủ sở hữu không phải phụ trách; lọc AI khớp cả người giữ, AI làm và AI rà soát */
    if (S.who === '__none__') {
     if (whoFKey(t.assignee) || whoFKey(t.ai_do)) return false;
    } else {
     const wk = whoFKey(S.who);
     if (whoFKey(t.assignee) !== wk && whoFKey(t.ai_do) !== wk && whoFKey(t.ai_review) !== wk) return false;
    }
   }
   return true;
  };
  return window.smartSearch(src, S.q.trim(), t => [t.code, t.title, t.description, t.goal, t.project, t.category, t.assignee, whoLabel(t.assignee), t.ai_do, t.ai_review, t.handoff, t.question, (t.steps || []).map(x => x.t).join(' ')].join(' '), pass);
 }
/* tên Chủ sở hữu không tính là phụ trách ở lọc (việc cũ gán Chủ sở hữu xem như chưa ai nhận) */
 const whoFKey = s => { const k = whoKey(s); return (k && foldVi(k) === 'chu so huu') ? '' : k; };
 const whoKey = s => String(s || '').replace(/[\u200B-\u200D\uFEFF]/g, ' ').replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s+/g, ' ').trim().toLowerCase();
 function whoOptions() {      /* danh sách phụ trách cố định = Chưa ai nhận, Đội AI, các AI đang hoạt động (không có Chủ sở hữu); tên AI cũ chỉ hiện khi chế độ đang xem còn việc của AI đó */
  const sel = $('#tk-who'); if (!sel) return;
  const clean = n => String(n || '').replace(/[\u200B-\u200D\uFEFF]/g, ' ').replace(/\s*\(.*?\)\s*/g, ' ').replace(/\s+/g, ' ').trim();
  const src = S.view === 'archive' ? (S.archList || []) : S.view === 'trash' ? (S.trashList || []) : S.tasks;
  const teamKey = whoFKey('Đội AI');
  const seen = new Map();
  const add = n => { const k = whoFKey(n); if (k && k !== teamKey && !seen.has(k)) seen.set(k, clean(n)); };
  (Array.isArray(S.aiActiveMembers) ? S.aiActiveMembers : []).forEach(add);
  const actives = new Set(seen.keys());
  const legacy = new Map();
  src.forEach(t => [t.assignee, t.ai_do, t.ai_review].forEach(n => { const k = whoFKey(n); if (k && k !== teamKey && !actives.has(k) && !legacy.has(k)) legacy.set(k, clean(n)); }));
  if (S.who && S.who !== '__none__') { const k = whoFKey(S.who); if (k && k !== teamKey && !actives.has(k) && !legacy.has(k)) legacy.set(k, clean(S.who)); }
  const byName = (a, b) => a.localeCompare(b, 'vi');
  const names = [...seen.values()].sort(byName).concat([...legacy.values()].sort(byName));
  const isSel = n => !!S.who && S.who !== '__none__' && whoFKey(n) === whoFKey(S.who);
  const html = ('<option value="">' + CHU.tatCaPhuTrach + '</option>') +
   ('<option value="__none__"' + (S.who === '__none__' ? ' selected' : '') + ('>' + CHU.chuaAiNhan2 + '</option>')) +
   ('<option value="Đội AI"' + (isSel('Đội AI') ? ' selected' : '') + '>' + E(TEAM_LABEL) + '</option>') +
   names.map(n => '<option value="' + E(n) + '"' + (isSel(n) ? ' selected' : '') + '>' + E(whoLabel(n)) + '</option>').join('');
  if (sel.dataset.sig !== html) { sel.dataset.sig = html; sel.innerHTML = html; }
  if (sel.value !== (S.who || '')) sel.value = S.who || '';
 }
 function projectOptions() {  /* ẩn hoàn toàn dự án mất thư mục; thẻ của dự án đó tự gom về Không thuộc dự án nào */
  const sel = $('#tk-project'); if (!sel) return;
  if (S.project && S.project !== '__none__' && isMissingProject(S.project)) S.project = '';
  const cur = String(S.project || '').toLowerCase();
  const list = projectChoices(cur);
  const html = ('<option value="">' + CHU.tatCaDuAn + '</option>') + ('<option value="__none__"' + (S.project === '__none__' ? ' selected' : '') + '>' + CHU.khongThuocDuAnNao + '</option>') + list.map(p => {
   const nhan = p.ten + (p.mat ? CHU.matThuMuc : '');   /* bỏ số thẻ mở cạnh tên dự án */
   return '<option value="' + E(p.id) + '"' + (p.id.toLowerCase() === cur ? ' selected' : '') + (p.mat ? ' data-dim="1"' : '') + '>' + E(nhan) + '</option>';
  }).join('');
  if (sel.dataset.sig === html) return;
  sel.dataset.sig = html;
  sel.innerHTML = html;
  sel.value = S.project || '';
 }
 function projectChoices(cur) {
  const raw = Array.isArray(S.projects) && S.projects.length ? S.projects : [
   {id: BRAND.CORE_ID, ten: BRAND.CORE},
   {id: 'thu-nghiem-doi-ai', ten: 'Thu-Nghiem-Doi-AI'},
   {id: 'cleanyourtv', ten: 'CleanYourTV'}
  ];
  const dem = {};
  (S.tasks || []).forEach(t => { if (t.archived || t.status === 'xong') return; const k = taskProjectId(t); dem[k] = (dem[k] || 0) + 1; });
  cur = String(cur || '').toLowerCase();
  const seen = new Map();
  raw.forEach(p => {
   const pid = String(p.id || '').trim(); if (!pid) return;
   const mat = !!p.mat_thu_muc;
   if (mat) return;   /* dự án đã xóa thư mục tự ẩn khỏi mọi danh sách chọn */
   const n = dem[pid.toLowerCase()] || 0;
   const k = foldVi(String(p.ten || pid)).replace(/\s+/g, ' ').trim();
   const old = seen.get(k);
   if (old && !(old.mat && !mat)) return;
   seen.set(k, {id: pid, ten: String(p.ten || pid), mat, n});
  });
  return [...seen.values()].sort((a, b) => (a.id === BRAND.CORE_ID ? -1 : 0) - (b.id === BRAND.CORE_ID ? -1 : 0) || a.ten.localeCompare(b.ten, 'vi', {sensitivity: 'base'}));
 }
 /* thanh báo thư mục dự án đã đổi tên; chỉ Chủ sở hữu bấm mới cập nhật */
 function renderRenameBar() {
  const host = $('#tk-rename-bar'); if (!host) return;
  const ds = Array.isArray(S.doiTen) ? S.doiTen : [];
  host.classList.toggle('hidden', !ds.length);
  host.innerHTML = ds.map(d => ('<div class="tk-rename-row"><span>' + CHU.thuMucDaDoiTen + ' <b>') + E(d.ten_cu) + '</b> sang <b>' + E(d.ten_moi) + '</b></span>' +
   '<button type="button" class="mini-btn" data-tk="rename-ok" data-cu="' + E(d.id_cu) + '" data-moi="' + E(d.id_moi) + ('">' + CHU.capNhat2 + '</button>') +
   '<button type="button" class="mini-btn" data-tk="rename-skip" data-cu="' + E(d.id_cu) + '" data-moi="' + E(d.id_moi) + ('">' + CHU.boQua + '</button></div>')).join('');
 }
 async function renameAct(btn, ok) {
  const body = JSON.stringify({id_cu: btn.dataset.cu, id_moi: btn.dataset.moi});
  btn.disabled = true;
  try {
   await api('/api/agent/projects/' + (ok ? 'doi_ten' : 'bo_qua_doi_ten'), {method: 'POST', body});
   say(ok ? CHU.daCapNhatDuAn : CHU.daBoQua);
   if (ok && S.project === btn.dataset.moi) S.project = btn.dataset.cu;
   await refreshProjects();
   if (ok) await load(true);
   render();
  } catch (e) { btn.disabled = false; say(e.message, true); }
 }
 function catOptions() {      /* Bộ lọc Nhãn hệ thống đồng bộ với tệp (.md), kèm quản lý nhãn và màu sắc */
  const wrap = $('#tk-tag-wrap');
  const open = {}; let none = 0;
  const src = S.view === 'archive' ? (S.archList || []) : S.view === 'trash' ? (S.trashList || []) : S.tasks;
  /* số cạnh mỗi nhãn tính theo các bộ lọc còn lại (dự án, ưu tiên, phụ trách, tìm kiếm), chỉ bỏ điều kiện nhãn */
  visibleTasks(src, {noTag: true}).forEach(t => {
   if (S.view === 'board' && t.archived) return;
   const c = (t.category || '').trim();
   if (c) {
    const f = foldVi(c);
    open[f] = (open[f] || 0) + 1;
   } else {
    none++;
   }
  });

  const rawTags = (Array.isArray(S.tags) && S.tags.length) ? S.tags : [];
  const q = (S.tagQuery || '').toLowerCase().trim();
  const seenNames = new Set();

  const tagsList = [];
  rawTags.forEach(t => {
   const f = foldVi(t.name);
   if (seenNames.has(f)) return;
   seenNames.add(f);
   tagsList.push(t);
  });

  tagsList.sort((a, b) => {
   const ca = open[foldVi(a.name)] || 0, cb = open[foldVi(b.name)] || 0;
   if (ca !== cb) return cb - ca; // nhãn có việc đưa lên trước
   return a.name.localeCompare(b.name, 'vi');
  });

  if (!wrap) return;

  const filteredTags = q ? tagsList.filter(t => t.name.toLowerCase().includes(q) || foldVi(t.name).includes(foldVi(q))) : tagsList;
  const n = S.selectedTags.size + (S.catNone ? 1 : 0);

  const rowsHtml = [
   `<label class="uni-pop-row" style="--tag:var(--muted);"><input type="checkbox" data-tk-tag-none="1"${S.catNone ? ' checked' : ''}><i style="background:var(--muted);"></i><span>${CHU.khongGanNhanPhanLoai}</span><b>${none || 0}</b></label>`,
   ...filteredTags.map(t => {
    const count = open[foldVi(t.name)] || 0;
    const isChecked = S.selectedTags.has(foldVi(t.name));
    return `<label class="uni-pop-row" style="--tag:${E(t.color || '#8b5cf6')};"><input type="checkbox" data-tk-tag-name="${E(t.name)}"${isChecked ? ' checked' : ''}><i></i><span>${E(t.name)}</span><b>${count}</b></label>`;
   })
  ].join('');


  wrap.innerHTML = `
   <details class="uni-labelmenu"${S.tagMenuOpen ? ' open' : ''}>
    <summary class="uni-labelbtn${n ? ' on' : ''}">
     ${CHU.nhanPhanLoai}${n ? ` <span class="uni-count">${n}</span>` : ''}<span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>
    </summary>
    <div class="uni-labelmenu-pop">
     ${tagsList.length > (window.SCM_NGUONG_TIM_NHAN || 12) ? `<input type="text" class="uni-labelmenu-search" data-tk-tag-search placeholder="${window.liteLanguage.select("Tìm kiếm","Search")}" value="${E(S.tagQuery || '')}" autocomplete="off">` : ''}
     <div class="uni-labelmenu-list">
      ${rowsHtml || ('<small class="helper">' + CHU.khongTimThayNhanPhanLoaiNao + '</small>')}
     </div>
     <div class="uni-labelmenu-foot">
      ${n ? ('<button type="button" class="uni-bar-clear" data-tk-clear-tags>' + CHU.boLoc + '</button>') : '<span></span>'}
      <button type="button" class="uni-bar-manage" data-tk="open-labels"><svg class="ico"><use href="#i-sliders"/></svg> ${CHU.quanLyNhanCongViec}</button>
     </div>
    </div>
   </details>
  `;
 }
 function cardHtml(t) {
  const pct = t.steps_total ? Math.round(t.steps_done * 100 / t.steps_total) : 0;
  const pri = t.priority === 'cao' ? ('<span class="tk-pri tk-pri-high">' + CHU.uuTienCao + '</span>') : t.priority === 'thap' ? ('<span class="tk-pri tk-pri-low">' + CHU.uuTienThap + '</span>') : '';
  const showHand = ['lam_do', 'dang_lam', 'cho_duyet'].includes(t.status);
  const missing = t.status === 'lam_do' && t.handoff_blank;
  const hasRealQuestion = !!(t.question && (!t.system_notice || t.question !== t.system_notice));
  const isReviewReady = t.status === 'cho_duyet' && !hasRealQuestion;
  const revNoticeHtml = t.system_notice ? (('<div class="tk-system-notice"><b>' + CHU.luuY2 + '</b> ') + E(oneLine(t.system_notice, 220)) + '<div class="tk-notice-btns">' +
    (/rà soát|claude|review/i.test(t.system_notice) ? '<button type="button" class="mini-btn" data-tk="retry-review" data-id="' + t.id + '"><svg class="ico"><use href="#i-rotate-ccw"/></svg> ' + CHU.thuLaiRaSoat + '</button><button type="button" class="mini-btn" data-tk="skip-review" data-id="' + t.id + '">' + CHU.boQuaRaSoat + '</button>' : '<button type="button" class="mini-btn" data-tk="skip-review" data-id="' + t.id + ('">' + CHU.boQuaLuuY + '</button>')) +
  '</div></div>') : '';

  // Dự án (không chấm màu — phân biệt với Nhãn phân loại có chấm màu)
  const projObj = (S.projects || []).find(p => p.id === t.project);
  const projName = projObj ? (projObj.mat_thu_muc ? '' : projObj.ten) : (t.project || '');
  const showProj = !!(t.project && projName);
  const projPill = showProj ? ('<span class="tk-pill tk-pill-proj">' + CHU.duAn + ': ' + E(projName) + '</span>') : '';

  // Nhãn: tối đa 2, thừa hiện '+N', bỏ trùng với dự án
  let rawTags = [];
  if (Array.isArray(t.tags) && t.tags.length) {
   rawTags = t.tags.slice();
  } else if (t.category && typeof t.category === 'string') {
   rawTags = t.category.split(/[,;]+/).map(s => s.trim()).filter(Boolean);
  }
  if (showProj && projName) {
   rawTags = rawTags.filter(tag => foldVi(tag) !== foldVi(projName));
  }
  let tagsHtml = '';
  const visibleTags = rawTags.slice(0, 2);
  const overflowCount = rawTags.length - 2;
  visibleTags.forEach(tagName => {
   const tagObj = (Array.isArray(S.tags) ? S.tags : []).find(x => foldVi(x.name) === foldVi(tagName));
   const tagColor = tagObj ? tagObj.color : '#64748b';
   tagsHtml += '<span class="tk-pill tk-pill-tag" style="--tag:' + E(tagColor) + '"><i class="tk-tag-dot" style="background:' + E(tagColor) + ';"></i>' + E(tagName) + '</span>';
  });
  if (overflowCount > 0) {
   const moreNames = rawTags.slice(2).join(', ');
   tagsHtml += '<span class="tk-pill tk-pill-more" title="' + window.liteLanguage.select('Các nhãn khác: ','Other labels: ') + E(moreNames) + '">+' + overflowCount + '</span>';
  }

  // HÀNG B 'ai làm': [Đội AI] [Phụ trách: X] [AI làm: X] [AI rà soát: X] (Ẩn Thủ công; Phụ trách trùng AI làm thì gộp)
  const teamPill = (t.is_team || t.ownership === 'doi_ai') ? ('<span class="tk-pill tk-pill-team">') + E(TEAM_LABEL) + '</span>' : '';
  const sameActor = !!(t.assignee && t.ai_do && foldVi(t.assignee) === foldVi(t.ai_do));
  const whoPill = (t.assignee && !sameActor) ? ('<span class="tk-pill tk-who">' + CHU.phuTrach + ' ' + E(whoLabel(t.assignee)) + '</span>') : '';
  const aiDoPill = t.ai_do ? (('<span class="tk-pill tk-ai-do">' + CHU.aiLam + ' ') + E(t.ai_do) + '</span>') : '';
  const aiReviewPill = t.ai_review ? (('<span class="tk-pill tk-ai-review">' + CHU.aiRaSoat + ' ') + E(t.ai_review) + '</span>') : '';
  const whoContent = teamPill + whoPill + aiDoPill + aiReviewPill;

  // TOÀN BỘ VIÊN THUỐC THƯỜNG TRỰC THẺ KANBAN:
  // [Ưu tiên] [Dự án] [Nhãn tối đa 2, thừa '+N'] [Đội AI] [Phụ trách] [AI làm] [AI rà soát]
  // Chung MỘT khung duy nhất (.tk-meta) với flex-wrap dòng chảy tự nhiên: đủ chỗ tự dồn lên cùng hàng,
  // thiếu chỗ tự rớt xuống hàng sau căn trái. Phân biệt bằng màu và thứ tự cố định.
  // Các viên cảnh báo/tiến trình (.tk-row-notices, .tk-row-running) tách hàng riêng bên dưới
  // để vị trí các viên thường trực không bị nhảy khi có cảnh báo.
  const pillsContent = pri + projPill + tagsHtml + whoContent;
  const rowWhatHtml = pillsContent ? ('<div class="tk-meta">' + pillsContent + '</div>') : '';
  const rowWhoHtml = '';

  // HÀNG C: cảnh báo / lưu ý / tiến độ / bàn giao (nếu có)
  const holdSt = aiHoldState(t);   // thẻ AI giữ thủ công (khai báo trước isStale để tránh ReferenceError TDZ)
  let noticePills = '';
  if (t.archived) noticePills += ('<span class="tk-pill tk-arch">' + CHU.daLuuTru2 + '</span>');
  if (missing) noticePills += ('<span class="tk-pill tk-warn">' + CHU.thieuGhiChuBanGiao + '</span>');
  if (t.has_pending_review) noticePills += ('<span class="tk-pill tk-warn tk-pill-pending-review">' + CHU.coGoiYChoXuLy + '</span>');
  if (isStale(t) && !holdSt) noticePills += '<span class="tk-pill tk-warn">' + CHU.lauChuaCapNhatCoThe + '</span>';
  if (isOld(t)) noticePills += ('<span class="tk-pill tk-warn">' + CHU.lauChuaDongHon7Ngay + '</span>');
  if (t.steps_all_done && !['xong', 'cho_duyet'].includes(t.status)) noticePills += ('<span class="tk-pill tk-info">' + CHU.choBanGiao + '</span>');
  const rowNoticesHtml = noticePills ? ('<div class="tk-meta tk-row-notices">' + noticePills + '</div>') : '';
  const holdHtml = holdSt ? ('<div class="tk-row-running">' + (holdSt.live ? ('<span class="tk-pill tk-running-chip"><svg class="ico tk-hg tk-hg-spin" aria-hidden="true"><use href="#i-hourglass"></use></svg> ' + CHU.dangLam + '</span>') : ('<span class="tk-pill tk-warn tk-hold-idle">' + CHU.giuCv + ' ' + holdTruoc(holdSt.mins) + '</span>')) + '</div>') : '';
  const runningHtml = t.agent_running ? ('<div class="tk-row-running"><span class="tk-pill tk-running-chip"><svg class="ico tk-hg tk-hg-spin" aria-hidden="true"><use href="#i-hourglass"></use></svg> ' + (t.agent_running_mode === 'ra_soat' ? CHU.raSoatNgam : CHU.dangLamNgam) + '</span><button type="button" class="mini-btn tk-btn-stop" data-tk="quick-stop-agent" data-id="' + t.id + '"><svg class="ico"><use href="#i-square"/></svg> ' + CHU.dung + '</button></div>') : '';

  // KHỐI HÀNH ĐỘNG Ở CHÂN THẺ (bỏ viên '✓ Chờ Chủ sở hữu duyệt' lặp tên cột, chỉ còn các nút hành động xếp cùng 1 hàng)
  const reviewBoxHtml = isReviewReady ? ('<div class="tk-review-box"><div class="tk-card-quick-btns">' +
    (t.has_worktree ? '<button type="button" class="mini-btn tk-btn-apply" data-tk="quick-apply" data-id="' + t.id + '">' + CHU.apDung + '</button><button type="button" class="mini-btn tk-btn-discard" data-tk="quick-discard" data-id="' + t.id + '">' + CHU.bo + '</button>' : '') +
    '<button type="button" class="mini-btn tk-btn-approve" data-tk="quick-approve" data-id="' + t.id + '"><svg class="ico"><use href="#i-check"/></svg> ' + CHU.chotXong2 + '</button>' +
    '<button type="button" class="mini-btn tk-btn-reopen" data-tk="toggle-inline-reopen" data-id="' + t.id + '"><svg class="ico"><use href="#i-rotate-ccw"/></svg> ' + CHU.suaThem + '</button>' +
  '</div>' +
  '<div class="tk-inline-reopen hidden" id="tk-reopen-box-' + t.id + ('"><input type="text" maxlength="300" placeholder="' + CHU.ghiYeuCauSuaThem + '" data-id="') + t.id + '"><button type="button" class="mini-btn primary" data-tk="submit-inline-reopen" data-id="' + t.id + '">' + CHU.gui + '</button></div>' +
  '</div>') : '';

  // bỏ viên '✓ Đã hoàn tất' lặp tên cột, giữ chữ nhỏ 'Chủ sở hữu chốt xong' (không phải viên thuốc) và nút Sửa thêm
  const doneFootHtml = (t.status === 'xong') ? ('<div class="tk-done-foot">' + (t.closed_label ? '<span class="tk-closed-by' + (t.closed_pending ? ' tk-closed-wait' : '') + '">' + E(t.closed_label) + '</span>' : '') + (t.applied_commit ? '<button type="button" class="mini-btn" data-tk="quick-revert" data-id="' + t.id + '"><svg class="ico"><use href="#i-undo"/></svg> ' + CHU.hoanTac + '</button>' : '') + (t.closed_pending ? '<button type="button" class="mini-btn tk-btn-approve" data-tk="quick-confirm" data-id="' + t.id + '"><svg class="ico"><use href="#i-check"/></svg> ' + CHU.chotXong2 + '</button>' : '') + '<button type="button" class="mini-btn tk-btn-reopen" data-tk="quick-reopen" data-id="' + t.id + '"><svg class="ico"><use href="#i-rotate-ccw"/></svg> ' + CHU.suaThem + '</button></div>') : '';

  return '<div class="tk-card' + (t.archived ? ' tk-archived' : '') + (S.selectMode ? ' tk-selectable' : '') + (S.sel.has(t.id) ? ' tk-selected' : '') + '" draggable="' + (t.archived || S.selectMode || window.innerWidth <= 720 ? 'false' : 'true') + '" tabindex="0" role="button" data-id="' + t.id + '" aria-label="' + E(t.code + ': ' + t.title) + '">' +
  '<div class="tk-card-top">' + (S.selectMode ? '<span class="tk-pick" aria-hidden="true"></span>' : (t.archived ? '' : '<button type="button" class="tk-hover-pick" data-tk="card-pick" data-id="' + t.id + ('" title="' + CHU.chonCvNay + '" aria-label="' + CHU.chonCvNay + '"><span class="tk-pick" aria-hidden="true"></span></button>'))) + '<span>' + E(t.code) + '</span>' + (t.lite_sample ? '<span class="tk-pill tk-info">' + CHU.mau + '</span>' : '') + '<span class="tk-time">' + E(agoCard(t.updated_at)) + '</span></div>' +
  '<div class="tk-title">' + E(t.title) + '</div>' +
  rowWhatHtml +
  rowWhoHtml +
  (hasRealQuestion ? ('<div class="tk-ask"><b>' + CHU.canOwnerTraLoi + '</b> ') + E(oneLine(t.question, 200)) + '<div class="tk-card-quick-btns"><button type="button" class="mini-btn" data-tk="answered" data-id="' + t.id + '">' + CHU.daTraLoi + '</button></div></div>' : '') +
  revNoticeHtml +
  (t.waiting_turn ? '<div class="tk-waiting-box">' +
    ('<div class="tk-waiting-head"><span class="tk-pill tk-warn"><svg class="ico tk-hg" aria-hidden="true"><use href="#i-hourglass"></use></svg> ' + CHU.choLuot + '</span></div>') +
    '<div class="tk-waiting-reason">' + E(t.waiting_reason || '') + '</div>' +
    '<div class="tk-card-quick-btns tk-waiting-btns">' +
      '<button type="button" class="mini-btn" data-tk="quick-add-quota" data-id="' + t.id + '">' + CHU.choThemLuot + '</button>' +
      ((t.waiting_reason || '').includes('Claude: ngoài danh sách') ? '<button type="button" class="mini-btn" data-tk="quick-add-claude" data-id="' + t.id + '">' + CHU.themClaudeVaoDoi + '</button>' : '') +
    '</div>' +
  '</div>' : '') +
  runningHtml + holdHtml +
  rowNoticesHtml +
  (t.post_check_warning ? '<div class="tk-post-check-warning"><span><svg class="ico"><use href="#i-alert"/></svg> ' + E(t.post_check_warning) + '</span><button type="button" class="mini-btn" data-tk="quick-revert" data-id="' + t.id + '"><svg class="ico"><use href="#i-undo"/></svg> ' + CHU.hoanTac + '</button></div>' : '') +
  (t.steps_total ? '<div class="tk-prog" role="progressbar" aria-valuenow="' + pct + '" aria-valuemin="0" aria-valuemax="100"><i style="width:' + pct + '%"></i></div><div class="tk-prog-text">' + t.steps_done + '/' + t.steps_total + (' ' + CHU.buoc2 + '</div>') : '') +
  (showHand && !t.handoff_blank ? '<p class="tk-hand"><b>' + CHU.banGiao + '</b> ' + E(oneLine(t.handoff, 220)) + '</p>' : '') +
  reviewBoxHtml +
  doneFootHtml +
  '</div>';
 }
/* xóa mọi bộ lọc của tab Công việc (biến lọc là nguồn duy nhất, ô hiển thị đọc lại từ biến) */
 function resetFilters() {
  S.q = ''; S.project = ''; S.cat = ''; S.pri = ''; S.who = ''; S.catNone = false; S.tagQuery = '';
  if (S.selectedTags) S.selectedTags.clear();
  syncFilterInputs();
 }
 function syncFilterInputs() {
  const set = (id, v) => { const el = $(id); if (el && el.value !== v) el.value = v; };
  set('#tk-search', S.q); set('#tk-project', S.project); set('#tk-pri', S.pri); set('#tk-who', S.who);
 }
 function render() {
  const board = $('#tk-board'); if (!board) return;
  const err = $('#tk-error');
  err.classList.toggle('hidden', !S.error); err.textContent = S.error;
  /* mỗi chế độ (Kanban, Lưu trữ, Thùng rác) có bộ lọc riêng: đổi chế độ thì bắt đầu sạch */
  if (S._fv !== S.view) { if (S._fv !== undefined) resetFilters(); S._fv = S.view; }
  projectOptions(); renderRenameBar(); catOptions(); whoOptions(); enhanceTaskFilters(); syncFilterInputs();
  if (!S.loaded) return;
  S._renderedView = S.view;
  syncTaskTabs();
  const syncSubCount = (btn, countEl, n) => {
   const c = countEl || btn.querySelector('.tk-subview-count');
   if (!c) return;
   if (n > 0) { c.classList.remove('hidden'); window.scmSetCount ? window.scmSetCount(c, n, {unit: CHU.cvDonVi}) : (c.textContent = n); }
   else { c.classList.add('hidden'); c.textContent = ''; c.removeAttribute('title'); }
  };
  const tb = $('#tk-trash-btn'); if (tb) { syncSubCount(tb, $('#tk-trash-count'), S.trashCount || 0); tb.classList.toggle('tk-view-active', S.subview === 'board' && S.view === 'trash'); }
  const ab = $('#tk-arch-btn'); if (ab) { syncSubCount(ab, $('#tk-arch-count'), S.archivedCount || 0); ab.classList.toggle('tk-view-active', S.subview === 'board' && S.view === 'archive'); }
  const isBoard = S.view === 'board';
  const sBtn = $('#tk-select-btn'); if (sBtn) sBtn.classList.toggle('hidden', !isBoard);
  const aiBar = $('#ai-enter'); if (aiBar) aiBar.classList.toggle('hidden', !isBoard);
  if (!isBoard) {
   const wrap = $('#tk-board-wrap'); if (wrap) wrap.classList.remove('tk-ai-panel-open');
   const ae = $('#ai-edit'); if (ae && !ae.classList.contains('hidden')) { ae.classList.add('hidden'); const eb = $('#ai-edit-btn'); if (eb) { eb.classList.remove('is-open'); eb.setAttribute('aria-expanded', 'false'); eb.innerHTML = E(CHU.suaLoiNhac) + ' <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>'; } }
   const at = $('#ai-tech-box'); if (at && !at.classList.contains('hidden')) { at.classList.add('hidden'); const tb2 = $('[data-ai="toggle-tech"]'); if (tb2) { tb2.classList.remove('is-open'); tb2.setAttribute('aria-expanded', 'false'); tb2.innerHTML = E(CHU.chiTietKyThuat) + ' <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>'; } }
  }
  renderSelBar();
  const nm = $('#tk-nomatch'); if (nm) nm.classList.add('hidden');
  if (S.view === 'trash') return renderTrash();
  if (S.view === 'archive') return renderTaskArchive();
  const list = visibleTasks();
  if (nm) nm.classList.toggle('hidden', !(S.tasks.length && !list.length));
  const total = S.tasks.length;
  if (!total) {
   board.className = '';
   board._awmHtml = '';
   board.innerHTML = ('<div class="tk-empty"><h3>' + CHU.chuaCoCongViecNao + '</h3><p>' + CHU.ghiLaiViecDangLamHoac + '</p><button class="primary" type="button" data-tk="new"><svg class="ico"><use href="#i-plus"/></svg> ' + CHU.themCongViecDauTien + '</button></div>');
   return;
  }
  const qi = board.querySelector('.tk-quick input'); const keep = qi ? {v: qi.value, f: document.activeElement === qi} : null;
  const scrollMap = {};
  board.querySelectorAll('.tk-col').forEach(col => {
   const st = col.dataset.status;
   const wrap = col.querySelector('.tk-col-cards');
   if (st && wrap) {
    scrollMap[st] = {
     top: wrap.scrollTop,
     maxHeight: parseFloat(wrap.style.maxHeight) > 40 ? wrap.style.maxHeight : ''
    };
   }
  });
  const sc = document.querySelector('.content');
  const bootY = (window.__scmBoot && window.__scmBoot.scrollContent > 0 && (!sc || sc.scrollTop === 0)) ? window.__scmBoot.scrollContent : (sc ? sc.scrollTop : (window.scrollY || document.documentElement.scrollTop || 0));
  const winY = bootY;
  const winX = sc ? sc.scrollLeft : (window.scrollX || document.documentElement.scrollLeft || 0);
  const bootTk = (!board.children.length && window.__scmBoot && window.__scmBoot.tk) ? window.__scmBoot.tk : null;
  const boardScrollLeft = board.scrollLeft || (bootTk ? bootTk.l : 0) || 0;
  const classic = isClassicScrollbar();
  board.className = 'tk-board' + (classic ? ' tk-mouse-sb' : '');
  board._awmHtml = '';
  board.innerHTML = STATUS.map(([key, label, hint]) => {
   const all = list.filter(t => t.status === key);
   let items = all;
   if (key === 'xong') items = all.slice().sort((a, b) => (b.closed_at || b.updated_at).localeCompare(a.closed_at || a.updated_at));
   const lim = SOFT_LIMIT[key], over = !!lim && all.length > lim, overBig = !!lim && all.length > lim * 2;
   // ＋ Thêm CV mới…
   const quick = key === 'cho_lam' ? ('<div class="tk-quick-box"><div class="tk-quick"><button type="button" class="tk-quick-btn" data-tk="new"><svg class="ico"><use href="#i-plus"/></svg> ' + CHU.themCvMoi + '</button></div></div>') : '';
   const selN = S.selectMode ? all.filter(t => S.sel.has(t.id)).length : 0, pickSt = !selN ? 'none' : selN === all.length ? 'all' : 'part';
   const colPick = all.length ? '<button type="button" class="tk-col-pick tk-col-pick-' + pickSt + (S.selectMode ? '' : ' tk-col-hover') + '" data-tk="sel-col" data-col="' + key + '" aria-pressed="' + (pickSt === 'all' ? 'true' : pickSt === 'part' ? 'mixed' : 'false') + '" title="' + (pickSt === 'all' ? CHU.boChonCaCot2 : CHU.chonCaCot2) + '" aria-label="' + (pickSt === 'all' ? CHU.boChonCaCot : CHU.chonCaCot) + E(label) + '"><span class="tk-pick"></span></button>' : '';
   const savedH = (window.innerWidth > 720 && scrollMap[key] && scrollMap[key].maxHeight) ? ' style="max-height:' + scrollMap[key].maxHeight + '"' : '';
   const colCntMax = window.SCM_COUNT_MAX?.badge ?? 999;
   const colCntTxt = window.scmFormatCount ? window.scmFormatCount(all.length, colCntMax) : String(all.length);
   const colCntTip = over ? WARN_TEXT[key] : (all.length > colCntMax ? (all.length.toLocaleString(window.liteLanguage.locale) + CHU.cvDonVi) : '');
   return '<section class="tk-col' + (!items.length ? ' tk-col-empty' : '') + '" data-status="' + key + '" aria-label="' + E(label) + '">' +
    '<div class="tk-col-sticky"><div class="tk-col-head"><i></i><strong>' + E(label) + '</strong><span class="tk-count' + (over ? ' tk-count-warn' : '') + '"' + (colCntTip ? ' title="' + E(colCntTip) + '"' : '') + '>' + colCntTxt + '</span>' + colPick + '</div>' +
    '<div class="tk-col-sub">' + E(hint) + '</div>' + (overBig ? ('<div class="tk-col-alert">' + E(WARN_TEXT[key]) + '</div>') : '') + '</div>' +
    '<div class="tk-col-cards"' + savedH + '>' + quick + items.map(cardHtml).join('') + '</div>' +
    '<div class="tk-col-sb" aria-hidden="true" hidden><div class="tk-col-sb-thumb"></div></div>' +
    ('<div class="tk-col-foot"><div class="tk-drop-hint tk-drop-small">' + CHU.keoTheVaoDay + '</div></div></section>');
  }).join('');
  if (boardScrollLeft) board.scrollLeft = boardScrollLeft;
  board.querySelectorAll('.tk-col').forEach((col, ci) => {
   const st = col.dataset.status;
   const wrap = col.querySelector('.tk-col-cards');
   const topVal = window.innerWidth > 720 ? ((st && scrollMap[st] && scrollMap[st].top !== undefined) ? scrollMap[st].top : (bootTk && Array.isArray(bootTk.cols) ? bootTk.cols[ci] : undefined)) : 0;
   if (wrap && topVal > 0) wrap.scrollTop = topVal;
  });
  if (sc && winY > 0) sc.scrollTop = winY; else if (sc && winX > 0) sc.scrollLeft = winX;
  if (keep) { const ni = board.querySelector('.tk-quick input'); if (ni) { ni.value = keep.v; if (keep.f) ni.focus(); } }
  autoFitCols(scrollMap);
  window.scmRestoreTaskScrollsSync = () => {
   const b = $('#tk-board'), bt = window.__scmBoot?.tk;
   if (!b || !bt) return;
   if (bt.l > 0) b.scrollLeft = bt.l;
   if (window.innerWidth > 720 && Array.isArray(bt.cols)) b.querySelectorAll('.tk-col .tk-col-cards').forEach((el, i) => { if (bt.cols[i] > 0) el.scrollTop = bt.cols[i]; });
   if (window.innerWidth <= 720) window.scmSyncMobBoardHeight?.();
  };
  window.scmRestoreTaskScrollsSync();
  window.scmRestoreContentScrollSync?.();
  requestAnimationFrame(() => {
   autoFitCols(scrollMap);
   window.scmRestoreTaskScrollsSync();
   window.scmRestoreContentScrollSync?.();
   window.scmSnap?.schedule();
  });
 }
 window.tkAutoFitCols = () => { if (S.visible && S.view === 'board' && (!S.subview || S.subview === 'board')) autoFitCols(); };

 const isClassicScrollbar = () => (window.scmSb ? window.scmSb.isClassic() : false);
 const kanbanCardLimit = sc => (window.innerWidth >= 1760 && (!sc || sc.clientHeight >= 920) ? 3 : 2);
 function autoFitCols(savedScrolls = {}) {
  const board = $('#tk-board');
  if (!board || board.offsetParent === null || board.getBoundingClientRect().height <= 0) return;
  const isMob = window.innerWidth <= 720;
  const sc = document.querySelector('.content');
  const classic = !isMob && isClassicScrollbar();
  const limit = kanbanCardLimit(sc);
  board.classList.toggle('tk-mouse-sb', classic);
  board.classList.toggle('tk-hscroll', classic && board.scrollWidth > board.clientWidth + 1);
  const scRect = (!isMob && sc && sc.clientHeight > 0) ? sc.getBoundingClientRect() : null;
  const scPadB = scRect ? (parseFloat(getComputedStyle(sc).paddingBottom) || 20) : 0;
  const hscrollPad = board.classList.contains('tk-hscroll') ? 14 : 0;
  const scBottomLimit = scRect ? (sc.clientHeight - scPadB - hscrollPad) : 0;
  const cols = board.querySelectorAll('.tk-col');
  let tallestWithinLimit = 0;
  if (!isMob && scRect) {
   cols.forEach(col => {
    const cards = col.querySelectorAll('.tk-card');
    const wrap = col.querySelector('.tk-col-cards');
    if (wrap && cards.length > 0 && cards.length <= limit) {
     tallestWithinLimit = Math.max(tallestWithinLimit, wrap.scrollHeight);
    }
   });
  }
  cols.forEach(col => {
   if (!isMob) col.style.maxHeight = '';
   const cards = col.querySelectorAll('.tk-card');
   cards.forEach(c => {
    const wantDrag = !isMob && !c.classList.contains('tk-archived') && !S.selectMode;
    if (c.draggable !== wantDrag) c.draggable = wantDrag;
   });
   const cardsWrap = col.querySelector('.tk-col-cards');
   if (!cardsWrap) return;
   if (isMob) {
    cardsWrap.style.minHeight = '';
    cardsWrap.style.maxHeight = '';
    if (cardsWrap.scrollTop > 0) cardsWrap.scrollTop = 0;
    const sb = col.querySelector('.tk-col-sb');
    if (sb) { sb.classList.remove('active', 'show', 'drag'); sb.hidden = true; }
    return;
   }
   const st = col.dataset.status;
   const desiredScroll = (savedScrolls[st] && savedScrolls[st].top !== undefined)
     ? savedScrolls[st].top
     : cardsWrap.scrollTop;
   if (cards.length === 0) {
    cardsWrap.style.minHeight = '';
    cardsWrap.style.maxHeight = '';
   } else if (scRect) {
    const wrapRect = cardsWrap.getBoundingClientRect();
    const colRect = col.getBoundingClientRect();
    const belowWrap = Math.max(0, colRect.bottom - wrapRect.bottom);
    const wrapTopInSc = wrapRect.top - scRect.top + sc.scrollTop;
    const avail = Math.floor(scBottomLimit - wrapTopInSc - belowWrap);
    const targetH = Math.max(580, avail, tallestWithinLimit);
    cardsWrap.style.minHeight = targetH + 'px';
    cardsWrap.style.maxHeight = targetH + 'px';
   } else if (cards.length > limit) {
    cardsWrap.style.minHeight = '';
    const targetCard = cards[limit - 1];
    const wrapTop = cardsWrap.getBoundingClientRect().top;
    const cardRect = targetCard.getBoundingClientRect();
    const cardBottom = cardRect.bottom;
    const padB = parseFloat(getComputedStyle(cardsWrap).paddingBottom) || 4;
    if (cardRect.height > 0 && cardBottom > wrapTop) {
     const exactHeight = Math.ceil(cardBottom - wrapTop + cardsWrap.scrollTop + padB);
     if (exactHeight > 40) cardsWrap.style.maxHeight = exactHeight + 'px';
    }
   } else {
    cardsWrap.style.minHeight = '';
    cardsWrap.style.maxHeight = '';
   }
   if (desiredScroll > 0) cardsWrap.scrollTop = desiredScroll;
   if (window.scmSb) {
    const sb = col.querySelector('.tk-col-sb'), thumb = col.querySelector('.tk-col-sb-thumb');
    const sbOpts = {pad: 4, minH: 36, wake: true};
    window.scmSb.sync(cardsWrap, sb, thumb, sbOpts);
    window.scmSb.bind(cardsWrap, sb, thumb, sbOpts);
   }
  });
  if (isMob) window.scmSyncMobBoardHeight?.();
 }
 if (window.scmSb) window.scmSb.onChange(() => autoFitCols());
 window.addEventListener('resize', () => autoFitCols());
 if (window.ResizeObserver) {
  const _sc = document.querySelector('.content');
  if (_sc) new ResizeObserver(() => autoFitCols()).observe(_sc);
 }
 if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(() => autoFitCols());
 }

 /* ---------- đổi trạng thái bằng kéo thả ---------- */
 async function moveTask(id, status, opts = {}) {
  const t = S.tasks.find(x => x.id === Number(id));
  if (!t || t.archived || t.status === status) return false;
  const allowed = STATUS_TRANSITIONS[t.status] || [];
  if (!opts.force && !allowed.includes(status)) {
   say(CHU.khongTheChuyenTu + (STATUS_NAME[t.status] || t.status) + window.liteLanguage.select(' sang cột ',' to column ') + (STATUS_NAME[status] || status), true);
   return false;
  }
  if (t.status === 'xong' && status !== 'xong') {
   const targetName = STATUS_NAME[status] || status;
   const ask = t.code + CHU.chuyenSangCot + targetName + '.' + CHU.vanChuyen;
   const ok = typeof window.customConfirm === 'function'
    ? await window.customConfirm({icon: 'undo', title: CHU.moLaiViecDaXong, subtitle: ask, tone: 'neutral', confirmLabel: CHU.dongY})
    : await confirmBox(ask);
   if (!ok) { S.sig = ''; await load(false); return false; }
  }
  if (status === 'xong') {
   const why = [];
   if (t.status !== 'cho_duyet') why.push(t.code + CHU.viecDangOCot + (STATUS_NAME[t.status] || t.status) + '.');
   if (t.status === 'dang_lam' && t.assignee) why.push(whoLabel(t.assignee) + CHU.dangGiuViecNay);
   if (t.steps_total && t.steps_done < t.steps_total) why.push(CHU.con + (t.steps_total - t.steps_done) + '/' + t.steps_total + CHU.buocChuaTick);
   if (t.has_pending_review) why.push(CHU.conDeXuatRaSoatTu3);
   if (why.length && t.status === 'cho_duyet') why[0] = t.code + ': ' + why[0];   /* lý do đầu không nói về cột thì ghi mã CV ở đầu câu */
   if (why.length) {
    const isOnlyReview = (why.length === 1 && t.has_pending_review);
    const title = isOnlyReview ? CHU.conDeXuatRaSoatChua : CHU.chuyenViecSangXong;
    const sub = isOnlyReview
     ? CHU.coDeXuatRaSoatTu
     : (t.status === 'dang_lam' && t.assignee ? CHU.aiDangGiuViecNay : (t.steps_total && t.steps_done < t.steps_total ? CHU.viecNayConBuocChuaHoan : CHU.chuyenThangSangCotXong));
    const ask = isOnlyReview
     ? t.code + CHU.conDeXuatRaSoatTu2
     : why.map(x => /[.!?]$/.test(x) ? x : x + '.').join(' ') + CHU.vanChuyen;
    const confirmLabel = CHU.dongY;
    const ok = typeof window.customConfirm === 'function'
     ? await window.customConfirm({icon: isOnlyReview ? 'info' : 'warning', title, subtitle: ask, tone: 'neutral', confirmLabel})
     : await confirmBox(ask);
    if (!ok) { S.sig = ''; await load(false); return false; }
   }
  }
  if (status === 'cho_duyet' && !t.question && blankHandoff(t.handoff)) {
   say(CHU.choOwnerDuyetCanCauHoi);
   openDialog(t, {forceStatus: 'cho_duyet', focusQuestion: true});
   return false;
  }
  try {
   const d = await api('/api/tasks/' + t.id, {method: 'PUT', body: JSON.stringify({status, actor: ACTOR, if_updated_at: t.updated_at})});
   Object.assign(t, d.task);
   S.sig = '';
   await load(false);
   if (status === 'lam_do' && !d.task.handoff.trim()) {
    say(CHU.lamDoCanGhiChuBan);
    openDialog(d.task, {focusHandoff: true});
   }
   return true;
  } catch (e) {
   say(CHU.khongChuyenDuoc + e.message, true);
   load(false);
   return false;
  }
 }
})();
