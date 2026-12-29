/* Kho dữ liệu chung: Đội AI (thêm AI, hạn mức) (tách từ shared-data.js). Biến dùng chung: window.__SD */
(() => {
 'use strict';
 /*<chung>*/
 const SD = window.__SD; if (!SD || SD.__p3) return; SD.__p3 = true;
 const {$, esc, call, say, L, mcpState, I, btn, TEAM, TEAM_KINDS, teamAgo, teamWait, teamCard} = SD;
 Object.assign(SD, {updateMcpBulk, updateMcpBanner, teamEntry, teamEntryBtns, toolShow, teamSync, teamLimitsBlock});
 /*</chung>*/
 /* ---------- thêm AI mới và bài kiểm tra nhập đội ---------- */
 const viHoaDau = t => { t = String(t || ''); return t.charAt(0).toUpperCase() + t.slice(1); };
 function teamEntry(m) {
  if (!m.custom || !m.entry) return '';
  const e = m.entry, cls = e.state === 'dat' ? '' : ' team-warn';
  const checks = (e.checks || []).length ? '<div class="team-entry-checks">' + e.checks.map(c => '<span>' + (c.ok ? I('check') : (e.state === 'dang' ? I('circle') : I('x'))) + ' ' + esc(c.ten) + '</span>').join('') + '</div>' : '';
  return '<div class="team-entry"><span class="type-pill' + cls + '">' + I(e.state === 'dat' ? 'check' : 'alert') + ' ' + esc(e.label) + (e.card ? CHU.the4 + esc(e.card) + ')' : '') + '</span>' + checks + '</div>';
 }
 function teamEntryBtns(m) {
  if (!m.custom || !m.entry) return '';
  const e = m.entry; let h = '';
  if (e.state === 'chua' || e.state === 'khong') h += '<button class="mini-btn" type="button" data-team="entry" data-id="' + esc(m.id) + ('">' + CHU.kiemTraNhapDoi + '</button>');
  if (e.state === 'dang' || e.state === 'khong') h += '<button class="mini-btn" type="button" data-team="grade" data-id="' + esc(m.id) + ('">' + CHU.chamLai + '</button>');
  if ((e.state === 'dang' || e.state === 'khong') && e.prompt) h += '<button class="mini-btn" type="button" data-team="copy" data-text="' + esc(e.prompt) + ('">' + CHU.saoChepLoiNhac + '</button>');
  return h;
 }
 async function teamPostMember(path, body) {
  const r = await fetch('/api/tasks/ai-members/' + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  let d = {}; try { d = await r.json(); } catch (e) { /* không có nội dung */ }
  if (!r.ok) throw new Error(d.error || CHU.khongThucHienDuoc);
  return d;
 }
 async function teamEntryStart(id) { try { const d = await teamPostMember(encodeURIComponent(id) + '/entry-test'); say(CHU.daTaoThe + d.card + CHU.bamSaoChepLoiNhacRoi); await teamLoad(false, true); } catch (e) { say(e.message, true); } }
 async function teamEntryGrade(id) {
  try { const d = await teamPostMember(encodeURIComponent(id) + '/grade'); const s = d.entry.state; say(s === 'dat' ? CHU.datAiNayDaNhapDoi : (s === 'khong' ? CHU.chuaDatXemCacMucCo : CHU.aiDoChuaLamXongBai), s === 'khong'); await teamLoad(false, true); } catch (e) { say(e.message, true); }
 }
 async function teamLeave(id, name) {
  const ask = window.customConfirm || (typeof customConfirm === 'function' ? customConfirm : null);
  if (!ask) return say(CHU.khongMoDuocCauHoiXac, true);
  const ok = await ask({icon: 'alert', title: CHU.choNhapDoi2 + name + CHU.roiDoiChu, subtitle: name + CHU.tenSeMatKhoiPhuTrach, tone: 'neutral', confirmLabel: CHU.dongY});
  if (!ok) return;
  try { await teamPostMember(encodeURIComponent(id) + '/leave'); say(name + CHU.daRoiDoi); await teamLoad(false, true); } catch (e) { say(e.message, true); }
 }
 async function teamHide(id, name) { try { await teamPostMember(encodeURIComponent(id) + '/hide'); say(CHU.daAn + name + CHU.khoiDoi); await teamLoad(false, true); } catch (e) { say(e.message, true); } }
 async function teamUnhide(id, name) {
  try {
   const path = (!id || id === 'all') ? 'unhide' : (encodeURIComponent(id) + '/unhide');
   await teamPostMember(path);
   say(name ? (CHU.daHienLai2 + name) : CHU.daHienLai);
   await teamLoad(false, true);
  } catch (e) { say(e.message, true); }
 }
 /* Nhóm A2: Chủ sở hữu tự sắp xếp thứ tự thẻ Đội AI bằng kéo-giữ; chỉ là ý thích hiển thị riêng của trình duyệt này, lưu trong localStorage, không đụng dữ liệu "ai_team" thật trên máy chủ. */
 const TEAM_ORDER_KEY = 'scmTeamOrder';
 function teamLoadOrder() { try { const v = JSON.parse(localStorage.getItem(TEAM_ORDER_KEY) || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; } }
 function teamSaveOrder(ids) { try { localStorage.setItem(TEAM_ORDER_KEY, JSON.stringify(ids)); } catch (e) { /* trình duyệt chặn lưu trữ: bỏ qua, không đáng chặn người dùng */ } }
 function teamSortByOrder(members) {
  const order = teamLoadOrder(); if (!order.length) return members;
  return [...members].sort((a, b) => { const ia = order.indexOf(a.id), ib = order.indexOf(b.id); return (ia < 0 ? 999 : ia) - (ib < 0 ? 999 : ib); });
 }
 function teamGridHtml(d) {
  const html = teamSortByOrder(d.members).map(teamCard).join('') + (d.unknown ? teamUnknownCard(d.unknown) : '');
  /* đội rỗng thì hiện ô trống cùng kiểu mọi trang (icon của tab Đội AI, tiêu đề, một dòng mô tả) */
  return html || ('<div class="empty-state"><div class="empty-icon">' + I('robot') + '</div><h3>' + CHU.doiAiTrongTieuDe + '</h3><p>' + CHU.doiAiTrongMoTa + '</p></div>');
 }
 function teamPaintLeft(d) {
  const lp = $('#team-left-panel');
  if (!lp) return;
  const lf = Array.isArray(d && d.left) ? d.left : [];     /* cất danh sách AI đã rời vào Cài đặt Đội AI */
  if (!lf.length) {
   lp.classList.add('hidden');
   lp.replaceChildren();
   return;
  }
  const fmtLeftAt = iso => {
   if (!iso) return '';
   const dt = new Date(iso);
   if (isNaN(dt.getTime())) return '';
   const p2 = n => String(n).padStart(2, '0');
   return p2(dt.getHours()) + ':' + p2(dt.getMinutes()) + ' · ' + p2(dt.getDate()) + '/' + p2(dt.getMonth() + 1) + '/' + dt.getFullYear();
  };
  const rows = lf.map(h => {
   const at = fmtLeftAt(h.left_at);
   const info = CHU.daRoiDoiDs + (at ? (' · ' + at) : '');
   return '<div class="team-left-item"><span class="team-left-info"><strong>' + esc(h.name) + ':</strong> ' + esc(info) + '</span><button type="button" class="mini-btn" data-team="rejoin" data-name="' + esc(h.name) + '">' + CHU.nhapLai + '</button></div>';
  }).join('');
  lp.classList.remove('hidden');
  lp.innerHTML = '<div class="team-panel-head"><div class="team-panel-head-main"><div class="team-panel-title">' + esc(CHU.aiDaRoiDoi) + '</div></div><div class="team-panel-note">' + esc(CHU.aiDaRoiDoiGhiChu) + '</div></div><div class="team-left-list">' + rows + '</div>';
 }
 function teamPaint(d, grid) {
  if (grid.contains(document.activeElement) && document.activeElement.classList.contains('team-quota-inp')) return;
  grid.innerHTML = decorateIcons(teamGridHtml(d));
  const hb = $('#team-hidden'), hd = Array.isArray(d.hidden) ? d.hidden : [];
  const sd = Array.isArray(d.suggest_hidden) ? d.suggest_hidden : [];
  if (hb) {
   const oldHide = hd.length
    ? ('<span>' + CHU.dangAn) + hd.length + '):</span>' + hd.map(h => '<span class="team-hidden-item">' + esc(h.name) + ' <button type="button" class="mini-btn" data-team="unhide" data-id="' + esc(h.id) + '" data-name="' + esc(h.name) + ('">' + CHU.hienLai + '</button></span>')).join('') + (hd.length > 1 ? ('<button type="button" class="mini-btn" data-team="unhide" data-id="all">' + CHU.hienLaiTatCa + '</button>') : '')
    : '';
   const sugHide = sd.length
    ? ('<span>' + CHU.goiYDangAn) + sd.length + '):</span>' + sd.map(h => '<span class="team-hidden-item">' + esc(h.name) + ' <button type="button" class="mini-btn" data-team="suggest-unhide" data-name="' + esc(h.name) + ('">' + CHU.hienLai + '</button></span>')).join('')
    : '';
   hb.classList.toggle('hidden', !hd.length && !sd.length);
   hb.innerHTML = oldHide + sugHide;
  }
  teamPaintLeft(d);
  teamBindMasonry(grid);
 }
 /* bố cục xếp gạch (masonry) cho #team-grid — thẻ tự dồn khít theo chiều dọc khi >= 2 cột, giữ nguyên kéo-thả */
 let teamMasonryRo = null, teamMasonryRaf = 0;
 function teamLayoutMasonry(grid) {
  if (!grid || !grid.isConnected) return;
  if (document.documentElement.classList.contains('is-sorting')) return;
  const cards = [...grid.querySelectorAll(':scope > .team-card')];
  const cs = getComputedStyle(grid);
  const cols = cs.gridTemplateColumns ? cs.gridTemplateColumns.trim().split(/\s+/).length : 1;
  if (!cards.length || cols < 2) {
   grid.classList.remove('is-masonry');
   cards.forEach(c => { c.style.gridRowEnd = ''; });
   return;
  }
  grid.classList.add('is-masonry');
  const gap = Math.round(parseFloat(cs.columnGap) || 16);
  cards.forEach(c => {
   const h = Math.ceil(c.getBoundingClientRect().height);
   if (h > 0) c.style.gridRowEnd = 'span ' + (h + gap);
  });
 }
 function teamBindMasonry(grid) {
  if (!grid) return;
  const schedule = () => {
   if (teamMasonryRaf) return;
   teamMasonryRaf = requestAnimationFrame(() => { teamMasonryRaf = 0; teamLayoutMasonry(grid); });
  };
  if (typeof ResizeObserver !== 'undefined') {
   if (teamMasonryRo) teamMasonryRo.disconnect();
   teamMasonryRo = new ResizeObserver(schedule);
   teamMasonryRo.observe(grid);
   grid.querySelectorAll(':scope > .team-card').forEach(c => teamMasonryRo.observe(c));
  }
  schedule();
 }
 function teamUnknownCard(u) {
  const rows = (u.names || []).map(name => '<div class="team-unknown-row"><strong>' + esc(name) + '</strong><span class="team-unknown-actions"><button type="button" class="mini-btn" data-team="suggest-hide" data-name="' + esc(name) + '">Ẩn</button><button type="button" class="mini-btn" data-team="add-name" data-name="' + esc(name) + ('">' + CHU.choNhapDoi + '</button></span></div>')).join('');
  return `<article class="item-card mcp-server-card mcp-card team-card" data-team-card="unknown"><div class="item-card-top"><div class="record-icon">${I('alert')}</div><div class="record-main"><strong>${CHU.chuaRoAi}</strong><small>${CHU.bamThemNeuMuonDuaVao}</small></div><span class="status-pill team-state mcp-off">${CHU.canChuY}</span></div><div class="team-unknown-list">${rows}</div></article>`;
 }
 async function teamSuggestHide(name) {
  try { await teamPostMember('suggest-hide', {name}); say(CHU.daAnGoiY + name); await teamLoad(false, true); } catch (e) { say(e.message, true); }
 }
 async function teamSuggestUnhide(name) {
  try { await teamPostMember('suggest-unhide', {name}); say(CHU.daHienLaiGoiY + name); await teamLoad(false, true); } catch (e) { say(e.message, true); }
 }
 async function teamRejoin(name) {   /* cho AI đã rời nhập lại, khôi phục tên và dữ liệu cũ */
  try { await teamPostMember('add', {name}); say(name + CHU.daNhapLaiDoi); await teamLoad(false, true); } catch (e) { say(e.message, true); }
 }
 async function teamAddNamed(name) {
  const ask = window.customConfirm || (typeof customConfirm === 'function' ? customConfirm : null);
  if (!ask) return say(CHU.khongMoDuocCauHoiXac, true);
  const ok = await ask({icon: 'plus', title: CHU.choNhapDoi2 + name + CHU.nhapDoiChu, subtitle: CHU.tenNaySeVaoDoiDung, tone: 'neutral', confirmLabel: CHU.dongY});
  if (!ok) return;
  try { await teamPostMember('add', {name}); say(CHU.daThem + name + CHU.bamKiemTraNhapDoiDe); await teamLoad(false, true); } catch (e) { say(e.message, true); }
 }
 async function teamLoad(silent, force) {
  const host = $('#team-section'); if (!host || host.classList.contains('hidden')) return;
  if (!host.dataset.built) {
   host.dataset.built = '1';
   host.innerHTML = ('<div id="team-ctrl-bar" class="team-ctrl-bar"></div><div id="team-hidden" class="team-hidden hidden"></div><div id="team-scan" class="team-scan hidden"></div><div id="team-grid" class="item-grid mcp-server-grid team-grid"><div class="loading">' + CHU.dangTai + '</div></div>');
  }
  try {
   const teamReq = call('/api/tasks/ai-members?connect=1' + (force ? '&refresh=1' : ''));
   const d = await (!silent ? (window.scmTopProgress?.wrap(teamReq) || teamReq) : teamReq), grid = $('#team-grid'); if (!grid) return;
   if (silent && !force && (grid.querySelector('details[open]') || (document.activeElement && document.activeElement.id === 'tg-token') || (document.activeElement && document.activeElement.classList.contains('team-quota-inp')) || (($('#tg-token') || {}).value))) return;      // đang mở menu thì không vẽ lại giữa chừng
   let arData = null;
   try { const ar = await fetch('/api/agent/settings'); arData = ar.ok ? (await ar.json()) : null; TEAM.agent = arData ? arData.settings : null; } catch (e) { TEAM.agent = null; }
   const nextTeamSig = JSON.stringify([d, arData]);
   if (!force && TEAM._swrSig === nextTeamSig) return;
   TEAM._swrSig = nextTeamSig;
   TEAM.data = d;
   teamPaintCtrlBar(arData, d);
   const wt = $('#team-watch'), w = d.watch;
   if (wt) wt.textContent = (w && w.on && w.last_run) ? CHU.tuQuetBiMat + String(teamAgo(w.last_run)).toLowerCase() + ': ' + (w.last_total ? w.last_total + CHU.choCanXem : CHU.sach) : '';
   teamPaint(d, grid);
   if (TEAM.openId) { const dt = grid.querySelector('details.team-kinds[data-id="' + CSS.escape(TEAM.openId) + '"]'); if (dt) dt.open = true; TEAM.openId = ''; }
   const s = $('#team-sum'); if (s) s.textContent = d.summary.total + ' AI · ' + d.summary.working + CHU.dangLamCv;
   window.scmSnap?.schedule();
  } catch (e) { const g = $('#team-grid'); if (g && !g.querySelector('.team-card')) g.innerHTML = ('<div class="helper">' + CHU.khongTaiDuocDoiAi + '</div>'); }
 }
 function toolShow() {   /* bỏ dòng tiêu đề Công cụ MCP; chỉ còn dọn khối cũ #tg-top */
  const c = $('#tg-top'); if (c) c.remove();
 }
 function teamWant() {
  const btn = document.querySelector('#tasks-page .tk-subview-btn.active');
  return state.page === 'tasks' && !!btn && btn.dataset.tkSubview === 'ai-team';
 }
 function teamShow(on) {
  const a = $('#team-section'); if (a) a.classList.toggle('hidden', !on);
  clearInterval(TEAM.timer); TEAM.timer = 0; TEAM.active = !!on;
  if (on) { teamLoad(); TEAM.timer = setInterval(() => { if (!document.hidden && teamWant()) teamLoad(true); }, 20000); }
 }
 function teamShowSaved(msg = CHU.daLuu) {
  const el = $('#team-saved-pill');
  if (!el) return;
  el.innerHTML = I('check') + ' ' + esc(msg);
  el.classList.remove('hidden');
  clearTimeout(TEAM._savedTimer);
  TEAM._savedTimer = setTimeout(() => el.classList.add('hidden'), 2000);
 }

 function teamReviewGap(work, rev) {
  const w = Array.isArray(work) ? work : [];
  const r = (Array.isArray(rev) ? rev : []).map(x => String(x).toLowerCase());
  const stuck = w.filter(name => !r.some(x => x !== String(name).toLowerCase()));
  return stuck.length ? (stuck.join(', ') + CHU.lamXongThiKhongConAi) : '';
 }
 function teamSyncChecks(st) {
  if (!st) return;
  const has = (list, name) => (list || []).some(n => String(n).toLowerCase() === String(name).toLowerCase());
  document.querySelectorAll('.team-chk-work').forEach(el => {
   if (document.activeElement === el) return;
   el.checked = has(st.team_work_agents, el.dataset.name);
  });
  document.querySelectorAll('.team-chk-rev').forEach(el => {
   if (document.activeElement === el) return;
   el.checked = has(st.team_review_agents, el.dataset.name);
  });
  const gap = $('#team-rev-gap');
  if (gap) gap.textContent = teamReviewGap(st.team_work_agents, st.team_review_agents);
 }

 function teamProjRows(st) { return (st.projects || []).map(teamProjRow).join(''); }
 function teamPaintProjects(st) {
  const box = $('#team-proj-checks'); if (!box || !st) return;
  if (box.contains(document.activeElement)) return;
  const html = teamProjRows(st) || ('<span class="team-empty">' + CHU.chuaCoDuAn + '</span>');
  if (box.dataset.sig !== html) { box.innerHTML = html; box.dataset.sig = html; }
 }
 function teamProjRow(p) {
  if (String(p.id || '').toLowerCase() === BRAND.CORE_ID || p.mat_thu_muc) return '';
  return '<label class="team-check-lbl"><input type="checkbox" class="team-chk-proj" data-id="' + esc(p.id) + '"' + (p.co_tu_lam ? ' checked' : '') + '> ' + esc(p.ten || p.id) + '</label>';
 }

 /* mọi hạn mức của Đội AI gom một chỗ (Nâng cao): lượt và giờ từng AI, việc/ngày, lần chạy/ngày, số lần sửa. */
 function teamChipCls(n, max) { return n >= max ? 'is-full' : (n > 0 ? 'is-used' : ''); }
 function teamDayChip(n, max, note) { return '<b class="team-chip ' + teamChipCls(n, max) + '"' + (note ? ' title="' + note + '"' : '') + ('>' + CHU.homNay2 + ' ') + n + '/' + max + '</b>'; }
 function teamUnit(inner, unit) { return '<span class="team-unit">' + inner + '<i>' + unit + '</i></span>'; }
 function teamLimitsBlock(m) {
  if (!m || !m.limits) return '';
  const L = m.limits, max = L.max_per_window || 5, used = L.used_in_window || 0;
  const defTmo = Math.max(1, Math.round((((TEAM.agent || {}).auto_run_timeout_sec) || 1200) / 60));   /* AI chưa đặt riêng thì hiện số chung */
  const nm = esc(m.name), id = esc(m.id);
  return '<div class="team-box team-lim-card"><div class="team-box-label">' + CHU.gioiHanLuotLam + '</div><div class="team-lim-line">' +
   teamUnit('<input type="number" class="team-quota-inp" aria-label="Số lượt của ' + nm + '" data-lim="max" data-id="' + id + '" min="1" max="500" value="' + max + '">', CHU.luot2) +
   '<span class="team-lim-sep">' + CHU.trong + '</span>' +
   teamUnit('<input type="number" class="team-quota-inp" aria-label="Số giờ của ' + nm + '" data-lim="win" data-id="' + id + '" min="1" max="24" value="' + (L.window_hours || 5) + '">', CHU.gio2) +
   '<span class="team-lim-sep">' + CHU.moiLuotToiDa + '</span>' +
   teamUnit('<input type="number" class="team-quota-inp" aria-label="Số phút tối đa một lượt của ' + nm + '" data-lim="tmo" data-id="' + id + '" min="1" max="60" value="' + (L.timeout_min || defTmo) + '">', CHU.phut3) +
   '<span class="team-lim-meta"><b class="team-chip ' + teamChipCls(used, max) + '">' + CHU.daDung4 + ' ' + used + '/' + max + '</b>' +
   '<button type="button" class="mini-btn team-btn-reset-quota" data-team="reset-quota" data-id="' + id + '" data-name="' + nm + '" title="' + CHU.datBoDemLuotCuaAi + '">' + CHU.datLai + '</button></span>' +
   '</div></div>';
 }
 function teamPaintCtrlBar(arData, d) {
  const bar = $('#team-ctrl-bar'); if (!bar || !arData) return;
  const st = arData.settings || {};
  const ts = arData.team_status || {};
  const statusLine = (ts.status_line || CHU.ranh) + CHU.hangCho + (ts.queue_count || 0) + CHU.the3;

  if (!bar.dataset.init) {
   bar.dataset.init = '1';
   bar.innerHTML = '<div class="team-ctrl-row">' +
    '<label class="auto-switch team-switch"><input type="checkbox" id="team-auto-toggle"' + (st.team_auto_enabled ? ' checked' : '') + ('><span class="auto-track"><i></i></span><strong>' + CHU.choDoiAiTuNhanViec + '</strong></label>') +
    ('<button type="button" class="mini-btn ag-btn-danger" id="team-stop-all">' + CHU.dungTatCa + '</button>') +
    '<span class="team-ctrl-info"><span id="team-sum" class="team-sum"></span><span id="team-watch" class="team-watch"></span><span class="team-status-line" id="team-status-line">' + esc(statusLine) + '</span></span>' +
    ('<button type="button" class="mini-btn" data-team="scan">' + CHU.quetBiMat + '</button>') +
    '</div>' +
    ('<details class="team-adv" id="team-adv"><summary>' + CHU.caiDatDoiAi + '</summary><div class="team-adv-body">') +
    '<div class="team-panel team-panel-day">' +
    '<div class="team-panel-head"><div class="team-panel-head-main"><div class="team-panel-title">' + CHU.gioiHanMoiNgayCaDoi + '</div><span class="team-saved-pill hidden" id="team-saved-pill">' + I('check') + ' ' + CHU.daLuu + '</span></div><div class="team-panel-note">' + CHU.duSoNaoThiDoiAi + '</div></div>' +
    '<div class="team-day-list">' +
    ('<div class="team-day-item"><label for="team-inp-tasks">' + CHU.soTheDoiAiNhan + '</label>') + teamUnit('<input type="number" id="team-inp-tasks" min="1" max="50" value="' + (st.team_daily_tasks_limit || 20) + '">', CHU.the2) + '<span class="team-quota-stat" id="team-usage-tasks">' + teamDayChip(ts.daily_tasks || 0, st.team_daily_tasks_limit || 20, '') + '</span></div>' +
    ('<div class="team-day-item"><label for="team-inp-runs">' + CHU.tongLuotAiLamVaRa + '</label>') + teamUnit('<input type="number" id="team-inp-runs" min="1" max="200" value="' + (st.team_daily_runs_limit || 20) + '">', CHU.luot) + '<span class="team-quota-stat" id="team-usage-runs">' + teamDayChip(ts.daily_runs || 0, st.team_daily_runs_limit || 20, CHU.moiAiCongLai) + '</span></div>' +
    ('<div class="team-day-item"><label for="team-inp-vong">' + CHU.vongLapLamCuaMoiThe + '</label>') + teamUnit('<input type="number" id="team-inp-vong" min="1" max="10" value="' + (st.max_vong_sua || 3) + '">', CHU.vong) + ('<span class="team-quota-stat"><b class="team-chip">' + CHU.hetVongThiDungBaoOwner + '</b></span></div>') +
    '</div></div><div class="team-panel team-panel-left hidden" id="team-left-panel"></div></div></details>';
   teamSyncChecks(st);
  } else {
   const stEl = $('#team-status-line');
   if (stEl) stEl.textContent = statusLine;
   const uTasks = $('#team-usage-tasks');
   if (uTasks) uTasks.innerHTML = teamDayChip(ts.daily_tasks || 0, st.team_daily_tasks_limit || 20, '');
   const uRuns = $('#team-usage-runs');
   if (uRuns) uRuns.innerHTML = teamDayChip(ts.daily_runs || 0, st.team_daily_runs_limit || 20, CHU.moiAiCongLai);
   const chkToggle = $('#team-auto-toggle');
   if (chkToggle && document.activeElement !== chkToggle) chkToggle.checked = !!st.team_auto_enabled;
   const chkRevAll = $('#team-auto-rev-all');
   if (chkRevAll && document.activeElement !== chkRevAll) chkRevAll.checked = !!st.auto_review_all_tasks;
   teamSyncChecks(st);
  }
  teamPaintProjects(st);
  if (d) teamPaintLeft(d);
 }

 document.addEventListener('change', async e => {
  if (e.target && e.target.classList.contains('team-quota-inp')) {
   const id = e.target.dataset.id, kind = e.target.dataset.lim;
   const val = Number(e.target.value);
   if (!val || val < 1) return;
   try {
    const r = await fetch('/api/tasks/ai-members/' + encodeURIComponent(id) + '/limits', {
     method: 'POST',
     headers: {'Content-Type': 'application/json'},
     body: JSON.stringify(kind === 'win' ? {window_hours: val} : (kind === 'tmo' ? {timeout_min: val} : {max_per_window: val}))
    });
    if (r.ok) {
     const cardLim = e.target.closest('.team-lim-card');
     const chip = kind === 'max' && cardLim ? cardLim.querySelector('.team-chip') : null;
     if (chip) {
      const mUsed = chip.textContent.match(/(\d+)\//);
      const usedN = mUsed ? Number(mUsed[1]) : 0;
      chip.className = 'team-chip ' + teamChipCls(usedN, val);
      chip.textContent = CHU.daDung4 + ' ' + usedN + '/' + val;
     }
     say(CHU.daLuu);
     setTimeout(() => teamLoad(false, true), 200);
    }
    else { const j = await r.json().catch(() => ({})); say(j.error || CHU.khongLuuDuocHanMuc, true); }
   } catch (err) { say(err.message, true); }
   return;
  }
  if (!e.target || !e.target.closest('#team-ctrl-bar')) return;
  const bar = $('#team-ctrl-bar'); if (!bar) return;
  if (e.target.id === 'team-auto-toggle') {
   const on = e.target.checked;
   await fetch('/api/agent/settings', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({team_auto_enabled: on})
   });
   teamShowSaved();
   return;
  }
  if (e.target.id === 'team-auto-rev-all') {
   const on = e.target.checked;
   await fetch('/api/agent/settings', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({auto_review_all_tasks: on})
   });
   teamShowSaved();
   return;
  }
  if (e.target && e.target.classList.contains('team-chk-proj')) {
   const pid = e.target.dataset.id;
   const on = e.target.checked;
   try {
    const r = await fetch('/api/agent/projects/toggle', {
     method: 'POST',
     headers: {'Content-Type': 'application/json'},
     body: JSON.stringify({id: pid, enabled: on})
    });
    if (r.ok) teamShowSaved();
   } catch (_) {}
   return;
  }
  if (e.target.classList.contains('team-chk-work') || e.target.classList.contains('team-chk-rev') || e.target.id === 'team-inp-tasks' || e.target.id === 'team-inp-runs' || e.target.id === 'team-inp-vong') {
   const work = [...bar.querySelectorAll('.team-chk-work:checked')].map(x => x.dataset.name);
   const rev = [...bar.querySelectorAll('.team-chk-rev:checked')].map(x => x.dataset.name);
   const tLim = Number(($('#team-inp-tasks') || {}).value || 20);
   const rLim = Number(($('#team-inp-runs') || {}).value || 20);
   const vLim = Math.min(10, Math.max(1, Number(($('#team-inp-vong') || {}).value || 3)));
   const r = await fetch('/api/agent/settings', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
     team_daily_tasks_limit: tLim,
     team_daily_runs_limit: rLim,
     max_vong_sua: vLim
    })
   });
   if (r.ok) {
    try {
     const j = await r.json();
     const ts = (j.settings && j.settings.team_status) || {};
     const uTasks = $('#team-usage-tasks');
     if (uTasks && ts.daily_tasks != null) uTasks.innerHTML = teamDayChip(ts.daily_tasks, tLim, '');
     const uRuns = $('#team-usage-runs');
     if (uRuns && ts.daily_runs != null) uRuns.innerHTML = teamDayChip(ts.daily_runs, rLim, CHU.moiAiCongLai);
    } catch (_) {}
   }
   teamShowSaved();
  }
 });

 document.addEventListener('click', async e => {
  if (e.target && e.target.dataset && (e.target.dataset.team === 'safety-write' || e.target.dataset.team === 'safety-review')) {
   e.preventDefault();
   const laRaSoat = e.target.dataset.team === 'safety-review';
   const loaiAt = laRaSoat ? CHU.anToanRaSoat : CHU.anToanLamNgam;
   const id = e.target.dataset.id;
   const name = e.target.dataset.name || id;
   const btn = e.target;
   const _confirm = window.customConfirm || (typeof customConfirm === 'function' ? customConfirm : null);
   const ok = _confirm
    ? await _confirm({
      icon: 'info',
      title: CHU.kiemTra2 + loaiAt,
      subtitle: `${CHU.kiemTraCho} ${name} ${CHU.trongMoiTruongGiaLapTon}`,
      tone: 'neutral',
      confirmLabel: CHU.dongY
    })
    : false;
   if (!ok) return;
   btn.disabled = true;
   const oldText = btn.textContent;
   btn.textContent = CHU.dangKiemTra;
   try {
    const r = await fetch('/api/tasks/ai-members/' + encodeURIComponent(id) + (laRaSoat ? '/safety-review-test' : '/safety-write-test'), {
     method: 'POST',
     headers: {'Content-Type': 'application/json'},
     body: JSON.stringify({})
    });
    const d = await r.json();
    if (d.ok) {
     say(`${CHU.dat} ${name} ${CHU.daVuotQuaBaiKiemTra} ${loaiAt}`);
    } else {
     say(`${CHU.chuaDatCho} ${name}: ` + (d.ly_do || d.error || CHU.khongVuotQuaKiemTraAn), true);
    }
    setTimeout(() => teamLoad(false, true), 400);
   } catch (err) {
    say(CHU.loiKhiChayKiemTraAn + err.message, true);
    btn.disabled = false;
    btn.textContent = oldText;
   }
   return;
  }
  if (e.target && e.target.dataset && e.target.dataset.team === 'reset-quota') {
   e.preventDefault();
   const id = e.target.dataset.id;
   const name = e.target.dataset.name || id;
   const _confirm = window.customConfirm || (typeof customConfirm === 'function' ? customConfirm : null);
   const ok = _confirm
    ? await _confirm({
      icon: 'undo',
      title: `${CHU.datLaiLuotChayCua} ${name}`,
      subtitle: CHU.soLuotDaDungVaThoi,
      tone: 'neutral',
      confirmLabel: CHU.dongY
    })
    : false;
   if (!ok) return;
   try {
    const r = await fetch('/api/tasks/ai-members/' + encodeURIComponent(id) + '/reset-quota', {
     method: 'POST',
     headers: {'Content-Type': 'application/json'},
     body: '{}'
    });
    if (r.ok) {
     say(`${CHU.daDatLaiLuotVe0} ${name}`);
     setTimeout(() => teamLoad(false, true), 300);
    } else {
     const err = await r.json();
     say(err.error || CHU.khongDatLaiDuocLuot, true);
    }
   } catch (err) {
    say(err.message, true);
   }
   return;
  }
  if (e.target && e.target.id === 'team-stop-all') {
   e.preventDefault();
   const r = await fetch('/api/agent/stop_all', {method: 'POST'});
   if (r.ok) {
    const chk = $('#team-auto-toggle');
    if (chk) chk.checked = false;
    teamShowSaved(CHU.daDungTatCa);
    setTimeout(() => teamLoad(false, true), 300);
   }
  }
 });

 function teamSync() {      // tự bật/tắt khối Đội AI (tab phụ Đội AI)
  try {
   const wantTool = state.page === 'Tool';
   if (wantTool) toolShow();
   const a = $('#team-section'); if (!a) return;
   const wantTeam = teamWant();
   if (TEAM.active !== wantTeam || a.classList.contains('hidden') === wantTeam) teamShow(wantTeam);
  } catch (e) { /* trang chưa sẵn sàng */ }
 }
 window.teamSync = teamSync;
 window.teamReload = () => teamLoad(false, true);
 async function teamScan() {
  const box = $('#team-scan'); if (!box || TEAM.scanning) return; TEAM.scanning = true;
  box.classList.remove('hidden'); box.innerHTML = ('<span class="helper">' + CHU.dangQuet + '</span>');
  try {
   const d = await call('/api/tasks/ai-members/scan');
   const tot = d.files + CHU.tep + (d.db_rows ? CHU.va + d.db_rows + CHU.mucTrongCoSoDuLieu : '');
   box.innerHTML = d.total_hits
    ? '<div class="team-scan-head bad"><strong>' + I('alert') + CHU.co + d.total_hits + (' ' + CHU.choGiongBiMat + '</strong><span>' + CHU.daQuet + ' ') + tot + (CHU.chiHienViTriKhongHien + '</span></div>') + d.hits.map(h => '<div class="team-scan-row"><span class="team-scan-file">' + esc(h.file) + ('</span><span>' + CHU.dong4 + ' ') + h.line + '</span><span class="type-pill">' + esc(h.kind) + '</span></div>').join('')
    : '<div class="team-scan-head good"><strong>' + I('check') + (' ' + CHU.khongThayChuoiGiongBiMat + '</strong><span>' + CHU.daQuet + ' ') + tot + '.</span></div>';
  } catch (e) { box.innerHTML = ('<span class="helper">' + CHU.khongQuetDuocThuLaiSau + '</span>'); }
  TEAM.scanning = false;
 }
 async function teamGoTasks(name) {
  if (state.page !== 'tasks') window.setPage('tasks');
  const f = (typeof window.tkShowWho === 'function' && document.querySelector('#tasks-page .tk-subview-btn')) ? window.tkShowWho : await teamWait(() => typeof window.tkShowWho === 'function' && document.querySelector('#tasks-page .tk-subview-btn') ? window.tkShowWho : null);
  if (f) f(name);
 }
 async function teamGoHistory(name) {
  if (state.page !== 'tasks') window.setPage('tasks');
  const f = (typeof window.tkOpenGitHistory === 'function' && document.querySelector('#tasks-page .tk-subview-btn')) ? window.tkOpenGitHistory : await teamWait(() => typeof window.tkOpenGitHistory === 'function' && document.querySelector('#tasks-page .tk-subview-btn') ? window.tkOpenGitHistory : null);
  if (f) f(name);
 }
 function teamKeyHtml(m) {      // hướng dẫn nhập khóa ở Keychain Access; app chỉ kiểm tra có hay không
  const k = m.key || {};
  const st = k.has === true ? '<span class="team-key-st good">' + I('check') + (' ' + CHU.daThayKhoaTrongKeychain + '</span>') : (k.has === false ? '<span class="team-key-st bad">' + I('alert') + (' ' + CHU.chuaThayKhoa + '</span>') : ('<span class="team-key-st">' + CHU.chuaKiemTraDuoc + '</span>'));
  const row = (label, val) => '<div class="team-key-row"><span>' + label + '</span><code>' + esc(val) + '</code><button class="mini-btn" type="button" data-team="copy" data-text="' + esc(val) + ('">' + CHU.saoChep + '</button></div>');
  return '<section class="modal" role="dialog" aria-modal="true" aria-labelledby="team-key-title"><div class="modal-head"><div><div class="eyebrow">KHÓA API</div><h2 id="team-key-title">' + esc(m.name) + ('</h2></div><button class="icon-btn" type="button" data-team="key-close" aria-label="' + CHU.dong2 + '"><svg class="ico"><use href="#i-x"/></svg></button></div>') +
   '<div class="team-key-body"><div>' + st + ('</div><ol class="team-key-steps"><li>' + CHU.bam + ' <b>' + CHU.moKeychainAccess + '</b>.</li><li>' + CHU.chonMenu + ' <b>File, New Password Item</b> ' + CHU.hoacBamDau + '</li><li>' + CHU.dienDungHaiTenDuoiDay + ' ') + esc(m.name) + (' ' + CHU.vaoOMatKhauBam + ' <b>Add</b>.</li><li>' + CHU.quayLaiDayBam + ' <b>' + CHU.kiemTraLai + '</b>.</li></ol>') +
   row(CHU.tenMuc, k.service || '') + row(CHU.taiKhoan, k.account || '') +
   ('<p class="helper">' + CHU.khoaChiNamTrongKeychainApp + '</p>') +
   ('<div class="team-key-actions"><button class="secondary" type="button" data-team="key-open">' + CHU.moKeychainAccess + '</button><button class="primary" type="button" data-team="key-recheck" data-id="') + esc(m.id) + ('">' + CHU.kiemTraLai + '</button></div></div></section>');
 }
 function teamKeyOpen(id) {
  const m = TEAM.data && TEAM.data.members.find(x => x.id === id); if (!m || !m.key) return;
  let v = $('#team-key');
  if (!v) { v = document.createElement('div'); v.id = 'team-key'; v.className = 'modal-backdrop team-keymodal hidden'; v.addEventListener('mousedown', e => { v.dataset.mc = e.target === v ? '1' : ''; }); v.addEventListener('click', e => { if (e.target === v && v.dataset.mc) teamKeyClose(); }); }
  document.body.appendChild(v); v.innerHTML = teamKeyHtml(m); v.classList.remove('hidden');
 }
 function teamKeyClose() { const v = $('#team-key'); if (v) { v.classList.add('hidden'); v.replaceChildren(); } }
 async function teamKeyRecheck(id) {
  try {
   const d = await call('/api/tasks/ai-members?connect=1&refresh=1'); TEAM.data = d;
   const grid = $('#team-grid'); if (grid) teamPaint(d, grid);
   const m = d.members.find(x => x.id === id), v = $('#team-key');
   if (m && v && !v.classList.contains('hidden')) v.innerHTML = teamKeyHtml(m);
   const has = m && m.key ? m.key.has : null;
   say(has === true ? CHU.daThayKhoaTrongKeychain : (has === false ? CHU.chuaThayKhoa : CHU.chuaKiemTraDuoc));
  } catch (e) { say(CHU.khongKiemTraDuoc, true); }
 }
 async function teamAcct(id) {
  const v = window.prompt(CHU.emailTaiKhoanCuaAiNay, '');
  if (v === null) return;
  try { await call('/api/tasks/ai-members/' + encodeURIComponent(id) + '/account', {method: 'POST', body: JSON.stringify({email: v.trim()})}); say(CHU.daLuuEmail); if (typeof teamScan === 'function') teamScan(); } catch (e) { say((e && e.message) || CHU.khongLuuDuoc, true); }
 }
 async function teamKeyOpenApp() { try { await call('/api/tasks/ai-members/open-keychain', {method: 'POST', body: '{}'}); say(CHU.daMoKeychainAccess); } catch (e) { say((e && e.message) || CHU.khongMoDuoc, true); } }
 async function teamCopy(text) {
  try { await navigator.clipboard.writeText(text); say(CHU.daSaoChep); }
  catch (e) { const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); say(CHU.daSaoChep); } catch (e2) { say(CHU.khongSaoChepDuoc, true); } ta.remove(); }
 }
 document.addEventListener('keydown', e => { const v = $('#team-key'); if (e.key === 'Escape' && v && !v.classList.contains('hidden')) { e.stopPropagation(); teamKeyClose(); } }, true);
 document.addEventListener('keydown', e => {
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === 'Enter' && e.target && e.target.classList.contains('team-key-inp')) {
   e.preventDefault();
   const mid = e.target.dataset.keyFor;
   if (mid) teamSaveKey(mid);
  }
 });
 async function teamToggleKind(id, kind) {      // chọn hoặc bỏ một cách kết nối, lưu ngay (chặn cách không hỗ trợ hoặc chưa sẵn sàng)
  const m = TEAM.data && TEAM.data.members.find(x => x.id === id); if (!m) return;
  const supList = Array.isArray(m.supported_kinds) ? m.supported_kinds : TEAM_KINDS;
  const cMap = (m.connect && m.connect.kinds) || {};
  const cur = new Set(m.kinds || []);
  if (!cur.has(kind)) {
   if (!supList.includes(kind)) { say(m.name + CHU.khongHoTro + kind, true); return; }
   const ci = cMap[kind];
   if (ci && ci.state === 'unready') { say(kind + CHU.chuaSanSang3 + (ci.label || CHU.chuaCauHinh), true); return; }
  }
  if (cur.has(kind)) cur.delete(kind); else cur.add(kind);
  if (!cur.size) { say(CHU.canChonItNhatMotCach, true); return; }
  try {
   await call('/api/tasks/ai-members/' + encodeURIComponent(id), {method: 'POST', body: JSON.stringify({kinds: TEAM_KINDS.filter(k => cur.has(k)), check_supported: true})});
   TEAM.openId = id; await teamLoad(false, true); say(CHU.daLuu);
  } catch (e) { say((e && e.message) || CHU.khongLuuDuoc, true); }
 }
 async function teamSaveKey(id) {      // lưu hoặc xóa khóa API từ ô nhập trực tiếp
  const inp = document.querySelector(`.team-key-inp[data-key-for="${CSS.escape(id)}"]`);
  const val = inp ? inp.value.trim() : '';
  try {
   const res = await call('/api/tasks/ai-members/' + encodeURIComponent(id) + '/key', {method: 'POST', body: JSON.stringify({key: val})});
   if (inp) inp.value = '';
   say(res.action === 'deleted' ? CHU.daXoaKhoaKhoiKeychain : CHU.daLuuKhoaVaoKeychain);
   await teamLoad(false, true);
  } catch (e) { say((e && e.message) || CHU.khongLuuDuocKhoa, true); }
 }
 async function teamTryCall(id) {      // thử gọi agy -p 1
  try {
   say(CHU.dangThuGoi + id + '…');
   const res = await call('/api/tasks/ai-members/' + encodeURIComponent(id) + '/try-call', {method: 'POST', body: '{}'});
   say(res.message || (res.ok ? CHU.goiThanhCong : CHU.goiThatBai), !res.ok);
   await teamLoad(false, true);
  } catch (e) { say((e && e.message) || CHU.khongGoiDuoc, true); }
 }
 document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('[data-team]'); if (!b || b.disabled) return;
  const k = b.dataset.team;
  if (k === 'scan') teamScan(); else if (k === 'tasks') teamGoTasks(b.dataset.name); else if (k === 'history') teamGoHistory(b.dataset.name); else if (k === 'kind') teamToggleKind(b.dataset.id, b.dataset.kind); else if (k === 'key-save') teamSaveKey(b.dataset.id); else if (k === 'try-call') teamTryCall(b.dataset.id); else if (k === 'acct') teamAcct(b.dataset.id); else if (k === 'key') teamKeyOpen(b.dataset.id); else if (k === 'key-close') teamKeyClose(); else if (k === 'key-open') teamKeyOpenApp(); else if (k === 'key-recheck') teamKeyRecheck(b.dataset.id); else if (k === 'copy') teamCopy(b.dataset.text || ''); else if (k === 'add-name') teamAddNamed(b.dataset.name || ''); else if (k === 'rejoin') teamRejoin(b.dataset.name || ''); else if (k === 'suggest-hide') teamSuggestHide(b.dataset.name || ''); else if (k === 'suggest-unhide') teamSuggestUnhide(b.dataset.name || ''); else if (k === 'entry') teamEntryStart(b.dataset.id); else if (k === 'grade') teamEntryGrade(b.dataset.id); else if (k === 'leave') teamLeave(b.dataset.id, b.dataset.name); else if (k === 'hide') teamHide(b.dataset.id, b.dataset.name); else if (k === 'unhide') teamUnhide(b.dataset.id, b.dataset.name);
 });

 function updateMcpBulk() {
  const bar = $('#mcp-bulk'); if (!bar) return;
  const tools = state.items.filter(x => x.type === 'Tool'), ids = tools.filter(x => !(x.enabled === false || x.enabled === 0)).map(x => x.id);
  const left = bar.querySelector('.mcp-bulk-left');
  if (state.page !== 'Tool' || state.toolsSub === 'chrome-devtools') { bar.classList.add('hidden'); return; }
  if (!tools.length) { bar.classList.add('hidden'); if (left) left.classList.add('hidden'); return; }
  if (left) left.classList.remove('hidden');
  if (ids.some(id => !mcpState[id])) { bar.classList.add('hidden'); return; }
  const on = tools.filter(x => mcpState[x.id] && mcpState[x.id].connected).length;
  const allOn = !!ids.length && !ids.some(id => !mcpState[id].connected);
  bar.classList.remove('hidden');
  const btn = $('#mcp-toggle-all');
  if (btn) {
   btn.textContent = allOn ? CHU.ngatKetNoiTatCa : CHU.ketNoiTatCa;
   btn.toggleAttribute('data-mcp-connect-all', !allOn); btn.toggleAttribute('data-mcp-disconnect-all', allOn);
   btn.disabled = !ids.length && on === 0;
  }
 }
 function updateMcpBanner() {
  updateMcpBulk();
  const host = $('#mcp-banner'); if (!host) return;
  const ids = state.items.filter(x => x.type === 'Tool' && !(x.enabled === false || x.enabled === 0)).map(x => x.id);
  if (state.page !== 'Tool' || state.toolsSub === 'chrome-devtools' || !ids.length || ids.some(id => !mcpState[id])) { host.classList.add('hidden'); return; }
  const off = ids.filter(id => !mcpState[id].connected);
  if (!off.length) { host.classList.add('hidden'); return; }
  host.classList.remove('hidden');
  const nextBannerHtml = `<span class="mcp-banner-ico">${I('alert')}</span><div class="mcp-banner-text"><strong>${off.length === ids.length ? CHU.chuaCoKetNoiNaoDang : off.length + CHU.ketNoiChuaHoatDong}</strong><p>${CHU.aiChuaGoiDuocCacDich}</p></div>`;
  if (!window.scmSwr?.sameDom(host, nextBannerHtml)) host.innerHTML = nextBannerHtml;
 }
 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-mcp-connect-all]'); if (!b) return;
  const targets = state.items.filter(x => x.type === 'Tool' && !(x.enabled === false || x.enabled === 0) && !(mcpState[x.id] && mcpState[x.id].connected)); if (!targets.length) return;
  const ok = await customConfirm({icon: 'check', title: CHU.ketNoiCacMcpServer, subtitle: targets.length + CHU.ketNoiSeDuocKichHoat, tone: 'neutral', confirmLabel: CHU.dongY});
  if (ok !== true) return;
  b.disabled = true; let okCount = 0; const bad = [];
  for (const x of targets) { try { await call('/api/tools/' + encodeURIComponent(x.id) + '/mcp/connect', {method: 'POST', body: JSON.stringify({confirm: true})}); okCount++; } catch (err) { bad.push(x.name + ': ' + err.message); } await refreshMcpCard(x.id); }
  say(bad.length ? CHU.daKetNoi + okCount + '/' + targets.length + CHU.loi2 + bad.join(' · ') : CHU.daKetNoi + okCount + ' MCP server', !!bad.length);
  updateMcpBanner();
 });
/* công tắc Tự nhận việc làm và Tự rà soát trong thẻ từng AI: ghi vào đúng hai danh sách cũ team_work_agents, team_review_agents qua API sẵn có, AI nào cũng dùng được (không viết cứng tên) */
 document.addEventListener('change', async e => {
  const el = e.target && e.target.closest ? e.target.closest('.team-pool-sw') : null; if (!el) return;
  const key = el.dataset.pool === 'review' ? 'team_review_agents' : 'team_work_agents';
  const name = el.dataset.name || ''; const low = name.toLowerCase();
  const cur = Array.isArray((TEAM.agent || {})[key]) ? TEAM.agent[key].slice() : [];
  const next = cur.filter(n => String(n).toLowerCase() !== low); if (el.checked) next.push(name);
  try {
   const r = await fetch('/api/agent/settings', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({[key]: next})});
   const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || CHU.khongThucHienDuoc);
   TEAM.agent = Object.assign({}, TEAM.agent || {}, {[key]: next}); teamShowSaved();
  } catch (err) { el.checked = !el.checked; say(err.message, true); }
 });
 document.addEventListener('click', async e => {
  const b = e.target.closest && e.target.closest('[data-mcp-disconnect-all]'); if (!b) return;
  const targets = state.items.filter(x => x.type === 'Tool' && mcpState[x.id] && mcpState[x.id].connected); if (!targets.length) return;
  const ok = await customConfirm({icon: 'warning', title: CHU.ngatKetNoiCacMcpServer, subtitle: targets.length + CHU.ketNoiMcpSeTamThoi, tone: 'neutral', confirmLabel: CHU.dongY});
  if (ok !== true) return;
  b.disabled = true; let okCount = 0; const bad = [];
  for (const x of targets) { try { await call('/api/tools/' + encodeURIComponent(x.id) + '/mcp/disconnect', {method: 'POST', body: JSON.stringify({})}); okCount++; } catch (err) { bad.push(x.name + ': ' + err.message); } await refreshMcpCard(x.id); }
  say(bad.length ? CHU.daNgat + okCount + '/' + targets.length + CHU.loi2 + bad.join(' · ') : CHU.daNgatKetNoi + okCount + CHU.mcpServerCauHinhVanDuoc, !!bad.length);
  updateMcpBanner();
 });
 /* ---------- Nhóm A2: nhấn giữ rồi kéo để đổi chỗ thẻ Đội AI (đúng kỹ thuật FLIP 5 bước đã sửa ở đọc vị trí cũ tất cả thẻ →
 di chuyển DOM → đọc vị trí mới tất cả thẻ → ghi transform cho tất cả → ép tính layout MỘT LẦN → ghi hiệu ứng; không đọc/ghi xen kẽ từng thẻ). ---------- */
 const TSORT = {delay: 180, tolerance: 12, anim: 200, cool: 90, edge: 80, maxScroll: 14};   /* cool = khoảng cách tối thiểu giữa hai lần đổi chỗ */
 const TSORT_SKIP = 'button,a,input,textarea,select,summary,details,.uni-menu-pop';
 let tSortSt = null;
 function tSortCleanup(st) {
  clearTimeout(st.timer); clearTimeout(st.pressTimer); cancelAnimationFrame(st.raf);
  if (st.card) st.card.classList.remove('sort-press', 'sort-placeholder');
  if (st.ghost) st.ghost.remove();
  document.documentElement.classList.remove('is-sorting');
  try { if (st.card && st.card.hasPointerCapture && st.card.hasPointerCapture(st.pid)) st.card.releasePointerCapture(st.pid); } catch (e) {}
  if (st.host) teamLayoutMasonry(st.host);
 }
 function tSortActivate() {
  const st = tSortSt; if (!st || st.phase !== 'pending') return;
  clearTimeout(st.timer); clearTimeout(st.pressTimer);
  if (!st.card.isConnected) { tSortCleanup(st); tSortSt = null; return; }
  st.phase = 'active'; st.timer = null;
  st.scroller = st.host.closest('.content') || null;   /* vùng cuộn thật của trang (không phải window) */
  const r = st.card.getBoundingClientRect(); st.r0 = r;
  const g = st.card.cloneNode(true); g.removeAttribute('data-team-card'); g.classList.remove('sort-press'); g.classList.add('sort-ghost');
  g.style.cssText = 'position:fixed;left:' + r.left + 'px;top:' + r.top + 'px;width:' + r.width + 'px;height:' + r.height + 'px;margin:0;z-index:10050;pointer-events:none;will-change:transform;';
  document.body.appendChild(g); st.ghost = g;
  st.card.classList.remove('sort-press'); st.card.classList.add('sort-placeholder');
  document.documentElement.classList.add('is-sorting');
  try { st.card.setPointerCapture(st.pid); } catch (e) {}
  st.lastSwap = 0; st.raf = requestAnimationFrame(tSortFrame);
 }
 function tSortFlipMove(st, target) {
  const host = st.host, cards = [...host.querySelectorAll(':scope > .team-card')];
  const first = new Map(cards.map(c => [c, c.getBoundingClientRect()]));   /* 1) đọc vị trí cũ, tất cả thẻ */
  const after = !!(st.card.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING);
  host.insertBefore(st.card, after ? target.nextSibling : target);
  const last = new Map(cards.map(c => [c, c.getBoundingClientRect()]));   /* 2) đọc vị trí mới, tất cả thẻ (chưa ghi gì) */
  const moving = [];
  for (const c of cards) {   /* 3) ghi transform đảo ngược cho thẻ cần trượt (chỉ ghi, chưa ép layout) */
   if (c === st.card) continue;
   const f = first.get(c), l = last.get(c), dx = f.left - l.left, dy = f.top - l.top;
   if (dx || dy) { c.style.transition = 'none'; c.style.transform = 'translate(' + dx + 'px,' + dy + 'px)'; moving.push(c); }
  }
  if (moving.length) {
   moving[0].offsetHeight;   /* 4) ép tính layout lại một lần duy nhất cho cả lô */
   for (const c of moving) { c.style.transition = 'transform ' + TSORT.anim + 'ms cubic-bezier(.2,0,0,1)'; c.style.transform = ''; }   /* 5) ghi để chạy hiệu ứng */
   setTimeout(() => moving.forEach(c => { c.style.transition = ''; }), TSORT.anim + 40);
  }
  st.moved = true;
 }
 function tSortFrame() {
  const st = tSortSt; if (!st || st.phase !== 'active') return;
  st.raf = requestAnimationFrame(tSortFrame);
  if (!st.card.isConnected) { tSortEnd(false); return; }
  st.ghost.style.transform = 'translate3d(' + (st.x - st.sx) + 'px,' + (st.y - st.sy) + 'px,0) scale(1.02)';
  /* tự cuộn khi kéo sát mép trên hoặc dưới vùng cuộn thật (.content), không phải window */
  const sc = st.scroller, box = sc ? sc.getBoundingClientRect() : {top: 0, bottom: window.innerHeight || 0};
  if (box.bottom > box.top) {
   let dy = 0;
   if (st.y < box.top + TSORT.edge) dy = -Math.ceil((box.top + TSORT.edge - st.y) / TSORT.edge * TSORT.maxScroll);
   else if (st.y > box.bottom - TSORT.edge) dy = Math.ceil((st.y - (box.bottom - TSORT.edge)) / TSORT.edge * TSORT.maxScroll);
   if (dy) { if (sc) sc.scrollTop += dy; else window.scrollBy(0, dy); }
  }
  const now = Date.now();
  const minCool = Math.max(TSORT.cool, TSORT.anim + 60);
  if (now - st.lastSwap < minCool) return;
  if (st.lastSwap && Math.hypot(st.x - st.swapX, st.y - st.swapY) < TSORT.tolerance) return;
  /* trong bố cục xếp gạch (thẻ cao thấp khác nhau), chỉ đổi chỗ khi con trỏ nằm hẳn trong khung thẻ đích
 và đã dịch chuyển sau lần đổi trước, tránh nhảy qua lại (ping-pong) khi các thẻ tự dồn cột. */
  const hit = c => { const r = c.getBoundingClientRect(); return st.x >= r.left && st.x <= r.right && st.y >= r.top && st.y <= r.bottom; };
  if (hit(st.card)) return;
  let best = null;
  for (const c of st.host.querySelectorAll(':scope > .team-card')) {
   if (c === st.card) continue;
   if (hit(c)) { best = c; break; }
  }
  if (best) { st.lastSwap = now; st.swapX = st.x; st.swapY = st.y; tSortFlipMove(st, best); }
 }
 function tSortEnd(commit) {
  const st = tSortSt; if (!st) return; tSortSt = null;
  if (st.phase === 'pending') { tSortCleanup(st); return; }
  cancelAnimationFrame(st.raf);
  const done = () => {
   tSortCleanup(st);
   if (commit && st.moved) { teamSaveOrder([...st.host.querySelectorAll(':scope > .team-card[data-team-card]')].map(c => c.dataset.teamCard)); }
  };
  if (!commit || !st.ghost) { done(); return; }
  const r = st.card.getBoundingClientRect();
  st.ghost.style.transition = 'transform 160ms cubic-bezier(.2,0,0,1)';
  st.ghost.style.transform = 'translate3d(' + (r.left - st.r0.left) + 'px,' + (r.top - st.r0.top) + 'px,0) scale(1)';
  setTimeout(done, 170);
 }
 document.addEventListener('pointerdown', e => {
  if (tSortSt || e.button !== 0 || !e.isPrimary) return;
  const t = e.target; if (!t || !t.closest) return;
  const card = t.closest('#team-grid > .team-card[data-team-card]');
  if (!card || t.closest(TSORT_SKIP)) return;
  const st = tSortSt = {phase: 'pending', card, host: card.parentElement, pid: e.pointerId, sx: e.clientX, sy: e.clientY, x: e.clientX, y: e.clientY};
  st.pressTimer = setTimeout(() => { if (tSortSt === st && st.phase === 'pending') card.classList.add('sort-press'); }, 90);
  st.timer = setTimeout(tSortActivate, TSORT.delay);
 }, true);
 document.addEventListener('pointermove', e => {
  const st = tSortSt; if (!st || e.pointerId !== st.pid) return;
  st.x = e.clientX; st.y = e.clientY;
  if (st.phase === 'pending' && Math.hypot(st.x - st.sx, st.y - st.sy) > TSORT.tolerance) {
   if (e.pointerType === 'touch') { tSortCleanup(st); tSortSt = null; } else tSortActivate();   /* kéo nhanh vẫn nhận, không bắt chờ 180ms */
  }
 }, true);
 document.addEventListener('pointerup', e => { if (tSortSt && e.pointerId === tSortSt.pid) tSortEnd(true); }, true);
 document.addEventListener('pointercancel', e => { if (tSortSt && e.pointerId === tSortSt.pid) tSortEnd(false); }, true);
 document.addEventListener('dragstart', e => { if (tSortSt) e.preventDefault(); }, true);
 document.addEventListener('selectstart', e => { if (tSortSt) e.preventDefault(); }, true);

 /*<chung>*/
 Object.assign(SD, {viHoaDau});
 /*</chung>*/
})();
