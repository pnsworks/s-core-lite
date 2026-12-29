(async function () {
  const language = window.liteLanguage;
  const tr = (vi, en) => language.select(vi, en);
  const call = async (path, data) => {
    const response = await fetch(language.url(path), data === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
    const result = await response.json(); if (!response.ok) throw new Error(result.error || tr('Chưa thực hiện được.','Could not complete the action.')); return result;
  };
  const element=(tag,text)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;return node;};
  let settings=await call('/api/lite/settings');
  function syncOwnerName(){
    window.liteOwnerName=settings.call_name||settings.owner||tr('Chủ sở hữu','Owner');
    window.dispatchEvent(new Event('lite-owner-changed'));
  }
  syncOwnerName();
  function modal(title){
    const d=element('dialog');d.className='lite-dialog lite-settings';d.setAttribute('aria-label',title);
    const header=element('header'),x=button('',()=>d.close());x.append(glyph('x'));x.className='icon-btn';x.setAttribute('aria-label',tr('Đóng','Close'));
    header.className='modal-head';header.append(element('h2',title),x);d.append(header);document.body.append(d);
    d.onclose=()=>d.remove();return d;
  }
  function confirmAction(title,text,label,action){
    const d=modal(title),footer=element('footer'),err=element('p');
    err.setAttribute('role','alert');
    const ok=button(label,async()=>{
      d.oncancel=e=>e.preventDefault();d.querySelectorAll('button').forEach(b=>b.disabled=true);
      err.textContent=tr('Đang thực hiện. Vui lòng chờ…','Working. Please wait…');
      try{await action();d.close();}catch(e){err.textContent=e.message;d.oncancel=null;d.querySelectorAll('button').forEach(b=>b.disabled=false);}
    });
    ok.className='primary';footer.append(button(tr('Hủy','Cancel'),()=>d.close()),ok);
    const detail=element('p',text);
    detail.style.whiteSpace='pre-line';
    d.append(detail,err,footer);d.showModal();
  }
  function learningHelp(status){
    const copy=button(tr('Sao chép để dán cho AI hướng dẫn','Copy and paste into AI chat for guidance'),async()=>{
      let text;
      try{text=(await call('/api/lite/learning-prompt')).text;}
      catch(e){status.textContent=e.message;return;}
      try{await navigator.clipboard.writeText(text);status.textContent=tr('Đã sao chép. Dán vào cuộc trò chuyện với AI trên cùng máy rồi gửi.','Copied. Paste this into your AI chat on this computer and send it.');}
      catch{const area=element('textarea');area.readOnly=true;area.value=text;status.replaceChildren(area);area.select();}
    });
    copy.prepend(glyph('copy'));
    copy.style.whiteSpace='normal';
    return copy;
  }
  function folders(parent){
    const d=modal(tr('Quản lý nguồn','Manage sources')),options=element('div'),body=element('div'),status=element('p'),footer=element('footer');
    d.classList.add('folder-plan');
    status.setAttribute('role','status');
    options.className='folder-actions';
    const advanced=button(tr('Tùy chỉnh nâng cao','Advanced settings'),()=>{
      d.close();parent.close();document.getElementById('folder-settings-btn').click();
    });
    const current=button(tr('Giữ nơi hiện tại','Keep current location'),()=>run({preview:'current'}));
    const suggested=button(tr('Dùng đề xuất','Use suggested location'),()=>run({preview:'suggested'}));
    const choose=button(tr('Chọn thư mục…','Choose folder…'),()=>run({preview:'choose'}));
    options.append(current,suggested,choose);
    const note=element('p');
    d.append(options,note,body,status,footer);d.showModal();
    async function run(data){
      const applying=!!data.confirm;
      d.oncancel=e=>e.preventDefault();
      d.querySelectorAll('button').forEach(b=>b.disabled=true);
      footer.replaceChildren();body.replaceChildren();
      status.textContent=applying?tr('Đang thiết lập và kiểm tra…','Setting up and checking…'):tr('Đang kiểm tra…','Checking…');
      let restarting=false;
      try{
        const p=await call('/api/lite/folders',data);
        if(p.cancelled){status.textContent=tr('Đã hủy chọn. Chưa thay đổi dữ liệu.','Selection cancelled. Data is unchanged.');return;}
        const moving=p.destination!==p.root;
        suggested.hidden=p.suggested===p.root||p.fixed;
        choose.hidden=!!p.fixed;
        current.hidden=!!p.fixed;
        note.textContent=(p.fixed?tr('Bản thử dùng nơi lưu cố định · ','Fixed trial location · '):tr('Đang dùng · ','Current location · '))+p.root+(suggested.hidden?'':tr('\nĐề xuất · ','\nSuggested location · ')+p.suggested);
        body.append(element('strong',moving?tr('Chuyển đến ','Move to ')+p.destination:tr('Giữ nguyên nơi lưu','Keep current location')),
          element('p',tr('Ổ hiện tại còn ','Free space on current drive · ')+(p.free/1073741824).toFixed(2)+' GiB · '+(p.errors.length?tr('Cần kiểm tra','Review required'):tr('Đủ quyền cho thiết lập','Permissions verified'))));
        if(moving)body.append(element('p',tr('Lite sẽ sao lưu, chuyển dữ liệu và mở lại. Giữ bản cũ. Nếu cần khôi phục, dùng Quản lý sao lưu.','Lite will back up and move the data, then restart. Keep the original copy. Use Manage backups to restore it if needed.')));
        if(p.legacy)body.append(element('p',moving?tr('Chuyển sang cây mới. Tách ','Switch to the new layout. Move ')+p.docs.length+tr(' tệp Markdown vào projects/md. Giữ nguyên bản gốc.',' Markdown files into projects/md. Originals will be preserved.'):tr('Kho cũ dùng workspace. Giữ nơi hiện tại sẽ giữ cây cũ.','This workspace uses the legacy layout. Keeping this location preserves it.')+(p.fixed?'':tr(' Chọn nơi trống để chuyển sang cây mới.',' Choose an empty folder to switch layouts.'))));        if(p.docs.length){
          const list=element('details');list.append(element('summary',tr('Xem tệp sẽ tách','Show files to separate')));
          for(const file of p.docs)list.append(element('div',file));
          body.append(list);
        }
        for(const path of p.create)body.append(element('p',tr('Sẽ tạo · ','Will create · ')+path));
        const sourceLabels = {'Dự án':'Projects','Quy tắc':'Rules','Kiến thức':'Knowledge','Hướng dẫn':'Guides','Kỹ năng':'Skills','Nhật ký công việc AI':'AI work logs','Nguồn bổ sung':'Additional source'};
        let extra=false;
        for(const r of p.rows){
          if(r.extra&&!extra){body.append(element('h3',tr('Tự nhận tài liệu dự án','Automatically detected project documents')));extra=true;}
          const item=element('div');item.className='folder-source';
          const [section,...files] = r.name.split(' · ');
          const name = [tr(section,sourceLabels[section] || section),...files].join(' · ');
          item.append(element('strong',name+' · '+r.count+tr(' tệp',r.count === 1 ? ' file' : ' files')+(r.connect?tr(' · Sẽ nối',' · Will connect'):'')),element('div',r.after));
          body.append(item);
        }
        body.append(element('p',tr('Bộ nhớ để riêng. Liên kết dự án có sẵn tại chỗ trong Dự án. Sao lưu riêng mọi nguồn và dự án bên ngoài.','Memories are stored separately. Linked projects stay in place and appear under Projects. Back up external sources and projects separately.')));
        if(p.errors.length){status.textContent=p.errors.join('\n');return;}
        if(applying){
          status.textContent=tr('Đã kiểm tra 6 nguồn và ','Checked 6 sources and ')+(p.rows.length-6)+tr(' nhóm tệp dự án · Quét ',' project file groups · Scanned ')+p.stats.scanned+tr(' tệp.',' files.');
          if(p.transfer){restarting=true;status.textContent+=tr(' Đang mở lại…',' Restarting…');return;}
          const open=button(tr('Mở thư mục','Open folder'),async()=>{
            try{await call('/api/lite/open-folder',{});}catch(e){status.textContent=e.message;}
          });
          footer.append(open,button(tr('Xong','Done'),()=>d.close()));options.hidden=true;return;
        }
        status.textContent='';
        const ok=button(moving?tr('Sao lưu, chuyển và mở lại','Back up, move and restart'):tr('Quét và đồng bộ','Scan and sync'),()=>run({confirm:p.revision}));
        ok.className='primary';footer.append(ok);
      }catch(e){status.textContent=e.message;}
      finally{
        if(!restarting){
          if(!applying||!footer.childElementCount)footer.prepend(advanced,button(tr('Hủy','Cancel'),()=>d.close()));
          d.oncancel=null;d.querySelectorAll('button').forEach(b=>b.disabled=false);
        }
      }
    }
    run({preview:'current'});
  }
  function dataDialog(){
    const d=modal(tr('Dữ liệu và sao lưu','Data and backups')),err=element('p');err.setAttribute('role','alert');
    const rows=element('div');rows.className='storage-settings';
    function row(title,detail,action,handler){
      const section=element('section'),copy=element('div'),control=button(action,handler);
      copy.append(element('h3',title),element('p',detail));
      section.append(copy,control);rows.append(section);
    }
    row(tr('Thư mục dữ liệu','Data folder'),settings.root,tr('Mở thư mục','Open folder'),async()=>{
      try{await call('/api/lite/open-folder',{});}catch(e){err.textContent=e.message;}
    });
    row(tr('Thư mục nguồn','Source folders'),tr('Kiểm tra nơi lưu và nối tài liệu Markdown.','Check storage locations and link Markdown documents.'),tr('Quản lý nguồn','Manage sources'),()=>folders(d));
    if(['ready','copy'].includes(settings.samplePhase)){
      row(tr('Dữ liệu mẫu','Sample data'),tr('Giữ lại mục đã sửa hoặc đang được liên kết.','Keep edited items and items that are still linked.'),tr('Dọn dữ liệu mẫu','Remove sample data'),async()=>{
        try{
          const p=await call('/api/lite/samples',{});
          const summary=[p.project?tr('Dọn dự án Cửa hàng thời trang','Remove the Cửa hàng thời trang project'):tr('Giữ dự án','Keep project'),p.cards.map(id=>'CV-'+id).join(', '),
            ...Object.values(p.files),tr('Giữ lại ','Keep ')+p.kept+tr(' mục. Bản gốc được lưu trong backups.',' items. Originals are saved in backups.')].join('\n');
          confirmAction(tr('Dọn dữ liệu mẫu','Remove sample data'),summary,tr('Xác nhận dọn','Confirm removal'),async()=>{
            await call('/api/lite/samples',{confirm:p.revision});
            location.reload();
          });
        }catch(e){err.textContent=e.message;}
      });
    }
    row(tr('Hướng dẫn sử dụng','User guide'),tr('Bốn nhóm hướng dẫn có sẵn ngoại tuyến.','Four guide sections, available offline.'),tr('Xem hướng dẫn','Open guide'),()=>openManual());
    row(tr('Chuyển dữ liệu','Move data'),tr('Chọn thư mục mới để lưu dữ liệu trên máy này.','Choose a new data folder on this computer.'),tr('Chọn thư mục…','Choose folder…'),async()=>{
      try{
        const p=await call('/api/lite/select-folder',{});if(p.cancelled)return;
        const summary=p.source+' → '+p.destination+' · '+(p.bytes/1048576).toFixed(1)+tr(' MB trước sao lưu. Chuyển dữ liệu, kho tài liệu và bản sao lưu. Dự án liên kết bên ngoài vẫn ở vị trí cũ. Ứng dụng sẽ mở lại và giữ thư mục cũ.',' MB before backup. Data, documents and backups will move. External projects will stay in place. Lite will restart and keep the old folder.');
        confirmAction(tr('Xác nhận chuyển dữ liệu','Confirm data move'),summary,tr('Chuyển và mở lại','Move and restart'),async()=>{
          await call('/api/lite/relocate',{root:p.destination});err.textContent=tr('Đang mở lại…','Restarting…');
        });
      }catch(e){err.textContent=e.message;}
    });
    row(tr('Sao lưu và khôi phục','Backup and restore'),tr('Tạo bản sao lưu hoặc khôi phục dữ liệu từ bản đã lưu.','Create a backup or restore saved data.'),tr('Quản lý sao lưu','Manage backups'),()=>{
      d.close();document.querySelector('[data-page="backups"]').click();
    });
    d.append(err,rows);
    present(d,1);
  }
  function glyph(name){
    const box=element('span');box.className='pref-icon';box.setAttribute('aria-hidden','true');
    box.innerHTML='<svg class="ico"><use href="#i-'+name+'"/></svg>';
    return box;
  }
  function present(d,active){
    const pane=element('div'),nav=element('nav'),select=element('select');
    pane.className='pref-pane';pane.append(...d.childNodes);
    nav.setAttribute('aria-label',tr('Cài đặt','Settings'));select.setAttribute('aria-label',tr('Mục cài đặt','Settings section'));
    const mobile=element('div');mobile.className='pref-mobile';mobile.append(select);
    nav.append(element('h2',tr('Cài đặt','Settings')),mobile);
    const pages=[
      [tr('Người dùng','User'),'user-round',ownerDialog],
      [tr('Dữ liệu và sao lưu','Data and backups'),'database-history',dataDialog],
    ];
    function switchPage(i){
      if(i===active||d.dataset.busy)return;
      const form=pane.querySelector('form');
      if(active===0&&form&&Array.from(new FormData(form)).some(([k,v])=>v!==(settings[k]||''))&&
         !confirm(tr('Bỏ các thay đổi chưa lưu?','Discard unsaved changes?'))){select.value=String(active);return;}
      d.close();pages[i][2]();
    }
    pages.forEach(([name,icon],i)=>{
      const b=button(name,()=>switchPage(i));b.className='pref-row';b.prepend(glyph(icon));
      if(i===active)b.setAttribute('aria-current','page');
      nav.append(b);select.add(new Option(name,String(i),false,i===active));
    });
    select.onchange=()=>switchPage(select.selectedIndex);
    d.dataset.pageIndex=active;d.classList.add('pref-window');d.append(nav,pane);d.showModal();
    if(nav.querySelector('[aria-current]').offsetWidth)nav.querySelector('[aria-current]').focus({preventScroll:true});
  }
  function field(form,label,name,value=''){const wrap=element('label',label);const input=element(name==='intro'?'textarea':'input');input.name=name;input.value=value;input.maxLength=name==='intro'?2000:name==='role'?160:80;wrap.append(input);form.append(wrap);return input;}
  function button(text,fn){const b=element('button',text);b.type='button';b.className='secondary';b.onclick=fn;return b;}
  function ownerDialog(){
    const dialog=modal(tr('Thông tin chủ sở hữu','Owner profile'));
    const form=element('form');
    [[tr('Tên chủ sở hữu','Owner name'),'owner'],[tr('Tên muốn AI gọi','Name AI should use'),'call_name'],[tr('Cách xưng hô mong muốn','Preferred form of address'),'addressing'],[tr('Vai trò / công việc','Role or occupation'),'role'],[tr('Giới thiệu ngắn','Short introduction'),'intro']].forEach(([label,key])=>field(form,label,key,settings[key]));
    const error=element('p');error.setAttribute('role','alert');form.append(error);
    const submit=element('button',tr('Lưu','Save'));submit.type='submit';submit.className='primary';
    const footer=element('footer');footer.append(button(tr('Hủy','Cancel'),()=>dialog.close()),submit);form.append(footer);
    const values=()=>JSON.stringify([...new FormData(form)].map(([k,v])=>[k,v.trim()]));
    const initial=values();
    const syncActions=()=>{footer.hidden=values()===initial;submit.disabled=footer.hidden;};
    form.addEventListener('input',syncActions);
    form.addEventListener('change',syncActions);
    syncActions();
    form.onsubmit=async event=>{
      event.preventDefault();
      if(submit.disabled)return;
      const data=Object.fromEntries(new FormData(form));
      try{
        settings=await call('/api/lite/settings',data);
        syncOwnerName();dialog.close();
      }catch(e){error.textContent=e.message;}
    };
    dialog.append(form);present(dialog,0);
  }
  const prefs=button('',ownerDialog);prefs.id='lite-prefs';prefs.className='nav-item';prefs.setAttribute('aria-label',tr('Cài đặt','Settings'));
  prefs.innerHTML='<svg class="ico"><use href="#i-gear"/></svg><span class="nav-text">'+tr('Cài đặt','Settings')+'</span>';
  const versionButton=element('div','Lite '+settings.version+tr(' · Bản cuối',' · Final version'));
  versionButton.id='lite-version';
  versionButton.className='nav-item';
  versionButton.title=tr('Dùng không thời hạn. Đã ngừng cập nhật và hỗ trợ.','No time limit. Updates and support have ended.');
  document.getElementById('sidebar').append(prefs,versionButton);
  function openManual(first=false){
    const d=modal(first?tr('Chào mừng đến với S Core Lite','Welcome to S Core Lite'):tr('Hướng dẫn sử dụng','User guide'));
    d.classList.add('lite-manual');
    d.append(element('p','S Core Lite · Developed by PNS Works · © 2026 PNS'));
    const status=element('p');status.setAttribute('role','status');
    const nav=element('nav');nav.className='lite-guide-nav';
    nav.setAttribute('aria-label',tr('Mục hướng dẫn','Guide sections'));
    const article=element('article');article.className='lite-guide-article';
    let selected='';let generation=0;
    d.append(nav,article);
    async function showChapter(key){
      const turn=++generation;selected=key;status.textContent='';
      for(const b of nav.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.chapter===key));
      article.setAttribute('aria-busy','true');
      try{
        const data=await call('/api/lite/manual?chapter='+encodeURIComponent(key));
        if(turn!==generation||!d.isConnected)return;
        const content=[element('h3',data.title)];
        for(const section of data.sections){
          content.push(element('h4',section.heading));
          for(const paragraph of section.paragraphs)content.push(element('p',paragraph));
        }
        article.replaceChildren(...content);article.scrollTop=0;
      }catch(e){if(turn===generation)status.textContent=tr('Không đọc được hướng dẫn.','Could not load the guide.');}
      finally{if(turn===generation)article.removeAttribute('aria-busy');}
    }
    call('/api/lite/manual').then(data=>{
      if(!d.isConnected)return;
      for(const [key,title] of Object.entries(data.chapters)){
        const b=button(title,()=>showChapter(key));b.dataset.chapter=key;nav.append(b);
      }
      return showChapter(Object.keys(data.chapters)[0]);
    }).catch(()=>{status.textContent=tr('Không tải được danh sách hướng dẫn.','Could not load the guide sections.');});
    if(first){
      d.append(element('p',tr('Bạn có thể mở lại hướng dẫn ở thanh bên.','You can reopen this guide from the sidebar.')));
      const footer=element('footer'),start=button(tr('Bắt đầu sử dụng','Get started'),()=>d.close());
      start.className='primary';footer.append(start);d.append(footer);
    }else d.append(learningHelp(status));
    d.append(status);d.showModal();
    if(first)call('/api/lite/manual-seen',{}).catch(()=>{});
  }
  const help=button('',()=>openManual());
  help.id='lite-manual';help.className='nav-item';help.setAttribute('aria-label',tr('Hướng dẫn sử dụng','User guide'));
  help.innerHTML='<svg class="ico" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 5 2.2Q12 12 12 14M12 16v1.5"/></svg><span class="nav-text">'+tr('Hướng dẫn sử dụng','User guide')+'</span>';
  prefs.before(help);
  function welcome(){
    if(!settings.welcomeGuide || document.querySelector('dialog[open]'))return;
    settings.welcomeGuide=false;
    document.removeEventListener('close',welcome,true);
    openManual(true);
  }
  if(settings.welcomeGuide){
    document.addEventListener('close',welcome,true);
    welcome();
  }
  window.liteSetup={present,ownerDialog,get configured(){return settings.configured;}};
})();
