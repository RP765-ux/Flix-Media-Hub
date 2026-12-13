const sharedShader="vec3 lookup(vec2 u,bool b){\n if(style.y<.5)u=1.-abs(mod(u,2.)-1.);\n else if(style.y>1.5&&any(greaterThan(abs(u-.5),vec2(.5))))return vec3(0);\n u=clamp(u,0.,1.);\n return b?texture(deckB,u).rgb:texture(deckA,u).rgb;\n}\nvec3 layer(vec2 uv,bool b,vec4 tr,float tilt){\n float r=params.w,src=b?aspect.y:aspect.x;\n vec2 q=(uv-.5-tr.yz)*vec2(r,1.)/max(.02,tr.x);\n float angle=radians(tr.w)+extra.x*max(0.,1.-length(q));\n q=mat2(cos(angle),-sin(angle),sin(angle),cos(angle))*q;\n float z=radians(tilt);\n q.x/=max(.02,abs(cos(z)));\n q/=max(.12,1.+q.x*sin(z)*.55);\n q*=vec2(1./min(src,r),max(1.,src/r));\n // Preserve source letterboxing at rest. Extend transformed edges within the picture.\n if(any(greaterThan(abs((uv-.5)*max(vec2(r/src,src/r),vec2(1))),vec2(.5))))return vec3(0);\n vec2 u=q+.5, blur=q*fx.x*.12+vec2(.06*fx.y,0.);\n vec3 c=lookup(u,b);\n if(dot(blur,blur)>0.0000001){\n   for(int i=1;i<=4;i++){vec2 d=blur*(float(i)/4.);c+=lookup(u+d,b)+lookup(u-d,b);}\n   c/=9.;\n }\n if(fx.z>0.){\n   vec2 d=vec2(fx.z*.036*sin(floor(uv.y*29.)+params.y*38.),0.);\n   c.r=lookup(u+d,b).r;c.b=lookup(u-d,b).b;\n }\n return c;\n}\nvec3 composite(vec2 u){\n bool b=params.x>.5;\n vec3 a=layer(u,b,trA,weights.x),c=layer(u,!b,trB,weights.z);\n vec3 m=texture(maskSource,u).rgb;\n vec2 w=clamp(weights.yw,0.,1.);\n if(style.w==1.)w*=vec2(1.-m.r,m.r);\n if(extra.z>.5){float side=smoothstep(-.004,.004,u.x-trB.y);w=vec2(1.-side,side);}\n vec3 base=a*w.x+c*w.y;\n vec3 light=style.w==2.?m:vec3(0.);\n float d=u.x-extra.y+.16*sin(u.y*5.+extra.y*4.);\n light+=fx.w*vec3(1.,.88,.62)+style.x*vec3(1.,.50,.16)*exp(-8.*d*d);\n if(style.z==1.)base=1.-(1.-base)*(1.-light);\n else base+=light;\n return clamp(base,0.,1.);\n}";
function ease(t,name){
 if(!name||name==='linear')return t;
 if(name==='overshoot')return 1+(t-1)*(t-1)*(2.70158*(t-1)+1.70158);
 var a=name==='ease-in-out'?[.42,0,.58,1]:name.slice(13,-1).split(',').map(Number);
 function coord(u,x,y){return 3*u*(1-u)*((1-u)*x+u*y)+u*u*u}
 var l=0,h=1,u=t;
 for(var i=0;i<14;i++){if(coord(u,a[0],a[2])<t)l=u;else h=u;u=(h+l)/2}
 return coord(u,a[1],a[3]);
}
function sample(keys,t,e,defaults){
 var out=defaults.slice(),fields=['scale','translateX','translateY','rotate','perspective','opacity'];
 if(!keys||!keys.length)return out;
 for(var k=0;k<6;k++){
  var a=null,b=null,field=fields[k];
  for(var j=0;j<keys.length;j++){
   var v=keys[j];if(v[field]===undefined)continue;
   if(v.offset<=t)a=v;else{b=v;break}
  }
  if(a&&b)out[k]=a[field]+(b[field]-a[field])*ease((t-a.offset)/(b.offset-a.offset),a.easing||e);
  else if(a||b)out[k]=(a||b)[field];
 }
 return out;
}
function evaluate(p,t){
 p=p||{};
 var e=p.easing||'linear',f=Math.max(0,Math.min(1,ease(t,e)));
 var reveal=p.matte&&p.kind!=="overlay";
 var a=sample(p.transformA,t,e,[1,0,0,0,0,reveal?1:1-f]),b=sample(p.transformB,t,e,[1,0,0,0,0,reveal?1:f]);
 var s=p.shaderEffects||{},pulse=Math.sin(t*Math.PI);
 return [a.slice(0,4),b.slice(0,4),[a[4],a[5],b[4],b[5]],
 [(s.radialBlur||0)*pulse,(s.directionalBlur||0)*pulse,(s.rgbSplit||0)*pulse,(s.brightnessFlash||0)*pulse],
 [(s.glow||0)*pulse,p.edgeMode==='black'?2:p.edgeMode==='clamp'?1:0,s.blendMode==='add'?2:s.blendMode==='screen'?1:0,p.matte?(p.kind==='overlay'?2:1):0],
 [(s.twist||0)*pulse,f,s.push||0,0]];
}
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