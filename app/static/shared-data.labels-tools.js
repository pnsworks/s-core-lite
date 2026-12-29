/* Kho dữ liệu chung: nhãn, Công cụ & kết nối (tách từ shared-data.js). Biến dùng chung: window.__SD */
(() => {
 'use strict';
 /*<chung>*/
 const SD = window.__SD; if (!SD || SD.__p2) return; SD.__p2 = true;
 const {$, esc, call, say, PALETTE, L, mcpState, I, loadLabels, btn, rerenderLists} = SD;
 function updateMcpBanner(...a) { return SD.updateMcpBanner.apply(this, a); }
 function viHoaDau(...a) { return SD.viHoaDau.apply(this, a); }
 function teamEntry(...a) { return SD.teamEntry.apply(this, a); }
 function teamEntryBtns(...a) { return SD.teamEntryBtns.apply(this, a); }
 function teamLimitsBlock(...a) { return SD.teamLimitsBlock.apply(this, a); }
 Object.assign(SD, {closeLabelManager, openLabelManager, teamCard});
 /*</chung>*/
 /* ---------- labels: manager window ---------- */
 let lmColor = PALETTE[0], lmQuery = '';   /* ô tìm kiếm trong hộp Quản lý nhãn tệp */
 function closeLabelManager() { const el = document.getElementById('label-mgr'); if (el) { el.remove(); rerenderLists(); } }
 function renderLabelManagerList() {
  const host = $('#lm-list'); if (!host) return;
  const q = foldVi(lmQuery.trim()), shown = q ? L.tags.filter(t => foldVi(t.name).includes(q)) : L.tags;
  host.innerHTML = shown.length ? shown.map(t => {
   const itCnt = Number(t.item_count) || 0;
   const tkCnt = Number(t.task_count) || 0;
   let cntText = CHU.c0Tep;
   if (tkCnt && itCnt) cntText = `${tkCnt} ${CHU.viec3} ${itCnt} ${CHU.tep6}`;
   else if (tkCnt) cntText = `${tkCnt} ${CHU.viec4}`;
   else if (itCnt) cntText = `${itCnt} ${CHU.tep6}`;
   return `<div class="lm-row" data-lm-row="${esc(t.id)}"><input type="color" class="lm-color" value="${esc(t.color)}" aria-label="${window.liteLanguage.select("Màu nhãn ", "Label color for ")}${esc(t.name)}"><input class="lm-name" value="${esc(t.name)}" maxlength="40" aria-label="${CHU.tenNhan}"><span class="lm-count">${cntText}</span><button type="button" class="mini-btn danger" data-lm-delete="${esc(t.id)}" aria-label="${window.liteLanguage.select("Xóa nhãn ", "Delete label ")}${esc(t.name)}">${CHU.xoa}</button></div>`;
  }).join('') : ('<p class="helper lm-empty">' + (L.tags.length ? CHU.khongTimThayNhanNao : CHU.chuaCoNhanNaoThemNhan) + '</p>');
 }
 async function openLabelManager() {
  closeLabelManager(); lmColor = PALETTE[L.tags.length % PALETTE.length]; lmQuery = '';
  const wrap = document.createElement('div'); wrap.id = 'label-mgr'; wrap.className = 'uni-modal-backdrop';
  wrap.innerHTML = `<div class="uni-modal" role="dialog" aria-modal="true" aria-labelledby="lm-title"><div class="uni-modal-head"><div><h2 id="lm-title">${CHU.quanLyNhanTep}</h2><p>${CHU.nhanDungDePhanLoaiDu}</p></div><button type="button" class="uni-x" data-lm-close aria-label="${CHU.dong2}">${I('x')}</button></div><div class="uni-modal-body">${L.tags.length > (window.SCM_NGUONG_TIM_NHAN || 12) ? `<input type="text" id="lm-search" class="lm-search" placeholder="${CHU.timKiem}" aria-label="${CHU.timKiem}" autocomplete="off">` : ''}<div id="lm-list" class="lm-list"></div><form id="lm-new" class="lm-new" novalidate><div class="lm-new-row"><input id="lm-name" aria-label="${CHU.themNhanMoi}" maxlength="40" placeholder="${CHU.viDuGiaoDienTraiNghiem}" autocomplete="off"><button class="primary btn-add" type="submit" disabled>${I('plus')} ${CHU.them}</button></div><div class="lm-palette" id="lm-palette" role="radiogroup" aria-label="${CHU.mauNhan}"><label class="lm-swatch lm-custom" id="lm-custom" title="${CHU.chonMauTuyChinh}"><input type="color" id="lm-custom-color" value="#3b82f6" aria-label="${CHU.mauTuyChinh2}"><span aria-hidden="true">+</span></label>${PALETTE.map(c => `<button type="button" role="radio" aria-checked="${c === lmColor}" class="lm-swatch${c === lmColor ? ' on' : ''}" data-color="${c}" style="--tag:${c}" aria-label="${window.liteLanguage.select("Màu ", "Color ")}${c}"></button>`).join('')}</div></form></div></div>`;
  document.body.appendChild(wrap); renderLabelManagerList();
  const sr = $('#lm-search'); if (sr) sr.addEventListener('input', () => { lmQuery = sr.value; renderLabelManagerList(); });
  const n = $('#lm-name'); if (n) n.focus();
 }
 window.openLabelManager = openLabelManager;
 window.closeLabelManager = closeLabelManager;
 window.loadLabels = loadLabels;
 window.getLabelsList = () => L.tags;
 document.addEventListener('click', async e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest('[data-lm-close]') || t.id === 'label-mgr') { closeLabelManager(); return; }
  const sw = t.closest('.lm-swatch:not(.lm-custom)');
  if (sw) { lmColor = sw.dataset.color; document.querySelectorAll('.lm-swatch').forEach(b => { b.classList.toggle('on', b === sw); b.setAttribute('aria-checked', String(b === sw)); }); const cu = $('#lm-custom'); if (cu) cu.classList.remove('picked'); return; }
  const del = t.closest('[data-lm-delete]');
  if (del) {
   const tag = L.tags.find(x => x.id === del.dataset.lmDelete); if (!tag) return;
   const totalCnt = (Number(tag.item_count) || 0) + (Number(tag.task_count) || 0);
   const ok = await customConfirm({icon: 'trash', title: window.liteLanguage.select("Xóa nhãn tệp", "Delete file label"), subtitle: CHU.nhanTep2 + tag.name.replace(/\.+$/, '') + CHU.seBiXoa + CHU.banCoChacChanTiepTuc2, tone: 'danger', confirmLabel: CHU.dongY});
   if (ok !== true) return;
   try { await call('/api/tags/' + encodeURIComponent(tag.id), {method: 'DELETE'}); await loadLabels(); renderLabelManagerList(); say(CHU.daXoaNhanTep); } catch (err) { say(err.message, true); }
  }
 });
 document.addEventListener('change', async e => {
  const row = e.target.closest && e.target.closest('[data-lm-row]'); if (!row || !(e.target.matches('.lm-name') || e.target.matches('.lm-color'))) return;
  const id = row.dataset.lmRow, name = row.querySelector('.lm-name').value.trim(), color = row.querySelector('.lm-color').value;
  try {
   if (!name) throw Error(CHU.tenNhanKhongDuocDeTrong);
   await call('/api/tags/' + encodeURIComponent(id), {method: 'PUT', body: JSON.stringify({name, color})}); say(CHU.daLuuNhanTep);
  } catch (err) { say(err.message, true); }
  await loadLabels(); renderLabelManagerList();
 });
 document.addEventListener('input', e => {
  const t = e.target; if (!t || t.id !== 'lm-custom-color') return;
  lmColor = t.value; const cu = $('#lm-custom'); document.querySelectorAll('.lm-swatch').forEach(b => { b.classList.toggle('on', b === cu); b.setAttribute('aria-checked', String(b === cu)); });
  if (cu) { cu.classList.add('picked'); cu.style.setProperty('--tag', t.value); }
 });
 /* tên nhãn trùng thì ô nhập viền đỏ ngay khi gõ; bấm Thêm thì báo bằng thông báo của bộ, không gọi máy chủ (so không phân biệt hoa thường) */
 const lmTrung = v => { const k = String(v || '').trim().toLocaleLowerCase('vi'); return !!k && L.tags.some(t => String(t.name || '').trim().toLocaleLowerCase('vi') === k); };
 function lmSyncAddBtn() { const i = $('#lm-name'), b = document.querySelector('#lm-new button[type="submit"]'); if (b) b.disabled = !(i && i.value.trim()); }
 function lmBaoTrung() { const i = $('#lm-name'); lmSyncAddBtn(); if (!i) return false; const x = lmTrung(i.value); i.classList.toggle('dup', x); i.setAttribute('aria-invalid', x ? 'true' : 'false'); return x; }
 document.addEventListener('input', e => { if (e.target && e.target.id === 'lm-name') lmBaoTrung(); });
 document.addEventListener('submit', async e => {
  if (!e.target.matches || !e.target.matches('#lm-new')) return; e.preventDefault();
  const name = $('#lm-name').value.trim(); if (!name) { say(CHU.nhapTenNhanTruoc, true); return; }
  if (lmBaoTrung()) { say(CHU.tenNhanTepDaTonTai, true); $('#lm-name').focus(); return; }
  try { await call('/api/tags', {method: 'POST', body: JSON.stringify({name, color: lmColor})}); await loadLabels(); $('#lm-name').value = ''; lmBaoTrung(); lmColor = PALETTE[L.tags.length % PALETTE.length]; renderLabelManagerList(); document.querySelectorAll('.lm-swatch').forEach(b => { const on = b.dataset.color === lmColor; b.classList.toggle('on', on); b.setAttribute('aria-checked', String(on)); }); const cu2 = $('#lm-custom'); if (cu2) cu2.classList.remove('picked'); say(CHU.daThemNhanTep); } catch (err) { say(err.message, true); }
 });

 /* ---------- Công cụ & kết nối ---------- */
 const svcIcon = x => `<div class="record-icon">${I('server')}</div>`;
 function mcpToolsChipsHtml(tools) {
  if (!Array.isArray(tools) || !tools.length) return '';
  return '<div class="mcp-tools-chips">' + tools.map(t => '<span class="mcp-tool-chip" title="' + esc(t.description || t.title || t.name) + '">' + ico('gear') + esc(t.title || t.name) + '</span>').join('') + '</div>';
 }
 function mcpCard(x) {
  let c = {}; try { c = JSON.parse(x.config_json || '{}'); } catch (e) {}
  const off = x.enabled === false || x.enabled === 0, stdio = c.protocol === 'stdio';
  const addr = stdio ? [c.command, ...(c.args || [])].join(' ') : (c.endpoint || CHU.chuaCauHinhEndpoint);
  const typePill = stdio ? (I('laptop') + CHU.chayTrenMayNay2) : (I('server') + CHU.ketNoiQuaMang2);
  const cached = !off ? mcpState[x.id] : null;
  const isCon = Boolean(cached && cached.connected);
  const pillCls = isCon ? 'mcp-on' : 'mcp-off';
  const pillTxt = off ? CHU.daTat : (cached ? (isCon ? CHU.daKetNoi2 : (cached.state === 'disabled' ? CHU.daTat : CHU.chuaKetNoi)) : CHU.dangKiemTra);
  const cntHtml = isCon ? (I('gear') + ' ' + esc(cached.tool_count || 0) + CHU.congCu2) : '';
  const actHtml = isCon ? (I('check') + CHU.dangHoatDong) : '';
  const resHtml = off ? CHU.serverDangTat : (cached ? (isCon ? '' : (cached.state === 'disabled' ? CHU.serverDangTatBatLaiDe : ('<span class="mcp-warn">' + CHU.aiChuaDungDuocDichVu + '</span>'))) : '');
  const toolsHtml = isCon && cached.tools ? mcpToolsChipsHtml(cached.tools) : '';
  const actAction = isCon ? 'mcp-disconnect' : 'mcp-connect';
  const actText = isCon ? CHU.ngatKetNoi : CHU.ketNoi;
  const actDis = off || (cached && cached.enabled === false) ? ' disabled' : '';
  return `<article class="item-card mcp-server-card mcp-card" data-mcp-card="${esc(x.id)}"><div class="item-card-top">${svcIcon(x)}<div class="record-main"><strong>${esc(x.name)}</strong><small>${esc(x.description || 'MCP server')}</small></div><span class="status-pill ${pillCls} mcp-connection-state">${pillTxt}</span></div><div class="mcp-facts"><span class="type-pill">${typePill}</span><span class="type-pill mcp-tools-count${isCon ? '' : ' hidden'}">${cntHtml}</span><span class="type-pill mcp-active-pill${isCon ? '' : ' hidden'}">${actHtml}</span></div><div class="mcp-card-result" id="mcp-card-result-${esc(x.id)}">${resHtml}</div><details class="mcp-detail${isCon ? '' : ' hidden'}"><summary>${CHU.danhSachCongCu} <span class="uni-caret" aria-hidden="true">${I('chevron-down')}</span></summary><div class="mcp-tools-container" id="mcp-tools-detail-${esc(x.id)}">${toolsHtml}</div></details><div class="item-card-actions uni-actions"><button class="mini-btn" data-action="${actAction}" data-id="${esc(x.id)}"${actDis}>${actText}</button>${btn('edit', x.id, I('edit') + CHU.suaCauHinh)}<details class="uni-menu"><summary class="mini-btn uni-more" aria-label="${CHU.themThaoTac}" title="${CHU.themThaoTac}">${I('more')}</summary><div class="uni-menu-pop">${btn('toggle', x.id, off ? I('play') + CHU.batServer : I('pause') + CHU.tatServer)}${btn('trash', x.id, I('trash') + CHU.xoa2, 'danger')}</div></details></div></article>`;
 }
 window.renderMcpServers = function (list, q = '') {
  if (!state._loadedOnce) { window.scmRenderListLoading?.('#item-list', '#item-list-pager'); return; }
  const host = $('#item-list'); host.classList.add('mcp-server-grid'); host.classList.remove('article-grid');
  const nextHtml = decorateIcons(list.length ? list.map(mcpCard).join('') : `<div class="empty-state"><div class="empty-icon">${I('server')}</div><h3>${q ? CHU.khongTimThayMcpServer : CHU.chuaCoMcpServer}</h3><p>${q ? CHU.thuTuKhoaKhac : CHU.themMotMcpServerBangCau}</p></div>`);
  if (!window.scmSwr?.sameDom(host, nextHtml)) { host.innerHTML = nextHtml; list.forEach(x => refreshMcpCard(x.id)); }
  updateMcpBanner();
 };
 window.refreshMcpCard = async function (id) {
  const el = document.querySelector('[data-mcp-card="' + CSS.escape(id) + '"]'); if (!el) return;
  const pill = el.querySelector('.mcp-connection-state'), b = el.querySelector('[data-action="mcp-connect"], [data-action="mcp-disconnect"]'), res = el.querySelector('.mcp-card-result'), cnt = el.querySelector('.mcp-tools-count'), act = el.querySelector('.mcp-active-pill'), toolsBox = el.querySelector('#mcp-tools-detail-' + CSS.escape(id));
  const patchHtml = (node, html) => {
   if (!node) return;
   if (node._awmHtml !== html && node.innerHTML !== html) node.innerHTML = html;
   node._awmHtml = html;
  };
  try {
   const s = await call('/api/tools/' + encodeURIComponent(id) + '/mcp/status');
   const prev = mcpState[id];
   const prevSig = prev ? JSON.stringify([!!prev.connected, !!prev.enabled, prev.state || '', Number(prev.tool_count || 0)]) : '';
   const nextSig = JSON.stringify([!!s.connected, !!s.enabled, s.state || '', Number(s.tool_count || 0)]);
   const prevToolsSig = prev && Array.isArray(prev.tools) ? JSON.stringify(prev.tools) : '';
   mcpState[id] = {
    connected: !!s.connected,
    enabled: !!s.enabled,
    state: s.state || '',
    tool_count: Number(s.tool_count || 0),
    tools: s.connected && prev && Array.isArray(prev.tools) ? prev.tools : []
   };
   window.scmSwr?.set('mcp_state_v1', mcpState);
   if (pill) {
    const nextTxt = s.connected ? CHU.daKetNoi2 : (s.state === 'disabled' ? CHU.daTat : CHU.chuaKetNoi);
    if (pill.textContent !== nextTxt) pill.textContent = nextTxt;
    pill.classList.toggle('mcp-off', !s.connected); pill.classList.toggle('mcp-on', !!s.connected);
   }
   if (b) {
    const nextAct = s.connected ? 'mcp-disconnect' : 'mcp-connect';
    const nextLbl = s.connected ? CHU.ngatKetNoi : CHU.ketNoi;
    if (b.dataset.action !== nextAct) b.dataset.action = nextAct;
    if (b.textContent !== nextLbl) b.textContent = nextLbl;
    b.disabled = !s.enabled;
   }
   if (cnt && (prevSig !== nextSig || !cnt.textContent.trim() === !!s.connected)) {
    patchHtml(cnt, s.connected ? (I('gear') + ' ' + esc(s.tool_count) + CHU.congCu2) : '');
    cnt.classList.toggle('hidden', !s.connected);
   }
   if (act && (prevSig !== nextSig || !act.textContent.trim() === !!s.connected)) {
    patchHtml(act, s.connected ? (I('check') + CHU.dangHoatDong) : '');
    act.classList.toggle('hidden', !s.connected);
   }
   if (res && prevSig !== nextSig) patchHtml(res, s.connected ? '' : (s.state === 'disabled' ? CHU.serverDangTatBatLaiDe : ('<span class="mcp-warn">' + CHU.aiChuaDungDuocDichVu + '</span>')));
   el.querySelector('.mcp-detail')?.classList.toggle('hidden', !s.connected);
   updateMcpBanner();
   if (toolsBox) {
    if (s.connected) {
     try {
      const tData = await call('/api/tools/' + encodeURIComponent(id) + '/mcp/tools');
      const toolsList = (tData && Array.isArray(tData.tools)) ? tData.tools.map(t => ({name: t.name || '', title: t.title || '', description: t.description || ''})) : [];
      const nextToolsSig = JSON.stringify(toolsList);
      if (mcpState[id]) mcpState[id].tools = toolsList;
      window.scmSwr?.set('mcp_state_v1', mcpState);
      if (prevToolsSig !== nextToolsSig || !toolsBox.children.length) patchHtml(toolsBox, mcpToolsChipsHtml(toolsList));
     } catch(err) { if (prevToolsSig !== '[]' || toolsBox.children.length) patchHtml(toolsBox, ''); }
    } else if (toolsBox.children.length || prevToolsSig) { patchHtml(toolsBox, ''); }
   }
   window.scmSnap?.schedule();
  } catch (e) { if (pill && pill.textContent !== CHU.khongXacDinh) pill.textContent = CHU.khongXacDinh; updateMcpBanner(); }
 };
 /* ---------- Đội AI (chỉ xem): thẻ giống hệt thẻ MCP, trạng thái thật ---------- */
 const TEAM = {timer: 0, scanning: false, openId: '', data: null, active: false};
 const TEAM_KINDS = ['Chat thủ công', 'Đăng nhập tài khoản', 'API'];
 const teamAgo = s => { try { return s ? (window.relative ? window.relative(s) : s) : ''; } catch (e) { return ''; } };
 const teamWait = (fn, ms = 3000) => new Promise(res => { const t0 = Date.now(), id = setInterval(() => { const v = fn(); if (v || Date.now() - t0 > ms) { clearInterval(id); res(v); } }, 80); });
 function teamCard(m) {
  const cls = m.state === 'working' ? ' mcp-on' : (m.state === 'holding' ? ' mcp-off' : '');
  const last = m.last_at ? CHU.hoatDongGanNhat + teamAgo(m.last_at) : CHU.chuaCoHoatDong;
  const kinds = (m.kinds && m.kinds.length ? m.kinds : [m.kind]).filter(Boolean);
  const supList = Array.isArray(m.supported_kinds) ? m.supported_kinds : TEAM_KINDS;
  const unsupList = Array.isArray(m.unsupported_kinds) ? m.unsupported_kinds : kinds.filter(k => !supList.includes(k));
  const cMap = (m.connect && m.connect.kinds) || {};
  // AI chỉ có Chat thủ công (không CLI, không API, không làm tự động) thì thẻ hiện gọn: không hạn mức, Đang dùng, khóa API
  const chatOnly = supList.length === 1 && supList[0] === 'Chat thủ công' && !(m.lam && m.lam.enabled);

  const cliInfo = cMap['Đăng nhập tài khoản'];
  const cliOn = kinds.includes('Đăng nhập tài khoản');      // cảnh báo cam chỉ khi cách đó đang được chọn
  const autoOn = cliOn || kinds.includes('API');
  const acctEmail = (cliInfo && cliInfo.account) || m.account || '';
  // Nhóm F: thông tin đăng nhập gộp thẳng vào nút CLI (không còn pill "Đã đăng nhập" riêng ở trên) —
  // đăng nhập tài khoản nào thì hiện đúng email tài khoản đó, lấy từ cơ chế quét sẵn có (login_states/connect_check), không thêm thuật toán mới.
  let cliLoginTxt = '', cliNeedEmailBtn = false;
  if (cliInfo && cliInfo.supported) {
   if (cliInfo.state === 'ready') { cliLoginTxt = CHU.daDangNhap + (acctEmail ? ' (' + acctEmail + ')' : ''); cliNeedEmailBtn = !acctEmail; }
   else if (cliInfo.state === 'unverified') cliLoginTxt = CHU.daCaiChuaXacMinh + (cliOn ? CHU.dangKhongDung : '');
   else cliLoginTxt = cliInfo.label || CHU.chuaDangNhap2;
  } else if (m.login === true) { cliLoginTxt = CHU.daDangNhap + (acctEmail ? ' (' + acctEmail + ')' : ''); cliNeedEmailBtn = !acctEmail; }
  else if (m.login === false) cliLoginTxt = CHU.chuaDangNhap2;
  const cliEmailBtn = cliNeedEmailBtn ? `<button class="mini-btn" type="button" data-team="acct" data-id="${esc(m.id)}" title="${CHU.khongDoDuocEmailNhapTay}">${CHU.nhapEmail}</button>` : '';

  const badChips = kinds.filter(k => cMap[k] && cMap[k].supported && cMap[k].state === 'unready').map(k => `<span class="type-pill team-bad" data-connect-bad="${esc(k)}">${esc(k)} · ${esc(cMap[k].label)}</span>`).join('');
  const unsupChips = unsupList.map(k => `<span class="type-pill team-warn" data-connect-unsup="${esc(k)}">${esc(k)} ${CHU.khongHoTro2}</span>`).join('');
  const statsRow = `${badChips}${unsupChips}<span class="type-pill">${CHU.giu} ${m.holding} ${CHU.viec4}</span><span class="type-pill">${m.commits} ${CHU.lanGhi2}</span><span class="type-pill">${m.events} ${CHU.suKien2}</span>`;
  const statsBlock = `<div class="team-box"><div class="team-box-label">${CHU.thongKe}</div><div class="team-box-row">${statsRow}</div></div>`;
  const limitsBlock = chatOnly ? '' : teamLimitsBlock(m);
  /* công tắc Tự nhận việc làm / Tự rà soát: dựa vào khả năng khai báo của AI (lam, review) và hai danh sách chung team_work_agents, team_review_agents */
  const inPool = (list, name) => (Array.isArray(list) ? list : []).some(n => String(n).toLowerCase() === String(name).toLowerCase());
  const poolSw = (pool, label, on) => `<label class="auto-switch team-switch"><input type="checkbox" class="team-pool-sw" data-pool="${pool}" data-name="${esc(m.name)}"${on ? ' checked' : ''}><span class="auto-track"><i></i></span><strong>${label}</strong></label>`;
  const poolRows = (m.lam && m.lam.enabled ? poolSw('work', CHU.tuNhanViecLam, inPool((TEAM.agent || {}).team_work_agents, m.name)) : '') + (m.review && m.review.enabled ? poolSw('review', CHU.tuRaSoat, inPool((TEAM.agent || {}).team_review_agents, m.name)) : '');
  const poolBlock = poolRows ? `<div class="team-box"><div class="team-box-label">${CHU.thamGiaTuDong}</div><div class="team-pool-row">${poolRows}</div></div>` : '';

  // Nhóm D/E: "Chat" là nhãn cố định (luôn chat được, không bấm tắt/mở); CLI/API đổi màu theo đúng trạng thái sẵn sàng thật (xanh lá/cam), bỏ thẻ "hạn mức gói" thừa.
  const usageButtons = supList.map(k => {
   const isChat = k === 'Chat thủ công';
   if (isChat) return `<span class="team-usage-btn is-fixed is-ready is-active">${I('check')} Chat</span>`;
   const active = kinds.includes(k);
   const ci = cMap[k] || {state: 'ready', label: CHU.sanSang};
   const isReady = ci.state === 'ready';
   const isCli = k === 'Đăng nhập tài khoản';
   const shortName = isCli ? 'CLI' : 'API';
   const extra = isCli ? (cliLoginTxt ? ` · ${esc(cliLoginTxt)}` : '') : (!isReady ? ` (${esc(ci.label || CHU.chuaSanSang2)})` : '');
   // (giữ nguyên nguyên tắc): chưa sẵn sàng mà CHƯA chọn dùng thì xám nhạt (không đáng lo); chưa sẵn sàng mà ĐÃ chọn thì cam (đang dùng mà lỗi); sẵn sàng thì xanh lá.
   const stCls = isReady ? ' is-ready' : (active ? ' is-unready' : ' is-dim');
   const btnCls = 'team-usage-btn' + stCls + (active ? ' is-active' : '');
   const dis = (!isReady && !active) ? ' disabled title="' + esc(ci.label || CHU.chuaSanSang) + '"' : '';
   return `<button class="${btnCls}" type="button" data-team="kind" data-id="${esc(m.id)}" data-kind="${esc(k)}"${dis}>${active ? I('check') : I('circle')} ${shortName}${extra}</button>` + (isCli ? cliEmailBtn : '');
  }).join('');

  let keyBox = '';
  if (supList.includes('API')) {
   const hasK = m.key && m.key.has === true;
   const stHtml = hasK
    ? `<div class="team-key-status"><span class="team-key-has">${ico('check')}${CHU.daCoKhoaTrongKeychain}</span></div>`
    : `<div class="team-key-status"><span class="team-key-none">${ico('circle')}${CHU.chuaCoKhoaTrongKeychain}</span></div>`;
   const pl = hasK ? CHU.danKhoaMoiDeThayHoac : CHU.danKhoaApiVaoDayRoi;
   keyBox = `<div class="team-key-box">${stHtml}<div class="team-key-input-row"><input type="password" class="team-key-inp" data-key-for="${esc(m.id)}" placeholder="${pl}" autocomplete="off" spellcheck="false"><button type="button" class="mini-btn team-key-save hidden" data-team="key-save" data-id="${esc(m.id)}">${CHU.luu}</button></div></div>`;
  }
  // Nhóm F: ô dán khóa API dời vào bên trong khối "Đang dùng", ngay dưới hàng nút
  const usageBlock = chatOnly ? '' : `<div class="team-usage-block"><div class="team-usage-label">${CHU.dangDung2}</div><div class="team-usage-list">${usageButtons}</div>${keyBox}</div>`;

  let safetyRows = '';
  if (m.lam && m.lam.enabled) {
   const sw = m.safety_write || {};
   const swPassed = sw.passed === true || sw.status === 'dat';
   const swPill = `<span class="type-pill ${swPassed ? '' : (autoOn ? 'team-warn' : 'team-dim')}" id="team-sw-status-${esc(m.id)}">${esc(viHoaDau((sw.label || (swPassed ? CHU.anToanGhiDat : CHU.chuaQuaAnToanGhi)).replace('an toàn ghi', CHU.anToanLamNgam)))}${!swPassed && sw.fail_reason ? ' · ' + esc(sw.fail_reason) : ''}</span>`;
   safetyRows += `<div class="team-sw-row">${swPill}<button class="mini-btn team-btn-safety" type="button" data-team="safety-write" data-id="${esc(m.id)}" data-name="${esc(m.name)}">${CHU.kiemTraAnToanLamNgam}</button></div>`;
  }
  if (m.review && m.review.enabled) {   /* an toàn rà soát (chỉ đọc), tách khỏi an toàn ghi */
   const sr = m.safety || {};
   const srPassed = sr.passed === true;
   const srPill = `<span class="type-pill ${srPassed ? '' : 'team-warn'}" id="team-sr-status-${esc(m.id)}">${srPassed ? CHU.anToanRaSoatDat : CHU.chuaQuaAnToanRaSoat2}${!srPassed && sr.fail_reason ? ' · ' + esc(sr.fail_reason) : ''}</span>`;
   safetyRows += `<div class="team-sw-row">${srPill}<button class="mini-btn team-btn-safety" type="button" data-team="safety-review" data-id="${esc(m.id)}" data-name="${esc(m.name)}">${CHU.kiemTraAnToanRaSoat}</button></div>`;
  }
  const safetyWriteBlock = safetyRows ? `<div class="team-box"><div class="team-box-label">${CHU.anToanTuDong}</div>${safetyRows}</div>` : '';

  const leaveBtn = `<button class="mini-btn" type="button" data-team="leave" data-id="${esc(m.id)}" data-name="${esc(m.name)}">${CHU.roiDoi}</button>`;
  // Nhóm F: dòng nhỏ dưới tên AI giờ ghi "Hoạt động gần nhất" (bỏ liệt kê Chat/CLI/API, đã có đủ ở khối Đang dùng)
  return `<article class="item-card mcp-server-card mcp-card team-card${chatOnly ? ' team-card-compact' : ''}" data-team-card="${esc(m.id)}"><div class="item-card-top"><div class="record-icon">${I('robot')}</div><div class="record-main"><strong>${esc(m.name)}</strong><small>${esc(last)}</small></div><span class="status-pill team-state${cls}">${esc(m.state_label)}</span></div>${statsBlock}${poolBlock}${limitsBlock}${safetyWriteBlock}${usageBlock}${teamEntry(m)}<div class="item-card-actions uni-actions"><button class="mini-btn" type="button" data-team="tasks" data-name="${esc(m.name)}">${CHU.xemViec}</button>${teamEntryBtns(m)}<button class="mini-btn" type="button" data-team="history" data-name="${esc(m.name)}"${m.commits ? '' : ' disabled'}>${CHU.xemLichSuGhi}</button>${leaveBtn}</div></article>`;
 }
 document.addEventListener('input', e => {
  const inp = e.target && e.target.closest ? e.target.closest('.team-key-inp') : null;
  if (!inp) return;
  const btn = inp.parentElement ? inp.parentElement.querySelector('.team-key-save') : null;
  if (!btn) return;
  btn.classList.toggle('hidden', !(inp.value || '').trim());
 });
 /*<chung>*/
 Object.assign(SD, {TEAM, TEAM_KINDS, teamAgo, teamWait});
 /*</chung>*/
})();
