/* Kho dữ liệu chung: Tổng quan và Sao lưu dữ liệu (tách từ shared-data.js). Biến dùng chung: window.__SD */
(() => {
 'use strict';
 /*<chung>*/
 const SD = window.__SD; if (!SD || SD.__p4) return; SD.__p4 = true;
 const {$, esc, call, say, SECTION, SECTION_ICON, L, I, cleanTitle, plainExcerpt, isStub, sectionOf, btn} = SD;
 Object.assign(SD, {actKeepLoad, autoLoad, updateBackupSummary, restoreBkTabs});
 /*</chung>*/
 /* ---------- Tổng quan ---------- */
 window.renderOverview = function () {
  if (!state._loadedOnce) { window.scmRenderListLoading?.('#recent-list', '#recent-pager', CHU.dangTai); return; }
  const active = state.items;
  const set = (id, v) => { const el = $(id); if (el) el.textContent = v; };
  set('#stat-skills', active.filter(x => x.type === 'Skill').length); set('#stat-mcp', active.filter(x => x.type === 'Tool').length); set('#stat-trash', state.trash.length);
  const recent = active.filter(x => x.type === 'Skill').slice().sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at));
  const row = x => {
   const isSkill = x.type === 'Skill', sec = isSkill ? sectionOf(x) : '', label = isSkill ? (SECTION[sec] || CHU.kyNang) : CHU.congCuKetNoi, icon = isSkill ? (SECTION_ICON[sec] || 'puzzle') : 'plug';
   const sub = isSkill ? (isStub(x.description) ? plainExcerpt(L.content.get(x.id) || x.content, 90) : x.description) : (x.description || CHU.ketNoiMcp);
   return `<div class="recent-row" ${isSkill ? `data-action="skill-view" data-id="${esc(x.id)}"` : 'data-goto="Tool"'}><div class="record-icon">${I(icon)}</div><div class="record-main"><strong>${esc(cleanTitle(x.name))}</strong><small>${esc(relative(x.updated_at))} · ${esc(sub)}</small></div><span class="status-pill uni-cat-pill">${esc(label)}</span></div>`;
  };
  const host = $('#recent-list');
  const nextHtml = recent.length ? pageSlice('recent', recent, 6).map(row).join('') : ('<div class="empty-state"><h3>' + CHU.chuaCoTepNao + '</h3><p>' + CHU.themTepMoiVaoThuMuc + '</p></div>');
  if (host && !window.scmSwr?.sameDom(host, nextHtml)) host.innerHTML = nextHtml;
  renderPager('recent', '#recent-pager', recent.length, 6);
 };
 if (state.page === 'overview' && state._loadedOnce) window.renderOverview();

 /* ---------- Nhật ký hoạt động: Vietnamese details + icons ---------- */
 const REASON = {baseline: CHU.banGoc, updated: CHU.capNhat, before_restore: CHU.truocKhiKhoiPhuc2, before_update: CHU.truocKhiCapNhat, imported: CHU.nhapVao};
 const VI = [
  [/^Created locally$/i, CHU.taoMoiTrenMayNay],
  [/^Metadata and managed file preserved for recovery$/i, CHU.daChuyenTepVaoThungRac2],
  [/^Metadata and managed content saved$/i, CHU.daLuuThongTinVaNoi2],
  [/^Metadata and managed content saved; version v(\d+)$/i, m => CHU.daLuuThongTinVaNoi + m[1]],
  [/^Managed content (?:file )?and record permanently deleted; Skill folder removed$/i, CHU.daXoaVinhVienNoiDung2],
  [/^Managed content (?:file )?and record permanently deleted$/i, CHU.daXoaVinhVienNoiDung],
  [/^Enabled state changed; Tool suppression lasts until next backend startup$/i, CHU.daDoiTrangThaiBatTat2],
  [/^Enabled state changed$/i, CHU.daDoiTrangThaiBatTat],
  [/^MCP session closed; automatic retries paused until next backend startup$/i, CHU.daDongPhienMcpTuKet],
  [/^MCP session closed; configuration and Keychain secret preserved$/i, CHU.daDongPhienMcpCauHinh],
  [/^Streamable HTTP MCP \w+; protocol=([^;]+); tools=(\d+)$/i, m => CHU.ketNoiQuaMangHttpGiao + m[1] + ' · ' + m[2] + CHU.congCu2],
  [/^MCP stdio; protocol=([^;]+); tools=(\d+)$/i, m => CHU.ketNoiChayTrenMayGiao + m[1] + ' · ' + m[2] + CHU.congCu2],
  [/^MCP tool called: ([^;]+); result_isError=(True|False)$/i, m => CHU.goiCongCu + m[1] + ' · ' + (m[2] === 'True' ? CHU.ketQuaBaoLoi : CHU.thanhCong)],
  [/^v(\d+); reason=([^;]+); files=(\d+); sha256=\w+$/i, m => CHU.phienBan2 + m[1] + ' (' + (REASON[m[2]] || m[2]) + ') · ' + m[3] + CHU.tep],
  [/^Restored v(\d+)$/i, m => CHU.daKhoiPhucPhienBan2 + m[1]],
  [/^Imported from JSON$/i, CHU.nhapTuTepJson],
  [/^File preserved$/i, CHU.daLuuTruGiuNguyenTep],
  [/^Returned to active Workspace$/i, CHU.daChuyenTepVeWorkspace],
  [/^Restored to active workspace$/i, CHU.daKhoiPhucTepVeWorkspace],
  [/^Database backup created: (.+)$/i, m => CHU.daTaoBanSaoLuuDatabase + m[1]],
  [/^((?:s-core-db|workspace-full)-[^;]+\.zip); files=(\d+); bytes=(\d+)$/i, m => m[1] + ' · ' + m[2] + CHU.tepDungLuongGoc + (Number(m[3]) / 1048576).toFixed(1) + ' MB']
 ];
 function viDetail(raw) {
  const s = String(raw || '');
  if (s.startsWith('{')) { try { const j = JSON.parse(s); if (typeof j.ok === 'boolean') return j.ok ? CHU.endpointPhanHoiBinhThuong : CHU.endpointKhongPhanHoiDung + (j.message ? ' · ' + j.message : ''); } catch (e) {} }
  for (const [re, f] of VI) { const m = s.match(re); if (m) return typeof f === 'function' ? f(m) : f; }
  return s;
 }
 const ACT_ICON = {created: 'plus', updated: 'edit', archived: 'archive', unarchived: 'undo', trashed: 'trash', restored: 'undo', duplicated: 'copy', permanently_deleted: 'trash', backup: 'database-history', full_backup: 'database-history', backup_deleted: 'trash', backup_renamed: 'edit', backup_settings: 'history', activity_settings: 'history', activity_purged: 'trash', workspace_restored: 'database-history', enabled: 'power', disabled: 'power', connection_test: 'zap', link_created: 'link', link_deleted: 'link', imported: 'download', mcp_tool_called: 'zap', pns_flow: 'arrow', pns_history_imported: 'history', skill_version_created: 'history', skill_version_restored: 'undo', skill_imported: 'download', mcp_connected: 'plug', mcp_disconnected: 'plug', initialized: 'check', task_updated: 'edit', task_moved: 'arrow', task_answered: 'check', task_reopened: 'undo'};
 const ACT_TONE = {permanently_deleted: 'bad', trashed: 'warn', mcp_connected: 'ok', mcp_disconnected: 'muted', disabled: 'muted', full_backup: 'ok', backup_deleted: 'warn', backup: 'ok', workspace_restored: 'warn'};
 const pad2 = n => String(n).padStart(2, '0');
 const fmtActTime = iso => {
  if (!iso) return '—';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return String(iso);
  if (window.liteLanguage.code === 'en') return d.toLocaleString('en-US', {dateStyle:'medium',timeStyle:'medium'});
  return pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds()) + ' · ' + pad2(d.getDate()) + '/' + pad2(d.getMonth() + 1) + '/' + d.getFullYear();
 };
 window.activityRowHtml = function (x) {
  const labels = {initialized: CHU.khoiTaoWorkspace, created: CHU.daTao, updated: CHU.daCapNhat, archived: CHU.daChuyenTepVaoLuuTru, unarchived: CHU.daKhoiPhucTepKhoiLuu, trashed: CHU.daChuyenTepVaoThungRac, restored: CHU.daKhoiPhucTep, duplicated: CHU.daNhanBan, permanently_deleted: CHU.daXoaVinhVienTep, pinned: CHU.daGhimTep, unpinned: CHU.daBoGhimTep, task_created: CHU.daTaoCongViec, task_claimed: CHU.aiNhanCongViec, task_handoff: CHU.banGiaoCongViec, task_updated: CHU.daCapNhatCongViec, task_moved: CHU.daDoiCotCongViec, task_answered: CHU.ownerDaTraLoiCongViec, task_reopened: CHU.daMoLaiCongViec, task_trashed: CHU.daChuyenCongViecVaoThung, task_restored: CHU.daKhoiPhucCongViec, task_purged: CHU.daXoaVinhVienCongViec, backup: CHU.daSaoLuuDatabase, full_backup: CHU.daSaoLuuToanWorkspace, backup_deleted: CHU.daXoaBanSaoLuu, backup_renamed: CHU.daDoiTenBanSaoLuu, backup_settings: CHU.daDoiCaiDatSaoLuu, activity_settings: CHU.daDoiCaiDatDonNhat, activity_purged: CHU.daDonNhatKyCu, workspace_restored: CHU.daKhoiPhucToanWorkspace, enabled: CHU.daBat, disabled: CHU.daTat, connection_test: CHU.kiemTraEndpoint, link_created: CHU.daTaoLienKet, link_deleted: CHU.daGoLienKet, imported: CHU.daNhapJson, mcp_tool_called: CHU.daGoiCongCuMcp, pns_flow: CHU.lenhSystemFlow, pns_history_imported: CHU.lichSuSystemFlowNhapTu, skill_version_created: CHU.daLuuPhienBan, skill_version_restored: CHU.daKhoiPhucPhienBan, skill_imported: CHU.daNhapNoiDung, mcp_connected: CHU.daKetNoiMcp, mcp_disconnected: CHU.daNgatKetNoiMcp};
  activityRowById.set(String(x.id), x);
  const isTech = (x.action === 'pns_flow' || x.action === 'pns_history_imported' || x.action === 'mcp_tool_called') && Boolean(x.metadata_json && x.metadata_json !== '{}');
  const details = isTech ? '<details class="activity-details" data-activity-detail="' + esc(x.id) + ('"><summary>' + CHU.chiTiet + ' <span class="uni-caret" aria-hidden="true">') + I('chevron-down') + '</span></summary></details>' : '';
  const tone = ACT_TONE[x.action] || '';
  if (x.action === 'full_backup' && /-auto-/.test(x.detail || '')) labels.full_backup = CHU.daTuDongSaoLuuToan;
  return '<div class="activity-row" data-activity-row="' + esc(x.id) + '"><div class="activity-mark' + (tone ? ' tone-' + tone : '') + '">' + I(ACT_ICON[x.action] || 'history') + '</div><div class="activity-main"><strong>' + esc(labels[x.action] || x.action) + ' · ' + esc((cleanTitle(x.item_name) === 'Workspace' ? 'S Core' : cleanTitle(x.item_name)) || 'S Core') + '</strong><p>' + esc(viDetail(window.liteLanguage.activityDetail(x))) + '</p>' + details + '</div><time class="activity-time">' + esc(fmtActTime(x.created_at)) + '</time></div>';
 };

 /* ---------- Sao lưu dữ liệu: summary on top ---------- */
 async function fillStorageLine() {
  const el = $('#storage-summary-line'); if (!el) return;
  try {
   const s = await call('/api/storage/usage'), parts = Object.fromEntries((s.parts || []).map(p => [p.key, p.bytes]));
   el.textContent = CHU.duLieu + formatBytes(s.data_total_bytes) + CHU.banSaoLuu3 + formatBytes(parts.backups || 0) + CHU.oDiaConTrong + formatBytes(s.disk.free_bytes);
  } catch (e) { el.textContent = CHU.khongDocDuocThongKeDung; }
 }
 function setupStorageCollapse() {
  const panel = document.querySelector('.storage-usage-panel'); if (!panel || $('#storage-collapse-bar')) return;
  const head = panel.querySelector('.storage-dashboard-head'); if (!head) return;
  const bar = document.createElement('div'); bar.id = 'storage-collapse-bar'; bar.className = 'storage-collapse-bar';
  bar.innerHTML = ('<span id="storage-summary-line" class="storage-summary-line">' + CHU.dangDocDungLuong + '</span>');
  /* bỏ dòng tóm tắt (trùng với chú thích hai biểu đồ), không chèn thanh này nữa */
 }

 /* ---------- Nhật ký: dọn dòng cũ (hai số ngày) ---------- */
 let actKeep = window.scmSwr?.get('act_keep') || null;
 const nfmt = n => Number(n || 0).toLocaleString(window.liteLanguage.locale);
 function actKeepRender() {
  const host = $('#activity-keep-row'); if (!host) return;
  if (!actKeep) { if (!window.scmSwr || !window.scmSwr.sameDom(host, '')) host.innerHTML = ''; const cn0 = $('#activity-counts-note'); if (cn0) cn0.textContent = ''; return; }
  const s = actKeep;
  const nextHtml = ('<div class="auto-row"><div style="display:inline-flex;align-items:center;gap:6px"><strong>' + CHU.tuDongDonNhatKyCu + '</strong><span class="auto-note-inline">' + CHU.xoaCuNhatTruoc + '</span></div><span class="auto-sep">·</span><span class="auto-keep">' + CHU.nhatKyKyThuatGiu + ' <input type="number" id="act-tech-days" min="1" max="3650" step="1" value="') + s.tech_days + ('"> ' + CHU.ngay + '</span><span class="auto-sep">·</span><span class="auto-keep">' + CHU.nhatKyQuanTrongGiu + ' <input type="number" id="act-keep-days" min="1" max="3650" step="1" value="') + s.important_days + ('"> ' + CHU.ngay + '</span></div>');
  if (!window.scmSwr || !window.scmSwr.sameDom(host, nextHtml)) host.innerHTML = nextHtml;
  /* dòng đếm không còn hàng riêng: hiện trong ngoặc ngay sau "Hiện lịch sử kỹ thuật chi tiết" như lời giải thích */
  const cn = $('#activity-counts-note'); if (cn) cn.textContent = CHU.hienCo + nfmt(s.technical_count) + CHU.dongKyThuatVa + nfmt(s.important_count) + CHU.dongQuanTrong;
  window.scmRestoreContentScroll?.();
 }
 async function actKeepLoad() {
  if (actKeep) actKeepRender();
  try {
   const next = await call('/api/activity-settings');
   actKeep = next;
   window.scmSwr?.set('act_keep', next);
  } catch (e) { if (!actKeep) actKeep = null; }
  actKeepRender();
  window.scmSnap?.schedule();
 }
 /* mở thẳng trang Nhật ký bằng đường dẫn thì cũng tải hàng cài đặt dọn nhật ký (trước đây chỉ tải khi chuyển trang) */
 { const ap = document.getElementById('activity-page'); if (ap && !ap.classList.contains('hidden')) actKeepLoad(); }
 document.addEventListener('change', async e => {
  const t = e.target; if (!t.closest || !t.closest('#activity-keep-row')) return;
  try { actKeep = await call('/api/activity-settings', {method: 'POST', body: JSON.stringify({tech_days: Number($('#act-tech-days').value), important_days: Number($('#act-keep-days').value)})}); window.scmSwr?.set('act_keep', actKeep); say(CHU.daLuuSeDonTheoSo); }
  catch (err) { say(err.message, true); try { actKeep = await call('/api/activity-settings'); window.scmSwr?.set('act_keep', actKeep); } catch (e2) {} }
  actKeepRender();
 });

 let autoSt = window.scmSwr?.get('bk_auto_st') || null;
 async function autoLoad() {
  if (autoSt) { autoRender(); updateBackupSummary(); }
  try { autoSt = await call('/api/backup-settings'); window.scmSwr?.set('bk_auto_st', autoSt); } catch (e) { if (!autoSt) autoSt = null; }
  autoRender(); updateBackupSummary();
 }
 const autoNote = s => s.auto_enabled ? '' : CHU.dangTatUngDungKhongTu;
 function fillKeepTxt() { const a = document.getElementById("auto-keep-txt"); if (a && autoSt && autoSt.keep) a.textContent = autoSt.keep; }
 function autoRender() { fillKeepTxt();
  const host = $('#auto-backup-row'); if (!host) return;
  if (!autoSt) { host.innerHTML = ''; return; }
  const s = autoSt;
  host.innerHTML = `<div class="auto-row"><label class="auto-switch"><input type="checkbox" id="auto-enabled"${s.auto_enabled ? ' checked' : ''}><span class="auto-track"><i></i></span><strong>${CHU.saoLuuTuDong}</strong></label><span class="auto-keep">${CHU.giu} <input id="auto-keep" type="number" min="1" max="10000" step="1" value="${Number(s.keep) || 30}" aria-label="${CHU.soBanSaoLuuGiuLai}"> ${CHU.banSaoLuuGanNhat}</span></div>${autoNote(s) ? '<small class="helper auto-note">' + esc(autoNote(s)) + '</small>' : ''}`;
 }
 document.addEventListener('change', async e => {
  const t = e.target; if (!t.closest || !t.closest('#auto-backup-row')) return;
  const enabled = $('#auto-enabled').checked, keep = Number($('#auto-keep').value);
  try { autoSt = await call('/api/backup-settings', {method: 'POST', body: JSON.stringify({auto_enabled: enabled, keep})}); say(enabled ? CHU.daLuuCaiDatSaoLuu2 : CHU.daTatSaoLuuTuDong2); }
  catch (err) { say(err.message, true); try { autoSt = await call('/api/backup-settings'); } catch (e2) {} }
  autoRender(); updateBackupSummary();
 });
 const copyUnit = count => count === 1 && window.liteLanguage.code === 'en' ? ' copy' : CHU.ban2;
 function setBkTabCount(el, n) {
  if (!el) return;
  if (n === null || n === undefined) { el.textContent = ''; el.removeAttribute('title'); return; }
  const num = Number(n), valid = Number.isFinite(num), maxB = window.SCM_COUNT_MAX?.badge ?? 999;
  const txt = valid && window.scmFormatCount ? window.scmFormatCount(num, maxB) : String(n);
  el.textContent = '· ' + txt + copyUnit(num);
  if (valid && num > maxB) el.title = num.toLocaleString(window.liteLanguage.locale) + CHU.ban2;
  else el.removeAttribute('title');
 }
 async function updateBackupSummary() {
  const host = $('#backup-summary'); if (!host) return;
  setupStorageCollapse(); fillStorageLine();
  const list = window.__bk || [], last = list[0], dirty = !!(autoSt && autoSt.dirty);
  const tone = !last ? 'bad' : dirty ? 'warn' : 'ok';
  const status = !last ? CHU.chuaCoBanSaoLuuNao
   : dirty ? CHU.coThayDoiMoiChuaSao
   : CHU.duLieuDaDuocBaoVe;
  const byNew = (a, b) => String(b.modified_at).localeCompare(String(a.modified_at));
  const dbAuto = list.filter(x => bkKind(x) === 'auto').sort(byNew)[0], dbMan = list.filter(x => bkKind(x) !== 'auto').sort(byNew)[0];
  const bkVal = (x, loaded, down) => !loaded ? CHU.dangKiemTra : down ? CHU.khongKhaDung2 : x ? esc(String(relative(x.modified_at))) : CHU.chuaCo3;
  const bkTile = (label, kind, x, loaded, down) => '<div class="bk-tile"><span class="bk-t-label">' + label + ' · ' + kind + '</span><strong class="bk-t-val">' + bkVal(x, loaded, down) + '</strong></div>';
  const lines = '<div class="bk-tiles">' + bkTile(CHU.saoLuuDuLieu || 'Dữ liệu Lite', CHU.tuDong, dbAuto, true, false) + bkTile(CHU.saoLuuDuLieu || 'Dữ liệu Lite', CHU.thuCong, dbMan, true, false) + '</div>';
  host.className = 'panel backup-summary tone-' + tone;
  host.innerHTML = `<div class="backup-summary-icon">${I(tone === 'ok' ? 'check' : 'alert')}</div><div class="backup-summary-text"><h3>${CHU.banSaoLuuGanNhat2}</h3><p>${status}</p></div>${lines}`;
 }
 const BK_KIND = {auto: CHU.tuDong, manual: CHU.thuCongLenh, 'pre-restore': CHU.truocKhiKhoiPhuc};
 const p2 = n => String(n).padStart(2, '0');
 const fullStamp = iso => { if (window.liteLanguage.code === 'en') return fmtActTime(iso); const d = new Date(iso); return isNaN(d) ? String(iso || '') : p2(d.getDate()) + '/' + p2(d.getMonth() + 1) + '/' + d.getFullYear() + ' · ' + p2(d.getHours()) + ':' + p2(d.getMinutes()) + ':' + p2(d.getSeconds()); };
 const fmtWhen = iso => {
  const d = new Date(iso); if (isNaN(d)) return String(iso || ''); const now = new Date();
  const hm = window.liteLanguage.code === 'en' ? d.toLocaleTimeString('en-US',{timeStyle:'short'}) : p2(d.getHours()) + ':' + p2(d.getMinutes());
  const day = x => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime(), diff = Math.round((day(now) - day(d)) / 86400000);
  if (diff === 0) return CHU.homNay.trim() + ' · ' + hm; if (diff === 1) return CHU.homQua.trim() + ' · ' + hm;   /* có chấm giữa ngày và giờ */
  if (window.liteLanguage.code === 'en') return fmtDate(iso);
  return p2(d.getDate()) + '/' + p2(d.getMonth() + 1) + (d.getFullYear() !== now.getFullYear() ? '/' + d.getFullYear() : '') + ' · ' + hm;
 };
 const bkKind = x => (x.kind === 'auto' && !x.adopted) ? 'auto' : (x.kind === 'pre-restore' ? 'pre-restore' : 'manual');
 const bkTitle = x => x.name || (x.kind === 'auto' ? CHU.coSoDuLieuTuDong + fullStamp(x.modified_at) : (x.kind === 'pre-restore' ? CHU.coSoDuLieuTruocKhi : CHU.coSoDuLieuThuCong) + fullStamp(x.modified_at));
 function bkRow(x, first) {
  const kind = bkKind(x), n = esc(x.filename);
  const dir = esc(x.dir || window.__bk_dir || ('/example/user/' + BRAND.CORE_SLUG + '/' + BRAND.CORE_MGR_SLUG + '/data/backups'));
  const meta = [].concat(x.name ? [fmtWhen(x.modified_at)] : [], [formatBytes(x.size)], x.records != null ? [x.records + CHU.muc] : [], x.file_count != null ? [x.file_count + CHU.tep] : [], x.tasks != null ? [x.tasks + ' CV'] : []).join(' · ');
  return `<div class="full-backup-row bk-row"><div class="bk-main"><div class="bk-title"><strong>${esc(bkTitle(x))}</strong>${first ? ('<span class="bk-badge bk-new">' + CHU.moiNhat2 + '</span>') : ''}</div><div class="bk-meta">${esc(meta)}</div><details class="bk-details"><summary>${CHU.chiTiet} <span class="uni-caret" aria-hidden="true">${I('chevron-down')}</span></summary><small>${CHU.tenTep}</small><code>${n}</code><small>${CHU.maSha256}</small><code>${esc(x.sha256)}</code></details></div><div class="bk-actions"><details class="uni-menu"><summary class="mini-btn uni-more" aria-label="${CHU.themThaoTac}" title="${CHU.themThaoTac}">${I('more')}</summary><div class="uni-menu-pop"><button class="mini-btn" data-backup-restore="${n}" data-backup-label="${esc(bkTitle(x))}" data-backup-size="${Number(x.size)||0}">${I('undo')} ${CHU.khoiPhuc}</button><button class="mini-btn" data-backup-verify="${n}">${I('check')} ${CHU.kiemTra}</button><a class="mini-btn" href="/api/backups/download?name=${encodeURIComponent(x.filename)}" download="${n}">${I('download')} ${CHU.taiZip}</a><button class="mini-btn" data-backup-rename="${n}">${I('edit')} ${CHU.doiTen}</button><button class="mini-btn danger" data-backup-delete="${n}">${I('trash')} ${CHU.xoa}</button></div></details></div></div>`;
 }

 function fillBackupBox(host, pagerSel, key, list, newest, emptyText) {
  if (!host) return;
  if (!list.length) { host.innerHTML = '<small class="helper">' + esc(emptyText) + '</small>'; renderPager(key, pagerSel, 0, 5); return; }
  const page = pageSlice(key, list, 5);
  host.innerHTML = page.map(x => bkRow(x, x.filename === newest)).join(''); renderPager(key, pagerSel, list.length, 5);
 }
 pagerRenderers['backups-auto'] = () => loadFullBackups(true);
 window.loadFullBackups = async function (useCache) {
  const mine = $('#full-backup-list'), autoHost = $('#auto-backup-list'); if (!mine) return;
  const applyBk = (d) => {
   window.__bk = d.backups;
   if (d.dir) window.__bk_dir = d.dir;
   const newest = d.backups[0] && d.backups[0].filename;
   const own = d.backups.filter(x => bkKind(x) !== 'auto'), autos = d.backups.filter(x => bkKind(x) === 'auto');
   fillBackupBox(mine, '#full-backup-pager', 'backups', own, newest, CHU.chuaCoBanSaoLuuThu);
   fillBackupBox(autoHost, '#auto-backup-pager', 'backups-auto', autos, newest, CHU.chuaCoBanTuDongNao);
   const stLast = $('#full-backup-status'); if (stLast) stLast.textContent = own.length ? CHU.banGanNhat + fullStamp(own[0].modified_at) + ' · ' + formatBytes(own[0].size) : CHU.chuaCoBanSaoLuuCo;   /* cùng dòng "Bản gần nhất" như ô toàn hệ thống */
   const c1 = $('#manual-box-count'), c2 = $('#auto-box-count'); if (c1) c1.textContent = '· ' + own.length + copyUnit(own.length); if (c2) c2.textContent = '· ' + autos.length + copyUnit(autos.length);
   setBkTabCount($('#db-tab-count-manual'), own.length); setBkTabCount($('#db-tab-count-auto'), autos.length);
  };
  const cBk = !useCache ? window.scmSwr?.get('bk_all') : null;
  let cSig = '';
  if (cBk && Array.isArray(cBk.backups)) { cSig = JSON.stringify(cBk.backups.map(x => x.filename + ':' + x.modified_at)); applyBk(cBk); updateBackupSummary(); }
  try {
   const d = (useCache && window.__bk) ? {backups: window.__bk, dir: window.__bk_dir} : await (window.scmTopProgress?.wrap(call('/api/backups')) || call('/api/backups'));
   if (!useCache) {
    const nSig = JSON.stringify((d.backups || []).map(x => x.filename + ':' + x.modified_at));
    window.scmSwr?.set('bk_all', d);
    if (cSig && nSig === cSig) return;
   }
   applyBk(d);
  } catch (e) {
   if (!cBk) {
    const msg = ('<small class="helper">' + CHU.khongTaiDuocDanhSachSao + ' ') + esc(e.message) + '</small>';
    mine.innerHTML = msg; if (autoHost) autoHost.innerHTML = msg;
   }
  }
  updateBackupSummary();
  window.scmRestoreContentScroll?.();
  window.scmSnap?.schedule();
 };
 function askName({title, text, initial = '', placeholder = '', okLabel = CHU.luu}) {
  return new Promise(resolve => {
   const old = document.getElementById('ask-name'); if (old) old.remove();
   const wrap = document.createElement('div'); wrap.id = 'ask-name'; wrap.className = 'uni-modal-backdrop';
   wrap.innerHTML = `<div class="uni-modal ask-name" role="dialog" aria-modal="true" aria-labelledby="an-title"><div class="uni-modal-head"><div><h2 id="an-title">${esc(title)}</h2><p>${esc(text)}</p></div><button type="button" class="uni-x" data-an-cancel aria-label="${CHU.dong2}">${I('x')}</button></div><form class="uni-modal-body" id="an-form"><input id="an-input" maxlength="80" value="${esc(initial)}" placeholder="${esc(placeholder)}" autocomplete="off"><div class="an-actions"><button type="button" class="secondary" data-an-cancel>${CHU.huy}</button><button type="submit" class="primary">${esc(okLabel)}</button></div></form></div>`;
   document.body.appendChild(wrap);
   const input = wrap.querySelector('#an-input'); input.focus(); input.select();
   const done = v => { wrap.remove(); resolve(v); };
   wrap.addEventListener('click', e => { if (e.target === wrap || (e.target.closest && e.target.closest('[data-an-cancel]'))) done(null); });
   wrap.querySelector('#an-form').addEventListener('submit', e => { e.preventDefault(); done(input.value.trim()); });
   wrap.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); done(null); } });
  });
 }
 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-open-folder]'); if (!b || b.disabled) return;
  const k = b.dataset.openFolder, base = window.__bk_dir || ''; let path = '';
  if (k === 'db-manual') path = base && base + '/thu-cong'; else if (k === 'db-auto') path = base && base + '/tu-dong';
  if (!path) { say(CHU.chuaCoDuongDanDeMo, true); return; }
  try { await call('/api/open-folder', {method: 'POST', body: JSON.stringify({path})}); } catch (err) { say(CHU.khongMoDuocThuMuc + err.message, true); }
 });
 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-open-dir]'); if (!b || b.disabled) return;
  try { await call('/api/open-folder', {method: 'POST', body: JSON.stringify({path: b.dataset.openDir})}); } catch (err) { say(CHU.khongMoDuocThuMuc + err.message, true); }
 });
 const BK_TABS_KEY = 'scm_bk_tabs_v1';
 function applyBkTab(switcher, tab, save = true) {
  if (!switcher) return;
  const kind = switcher.dataset.bkSwitch;
  switcher.querySelectorAll('.bk-tab-btn').forEach(b => {
   const active = b.dataset.bkTab === tab;
   b.classList.toggle('active', active);
   b.setAttribute('aria-selected', String(active));
  });
  const panel = switcher.closest('.backup-page-panel');
  if (panel) {
   panel.querySelectorAll('.bk-tab-content').forEach(c => {
    c.classList.toggle('hidden', !c.classList.contains('bk-tab-' + tab));
   });
  }
  if (save && kind) {
   try {
    const cur = JSON.parse(sessionStorage.getItem(BK_TABS_KEY) || '{}');
    cur[kind] = tab;
    sessionStorage.setItem(BK_TABS_KEY, JSON.stringify(cur));
   } catch (e) {}
  }
 }
 function restoreBkTabs() {
  let saved = {};
  try { saved = JSON.parse(sessionStorage.getItem(BK_TABS_KEY) || '{}'); } catch (e) { saved = {}; }
  document.querySelectorAll('[data-bk-switch]').forEach(sw => {
   const tab = saved && saved[sw.dataset.bkSwitch];
   if (tab === 'manual' || tab === 'auto') applyBkTab(sw, tab, false);
  });
 }
 document.addEventListener('click', e => {
  const btn = e.target.closest && e.target.closest('.bk-tab-btn');
  if (!btn) return;
  const switcher = btn.closest('[data-bk-switch]');
  if (!switcher) return;
  applyBkTab(switcher, btn.dataset.bkTab, true);
 });
 let creatingBackup = false;
 document.addEventListener('click', async e => {
  if (!(e.target.closest && e.target.closest('#backup-summary-btn, #manual-create-btn')) || creatingBackup) return;
  const name = await askName({title: CHU.taoBanSaoLuu, text: CHU.datTenChoBanNayKhong, placeholder: CHU.viDuTruocKhiDonThung, okLabel: CHU.taoBanSaoLuu});
  if (name === null) return;
  creatingBackup = true; const btn = $('#backup-summary-btn'), mbtn = $('#manual-create-btn'); if (btn) { btn.disabled = true; btn.lastChild.textContent = CHU.dangSaoLuu2; } if (mbtn) { mbtn.disabled = true; mbtn.textContent = CHU.dangSaoLuu; }
  try {
   const d = await call('/api/backup/full', {method: 'POST', body: JSON.stringify({name})});
   const st = $('#full-backup-status'); if (st) st.textContent = CHU.daTao2 + d.filename + ' · ' + formatBytes(d.size);
   say(CHU.daTaoBanSaoLuu); await loadFullBackups(); await autoLoad(); try { await loadStorageUsage(); fillStorageLine(); } catch (e2) {}
  } catch (err) { say(CHU.saoLuuThatBai + err.message, true); }
  finally { creatingBackup = false; const b2 = $('#backup-summary-btn'), b3 = $('#manual-create-btn'); if (b2) b2.disabled = false; if (b3) { b3.disabled = false; b3.innerHTML = I('plus') + CHU.saoLuuThuCong; } }
 });
 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-backup-rename]'); if (!b) return;
  const fn = b.dataset.backupRename, x = (window.__bk || []).find(y => y.filename === fn); if (!x) return;
  const auto = x.kind === 'auto' && !x.adopted;
  const name = await askName({title: CHU.doiTenBanSaoLuu, text: auto ? CHU.banDaDuocDatTenLa : CHU.deTrongThiDungLaiTen, initial: x.name || '', placeholder: bkTitle(Object.assign({}, x, {name: null})), okLabel: CHU.luuTen});
  if (name === null) return;
  try { await call('/api/backups/' + encodeURIComponent(fn), {method: 'PUT', body: JSON.stringify({name})}); say(CHU.daDoiTen); await loadFullBackups(); await autoLoad(); } catch (err) { say(err.message, true); }
 });
 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-backup-delete]'); if (!b) return;
  const name = b.dataset.backupDelete, only = (window.__bk || []).length <= 1;
  if (only) {
   await customConfirm({icon: 'warning', title: CHU.khongTheXoa, subtitle: CHU.dayLaBanSaoLuuDuy, tone: 'neutral', confirmLabel: CHU.daHieu});
   return;
  }
  const item = (window.__bk || []).find(y => y.filename === name);
  const pre = (item && bkKind(item) === 'auto') ? CHU.thaoTacNaySeXoaVinhVienDbTuDong : CHU.thaoTacNaySeXoaVinhVienDbThuCong;
  const ok = await customConfirm({icon: 'trash', title: CHU.xoaBanSaoLuu, subtitle: pre + name.replace(/\.+$/, '') + CHU.seBiXoaKhoiMayVa, tone: 'danger', destructive: true, confirmLabel: CHU.dongY});
  if (ok !== true) return;
  try { await call('/api/backups/' + encodeURIComponent(name), {method: 'DELETE', body: JSON.stringify({confirm: true})}); say(CHU.daChuyenBanSaoLuuVaoThungRac); await loadFullBackups(); await autoLoad(); try { await loadStorageUsage(); fillStorageLine(); } catch (e2) {} } catch (err) { say(err.message, true); }
 });
 // every time the app is opened (or the page is reloaded): back up if something changed (delayed slightly so initial F5 paint/APIs finish first)
 setTimeout(async () => { try { const r = await call('/api/auto-backup/check', {method: 'POST', body: '{}'}); if (r && r.result === 'created') { say(CHU.daTuDongSaoLuuDu); if (state.page === 'backups') { await loadFullBackups(); await autoLoad(); } } } catch (e) { /* silent */ } }, 700);
})();
