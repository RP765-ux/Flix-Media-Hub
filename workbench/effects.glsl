vec3 lookup(vec2 u,bool b){
 if(style.y<.5)u=1.-abs(mod(u,2.)-1.);
 else if(style.y>1.5&&any(greaterThan(abs(u-.5),vec2(.5))))return vec3(0);
 u=clamp(u,0.,1.);
 return b?texture(deckB,u).rgb:texture(deckA,u).rgb;
}
vec3 layer(vec2 uv,bool b,vec4 tr,float tilt){
 float r=params.w,src=b?aspect.y:aspect.x;
 vec2 q=(uv-.5-tr.yz)*vec2(r,1.)/max(.02,tr.x);
 float angle=radians(tr.w)+extra.x*max(0.,1.-length(q));
 q=mat2(cos(angle),-sin(angle),sin(angle),cos(angle))*q;
 float z=radians(tilt);
 q.x/=max(.02,abs(cos(z)));
 q/=max(.12,1.+q.x*sin(z)*.55);
 q*=vec2(1./min(src,r),max(1.,src/r));
 // Preserve source letterboxing at rest. Extend transformed edges within the picture.
 if(any(greaterThan(abs((uv-.5)*max(vec2(r/src,src/r),vec2(1))),vec2(.5))))return vec3(0);
 vec2 u=q+.5, blur=q*fx.x*.12+vec2(.06*fx.y,0.);
 vec3 c=lookup(u,b);
 if(dot(blur,blur)>0.0000001){
   for(int i=1;i<=4;i++){vec2 d=blur*(float(i)/4.);c+=lookup(u+d,b)+lookup(u-d,b);}
   c/=9.;
 }
 if(fx.z>0.){
   vec2 d=vec2(fx.z*.036*sin(floor(uv.y*29.)+params.y*38.),0.);
   c.r=lookup(u+d,b).r;c.b=lookup(u-d,b).b;
 }
 return c;
}
vec3 composite(vec2 u){
 bool b=params.x>.5;
 vec3 a=layer(u,b,trA,weights.x),c=layer(u,!b,trB,weights.z);
 vec3 m=texture(maskSource,u).rgb;
 vec2 w=clamp(weights.yw,0.,1.);
 if(style.w==1.)w*=vec2(1.-m.r,m.r);
 if(extra.z>.5){float side=smoothstep(-.004,.004,u.x-trB.y);w=vec2(1.-side,side);}
 vec3 base=a*w.x+c*w.y;
 vec3 light=style.w==2.?m:vec3(0.);
 float d=u.x-extra.y+.16*sin(u.y*5.+extra.y*4.);
 light+=fx.w*vec3(1.,.88,.62)+style.x*vec3(1.,.50,.16)*exp(-8.*d*d);
 if(style.z==1.)base=1.-(1.-base)*(1.-light);
 else base+=light;
 return clamp(base,0.,1.);
}