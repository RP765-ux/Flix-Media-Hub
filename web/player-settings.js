/* SceneHub's settings drawer shares its track, chapter and subtitle widgets with playback. */
window.installPlayerSettings = function ({native, movieOpen, catalogOpen, shortsOpen, authenticated, inspectScene, closeMedia, hideControls, onAction}) {
  const el = id => document.getElementById(id);
  const panel = el('playerToolsPanel'), home = panel.parentElement;
  const body = panel.querySelector('.player-tools-body');
  const pages = new Map(), nav = document.createElement('nav');
  let current = 'Playback', previousFocus, frame = 0, lastRect = '', generation = 0;
  let status = {};
  const local = key => localStorage.getItem('scenehub-player-' + key);
  function viewClass(key, enabled) {
    localStorage.setItem('scenehub-player-' + key, enabled ? 'on' : 'off');
    document.body.classList.toggle('player-' + key, enabled);
  }
  for (const key of ['compact-queue','hide-status','basic-controls']) {
    document.body.classList.toggle('player-' + key, local(key) === 'on');
  }
  const legacy = [...body.children];
  legacy.forEach(item => { item.hidden = true; });
  nav.className = 'player-settings-nav';
  nav.setAttribute('aria-label','Player settings categories');
  body.before(nav);
  const surface = document.createElement('div');
  surface.className = 'player-effects-surface';
  surface.hidden = true;
  body.after(surface);
  const feedback = document.createElement('p');
  feedback.className = 'player-settings-feedback';
  feedback.setAttribute('role','status');
  panel.append(feedback);
  function select(name) {
    surface.hidden = true;
    nav.hidden = false; body.hidden = false;
    panel.classList.remove('showing-effects');
    current = name;
    panel.dataset.historyTab=name;
    for (const [key,{page,button}] of pages) {
      page.hidden = key !== name;
      button.setAttribute('aria-pressed',String(key === name));
    }
    body.scrollTop = 0;
    scheduleGeometry();
  }
  for (const name of ['Media','Playback','Audio','Video','Subtitle','Tools','View']) {
    const page = document.createElement('section'), button = document.createElement('button');
    page.className = 'player-settings-page';
    page.setAttribute('aria-label',name);
    button.type = 'button'; button.textContent = name;
    button.addEventListener('click',() => select(name));
    nav.append(button); body.append(page); pages.set(name,{page,button});
  }
  function add(tab,node) { pages.get(tab).page.append(node); return node; }
  function move(id,tab) { add(tab,el(id).closest('label') || el(id)); }
  function button(tab,label,handler,requires='') {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'secondary-btn'; b.textContent = label;
    b.dataset.requires = requires;
    b.addEventListener('click',async () => {
      try { await handler(); } catch(error) { feedback.textContent = error.message; }
    });
    return add(tab,b);
  }
  async function command(action,value=null) {
    const result = await native(action,value);
    if (!result?.ok) throw new Error(result?.error || 'This control is unavailable.');
    status = result;
    return result;
  }
  function choice(tab,label,values,apply,requires='loaded') {
    const row = document.createElement('label'), selectBox = document.createElement('select');
    row.append(label,selectBox); selectBox.dataset.requires = requires;
    values.forEach(([name,value]) => selectBox.add(new Option(name,value)));
    selectBox.addEventListener('change',async () => {
      try { await apply(selectBox.value); } catch(error) { feedback.textContent = error.message; }
    });
    add(tab,row); return selectBox;
  }
  async function route(name,section) {
    close(); await closeMedia();
    document.querySelector('[data-nav="'+name+'"]').click();
    if (section) requestAnimationFrame(() => {
      const group = el(section)?.closest('details');
      if (group) { group.open = true; group.scrollIntoView({block:'center'}); }
    });
  }
  function useControl(id) { close(); el(id).click(); }
  button('Media','Library home',() => route('home'));
  button('Media','Browse movies',() => route('movies'));
  button('Media','Open file…',() => command('file'));
  button('Media','Open network stream…',() => command('stream'));
  button('Media','Close media',() => { close(); closeMedia(); },'loaded');
  button('Media','Codec information',()=>command('info'),'cycle');
  const info = legacy[legacy.length-1];
  info.querySelector('.player-tools-note')?.remove();
  add('Media',info); info.hidden = false;
  move('playerSpeedSelect','Playback');
  button('Playback','Play / pause',() => useControl(movieOpen() ? 'playPauseBtn' : 'shortsPlayPauseBtn'),'loaded');
  button('Playback','Stop',() => { close(); closeMedia(); },'loaded');
  button('Playback','Saved positions and clips',() => useControl('positionToggle'),'movie');
  button('Playback','Save position clip…',() => command('saveClip'),'primary');
  const chapters = legacy[legacy.length-2]; add('Playback',chapters); chapters.hidden = false;
  move('playerAudioTrackSelect','Audio');
  button('Audio','Next audio track',() => command('audioTrack'),'cycle');
  button('Audio','Mute / unmute',() => useControl(movieOpen() ? 'muteBtn' : 'shortsMuteBtn'),'loaded');
  button('Audio','Equalizer and audio effects',() => effects(0),'loaded');
  move('playerVideoTrackSelect','Video');
  button('Video','Next video track',() => command('videoTrack'),'cycle');
  move('playerFitSelect','Video'); move('playerZoomSlider','Video'); move('playerCropFocus','Video');
  el('playerZoomSlider').min='0.5'; el('playerZoomSlider').max='2.85';
  const aspect = choice('Video','Aspect ratio',[['Source',0],['16:9',1],['4:3',2],['1:1',3],['21:9',4]],v => command('aspect',Number(v)));
  const crop = choice('Video','Crop each edge',['0','5','10','15'].map(v=>[v+'%',v]),v=>command('crop',Number(v)));
  const deint = choice('Video','Deinterlace mode',['Auto','Discard','Bob','Yadif','Yadif (2x)','Film NTSC (IVTC)'].map(v=>[v==='Discard'?'Off':v,v]),v=>command('deinterlace',v));
  const puzzle = choice('Video','Puzzle',[['Off',0],['Sliding puzzle',4],['Jigsaw',5]],async v=>{await command('puzzle',Number(v)); if (+v) close();},'movie');
  button('Video','Adjustments and effects',() => effects(1),'loaded');
  add('Video',el('playerSnapshotBtn'));
  button('Video','Set frame as Windows wallpaper…',()=>command('wallpaper'),'loaded');
  const live = choice('Video','Live enhancement',Array.from(el('liveEnhancementSelect').options,o=>[o.text,o.value]),v=>window.syncSceneEnhancement(Number(v)),'loaded');
  const engine=choice('Video','Playback upscaler',Array.from(el('liveUpscaler').options,o=>[o.text,o.value]),v=>window.syncSceneEnhancement(Number(v)),'loaded');
  engine.id='playerUpscaler'; engine.options[4].disabled=true;
  engine.parentElement.style.gridColumn='1 / -1';
  live.id='playerLiveEnhancement';
  live.title='Denoise and sharpen movies and Shorts';
  const liveStatus=document.createElement('small');
  liveStatus.id='playerEnhancementStatus';
  liveStatus.setAttribute('role','status');
  live.parentElement.append(liveStatus);
  // Keep a single set of subtitle selectors, translation actions and status messages.
  const subs = el('playerSubtitleSelect').closest('details');
  [...subs.children].filter(n => n.tagName !== 'SUMMARY').forEach(n => add('Subtitle',n));
  button('Subtitle','Load subtitle file…',() => command('subtitleFile'),'loaded');
  button('Subtitle','Next subtitle track',() => command('subTrack'),'cycle');
  button('Subtitle','Local subtitle generation…',() => command('localSubtitles'),'primary');
  button('Subtitle','Track synchronization',() => effects(2),'loaded');
  button('Tools','Adjustments and effects',() => effects(1),'loaded');
  button('Tools','Asset identity',() => command('identity'));
  button('Tools','Messages',() => command('messages'));
  button('Tools','Plugins and extensions',() => route('plugins'));
  button('Tools','Customize interface',() => route('preview-settings','themeSettingsPanel'));
  button('Tools','Playback preferences',() => route('preview-settings','desktopResourceSettings'));
  button('Tools','About SceneHub',() => command('about'));
  button('View','Fullscreen',() => command('fullscreen'));
  const top = button('View','Always on top',async () => { await command('top'); top.setAttribute('aria-pressed',status.top); });
  button('View','Playback queue',() => useControl('playerQueueToggle'),'queue');
  const dock = button('View','Dock playback queue',() => {
    const enabled = local('dock-queue') !== 'on';
    localStorage.setItem('scenehub-player-dock-queue',enabled?'on':'off');
    dock.setAttribute('aria-pressed',String(enabled));
    if (enabled && movieOpen() && !el('playerQueueToggle').hidden) useControl('playerQueueToggle');
  });
  dock.setAttribute('aria-pressed',String(local('dock-queue')==='on'));
  for (const [label,key] of [['Compact playlist','compact-queue'],['Hide time labels','hide-status'],['Simplified playback controls','basic-controls']]) {
    const b = button('View',label,() => { viewClass(key,local(key)!=='on'); b.setAttribute('aria-pressed',String(local(key)==='on')); });
    b.setAttribute('aria-pressed',String(local(key)==='on'));
  }
  button('View','Hide player controls',() => {close();hideControls();},'movie');
  function scheduleGeometry() {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      const r = surface.getBoundingClientRect();
      const rect = !surface.hidden && !panel.hidden && r.width>0 && r.height>0 ? [r.x,r.y,r.width,r.height,innerWidth] : null;
      const key = JSON.stringify(rect);
      if (key === lastRect) return;
      lastRect = key;
      if (rect || key==='null' && authenticated()) native(rect?'rect':'hide',rect).catch(() => {lastRect='';});
      window.pmcSyncVideoGeometry?.();
    });
  }
  const observer = new ResizeObserver(scheduleGeometry); observer.observe(surface); observer.observe(panel);
  addEventListener('resize',scheduleGeometry);
  addEventListener('scroll',scheduleGeometry,true);
  async function effects(tab) {
    const epoch = generation;
    await command('effectsTab',tab);
    if (panel.hidden || epoch!==generation) return;
    nav.hidden = true; body.hidden = true; surface.hidden = false;
    panel.dataset.historyTab='effects-'+tab;
    panel.classList.add('showing-effects'); scheduleGeometry();
  }
  function close() {
    ++generation;
    panel.hidden = true; select(current); panel.classList.remove('outside-player');
    if (panel.parentElement !== home) home.append(panel);
    previousFocus?.focus?.({preventScroll:true});
    window.pmcSyncVideoGeometry?.();
  }
  async function open(target) {
    if (!authenticated()) return;
    const epoch = ++generation;
    previousFocus = document.activeElement;
    el('sceneDrawer').hidden = true;
    el('playerBonusMenu').hidden = true;
    el('playerBonusBtn').setAttribute('aria-expanded','false');
    const primary = movieOpen(), movie = catalogOpen(), shorts = shortsOpen();
    if (!primary) document.body.append(panel); else home.append(panel);
    panel.classList.toggle('outside-player',!primary);
    panel.hidden = false; feedback.textContent = '';
    select(!primary && !shorts ? 'Media' : current);
    el('playerToolsSceneLabel').textContent = movie ? el('playerSceneTitle').textContent : shorts ? 'Shorts' : '';
    try {
      await command('state');
      if (epoch!==generation) return;
      const allowed = {loaded:status.loaded, primary, movie, cycle:status.loaded&&!movie, queue:movie&&!el('playerQueueToggle').hidden};
      panel.querySelectorAll('[data-requires]').forEach(b=>{
        b.disabled = !!b.dataset.requires && !allowed[b.dataset.requires];
        if(b.dataset.requires==='cycle') b.hidden = movie;
      });
      if(status.loaded) window.syncSceneEnhancement?.(-1);
      el('playerAudioTrackSelect').disabled = true;
      el('playerVideoTrackSelect').disabled = true;
      el('playerSoftwareDecodeRetryBtn').disabled = !movie;
      for (const id of ['playerFitSelect','playerZoomSlider','playerCropFocus','playerSpeedSelect','playerSnapshotBtn'])
        el(id).disabled = !primary;
      for (const item of pages.get('Subtitle').page.querySelectorAll('input,select,button:not([data-requires])')) item.disabled=!movie;
      info.hidden = !movie; chapters.hidden = !movie;
      top.setAttribute('aria-pressed',String(status.top)); aspect.value=status.aspect; crop.value=status.crop;
      deint.value=status.deinterlace; puzzle.value=[4,5].includes(status.layout)?status.layout:0;
      if (primary) {
        const zoom = 2 ** status.zoom;
        el('playerZoomSlider').value = zoom;
        el('playerZoomValue').textContent = zoom.toFixed(2)+'×';
        const focus = el('playerCropFocus');
        focus.querySelector('[data-custom]')?.remove();
        const position = (50-status.panX/2)+'% '+(50-status.panY/2)+'%';
        if (![...focus.options].some(o=>o.value===position)) {
          const custom = new Option('Custom pan',position);
          custom.dataset.custom = 'true'; focus.add(custom);
        }
        focus.value = position;
      }
      nav.querySelector('[aria-pressed=true]')?.focus({preventScroll:true});
      if (movie) void inspectScene();
      if (target != null && status.loaded) await effects(target);
      window.pmcSyncVideoGeometry?.();
    } catch(error) { feedback.textContent = error.message; }
  }
  window.sceneHubRestoreSettingsTab=async name=>{
    if(!authenticated())return;
    if(panel.hidden)await open();
    if(!authenticated()||panel.hidden)return;
    if(pages.has(name))select(name);
    else if(/^effects-[012]$/.test(name))await effects(Number(name.slice(-1)));
  };
  window.sceneHubPlayerSettings = (action,tab) => {
    if (!authenticated()) return;
    onAction?.();
    if (action==='back') {void open(); return;}
    if (action==='effects') {void open(tab);return;}
    if (action==='toggle' && !panel.hidden) close(); else void open();
  };
  el('openSceneHubSettings').addEventListener('click',()=>open());
  el('playerToolsBtn').addEventListener('click',()=>window.sceneHubPlayerSettings('toggle'));
  el('playerToolsClose').addEventListener('click',close);
  document.addEventListener('keydown',e=>{if(e.key==='Escape' && !panel.hidden){e.preventDefault(); e.stopImmediatePropagation(); close();}},true);
  new MutationObserver(()=>{if(!el('authOverlay').hidden && !panel.hidden)close();}).observe(el('authOverlay'),{attributes:true,attributeFilter:['hidden']});
  new MutationObserver(()=>{if(!el('actorModal').hidden && !panel.hidden)close();}).observe(el('actorModal'),{attributes:true,attributeFilter:['hidden']});
  new MutationObserver(()=>{if(!panel.hidden && !panel.classList.contains('outside-player') && !movieOpen())close();scheduleGeometry();}).observe(el('playerOverlay'),{attributes:true,attributeFilter:['hidden']});
  new MutationObserver(()=>{if(panel.hidden && !surface.hidden){surface.hidden=true; scheduleGeometry();}}).observe(panel,{attributes:true,attributeFilter:['hidden']});
  for(const [anchor,global] of [[nav,false],[el('liveEnhancementStatus'),false],[el('openSceneHubSettings'),true]]){
    const row=document.createElement('div'), msg=document.createElement('small');
    row.style.cssText='display:flex;gap:8px;flex-wrap:wrap;padding:10px;align-items:center;flex-shrink:0';
    msg.setAttribute('role','status');
    for(const [label,key] of [['Save for future videos','saveDefaults'],['Reset to original','resetDefaults'],...(global?[['Reset app settings…','resetApp']]:[])]){
      const b=document.createElement('button');b.type='button';b.textContent=label;
      b.className=key==='saveDefaults'?'primary-btn':'secondary-btn';
      b.onclick=async()=>{
        row.inert=true;
        try{
          if(await window.managePlaybackDefaults(key)){
            msg.textContent=key==='saveDefaults'?'Saved':'Original defaults restored';
            if(key==='resetDefaults'&&!panel.hidden) await open();
            setTimeout(()=>msg.textContent='',3000);
          }
        }catch(e){msg.textContent=e.message}finally{row.inert=false}
      };
      row.append(b);
    }
    if(anchor===nav)window.addMovieActions?.(row);row.append(msg);anchor.after(row);
  }
  select('Playback');
};
