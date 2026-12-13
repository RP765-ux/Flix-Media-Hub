/* Keep the SceneHub transport, navigation, history and per-clip controls.
   Only the four playback decks can opt into Android's progressive player.
   HLS.js and previews retain their original HTMLMediaElement behavior. */
(() => {
  const bridge=window.SceneHubMedia;
  if(!bridge)return;
  const enabled=localStorage.getItem('android-player')!=='web';
  window.shNativeEnabled=enabled;
  window.shSwitchPlayer=()=>{
    localStorage.setItem('android-player',enabled?'web':'android');
    location.reload();
  };
  window.shTemporary=()=>localStorage.getItem('sh-buffer')!=='direct';
  window.shToggleBuffer=()=>{
    localStorage.setItem('sh-buffer',window.shTemporary()?'direct':'temporary');
    if(!enabled){localStorage.setItem('android-player','android');location.reload();}
  };
  if(!enabled)return;
  const root=document.documentElement;
  let next=0,current=null,frame=0;
  const command=(s,op,n=0)=>bridge.command(s.id,op,n);
  const emit=(s,type)=>s.el.dispatchEvent(new Event(type));
  function area(){
    frame=0;
    const s=current;
    if(!s)return;
    const parent=document.getElementById(s.shorts?'shortsPlayer':'playerStage');
    if(!parent)return;
    const r=parent.getBoundingClientRect();
    const key=[r.left,r.top,r.width,r.height,innerWidth].join('/');
    if(s.position!==key){
      bridge.place(s.id,r.left,r.top,r.width,r.height,innerWidth);
      s.position=key;
    }
  }
  function align(){if(current&&!frame)frame=requestAnimationFrame(area);}
  addEventListener('resize',align);
  addEventListener('scroll',align,true);
  visualViewport?.addEventListener('resize',align);
  function finish(s,replace=false){
    if(!s||s!==current)return;
    // Refreshing an exhausted feed detaches both decks before a new one loads.
    // Keep immersive mode owned by the Shorts screen throughout that gap.
    const hold=s.shorts&&root.classList.contains('native-full')&&!document.getElementById('shortsView').hidden;
    if(hold)replace=true;
    if(!replace&&root.classList.contains('native-full'))bridge.fullscreen(s.id,false);
    command(s,'stop');
    current=null;
    root.classList.remove('native-stage');
    if(!hold)root.classList.remove('native-clip');
    if(!replace)root.classList.remove('native-full');
    delete s.el.dataset.androidStream;
    s.resolve?.();s.resolve=null;
    s.observer.disconnect();
    s.el.removeAttribute('data-buffer-seconds');
  }
  const info=(s,type,a,b,c)=>{
    switch(type){
      case 'ready':
        s.duration=a/1000;s.width=b;s.height=c;s.state=4;
        emit(s,'durationchange');emit(s,'loadedmetadata');
        emit(s,'loadeddata');emit(s,'canplay');emit(s,'canplaythrough');
        break;
      case 'playing':
        if(!s.paused){
          s.state=4;emit(s,'playing');s.resolve?.();s.resolve=null;
        }
        break;
      case 'time':
        if(!s.seeking&&!s.paused){
          s.t=a/1000;
          s.frames=c;
          if(s.shorts&&c>0&&!s.presented&&s.el.classList.contains('is-active')){
            s.presented=true;
            const health=document.getElementById('shortsPlaybackHealth');
            if(health&&/^Original (playback )?(failed|could not|has no decoded|is unavailable|cannot decode)/i.test(health.textContent)){
              health.textContent='';
              document.getElementById('shortsPlaceholder').hidden=true;
            }
            const retry=document.getElementById('phoneSmoothRetry');
            if(retry)retry.hidden=true;
          }
          const ahead=Math.max(0,Math.min(s.duration-s.t,b/1000));
          s.end=Math.max(s.t,s.t+ahead);
          s.el.dataset.bufferSeconds=String(Math.round(ahead));
          emit(s,'timeupdate');
        }
        break;
      case 'paused':
        if(s.paused&&!s.seeking)s.t=a/1000;
        break;
      case 'seeked':
        s.seeking=false;s.t=a/1000;emit(s,'seeked');emit(s,'timeupdate');break;
      case 'waiting':
        emit(s,'waiting');break;
      case 'ended':
        if(s.el.loop){s.el.currentTime=0;s.el.play();break;}
        s.t=a/1000;s.ended=true;s.paused=true;emit(s,'timeupdate');emit(s,'ended');break;
      case 'error':
        s.error={code:a,message:'Android could not decode this source. Try Smooth quality or the web player.'};
        s.state=0;s.paused=true;
        s.reject?.(Error(s.error.message));s.resolve=s.reject=null;
        emit(s,'error');break;
    }
  };
  window.shMediaEvent=(id,...args)=>{
    const s=current;if(s?.id===id)info(s,...args);
  };
  function attach(el){
    const shorts=el.id.startsWith('shorts');
    const original=HTMLMediaElement.prototype;
    const read=(key)=>(Object.getOwnPropertyDescriptor(original,key)||Object.getOwnPropertyDescriptor(HTMLVideoElement.prototype,key)).get.call(el);
    const write=(key,n)=>Object.getOwnPropertyDescriptor(original,key).set.call(el,n);
    const isCurrent=()=>current?.el===el;
    const get=el.getAttribute.bind(el),remove=el.removeAttribute.bind(el),has=el.hasAttribute.bind(el);
    const volume=()=>{if(isCurrent())command(current,'volume',el.muted?0:el.volume);};
    const set=(url)=>{
      let u;
      try{u=new URL(url,location.href);}catch(_){}
      if(!u||u.origin!==location.origin||!/^\/api\/scenes\/\d+\/(stream|clip-transcode\/\d+p\/[\w.-]+\.mp4)$/.test(u.pathname)){
        if(isCurrent())finish(current);
        if(!current&&shorts)exitShorts();
        write('src',url);return;
      }
      if(current)finish(current,current.shorts===shorts);
      if(!shorts)exitShorts();
      if(has('src')){remove('src');original.load.call(el);}
      const s=current={el,shorts,id:++next,src:u.href,raw:String(url),state:0,t:0,width:0,height:0,
        duration:NaN,paused:true,ended:false,seeking:false,error:null,end:0};
      el.dataset.androidStream='true';
      root.classList.add(shorts?'native-clip':'native-stage');
      s.observer=new ResizeObserver(align);
      s.observer.observe(document.getElementById(shorts?'shortsPlayer':'playerStage'));
      bridge.load(s.id,u.pathname+u.search,window.shTemporary());
      volume();command(s,'rate',el.playbackRate);
      area();align();emit(s,'loadstart');
    };
    el.hasAttribute=k=>isCurrent()&&k==='src'?true:has(k);
    el.getAttribute=k=>isCurrent()&&k==='src'?current.raw:get(k);
    el.removeAttribute=k=>{if(k==='src'&&isCurrent())finish(current);remove(k);};
    const props={src:'src',currentSrc:'src',duration:'duration',currentTime:'t',readyState:'state',
      paused:'paused',ended:'ended',seeking:'seeking',error:'error',videoWidth:'width',videoHeight:'height'};
    for(const [key,field] of Object.entries(props)){
      const def={configurable:true,get:()=>isCurrent()?current[field]:read(key)};
      if(key==='src')def.set=set;
      if(key==='currentTime')def.set=n=>{
        if(!isCurrent()){write(key,n);return;}
        if(!Number.isFinite(+n))return;
        const s=current;
        s.t=Math.max(0,+n);s.seeking=true;s.ended=false;
        command(s,'seek',s.t*1000);emit(s,'seeking');
      };
      Object.defineProperty(el,key,def);
    }
    for(const k of ['volume','muted','playbackRate']){
      Object.defineProperty(el,k,{configurable:true,get:()=>read(k),set:n=>{
        write(k,n);if(!isCurrent())return;
        if(k==='playbackRate')command(current,'rate',el.playbackRate);else volume();
      }});
    }
    Object.defineProperty(el,'buffered',{get:()=>{
      if(!isCurrent())return read('buffered');
      const {t,end}=current;
      return {length:end>t?1:0,start:()=>t,end:()=>end};
    }});
    el.load=()=>{if(!isCurrent())original.load.call(el);};
    el.pause=()=>{
      if(!isCurrent())return original.pause.call(el);
      const s=current;
      if(s.paused)return;
      s.paused=true;s.resolve?.();s.resolve=null;command(s,'pause');emit(s,'pause');
    };
    el.play=()=>{
      if(!isCurrent())return original.play.call(el);
      const s=current;
      if(s.error)return Promise.reject(Error(s.error.message));
      if(!s.paused&&s.pending)return s.pending;
      s.paused=false;s.ended=false;
      s.pending=new Promise((resolve,reject)=>{s.resolve=resolve;s.reject=reject;});
      command(s,'play');emit(s,'play');
      return s.pending;
    };
    const quality=el.getVideoPlaybackQuality?.bind(el);
    if(quality)el.getVideoPlaybackQuality=()=>isCurrent()?{totalVideoFrames:current.frames||0}:quality();
    const frameCallback=el.requestVideoFrameCallback?.bind(el);
    if(frameCallback)Object.defineProperty(el,'requestVideoFrameCallback',{get:()=>isCurrent()?undefined:frameCallback});
  }
  function exitShorts(){
    if(!root.classList.contains('native-clip'))return;
    if(root.classList.contains('native-full'))bridge.fullscreen(0,false);
    root.classList.remove('native-clip','native-full');
  }
  document.addEventListener('DOMContentLoaded',()=>{
    document.querySelectorAll('#shortsDeckA,#shortsDeckB,#videoPlayer,#videoPlayerSecondary').forEach(attach);
    for(const id of ['playerOverlay','shortsView']){
      const section=document.getElementById(id);
      new MutationObserver(()=>{
        if(current&&section.hidden&&current.shorts===(id==='shortsView'))finish(current);
        if(!current&&section.hidden&&id==='shortsView')exitShorts();
      }).observe(section,{attributes:true,attributeFilter:['hidden']});
    }
    new MutationObserver(align).observe(root,{attributes:true,attributeFilter:['class']});
    document.addEventListener('click',e=>{
      if(!current&&root.classList.contains('native-clip')&&e.target.closest('#shortsFullscreenBtn')){
        e.preventDefault();e.stopImmediatePropagation();exitShorts();return;
      }
      if(!current||!e.target.closest('#fullscreenBtn,#shortsFullscreenBtn'))return;
      e.preventDefault();e.stopImmediatePropagation();
      bridge.fullscreen(current.id,!root.classList.contains('native-full'));
    },true);
  });
  addEventListener('pagehide',()=>finish(current));
})();
