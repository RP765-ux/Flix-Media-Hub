const FX2=(()=>{
const names=['trA','trB','weights','fx','style','extra'];
const preset=(name,options={})=>({format:'SceneHub-2',name,seconds:.75,kind:'transition',edgeMode:'mirror',easing:'ease-in-out',...options});
const frames=(field,...values)=>values.map((v,i)=>({offset:i/(values.length-1),[field]:v}));
const presets=[
 preset('Outwards Zoom + Bounce',{transformA:frames('scale',1,.69,.53),transformB:[{offset:0,scale:1.85,easing:'overshoot'},{offset:1,scale:1}],shaderEffects:{radialBlur:.8}}),
 preset('Spin & Twist',{transformA:frames('rotate',0,145),transformB:frames('rotate',-145,0),shaderEffects:{twist:1.3,radialBlur:.4}}),
 preset('Elastic Push',{transformA:frames('translateX',0,-1.08,-1),transformB:frames('translateX',1,-.08,0),shaderEffects:{push:1,directionalBlur:.6}}),
 preset('3D Card Flip',{edgeMode:'black',transformA:[{offset:0,perspective:0,opacity:1},{offset:.49,perspective:88,opacity:1},{offset:.5,opacity:0}],transformB:[{offset:.49,opacity:0},{offset:.5,perspective:-88,opacity:1},{offset:1,perspective:0}]}),
 preset('RGB Glitch',{shaderEffects:{rgbSplit:1,directionalBlur:.12}}),
 preset('Film Burn',{kind:'overlay',shaderEffects:{blendMode:'add',glow:1,brightnessFlash:.36}}),
 preset('Light Leak',{kind:'overlay',shaderEffects:{blendMode:'screen',glow:.9}}),
 preset('Polaroid · Mixkit 797',{kind:'slideshow_layout',seconds:1.3,layout:{boardMode:'collage',backdrop:'radial-gradient(ellipse at center,#fffef0,#f5ed68 78%)',cardStyle:{border:3,bottomChin:6,dropShadow:true,caption:['actor','filename']},cameraPath:[1,2.08,1.84,1.9,2.1,2.19,2.32,2.71,2.29,2.5].map((zoom,card)=>({card,zoom,overview:!card}))}}),
 preset('Gallery grid',{kind:'slideshow_layout',layout:{boardMode:'grid',backdrop:'#182030',cardStyle:{caption:['actor','date']}}})
];
function validate(t){
 function check(ok,label){if(!ok)throw Error('Invalid or unsupported '+label)}
 function fields(o,allowed){check(o&&typeof o==='object'&&!Array.isArray(o),'object');for(const k of Object.keys(o))check(allowed.split(' ').includes(k),k)}
 function num(v,l,h){check(Number.isFinite(v)&&v>=l&&v<=h,'number ('+l+' to '+h+')')}
 function easing(e){
  if(['linear','overshoot','ease-in-out'].includes(e))return;
  check(typeof e==='string'&&/^cubic-bezier\([-+.\d, ]+\)$/.test(e),'easing');
  const v=e.slice(13,-1).split(',');check(v.length===4&&v.every(x=>x.trim()),'curve');
  v.forEach((x,i)=>num(+x,i%2?-4:0,i%2?4:1));
 }
 fields(t,'format name kind seconds transformA transformB edgeMode easing shaderEffects layout frames mask');
 check(t.format==='SceneHub-2'&&typeof t.name==='string'&&t.name.trim()&&t.name.length<=40,'name or format');
 check(['transition','overlay','slideshow_layout'].includes(t.kind),'kind');num(t.seconds,.1,2);
 check(new TextEncoder().encode(JSON.stringify({...t,mask:undefined})).length<5000,'preset size');
 if(t.easing!==undefined)easing(t.easing);
 if(t.edgeMode!==undefined)check(['clamp','mirror','black'].includes(t.edgeMode),'edge mode');
 if(t.frames!==undefined)check([24,48,60].includes(t.frames),'frames');
 for(const keys of [t.transformA,t.transformB]){
  if(keys===undefined)continue;
  check(Array.isArray(keys)&&keys.length&&keys.length<=32,'keyframes');
  let last=-1;
  for(const key of keys){
   fields(key,'offset scale translateX translateY rotate perspective opacity easing');num(key.offset,0,1);
   check(key.offset>last,'offset order');last=key.offset;
   if(key.easing!==undefined)easing(key.easing);
   for(const [field,l,h] of [['scale',.02,16],['translateX',-4,4],['translateY',-4,4],['rotate',-1440,1440],['perspective',-90,90],['opacity',0,1]])if(field in key)num(key[field],l,h);
  }
 }
 if(t.shaderEffects!==undefined){
  fields(t.shaderEffects,'radialBlur directionalBlur rgbSplit brightnessFlash glow blendMode twist push');
  for(const [k,v] of Object.entries(t.shaderEffects))if(k==='blendMode')check(['screen','add','luma'].includes(v),'blend mode');else num(v,0,k==='twist'?6.28:1);
 }
 if(t.kind==='slideshow_layout'){
  const l=t.layout;fields(l,'boardMode backdrop cameraPath cardStyle');
  check(!t.mask&&!t.transformA&&!t.transformB&&!t.shaderEffects,'layout effects');
  check(['grid','collage','single'].includes(l.boardMode),'board');
  if(l.backdrop)check(typeof l.backdrop==='string'&&/^[a-z0-9#%,.() -]+$/i.test(l.backdrop)&&!/(url|image|var)\s*\(/i.test(l.backdrop)&&CSS.supports('background',l.backdrop),'backdrop');
  if(l.cameraPath){
   check(Array.isArray(l.cameraPath)&&l.cameraPath.length<=32,'camera path');
   for(const k of l.cameraPath){
    fields(k,'card zoom panX panY tilt overview');if('card'in k){num(k.card,0,31);check(Number.isInteger(k.card),'card')}
    for(const [n,a,b] of [['zoom',.25,8],['panX',-2,2],['panY',-2,2],['tilt',-180,180]])if(n in k)num(k[n],a,b);
    if('overview'in k)check(typeof k.overview==='boolean','overview');
   }
  }
  const c=l.cardStyle||{};fields(c,'border bottomChin dropShadow caption');
  for(const k of ['border','bottomChin'])if(k in c)num(c[k],0,24);
  if('dropShadow'in c)check(typeof c.dropShadow==='boolean','shadow');
  if(c.caption)check(Array.isArray(c.caption)&&c.caption.every(k=>['actor','filename','date'].includes(k)),'caption');
 }else check(!t.layout,'layout');
 return t;
}
function renderer(){
 const canvas=document.createElement('canvas'),gl=canvas.getContext('webgl2',{alpha:false,antialias:false,depth:false});
 if(!gl)throw Error('GPU unavailable');
 const prog=gl.createProgram();
 function shader(type,src){
  const h=gl.createShader(type);gl.shaderSource(h,'#version 300 es\nprecision highp float;\n'+src);gl.compileShader(h);
  if(!gl.getShaderParameter(h,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(h));gl.attachShader(prog,h);gl.deleteShader(h);
 }
 shader(gl.VERTEX_SHADER,'out vec2 uv;void main(){vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));uv=vec2(p.x,1.-p.y);gl_Position=vec4(p*2.-1.,0.,1.);}');
 shader(gl.FRAGMENT_SHADER,'in vec2 uv;out vec4 col;uniform vec4 params,'+names.join(',')+';uniform vec2 aspect;uniform sampler2D deckA,deckB,maskSource;\n'+sharedShader+'\nvoid main(){col=vec4(composite(uv),1.);}');
 gl.linkProgram(prog);if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));gl.useProgram(prog);
 const loc=k=>gl.getUniformLocation(prog,k),locations=names.map(loc),params=loc('params');
 ['deckA','deckB','maskSource'].forEach((name,i)=>{
  gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
  for(const k of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,k,gl.LINEAR);
  for(const k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE);
  gl.uniform1i(loc(name),i);
 });
 let raf;
 canvas.style='position:absolute;inset:0;width:100%;height:100%;pointer-events:none';
 return {
 close(){cancelAnimationFrame(raf);gl.getExtension('WEBGL_lose_context')?.loseContext()},
 cancel(){cancelAnimationFrame(raf);canvas.remove()},
 run(frame,previous,p,mask,ms){
  cancelAnimationFrame(raf);
  const images=[previous.querySelector('img'),frame.querySelector('img')];
  const cw=Math.max(1,frame.clientWidth),ch=Math.max(1,frame.clientHeight);
  const factor=Math.min(devicePixelRatio||1,3840/Math.max(cw,ch));
  canvas.width=Math.max(1,Math.round(cw*factor));canvas.height=Math.max(1,Math.round(ch*factor));
  gl.viewport(0,0,canvas.width,canvas.height);
  images.forEach((img,i)=>{
   const nw=Math.max(1,img.naturalWidth),nh=Math.max(1,img.naturalHeight);
   let source=img,ratio=Math.min(1,3840/Math.max(nw,nh));
   if(ratio<1){source=document.createElement('canvas');source.width=Math.max(1,Math.round(nw*ratio));source.height=Math.max(1,Math.round(nh*ratio));source.getContext('2d').drawImage(img,0,0,source.width,source.height)}
   gl.activeTexture(gl.TEXTURE0+i);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,source);
  });
  gl.uniform2fv(loc('aspect'),images.map(i=>Math.max(1,i.naturalWidth)/Math.max(1,i.naturalHeight)));
  gl.activeTexture(gl.TEXTURE2);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);
  const rgb=p?.kind==='overlay',count=p?.frames||24,size=36864*(rgb?3:1),fmt=rgb?gl.RGB:gl.RED;
  const validMask=mask&&mask.byteLength>=count*size?mask:null;
  gl.texImage2D(gl.TEXTURE_2D,0,rgb?gl.RGB8:gl.R8,256,144,0,fmt,gl.UNSIGNED_BYTE,null);
  frame.append(canvas);let start,last=-1;
  function draw(now){
   if(!frame.isConnected)return;
   start??=now;const t=Math.max(0,(now-start)/ms);
   if(t>=1||gl.isContextLost()){canvas.remove();previous?.remove();return}
   const idx=Math.min(count-1,Math.floor(t*count));
   if(validMask&&idx!==last){last=idx;gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,256,144,fmt,gl.UNSIGNED_BYTE,validMask.subarray(idx*size,(idx+1)*size))}
   gl.uniform4f(params,0,t,12,canvas.width/canvas.height);
   evaluate(p,t).forEach((a,i)=>gl.uniform4fv(locations[i],a));
   gl.drawArrays(gl.TRIANGLES,0,3);raf=requestAnimationFrame(draw);
  }
  draw(performance.now());frame.dataset.engine='gpu';
 }};
}
return {preset,presets,validate,evaluate,renderer};
})();