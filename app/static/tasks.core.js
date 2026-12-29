/* Tab Công việc — S Core Lite.
   Bảng 5 cột (Chờ làm / Đang làm / Làm dở / Chờ Chủ sở hữu duyệt / Xong), kéo thả thẻ để đổi trạng thái,
   hộp thoại sửa việc có các bước, ghi chú bàn giao, liên kết và nhật ký.
   Dữ liệu ở /api/tasks (xem tasks_api.py). Không xóa việc: chỉ "Lưu trữ".
   Module này chỉ bọc window.setPage của app.js, không sửa app.js. */
(() => {
 'use strict';
 if (window.__tasksLoaded) return; window.__tasksLoaded = true;
 /*<chung>*/
 const TK = window.__TK = {};
 function projectOptions(...a) { return TK.projectOptions.apply(this, a); }
 function whoOptions(...a) { return TK.whoOptions.apply(this, a); }
 Object.assign(TK, {whoLabel, foldVi, getComboList, rememberComboItem, removeComboItem, api, copyText,
  buildPage, enhanceTaskFilters});
 /*</chung>*/
 const $ = s => document.querySelector(s);
 const E = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
 const formatLocal = (iso, short = false) => {
  if (!iso) return '';
  try {
   const s = String(iso).trim();
   const d = new Date(s.endsWith('Z') || /[+-]\d{2}:\d{2}$/.test(s) ? s : s + 'Z');
   if (isNaN(d.getTime())) return String(iso).replace('T', ' ');
   if (window.liteLanguage.code === 'en') return short
    ? d.toLocaleTimeString('en-US', {timeStyle:'short'})
    : d.toLocaleString('en-US', {dateStyle:'medium', timeStyle:'medium'});
   const pad = n => String(n).padStart(2, '0');
   const hh = pad(d.getHours()), mm = pad(d.getMinutes()), ss = pad(d.getSeconds());
   const day = d.getDate(), month = d.getMonth() + 1, year = d.getFullYear();
   if (short) return hh + ':' + mm;
   return hh + ':' + mm + ':' + ss + ' · ' + day + '/' + month + '/' + year;
  } catch (e) {
   return String(iso).replace('T', ' ');
  }
 };
 const cleanIsoDatesInText = text => {
  if (typeof text !== 'string') return text;
  return text.replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})/g, m => formatLocal(m, false));
 };
 const say = (m, bad = false) => { try { toast(cleanIsoDatesInText(m), bad); } catch (e) { console[bad ? 'error' : 'log'](m); } };
 window.tkFormatLocal = formatLocal;
 window.tkCleanIso = cleanIsoDatesInText;
 window.tkUpdateDialogVersion = newUpdatedAt => {
  if (S.dialog && newUpdatedAt) S.dialog.updated_at = newUpdatedAt;
 };
 const agoCard = s => { const r = ago(s); return r === 'Vừa xong' ? CHU.vuaCapNhat : r; };  // 'Vừa xong' trên thẻ dễ bị hiểu là việc đã xong
 const ago = s => { try { return relative(s); } catch (e) { return ''; } };
 const ACTOR = 'Chủ sở hữu';
 const STATUS = [
  ['cho_lam', CHU.choLam, CHU.cvChoAiDoiAiLam],
  ['dang_lam', CHU.dangLam, CHU.dangCoAiDoiAiLam],
  ['lam_do', CHU.lamDo2, CHU.daLamMotPhanChoLam],
  ['cho_duyet', CHU.choOwnerDuyet2, CHU.canOwnerTraLoiHoacNghiem],
  ['xong', window.liteLanguage.select('Xong','Done'), CHU.aiDoiAiDaHoanTat]
 ];
 const STATUS_NAME = Object.fromEntries(STATUS.map(s => [s[0], s[1]]));
 const STATUS_TRANSITIONS = {
  cho_lam: ['cho_lam', 'dang_lam', 'lam_do', 'cho_duyet', 'xong'],
  dang_lam: ['cho_lam', 'dang_lam', 'lam_do', 'cho_duyet', 'xong'],
  lam_do: ['cho_lam', 'dang_lam', 'lam_do', 'cho_duyet', 'xong'],
  cho_duyet: ['cho_lam', 'dang_lam', 'lam_do', 'cho_duyet', 'xong'],
  xong: ['cho_lam', 'dang_lam', 'lam_do', 'cho_duyet', 'xong']
 };
 const DEFAULT_CATS = [CHU.giaoDienTraiNghiem, CHU.haTangMang, CHU.suaMa, CHU.raSoat2, CHU.taiLieu, CHU.khac];
 const TEAM_LABEL = CHU.doiAi;   // chữ HIỆN RA cho giá trị lưu 'Đội AI'; giá trị lưu trong thẻ không đổi
 function whoLabel(name) {
  const raw = String(name || '').replace(/[\u200B-\u200D\uFEFF]/g, ' ').replace(/\s+/g, ' ').trim();   // dữ liệu cũ có ký tự ẩn / dấu cách đôi
  const k = raw.toLowerCase().replace(/\s*\(.*?\)\s*/g, '').trim();
  return (k === 'đội ai' || k === 'doi ai') ? TEAM_LABEL : raw;
 }
 window.tkWhoLabel = whoLabel;
 const AI_NAMES = ['Đội AI', 'Antigravity', 'Claude', 'ChatGPT', 'Codex', 'Chủ sở hữu']; // Hỗ trợ cũ: 'Đội AI (tự chọn)'
 function foldVi(str) {
  return String(str || '')
   .normalize('NFD')
   .replace(/[\u0300-\u036f]/g, '')
   .replace(/đ/g, 'd')
   .replace(/Đ/g, 'D')
   .toLowerCase()
   .trim();
 }
 const lsList = k => { try { const v = JSON.parse(localStorage.getItem(k) || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; } };
 const lsSave = (k, arr) => { try { localStorage.setItem(k, JSON.stringify([...new Set(arr)])); } catch (e) {} };
 function getComboList(kind) {
  if (kind !== 'cat') return [];
  const rawTags = (Array.isArray(S.tags) && S.tags.length) ? S.tags : [];
  const fromTasks = S.tasks ? S.tasks.map(t => t.category || '').map(x => x.trim()).filter(Boolean) : [];
  const base = [...rawTags.map(t => t.name), ...DEFAULT_CATS, ...S.categories, ...fromTasks];
  const seenFolded = new Set(), out = [];
  base.forEach(item => {
   const v = String(item || '').trim();
   if (!v) return;
   const f = foldVi(v);
   if (seenFolded.has(f)) return;
   seenFolded.add(f);
   out.push(v);
  });
  return out;
 }
 function rememberComboItem(kind, val) {
  const v = String(val || '').trim(); if (!v) return;
  const isWho = kind === 'who', rk = isWho ? 'tk_who_removed' : 'tk_cat_removed', ck = isWho ? 'tk_who_custom' : 'tk_cat_custom';
  lsSave(rk, lsList(rk).filter(x => String(x).toLowerCase() !== v.toLowerCase()));
  const cur = lsList(ck);
  if (!cur.some(x => String(x).toLowerCase() === v.toLowerCase())) { cur.push(v); lsSave(ck, cur); }
 }
 function removeComboItem(kind, val) {
  const v = String(val || '').trim(); if (!v) return;
  const isWho = kind === 'who', rk = isWho ? 'tk_who_removed' : 'tk_cat_removed', ck = isWho ? 'tk_who_custom' : 'tk_cat_custom';
  lsSave(ck, lsList(ck).filter(x => String(x).toLowerCase() !== v.toLowerCase()));
  const rem = lsList(rk);
  if (!rem.some(x => String(x).toLowerCase() === v.toLowerCase())) { rem.push(v); lsSave(rk, rem); }
 }
 const BLANK_WORDS = [CHU.daLam2, CHU.dungO, CHU.buocKeTiep, CHU.fileDaSuaTao, CHU.fileDaSua, CHU.banSaoLuuCachHoanTac, CHU.banSaoLuu2, CHU.chuaGhi].sort((a, b) => b.length - a.length);
 /* ghi chú chỉ là khung mẫu trống (các nhãn và dấu gạch) thì coi như chưa viết gì; giống quy tắc ở máy chủ */
 const blankHandoff = text => { let t = String(text || ''); BLANK_WORDS.forEach(w => { t = t.split(w).join(''); }); return t.replace(/[^\p{L}\p{N}]+/gu, '').length < 5; };
 /* mẫu thẻ giao việc. Chọn mẫu thì điền sẵn Mục tiêu theo khung và các bước mặc định. */
 const GOAL_TPL = {
  ui: {steps: [CHU.docDesignMdVaQuyTac, CHU.saoLuuRoiSua, CHU.thuThatTrenTrinhDuyetToi, 'Bàn giao'], goal: [
   CHU.mucTieu, CHU.xongKhiKiemTraThatTren,
   CHU.duocKhongDuocChiSuaGiao,
   CHU.gioiHanToiDa3Vong, CHU.taiLieuCanDocRulesQuy3,
   CHU.khiKhongChacGhiCauHoi].join('\n')},
  code: {steps: [CHU.docMaLienQuan, CHU.saoLuuSuaVaThuTren, CHU.hoiOwnerTruocKhiKhoiDong, CHU.capNhatHuongDanSkillVa], goal: [
   CHU.mucTieu, CHU.xongKhiBoThuDatChay,
   CHU.duocKhongDuocChiSuaMa,
   CHU.gioiHanToiDa3Vong, CHU.taiLieuCanDocRulesQuy2,
   CHU.khiKhongChacGhiCauHoi].join('\n')},
  read: {steps: [CHU.docVaDoHienTrang, CHU.vietBaoCaoNgan, 'Bàn giao'], goal: [
   CHU.mucTieu, CHU.xongKhiBaoCaoNganKem,
   CHU.duocKhongDuocChiDocKhong,
   CHU.gioiHanChiDocDungPhan, CHU.taiLieuCanDocRulesQuy,
   CHU.khiKhongChacGhiCauHoi].join('\n')},
  doc: {steps: [CHU.docTaiLieuLienQuan, CHU.saoLuuRoiVietHoacSua, CHU.kiemTraAppDaNhanTep, 'Bàn giao'], goal: [
   CHU.mucTieu, CHU.xongKhiTepMoiHoacDa,
   CHU.duocKhongDuocChiSuaDung,
   CHU.gioiHanToiDa2Vong, CHU.taiLieuCanDocRulesQuy,
   CHU.khiKhongChacGhiCauHoi].join('\n')}
 };
 const GOAL_TPL_BTNS = [['ui', CHU.giaoDien], ['code', CHU.suaMa], ['read', CHU.raSoat2], ['doc', CHU.taiLieu]];
 const HANDOFF_TEMPLATE = CHU.daLamDungOBuocKe;
 const HANDOFF_PLACEHOLDER = CHU.daLamAiBaoCaoViec;
 const S = {tasks: [], counts: {}, categories: [], tagNames: [], tags: [], selectedTags: new Set(), catNone: false, tagQuery: '', tagMenuOpen: false, aiMembers: [], aiActiveMembers: [], aiHiddenMembers: [], aiLamNames: [], aiRevNames: [], aiReady: false, doiTen: [], q: '', project: '', cat: '', pri: '', who: '', archived: false, archList: [],
            loaded: false, _fromCache: false, _apiLoadedOnce: false, error: '', sig: '', dragId: null, dialog: null, visible: false, open: {}, view: 'board', subview: 'board', trashList: [], trashCount: 0, sel: new Set(), selectMode: false};
 (() => {
  const cm = window.scmSwr?.get('tasks_main');
  if (cm && Array.isArray(cm.tasks)) {
   S.tasks = cm.tasks;
   S.counts = cm.counts || {};
   S.categories = cm.categories || [];
   S.trashCount = cm.trashCount || 0;
   S.archivedCount = cm.archivedCount || 0;
   if (Array.isArray(cm.projects)) S.projects = cm.projects;
   if (Array.isArray(cm.doiTen)) S.doiTen = cm.doiTen;
   if (Array.isArray(cm.tags)) { S.tags = cm.tags; S.tagNames = cm.tags.map(t => t.name); }
   else if (Array.isArray(cm.tagNames)) S.tagNames = cm.tagNames;
   S.sig = cm.sig || '';
   S.loaded = true;
   S._fromCache = true;
   S.overviewTasks = cm.tasks.filter(t => !t.archived);
   S.overviewLoaded = true;
  }
  const ca = window.scmSwr?.get('tasks_arch');
  if (Array.isArray(ca)) { S.archList = ca; S._archLoaded = true; }
  const ct = window.scmSwr?.get('tasks_trash');
  if (Array.isArray(ct)) { S.trashList = ct; S._trashLoaded = true; }
  const cmAi = window.scmSwr?.get('tasks_ai_members');
  if (cmAi && Array.isArray(cmAi.active)) {
   S.aiActiveMembers = cmAi.active;
   S.aiLamNames = cmAi.lam || [];
   S.aiRevNames = cmAi.rev || [];
   S.aiHiddenMembers = cmAi.hidden || [];
   S.aiMembers = cmAi.active.slice();
   S.aiReady = true;
   S._aiSig = cmAi.sig || '';
  }
  const cmAct = window.scmSwr?.get('tasks_ai_act');
  if (cmAct && typeof cmAct === 'object') S.aiAct = cmAct;
 })();

 async function api(path, opts = {}) {
  let r;
  try { r = await fetch(path, {...opts, headers: {'Content-Type': 'application/json', 'X-Lite-Language': window.liteLanguage.code, ...(opts.headers || {})}}); }
  catch (err) { throw new Error(err && err.name === 'AbortError' ? CHU.mayChuPhanHoiQuaLau : CHU.matKetNoiMayChu); }
  let d = {};
  try { d = await r.json(); } catch (e) {}
  if (!r.ok) { const err = new Error(d.error || (CHU.loi3 + r.status)); err.status = r.status; throw err; }
  return d;
 }
 const oneLine = (t, n = 150) => { t = String(t || '').replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n - 1) + '…' : t; };
 async function copyText(text, okMsg) {
  try { await navigator.clipboard.writeText(text); say(okMsg || CHU.daSaoChep); }
  catch (e) {
   const ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
   document.body.appendChild(ta); ta.select();
   try { document.execCommand('copy'); say(okMsg || CHU.daSaoChep); } catch (err) { say(CHU.khongSaoChepDuocHayChon, true); }
   ta.remove();
  }
 }

 /* ---------- khung trang ---------- */
 function buildPage() {
  const page = $('#tasks-page');
  if (!page || page.dataset.built) return;
  page.dataset.built = '1';
  page.innerHTML =
   ('<div class="page-heading"><div><h1>' + CHU.congViec4 + '</h1><p>' + CHU.theoDoiAiNhanLamCv + '</p></div></div>') +
   '<div class="tk-subnav-bar">' +
   '<div class="tk-view-switch">' +
   ('<button type="button" class="tk-subview-btn active" data-tk-subview="board"><svg class="ico"><use href="#i-clipboard"/></svg> ' + CHU.bangCongViecKanban2 + '</button>') +
   ('<button type="button" class="tk-subview-btn" data-tk-subview="ai-logs"><svg class="ico"><use href="#i-history"/></svg> ' + CHU.nhatKyCongViecAi + '</button>') +
   ('<button type="button" class="tk-subview-btn" data-tk-subview="git-history"><svg class="ico"><use href="#i-file-text"/></svg> ' + CHU.lichSuThayDoi + '</button>') +
   ('<button type="button" class="tk-subview-btn" id="tk-arch-btn" data-tk="arch-view"><svg class="ico" aria-hidden="true"><use href="#i-archive"></use></svg><span class="tk-action-label">' + CHU.luuTruCv + '</span><span class="tk-subview-count hidden" id="tk-arch-count"></span></button>') +
   ('<button type="button" class="tk-subview-btn" id="tk-trash-btn" data-tk="trash-view"><svg class="ico" aria-hidden="true"><use href="#i-trash"></use></svg><span class="tk-action-label">' + CHU.thungRacCv + '</span><span class="tk-subview-count hidden" id="tk-trash-count"></span></button>') +
   '</div>' +
   '<div class="tk-view-switch">' +
   ('<button type="button" class="tk-subview-btn" data-tk-subview="ai-team"><svg class="ico"><use href="#i-robot"/></svg> ' + CHU.doiAi + '</button>') +
   '</div>' +
   '</div>' +
   '<div id="tk-board-wrap">' +
   ('<div class="toolbar tk-toolbar tk-filter-bar"><div class="searchbox"><svg class="ico"><use href="#i-search"/></svg><input id="tk-search" placeholder="' + CHU.timKiem + '" autocomplete="off"></div>') +
   ('<select id="tk-project" autocomplete="off" aria-label="' + CHU.duAn + '"></select>') +
   '<div id="tk-tag-wrap" class="tk-tag-wrap tk-toolbar-labels"></div>' +
   ('<select id="tk-pri" autocomplete="off" aria-label="' + CHU.uuTien + '"><option value="">' + CHU.tatCaUuTien + '</option><option value="cao">' + CHU.uuTienCao + '</option><option value="thuong">' + CHU.thuong + '</option><option value="thap">' + CHU.thap2 + '</option></select>') +
   ('<select id="tk-who" autocomplete="off" aria-label="' + CHU.phuTrach2 + '"></select>') +
   '</div>' +
   '<div class="tk-action-bar" id="ai-enter">' +
   '<div class="tk-action-tools">' +
   '<div id="tk-board-selbar" class="tk-list-bar tk-board-selbar hidden"></div>' +
   '</div>' +
   ('<div class="tk-action-views tk-ai-bar-btns"><button class="tk-btn-ai-prompt" type="button" data-ai="copy-run"><span class="tk-copy-ico"><svg class="ico"><use href="#i-copy"/></svg></span> ' + CHU.saoChepLoiNhacChoAi + '</button><button class="secondary" type="button" id="ai-edit-btn" data-ai="edit">' + CHU.suaLoiNhac + ' <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span></button><button class="secondary" type="button" data-ai="toggle-tech">' + CHU.chiTietKyThuat + ' <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span></button></div>') +
   '</div>' +
   '<div class="ai-edit hidden" id="ai-edit"></div>' +
   ('<div class="tk-tech-panel hidden" id="ai-tech-box"><ul class="ai-enter-help">' + CHU.aiTechHtml + '</ul></div>') +
   '<div id="tk-rename-bar" class="tk-rename-bar hidden"></div>' +
   '<div id="tk-error" class="tk-error hidden" role="alert"></div>' +
   ('<div id="tk-nomatch" class="tk-nomatch hidden">' + CHU.khongCoCvNaoKhopBo2 + ' <button class="mini-btn" type="button" data-tk="clear">' + CHU.boLoc + '</button></div>') +
   ('<div id="tk-board" class="tk-board" aria-label="' + CHU.bangCongViec + '"><div class="loading">' + CHU.dangTaiCongViec + '</div></div>') +
   '</div>' +
   '<section id="team-section" class="team-section hidden"></section>' +
   '<div id="tk-ai-logs-wrap" class="tk-ai-log-wrap hidden">' +
   '<div class="toolbar" id="tk-ai-toolbar">' +
   ('<div class="searchbox"><svg class="ico"><use href="#i-search"/></svg><input id="tk-ai-search" placeholder="' + CHU.timKiem + '" autocomplete="off"></div>') +
   ('<select id="tk-ai-when" autocomplete="off" aria-label="' + CHU.thoiGianCapNhat + '">') +
   ('<option value="any">' + CHU.tatCaThoiGian + '</option>') +
   ('<option value="today">' + CHU.homNay3 + '</option>') +
   ('<option value="yesterday">' + CHU.homQua2 + '</option>') +
   ('<option value="7">' + CHU.c7NgayQua + '</option>') +
   ('<option value="30">' + CHU.c30NgayQua + '</option>') +
   ('<option value="90">' + CHU.c90NgayQua + '</option>') +
   ('<option value="custom">' + CHU.chonKhoangNgay + '</option>') +
   '</select>' +
   ('<span class="range-box hidden" id="tk-ai-range"><input type="date" id="tk-ai-from" aria-label="' + CHU.tuNgay + '"><i>–</i><input type="date" id="tk-ai-to" aria-label="' + CHU.denNgay + '"></span>') +
   ('<select id="tk-ai-sort" autocomplete="off" aria-label="' + CHU.sapXep + '">') +
   ('<option value="updated">' + CHU.suaGanDay + '</option>') +
   ('<option value="oldest">' + CHU.suaCuNhat + '</option>') +
   ('<option value="created">' + CHU.taoGanDay + '</option>') +
   ('<option value="created_oldest">' + CHU.taoCuNhat + '</option>') +
   '</select>' +
   '</div>' +
   '<div id="tk-ai-label-bar" class="uni-label-bar"></div>' +
   '<div id="tk-ai-item-list" class="item-grid article-grid"></div>' +
   '<div id="tk-ai-pager"></div>' +
   '</div>' +
   '<div id="tk-git-wrap" class="tk-git-wrap hidden"></div>';
  projectOptions(); whoOptions();
  enhanceTaskFilters();
 }

 function enhanceTaskFilters() {
  if (typeof window.enhanceSelectToDropdown !== 'function') return;
  ['#tk-project', '#tk-pri', '#tk-who', '#tk-ai-when', '#tk-ai-sort'].forEach(sel => {
   const el = $(sel);
   if (el) window.enhanceSelectToDropdown(el);
  });
 }
 /*<chung>*/
 Object.assign(TK, {$, E, formatLocal, cleanIsoDatesInText, say, S, agoCard, ago, ACTOR, STATUS, STATUS_NAME, STATUS_TRANSITIONS, TEAM_LABEL,
  blankHandoff, GOAL_TPL, HANDOFF_TEMPLATE, HANDOFF_PLACEHOLDER, oneLine});
 /*</chung>*/
})();
