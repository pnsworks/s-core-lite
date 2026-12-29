/* khối chào đầu trang Tổng quan (tùy chỉnh câu chào, phụ đề & khung giờ qua localStorage),
 5 viên trạng thái, 3 thẻ tiêu điểm và dòng "bản mới nhất" ở chân thanh bên. */
(function () {
  const GREET_KEY = "scmGreetSlots";
  const COLS = [["cho_lam", CHU.ovChoLam], ["dang_lam", CHU.ovDangLam], ["lam_do", CHU.ovLamDo], ["cho_duyet", CHU.ovChoOwnerDuyet], ["xong", CHU.ovXong]];
  const THU = [CHU.ovChuNhat, CHU.ovThu2, CHU.ovThu3, CHU.ovThu4, CHU.ovThu5, CHU.ovThu6, CHU.ovThu7];
  let tasks = [], meta = { backup: null, today: null }, draft = [], refData = { projs: null, tags: null, busy: false };
  const $ = id => document.getElementById(id);
  const esc2 = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const p2 = n => String(n).padStart(2, "0");
  const oneLineTxt = s => String(s || "").replace(/\s+/g, " ").trim();
  const normFold = s => typeof foldVi === "function" ? foldVi(s) : String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "d").toLowerCase().trim();
  const whoTxt = s => typeof tkWhoLabel === "function" ? tkWhoLabel(s) : oneLineTxt(s);

  const ownerText = text => String(text || "").split("Chủ sở hữu").join(window.liteOwnerName || "Chủ sở hữu");

  function defSlots() {
    return [
      { from: "05:00", to: "10:59", hello: CHU.ovChaoSang, sub: CHU.ovSubSang },
      { from: "11:00", to: "13:29", hello: CHU.ovChaoTrua, sub: CHU.ovSubTrua },
      { from: "13:30", to: "17:59", hello: CHU.ovChaoChieu, sub: CHU.ovSubChieu },
      { from: "18:00", to: "21:59", hello: CHU.ovChaoToi, sub: CHU.ovSubToi },
      { from: "22:00", to: "00:59", hello: CHU.ovKhuya, sub: CHU.ovSubKhuya },
      { from: "01:00", to: "04:59", hello: CHU.ovRangSang, sub: CHU.ovSubRangSang }
    ];
  }

  function loadSlots() {
    try {
      const arr = JSON.parse(localStorage.getItem(GREET_KEY) || "null");
      if (Array.isArray(arr)) {
        const clean = arr.filter(x => x && /^\d{2}:\d{2}$/.test(x.from) && /^\d{2}:\d{2}$/.test(x.to))
          .map(x => ({ from: x.from, to: x.to, hello: String(x.hello || "").trim(), sub: String(x.sub || "").trim() }));
        if (clean.length) return clean;
      }
    } catch (e) {}
    return defSlots();
  }

  function toMin(s) {
    const m = /^(\d{2}):(\d{2})$/.exec(String(s || ""));
    if (!m) return -1;
    const h = +m[1], mi = +m[2];
    return h >= 0 && h < 24 && mi >= 0 && mi < 60 ? h * 60 + mi : -1;
  }

  function matchIdx(slots, hm) {
    for (let i = 0; i < slots.length; i++) {
      const a = toMin(slots[i].from), b = toMin(slots[i].to);
      if (a < 0 || b < 0) continue;
      if (a <= b ? (hm >= a && hm <= b) : (hm >= a || hm <= b)) return i;
    }
    return -1;
  }

  function renderClock() {
    const h = $("ov-hello"), d = $("ov-date"), s = $("ov-sub");
    if (!h || !d) return;
    const now = new Date(), hr = now.getHours(), mi = now.getMinutes(), hm = hr * 60 + mi;
    const slots = loadSlots(), idx = matchIdx(slots, hm), defs = defSlots();
    const slot = idx >= 0 ? slots[idx] : (defs[matchIdx(defs, hm)] || slots[0]);
    h.textContent = ownerText(slot.hello);
    h.title = CHU.ovChinhLoiChaoGoiY;
    if (s) { s.textContent = slot.sub || ""; s.title = CHU.ovChinhLoiChaoGoiY; }
    d.textContent = window.liteLanguage.code === "en" ? now.toLocaleDateString("en-US", {weekday:"long", month:"short", day:"numeric", year:"numeric"}) + " · " + now.toLocaleTimeString("en-US", {timeStyle:"short"}) : THU[now.getDay()] + ", " + p2(now.getDate()) + "/" + p2(now.getMonth() + 1) + "/" + now.getFullYear() + " · " + p2(hr) + ":" + p2(mi);
  }

  function renderTasks() {
    const act = tasks.filter(t => !t.archived), cnt = st => act.filter(t => t.status === st).length;
    const pills = $("ov-pills"), sum = $("ov-summary");
    if (pills) pills.innerHTML = COLS.map(([st, label]) => {
      const n = cnt(st), maxB = window.SCM_COUNT_MAX?.badge ?? 999;
      const txt = window.scmFormatCount ? window.scmFormatCount(n, maxB) : String(n);
      const tip = n > maxB ? ' title="' + esc2(n.toLocaleString(window.liteLanguage.locale) + (CHU.cvDonVi || " CV")) + '"' : "";
      return '<button type="button" class="ov-pill" data-ov-col="' + st + '" data-st="' + st + '"' + tip + '><i></i><span>' + esc2(ownerText(label)) + ' <b>' + esc2(txt) + '</b></span></button>';
    }).join("");
    if (!sum) return;
    const parts = [], doing = act.filter(t => t.status === "dang_lam");
    if (doing.length) {
      const first = doing[0];
      parts.push(CHU.ovAiDangLam + doing.length + " CV (" + esc2(first.code) + (first.steps_total ? " · " + first.steps_done + "/" + first.steps_total + CHU.ovBuoc : "") + (doing.length > 1 ? ", …" : "") + ")");
    }
    const rest = [];
    const link = (n, st, label) => n + " CV " + '<button type="button" class="ov-link" data-ov-col="' + st + '">' + esc2(ownerText(label)) + "</button>";
    if (cnt("lam_do")) rest.push(link(cnt("lam_do"), "lam_do", CHU.ovLamDoLower));
    if (cnt("cho_duyet")) rest.push(link(cnt("cho_duyet"), "cho_duyet", CHU.ovChoOwnerDuyetLower));
    if (cnt("cho_lam")) rest.push(link(cnt("cho_lam"), "cho_lam", CHU.ovChoLamLower));
    let html = parts.length ? parts[0] + "." : "";
    if (rest.length) {
      const joined = rest.length === 1 ? rest[0] : rest.slice(0, -1).join(", ") + CHU.ovVa + rest[rest.length - 1];
      html += (html ? " " : "") + CHU.ovCo + joined + ".";
    }
    sum.innerHTML = html || CHU.ovKhongCoViec;
    renderFocus(act);
    window.__TK?.renderOverview?.(tasks, true);
    window.scmRestoreContentScroll?.();
  }

  function parseFocusHandoff(raw) {
    const txt = String(raw || "").replace(/\r\n/g, "\n").trim();
    if (!txt) return null;
    const keys = [CHU.daLam2, CHU.dungO, CHU.buocKeTiep, "File đã sửa", "Tệp đã sửa", "Bản sao lưu", "Tài liệu đã cập nhật", "Cách quay lại"];
    const sec = {}, re = new RegExp("(?:^|\\n)\\s*(" + keys.map(k => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")\\s*:\\s*", "gi");
    const matches = [...txt.matchAll(re)];
    matches.forEach((m, i) => {
      const end = i + 1 < matches.length ? matches[i + 1].index : txt.length;
      const k = normFold(m[1]);
      if (!sec[k]) sec[k] = txt.slice(m.index + m[0].length, end).replace(/\s+/g, " ").trim();
    });
    if (!matches.length) return { cls: "", label: CHU.banGiao, text: oneLineTxt(txt) };
    const done = (sec[normFold(CHU.daLam2)] || "").replace(new RegExp("^" + CHU.daLam2 + "\\s*:\\s*", "i"), "").trim();
    const stop = sec[normFold(CHU.dungO)] || "";
    const text = done || stop || (sec[normFold(CHU.buocKeTiep)] || "");
    if (!text) return null;
    return { cls: "", label: done ? (CHU.daLam2 + ":") : (stop ? (CHU.dungO + ":") : CHU.banGiao), text };
  }

  function focusSummary(t) {
    const hasQ = !!(t.question && (!t.system_notice || t.question !== t.system_notice));
    if (hasQ) return { cls: "is-ask", label: CHU.canOwnerTraLoi, text: oneLineTxt(t.question) };
    if (t.system_notice) return { cls: "is-warn", label: CHU.luuY2, text: oneLineTxt(t.system_notice) };
    if (t.waiting_turn && t.waiting_reason) return { cls: "is-warn", label: CHU.choLuot + ":", text: oneLineTxt(t.waiting_reason) };
    if (t.pending_sua_them) return { cls: "is-ask", label: CHU.suaThem + ":", text: oneLineTxt(t.pending_sua_them) };
    if (!t.handoff_blank && t.handoff) {
      const h = parseFocusHandoff(t.handoff);
      if (h) return h;
    }
    if (t.description) return { cls: "", label: CHU.moTa2 + ":", text: oneLineTxt(t.description) };
    if (t.goal) {
      const g = oneLineTxt(t.goal).replace(new RegExp("^" + CHU.mucTieu.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*", "i"), "").trim();
      if (g) return { cls: "", label: CHU.mucTieu.trim(), text: g };
    }
    return null;
  }

  function focusMetaHtml(t, scopePrefix) {
    const bits = [];
    if (t.agent_running) bits.push('<span class="ov-focus-tag is-run">' + esc2(t.agent_running_mode === "ra_soat" ? CHU.raSoatNgam : CHU.dangLamNgam) + "</span>");
    if (t.priority === "cao") bits.push('<span class="ov-focus-tag is-pri-high">' + esc2(CHU.uuTienCao) + "</span>");
    else if (t.priority === "thap") bits.push('<span class="ov-focus-tag">' + esc2(CHU.uuTienThap) + "</span>");
    if (t.is_team || t.ownership === "doi_ai") bits.push('<span class="ov-focus-tag is-who">' + esc2(CHU.doiAi) + "</span>");
    if (t.ai_do && t.ai_review) bits.push('<span class="ov-focus-tag is-who" title="' + esc2(CHU.aiLam + " " + t.ai_do + " · " + CHU.aiRaSoat + " " + t.ai_review) + '">' + esc2(t.ai_do + " → " + t.ai_review) + "</span>");
    else if (t.ai_do) bits.push('<span class="ov-focus-tag is-who">' + esc2(CHU.aiLam + " " + t.ai_do) + "</span>");
    else if (t.ai_review) bits.push('<span class="ov-focus-tag is-who">' + esc2(CHU.aiRaSoat + " " + t.ai_review) + "</span>");
    if (t.assignee && !(t.ai_do && normFold(t.assignee) === normFold(t.ai_do))) bits.push('<span class="ov-focus-tag is-who">' + esc2(CHU.phuTrach + " " + whoTxt(t.assignee)) + "</span>");
    const po = t.project && (refData.projs || []).find(p => p.id === t.project);
    const pName = po ? (po.mat_thu_muc ? "" : po.ten) : (t.project || "");
    if (pName) bits.push('<span class="ov-focus-tag is-proj">' + esc2(CHU.duAn + ": " + pName) + "</span>");
    else if (scopePrefix) bits.push('<span class="ov-focus-tag is-proj">' + esc2(CHU.duAn + ": " + scopePrefix) + "</span>");
    let tags = Array.isArray(t.tags) && t.tags.length ? t.tags.slice() : (t.category ? String(t.category).split(/[,;]+/).map(x => x.trim()).filter(Boolean) : []);
    if (pName) tags = tags.filter(x => normFold(x) !== normFold(pName));
    tags.slice(0, 2).forEach(tag => {
      const obj = (refData.tags || []).find(x => normFold(x.name) === normFold(tag));
      const st = obj && /^#[0-9a-f]{3,8}$/i.test(obj.color || "") ? ' style="--ov-tag:' + esc2(obj.color) + '"' : "";
      bits.push('<span class="ov-focus-tag is-tag"' + st + '><i class="ov-focus-tdot" aria-hidden="true"></i>' + esc2(tag) + "</span>");
    });
    if (tags.length > 2) bits.push("<span>+" + (tags.length - 2) + "</span>");
    if (t.status === "lam_do" && t.handoff_blank) bits.push('<span class="ov-focus-tag is-warn">' + esc2(CHU.thieuGhiChuBanGiao) + "</span>");
    return bits.length ? '<span class="ov-focus-sub">' + bits.join('<span class="ov-focus-sep" aria-hidden="true">·</span>') + "</span>" : "";
  }

  function ensureFocusRefs(list) {
    const needProj = !refData.projs && list.some(t => t.project);
    const needTag = !refData.tags && list.some(t => (Array.isArray(t.tags) && t.tags.length) || t.category);
    if ((!needProj && !needTag) || refData.busy) return;
    refData.busy = true;
    Promise.all([
      needProj ? api("/api/agent/projects").catch(() => null) : null,
      needTag ? api("/api/task-tags").catch(() => null) : null
    ]).then(([pr, tg]) => {
      let dirty = false;
      if (needProj) { refData.projs = (pr && Array.isArray(pr.projects)) ? pr.projects : []; dirty = dirty || refData.projs.length > 0; }
      if (needTag) { refData.tags = (tg && Array.isArray(tg.tags)) ? tg.tags : []; dirty = dirty || refData.tags.length > 0; }
      if (dirty) renderFocus(tasks.filter(t => !t.archived));
    }).finally(() => { refData.busy = false; });
  }

  function focusCardHtml(t) {
    const st = t.archived ? "luu_tru" : t.status;
    const col = COLS.find(c => c[0] === t.status);
    const label = t.archived ? CHU.luuTru : (col ? col[1] : t.status);
    const rawTitle = oneLineTxt(t.title || "");
    const pm = rawTitle.match(/^\[([^\]]+)\]\s*(.+)$/);
    const scopePrefix = pm ? pm[1].trim() : "", title = pm ? pm[2].trim() : rawTitle;
    const rel = typeof relative === "function" ? relative(t.updated_at || t.created_at) : "";
    const ago = rel === "Vừa xong" ? CHU.vuaCapNhat : rel;
    const agoHtml = ago ? '<span class="ov-focus-dot" aria-hidden="true">·</span><span class="ov-focus-ago">' + esc2(ago) + "</span>" : "";
    const sum = focusSummary(t);
    const descHtml = sum ? '<span class="ov-focus-desc' + (sum.cls ? " " + sum.cls : "") + '"><span class="ov-focus-desc-txt"><b>' + esc2(sum.label) + "</b> " + esc2(sum.text) + "</span></span>" : "";
    const metaHtml = focusMetaHtml(t, scopePrefix);
    const pct = t.steps_total ? Math.round(100 * t.steps_done / t.steps_total) : 0;
    const barHtml = t.steps_total ? '<span class="ov-prog"><i style="width:' + pct + '%"></i></span><span class="ov-focus-step">' + t.steps_done + "/" + t.steps_total + CHU.ovBuoc + "</span>" : "";
    const closedHtml = t.closed_label ? '<span class="ov-focus-closed' + (t.closed_pending ? " is-wait" : "") + '">' + esc2(t.closed_label) + "</span>" : "";
    const progHtml = (barHtml || closedHtml) ? '<span class="ov-focus-prog">' + barHtml + (barHtml && closedHtml ? '<span class="ov-focus-sep" aria-hidden="true">·</span>' : "") + closedHtml + "</span>" : "";
    const footHtml = (metaHtml || progHtml) ? '<span class="ov-focus-foot">' + metaHtml + progHtml + "</span>" : "";
    return '<button type="button" class="ov-focus-card" data-st="' + st + '" data-ov-open="' + t.id + '"><span class="ov-focus-top"><i></i><span class="ov-focus-st">' + esc2(label) + "</span><b>" + esc2(t.code) + "</b>" + agoHtml + '</span><span class="ov-focus-title">' + esc2(title) + "</span>" + descHtml + footHtml + "</button>";
  }

  /* Hàng Tiêu điểm: luôn lấp đủ 3 thẻ theo ưu tiên Đang làm -> Chờ Chủ sở hữu duyệt -> Làm dở -> Chờ làm -> Xong -> Lưu trữ. */
  function renderFocus(act) {
    const host = $("ov-focus");
    if (!host) return;
    const byNew = (a, b) => (Date.parse(b.updated_at) || 0) - (Date.parse(a.updated_at) || 0) || (b.id || 0) - (a.id || 0);
    const list = [];
    const add = arr => { for (const t of arr) { if (list.length >= 3) break; if (!list.some(x => x.id === t.id)) list.push(t); } };
    add(act.filter(t => t.status === "dang_lam").sort(byNew));
    add(act.filter(t => t.status === "cho_duyet").sort(byNew));
    add(act.filter(t => t.status === "lam_do").sort(byNew));
    add(act.filter(t => t.status === "cho_lam").sort((a, b) => (a.id || 0) - (b.id || 0)));
    add(act.filter(t => t.status === "xong").sort(byNew));
    add(tasks.filter(t => t.archived).sort(byNew));
    host.hidden = !list.length;
    host.innerHTML = list.map(focusCardHtml).join("");
    if (list.length) ensureFocusRefs(list);
  }

  function renderMeta() {
    const el = $("ov-meta");
    if (!el) return;
    const bits = [];
    if (meta.backup) bits.push('<button type="button" class="ov-meta-item"' + (meta.backup.warn ? ' data-warn="1"' : "") + ' data-goto="backups">' + CHU.ovSaoLuu + window.liteLanguage.select(" dữ liệu", "") + " <b>" + esc2(meta.backup.db) + "</b></button>");
    if (meta.today != null) {
      const tn = Number(meta.today), valid = Number.isFinite(tn), maxB = window.SCM_COUNT_MAX?.badge ?? 999;
      const txt = valid && window.scmFormatCount ? window.scmFormatCount(tn, maxB) : String(meta.today);
      const tip = valid && tn > maxB ? ' title="' + esc2(tn.toLocaleString(window.liteLanguage.locale) + (CHU.hoatDongHomNayDonVi || " hoạt động hôm nay")) + '"' : "";
      bits.push('<button type="button" class="ov-meta-item" data-goto="activity"' + tip + '>' + CHU.ovHoatDongHomNay + " <b>" + esc2(txt) + "</b></button>");
    }
    el.innerHTML = bits.join('<span class="ov-meta-dot">·</span>');
  }

  function timePickHtml(k, val, label, id) {
    const hid = id ? '<input type="hidden" id="' + esc2(id) + '" value="' + esc2(val) + '">' : "";
    return '<div class="ov-gm-twrap" data-gm-twrap="' + k + '">' + hid +
      '<button type="button" class="ov-gm-time" data-gm-tbtn="' + k + '" aria-label="' + esc2(label) + '">' +
        '<span class="ov-gm-tval">' + esc2(val) + '</span><svg class="ico"><use href="#i-clock"/></svg>' +
      "</button></div>";
  }
  window.scmTimePickHtml = timePickHtml;

  function greetRowHtml(x, i, active, onlyOne) {
    const dis = onlyOne ? " disabled" : "";
    return '<div class="ov-gm-row' + (active ? " ov-gm-active" : "") + '" data-gm-idx="' + i + '">' +
      '<div class="ov-gm-top">' +
        '<span class="ov-gm-idx">' + esc2(CHU.ovCauChaoSo + (i + 1)) + '</span><span class="ov-gm-sep">·</span>' +
        timePickHtml("from", x.from, CHU.ovTuGio) +
        '<span class="ov-gm-sep">–</span>' +
        timePickHtml("to", x.to, CHU.ovDenGio) +
        '<span class="ov-gm-badge' + (active ? "" : " hidden") + '"><i></i>' + esc2(CHU.ovDangHienThi) + "</span>" +
        '<button type="button" class="icon-btn ov-gm-del" data-gm-del="' + i + '" title="' + esc2(CHU.ovXoaKhungGio) + '" aria-label="' + esc2(CHU.ovXoaKhungGio) + '"' + dis + '><svg class="ico"><use href="#i-x"/></svg></button>' +
      "</div>" +
      '<div class="ov-gm-inputs">' +
        '<input type="text" class="ov-gm-inp ov-gm-hello" data-gm-k="hello" value="' + esc2(x.hello) + '" placeholder="' + esc2(CHU.ovCauChaoPlaceholder) + '">' +
        '<input type="text" class="ov-gm-inp ov-gm-sub" data-gm-k="sub" value="' + esc2(x.sub) + '" placeholder="' + esc2(CHU.ovPhuDePlaceholder) + '">' +
      "</div></div>";
  }

  function closeTimePops() {
    let closed = false;
    document.querySelectorAll(".ov-gm-twrap.is-open").forEach(w => {
      closed = true;
      w.classList.remove("is-open");
      w.querySelectorAll(".ov-gm-tpop").forEach(p => p.remove());
    });
    return closed;
  }

  function openTimePop(wrap, k, curVal) {
    const wasOpen = wrap.classList.contains("is-open");
    closeTimePops();
    if (wasOpen) return;
    const [ch, cm] = String(curVal || "00:00").split(":");
    const colHtml = (max, cur, attr) => '<div class="ov-gm-tcol">' +
      Array.from({ length: max }, (_, n) => {
        const s = p2(n);
        return '<button type="button" class="ov-gm-topt' + (s === cur ? " is-selected" : "") + '" ' + attr + '="' + s + '">' + s + "</button>";
      }).join("") + "</div>";
    const pop = document.createElement("div");
    pop.className = "ov-gm-tpop";
    pop.innerHTML = colHtml(24, ch, "data-gm-th") + colHtml(60, cm, "data-gm-tm");
    if (wrap.getBoundingClientRect().bottom + 216 > window.innerHeight - 16) {
      pop.style.top = "auto";
      pop.style.bottom = "calc(100% + 6px)";
    }
    wrap.appendChild(pop);
    wrap.classList.add("is-open");
    pop.querySelectorAll(".ov-gm-topt.is-selected").forEach(el => el.scrollIntoView({ block: "center" }));
  }

  function pickTimeOpt(opt) {
    const wrap = opt.closest(".ov-gm-twrap"), row = opt.closest("[data-gm-idx]"), hid = wrap && wrap.querySelector('input[type="hidden"]');
    if (!wrap) return;
    let cur = "";
    if (row) {
      const k = wrap.dataset.gmTwrap, idx = Number(row.dataset.gmIdx);
      if (!draft[idx]) return;
      cur = draft[idx][k];
    } else if (hid) {
      cur = hid.value;
    } else {
      return;
    }
    const parts = String(cur || "00:00").split(":");
    const next = opt.hasAttribute("data-gm-th") ? opt.getAttribute("data-gm-th") + ":" + (parts[1] || "00") : (parts[0] || "00") + ":" + opt.getAttribute("data-gm-tm");
    if (row) {
      draft[Number(row.dataset.gmIdx)][wrap.dataset.gmTwrap] = next;
    } else if (hid) {
      hid.value = next;
      hid.dispatchEvent(new Event("change", { bubbles: true }));
    }
    const v = wrap.querySelector(".ov-gm-tval");
    if (v) v.textContent = next;
    const col = opt.closest(".ov-gm-tcol");
    if (col) col.querySelectorAll(".ov-gm-topt.is-selected").forEach(x => x.classList.remove("is-selected"));
    opt.classList.add("is-selected");
    if (row) syncGreetBadges();
  }

  function renderGreetList() {
    const host = $("ov-gm-list");
    if (!host) return;
    const now = new Date(), active = matchIdx(draft, now.getHours() * 60 + now.getMinutes());
    host.innerHTML = draft.map((x, i) => greetRowHtml(x, i, i === active, draft.length <= 1)).join("");
  }

  function syncGreetBadges() {
    const host = $("ov-gm-list");
    if (!host) return;
    const now = new Date(), active = matchIdx(draft, now.getHours() * 60 + now.getMinutes());
    host.querySelectorAll(".ov-gm-row").forEach((row, i) => {
      const on = i === active;
      row.classList.toggle("ov-gm-active", on);
      const b = row.querySelector(".ov-gm-badge");
      if (b) b.classList.toggle("hidden", !on);
    });
  }

  function openGreetModal() {
    const modal = $("ov-greet-modal");
    if (!modal) return;
    draft = loadSlots().map(x => ({ ...x }));
    renderGreetList();
    modal.classList.remove("hidden");
  }

  function closeGreetModal() {
    closeTimePops();
    const modal = $("ov-greet-modal");
    if (modal) modal.classList.add("hidden");
  }

  function saveGreetModal() {
    const clean = draft.filter(x => /^\d{2}:\d{2}$/.test(x.from) && /^\d{2}:\d{2}$/.test(x.to) && (String(x.hello || "").trim() || String(x.sub || "").trim()))
      .map(x => ({ from: x.from, to: x.to, hello: String(x.hello || "").trim(), sub: String(x.sub || "").trim() }));
    try {
      if (clean.length) localStorage.setItem(GREET_KEY, JSON.stringify(clean));
      else localStorage.removeItem(GREET_KEY);
    } catch (e) {}
    renderClock();
    closeGreetModal();
    if (typeof toast === "function") toast(CHU.ovDaLuuLoiChao);
  }

  function bindGreetModal() {
    const modal = $("ov-greet-modal"), list = $("ov-gm-list");
    if (!modal || !list) return;
    $("ov-hello")?.addEventListener("click", openGreetModal);
    $("ov-sub")?.addEventListener("click", openGreetModal);
    $("ov-gm-close")?.addEventListener("click", closeGreetModal);
    $("ov-gm-cancel")?.addEventListener("click", closeGreetModal);
    $("ov-gm-save")?.addEventListener("click", saveGreetModal);
    $("ov-gm-reset")?.addEventListener("click", () => { draft = defSlots(); renderGreetList(); });
    $("ov-gm-add")?.addEventListener("click", () => {
      draft.push({ from: "08:00", to: "12:00", hello: CHU.ovChaoSang, sub: CHU.ovSubSang });
      renderGreetList();
      list.scrollTop = list.scrollHeight;
      const inps = list.querySelectorAll(".ov-gm-hello");
      if (inps.length) inps[inps.length - 1].focus();
    });
    list.addEventListener("input", e => {
      const inp = e.target.closest("[data-gm-k]"), row = inp && inp.closest("[data-gm-idx]");
      if (!inp || !row) return;
      const idx = Number(row.dataset.gmIdx);
      if (draft[idx]) draft[idx][inp.dataset.gmK] = inp.value;
    });
    list.addEventListener("click", e => {
      const opt = e.target.closest(".ov-gm-topt");
      if (opt) { pickTimeOpt(opt); return; }
      const tbtn = e.target.closest("[data-gm-tbtn]");
      if (tbtn) {
        const wrap = tbtn.closest(".ov-gm-twrap"), row = tbtn.closest("[data-gm-idx]"), idx = row ? Number(row.dataset.gmIdx) : -1;
        if (wrap && draft[idx]) openTimePop(wrap, tbtn.dataset.gmTbtn, draft[idx][tbtn.dataset.gmTbtn]);
        return;
      }
      const del = e.target.closest("[data-gm-del]");
      if (!del || draft.length <= 1) return;
      closeTimePops();
      draft.splice(Number(del.dataset.gmDel), 1);
      renderGreetList();
    });
    modal.addEventListener("click", e => {
      if (!e.target.closest(".ov-gm-twrap")) closeTimePops();
      if (e.target === modal) closeGreetModal();
    });
    document.addEventListener("keydown", e => {
      if (e.key !== "Escape" || modal.classList.contains("hidden")) return;
      if (closeTimePops()) return;
      closeGreetModal();
    });
  }

  let _lastTasksSig = "";
  async function loadTasks() {
    try {
      const d = await api("/api/tasks?archived=all");
      const next = (d && d.tasks) || [];
      const sig = JSON.stringify(next.map(t => [t.id, t.updated_at, t.status, t.archived, t.steps_done]));
      window.scmSwr?.set("ov_tasks_all", next);
      if (sig === _lastTasksSig && document.getElementById("ov-focus")?.children.length) return;
      _lastTasksSig = sig;
      tasks = next;
      renderTasks();
      if (window.__TK && typeof window.__TK.renderOverview === "function") window.__TK.renderOverview(next, true);
      window.scmSnap?.schedule();
    } catch (e) {}
  }

  /* Gọi từ overviewStatsRefresh (app.overview.js) sau khi có số liệu sao lưu, hoạt động. */
  window.ovGreetSet = function (part, val) { if (part !== "backup" && part !== "today") return; meta[part] = val; window.scmSwr?.set("ov_greet_meta", meta); renderMeta(); window.scmSnap?.schedule(); };
  window.ovGreetRefresh = function () { renderClock(); loadTasks(); };

  document.addEventListener("click", function (e) {
    if (!e.target.closest("#ov-gm-list")) {
      const opt = e.target.closest && e.target.closest(".ov-gm-topt");
      if (opt) { pickTimeOpt(opt); return; }
      const tbtn = e.target.closest && e.target.closest("[data-gm-tbtn]");
      if (tbtn) {
        const wrap = tbtn.closest(".ov-gm-twrap"), hid = wrap && wrap.querySelector('input[type="hidden"]');
        const val = hid ? hid.value : (wrap && wrap.querySelector(".ov-gm-tval")?.textContent || "00:00");
        if (wrap) openTimePop(wrap, tbtn.dataset.gmTbtn, val);
        return;
      }
      if (!e.target.closest || !e.target.closest(".ov-gm-twrap")) closeTimePops();
    }
    const o = e.target.closest && e.target.closest("[data-ov-open]");
    if (o && window.__TK) {
      if (__TK.openTaskById) { __TK.openTaskById(o.dataset.ovOpen); return; }
      if (__TK.openTab) { __TK.openTab({ id: o.dataset.ovOpen, keepPage: true }); return; }
    }
  });
  document.addEventListener("click", function (e) {
    const b = e.target.closest && e.target.closest("[data-ov-col]");
    if (!b) return;
    const st = b.dataset.ovCol;
    setPage("tasks");
    let tries = 0;
    (function go() {
      const col = document.querySelector('.tk-col[data-status="' + st + '"]');
      if (col) { col.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" }); return; }
      if (++tries < 20) setTimeout(go, 100);
    })();
  });

  /* Dòng bản mới nhất ở chân thanh bên */
  function applyVersion(v) {
    const box = $("sidebar-version");
    if (!box) return;
    if (!v || !v.luc) { box.hidden = true; return; }
    const m = v.luc.match(/^\d{2}(\d{2})-(\d{2})-(\d{2})T(\d{2}:\d{2})/);
    $("sv-line1").textContent = CHU.ovBan + (m ? m[3] + "/" + m[2] + "/" + m[1] + " · " + m[4] : "");
    const wait = !!v.cho_khoi_dong_lai;
    const rs = $("sv-restart");
    rs.classList.toggle("hidden", !wait);
    rs.title = wait ? CHU.ovChoKhoiDongLai : "";
    box.title = wait ? CHU.ovChoKhoiDongLai : "";
    box.hidden = false;
  }
  async function loadVersion() {
    const box = $("sidebar-version");
    if (!box) return;
    try {
      const v = await api("/api/version");
      window.scmSwr?.set("sidebar_version", v);
      applyVersion(v);
    } catch (e) { if (!$("sv-line1")?.textContent) box.hidden = true; }
  }

  window.addEventListener("lite-owner-changed", () => { renderClock(); renderTasks(); });

  function start() {
    bindGreetModal();
    renderClock();
    const cVer = window.scmSwr?.get("sidebar_version");
    if (cVer) applyVersion(cVer);
    const cMeta = window.scmSwr?.get("ov_greet_meta");
    if (cMeta && typeof cMeta === "object") {
      if ("backup" in cMeta) meta.backup = cMeta.backup;
      if ("today" in cMeta) meta.today = cMeta.today;
      renderMeta();
    }
    const cOv = window.scmSwr?.get("ov_tasks_all") || window.scmSwr?.get("tasks_main")?.tasks;
    if (Array.isArray(cOv) && cOv.length) {
      tasks = cOv;
      _lastTasksSig = JSON.stringify(cOv.map(t => [t.id, t.updated_at, t.status, t.archived, t.steps_done]));
      renderTasks();
    }
    loadTasks(); loadVersion();
    setInterval(renderClock, 15000);
    setInterval(() => { if (!document.hidden) { loadTasks(); loadVersion(); } }, 30000);
    window.addEventListener("focus", loadVersion);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
