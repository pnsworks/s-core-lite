/* app: Thanh bên, nhập Markdown, thư mục nguồn, cuộn, địa chỉ tab (tách từ app.js). Các tệp app.*.js dùng chung biến cấp ngoài, nạp theo thứ tự trong index.html */
/* Ẩn/hiện thu gọn thanh bên (Home Assistant style) */
(function setupSidebarToggle(){
  const toggleBtn=document.getElementById("sidebar-toggle");
  function syncToggleState(){
    if(!toggleBtn)return;
    const isCol=document.documentElement.classList.contains("sidebar-collapsed");
    toggleBtn.setAttribute("aria-expanded",String(!isCol));
    toggleBtn.setAttribute("aria-label",isCol?CHU.moRongThanhBen:CHU.thuGonThanhBen);
    toggleBtn.removeAttribute("title");
  }
  /* Rê chuột vào thanh bên đang thu gọn: mở rộng tạm đè lên nội dung; rê ra: thu lại (như Gmail) */
  const rootEl=document.documentElement;
  let peekIn=null,peekOut=null,peeking=false;
  function peekOn(){
    if(peeking||window.innerWidth<1101||!rootEl.classList.contains("sidebar-collapsed"))return;
    peeking=true;rootEl.classList.remove("sidebar-collapsed");rootEl.classList.add("sidebar-peek");
  }
  function peekOff(){
    if(!peeking)return;
    peeking=false;rootEl.classList.remove("sidebar-peek");rootEl.classList.add("sidebar-collapsed");
  }
  const sideEl=document.querySelector(".sidebar");
  if(sideEl){
    /* mở khi chuột đi vào vùng các mục (kể cả khi vừa bấm nút 3 gạch rồi rê xuống), không mở khi chỉ đứng trên nút 3 gạch */
    sideEl.addEventListener("mouseover",e=>{
      clearTimeout(peekOut);
      if(peeking||peekIn)return;
      if(!e.target.closest(".sidebar>nav,.sidebar-bottom"))return;
      peekIn=setTimeout(()=>{peekIn=null;peekOn();},120);
    });
    sideEl.addEventListener("mouseleave",()=>{clearTimeout(peekIn);peekIn=null;peekOut=setTimeout(peekOff,200);});
  }
  function toggleSidebar(){
    if(peeking){clearTimeout(peekOut);peeking=false;rootEl.classList.remove("sidebar-peek");rootEl.classList.remove("sidebar-collapsed");try{localStorage.setItem(BRAND.KEY.SIDEBAR_COLLAPSED,"false");}catch(e){}syncToggleState();window.updateLayoutMeasurements?.();return;}
    const isCol=document.documentElement.classList.toggle("sidebar-collapsed");
    try{localStorage.setItem(BRAND.KEY.SIDEBAR_COLLAPSED,isCol?"true":"false");}catch(e){}
    syncToggleState();
    window.updateLayoutMeasurements?.();
  }
  if(toggleBtn){syncToggleState();toggleBtn.addEventListener("click",toggleSidebar);}
  /* Gợi ý nổi của nút 3 gạch theo số đo Gmail: hiện sau 500ms, nằm dưới nút 4px, lệch trái 4px */
  if(toggleBtn){
    let tipEl=null,tipTimer=null;
    const hideTip=()=>{clearTimeout(tipTimer);tipTimer=null;if(tipEl){tipEl.remove();tipEl=null;}};
    toggleBtn.addEventListener("mouseenter",()=>{
      clearTimeout(tipTimer);
      tipTimer=setTimeout(()=>{
        const r=toggleBtn.getBoundingClientRect();
        tipEl=document.createElement("div");tipEl.className="gm-tip";tipEl.setAttribute("role","tooltip");
        tipEl.textContent=CHU.trinhDonChinh;
        document.body.appendChild(tipEl);
        tipEl.style.left=Math.max(4,r.left-4)+"px";tipEl.style.top=(r.bottom+4)+"px";
      },500);
    });
    toggleBtn.addEventListener("mouseleave",hideTip);
    toggleBtn.addEventListener("click",hideTip);
  }
  /* gợi ý nhanh dùng chung (cùng kiểu và độ trễ 500ms như nút 3 gạch): đặt data-tip="..." lên phần tử bất kỳ.
 phần tử có thuộc tính title cũng dùng ô này thay ô gốc của trình duyệt: lúc rê vào tạm chuyển title sang data-gm-title (để trình duyệt không vẽ ô gốc), trả lại khi rời đi hoặc bấm. */
  (function(){
    let el=null,timer=null,cur=null;
    const restore=()=>{if(cur&&cur.hasAttribute&&cur.hasAttribute("data-gm-title")){cur.setAttribute("title",cur.getAttribute("data-gm-title"));cur.removeAttribute("data-gm-title");}};
    const hide=()=>{clearTimeout(timer);timer=null;restore();cur=null;if(el){el.remove();el=null;}};
    document.addEventListener("mouseover",e=>{
      const t=e.target.closest&&e.target.closest("[data-tip],[data-gm-title],[title]:not([title=''])");
      if(t===cur)return;
      hide();if(!t||t.closest(".gm-tip"))return;cur=t;
      if(!t.hasAttribute("data-tip")&&!t.hasAttribute("data-gm-title")){t.setAttribute("data-gm-title",t.getAttribute("title"));t.removeAttribute("title");}
      timer=setTimeout(()=>{
        const txt=t.getAttribute("data-tip")||t.getAttribute("data-gm-title")||"";if(!txt)return;
        const r=t.getBoundingClientRect();
        el=document.createElement("div");el.className="gm-tip gm-tip-wrap";el.setAttribute("role","tooltip");el.textContent=txt;
        document.body.appendChild(el);
        const w=el.offsetWidth,h=el.offsetHeight;el.style.left=Math.max(4,Math.min(r.left-4,window.innerWidth-w-8))+"px";
        let top=r.top-h-6;if(top<4)top=Math.min(window.innerHeight-h-4,r.bottom+6);el.style.top=Math.max(4,top)+"px";
      },500);
    });
    document.addEventListener("mouseleave",hide,true);document.addEventListener("click",hide,true);document.addEventListener("scroll",hide,true);
    window.addEventListener("blur",hide);
  })();
  document.addEventListener("keydown",e=>{
    if((e.ctrlKey||e.metaKey)&&(e.key==="b"||e.key==="B")){
      const tag=(e.target&&e.target.tagName)||"";
      if(tag==="INPUT"||tag==="TEXTAREA"||e.target?.isContentEditable)return;
      e.preventDefault();
      toggleSidebar();
    }
  });
  function syncNavCountZero(el){
    if(!el)return;
    const val=(el.textContent||"").trim();
    el.dataset.zero=(!val||val==="0")?"true":"false";
  }
  document.querySelectorAll(".nav-count").forEach(el=>{
    syncNavCountZero(el);
    if(window.MutationObserver){
      new MutationObserver(()=>syncNavCountZero(el)).observe(el,{childList:true,characterData:true,subtree:true});
    }
  });
})();
document.addEventListener("keydown",e=>{const t=e.target;if((e.key==="Enter"||e.key===" ")&&t&&t.matches&&t.matches('[data-goto][role="button"]')){e.preventDefault();setPage(t.dataset.goto)}});
loadAll();

/* ===== Nhập Markdown hàng loạt có xem trước (22/10/2026) ===== */
(function(){
const STATUS={new:[CHU.moi,"ok"],same:[CHU.giongHoanToan,"muted"],update:[CHU.cungTenKhacNoiDung,"info"],rename:[CHU.giongNoiDungKhacTen,"warn"],dup_in_batch:[CHU.haiTepCungTen,"muted"]};
const ACTIONS={create:CHU.taoMucMoi,update:CHU.ghiDeMucDaCo,rename:CHU.doiTenMucDaCo,skip:CHU.boQua};
function actLabel(e,a){if(a==="rename"&&e.status==="update")return CHU.ghiDeVaDoiTenMuc;return ACTIONS[a]}
function statusLabel(e){if(e.status==="update"&&e.via==="file")return[CHU.cungTepKhacNoiDung,"info"];return STATUS[e.status]||["?","muted"]}
const OPTIONS={new:["create","skip"],same:["skip","update"],update:["update","create","skip"],rename:["rename","create","skip"],dup_in_batch:["skip","create"]};
const STATUS_ITEM={active:"",archived:CHU.dangLuuTruSeKhoiPhuc,trashed:CHU.dangTrongThungRacSeKhoi};
let entries=[];
const modal=()=>$("#import-preview-modal");
function readAsText(f){return f.text()}
function readAsBase64(f){return f.arrayBuffer().then(buf=>{let b="";const u=new Uint8Array(buf);for(let i=0;i<u.length;i+=0x8000)b+=String.fromCharCode(...u.subarray(i,i+0x8000));return btoa(b)})}
function closeImport(){modal()?.classList.add("hidden");entries=[]}
function defaultAction(e){return e.default}
function renderImportPreview(){
  const list=$("#import-preview-list");
  const counts={};entries.forEach(e=>counts[e.status]=(counts[e.status]||0)+1);
  const lab={};entries.forEach(e=>{const l=statusLabel(e);lab[l[0]]=lab[l[0]]||{n:0,c:l[1],o:["new","update","rename","same","dup_in_batch"].indexOf(e.status)};lab[l[0]].n++});
  $("#import-preview-summary").innerHTML=Object.entries(lab).sort((x,y)=>x[1].o-y[1].o).map(([k,v])=>'<span class="imp-chip imp-'+v.c+'">'+v.n+" "+k.toLowerCase()+"</span>").join(" ");
  const bulk=$("#import-preview-bulk");
  bulk.innerHTML=(counts.update?('<label>' + CHU.mucCungTenKhacNoiDung + ' <select data-bulk="update"><option value="update">' + CHU.ghiDeMucDaCo + '</option><option value="create">' + CHU.taoMucMoi + '</option><option value="skip">' + CHU.boQua + '</option></select></label>'):"")+(counts.rename?('<label>' + CHU.mucGiongNoiDungKhacTen + ' <select data-bulk="rename"><option value="skip">' + CHU.boQuaChonTungMuc + '</option><option value="rename">' + CHU.doiTenMucDaCo + '</option><option value="create">' + CHU.taoMucMoi + '</option></select></label>'):"")+(counts.new?('<label>' + CHU.mucMoiVao + ' <select id="import-section"><option value="projects">' + CHU.duAn + '</option><option value="knowledge">' + CHU.kienThuc + '</option><option value="guides">' + CHU.huongDan + '</option><option value="rules">' + CHU.quyTac + '</option><option value="skills">' + CHU.kyNang + '</option></select></label>'):"");
  const sec=$("#import-section");if(sec)sec.value=({projects:1,knowledge:1,guides:1,rules:1,skills:1}[state.skillTab]?state.skillTab:"projects");
  list.innerHTML=entries.map((e,i)=>{
    if(e.status==="new")return "";
    const st=statusLabel(e),t=e.target;
    const how=e.via==="file"?CHU.cungTepDaNhapVaoMuc:CHU.muc3;const where=t?'<div class="imp-target">'+how+esc(t.name)+'”'+esc(STATUS_ITEM[t.status]||"")+"</div>":"";
    const diff=e.sample&&e.sample.length?('<details class="imp-diff"><summary>' + CHU.xemChoKhac)+e.added+" / −"+e.removed+(" " + CHU.dong3 + "</summary><pre>")+esc(e.sample.join("\n"))+"</pre></details>":"";
    const base=OPTIONS[e.status].slice();if(e.status==="update"&&e.via==="file"&&t&&t.name!==e.title)base.splice(1,0,"rename");const opts=base.map(a=>'<option value="'+a+'"'+(a===e.action?" selected":"")+">"+actLabel(e,a)+"</option>").join("");
    return '<div class="imp-row'+(e.status==="rename"&&e.action==="skip"?" need":"")+'" data-i="'+i+'"><span class="imp-chip imp-'+st[1]+'">'+st[0]+'</span><div class="imp-main"><div class="imp-title">'+esc(e.title)+'</div><div class="imp-file">'+esc(e.path||e.filename)+"</div>"+where+diff+'</div><select class="imp-act" data-act="'+i+'">'+opts+"</select></div>"
  }).join("");
  updateButton();
}
function updateButton(){const n=entries.filter(e=>e.action!=="skip").length;const b=$("#import-preview-apply");b.disabled=!n;b.textContent=n?(CHU.nhap2+n+CHU.muc):CHU.khongCoGiDeNhap}
async function start(files){
  try{
    if(!files.length)return;
    const payload=[];
    for(const f of files){
      if(f.size>12*1024*1024)throw new Error(f.name+CHU.vuotGioiHan12Mb);
      if(/\.zip$/i.test(f.name))payload.push({name:f.name,zip_base64:await readAsBase64(f)});
      else payload.push({name:f.name,content:await readAsText(f)});
    }
    const d=await api("/api/import-md/preview",{method:"POST",body:JSON.stringify({files:payload})});
    entries=d.entries.map(e=>({...e,action:defaultAction(e)}));
    $("#import-preview-report").classList.add("hidden");$("#import-preview-body").classList.remove("hidden");
    $("#import-preview-apply").classList.remove("hidden");$("#import-preview-cancel").classList.remove("hidden");$("#import-preview-cancel").textContent=CHU.huy;
    $("#import-preview-title").textContent=CHU.xemTruocKhiNhap+d.total+CHU.tep9;
    renderImportPreview();modal().classList.remove("hidden");
    if(entries.every(e=>e.status==="new"))await apply();
  }catch(err){toast(CHU.khongDocDuocTep+err.message,true)}
}
async function apply(){
  const btn=$("#import-preview-apply");btn.disabled=true;btn.textContent=CHU.dangNhap;
  try{
    const section=$("#import-section")?.value||({projects:1,knowledge:1,guides:1,rules:1,skills:1}[state.skillTab]?state.skillTab:"projects");
    const body=entries.map(e=>({title:e.title,description:e.description,content:e.content,action:e.action,target_id:e.target?e.target.id:null,source_file:e.filename,section}));
    const r=await api("/api/import-md/apply",{method:"POST",body:JSON.stringify({entries:body})});
    const li=(label,arr)=>arr.length?'<details class="imp-rep"><summary>'+label+": <b>"+arr.length+"</b></summary><ul>"+arr.map(n=>"<li>"+esc(n)+"</li>").join("")+"</ul></details>":"";
    $("#import-preview-report").innerHTML=('<div class="imp-done">' + CHU.daNhapXong + '</div>')+li(CHU.taoMoi,r.created)+li(CHU.capNhatNoiDung,r.updated)+li(CHU.doiTenCapNhat,r.renamed)+li(CHU.khoiPhucTuLuuTruThung,r.restored)+('<div class="imp-rep-line">' + CHU.boQua3 + ' <b>')+r.skipped+("</b></div><p class=\"helper\">" + CHU.mucCuDuocCapNhatDa + "</p>");
    $("#import-preview-body").classList.add("hidden");$("#import-preview-report").classList.remove("hidden");
    btn.classList.add("hidden");$("#import-preview-cancel").classList.add("hidden");$("#import-preview-title").textContent=CHU.ketQuaNhap;
    await loadAll();
  }catch(err){toast(CHU.khongNhapDuoc+err.message,true);updateButton()}
}
const inp=$("#import-skill-md-file");
if(inp){inp.setAttribute("multiple","");inp.setAttribute("accept",".md,.markdown,.zip,text/markdown,text/plain,application/zip");
  inp.addEventListener("change",async e=>{const files=[...(e.target.files||[])];await start(files);e.target.value=""})}
modal()?.addEventListener("change",e=>{
  const a=e.target.closest("[data-act]");
  if(a){const e2=entries[Number(a.dataset.act)];e2.action=a.value;a.closest(".imp-row").classList.toggle("need",e2.status==="rename"&&e2.action==="skip");updateButton();return}
  const b=e.target.closest("[data-bulk]");
  if(b){const st=b.dataset.bulk;entries.forEach(x=>{if(x.status===st&&OPTIONS[st].includes(b.value))x.action=b.value});renderImportPreview()}
});
$("#import-preview-apply")?.addEventListener("click",apply);
$("#import-preview-cancel")?.addEventListener("click",closeImport);
$("#import-preview-close")?.addEventListener("click",closeImport);
})();


/* ---------- Cài đặt thư mục nguồn (File-First Single Source of Truth) ---------- */
(function() {
  const fsModal = document.getElementById("folder-settings-modal");
  const fsBtn = document.getElementById("folder-settings-btn");
  if (!fsModal || !fsBtn) return;

  let fsRootCur = "";
  const FS_EXTRA_TARGETS = ["projects", "guides", "skills", "tasks", "knowledge"];
  const fsAbsolute = path => path.startsWith("/") || /^[A-Za-z]:[\\/]/.test(path) || path.startsWith("\\\\");
  function closeFs() { fsModal.classList.add("hidden"); }

  /* mỗi "nguồn" là một dòng ngang đồng bộ (mục nhận | khung chip tệp .md | thư mục nguồn | Chọn… | số tệp | X). */
  function extraChipHtml(name) {
    return `<span class="fs-extra-chip" data-name="${esc(name)}"><span>${esc(name)}</span><button type="button" class="fs-extra-chip-x" data-fs-extra-chip-del="1" title="${esc(CHU.napThemBoTep)}" aria-label="${esc(CHU.napThemBoTep)}">${ico("x")}</button></span>`;
  }
  function syncExtraFilenamePlaceholder(card) {
    const inp = card && card.querySelector(".fs-extra-filename");
    if (!inp) return;
    inp.placeholder = card.querySelector(".fs-extra-chip") ? (CHU.napThemThemTepNgan || CHU.napThemTenTep) : CHU.napThemTenTep;
  }
  function renderExtraRuleCard(rule, st) {
    const src = (rule && rule.source) || "";
    const shown = (st && st.abs_path) || src;
    const names = Array.isArray(rule && rule.filenames) ? rule.filenames : ((rule && rule.filename) ? String(rule.filename).split(/[,;\n]/).map(x => x.trim()).filter(Boolean) : []);
    const tgt = FS_EXTRA_TARGETS.includes(rule && rule.target_section) ? rule.target_section : FS_EXTRA_TARGETS[0];
    const card = document.createElement("div");
    card.className = "fs-extra-card";
    const optsHtml = FS_EXTRA_TARGETS.map(s => `<option value="${s}"${s === tgt ? " selected" : ""}>${esc(FS_LABEL[s] || s)}</option>`).join("");
    const ph = names.length ? (CHU.napThemThemTepNgan || CHU.napThemTenTep) : CHU.napThemTenTep;
    card.innerHTML =
      `<select class="fs-extra-target" aria-label="${esc(CHU.napThemChonMuc)}">${optsHtml}</select>` +
      `<div class="fs-extra-names">` + names.map(extraChipHtml).join("") +
        `<input type="text" class="fs-extra-filename" placeholder="${esc(ph)}" aria-label="${esc(CHU.napThemTenTep)}"></div>` +
      `<input type="text" class="fs-extra-source" value="${esc(shown)}" data-raw-path="${esc(src)}" title="${esc(shown)}" placeholder="${esc(CHU.napThemChonThuMuc)}" readonly>` +
      `<button type="button" class="mini-btn" data-fs-extra-pick="1" title="${esc(CHU.napThemChonNguon)}">${ico("folder-open")} ${window.liteLanguage.select("Chọn…","Choose…")}</button>` +
      `<small class="helper fs-extra-count"></small>` +
      `<button type="button" class="icon-btn fs-extra-del" data-fs-extra-del="1" title="${esc(CHU.napThemXoaNguon)}" aria-label="${esc(CHU.napThemXoaNguon)}">${ico("x")}</button>`;
    applyExtraRuleCount(card.querySelector(".fs-extra-count"), src, names, st);
    return card;
  }

  /* Mỗi mục chỉ một nguồn: ô chọn của mỗi dòng chỉ còn mục chưa dùng (và mục của chính dòng đó); đủ 5 nguồn thì ẩn nút Thêm nguồn. */
  function syncExtraTargetDropdowns() {
    const host = document.getElementById("fs-extra-list");
    if (!host) return;
    const cards = [...host.querySelectorAll(".fs-extra-card")];
    const chosen = cards.map(c => c.querySelector(".fs-extra-target")?.value || "");
    cards.forEach((card, idx) => {
      const sel = card.querySelector(".fs-extra-target");
      if (!sel) return;
      const curVal = chosen[idx];
      const others = new Set(chosen.filter((v, j) => j !== idx && v));
      const allowed = FS_EXTRA_TARGETS.filter(s => s === curVal || !others.has(s));
      const nextVal = allowed.includes(curVal) ? curVal : (allowed[0] || FS_EXTRA_TARGETS[0]);
      sel.innerHTML = allowed.map(s => `<option value="${s}"${s === nextVal ? " selected" : ""}>${esc(FS_LABEL[s] || s)}</option>`).join("");
      sel.value = nextVal;
      card.querySelector(".uni-select-menu")?.remove();
      delete sel.dataset.customEnhanced;
      sel.classList.remove("uni-hidden-native-select");
      sel.style.display = "";
      if (typeof window.enhanceSelectToDropdown === "function") window.enhanceSelectToDropdown(sel);
    });
    const addBtn = document.getElementById("fs-extra-add-btn");
    if (addBtn) addBtn.style.display = cards.length >= FS_EXTRA_TARGETS.length ? "none" : "";
  }

  function extraAddNames(card, text) {
    const input = card.querySelector(".fs-extra-filename");
    if (!input) return false;
    const have = new Set([...card.querySelectorAll(".fs-extra-chip")].map(c => (c.dataset.name || "").toLowerCase()));
    let added = false;
    String(text || "").split(/[,;\n]/).map(x => x.trim()).filter(Boolean).forEach(n => {
      if (have.has(n.toLowerCase())) return;
      have.add(n.toLowerCase());
      input.insertAdjacentHTML("beforebegin", extraChipHtml(n));
      added = true;
    });
    if (added) syncExtraFilenamePlaceholder(card);
    return added;
  }
  function extraNamesOf(card) {
    const names = [...card.querySelectorAll(".fs-extra-chip")].map(c => c.dataset.name || "");
    const pending = (card.querySelector(".fs-extra-filename")?.value || "").split(/[,;\n]/).map(x => x.trim()).filter(Boolean);
    const seen = new Set(), out = [];
    names.concat(pending).forEach(n => { if (n && !seen.has(n.toLowerCase())) { seen.add(n.toLowerCase()); out.push(n); } });
    return out;
  }

  function applyExtraRuleCount(cnt, src, names, st) {
    if (!cnt) return;
    const has = Array.isArray(names) ? names.length > 0 : !!names;
    if (!src || !has) {
      cnt.textContent = "";
      cnt.style.color = "inherit";
      return;
    }
    if (st && st.bad_name) {
      cnt.innerHTML = ico("alert") + esc(CHU.napThemTenTepKhongHopLe);
      cnt.style.color = "var(--red)";
      return;
    }
    if (st && st.exists) {
      cnt.innerHTML = st.md_count + CHU.tep;
      cnt.style.color = "inherit";
    } else if (st) {
      cnt.innerHTML = ico("alert") + CHU.chuaCoThuMuc2;
      cnt.style.color = "var(--red)";
    } else {
      cnt.textContent = "";
    }
  }

  function renderExtraRules(rules, statuses) {
    const host = document.getElementById("fs-extra-list");
    if (!host) return;
    host.replaceChildren();
    (Array.isArray(rules) ? rules : []).forEach((r, idx) => {
      host.appendChild(renderExtraRuleCard(r, Array.isArray(statuses) ? statuses[idx] : null));
    });
    syncExtraTargetDropdowns();
  }

  function readExtraRulesFromDom() {
    const host = document.getElementById("fs-extra-list");
    if (!host) return [];
    return [...host.querySelectorAll(".fs-extra-card")].map(card => ({
      source: (card.querySelector(".fs-extra-source")?.dataset.rawPath || "").trim(),
      filenames: extraNamesOf(card),
      target_section: card.querySelector(".fs-extra-target")?.value || "projects"
    }));
  }

  /* nút Lưu chỉ hiện khi có thay đổi so với lúc mở cửa sổ */
  let fsBaseline = "";
  function fsStateKey() {
    const raw = [...document.querySelectorAll("#fs-extra-list .fs-extra-filename")].map(i => i.value.trim());
    return JSON.stringify([fsPayload(), raw]);
  }
  function fsUpdateDirty() {
    const dirty = fsBaseline && fsStateKey() !== fsBaseline;
    const b = document.getElementById("fs-save-btn");
    if (b) b.style.display = dirty ? "" : "none";
    const c = document.getElementById("fs-cancel-btn");      // Hủy hiện cùng nút Lưu
    if (c) c.style.display = dirty ? "" : "none";
  }

  async function openFs() {
    try {
      const d = await api("/api/settings/folders");
      fsRootCur = d.workspace_root || "";

      const st = d.status || {};
      const f = d.folders || {};
      const secs = ["projects", "rules", "knowledge", "guides", "skills", "tasks"];
      secs.forEach(s => {
        const inp = document.getElementById("fs-" + s);
        if (inp) {
          inp.dataset.rawPath = f[s] || "";
          inp.value = (st[s] && st[s].abs_path) || inp.dataset.rawPath;
          inp.title = inp.value;
        }
        const cnt = document.getElementById("fs-" + s + "-count");
        if (cnt && st[s]) {
          cnt.innerHTML = st[s].exists ? (st[s].md_count + CHU.tep) : (ico("alert") + CHU.chuaCoThuMuc2);
          cnt.style.color = st[s].exists ? "inherit" : "var(--red)";
        }
      });
      renderExtraRules(d.extra_rules || [], d.extra_rules_status || []);
      fsModal.classList.remove("hidden");
      fsBaseline = fsStateKey();
      fsUpdateDirty();
    } catch (e) {
      toast(CHU.loiTaiCaiDat + e.message, true);
    }
  }

  fsBtn.addEventListener("click", openFs);
  document.getElementById("folder-settings-close")?.addEventListener("click", closeFs);
  document.getElementById("fs-cancel-btn")?.addEventListener("click", closeFs);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !fsModal.classList.contains("hidden")) closeFs(); });   // Esc đóng như nút X

  const FS_SECS = ["projects", "rules", "knowledge", "guides", "skills", "tasks"];
  const FS_LABEL = {projects: CHU.duAn, rules: CHU.quyTac, knowledge: CHU.kienThuc, guides: CHU.huongDan, skills: CHU.kyNang, tasks: CHU.nhatKyCongViecAi};
  function fsPayload() {
    const folders = {};
    FS_SECS.forEach(sc => { folders[sc] = $("#fs-" + sc).dataset.rawPath || ""; });
    return { folders, extra_rules: readExtraRulesFromDom() };
  }
  async function fsRefreshCounts() {
    fsUpdateDirty();
    try {
      const pl = fsPayload();
      const pv = await api("/api/settings/folders/preview", { method: "POST", body: JSON.stringify(pl) });
      FS_SECS.forEach(sc => {
        const cnt = document.getElementById("fs-" + sc + "-count"), x = pv.sections && pv.sections[sc];
        if (cnt && x) { cnt.innerHTML = x.exists ? (x.md_count + CHU.tep) : (ico("alert") + CHU.chuaCoThuMuc2); cnt.style.color = x.exists ? "inherit" : "var(--red)"; }
        const g = (pv.duplicates || []).find(gr => gr.includes(FS_LABEL[sc]));
        if (cnt && g) { cnt.innerHTML = ico("alert") + CHU.trungThuMucVoi + g.filter(n => n !== FS_LABEL[sc]).join(", "); cnt.style.color = "var(--red)"; }
      });
      const cards = document.querySelectorAll("#fs-extra-list .fs-extra-card");
      cards.forEach((card, idx) => {
        const rule = pl.extra_rules[idx] || {};
        const st = pv.extra_rules && pv.extra_rules[idx];
        applyExtraRuleCount(card.querySelector(".fs-extra-count"), rule.source, rule.filenames, st);
      });
      return pv;
    } catch (err) { return null; }
  }
  let fsExtraTimer = null;
  function fsScheduleRefresh() {
    clearTimeout(fsExtraTimer);
    fsExtraTimer = setTimeout(fsRefreshCounts, 220);
  }
  document.getElementById("fs-extra-add-btn")?.addEventListener("click", function() {
    const host = document.getElementById("fs-extra-list");
    if (!host) return;
    const used = new Set(readExtraRulesFromDom().map(r => r.target_section));
    const nextTarget = FS_EXTRA_TARGETS.find(t => !used.has(t));
    if (!nextTarget) return;
    const card = renderExtraRuleCard({ source: "", filenames: [], target_section: nextTarget }, null);
    host.appendChild(card);
    syncExtraTargetDropdowns();
    card.querySelector("[data-fs-extra-pick]")?.focus();
  });
  document.getElementById("fs-extra-list")?.addEventListener("click", async function(e) {
    const pickBtn = e.target.closest && e.target.closest("[data-fs-extra-pick]");
    if (pickBtn) {
      const card = pickBtn.closest(".fs-extra-card");
      const inp = card && card.querySelector(".fs-extra-source");
      if (!inp) return;
      let cur = (inp.value || "").trim();
      const rootv = (fsRootCur || "").trim().replace(/\/$/, "");
      if (cur && !fsAbsolute(cur)) cur = rootv + "/" + cur;
      if (!cur) cur = rootv;
      pickBtn.disabled = true;
      try {
        const r = await api("/api/choose-folder", { method: "POST", body: JSON.stringify({ current: cur, prompt: CHU.napThemChonNguon }) });
        if (r.chosen) { inp.value = r.chosen; inp.dataset.rawPath = r.chosen; inp.title = r.chosen; await fsRefreshCounts(); }
      } catch (err) {
        toast(CHU.khongMoDuocHopChonThu + err.message, true);
      } finally { pickBtn.disabled = false; }
      return;
    }
    const chipX = e.target.closest && e.target.closest("[data-fs-extra-chip-del]");
    if (chipX) {
      const card = chipX.closest(".fs-extra-card");
      chipX.closest(".fs-extra-chip")?.remove();
      syncExtraFilenamePlaceholder(card);
      await fsRefreshCounts();
      return;
    }
    const delBtn = e.target.closest && e.target.closest("[data-fs-extra-del]");
    if (delBtn) {
      delBtn.closest(".fs-extra-card")?.remove();
      syncExtraTargetDropdowns();
      await fsRefreshCounts();
      return;
    }
  });
  document.getElementById("fs-extra-list")?.addEventListener("input", function(e) {
    if (e.target && e.target.classList.contains("fs-extra-filename")) fsScheduleRefresh();
  });
  document.getElementById("fs-extra-list")?.addEventListener("keydown", function(e) {
    const t = e.target;
    if (!t || !t.classList || !t.classList.contains("fs-extra-filename")) return;
    const card = t.closest(".fs-extra-card");
    if (e.isComposing || e.keyCode === 229) return;
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      if (extraAddNames(card, t.value)) t.value = "";
      fsRefreshCounts();
    } else if (e.key === "Backspace" && !t.value) {
      const chips = card.querySelectorAll(".fs-extra-chip");
      if (chips.length) { chips[chips.length - 1].remove(); syncExtraFilenamePlaceholder(card); fsRefreshCounts(); }
    }
  });
  document.getElementById("fs-extra-list")?.addEventListener("focusout", function(e) {
    const t = e.target;
    if (!t || !t.classList || !t.classList.contains("fs-extra-filename") || !t.value.trim()) return;
    if (extraAddNames(t.closest(".fs-extra-card"), t.value)) t.value = "";
  });
  document.getElementById("fs-extra-list")?.addEventListener("paste", function(e) {
    const t = e.target;
    if (!t || !t.classList || !t.classList.contains("fs-extra-filename")) return;
    const txt = (e.clipboardData && e.clipboardData.getData("text")) || "";
    if (/[,;\n]/.test(txt)) { e.preventDefault(); extraAddNames(t.closest(".fs-extra-card"), txt); fsRefreshCounts(); }
  });
  document.getElementById("fs-extra-list")?.addEventListener("change", function(e) {
    if (e.target && e.target.classList.contains("fs-extra-target")) { syncExtraTargetDropdowns(); fsRefreshCounts(); }
  });
  FS_SECS.forEach(sc => document.getElementById("fs-" + sc)?.addEventListener("change", fsRefreshCounts));
  ["input", "change", "click", "keyup"].forEach(ev => document.getElementById("fs-extra-list")?.addEventListener(ev, () => setTimeout(fsUpdateDirty, 0)));
  document.getElementById("folder-settings-form")?.addEventListener("click", async function(e) {
    const pbtn = e.target.closest && e.target.closest("[data-fs-pick]");
    if (!pbtn) return;
    const sc = pbtn.dataset.fsPick, inp = document.getElementById("fs-" + sc);
    let cur = (inp.value || "").trim();
    const rootv = (fsRootCur || "").trim().replace(/\/$/, "");
    if (cur && !fsAbsolute(cur)) cur = rootv + "/" + cur;
    pbtn.disabled = true;
    try {
      const r = await api("/api/choose-folder", { method: "POST", body: JSON.stringify({ current: cur, prompt: CHU.chonThuMucChoMuc + FS_LABEL[sc] }) });
      if (r.chosen) { inp.value = r.chosen; inp.dataset.rawPath = r.chosen; inp.title = r.chosen; await fsRefreshCounts(); }
    } catch (err) {
      toast(CHU.khongMoDuocHopChonThu + err.message, true);
    } finally { pbtn.disabled = false; }
  });
  document.getElementById("folder-settings-form")?.addEventListener("click", async function(e) {
    const btn = e.target.closest && e.target.closest("[data-fs-open]");
    if (!btn) return;
    const sec = btn.dataset.fsOpen;
    try {
      await api("/api/settings/folders/open", { method: "POST", body: JSON.stringify({ section: sec }) });
      toast(CHU.daMoThuMucTrongFinder);
    } catch(err) {
      toast(CHU.khongMoDuocFinder + err.message, true);
    }
  });

  document.getElementById("folder-settings-form")?.addEventListener("submit", async function(e) {
    e.preventDefault();
    const btn = document.getElementById("fs-save-btn");
    const rawRules = readExtraRulesFromDom();
    const cleanRules = [];
    for (const r of rawRules) {
      if (!r.source && !r.filenames.length) continue;
      if (!r.source || !r.filenames.length) { toast(CHU.napThemThieuThongTin, true); return; }
      if (r.filenames.some(n => /[\/\\]/.test(n) || n === "." || n === "..")) { toast(CHU.napThemTenTepKhongHopLe, true); return; }
      if (!FS_EXTRA_TARGETS.includes(r.target_section)) { toast(CHU.napThemChonMuc, true); return; }
      cleanRules.push(r);
    }
    btn.disabled = true; btn.textContent = CHU.dangLuuQuetLai;
    try {
      const payload = {
        folders: fsPayload().folders,
        extra_rules: cleanRules
      };
      const pv = await api("/api/settings/folders/preview", { method: "POST", body: JSON.stringify(payload) });
      if (pv && pv.duplicates && pv.duplicates.length) {
        toast(pv.duplicates.map(g => g.join(CHU.va) + CHU.dangDungCungMotThuMuc).join(" · ") + CHU.hayChonThuMucKhac, true);
        btn.disabled = false; btn.innerHTML = ico("check") + CHU.luuCauHinh2; return;
      }
      if (pv && (pv.removed_count > 0 || pv.moved_count > 0)) {
        const msg = [pv.removed_count > 0 ? CHU.seCo + pv.removed_count + CHU.tepRoiKhoiAppTepTren : "", pv.moved_count > 0 ? pv.moved_count + CHU.tepSeChuyenSangMucKhac : ""].filter(Boolean).join(" ");
        const okc = await customConfirm({icon: "i", title: CHU.doiThuMucNguon, subtitle: msg + CHU.banCoChacChanTiepTuc2, items: (pv.removed_sample || []).concat(pv.moved_sample || []).slice(0, 8), itemsLabel: CHU.viDuCacTepBiAnh, tone: "danger", confirmLabel: CHU.dongY, confirmIcon: "check"});
        if (!okc) { btn.disabled = false; btn.innerHTML = ico("check") + CHU.luuCauHinh2; return; }
      }
      await api("/api/settings/folders", { method: "PUT", body: JSON.stringify(payload) });
      toast(CHU.daLuuVaDongBo);
      closeFs();
      await loadAll();
    } catch (err) {
      toast(CHU.loiLuuCauHinh + err.message, true);
    } finally {
      btn.disabled = false; btn.innerHTML = ico("check") + CHU.luuCauHinh2;
    }
  });

  document.getElementById("fs-sync-btn")?.addEventListener("click", async function() {
    const btn = document.getElementById("fs-sync-btn");
    btn.disabled = true; btn.textContent = CHU.dangQuet;
    try {
      const r = await api("/api/settings/folders/sync", { method: "POST" });
      toast(CHU.daDongBo + (r.stats?.indexed || 0) + CHU.tepTuThuMucGoc);
      closeFs();
      await loadAll();
    } catch (err) {
      toast(CHU.loiDongBo + err.message, true);
    } finally {
      btn.disabled = false; btn.innerHTML = ico("refresh") + CHU.quetDongBoNgay;
    }
  });
})();
/* nút tròn cuộn xuống cuối trong cửa sổ đọc nội dung */
(function setupReaderScroll(){
  const c=document.getElementById("skill-view-content"),b=document.getElementById("skill-view-scroll"),m=document.getElementById("skill-view-modal");
  if(!c||!b||!m)return;
  const upd=()=>{const more=c.scrollHeight-c.scrollTop-c.clientHeight>160;b.classList.toggle("hidden",!more||m.classList.contains("hidden"))};
  c.addEventListener("scroll",upd,{passive:true});
  new MutationObserver(()=>{upd();setTimeout(upd,80)}).observe(c,{childList:true,subtree:true});
  new MutationObserver(()=>{upd();setTimeout(upd,80)}).observe(m,{attributes:true,attributeFilter:["class"]});
  window.addEventListener("resize",upd);
  b.addEventListener("click",()=>c.scrollTo({top:c.scrollHeight,behavior:"smooth"}));
})();
/* mỗi tab giữ #hash và lớp xem chi tiết giữ bằng ?doc= / ?cv= để bấm F5 vẫn giữ đúng trang lẫn bài đang đọc. Tab Công việc do tasks lo. */
(function setupHashRouting(){
  const ROUTES={overview:{page:"overview"},"shared-data":{page:"shared-data"},projects:{page:"Skill",tab:"projects"},knowledge:{page:"Skill",tab:"knowledge"},guides:{page:"Skill",tab:"guides"},rules:{page:"Skill",tab:"rules"},skills:{page:"Skill",tab:"skills"},tools:{page:"Tool",toolsSub:"chrome-devtools"},"tools/mcp":{page:"Tool",toolsSub:"mcp"},"tools/memory-mcp":{page:"Tool",toolsSub:"memory-mcp"},"tools/chrome-devtools":{page:"Tool",toolsSub:"chrome-devtools"},"chrome-devtools":{page:"Tool",toolsSub:"chrome-devtools"},memory:{page:"memory"},archive:{page:"archive"},trash:{page:"trash"},activity:{page:"activity"},backups:{page:"backups"}};
  if (document.documentElement.dataset.knowledgeOverview==="1") {
    const nav=document.querySelector('#nav [data-page="graph"]');
    const host=document.getElementById('graph-page');
    nav.querySelector('.nav-text').textContent=CHU.sdLienKet;
    nav.setAttribute('aria-label',CHU.sdLienKet);
    nav.classList.remove('hidden');
    ROUTES.graph={page:"graph"};
    let active, counting;
    const badge=document.getElementById('nav-count-graph');
    window.scmGraphCount=n=>{
      counting?.abort();
      if(!badge)return;
      if(!Number.isSafeInteger(n)){
        badge.textContent='';
        delete badge.dataset.count;
        badge.removeAttribute('title');
        return;
      }
      window.scmSetCount(badge,n,{max:Number.MAX_SAFE_INTEGER});
      badge.textContent=n.toLocaleString(window.liteLanguage.locale);
      badge.title=CHU.tatCaDuAn+' · '+n.toLocaleString(window.liteLanguage.locale)+' '+CHU.soDoDem;
    };
    // Refresh on menu entry, even if a previous total is displayed. No polling or persistence.
    let nextPreview=0;
    async function previewCount(event){
      if(!badge || document.hidden || document.documentElement.dataset.knowledgeClusters!=='1')return;
      if(event.type==='focusin' && nav.parentElement.contains(event.relatedTarget))return;
      if(counting && !counting.signal.aborted)return;
      const now=performance.now();
      if(now<nextPreview)return;
      nextPreview=now+4000;
      const current=counting=new AbortController();
      const {signal}=current;
      try{
        const r=await fetch('/api/knowledge/overview',{method:'POST',cache:'no-store',signal,
          headers:{'Content-Type':'application/json'},body:JSON.stringify({project:'*',countOnly:true})});
        const d=r.ok?await r.json():null;
        if(!signal.aborted)window.scmGraphCount(d?.scopeTotal);
      }catch{
        if(!signal.aborted)window.scmGraphCount(null);
      }finally{
        if(counting===current)counting=null;
      }
    }
    nav.parentElement.addEventListener('pointerenter',previewCount);
    nav.parentElement.addEventListener('focusin',previewCount);
    window.scmGraphPage=async show=>{
      counting?.abort();
      active?.abort();
      host.replaceChildren();
      if(!show){active=null;return;}
      active=new AbortController();
      const signal=active.signal;
      host.textContent=CHU.dangTai;
      try {
        const graph=await import('/knowledge-overview.js');
        if(!signal.aborted)return await graph.mount(host,signal);
      } catch {
        if(!signal.aborted)host.textContent=CHU.soDoLoiTrang;
      }
    };
  }
  const scmUrl={
    getParam(k){try{return new URLSearchParams(location.search).get(k)||""}catch(e){return""}},
    build({hash,setParams={},clearParams=[]}={}){
      const sp=new URLSearchParams(location.search);
      clearParams.forEach(k=>sp.delete(k));
      Object.entries(setParams).forEach(([k,v])=>{if(v==null||v==="")sp.delete(k);else sp.set(k,String(v));});
      const qs=sp.toString();
      const h=hash===undefined?(location.hash||""):(hash?(hash.startsWith("#")?hash:"#"+hash):"");
      return location.pathname+(qs?"?"+qs:"")+h;
    },
    setOverlay(key,val,{push=true}={}){
      const next=scmUrl.build({setParams:{[key]:val},clearParams:[key==="doc"?"cv":"doc"]});
      const cur=location.pathname+location.search+location.hash;
      if(next===cur)return;
      try{history[push?"pushState":"replaceState"]({scmOverlay:key,id:String(val)},"",next);}catch(e){}
    },
    clearParam(key){
      const keys=Array.isArray(key)?key:[key];
      const next=scmUrl.build({clearParams:keys});
      const cur=location.pathname+location.search+location.hash;
      if(next===cur)return;
      try{history.replaceState(null,"",next);}catch(e){}
    }
  };
  window.scmUrl=scmUrl;
  const hashFor=page=>page==="Skill"?state.skillTab:page==="Tool"?(state.toolsSub==="mcp"?"tools/mcp":"tools"):page;
  const goRoute=h=>{const r=ROUTES[h];if(!r)return false;if(r.tab)setSkillTab(r.tab);if(r.toolsSub)state.toolsSub=r.toolsSub;window.setPage(r.page);return true};
  const prev=window.setPage;
  window.setPage=function(page){
    const result=prev.apply(this,arguments);
    try{
      if(page!=="tasks"){
        const h=hashFor(page);
        if(ROUTES[h]){
          const keepQuery=!!(window.__scmBooting||window.__scmUrlSyncing);
          const next=scmUrl.build({hash:h==="overview"?"":h,clearParams:keepQuery?[]:["doc","cv"]});
          const cur=location.pathname+location.search+location.hash;
          if(next!==cur)history.replaceState(null,"",next);
        }
      }
    }catch(e){}
    return result;
  };
  const fromHash=()=>{
    const h=(location.hash||"").replace(/^#/,"");
    window.__scmUrlSyncing=true;
    try{
      if(h==="tasks"||h.startsWith("tasks/")){
        if(state.page!=="tasks")window.setPage("tasks");
        return;
      }
      if(!h){if(state.page!=="overview")window.setPage("overview");return;}
      goRoute(h);
    }finally{window.__scmUrlSyncing=false;}
  };
  window.addEventListener("hashchange",fromHash);
  window.addEventListener("popstate",()=>{
    fromHash();
    window.scmSyncDocFromUrl?.({fromPop:true});
    window.scmSyncTaskFromUrl?.({fromPop:true});
  });
  const h0=(location.hash||"").replace(/^#/,"");
  if(h0&&h0!=="overview"&&h0!=="tasks"&&!h0.startsWith("tasks/")){
    window.__scmBooting=true;
    try{if(!goRoute(h0))document.documentElement.classList.remove("route-boot");}
    finally{window.__scmBooting=false;}
  }else if(state._loadedOnce&&(!h0||h0==="overview")){
    renderOverview();
  }
  if(scmUrl.getParam("doc"))window.scmSyncDocFromUrl?.({fromUrl:true});
  else if(!scmUrl.getParam("cv"))document.documentElement.classList.remove("boot-overlay");
})();
/* nút mũi tên xuống cuối trong cửa sổ Sửa (giống cửa sổ Đọc) */
(function setupEditScroll(){
  const back=document.getElementById("modal"),m=back&&back.querySelector(".modal"),b=document.getElementById("modal-scroll-bottom");
  if(!back||!m||!b)return;
  const sc=m.querySelector(".modal-body")||m;
  const syncFoot=()=>{const ft=m.querySelector(".item-modal-foot");const h=ft&&ft.offsetParent!==null?ft.offsetHeight:0;m.style.setProperty("--edit-foot-h",h+"px")};   /* chân hộp cao lên khi mở Lịch sử chỉnh sửa thì nút cuộn nâng theo */
  const upd=()=>{syncFoot();const more=sc.scrollHeight-sc.scrollTop-sc.clientHeight>200;b.classList.toggle("hidden",!more||back.classList.contains("hidden"))};
  sc.addEventListener("scroll",upd,{passive:true});
  new MutationObserver(()=>{upd();setTimeout(upd,120)}).observe(back,{attributes:true,attributeFilter:["class"]});
  const f=document.getElementById("item-form");
  if(window.ResizeObserver&&f)new ResizeObserver(upd).observe(f);
  if(window.ResizeObserver&&sc!==f)new ResizeObserver(upd).observe(sc);
  if(window.ResizeObserver){const ft0=m.querySelector(".item-modal-foot");if(ft0)new ResizeObserver(upd).observe(ft0)}
  m.addEventListener("toggle",()=>setTimeout(upd,60),true);
  window.addEventListener("resize",upd);
  b.addEventListener("click",()=>sc.scrollTo({top:sc.scrollHeight,behavior:"smooth"}));
})();

/* Lắng nghe thay đổi kích thước và đóng mở sidebar để tự động đồng bộ biến bố cục */
(function setupLayoutWatcher() {
  window.addEventListener("resize", () => window.updateLayoutMeasurements?.(), { passive: true });
  window.addEventListener("orientationchange", () => window.updateLayoutMeasurements?.(), { passive: true });
  if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(() => window.updateLayoutMeasurements?.());
    const sb = document.querySelector("#sidebar");
    if (sb) ro.observe(sb);
    const main = document.querySelector(".main");
    if (main) ro.observe(main);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => window.updateLayoutMeasurements?.());
  } else {
    setTimeout(() => window.updateLayoutMeasurements?.(), 0);
  }
})();
