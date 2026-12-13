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