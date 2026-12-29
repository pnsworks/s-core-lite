/* app: Tối ưu tương tác trên điện thoại <= 720px: nền mờ menu trái, kẹp menu xổ trong màn hình, nút Bộ lọc gọn & nhảy nhanh cột Kanban */
(function setupMobileUi() {
  const isMob = () => window.innerWidth <= 720;

  /* 1. Lớp nền mờ cho ngăn kéo thanh bên (#sidebar) trên điện thoại */
  const sidebar = document.getElementById("sidebar");
  if (sidebar) {
    const clearMobCollapsed = () => { if (isMob()) document.documentElement.classList.remove("sidebar-collapsed"); };
    clearMobCollapsed();
    const bd = document.createElement("div");
    bd.id = "scm-mob-backdrop";
    bd.className = "scm-mob-backdrop hidden";
    document.body.appendChild(bd);
    const syncBd = () => { clearMobCollapsed(); bd.classList.toggle("hidden", !(isMob() && sidebar.classList.contains("open"))); };
    bd.addEventListener("click", () => { sidebar.classList.remove("open"); syncBd(); });
    sidebar.addEventListener("click", e => {
      if (isMob() && e.target.closest(".nav-item")) {
        sidebar.classList.remove("open");
        syncBd();
      }
    });
    document.getElementById("sidebar-toggle")?.addEventListener("click", e => {
      if (!isMob()) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      sidebar.classList.remove("open");
      syncBd();
    }, true);
    if (window.MutationObserver) {
      new MutationObserver(syncBd).observe(sidebar, { attributes: true, attributeFilter: ["class"] });
    }
    window.addEventListener("resize", syncBd);
  }

  /* 2. Kẹp mọi menu xổ (.uni-select-pop, .uni-labelmenu-pop) nằm gọn trong chiều ngang màn hình điện thoại */
  function clampPop(pop, anchor) {
    if (!pop || !anchor || !isMob()) return;
    pop.style.left = "0px";
    pop.style.right = "auto";
    pop.style.maxWidth = "calc(100vw - 32px)";
    const ar = anchor.getBoundingClientRect();
    const pw = Math.min(pop.offsetWidth || 240, window.innerWidth - 32);
    let left = 0;
    if (ar.left + pw > window.innerWidth - 16) left = (window.innerWidth - 16) - (ar.left + pw);
    if (ar.left + left < 16) left = 16 - ar.left;
    pop.style.left = Math.round(left) + "px";
  }

  document.querySelector(".top-actions")?.addEventListener("click", e => {
    if (e.target.closest(".uni-select-menu")) return;
    const det = e.target.closest(".theme-control")?.querySelector("details.uni-select-menu");
    if (det) { e.stopPropagation(); det.querySelector("summary")?.click(); }
  });

  document.addEventListener("toggle", e => {
    const det = e.target;
    if (!isMob() || !det?.matches?.("details.uni-labelmenu") || !det.open || det.closest(".theme-control")) return;
    requestAnimationFrame(() => clampPop(det.querySelector(".uni-labelmenu-pop"), det));
  }, true);

  document.addEventListener("click", e => {
    if (!isMob()) return;
    const btn = e.target.closest?.("#tk-tag-wrap .uni-labelbtn, .uni-label-bar .uni-labelbtn");
    if (!btn) return;
    const wrap = btn.parentElement;
    requestAnimationFrame(() => {
      const pop = wrap?.querySelector(".uni-labelmenu-pop:not(.hidden)");
      if (pop) clampPop(pop, wrap);
    });
  });

  /* 3. Tấm trượt Bottom Sheet dùng chung trên điện thoại (<= 720px) */
  let sheetBd = null, sheetEl = null, sheetCloseCb = null;
  function closeMobSheet() {
    if (sheetCloseCb) {
      const cb = sheetCloseCb;
      sheetCloseCb = null;
      try { cb(); } catch {}
    }
    sheetBd?.classList.add("hidden");
    sheetEl?.classList.add("hidden");
    if (sheetEl) {
      const body = sheetEl.querySelector(".scm-sheet-body");
      if (body) body.replaceChildren();
    }
  }
  function openMobSheet(title, buildFn, onClose) {
    closeMobSheet();
    if (!sheetBd) {
      sheetBd = document.createElement("div");
      sheetBd.id = "scm-mob-sheet-bd";
      sheetBd.className = "scm-mob-sheet-bd hidden";
      sheetBd.addEventListener("click", closeMobSheet);
      document.body.appendChild(sheetBd);
    }
    if (!sheetEl) {
      sheetEl = document.createElement("section");
      sheetEl.id = "scm-mob-sheet";
      sheetEl.className = "scm-mob-sheet hidden";
      sheetEl.setAttribute("role", "dialog");
      sheetEl.setAttribute("aria-modal", "true");
      sheetEl.innerHTML = '<div class="scm-sheet-grip"></div><div class="scm-sheet-head"><strong id="scm-sheet-title"></strong><button type="button" class="icon-btn" id="scm-sheet-close" aria-label="' + CHU.mobDong + '"><svg class="ico"><use href="#i-x"/></svg></button></div><div class="scm-sheet-body"></div>';
      document.body.appendChild(sheetEl);
      sheetEl.querySelector("#scm-sheet-close")?.addEventListener("click", closeMobSheet);
      let startY = 0, dy = 0, dragging = false;
      const bodyNode = sheetEl.querySelector(".scm-sheet-body");
      sheetEl.addEventListener("touchstart", e => {
        if (e.touches.length !== 1) return;
        const onHead = e.target.closest(".scm-sheet-grip, .scm-sheet-head");
        if (!onHead && bodyNode && bodyNode.scrollTop > 0) return;
        startY = e.touches[0].clientY;
        dy = 0;
        dragging = true;
      }, { passive: true });
      sheetEl.addEventListener("touchmove", e => {
        if (!dragging || e.touches.length !== 1) return;
        const delta = e.touches[0].clientY - startY;
        if (delta <= 0) { dy = 0; sheetEl.style.transform = ""; return; }
        if (!e.target.closest(".scm-sheet-grip, .scm-sheet-head") && bodyNode && bodyNode.scrollTop > 0) {
          dragging = false; dy = 0; sheetEl.style.transform = ""; return;
        }
        dy = delta;
        sheetEl.style.transition = "none";
        sheetEl.style.transform = "translateY(" + Math.round(dy) + "px)";
      }, { passive: true });
      const endDrag = () => {
        if (!dragging) return;
        dragging = false;
        sheetEl.style.transition = "";
        sheetEl.style.transform = "";
        if (dy > 60) closeMobSheet();
        dy = 0;
      };
      sheetEl.addEventListener("touchend", endDrag, { passive: true });
      sheetEl.addEventListener("touchcancel", endDrag, { passive: true });
    }
    sheetEl.style.transition = "";
    sheetEl.style.transform = "";
    const titleEl = sheetEl.querySelector("#scm-sheet-title");
    if (titleEl) titleEl.textContent = title || "";
    const bodyEl = sheetEl.querySelector(".scm-sheet-body");
    if (bodyEl && typeof buildFn === "function") buildFn(bodyEl);
    sheetCloseCb = typeof onClose === "function" ? onClose : null;
    sheetBd.classList.remove("hidden");
    sheetEl.classList.remove("hidden");
  }
  window.addEventListener("resize", () => { if (!isMob()) closeMobSheet(); });

  function openToolbarFilterSheet(toolbar, ignoreSelector) {
    if (!toolbar) return;
    const moved = [];
    for (const ch of [...toolbar.children]) {
      if (ch.matches(ignoreSelector)) continue;
      moved.push({ el: ch, parent: toolbar });
    }
    if (!moved.length) return;
    openMobSheet(CHU.mobBoLoc, body => {
      const host = document.createElement("div");
      host.className = "scm-sheet-filters";
      moved.forEach(m => host.appendChild(m.el));
      body.appendChild(host);
    }, () => {
      moved.forEach(m => {
        if (m.parent && m.el) m.parent.appendChild(m.el);
      });
      runSafeSync();
    });
  }

  /* 4. Trang Công việc trên điện thoại: đầu trang gọn 2 hàng + Bottom Sheet (Chuyển mục, Lời nhắc AI, Bộ lọc, Chọn thẻ) + 5 viên cột */
  let syncingDom = false;

  function countActiveTaskFilters() {
    const st = window.__TK?.S;
    if (!st) return 0;
    return (st.project ? 1 : 0) + (st.pri ? 1 : 0) + (st.who ? 1 : 0) + (st.catNone ? 1 : 0) + (st.selectedTags ? st.selectedTags.size : 0);
  }

  function readSubviewMeta(btn) {
    const ico = btn.querySelector("use")?.getAttribute("href") || "#i-clipboard";
    const cntEl = btn.querySelector(".tk-subview-count:not(.hidden)");
    const cnt = cntEl ? cntEl.textContent.trim() : "";
    const lblEl = btn.querySelector(".tk-action-label");
    const name = lblEl ? lblEl.textContent.trim() : btn.textContent.trim();
    const active = btn.classList.contains("active") || btn.classList.contains("tk-view-active");
    return { ico, name, cnt, active, btn };
  }

  function openTasksActionsSheet() {
    const st = window.__TK?.S;
    if (st && (st.subview !== "board" || st.view !== "board")) return;
    openMobSheet(CHU.mobTuyChon, body => {
      const aiBtns = [...document.querySelectorAll("#ai-enter .tk-ai-bar-btns > button")];
      if (aiBtns.length) {
        const sec2 = document.createElement("div");
        sec2.className = "scm-sheet-sec";
        sec2.innerHTML = '<div class="scm-sheet-lbl">' + CHU.mobLoiNhacAi + '</div><div class="scm-sheet-list"></div>';
        const list2 = sec2.querySelector(".scm-sheet-list");
        aiBtns.forEach(ab => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "scm-sheet-item";
          const aiKey = ab.dataset.ai || "";
          const ico = aiKey === "edit" ? "#i-sliders" : aiKey === "toggle-tech" ? "#i-file-text" : (ab.querySelector("use")?.getAttribute("href") || "#i-copy");
          b.innerHTML = '<svg class="ico" aria-hidden="true"><use href="' + ico + '"/></svg><span>' + ab.textContent.trim() + "</span>";
          b.addEventListener("click", () => {
            closeMobSheet();
            ab.click();
          });
          list2.appendChild(b);
        });
        body.appendChild(sec2);
      }

      const selBtn = document.querySelector('#tk-board-selbar > [data-tk="board-all"]');
      if (selBtn) {
        const sec3 = document.createElement("div");
        sec3.className = "scm-sheet-sec";
        sec3.innerHTML = '<div class="scm-sheet-lbl">' + CHU.mobChonThe + '</div><div class="scm-sheet-list"></div>';
        const list3 = sec3.querySelector(".scm-sheet-list");
        const b = document.createElement("button");
        b.type = "button";
        b.className = "scm-sheet-item" + (selBtn.classList.contains("is-active") ? " is-active" : "");
        b.innerHTML = '<svg class="ico" aria-hidden="true"><use href="#i-check"/></svg><span>' + selBtn.textContent.trim() + "</span>";
        b.addEventListener("click", () => {
          closeMobSheet();
          selBtn.click();
        });
        list3.appendChild(b);
        body.appendChild(sec3);
      }
    });
  }

  function openTasksViewsSheet() {
    const nav = document.querySelector("#tasks-page .tk-subnav-bar");
    const btns = nav ? [...nav.querySelectorAll(".tk-view-switch > .tk-subview-btn")] : [];
    const metas = btns.map(readSubviewMeta);
    openMobSheet(CHU.mobChuyenMuc, body => {
      const sec1 = document.createElement("div");
      sec1.className = "scm-sheet-sec";
      sec1.innerHTML = '<div class="scm-sheet-list"></div>';
      const list1 = sec1.querySelector(".scm-sheet-list");
      metas.forEach(m => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "scm-sheet-item" + (m.active ? " is-active" : "");
        b.innerHTML = '<svg class="ico" aria-hidden="true"><use href="' + m.ico + '"/></svg><span>' + m.name + "</span>" + (m.cnt ? "<b>" + m.cnt + "</b>" : "");
        b.addEventListener("click", () => {
          closeMobSheet();
          if (!m.active) m.btn.click();
        });
        list1.appendChild(b);
      });
      body.appendChild(sec1);
    });
  }

  function syncTaskFilterBtn() {
    const wrap = document.getElementById("tk-board-wrap");
    const bar = wrap?.querySelector(".tk-filter-bar");
    if (!wrap || !bar) return;
    let btn = document.getElementById("tk-mob-filter-btn");
    if (!btn) {
      btn = document.createElement("button");
      btn.type = "button";
      btn.id = "tk-mob-filter-btn";
      btn.className = "secondary tk-mob-filter-btn";
      btn.addEventListener("click", () => openToolbarFilterSheet(bar, ".searchbox, .tk-mob-filter-btn"));
      const sb = bar.querySelector(".searchbox");
      if (sb) sb.insertAdjacentElement("afterend", btn);
    }
    const n = countActiveTaskFilters();
    const html = '<svg class="ico" aria-hidden="true"><use href="#i-sliders"/></svg> ' + CHU.mobBoLoc + (n > 0 ? " (" + n + ")" : "");
    if (btn._sig !== html) {
      btn._sig = html;
      btn.innerHTML = html;
    }
    btn.classList.toggle("is-active", n > 0);
  }

  function syncTasksSubviewPill() {
    const pageEl = document.getElementById("tasks-page");
    const nav = pageEl?.querySelector(".tk-subnav-bar");
    if (!pageEl || !nav) return;
    let row = document.getElementById("tk-mob-nav-row");
    if (!row) {
      row = document.createElement("div");
      row.id = "tk-mob-nav-row";
      row.className = "tk-mob-nav-row";
      nav.insertAdjacentElement("afterend", row);
    }
    let pill = document.getElementById("tk-mob-subview-pill");
    if (!pill) {
      pill = document.createElement("button");
      pill.type = "button";
      pill.id = "tk-mob-subview-pill";
      pill.className = "tk-mob-subview-pill";
      pill.addEventListener("click", openTasksViewsSheet);
      row.appendChild(pill);
    }
    let more = document.getElementById("tk-mob-more-btn");
    if (!more) {
      more = document.createElement("button");
      more.type = "button";
      more.id = "tk-mob-more-btn";
      more.className = "secondary tk-mob-more-btn";
      more.setAttribute("aria-label", CHU.mobTuyChon);
      more.innerHTML = '<svg class="ico" aria-hidden="true"><use href="#i-more"/></svg>';
      more.addEventListener("click", openTasksActionsSheet);
      row.appendChild(more);
    }
    const st = window.__TK?.S;
    const isKanban = !st || (st.subview === "board" && st.view === "board");
    more.classList.toggle("hidden", !isKanban);
    const btns = [...nav.querySelectorAll(".tk-view-switch > .tk-subview-btn")];
    const metas = btns.map(readSubviewMeta);
    const cur = metas.find(m => m.active) || metas[0];
    const html = '<svg class="ico" aria-hidden="true"><use href="' + cur.ico + '"/></svg><span>' + cur.name + "</span>" + (cur.cnt ? "<b>" + cur.cnt + "</b>" : "") + '<span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span>';
    if (pill._sig !== html) { pill._sig = html; pill.innerHTML = html; }
  }

  function syncListFilterBtns() {
    const configs = [
      { pageId: "shared-data-page", btnId: "shared-mob-filter-btn", countFn: tb => {
        let c = 0;
        if (document.getElementById("shared-cat")?.value && document.getElementById("shared-cat").value !== "all") c++;
        if (document.getElementById("shared-when")?.value && document.getElementById("shared-when").value !== "any") c++;
        c += tb.querySelectorAll(".uni-labelbtn.on, .btn-filter-new.on").length;
        return c;
      }},
      { pageId: "list-page", btnId: "list-mob-filter-btn", countFn: tb => {
        let c = 0;
        const tk = document.getElementById("tool-kind");
        const ts = document.getElementById("tool-state");
        const lw = document.getElementById("list-when");
        if (tk && !tk.classList.contains("hidden") && tk.value && tk.value !== "all") c++;
        if (ts && !ts.classList.contains("hidden") && ts.value && ts.value !== "all") c++;
        if (lw && !lw.classList.contains("hidden") && lw.value && lw.value !== "any") c++;
        c += tb.querySelectorAll(".uni-labelbtn.on, .btn-filter-new.on").length;
        return c;
      }}
    ];
    for (const cfg of configs) {
      const pg = document.getElementById(cfg.pageId);
      const tb = pg?.querySelector(".toolbar");
      if (!pg || !tb) continue;
      let btn = document.getElementById(cfg.btnId);
      if (!btn) {
        btn = document.createElement("button");
        btn.type = "button";
        btn.id = cfg.btnId;
        btn.className = "secondary lib-mob-filter-btn";
        btn.addEventListener("click", () => openToolbarFilterSheet(tb, ".searchbox, .lib-mob-filter-btn"));
        const sb = tb.querySelector(".searchbox");
        if (sb) sb.insertAdjacentElement("afterend", btn);
      }
      const n = cfg.countFn(tb);
      const html = '<svg class="ico" aria-hidden="true"><use href="#i-sliders"/></svg> ' + CHU.mobBoLoc + (n > 0 ? " (" + n + ")" : "");
      if (btn._sig !== html) { btn._sig = html; btn.innerHTML = html; }
      btn.classList.toggle("is-active", n > 0);
    }
  }

  let lastActiveMobCol = "";
  let mobBoardSettleTimer = 0;
  let boardTouching = false;
  let boardScrolling = false;

  function colSnapLeft(board, cols, c) {
    if (!board || !c) return 0;
    const maxScroll = Math.max(0, board.scrollWidth - board.clientWidth);
    if (cols && cols.length && c === cols[0]) return 0;
    if (cols && cols.length && c === cols[cols.length - 1]) return maxScroll;
    const baseLeft = cols && cols[0] ? cols[0].offsetLeft : 0;
    const padLeft = parseFloat(getComputedStyle(board).paddingLeft) || 0;
    const colStart = c.offsetLeft - baseLeft + padLeft;
    const centered = colStart + c.offsetWidth * 0.5 - board.clientWidth * 0.5;
    return Math.max(0, Math.min(maxScroll, Math.round(centered)));
  }

  function getMobBoardCols(board) {
    const cols = [...board.querySelectorAll(".tk-col[data-status]")];
    if (!cols.length) return { cols, best: null };
    const baseLeft = cols[0].offsetLeft;
    const padLeft = parseFloat(getComputedStyle(board).paddingLeft) || 0;
    const viewCenter = board.scrollLeft + board.clientWidth * 0.5;
    let best = cols[0];
    let bestDist = Infinity;
    for (const c of cols) {
      const colCenter = (c.offsetLeft - baseLeft + padLeft) + c.offsetWidth * 0.5;
      const dist = Math.abs(colCenter - viewCenter);
      if (dist < bestDist) {
        bestDist = dist;
        best = c;
      }
    }
    return { cols, best };
  }

  function syncMobColsStuck() {
    const strip = document.getElementById("tk-mob-cols");
    const sc = document.querySelector(".content");
    if (!strip || strip.classList.contains("hidden") || !isMob() || !sc) {
      strip?.classList.remove("is-stuck");
      return;
    }
    const scTop = sc.getBoundingClientRect().top;
    const stTop = strip.getBoundingClientRect().top;
    strip.classList.toggle("is-stuck", sc.scrollTop > 4 && stTop <= scTop + 2);
  }

  function clampContentScrollForColSwitch(board) {
    const sc = document.querySelector(".content");
    const strip = document.getElementById("tk-mob-cols");
    if (!sc || !board) return;
    const stickyH = strip && !strip.classList.contains("hidden") ? strip.offsetHeight : 0;
    const boardTopInSc = board.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop;
    const anchorTop = Math.max(0, Math.round(boardTopInSc - stickyH - 8));
    if (sc.scrollTop > anchorTop) sc.scrollTop = anchorTop;
  }

  function syncMobBoardHeight(force) {
    const board = document.getElementById("tk-board");
    if (!board) return;
    if (!isMob() || window.__TK?.S?.view !== "board" || board.offsetParent === null) {
      board.querySelectorAll(".tk-col").forEach(c => {
        if (c.style.maxHeight) c.style.maxHeight = "";
      });
      syncMobColsStuck();
      return;
    }
    if (!force && (boardTouching || boardScrolling)) return;
    const { cols, best } = getMobBoardCols(board);
    if (!best) return;
    const bestLeft = colSnapLeft(board, cols, best);
    if (!force && Math.abs(board.scrollLeft - bestLeft) > 3) return;
    if (best.style.maxHeight) best.style.maxHeight = "";
    const activeH = best.offsetHeight;
    if (activeH <= 0) return;
    const sc = document.querySelector(".content");
    let minFitH = 0;
    let boardTopInSc = 0;
    if (sc) {
      boardTopInSc = board.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop;
      minFitH = Math.max(0, Math.floor(sc.clientHeight - boardTopInSc - 16));
    }
    const capPx = Math.max(activeH, minFitH);
    const cur = best.dataset.status || "";
    if (sc && lastActiveMobCol && lastActiveMobCol !== cur) {
      const maxValidScroll = Math.max(0, Math.ceil(boardTopInSc + capPx + 16 - sc.clientHeight));
      if (sc.scrollTop > maxValidScroll) {
        clampContentScrollForColSwitch(board);
      }
    }
    lastActiveMobCol = cur;
    const capH = capPx + "px";
    for (const c of cols) {
      if (c === best) continue;
      if (c.style.maxHeight !== capH) c.style.maxHeight = capH;
    }
    syncMobColsStuck();
  }
  window.scmSyncMobBoardHeight = syncMobBoardHeight;

  function highlightActiveCol(board, strip) {
    const { best } = getMobBoardCols(board);
    if (!best) return;
    const cur = best.dataset.status;
    strip.querySelectorAll(".tk-mob-col-btn").forEach(b => {
      b.classList.toggle("active", b.dataset.mobCol === cur);
    });
  }

  function finishMobBoardScroll() {
    clearTimeout(mobBoardSettleTimer);
    if (boardTouching) return;
    boardScrolling = false;
    syncMobBoardHeight();
  }

  function syncMobColStrip() {
    const wrap = document.getElementById("tk-board-wrap");
    const board = document.getElementById("tk-board");
    if (!wrap || !board) return;
    let strip = document.getElementById("tk-mob-cols");
    const cols = [...board.querySelectorAll(".tk-col[data-status]")];
    if (!cols.length || window.__TK?.S?.view !== "board") {
      if (strip && !strip.classList.contains("hidden")) strip.classList.add("hidden");
      syncMobBoardHeight(true);
      return;
    }
    if (!strip) {
      strip = document.createElement("div");
      strip.id = "tk-mob-cols";
      strip.className = "tk-mob-cols";
      board.insertAdjacentElement("beforebegin", strip);
      strip.addEventListener("click", e => {
        const b = e.target.closest("[data-mob-col]");
        if (!b) return;
        const curCols = [...board.querySelectorAll(".tk-col[data-status]")];
        const target = board.querySelector('.tk-col[data-status="' + b.dataset.mobCol + '"]');
        if (!target) return;
        const destLeft = colSnapLeft(board, curCols, target);
        if (target.style.maxHeight) target.style.maxHeight = "";
        if (lastActiveMobCol && lastActiveMobCol !== b.dataset.mobCol) {
          clampContentScrollForColSwitch(board);
        }
        if (Math.abs(board.scrollLeft - destLeft) <= 2) {
          boardScrolling = false;
          syncMobBoardHeight(true);
          return;
        }
        boardScrolling = true;
        clearTimeout(mobBoardSettleTimer);
        mobBoardSettleTimer = setTimeout(finishMobBoardScroll, 420);
        board.scrollTo({ left: destLeft, behavior: "smooth" });
      });
      board.addEventListener("touchstart", () => {
        boardTouching = true;
        clearTimeout(mobBoardSettleTimer);
      }, { passive: true });
      const onTouchDone = () => {
        boardTouching = false;
        clearTimeout(mobBoardSettleTimer);
        mobBoardSettleTimer = setTimeout(finishMobBoardScroll, 380);
      };
      board.addEventListener("touchend", onTouchDone, { passive: true });
      board.addEventListener("touchcancel", onTouchDone, { passive: true });
      board.addEventListener("scrollend", () => {
        if (!isMob()) return;
        finishMobBoardScroll();
      }, { passive: true });
      let raf = 0;
      board.addEventListener("scroll", () => {
        if (!isMob()) return;
        boardScrolling = true;
        if (!raf) {
          raf = requestAnimationFrame(() => {
            raf = 0;
            highlightActiveCol(board, strip);
          });
        }
        clearTimeout(mobBoardSettleTimer);
        if (!boardTouching) {
          mobBoardSettleTimer = setTimeout(finishMobBoardScroll, 380);
        }
      }, { passive: true });
    }
    if (strip.classList.contains("hidden")) strip.classList.remove("hidden");
    const html = cols.map(col => {
      const st = col.dataset.status || "";
      const name = col.querySelector(".tk-col-head strong")?.textContent || st;
      const cnt = col.querySelector(".tk-col-head .tk-count")?.textContent || "0";
      return '<button type="button" class="tk-mob-col-btn" data-mob-col="' + st + '"><i></i><span>' + name + "</span><b>" + cnt + "</b></button>";
    }).join("");
    if (strip._sig !== html) {
      strip._sig = html;
      strip.innerHTML = html;
    }
    highlightActiveCol(board, strip);
    syncMobBoardHeight();
  }

  const contentEl = document.querySelector(".content");
  if (contentEl) {
    let scRaf = 0;
    contentEl.addEventListener("scroll", () => {
      if (scRaf || !isMob()) return;
      scRaf = requestAnimationFrame(() => { scRaf = 0; syncMobColsStuck(); });
    }, { passive: true });
  }
  window.addEventListener("resize", () => syncMobBoardHeight(true));
  document.addEventListener("toggle", e => {
    if (isMob() && e.target?.closest?.("#tk-board")) requestAnimationFrame(() => syncMobBoardHeight(true));
  }, true);

  function runSafeSync() {
    if (syncingDom) return;
    syncingDom = true;
    try {
      syncTaskFilterBtn();
      syncTasksSubviewPill();
      syncMobColStrip();
      syncListFilterBtns();
    } finally {
      syncingDom = false;
    }
  }

  const mainEl = document.querySelector(".main") || document.body;
  if (mainEl && window.MutationObserver) {
    let sched = 0;
    new MutationObserver(muts => {
      if (syncingDom) return;
      if (muts.every(m => (m.type === "attributes" && (m.target === contentEl || m.target.id === "tk-board" || m.target.classList?.contains("tk-col-cards"))) || m.target.closest?.("#tk-mob-cols, #tk-mob-filter-btn, #tk-mob-more-btn, #tk-mob-subview-pill, #shared-mob-filter-btn, #list-mob-filter-btn, #scm-mob-sheet"))) return;
      if (!sched) sched = requestAnimationFrame(() => { sched = 0; runSafeSync(); });
    }).observe(mainEl, { childList: true, subtree: true, attributes: true, attributeFilter: ["class"] });
    runSafeSync();
  }
})();
