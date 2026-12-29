/* app: Lõi: trạng thái, API, thẻ, trang, Lưu trữ và Thùng rác, Nhật ký hoạt động (tách từ app.js). Các tệp app.*.js dùng chung biến cấp ngoài, nạp theo thứ tự trong index.html */
/* Kích thước trang = số cột x số hàng, để hàng cuối của mỗi trang luôn đầy (1 và 2 cột giữ 10 [2x5], 3 cột màn 27" lên 27 [3x9]) */
function gridPageSize(host,base){try{const cs=host?getComputedStyle(host):null;const raw=cs&&cs.display==="grid"&&cs.gridTemplateColumns&&cs.gridTemplateColumns!=="none"?cs.gridTemplateColumns:"";const cols=raw?raw.replace(/\([^)]*\)/g,"x").trim().split(/\s+/).filter(Boolean).length:1;const c=Math.max(1,cols);const target=base!=null?base:(c===3?27:10);return c*Math.ceil(target/c)}catch(e){return base||10}}
function pageSlice(key,list,size){const pages=Math.max(1,Math.ceil(list.length/size));if(list.length||state._loadedOnce)pagerState[key]=Math.max(1,Math.min(pagerState[key]||1,pages));const cur=pagerState[key]||1;return list.slice((cur-1)*size,cur*size)}
/* thanh phân trang nổi ở trên đầu danh sách (kiểu Gmail): bản sao của thanh dưới, dính ngay dưới thanh đầu trang; nút giữ nguyên data-pager nên bấm ở trên hay dưới đều chạy cùng một xử lý */
var PAGER_TOP_HOSTS={"item-list-pager":1,"shared-data-pager":1,"archive-pager":1,"trash-pager":1,"tk-ai-pager":1,"tk-gh-pager":1,"mem-access-pager":1,"mem-entries-pager":1,"tk-arch-pager":1,"tk-trash-pager":1,"sysbk-pager":2,"sys-auto-pager":2,"full-backup-pager":2,"auto-backup-pager":2,"tk-overview-pager":2,"recent-pager":2};   /* 1 = thanh nổi dính dưới thanh đầu trang (danh sách dài); 2 = thanh ở đầu danh sách nhưng không nổi (danh sách ngắn 5 mục: Sao lưu dữ liệu) */
function syncPagerStickyTop(){try{const tb=document.querySelector(".topbar");document.documentElement.style.setProperty("--pager-sticky-top",(tb?tb.offsetHeight:44)+"px")}catch(e){}}
function mirrorPagerTop(host){if(!host||!PAGER_TOP_HOSTS[host.id])return;let top=host._pagerTop;const list=host.previousElementSibling;if(!top||!top.isConnected){if(!list)return;top=document.createElement("div");top.className="pager-top"+(PAGER_TOP_HOSTS[host.id]===2?" pager-top-static":"");top.setAttribute("data-pager-mirror",host.id);list.parentNode.insertBefore(top,list);host._pagerTop=top}const html=host.innerHTML;const nums=[...host.querySelectorAll("button[data-pager-page]")].filter(x=>/^\d+$/.test(x.textContent.trim())).length;const empty=/data-total="0"/.test(html);const hideForCdh=host.id==="item-list-pager"&&state.page==="Tool"&&state.toolsSub==="chrome-devtools";const showTop=!!html.trim()&&!empty&&!hideForCdh;if(top._awmHtml!==html){top.innerHTML=html;top._awmHtml=html;}top.classList.toggle("hidden",!showTop);top.classList.toggle("pager-top-static",PAGER_TOP_HOSTS[host.id]===2||nums<=1);host.classList.toggle("pager-bottom-off",!!html.trim());syncPagerStickyTop()}   /* Chủ sở hữu chốt 12/11/2026: mọi danh sách có thanh phân trang ở ĐẦU, kể cả chỉ 1 trang (Trang 1 / 1 · N mục), không nổi khi chỉ 1 trang; danh sách rỗng (0 mục) thì ẩn cả hai thanh; thanh dưới luôn ẩn */   /* có thanh nổi ở trên thì ẩn thanh dưới (chỉ 1 thanh, như Gmail) */   /* chỉ 1 trang: không hiện thanh nổi */
window.addEventListener("resize",()=>requestAnimationFrame(()=>{syncPagerStickyTop()}));
function renderPager(key,sel,total,size,always=false,shown,summary=""){const host=document.querySelector(sel);if(!host)return;const pages=Math.max(1,Math.ceil(total/size));if(total<=size&&!always){if(host._awmHtml!==""){host.innerHTML="";host._awmHtml="";}mirrorPagerTop(host);return}const cur=Math.max(1,Math.min(pagerState[key]||1,pages));const set=new Set([1,pages,cur-2,cur-1,cur,cur+1,cur+2]);const nums=[...set].filter(n=>n>=1&&n<=pages).sort((a,b)=>a-b);const b=(l,p,dis,act)=>'<button type="button" class="activity-page-btn'+(act?' active':'')+'" data-pager="'+key+'" data-pager-page="'+p+'"'+(dis?' disabled':'')+' aria-label="'+window.liteLanguage.pagePrefix+p+'"'+(act?' aria-current="page"':'')+'>'+l+'</button>';let h=b("«",1,cur===1)+b("‹",cur-1,cur===1),prev=0;for(const n of nums){if(prev&&n>prev+1){if(n===prev+2)h+=b(String(prev+1),prev+1,false,false);else h+='<span class="activity-page-ellipsis">…</span>'}h+=b(String(n),n,false,n===cur);prev=n}h+=b("›",cur+1,cur===pages)+b("»",pages,cur===pages);const UNIT={"#item-list-pager":CHU.donViTep,"#shared-data-pager":CHU.donViTep,"#tk-ai-pager":CHU.donViTep,"#tk-gh-pager":CHU.lanGhi,"#tk-arch-pager":CHU.donViCv,"#tk-trash-pager":CHU.donViCv,"#mem-entries-pager":CHU.memDonVi,"#full-backup-pager":CHU.donViBan,"#auto-backup-pager":CHU.donViBan,"#sys-auto-pager":CHU.donViBan,"#sysbk-pager":CHU.donViBan,"#archive-pager":CHU.donViTep,"#trash-pager":CHU.donViTep,"#recent-pager":CHU.donViTep,"#tk-overview-pager":CHU.donViCv};const unit=(sel==="#item-list-pager"&&typeof state!=="undefined"&&state.type==="Tool")?CHU.donViMcp:(UNIT[sel]||(' ' + CHU.muc5));/* chữ đơn vị đi theo thứ đang đếm */const nextHtml='<div class="activity-pagination" data-total="'+total+'"><small class="helper">'+(summary?esc(summary):window.liteLanguage.pagePrefix+cur.toLocaleString(window.liteLanguage.locale)+' / '+pages.toLocaleString(window.liteLanguage.locale)+' · '+(shown==null?total:shown).toLocaleString(window.liteLanguage.locale)+unit)+('</small><nav class="activity-pages" aria-label="' + CHU.phanTrang + '">')+h+'</nav></div>';if(host._awmHtml!==nextHtml||!host.children.length){host.innerHTML=nextHtml;host._awmHtml=nextHtml;}mirrorPagerTop(host)}
document.addEventListener("click",e=>{const btn=e.target.closest("[data-pager]");if(!btn||btn.disabled)return;const key=btn.dataset.pager;pagerState[key]=Number(btn.dataset.pagerPage)||1;pagerRenderers[key]?.();window.scmSaveF5State?.();/* Chủ sở hữu chốt 12/11/2026: chuyển trang đâu bấm đó, KHÔNG tự cuộn (trước đây cuộn tới đầu khung chứa danh sách) */});
pagerRenderers.recent=()=>renderOverview();pagerRenderers.backups=()=>loadFullBackups(true);pagerRenderers["items-Skill-projects"]=()=>renderItems();pagerRenderers["items-Skill-knowledge"]=()=>renderItems();pagerRenderers["items-Skill-guides"]=()=>renderItems();pagerRenderers["items-Skill-rules"]=()=>renderItems();pagerRenderers["items-Skill-skills"]=()=>renderItems();pagerRenderers["items-Skill-tasks"]=()=>(window.renderAiItems&&window.renderAiItems());pagerRenderers["items-Tool"]=()=>renderItems();pagerRenderers.archive=()=>renderArchive();pagerRenderers.trash=()=>renderTrash();
/* lưu và khôi phục số trang & vị trí cuộn qua F5 bằng sessionStorage (riêng từng tab trình duyệt, không làm rối URL) */
(function initF5SessionState(){
 const KEY="scm_f5_state_v1";
 const curRoute=()=>(location.hash||"").replace(/^#/,"");
 let saved=null;
 try{saved=JSON.parse(sessionStorage.getItem(KEY)||"null")}catch(e){saved=null}
 const sameRoute=!!(saved&&typeof saved==="object"&&saved.route===curRoute());
 const boot={
  route:curRoute(),
  activityPage:sameRoute?Math.max(1,Number(saved.pages?._activity)||1):1,
  scrollContent:sameRoute?Math.max(0,Number(saved.scrollContent)||0):0,
  scrollViewer:saved&&saved.scrollViewer&&saved.scrollViewer.docId?saved.scrollViewer:null,
  tk:sameRoute&&saved.tk?saved.tk:null
 };
 if(sameRoute&&saved.pages&&typeof saved.pages==="object"){
  Object.entries(saved.pages).forEach(([k,v])=>{if(k!=="_activity"&&Number(v)>=1)pagerState[k]=Math.floor(Number(v));});
 }
 window.__scmBoot=boot;
 let scrollRestoring=boot.scrollContent>0,viewerUserScrolled=false,saveT=null,settleT=null;
 const stopContentRestore=()=>{scrollRestoring=false;boot.scrollContent=0;if(settleT){clearTimeout(settleT);settleT=null;}};
 window.scmClearContentScroll=stopContentRestore;
 window.scmClearViewerScroll=()=>{boot.scrollViewer=null;saveNow();};
 function saveNow(){
  try{
   const pages={};
   Object.entries(pagerState).forEach(([k,v])=>{if(Number(v)>1)pages[k]=Math.floor(Number(v));});
   if(typeof activityPage!=="undefined"&&activityPage>1)pages._activity=activityPage;
   const c=document.querySelector(".content"),vm=document.getElementById("skill-view-modal"),vc=document.getElementById("skill-view-content"),tkb=document.getElementById("tk-board");
   const docId=(vm&&!vm.classList.contains("hidden")&&vm.dataset.docId)?vm.dataset.docId:"";
   const cols=tkb?[...tkb.querySelectorAll(".tk-col-cards")].map(el=>Math.round(el.scrollTop)):[];
   const tk=(tkb&&tkb.querySelector(".tk-col"))?{l:Math.round(tkb.scrollLeft),cols}:(boot.tk||null);
   const payload={
    route:curRoute(),
    pages,
    scrollContent:scrollRestoring?boot.scrollContent:(c?Math.round(c.scrollTop):0),
    scrollViewer:docId?{docId,top:vc?Math.round(vc.scrollTop):0}:null,
    tk
   };
   sessionStorage.setItem(KEY,JSON.stringify(payload));
  }catch(e){}
 }
 const scheduleSave=()=>{if(saveT)return;saveT=setTimeout(()=>{saveT=null;saveNow();window.scmSnap?.schedule();},150);};
 window.scmSaveF5State=saveNow;
 window.scmTopProgress=(()=>{
  let active=0,spin=0,bootOpen=true,doneT=null,lastW=0,creepT=null,booted=false;   /* booted = lượt nạp đầu (F5) đã xong, từ đó thanh không bật theo các lần nạp tab nữa */
  const bar=()=>document.getElementById("scm-top-progress");
  const fill=()=>bar()?.firstElementChild;
  const btn=()=>document.getElementById("refresh-btn");
  function setWidth(w){lastW=parseFloat(w);const f=fill();if(f)f.style.transform="scaleX("+(parseFloat(w)/100)+")";}   /* transform chạy trên GPU nên mượt cả khi trang đang dựng */
  function syncSpin(){const b=btn();if(b)b.classList.toggle("is-spinning",spin>0);}
  function show(withSpin){
   if(doneT){clearTimeout(doneT);doneT=null;}
   const b=bar();if(!b)return;
   if(!b.classList.contains("is-active")){const f0=fill();if(f0)f0.classList.remove("creep");setWidth("18%");void b.offsetWidth;b.classList.add("is-active");}
   requestAnimationFrame(()=>{
    if(lastW>=85||creepT)return;
    const f=fill();if(!f)return;
    f.classList.remove("creep2");f.classList.add("creep");setWidth("85%");   /* pha 1 chạy đều tới 85% trong 1,1s (bằng thời gian tải F5), không có đoạn nhanh rồi đứng */
    creepT=setTimeout(()=>{const g=fill();if(g&&(active>0||bootOpen)){g.classList.remove("creep");g.classList.add("creep2");setWidth("95%");}},1100);   /* pha 2 bò chậm tới 95% nếu tải còn lâu */
   });
   if(withSpin){spin++;syncSpin();}
  }
  function hide(withSpin){
   if(withSpin)spin=Math.max(0,spin-1);
   syncSpin();
   if(active>0||bootOpen)return;
   booted=true;
   clearTimeout(creepT);creepT=null;
   const fe=fill();if(fe){fe.classList.remove("creep");fe.classList.remove("creep2");}
   setWidth("100%");
   doneT=setTimeout(()=>{const b=bar();if(b)b.classList.remove("is-active");setTimeout(()=>{if(active<=0&&!bootOpen)setWidth("0%");},240);},140);
  }
  setTimeout(()=>{bootOpen=false;hide(false);},950);
  return {
   start(withSpin=false){active++;if(booted&&!withSpin)return;show(withSpin);},   /* sau F5 chỉ nút Làm mới (withSpin) mới bật thanh */
   end(withSpin=false){active=Math.max(0,active-1);if(active<=0)bootOpen=false;hide(withSpin);},
   wrap(p,withSpin=false){if(!p||typeof p.finally!=="function")return p;this.start(withSpin);return p.finally(()=>this.end(withSpin));},
   bootSettled(){bootOpen=false;hide(false);}
  };
 })();
 window.scmSnap=(()=>{
  const SNAP_KEY="scm_f5_snap_v1:"+window.liteLanguage.code;
  const CSS_KEY="scm_snap_css_"+(window.__SCM_ASSET_VER||"v1");
  let snapT=null,bootDone=false,lifted=false;
  /* dọn khóa CSS cũ (khác bản hiện tại); khi đầy bộ nhớ thì bỏ cache SWR nặng để ảnh chụp F5 luôn ghi được */
  function dropOldCss(){
   try{const ks=[];for(let i=0;i<sessionStorage.length;i++){const k=sessionStorage.key(i);if(k&&k.indexOf("scm_snap_css_")===0&&k!==CSS_KEY)ks.push(k);}ks.forEach(k=>sessionStorage.removeItem(k));}catch(e){}
  }
  function freeSwr(){
   try{const ks=[];for(let i=0;i<sessionStorage.length;i++){const k=sessionStorage.key(i);if(k&&k.indexOf("scm_swr_v1:")===0)ks.push(k);}ks.forEach(k=>sessionStorage.removeItem(k));}catch(e){}
  }
  function setSafe(k,v){
   try{sessionStorage.setItem(k,v);return true;}catch(e){}
   dropOldCss();
   try{sessionStorage.setItem(k,v);return true;}catch(e){}
   freeSwr();
   try{sessionStorage.setItem(k,v);return true;}catch(e){return false;}
  }
  /* dấu vân CSS (băm) để biết CSS đã đổi chưa; khóa riêng, không bắt đầu bằng scm_snap_css_ nên dropOldCss không xóa nhầm */
  const SIG_KEY="scm_snapsig_"+(window.__SCM_ASSET_VER||"v1");
  let cssChecked=false;
  function hashStr(t){let h=5381;for(let i=0;i<t.length;i++)h=((h<<5)+h+t.charCodeAt(i))|0;return (h>>>0).toString(36)+":"+t.length;}
  function saveCss(){
   if(cssChecked)return;   /* mỗi lần tải trang chỉ kiểm một lần */
   try{
    dropOldCss();
    let raw="";
    for(let i=0;i<document.styleSheets.length;i++){
     const sh=document.styleSheets[i];
     try{const rules=sh.cssRules;for(let j=0;j<rules.length;j++)raw+=rules[j].cssText+"\n";}catch(_e){}
    }
    if(!raw)return;
    cssChecked=true;
    const sig=hashStr(raw);
    /* ảnh chụp CSS chỉ giữ khi dấu vân khớp: đổi màu hay CSS mà không đổi __SCM_ASSET_VER thì ảnh chụp tự được ghi lại, F5 không còn nháy màu cũ */
    if(sessionStorage.getItem(CSS_KEY)&&sessionStorage.getItem(SIG_KEY)===sig)return;
    const rewritten=raw
     .replace(/(^|[\s,}(+~>])(?::root|html)(?=[:.\[\s,{>+~])/g,"$1.scm-snap-root")
     .replace(/(^|[\s,}(+~>])body(?=[:.\[\s,{>+~])/g,"$1.scm-snap-body");
    const base=":host{position:fixed;inset:0;z-index:99998;pointer-events:none;display:block;font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:var(--text);background:var(--bg)}.scm-snap-root,.scm-snap-body{width:100%;height:100%;margin:0;background:var(--bg);color:var(--text)}.scm-snap-root *,.scm-snap-root *::before,.scm-snap-root *::after{animation:none!important;transition:none!important}#scm-top-progress{display:none!important}";
    if(setSafe(CSS_KEY,base+"\n"+rewritten))setSafe(SIG_KEY,sig);
   }catch(e){}
  }
  function syncForms(orig,clone){
   const oInps=orig.querySelectorAll("input,textarea,select");
   const cInps=clone.querySelectorAll("input,textarea,select");
   for(let i=0;i<oInps.length&&i<cInps.length;i++){
    const o=oInps[i],c=cInps[i];
    if(o.tagName==="INPUT"){
     if(o.type==="checkbox"||o.type==="radio"){if(o.checked)c.setAttribute("checked","");else c.removeAttribute("checked");}
     else c.setAttribute("value",o.value||"");
    }else if(o.tagName==="TEXTAREA"){
     c.textContent=o.value||"";
    }else if(o.tagName==="SELECT"){
     const opts=c.querySelectorAll("option");
     for(let k=0;k<opts.length;k++){if(k===o.selectedIndex)opts[k].setAttribute("selected","");else opts[k].removeAttribute("selected");}
    }
   }
  }
  function cloneClean(el){
   if(!el)return"";
   const cl=el.cloneNode(true);
   cl.querySelectorAll("script").forEach(s=>s.remove());
   syncForms(el,cl);
   return cl.outerHTML;
  }
  function saveNowSnap(){
   if(!bootDone||typeof state==="undefined"||!state._loadedOnce)return;
   try{
    saveCss();
    const shell=document.querySelector(".shell");if(!shell)return;
    const sp=new URLSearchParams(location.search);
    const docParam=sp.get("doc"),cvParam=sp.get("cv");
    const vm=docParam?document.getElementById("skill-view-modal"):null;
    const tm=cvParam?document.getElementById("tk-modal"):null;
    if(docParam&&(!vm||vm.classList.contains("hidden")||vm.querySelector(".loading")))return;
    if(cvParam&&(!tm||tm.classList.contains("hidden")||tm.querySelector(".loading")))return;
    let html=cloneClean(shell);
    if(vm&&!vm.classList.contains("hidden"))html+=cloneClean(vm);
    if(tm&&!tm.classList.contains("hidden"))html+=cloneClean(tm);
    const c=document.querySelector(".content");
    const vc=document.getElementById("skill-view-content");
    const tkm=tm?(tm.querySelector(".modal-body")||tm.querySelector(".modal")):null;
    const tkb=document.getElementById("tk-board");
    const cTop=scrollRestoring?boot.scrollContent:(c?Math.round(c.scrollTop):0);
    const sc=c?[cTop,Math.round(c.scrollLeft)]:null;
    const cols=tkb?[...tkb.querySelectorAll(".tk-col-cards")].map(el=>Math.round(el.scrollTop)):(boot.tk&&Array.isArray(boot.tk.cols)?boot.tk.cols:[]);
    const rootCls=document.documentElement.className.replace(/\b(?:route-boot|boot-overlay|counts-pending|filter-counts-pending|is-sorting)\b/g,"").replace(/\s+/g," ").trim();
    const payload={
     ver:window.__SCM_ASSET_VER||"v1",
     url:location.pathname+location.search+location.hash,
     at:Date.now(),
     rootCls,
     theme:document.documentElement.getAttribute("data-theme")||"",
     html,
     sc,
     sv:vc?Math.round(vc.scrollTop):0,
     stm:tkm?Math.round(tkm.scrollTop):0,
     stb:tkb?Math.round(tkb.scrollLeft):(boot.tk?boot.tk.l||0:0),
     cols
    };
    setSafe(SNAP_KEY,JSON.stringify(payload));
   }catch(e){}
  }
  function schedule(){if(!bootDone)return;if(snapT)clearTimeout(snapT);snapT=setTimeout(()=>{snapT=null;saveNowSnap();},80);}
  function lift(){
   if(lifted)return;
   lifted=true;bootDone=true;
   const cur=document.getElementById("scm-snap-curtain");
   if(cur)cur.remove();
   window.__scmHasCurtain=false;
   saveCss();
   schedule();
  }
  function applySync(){
   if(typeof window.tkAutoFitCols==="function")try{window.tkAutoFitCols();}catch(_e){}
   window.scmRestoreTaskScrollsSync?.();
   window.scmRestoreContentScrollSync?.();
  }
  function finishBoot(){
   requestAnimationFrame(()=>{
    applySync();
    requestAnimationFrame(()=>{
     applySync();
     requestAnimationFrame(()=>{
      applySync();
      lift();
      if(window.scmTopProgress)setTimeout(()=>window.scmTopProgress.bootSettled(),40);
     });
    });
   });
  }
  return {save:saveNowSnap,schedule,saveCss,lift,finishBoot};
 })();
 window.scmRenderListLoading=function(listSel,pagerSel,msg){const h=document.querySelector(listSel);if(h)h.innerHTML='<div class="loading">'+esc(msg||CHU.dangTai)+'</div>';if(pagerSel){const p=document.querySelector(pagerSel);if(p){p.innerHTML="";mirrorPagerTop(p);}}};
 window.scmSaveNavCount=function(id,val){if(!id)return;try{const c=JSON.parse(localStorage.getItem("scm_nav_counts_v1")||"{}");c[id]=String(val);localStorage.setItem("scm_nav_counts_v1",JSON.stringify(c));document.documentElement.classList.remove("counts-pending");}catch(e){}};
 window.scmSaveFilterCounts=function(routeKey,map){if(!routeKey||!map)return;try{const c=JSON.parse(localStorage.getItem("scm_filter_counts_v1")||"{}");c[routeKey]=Object.assign({},c[routeKey]||{},map);localStorage.setItem("scm_filter_counts_v1",JSON.stringify(c));document.documentElement.classList.remove("filter-counts-pending");}catch(e){}};
 window.scmSwr={
  get(k,maxAge=1800000){try{const raw=sessionStorage.getItem("scm_swr_v1:"+window.liteLanguage.code+":"+k);if(!raw)return null;const obj=JSON.parse(raw);if(!obj||(maxAge&&Date.now()-(obj.t||0)>maxAge))return null;return obj.v??null;}catch(e){return null;}},
  set(k,v){try{sessionStorage.setItem("scm_swr_v1:"+window.liteLanguage.code+":"+k,JSON.stringify({t:Date.now(),v}));}catch(e){}},
  sameDom(el,html){if(!el)return false;if(el._awmHtml===html&&el.children.length>0)return true;el._awmHtml=html;return false;}
 };
 window.scmSlimItem=function(x){if(!x||typeof x!=="object")return x;const o=Object.assign({},x);delete o.history;delete o.history_json;delete o.content;return o;};
 window.scmItemsSig=function(items,arch,tr,rev){return JSON.stringify([rev||"",items.length,arch.length,tr.length,items.slice(0,15).map(x=>x.id+":"+x.updated_at+":"+(x.pinned||0)+":"+(x.pin_order||0)+":"+(x.pin_locked||0)+":"+(x.name||"")),arch.slice(0,5).map(x=>x.id+":"+x.updated_at),tr.slice(0,5).map(x=>x.id+":"+x.updated_at)]);};
 window.scmRestoreContentScrollSync=()=>{
  if(!scrollRestoring||boot.scrollContent<=0||window.scmMemoryBootReady&&window.__scmHasCurtain)return;
  const c=document.querySelector(".content");if(!c)return;
  if(!settleT)settleT=setTimeout(stopContentRestore,1600);
  const target=boot.scrollContent;
  if(c.scrollHeight>c.clientHeight+2){
   if(Math.abs(c.scrollTop-target)>1)c.scrollTo({top:target,left:0,behavior:"instant"});
   if(c.scrollTop>=target-8&&document.readyState==="complete"&&state._loadedOnce)stopContentRestore();
  }
 };
 window.scmRestoreContentScroll=()=>{
  window.scmRestoreContentScrollSync();
  if(!scrollRestoring||boot.scrollContent<=0)return;
  requestAnimationFrame(window.scmRestoreContentScrollSync);
 };
 window.scmRestoreViewerScroll=(docId,linksPromise)=>{
  const c=document.getElementById("skill-view-content");if(!c)return;
  const sv=boot.scrollViewer;
  if(!sv||sv.docId!==docId||!(sv.top>0)){c.scrollTop=0;return;}
  viewerUserScrolled=false;
  const top=sv.top;
  const apply=()=>{if(!viewerUserScrolled&&c.isConnected)c.scrollTo({top,left:0,behavior:"instant"});};
  requestAnimationFrame(apply);
  Promise.resolve(linksPromise).catch(()=>{}).finally(()=>{
   requestAnimationFrame(()=>{apply();boot.scrollViewer=null;});
  });
 };
 window.addEventListener("beforeunload",()=>{saveNow();window.scmSnap?.save();});
 window.addEventListener("pagehide",()=>{saveNow();window.scmSnap?.save();});
 document.addEventListener("DOMContentLoaded",()=>{
  const c=document.querySelector(".content");
  if(c){
   c.addEventListener("scroll",()=>{if(!scrollRestoring)scheduleSave();},{passive:true});
   ["wheel","touchstart","mousedown"].forEach(ev=>c.addEventListener(ev,()=>{if(scrollRestoring)stopContentRestore();},{passive:true}));
   document.addEventListener("keydown",e=>{if(!scrollRestoring)return;if(/^(PageUp|PageDown|Home|End|ArrowUp|ArrowDown| )$/.test(e.key)&&!/^(INPUT|TEXTAREA|SELECT)$/.test(e.target?.tagName||""))stopContentRestore();},{passive:true});
  }
  const vc=document.getElementById("skill-view-content");
  if(vc){
   vc.addEventListener("scroll",scheduleSave,{passive:true});
   ["wheel","touchstart","mousedown"].forEach(ev=>vc.addEventListener(ev,()=>{viewerUserScrolled=true;},{passive:true}));
  }
  document.addEventListener("scroll",e=>{const t=e.target;if(t&&t.classList&&(t.classList.contains("tk-col-cards")||t.classList.contains("modal")||t.id==="tk-board"))window.scmSnap?.schedule();},{passive:true,capture:true});
  const ready=window.__scmHasCurtain&&window.scmMemoryBootReady;
  if(ready)ready.then(window.scmSnap.finishBoot);
  else window.scmSnap?.finishBoot();
 });
})();
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
function applyThemePreference(mode){const selected=["dark","light","auto"].includes(mode)?mode:"auto";if(selected==="auto")document.documentElement.removeAttribute("data-theme");else document.documentElement.setAttribute("data-theme",selected);const select=$("#theme-select");if(select&&select.value!==selected)select.value=selected;try{localStorage.setItem(BRAND.KEY.THEME,selected)}catch(e){}}
(function initThemePreference(){let saved="auto";try{saved=localStorage.getItem(BRAND.KEY.THEME)||"auto"}catch(e){}applyThemePreference(saved);document.addEventListener("change",e=>{if(e.target?.id==="theme-select")applyThemePreference(e.target.value)})})();
const NGUONG_TAI_NGUYEN={cpu:[50,80],ram:[300,600]};   /* [vàng, đỏ] theo cách Giám sát hoạt động của Apple: CPU là % của MỘT nhân (100 là dùng hết một nhân), RAM là MB; dưới mức vàng giữ xám như chữ chân trang */
function mucTaiNguyen(loai,v){const n=NGUONG_TAI_NGUYEN[loai];return v==null?"":v>=n[1]?"is-bad":v>=n[0]?"is-warn":""}
function updateFooterResource(r){
 const el=$("#footer-resource");if(!el)return;
 if(!r||r.rss_mb==null){el.hidden=true;return}
 const nhan=Math.max(1,r.cpu_cores||1),cpu=r.cpu_percent==null?"–":r.cpu_percent.toLocaleString(window.liteLanguage.locale,{maximumFractionDigits:r.cpu_percent<10?1:0})+"%",
  ram=r.rss_mb>=1024?(r.rss_mb/1024).toLocaleString(window.liteLanguage.locale,{maximumFractionDigits:1})+" GB":Math.round(r.rss_mb)+" MB",
  fmt=x=>x==null?"?":x.toLocaleString(window.liteLanguage.locale,{maximumFractionDigits:1});
 el.hidden=false;el.removeAttribute("title");
 el.textContent="";
 for(const [nhanChu,gia,muc] of [[CHU.chanTrangCpu,cpu,mucTaiNguyen("cpu",r.cpu_percent)],[CHU.chanTrangRam,ram,mucTaiNguyen("ram",r.rss_mb)]]){const sp=document.createElement("span"),b=document.createElement("b");sp.append(nhanChu+": ");b.textContent=gia;if(muc)b.className=muc;sp.append(b);if(el.childNodes.length)el.append("·");el.append(sp)}
}
let _healthBusy=false;
async function updateWorkspaceHealth(){
 if(_healthBusy || Date.now() < window.liteConfirmationUntil)return;
 const badge=$("#workspace-health-indicator"),localCard=$(".local-card");if(!badge&&!localCard)return;
 _healthBusy=true;
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),2500);
 try{
  const response=await fetch("/api/health",{cache:"no-store",signal:controller.signal});
  if(!response.ok)throw new Error("HTTP "+response.status);
  const health=await response.json();if(health.ok!==true)throw new Error("Health check failed");updateFooterResource(health.resource);
  const problems=Array.isArray(health.source_problems)?health.source_problems:[],srcBad=health.sources_ok===false||problems.length>0,sub=$("#local-card-sub");
  if(srcBad){
   /* máy chủ trả lời nhưng thư mục nguồn lỗi: đỏ, ghi rõ thư mục nào */
   const why=problems.map(p=>p.name+": "+p.reason).join("; ")||CHU.coVanDe;
   badge?.classList.remove("status-checking","status-healthy");badge?.classList.add("status-error");
   localCard?.classList.remove("status-checking","status-healthy");localCard?.classList.add("status-error");
   if(sub)sub.textContent=CHU.thuMucNguonCoVanDe2;
   if(localCard){localCard.title=CHU.thuMucNguonCoVanDe+why;localCard.setAttribute("aria-label",CHU.canhBaoThuMucNguonCo+why)}
   if(badge){badge.title=CHU.thuMucNguonCoVanDe+why}
  }else{
   badge?.classList.remove("status-checking","status-error");badge?.classList.add("status-healthy");
   localCard?.classList.remove("status-checking","status-error");localCard?.classList.add("status-healthy");
   if(sub)sub.textContent=CHU.c127001ChiTrong;
   if(badge){badge.removeAttribute("title");badge.setAttribute("aria-label",CHU.mayChuCoreDangHoat)}
   if(localCard){localCard.removeAttribute("title");localCard.setAttribute("aria-label",CHU.mayChuCoreDangHoat)}
  }
  if(health.items_rev){
    if(state.itemsRev && state.itemsRev !== health.items_rev){
      const prevIds = new Set([...(state.items||[]), ...(state.archived||[]), ...(state.trash||[])].map(x=>x.id));
      state.itemsRev = health.items_rev;
      loadAll().then(()=>{
        const hasNewMd = (state.items||[]).some(x=>x.type==="Skill" && !prevIds.has(x.id));
        if(hasNewMd) toast(CHU.tuDongCapNhatTepMoi);
      });
    } else {
      state.itemsRev = health.items_rev;
    }
  }
 }catch(error){
  if(Date.now() < window.liteConfirmationUntil)return;
  badge?.classList.remove("status-checking","status-healthy");badge?.classList.add("status-error");
  localCard?.classList.remove("status-checking","status-healthy");localCard?.classList.add("status-error");
  const sub2=$("#local-card-sub");if(sub2)sub2.textContent=CHU.khongPhanHoi;
  if(badge){badge.title=CHU.khongNhanDuocPhanHoiTu2;badge.setAttribute("aria-label",CHU.canhBaoMayChuCore)}
  if(localCard){localCard.title=CHU.khongNhanDuocPhanHoiTu;localCard.setAttribute("aria-label",CHU.canhBaoMayChuCore)}
 }finally{clearTimeout(timeout);_healthBusy=false}
}
updateWorkspaceHealth();setInterval(()=>{if(!document.hidden)updateWorkspaceHealth()},3000);
const state={page:"overview",type:"Skill",skillTab:"skills",items:[],archived:[],trash:[],query:"",sort:"updated",itemsRev:"",pendingDelete:null,toastTimer:null,_loadedOnce:false,_apiLoadedOnce:false,_fromCache:false,_swrSig:""};
try{const _ci=window.scmSwr?.get("items_all");if(_ci&&Array.isArray(_ci.items)){state.items=_ci.items;state.archived=Array.isArray(_ci.archived)?_ci.archived:[];state.trash=Array.isArray(_ci.trash)?_ci.trash:[];state.itemsRev=_ci.itemsRev||"";state._loadedOnce=true;state._fromCache=true;state._swrSig=window.scmItemsSig(state.items,state.archived,state.trash,state.itemsRev);}}catch(e){}
const typeMeta={Skill:{icon:"✳",label:CHU.kyNang,plural:CHU.kyNang,subtitle:CHU.quanLyRiengKhoKienThuc},Tool:{icon:"⌘",label:CHU.congCuKetNoi,plural:CHU.congCuKetNoi,subtitle:CHU.ketNoiCacCongCuNgoai}};
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
const ICONS={"◉":"eye","↓":"download","✎":"edit","▣":"copy","▱":"archive","♲":"trash","↶":"undo","⌫":"trash","⌁":"zap","▶":"play","Ⅱ":"pause"};
function ico(n){return '<svg class="ico" aria-hidden="true"><use href="#i-'+n+'"/></svg>'}
function decorateIcons(html){return String(html).replace(/>(◉|↓|✎|▣|▱|♲|↶|⌫|⌁|▶|Ⅱ) /g,(m,g)=>">"+ico(ICONS[g])+" ")}
function renderSkillMarkdown(src){
 let text=String(src==null?"":src).replace(/\r\n?/g,"\n"),meta="";
 const fm=text.match(/^---\n([\s\S]*?)\n---[ \t]*(?:\n|$)/);
 if(fm){const rows=fm[1].split("\n").map(l=>l.match(/^([A-Za-z0-9_-]+):\s*(.*)$/)).filter(Boolean);if(rows.length&&rows.some(r=>r[1]==="nguon")){const ttl=((rows.find(r=>r[1]==="title")||[])[2]||"").replace(/^["']|["']$/g,"").trim();text=text.slice(fm[0].length);if(ttl)text=text.replace(/^\s*#\s+(.+?)\s*(?:\n|$)/,(m0,t)=>t.trim()===ttl?"":m0)}else if(rows.length){meta='<div class="md-meta">'+rows.map(m=>'<div class="md-meta-row"><span>'+esc(m[1])+'</span><p>'+esc(m[2].replace(/^["']|["']$/g,""))+'</p></div>').join("")+'</div>';text=text.slice(fm[0].length)}}
 const codes=[];
 text=text.replace(/^```([^\n]*)\n([\s\S]*?)\n?```[ \t]*$/gm,(_,lang,code)=>{codes.push('<pre'+(lang.trim()?' data-lang="'+esc(lang.trim())+'"':'')+'><code>'+esc(code)+'</code></pre>');return "\u0000"+(codes.length-1)+"\u0000"});
 const inline=s=>esc(s).split(/(`[^`]+`)/g).map((part,i)=>i%2?'<code>'+part.slice(1,-1)+'</code>':part.replace(/\*\*(.+?)\*\*/g,"<strong>$1</strong>").replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g,"$1<em>$2</em>").replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,'<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')).join("");
 const lines=text.split("\n"),out=[];let i=0;
 const isRow=l=>/^\s*\|.*\|\s*$/.test(l),isBlockStart=l=>/^(#{1,4}\s|\s*>|\s*[-*+]\s|\s*\d+[.)]\s|\u0000\d+\u0000$)/.test(l);
 while(i<lines.length){
  const l=lines[i];let m;
  if(!l.trim()){i++;continue}
  if(/^\u0000\d+\u0000$/.test(l.trim())){out.push(codes[Number(l.trim().slice(1,-1))]);i++;continue}
  if(m=l.match(/^(#{1,4})\s+(.+?)\s*#*\s*$/)){const n=m[1].length;out.push("<h"+n+">"+inline(m[2])+"</h"+n+">");i++;continue}
  if(/^\s*([-*_])(\s*\1){2,}\s*$/.test(l)){out.push("<hr>");i++;continue}
  if(/^\s*>/.test(l)){const buf=[];while(i<lines.length&&/^\s*>/.test(lines[i])){buf.push(lines[i].replace(/^\s*>\s?/,""));i++}out.push("<blockquote>"+buf.map(inline).join("<br>")+"</blockquote>");continue}
  if(/^\s*[-*+]\s+/.test(l)||/^\s*\d+[.)]\s+/.test(l)){
   const ordered=/^\s*\d+[.)]\s+/.test(l),re=ordered?/^\s*\d+[.)]\s+/:/^\s*[-*+]\s+/,items=[];
   while(i<lines.length&&re.test(lines[i])){let t=lines[i].replace(re,"");i++;while(i<lines.length&&lines[i].trim()&&/^\s{2,}\S/.test(lines[i])&&!re.test(lines[i])){t+=" "+lines[i].trim();i++}items.push(t)}
   out.push((ordered?"<ol>":"<ul>")+items.map(t=>{const c=t.match(/^\[([ xX])\]\s+(.*)$/);return c?'<li class="task'+(c[1]===" "?"":" done")+'">'+inline(c[2])+"</li>":"<li>"+inline(t)+"</li>"}).join("")+(ordered?"</ol>":"</ul>"));continue}
  if(isRow(l)&&i+1<lines.length&&/^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(lines[i+1])){
   const cells=r=>r.trim().replace(/^\||\|$/g,"").split("|").map(c=>c.trim()),head=cells(l),rows=[];i+=2;
   while(i<lines.length&&isRow(lines[i])){rows.push(cells(lines[i]));i++}
   out.push('<div class="md-table"><table><thead><tr>'+head.map(c=>"<th>"+inline(c)+"</th>").join("")+"</tr></thead><tbody>"+rows.map(r=>"<tr>"+r.map(c=>"<td>"+inline(c)+"</td>").join("")+"</tr>").join("")+"</tbody></table></div>");continue}
  const buf=[];
  while(i<lines.length&&lines[i].trim()&&!isBlockStart(lines[i])&&!isRow(lines[i])){buf.push(lines[i].trim());i++}
  if(!buf.length){buf.push(l.trim());i++}
  out.push("<p>"+buf.map(inline).join("<br>")+"</p>")
 }
 return meta+out.join("\n")
}
function fmtDate(s){if(!s)return "—";try{const d=new Date(s);if(isNaN(d.getTime()))return s;return d.toLocaleTimeString(window.liteLanguage.locale,{timeStyle:"short"})+" · "+d.toLocaleDateString(window.liteLanguage.locale,{dateStyle:"medium"})}catch(e){return s}}   /* có chấm giữa giờ và ngày */
function formatFullDate(s){if(s&&window.liteLanguage.code==="en")return fmtDate(s);if(!s)return"";const d=new Date(s);if(isNaN(d.getTime()))return String(s);const pad=n=>String(n).padStart(2,"0");return `${pad(d.getHours())}:${pad(d.getMinutes())} · ${pad(d.getDate())}/${pad(d.getMonth()+1)}/${d.getFullYear()}`;}
window.formatFullDate=formatFullDate;
function englishAge(seconds, hoursPerDay=24){
 if(seconds < 60)return "Just now";
 const [scale,unit]=seconds<3600?[60,"minute"]:seconds<hoursPerDay*3600?[3600,"hour"]:[86400,"day"];
 return new Intl.RelativeTimeFormat("en").format(-Math.floor(seconds/scale),unit);
}
function relative(s){if(!s)return "";let sec=Math.max(0,Math.floor((Date.now()-new Date(s).getTime())/1000));if(!Number.isFinite(sec))return "—";if(window.liteLanguage.code==="en")return englishAge(sec);if(sec<60)return "Vừa xong";if(sec<3600)return Math.floor(sec/60)+CHU.phutTruoc;if(sec<86400)return Math.floor(sec/3600)+CHU.gioTruoc;return Math.floor(sec/86400)+CHU.ngayTruoc}
async function api(url,options={}){let response;try{response=await fetch(url,{...options,headers:{"Content-Type":"application/json","X-Lite-Language":window.liteLanguage.code,...(options.headers||{})}})}catch(err){throw new Error(err&&err.name==="AbortError"?CHU.mayChuPhanHoiQuaLau:CHU.matKetNoiMayChu)}let data={};try{data=await response.json()}catch(e){}if(!response.ok)throw new Error(data.error||("HTTP "+response.status));return data}
/* Cơ chế đo khung chứa thực tế, tự động đồng bộ biến CSS cho mọi thành phần nổi */
const PAGE_CONTAINER_MAP = {
  overview: "#overview-page",
  "shared-data": "#shared-data-page",
  Skill: "#skill-page",
  Tool: "#tool-page",
  tasks: "#tasks-page",
  memory: "#memory-page",
  graph: "#graph-page",
  archive: "#archive-page",
  trash: "#trash-page",
  activity: "#activity-page",
  backups: "#backups-page"
};

function updateLayoutMeasurements() {
  const root = document.documentElement;
  const isMobile = window.innerWidth <= 720;
  const sb = document.querySelector("#sidebar");

  let sbRight = 0;
  if (!isMobile && sb && sb.offsetParent !== null) {
    const sbRect = sb.getBoundingClientRect();
    if (sbRect.width > 0 && sbRect.right > 0) {
      sbRight = Math.round(sbRect.right);
    }
  }

  const curPage = (window.state && window.state.page) || "overview";
  const sel = PAGE_CONTAINER_MAP[curPage] || ".main";
  const pageEl = document.querySelector(sel);

  let contentLeft = sbRight;
  let contentWidth = Math.max(0, Math.round(window.innerWidth - sbRight));
  if (pageEl && pageEl.offsetParent !== null) {
    const pRect = pageEl.getBoundingClientRect();
    if (pRect.width > 0) {
      contentLeft = Math.max(sbRight, Math.round(pRect.left));
      contentWidth = Math.round(pRect.width);
    }
  }
  const contentCenter = Math.round(contentLeft + contentWidth / 2);

  let activeLeft = contentLeft;
  let activeWidth = contentWidth;
  let activeCenter = contentCenter;

  const activeModal = document.querySelector(
    ".modal-backdrop:not(.hidden) .modal, #tk-modal:not(.hidden) .modal, .uni-modal-backdrop:not(.hidden) .uni-modal"
  );
  if (activeModal && activeModal.offsetParent !== null) {
    const mRect = activeModal.getBoundingClientRect();
    if (mRect.width > 0) {
      activeLeft = Math.round(mRect.left);
      activeWidth = Math.round(mRect.width);
      activeCenter = Math.round(mRect.left + mRect.width / 2);
    }
  }

  root.style.setProperty("--sidebar-w", sbRight + "px");
  root.style.setProperty("--noidung-trai", contentLeft + "px");
  root.style.setProperty("--noidung-rong", contentWidth + "px");
  root.style.setProperty("--noidung-giua", contentCenter + "px");
  root.style.setProperty("--khung-hoatdong-trai", activeLeft + "px");
  root.style.setProperty("--khung-hoatdong-rong", activeWidth + "px");
  root.style.setProperty("--khung-hoatdong-giua", activeCenter + "px");
}
window.updateLayoutMeasurements = updateLayoutMeasurements;

function toast(message, error = false, actionLabel = "", actionFn = null) {
  let container = $("#toast");
  if (!container) return;
  updateLayoutMeasurements();

  if (actionLabel && typeof actionFn === "function") {
    container.querySelectorAll(".toast-item.has-action").forEach(el => el.remove());
  }

  const item = document.createElement("div");
  item.className = "toast-item" + (error ? " error" : "") + (actionLabel ? " has-action" : "");
  const cleanMsg = String(message || "").replace(/\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\.\d+)?(?:Z|[+-]\d{2}:\d{2})?\b/g, m => {
    try {
      const d = new Date(m);
      if (isNaN(d.getTime())) return m;
      return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
    } catch (e) { return m; }
  });
  const span = document.createElement("span");
  span.className = "toast-text";
  /* Thông báo ngắn: không dấu chấm cuối, không ký hiệu ✓ đầu (quy tắc ); dấu ba chấm và chấm giữa câu giữ nguyên */
  span.textContent = cleanMsg.replace(/^✓\s*/, "").replace(/([^.])\.\s*$/, "$1");
  item.appendChild(span);

  if (actionLabel && typeof actionFn === "function") {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "toast-action-btn";
    btn.textContent = actionLabel;
    btn.onclick = async (e) => {
      e.stopPropagation();
      item.remove();
      if (!container.children.length) container.className = "toast";
      updateLayoutMeasurements();
      await actionFn();
    };
    item.appendChild(btn);
  }

  item.onclick = (e) => {
    e.stopPropagation();
    item.remove();
    if (!container.children.length) container.className = "toast";
    updateLayoutMeasurements();
  };

  while (container.children.length >= 4) {
    container.firstChild.remove();
  }
  container.appendChild(item);
  container.className = "toast show" + (error ? " error" : "");

  setTimeout(() => {
    item.remove();
    if (!container.children.length) {
      container.className = "toast";
    }
    updateLayoutMeasurements();
  }, error ? 7000 : (actionLabel ? 8000 : 4000));   /* thông báo có nút (Hoàn tác) hiện 8 giây */
}
window.toast = toast;
let actionDialogResolve=null,actionDialogPreviousFocus=null,currentActionDialogOpts=null;
function actionDialogSvg(type){if(typeof type==="string"&&type.trim().startsWith("<svg"))return type;const s=String(type||"").toLowerCase();if(s==="trash"||s==="🗑"){return'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>'}if(s==="unlink"||s==="⌫"||s==="link-slash"){return'<svg viewBox="0 0 24 24" aria-hidden="true"><use href="#i-link"/></svg>'}if(s==="warning"||s==="!"||s==="alert"){return'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 2 20h20L12 3ZM12 10v4M12 17.2v.01"/></svg>'}if(s==="check"||s==="✓"){return'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>'}if(s==="undo"||s==="restore"||s==="↺"||s==="↶"){return'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7v6h6M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/></svg>'}if(s==="gear"||s==="⚙"){return'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>'}return'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>'}
function closeActionDialog(value=null){const backdrop=$("#action-dialog-backdrop");if(backdrop.classList.contains("hidden"))return;backdrop.classList.add("hidden");document.removeEventListener("keydown",actionDialogKeydown,true);updateLayoutMeasurements();currentActionDialogOpts=null;const resolve=actionDialogResolve;actionDialogResolve=null;if(actionDialogPreviousFocus?.isConnected)actionDialogPreviousFocus.focus();if(resolve)resolve(value)}
function actionDialogKeydown(e){if(e.key==="Escape"){e.preventDefault();e.stopImmediatePropagation();closeActionDialog(null);return}if(e.key==="Tab"){const dialog=document.querySelector(".action-dialog");if(dialog){const focusables=Array.from(dialog.querySelectorAll('button:not(:disabled), input:not(:disabled), [tabindex="0"]')).filter(el=>el.offsetParent!==null);if(focusables.length>0){const first=focusables[0],last=focusables[focusables.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();return}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();return}}}return}if(e.key==="Enter"&&e.target.tagName!=="TEXTAREA"){if(e.target===$("#action-dialog-input")){e.preventDefault();$("#action-dialog-confirm").click();return}if(currentActionDialogOpts?.destructive||currentActionDialogOpts?.tone==="danger"){if(document.activeElement===$("#action-dialog-confirm")){return}if(document.activeElement===$("#action-dialog-cancel")){e.preventDefault();$("#action-dialog-cancel").click();return}e.preventDefault();return}if(document.activeElement===$("#action-dialog-cancel")){e.preventDefault();$("#action-dialog-cancel").click();return}e.preventDefault();$("#action-dialog-confirm").click()}}
function showActionDialog(opts={}){closeActionDialog(null);currentActionDialogOpts=opts;return new Promise(resolve=>{actionDialogResolve=resolve;actionDialogPreviousFocus=document.activeElement;const $id=id=>$("#action-dialog-"+id),backdrop=$("#action-dialog-backdrop"),dialog=document.querySelector(".action-dialog");const iconType=opts.icon||(opts.tone==="danger"||opts.destructive?"trash":"info");$id("icon").innerHTML=actionDialogSvg(iconType);$id("title").textContent=opts.title||CHU.xacNhanThaoTac;const subtitle=(typeof opts.subtitle==="string")?opts.subtitle:(typeof opts.message==="string"?opts.message:"");$id("subtitle").textContent=subtitle;$id("subtitle").classList.toggle("hidden",!subtitle);if(dialog){dialog.setAttribute("aria-describedby",subtitle?"action-dialog-subtitle":"action-dialog-notice-text");dialog.classList.toggle("tone-danger",opts.tone==="danger");dialog.classList.toggle("tone-primary",opts.tone==="primary");dialog.classList.toggle("wide",Boolean(opts.wide||opts.input));dialog.classList.toggle("has-close",Boolean(opts.showClose))}const isTranquil=(opts.noticeTranquil!==false)&&opts.tone!=="danger";const hasNotice=Boolean(opts.notice&&String(opts.notice).trim());$id("notice-text").textContent=hasNotice?opts.notice:"";$id("notice").className="action-dialog-notice"+(opts.tone==="danger"?" danger":opts.tone==="success"?" success":isTranquil?" tranquil":"")+(hasNotice?"":" hidden");$id("confirm-label").textContent=opts.confirmLabel||CHU.dongY;$id("confirm-icon").textContent="";$id("confirm").className=(opts.tone==="danger"||opts.destructive?"danger-btn":"primary")+" action-dialog-submit";$id("cancel").textContent=opts.cancelLabel||CHU.huy;$id("items-label").textContent=opts.itemsLabel||"";$id("items-label").classList.add("hidden");const items=Array.isArray(opts.items)?opts.items:[];$id("items-wrap").classList.toggle("hidden",!items.length);$id("items").className="action-dialog-items"+(opts.destructive||opts.dividerList?" divider-list":"");$id("items").replaceChildren();items.forEach(name=>{const row=document.createElement("div");row.className="action-dialog-item";row.textContent=name;$id("items").appendChild(row)});$id("input-wrap").classList.toggle("hidden",!opts.input);$id("input").value="";$id("input").placeholder=opts.input?.placeholder||"";$id("input-label").textContent=opts.input?.label||CHU.nhapNoiDungXacNhan;$id("input-hint").textContent=opts.input?.hint||"";$id("confirm").disabled=false;$id("confirm").onclick=()=>{if(opts.input&&$id("input").value!==opts.input.expected){$id("input").setCustomValidity(CHU.vuiLongNhapChinhXac+opts.input.expected);$id("input").reportValidity();$id("input").setCustomValidity("");return}closeActionDialog(opts.input?$id("input").value:true)};$id("cancel").onclick=()=>closeActionDialog(null);$id("close").onclick=()=>closeActionDialog(null);backdrop.onclick=e=>{if(e.target===backdrop){if(opts.destructive||opts.tone==="danger")return;closeActionDialog(null)}};backdrop.classList.remove("hidden");updateLayoutMeasurements();document.addEventListener("keydown",actionDialogKeydown,true);requestAnimationFrame(()=>{if(opts.input){$id("input").focus()}else if(opts.focusCancel||opts.tone==="danger"||opts.destructive){$id("cancel").focus()}else{$id("confirm").focus()}})}) }
function customConfirm(opts){return showActionDialog(opts)}
function customTypedConfirm(opts){return showActionDialog({...opts,input:{expected:opts.expected,label:opts.inputLabel||CHU.nhapCumTuXacNhan,placeholder:opts.expected,hint:CHU.nhapDungCumTuDeMo,...opts.input}})}
async function appConfirm(message,opts={}){if(typeof message==="object"&&message!==null){return(await customConfirm(message))===true}const raw=String(message??"").trim();const lines=raw.split("\n").map(s=>s.trim()).filter(Boolean);let title=opts.title;let subtitle=opts.subtitle||opts.body||"";if(!title){if(lines.length>1){title=lines[0].replace(/^[•*-]\s*/,"");subtitle=lines.slice(1).join(" ")}else{title=raw;subtitle=""}}const isDanger=opts.tone==="danger"||/xóa vĩnh viễn|purge|không thể hoàn tác/i.test(raw);const confirmLabel=opts.confirmLabel||CHU.dongY;return(await customConfirm({icon:opts.icon||(isDanger?"trash":/↺|mở lại|khôi phục/i.test(raw)?"undo":"info"),title:title,subtitle:subtitle,tone:isDanger?"danger":(opts.tone||"neutral"),destructive:isDanger,confirmLabel:confirmLabel,notice:opts.notice||""}))===true}
async function appPrompt(message,opts={}){const raw=String(message??"");const match=raw.match(/\bRESTORE\b/);const expected=match?match[0]:(opts.expected||"CONFIRM");const result=await customTypedConfirm({icon:"warning",title:opts.title||CHU.khoiPhucDuLieu,subtitle:opts.subtitle||(CHU.nhap+expected+CHU.deXacNhan),tone:"danger",confirmLabel:opts.confirmLabel||CHU.dongY,expected,input:{expected,placeholder:expected,label:CHU.nhapCumTuXacNhan,hint:CHU.phanBietChuHoaVaDau}});return typeof result==="string"?result:null}
window.customConfirm = customConfirm;
window.customTypedConfirm = customTypedConfirm;
window.appConfirm = appConfirm;
window.appPrompt = appPrompt;
function setToolsSub(sub,syncUrl){
 const next=sub==="mcp"?"mcp":sub==="memory-mcp"?"memory-mcp":"chrome-devtools";
 state.toolsSub=next;
 $$("#tools-subnav [data-tools-sub]").forEach(b=>{const on=b.dataset.toolsSub===next;b.classList.toggle("active",on);b.setAttribute("aria-selected",on?"true":"false")});
 const isTool=state.page==="Tool";
 $("#tools-subnav")?.classList.toggle("hidden",!isTool);
 const showCdh=isTool&&next==="chrome-devtools";
 const showMemMcp=isTool&&next==="memory-mcp";
 const showMcpList=isTool&&next==="mcp";
 $("#tools-mcp-actions")?.classList.toggle("hidden",!showMcpList);
 $("#tools-cdh-actions")?.classList.toggle("hidden",!showCdh);
 $("#chrome-devtools-page")?.classList.toggle("hidden",!showCdh);
 $("#mem-mcp-panel")?.classList.toggle("hidden",!showMemMcp);
 if(isTool){
  $("#list-page .toolbar")?.classList.toggle("hidden",!showMcpList);
  $("#mcp-bulk")?.classList.toggle("hidden",!showMcpList);
  if(!showMcpList)$("#mcp-banner")?.classList.add("hidden");
  $("#item-list")?.classList.toggle("hidden",!showMcpList);
  $("#item-list-pager")?.classList.toggle("hidden",!showMcpList);
  if(!showMcpList)$("#item-list-pager")?._pagerTop?.classList.add("hidden");
  if(showCdh){window.scmChromeDevTools?.onEnter?.();}
  else if(showMemMcp){window.scmChromeDevTools?.onLeave?.();window.scmMemoryMcpLoad?.();}
  else{window.scmChromeDevTools?.onLeave?.();render();}
  if(syncUrl&&!window.__scmBooting&&!window.__scmUrlSyncing&&window.scmUrl){
   const h=showCdh?"tools":showMemMcp?"tools/memory-mcp":"tools/mcp";
   const u=window.scmUrl.build({hash:h,clearParams:["doc","cv"]});
   if(u!==location.pathname+location.search+location.hash)history.replaceState(null,"",u);
  }
 }else{
  $("#list-page .toolbar")?.classList.remove("hidden");
  $("#item-list")?.classList.remove("hidden");
  $("#item-list-pager")?.classList.remove("hidden");
  window.scmChromeDevTools?.onLeave?.();
 }
}
window.setToolsSub=setToolsSub;
$("#tools-subnav")?.addEventListener("click",e=>{const b=e.target.closest("[data-tools-sub]");if(b)setToolsSub(b.dataset.toolsSub,true)});
function setPage(page){
 if(page==="graph"||state.page==="graph")window.scmGraphPage?.(page==="graph");
 document.documentElement.classList.remove("route-boot");
 state.page=page;$$(".nav-item[data-page]").forEach(b=>b.classList.toggle("active",b.dataset.page===page));
 ["graph","overview","list","archive","trash","activity","backups","shared-data","memory"].forEach(p=>{let visible=p==="overview"?page==="overview":p==="list"?["Skill","Tool"].includes(page):p===page;$("#"+p+"-page")?.classList.toggle("hidden",!visible)});
 $("#crumb-current").textContent=window.liteLanguage.code==="en" && $("#sidebar .nav-item.active .nav-text") ? $("#sidebar .nav-item.active .nav-text").textContent : page==="graph"?CHU.sdLienKet:page==="overview"?"Tổng quan":page==="shared-data"?"Kho dữ liệu chung":page==="memory"?CHU.memTieuDe:page==="trash"?"Thùng rác":page==="archive"?"Lưu trữ":page==="activity"?CHU.nhatKyHoatDong:page==="backups"?"Sao lưu dữ liệu":page==="Skill"?({projects:"Dự án",knowledge:"Kho kiến thức",guides:"Hướng dẫn",rules:"Quy tắc",skills:"Kỹ năng"}[state.skillTab]||"Kỹ năng"):typeMeta[page]?.plural||page;$("#sidebar").classList.remove("open");
  if(["Skill","Tool"].includes(page)){state.type=page;$("#list-title").textContent=page==="Tool"?CHU.congCuKetNoi:typeMeta[page].plural;$("#list-subtitle").textContent=page==="Tool"?CHU.ketNoiCacCongCuNgoai:typeMeta[page].subtitle;$("#create-btn").innerHTML=page==="Tool"?ico("plus")+CHU.themMcpServer:"";$("#create-btn").classList.toggle("hidden",page!=="Tool");$("#import-skill-zip")?.classList.add("hidden");$("#import-skill-md")?.classList.add("hidden");$("#search").placeholder=CHU.timKiem;$("#search").value=state.query=""}
 render();if(page==="Skill")setSkillTab(state.skillTab);if(page==="backups")loadStorageUsage();if(page==="memory")window.scmMemoryLoad?.();setToolsSub(page==="Tool"?(state.toolsSub||"chrome-devtools"):"chrome-devtools",false);
 updateLayoutMeasurements();
 if(!window.__scmBooting){window.scmClearContentScroll?.();try{const c=$(".content");if(c)c.scrollTo({top:0,left:0,behavior:"instant"});window.scrollTo({top:0,left:0,behavior:"instant"})}catch(e){}}
}
function setNameLabel(t){const l=document.querySelector("label[for=item-name]");if(l&&l.firstChild)l.firstChild.textContent=t==="Tool"?CHU.ten:CHU.tieuDe;const n=$("#item-name");if(n)n.placeholder=t==="Tool"?CHU.viDuHomeAssistant:CHU.tieuDeNganGonDeNhan}
let _mcpCheckTimer=0;
let _mcpJsonValid=true;
function validateMcpJsonLive(rawStr,editId){
 const raw=String(rawStr||"").trim();
 if(!raw)return {ok:false,msg:window.liteLanguage.select("Chưa có nội dung JSON", "Enter JSON first")};
 let parsed;
 try{parsed=JSON.parse(raw);}catch(e){const m=String(e?.message||"").match(/line\s+(\d+)/i);return {ok:false,msg:m?(window.liteLanguage.select("JSON không hợp lệ (dòng ", "Invalid JSON (line ")+m[1]+")"):window.liteLanguage.select("JSON không hợp lệ", "Invalid JSON")};}
 if(!parsed||typeof parsed!=="object"||Array.isArray(parsed))return {ok:false,msg:window.liteLanguage.select("JSON gốc phải là đối tượng (object)", "The root must be a JSON object")};
 const servers=(parsed.mcpServers&&typeof parsed.mcpServers==="object"&&!Array.isArray(parsed.mcpServers))?parsed.mcpServers:(parsed.servers&&typeof parsed.servers==="object"&&!Array.isArray(parsed.servers))?parsed.servers:(parsed.command||parsed.url||parsed.endpoint)?{[parsed.name||"mcp-server"]:parsed}:parsed;
 const entries=Object.entries(servers||{});
 if(!entries.length)return {ok:false,msg:window.liteLanguage.select("Chưa có cấu hình MCP Server", "No MCP server configuration found")};
 if(editId&&entries.length!==1)return {ok:false,msg:window.liteLanguage.select("Khi sửa chỉ được chứa đúng 1 MCP Server", "Edit one MCP server at a time")};
 const existingNames=new Set((state.items||[]).filter(x=>x.type==="Tool"&&(!editId||x.id!==editId)).map(x=>String(x.name||"").trim().toLowerCase()));
 const seen=new Set();
 for(const [rName,cfg] of entries){
  const nm=String(rName||"").trim();
  if(!nm||nm.length>120)return {ok:false,msg:window.liteLanguage.select("Tên MCP Server không hợp lệ (1–120 ký tự)", "Enter an MCP server name of 1–120 characters")};
  const low=nm.toLowerCase();
  if(seen.has(low))return {ok:false,msg:window.liteLanguage.select("Trùng tên MCP Server trong JSON: ", "Duplicate MCP server name in JSON: ")+nm};
  seen.add(low);
  if(existingNames.has(low))return {ok:false,msg:window.liteLanguage.select("MCP Server đã tồn tại: ", "MCP server already exists: ")+nm};
  if(!cfg||typeof cfg!=="object"||Array.isArray(cfg))return {ok:false,msg:window.liteLanguage.select("Cấu hình của ", "Configuration for ")+nm+window.liteLanguage.select(" phải là đối tượng JSON", " must be a JSON object")};
  if("disabled" in cfg&&typeof cfg.disabled!=="boolean")return {ok:false,msg:window.liteLanguage.select("Trường disabled của ", "The disabled field for ")+nm+window.liteLanguage.select(" phải là true/false", " must be true or false")};
  const hasCmd="command" in cfg&&cfg.command!==null&&cfg.command!==undefined;
  const hasHttp=("url" in cfg&&cfg.url!==null&&cfg.url!==undefined)||("endpoint" in cfg&&cfg.endpoint!==null&&cfg.endpoint!==undefined);
  if(!hasCmd&&!hasHttp)return {ok:false,msg:"MCP "+nm+window.liteLanguage.select(" cần command (stdio) hoặc url (HTTP)", " requires a command (stdio) or URL (HTTP)")};
  if(hasCmd){
   if(typeof cfg.command!=="string"||!cfg.command.trim())return {ok:false,msg:"MCP "+nm+window.liteLanguage.select(" thiếu command hợp lệ", " needs a valid command")};
   if(cfg.args!==undefined&&cfg.args!==null&&(!Array.isArray(cfg.args)||cfg.args.some(a=>typeof a!=="string")))return {ok:false,msg:"MCP "+nm+window.liteLanguage.select(": args phải là mảng chuỗi", ": args must be an array of strings")};
   if(cfg.env!==undefined&&cfg.env!==null&&(typeof cfg.env!=="object"||Array.isArray(cfg.env)))return {ok:false,msg:"MCP "+nm+window.liteLanguage.select(": env phải là đối tượng JSON", ": env must be a JSON object")};
  }else{
   const ep=String(cfg.url??cfg.endpoint??"").trim();
   try{const u=new URL(ep);if((u.protocol!=="http:"&&u.protocol!=="https:")||!u.hostname||u.username||u.password||u.hash)return {ok:false,msg:window.liteLanguage.select("URL của ", "The URL for ")+nm+window.liteLanguage.select(" không hợp lệ", " is invalid")};}
   catch(e){return {ok:false,msg:window.liteLanguage.select("URL của ", "The URL for ")+nm+window.liteLanguage.select(" không hợp lệ", " is invalid")};}
   if(cfg.headers!==undefined&&cfg.headers!==null&&(typeof cfg.headers!=="object"||Array.isArray(cfg.headers)))return {ok:false,msg:"MCP "+nm+window.liteLanguage.select(": headers phải là đối tượng JSON", ": headers must be a JSON object")};
  }
 }
 return {ok:true,msg:window.liteLanguage.select("Cấu hình hợp lệ", "Valid configuration")};
}
function _isMcpPlaceholderTemplate(raw){
 try{
  const d=JSON.parse(String(raw||""));
  const sv=d&&typeof d==="object"&&d.mcpServers&&typeof d.mcpServers==="object"?d.mcpServers:null;
  if(!sv)return false;
  const keys=Object.keys(sv);
  if(keys.length!==1||!["Tên MCP Server","MCP server name"].includes(keys[0]))return false;
  const c=sv[keys[0]];
  if(!c||typeof c!=="object")return false;
  return ["http://DIA_CHI_IP_HOAC_TEN_MIEN:PORT/mcp","http://HOST:PORT/mcp"].includes(c.url)
    || window.liteLanguage.isDefaultCommand(c.command);
 }catch(e){return false;}
}
function runMcpJsonCheck(){
 clearTimeout(_mcpCheckTimer);
 const stEl=$("#mcp-json-status");
 const saveBtn=$("#save-btn");
 const isTool=$("#item-type")?.value==="Tool";
 const isImport=$("#import-mcp-json")?.classList.contains("active");
 if(!stEl||!isTool||isImport){if(stEl)stEl.classList.add("hidden");_mcpJsonValid=true;if(saveBtn)saveBtn.disabled=false;return;}
 const editId=$("#item-id")?.value||"";
 const dirty=Boolean(_modalSnap!==null&&_readModalState()!==_modalSnap);
 const rawVal=$("#mcp-json-editor")?.value||"";
 stEl.classList.remove("hidden","is-ok","is-err");
 if(saveBtn)saveBtn.disabled=false;
 if((!editId&&!dirty)||_isMcpPlaceholderTemplate(rawVal)){
  _mcpJsonValid=false;
  stEl.innerHTML='<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg><span>'+window.liteLanguage.select("Chưa nhập cấu hình thực tế","Enter a configuration to validate it")+'</span>';
  return;
 }
 const res=validateMcpJsonLive(rawVal,editId);
 _mcpJsonValid=res.ok;
 if(res.ok){
  stEl.classList.add("is-ok");
  stEl.innerHTML=ico("check")+'<span>'+esc(res.msg)+'</span>';
 }else{
  stEl.classList.add("is-err");
  stEl.innerHTML='<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/></svg><span>'+esc(res.msg)+'</span>';
 }
}
function showMcpJsonStatusError(msg){
 clearTimeout(_mcpCheckTimer);
 const stEl=$("#mcp-json-status");
 if(!stEl)return;
 _mcpJsonValid=false;
 stEl.classList.remove("hidden","is-ok");
 stEl.classList.add("is-err");
 stEl.innerHTML='<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/></svg><span>'+esc(String(msg||window.liteLanguage.select("JSON không hợp lệ", "Invalid JSON")))+'</span>';
}
function scheduleMcpJsonCheck(){
 clearTimeout(_mcpCheckTimer);
 if($("#item-type")?.value!=="Tool")return;
 _mcpCheckTimer=setTimeout(runMcpJsonCheck,500);
}
function setActiveMcpTab(id){document.querySelectorAll(".mcp-tpl-tab").forEach(b=>b.classList.toggle("active",b.id===id));const isImport=id==="import-mcp-json";$("#mcp-json-editor-wrap")?.classList.toggle("hidden",isImport);$("#mcp-json-import-wrap")?.classList.toggle("hidden",!isImport);if(isImport){$("#item-modal-actions")?.classList.add("hidden");$("#mcp-json-status")?.classList.add("hidden");}else{_syncModalSaveBtn();runMcpJsonCheck();}}
let _modalSnap=null;
function _readModalState(){const t=$("#item-type");return JSON.stringify([t?.value||"",t?.selectedOptions?.[0]?.dataset?.workspaceSection||"",$("#item-name")?.value||"",$("#item-description")?.value||"",$("#item-content")?.value||"",$("#mcp-json-editor")?.value||""]);}
function _syncModalSaveBtn(){const act=$("#item-modal-actions");if(!act)return;const isTool=$("#item-type")?.value==="Tool";const isImport=isTool&&$("#import-mcp-json")?.classList.contains("active");const isTpl=isTool&&_isMcpPlaceholderTemplate($("#mcp-json-editor")?.value||"");const dirty=!isImport&&!isTpl&&Boolean(_modalSnap!==null&&_readModalState()!==_modalSnap);act.classList.toggle("hidden",!dirty);}
$("#item-form")?.addEventListener("input",e=>{_syncModalSaveBtn();if(e.target?.id==="mcp-json-editor")scheduleMcpJsonCheck();});
$("#item-form")?.addEventListener("change",_syncModalSaveBtn);
function openModal(item=null,type=state.type){mcpTools=[];mcpSelected=null;const _eb=$("#modal-error-banner");if(_eb){_eb.classList.add("hidden");_eb.textContent=""}$("#item-form").reset();$("#item-id").value=item?.id||"";const isTool=(item?.type||type)==="Tool";$("#item-type").value=item?.type||type;if(!item&&type==="Skill"){const option=[...$("#item-type").options].find(o=>o.value==="Skill"&&o.dataset.workspaceSection===state.skillTab);if(option)$("#item-type").selectedIndex=option.index;}if(item&&item.type==="Skill"){const sec=getSkillSection(item);const o=[...$("#item-type").options].find(o=>o.value==="Skill"&&o.dataset.workspaceSection===sec);if(o)$("#item-type").selectedIndex=o.index}$("#item-type").disabled=!!item&&item.type!=="Skill";$("#item-type").closest(".form-row").classList.toggle("hidden",isTool);$("#item-content").closest(".form-row").classList.toggle("hidden",isTool);$("#item-name").required=!isTool;$("#item-name").closest(".form-row").classList.toggle("hidden",isTool);$("#item-description").closest(".form-row").classList.toggle("hidden",isTool);$("#mcp-json-section")?.classList.toggle("hidden",!isTool);$("#import-mcp-json")?.classList.toggle("hidden",!isTool);const createSectionLabel={projects:CHU.duAn,knowledge:CHU.kienThuc,guides:CHU.huongDan,rules:CHU.quyTac,skills:CHU.kyNang,tasks:CHU.nhatKyCongViecAi};const selectedCreateOption=$("#item-type").selectedOptions[0];const selectedSection=selectedCreateOption?.dataset.workspaceSection||state.skillTab;$("#modal-title").textContent=isTool?CHU.cauHinhMcpServer:(item?CHU.chinhSua+(item.type==="Skill"?(createSectionLabel[selectedSection]||CHU.kyNang):typeMeta[item.type].label):CHU.tao+(type==="Skill"?(createSectionLabel[selectedSection]||CHU.kyNang):typeMeta[type].label));setNameLabel(item?.type||type);$("#item-name").value=item?.name||"";$("#item-description").value=item?.description||"";$("#item-content").value=item?.content||"";$("#skill-markdown-preview").innerHTML=renderSkillMarkdown($("#item-content").value);$("#skill-markdown-preview").classList.add("hidden");const _pvBtn=$("#skill-preview-toggle");if(_pvBtn){_pvBtn.textContent=CHU.xemTruoc;_pvBtn.classList.toggle("hidden",(item?.type||type)!=="Skill");}let cfg={};try{cfg=typeof item?.config_json==="string"?JSON.parse(item.config_json):item?.config||{}}catch(e){}$("#mcp-transport-config").classList.add("hidden");$("#mcp-tools-section").classList.add("hidden");$("#modal-eyebrow").textContent=isTool?"MCP SERVER":item?window.liteLanguage.select("CHỈNH SỬA THÔNG TIN", "EDIT DETAILS"):window.liteLanguage.select("TẠO MỤC MỚI", "NEW ITEM");$("#save-btn").textContent=isTool?CHU.luu:(item?CHU.luu:CHU.tao+((item?.type||type)==="Skill"?(createSectionLabel[selectedSection]||CHU.kyNang):typeMeta[item?.type||type].label));$("#skill-files-section").classList.add("hidden");$("#skill-versions-section").classList.add("hidden");if(isTool){const jsonEditor=$("#mcp-json-editor");if(jsonEditor){if(item){const sName=item.name||"mcp-server";const reservedCfg=new Set(["protocol","command","args","env","endpoint","url","headers","description","disabled","secret_header_keys","secret_env_keys","has_bearer_token"]);let sObj={};if(item.description){sObj.description=item.description;}for(const [ek,ev] of Object.entries(cfg||{})){if(!reservedCfg.has(ek))sObj[ek]=ev;}if(cfg.protocol==="stdio"){setActiveMcpTab("mcp-tpl-stdio-btn");sObj.command=cfg.command||"";sObj.args=Array.isArray(cfg.args)?cfg.args:[];const envOut={};if(cfg.env&&typeof cfg.env==="object"){for(const [k,v] of Object.entries(cfg.env)){envOut[k]=/token|secret|key|password|auth|cookie/i.test(k)&&v?"********":v;}}if(Array.isArray(cfg.secret_env_keys)){for(const k of cfg.secret_env_keys){if(k)envOut[k]="********";}}if(Object.keys(envOut).length>0)sObj.env=envOut;sObj.disabled=(item.enabled===false||item.enabled===0);}else{setActiveMcpTab("mcp-tpl-http-btn");sObj.url=cfg.endpoint||"";if(cfg.protocol==="streamable-http")sObj.protocol="streamable-http";const hdrOut={};if(cfg.headers&&typeof cfg.headers==="object"){for(const [k,v] of Object.entries(cfg.headers)){hdrOut[k]=/authorization|cookie|token|secret|key|password|x-auth/i.test(k)?(k.toLowerCase()==="authorization"?"Bearer ********":"********"):v;}}if(Array.isArray(cfg.secret_header_keys)){for(const k of cfg.secret_header_keys){if(k)hdrOut[k]="********";}}if(cfg.has_bearer_token||(!("has_bearer_token" in cfg)&&!Object.keys(hdrOut).some(k=>k.toLowerCase()==="authorization"))){hdrOut["Authorization"]="Bearer ********";}if(Object.keys(hdrOut).length>0)sObj.headers=hdrOut;sObj.disabled=(item.enabled===false||item.enabled===0);}jsonEditor.value=JSON.stringify({mcpServers:{[sName]:sObj}},null,2);}else{setActiveMcpTab("mcp-tpl-http-btn");jsonEditor.value=JSON.stringify({mcpServers:{[window.liteLanguage.select("Tên MCP Server","MCP server name")]:{"description":CHU.moTaNgan,"url":window.liteLanguage.select("http://DIA_CHI_IP_HOAC_TEN_MIEN:PORT/mcp","http://HOST:PORT/mcp"),"headers":{"Authorization":window.liteLanguage.select("Bearer DAN_TOKEN_VAO_DAY","Bearer YOUR_TOKEN")},"disabled":false}}},null,2);}}}if(item&&item.type==="Skill"){loadSkillVersions(item.id);if(item.managed_dir)loadSkillFiles(item.id)}$("#modal")?.classList.toggle("is-mcp-modal",isTool);_modalSnap=_readModalState();_syncModalSaveBtn();runMcpJsonCheck();$("#modal").classList.remove("hidden");updateLayoutMeasurements();setTimeout(()=>{if(isTool){$("#mcp-json-editor")?.focus();}else{$("#item-name").focus();}if(window.fitEditor)window.fitEditor();},40);}
async function loadSkillVersions(itemId){const section=$("#skill-versions-section");section.classList.add("hidden");$("#skill-version-list").innerHTML="";const diffEl=$("#skill-version-diff");if(diffEl){diffEl.setAttribute("data-hint","1");diffEl.textContent=CHU.bamSoSanhVoiBanTruoc;}try{   /* ẩn cả mục Lịch sử chỉnh sửa cho tới khi có bản lưu; chưa có bản nào nghĩa là chưa sửa lần nào */const d=await api("/api/items/"+encodeURIComponent(itemId)+"/versions");if(!d.versions.length)return;section.classList.remove("hidden");$("#skill-version-list").innerHTML=/* ẩn nút Kiểm tra dữ liệu (kiểm mã băm kỹ thuật, ít dùng); giữ mã xử lý data-version-integrity bên dưới để bật lại: ('<div class="skill-version-toolbar"><button type="button" class="mini-btn" data-version-integrity="1">' + CHU.kiemTraDuLieu + '</button></div>') */((rows)=>rows.join(""))(d.versions.map((v,i)=>'<div class="skill-version-row"><div><div class="skill-version-head"><strong title="'+window.liteLanguage.select("Mã kiểm tra ","Checksum ")+''+esc(v.content_sha256.slice(0,16))+'…">'+(i===0?CHU.banHienTai:(v.reason==="baseline"?CHU.banGocBanDau:CHU.banLuuTruocDo))+'</strong><small>·\u00a0' + CHU.lanLuuThu + ' '+v.version_no+'</small></div><small>'+esc(fmtDate(v.created_at))+' · '+esc((v.reason==="updated"&&v.changes&&v.changes.length?CHU.daSua2+" "+(a=>a.length>1?a.slice(0,-1).join(", ")+" "+CHU.suaVaLs+" "+a[a.length-1]:a[0])(v.changes.map(c=>({content:CHU.suaNoiDungLs,name:CHU.suaTieuDeLs,description:CHU.suaMoTaLs,files:CHU.suaTepDinhKemLs})[c]||c)):({baseline:CHU.lanLuuDauTien,updated:CHU.daSua2,before_restore:CHU.banGiuTruocKhiQuayVe,before_update:CHU.banGiuTruocKhiSua,imported:CHU.nhapVao})[v.reason])||v.reason)+(v.files?' · '+v.files+CHU.tepDiKem:'')+'</small></div>'+(i===0?'':'<button type="button" class="mini-btn" data-version-restore="'+esc(v.id)+'" data-version-no="'+v.version_no+('">' + CHU.quayVeBanNay + '</button>'))+(i===0&&d.versions.length>1?'<button type="button" class="mini-btn" aria-expanded="false" aria-controls="skill-version-diff" data-version-compare="'+esc(v.id)+'" data-old-version="'+esc(d.versions[1].id)+'"><span>'+CHU.soSanhVoiBanTruoc+'</span><span class="uni-caret" aria-hidden="true"><svg class="ico"><use href="#i-chevron-down"/></svg></span></button>':'')+'</div>'+(v.changed_files.length?('<small class="helper">' + CHU.thayDoiTaiNguyen + ' ')+v.changed_files.map(x=>esc(x.change+': '+x.path)).join(', ')+'</small>':'' )));const vlEl=$("#skill-version-list");if(vlEl)vlEl.scrollTop=0;}catch(e){section.classList.remove("hidden");$("#skill-version-list").innerHTML=('<small class="helper">' + CHU.khongTaiDuocLichSu + ' ')+esc(e.message)+'</small>'}}
function isCanonicalRule0Item(item){if(!item)return false;let cfg={};try{cfg=typeof item.config_json==="string"?JSON.parse(item.config_json||"{}"):(item.config||{})}catch(e){}const rel=String(item.source_rel||cfg.source_rel||"").replace(/\\/g,"/").replace(/^\/+/,"").trim().toLowerCase();const sf=String(item.source_file||cfg.source_file||"").replace(/\\/g,"/").trim().toLowerCase();return rel==="rules/quy-tac-0-doc-truoc-va-chi-doc.md"||sf==="rules/quy-tac-0-doc-truoc-va-chi-doc.md"||sf.endsWith("/rules/quy-tac-0-doc-truoc-va-chi-doc.md")}
async function requestRule0Grant(itemId, reqPayload, extraSummary = "") {
  const endpoint = "/api/items/" + encodeURIComponent(itemId) + "/rule0-approval/";
  const restore = reqPayload.action === "restore";
  const title = restore ? CHU.duyetKhoiPhucQuyTac0TieuDe : CHU.duyetSuaQuyTac0TieuDe;
  const subtitle = extraSummary ? extraSummary + "\n\n" + CHU.duyetQuyTac0MoTa : CHU.duyetQuyTac0MoTa;
  if (!await customConfirm({icon: restore ? "undo" : "warning", title, subtitle, tone: "danger", confirmLabel: CHU.dongY})) {
    return null;
  }
  const challenge = await api(endpoint + "challenge", {method: "POST", body: JSON.stringify(reqPayload)});
  return await api(endpoint + "confirm", {
    method: "POST", body: JSON.stringify({...reqPayload, challenge_id: challenge.challenge_id})
  });
}
window.__isCanonicalRule0Item=isCanonicalRule0Item;
window.__requestRule0Grant=requestRule0Grant;
$("#skill-versions-section details.skill-versions-panel")?.addEventListener("toggle",e=>{if(e.currentTarget.open){const l=$("#skill-version-list");if(l)l.scrollTop=0;}});
$("#skill-version-list").addEventListener("click",async e=>{const restore=e.target.closest("[data-version-restore]");const compare=e.target.closest("[data-version-compare]");const integrity=e.target.closest("[data-version-integrity]");const id=$("#item-id").value;const box=$("#skill-version-diff");const cmpBtn=$("#skill-version-list [data-version-compare]");if(compare&&!box.hasAttribute("data-hint")){box.setAttribute("data-hint","1");box.textContent=CHU.bamSoSanhVoiBanTruoc;compare.setAttribute("aria-expanded","false");return;}if(restore||compare||integrity){box.removeAttribute("data-hint");if(cmpBtn)cmpBtn.setAttribute("aria-expanded","true");}if(restore){box.textContent=CHU.dangTaoBanXemTruoc;try{const d=await api("/api/items/"+encodeURIComponent(id)+"/versions/restore-preview?version_id="+encodeURIComponent(restore.dataset.versionRestore));const summary=[window.liteLanguage.select("XEM TRƯỚC KHÔI PHỤC v", "RESTORE PREVIEW v")+d.version_no,"", CHU.noiDungSkillMd,...(d.content_diff.length?d.content_diff:[window.liteLanguage.select("Không có thay đổi nội dung", "No content changes")]),"",CHU.taiNguyen,...(d.file_changes.length?d.file_changes.map(x=>x.change+"  "+x.path):[window.liteLanguage.select("Không có thay đổi tài nguyên", "No resource changes")])].join("\n");box.textContent=summary;const existingItem=state.items.find(x=>x.id===id);let restoreBody={version_id:d.version_id,confirm:true};if(isCanonicalRule0Item(existingItem)){const approval=await requestRule0Grant(id,{action:"restore",version_id:d.version_id},summary);if(!approval)return;restoreBody.rule0_grant=approval.rule0_grant}else{if(!await customConfirm({icon:"undo",title:CHU.khoiPhucPhienBanKyNang,subtitle:summary+CHU.taoBanLuuHienTaiRoi,tone:"neutral",confirmLabel:CHU.dongY}))return}const result=await api("/api/items/"+encodeURIComponent(id)+"/versions/restore",{method:"POST",body:JSON.stringify(restoreBody)});toast(CHU.daKhoiPhucV+result.version_no+CHU.daLuuMocTrangThaiTruoc);const current=await api("/api/items/"+encodeURIComponent(id));$("#item-content").value=current.item.content||"";await loadSkillVersions(id);await loadSkillFiles(id)}catch(err){box.textContent=err.message;toast(CHU.khongKhoiPhucDuoc2+err.message,true)}return}if(integrity){box.textContent=CHU.dangKiemTraTinhToanVen;try{const d=await api("/api/items/"+encodeURIComponent(id)+"/versions/integrity");const lines=[d.ok?window.liteLanguage.select("KẾT QUẢ: TOÀN VẸN", "Integrity check passed"):window.liteLanguage.select("CẢNH BÁO: PHÁT HIỆN LỖI", "Integrity check failed"),CHU.soPhienBanDaKiemTra+d.versions_checked];for(const v of d.versions){lines.push("","v"+v.version_no+": "+(v.ok?"OK":window.liteLanguage.select("CÓ LỖI", "Error")),"Snapshot: "+v.checked_files+"/"+v.manifest_files+CHU.tep);if(v.problems.length)lines.push(...v.problems.map(x=>"- "+x))}box.textContent=lines.join("\n");toast(d.ok?CHU.kiemTraToanVenHoanTat:CHU.coLoiSnapshotXemChiTiet,!d.ok)}catch(err){box.textContent=err.message;toast(CHU.kiemTraToanVenThatBai+err.message,true)}return}if(!compare)return;box.textContent=CHU.dangSoSanh;try{const d=await api("/api/items/"+encodeURIComponent(id)+"/versions/compare?a="+encodeURIComponent(compare.dataset.oldVersion)+"&b="+encodeURIComponent(compare.dataset.versionCompare));box.textContent=["SKILL.md diff:",...d.content_diff,"",CHU.taiNguyen,...(d.file_changes.length?d.file_changes.map(x=>x.change+"  "+x.path):[window.liteLanguage.select("Không có thay đổi tài nguyên", "No resource changes")])].join("\n");box.scrollIntoView({block:"nearest",behavior:"smooth"})}catch(err){box.textContent=err.message}});
async function loadSkillFiles(itemId){const section=$("#skill-files-section");section.classList.remove("hidden");$("#skill-file-list").innerHTML=('<small class="helper">' + CHU.dangDocDanhSachFile + '</small>');$("#skill-file-preview").textContent=CHU.chonMotFileVanBanDe;try{const d=await api("/api/items/"+encodeURIComponent(itemId)+"/files");$("#skill-files-root").textContent=d.root;$("#skill-file-list").innerHTML=d.files.length?d.files.map(f=>'<button type="button" class="skill-file-btn" data-skill-file="'+esc(f.path)+'">'+(f.path.endsWith("/")?"▸ ":"▤ ")+esc(f.path)+' <small>'+f.size.toLocaleString(window.liteLanguage.locale)+' B</small></button>').join(""):('<small class="helper">' + CHU.thuMucChuaCoFile + '</small>')}catch(e){$("#skill-files-root").textContent="";$("#skill-file-list").innerHTML='<small class="helper">'+esc(e.message)+'</small>'}}
$("#skill-file-list").addEventListener("click",async e=>{const b=e.target.closest("[data-skill-file]");if(!b)return;const id=$("#item-id").value;$("#skill-file-preview").textContent=CHU.dangDoc;try{const d=await api("/api/items/"+encodeURIComponent(id)+"/files?path="+encodeURIComponent(b.dataset.skillFile));$("#skill-file-preview").textContent=d.content;$$(".skill-file-btn").forEach(x=>x.classList.toggle("active",x===b))}catch(err){$("#skill-file-preview").textContent=err.message}});
function closeModal(){$("#modal").classList.add("hidden");$("#item-type").disabled=false;updateLayoutMeasurements();const eb=$("#modal-error-banner");if(eb){eb.classList.add("hidden");eb.textContent=""}}
window.confirmDialog = function(opts={}){const title=opts.title||CHU.xacNhan2;const subtitle=opts.message||opts.subtitle||"";const tone=opts.tone||"danger";return customConfirm({icon:opts.icon||(tone==="danger"?"trash":"warning"),title:title,subtitle:subtitle,tone:tone,destructive:opts.destructive!==false,confirmLabel:opts.confirmLabel||CHU.dongY})};
function openConfirm(item){state.pendingDelete=item;const isTool=item&&item.type==="Tool";const rawName=(item&&item.name)?item.name:(item?item.id:"");const cleanName=rawName.replace(/\.+$/,"");const title=isTool?CHU.xoaMcpServerNay:CHU.xacNhanXoaVinhVienTep;const subtitle=isTool?(CHU.thaoTacNaySeXoaVinhMcp+cleanName+CHU.banCoChacChanMuonTiep):(CHU.thaoTacNaySeXoaVinh2+cleanName+CHU.banCoChacChanMuonTiep);customConfirm({icon:"trash",title:title,subtitle:subtitle,tone:"danger",destructive:true,confirmLabel:CHU.dongY}).then(ok=>{if(ok)permanentDelete()})}
function closeConfirm(){state.pendingDelete=null;closeActionDialog(null)}
function card(item,mode="active"){return decorateIcons(cardRaw(item,mode))}
function cardRaw(item,mode="active"){
 const meta=typeMeta[item.type]||typeMeta.Tool;
 const categoryLabel=item.type==="Skill"?({projects:CHU.duAn,knowledge:CHU.kienThuc,guides:CHU.huongDan,rules:CHU.quyTac,skills:CHU.kyNang}[getSkillSection(item)]||meta.label):meta.label;
 let actions=(mode==="active"&&item.type==="Tool"?'<button class="mini-btn" data-action="toggle" data-id="'+item.id+'">'+(item.enabled===false||item.enabled===0?ico("play")+CHU.bat:ico("pause")+CHU.tat)+'</button>':'')+(mode==="active"&&item.type==="Tool"?'<button class="mini-btn" data-action="test" data-id="'+item.id+'">'+ico("zap")+(' ' + CHU.kiemTraKetNoi + '</button>'):'')+(mode==="trash"?'<button class="mini-btn" data-action="restore" data-id="'+item.id+'">'+ico("undo")+(' ' + CHU.khoiPhuc + '</button><button class="mini-btn danger" data-action="permanent" data-id="')+item.id+'">'+ico("trash")+(' ' + CHU.xoaVinhVien + '</button>'):mode==="archive"?'<button class="mini-btn" data-action="unarchive" data-id="'+item.id+'">'+ico("board")+(' ' + CHU.chuyenVeWorkspace + '</button><button class="mini-btn danger" data-action="trash" data-id="')+item.id+'">'+ico("trash")+(' ' + CHU.chuyenVaoThungRac + '</button>'):'<button class="mini-btn" data-action="edit" data-id="'+item.id+'">'+ico("edit")+(' ' + CHU.sua + '</button><button class="mini-btn" data-action="archive" data-id="')+item.id+'">'+ico("archive")+(' ' + CHU.luuTru + '</button><button class="mini-btn danger" data-action="trash" data-id="')+item.id+'">'+ico("trash")+(' ' + CHU.thungRac + '</button>'));
 const preview=(item.content||"").replace(/\s+/g," ").replace(/^#+\s*/,"").slice(0,220);
 const isSkill=item.type==="Skill";
 if(isSkill){
  return '<article class="item-card article-card"><div class="article-kicker"><span class="type-pill">'+categoryLabel+'</span><span>'+esc(relative(item.updated_at))+'</span>'+(mode!=="active"?'<span class="status-pill">'+(mode==="trash"?CHU.trongThungRac:CHU.luuTru)+'</span>':'')+'</div><h3 class="article-title">'+esc(item.name)+'</h3><p class="article-desc">'+esc(item.description||CHU.chuaCoMoTa)+'</p>'+(preview?'<p class="article-excerpt">'+esc(preview)+((item.content||"").length>220?"…":"")+'</p>':'')+'<div class="card-meta"><span>'+(item.has_file?CHU.noiDungDaLuu2:CHU.chuaCoNoiDung2)+'</span>'+(item.managed_dir?('<span>·</span><span title="' + CHU.thuMucSkillDoUngDung + '">data/skills/')+esc(item.managed_dir)+'</span>':'')+'</div><div class="item-card-actions">'+actions+'</div></article>'
 }
 return '<article class="item-card"><div class="item-card-top"><div class="record-icon">'+ico(item.type==="Tool"?"plug":"doc")+'</div><div class="record-main"><strong>'+esc(item.name)+'</strong><small>'+esc(item.description||CHU.chuaCoMoTa)+'</small></div>'+(mode!=="active"?'<span class="status-pill">'+(mode==="trash"?CHU.trongThungRac:CHU.luuTru)+'</span>':'')+'</div><p>'+esc(preview)+((item.content||"").length>220?"…":"")+'</p><div class="card-meta"><span class="type-pill">'+meta.label+'</span><span>'+(item.has_file?CHU.noiDungDaLuu:CHU.chuaCoNoiDung)+'</span>'+(item.managed_dir?('<span>·</span><span title="' + CHU.thuMucSkillDoUngDung + '">')+ico("folder")+' data/skills/'+esc(item.managed_dir)+'</span>':'')+'<span>·</span><span>'+esc(relative(item.updated_at))+'</span></div><div class="item-card-actions">'+actions+'</div></article>'
}
function getSkillSection(item){let cfg={};try{cfg=JSON.parse(item.config_json||"{}")}catch(e){}if(["projects","knowledge","guides","rules","skills","tasks"].includes(cfg.workspace_section))return cfg.workspace_section;const n=(item.name+" "+(item.description||"")).toLocaleLowerCase("vi-VN");if(n.includes("dự án")||n.includes("du an")||n.includes("project"))return "projects";if(n.includes("quy tắc")||n.includes("quy tac")||n.includes("rule"))return "rules";if(n.includes("hướng dẫn")||n.includes("huong dan")||n.includes("cài đặt")||n.includes("cai dat"))return "guides";if(n.includes("home-assistant")||n.includes("proxmox")||n.includes("grafana")||n.includes("skill")||item.managed_dir)return "skills";return "knowledge"}
function setSkillTab(tab){if(window.scmResetFilters)window.scmResetFilters();state.skillTab=tab;state.onlyNew=false;$$('[data-skill-tab]').forEach(b=>{const active=b.dataset.skillTab===tab;b.classList.toggle("active",active);b.setAttribute("aria-selected",String(active))});const labels={projects:[CHU.duAn,"projects",CHU.cacDuAnUngDungVa],knowledge:[CHU.kienThuc,"Knowledge Base",CHU.cacKienThucVaGhiChu],guides:[CHU.huongDan,"guides",CHU.cacHuongDanThaoTacVa],rules:[CHU.quyTac,"rules",CHU.cacQuyTacAiCanTuan],skills:[CHU.kyNang,"skills",CHU.cacGoiKyNangGiupAi]};const v=labels[tab]||labels.knowledge;$("#list-title").textContent=v[0];if(state.page==="Skill")$("#crumb-current").textContent=v[0];$("#list-subtitle").textContent=v[2];$("#create-btn").classList.add("hidden");$("#import-skill-zip")?.classList.add("hidden");$("#import-skill-md")?.classList.add("hidden");renderItems();if(!window.__scmBooting){try{const c=$(".content");if(c)c.scrollTo({top:0,left:0,behavior:"instant"});window.scrollTo({top:0,left:0,behavior:"instant"})}catch(e){}}}
function renderItems(){if(!state._loadedOnce){window.scmRenderListLoading?.("#item-list","#item-list-pager");return}let fold=(window.foldVi||(s=>String(s).toLowerCase())),q=fold(state.query.trim()),list=(window.smartSearch||((l,qq,tf,pr)=>l.filter(x=>fold(tf(x)).includes(fold(qq.trim()))&&(!pr||pr(x)))))(state.items,state.query,x=>x.name+" "+x.description,x=>x.type===state.type&&(state.type!=="Skill"||getSkillSection(x)===state.skillTab)&&(!window.itemExtraFilter||window.itemExtraFilter(x)));list.sort((window.itemComparator||(()=>(a,b)=>new Date(b.updated_at)-new Date(a.updated_at)))(state.sort,x=>x.name));const size=gridPageSize($("#item-list"));const key="items-"+state.type+(state.type==="Skill"?"-"+state.skillTab:"");const visible=pageSlice(key,list,size);if(state.type==="Tool"){renderMcpServers(visible,q||(window.itemFiltersOn&&window.itemFiltersOn()?" ":""));renderPager(key,"#item-list-pager",list.length,size,false);return}$("#item-list").classList.remove("mcp-server-grid");$("#item-list").classList.toggle("article-grid",state.type==="Skill");$("#item-list").innerHTML=list.length?visible.map(x=>card(x)).join(""):'<div class="empty-state"><div class="empty-icon">'+ico("puzzle")+'</div><h3>'+(q?CHU.khongTimThayKetQua:CHU.chuaCo+typeMeta[state.type].plural)+'</h3><p>'+(q?CHU.thuTuKhoaKhac:CHU.themTepMdVaoThuMucNguon)+'</p>'+(state.type==="Tool"?'<button class="primary" data-action="create">'+ico("plus")+(' ' + CHU.themMcpServer2 + '</button>'):'')+'</div>';renderPager(key,"#item-list-pager",list.length,size,true)}
function renderMcpServers(list,q=""){if(!state._loadedOnce){window.scmRenderListLoading?.("#item-list","#item-list-pager");return}const host=$("#item-list");host.classList.add("mcp-server-grid");host.classList.remove("article-grid");host.innerHTML=decorateIcons(list.length?list.map(x=>{let c={};try{c=JSON.parse(x.config_json||"{}")}catch(e){}const stdio=c.protocol==="stdio";const transport=stdio?"stdio · local":"Streamable HTTP";const addr=stdio?[c.command,...(c.args||[])].join(" "):(c.endpoint||CHU.chuaCauHinhEndpoint);const typeIcon=stdio?ico("laptop"):ico("server");const typeText=stdio?CHU.chayTrenMayNay:CHU.ketNoiQuaMang;return '<article class="item-card mcp-server-card" data-mcp-card="'+x.id+'"><div class="item-card-top"><div class="record-icon">'+ico("server")+'</div><div class="record-main"><strong>'+esc(x.name)+'</strong><small>'+esc(x.description||"MCP server")+'</small></div><span class="status-pill mcp-off mcp-connection-state">'+((x.enabled===false||x.enabled===0)?CHU.daTat:CHU.chuaKetNoi)+'</span></div><div class="mcp-server-address"><small>'+esc(transport)+'</small><code>'+esc(addr)+'</code></div><div class="card-meta"><span class="type-pill">'+typeIcon+' '+typeText+'</span><span class="mcp-config-state">'+((x.enabled===false||x.enabled===0)?CHU.daVoHieuHoa:CHU.daCauHinh)+'</span><span>·</span><span>'+esc(relative(x.updated_at))+'</span></div><div class="mcp-card-result" id="mcp-card-result-'+x.id+('">' + CHU.chuaKetNoiCauHinhDa + '</div><div class="item-card-actions"><button class="mini-btn" data-action="mcp-connect" data-id="')+x.id+'" '+((x.enabled===false||x.enabled===0)?"disabled":"")+('>' + CHU.ketNoi + '</button><button class="mini-btn" data-action="edit" data-id="')+x.id+'">'+ico("edit")+(' ' + CHU.cauHinh + '</button><button class="mini-btn" data-action="toggle" data-id="')+x.id+'">'+((x.enabled===false||x.enabled===0)?ico("play")+CHU.batServer:ico("pause")+CHU.tatServer)+'</button><button class="mini-btn danger" data-action="trash" data-id="'+x.id+'">'+ico("trash")+(' ' + CHU.xoa + '</button></div></article>')}).join(""):'<div class="empty-state"><div class="empty-icon">'+ico("server")+'</div><h3>'+(q?CHU.khongTimThayMcpServer:CHU.chuaCoMcpServer)+('</h3><p>' + CHU.themMotMcpServerBangCau + '</p><button class="primary" data-action="create">')+ico("plus")+(' ' + CHU.themMcpServer2 + '</button></div>'));list.forEach(x=>refreshMcpCard(x.id))}
async function refreshMcpCard(id){const card=document.querySelector('[data-mcp-card="'+CSS.escape(id)+'"]');if(!card)return;try{const s=await api('/api/tools/'+encodeURIComponent(id)+'/mcp/status');const pill=card.querySelector('.mcp-connection-state'),btn=card.querySelector('[data-action="mcp-connect"], [data-action="mcp-disconnect"]'),result=card.querySelector('.mcp-card-result');if(!pill||!btn)return;pill.textContent=s.connected?CHU.daKetNoi2:s.state==='disabled'?CHU.daTat:CHU.chuaKetNoi;pill.classList.toggle('mcp-off',!s.connected);pill.classList.toggle('mcp-on',!!s.connected);btn.dataset.action=s.connected?'mcp-disconnect':'mcp-connect';btn.textContent=s.connected?CHU.ngatKetNoi:CHU.ketNoi;btn.disabled=!s.enabled;if(result&&s.connected)result.innerHTML=('<strong>' + CHU.daKetNoi3 + '</strong><span>')+esc(s.tool_count)+(' ' + CHU.toolsDaTai + '</span>');else if(result&&s.state==='disconnected')result.textContent=CHU.chuaKetNoiCauHinhVa}catch(e){const pill=card.querySelector('.mcp-connection-state');if(pill)pill.textContent=CHU.khongXacDinh}}
async function connectMcpServer(id){const item=state.items.find(x=>x.id===id);if(!item)return;let cfg={};try{cfg=JSON.parse(item.config_json||"{}")}catch(e){}const target=cfg.protocol==="stdio"?[cfg.command,...(cfg.args||[])].join(" "):cfg.endpoint;if(!target)throw new Error(CHU.thieuEndpointHoacCommandTrongCau);if(!await customConfirm({icon:"check",title:CHU.ketNoi+" "+item.name,subtitle:target+CHU.seDuocKichHoatDeDoc,tone:"neutral",confirmLabel:CHU.dongY}))return;const host=$("#mcp-card-result-"+id),card=document.querySelector('[data-mcp-card="'+CSS.escape(id)+'"]'),button=card?.querySelector('[data-action="mcp-connect"], [data-action="mcp-disconnect"]');if(button){button.disabled=true;button.textContent=CHU.dangKetNoi}host.textContent=CHU.dangKetNoiVaTaiDanh;try{const d=await api("/api/tools/"+encodeURIComponent(id)+"/mcp/connect",{method:"POST",body:JSON.stringify({confirm:true})});host.innerHTML=("<strong>" + CHU.daKetNoi3 + "</strong><span>")+esc(d.count)+" tools · "+esc(d.transport_mode==="stdio"?"stdio local":d.transport_mode==="modern"?"MCP stateless":"MCP legacy")+" · protocol "+esc(d.protocol_version||CHU.daKhoiTao)+"</span>";toast(CHU.daKetNoi+item.name);await refreshMcpCard(id)}catch(e){host.textContent=CHU.loiKetNoi2+e.message;const pill=card?.querySelector('.mcp-connection-state');if(pill)pill.textContent=CHU.loiKetNoi;if(button){button.disabled=false;button.textContent=CHU.thuKetNoiLai;button.dataset.action='mcp-connect'}toast(e.message,true)}}
async function disconnectMcpServer(id){const item=state.items.find(x=>x.id===id);if(!item)return;if(!await customConfirm({icon:"warning",title:CHU.ngatKetNoi2+item.name,subtitle:CHU.phienMcpSeDongCauHinh,tone:"neutral",confirmLabel:CHU.dongY}))return;const card=document.querySelector('[data-mcp-card="'+CSS.escape(id)+'"]'),button=card?.querySelector('[data-action="mcp-disconnect"]'),host=$("#mcp-card-result-"+id);if(button){button.disabled=true;button.textContent=CHU.dangNgat}try{await api('/api/tools/'+encodeURIComponent(id)+'/mcp/disconnect',{method:'POST',body:JSON.stringify({})});toast(CHU.daNgatKetNoi+item.name);await refreshMcpCard(id)}catch(e){if(host)host.textContent=CHU.khongNgatDuocKetNoi+e.message;toast(e.message,true)}finally{if(button)button.disabled=false}}
/* chọn nhiều trong Lưu trữ và Thùng rác của Kho dữ liệu (dùng lại ô tích, dòng Chọn tất cả và thanh chọn của Kanban) */
var libSel={archive:new Set(),trash:new Set()},libBusy=false;
function libAll(kind){return kind==="trash"?state.trash:state.archived}
function libList(kind){const all=libAll(kind);return window.pageFilter?window.pageFilter(kind,all):all}
function libIds(kind,list){const ok=new Set(list.map(x=>x.id));return [...libSel[kind]].filter(id=>ok.has(id))}
function libPickBtn(st,attr,label){return '<button type="button" class="tk-col-pick tk-col-pick-'+st+'" '+attr+' aria-pressed="'+(st==="all"?"true":st==="part"?"mixed":"false")+'" title="'+label+'" aria-label="'+label+'"><span class="tk-pick"></span></button>'}
function libHead(kind,list){
 if(!list.length)return "";
 const n=libIds(kind,list).length,st=!n?"none":n===list.length?"all":"part";
 const actions=n?(kind==="trash"
  ?('<button type="button" class="mini-btn" data-lib-act="restore">' + ico("undo") + CHU.khoiPhuc + '</button><button type="button" class="mini-btn danger tk-danger" data-lib-act="purge">' + ico("trash") + CHU.xoaVinhVien + '</button>')
  :('<button type="button" class="mini-btn" data-lib-act="back">' + ico("undo") + CHU.chuyenVeWorkspace + '</button><button type="button" class="mini-btn danger tk-danger" data-lib-act="trash">' + ico("trash") + CHU.chuyenVaoThungRac + '</button>')):"";
 return '<div class="tk-list-bar lib-list-bar"><div class="tk-list-all lib-list-all'+(n?' is-active':'')+'" data-lib-all="'+kind+'">'+libPickBtn(st,'data-lib-all="'+kind+'"',st==="all"?CHU.boChonTatCa:CHU.chonTatCa)+'<span>'+(n?CHU.daChon+n:CHU.chonTatCa)+'</span></div>'+actions+'</div>';
}
function libCard(html,item,kind){const on=libSel[kind].has(item.id);html=html.replace('<article class="','<article data-lib-id="'+esc(item.id)+'" class="'+(on?"lib-sel ":""));return html.replace(/(<div class="(?:article-kicker|item-card-top)">)/,'$1'+libPickBtn(on?"all":"none",'data-lib-pick="'+esc(item.id)+'"',on?CHU.boChonMucNay:CHU.chonMucNay))}
function libRerender(kind){if(kind==="trash")renderTrash();else renderArchive()}
function libBarSync(kind){const bar=document.getElementById(kind+"-selbar");if(bar)bar.classList.add("hidden")}
function libBarSyncAll(){libBarSync("archive");libBarSync("trash")}
function libInit(){if(libInit.done)return;const a=document.getElementById("archive-page"),t=document.getElementById("trash-page");if(!a||!t)return;libInit.done=true;[a,t].forEach(p=>new MutationObserver(libBarSyncAll).observe(p,{attributes:true,attributeFilter:["class"]}))}
libInit();document.addEventListener("DOMContentLoaded",()=>{libInit();if(!(window.__scmBoot&&window.__scmBoot.scrollContent>0)){try{const c=$(".content");if(c)c.scrollTo({top:0,left:0,behavior:"instant"});window.scrollTo({top:0,left:0,behavior:"instant"})}catch(e){}}});
(()=>{
 const timers=new WeakMap();
 const mark=(el)=>{
  if(!el||!(el instanceof Element))return;
  el.classList.add("is-scrolling");
  const prev=timers.get(el);
  if(prev)clearTimeout(prev);
  timers.set(el,setTimeout(()=>el.classList.remove("is-scrolling"),700));
 };
 const findScrollable=(start,dx,dy)=>{
  let el=start instanceof Element?start:null;
  const horiz=Math.abs(dx)>Math.abs(dy);
  while(el&&el!==document.documentElement){
   const st=getComputedStyle(el);
   const canY=!horiz&&(st.overflowY==="auto"||st.overflowY==="scroll")&&el.scrollHeight>el.clientHeight+1;
   const canX=horiz&&(st.overflowX==="auto"||st.overflowX==="scroll")&&el.scrollWidth>el.clientWidth+1;
   if(canY||canX)return el;
   el=el.parentElement;
  }
  return null;
 };
 document.addEventListener("scroll",(e)=>mark(e.target),{capture:true,passive:true});
 document.addEventListener("wheel",(e)=>{const el=findScrollable(e.target,e.deltaX,e.deltaY);if(el)mark(el);},{capture:true,passive:true});
})();
/* đồng bộ thanh cuộn mảnh dùng chung (.content, #skill-view-content khi cắm chuột và cột Kanban) */
window.scmSb=(()=>{
 let probe,classic=false;
 const listeners=new Set();
 const notify=()=>{
  const cur=!!probe&&(probe.offsetWidth-probe.clientWidth>0);
  if(cur===classic)return;
  classic=cur;
  document.documentElement.classList.toggle("scm-mouse-sb",classic);
  listeners.forEach(fn=>{try{fn(classic);}catch{}});
 };
 const ensureProbe=()=>{
  if(probe||!document.body)return;
  probe=document.createElement("div");
  probe.setAttribute("aria-hidden","true");
  probe.style.cssText="position:fixed;top:-99px;left:-99px;width:50px;height:1px;overflow-y:scroll;scrollbar-width:thin;visibility:hidden;pointer-events:none";
  const inner=document.createElement("div");
  inner.style.height="10px";
  probe.appendChild(inner);
  document.body.appendChild(probe);
  classic=probe.offsetWidth-probe.clientWidth>0;
  document.documentElement.classList.toggle("scm-mouse-sb",classic);
  if(window.ResizeObserver)new ResizeObserver(notify).observe(inner);
 };
 const sync=(wrap,sb,thumb,opts={})=>{
  if(!wrap||!sb||!thumb)return;
  const ch=wrap.clientHeight,sh=wrap.scrollHeight;
  const active=(!opts.onlyMouse||classic)&&ch>0&&sh>ch+2;
  sb.hidden=!active;
  sb.classList.toggle("active",active);
  if(!active)return;
  const pad=opts.pad??4,minH=opts.minH??36;
  const trackH=Math.max(24,ch-pad*2);
  const thumbH=Math.min(trackH,Math.max(minH,Math.round(trackH*(ch/sh))));
  const maxScroll=Math.max(1,sh-ch),maxTop=Math.max(1,trackH-thumbH);
  sb.style.top=(wrap.offsetTop+pad)+"px";
  sb.style.height=trackH+"px";
  if(opts.alignHost&&sb.parentElement){
   const hr=sb.parentElement.clientWidth,gap=Math.max(0,hr-wrap.offsetLeft-wrap.offsetWidth);
   sb.style.right=gap+"px";
  }
  thumb.style.height=thumbH+"px";
  thumb.style.transform="translateY("+Math.round((wrap.scrollTop/maxScroll)*maxTop)+"px)";
 };
 const bind=(wrap,sb,thumb,opts={})=>{
  if(!wrap||!sb||!thumb||wrap.dataset.scmSbBound)return;
  wrap.dataset.scmSbBound="1";
  let hideTimer=0;
  const wake=()=>{
   if(!opts.wake)return;
   sb.classList.add("show");
   clearTimeout(hideTimer);
   hideTimer=setTimeout(()=>sb.classList.remove("show"),950);
  };
  wrap.addEventListener("scroll",()=>{(opts.syncFn?opts.syncFn():sync(wrap,sb,thumb,opts));wake();},{passive:true});
  if(opts.wake){
   wrap.addEventListener("wheel",wake,{passive:true});
   wrap.addEventListener("touchstart",wake,{passive:true});
  }
  if(opts.hoverWake){   /* rê chuột hoặc ngón vào vùng cuộn thì thanh hiện (web không biết khi chạm 2 ngón mà chưa cuộn) */
   let last=0;
   wrap.addEventListener("pointerenter",()=>{sync(wrap,sb,thumb,opts);wake();},{passive:true});
   wrap.addEventListener("pointermove",()=>{const n=Date.now();if(n-last>400){last=n;wake();}},{passive:true});
  }
  sb.addEventListener("pointerdown",e=>{
   if(e.button!==0)return;
   e.preventDefault();
   if(wrap.classList&&wrap.classList.contains("content"))window.scmClearContentScroll?.();
   const ch=wrap.clientHeight,sh=wrap.scrollHeight;
   if(sh<=ch)return;
   const rect=sb.getBoundingClientRect(),thumbH=thumb.offsetHeight||(opts.minH??36);
   const maxTop=Math.max(1,rect.height-thumbH),maxScroll=Math.max(1,sh-ch);
   if(e.target!==thumb){
    wrap.scrollTop=Math.max(0,Math.min(1,(e.clientY-rect.top-thumbH/2)/maxTop))*maxScroll;
   }
   const startY=e.clientY,startScroll=wrap.scrollTop;
   sb.classList.add("drag");
   try{sb.setPointerCapture(e.pointerId);}catch{}
   const onMove=ev=>{wrap.scrollTop=startScroll+((ev.clientY-startY)/maxTop)*maxScroll;};
   const onUp=()=>{
    sb.classList.remove("drag");
    wake();
    window.removeEventListener("pointermove",onMove);
    window.removeEventListener("pointerup",onUp);
    window.removeEventListener("pointercancel",onUp);
   };
   window.addEventListener("pointermove",onMove);
   window.addEventListener("pointerup",onUp);
   window.addEventListener("pointercancel",onUp);
  });
 };
 const mountPageBar=(wrapSel,opts={})=>{
  const wrap=document.querySelector(wrapSel);
  if(!wrap||!wrap.parentElement)return;
  const host=wrap.parentElement;
  let sb=host.querySelector(":scope > .scm-sb");
  if(!sb){
   sb=document.createElement("div");
   sb.className="scm-sb";
   sb.setAttribute("aria-hidden","true");
   sb.hidden=true;
   sb.innerHTML='<div class="scm-sb-thumb"></div>';
   host.appendChild(sb);
  }
  const thumb=sb.querySelector(".scm-sb-thumb");
  const fullOpts={pad:12,minH:44,onlyMouse:true,alignHost:true,...opts};
  let rid=0;
  const rafSync=()=>{
   if(!classic&&sb.hidden)return;
   if(!rid)rid=requestAnimationFrame(()=>{rid=0;sync(wrap,sb,thumb,fullOpts);});
  };
  bind(wrap,sb,thumb,fullOpts);
  listeners.add(rafSync);
  window.addEventListener("resize",rafSync);
  if(window.ResizeObserver)new ResizeObserver(rafSync).observe(wrap);
  if(window.MutationObserver)new MutationObserver(rafSync).observe(wrap,{childList:true,subtree:true,attributes:true,attributeFilter:["class","hidden","style"]});
  rafSync();
 };
 /* thanh cuộn nổi kiểu Apple cỡ nhỏ (5px) tự gắn cho mọi vùng cuộn dọc còn lại (hộp thoại, danh sách, menu, nhật ký). Thanh là phần tử fixed ở body nên không cần cha có position. */
 const AUTO_SEL=[".modal",".modal-body",".team-key-body",".action-dialog",".action-dialog-body",".action-dialog-items",".uni-modal-body",".imp-body",".tk-gitv-body",".uni-pop-list",".uni-labelmenu-list",".tk-combo-menu",".skill-link-search-results",".tk-draft-list",".tk-log",".skill-file-list",".skill-file-preview",".skill-version-list",".skill-links-list",".lm-list",".ss-hist-scroll",".ss-all-list",".skill-history-pop",".ov-gm-list",".ov-gm-tcol",".ag-log",".ag-check-out","#mcp-result","#team-proj-checks","#cdh-tab-list",".mem-pending-scroll",".mem-entries-scroll",".sidebar>nav"].join(",");
 const autos=new Map();
 const AUTO_OPTS={pad:6,minH:36,wake:true,hoverWake:true};
 const syncAuto=wrap=>{
  const o=autos.get(wrap);
  if(!o)return;
  const {sb,thumb}=o;
  /* Đọc toàn bộ hình học/kiểu trước khi ghi style để tránh layout thrashing mỗi khung hình */
  const ch=wrap.clientHeight,sh=wrap.scrollHeight,r=wrap.getBoundingClientRect();
  const inView=r.right>0&&r.left<window.innerWidth&&r.bottom>0&&r.top<window.innerHeight;   /* thanh bên trượt ra ngoài màn hình (điện thoại) thì không hiện */
  const shown=wrap.checkVisibility?wrap.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}):true;   /* popup đóng bằng visibility/opacity thì không hiện thanh */
  const openBackdrops=[...document.querySelectorAll(".modal-backdrop:not(.hidden)")];
  const topBackdrop=openBackdrops.length?openBackdrops[openBackdrops.length-1]:null;
  const obscuredByModal=Boolean(topBackdrop&&!topBackdrop.contains(wrap));
  const active=wrap.isConnected&&shown&&inView&&!obscuredByModal&&r.width>0&&r.height>0&&ch>0&&sh>ch+2;
  if(!active){
   sb.hidden=true;
   sb.classList.remove("active");
   if(!shown&&inView&&r.width>0&&sh>ch+2&&(o.tries||0)<12){o.tries=(o.tries||0)+1;setTimeout(()=>syncAuto(wrap),120);}   /* hộp thoại đang mờ dần khi mở: kiểm lại sau ít phút */
   return;
  }
  o.tries=0;
  const br=parseFloat(getComputedStyle(wrap).borderTopRightRadius)||0;
  const pad=br>0?Math.max(AUTO_OPTS.pad,Math.round(br*0.75)):AUTO_OPTS.pad;   /* vùng bo góc: chừa 0.75*br (12px với bo 16px) để thanh cuộn nằm gọn dưới đoạn cong góc bo */
  const trackH=Math.max(24,ch-pad*2);
  const thumbH=Math.min(trackH,Math.max(AUTO_OPTS.minH,Math.round(trackH*(ch/sh))));
  const maxScroll=Math.max(1,sh-ch),maxTop=Math.max(1,trackH-thumbH);
  const sbT=r.top+wrap.clientTop+pad,sbL=r.left+wrap.clientLeft+wrap.clientWidth-10;
  /* thanh là phần tử fixed nên không tự bị cắt theo vùng cuộn cha và thanh nút dính ở đáy hộp thoại; tính phần vùng cuộn thật sự nhìn thấy, cắt thanh theo đó, nhìn thấy quá ít thì ẩn */
  let vt=r.top,vb=r.bottom;
  for(let an=wrap.parentElement;an&&an!==document.body&&an!==document.documentElement;an=an.parentElement){
   if(/auto|scroll|hidden|clip/.test(getComputedStyle(an).overflowY)){const ar=an.getBoundingClientRect();if(ar.top>vt)vt=ar.top;if(ar.bottom<vb)vb=ar.bottom;}
  }
  const mo=wrap.closest(".modal"),ft=(mo&&mo!==wrap&&!wrap.closest(".modal-actions"))?mo.querySelector(".modal-actions"):null;
  if(ft){const fr=ft.getBoundingClientRect();if(fr.height>0&&fr.top>vt&&fr.top<vb)vb=fr.top;}
  const scrollTop=wrap.scrollTop;
  let clipStr="";
  if(vt>sbT+0.5||vb<sbT+trackH-0.5){
   clipStr="inset("+Math.max(0,vt-sbT)+"px 0 "+Math.max(0,(sbT+trackH)-vb)+"px 0)";
  }else if(br>0){
   clipStr="inset("+(r.top-sbT)+"px "+((sbL+10)-r.right)+"px "+((sbT+trackH)-r.bottom)+"px "+(r.left-sbL)+"px round "+br+"px)";
  }
  /* Ghi toàn bộ style trong một lượt sau khi đã đọc xong */
  sb.hidden=false;
  sb.classList.add("active");
  sb.style.top=sbT+"px";
  sb.style.left=sbL+"px";
  sb.style.height=trackH+"px";
  sb.style.visibility=(vb-vt<AUTO_OPTS.minH)?"hidden":"";
  sb.style.clipPath=clipStr;
  thumb.style.height=thumbH+"px";
  thumb.style.transform="translateY("+Math.round((scrollTop/maxScroll)*maxTop)+"px)";
 };
 let autoRid=0;
 const syncAllAuto=()=>{
  if(autoRid)return;
  autoRid=requestAnimationFrame(()=>{
   autoRid=0;
   autos.forEach((o,wrap)=>{
    if(!wrap.isConnected){o.ro&&o.ro.disconnect();o.mo&&o.mo.disconnect();o.sb.remove();autos.delete(wrap);return;}
    syncAuto(wrap);
   });
  });
 };
 const attachAuto=wrap=>{
  if(autos.has(wrap)||!document.body)return;
  const sb=document.createElement("div");
  sb.className="scm-sb-auto";
  sb.setAttribute("aria-hidden","true");
  sb.hidden=true;
  sb.innerHTML='<div class="scm-sb-auto-thumb"></div>';
  document.body.appendChild(sb);
  const thumb=sb.firstChild;
  const o={sb,thumb};
  autos.set(wrap,o);
  wrap.classList.add("scm-sb-own");
  const fn=()=>syncAuto(wrap);
  bind(wrap,sb,thumb,{...AUTO_OPTS,syncFn:fn});
  if(window.ResizeObserver){o.ro=new ResizeObserver(fn);o.ro.observe(wrap);}
  if(window.MutationObserver){o.mo=new MutationObserver(syncAllAuto);o.mo.observe(wrap,{childList:true,subtree:true,characterData:true});}
  fn();
 };
 const scanAuto=root=>{
  if(!root||root.nodeType!==1)return;
  if(root.matches&&root.matches(AUTO_SEL))attachAuto(root);
  if(root.querySelectorAll)root.querySelectorAll(AUTO_SEL).forEach(attachAuto);
 };
 const initAuto=()=>{
  scanAuto(document.body);
  if(window.MutationObserver)new MutationObserver(ms=>{
   ms.forEach(m=>m.addedNodes.forEach(scanAuto));
   syncAllAuto();
  }).observe(document.body,{childList:true,subtree:true});
  /* khung popup mở/đóng, đổi chỗ, trượt hoặc mờ dần (đổi class, style, open... mà không đổi nội dung) cũng phải tính lại thanh cuộn. Bố cục có thể còn xê dịch vài khung hình sau khi bấm, nên chạy vòng "chờ ổn định" mỗi khung hình trong 700ms; không thì thanh kẹt ở chỗ cũ rồi tự hết */
  let settleUntil=0,settling=false;
  const settle=()=>{
   settleUntil=performance.now()+700;
   if(settling)return;
   settling=true;
   const tick=()=>{
    autos.forEach((o,wrap)=>{if(wrap.isConnected)syncAuto(wrap);});
    if(performance.now()<settleUntil)requestAnimationFrame(tick);else{settling=false;syncAllAuto();}
   };
   requestAnimationFrame(tick);
  };
  if(window.MutationObserver)new MutationObserver(ms=>{
   if(ms.some(m=>m.target&&m.target.nodeType===1&&(m.target.matches(AUTO_SEL)||m.target.closest?.(".modal-backdrop,.uni-labelmenu,.uni-pop,.ss-hist,.tk-combo-menu")||m.target.querySelector?.(AUTO_SEL))))settle();
  }).observe(document.body,{attributes:true,attributeFilter:["class","style","hidden","open","aria-expanded","aria-hidden","data-open"],subtree:true});
  ["transitionend","animationend","toggle","focusin","click"].forEach(ev=>document.addEventListener(ev,settle,{capture:true,passive:true}));
  document.addEventListener("input",e=>{if(e.target?.closest?.(AUTO_SEL))syncAllAuto();},{capture:true,passive:true});
  window.addEventListener("resize",syncAllAuto);
  document.addEventListener("scroll",syncAllAuto,{capture:true,passive:true});
 };
 const init=()=>{ensureProbe();mountPageBar(".content");mountPageBar("#skill-view-content");mountPageBar("#mem-profile-view");initAuto();};
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);
 else init();
 return{isClassic:()=>{ensureProbe();return classic;},onChange:fn=>{ensureProbe();listeners.add(fn);},sync,bind};
})();
async function libRun(ids,fn){const ok=[],bad=[];for(const id of ids){try{await fn(id);ok.push(id)}catch(e){bad.push(id)}}return{ok,bad}}
document.addEventListener("click",async e=>{
 const pk=e.target.closest("[data-lib-pick]"),al=e.target.closest("[data-lib-all]"),ac=e.target.closest("[data-lib-act]");
 if(!pk&&!al&&!ac)return;
 const el=pk||al||ac;
 const kind=(el.closest(".lib-selbar")||{id:""}).id.replace("-selbar","")||(el.closest("#trash-page")?"trash":el.closest("#archive-page")?"archive":"");
 if(kind!=="trash"&&kind!=="archive")return;
 if(pk){const id=pk.dataset.libPick;if(libSel[kind].has(id))libSel[kind].delete(id);else libSel[kind].add(id);return libRerender(kind)}
 if(al){const list=libList(kind);if(libIds(kind,list).length===list.length)list.forEach(x=>libSel[kind].delete(x.id));else list.forEach(x=>libSel[kind].add(x.id));return libRerender(kind)}
 const act=ac.dataset.libAct;
 if(act==="none"){libSel[kind].clear();return libRerender(kind)}
 const ids=libIds(kind,libList(kind));if(!ids.length||libBusy)return;
 const items=ids.map(id=>libAll(kind).find(x=>x.id===id)).filter(Boolean),names=items.map(x=>x.name),n=ids.length;
 libBusy=true;
 try{
  if(act==="back"){
   const r=await libRun(ids,id=>api("/api/items/"+encodeURIComponent(id)+"/unarchive",{method:"POST",body:JSON.stringify({})}));
   libSel[kind].clear();await loadAll();toast(CHU.daChuyen+(r.ok.length===1?CHU.tep6:r.ok.length+CHU.tep)+CHU.veWorkspace+(r.bad.length?" "+r.bad.length+CHU.tepKhongChuyenDuoc:""),r.bad.length>0&&!r.ok.length)
  }else if(act==="restore"){
   let toArch=0;const r=await libRun(ids,async id=>{const rd=await api("/api/items/"+encodeURIComponent(id)+"/restore",{method:"POST",body:JSON.stringify({})});if(rd&&rd.item&&rd.item.status==="archived")toArch++});
   libSel[kind].clear();await loadAll();{const nOk=r.ok.length,who=nOk===1?CHU.tep6:nOk+CHU.tep,okMsg=!nOk?"":!toArch?CHU.khoiPhucTepVeWorkspace.split("{x}").join(who):toArch===nOk?CHU.khoiPhucTepVeLuuTru.split("{x}").join(who):CHU.khoiPhucTepWorkspaceVaLuuTru.split("{x}").join(who).split("{w}").join(nOk-toArch).split("{a}").join(toArch);toast([okMsg,r.bad.length?r.bad.length+CHU.tepChuaKhoiPhucDuoc:""].filter(Boolean).join(", "),r.bad.length>0&&!r.ok.length)}
  }else if(act==="trash"){
   const r=await libRun(ids,id=>api("/api/items/"+encodeURIComponent(id)+"/trash",{method:"POST",body:JSON.stringify({})}));
   libSel[kind].clear();await loadAll();
   if(r.ok.length){const okIds=r.ok.slice();toast(r.ok.length===1?CHU.daChuyenTepVaoThungRac:(CHU.daChuyen+r.ok.length+CHU.tepVaoThungRac),false,CHU.hoanTac,async()=>{try{await libRun(okIds,id=>api("/api/items/"+encodeURIComponent(id)+"/restore",{method:"POST",body:JSON.stringify({})}));await loadAll();toast(CHU.daHoanTac)}catch(e){toast(e.message,true)}})}
   else if(r.bad.length)toast(r.bad.length+CHU.tepKhongChuyenDuoc,true)
  }else if(act==="purge"){
   const title=CHU.xacNhanXoaVinhVienTep;
   const subtitle=n===1?(CHU.thaoTacNaySeXoaVinh2+names[0].replace(/\.+$/,"")+CHU.banCoChacChanMuonTiep):(CHU.thaoTacNaySeXoaVinh+n+CHU.tepTrongThungRacBanCo);
   const ok=await customConfirm({icon:"trash",title:title,subtitle:subtitle,tone:"danger",destructive:true,confirmLabel:CHU.dongY});
   if(!ok)return;
   const r=await libRun(ids,id=>api("/api/items/"+encodeURIComponent(id),{method:"DELETE",body:JSON.stringify({confirm:true})}));
   libSel[kind].clear();await loadAll();
   if(r.bad.length)toast(CHU.daXoa+r.ok.length+"/"+n+CHU.tep4+r.bad.length+CHU.tepChuaXoaHayKiemTra,true);else toast(CHU.daXoaVinhVien+(r.ok.length===1?CHU.tep6:r.ok.length+CHU.tep))
  }
 }catch(err){toast(err.message,true)}finally{libBusy=false}
});
document.addEventListener("keydown",e=>{if(e.key!=="Escape"||document.querySelector(".modal-backdrop:not(.hidden)"))return;["archive","trash"].forEach(k=>{const p=document.getElementById(k+"-page");if(p&&!p.classList.contains("hidden")&&libSel[k].size){libSel[k].clear();libRerender(k)}})});
function renderTrash(){if(!state._loadedOnce){window.scmRenderListLoading?.("#trash-list","#trash-pager");return}const all=state.trash,list=window.pageFilter?window.pageFilter("trash",all):all;const size=gridPageSize($("#trash-list"));window.scmSetCount($("#trash-count"),all.length);window.scmSaveNavCount?.("trash-count",all.length);$("#stat-trash").textContent=all.length;const emptyButton=$("#empty-trash-btn");if(emptyButton){emptyButton.disabled=all.length===0||emptyButton.dataset.busy==="true";emptyButton.textContent=CHU.donSachThungRac}const nextHtml=list.length?libHead("trash",list)+pageSlice("trash",list,size).map(x=>libCard(card(x,"trash"),x,"trash")).join(""):all.length?'<div class="empty-state"><div class="empty-icon">'+ico("trash")+('</div><h3>' + CHU.khongTimThayKetQua + '</h3><p>' + CHU.thuTuKhoaHoacDanhMuc + '</p></div>'):'<div class="empty-state"><div class="empty-icon">'+ico("trash")+('</div><h3>' + CHU.thungRacDangTrong + '</h3><p>' + CHU.thungRacTepMoTa + '</p></div>');const th=$("#trash-list");if(!window.scmSwr?.sameDom(th,nextHtml))th.innerHTML=nextHtml;renderPager("trash","#trash-pager",list.length,size,true);libBarSync("trash")}
async function emptyTrash(){const items=state.trash.slice();if(!items.length)return;const n=items.length;const ok=await customConfirm({icon:"trash",title:CHU.xacNhanXoaVinhVienTep,subtitle:CHU.thaoTacNaySeXoaVinh+n+CHU.tepTrongThungRacBanCo,tone:"danger",destructive:true,confirmLabel:CHU.dongY});if(!ok)return;const button=$("#empty-trash-btn");button.dataset.busy="true";button.disabled=true;let deleted=0,failed=[];try{for(const item of items){try{await api("/api/items/"+encodeURIComponent(item.id),{method:"DELETE",body:JSON.stringify({confirm:true})});deleted++}catch(e){failed.push(item.name+": "+e.message)}}await loadAll();if(failed.length){toast(CHU.daXoa+deleted+"/"+items.length+CHU.tep4+failed.length+CHU.tepChuaXoaHayKiemTra,true);console.error("Empty trash partial failures",failed)}else{toast(CHU.daDonSachThungRacXoa+(deleted===1?CHU.c1Tep:deleted+CHU.tep)+CHU.doUngDungQuanLy)}}catch(e){toast(CHU.khongTheDonSachThungRac+e.message,true)}finally{button.dataset.busy="false";button.disabled=state.trash.length===0;renderTrash()}}
$("#empty-trash-btn")?.addEventListener("click",emptyTrash);
function renderArchive(){if(!state._loadedOnce){window.scmRenderListLoading?.("#archive-list","#archive-pager");return}const all=state.archived,list=window.pageFilter?window.pageFilter("archive",all):all;const size=gridPageSize($("#archive-list"));window.scmSetCount($("#archive-count"),all.length);window.scmSaveNavCount?.("archive-count",all.length);const nextHtml=list.length?libHead("archive",list)+pageSlice("archive",list,size).map(x=>libCard(card(x,"archive"),x,"archive")).join(""):all.length?'<div class="empty-state"><div class="empty-icon">'+ico("archive")+('</div><h3>' + CHU.khongTimThayKetQua + '</h3><p>' + CHU.thuTuKhoaHoacDanhMuc + '</p></div>'):'<div class="empty-state"><div class="empty-icon">'+ico("archive")+('</div><h3>' + CHU.chuaCoMucLuuTru + '</h3><p>' + CHU.luuTruTepMoTa + '</p></div>');const ah=$("#archive-list");if(!window.scmSwr?.sameDom(ah,nextHtml))ah.innerHTML=nextHtml;renderPager("archive","#archive-pager",list.length,size,true);libBarSync("archive")}
/* chuẩn hóa số đếm gọn (> max hiện max+, rê chuột hiện số thật; mặc định 999+, riêng nút lọc 99+) */
window.SCM_COUNT_MAX=window.SCM_COUNT_MAX||{badge:999,filter:99};
window.scmFormatCount=function(n,max=window.SCM_COUNT_MAX.badge){const num=Number(n);if(!Number.isFinite(num))return String(n??"");return num>max?max+"+":String(num)};
window.scmSetCount=function(el,n,opts){if(!el)return;const o=typeof opts==="object"&&opts!==null?opts:{unit:opts};const max=o.max??window.SCM_COUNT_MAX.badge,unit=o.unit!==undefined?o.unit:CHU.tep,tip=o.tip!==false;const num=Number(n),valid=Number.isFinite(num);el.textContent=valid?window.scmFormatCount(num,max):String(n??"");if(valid){el.dataset.count=String(num);if(tip&&num>max)el.title=num.toLocaleString(window.liteLanguage.locale)+unit;else el.removeAttribute("title")}else{delete el.dataset.count;el.removeAttribute("title")}};
window.scmSetFilterCount=function(btn,countEl,n,tpl,max=window.SCM_COUNT_MAX.filter){if(countEl)window.scmSetCount(countEl,n,{max,tip:false});if(!btn)return;const num=Number(n);if(Number.isFinite(num)&&num>max&&tpl)btn.title=tpl.replace("{n}",num.toLocaleString(window.liteLanguage.locale));else btn.removeAttribute("title")};
/* Số tệp cạnh tên tab: chỉ đếm mục đang dùng (state.items), không tính lưu trữ và Thùng rác. Riêng Công cụ & kết nối cộng thêm 1 mục Chrome DevTools đã tích hợp. */
function navNum(n){return n<10000?n.toLocaleString(window.liteLanguage.locale):n<1000000?(Math.round(n/100)/10).toString().replace(/\.0$/,"")+"k":(Math.round(n/100000)/10).toString().replace(/\.0$/,"")+"M"}
function getIntegratedToolsCount(){let n=0;if(document.querySelector('#tools-subnav [data-tools-sub="chrome-devtools"]')||document.getElementById("chrome-devtools-page"))n++;if(document.querySelector('#tools-subnav [data-tools-sub="memory-mcp"]')||document.getElementById("mem-mcp-panel"))n++;return n}
function getToolsNavCount(items){const list=Array.isArray(items)?items:(state.items||[]);let mcp=0;for(const x of list){if(x&&x.type==="Tool")mcp++}return mcp+getIntegratedToolsCount()}
window.scmToolsNavCount=getToolsNavCount;
function navCountsUpdate(){if(!state._loadedOnce)return;const c={projects:0,knowledge:0,guides:0,rules:0,skills:0,tasks:0,tool:0};for(const x of state.items){if(x.type==="Skill")c[getSkillSection(x)]=(c[getSkillSection(x)]||0)+1;else if(x.type==="Tool")c.tool++}
 const set=(id,n)=>{const el=document.getElementById(id);if(el){window.scmSetCount(el,n);window.scmSaveNavCount?.(id,n);}};
 set("nav-count-projects",c.projects);set("nav-count-knowledge",c.knowledge);set("nav-count-guides",c.guides);set("nav-count-rules",c.rules);set("nav-count-skills",c.skills);set("nav-count-tool",c.tool+getIntegratedToolsCount());set("nav-count-shared",c.projects+c.knowledge+c.guides+c.rules+c.skills+(c.tasks||0));const sub=document.getElementById("stat-skills-sub");if(sub)sub.textContent=navNum(c.projects)+CHU.duAn2+navNum(c.knowledge)+CHU.kienThuc2+navNum(c.guides)+CHU.huongDan2+navNum(c.rules)+CHU.quyTac2+navNum(c.skills)+CHU.kyNang2}
window.markItemRead = function (id) {
  if (!id) return;
  try {
    const raw = localStorage.getItem("scmReadItems");
    const list = raw ? JSON.parse(raw) : [];
    if (Array.isArray(list) && !list.includes(id)) {
      list.push(id);
      if (list.length > 5000) list.splice(0, list.length - 5000);
      localStorage.setItem("scmReadItems", JSON.stringify(list));
    }
  } catch (e) {}
};
window.isItemRead = function (id) {
  if (!id) return false;
  try {
    const raw = localStorage.getItem("scmReadItems");
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) && list.includes(id);
  } catch (e) {
    return false;
  }
};
window.markAllItemsRead = function (scopeItems) {
  const targets = (Array.isArray(scopeItems) && scopeItems.length) ? scopeItems : (state.items || []).filter(x => x.type === "Skill");
  const toMark = [];
  for (const item of targets) {
    if (window.isItemNew(item)) {
      toMark.push(item.id);
    }
  }
  if (!toMark.length) return 0;
  try {
    const raw = localStorage.getItem("scmReadItems");
    const list = raw ? JSON.parse(raw) : [];
    for (const id of toMark) {
      if (!list.includes(id)) list.push(id);
    }
    if (list.length > 5000) list.splice(0, list.length - 5000);
    localStorage.setItem("scmReadItems", JSON.stringify(list));
  } catch (e) {}
  return toMark.length;
};
window.initReadItemsCache = function () {
  try {
    if (!localStorage.getItem("scmReadItemsInit")) {
      const currentIds = (state.items || []).map(x => x.id);
      localStorage.setItem("scmReadItems", JSON.stringify(currentIds));
      localStorage.setItem("scmReadItemsInit", "1");
    }
  } catch (e) {}
};
window.isItemNew = function (x) {
  if (!x) return false;
  if (x.id && window.isItemRead && window.isItemRead(x.id)) return false;
  if (x.edited_after_ingest === true) return false;
  if (x.ingested_at) return true;
  if (!x.created_at) return false;
  if (x.updated_at) {
    const created = new Date(x.created_at).getTime();
    const updated = new Date(x.updated_at).getTime();
    if (!isNaN(created) && !isNaN(updated) && (updated - created > 30 * 1000)) return false;
  }
  return true;
};

function renderOverview(){navCountsUpdate();if(!state._loadedOnce){window.scmRenderListLoading?.("#recent-list","#recent-pager",CHU.dangTai);return}let active=state.items;$("#stat-skills").textContent=active.filter(x=>x.type==="Skill").length;$("#stat-mcp").textContent=active.filter(x=>x.type==="Tool").length;$("#stat-trash").textContent=state.trash.length;let recent=active.filter(x=>x.type==="Skill").slice().sort((a,b)=>new Date(b.updated_at)-new Date(a.updated_at));$("#recent-list").innerHTML=recent.length?pageSlice("recent",recent,6).map(x=>{const isNew=window.isItemNew(x);const sec=getSkillSection(x);const catLabel={projects:CHU.duAn,knowledge:CHU.kienThuc,guides:CHU.huongDan,rules:CHU.quyTac,skills:CHU.kyNang,tasks:CHU.nhatKyCongViecAi}[sec]||CHU.kyNang;const pill=isNew?('<span class="status-pill status-pill-new">' + CHU.moiThem + '</span>'):('<span class="status-pill status-pill-edit">' + CHU.vuaSua + '</span>');return '<div class="recent-row" data-action="skill-view" data-id="'+esc(x.id)+'"><div class="record-icon">'+ico("doc")+'</div><div class="record-main"><strong>'+esc(x.name)+'</strong><small>'+catLabel+' · '+esc(relative(x.updated_at))+'</small></div><div class="recent-row-actions">'+pill+'<button type="button" class="mini-btn recent-edit-btn" data-action="edit" data-id="'+esc(x.id)+'" onclick="event.stopPropagation()">'+ico("edit")+(' ' + CHU.sua + '</button></div></div>');}).join(""):('<div class="empty-state"><h3>' + CHU.chuaCoTepNao + '</h3><p>' + CHU.themTepMoiVaoThuMuc + '</p></div>');renderPager("recent","#recent-pager",recent.length,6)}
let activityOffset=0,activityHasMore=false,activityLoading=false,activityRenderPending=false,activityTotal=0,activityPage=(window.__scmBoot&&window.__scmBoot.activityPage)||1,activityLatestId=null,activityLatestUpdatedAt="",activityRefreshPending=false;
const activityCountCache=new Map();
const ACTIVITY_PAGE_SIZE=20;
let activityRequestVersion=0;
const activityRowById=new Map();
function renderActivityPages(){
 const nav=$("#activity-pages");if(!nav)return;
 const totalPages=Math.max(1,Math.ceil(activityTotal/ACTIVITY_PAGE_SIZE));
 const pages=new Set([1,totalPages,activityPage-2,activityPage-1,activityPage,activityPage+1,activityPage+2]);
 const valid=[...pages].filter(n=>n>=1&&n<=totalPages).sort((a,b)=>a-b);let html="";
 const btn=(label,page,disabled=false,current=false)=>"<button type=\"button\" class=\"activity-page-btn"+(current?" active":"")+"\" data-activity-page=\""+page+"\""+(disabled?" disabled":"")+" aria-label=\""+window.liteLanguage.pagePrefix+page+"\""+(current?" aria-current=\"page\"":"")+">"+label+"</button>";
 html+=btn("«",1,activityPage===1)+btn("‹",activityPage-1,activityPage===1);
 let prev=0;for(const n of valid){if(prev&&n>prev+1){if(n===prev+2)html+=btn(String(prev+1),prev+1);else html+="<span class=\"activity-page-ellipsis\">…</span>"}html+=btn(String(n),n,false,n===activityPage);prev=n}   /* khoảng hở đúng 1 trang thì hiện số trang, không dùng … */
 html+=btn("›",activityPage+1,activityPage===totalPages)+btn("»",totalPages,activityPage===totalPages);
 nav.innerHTML=html;nav.classList.toggle("hidden",true);   /* thanh phân trang chỉ ở trên (nổi); dòng đếm và nút tải thêm ở dưới giữ nguyên */
 /* bản sao nổi ở trên danh sách */
 try{const panel=$("#activity-list")?.closest(".panel");if(panel){let top=document.getElementById("activity-pager-top");if(!top){top=document.createElement("div");top.id="activity-pager-top";top.className="pager-top activity-pagination";panel.parentNode.insertBefore(top,panel)}top.innerHTML='<small class="helper">'+window.liteLanguage.pagePrefix+activityPage.toLocaleString(window.liteLanguage.locale)+' / '+totalPages.toLocaleString(window.liteLanguage.locale)+' · '+Number(activityTotal).toLocaleString(window.liteLanguage.locale)+(' ' + CHU.hoatDong2 + '</small><nav class="activity-pages" aria-label="' + CHU.phanTrangNhatKyTren + '">')+html+'</nav>';top.classList.toggle("hidden",!activityTotal);top.classList.toggle("pager-top-static",totalPages<=1);syncPagerStickyTop()}}catch(e){}
}
async function goActivityPage(page){const totalPages=Math.max(1,Math.ceil(activityTotal/ACTIVITY_PAGE_SIZE));if(!Number.isFinite(page))return;activityPage=Math.max(1,Math.min(totalPages,page));activityOffset=(activityPage-1)*ACTIVITY_PAGE_SIZE;window.scmSaveF5State?.();await renderActivity(true)}
const pad2=n=>String(n).padStart(2,"0");
function fmtActTime(iso){if(!iso)return "—";if(window.liteLanguage.code==="en")return fmtDate(iso);const d=new Date(iso);if(isNaN(d.getTime()))return String(iso);return pad2(d.getHours())+":"+pad2(d.getMinutes())+":"+pad2(d.getSeconds())+" · "+pad2(d.getDate())+"/"+pad2(d.getMonth()+1)+"/"+d.getFullYear()}
function activityRowHtml(x){
 const labels={initialized:CHU.khoiTaoWorkspace,pinned:CHU.daGhimTep,unpinned:CHU.daBoGhimTep,task_created:CHU.daTaoCongViec,task_claimed:CHU.aiNhanCongViec,task_handoff:CHU.banGiaoCongViec,task_updated:CHU.daCapNhatCongViec,task_moved:CHU.daDoiCotCongViec,task_answered:CHU.ownerDaTraLoiCongViec,task_reopened:CHU.daMoLaiCongViec,task_trashed:CHU.daChuyenCongViecVaoThung,task_restored:CHU.daKhoiPhucCongViec,task_purged:CHU.daXoaVinhVienCongViec,created:CHU.daTao,updated:CHU.daCapNhat,archived:CHU.daChuyenTepVaoLuuTru,unarchived:CHU.daKhoiPhucTepKhoiLuu,trashed:CHU.daChuyenTepVaoThungRac,restored:CHU.daKhoiPhucTep,duplicated:CHU.daNhanBan,permanently_deleted:CHU.daXoaVinhVienTep,backup:CHU.daSaoLuuDatabase,full_backup:CHU.daSaoLuuToanWorkspace,workspace_restored:CHU.daKhoiPhucToanWorkspace,enabled:CHU.daBat,disabled:CHU.daTat,connection_test:CHU.kiemTraEndpoint,link_created:CHU.daTaoLienKet,link_deleted:CHU.daGoLienKet,imported:CHU.daNhapJson,mcp_tool_called:CHU.daGoiCongCuMcp,pns_flow:CHU.lenhSystemFlow,pns_history_imported:CHU.lichSuSystemFlowNhapTu,skill_version_created:CHU.daLuuPhienBanSkill,skill_version_restored:CHU.daKhoiPhucPhienBanSkill,skill_imported:CHU.daNhapSkill,mcp_connected:CHU.daKetNoiMcp,mcp_disconnected:CHU.daNgatKetNoiMcp};
 activityRowById.set(String(x.id),x);
 const hasDetails=(x.action==="pns_flow"||x.action==="pns_history_imported"||x.action==="mcp_tool_called")&&Boolean(x.metadata_json&&x.metadata_json!=="{}");
 const details=hasDetails?'<details class="activity-details" data-activity-detail="'+esc(x.id)+('"><summary>' + CHU.chiTiet + '</summary></details>'):'';
 const mark=x.action==="permanently_deleted"?"⌫":x.action==="backup"?"⤓":(x.action==="pns_flow"||x.action==="pns_history_imported")?"↗":"≋";
 return '<div class="activity-row" data-activity-row="'+esc(x.id)+'"><div class="activity-mark">'+mark+'</div><div class="activity-main"><strong>'+esc(labels[x.action]||x.action)+' · '+esc(x.item_name||"Workspace")+'</strong><p>'+esc(window.liteLanguage.activityDetail(x))+'</p>'+details+'</div><time class="activity-time">'+esc(fmtActTime(x.created_at))+'</time></div>';
}
function renderActivityDetail(details){
 if(details.dataset.loaded==="1")return;
 const row=activityRowById.get(String(details.dataset.activityDetail));if(!row)return;
 let meta={};try{meta=JSON.parse(row.metadata_json||"{}")}catch(e){}
 const targets={workspace:BRAND.CORE,scm:BRAND.CORE_MGR,mac:"MacBook",home_assistant:"Home Assistant",proxmox:"Proxmox",mcp:CHU.mcpKhac};
 const fields=[[CHU.loaiThaoTac,meta.operation_kind||meta.action||"—"],[CHU.trangThai,meta.status||"—"],[CHU.congCu,meta.tool_name||meta.tool||"—"],[CHU.dich,targets[meta.target]||(window.flowCustomName&&window.flowCustomName(meta.target))||meta.target||"—"],[CHU.giaiDoan,meta.phase||"—"],[CHU.thoiLuong,meta.duration_ms!=null?meta.duration_ms+" ms":(meta.phase==="start"?CHU.dangChay:"—")],[CHU.maSuKien,meta.flow_event_id||meta.history_id||row.correlation_id||"—"],[CHU.metadataDayDu,meta]];
 details.insertAdjacentHTML("beforeend",'<div class="activity-detail-grid">'+fields.filter(([,v])=>v!==undefined).map(([k,v])=>'<section class="activity-detail-item"><strong>'+esc(k)+'</strong><pre>'+esc(typeof v==='string'?v:JSON.stringify(v??'—',null,2))+'</pre></section>').join('')+'</div>');
 details.dataset.loaded="1";
}
$("#activity-list")?.addEventListener("toggle",e=>{const d=e.target.closest?.("details[data-activity-detail]");if(d&&d.open)renderActivityDetail(d)},true);

 async function renderActivity(reset=true){
 if(activityLoading){activityRenderPending=true;activityRequestVersion++;return;}activityLoading=true;
 const requestVersion=++activityRequestVersion;
 const loadButton=$("#activity-load-more"),countLabel=$("#activity-count"),host=$("#activity-list");
 const qRaw=$("#activity-search")?.value||"";
 const q=encodeURIComponent(qRaw);
 const technical0=$("#activity-include-technical")?.checked?"1":"0";
 const actCacheKey=activityPage+"|"+technical0+"|"+qRaw+"|"+(window.actExtra?window.actExtra():"");
 const cachedAct=reset?window.scmSwr?.get("act_page_"+technical0):null;
 if(reset){
  activityOffset=(activityPage-1)*ACTIVITY_PAGE_SIZE;activityHasMore=false;
  if(cachedAct&&cachedAct.key===actCacheKey&&Array.isArray(cachedAct.activity)&&cachedAct.activity.length){
   activityRowById.clear();
   const pageHtml0=cachedAct.activity.map(activityRowHtml).join("");
   if(host&&!window.scmSwr?.sameDom(host,pageHtml0))host.innerHTML=pageHtml0;
   activityTotal=Number(cachedAct.total||0);
   if(countLabel){const first=1+activityOffset,last=first+cachedAct.activity.length-1;countLabel.textContent=window.liteLanguage.pagePrefix+activityPage+" / "+Math.max(1,Math.ceil(activityTotal/ACTIVITY_PAGE_SIZE))+" · "+first+"–"+last+" / "+activityTotal+CHU.hoatDong;}
   renderActivityPages();
   window.scmRestoreContentScroll?.();
  }else if(host&&!host.querySelector(".activity-row")){host.innerHTML='<div class="loading">'+CHU.dangTai+'</div>';}
 }
 if(loadButton){loadButton.disabled=true;loadButton.textContent=CHU.dangTai;}
 try{
  const technical=technical0;
  const filterStatus=$("#activity-filter-status");if(filterStatus)filterStatus.textContent=technical==="1"?CHU.dangHienLichSuKyThuat:CHU.dangAnLichSuKyThuat;
  const params="q="+q+"&include_technical="+technical+(window.actExtra?window.actExtra():"");
  const countKey=technical+"|"+qRaw+(window.actExtra?window.actExtra():"");
  const cachedCount=activityCountCache.get(countKey);
  const countPromise=cachedCount&&Date.now()-cachedCount.at<5000
   ?Promise.resolve(cachedCount.value)
   :api("/api/activity/count?"+params).then(value=>{activityCountCache.set(countKey,{at:Date.now(),value});return value});
  const [d,count]=await (window.scmTopProgress?.wrap(Promise.all([
   api("/api/activity?limit="+ACTIVITY_PAGE_SIZE+"&offset="+activityOffset+"&"+params),
   countPromise
  ]))||Promise.all([
   api("/api/activity?limit="+ACTIVITY_PAGE_SIZE+"&offset="+activityOffset+"&"+params),
   countPromise
  ]));
  // A response for an older filter/search must never replace the latest requested view.
  if(requestVersion!==activityRequestVersion)return;
  activityRowById.clear();
  const pageHtml=d.activity.map(activityRowHtml).join("");
  if(d.activity.length&&!window.scmSwr?.sameDom(host,pageHtml))host.innerHTML=pageHtml;
  else if(!d.activity.length)host.innerHTML="";
  if(activityPage===1){activityLatestId=d.latest_id??(d.activity.length?d.activity[0].id:0);activityLatestUpdatedAt=d.latest_updated_at||"";}
  activityOffset=(activityPage-1)*ACTIVITY_PAGE_SIZE;activityHasMore=!!d.has_more;activityTotal=count.total||0;
  if(reset)window.scmSwr?.set("act_page_"+technical,{key:actCacheKey,activity:d.activity,total:activityTotal});
  const maxActPages=Math.max(1,Math.ceil(activityTotal/ACTIVITY_PAGE_SIZE));
  if(activityPage>maxActPages){activityPage=maxActPages;activityOffset=(activityPage-1)*ACTIVITY_PAGE_SIZE;activityLoading=false;return renderActivity(true);}
  if(countLabel){const first=d.activity.length?(activityPage-1)*ACTIVITY_PAGE_SIZE+1:0;const last=d.activity.length?first+d.activity.length-1:0;countLabel.textContent=window.liteLanguage.pagePrefix+activityPage+" / "+Math.max(1,Math.ceil(activityTotal/ACTIVITY_PAGE_SIZE))+" · "+first+"–"+last+" / "+activityTotal+CHU.hoatDong;}
  renderActivityPages();
  window.scmRestoreContentScroll?.();
  if(loadButton){loadButton.classList.add("hidden");loadButton.disabled=false;loadButton.textContent=CHU.taiThemHoatDong;}
  if(reset&&!d.activity.length){if(host)host._awmHtml="";host.innerHTML=('<div class="empty-state"><h3>' + CHU.chuaCoNhatKyPhuHop + '</h3><p>' + CHU.thuTuKhoaKhacHoacLam + '</p></div>');}
  window.scmSnap?.schedule();
 }catch(e){toast(e.message,true);if(loadButton){loadButton.disabled=false;loadButton.textContent=CHU.thuTaiThem;}}
 finally{activityLoading=false;if(activityRenderPending){activityRenderPending=false;renderActivity(true);}}
}
