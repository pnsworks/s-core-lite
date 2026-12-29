(() => {
  const node = (tag,text,cls) => {
    const el=document.createElement(tag);
    if(text) el.textContent=text;
    if(cls) el.className=cls;
    return el;
  };
  document.getElementById('lite-exit')?.addEventListener('click',async()=>{
    try{
      const r=await fetch('/api/lite/exit',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
      if(!r.ok)throw Error();
      document.body.replaceChildren(node('p',window.liteLanguage.select('Đã thoát S Core Lite. Bạn có thể đóng tab này.','S Core Lite has closed. You can close this tab.'),'lite-exited'));
    }catch{document.getElementById('toast').textContent=window.liteLanguage.select('Chưa thoát được ứng dụng.','Could not exit S Core Lite.');}
  });
})();
