import {canvas} from './knowledge-canvas.js';

const T=window.CHU;
const kinds={cv:T.soDoCV,gn:T.soDoGN,doc:T.taiLieu,file:T.sdTep};
const ALL='*', UNASSIGNED='~';
function updateMenuTotal(project,data){
 if(project===ALL)window.scmGraphCount?.(data?.scopeTotal);
}
const unit=(n,plural,singular)=>n===1 && window.liteLanguage.code==='en'?singular:plural;
const format=n=>n.toLocaleString(window.liteLanguage.locale);
function scopeName(projects,id){
 if(id===ALL)return T.tatCaDuAn;
 if(id===UNASSIGNED)return T.soDoChuaGan;
 return projects.find(p=>p.id===id)?.title||id;
}
const name=n=>['cv','gn'].includes(n.kind)?n.id:n.title||n.id;
const full=n=>n.title && n.title!==name(n)?name(n)+' · '+n.title:name(n);
function displayNode(node){
 const label=window.BRAND.CORE_MGR;
 return node.id==='doc:README.md' && node.title===label+' — Local'
  ? {...node,title:label} : node;
}
let styles;
function loadStyles(){
 if(!styles)styles=new Promise((resolve,reject)=>{
  const link=document.createElement('link');
  link.rel='stylesheet'; link.href='/knowledge-overview.css';
  link.onload=resolve;
  link.onerror=()=>{link.remove();styles=null;reject();};
  document.head.append(link);
 });
 return styles;
}

function row(n,i){
 return '<button class="go-row" data-node="'+i+'" data-kind="'+n.kind+'"><i></i>'+
  '<span>'+esc(full(n))+(n.kind==='cluster'?' · '+format(n.count)+' '+T.soDoMuc+' · '+format(n.internal)+' '+T.soDoTrongCum:
   n.ownerTitle?' · '+esc(n.ownerTitle):'')+'</span></button>';
}
function shell(){
 return '<div class="page-heading"><div><h1>'+T.sdLienKet+'</h1><p role="status"></p></div>'+
  '<div class="heading-actions"><div class="tk-view-switch">'+
  '<button class="tk-subview-btn" data-view="map">'+ico('waypoints')+T.sdSoDo+'</button>'+
  '<button class="tk-subview-btn" data-view="list">'+ico('list')+T.sdDanhSach+'</button></div></div></div>'+
  '<div class="toolbar"><select id="go-project" aria-label="'+T.duAn+'"></select>'+
  '<label class="searchbox">'+ico('search')+'<input type="search" autocomplete="off" maxlength="100" placeholder="'+T.timKiem+'" aria-label="'+T.timKiem+'"></label>'+
  Object.entries(kinds).map(([k,v])=>'<button class="btn-filter-new btn-filter-neutral" aria-pressed="true" data-kind="'+k+'"><i></i>'+v+'<span class="filter-neutral-badge"></span></button>').join('')+
  '</div><div class="go-content"></div>';
}

const fields={title:T.sdTieuDe,goal:T.sdMucTieu,description:T.sdMoTa,handoff:T.sdBanGiao,
 steps_json:T.sdBuoc,links_json:T.sdLienQuan,links:T.sdLienQuan,content:T.sdNoiDung};
const reasons={linked:T.sdGhiRo,heading:T.sdTieuDeNhac,mentions:T.sdNhac,
 decision_reference:T.sdQuyetDinh,replaces:T.sdThayThe,file_reference:T.sdMaNguon};
function button(action,text,symbol,disabled=false){
 return '<button type="button" class="mini-btn" data-go="'+action+'"'+(disabled?' disabled':'')+'>'+
  (symbol?ico(symbol):'')+text+'</button>';
}
function evidence(source){
 const where=(source.origin?source.origin+' · ':'')+(fields[source.field]||source.field)+(source.line?' · '+T.sdDongSo+' '+source.line:'');
 return '<strong>'+esc(where)+'</strong><p>'+esc(source.text)+'</p>';
}
function relation(e){
 const status=e.relation==='decision_reference'?T.sdKiemChung:
  ['linked','replaces'].includes(e.relation)?T.sdXacNhan:T.sdChiNhac;
 return '<strong>'+esc(reasons[e.relation])+'</strong><p>'+status+'</p>';
}

export async function mount(host,signal){
 await loadStyles();
 if(signal.aborted)return;
 host.innerHTML=shell();
 const get=s=>host.querySelector(s);
 const body=get('.go-content'),status=get('[role=status]'),project=get('select'),search=get('input');
 const filters=[...host.querySelectorAll('.toolbar button[data-kind]')];
 const defaults=()=>({kinds:Object.keys(kinds),q:'',offset:0,focus:''});
 const scope=id=>({...defaults(),project:id,kinds:state.kinds});
 const globalView=document.documentElement.dataset.knowledgeClusters==='1';
 let state={project:globalView?ALL:window.BRAND.CORE_ID,...defaults()};
 let list=matchMedia('(max-width:720px)').matches;
 let request,graph,data,timer,picked,previous;
 const trail=[];
 function enter(patch){
  if(trail.length>=12)trail.shift();
  trail.push({...state});
  state={project:state.project,...defaults(),...patch};
  return load();
 }
 const stop=()=>{clearTimeout(timer);request?.abort();graph?.dispose();graph=null;};
 signal.addEventListener('abort',stop,{once:true});
 const nodeIndex=id=>data.nodes.findIndex(n=>n.id===id);
 function select(item){
  request?.abort();
  const aside=get('.go-detail');
  if(!aside)return;
  const i=Number(item?.dataset.node),j=Number(item?.dataset.edge);
  const node=data.nodes[i],edge=data.edges[j];
  graph?.highlight(i,j);
  for(const b of host.querySelectorAll('.go-list button'))b.setAttribute('aria-pressed',String(b===item));
  if(!node&&!edge){
   const returnFocus=aside.contains(document.activeElement);
   aside.hidden=true;
   aside.replaceChildren();
   picked=null;
   if(returnFocus&&previous?.isConnected)previous.focus({preventScroll:true});
   previous=null;
   return;
  }
  if(!aside.contains(item))previous=list?item:get('.go-svg');
  if(data.clustered && node)return enter(scope(node.id));
  picked=node?{node:node.id}:{edge:j};
  const related=data.edges.map((e,k)=>{
   if(!node||![e.src,e.dst].includes(node.id))return '';
   const from=e.src===node.id;
   const other=data.nodes[nodeIndex(from?e.dst:e.src)];
   return '<button class="go-row" data-edge="'+k+'"><span><small>'+
    (from?T.sdRa:T.sdVao)+'</small>'+esc(name(other))+'</span>'+ico('arrow')+'</button>';
  }).join('');
  const detail=data.clustered?
   row(data.nodes[nodeIndex(edge.src)],nodeIndex(edge.src))+
   '<p>'+format(edge.count)+' '+T.soDoNoiCum+'</p>'+row(data.nodes[nodeIndex(edge.dst)],nodeIndex(edge.dst)):node?
   '<small>'+kinds[node.kind]+(node.ownerTitle?' · '+esc(node.ownerTitle):'')+'</small><h3>'+esc(full(node))+'</h3>':
   row(data.nodes[nodeIndex(edge.src)],nodeIndex(edge.src))+relation(edge)+ico('arrow')+
    row(data.nodes[nodeIndex(edge.dst)],nodeIndex(edge.dst));
  aside.hidden=false;
  aside.innerHTML='<div class="go-bar"><b>'+(node?T.sdTam:T.sdLienQuan)+'</b>'+
   '<button class="icon-btn" data-go="close" aria-label="'+T.sdLui+'">'+ico('x')+'</button></div>'+
   detail+(data.clustered?'':'<div class="go-bar">'+button('proof',T.sdNguon,'eye')+
   (node?button('branch',T.soDoNhanh,'waypoints'):'')+'</div><div class="go-proof" aria-live="polite"></div>'+
   (related?'<h4>'+T.soDoGan+'</h4>'+related:''));
  aside.scrollTop=0;
  aside.querySelector('button').focus({preventScroll:true});
  if(matchMedia('(max-width:900px)').matches)aside.scrollIntoView({block:'nearest'});
 }
 function render(){
  graph?.dispose();graph=null;
  picked=null;
  for(const b of host.querySelectorAll('[data-view]')){
   const active=(b.dataset.view==='list')===list;
   b.classList.toggle('active',active);b.setAttribute('aria-pressed',active);
  }
  const count=data.nodes.length-(state.focus?1:0);
  const range=count?(state.offset+1)+'–'+(state.offset+count):'0';
  const total=data.clustered?data.clusterTotal:data.total;
  status.textContent=data.clustered?
   format(data.total)+' '+unit(data.total,T.soDoMuc,'item')+' · '+(total>data.pageSize?range+' / ':'')+total+' '+unit(total,T.soDoCum,'cluster')+' · '+data.edges.length+' '+unit(data.edges.length,T.soDoDuong,'link'):
   T.soDoDangHien+' '+range+' / '+format(total)+' '+T.soDoMuc+' · '+data.edges.length+' '+unit(data.edges.length,T.soDoDuong,'link');
  const pages=total>data.pageSize?
   button('back',T.soDoNhomTruoc,null,!state.offset)+button('more',T.soDoCacNhom,null,state.offset+count>=total):'';
  const label=state.focus?name(data.nodes[0]):globalView && state.project!==ALL?scopeName(data.projects,state.project):'';
  const branch=(trail.length?button('up',T.sdLui,'undo'):'')+
   (label||state.items?button('home',T.soDoTongThe,'layers'):'')+
   (label?'<strong>'+esc(label)+'</strong>':'')+
   (data.clustered?button('items',T.soDoTungMuc,'list'):'');
  const reset=state.kinds.length<4||state.q?button('reset',T.soDoLocLai,'x'):'';
  const tools=list||!data.nodes.length?'':['zoom-out','zoom-in','maximize'].map((id,i)=>{
   const label=[T.soDoThu,T.soDoPhong,T.soDoVua][i];
   return '<button class="icon-btn" data-go="'+id+'" aria-label="'+label+'" data-tip="'+label+'">'+ico(id)+'</button>';
  }).join('');
  const bar='<div class="go-bar">'+branch+reset+'<div class="go-end">'+pages+tools+'</div></div>';
  if(!data.nodes.length){
   body.innerHTML=bar+'<div class="empty-state">'+ico('waypoints')+'<h3>'+T.sdRong+'</h3><p>'+T.soDoGoiY+'</p></div>';
   return;
  }
  body.innerHTML='<section class="panel go-panel">'+bar+'<div class="go-work"><div class="go-stage">'+
   (list?'<div class="go-list">'+data.nodes.map(row).join('')+'</div>':
    '<svg class="go-svg" tabindex="0" role="img" aria-label="'+T.sdLienKet+'. '+T.soDoBanPhim+'"></svg>')+
   '</div><aside class="go-detail" hidden></aside></div>'+
   '<div class="go-foot"><span>'+(data.clipped?T.soDoGioiHan:data.clustered?(list?T.soDoChonCum:T.soDoMoCum):state.focus&&!count?T.soDoNhanhRong:T.soDoHuongDan)+'</span>'+
   (list?'':'<span>'+T.soDoTroGiup+'</span>')+'</div></section>';
  if(!list)graph=canvas(get('.go-svg'),data,select);
 }
 function sync(){
  search.value=state.q;
  for(const b of filters){
   const enabled=state.kinds.includes(b.dataset.kind);
   b.setAttribute('aria-pressed',enabled);
   b.classList.toggle('active',enabled&&state.kinds.length<4);
  }
 }
 async function load(proof=false){
  request?.abort();
  request=new AbortController();
  const local=request.signal;
  if(proof)get('.go-proof').textContent=T.dangTai;
  else {
   graph?.dispose();graph=null;data=null;picked=null;
   for(const b of filters)b.querySelector('.filter-neutral-badge').textContent='';
   status.textContent=T.dangTai;
   body.replaceChildren();
   sync();
  }
  try{
   const query=proof?{...state,...picked,version:data.version}:state;
   const response=await fetch('/api/knowledge/overview',{method:'POST',headers:{'Content-Type':'application/json'},
    cache:'no-store',signal:local,body:JSON.stringify(query)});
   if(!response.ok)throw response;
   const next=await response.json();
   if(local.aborted||signal.aborted)return;
   if(proof){
    get('.go-proof').innerHTML=evidence(next.source);
    return true;
   }
   const title=id=>scopeName(next.projects,id);
   data={...next,nodes:next.nodes.map(n=>n.kind==='cluster'?{...n,title:title(n.id)}:
    {...displayNode(n),ownerTitle:n.owner?title(n.owner):''})};
   if(globalView) data.projects=[{id:ALL,title:T.tatCaDuAn},{id:UNASSIGNED,title:T.soDoChuaGan},...next.projects];
   updateMenuTotal(state.project,data);
   for(const b of filters){
    const n=data.counts?.[b.dataset.kind];
    b.querySelector('.filter-neutral-badge').textContent=Number.isInteger(n)?format(n):'';
   }
   project.replaceChildren(...data.projects.map(p=>new Option(p.title,p.id)));
   project.value=state.project;
   render();
   return true;
  }catch(e){
   if(local.aborted||signal.aborted)return;
   data=null;graph?.dispose();graph=null;
   body.innerHTML=button('home',T.sdThuLai,'refresh');
   updateMenuTotal(state.project,null);
   for(const b of filters)b.querySelector('.filter-neutral-badge').textContent='';
   status.textContent=e.status===409?T.sdThayDoi:T.soDoLoiTrang;
   return false;
  }
 }
 function change(patch){
  clearTimeout(timer);
  state={...state,offset:0,...patch};
  return load();
 }
 function home(){
  trail.length=0;
  state={project:globalView?ALL:window.BRAND.CORE_ID,...defaults()};
  return load();
 }
 project.onchange=()=>{
  clearTimeout(timer);
  trail.length=0;
  state=scope(project.value);
  return load();
 };
 project.addEventListener('keydown',projectKey);
 function projectKey(e){
  const menu=get('.uni-select-menu');
  if(!menu||!['ArrowUp','ArrowDown','Home','End','Escape'].includes(e.key))return;
  e.preventDefault();
  if(e.key==='Escape'){menu.open=false;return;}
  const next=e.key==='Home'?0:e.key==='End'?project.length-1:project.selectedIndex+(e.key==='ArrowUp'?-1:1);
  if(next>=0&&next<project.length&&next!==project.selectedIndex){
   project.selectedIndex=next;
   project.dispatchEvent(new Event('change',{bubbles:true}));
  }
  menu.open=false;
 }
 host.addEventListener('keydown',e=>{
  if(e.target.closest('.uni-select-menu'))projectKey(e);
  else if(e.key==='Escape'&&picked)select(null);
  else if(e.target===search&&e.key==='Enter')change({q:search.value});
 },{signal});
 search.oninput=()=>{
  stop();data=null;picked=null;body.replaceChildren();status.textContent=T.dangTai;
  state.q=search.value;
  timer=setTimeout(()=>change({q:search.value}),320);
 };
 get('[data-kind=file]').dataset.tip=T.soDoPhamVi;
 host.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(!b)return;
  const {view,go,kind}=b.dataset;
  if(view){
   list=view==='list';
   request?.abort();
   if(data)render();else change({});
   return;
  }
  if(go==='home')return home();
  if(b.matches('.toolbar [data-kind]')){
   const enabled=state.kinds.includes(kind);
   const next=enabled?state.kinds.filter(k=>k!==kind):[...state.kinds,kind];
   return change({kinds:next.length?next:Object.keys(kinds)});
  }
  if(!data)return;
  if(b.matches('[data-node],[data-edge]'))return select(b);
  switch(go){
   case 'reset':return change({kinds:Object.keys(kinds),q:''});
   case 'close':return select(null);
   case 'zoom-in':return graph.zoom(1.25);
   case 'zoom-out':return graph.zoom(.8);
   case 'maximize':return graph.fit();
   case 'more':return change({offset:state.offset+data.pageSize});
   case 'back':return change({offset:state.offset-data.pageSize});
   case 'proof':return load(true);
   case 'items':return enter({items:true,kinds:state.kinds});
   case 'branch':return enter({focus:picked.node});
   case 'up':state=trail.pop()||{project:state.project,...defaults()};return load();
  }
 },{signal});
 return load();
}
