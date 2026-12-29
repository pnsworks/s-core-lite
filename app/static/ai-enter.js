/* Mục "Hướng dẫn S Core" ở đầu trang Tổng quan + nút "Sao chép cho AI" trên từng bài (menu 3 chấm và cửa sổ xem bài).
   - Nút chính ở Tổng quan: sao chép lời nhắc, dán vào AI chạy trên máy bạn là nó tự đọc trang bắt đầu (Quy tắc 0) rồi mới làm.
   - Nút "Sao chép cho AI" trên từng card (trong menu 3 chấm) và trong cửa sổ xem bài: sao chép nhanh lệnh đọc riêng bài đó.
   - Nút "Sửa lời nhắc": Chủ sở hữu tự sửa CHỮ trong lời nhắc. Các đoạn lệnh (curl, địa chỉ) hiện mờ, viền nét đứt
     và không sửa/xóa/di chuyển được; chỉ phần chữ giữa các lệnh được lưu (bảng app_settings qua /api/ai-prompt). */
(() => {
 'use strict';
 if (window.__aiEnterLoaded) return; window.__aiEnterLoaded = true;
 const $ = s => document.querySelector(s);
 const say = (m, bad = false) => { try { toast(m, bad); } catch (e) { console[bad ? 'error' : 'log'](m); } };
 const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
 const allItems = () => (typeof state !== 'undefined' && state.items) ? state.items.concat(state.archived || [], state.trash || []) : [];
 const nameOf = id => {
  const it = allItems().find(x => x.id === id);
  if (it && it.name) return String(it.name).replace(/^\s*#{1,6}\s*/, '').trim();
  const vt = $('#skill-view-title');
  if (vt && $('#skill-view-modal')?.dataset.docId === id && vt.textContent.trim()) return vt.textContent.trim();
  return id.slice(0, 8);
 };

 async function copy(text, okMsg) {
  try { await navigator.clipboard.writeText(text); say(okMsg); }
  catch (e) {
   const ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
   document.body.appendChild(ta); ta.select();
   try { document.execCommand('copy'); say(okMsg); } catch (err) { say(CHU.khongSaoChepDuocHayChon, true); }
   ta.remove();
  }
 }

 /* ================= LỜI NHẮC: chữ sửa được + lệnh bị khóa ================= */
 /* Các đoạn CHỮ (giữa các lệnh). Mã đoạn khớp với PROMPT_KEYS ở máy chủ (ai_start_api.py). */
 const DEF = {
  a: CHU.banVaoCoreCuaMinh,
  b: CHU.chay,
  c: CHU.docKyRoiBaoMinh1,
  d1: '', d2: '', d3: '',
  s1: CHU.docGiupMinhBaiTrongCore,
  s2: CHU.trongCoreLenh,
  s3: '', s4: '', s5: ''
 };
 /* Mỗi khối: các đoạn chữ (runs) xen kẽ với các lệnh bị khóa (locks); runs luôn nhiều hơn locks đúng 1. */
 const BLOCKS = [
  { key: 'b1', label: CHU.loiNhacTongQuan, preId: 'ai-edit-pre', runs: ['a', 'b', 'c'], locks: ['origin', 'start'], kind: 'rich' },
  { key: 'b2', label: CHU.loiNhacDoc1Bai, preId: 'ai-edit-pre-item', runs: ['s1', 's2', 's3'], locks: ['title', 'itemCmd'], kind: 'rich' }
 ];
 const PROMPT = { texts: {} };           // phần Chủ sở hữu đã sửa (chỉ chữ), lấy từ máy chủ
 const textsNow = () => Object.assign({}, DEF, PROMPT.texts);
 const curlCommand = /Windows/i.test(navigator.userAgent) ? 'curl.exe -sS' : 'curl -sS';
 const lockText = id => {
  const o = location.origin;
  return { origin: o, start: curlCommand + ' "' + o + window.liteLanguage.url('/api/ai-start') + '"', find: curlCommand + ' "' + o + CHU.apiAiFindQTuKhoa, read: curlCommand + ' "' + o + CHU.apiAiReadIdMa,
           title: CHU.tenBaiPlaceholder, itemCmd: curlCommand + ' "' + o + '/api/ai-read?lang=' + window.liteLanguage.code + '&id=' + window.liteLanguage.select('MÃ','ID') + '"' }[id];
 };
 /* Ghép lời nhắc. T = các đoạn chữ; ctx = {origin, title, id}. */
 function compose(variant, T, ctx) {
  const o = ctx.origin;
  return T.a + o + T.b + curlCommand + ' "' + o + window.liteLanguage.url('/api/ai-start') + '"' + T.c;
 }
 function composeItem(T, ctx) {
  const cmd = curlCommand + ' "' + ctx.origin + window.liteLanguage.url('/api/ai-read?id=' + ctx.id) + '"';
  return T.s1 + ctx.title + T.s2 + cmd + T.s3;
 }
 async function loadPrompt() {
  try { const d = await (await fetch('/api/ai-prompt')).json(); PROMPT.texts = (d && d.texts) || {}; } catch (e) { PROMPT.texts = {}; }
  flagEdited();
 }
 const syncEditBtn = open => {
  const b = $('#ai-edit-btn'); if (!b) return;
  const isOpen = typeof open === 'boolean' ? open : Boolean($('#ai-edit') && !$('#ai-edit').classList.contains('hidden'));
  b.classList.toggle('is-open', isOpen);
  b.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
  b.innerHTML = esc(CHU.suaLoiNhac) + ' <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#' + (isOpen ? 'i-chevron-up' : 'i-chevron-down') + '"/></svg></span>';
 };
 const flagEdited = () => syncEditBtn();

 /* ---------- trình sửa ---------- */
 const lockSpan = id => '<span class="ai-lock" contenteditable="false" draggable="false" data-lock="' + id + ('" title="' + CHU.dayLaLenhKhongSuaDuoc + '">') + esc(lockText(id)) + '</span>';
 const richHtml = (blk, T) => blk.runs.map((rid, i) => esc(T[rid]) + (blk.locks[i] ? lockSpan(blk.locks[i]) : '')).join('');
 function parseRich(box) {   // đọc hộp: trả các đoạn chữ và danh sách lệnh theo thứ tự
  const runs = [''], locks = [];
  const walk = node => node.childNodes.forEach(ch => {
   if (ch.nodeType === 3) runs[runs.length - 1] += ch.nodeValue;
   else if (ch.nodeType === 1) {
    if (ch.classList && ch.classList.contains('ai-lock')) { locks.push(ch.dataset.lock); runs.push(''); }
    else if (ch.tagName === 'BR') runs[runs.length - 1] += '\n';
    else { const cur = runs[runs.length - 1]; if (cur && !cur.endsWith('\n')) runs[runs.length - 1] += '\n'; walk(ch); }
   }
  });
  walk(box);
  runs[runs.length - 1] = runs[runs.length - 1].replace(/\n+$/, '');   // dấu xuống dòng thừa ở cuối hộp chỉ để giữ chỗ cho con trỏ
  return { runs: runs.map(s => s.replace(/\u00a0/g, ' ')), locks };
 }
 const blkOf = box => BLOCKS.find(b => b.key === box.dataset.blk);
 function caretEnd(box) { const s = window.getSelection(), r = document.createRange(); r.selectNodeContents(box); r.collapse(false); s.removeAllRanges(); s.addRange(r); }
 function insertAtCaret(box, text) {
  box.focus();
  const sel = window.getSelection(); let range = sel.rangeCount ? sel.getRangeAt(0) : null;
  if (!range || !box.contains(range.commonAncestorContainer)) { range = document.createRange(); range.selectNodeContents(box); range.collapse(false); }
  range.deleteContents();
  let atEnd = false;   // đang ở cuối hộp? (sau con trỏ không còn chữ hay lệnh nào)
  try { const t = document.createRange(); t.selectNodeContents(box); t.setStart(range.endContainer, range.endOffset); atEnd = t.toString() === ''; } catch (e) { /* bỏ qua */ }
  const node = document.createTextNode(atEnd && text.endsWith('\n') ? text + '\n' : text); range.insertNode(node);   // dấu xuống dòng cuối giữ chỗ cho dòng mới; bị bỏ khi đọc (parseRich)
  range.setStart(node, text.length); range.collapse(true); sel.removeAllRanges(); sel.addRange(range);
 }
 function checkBox(box) {   // đúng thứ tự và đủ lệnh thì nhận, sai thì trả lại bản trước (không cho làm hỏng lệnh)
  const blk = blkOf(box), p = parseRich(box);
  if (p.locks.join(',') !== blk.locks.join(',') || p.runs.length !== blk.runs.length) {
   box.innerHTML = box.dataset.good; caretEnd(box);
   say(CHU.phanChuMoLaLenhKhong, true); return false;
  }
  box.dataset.good = box.innerHTML; return true;
 }
 function editorTexts() {   // chữ đang có trong trình sửa (chưa lưu)
  const T = textsNow();
  document.querySelectorAll('#ai-edit [data-blk]').forEach(el => {
   const blk = blkOf(el);
   const p = parseRich(el); blk.runs.forEach((rid, i) => { T[rid] = p.runs[i]; });
  });
  return T;
 }
 let _editSnap = null;
 function _readEditState() {
  const T = editorTexts();
  return JSON.stringify(BLOCKS.flatMap(b => b.runs.map(rid => T[rid])));
 }
 function _syncSaveBtn() {
  const btn = $('#ai-edit [data-ai="edit-save"]');
  if (!btn) return;
  const dirty = Boolean(_editSnap !== null && _readEditState() !== _editSnap);
  btn.classList.toggle('hidden', !dirty);
 }
 const updatePreview = () => {
  const T = editorTexts();
  const pre = $('#ai-edit-pre');
  if (pre) pre.textContent = compose('plain', T, { origin: location.origin });
  const preItem = $('#ai-edit-pre-item');
  if (preItem) preItem.textContent = composeItem(T, { origin: location.origin, title: CHU.tenBaiMau, id: 'MÃ' });
  _syncSaveBtn();
 };
 function buildEditor() {
  const host = $('#ai-edit'); if (!host) return;
  const T = textsNow();
  const caret = '<span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>';
  host.innerHTML = ('<div class="ai-edit-head"><p>' + CHU.chuBinhThuongLaPhanBan + ' <span class="ai-lock demo">' + CHU.chuMoVienNetDut + '</span> ' + CHU.laLenhKhongSuaKhongXoa + ' <b>' + CHU.luu + '</b>.</p></div>') +
   BLOCKS.map(blk => '<div class="ai-edit-card"><div class="ai-edit-label">' + blk.label + '</div><div class="ai-edit-field"><div class="ai-edit-box" contenteditable="true" spellcheck="false" data-blk="' + blk.key + '">' + richHtml(blk, T) + '</div><div class="ai-edit-pre-wrap"><button type="button" class="mini-btn ai-edit-pre-toggle" data-ai-pre="' + blk.preId + '" aria-expanded="false"><span>' + esc(CHU.xemTruoc) + '</span>' + caret + '</button><pre class="ai-edit-pre hidden" id="' + blk.preId + '"></pre></div></div></div>').join('') +
   ('<div class="ai-edit-actions"><button type="button" class="secondary btn-cancel" data-ai="edit-close">' + CHU.huy + '</button><button type="button" class="primary hidden" data-ai="edit-save">' + CHU.luu + '</button></div>');
  host.querySelectorAll('div[data-blk]').forEach(b => { b.dataset.good = b.innerHTML; });
  _editSnap = _readEditState();
  updatePreview();
 }
 function syncPanelFocus() {
  const wrap = $('#tk-board-wrap');
  const anyOpen = Boolean(($('#ai-edit') && !$('#ai-edit').classList.contains('hidden')) || ($('#ai-tech-box') && !$('#ai-tech-box').classList.contains('hidden')));
  if (wrap) wrap.classList.toggle('tk-ai-panel-open', anyOpen);
  if (window.__TK && typeof window.__TK.syncTaskTabs === 'function') window.__TK.syncTaskTabs();
 }
 function closeTech() {
  const bx = $('#ai-tech-box'); if (bx) bx.classList.add('hidden');
  const tb = $('[data-ai="toggle-tech"]');
  if (tb) {
   tb.classList.remove('is-open');
   tb.setAttribute('aria-expanded', 'false');
   tb.innerHTML = CHU.chiTietKyThuat + ' <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>';
  }
  syncPanelFocus();
 }
 function openEditor() { const host = $('#ai-edit'); if (!host) return; closeTech(); buildEditor(); host.classList.remove('hidden'); syncEditBtn(true); syncPanelFocus(); host.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
 function closeEditor() { const host = $('#ai-edit'); if (host) host.classList.add('hidden'); syncEditBtn(false); syncPanelFocus(); }
 async function saveEditor() {
  const T = editorTexts(), custom = {};
  Object.keys(DEF).forEach(k => { if (T[k] !== DEF[k]) custom[k] = T[k]; });
  try {
   const r = await fetch('/api/ai-prompt', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ texts: custom }) });
   const d = await r.json().catch(() => ({}));
   if (!r.ok) throw new Error(d.error || CHU.khongLuuDuocLoiNhac);
   PROMPT.texts = d.texts || {}; flagEdited(); buildEditor();
   say(Object.keys(PROMPT.texts).length ? CHU.daLuuNutSaoChepLoi : CHU.daLuuLoiNhacDangLa);
  } catch (err) { say(err.message, true); }
 }
 /* bảo vệ các lệnh trong hộp sửa */
 document.addEventListener('keydown', e => {
  const box = e.target.closest && e.target.closest('div.ai-edit-box[contenteditable]');
  if (!box) return;
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === 'Enter') { e.preventDefault(); insertAtCaret(box, '\n'); checkBox(box); updatePreview(); }
 }, true);
 document.addEventListener('paste', e => {
  const box = e.target.closest && e.target.closest('div.ai-edit-box[contenteditable]');
  if (!box) return;
  e.preventDefault();
  const t = ((e.clipboardData || window.clipboardData).getData('text/plain') || '').replace(/\r\n?/g, '\n');
  insertAtCaret(box, t); checkBox(box); updatePreview();
 }, true);
 ['drop', 'dragstart', 'dragover'].forEach(ev => document.addEventListener(ev, e => { if (e.target.closest && e.target.closest('#ai-edit .ai-edit-box')) e.preventDefault(); }, true));
 document.addEventListener('input', e => {
  const box = e.target.closest && e.target.closest('#ai-edit [data-blk]');
  if (!box) return;
  if (!checkBox(box)) return;
  updatePreview();
 });

 /* ---------- tạo lời nhắc cho Tổng quan và cho từng bài ---------- */
 function runPrompt() {
  return compose('plain', textsNow(), { origin: location.origin });
 }
 function copyItemForAi(id) {
  if (!id) return;
  const text = composeItem(textsNow(), { origin: location.origin, title: nameOf(id), id: encodeURIComponent(id) });
  return copy(text, CHU.daSaoChepBaiChoAi);
 }

 /* ---------- sự kiện ---------- */
 document.addEventListener('click', async e => {
  if (window.isDragSelecting && window.isDragSelecting()) return;
  const tp = e.target.closest && e.target.closest('[data-ai-pre]');
  if (tp) {
   const pre = $('#' + tp.dataset.aiPre);
   if (pre) {
    const hid = pre.classList.toggle('hidden');
    tp.setAttribute('aria-expanded', hid ? 'false' : 'true');
    tp.innerHTML = '<span>' + esc(hid ? CHU.xemTruoc : CHU.anXemTruoc) + '</span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#' + (hid ? 'i-chevron-down' : 'i-chevron-up') + '"/></svg></span>';
   }
   return;
  }
  const cp = e.target.closest && e.target.closest('[data-ai-copy-item]');
  if (cp) {
   e.preventDefault(); e.stopPropagation();
   const det = cp.closest('details.uni-menu'); if (det) det.removeAttribute('open');
   return copyItemForAi(cp.dataset.aiCopyItem);
  }
  const b = e.target.closest && e.target.closest('[data-ai]'); if (!b) return;
  const k = b.dataset.ai;
  if (k === 'copy-run') {
   try {
    return copy(runPrompt(), CHU.daSaoChepLoiNhacCho);
   } catch (err) { return say(err.message, true); }
  }
  if (k === 'edit') { const host = $('#ai-edit'); return host && !host.classList.contains('hidden') ? closeEditor() : openEditor(); }
  if (k === 'toggle-tech') { const bx = $('#ai-tech-box'); if (bx) { const willOpen = bx.classList.contains('hidden'); if (willOpen) closeEditor(); bx.classList.toggle('hidden'); const isHid = bx.classList.contains('hidden'); b.classList.toggle('is-open', !isHid); b.setAttribute('aria-expanded', isHid ? 'false' : 'true'); b.innerHTML = (CHU.chiTietKyThuat + ' <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#') + (isHid ? 'i-chevron-down' : 'i-chevron-up') + '"/></svg></span>'; syncPanelFocus(); } return; }
  if (k === 'edit-save') return saveEditor();
  if (k === 'edit-close') return closeEditor();
 }, true);
 /* ---------- nút 'Sao chép cho AI' trong cửa sổ xem bài ---------- */
 (function setupViewerCopyAi() {
  const modal = $('#skill-view-modal'), edit = $('#skill-view-edit'); if (!modal || !edit) return;
  const btn = document.createElement('button');
  btn.type = 'button'; btn.id = 'skill-view-copy-ai'; btn.className = 'secondary hidden';
  btn.innerHTML = '<svg class="ico"><use href="#i-copy"/></svg> ' + esc(CHU.saoChepChoAi);
  edit.parentNode.insertBefore(btn, edit);
  const paint = () => {
   const id = modal.dataset.docId || edit.dataset.id || '';
   btn.classList.toggle('hidden', !id);
  };
  btn.addEventListener('click', () => {
   const id = modal.dataset.docId || edit.dataset.id || '';
   if (id) copyItemForAi(id);
  });
  new MutationObserver(() => { if (!modal.classList.contains('hidden')) paint(); }).observe(modal, { attributes: true, attributeFilter: ['class', 'data-doc-id'] });
  new MutationObserver(paint).observe(edit, { attributes: true, attributeFilter: ['data-id'] });
  paint();
 })();
 window.__copyItemForAi = copyItemForAi;
 window.__closeAiPanels = () => { closeEditor(); closeTech(); };
 window.__aiEditorKit = { parseRich, insertAtCaret, caretEnd };   // dùng chung cho trình sửa lời nhắc của tab Công việc
 loadPrompt();
})();
