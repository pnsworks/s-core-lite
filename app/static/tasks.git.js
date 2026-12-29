/* Công việc: lịch sử git (tách từ tasks.js). Biến dùng chung: window.__TK */
(() => {
 'use strict';
 /*<chung>*/
 const TK = window.__TK; if (!TK || TK.__p4) return; TK.__p4 = true;
 const {$, E, formatLocal, cleanIsoDatesInText, say, S, ago, ACTOR, whoLabel, foldVi, rememberComboItem, blankHandoff, api, oneLine, render, load,
  loadTagNames, visibleTasks, getDraftsList, saveDraftsList, saveTaskDraft, formTagSummaryHtml, formProjectSummaryHtml, formPrioritySummaryHtml,
  formWhoSummaryHtml, linkLines} = TK;
 function listAllHtml(...a) { return TK.listAllHtml.apply(this, a); }
 function rowPick(...a) { return TK.rowPick.apply(this, a); }
 Object.assign(TK, {renderTrash, renderTaskEvents, readSteps, saveDialog, loadLog, ghCardLoad, ghTabOpen, ghTabLoad, ghClose, ghOpen, ghToggleFile, closeDialog,
  archiveDialog, cvMsg, trashDialog, showTrash});
 /*</chung>*/
 /* ---------- xem lịch sử git ngay trong app (chỉ đọc, chọn kho S Core hoặc từng dự án) ---------- */
 const GH = {authors: new Set(), timer: 0, ready: false, pend: '', repo: BRAND.CORE_SLUG, repos: [BRAND.CORE_SLUG]};
 const ghDate = iso => { try { return formatLocal(iso); } catch (e) { return ''; } };
 const GH_ST = {A: CHU.them, M: CHU.sua, D: CHU.xoa, R: CHU.doiTen, C: CHU.chep, T: CHU.doiKieu, '?': CHU.moi};
 const ghAuthorLabel = author => author === 'AI-chua-khai-bao' ? CHU.aiChuaKhaiBao : author;
 function ghAuthorOptions() {
  return '<option value="">' + CHU.moiAi + '</option>' +
   [...GH.authors].sort().map(author => '<option value="' + E(author) + '">' + E(ghAuthorLabel(author)) + '</option>').join('');
 }
 function ghRow(c, stripCv, repoName, authorLabel = c.author) {
  const r = repoName || c._repo || GH.repo || BRAND.CORE_SLUG;
  const sub = stripCv && c.cv ? c.subject.replace(new RegExp('^' + c.cv + ':\\s*'), '') : c.subject;
  return '<button type="button" class="tk-gh-row" data-tk="gh-open" data-hash="' + E(c.hash) + '" data-repo="' + E(r) + '"><code>' + E(c.short) + '</code><span class="tk-gh-sub">' + E(sub) + '</span><span class="tk-gh-who">' + E(authorLabel) + '</span><time datetime="' + E(c.at) + '" title="' + E(ghDate(c.at)) + '">' + E(ago(c.at)) + ' · ' + c.file_count + (' ' + CHU.tep6 + '</time></button>');
 }
 function renderGitCardCommits(t, commits) {
  const row = $('#tk-git-row'), box = $('#tk-git-card');
  if (!row || !box || !S.dialog || String(S.dialog.id) !== String(t.id) || !commits || !commits.length) return;   // chưa có lần ghi nào mang mã CV này thì ẩn mục
  const nextHtml = commits.map(c => ghRow(c, true, c._repo)).join('');
  if (!window.scmSwr || !window.scmSwr.sameDom(box, nextHtml)) box.innerHTML = nextHtml;
  row.classList.remove('hidden');
 }
 async function ghCardLoad(t) {
  const cGit = window.scmSwr?.get('cv_git');
  if (cGit && cGit.id === String(t.id) && Array.isArray(cGit.commits) && cGit.commits.length) {
   renderGitCardCommits(t, cGit.commits);
  }
  try {
   const rInfo = await api('/api/tasks/git/repos').catch(() => ({repos: [BRAND.CORE_SLUG]}));
   const repos = Array.isArray(rInfo.repos) && rInfo.repos.length ? rInfo.repos : [BRAND.CORE_SLUG];
   const lists = await Promise.all(repos.map(r => api('/api/tasks/git/log?cv=' + encodeURIComponent(t.code) + '&limit=20&repo=' + encodeURIComponent(r)).then(d => (d.commits || []).map(c => Object.assign({}, c, {_repo: r}))).catch(() => [])));
   const commits = lists.flat();
   window.scmSwr?.set('cv_git', { id: String(t.id), commits });
   if (!commits.length) { const row = $('#tk-git-row'); if (row) row.classList.add('hidden'); return; }
   renderGitCardCommits(t, commits);
  } catch (e) { /* không có kho git hoặc lỗi đọc: im lặng, không làm phiền hộp thẻ */ }
 }
 async function ghTabOpen() {
  const wrap = $('#tk-git-wrap'); if (!wrap) return;
  if (!GH.ready) {
   wrap.innerHTML = ('<div class="toolbar"><div class="searchbox"><svg class="ico"><use href="#i-search"/></svg><input id="tk-gh-q" placeholder="' + CHU.timKiem + '" autocomplete="off"></div><select id="tk-gh-repo" aria-label="' + CHU.chonKhoGit + '"><option value="S Core">S Core</option></select><select id="tk-gh-ai" aria-label="' + CHU.locTheoAi + '"><option value="">' + CHU.moiAi + '</option></select></div>') +
    '<div id="tk-gh-info" class="helper tk-gh-info"></div><div id="tk-gh-pend" class="tk-gh-pend hidden"></div><div id="tk-gh-list" class="tk-gh-list"></div><div id="tk-gh-pager"></div>';
   $('#tk-gh-q').addEventListener('input', () => {
    clearTimeout(GH.timer);
    GH.timer = setTimeout(() => {
     if (typeof pagerState !== 'undefined') pagerState['tk-git'] = 1;
     ghTabLoad();
    }, 300);
   });
   $('#tk-gh-repo').addEventListener('change', () => {
    GH.repo = $('#tk-gh-repo').value || BRAND.CORE_SLUG;
    GH.authors.clear();
    const aiSel = $('#tk-gh-ai'); if (aiSel) aiSel.value = '';
    if (typeof pagerState !== 'undefined') pagerState['tk-git'] = 1;
    ghTabLoad();
   });
   $('#tk-gh-ai').addEventListener('change', () => {
    if (typeof pagerState !== 'undefined') pagerState['tk-git'] = 1;
    ghTabLoad();
   });
   if (typeof pagerRenderers !== 'undefined') pagerRenderers['tk-git'] = ghTabLoad;
   GH.ready = true;
  }
  const select = $('#tk-gh-repo');
  const result = await api('/api/tasks/git/repos').catch(() => null);
  if (!result || !result.repos.length) {
   select.replaceChildren();
   for (const id of ['tk-gh-pend','tk-gh-info','tk-gh-pager']) $('#'+id)?.replaceChildren();
   $('#tk-gh-list').textContent = result ? window.liteLanguage.select('Chưa có kho Git. Mở dự án Git trong thư mục projects của kho dữ liệu.','No Git repositories yet. Open a Git project in the projects folder in your workspace.') : CHU.khongDocDuocLichSu;
   return;
  }
  GH.repos = result.repos;
  select.replaceChildren(...GH.repos.map(name => new Option(name, name)));
  select.value = GH.repos.includes(GH.repo) ? GH.repo : GH.repos[0];
  ghTabLoad();
 }
 async function ghTabLoad() {
  const box = $('#tk-gh-list'), inf = $('#tk-gh-info'), pagerBox = $('#tk-gh-pager'); if (!box) return;
  if (GH.pend) {   /* mở từ mục Đội AI: chọn sẵn AI cần xem */
   GH.authors.add(GH.pend); const s0 = $('#tk-gh-ai');
   s0.innerHTML = ghAuthorOptions(); s0.value = GH.pend; GH.pend = ''; $('#tk-gh-q').value = '';
   if (typeof pagerState !== 'undefined') pagerState['tk-git'] = 1;
  }
  const rSel = $('#tk-gh-repo');
  const repo = (rSel && rSel.value) || GH.repo || BRAND.CORE_SLUG;
  GH.repo = repo;
  const raw = ($('#tk-gh-q').value || '').trim(), ai = $('#tk-gh-ai').value;
  const cv = /^cv-?\d+$/i.test(raw) ? 'CV-' + raw.replace(/\D/g, '') : '';
  const pageSize = 50;
  const curPage = (typeof pagerState !== 'undefined' && pagerState['tk-git']) ? pagerState['tk-git'] : 1;
  const offset = (curPage - 1) * pageSize;
  const rParam = '&repo=' + encodeURIComponent(repo);
  const qs = '?limit=' + pageSize + '&offset=' + offset + (cv ? '&cv=' + cv : (raw ? '&q=' + encodeURIComponent(raw) : '')) + (ai ? '&author=' + encodeURIComponent(ai) : '') + rParam;
  const isDefaultQuery = !raw && !ai && curPage === 1;
  const cacheKey = 'gh_tab_' + repo + (isDefaultQuery ? '' : '|' + qs);   /* nhớ cả trang và bộ lọc khác mặc định */
  const applyGh = (info, d, targetRepo, fromCache = false) => {
   if (!info.available) {
    box.innerHTML = ('<div class="helper">' + CHU.chuaCoKhoGitO + ' ') + E(targetRepo) + '.</div>';
    inf.textContent = '';
    if (pagerBox) pagerBox.replaceChildren();
    return;
   }
   inf.textContent = '';
   inf.classList.add('hidden');
   (d.commits || []).forEach(c => GH.authors.add(c.author));
   const sel = $('#tk-gh-ai'), cur = sel.value;
   const nextSelHtml = ghAuthorOptions();
   if (sel.innerHTML !== nextSelHtml) { sel.innerHTML = nextSelHtml; sel.value = cur; }
   const nextBoxHtml = (d.commits || []).length ? d.commits.map(c => ghRow(c, false, GH.repo, ghAuthorLabel(c.author))).join('') : ('<div class="helper">' + CHU.khongCoLanGhiNaoKhop + '</div>');
   if (!window.scmSwr || !window.scmSwr.sameDom(box, nextBoxHtml)) box.innerHTML = nextBoxHtml;
   if (!fromCache) ghPendLoad(info.pending, GH.repo); else ghPendPaintCached(info.pending, GH.repo);
   const totalMatches = typeof d.total === 'number' ? d.total : (d.commits || []).length;
   if (typeof renderPager === 'function' && pagerBox) {
    renderPager('tk-git', '#tk-gh-pager', totalMatches, pageSize, true);
    const pSmall = pagerBox.querySelector('.activity-pagination small.helper');
    if (pSmall) {
     const totalPages = Math.max(1, Math.ceil(totalMatches / pageSize));
     const first = (d.commits || []).length ? offset + 1 : 0;
     const last = (d.commits || []).length ? offset + d.commits.length : 0;
     pSmall.textContent = window.liteLanguage.pagePrefix + curPage + ' / ' + totalPages + ' · ' + (totalMatches ? (first + '–' + last) : '0') + ' / ' + totalMatches + CHU.lanGhi;
    }
   }
  };
  let hadCache = false;
  {
   const cGh = window.scmSwr?.get(cacheKey);
   if (cGh && cGh.info && cGh.d) {
    hadCache = true;
    if (Array.isArray(cGh.info.repos) && cGh.info.repos.length && rSel) {
     GH.repos = cGh.info.repos;
     rSel.innerHTML = cGh.info.repos.map(r => '<option value="' + E(r) + '">' + E(r) + '</option>').join('');
     rSel.value = cGh.info.repos.includes(repo) ? repo : cGh.info.repos[0];
    }
    applyGh(cGh.info, cGh.d, repo, true);
   }
  }
  if (!hadCache && !box.children.length) box.innerHTML = '<div class="loading">' + CHU.dangTai + '</div>';
  try {
   const req = Promise.all([api('/api/tasks/git/info?repo=' + encodeURIComponent(repo)), api('/api/tasks/git/log' + qs)]);
   const [info, d] = await (window.scmTopProgress?.wrap(req) || req);
   let targetRepo = repo;
   if (Array.isArray(info.repos) && info.repos.length && rSel) {
    GH.repos = info.repos;
    targetRepo = info.repos.includes(repo) ? repo : info.repos[0];
    const nextRepoHtml = info.repos.map(r => '<option value="' + E(r) + '">' + E(r) + '</option>').join('');
    if (rSel.innerHTML !== nextRepoHtml) rSel.innerHTML = nextRepoHtml;
    rSel.value = targetRepo;
    GH.repo = targetRepo;
   }
   window.scmSwr?.set(isDefaultQuery ? 'gh_tab_' + targetRepo : cacheKey, { info, d });
   applyGh(info, d, targetRepo, false);
   window.scmSnap?.schedule();
  } catch (e) {
   if (!hadCache) {
    box.innerHTML = ('<div class="helper">' + CHU.khongDocDuocLichSu + '</div>');
    if (pagerBox) pagerBox.replaceChildren();
   }
  }
 }
 function ghPendHtml(d) {
  return ('<details><summary>' + CHU.dangSuaChuaGhi) + d.files.length + (' ' + CHU.tep11 + '</summary>') + d.files.map(f => '<div class="tk-gh-pf"><span class="tk-gf-st st-' + (f.status === '?' ? 'A' : E(f.status)) + '">' + E(GH_ST[f.status] || f.status) + '</span><span class="tk-gf-path">' + E(f.path) + '</span></div>').join('') + '</details>';
 }
 function ghPendPaintCached(n, repo) {   /* vẽ ngay hộp tệp chưa ghi từ bản nhớ để F5 không bị nhảy */
  const p = $('#tk-gh-pend'); if (!p || !n) return;
  const c = window.scmSwr?.get('gh_pend_' + (repo || GH.repo || BRAND.CORE_SLUG));
  if (c && Array.isArray(c.files)) { p.innerHTML = ghPendHtml(c); p.classList.remove('hidden'); }
 }
 async function ghPendLoad(n, repo) {
  const p = $('#tk-gh-pend'); if (!p) return;
  if (!n) { p.classList.add('hidden'); p.replaceChildren(); return; }
  const r = repo || GH.repo || BRAND.CORE_SLUG;
  try {
   const d = await api('/api/tasks/git/pending?repo=' + encodeURIComponent(r));
   window.scmSwr?.set('gh_pend_' + r, d);
   p.innerHTML = ghPendHtml(d);
   p.classList.remove('hidden');
  } catch (e) { p.classList.add('hidden'); }
 }
 function ghEnsureViewer() {
  let v = $('#tk-gitv');
  if (!v) {
   v = document.createElement('div'); v.id = 'tk-gitv'; v.className = 'modal-backdrop tk-modal tk-gitv hidden';
   v.addEventListener('mousedown', e => { if (e.target === v) v.dataset.maybeClose = '1'; else delete v.dataset.maybeClose; });
   v.addEventListener('click', e => { if (e.target === v && v.dataset.maybeClose) ghClose(); });
  }
  document.body.appendChild(v);       // luôn nằm trên cùng, kể cả khi mở từ hộp thẻ
  return v;
 }
 function ghClose() { const v = $('#tk-gitv'); if (v) { v.classList.add('hidden'); v.replaceChildren(); } }
 async function ghOpen(hash, repoName, focusPath) {
  const r = repoName || GH.repo || BRAND.CORE_SLUG;
  const v = ghEnsureViewer();
  v.innerHTML = ('<section class="modal" role="dialog" aria-modal="true" aria-labelledby="tk-gitv-title"><div class="modal-head"><div><div class="eyebrow">' + window.liteLanguage.select('LẦN GHI','COMMIT') + '</div><h2 id="tk-gitv-title">' + CHU.dangTai + '</h2></div><button class="icon-btn" type="button" data-tk="gitv-close" aria-label="' + CHU.dong2 + '"><svg class="ico"><use href="#i-x"/></svg></button></div><div class="tk-gitv-body" id="tk-gitv-body"><span class="helper">' + CHU.dangTai + '</span></div></section>');
  v.classList.remove('hidden');
  try {
   const c = await api('/api/tasks/git/commit/' + encodeURIComponent(hash) + '?repo=' + encodeURIComponent(r));
   if (v.classList.contains('hidden')) return;
   $('#tk-gitv-title').textContent = c.subject;
   v.querySelector('.eyebrow').textContent = window.liteLanguage.select('LẦN GHI ','COMMIT ') + c.short + (r && r !== BRAND.CORE_SLUG ? ' · ' + r : '');
   $('#tk-gitv-body').innerHTML = '<div class="tk-gitv-meta"><b>' + E(c.author) + '</b> · ' + E(ghDate(c.at)) + ' · ' + c.file_count + (' ' + CHU.tep12 + ' <span class="tk-gf-num"><b class="add">+') + c.add + '</b> <b class="del">−' + c.del + '</b></span></div>' +
    (c.body ? '<pre class="tk-gitv-msg">' + E(c.body) + '</pre>' : '') +
    '<div class="tk-gitv-files">' + c.files.map(f => '<div class="tk-gf"><button type="button" class="tk-gf-head" data-tk="gf-toggle" data-hash="' + E(c.hash) + '" data-path="' + E(f.path) + '" data-repo="' + E(r) + '" aria-expanded="false"><span class="tk-gf-st st-' + E(f.status) + '">' + E(GH_ST[f.status] || f.status) + '</span><span class="tk-gf-path">' + E(f.path) + '</span><span class="tk-gf-num">' + (f.binary ? CHU.nhiPhan : '<b class="add">+' + f.add + '</b> <b class="del">−' + f.del + '</b>') + '</span></button><div class="tk-diff hidden"></div></div>').join('') + (c.file_count > c.files.length ? ('<div class="helper">' + CHU.chiHien + ' ') + c.files.length + (' ' + CHU.tepDau + '</div>') : '') + '</div>';
   if (focusPath) {
    const norm = String(focusPath).replace(/^\/+/, '');
    const heads = [...v.querySelectorAll('.tk-gf-head')];
    const target = heads.find(b => b.dataset.path === norm || b.dataset.path.endsWith('/' + norm) || norm.endsWith('/' + b.dataset.path));
    if (target) {
     await ghToggleFile(target);
     setTimeout(() => { try { target.scrollIntoView({block: 'nearest', behavior: 'smooth'}); } catch (_) {} }, 60);
     return;
    }
   }
   if (c.files.length === 1) { const first = v.querySelector('.tk-gf-head'); if (first) ghToggleFile(first); }   // chỉ một tệp thì mở luôn
  } catch (e) { const b = $('#tk-gitv-body'); if (b) b.innerHTML = ('<span class="helper">' + CHU.khongDocDuocLanGhiNay + '</span>'); }
 }
 window.tkOpenHistoryCommit = async (entry, skill) => {
  const h = entry || {};
  const sk = skill || {};
  const rawPath = String(sk.source_rel || sk.source_file || '').trim();
  const relPath = rawPath.replace(new RegExp('^.*/' + BRAND.CORE_SLUG + '/'), '').replace(/^\/+/, '');
  const baseName = relPath.split('/').pop() || '';
  const v = ghEnsureViewer();
  v.innerHTML = ('<section class="modal" role="dialog" aria-modal="true" aria-labelledby="tk-gitv-title"><div class="modal-head"><div><div class="eyebrow">' + window.liteLanguage.select('LẦN GHI','COMMIT') + '</div><h2 id="tk-gitv-title">' + CHU.dangTaiChiTietThayDoi + '</h2></div><button class="icon-btn" type="button" data-tk="gitv-close" aria-label="' + CHU.dong2 + '"><svg class="ico"><use href="#i-x"/></svg></button></div><div class="tk-gitv-body" id="tk-gitv-body"><span class="helper">' + CHU.dangTimBanGhiGitTuong + '</span></div></section>');
  v.classList.remove('hidden');
  try {
   const actStr = String(h.action || '').trim();
   const cvMatch = actStr.match(/CV-\d+/i);
   const reqs = [];
   if (baseName) reqs.push(api('/api/tasks/git/log?q=' + encodeURIComponent(baseName) + '&limit=100').catch(() => ({commits: []})));
   if (cvMatch) reqs.push(api('/api/tasks/git/log?cv=' + encodeURIComponent(cvMatch[0].toUpperCase()) + '&limit=50').catch(() => ({commits: []})));
   if (!reqs.length && actStr) reqs.push(api('/api/tasks/git/log?q=' + encodeURIComponent(actStr.slice(0, 48)) + '&limit=50').catch(() => ({commits: []})));
   const resList = await Promise.all(reqs);
   const seen = new Set();
   const commits = [];
   resList.forEach(d => (d && d.commits || []).forEach(c => { if (c && c.hash && !seen.has(c.hash)) { seen.add(c.hash); commits.push(c); } }));
   const targetMs = Date.parse(h.at || '');
   let best = null;
   if (!isNaN(targetMs)) {
    best = commits.find(c => Math.abs(Date.parse(c.at || '') - targetMs) <= 5000);
   }
   if (!best && actStr) {
    best = commits.find(c => String(c.subject || '').trim() === actStr);
   }
   if (!best && actStr) {
    best = commits.find(c => String(c.subject || '').toLowerCase().includes(actStr.toLowerCase()) || actStr.toLowerCase().includes(String(c.subject || '').toLowerCase()));
   }
   if (!best && !isNaN(targetMs)) {
    best = commits.find(c => Math.abs(Date.parse(c.at || '') - targetMs) <= 600000);
   }
   if (best && best.hash) {
    return ghOpen(best.hash, BRAND.CORE_SLUG, relPath);
   }
  } catch (_) {}
  if (v.classList.contains('hidden')) return;
  v.querySelector('.eyebrow').textContent = window.liteLanguage.select('CHI TIẾT LẦN SỬA','EDIT DETAILS');
  $('#tk-gitv-title').textContent = h.action || CHU.capNhatNoiDung;
  $('#tk-gitv-body').innerHTML = '<div class="tk-gitv-meta"><b>' + E(h.by || CHU.khongRo2) + '</b> · ' + E(ghDate(h.at) || h.at || '') + (relPath ? ' · <code>' + E(relPath) + '</code>' : '') + '</div>' +
   ('<pre class="tk-gitv-msg">' + CHU.noiDungGhiNhan + ' ') + E(h.action || CHU.suaQuaGiaoDien) + window.liteLanguage.select('\n(Lần sửa trực tiếp trên tệp, chưa gắn với mã commit Git riêng)</pre>','\n(Direct file edit without a separate Git commit)</pre>');
 };
 async function ghToggleFile(btn) {
  const box = btn.parentElement.querySelector('.tk-diff'); if (!box) return;
  const opening = box.classList.contains('hidden');
  btn.setAttribute('aria-expanded', opening ? 'true' : 'false');
  if (!opening) { box.classList.add('hidden'); return; }
  box.classList.remove('hidden');
  if (box.dataset.loaded) return;
  box.innerHTML = ('<span class="helper">' + CHU.dangTai + '</span>');
  const r = btn.dataset.repo || GH.repo || BRAND.CORE_SLUG;
  try {
   const d = await api('/api/tasks/git/diff/' + encodeURIComponent(btn.dataset.hash) + '?path=' + encodeURIComponent(btn.dataset.path) + '&repo=' + encodeURIComponent(r));
   box.dataset.loaded = '1';
   if (d.binary) { box.innerHTML = ('<span class="helper">' + CHU.tepNhiPhanKhongHienNoi + '</span>'); return; }
   box.innerHTML = d.diff.split('\n').map(l => '<span class="' + (l.startsWith('@@') ? 'd-hunk' : l.startsWith('+') ? 'd-add' : l.startsWith('-') ? 'd-del' : '') + '">' + E(l || ' ') + '</span>').join('') + (d.truncated ? ('<span class="d-hunk">' + CHU.daCatBotViQuaDai + '</span>') : '');
  } catch (e) { box.innerHTML = ('<span class="helper">' + CHU.khongDocDuocThayDoiCua + '</span>'); }
 }
 window.tkShowWho = name => {      // mục Đội AI mở bảng chỉ với việc được giao cho AI đó
  if (S.view !== 'board') { S.view = 'board'; S.sel.clear(); }
  S._fv = 'board';   /* chuyển sang bảng mà không bị xóa bộ lọc vừa đặt */
  TK.resetFilters(); S.who = String(name || '');
  const b = [...document.querySelectorAll('.tk-subview-btn')].find(x => x.dataset.tkSubview === 'board'); if (b) b.click();
  render();
 };
 window.tkOpenGitHistory = author => {      // mục Đội AI mở thẳng tab Lịch sử thay đổi, đã chọn sẵn AI
  GH.pend = String(author || '');
  const b = [...document.querySelectorAll('.tk-subview-btn')].find(x => x.dataset.tkSubview === 'git-history'); if (b) b.click();
 };
 document.addEventListener('keydown', e => {      // Esc đóng khung xem lịch sử trước (không đóng luôn hộp thẻ phía sau)
  const v = $('#tk-gitv');
  if (e.key === 'Escape' && v && !v.classList.contains('hidden')) { e.stopPropagation(); ghClose(); }
 }, true);

 function renderTaskEvents(task) {
  if (!task || !S.dialog || String(S.dialog.id) !== String(task.id)) return;
  const el = $('#tk-log'); if (!el) return;
  const ev = task.events || [];
  const oh = task.old_handoffs || [], ohRow = $('#tk-oldhand-row'), ohBox = $('#tk-oldhand'), ohSum = $('#tk-oldhand-sum');
  if (ohRow && ohBox) {
   ohRow.classList.toggle('hidden', !oh.length);
   if (ohSum) ohSum.textContent = CHU.banGiaoTruocDay + oh.length + ')';
   const nextOh = oh.map(o => '<div class="tk-oldhand-item"><time>' + E(formatLocal(o.at)) + '</time> · <b>' + E(o.actor) + '</b><pre>' + E(o.detail) + '</pre></div>').join('');
   if (!window.scmSwr || !window.scmSwr.sameDom(ohBox, nextOh)) ohBox.innerHTML = nextOh;
  }
  const nextLog = ev.length ? ev.map(e => '<div><time>' + E(formatLocal(e.at)) + '</time><span><b>' + E(window.liteLanguage.actorLabel(e.actor)) + '</b> · ' + E(window.liteLanguage.eventLabel(e.action)) + (e.detail ? ' — ' + E(oneLine(e.detail, 160)) : '') + '</span></div>').join('') : ('<span class="helper">' + CHU.chuaCoNhatKy + '</span>');
  if (!window.scmSwr || !window.scmSwr.sameDom(el, nextLog)) el.innerHTML = nextLog;
  window.scmSnap?.schedule();
 }
 async function loadLog(id) {
  try {
   const d = await api('/api/tasks/' + id);
   if (d && d.task && S.dialog && S.dialog.id === id) {
    S.dialog.updated_at = d.task.updated_at;
   }
   if (d && d.task) {
    window.scmSwr?.set('cv_active', {
     id: String(d.task.id),
     sig: JSON.stringify([d.task.updated_at, d.task.status, d.task.title, d.task.handoff, d.task.question, (d.task.steps || []).length, (d.task.events || []).length, (d.task.old_handoffs || []).length, d.task.archived, d.task.deleted]),
     task: d.task
    });
    renderTaskEvents(d.task);
   }
  } catch (e) { const el = $('#tk-log'); if (el && !el.children.length) el.textContent = CHU.khongTaiDuocNhatKy; }
 }
 function closeDialog(skipDraft, opts = {}) {
  S._cvReqSeq = (S._cvReqSeq || 0) + 1;
  const hadLoading = S._cvLoadingId;
  S._cvLoadingId = null;
  document.documentElement.classList.remove('boot-overlay');
  const closedId = S.dialog && S.dialog.id;
  if (TK._draftSaveTimer) {
   clearTimeout(TK._draftSaveTimer);
   TK._draftSaveTimer = null;
   if (!skipDraft && !(S.dialog && S.dialog.draftConsumed)) saveTaskDraft();
  }
  if (window._tkDraftAbortCtrl) {
   try { window._tkDraftAbortCtrl.abort(); } catch (_) {}
   window._tkDraftAbortCtrl = null;
  }
  const m = $('#tk-modal'); if (m) { m.classList.add('hidden'); m.replaceChildren(); }
  S.dialog = null;
  S.activeDraftId = null;
  window.tkCheckDirty = null;
  if (!(opts && opts.fromPop) && (closedId || hadLoading)) window.scmUrl?.clearParam('cv');
  if (!S.visible && closedId && typeof window.ovGreetRefresh === 'function') window.ovGreetRefresh();
  window.updateLayoutMeasurements?.();
  if (S.lastFocus && document.contains(S.lastFocus) && S.lastFocus.focus) S.lastFocus.focus();  // trả tiêu điểm về chỗ cũ
  return true;
 }
 // Kéo thả đổi thứ tự bước: dùng pointer để chạy được cả chuột và cảm ứng; Alt + mũi tên cho bàn phím
 function scrollParent(el) {
  for (let p = el.parentElement; p; p = p.parentElement) {
   const oy = getComputedStyle(p).overflowY;
   if ((oy === 'auto' || oy === 'scroll') && p.scrollHeight > p.clientHeight) return p;
  }
  return null;
 }
 function stepsDragInit() {
  const warnOn = () => { const w = document.getElementById('tk-step-warn'); if (w) w.classList.remove('hidden'); window.tkCheckDirty?.(); };
  // Đổi chỗ có hoạt ảnh: ghi vị trí cũ của các hàng khác, đổi DOM, rồi cho các hàng trượt từ vị trí cũ về vị trí mới
  const flip = (box, row, mutate) => {
   const rows = [...box.querySelectorAll('.tk-step')].filter(r => r !== row);
   const old = new Map(rows.map(r => [r, r.getBoundingClientRect().top]));
   mutate();
   rows.forEach(r => {
    const d = old.get(r) - r.getBoundingClientRect().top;
    if (!d) return;
    r.style.transition = 'none'; r.style.transform = 'translateY(' + d + 'px)';
    void r.offsetHeight;
    r.style.transition = 'transform .18s cubic-bezier(.2,.8,.2,1)'; r.style.transform = '';
   });
  };
  document.addEventListener('pointerdown', e => {
   const g = e.target.closest && e.target.closest('.tk-step-grip');
   if (!g || (e.pointerType === 'mouse' && e.button !== 0)) return;
   const row = g.closest('.tk-step'), box = row && row.parentElement;
   if (!row || !box) return;
   e.preventDefault();
   const sp = scrollParent(box);
   const grab = e.clientY - row.getBoundingClientRect().top;   // chỗ tay đang nắm trên hàng
   let lastY = e.clientY, lastScroll = sp ? sp.scrollTop : 0, gone = false;
   row.classList.add('tk-step-dragging'); box.classList.add('tk-steps-sorting'); warnOn();
   // đặt hàng nổi bám theo tay: tính từ vị trí tự nhiên của hàng trong luồng
   const follow = () => {
    row.style.transition = 'none'; row.style.transform = 'none';
    const natural = row.getBoundingClientRect().top;
    row.style.transform = 'translateY(' + (lastY - grab - natural) + 'px) scale(1.015)';
   };
   const step = () => {
    if (sp) {
     const bb = sp.getBoundingClientRect();
     if (lastY < bb.top + 44) sp.scrollTop -= Math.ceil((bb.top + 44 - lastY) / 3);
     else if (lastY > bb.bottom - 44) sp.scrollTop += Math.ceil((lastY - (bb.bottom - 44)) / 3);
    }
    const centre = lastY - grab + row.offsetHeight / 2;   // tâm của hàng nổi, theo toạ độ màn hình
    let before = null;
    for (const r of box.querySelectorAll('.tk-step')) {
     if (r === row) continue;
     const t = box.getBoundingClientRect().top + (r.offsetTop - box.offsetTop);   // vị trí tự nhiên, không tính hoạt ảnh đang chạy
     const nat = {height: r.offsetHeight};
     if (centre < t + nat.height / 2) { before = r; break; }
    }
    const cur = row.nextElementSibling;
    if ((before && cur !== before) || (!before && box.lastElementChild !== row)) {
     flip(box, row, () => { if (before) box.insertBefore(row, before); else box.appendChild(row); });
    }
    follow();
   };
   const move = ev => { lastY = ev.clientY; step(); };
   const tick = setInterval(() => { if (!gone) step(); }, 40);   // cuộn đều khi giữ tay gần mép
   const end = () => {
    gone = true; clearInterval(tick);
    document.removeEventListener('pointermove', move); document.removeEventListener('pointerup', end); document.removeEventListener('pointercancel', end);
    // thả: hàng trượt nhẹ về đúng ô của nó
    row.style.transition = 'transform .16s cubic-bezier(.2,.8,.2,1), box-shadow .16s'; row.style.transform = '';
    box.classList.remove('tk-steps-sorting');
    window.tkCheckDirty?.();   // thả xong mới biết thứ tự có đổi không: đổi thì hiện nút Lưu thay đổi, kéo lại như cũ thì ẩn
    setTimeout(() => { row.classList.remove('tk-step-dragging'); row.style.transition = ''; }, 170);
   };
   document.addEventListener('pointermove', move); document.addEventListener('pointerup', end); document.addEventListener('pointercancel', end);
   follow();
  });
  document.addEventListener('keydown', e => {
   const g = e.target.closest && e.target.closest('.tk-step-grip');
   if (!g || !e.altKey || (e.key !== 'ArrowUp' && e.key !== 'ArrowDown')) return;
   const row = g.closest('.tk-step'); if (!row) return;
   e.preventDefault();
   const other = e.key === 'ArrowUp' ? row.previousElementSibling : row.nextElementSibling;
   if (!other) return;
   flip(row.parentElement, row, () => { if (e.key === 'ArrowUp') row.parentElement.insertBefore(row, other); else row.parentElement.insertBefore(other, row); });
   warnOn(); g.focus();
  });
 }
 stepsDragInit();
 function readSteps() {
  return [...document.querySelectorAll('#tk-steps .tk-step')].map(r => ({t: (r.querySelector('textarea, input[type=text]')?.value || '').trim(), done: r.querySelector('input[type=checkbox]').checked})).filter(s => s.t);
 }
 async function saveDialog() {
  const title = $('#tk-f-title').value.trim();
  if (!title) { say(CHU.canNhapTieuDe, true); $('#tk-f-title').focus(); return; }
  const body = {
   title, status: ($('#tk-f-status') ? $('#tk-f-status').value : 'cho_lam'), priority: ($('#tk-f-pri') ? $('#tk-f-pri').value : 'thuong'),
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
  const yeuCauSua = reopenBox ? reopenBox.value.trim() : '';
  if (S.dialog && S.dialog.opts && S.dialog.opts.reopen && !yeuCauSua) {
   say(CHU.vuiLongNhapYeuCauSua, true);
   if (reopenBox) reopenBox.focus();
   return;
  }
  if (yeuCauSua) {
   const isTeamOrWt = S.dialog && (S.dialog.is_team || S.dialog.has_worktree);
   if (isTeamOrWt) {
    const who = whoLabel((S.dialog && S.dialog.assignee) || 'AI');
    const ok = typeof window.appConfirm === 'function' ? await window.appConfirm({icon: 'info', title: CHU.giaoAiLamViec, subtitle: who + CHU.lamLaiTheoYeuCauNay, tone: 'neutral', confirmLabel: CHU.dongY}) : false;
    if (!ok) return;
    body.new_step = yeuCauSua;
    body.yeu_cau = yeuCauSua;
   } else {
    body.new_step = yeuCauSua;
    if (body.status === 'xong' || body.status === 'cho_duyet') body.status = 'lam_do';
   }
  }
  const ansBox = $('#tk-f-a'); if (ansBox && ansBox.value.trim()) { body.answer = ansBox.value.trim(); if (body.status === 'cho_duyet') body.status = 'lam_do'; }
  if (body.status === 'lam_do' && !body.answer && !body.new_step && blankHandoff(body.handoff)) {
   say(CHU.lamDoLuuCanBanGiao, true);
   if ($('#tk-f-hand')) $('#tk-f-hand').focus();
   return;
  }
  if (body.status === 'cho_duyet' && !body.question.trim() && blankHandoff(body.handoff)) {
   say(CHU.choOwnerDuyetCanCauHoi, true); return;
  }
  const curTask = S.tasks.find(x => x.id === (S.dialog && S.dialog.id));
  if (body.status === 'xong' && curTask && curTask.has_pending_review) {
   const ask = curTask.code + CHU.conDeXuatRaSoatTu2;
   const ok = typeof window.customConfirm === 'function'
    ? await window.customConfirm({icon: 'info', title: CHU.conDeXuatRaSoatChua, subtitle: ask, tone: 'neutral', confirmLabel: CHU.dongY})
    : await confirmBox(ask);
   if (!ok) return;
  }
  const isTeamAssignee = body.assignee && (body.assignee.toLowerCase() === 'đội ai' || body.assignee.toLowerCase() === 'doi ai' || body.assignee.toLowerCase() === 'đội ai (tự chọn)');
  if (isTeamAssignee && !body.ai_do) {
   const teamWrap = $('#tk-team-roles');
   if (teamWrap) teamWrap.classList.remove('hidden');
   say(CHU.giaoDoiAiCanChonAi, true);
   if ($('#tk-f-ai-do')) $('#tk-f-ai-do').focus();
   return;
  }
  clearTimeout(TK._draftSaveTimer);
  TK._draftSaveTimer = null;
  const btn = $('#tk-form button[type=submit]'); if (btn) btn.disabled = true;
  try {
   if (body.category) {
    rememberComboItem('cat', body.category);
    const hasTag = (Array.isArray(S.tags) ? S.tags : []).some(t => foldVi(t.name) === foldVi(body.category));
    if (!hasTag) {
     try {
      await api('/api/task-tags', {method: 'POST', body: JSON.stringify({name: body.category, color: '#8b5cf6'})});
      await loadTagNames();
     } catch (err) {}
    }
   }
   if (body.assignee) rememberComboItem('who', body.assignee);
   if (S.dialog.id) {
    body.if_updated_at = S.dialog.updated_at;
    await api('/api/tasks/' + S.dialog.id, {method: 'PUT', body: JSON.stringify(body)});
    say(body.new_step ? CHU.daMoLaiCongViecVa : CHU.daLuuCongViec);
   } else {
    await api('/api/tasks', {method: 'POST', body: JSON.stringify(body)});
    const activeId = S.activeDraftId;
    S.activeDraftId = null;
    if (S.dialog) S.dialog.draftConsumed = true;
    const list = getDraftsList().filter(x => x.id !== activeId && (x.title || '').trim() !== body.title && (x.data?.title || '').trim() !== body.title);
    saveDraftsList(list);
    say(CHU.daThemCongViec);
   }
   closeDialog(true); S.sig = ''; await load(false);
  } catch (e) {
   if (e.status === 409 && S.dialog && S.dialog.id) {
    try {
     const latest = await api('/api/tasks/' + S.dialog.id);
     const cur = latest && latest.task;
     if (cur) {
      const snap = S.dialog.snapshot || {};
      const curStepsJson = JSON.stringify(cur.steps || []);
      const curLinksJson = JSON.stringify((cur.links || []).map(l => (l.label ? l.label + ' | ' : '') + l.target));
      const coreFieldsSame = (
       (cur.title || '') === snap.title &&
       (cur.description || '') === snap.description &&
       (cur.goal || '') === snap.goal &&
       (cur.category || '') === snap.category &&
       (cur.priority || 'thuong') === snap.priority &&
       (cur.status || 'cho_lam') === snap.status &&
       (cur.assignee || '') === snap.assignee &&
       (cur.ai_do || '') === snap.ai_do &&
       (cur.ai_review || '') === snap.ai_review &&
       (cur.question || '') === snap.question &&
       curStepsJson === snap.steps &&
       curLinksJson === snap.links
      );

      if (coreFieldsSame) {
       body.if_updated_at = cur.updated_at;
       S.dialog.updated_at = cur.updated_at;
       await api('/api/tasks/' + S.dialog.id, {method: 'PUT', body: JSON.stringify(body)});
       say(body.new_step ? CHU.daMoLaiCongViecVa : CHU.daLuuCongViec);
       closeDialog(); S.sig = ''; await load(false);
       return;
      }

      const timeStr = formatLocal(cur.updated_at, true);
      const msg = CHU.viecNayVuaDoiONoi + timeStr + CHU.bamTaiLaiDeXemBan;
      say(msg, true);
      snack(msg, CHU.taiLai, () => reloadDialogPreservingEdits(cur));
      if (btn) btn.disabled = false;
      return;
     }
    } catch (err2) {
     console.error(CHU.loiKhiTuXuLyXung, err2);
    }
   }
   if (btn) btn.disabled = false;
   say(e.status === 409 ? cleanIsoDatesInText(e.message) : CHU.khongLuuDuoc2 + cleanIsoDatesInText(e.message), true);
  }
 }
 function reloadDialogPreservingEdits(cur) {
  if (!S.dialog || S.dialog.id !== cur.id) return;
  const snap = S.dialog.snapshot || {};

  const titleEl = $('#tk-f-title');
  if (titleEl && titleEl.value === snap.title) titleEl.value = cur.title || '';

  const statusEl = $('#tk-f-status');
  if (statusEl && statusEl.value === snap.status) statusEl.value = cur.status || 'cho_lam';

  const priEl = $('#tk-f-pri');
  if (priEl && priEl.value === snap.priority) {
   priEl.value = cur.priority || 'thuong';
   const btn = $('#tk-form-pri-btn');
   if (btn) btn.innerHTML = formPrioritySummaryHtml(cur.priority || 'thuong');
  }

  const projEl = $('#tk-f-project');
  if (projEl && projEl.value === snap.project) {
   projEl.value = cur.project || '';
   const btn = $('#tk-form-project-btn');
   if (btn) btn.innerHTML = formProjectSummaryHtml(cur.project || '');
  }

  const catEl = $('#tk-f-cat');
  if (catEl && catEl.value === snap.category) {
   catEl.value = cur.category || '';
   const btn = $('#tk-form-tag-btn');
   if (btn) btn.innerHTML = formTagSummaryHtml(cur.category);
  }

  const whoEl = $('#tk-f-who');
  if (whoEl && whoEl.value === snap.assignee) {
   whoEl.value = cur.assignee || '';
   const btn = $('#tk-form-who-btn');
   if (btn) btn.innerHTML = formWhoSummaryHtml(cur.assignee || '');
  }

  const aiDoEl = $('#tk-f-ai-do');
  if (aiDoEl && aiDoEl.value === snap.ai_do) aiDoEl.value = cur.ai_do || '';

  const aiRevEl = $('#tk-f-ai-review');
  if (aiRevEl && aiRevEl.value === snap.ai_review) aiRevEl.value = cur.ai_review || '';

  const qEl = $('#tk-f-q');
  if (qEl && qEl.value === snap.question) qEl.value = cur.question || '';

  const descEl = $('#tk-f-desc');
  if (descEl && descEl.value === snap.description) descEl.value = cur.description || '';

  const goalEl = $('#tk-f-goal');
  if (goalEl && goalEl.value === snap.goal) goalEl.value = cur.goal || '';

  const linksEl = $('#tk-f-links');
  if (linksEl) {
   const currentLinks = JSON.stringify(linksEl.value.split('\n').map(x => x.trim()).filter(Boolean));
   if (currentLinks === snap.links) {
    linksEl.value = linkLines(cur.links);
   }
  }

  S.dialog.updated_at = cur.updated_at;
  S.dialog.origStatus = cur.status;
  S.dialog.snapshot = {
   title: cur.title || '',
   description: cur.description || '',
   goal: cur.goal || '',
   category: cur.category || '',
   priority: cur.priority || 'thuong',
   status: cur.status || 'cho_lam',
   assignee: cur.assignee || '',
   ai_do: cur.ai_do || '',
   ai_review: cur.ai_review || '',
   question: cur.question || '',
   steps: JSON.stringify(cur.steps || []),
   links: JSON.stringify((cur.links || []).map(l => (l.label ? l.label + ' | ' : '') + l.target))
  };

  loadLog(cur.id);
  say(CHU.daCapNhatBanMoiLuc + formatLocal(cur.updated_at, true) + CHU.giuNguyenCacOBanDang);
 }
 window.reloadDialogPreservingEdits = reloadDialogPreservingEdits;
 async function archiveDialog() {
  if (!S.dialog || !S.dialog.id) return;
  try {
   const aid = S.dialog.id, wasArchived = !!S.dialog.archived;
   await api('/api/tasks/' + aid, {method: 'PUT', body: JSON.stringify({archived: !wasArchived, actor: ACTOR})});
   window.toast(wasArchived ? cvMsg(CHU.chuyenCvVeBangCongViec, [aid]) : cvMsg(CHU.chuyenCvVaoLuuTruCv, [aid]), false, CHU.hoanTac, async () => {   /* Hoàn tác */
    try { await api('/api/tasks/' + aid, {method: 'PUT', body: JSON.stringify({archived: wasArchived, actor: ACTOR})}); S.sig = ''; await load(false); say(CHU.daHoanTac); } catch (e) { say(CHU.khongThucHienDuoc2 + e.message, true); }
   });
   closeDialog(); S.sig = ''; await load(false);
  } catch (e) { say(CHU.khongThucHienDuoc2 + e.message, true); }
 }

 const confirmBox = m => (typeof window.appConfirm === 'function' ? window.appConfirm(m) : Promise.resolve(false));
 function snack(msg, label, fn) {
  const old = $('#tk-snack');
  if (old) old.classList.add('hidden');
  clearTimeout(S.snackTimer);
  if (typeof window.toast === 'function') {
   window.toast(msg, false, label, fn);
   return;
  }
 }
 window.snack = snack;
 /* câu thông báo thẻ CV: {x} là CV-n (một thẻ) hoặc N CV (nhiều thẻ) */
 function cvMsg(tpl, ids) { return tpl.split('{x}').join(ids.length === 1 ? 'CV-' + ids[0] : ids.length + ' CV'); }
 async function trashDialog() {
  if (!S.dialog || !S.dialog.id) return;
  const id = S.dialog.id;
  try {
   await api('/api/tasks/' + id + '/trash', {method: 'POST', body: JSON.stringify({actor: ACTOR})});
   closeDialog(); S.sig = ''; await load(false);
   window.toast(cvMsg(CHU.chuyenCvVaoThungRacCv, [id]), false, CHU.hoanTac, async () => {   /* Hoàn tác (khôi phục về đúng chỗ cũ: bảng hoặc Lưu trữ) */
    try { await api('/api/tasks/' + id + '/restore', {method: 'POST', body: JSON.stringify({actor: ACTOR})}); S.sig = ''; await load(false); say(CHU.daHoanTac); } catch (e) { say(CHU.khongThucHienDuoc2 + e.message, true); }
   });
  } catch (e) { say(cvMsg(CHU.khongChuyenDuocCvVaoThungRacCv, [id]) + e.message, true); }
 }
 async function showTrash() {
  S.view = 'trash'; S.selectMode = false; S.sel.clear();
  if (S.subview !== 'board' && TK.switchSubview) TK.switchSubview('board', false);
  if (TK.syncTaskHash) TK.syncTaskHash();
  const prevLoaded = !!S._trashLoaded;
  const prevSig = prevLoaded ? JSON.stringify((S.trashList || []).map(t => [t.id, t.updated_at, t.deleted_at])) : '';
  if (!prevLoaded) { S.trashLoading = true; }
  render();
  try {
   const req = api('/api/tasks?deleted=1&archived=all');
   const d = await (window.scmTopProgress?.wrap(req) || req);
   const nextSig = JSON.stringify((d.tasks || []).map(t => [t.id, t.updated_at, t.deleted_at]));
   S.trashList = d.tasks; S.trashCount = d.tasks.length; S._trashLoaded = true; S.trashLoading = false;
   S.view = 'trash'; S.selectMode = false; S.sel.clear();
   window.scmSwr?.set('tasks_trash', d.tasks);
   if (!prevLoaded || prevSig !== nextSig || S._renderedView !== 'trash') render();
  }
  catch (e) { S.trashLoading = false; say(CHU.khongMoDuocThungRacCv + e.message, true); }
 }
 function renderTrash() {
  const board = $('#tk-board'); if (!board) return;
  board.className = '';
  if ((S.trashLoading && !S._trashLoaded) || !Array.isArray(S.trashList)) { board._awmHtml = ''; board.innerHTML = '<div class="loading">' + CHU.dangTai + '</div>'; return; }
  const all = S.trashList || [], list = visibleTasks(all);
  const size = TK.TK_LIST_PAGE_SIZE || 25;
  const page = (typeof pageSlice === 'function') ? pageSlice('tk-trash', list, size) : list;
  if (!board.querySelector('#tk-trash-list')) {
   board._awmHtml = '';
   board.innerHTML = '<div class="tk-trash"><div id="tk-trash-list"></div><div id="tk-trash-pager"></div></div>';
  }
  const nextListHtml = listAllHtml(list, '<button type="button" class="secondary tk-danger tk-purge-all" data-tk="purge-all"' + (all.length ? '' : ' disabled') + '>' + CHU.donSachThungRacCv + '</button>') +
   (list.length ? page.map(t => '<div class="tk-trash-row' + (S.sel.has(t.id) ? ' tk-row-sel' : '') + '">' + rowPick(t) + '<div class="tk-trash-main" data-tk="trash-open" data-id="' + t.id + '"><strong>' + E(t.title) + '</strong><small>' + E([t.code, t.category, t.archived ? CHU.tuLuuTruCv : '', CHU.daXoa2 + ago(t.deleted_at)].filter(Boolean).join(' · ')) + '</small></div>' +
    ('<details class="uni-menu"><summary class="mini-btn uni-more" aria-label="' + CHU.thaoTac + '" title="' + CHU.thaoTac + '"><svg class="ico"><use href="#i-more"/></svg></summary><div class="uni-menu-pop"><button type="button" class="mini-btn" data-tk="restore" data-id="') + t.id + ('"><svg class="ico"><use href="#i-undo"/></svg> ' + CHU.khoiPhuc + '</button><button type="button" class="mini-btn danger" data-tk="purge" data-id="') + t.id + ('"><svg class="ico"><use href="#i-trash"/></svg> ' + CHU.xoaVinhVien + '</button></div></details></div>')).join('') :
    '<div class="empty-state"><div class="empty-icon"><svg class="ico"><use href="#i-trash"/></svg></div><h3>' + (all.length ? CHU.khongCoCvNaoKhopBo : CHU.thungRacCvTrong) + '</h3>' + (all.length ? ('<p>' + CHU.doiHoacBoBoLocDe + '</p><button class="mini-btn" type="button" data-tk="clear">' + CHU.boLoc + '</button>') : ('<p>' + CHU.thungRacCvMoTa + '</p>')) + '</div>');
  const listEl = $('#tk-trash-list');
  if (listEl && (!window.scmSwr || !window.scmSwr.sameDom(listEl, nextListHtml))) listEl.innerHTML = nextListHtml;
  if (typeof renderPager === 'function') renderPager('tk-trash', '#tk-trash-pager', list.length, size, true);
  window.scmRestoreContentScroll?.();
  window.scmSnap?.schedule();
 }
 if (typeof pagerRenderers !== 'undefined') {
  pagerRenderers['tk-trash'] = () => { if (S.view === 'trash') renderTrash(); };
 }
 /*<chung>*/
 Object.assign(TK, {confirmBox, showTrash, closeDialog});
 /*</chung>*/
})();
