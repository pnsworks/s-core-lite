// Deterministic, bounded spring layout. No simulation loop or global listeners.
export function layout(data,portrait=false) {
 const cl=!!data.clustered, tall=cl&&portrait;
 const points = data.nodes.map((n,i) => {
  const angle = i*2.39996, r = 52*Math.sqrt(i);
  const kx=cl?(tall?1.05:2.0):1.6, ky=cl?(tall?1.45:.95):1;
  const rad=cl?(13+Math.min(21,Math.log2(n.count)*2.2))*(portrait?.74:1):0;
  return {...n,x:r*Math.cos(angle)*kx,y:r*Math.sin(angle)*ky,degree:0,r:rad};
 });
 const byId = new Map(points.map(p=>[p.id,p]));
 const links = data.edges.map(e=>{
  const a=byId.get(e.src), b=byId.get(e.dst);
  a.degree++; b.degree++;
  return {a,b};
 });
 function move(a,b,strength) {
  const dx=b.x-a.x, dy=b.y-a.y, d=Math.hypot(dx,dy)||1;
  const f=strength(d)/d;
  a.vx+=dx*f; a.vy+=dy*f; b.vx-=dx*f; b.vy-=dy*f;
 }
 const isoGravity=cl&&points.length<=24?1.55:1.15;
 const gx=cl?(tall?.024:.009):.011, gy=cl?(tall?.014:.038):.028;
 const padX=tall?42:56, padY=tall?32:28, linkD=cl?(tall?110:125):105;
 for(let t=0;t<120;t++){
  for(const p of points){
   const g=cl&&!p.degree?isoGravity:1;
   p.vx=-p.x*gx*g;
   p.vy=-p.y*gy*g;
  }
  points.forEach((a,i)=>{
   for(let j=0;j<i;j++){
    if(!cl){move(a,points[j],d=>-Math.min(14,5500/(d*d))-.25*Math.max(0,92-d));continue;}
    const b=points[j],dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||1;
    const rep=-Math.min(16,4800/(d*d));
    const minX=a.r+b.r+padX,minY=a.r+b.r+padY;
    let fx=rep*dx/d,fy=rep*dy/d;
    if(Math.abs(dx)<minX && Math.abs(dy)<minY){
     const ox=minX-Math.abs(dx),oy=minY-Math.abs(dy);
     if(ox<oy*(tall?1.2:1.6))fx-=Math.sign(dx||(i%2?1:-1))*ox*.35;
     else fy-=Math.sign(dy||(i%2?1:-1))*oy*.45;
    }
    a.vx+=fx;a.vy+=fy;b.vx-=fx;b.vy-=fy;
   }
  });
  for(const {a,b} of links)move(a,b,d=>(d-linkD)*.085/Math.sqrt(Math.max(a.degree,b.degree)));
  for(const p of points){
   const step=Math.min(1,18/(Math.hypot(p.vx,p.vy)||1))*(1-t/135);
   p.x+=p.vx*step; p.y+=p.vy*step;
  }
 }
 if(!cl)for(const p of points){
  p.r=6+Math.min(10,Math.sqrt(p.degree)*2);
  if(portrait){
   [p.x,p.y]=[p.y,p.x];
   p.r*=.6;
  }
 }
 return {points,links};
}

function short(p) {
 if(['cv','gn'].includes(p.kind))return p.id;
 const s=(p.title||p.id).split('/').pop();
 return s.length>22?s.slice(0,21)+'…':s;
}

export function canvas(svg,data,onPick) {
 const portrait=svg.clientWidth<480 && svg.clientHeight>svg.clientWidth;
 const {points,links}=layout(data,portrait);
 const ns='http://www.w3.org/2000/svg';
 const create=(parent,tag,attrs={})=>{
  const el=document.createElementNS(ns,tag);
  for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
  parent.append(el);
  return el;
 };
 const attrs=(el,obj)=>Object.entries(obj).forEach(([k,v])=>el.setAttribute(k,v));
 const lines=links.map((_,i)=>{
  const g=create(svg,'g',{'data-edge':i});
  const line=create(g,'line');
  if(data.clustered){
   const count=data.edges[i].count;
   line.style.strokeWidth=String(1+Math.min(4,Math.log2(count+1)*.55));
   g.dataset.tip=count+' '+window.CHU.soDoNoiCum;
  }
  return [line,create(g,'line',{class:'go-hit'})];
 });
 for(const [i,p] of points.entries()){
  const g=p.el=create(svg,'g',{'data-node':i,'data-kind':p.kind,'data-tip':p.title && p.title!==short(p)?short(p)+' · '+p.title:short(p)});
  create(g,'circle',{r:p.r+6,class:'go-halo'});
  create(g,'circle',{r:p.r});
  if(data.clustered){
   g.dataset.tip=p.title+' · '+p.count+' '+window.CHU.soDoMuc+' · '+p.internal+' '+window.CHU.soDoTrongCum;
   let used=0;
   for(const key of ['cv','gn','doc','file']){
    const portion=100*(p.parts[key]||0)/p.count;
    if(portion){
     create(g,'circle',{class:'go-part',r:p.r,pathLength:100,'data-kind':key,
      'stroke-dasharray':portion+' '+(100-portion),'stroke-dashoffset':-used,transform:'rotate(-90)'});
     used+=portion;
    }
   }
   create(g,'text',{class:'go-size','text-anchor':'middle','dy':'.35em'}).textContent=p.count;
  }
  p.label=create(g,'text',{'text-anchor':'middle',y:p.r+16});
  p.label.textContent=short(p);
  p.width=p.label.getComputedTextLength()/2+4;
 }
 let scale=1,baseScale=1,dx=0,dy=0;
 function paint(){
  for(const p of points){
   p.sx=p.x*scale+dx; p.sy=p.y*scale+dy;
   attrs(p.el,{transform:'translate('+p.sx+' '+p.sy+')'});
  }
  links.forEach(({a,b},i)=>lines[i].forEach(l=>attrs(l,{x1:a.sx,y1:a.sy,x2:b.sx,y2:b.sy})));
  const boxes=points.map(p=>[p.sx-p.r,p.sy-p.r,p.sx+p.r,p.sy+p.r]);
  for(const p of [...points].sort((a,b)=>data.clustered?b.count-a.count:b.degree-a.degree)){
   const w=p.width, y=p.sy+p.r+3;
   const shift=data.clustered?Math.max(w-p.sx,Math.min(0,svg.clientWidth-p.sx-w)):0;
   if(data.clustered)p.label.setAttribute('x',shift);
   const left=p.sx+shift-w,right=p.sx+shift+w;
   const show=left>=0 && right<=svg.clientWidth && y+17<=svg.clientHeight &&
    !boxes.some(([l,t,r,b])=>left<r&&right>l&&y<b&&y+17>t);
   p.label.style.visibility=show?'visible':'hidden';
   if(show)boxes.push([left,y,right,y+17]);
  }
 }
 function fit(){
  const xs=points.map(p=>p.x), ys=points.map(p=>p.y);
  const x=Math.min(...xs), y=Math.min(...ys), w=Math.max(...xs)-x,h=Math.max(...ys)-y;
  const margin=data.clustered?(portrait?70:104):0;
  const sx=Math.max(1,svg.clientWidth-(margin||(portrait?42:140)))/(w||1);
  const sy=Math.max(1,svg.clientHeight-(margin?(portrait?margin+26:90):(portrait?64:100)))/(h||1);
  scale=baseScale=Math.min(2,sx,sy);
  dx=svg.clientWidth/2-(x+w/2)*scale;
  dy=svg.clientHeight/2-10-(y+h/2)*scale;
  paint();
 }
 const observer=new ResizeObserver(fit);
 observer.observe(svg);
 let pending,drag;
 const schedule=()=>{if(!pending)pending=requestAnimationFrame(()=>{pending=0;paint();});};
 function zoom(factor,x=svg.clientWidth/2,y=svg.clientHeight/2){
  const next=Math.max(.025,Math.min(8,scale*factor));
  dx=x+(dx-x)*next/scale; dy=y+(dy-y)*next/scale;
  scale=next; schedule();
 }
 function highlight(index,edge){
  const selected=points[index];
  const near=new Set(selected?[selected]:[]);
  links.forEach(({a,b},i)=>{
   const hit=i===edge||a===selected||b===selected;
   if(hit){near.add(a);near.add(b);}
   lines[i][0].parentNode.classList.toggle('go-mark',hit);
  });
  for(const p of points){
   p.el.classList.toggle('go-mark',near.has(p));
   p.el.classList.toggle('go-picked',p===selected);
  }
  svg.classList.toggle('go-active',!!near.size);
 }
 svg.addEventListener('wheel',e=>{
  if(e.ctrlKey || e.metaKey)return;
  e.preventDefault();
  const group=e.target.closest('[data-node]');
  if(data.clustered && group && e.deltaY<0 && scale>=baseScale*1.4){
   onPick(group);
   return;
  }
  const box=svg.getBoundingClientRect();
  zoom(Math.exp(Math.max(-.35,Math.min(.35,-e.deltaY*.002))),e.clientX-box.left,e.clientY-box.top);
 },{passive:false});
 svg.onpointerdown=e=>{
  if(e.button!==0||!e.isPrimary)return;
  const item=e.target.closest('[data-node],[data-edge]');
  const point=points[item?.dataset.node];
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,dx,dy,item,point,px:point?.x,py:point?.y};
  svg.setPointerCapture(e.pointerId);
 };
 svg.onpointermove=e=>{
  if(drag?.id!==e.pointerId)return;
  const x=e.clientX-drag.x,y=e.clientY-drag.y;
  if(!drag.moved && Math.hypot(x,y)<4)return;
  drag.moved=true;
  svg.classList.add('go-grab');
  if(drag.point){
   drag.point.x=drag.px+x/scale; drag.point.y=drag.py+y/scale;
  }else{dx=drag.dx+x;dy=drag.dy+y;}
  schedule();
 };
 svg.onpointerup=e=>{
  if(drag?.id!==e.pointerId)return;
  const {item,moved}=drag;
  drag=null;
  svg.classList.remove('go-grab');
  if(!moved)onPick(item);
 };
 svg.onlostpointercapture=svg.onpointercancel=()=>{drag=null;svg.classList.remove('go-grab');};
 svg.onkeydown=e=>{
  const delta={ArrowRight:[-36,0],ArrowLeft:[36,0],ArrowUp:[0,36],ArrowDown:[0,-36]}[e.key];
  if(delta){dx+=delta[0];dy+=delta[1];schedule();}
  else if(e.key==='+'||e.key==='=')zoom(1.25);
  else if(e.key==='-')zoom(.8);
  else if(e.key==='0')fit();
  else return;
  e.preventDefault();
 };
 return {fit,zoom,highlight,dispose(){observer.disconnect();cancelAnimationFrame(pending);}};
}
