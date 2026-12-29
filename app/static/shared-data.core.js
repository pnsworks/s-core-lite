/* S Core UI polish module (replaces the old Kho dữ liệu chung script).
   - one shared card for Kiến thức / Quy tắc / Kỹ năng / Kho dữ liệu chung / Lưu trữ / Thùng rác
   - labels ("nhãn") available everywhere: click a chip to filter, tag button on a card to tick labels, one manager window
   - MCP "Công cụ & kết nối" cards with clear status, banner and "Kết nối tất cả"
   - overview list, activity rows in Vietnamese, backup summary, consistent icons
   It only overrides rendering helpers of app.js; System Flow is not touched. */
(() => {
 'use strict';
 if (window.__uiPolishLoaded) return; window.__uiPolishLoaded = true;
 /*<chung>*/
 const SD = window.__SD = {};
 Object.assign(SD, {syncUnlinkedSet, loadLabels, renderLabelBar, renderAiLogs, renderShared});
 /*</chung>*/
 const $ = s => document.querySelector(s);
 const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const call = async (url, opts = {}) => { const r = await fetch(url, {...opts, headers: {'Content-Type': 'application/json', ...(opts.headers || {})}}); let d = {}; try { d = await r.json(); } catch (e) {} if (!r.ok) throw Error(d.error || ('HTTP ' + r.status)); return d; };
 const say = (m, bad = false) => { try { toast(m, bad); } catch (e) { console[bad ? 'error' : 'log'](m); } };
 const SECTION = {projects: CHU.duAn, knowledge: CHU.kienThuc, guides: CHU.huongDan, rules: CHU.quyTac, skills: CHU.kyNang, tasks: CHU.nhatKyCongViecAi};
 const SECTION_ICON = {projects: 'folder', knowledge: 'doc', guides: 'guide', rules: 'sliders', skills: 'puzzle', tasks: 'board'};
 /* sắp xếp không lưu lại; luôn mặc định Sửa gần đây mỗi lần vào trang hoặc đổi tab */
 const PALETTE = ['#64748b', '#ef4444', '#f43f5e', '#f97316', '#eab308', '#84cc16', '#059669', '#14b8a6', '#06b6d4', '#2563eb', '#6366f1', '#8b5cf6', '#ec4899', '#92400e'];
 window.SCM_LABEL_PALETTE = PALETTE;
 const L = {tags: [], map: new Map(), content: new Map(), loaded: false, loading: false, selected: new Set(), aiSel: new Set(), aiNone: false, barOpen: false, barQuery: '', barFocusSearch: false};
 const _cLab = window.scmSwr?.get('labels_v1');
 if (_cLab && Array.isArray(_cLab.tags)) {
  L.tags = _cLab.tags;
  if (Array.isArray(_cLab.map)) L.map = new Map(_cLab.map);
  if (Array.isArray(_cLab.content)) L.content = new Map(_cLab.content);
  L.loaded = true;
 }
 const shared = {section: 'all', q: '', sort: 'updated', onlyNew: false};
 /* ---------- filters: state shared by every list page ---------- */
 const F = {nolabel: false, unclassified: false, unlinked: false};
 SD.unlinkedSet = new Set();
 SD._unlinkedLoaded = false;
 const _cUnl = window.scmSwr?.get('unlinked_ids');
 if (Array.isArray(_cUnl)) { SD.unlinkedSet = new Set(_cUnl); SD._unlinkedLoaded = true; }
 async function syncUnlinkedSet() {
  try {
   const res = await api('/api/items/unclassified?kind=no_links');
   if (res && res.items) {
    const ids = res.items.map(x => x.id);
    SD.unlinkedSet = new Set(ids);
    SD._unlinkedLoaded = true;
    window.scmSwr?.set('unlinked_ids', ids);
    const cnt = SD.unlinkedSet.size;
    if (cnt === 0 && F.unlinked) F.unlinked = false;
    const sbtn = $('#shared-filter-unlinked');
    const lbtn = $('#list-filter-unlinked');
    if (state._loadedOnce) {
     window.scmSetFilterCount?.(sbtn, $('#shared-count-unlinked'), cnt, CHU.coNTepChuaLienKet);
     window.scmSetFilterCount?.(lbtn, $('#list-count-unlinked'), cnt, CHU.coNTepChuaLienKet);
     document.documentElement.classList.remove('filter-counts-pending');
    }
    if (sbtn) sbtn.classList.toggle('active', !!F.unlinked);
    if (lbtn) lbtn.classList.toggle('active', !!F.unlinked);
   }
  } catch (e) {}
 }
 window.syncUnlinkedSet = syncUnlinkedSet;
 let linkedItemIds = new Set();
 const FL = {shared: {when: 'any', from: '', to: ''}, list: {when: 'any', from: '', to: ''}, tasks: {when: 'any', from: '', to: ''}, tool: {kind: 'all', state: 'all'}, archive: {q: '', cat: 'all'}, trash: {q: '', cat: 'all'}, act: {group: 'all', when: 'any', from: '', to: ''}};
 const DAY = 864e5, ymd = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
 const dayStart = s => { const d = new Date(s + 'T00:00:00'); return isNaN(d) ? 0 : d.getTime(); };
 const rangeOf = f => {
  const w = f && f.when; if (!w || w === 'any') return [0, 0];
  const t = new Date(); t.setHours(0, 0, 0, 0); const mid = t.getTime();
  if (w === 'today') return [mid, 0];
  if (w === 'yesterday') return [mid - DAY, mid];
  if (w === 'custom') return [f.from ? dayStart(f.from) : 0, f.to ? dayStart(f.to) + DAY : 0];
  return [Date.now() - (Number(w) || 0) * DAY, 0];
 };
 const rangeOn = f => !!(f && f.when && f.when !== 'any');
 const inRange = (f, iso) => { const [a, b] = rangeOf(f), t = new Date(iso).getTime() || 0; return (!a || t >= a) && (!b || t < b); };
 window.itemComparator = (sort, nameOf) => {
  const nm = (a, b) => nameOf(a).localeCompare(nameOf(b), 'vi'), tm = k => x => new Date(x[k]).getTime() || 0;
  if (sort === 'name') return nm;
  if (sort === 'namez') return (a, b) => nm(b, a);
  if (sort === 'created') return (a, b) => tm('created_at')(b) - tm('created_at')(a);
  if (sort === 'oldest') return (a, b) => tm('updated_at')(a) - tm('updated_at')(b);
  if (sort === 'created_oldest') return (a, b) => tm('created_at')(a) - tm('created_at')(b);
  return (a, b) => tm('updated_at')(b) - tm('updated_at')(a);
 };
 const mcpState = {};
 const _cMcp = window.scmSwr?.get('mcp_state_v1');
 if (_cMcp && typeof _cMcp === 'object') Object.assign(mcpState, _cMcp);
 const I = n => ico(n);

 /* ---------- helpers ---------- */
 const cleanTitle = s => String(s || '').replace(/^\s*#{1,6}\s*/, '').trim();
 const plainExcerpt = (c, n = 150) => { const t = String(c || '').replace(/^---[\s\S]*?---\s*/, '').replace(/[#*`>_|]+/g, ' ').replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n).trimEnd() + '…' : t; };
 const isStub = d => !d || /^Nhập (Markdown|từ|bộ|dữ liệu)/i.test(String(d).trim());
 const tagsOf = id => L.map.get(id) || [];
 window.tagsOf = tagsOf;
 const sectionOf = item => getSkillSection(item);

 /* ---------- labels: data ---------- */
 async function loadLabels() {
  try {
   const t = await call('/api/tags');
   let pairs = null;
   try { pairs = (await call('/api/item-tags')).pairs; } catch (e) { pairs = null; }
   const byId = new Map((t.tags || []).map(x => [x.id, x]));
   let map = new Map();
   if (pairs) {
    for (const p of pairs) { const tag = byId.get(p.tag_id); if (!tag) continue; if (!map.has(p.item_id)) map.set(p.item_id, []); map.get(p.item_id).push({id: tag.id, name: tag.name, color: tag.color}); }
   } else {
    const s = await call('/api/shared-data');
    map = new Map((s.items || []).map(i => [i.id, i.tags || []]));
   }
   for (const arr of map.values()) arr.sort((a, b) => a.name.localeCompare(b.name, 'vi'));
   L.tags = t.tags || []; L.map = map;
   for (const id of [...L.selected]) if (!L.tags.some(x => x.id === id)) L.selected.delete(id);
   for (const id of [...L.aiSel]) if (!L.tags.some(x => x.id === id)) L.aiSel.delete(id);   /* nhãn lọc riêng của Nhật ký công việc AI */
  } catch (e) { /* labels are optional; lists still work */ }
  try { const ex = await call('/api/excerpts'); L.content = new Map(Object.entries(ex.excerpts || {})); } catch (e) { /* older backend: no excerpts */ }
  L.loaded = true;
  window.scmSwr?.set('labels_v1', { tags: L.tags, map: [...L.map.entries()], content: [...L.content.entries()].slice(0, 200) });
  if (typeof window.onLabelsLoaded === 'function') window.onLabelsLoaded();
 }

 /* ---------- labels: markup ---------- */
 const chipHtml = t => `<button type="button" class="uni-chip${L.selected.has(t.id) ? ' on' : ''}" style="--tag:${esc(t.color)}" data-tag-chip="${esc(t.id)}"><i></i>${esc(t.name)}</button>`;
 function popHtml(item) {
  const have = new Set(tagsOf(item.id).map(t => t.id));
  const rows = L.tags.map(t => `<label class="uni-pop-row" style="--tag:${esc(t.color)}"><input type="checkbox" data-assign="${esc(item.id)}" value="${esc(t.id)}"${have.has(t.id) ? ' checked' : ''}><i></i><span>${esc(t.name)}</span></label>`).join('');
  return `<details class="uni-pop"><summary class="uni-add" title="${CHU.ganHoacBoNhan}">${I('tag')}<span>${have.size ? '' : CHU.nhan}</span></summary><div class="uni-pop-body">${L.tags.length > (window.SCM_NGUONG_TIM_NHAN || 12) ? ('<input type="text" class="uni-pop-search" data-pop-search placeholder="' + CHU.timKiem + '" autocomplete="off">') : ''}<div class="uni-pop-list">${rows || ('<small class="helper">' + CHU.chuaCoNhanNaoGoTen + '</small>')}</div><div class="uni-pop-new"><input type="text" maxlength="40" placeholder="${CHU.taoNhanMoiRoiNhanEnter}" data-new-label="${esc(item.id)}"></div></div></details>`;
 }
 const staticChip = t => `<span class="uni-chip" style="--tag:${esc(t.color)}"><i></i>${esc(t.name)}</span>`;
 const labelsHtml = (item, editable) => { const chips = tagsOf(item.id).map(editable ? chipHtml : staticChip).join(''); return editable ? `<div class="uni-labels" data-labels-for="${esc(item.id)}">${chips}${popHtml(item)}</div>` : (chips ? `<div class="uni-labels">${chips}</div>` : ''); };

 /* Gợi ý nhãn cho bài chưa có nhãn */
 /* nhãn Chủ sở hữu bấm x thì không gợi ý lại cho đúng thẻ đó; lưu trong localStorage của trình duyệt (ý thích hiển thị, như thứ tự Đội AI), không đụng dữ liệu */
 const SUG_DISMISS_KEY = 'scm_tag_sug_dismissed_v1';
 function sugDismissedAll() { try { const v = JSON.parse(localStorage.getItem(SUG_DISMISS_KEY) || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch (e) { return {}; } }
 function sugDismissedFor(itemId) { const a = sugDismissedAll()[itemId]; return Array.isArray(a) ? a : []; }
 window.scmDismissTagSuggestion = function (itemId, tagId) { try { const all = sugDismissedAll(); const a = Array.isArray(all[itemId]) ? all[itemId] : []; if (!a.includes(tagId)) a.push(tagId); all[itemId] = a; localStorage.setItem(SUG_DISMISS_KEY, JSON.stringify(all)); } catch (e) { /* trình duyệt chặn lưu trữ: bỏ qua */ } };
 function getLocalSuggestedTags(item) {
  if (!L.tags.length) return [];
  const have = new Set(tagsOf(item.id).map(t => t.id)), off = new Set(sugDismissedFor(item.id));
  const nameL = String(item.name || '').toLowerCase();
  const descL = String(item.description || '').toLowerCase();
  const res = [];
  for (const t of L.tags) {
   const tNameL = String(t.name || '').toLowerCase();
   if (!tNameL || have.has(t.id) || off.has(t.id)) continue;
   const score = nameL.includes(tNameL) ? 10 : descL.includes(tNameL) ? 5 : 0;
   if (score > 0) res.push({id: t.id, name: t.name, color: t.color, score});
  }
  res.sort((a, b) => b.score - a.score);
  return res.slice(0, 3);
 }

 function suggestedTagsHtml(item) {
  const sugs = getLocalSuggestedTags(item);
  if (!sugs.length) return '';
  return `<div class="card-sug-tags"><span class="card-sug-label">${CHU.goiYNhan}</span>${sugs.map(s => `<span class="tag-sug"><button type="button" class="tag-sug-pill" data-apply-tag="${esc(s.id)}" data-apply-item="${esc(item.id)}" data-apply-name="${esc(s.name)}">${I('plus')}<span>${esc(s.name)}</span></button><button type="button" class="tag-sug-x" data-dismiss-tag="${esc(s.id)}" data-dismiss-item="${esc(item.id)}" aria-label="${esc(CHU.boQua)}">${I('x')}</button></span>`).join('')}</div>`;
 }

 /* ---------- unified card for Skill items (Kiến thức / Quy tắc / Kỹ năng) ---------- */
 const btn = (action, id, label, extra = '') => `<button class="mini-btn${extra ? ' ' + extra : ''}" data-action="${action}" data-id="${esc(id)}">${label}</button>`;
 const excerptHtml = (item, desc) => { let t = plainExcerpt(L.content.get(item.id) || item.content, 400); const rawTi = plainExcerpt(cleanTitle(item.name), 400), ti = rawTi.replace(/…$/, ''); let cut = false; if (ti && t.startsWith(ti)) { t = t.slice(ti.length).trim(); cut = rawTi.endsWith('…'); } t = t.replace(/^[—–:\-\s]+/, '').replace(/^\d+[.)]\s+/, '').replace(/^[-•]\s+/, ''); if (!t || desc === t || desc.includes(t.slice(0, 30))) return ''; return `<p class="uni-excerpt">${cut ? '… ' : ''}${esc(t.slice(0, 220))}</p>`; };
 const PIN_SVG = '<svg class="pin-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>';
 const pinHtml = item => { const lbl = item.pinned ? CHU.boGhim : 'Ghim'; return '<button type="button" class="mini-btn uni-pin' + (item.pinned ? ' on' : '') + '" data-pin="' + esc(item.id) + '" aria-pressed="' + (item.pinned ? 'true' : 'false') + '" aria-label="' + esc(lbl) + '" title="' + esc(lbl) + '">' + PIN_SVG + '</button>'; };
 function formatFullDate(s) {
  if (!s) return '';
  const d = new Date(s);
  if (isNaN(d.getTime())) return String(s);
  if (window.liteLanguage.code === 'en') return fmtDate(s);
  const pad = n => String(n).padStart(2, '0');
  return `${pad(d.getHours())}:${pad(d.getMinutes())} · ${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
 }
 window.formatFullDate = formatFullDate;
 function cardTimeHtml(item) {
  const createdMs = item.created_at ? new Date(item.created_at).getTime() : 0;
  const updatedMs = item.updated_at ? new Date(item.updated_at).getTime() : 0;
  const isNew = window.isItemNew ? window.isItemNew(item) : false;
  const hasModified = !isNew && ((item.edited_after_ingest === true) || (updatedMs && createdMs && (Math.abs(updatedMs - createdMs) > 60000)));
  const cTimeStr = formatFullDate(item.created_at || item.updated_at);
  const uTimeStr = formatFullDate(item.updated_at || item.created_at);
  const author = value => value === 'Không xác định' ? CHU.khongXacDinh : value;
  const cBy = author(item.created_by) || CHU.khongXacDinh;
  const uBy = author(item.updated_by) || cBy;
  const tipTime = CHU.taoBoi + cBy + ' (' + cTimeStr + CHU.suaLanCuoiBoi + uBy + ' (' + uTimeStr + ')';
  const timeIco = hasModified ? I('edit') : I('calendar');
  const actor = hasModified ? uBy : cBy;
  const timeLabel = (actor && actor !== CHU.khongXacDinh ? (actor + ' · ') : '') + (hasModified ? (window.liteLanguage.select(CHU.sua2,"Edited ") + relative(item.updated_at)) : (window.liteLanguage.select(CHU.tao,"Created ") + relative(item.created_at || item.updated_at)));
  return `<span class="uni-time" title="${esc(tipTime)}">${timeIco}<span>${esc(timeLabel)}</span></span>`;
 }
 function uniCard(item, mode = 'active', extraClass = '') {
  const sec = sectionOf(item), cat = SECTION[sec] || CHU.kyNang, icon = SECTION_ICON[sec] || 'puzzle';
  const desc = isStub(item.description) ? (plainExcerpt(L.content.get(item.id) || item.content) || String(item.description || '')) : String(item.description);
  const status = '';
  const pinOn = mode === 'active', pinBtn = pinOn ? pinHtml(item) : '';
  let actions;
  if (mode === 'trash') actions = btn('restore', item.id, I('undo') + CHU.khoiPhuc) + btn('permanent', item.id, I('trash') + CHU.xoaVinhVien, 'danger');
  else if (mode === 'archive') actions = btn('unarchive', item.id, I('undo') + CHU.chuyenVeWorkspace) + btn('trash', item.id, I('trash') + CHU.chuyenVaoThungRac, 'danger');
  else actions = pinBtn +   /* nút Sửa chuyển vào menu 3 chấm cho thẻ gọn; thêm Sao chép cho AI; bỏ nút Khóa vị trí vì đã có kéo-thả sắp xếp */
   `<details class="uni-menu"><summary class="mini-btn uni-more" aria-label="${CHU.themThaoTac}" title="${CHU.themThaoTac}">${I('more')}</summary><div class="uni-menu-pop"><button type="button" class="mini-btn" data-ai-copy-item="${esc(item.id)}">${I('copy')}${CHU.saoChepChoAi2}</button>${btn('edit', item.id, I('edit') + CHU.sua3)}${btn('archive', item.id, I('archive') + CHU.luuTru2)}${btn('trash', item.id, I('trash') + CHU.xoa2, 'danger')}</div></details>`;
  const isNew = window.isItemNew ? window.isItemNew(item) : false;
  const newBadge = isNew ? ('<span class="uni-badge-new">' + CHU.moi + '</span>') : '';
  return `<article class="item-card article-card uni-card${extraClass ? ' ' + extraClass : ''}${pinOn && item.pinned ? ' is-pinned' : ''}" data-card="${esc(item.id)}" data-pin-locked="${item.pin_locked ? '1' : '0'}" draggable="false"><div class="article-kicker"><span class="type-pill uni-cat">${I(icon)}${cat}</span>${newBadge}${status}${cardTimeHtml(item)}</div><h3 class="article-title">${esc(cleanTitle(item.name))}</h3>${desc ? `<p class="article-desc">${esc(desc)}</p>` : ('<p class="article-desc uni-muted">' + CHU.chuaCoMoTa + '</p>')}${excerptHtml(item, desc)}${!item.has_file ? ('<p class="uni-warn">' + CHU.chuaCoNoiDung2 + '</p>') : ''}${labelsHtml(item, mode === 'active')}${mode === 'active' ? suggestedTagsHtml(item) : ''}<div class="item-card-actions uni-actions">${actions}</div></article>`;
 }
 const origCardRaw = window.cardRaw;
 window.cardRaw = function (item, mode = 'active', extraClass = '') { return item && item.type === 'Skill' ? uniCard(item, mode, extraClass) : (origCardRaw ? origCardRaw(item, mode) : ''); };
 const origCard = window.card;
 window.card = function (item, mode = 'active', extraClass = '') { return typeof decorateIcons === 'function' ? decorateIcons(window.cardRaw(item, mode, extraClass)) : window.cardRaw(item, mode, extraClass); };
 const card = (item, mode = 'active', extraClass = '') => window.card(item, mode, extraClass);

 /* ---------- shared list pipeline (category pages + Kho dữ liệu chung) ---------- */
 /* ô tìm kiếm nhãn chỉ hiện khi có HƠN ngưỡng này (12 nhãn trở xuống ẩn, từ 13 mới hiện). Đổi một chỗ này cho cả 5 nơi: menu gắn nhãn trên thẻ tệp, thanh lọc Nhãn, hộp Quản lý nhãn tệp, menu Nhãn Kanban, hộp Quản lý nhãn công việc. */
 window.SCM_NGUONG_TIM_NHAN = 12;
 window.foldVi = s => String(s || '').toLocaleLowerCase('vi').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd');
 function applyFilters(list, q, sort, f, opts = {}) {   /* opts.skipTags bỏ điều kiện nhãn, opts.force = {onlyNew, unclassified, unlinked} giả sử nút đó đang bật (để đếm số kết quả nếu bấm nút) */
  q = String(q || '').trim();
  const force = opts.force || {};
  const onlyNew = force.onlyNew || (f === FL.shared ? !!shared.onlyNew : !!state.onlyNew);
  const isNewFn = window.isItemNew || (() => false);
  const isAi = (f === FL.tasks);   /* Nhật ký công việc AI có bộ lọc nhãn riêng, không dùng chung với Kho dữ liệu */
  const selSet = isAi ? L.aiSel : L.selected, noneOn = isAi ? L.aiNone : F.nolabel;
  const hasTagFilter = !opts.skipTags && (noneOn || (selSet && selSet.size > 0));
  const wantUnclassified = force.unclassified || F.unclassified, wantUnlinked = force.unlinked || F.unlinked;

  const out = window.smartSearch(
   list,
   q,
   x => cleanTitle(x.name) + ' ' + (x.description || '') + ' ' + (L.content.get(x.id) || x.content || '') + ' ' + tagsOf(x.id).map(t => t.name).join(' '),
   x => {
    if (onlyNew && !isNewFn(x)) return false;
    if (wantUnclassified) {
     if (tagsOf(x.id).length > 0) return false;
    }
    if (wantUnlinked) {
     if (!SD.unlinkedSet.has(x.id)) return false;
    }
    if (hasTagFilter) {
     const itemTags = tagsOf(x.id);
     const matchNone = noneOn && itemTags.length === 0;
     const matchTags = selSet.size > 0 && itemTags.some(t => selSet.has(t.id));
     if (!matchNone && !matchTags) return false;
    }
    if (rangeOn(f) && !inRange(f, x.updated_at || x.created_at)) return false;
    return true;
   }
  );
  out.sort(window.itemComparator(sort, x => cleanTitle(x.name)));
  return out;
 }
 const countWith = (list, q, sort, f, force) => applyFilters(list, q, sort, f, {force}).length;   /* số kết quả nếu bấm nút (các bộ lọc khác giữ nguyên) */
 /* có bộ lọc nào đang bật không (để chọn câu thông báo trống đúng) */
 const anyFilterOn = (q, f, isShared) => !!String(q || '').trim() || L.selected.size > 0 || F.nolabel || F.unclassified || F.unlinked || (isShared ? !!shared.onlyNew : !!state.onlyNew) || rangeOn(f);
 /* icon đúng icon sidebar của từng trang; Kho dữ liệu chung có câu mô tả riêng (gom từ mọi thư mục nguồn) */
 const emptyHtml = (filtered, what, ai, icon, hint) => `<div class="empty-state"><div class="empty-icon">${I(icon || 'doc')}</div><h3>${filtered ? CHU.khongTimThayKetQua : CHU.chuaCo + what}</h3><p>${filtered ? CHU.thuTuKhoaKhacHoacBo : (hint || CHU.themTepMdVaoThuMucNguon)}</p>${filtered && (ai ? (L.aiSel.size || L.aiNone) : (L.selected.size || F.nolabel)) ? ('<button class="secondary" data-clear-labels>' + CHU.boLocNhan + '</button>') : ''}</div>`;
 function renderLabelBar(sel) {
  const host = $(sel); if (!host) return;
  if (!L.tags.length) { host.innerHTML = `<button type="button" class="uni-bar-manage" data-open-labels>${CHU.taoNhanDePhanLoai}</button>`; return; }
  let curItems = [];
  if (sel === '#shared-label-bar') curItems = (state.items || []).filter(x => x.type === 'Skill' && (shared.section === 'all' || sectionOf(x) === shared.section));
  else if (sel === '#tk-ai-label-bar') curItems = (state.items || []).filter(x => x.type === 'Skill' && sectionOf(x) === 'tasks');
  else curItems = (state.items || []).filter(x => x.type === 'Skill' && sectionOf(x) === state.skillTab);

  /* số cạnh mỗi nhãn tính trên kết quả theo các bộ lọc còn lại (tìm kiếm, thời gian, Chưa phân loại...), chỉ bỏ điều kiện nhãn */
  const isAiBar = (sel === '#tk-ai-label-bar'), isSharedBar = (sel === '#shared-label-bar');
  const fq = isAiBar ? aiLogsState.q : isSharedBar ? shared.q : state.query, fs = isAiBar ? aiLogsState.sort : isSharedBar ? shared.sort : state.sort, ff = isAiBar ? FL.tasks : isSharedBar ? FL.shared : FL.list;
  curItems = applyFilters(curItems, fq, fs, ff, {skipTags: true});
  const tagCounts = new Map();
  let noneCount = 0;
  for (const x of curItems) {
   const ts = tagsOf(x.id);
   if (!ts.length) noneCount++;
   else for (const t of ts) tagCounts.set(t.id, (tagCounts.get(t.id) || 0) + 1);
  }

  const isAi = (sel === '#tk-ai-label-bar'), selSet = isAi ? L.aiSel : L.selected, noneOn = isAi ? L.aiNone : F.nolabel;
  const q = (L.barQuery || '').toLocaleLowerCase('vi'), n = selSet.size + (noneOn ? 1 : 0);
  const filteredTags = L.tags.filter(t => !q || t.name.toLocaleLowerCase('vi').includes(q) || foldVi(t.name).includes(foldVi(q)));
  filteredTags.sort((a, b) => {
   const ca = tagCounts.get(a.id) || 0, cb = tagCounts.get(b.id) || 0;
   if (ca !== cb) return cb - ca;
   return a.name.localeCompare(b.name, 'vi');
  });

  const noneRow = (!q || CHU.khongGanNhan.includes(q) || 'khong gan nhan'.includes(foldVi(q))) ?
   `<label class="uni-pop-row" style="--tag:var(--muted);"><input type="checkbox" data-filter-tag="__none__"${noneOn ? ' checked' : ''}><i style="background:var(--muted);"></i><span>${CHU.khongGanNhan2}</span><b>${noneCount}</b></label>` : '';

  const rows = filteredTags.map(t => {
   const c = tagCounts.get(t.id) || 0;
   return `<label class="uni-pop-row" style="--tag:${esc(t.color)}"><input type="checkbox" data-filter-tag="${esc(t.id)}"${selSet.has(t.id) ? ' checked' : ''}><i></i><span>${esc(t.name)}</span><b>${c}</b></label>`;
  }).join('');

  const nextBarHtml = `<details class="uni-labelmenu"${L.barOpen ? ' open' : ''}><summary class="uni-labelbtn${n ? ' on' : ''}">${CHU.nhan}${n ? ` <span class="uni-count">${n}</span>` : ''}<span class="uni-caret" aria-hidden="true">${I('chevron-down')}</span></summary><div class="uni-labelmenu-pop">${(L.tags.length > (window.SCM_NGUONG_TIM_NHAN || 12) || noneCount > 0) ? `<input type="text" class="uni-labelmenu-search" data-bar-search placeholder="${window.liteLanguage.select("Tìm kiếm","Search")}" value="${esc(L.barQuery || '')}" autocomplete="off">` : ''}<div class="uni-labelmenu-list">${noneRow}${rows || ('<small class="helper">' + CHU.khongCoNhanPhuHop + '</small>')}</div><div class="uni-labelmenu-foot">${n ? ('<button type="button" class="uni-bar-clear" data-clear-labels>' + CHU.boLoc + '</button>') : '<span></span>'}<button type="button" class="uni-bar-manage" data-open-labels>${I('sliders')} ${CHU.quanLyNhan}</button></div></div></details>`;
  if (!window.scmSwr || !window.scmSwr.sameDom(host, nextBarHtml)) host.innerHTML = nextBarHtml;
  if (L.barFocusSearch) { const si = host.querySelector('[data-bar-search]'); if (si) { si.focus(); const v = si.value.length; si.setSelectionRange(v, v); } L.barFocusSearch = false; }
 }
 const pinFirst = l => {   /* thứ tự ghim dùng chung; mục cũ thiếu pin_order xếp sau theo pinned_at */
  const pins = l.filter(x => x.pinned).sort((a, b) => {
   const ao = a.pin_order == null ? NaN : Number(a.pin_order), bo = b.pin_order == null ? NaN : Number(b.pin_order);
   const ah = Number.isFinite(ao), bh = Number.isFinite(bo);
   if (ah && bh && ao !== bo) return ao - bo;
   if (ah !== bh) return ah ? -1 : 1;
   return String(b.pinned_at || '').localeCompare(String(a.pinned_at || ''));
  });
  return pins.length ? pins.concat(l.filter(x => !x.pinned)) : l;
 };
 const pinCollapsed = () => { try { return localStorage.getItem('scmPinCollapsed') === '1'; } catch (e) { return false; } };
 const pinView = all => all.filter(x => !x.pinned);   /* bài ghim không chiếm chỗ của phân trang bài thường */
 const PIN_CHEV = '<svg class="pin-chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';
 const pinCards = (visible, all, key) => {   /* tiêu đề danh sách và điều khiển sắp xếp thủ công */
  const pins = all.filter(x => x.pinned);
  const total = pins.length;
  const unpinned = all.length - total;
  const col = pinCollapsed();
  const titleOther = CHU.tepKhac + unpinned + CHU.tep;   /* một tên chung "Tệp khác · n tệp" cho mọi tab Tệp; chưa ghim thì không có tiêu đề (tổng số ở dòng Trang x / y · n tệp) */

  if (!total) return visible.map(x => card(x)).join('');
  const head = '<div class="pin-divider pin-head"><button type="button" class="pin-toggle' + (col ? ' is-collapsed' : '') + '" data-pin-toggle aria-expanded="' + (col ? 'false' : 'true') + '">' + PIN_CHEV + PIN_SVG + ('<span>' + CHU.daGhim + ' ') + total + CHU.tep + (col ? CHU.dangThuGon : '') + '</span></button><span class="pin-divider-line"></span></div>';
  const curPage = pagerState[key] || 1;
  if (col) {
   const top = curPage === 1;
   return (top ? head : '<div class="pin-divider pin-head pin-head-sub"><span>' + titleOther + '</span><span class="pin-divider-line"></span></div>') + (visible.length ? (top ? '<div class="pin-divider pin-gap pin-gap-sm"><span>' + titleOther + '</span></div>' : '') + visible.map(x => card(x)).join('') : '');
  }
  const subHead = '<div class="pin-divider pin-head pin-head-sub"><span>' + titleOther + '</span><span class="pin-divider-line"></span></div>';
  if (curPage === 1) {
   const pinsHtml = pins.map(x => card(x, 'active')).join('');
   const gap = unpinned ? '<div class="pin-divider pin-gap"><span>' + titleOther + '</span></div>' : '';
   const othersHtml = visible.map(x => card(x)).join('');
   return head + pinsHtml + gap + othersHtml;
  }
  return subHead + visible.map(x => card(x)).join('');
 };
 const origRenderItems = window.renderItems;
 window.renderItems = function () {
  if (state.type !== 'Skill') { const b = $('#list-label-bar'); if (b) b.replaceChildren(); return origRenderItems(); }
  if (!state._loadedOnce) { window.scmRenderListLoading?.('#item-list', '#item-list-pager'); return; }
  const q = state.query || '';
  const all = pinFirst(applyFilters(state.items.filter(x => x.type === 'Skill' && sectionOf(x) === state.skillTab), q, state.sort, FL.list)), list = pinView(all);
  const key = 'items-Skill-' + state.skillTab, size = gridPageSize(document.querySelector('#item-list')), visible = pageSlice(key, list, size), host = $('#item-list');
  host.classList.remove('mcp-server-grid'); host.classList.add('article-grid');
  const nextHtml = all.length ? pinCards(visible, all, key) : emptyHtml(anyFilterOn(q, FL.list, false), ({projects: window.liteLanguage.select('dự án','projects'), knowledge: CHU.kienThuc3, guides: window.liteLanguage.select('hướng dẫn','guides'), rules: window.liteLanguage.select('quy tắc','rules'), skills: CHU.kyNang3})[state.skillTab] || CHU.mucNao, false, ({projects: 'folder', knowledge: 'doc', guides: 'guide', rules: 'sliders', skills: 'puzzle'})[state.skillTab]);
  if (!window.scmSwr?.sameDom(host, nextHtml)) host.innerHTML = nextHtml;
  (window.__sortCtx = window.__sortCtx || {})[host.id] = {all, list, pkey: key, size};
  renderPager(key, '#item-list-pager', (list.length || all.length), size, state.type !== 'Tool', all.length);   /* số hiện ra là tổng cả thẻ ghim; số trang tính theo thẻ thường; riêng MCP Server ẩn thanh phân trang khi chỉ có 1 trang */
  renderLabelBar('#list-label-bar');
  window.scmSnap?.schedule();
 };
 const aiLogsState = {q: '', sort: 'updated'};
 function renderAiLogs() {
  const wrap = $('#tk-ai-logs-wrap');
  if (!wrap || wrap.classList.contains('hidden')) return;
  if (!state._loadedOnce) { window.scmRenderListLoading?.('#tk-ai-item-list', '#tk-ai-pager'); return; }
  const q = aiLogsState.q || '';
  const sSort = $('#tk-ai-sort'); if (sSort && sSort.value !== aiLogsState.sort) sSort.value = aiLogsState.sort;   /* ô hiển thị luôn theo biến lọc */
  const sQ = $('#tk-ai-search'); if (sQ && sQ.value !== q) sQ.value = q;
  const all = pinFirst(applyFilters(state.items.filter(x => x.type === 'Skill' && sectionOf(x) === 'tasks'), q, aiLogsState.sort, FL.tasks)), list = pinView(all);
  const key = 'items-Skill-tasks', size = gridPageSize(document.querySelector('#tk-ai-item-list')), visible = pageSlice(key, list, size), host = $('#tk-ai-item-list');
  if (!host) return;
  host.classList.remove('mcp-server-grid'); host.classList.add('article-grid');
  const nextHtml = all.length ? pinCards(visible, all, key) : emptyHtml(!!q || L.aiSel.size || L.aiNone || rangeOn(FL.tasks), CHU.nhatKyCongViecAiNao, true, 'history');
  if (!window.scmSwr?.sameDom(host, nextHtml)) {
   host.innerHTML = nextHtml;
   host.querySelectorAll('[data-tag-chip]').forEach(b => b.classList.toggle('on', L.aiSel.has(b.dataset.tagChip)));   /* chip nhãn trên thẻ theo bộ lọc riêng của Nhật ký */
  } else {
   host.querySelectorAll('[data-tag-chip]').forEach(b => b.classList.toggle('on', L.aiSel.has(b.dataset.tagChip)));
  }
  (window.__sortCtx = window.__sortCtx || {})[host.id] = {all, list, pkey: key, size};
  renderPager(key, '#tk-ai-pager', (list.length || all.length), size, true, all.length);
  renderLabelBar('#tk-ai-label-bar');
  window.scmSnap?.schedule();
 }
 window.renderAiItems = renderAiLogs;
 function renderShared() {
  const host = $('#shared-data-list'); if (!host) return;
  document.querySelectorAll('[data-section-filter]').forEach(b => b.classList.toggle('active', b.dataset.sectionFilter === shared.section));
  const sc = $('#shared-cat'); if (sc && sc.value !== shared.section) sc.value = shared.section;
  if (!state._loadedOnce) { window.scmRenderListLoading?.('#shared-data-list', '#shared-data-pager'); return; }
  const docs = state.items.filter(x => x.type === 'Skill');
  const counts = {all: docs.length, projects: 0, knowledge: 0, guides: 0, rules: 0, skills: 0, tasks: 0}; docs.forEach(x => { counts[sectionOf(x)] = (counts[sectionOf(x)] || 0) + 1; });
  for (const k of Object.keys(counts)) { const el = $('#shared-count-' + k); if (el) el.textContent = counts[k]; }
  const isNewFn = window.isItemNew || (() => false);
  const scopedDocs = docs.filter(x => shared.section === 'all' || sectionOf(x) === shared.section);
  const newCount = scopedDocs.filter(isNewFn).length;
  const newShow = countWith(scopedDocs, shared.q, shared.sort, FL.shared, {onlyNew: true});   /* số hiện trên nút = số kết quả nếu bấm (theo các bộ lọc khác đang bật) */
  const newCountEl = $('#shared-count-new');
  const newBtn = $('#shared-filter-new');
  if (newBtn) {
   if (newCount === 0 && shared.onlyNew) shared.onlyNew = false;
   newBtn.classList.toggle('active', !!shared.onlyNew);
   newBtn.classList.toggle('has-new', newShow > 0);
   window.scmSetFilterCount?.(newBtn, newCountEl, newShow, CHU.coNTepMoi);
  } else if (newCountEl) window.scmSetCount?.(newCountEl, newShow, {max: window.SCM_COUNT_MAX?.filter ?? 99, tip: false});
  const unclassCount = scopedDocs.filter(x => tagsOf(x.id).length === 0).length;
  const unclassShow = countWith(scopedDocs, shared.q, shared.sort, FL.shared, {unclassified: true});
  const unclassCountEl = $('#shared-count-unclassified');
  const unclassBtn = $('#shared-filter-unclassified');
  if (unclassBtn) {
   if (unclassCount === 0 && F.unclassified) F.unclassified = false;
   unclassBtn.classList.toggle('active', !!F.unclassified);
   unclassBtn.classList.toggle('has-new', unclassShow > 0);
   window.scmSetFilterCount?.(unclassBtn, unclassCountEl, unclassShow, CHU.coNTepChuaPhanLoai);
  } else if (unclassCountEl) window.scmSetCount?.(unclassCountEl, unclassShow, {max: window.SCM_COUNT_MAX?.filter ?? 99, tip: false});
  const unlinkedBtn = $('#shared-filter-unlinked');
  if (unlinkedBtn) {
   const unlinkedCnt = SD.unlinkedSet ? SD.unlinkedSet.size : 0;
   if (SD._unlinkedLoaded && unlinkedCnt === 0 && F.unlinked) F.unlinked = false;
   unlinkedBtn.classList.toggle('active', !!F.unlinked);
   const unlShow = countWith(scopedDocs, shared.q, shared.sort, FL.shared, {unlinked: true});   /* chỉ đếm tệp chưa liên kết thuộc danh mục đang xem */
   const unlEl = $('#shared-count-unlinked');
   if (SD._unlinkedLoaded) window.scmSetFilterCount?.(unlinkedBtn, unlEl, unlShow, CHU.coNTepChuaLienKet);
   else unlinkedBtn.removeAttribute('title');
   if (!shared.q && !rangeOn(FL.shared) && !L.selected.size && !F.nolabel && !F.unclassified && !F.unlinked && !shared.onlyNew) {
    const fc = {unclassified: unclassShow, new: newShow};
    if (SD._unlinkedLoaded) {
     fc.unlinked = unlShow;
     document.documentElement.classList.remove('filter-counts-pending');
    }
    window.scmSaveFilterCounts?.('shared:' + shared.section, fc);
   } else if (SD._unlinkedLoaded) {
    document.documentElement.classList.remove('filter-counts-pending');
   }
  }
  const all = pinFirst(applyFilters(docs.filter(x => shared.section === 'all' || sectionOf(x) === shared.section), shared.q, shared.sort, FL.shared)), list = pinView(all);
  const sharedSize = gridPageSize($('#shared-data-list')), visible = pageSlice('shared', list, sharedSize);
  const nextHtml = all.length ? pinCards(visible, all, 'shared') : emptyHtml(anyFilterOn(shared.q, FL.shared, true), CHU.duLieuNao, false, 'layers', CHU.themTepMdVaoBatKyThuMucNguon);
  if (!window.scmSwr?.sameDom(host, nextHtml)) host.innerHTML = nextHtml;
  (window.__sortCtx = window.__sortCtx || {})[host.id] = {all, list, pkey: 'shared', size: sharedSize};
  renderPager('shared', '#shared-data-pager', (list.length || all.length), sharedSize, true, all.length);
  renderLabelBar('#shared-label-bar');
  window.__uniShared = {list: all, q: shared.q, section: shared.section};   /* cho chế độ 'Chọn bài cho AI' dùng đúng danh sách đã lọc */
  if (window.__afterShared) window.__afterShared();
  window.scmSnap?.schedule();
 }
 pagerRenderers.shared = renderShared;
 /*<chung>*/
 Object.assign(SD, {$, esc, call, say, SECTION, SECTION_ICON, PALETTE, L, shared, F, FL, DAY, ymd, rangeOf, rangeOn, inRange,
  mcpState, I, cleanTitle, plainExcerpt, isStub, tagsOf, sectionOf, labelsHtml, btn, card, pinCollapsed, aiLogsState, applyFilters, countWith});
 /*</chung>*/
})();
