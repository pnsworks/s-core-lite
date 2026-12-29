/* app: Liên kết hai chiều giữa các tệp (tách từ app.js). Các tệp app.*.js dùng chung biến cấp ngoài, nạp theo thứ tự trong index.html */
/* Giao diện liên kết hai chiều giữa các tệp */
/* danh sách dài chỉ hiện n mục đầu, phần còn lại gom vào mục Xem thêm N tệp (không dùng cuộn lồng trong cuộn) */
/* hiện đủ danh sách, danh sách dài thì cuộn trong khung (CSS), không còn nút Xem thêm */
function splitMore(arr, render) {
  return arr.map(render).join('');
}
function buildSkillLinksHtml(itemId, d, sugData) {
  const dedupeLinks = (list) => {
    const seen = new Set();
    return (list || []).filter(it => {
      if (!it || !it.id || seen.has(it.id)) return false;
      seen.add(it.id);
      return true;
    });
  };
  const outgoing = dedupeLinks(d && d.outgoing);
  const incoming = dedupeLinks(d && d.incoming);
  const suggestions = (sugData && sugData.suggestions) || [];
  const hasAny = outgoing.length > 0 || incoming.length > 0;

  let html = `
      <div class="skill-links-header">
        <div class="skill-links-title">
          <strong>${CHU.tepLienQuan}</strong>
          ${hasAny ? `<span class="skill-links-badge">${outgoing.length + incoming.length}</span>` : ''}
        </div>
        <div class="skill-links-actions">
          <button type="button" class="mini-btn skill-links-fold-btn" id="skill-links-fold" aria-expanded="true" aria-controls="skill-view-links-box">${CHU.lienKetAn}<span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span></button>
          <button type="button" class="mini-btn skill-links-add-btn" id="skill-link-toggle-add" aria-expanded="false">${CHU.themLienKet}</button>
        </div>
      </div>
      <div id="skill-link-add-form" class="skill-link-add-form hidden">
        <div class="skill-link-add-row">
          <input type="text" id="skill-link-search-input" placeholder="${CHU.goTenTepDeTimKiem}" autocomplete="off" />
        </div>
        <div id="skill-link-search-results" class="skill-link-search-results hidden"></div>
      </div>
    `;

  if (!hasAny) {
    html += `
        <div class="skill-links-empty">
          <p class="helper">${CHU.chuaCoLienKetVoiTep} <em>${CHU.themLienKet}</em> ${CHU.deNoiCacTepLienQuan}</p>
        </div>
      `;
  } else {
    html += `<div class="skill-links-grid">`;
    html += `
        <div class="skill-links-col">
          <div class="skill-links-col-head"><span>${CHU.lienKetToi}</span> <span class="skill-links-badge">${outgoing.length}</span></div>
          <div class="skill-links-list">
            ${outgoing.length ? splitMore(outgoing, item => `
              <div class="skill-link-item">
                <div class="skill-link-info" data-view-id="${esc(item.id)}">
                  <div class="skill-link-name">
                    <span class="skill-link-bullet">→</span>
                    <strong>${esc(item.name)}</strong>
                  </div>
                  ${item.description ? `<div class="skill-link-desc">${esc(item.description)}</div>` : ''}
                </div>
                <button type="button" class="mini-btn skill-link-del-btn" data-unlink-src="${esc(itemId)}" data-unlink-tgt="${esc(item.id)}" data-unlink-name="${esc(item.name)}">Gỡ liên kết</button>
              </div>
            `, 5) : ('<small class="helper skill-link-none">' + CHU.chuaLienKetToiTepNao + '</small>')}
          </div>
        </div>
      `;
    html += `
        <div class="skill-links-col">
          <div class="skill-links-col-head"><span>${CHU.duocLienKetBoi}</span> <span class="skill-links-badge">${incoming.length}</span></div>
          <div class="skill-links-list">
            ${incoming.length ? splitMore(incoming, item => `
              <div class="skill-link-item">
                <div class="skill-link-info" data-view-id="${esc(item.id)}">
                  <div class="skill-link-name">
                    <span class="skill-link-bullet">←</span>
                    <strong>${esc(item.name)}</strong>
                  </div>
                  ${item.description ? `<div class="skill-link-desc">${esc(item.description)}</div>` : ''}
                </div>
                <button type="button" class="mini-btn skill-link-del-btn" data-unlink-src="${esc(item.id)}" data-unlink-tgt="${esc(itemId)}" data-unlink-name="${esc(item.name)}">Gỡ liên kết</button>
              </div>
            `, 5) : ('<small class="helper skill-link-none">' + CHU.chuaDuocTepNaoLienKet + '</small>')}
          </div>
        </div>
      `;
    html += `</div>`;
  }

  html += `
      <div class="skill-suggested-section" id="skill-suggested-section">
        <div class="skill-suggested-head">
          <div class="skill-suggested-title-row">
            <strong>${CHU.tepCoTheLienQuan}</strong>
            ${suggestions.length ? `<span class="skill-links-badge">${suggestions.length}</span>` : ''}
          </div>
          <small class="helper">${CHU.goiYTuNhanChungVa}</small>
        </div>
        ${suggestions.length ? `
          <div class="skill-suggested-list">
            ${splitMore(suggestions, sug => `
              <div class="skill-suggested-item" data-sug-id="${esc(sug.id)}">
                <div class="skill-suggested-info" data-view-id="${esc(sug.id)}">
                  <div class="skill-suggested-name-row">
                    <strong class="skill-suggested-name">${esc(sug.name)}</strong>
                  </div>
                  ${sug.reasons && sug.reasons.length ? `
                    <div class="skill-suggested-reasons">
                      ${sug.reasons.map(r => `<span class="skill-suggested-reason-pill">${esc(r)}</span>`).join('')}
                    </div>
                  ` : ''}
                  ${sug.description ? `<div class="skill-link-desc">${esc(sug.description)}</div>` : ''}
                </div>
                <div class="skill-suggested-actions">
                  <button type="button" class="mini-btn skill-sug-link-btn" data-sug-link="${esc(sug.id)}" data-sug-name="${esc(sug.name)}">Liên kết</button>
                  <button type="button" class="mini-btn skill-sug-dismiss-btn" data-sug-dismiss="${esc(sug.id)}" data-sug-name="${esc(sug.name)}">Bỏ qua</button>
                </div>
              </div>
            `, 6)}
          </div>
        ` : ('<div class="skill-suggested-empty"><small class="helper">' + CHU.khongCoGoiYNaoPhu + '</small></div>')}
      </div>
    `;
  return html;
}

async function renderSkillLinks(itemId) {
  const box = document.getElementById("skill-view-links-box");
  if (!box) return;
  const cDoc = window.scmSwr?.get("doc_active");
  const hasCached = Boolean(cDoc && cDoc.id === itemId && cDoc.links);
  if (hasCached) {
    const html0 = buildSkillLinksHtml(itemId, cDoc.links.d, cDoc.links.sugData);
    box.innerHTML = html0;
    box._awmHtml = html0;
    setupSkillLinksEvents(itemId, box);
  } else {
    box.innerHTML = ('<div class="skill-links-loading"><small class="helper">' + CHU.dangTaiLienKet + '</small></div>');
  }
  try {
    const req = Promise.all([
      api("/api/items/" + encodeURIComponent(itemId) + "/links"),
      api("/api/items/" + encodeURIComponent(itemId) + "/suggested-links").catch(() => ({ suggestions: [] }))
    ]);
    const [d, sugData] = await (window.scmTopProgress?.wrap(req) || req);
    const curBox = document.getElementById("skill-view-links-box");
    const vm = document.getElementById("skill-view-modal");
    if (!curBox || !vm || vm.dataset.docId !== itemId) return;
    const html = buildSkillLinksHtml(itemId, d, sugData);
    const curDoc = window.scmSwr?.get("doc_active");
    if (curDoc && curDoc.id === itemId) {
      curDoc.links = { d, sugData };
      window.scmSwr?.set("doc_active", curDoc);
    }
    if (!window.scmSwr?.sameDom(curBox, html)) {
      curBox.innerHTML = html;
      setupSkillLinksEvents(itemId, curBox);
    }
    window.scmSnap?.schedule();
  } catch (err) {
    if (!hasCached) {
      box.innerHTML = ('<div class="skill-links-error"><small class="helper">' + CHU.khongTaiDuocLienKet + ' ') + esc(err.message) + '</small></div>';
    }
  }
}

function setupSkillLinksEvents(itemId, box) {
  const toggleBtn = box.querySelector("#skill-link-toggle-add");
  const addForm = box.querySelector("#skill-link-add-form");
  const searchInput = box.querySelector("#skill-link-search-input");
  const resultsBox = box.querySelector("#skill-link-search-results");

  /* nút ẩn hiện cả khối Tệp liên quan và Tệp có thể liên quan, theo chuẩn khối xổ (chữ + mũi tên xoay 180 độ khi mở); nhớ lựa chọn trong trình duyệt */
  const foldBtn = box.querySelector("#skill-links-fold");
  const FOLD_KEY = "scm-skill-links-collapsed";
  const applyFold = (collapsed) => {
    box.classList.toggle("is-collapsed", collapsed);
    if (collapsed && addForm && !addForm.classList.contains("hidden")) {      // ẩn khối thì đóng luôn ô thêm liên kết đang mở
      addForm.classList.add("hidden");
      if (toggleBtn) { toggleBtn.textContent = CHU.themLienKet; toggleBtn.setAttribute("aria-expanded", "false"); }
    }
    if (foldBtn) {
      foldBtn.setAttribute("aria-expanded", collapsed ? "false" : "true");
      foldBtn.firstChild.nodeValue = collapsed ? CHU.lienKetXem : CHU.lienKetAn;
    }
  };
  let daAn = false;
  try { daAn = localStorage.getItem(FOLD_KEY) === "1"; } catch (e) { /* trình duyệt chặn lưu thì mặc định mở */ }
  applyFold(daAn);
  if (foldBtn) {
    foldBtn.addEventListener("click", () => {
      const next = !box.classList.contains("is-collapsed");
      applyFold(next);
      try { localStorage.setItem(FOLD_KEY, next ? "1" : "0"); } catch (e) { /* bỏ qua */ }
      if (!next) {
        /* vừa mở: nội dung mở ra phía dưới tiêu đề nên dễ nằm dưới mép khung; cuộn tiêu đề lên gần mép trên để thấy hết phần vừa mở (chỉ khi bị khuất) */
        requestAnimationFrame(() => {
          const sc = box.closest(".skill-view-content") || box.parentElement;
          if (!sc) return;
          const br = box.getBoundingClientRect(), cr = sc.getBoundingClientRect();
          if (br.bottom <= cr.bottom) return;
          const giam = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
          sc.scrollTo({ top: sc.scrollTop + (br.top - cr.top) - 12, behavior: giam ? "auto" : "smooth" });
        });
      }
    });
  }

  if (toggleBtn && addForm) {
    toggleBtn.addEventListener("click", () => {
      const opening = addForm.classList.contains("hidden");
      addForm.classList.toggle("hidden", !opening);
      toggleBtn.textContent = opening ? CHU.huy : CHU.themLienKet;
      toggleBtn.setAttribute("aria-expanded", opening ? "true" : "false");
      if (opening && searchInput) {
        searchInput.value = "";
        searchInput.focus();
        renderLinkSearchResults(itemId, "", resultsBox);
      }
    });
  }

  if (searchInput && resultsBox) {
    searchInput.addEventListener("input", (e) => {
      renderLinkSearchResults(itemId, e.target.value.trim(), resultsBox);
    });
  }

  box.querySelectorAll("[data-view-id]").forEach(el => {
    el.addEventListener("click", (e) => {
      const targetId = el.dataset.viewId;
      if (targetId) {
        handleAction("skill-view", targetId);
      }
    });
  });

  box.querySelectorAll("[data-unlink-src]").forEach(btn => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const src = btn.dataset.unlinkSrc;
      const tgt = btn.dataset.unlinkTgt;
      const name = btn.dataset.unlinkName;
      const confirmed = await customConfirm({
        icon: "unlink",
        title: CHU.xacNhanViecGoLienKet,
        subtitle: CHU.tep7 + name.replace(/\.+$/, "") + CHU.seKhongConLienKetVoi,
        tone: "neutral",
        confirmLabel: CHU.dongY
      });
      if (!confirmed) return;
      try {
        await api("/api/item-links", {
          method: "DELETE",
          body: JSON.stringify({ source_id: src, target_id: tgt })
        });
        toast(`${CHU.daGoLienKetVoi}${name}"`);
        await renderSkillLinks(itemId);
      } catch (err) {
        toast(CHU.khongGoDuocLienKet + err.message, true);
      }
    });
  });

  // Sự kiện nút Liên kết cho gợi ý
  box.querySelectorAll("[data-sug-link]").forEach(btn => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const targetId = btn.dataset.sugLink;
      const targetName = btn.dataset.sugName;
      try {
        btn.disabled = true;
        btn.textContent = CHU.dangNoi;
        await api("/api/item-links", {
          method: "POST",
          body: JSON.stringify({ source_id: itemId, target_id: targetId, relation: "related" })
        });
        toast(`${CHU.daLienKetVoi}${targetName}"`);
        await renderSkillLinks(itemId);
      } catch (err) {
        toast(CHU.khongLienKetDuoc + err.message, true);
        btn.disabled = false;
        btn.textContent = CHU.lienKet;
      }
    });
  });

  // Sự kiện nút Bỏ qua gợi ý
  box.querySelectorAll("[data-sug-dismiss]").forEach(btn => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const targetId = btn.dataset.sugDismiss;
      const targetName = btn.dataset.sugName;
      try {
        btn.disabled = true;
        await api("/api/items/" + encodeURIComponent(itemId) + "/dismiss-suggestion", {
          method: "POST",
          body: JSON.stringify({ dismissed_id: targetId })
        });
        toast(`${CHU.daBoQuaGoiY}${targetName}"`);
        await renderSkillLinks(itemId);
      } catch (err) {
        toast(CHU.khongBoQuaDuoc + err.message, true);
        btn.disabled = false;
      }
    });
  });
}

function renderLinkSearchResults(itemId, query, resultsBox) {
  if (!resultsBox) return;
  const q = (query || "").toLowerCase();
  const candidates = (state.items || []).filter(x => x.type === "Skill" && x.id !== itemId && x.status === "active");
  const matched = candidates.filter(x => !q || (x.name || "").toLowerCase().includes(q)).slice(0, 8);
  if (!matched.length) {
    resultsBox.innerHTML = ('<div style="padding: 10px; color: var(--muted); font-size: 13px;">' + CHU.khongTimThayTepNaoPhu + '</div>');
    resultsBox.classList.remove("hidden");
    return;
  }
  resultsBox.innerHTML = matched.map(m => `
    <div class="skill-link-search-item">
      <div class="skill-link-search-info" data-view-id="${esc(m.id)}" title="${esc(m.name)}">
        <strong>${esc(m.name)}</strong>
        ${m.description ? `<div class="skill-link-desc">${esc(m.description)}</div>` : ''}
      </div>
      <button type="button" class="mini-btn skill-sug-link-btn" data-link-target="${esc(m.id)}" data-link-name="${esc(m.name)}">${CHU.lienKet}</button>
    </div>
  `).join("");
  resultsBox.classList.remove("hidden");

  resultsBox.querySelectorAll("[data-view-id]").forEach(el => {
    el.addEventListener("click", (e) => {
      e.stopPropagation();
      const targetId = el.dataset.viewId;
      if (targetId && typeof openSkillViewer === "function") openSkillViewer(targetId);
    });
  });

  resultsBox.querySelectorAll("[data-link-target]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const targetId = btn.dataset.linkTarget;
      const targetName = btn.dataset.linkName;
      try {
        btn.disabled = true;
        btn.textContent = CHU.dangNoi;
        await api("/api/item-links", {
          method: "POST",
          body: JSON.stringify({ source_id: itemId, target_id: targetId, relation: "related" })
        });
        toast(`${CHU.daNoiToiTep}${targetName}"`);
        await renderSkillLinks(itemId);
      } catch (err) {
        toast(CHU.khongNoiDuoc + err.message, true);
        btn.disabled = false;
        btn.textContent = CHU.lienKet;
      }
    });
  });
}
