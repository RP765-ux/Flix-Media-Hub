(() => {
  'use strict';
  // Keep fetch cancellation, streaming, and byte ranges in WebView. Only bodies need bridging.
  const native = window.SceneHubAndroid;
  if (native) {
    const send = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const method = String(init?.method || input?.method || 'GET').toUpperCase();
      if (method === 'GET' || method === 'HEAD') return send(input,init);
      const req = new Request(input,init);
      const url = new URL(req.url);
      if (url.origin !== location.origin || !url.pathname.startsWith('/api/')) throw Error('Outside SceneHub');
      const data = await req.arrayBuffer();
      if (data.byteLength >= 25 * 1024 * 1024) throw Error('Choose a file smaller than 25 MB.');
      const pieces = [];
      for (let i=0; i<data.byteLength; i+=24576)
        pieces.push(btoa(String.fromCharCode(...new Uint8Array(data,i,Math.min(data.byteLength-i,24576)))));
      const id = native.stage(method,req.headers.get('Content-Type')||'',pieces.join(''));
      if (!id) throw Error('Too many pending requests. Please retry.');
      try {
        return await send(url.href,{headers:{'X-SceneHub-Body':id},cache:'no-store',signal:req.signal});
      } finally { native.drop(id); }
    };
  }
  document.addEventListener('DOMContentLoaded',()=>{
    const $ = selector => document.querySelector(selector);
    const nav=document.createElement('nav');
    nav.id='phoneNav';
    nav.setAttribute('aria-label','SceneHub sections');
    const sheet=document.createElement('dialog');
    sheet.id='phoneMenu';
    sheet.setAttribute('aria-label','More sections');
    sheet.innerHTML='<header><strong>Explore</strong><button aria-label="Close">×</button></header><section></section>';
    document.body.append(nav,sheet);
    // Android 13 can ship with a WebView that predates the CSS :has selector.
    for(const id of ['playerEngineSelect','settingsPlaybackEngineSelect']){
      const label=$('#'+id)?.closest('label');
      if(label)label.style.setProperty('display','none','important');
    }
    const overlays=Array.from(document.querySelectorAll('#playerOverlay,#authOverlay,.actor-overlay,#detailModal'));
    function drawer(){
      nav.hidden=overlays.some(el=>!el.hidden)||!!$('#slideViewer');
    }
    const guard=new MutationObserver(drawer);
    for(const el of overlays)guard.observe(el,{attributes:true,attributeFilter:['hidden']});
    guard.observe(document.body,{childList:true});
    drawer();
    sheet.querySelector('button').onclick=()=>sheet.close();
    sheet.onclick=e=>{if(e.target===sheet)sheet.close()};
    function more(){
      const menu=sheet.querySelector('section');
      menu.replaceChildren();
      document.querySelectorAll('.main-nav .nav-link:not([hidden])').forEach(link=>{
        if (['home','movies','actors','shorts','plugins','enhancement'].includes(link.dataset.nav)) return;
        const b=document.createElement('button');
        b.textContent=link.textContent.trim();
        b.onclick=()=>{sheet.close();link.click()};
        menu.append(b);
      });
      if(window.shTemporary && window.shNativeEnabled){
        const option=document.createElement('button');
        option.style.gridColumn='1 / -1';
        const update=()=>{
          const temp=window.shTemporary();
          option.textContent=temp?'✓ Temporary buffering · up to 24 MiB':'✓ Direct Play · no temporary file';
          option.setAttribute('aria-pressed',String(temp));
          option.setAttribute('aria-label','Temporary buffering');
        };
        option.onclick=()=>{window.shToggleBuffer();update();};
        menu.append(option);
        update();
        const note=document.createElement('small');
        note.style.cssText='grid-column:1/-1;color:#bdbfce;line-height:1.4;padding:0 6px 6px';
        note.textContent='Tap to switch for the next video or Short. Direct Play reads on demand without saving a video file.';
        menu.append(note);
      }
      if(window.shSwitchPlayer){
        const b=document.createElement('button');
        b.textContent=window.shNativeEnabled?'Use web player':'Use Android player';
        b.onclick=()=>{sheet.close();window.shSwitchPlayer();};
        menu.append(b);
      }
      for(const [text,id] of [['Account','accountBtn'],['Disconnect','logoutBtn']]){
        const b=document.createElement('button');
        b.textContent=text;
        b.onclick=()=>{sheet.close();if(native && id==='logoutBtn')native.disconnect();else $('#'+id).click()};
        menu.append(b);
      }
      sheet.showModal();
    }
    const tabs={
      home:['Home','M3 11 12 3 21 11V21H15V14H9V21H3Z'],
      movies:['Movies','M3 4H21V20H3ZM3 9H21M7 4 10 9M14 4 17 9'],
      shorts:['Shorts','M7 3 H17Q19 3 19 5V19Q19 21 17 21H7Q5 21 5 19V5Q5 3 7 3ZM10 9 15 12 10 15Z'],
      actors:['Actors','M16 8A4 4 0 1 1 8 8A4 4 0 0 1 16 8ZM4 21Q4 15 12 15T20 21'],
      more:['More','M4 6H20M4 12H20M4 18H20']
    };
    for(const [id,[label,d]] of Object.entries(tabs)){
      const b=document.createElement('button');
      b.dataset.tab=id;
      b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+d+'"/></svg>'+label;
      b.onclick=id==='more'?more:()=>$('.main-nav [data-nav="'+id+'"]').click();
      nav.append(b);
    }
    function sync(){
      const name=$('.main-nav .nav-link.active')?.dataset.nav;
      for(const b of nav.children)b.setAttribute('aria-current',b.dataset.tab===(tabs[name]?name:'more')?'page':'false');
    }
    new MutationObserver(sync).observe($('.main-nav'),{subtree:true,attributes:true,attributeFilter:['class']});
    sync();
    const player=$('#shortsPlayer');
    const retry=document.createElement('button');
    retry.id='phoneSmoothRetry';
    retry.type='button';
    retry.className='primary-btn';
    retry.textContent='Play in Smooth 480p';
    retry.hidden=true;
    player.append(retry);
    const quality=$('#shortsPlaybackQualityInline');
    const health=$('#shortsPlaybackHealth');
    const prompt=$('#shortsPlaceholder');
    function suggestRetry(){
      const deck=player.querySelector('.shorts-deck.is-active');
      const message=(health?.textContent||'')+' '+(prompt?.hidden?'':prompt?.textContent||'');
      const failed=deck?.error || /Original (?:playback )?(?:failed|could not|has no decoded|is unavailable)/i.test(message);
      retry.hidden=quality.value!=='auto'||!failed;
    }
    const diagnostics=new MutationObserver(suggestRetry);
    for(const target of [health,prompt])if(target)
      diagnostics.observe(target,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['hidden']});
    player.addEventListener('error',suggestRetry,true);
    player.addEventListener('playing',e=>{
      if(e.target.matches('video.is-active'))retry.hidden=true;
    },true);
    retry.onclick=e=>{
      e.stopPropagation();
      quality.value='480p';
      quality.dispatchEvent(new Event('change',{bubbles:true}));
      retry.hidden=true;
    };
    let start=null;
    player.addEventListener('touchstart',e=>{
      start=e.touches.length===1&&!e.target.closest('button,input,select,[role=slider]')?e.touches[0]:null;
    },{passive:true});
    player.addEventListener('touchend',e=>{
      if(!start)return;
      const dx=e.changedTouches[0].clientX-start.clientX,dy=e.changedTouches[0].clientY-start.clientY;
      start=null;
      if(Math.abs(dy)>55&&Math.abs(dy)>Math.abs(dx)*1.6){
        if(e.cancelable)e.preventDefault();
        $(dy<0?'#shortsNextBtn':'#shortsPreviousBtn').click();
      }
    },{passive:false});
    player.addEventListener('touchcancel',()=>start=null);
  });
})();
