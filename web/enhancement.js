(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const view = get('enhancementView');
  const video = get('enhancementVideo');
  const engine = get('enhancementEngine');
  const progress = get('enhancementProgress');
  const render = get('enhancementRender');
  const cancel = get('enhancementCancel');
  const choose = get('enhancementChoose');
  const original = get('enhancementOriginal');
  const enhanced = get('enhancementEnhanced');
  const live = get('liveEnhancementSelect');
  let poll;
  let preview = {};
  let revision = 0;
  let comparing = false;

  function command(action, value = '', number = 0) {
    const bridge = window.pmcBridge;
    if (!bridge?.enhancementPreview)
      return Promise.resolve({ok: false, error: 'Preview is available in the SceneHub desktop app.'});
    return new Promise(resolve => {
      const timer=setTimeout(()=>resolve({ok:false,error:'Desktop connection timed out. Reopen Enhancement.'}),15000);
      const finish=r=>{clearTimeout(timer);resolve(r)};
      try{bridge.enhancementPreview(action,value,number,finish)}catch(e){finish({ok:false,error:e.message})}
    });
  }
  get('liveUpscaler').onchange=e=>syncLive(Number(e.target.value));
  window.syncSceneEnhancement = syncLive;
  function syncLive(value) {
    if (!window.pmcBridge?.liveEnhancement) return;
    window.pmcBridge.liveEnhancement(value, result => {
      for(const id of ['liveUpscaler','playerUpscaler']){
        const box=get(id);if(!box) continue;
        box.disabled=!result?.ok || result.engine==null;
        box.value=String(10+(result?.engine||0));
      }
      live.disabled = !result?.ok;
      const player = get('playerLiveEnhancement');
      if (player) {
        if(result?.ok) player.value=String(result.level);
        get('playerEnhancementStatus').textContent=result?.error || (result?.ok?'Movies and Shorts':'Unavailable');
      }
      if (result?.ok) live.value = String(result.level);
      get('liveEnhancementStatus').textContent = result?.error || (result?.level || result?.engine ? 'On during playback' : 'Off during playback');
    });
  }
  function clearComparison() {
    ++revision;
    video.pause();
    video.removeAttribute('src');
    video.load();
    for (const url of Object.values(preview)) URL.revokeObjectURL(url);
    preview = {};
    video.hidden = true;
    get('enhancementEmpty').hidden = false;
    original.disabled = enhanced.disabled = true;
    comparing = false;
  }
  async function receive(version, activeRevision) {
    const parts = [];
    let offset = 0;
    while (activeRevision === revision && offset < 8 * 1024 * 1024) {
      const part = await command('read', version, offset);
      if (!part?.ok) throw new Error(part?.error || 'Could not read the preview.');
      parts.push(Uint8Array.from(atob(part.data), character => character.charCodeAt(0)));
      if (part.done) return new Blob(parts, {type: 'video/webm'});
      if (part.next <= offset) break;
      offset = part.next;
    }
    throw new Error('Preview interrupted.');
  }
  function showVersion(version) {
    if (!preview[version]) return;
    const position = video.currentTime;
    const playing = !video.paused;
    original.setAttribute('aria-pressed', String(version === 'original'));
    enhanced.setAttribute('aria-pressed', String(version === 'enhanced'));
    video.onloadedmetadata = () => {
      if (position) video.currentTime = Math.min(position, Math.max(0, video.duration - .05));
      if (playing) video.play().catch(() => {});
    };
    video.src = preview[version];
    video.hidden = false;
    get('enhancementEmpty').hidden = true;
  }
  async function status() {
    if (view.hidden) return;
    const check=revision;
    const result=await command('status');
    if(view.hidden || !get('authOverlay').hidden || revision!==check)return;
    if(!result?.ok){progress.textContent=result?.error||'Desktop connection unavailable';return}
    const file = result.source || 'No video selected';
    const name = get('enhancementFilename');
    if (name.textContent !== file) {
      name.textContent = file;
      clearComparison();
    }
    engine.querySelector('[value="vsmlrt"]').disabled = !result.mlrt;
    choose.disabled = result.busy;
    render.disabled = !result.source || result.busy;
    cancel.hidden = !result.busy;
    if (result.error) progress.textContent = result.error;
    else if (result.busy) progress.textContent = 'Rendering preview…';
    else if (result.ready && !comparing) {
      comparing = true;
      const activeRevision = revision;
      try {
        const [before, after] = await Promise.all([receive('original', revision), receive('enhanced', revision)]);
        if (activeRevision !== revision || view.hidden) return;
        preview = {original: URL.createObjectURL(before), enhanced: URL.createObjectURL(after)};
        showVersion('original');
        original.disabled = enhanced.disabled = false;
        progress.textContent = 'Preview ready in ' + Number(result.seconds).toFixed(1) + ' s';
      } catch (error) {
        if (activeRevision === revision) progress.textContent = error.message;
      }
    }
  }
  choose.addEventListener('click', () => command('choose'));
  render.addEventListener('click', async () => {
    render.disabled = true;
    clearComparison();
    const result = await command('render', engine.value, Number(get('enhancementTimestamp').value) || 0);
    progress.textContent = result?.ok ? 'Rendering preview…' : result?.error || 'Could not start preview.';
    void status();
  });
  cancel.addEventListener('click', async () => {
    await command('cancel');
    progress.textContent = 'Preview cancelled.';
    void status();
  });
  original.addEventListener('click', () => showVersion('original'));
  enhanced.addEventListener('click', () => showVersion('enhanced'));
  live.addEventListener('change', () => syncLive(Number(live.value)));
  new MutationObserver(() => {
    clearInterval(poll);
    if (view.hidden) {
      clearComparison();if(cmp.open)cmp.close();
      void command('cancel');
      return;
    }
    syncLive(-1);
    void status();
    poll = setInterval(status, 350);
  }).observe(view, {attributes: true, attributeFilter: ['hidden']});
  const controls=document.createElement('div');controls.className='plusPanel';
  render.parentElement.after(controls);
  function button(text,fn){
    const b=document.createElement('button');b.type='button';b.className='secondary-btn';b.textContent=text;
    b.onclick=async()=>{b.disabled=true;try{await fn()}catch(e){message.textContent=e.message}finally{b.disabled=false}};controls.append(b);
  }
  const message=document.createElement('output');controls.append(message);
  button('Prepare full copy',async()=>{
    const size=(await command('export','estimate')).message;
    if(!size)throw Error('Choose a video first');
    if(!confirm('Render '+engine.selectedOptions[0].text+' into Videos/SceneHub? Allow roughly '+size+' GiB. Keep SceneHub open.'))return;
    message.textContent=(await command('export',engine.value)).message;
  });
  button('Stop export',()=>command('export','stop'));
  for(const k of ['original','copy'])button('Play '+k,async()=>{if(!(await command('playVersion',k)).url)throw Error('Choose a video or finish an export first')});
  setInterval(async()=>{if(!view.hidden){const r=await command('export','status');if(r.message)message.textContent=r.message}},2000);
  const cmp=document.createElement('dialog');
  cmp.style.cssText='width:90vw;max-width:95vw;background:#14151b;color:white;border:1px solid #666;border-radius:16px';
  cmp.innerHTML='<form method="dialog"><button style="float:right">Close</button>Original / Enhanced <input type="range" aria-label="Divider" value="50"> Zoom <input type="range" min="100" max="400" value="100" aria-label="Zoom"> Neutral correction <input type="range" value="65" aria-label="Strength"><p>Click a neutral gray or white area. Save for future videos to keep the correction.</p><div style="overflow:auto;max-height:70vh"><canvas style="width:100%;cursor:crosshair"></canvas></div></form>';
  view.append(cmp);
  const [split,zoom,strength]=cmp.querySelectorAll('input'),canvas=cmp.querySelector('canvas'),ctx=canvas.getContext('2d');
  let frames=[],gain=[1,1,1];
  const gains=()=>gain.map(x=>1+(x-1)*strength.value/100);
  function draw(){
    const w=canvas.width,h=canvas.height,x=Math.round(w*split.value/100);
    ctx.drawImage(frames[1],0,0,w,h);
    if(gain.some(n=>n!==1)){
      const image=ctx.getImageData(0,0,w,h),rgb=gains();
      for(let i=0;i<image.data.length;i+=4)for(let k=0;k<3;k++)image.data[i+k]*=rgb[k];
      ctx.putImageData(image,0,0);
    }
    ctx.save();ctx.beginPath();ctx.rect(0,0,x,h);ctx.clip();ctx.drawImage(frames[0],0,0,w,h);ctx.restore();
    ctx.fillStyle='white';ctx.fillRect(x,0,2,h);
  }
  split.oninput=draw;zoom.oninput=()=>canvas.style.width=zoom.value+'%';
  strength.oninput=draw;
  strength.onchange=()=>window.pmcBridge.playerSettings('balance',gains(),()=>{});
  canvas.onclick=e=>{
    ctx.drawImage(frames[0],0,0,canvas.width,canvas.height);
    const rgb=[...ctx.getImageData(e.offsetX*canvas.width/canvas.clientWidth,e.offsetY*canvas.height/canvas.clientHeight,1,1).data].slice(0,3);
    const mean=rgb.reduce((a,b)=>a+b)/3;
    if(mean>20)gain=rgb.map(n=>Math.max(.65,Math.min(1.35,mean/Math.max(n,1))));
    draw();strength.onchange();
  };
  button('Compare paused frame',async()=>{
    if(!preview.enhanced)throw Error('Render a preview first');
    video.pause();const time=video.currentTime;
    const check=revision;
    const next=await Promise.allSettled(['original','enhanced'].map(k=>new Promise((resolve,reject)=>{
      const v=document.createElement('video');v.muted=true;
      let finished=false;
      function finish(frame,error){
        if(finished){frame?.close();return}
        finished=true;clearTimeout(timer);
        v.onerror=v.onloadeddata=v.onseeked=null;
        v.pause();v.removeAttribute('src');v.load();v.remove();
        if(error)reject(error);else resolve(frame);
      }
      const fail=()=>finish(null,Error('Frame unavailable. Try a new preview.'));
      const timer=setTimeout(fail,8000);
      v.onerror=fail;
      v.style.cssText='position:fixed;width:2px;height:2px;top:0;left:0';view.append(v);
      v.onloadeddata=async()=>{
        try{
          await v.play();await new Promise(r=>setTimeout(r,120));if(finished)return;
          v.pause();
          v.onseeked=async()=>{try{await new Promise(r=>setTimeout(r,80));if(!finished)finish(await createImageBitmap(v))}catch(e){finish(null,e)}};
          const dur=Number.isFinite(v.duration)&&v.duration>.002?v.duration:5;
          v.currentTime=Math.max(.001,Math.min(Number(time)||0,dur-.001));
        }catch(err){finish(null,err)}
      };
      v.src=preview[k];
    })));
    const failed=next.find(r=>r.status==='rejected');
    if(check!==revision||view.hidden||!get('authOverlay').hidden||cmp.open||failed){
      next.forEach(r=>r.value?.close());if(failed&&check===revision)throw failed.reason;return;
    }
    frames=next.map(r=>r.value);
    canvas.width=frames[1].width;canvas.height=frames[1].height;draw();cmp.showModal();
  });
  cmp.onclose=()=>{frames.forEach(f=>f.close());frames=[];canvas.width=1};
  new MutationObserver(()=>{if(!get('authOverlay').hidden){clearComparison();if(cmp.open)cmp.close()}})
    .observe(get('authOverlay'),{attributes:true,attributeFilter:['hidden']});
})();
