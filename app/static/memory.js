/* Giao diện duyệt & quản lý Bộ nhớ cá nhân cho mọi AI (P1; bỏ mức ưu tiên, tự tính theo lượt dùng) */
(function initMemoryPage(){
  const tr = window.liteLanguage.select;
  async function profileAction(path, options){
    // Native confirmation serializes local requests until the owner answers.
    window.liteConfirmationUntil = Date.now() + 70000;
    try { return await api(path, options); }
    finally {
      window.liteConfirmationUntil = 0;
      window.updateWorkspaceHealth?.();
    }
  }

  const TAB_KEY = "scm_memory_tab_v1";

  function restoreMemoryTab(){
    try{
      const tab = sessionStorage.getItem(TAB_KEY);
      if(["chinh_thuc", "luu_tru", "da_bo", "access"].includes(tab)) return tab;
    }catch(_e){}
    return "chinh_thuc";
  }

  const MEM_LIST_PAGE_SIZE = 25;
  const memState = {
    tab: restoreMemoryTab(),
    type: "",
    visibility: "",
    q: "",
    pending: [],
    entries: [],
    settings: null,
    editingId: null,
    selected: new Set(),
  };

  let finishMemoryBoot;
  if(location.hash === "#memory" && window.__scmHasCurtain){
    window.scmMemoryBootReady = new Promise(resolve => { finishMemoryBoot = resolve; });
  }
  let restoredHistory = memState.tab === "access" ? window.__scmMemoryHistoryRestore : null;

  const TYPE_LABELS = () => ({
    so_thich: CHU.memLoaiSoThich,
    su_kien: CHU.memLoaiSuKien,
    quyet_dinh: CHU.memLoaiQuyetDinh,
    moi_quan_he: CHU.memLoaiMoiQuanHe,
  });

  function esc(s){
    return String(s == null ? "" : s)
      .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
      .replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  }

  function renderProfileMarkdown(raw){
    let s = String(raw || "").replace(/\r\n/g, "\n");
    if(s.startsWith("---\n")){
      const m = s.match(/^---\n[\s\S]*?\n---\s*\n?/);
      if(m) s = s.slice(m[0].length);
    }
    s = s.replace(/<!--\s*CORE_(?:START|END)\s*-->/g, "").trim();
    const inline = txt => esc(txt)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*]+)\*/g, "<em>$1</em>");
    const lines = s.split("\n");
    const out = [];
    let inList = false;
    const closeList = () => { if(inList){ out.push("</ul>"); inList = false; } };
    for(const rawLine of lines){
      const line = rawLine.trim();
      if(!line || line === "---"){ closeList(); continue; }
      if(line.startsWith("### ")){ closeList(); out.push(`<h3>${inline(line.slice(4))}</h3>`); continue; }
      if(line.startsWith("## ")){ closeList(); out.push(`<h2>${inline(line.slice(3))}</h2>`); continue; }
      if(line.startsWith("# ")){ closeList(); out.push(`<h1>${inline(line.slice(2))}</h1>`); continue; }
      if(line.startsWith("> ")){ closeList(); out.push(`<blockquote>${inline(line.slice(2))}</blockquote>`); continue; }
      if(/^[-*]\s+/.test(line)){
        if(!inList){ out.push("<ul>"); inList = true; }
        out.push(`<li>${inline(line.replace(/^[-*]\s+/, ""))}</li>`);
        continue;
      }
      closeList();
      out.push(`<p>${inline(line)}</p>`);
    }
    closeList();
    return out.join("");
  }

  function updateNavBadge(n){
    const el = document.getElementById("nav-count-memory");
    if(!el) return;
    const count = Number(n) || 0;
    el.textContent = String(count);
    el.classList.toggle("hidden", count <= 0);
  }

  function renderTopCards(){
    const st = memState.settings;
    const coreEl = document.getElementById("mem-core-card");
    const privEl = document.getElementById("mem-priv-card");
    if(!st || !coreEl || !privEl) return;
    const pc = st.profile_core || {};
    let pillCls = "is-warn", pillTxt = CHU.memCoreChuaDuyet;
    if(pc.state === "approved"){ pillCls = "is-ok"; pillTxt = CHU.memCoreDaDuyet; }
    else if(pc.state === "mismatch"){ pillCls = "is-err"; pillTxt = CHU.memCoreLechMaBam; }
    else if(pc.state === "missing"){ pillCls = "is-warn"; pillTxt = CHU.memCoreThieu; }
    const editable = !!st.admin;
    const needApprove = editable && pc.state === "mismatch";
    coreEl.innerHTML =
      `<div class="mem-status-row"><span class="mem-status-title">${esc(CHU.memCoreTieuDe)}</span><span class="mem-pill ${pillCls}">${esc(pillTxt)}</span></div>` +
      `<div class="mem-status-meta">${esc(CHU.memCoreMoTa)}</div>` +
      `<div class="mem-status-actions">` +
        `<button type="button" class="mini-btn" id="mem-view-core-btn" ${editable ? "" : "disabled"}>${pc.state === "missing" ? tr("Tạo giới thiệu", "Create profile") : tr("Xem & sửa", "View & edit")}</button>` +
        (needApprove ? `<button type="button" class="mini-btn mem-btn-approve" id="mem-approve-core-btn">${esc(CHU.memNutDuyetCore)}</button>` : "") +
      `</div>`;
    document.getElementById("mem-view-core-btn")?.addEventListener("click", openProfileModal);
    const btn = document.getElementById("mem-approve-core-btn");
    if(btn){
      btn.addEventListener("click", async () => {
        try{
          await profileAction("/api/memory/profile/approve", {method:"POST", body:"{}"});
          toast(CHU.memDaDuyetCore);
          await loadMemoryPage();
        }catch(e){ toast(e.message, true); }
      });
    }

    const allow = !!st.allow_private_recall;
    privEl.innerHTML =
      `<div class="mem-status-row"><span class="mem-status-title">${esc(CHU.memQuyenRiengTieuDe)}</span><span class="mem-pill ${allow ? "is-warn" : "is-ok"}">${esc(allow ? CHU.memRiengDangBat : CHU.memRiengDangTat)}</span></div>` +
      `<div class="mem-status-meta">${esc(CHU.memQuyenRiengMoTa)}</div>` +
      `<div class="mem-status-row mem-status-foot"><label class="auto-switch"><input type="checkbox" id="mem-allow-private-cb" ${allow ? "checked" : ""} ${editable ? "" : "disabled"}><span class="auto-track"><i></i></span><span>${esc(CHU.memChoPhepDocRieng)}</span></label></div>`;
    const cb = document.getElementById("mem-allow-private-cb");
    if(cb){
      cb.addEventListener("change", async () => {
        try{
          await api("/api/memory/settings", {method:"POST", body:JSON.stringify({allow_private_recall: cb.checked})});
          toast(cb.checked ? CHU.memDaBatDocRieng : CHU.memDaTatDocRieng);
          await loadMemoryPage();
        }catch(e){
          cb.checked = !cb.checked;
          toast(e.message, true);
        }
      });
    }
  }

  function renderPending(){
    const box = document.getElementById("mem-pending-list");
    const cnt = document.getElementById("mem-pending-count");
    if(!box) return;
    const list = memState.pending || [];
    if(cnt) cnt.textContent = String(list.length);
    updateNavBadge(list.length);
    if(!list.length){
      box.innerHTML = `<div class="mem-empty">${esc(CHU.memKhongCoDeXuat)}</div>`;
      return;
    }
    const labels = TYPE_LABELS();
    box.innerHTML = list.map(e => {
      if(e.type === "profile") return `<article class="mem-card" data-mem-id="${esc(e.id)}">
        <div class="mem-card-top"><span class="mem-pill is-accent">${tr("Giới thiệu bản thân","Owner profile")}</span>
        <span class="mem-card-meta">AI · ${e.original ? tr("Sửa", "Edit") : tr("Tạo mới", "Create")} · ${esc(relative(e.created_at))}</span></div>
        ${e.original ? `<strong>${tr("Bản khi đề xuất","Original at submission")}</strong><div class="mem-card-body">${esc(e.original)}</div>` : ""}
        <label class="mem-edit-box">${tr("Nội dung đề xuất · Bạn có thể sửa trước khi duyệt","Proposed content · Edit before approval if needed")}
          <textarea class="mem-edit-text" rows="6" maxlength="1800">${esc(e.content)}</textarea></label>
        <div class="mem-card-actions"><span class="mem-card-meta">${tr("AI sẽ đọc bản đã duyệt khi bắt đầu.","AI assistants read the approved version at startup.")}</span>
        <div class="mem-card-btns"><button class="mini-btn" type="button" data-review="reject">${tr("Từ chối","Reject")}</button>
        <button class="mini-btn mem-btn-approve" type="button" data-review="approve">${tr("Duyệt","Approve")}</button></div></div></article>`;
      const isEdit = memState.editingId === e.id;
      return `<article class="mem-card" data-mem-id="${esc(e.id)}">
        <div class="mem-card-top">
          <div class="mem-card-badges">
            ${e.short_id ? `<span class="mem-pill">${esc(e.short_id)}</span>` : ""}
            <span class="mem-pill is-accent">${tr("Ghi nhớ · ","Memory · ")}${esc(labels[e.type] || e.type)}</span>
          </div>
          <span class="mem-card-meta">${esc(CHU.memNguon)}: ${esc(e.source_ai || "AI")} · ${esc(relative(e.created_at))}</span>
        </div>
        ${isEdit
          ? `<div class="mem-edit-box"><textarea class="mem-edit-text">${esc(e.content)}</textarea></div>`
          : `<div class="mem-card-body">${esc(e.content)}</div>`
        }
        <div class="mem-card-actions">
          <div class="mem-card-controls">
            <select class="mem-inline-select mem-sel-vis" aria-label="${esc(CHU.memMucHienThi)}">
              <option value="chung" selected>${esc(CHU.memHienThiChung)}</option>
              <option value="rieng">${esc(CHU.memHienThiRieng)}</option>
            </select>
          </div>
          <div class="mem-card-btns">
            ${isEdit
              ? `<button type="button" class="mini-btn mem-btn-cancel">${esc(CHU.huy)}</button><button type="button" class="mini-btn mem-btn-save hidden">${esc(CHU.memNutLuuSua)}</button>`
              : `<button type="button" class="mini-btn mem-btn-approve">${esc(CHU.memNutDuyet)}</button><details class="uni-menu"><summary class="mini-btn uni-more" aria-label="${esc(CHU.thaoTac)}" title="${esc(CHU.thaoTac)}"><svg class="ico"><use href="#i-more"/></svg></summary><div class="uni-menu-pop"><button type="button" class="mini-btn mem-btn-edit"><svg class="ico"><use href="#i-edit"/></svg> ${esc(CHU.memNutSua)}</button><button type="button" class="mini-btn mem-btn-archive"><svg class="ico"><use href="#i-archive"/></svg> ${esc(CHU.memNutLuuTru)}</button><button type="button" class="mini-btn danger mem-btn-reject"><svg class="ico"><use href="#i-trash"/></svg> ${esc(CHU.memNutBoVaoThungRac)}</button></div></details>`
            }
          </div>
        </div>
      </article>`;
    }).join("");

    box.querySelectorAll(".mem-card").forEach(card => {
      const id = card.dataset.memId;
      const item = list.find(x => x.id === id);
      const ta = card.querySelector(".mem-edit-text");
      if(item?.type === "profile"){
        card.querySelectorAll("[data-review]").forEach(btn => btn.onclick = async () => {
          const action = btn.dataset.review;
          btn.disabled = true;
          try{
            await profileAction("/api/memory/profile/review", {method:"POST", body:JSON.stringify({id,action,content:ta.value})});
            toast(action === "approve" ? tr("Đã lưu giới thiệu.", "Profile saved.") : tr("Đã từ chối đề xuất.", "Proposal rejected."));
            await loadMemoryPage();
          }catch(err){ toast(err.message,true); }
          finally{ btn.disabled = false; }
        });
        return;
      }
      const saveBtn = card.querySelector(".mem-btn-save");
      if(ta && saveBtn){
        const orig = String(item?.content || "").trim();
        const syncDirty = () => {
          const cur = ta.value.trim();
          saveBtn.classList.toggle("hidden", !cur || cur === orig);
        };
        ta.addEventListener("input", syncDirty);
        ta.addEventListener("keydown", ev => {
          if(ev.key === "Escape"){ ev.stopPropagation(); memState.editingId = null; renderPending(); }
        });
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);
      }
      card.querySelector(".mem-btn-approve")?.addEventListener("click", async () => {
        const vis = card.querySelector(".mem-sel-vis")?.value || "rieng";
        const body = {visibility: vis};
        if(ta) body.content = ta.value;
        const msg = gnMsg(CHU.memDaDuyet, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/approve`, {method:"POST", body:JSON.stringify(body)});
          memState.editingId = null;
          toast(msg);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      });
      card.querySelector(".mem-btn-edit")?.addEventListener("click", () => {
        memState.editingId = id;
        renderPending();
      });
      card.querySelector(".mem-btn-cancel")?.addEventListener("click", () => {
        memState.editingId = null;
        renderPending();
      });
      saveBtn?.addEventListener("click", async () => {
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/edit`, {method:"POST", body:JSON.stringify({content: ta ? ta.value : ""})});
          memState.editingId = null;
          toast(CHU.memDaLuu);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      });
      card.querySelector(".mem-btn-archive")?.addEventListener("click", async () => {
        const vis = card.querySelector(".mem-sel-vis")?.value || "chung";
        const msg = gnMsg(CHU.memDaLuuTru, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/archive`, {method:"POST", body:JSON.stringify({visibility: vis})});
          if(memState.editingId === id) memState.editingId = null;
          toast(msg);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      });
      card.querySelector(".mem-btn-reject")?.addEventListener("click", async () => {
        const msg = gnMsg(CHU.memDaBo, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/reject`, {method:"POST", body:"{}"});
          if(memState.editingId === id) memState.editingId = null;
          toast(msg);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      });
    });
  }

  let _origProfileText = "";
  let _profileSourceFile = "memory/owner-profile.md";
  let _profileEditing = false;
  function stripFrontmatter(raw){
    let s = String(raw || "").replace(/\r\n/g, "\n");
    if(s.startsWith("---\n")){
      const end = s.indexOf("\n---\n", 4);
      if(end !== -1) s = s.slice(end + 5);
    }
    return s.replace(/<!--\s*CORE_(?:START|END)\s*-->/g, "").trim();
  }
  function syncProfileSaveBtn(){
    const ta = document.getElementById("mem-profile-text");
    const dirty = _profileEditing && Boolean(ta && ta.value !== _origProfileText);
    document.getElementById("mem-profile-edit-actions")?.classList.toggle("hidden", !dirty);
  }
  function fitProfileEditor(){
    const ta = document.getElementById("mem-profile-text");
    if(!ta || ta.offsetParent === null) return;
    const sc = document.getElementById("mem-profile-edit-body");
    const st = sc ? sc.scrollTop : 0;
    ta.style.height = "auto";
    ta.style.height = Math.max(300, ta.scrollHeight + 4) + "px";
    if(sc && sc.scrollTop !== st) sc.scrollTop = st;
  }
  function updateProfileScrollBtn(){
    const c = document.getElementById("mem-profile-view");
    const b = document.getElementById("mem-profile-scroll");
    const m = document.getElementById("mem-profile-modal");
    if(!c || !b || !m) return;
    const more = !_profileEditing && (c.scrollHeight - c.scrollTop - c.clientHeight > 160);
    b.classList.toggle("hidden", !more || m.classList.contains("hidden"));
  }
  function setProfileUrlOpen(open){
    try{
      const url = new URL(location.href);
      if(open){
        url.searchParams.set("profile", "1");
        url.hash = "#memory";
      }else{
        url.searchParams.delete("profile");
      }
      const next = url.pathname + url.search + url.hash;
      if(next !== location.pathname + location.search + location.hash){
        history.replaceState(null, "", next);
      }
    }catch(_e){}
  }
  async function loadProfileVersions(){
    const section = document.getElementById("mem-profile-versions-section");
    const list = document.getElementById("mem-profile-version-list");
    const diffBox = document.getElementById("mem-profile-version-diff");
    if(!section || !list) return;
    section.classList.add("hidden");
    list.innerHTML = "";
    if(diffBox){
      diffBox.setAttribute("data-hint", "1");
      diffBox.textContent = CHU.bamSoSanhVoiBanTruoc;
    }
    if(!_profileEditing) return;
    try{
      const d = await api("/api/memory/profile/versions");
      const versions = Array.isArray(d.versions) ? d.versions : [];
      if(!versions.length || !_profileEditing) return;
      section.classList.remove("hidden");
      const fmtVDate = typeof fmtDate === "function" ? fmtDate : (s => s || "");
      list.innerHTML = versions.map((v, i) => {
        const title = i === 0
          ? CHU.banHienTai
          : (v.reason === "baseline" ? CHU.banGocBanDau : CHU.banLuuTruocDo);
        const reasonTxt = ({
          baseline: CHU.lanLuuDauTien,
          updated: CHU.daSua2 + " " + CHU.suaNoiDungLs,
          before_restore: CHU.banGiuTruocKhiQuayVe,
          before_update: CHU.banGiuTruocKhiSua,
        })[v.reason] || v.reason;
        const sha = String(v.content_sha256 || "").slice(0, 16);
        const btn = i === 0
          ? (versions.length > 1
              ? `<button type="button" class="mini-btn" aria-expanded="false" aria-controls="mem-profile-version-diff" data-version-compare="${esc(v.id)}" data-old-version="${esc(versions[1].id)}"><span>${esc(CHU.soSanhVoiBanTruoc)}</span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span></button>`
              : "")
          : `<button type="button" class="mini-btn" data-version-restore="${esc(v.id)}" data-version-no="${v.version_no}">${esc(CHU.quayVeBanNay)}</button>`;
        return `<div class="skill-version-row"><div><div class="skill-version-head"><strong title="${tr("Mã kiểm tra ","Checksum ")}${esc(sha)}…">${esc(title)}</strong><small>·\u00a0${esc(CHU.lanLuuThu)} ${v.version_no}</small></div><small>${esc(fmtVDate(v.created_at))} · ${esc(reasonTxt)}</small></div>${btn}</div>`;
      }).join("");
      list.scrollTop = 0;
    }catch(e){
      if(!_profileEditing) return;
      section.classList.remove("hidden");
      list.innerHTML = `<small class="helper">${esc(CHU.khongTaiDuocLichSu)} ${esc(e.message)}</small>`;
    }
  }
  function openProfileEditModal(){
    const editModal = document.getElementById("mem-profile-edit-modal");
    const ta = document.getElementById("mem-profile-text");
    if(!editModal || !ta) return;
    _profileEditing = true;
    ta.value = _origProfileText;
    const verDet = document.getElementById("mem-profile-versions-details");
    if(verDet) verDet.open = false;
    syncProfileSaveBtn();
    editModal.classList.remove("hidden");
    const sc = document.getElementById("mem-profile-edit-body");
    if(sc) sc.scrollTop = 0;
    requestAnimationFrame(() => {
      fitProfileEditor();
      ta.focus({preventScroll: true});
      try{ ta.setSelectionRange(0, 0); }catch(_e){}
      if(sc) sc.scrollTop = 0;
    });
    loadProfileVersions();
  }
  function closeProfileEditModal(){
    _profileEditing = false;
    document.getElementById("mem-profile-edit-modal")?.classList.add("hidden");
    const verSec = document.getElementById("mem-profile-versions-section");
    const verDet = document.getElementById("mem-profile-versions-details");
    verSec?.classList.add("hidden");
    if(verDet) verDet.open = false;
    syncProfileSaveBtn();
  }
  async function openProfileModal(){
    const modal = document.getElementById("mem-profile-modal");
    const view = document.getElementById("mem-profile-view");
    const ta = document.getElementById("mem-profile-text");
    if(!modal || !ta || !view) return;
    try{
      const r = await api("/api/memory/profile");
      _origProfileText = r.content || "";
      const heading = document.getElementById("mem-profile-edit-title");
      if(heading) heading.textContent = r.missing ? tr("Tạo giới thiệu bản thân", "Create owner profile") : tr("Sửa giới thiệu bản thân", "Edit owner profile");
      if(r.missing){
        openProfileEditModal();
        ta.value = window.liteLanguage.code === "en" ? "<!-- CORE_START -->\nName: \nForm of address: \nOccupation: \nField: \nWorking style: \n<!-- CORE_END -->" : "<!-- CORE_START -->\nTên: \nXưng hô: \nNghề nghiệp: \nLĩnh vực: \nCách làm việc: \n<!-- CORE_END -->";
        syncProfileSaveBtn();
        return;
      }
      _profileSourceFile = r.source_file || r.source_rel || "memory/owner-profile.md";
      ta.value = _origProfileText;
      const bodyMd = stripFrontmatter(_origProfileText);
      const rendered = typeof renderSkillMarkdown === "function"
        ? renderSkillMarkdown(bodyMd)
        : renderProfileMarkdown(_origProfileText);
      view.innerHTML = `<div class="reader-article-card">${rendered}</div>`;
      const metaEl = document.getElementById("mem-profile-meta");
      if(metaEl){
        const fmt = s => s ? (window.formatFullDate ? window.formatFullDate(s) : s) : "";
        const cTime = fmt(r.created_at), uTime = fmt(r.updated_at);
        const cBy = r.created_by || "", uBy = r.updated_by || cBy;
        const ic = name => `<svg class="ico"><use href="#i-${name}"/></svg>`;
        let mHtml = "";
        if(cTime) mHtml += `<span class="meta-item">${ic("calendar")}${esc(CHU.taoLuc)}${esc(cTime)}${cBy ? ` ${esc(CHU.boi)} <strong style="color:var(--text);font-weight:600;margin-left:3px;">${esc(cBy)}</strong>` : ""}</span>`;
        if(uTime) mHtml += `${mHtml ? '<span class="meta-sep">·</span>' : ""}<span class="meta-item">${ic("edit")}${esc(CHU.suaLanCuoi)}${esc(uTime)}${uBy ? ` ${esc(CHU.boi)} <strong style="color:var(--text);font-weight:600;margin-left:3px;">${esc(uBy)}</strong>` : ""}</span>`;
        const hist = Array.isArray(r.history) ? r.history : [];
        if(hist.length > 0){
          const fmtHAt = s => {
            if(!s) return "";
            const d = new Date(s.includes("T") ? s : s.replace(" ", "T"));
            if(isNaN(d.getTime())) return String(s);
            const pad = n => String(n).padStart(2, "0");
            return `${pad(d.getHours())}:${pad(d.getMinutes())} · ${pad(d.getDate())}/${pad(d.getMonth()+1)}/${d.getFullYear()}`;
          };
          const rowsHtml = [...hist].reverse().map(h => {
            const byTxt = esc(h.by || tr("Chủ sở hữu", "Owner"));
            const atTxt = esc(fmtHAt(h.at));
            const actTxt = esc(h.action || CHU.sua);
            return `<button type="button" class="skill-history-item" aria-expanded="false"><div class="skill-history-head"><strong class="skill-history-by">${byTxt}</strong><span class="skill-history-at">${atTxt}</span></div><div class="skill-history-act">${actTxt}</div><div class="skill-history-detail"><div><strong>${esc(CHU.nguoiSua)}</strong> ${byTxt}</div><div><strong>${esc(CHU.thoiGian)}</strong> ${atTxt}</div><div><strong>${esc(CHU.noiDung)}</strong> ${actTxt}</div></div></button>`;
          }).join("");
          mHtml += `<div class="skill-history-wrap"><button type="button" class="secondary skill-history-btn" id="mem-profile-hist-btn" aria-expanded="false"><span>${esc(CHU.lichSu)} <span class="skill-history-count">${hist.length}</span></span><span class="uni-caret" aria-hidden="true">${ic("chevron-down")}</span></button><div class="skill-history-pop hidden" id="mem-profile-hist-pop" role="region" aria-label="${esc(CHU.lichSuSuaDoi)}">${rowsHtml}</div></div>`;
        }
        metaEl.innerHTML = mHtml;
        metaEl.classList.toggle("hidden", !mHtml);
        const hBtn = metaEl.querySelector("#mem-profile-hist-btn");
        const hPop = metaEl.querySelector("#mem-profile-hist-pop");
        if(hBtn && hPop){
          hBtn.addEventListener("click", ev => {
            ev.stopPropagation();
            const open = hPop.classList.toggle("hidden") === false;
            hBtn.setAttribute("aria-expanded", open ? "true" : "false");
            const caret = hBtn.querySelector(".uni-caret");
            if(caret) caret.innerHTML = ic(open ? "chevron-up" : "chevron-down");
          });
          hPop.addEventListener("click", ev => {
            ev.stopPropagation();
            const rowBtn = ev.target.closest(".skill-history-item");
            if(rowBtn){
              const exp = rowBtn.classList.toggle("is-expanded");
              rowBtn.setAttribute("aria-expanded", exp ? "true" : "false");
            }
          });
        }
      }
      modal.classList.remove("hidden");
      setProfileUrlOpen(true);
      view.scrollTop = 0;
      requestAnimationFrame(() => { updateProfileScrollBtn(); setTimeout(updateProfileScrollBtn, 100); });
    }catch(e){ toast(e.message, true); }
  }
  function closeProfileModal(){
    closeProfileEditModal();
    document.getElementById("mem-profile-modal")?.classList.add("hidden");
    setProfileUrlOpen(false);
    updateProfileScrollBtn();
  }

  function fitCreateTextarea(){
    const ta = document.getElementById("mem-create-content");
    if(!ta) return;
    ta.style.height = "auto";
    ta.style.height = Math.max(150, ta.scrollHeight + 2) + "px";
  }
  function syncCreateActions(){
    const ta = document.getElementById("mem-create-content");
    const hasContent = Boolean(ta && ta.value.trim().length > 0);
    document.getElementById("mem-create-cancel")?.classList.toggle("hidden", !hasContent);
    document.getElementById("mem-create-submit")?.classList.toggle("hidden", !hasContent);
  }
  function openCreateModal(){
    const modal = document.getElementById("mem-create-modal");
    const ta = document.getElementById("mem-create-content");
    const typeEl = document.getElementById("mem-create-type");
    const visEl = document.getElementById("mem-create-vis");
    if(!modal || !ta) return;
    ta.value = "";
    if(typeEl) typeEl.value = "so_thich";
    if(visEl) visEl.value = "chung";
    syncCreateActions();
    modal.classList.remove("hidden");
    requestAnimationFrame(() => {
      fitCreateTextarea();
      ta.focus();
    });
  }
  function closeCreateModal(){
    document.getElementById("mem-create-modal")?.classList.add("hidden");
  }

  let purgeRejectedPending = false;
  function getRejectedTotalCount(){
    const fromSettings = Number(memState.settings?.rejected_count);
    if(Number.isFinite(fromSettings) && fromSettings >= 0) return fromSettings;
    return memState.tab === "da_bo" ? (memState.entries || []).length : 0;
  }
  function updateTabCounts(){
    const admin = !!memState.settings?.admin;
    const syncCount = (id, n) => {
      const el = document.getElementById(id);
      if(!el) return;
      if(admin){
        const count = Number(n) || 0;
        el.classList.remove("hidden");
        if(window.scmSetCount) window.scmSetCount(el, count, {unit: CHU.memDonVi});
        else el.textContent = String(count);
      }else{
        el.classList.add("hidden");
        el.textContent = "";
        el.removeAttribute("title");
      }
    };
    syncCount("mem-active-count", memState.settings?.active_count);
    syncCount("mem-arch-count", memState.settings?.archived_count);
    syncCount("mem-trash-count", memState.settings?.rejected_count);
  }
  function memPickBtn(st, act, id, label){
    return `<button type="button" class="tk-col-pick tk-col-pick-${st}" data-mem-act="${act}"${id != null ? ` data-id="${esc(id)}"` : ""} aria-pressed="${st === "all" ? "true" : st === "part" ? "mixed" : "false"}" title="${esc(label)}" aria-label="${esc(label)}"><span class="tk-pick"></span></button>`;
  }
  function memRowPick(item){
    const on = memState.selected.has(item.id);
    return memPickBtn(on ? "all" : "none", "pick", item.id, on ? CHU.memBoChonGnNay : CHU.memChonGnNay);
  }
  function gnLabel(id){
    const item = (memState.entries || []).find(x => x.id === id) || (memState.pending || []).find(x => x.id === id);
    return item?.short_id || id;
  }
  function gnMsg(tpl, ids){
    const list = (ids || []).filter(Boolean);
    const label = list.length === 1 ? gnLabel(list[0]) : `${list.length} GN`;
    return String(tpl || "").split("{x}").join(label);
  }
  function undoMemorySay(msg, ids, undoAction){
    const list = (ids || []).filter(Boolean);
    if(!list.length){ toast(msg); return; }
    toast(msg, false, CHU.hoanTac, async () => {
      let okN = 0, badN = 0;
      for(const id of list){
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/${undoAction}`, {method:"POST", body:"{}"});
          okN++;
        }catch(_e){ badN++; }
      }
      await loadMemoryPage();
      toast(badN && !okN ? CHU.khongThucHienDuoc2 : CHU.daHoanTac, badN > 0 && !okN);
    });
  }
  async function runBulkMemoryAction(ids, action){
    const list = (ids || []).filter(Boolean);
    if(!list.length) return;
    if(action === "delete"){
      const ok = await customConfirm({
        icon: "trash",
        title: CHU.memXoaVinhVienTieuDe,
        subtitle: gnMsg(CHU.memXoaNhieuMoTa, list),
        tone: "danger",
        destructive: true,
        confirmLabel: CHU.dongY,
      });
      if(ok !== true) return;
    }
    const prevTab = memState.tab;
    const msgText = gnMsg(
      action === "archive"
        ? CHU.memDaLuuTruNhieu
        : action === "reject"
          ? CHU.memDaChuyenThungRacNhieu
          : action === "restore"
            ? CHU.memDaKhoiPhucNhieu
            : CHU.memDaXoaVinhVienNhieu,
      list
    );
    let okIds = [], errMsg = "";
    for(const id of list){
      try{
        await api(`/api/memory/${encodeURIComponent(id)}/${action}`, {method:"POST", body:"{}"});
        okIds.push(id);
      }catch(err){ errMsg = err.message; }
    }
    memState.selected.clear();
    await loadMemoryPage();
    if(okIds.length){
      if(action === "archive") undoMemorySay(msgText, okIds, "restore");
      else if(action === "reject") undoMemorySay(msgText, okIds, prevTab === "luu_tru" ? "archive" : "restore");
      else toast(msgText);
    }else if(errMsg){
      toast(errMsg, true);
    }
  }
  function renderBoardSelBar(){
    const bar = document.getElementById("mem-board-selbar");
    if(bar){ bar.classList.add("hidden"); bar.innerHTML = ""; }
  }
  async function purgeAllTrashEntries(){
    const btn = document.getElementById("mem-purge-rejected-btn");
    if(!btn || btn.disabled) return;
    const total = getRejectedTotalCount();
    if(total <= 0) return;
    const ok = await customConfirm({
      icon: "trash",
      title: CHU.memXoaTatCaTieuDe,
      subtitle: CHU.memXoaTatCaMoTa.replace("%d", String(total)),
      tone: "danger",
      destructive: true,
      confirmLabel: CHU.dongY,
    });
    if(ok !== true || btn.disabled) return;
    purgeRejectedPending = true;
    btn.disabled = true;
    try{
      const res = await api("/api/memory/purge-rejected", {method:"POST", body:"{}"});
      memState.selected.clear();
      toast(CHU.memDaXoaTatCa.replace("%d", String(res.deleted || 0)));
      await loadMemoryPage();
    }catch(err){
      toast(err.message, true);
    }finally{
      purgeRejectedPending = false;
    }
  }
  function bindEmptyClearBtn(){
    document.getElementById("mem-clear-filters-btn")?.addEventListener("click", () => {
      memState.q = "";
      memState.type = "";
      memState.visibility = "";
      const qEl = document.getElementById("mem-filter-q");
      const tEl = document.getElementById("mem-filter-type");
      const vEl = document.getElementById("mem-filter-vis");
      if(qEl) qEl.value = "";
      if(tEl) tEl.value = "";
      if(vEl) vEl.value = "";
      loadMemoryPage();
    });
  }
  function emptyEntriesHtml(){
    const hasFilter = Boolean(memState.q || memState.type || memState.visibility);
    if(hasFilter){
      return `<div class="empty-state"><div class="empty-icon"><svg class="ico"><use href="#i-search"/></svg></div><h3>${esc(CHU.memKhongCoKyUc)}</h3><p>${esc(CHU.doiHoacBoBoLocDe)}</p><button class="mini-btn" type="button" id="mem-clear-filters-btn">${esc(CHU.boLoc)}</button></div>`;
    }
    const emptyMap = {
      luu_tru: {icon: "i-archive", title: CHU.luuTruGnTrong, desc: CHU.luuTruGnMoTa},
      da_bo: {icon: "i-trash", title: CHU.thungRacGnTrong, desc: CHU.thungRacGnMoTa},
      chinh_thuc: {icon: "i-file-text", title: CHU.memChuaCoGhiNho, desc: CHU.memChuaCoGhiNhoMoTa},
    };
    const cfg = emptyMap[memState.tab] || emptyMap.chinh_thuc;
    return `<div class="empty-state"><div class="empty-icon"><svg class="ico"><use href="#${cfg.icon}"/></svg></div><h3>${esc(cfg.title)}</h3><p>${esc(cfg.desc)}</p></div>`;
  }
  function renderEntriesListTab(box, list){
    const pagerEl = document.getElementById("mem-entries-pager");
    const isTrash = memState.tab === "da_bo";
    const pagerKey = `mem-${memState.tab}`;
    if(typeof pagerRenderers !== "undefined"){
      pagerRenderers[pagerKey] = () => { if(memState.tab === "luu_tru" || memState.tab === "da_bo") renderEntries(); };
    }
    const page = typeof pageSlice === "function" ? pageSlice(pagerKey, list, MEM_LIST_PAGE_SIZE) : list;
    const total = getRejectedTotalCount();
    const extraRight = isTrash
      ? `<button type="button" class="secondary tk-danger tk-purge-all" id="mem-purge-rejected-btn"${purgeRejectedPending || !memState.settings?.admin || total <= 0 ? " disabled" : ""}>${esc(CHU.memNutDonSach)}</button>`
      : "";
    const selN = list.filter(x => memState.selected.has(x.id)).length;
    const st = !selN ? "none" : selN === list.length ? "all" : "part";
    const bulkBtns = selN
      ? (isTrash
          ? `<button type="button" class="mini-btn" data-mem-act="bulk-restore">${esc(CHU.memNutKhoiPhuc)}</button><button type="button" class="mini-btn danger tk-danger" data-mem-act="bulk-delete">${esc(CHU.memNutXoaVinhVien)}</button>`
          : `<button type="button" class="mini-btn" data-mem-act="bulk-restore">${esc(CHU.memNutDungLai)}</button><button type="button" class="mini-btn danger tk-danger" data-mem-act="bulk-delete">${esc(CHU.memNutXoaVinhVien)}</button>`)
      : "";
    const listBar = list.length
      ? `<div class="tk-list-bar"><div class="tk-list-all${selN ? " is-active" : ""}" data-mem-act="all">${memPickBtn(st, "all", null, st === "all" ? CHU.boChonTatCa : CHU.chonTatCa)}<span>${esc(selN ? `${CHU.daChon}${selN}` : CHU.chonTatCa)}</span></div>${bulkBtns}${extraRight}</div>`
      : (extraRight ? `<div class="tk-list-bar tk-list-bar-full">${extraRight}</div>` : "");
    const labels = TYPE_LABELS();
    const rowsHtml = list.length
      ? page.map(e => {
          const visLabel = e.visibility === "chung" ? CHU.memHienThiChung : CHU.memHienThiRieng;
          const timePrefix = isTrash ? CHU.memDaXoaLuc : CHU.memLuuTruLuc;
          const meta = [e.short_id, labels[e.type] || e.type, visLabel, timePrefix + relative(e.updated_at)].filter(Boolean).join(" · ");
          const menuItems = isTrash
            ? `<button type="button" class="mini-btn" data-mem-act="row-restore" data-id="${esc(e.id)}"><svg class="ico"><use href="#i-undo"/></svg> ${esc(CHU.memNutKhoiPhuc)}</button><button type="button" class="mini-btn danger" data-mem-act="row-delete" data-id="${esc(e.id)}"><svg class="ico"><use href="#i-trash"/></svg> ${esc(CHU.memNutXoaVinhVien)}</button>`
            : `<button type="button" class="mini-btn" data-mem-act="row-restore" data-id="${esc(e.id)}"><svg class="ico"><use href="#i-undo"/></svg> ${esc(CHU.memNutDungLai)}</button><button type="button" class="mini-btn danger" data-mem-act="row-reject" data-id="${esc(e.id)}"><svg class="ico"><use href="#i-trash"/></svg> ${esc(CHU.memNutBoVaoThungRac)}</button>`;
          return `<div class="tk-trash-row${memState.selected.has(e.id) ? " tk-row-sel" : ""}" data-mem-id="${esc(e.id)}">${memRowPick(e)}<div class="tk-trash-main"><strong>${esc(e.content)}</strong><small>${esc(meta)}</small></div><details class="uni-menu"><summary class="mini-btn uni-more" aria-label="${esc(CHU.thaoTac)}" title="${esc(CHU.thaoTac)}"><svg class="ico"><use href="#i-more"/></svg></summary><div class="uni-menu-pop">${menuItems}</div></details></div>`;
        }).join("")
      : emptyEntriesHtml();
    box.className = "mem-list mem-entries-scroll mem-entries-list-mode";
    box.innerHTML = `<div class="tk-trash"><div id="mem-entries-inner">${listBar}${rowsHtml}</div></div>`;
    if(typeof renderPager === "function"){
      renderPager(pagerKey, "#mem-entries-pager", list.length, MEM_LIST_PAGE_SIZE, true);
    }
    bindEmptyClearBtn();
    document.getElementById("mem-purge-rejected-btn")?.addEventListener("click", purgeAllTrashEntries);
  }

  function renderEntries(){
    const box = document.getElementById("mem-entries-list");
    if(!box) return;
    const list = memState.entries || [];
    const validIds = new Set(list.map(x => x.id));
    for(const id of [...memState.selected]){
      if(!validIds.has(id)) memState.selected.delete(id);
    }
    if(memState.tab === "luu_tru" || memState.tab === "da_bo"){
      renderBoardSelBar([]);
      renderEntriesListTab(box, list);
      return;
    }
    const pagerKey = "mem-chinh_thuc";
    if(typeof pagerRenderers !== "undefined"){
      pagerRenderers[pagerKey] = () => { if(memState.tab === "chinh_thuc") renderEntries(); };
    }
    box.className = "mem-list mem-entries-scroll";
    renderBoardSelBar(list);
    if(!list.length){
      box.innerHTML = emptyEntriesHtml();
      if(typeof renderPager === "function") renderPager(pagerKey, "#mem-entries-pager", 0, MEM_LIST_PAGE_SIZE, true);
      bindEmptyClearBtn();
      return;
    }
    const page = typeof pageSlice === "function" ? pageSlice(pagerKey, list, MEM_LIST_PAGE_SIZE) : list;
    const labels = TYPE_LABELS();
    box.innerHTML = page.map(e => {
      const isEdit = memState.editingId === e.id;
      const visPill = e.visibility === "chung"
        ? `<span class="mem-pill is-ok">${esc(CHU.memHienThiChung)}</span>`
        : `<span class="mem-pill is-warn">${esc(CHU.memHienThiRieng)}</span>`;
      const useTxt = `${CHU.memDaDung} ${Number(e.use_count) || 0} ${CHU.memLan}`;
      const metaRight = `<span class="mem-card-meta">${esc(useTxt)}${e.last_used ? ` · ${esc(CHU.memLanDungCuoi)}: ${esc(relative(e.last_used))}` : ""}</span>`;
      const actionBtns = isEdit
        ? `<button type="button" class="mini-btn mem-btn-cancel">${esc(CHU.huy)}</button><button type="button" class="mini-btn mem-btn-save hidden">${esc(CHU.memNutLuuSua)}</button>`
        : `<details class="uni-menu"><summary class="mini-btn uni-more" aria-label="${esc(CHU.thaoTac)}" title="${esc(CHU.thaoTac)}"><svg class="ico"><use href="#i-more"/></svg></summary><div class="uni-menu-pop"><button type="button" class="mini-btn mem-btn-edit"><svg class="ico"><use href="#i-edit"/></svg> ${esc(CHU.memNutSua)}</button><button type="button" class="mini-btn mem-btn-archive"><svg class="ico"><use href="#i-archive"/></svg> ${esc(CHU.memNutLuuTru)}</button><button type="button" class="mini-btn danger mem-btn-reject"><svg class="ico"><use href="#i-trash"/></svg> ${esc(CHU.memNutBoVaoThungRac)}</button></div></details>`;
      return `<article class="mem-card" data-mem-id="${esc(e.id)}">
        <div class="mem-card-top">
          <div class="mem-card-badges">
            ${e.short_id ? `<span class="mem-pill">${esc(e.short_id)}</span>` : ""}
            <span class="mem-pill is-accent">${esc(labels[e.type] || e.type)}</span>
            ${visPill}
          </div>
          ${metaRight}
        </div>
        ${isEdit
          ? `<div class="mem-edit-box"><textarea class="mem-edit-text">${esc(e.content)}</textarea></div>`
          : `<div class="mem-card-body">${esc(e.content)}</div>`
        }
        <div class="mem-card-actions">
          <div class="mem-card-controls">
            <select class="mem-inline-select mem-sel-vis" aria-label="${esc(CHU.memMucHienThi)}">
              <option value="chung" ${e.visibility==="chung"?"selected":""}>${esc(CHU.memHienThiChung)}</option>
              <option value="rieng" ${e.visibility==="rieng"?"selected":""}>${esc(CHU.memHienThiRieng)}</option>
            </select>
          </div>
          <div class="mem-card-btns">
            ${actionBtns}
          </div>
        </div>
      </article>`;
    }).join("");
    if(typeof renderPager === "function"){
      renderPager(pagerKey, "#mem-entries-pager", list.length, MEM_LIST_PAGE_SIZE, true);
    }

    box.querySelectorAll(".mem-card").forEach(card => {
      const id = card.dataset.memId;
      const item = list.find(x => x.id === id);
      const ta = card.querySelector(".mem-edit-text");
      const saveBtn = card.querySelector(".mem-btn-save");
      if(ta && saveBtn){
        const orig = String(item?.content || "").trim();
        const syncDirty = () => {
          const cur = ta.value.trim();
          saveBtn.classList.toggle("hidden", !cur || cur === orig);
        };
        ta.addEventListener("input", syncDirty);
        ta.addEventListener("keydown", ev => {
          if(ev.key === "Escape"){ ev.stopPropagation(); memState.editingId = null; renderEntries(); }
        });
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);
      }
      const saveMeta = async () => {
        const vis = card.querySelector(".mem-sel-vis")?.value || "chung";
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/edit`, {method:"POST", body:JSON.stringify({visibility: vis})});
          toast(CHU.memDaLuu);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      };
      card.querySelector(".mem-sel-vis")?.addEventListener("change", saveMeta);
      card.querySelector(".mem-btn-edit")?.addEventListener("click", () => {
        memState.editingId = id;
        renderEntries();
      });
      card.querySelector(".mem-btn-cancel")?.addEventListener("click", () => {
        memState.editingId = null;
        renderEntries();
      });
      saveBtn?.addEventListener("click", async () => {
        const vis = card.querySelector(".mem-sel-vis")?.value || "chung";
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/edit`, {method:"POST", body:JSON.stringify({content: ta ? ta.value : "", visibility: vis})});
          memState.editingId = null;
          toast(CHU.memDaLuu);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      });
      card.querySelector(".mem-btn-archive")?.addEventListener("click", async () => {
        const msg = gnMsg(CHU.memDaLuuTru, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/archive`, {method:"POST", body:"{}"});
          if(memState.editingId === id) memState.editingId = null;
          await loadMemoryPage();
          undoMemorySay(msg, [id], "restore");
        }catch(err){ toast(err.message, true); }
      });
      card.querySelector(".mem-btn-reject")?.addEventListener("click", async () => {
        const msg = gnMsg(CHU.memDaBo, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/reject`, {method:"POST", body:"{}"});
          if(memState.editingId === id) memState.editingId = null;
          await loadMemoryPage();
          undoMemorySay(msg, [id], "restore");
        }catch(err){ toast(err.message, true); }
      });
      card.querySelector(".mem-btn-restore")?.addEventListener("click", async () => {
        const fromArchived = item?.status === "luu_tru";
        const msg = gnMsg(fromArchived ? CHU.memDaDungLai : CHU.memDaKhoiPhuc, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/restore`, {method:"POST", body:"{}"});
          toast(msg);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      });
      card.querySelector(".mem-btn-delete")?.addEventListener("click", async () => {
        const ok = await customConfirm({
          title: CHU.memXoaVinhVienTieuDe,
          subtitle: gnMsg(CHU.memXoaVinhVienMoTa, [id]),
          tone: "danger",
          destructive: true,
          confirmLabel: CHU.dongY,
        });
        if(ok !== true) return;
        const msg = gnMsg(CHU.memDaXoaVinhVien, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/delete`, {method:"POST", body:"{}"});
          toast(msg);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      });
    });
  }


  const historyKey = "mem-access";
  let memoryLoad = 0, historyLoad = 0;
  const byId = id => document.getElementById(id);
  let unknownActorLabel = "";
  const aiName = actor => actor || unknownActorLabel;
  const outcomeText = value => ({
    delivered: CHU.memAccessDelivered, empty: CHU.memAccessEmpty, blocked: CHU.memAccessBlocked,
  })[value];
  function renderMemoryView(){
    const admin = !!memState.settings?.admin;
    const history = memState.tab === "access";
    byId("mem-access").classList.toggle("hidden", !history);
    ["mem-entry-toolbar", "mem-entries-list", "mem-entries-pager"].forEach(id => byId(id)?.classList.toggle("hidden", history));
    const topMirror = document.querySelector('[data-pager-mirror="mem-entries-pager"]');
    if(topMirror && (history || !admin)) topMirror.classList.add("hidden");
    if(history || !admin) byId("mem-board-selbar")?.classList.add("hidden");
    byId("mem-create-btn").disabled = !admin;
    document.querySelectorAll("#mem-entry-toolbar input, #mem-entry-toolbar select, #mem-access .toolbar input, #mem-access .toolbar select")
      .forEach(control => { control.disabled = !admin; });
    updateTabCounts();
    if(admin) return;

    historyLoad++;
    byId("mem-access-ai").replaceChildren(new Option(CHU.moiAi, "*"));
    memState.pending = [];
    memState.entries = [];
    const pendingCount = memState.settings?.pending_count;
    byId("mem-pending-count").textContent = pendingCount == null ? "" : String(pendingCount);
    const pendingLabel = pendingCount === 0 ? CHU.memKhongCoDeXuat : CHU.memReloadEntries;
    const status = (id, label, className) => {
      const message = document.createElement("div");
      message.className = className;
      message.textContent = label;
      byId(id).replaceChildren(message);
    };
    status("mem-pending-list", pendingLabel, "mem-empty");
    status("mem-entries-list", CHU.memReloadEntries, "mem-empty");
    status("mem-access-list", CHU.memReloadHistory, "helper");
    renderPager(historyKey, "#mem-access-pager", 0, 1);
  }

  async function loadAccessHistory(){
    if(memState.tab !== "access" || !memState.settings?.admin) return;
    const seq = ++historyLoad;
    const list = byId("mem-access-list");
    const actor = byId("mem-access-ai");
    const selected = actor.value;
    const qs = new URLSearchParams({page: String(pagerState[historyKey] || 1)});
    const query = byId("mem-access-q").value.trim();
    const type = byId("mem-access-type").value;
    if(query) qs.set("q", query);
    if(type) qs.set("type", type);
    const visibility = byId("mem-access-vis").value;
    if(visibility) qs.set("visibility", visibility);
    if(selected !== "*") qs.set("actor", selected);
    if(!list.children.length) list.innerHTML = `<div class="loading">${esc(CHU.dangTaiLichSu)}</div>`;
    try{
      const res = await api("/api/memory/access?" + qs);
      if(seq !== historyLoad || memState.tab !== "access") return;
      unknownActorLabel = res.unknown_actor_label;
      const authors = new Set([...actor.options].map(option => option.value));
      authors.delete("*");
      res.stats.forEach(stat => authors.add(stat.actor));
      actor.replaceChildren(new Option(CHU.moiAi, "*"));
      for(const name of [...authors].sort((a,b) => aiName(a).localeCompare(aiName(b), "vi"))){
        actor.add(new Option(aiName(name), name));
      }
      actor.value = selected;
      list.innerHTML = res.events.length ? res.events.map(event => {
        const delivered = event.outcome === "delivered";
        const profile = event.kind === "profile";
        const kind = profile ? CHU.memAccessCore : CHU.memAccessRecall;
        const subject = delivered
          ? (profile ? kind : CHU.memAccessRead)
          : kind + " · " + outcomeText(event.outcome);
        const expandable = !profile && delivered && event.item_count > 0;
        const time = `<time datetime="${esc(event.at)}" title="${esc(window.tkFormatLocal(event.at))}">${esc(relative(event.at))}</time>`;
        const details = expandable ? `<details class="bk-details" data-access="${event.id}">
          <summary>${esc(CHU.chiTiet)} <span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span></summary>
          <div class="mem-access-detail"></div>
        </details>` : "";
        return `<div class="full-backup-row bk-row"><div class="bk-main">
          <div class="bk-title"><strong>${esc(subject)}</strong></div>
          <div class="bk-meta">${esc(event.channel)} · ${esc(aiName(event.actor))} · ${time}</div>
          ${details}
        </div></div>`;
      }).join("") : `<div class="helper">${esc(CHU.memAccessNoRows)}</div>`;
      pagerState[historyKey] = res.page;
      const start = (res.page - 1) * res.page_size + 1;
      const range = res.events.length ? start + "–" + (start + res.events.length - 1) : "0";
      const summary = CHU.memAccessPage.replace("%pages", Math.max(1, Math.ceil(res.total / res.page_size)))
        .replace("%page", res.page).replace("%range", range).replace("%total", res.total);
      renderPager(historyKey, "#mem-access-pager", res.total, res.page_size, true, res.events.length, summary);
      if(restoredHistory){
        const openIds = new Set(restoredHistory.openIds);
        restoredHistory = null;
        await Promise.all(Array.from(list.querySelectorAll("details[data-access]"))
          .filter(row => openIds.has(row.dataset.access))
          .map(row => {
            row.open = true;
            return loadAccessDetail(row);
          }));
      }
    }catch(err){
      if(seq !== historyLoad || memState.tab !== "access") return;
      list.innerHTML = '<div class="helper">' + esc(err.message || CHU.khongDocDuocLichSu) + '</div>';
      renderPager(historyKey, "#mem-access-pager", 0, 1);
    }
  }

  function renderAccessDetail(event){
    const stateLabel = {changed: CHU.memAccessChanged, discarded: CHU.memAccessDiscarded, deleted: CHU.memAccessDeleted};
    return `<ul class="mem-access-detail-list">${event.items.map(item => {
      const content = item.content ?? item.id;
      const state = stateLabel[item.state];
      return `<li>${esc(content)}${state ? ` <small class="helper">${esc(state)}</small>` : ""}</li>`;
    }).join("")}</ul>`;
  }

  function loadAccessDetail(row){
    if(row.detailLoad) return row.detailLoad;
    const detail = row.querySelector(".mem-access-detail");
    detail.textContent = CHU.dangTai;
    const request = api("/api/memory/access/" + encodeURIComponent(row.dataset.access)).then(
      res => {
        if(detail.isConnected && row.detailLoad === request) detail.innerHTML = renderAccessDetail(res.event);
      },
      err => {
        if(detail.isConnected && row.detailLoad === request) detail.textContent = err.message;
      }
    );
    row.detailLoad = request;
    return request;
  }

  function selectMemoryTab(tab){
    memState.tab = tab;
    memState.editingId = null;
    memState.selected.clear();
    if(typeof pagerState !== "undefined"){
      pagerState["mem-chinh_thuc"] = 1;
      pagerState["mem-luu_tru"] = 1;
      pagerState["mem-da_bo"] = 1;
    }
    historyLoad++;
    document.querySelectorAll("[data-mem-tab]").forEach(btn => {
      const active = btn.dataset.memTab === tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
  }

  function bindAccessHistory(){
    byId("mem-access-tab-label").textContent = CHU.memAccessTab;
    const listTypes = byId("mem-filter-type");
    const accessTypes = byId("mem-access-type");
    accessTypes.setAttribute("aria-label", listTypes.getAttribute("aria-label"));
    accessTypes.replaceChildren(...Array.from(listTypes.options, option => option.cloneNode(true)));
    const listScopes = byId("mem-filter-vis");
    const accessScopes = byId("mem-access-vis");
    accessScopes.setAttribute("aria-label", listScopes.getAttribute("aria-label"));
    accessScopes.replaceChildren(...Array.from(listScopes.options, option => option.cloneNode(true)));
    byId("mem-access-ai").setAttribute("aria-label", CHU.memAccessFilterAi);
    byId("mem-access-ai").add(new Option(CHU.moiAi, "*"));
    const search = byId("mem-access-q");
    search.placeholder = CHU.timKiem;
    search.setAttribute("aria-label", CHU.memAccessSearch);
    if(restoredHistory){
      search.value = restoredHistory.query || "";
      accessTypes.value = restoredHistory.type || "";
      accessScopes.value = restoredHistory.visibility || "";
      if(typeof restoredHistory.actor === "string" && restoredHistory.actor !== "*"){
        const actor = byId("mem-access-ai");
        actor.add(new Option(aiName(restoredHistory.actor), restoredHistory.actor));
        actor.value = restoredHistory.actor;
      }
    }
    let searchTimer;
    search.addEventListener("input", () => {
      historyLoad++;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        pagerState[historyKey] = 1;
        loadAccessHistory();
      }, 300);
    });
    pagerRenderers[historyKey] = loadAccessHistory;
    for(const filter of [accessTypes, accessScopes, byId("mem-access-ai")]){
      filter.addEventListener("change", () => {
        clearTimeout(searchTimer);
        pagerState[historyKey] = 1;
        loadAccessHistory();
      });
    }
    const accessList = byId("mem-access-list");
    accessList.addEventListener("toggle", e => {
      const row = e.target;
      if(!row.matches("details[data-access]")) return;
      if(row.open) loadAccessDetail(row);
      else row.detailLoad = null;
    }, true);
  }

  async function loadMemorySettings(){
    const settings = await api("/api/memory/settings");
    if(settings.admin) return settings;
    // Phiên giao diện cũ có thể hết hiệu lực sau khi khởi động lại dịch vụ.
    const page = await fetch("/", {cache: "no-store", credentials: "same-origin"});
    return page.ok ? api("/api/memory/settings") : settings;
  }

  async function loadMemoryPage(){
    const seq = ++memoryLoad;
    const tab = memState.tab;
    try{
      const settings = await loadMemorySettings();
      if(seq !== memoryLoad) return;
      memState.settings = settings;
      updateNavBadge(settings.pending_count);
      renderTopCards();
      renderMemoryView();
      if(!settings.admin) return;

      const pending = api("/api/memory/pending");
      if(tab === "access"){
        const [pendRes] = await Promise.all([pending, loadAccessHistory()]);
        if(seq !== memoryLoad) return;
        memState.pending = pendRes.items || [];
        renderPending();
        return;
      }

      const qs = new URLSearchParams({status: tab});
      if(memState.type) qs.set("type", memState.type);
      if(memState.visibility) qs.set("visibility", memState.visibility);
      if(memState.q) qs.set("q", memState.q);
      const [pendRes, entRes] = await Promise.all([pending, api("/api/memory/entries?" + qs)]);
      if(seq !== memoryLoad) return;
      memState.pending = pendRes.items || [];
      memState.entries = entRes.items || [];
      renderPending();
      renderEntries();
    }catch(err){
      if(seq === memoryLoad) toast(err.message, true);
    }finally{
      if(seq === memoryLoad && !byId("memory-page").classList.contains("hidden")){
        if(finishMemoryBoot){
          window.scmMemoryBootReady = null;
          finishMemoryBoot();
          finishMemoryBoot = null;
        }
        window.scmRestoreContentScroll?.();
      }
    }
  }


  function renderMcpScanBox(hiddenList){
    const box = document.getElementById("mem-mcp-scan-box");
    if(!box) return;
    const list = hiddenList || [];
    if(!list.length){
      box.classList.add("hidden");
      box.replaceChildren();
      return;
    }
    box.innerHTML = `
      <div class="cdh-flat-list">
        ${list.map((a, idx) => `
          <div class="cdh-flat-row">
            <div class="cdh-row-meta"><strong>${esc(a.name)}</strong><small>${esc(a.config_path)}</small></div>
            <div class="cdh-row cdh-ai-actions">
              <button type="button" class="mini-btn btn-add" data-mem-mcp-restore="${esc(a.id)}" data-mem-mcp-name="${esc(a.name)}">+ Thêm</button>
              ${idx === 0 ? '<button id="mem-mcp-scan-close" type="button" class="mini-btn">Đóng</button>' : ""}
            </div>
          </div>
        `).join("")}
      </div>
    `;
    box.classList.remove("hidden");
    box.querySelector("#mem-mcp-scan-close")?.addEventListener("click", () => {
      box.classList.add("hidden");
    });
    box.querySelectorAll("[data-mem-mcp-restore]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.memMcpRestore;
        const name = btn.dataset.memMcpName || id;
        btn.disabled = true;
        try{
          const r = await api("/api/memory/mcp-clients/restore", {method:"POST", body:JSON.stringify({id})});
          memState.mcpClients = r.clients || [];
          memState.mcpHidden = r.hidden_clients || [];
          renderMcpClients();
          renderMcpScanBox(memState.mcpHidden);
          toast(`${CHU.memMcpDaThem} ${name}`);
        }catch(err){ toast(err.message, true); btn.disabled = false; }
      });
    });
  }

  function renderMcpClients(){
    const box = document.getElementById("mem-mcp-list");
    if(!box) return;
    const list = memState.mcpClients || [];
    if(!list.length){
      box.innerHTML = `<div class="cdh-empty">${esc(CHU.memMcpKhongCoAi)}</div>`;
      return;
    }
    box.innerHTML = list.map(a => `
      <div class="cdh-flat-row">
        <div class="cdh-row-meta">
          <div class="cdh-ai-title"><strong>${esc(a.name)}</strong></div>
          <small>${esc(a.config_path)}</small>
        </div>
        <div class="cdh-row cdh-ai-actions">
          <label class="auto-switch cdh-ai-switch">
            <input type="checkbox" data-mem-mcp-id="${esc(a.id)}" data-mem-mcp-name="${esc(a.name)}" ${a.configured ? "checked" : ""} aria-label="Kết nối Bộ nhớ AI MCP cho ${esc(a.name)}">
            <span class="auto-track"><i></i></span>
          </label>
          <button type="button" class="mini-btn danger" data-mem-mcp-hide="${esc(a.id)}" data-mem-mcp-name="${esc(a.name)}">Gỡ</button>
        </div>
      </div>
    `).join("");
    box.querySelectorAll("[data-mem-mcp-id]").forEach(cb => {
      cb.addEventListener("change", async () => {
        const id = cb.dataset.memMcpId;
        const name = cb.dataset.memMcpName || id;
        const enabled = cb.checked;
        cb.disabled = true;
        try{
          const r = await api("/api/memory/mcp-clients/toggle", {
            method: "POST",
            body: JSON.stringify({id, enabled}),
          });
          memState.mcpClients = r.clients || [];
          memState.mcpHidden = r.hidden_clients || [];
          toast(`${enabled ? CHU.memMcpDaBat : CHU.memMcpDaTat} ${name}`);
        }catch(err){
          cb.checked = !enabled;
          toast(err.message, true);
        }finally{
          cb.disabled = false;
        }
      });
    });
    box.querySelectorAll("[data-mem-mcp-hide]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.memMcpHide;
        const name = btn.dataset.memMcpName || id;
        btn.disabled = true;
        try{
          const r = await api("/api/memory/mcp-clients/hide", {method:"POST", body:JSON.stringify({id})});
          memState.mcpClients = r.clients || [];
          memState.mcpHidden = r.hidden_clients || [];
          renderMcpClients();
          const scanBox = document.getElementById("mem-mcp-scan-box");
          if(scanBox && !scanBox.classList.contains("hidden")){
            renderMcpScanBox(memState.mcpHidden);
          }
          toast(`${CHU.memMcpDaGo} ${name}`);
        }catch(err){ toast(err.message, true); btn.disabled = false; }
      });
    });
  }

  async function loadMcpClientsPanel(){
    try{
      const r = await api("/api/memory/mcp-clients");
      memState.mcpClients = r.clients || [];
      memState.mcpHidden = r.hidden_clients || [];
      renderMcpClients();
      const scanBox = document.getElementById("mem-mcp-scan-box");
      if(scanBox && !scanBox.classList.contains("hidden")){
        renderMcpScanBox(memState.mcpHidden);
      }
    }catch(err){ toast(err.message, true); }
  }

  async function refreshMemoryBadge(){
    try{
      const r = await api("/api/memory/settings");
      updateNavBadge(r.pending_count || 0);
    }catch(e){}
  }

  async function syncAndReloadMemory(){
    try{
      if(memState.tab !== "access"){
        const settings = await loadMemorySettings();
        if(settings.admin) await api("/api/memory/sync", {method:"POST", body:"{}"});
      }
    }finally{
      await loadMemoryPage();
    }
  }

  function bindFloatingCardSelects(){
    const page = document.getElementById("memory-page");
    if(!page) return;
    const positionPop = menu => {
      const pop = menu.querySelector(".uni-select-pop, .uni-menu-pop");
      const sum = menu.querySelector("summary");
      if(!pop || !sum) return;
      const isMoreMenu = pop.classList.contains("uni-menu-pop");
      if(!menu.open){
        pop.style.position = "";
        pop.style.top = "";
        pop.style.bottom = "";
        pop.style.left = "";
        pop.style.right = "";
        pop.style.width = "";
        pop.style.minWidth = "";
        pop.style.zIndex = "";
        return;
      }
      const r = sum.getBoundingClientRect();
      pop.style.position = "fixed";
      pop.style.zIndex = "1200";
      pop.style.right = "auto";
      pop.style.bottom = "auto";
      pop.style.width = "max-content";
      pop.style.minWidth = isMoreMenu ? "0" : Math.ceil(r.width) + "px";
      pop.style.left = r.left + "px";
      pop.style.top = (r.bottom + 6) + "px";
      requestAnimationFrame(() => {
        if(!menu.open) return;
        const pr = pop.getBoundingClientRect();
        const spaceBelow = window.innerHeight - r.bottom - 12;
        const top = (spaceBelow < pr.height && r.top > pr.height + 12)
          ? Math.max(12, r.top - pr.height - 6)
          : Math.min(window.innerHeight - pr.height - 12, r.bottom + 6);
        const rawLeft = isMoreMenu ? (r.right - pr.width) : r.left;
        const left = Math.max(12, Math.min(rawLeft, window.innerWidth - pr.width - 12));
        pop.style.top = Math.round(top) + "px";
        pop.style.left = Math.round(left) + "px";
      });
    };
    const closeOpen = except => {
      page.querySelectorAll(".mem-card details.uni-select-menu[open], details.uni-menu[open]").forEach(m => {
        if(m !== except) m.open = false;
      });
    };
    page.addEventListener("toggle", e => {
      const menu = e.target;
      if(menu && menu.matches && menu.matches(".mem-card details.uni-select-menu, details.uni-menu")){
        if(menu.open) closeOpen(menu);
        positionPop(menu);
      }
    }, true);
    document.addEventListener("click", e => {
      if(!e.target.closest("details.uni-menu")) closeOpen(null);
    });
    document.getElementById("mem-pending-list")?.addEventListener("scroll", () => closeOpen(null), {passive: true});
    document.getElementById("mem-entries-list")?.addEventListener("scroll", () => closeOpen(null), {passive: true});
    document.querySelector(".content")?.addEventListener("scroll", () => closeOpen(null), {passive: true});
    window.addEventListener("resize", () => closeOpen(null), {passive: true});
  }

  function bindEvents(){
    bindFloatingCardSelects();
    const activeTabLbl = byId("mem-tab-active-label"); if(activeTabLbl) activeTabLbl.textContent = CHU.memTabGhiNho;
    const archTabLbl = byId("mem-tab-arch-label"); if(archTabLbl) archTabLbl.textContent = CHU.luuTruGn;
    const trashTabLbl = byId("mem-tab-trash-label"); if(trashTabLbl) trashTabLbl.textContent = CHU.thungRacGn;
    const scopeFilter = byId("mem-filter-vis");
    scopeFilter.setAttribute("aria-label", CHU.memLocPhamVi);
    scopeFilter.options[0].textContent = CHU.memTatCaPhamVi;
    bindAccessHistory();
    document.querySelectorAll("[data-mem-tab]").forEach(btn => {
      btn.addEventListener("click", () => {
        selectMemoryTab(btn.dataset.memTab);
        try{sessionStorage.setItem(TAB_KEY, memState.tab);}catch(_e){}
        renderMemoryView();
        loadMemoryPage();
      });
    });
    const memoryPage = byId("memory-page");
    memoryPage?.addEventListener("click", async ev => {
      const actEl = ev.target.closest("[data-mem-act]");
      if(!actEl) return;
      const act = actEl.dataset.memAct;
      const id = actEl.dataset.id || "";
      if(act === "pick" && id){
        if(memState.selected.has(id)) memState.selected.delete(id);
        else memState.selected.add(id);
        renderEntries();
        return;
      }
      if(act === "all"){
        const list = memState.entries || [];
        const allPicked = list.length > 0 && list.every(x => memState.selected.has(x.id));
        if(allPicked) memState.selected.clear();
        else list.forEach(x => memState.selected.add(x.id));
        renderEntries();
        return;
      }
      if(act === "bulk-archive") return runBulkMemoryAction([...memState.selected], "archive");
      if(act === "bulk-reject") return runBulkMemoryAction([...memState.selected], "reject");
      if(act === "bulk-restore") return runBulkMemoryAction([...memState.selected], "restore");
      if(act === "bulk-delete") return runBulkMemoryAction([...memState.selected], "delete");
      if(act === "row-restore" && id){
        const item = (memState.entries || []).find(x => x.id === id);
        const msg = gnMsg(item?.status === "luu_tru" ? CHU.memDaDungLai : CHU.memDaKhoiPhuc, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/restore`, {method:"POST", body:"{}"});
          toast(msg);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
        return;
      }
      if(act === "row-reject" && id){
        const item = (memState.entries || []).find(x => x.id === id);
        const msg = gnMsg(CHU.memDaBo, [id]);
        const undoAct = item?.status === "luu_tru" ? "archive" : "restore";
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/reject`, {method:"POST", body:"{}"});
          await loadMemoryPage();
          undoMemorySay(msg, [id], undoAct);
        }catch(err){ toast(err.message, true); }
        return;
      }
      if(act === "row-delete" && id){
        const ok = await customConfirm({
          icon: "trash",
          title: CHU.memXoaVinhVienTieuDe,
          subtitle: gnMsg(CHU.memXoaVinhVienMoTa, [id]),
          tone: "danger",
          destructive: true,
          confirmLabel: CHU.dongY,
        });
        if(ok !== true) return;
        const msg = gnMsg(CHU.memDaXoaVinhVien, [id]);
        try{
          await api(`/api/memory/${encodeURIComponent(id)}/delete`, {method:"POST", body:"{}"});
          toast(msg);
          await loadMemoryPage();
        }catch(err){ toast(err.message, true); }
      }
    });
    document.getElementById("mem-filter-type")?.addEventListener("change", e => {
      memState.type = e.target.value;
      if(typeof pagerState !== "undefined") pagerState[`mem-${memState.tab}`] = 1;
      loadMemoryPage();
    });
    scopeFilter.addEventListener("change", e => {
      memState.visibility = e.target.value;
      if(typeof pagerState !== "undefined") pagerState[`mem-${memState.tab}`] = 1;
      loadMemoryPage();
    });
    let qTimer = 0;
    document.getElementById("mem-filter-q")?.addEventListener("input", e => {
      memState.q = e.target.value.trim();
      if(typeof pagerState !== "undefined") pagerState[`mem-${memState.tab}`] = 1;
      clearTimeout(qTimer);
      qTimer = setTimeout(loadMemoryPage, 200);
    });
    document.getElementById("mem-profile-close")?.addEventListener("click", closeProfileModal);
    document.getElementById("mem-profile-view")?.addEventListener("scroll", updateProfileScrollBtn, {passive: true});
    document.getElementById("mem-profile-scroll")?.addEventListener("click", () => {
      const c = document.getElementById("mem-profile-view");
      if(c) c.scrollTo({top: c.scrollHeight, behavior: "smooth"});
    });
    document.getElementById("mem-profile-open-finder")?.addEventListener("click", async () => {
      try{
        await api("/api/settings/folders/open", {method:"POST", body:JSON.stringify({path: _profileSourceFile, reveal: true})});
        toast(CHU.daMoTepTrongFinder);
      }catch(e){ toast(CHU.khongMoDuocFinder + e.message, true); }
    });
    document.getElementById("mem-profile-edit-btn")?.addEventListener("click", openProfileEditModal);
    document.getElementById("mem-profile-edit-close")?.addEventListener("click", closeProfileEditModal);
    document.getElementById("mem-profile-text")?.addEventListener("input", () => {
      syncProfileSaveBtn();
      fitProfileEditor();
    });
    document.getElementById("mem-profile-cancel")?.addEventListener("click", () => {
      const ta = document.getElementById("mem-profile-text");
      if(ta) ta.value = _origProfileText;
      closeProfileEditModal();
    });
    document.getElementById("mem-profile-versions-details")?.addEventListener("toggle", e => {
      if(e.currentTarget.open){
        const l = document.getElementById("mem-profile-version-list");
        if(l) l.scrollTop = 0;
      }
    });
    document.getElementById("mem-profile-version-list")?.addEventListener("click", async e => {
      const restore = e.target.closest("[data-version-restore]");
      const compare = e.target.closest("[data-version-compare]");
      const box = document.getElementById("mem-profile-version-diff");
      const cmpBtn = document.querySelector("#mem-profile-version-list [data-version-compare]");
      if(!box) return;
      if(compare && !box.hasAttribute("data-hint")){
        box.setAttribute("data-hint", "1");
        box.textContent = CHU.bamSoSanhVoiBanTruoc;
        compare.setAttribute("aria-expanded", "false");
        return;
      }
      if(restore || compare){
        box.removeAttribute("data-hint");
        if(cmpBtn) cmpBtn.setAttribute("aria-expanded", "true");
      }
      if(restore){
        box.textContent = CHU.dangTaoBanXemTruoc;
        try{
          const d = await api("/api/memory/profile/versions/restore-preview?version_id=" + encodeURIComponent(restore.dataset.versionRestore));
          const summary = [
            tr("XEM TRƯỚC KHÔI PHỤC v", "RESTORE PREVIEW v") + d.version_no,
            "",
            ...(Array.isArray(d.content_diff) && d.content_diff.length ? d.content_diff : [tr("Không có thay đổi nội dung", "No content changes")]),
          ].join("\n");
          box.textContent = summary;
          if(typeof customConfirm === "function"){
            const ok = await customConfirm({
              icon: "undo",
              title: CHU.khoiPhucPhienBanKyNang,
              subtitle: summary + CHU.taoBanLuuHienTaiRoi,
              tone: "neutral",
              confirmLabel: CHU.dongY,
            });
            if(!ok) return;
          }
          const result = await profileAction("/api/memory/profile/versions/restore", {
            method: "POST",
            body: JSON.stringify({version_id: d.version_id, confirm: true, original:_origProfileText}),
          });
          toast(CHU.daKhoiPhucV + result.version_no + CHU.daLuuMocTrangThaiTruoc);
          const ta = document.getElementById("mem-profile-text");
          _origProfileText = result.content || "";
          if(ta) ta.value = _origProfileText;
          syncProfileSaveBtn();
          fitProfileEditor();
          await loadProfileVersions();
          await loadMemoryPage();
        }catch(err){
          box.textContent = err.message;
          toast(CHU.khongKhoiPhucDuoc2 + err.message, true);
        }
        return;
      }
      if(compare){
        box.textContent = CHU.dangSoSanh;
        try{
          const d = await api("/api/memory/profile/versions/compare?a=" + encodeURIComponent(compare.dataset.oldVersion) + "&b=" + encodeURIComponent(compare.dataset.versionCompare));
          box.textContent = (Array.isArray(d.content_diff) && d.content_diff.length ? d.content_diff : [tr("Không có thay đổi nội dung", "No content changes")]).join("\n");
          box.scrollIntoView({block: "nearest", behavior: "smooth"});
        }catch(err){ box.textContent = err.message; }
      }
    });
    document.getElementById("mem-profile-form")?.addEventListener("submit", async e => {
      e.preventDefault();
      const ta = document.getElementById("mem-profile-text");
      if(!ta) return;
      try{
        await profileAction("/api/memory/profile/save", {method:"POST", body:JSON.stringify({content: ta.value, original:_origProfileText})});
        toast(CHU.memDaLuuHoSo);
        closeProfileEditModal();
        await openProfileModal();
        await loadMemoryPage();
      }catch(err){ toast(err.message, true); }
    });
    document.getElementById("mem-mcp-scan")?.addEventListener("click", async () => {
      const btn = document.getElementById("mem-mcp-scan");
      if(btn) btn.disabled = true;
      try{
        await loadMcpClientsPanel();
        const hidden = memState.mcpHidden || [];
        if(hidden.length){
          renderMcpScanBox(hidden);
        }else{
          document.getElementById("mem-mcp-scan-box")?.classList.add("hidden");
          toast(CHU.memMcpKhongConAiThem);
        }
      }finally{
        if(btn) btn.disabled = false;
      }
    });
    document.getElementById("mem-create-btn")?.addEventListener("click", openCreateModal);
    document.getElementById("mem-create-close")?.addEventListener("click", closeCreateModal);
    document.getElementById("mem-create-cancel")?.addEventListener("click", closeCreateModal);
    document.getElementById("mem-create-content")?.addEventListener("input", () => {
      syncCreateActions();
      fitCreateTextarea();
    });
    document.getElementById("mem-create-form")?.addEventListener("submit", async e => {
      e.preventDefault();
      const ta = document.getElementById("mem-create-content");
      const content = ta ? ta.value.trim() : "";
      if(!content) return;
      const type = document.getElementById("mem-create-type")?.value || "so_thich";
      const visibility = document.getElementById("mem-create-vis")?.value || "rieng";
      try{
        await api("/api/memory/create", {
          method: "POST",
          body: JSON.stringify({content, type, visibility}),
        });
        closeCreateModal();
        toast(CHU.memDaThem);
        if(memState.tab !== "chinh_thuc"){
          memState.tab = "chinh_thuc";
          document.querySelectorAll("[data-mem-tab]").forEach(b => {
            const on = b.dataset.memTab === "chinh_thuc";
            b.classList.toggle("active", on);
            b.setAttribute("aria-selected", on ? "true" : "false");
          });
        }
        await loadMemoryPage();
      }catch(err){ toast(err.message, true); }
    });
    document.addEventListener("click", e => {
      if(!e.target.closest(".skill-history-wrap")){
        const hp = document.getElementById("mem-profile-hist-pop");
        const hb = document.getElementById("mem-profile-hist-btn");
        if(hp && !hp.classList.contains("hidden")){
          hp.classList.add("hidden");
          if(hb){
            hb.setAttribute("aria-expanded", "false");
            const c = hb.querySelector(".uni-caret");
            if(c) c.innerHTML = '<svg class="ico"><use href="#i-chevron-down"/></svg>';
          }
        }
      }
    });
    document.addEventListener("keydown", e => {
      if(e.key === "Escape"){
        if(!document.getElementById("mem-create-modal")?.classList.contains("hidden")){
          closeCreateModal();
        }else if(!document.getElementById("mem-profile-edit-modal")?.classList.contains("hidden")){
          closeProfileEditModal();
        }else if(!document.getElementById("mem-profile-modal")?.classList.contains("hidden")){
          closeProfileModal();
        }
      }
    });
  }

  window.scmMemoryLoad = loadMemoryPage;
  window.scmMemoryMcpLoad = loadMcpClientsPanel;
  window.scmMemoryRefresh = syncAndReloadMemory;
  window.scmMemoryBadge = refreshMemoryBadge;
  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    selectMemoryTab(memState.tab);
    const memPage = document.getElementById("memory-page");
    const isMemoryActive = (location.hash || "").replace(/^#/, "").split("?")[0] === "memory"
      || (memPage && !memPage.classList.contains("hidden"));
    if(isMemoryActive){
      loadMemoryPage().then(() => {
        if(memState.settings?.admin && new URLSearchParams(location.search).get("profile") === "1"){
          openProfileModal();
        }
      });
    }else refreshMemoryBadge();
    const mcpPanel = document.getElementById("mem-mcp-panel");
    if(mcpPanel && !mcpPanel.classList.contains("hidden")){
      loadMcpClientsPanel();
    }
  });
})();
