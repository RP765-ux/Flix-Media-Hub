#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 color;
layout(std140,binding=0) uniform Params { mat4 qt_Matrix; float qt_Opacity; vec4 params; vec2 aspect; float showcase; float captionTop; vec4 trA; vec4 trB; vec4 weights; vec4 fx; vec4 style; vec4 extra; };
layout(binding=1) uniform sampler2D deckA;
layout(binding=2) uniform sampler2D deckB;
layout(binding=3) uniform sampler2D maskSource;
vec3 frame(vec2 uv,bool b){
 float r=params.w/(b?aspect.y:aspect.x);
 uv=(uv-.5)*max(vec2(r,1./r),vec2(1))+.5;
 if(any(greaterThan(abs(uv-.5),vec2(.5))))return vec3(0);
 return b?texture(deckB,uv).rgb:texture(deckA,uv).rgb;
}
#include "effects.glsl"
void main(){
 vec2 u=qt_TexCoord0,v=u;
 bool b=params.x>.5;
 float f=smoothstep(0.,1.,params.y),w=f,p=4.*f*(1.-f);
 int k=int(params.z);
 if(showcase>0.5){
   float ratio=params.w/aspect.x;
   vec2 uv=(u-.5)*max(vec2(ratio,1./ratio),vec2(1))+.5;
   if(any(greaterThan(abs(uv-.5),vec2(.5)))){color=vec4(0);return;}
   float title=(1.-smoothstep(.38,.47,u.x))*smoothstep(captionTop-.05,captionTop,u.y);
   float alpha=showcase>1.5 && captionTop<.999 ? 1.-.58*title : 1.;
   color=qt_Opacity*alpha*vec4(texture(deckA,uv).rgb,1);return;
 }
 if(f==0.){color=qt_Opacity*vec4(frame(u,b),1);return;}
 if(k==12){color=qt_Opacity*vec4(composite(u),1);return;}
 if(k==3||k==5){float t=k==3?f:smoothstep(.17,.83,f);u.x+=t;v.x=u.x-1.;w=step(1.,u.x);}
 if(k==4)w=smoothstep(-.015,.015,f*1.04-.02-u.x);
 if(k==6){u=.5+(u-.5)/(1.+f);v=.5+(v-.5)/(2.-f);}
 if(k==8||k==9){u.x+=.045*p*sin((k==8?floor(u.y*32.)*149.:u.y*22.)+f*34.);v.x=2.*v.x-u.x;}
 if(k==10)w=smoothstep(-.02,.02,f*.76-.025-length(u-.5));
 if(k==11)w=texture(maskSource,u).r;
 vec3 c=mix(frame(u,b),frame(v,!b),w);
 if(k==2)c*=abs(1.-2.*f);
 if(k==7)c=mix(c,vec3(1,.92,.81),.7*p*p);
 color=qt_Opacity*vec4(c,1);
}