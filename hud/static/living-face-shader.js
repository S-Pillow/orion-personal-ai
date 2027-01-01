"use strict";

// Orion's head, drawn by ray marching a signed distance field. No model file,
// image or library is involved. See docs/design/living-orion/README.md.
//
// head space: x right, y up, z toward the viewer; the head is about 2 units tall.
// face()  brow, nose, mouth, cheeks and jaw
// gap()   the opening in the helm: wide at the eyes, cheek guards below
// helm()  the helm, its center ridge and the neck
// eyes()  the same eye outline, glow and bright slit as the glass orb (K scales
//         the orb's 320 unit artwork onto the head)
export const FACE_VERTEX_SHADER =
  "attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}";

export const FACE_FRAGMENT_SHADER = `
precision highp float;
uniform vec2 uRes;uniform vec2 uFrame;uniform mat3 uRot;uniform vec2 uGaze,uOpen,uBrow;uniform float uLow,uFrown,uMouth,uSmile,uGlow,uTime,uPupil;
const float K=168.;const float EY=.07;
float smin(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float smax(float a,float b,float k){return -smin(-a,-b,k);}
float ell(vec3 p,vec3 r){float a=length(p/r),b=length(p/(r*r));return a*(a-1.)/b;}
float cap(vec3 p,vec3 a,vec3 b,float ra,float rb){vec3 q=p-a,d=b-a;float h=clamp(dot(q,d)/dot(d,d),0.,1.);return length(q-d*h)-mix(ra,rb,h);}
float face(vec3 p){
 vec3 q=vec3(sqrt(p.x*p.x+.0004),p.yz);float br=mix(uBrow.x,uBrow.y,smoothstep(-.12,.12,p.x));
 float d=ell(p-vec3(0,.20,-.08),vec3(.55,.70,.72));
 vec3 j=p-vec3(0,-.27-uMouth*.03,.03);j.x/=mix(1.,.84,smoothstep(.0,-.75,p.y));
 d=smin(d,ell(j,vec3(.49,.63,.60))*.9,.30);
 d=smin(d,ell(p-vec3(0,-.77-uMouth*.06,.37),vec3(.17,.11,.14)),.24);
 d=smin(d,ell(q-vec3(.29,-.15+uSmile*.035,.43),vec3(.15,.10,.15)),.24);
 d=smax(d,-ell(q-vec3(.262,EY-.01,.765),vec3(.215,.115,.17)),.15);
 d=smin(d,cap(q,vec3(.05,.190+br*.045-uFrown*.05,.630),vec3(.41,.225+br*.08,.475),.048,.028),.15);
 d=smin(d,cap(p,vec3(0,.20,.610),vec3(0,-.19,.745),.030,.050),.14);
 float my=-.465+q.x*q.x*(uSmile*.9-.2);
 d=smin(d,ell(q-vec3(.0,my+.030,.600),vec3(.145,.034,.06)),.08);
 d=smin(d,ell(q-vec3(.0,my-.042-uMouth*.05,.592),vec3(.11,.040,.06)),.08);
 d=smax(d,-ell(q-vec3(.0,my-uMouth*.022,.69),vec3(.145,.006+uMouth*.045,.07)),.03);
 return d;}
float gap(vec3 p){ // the opening in the helm: wide at the eyes, cheek guards below
 float x=sqrt(p.x*p.x+.0009);float w=mix(.235,.535,smoothstep(-.80,.02,p.y));
 float top=.37+.34*x-1.05*x*x;
 return max(smax((x-w)*.9,(p.y-top)*.9,.07),-p.z);}
float helm(vec3 p){
 float d=ell(p-vec3(0,.24,-.12),vec3(.70,.82,.85));
 vec3 j=p-vec3(0,-.34,-.02);j.x/=mix(1.,.80,smoothstep(.0,-.8,p.y));
 d=smin(d,ell(j,vec3(.64,.70,.70))*.9,.26);
 d=smin(d,cap(p,vec3(0,.50,.66),vec3(0,1.025,-.05),.014,.022),.06);
 d=smax(d,-gap(p),.022);
 d=smin(d,cap(p,vec3(0,-.60,-.22),vec3(0,-1.9,-.30),.34,.44),.16);
 return d;}
float head(vec3 p){return min(face(p),helm(p));}
float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
vec2 lids(float t,float o,float low){float i=1.-t;
 float u=148.*i*i*i+423.*t*i*i+426.*t*t*i+154.*t*t*t;float l=148.*i*i*i+495.*t*i*i+498.*t*t*i+154.*t*t*t;
 float m=mix(u,l,.62);return vec2(mix(m,u-2.5*max(o-1.,0.)*4.,min(o,1.)),mix(m,l,min(o,1.)*(1.-low*.55)));}
vec4 eyes(vec3 p){ // rgb light, a = inside the opening
 float sd=p.x<0.?-1.:1.;vec2 e=vec2(160.+p.x*K,153.-(p.y-EY)*K);
 float ox=sd<0.?e.x-84.:236.-e.x;float t=ox/60.;if(p.z<.2||t<-.25||t>1.25)return vec4(0);
 float o=sd<0.?uOpen.x:uOpen.y;vec2 c=lids(clamp(t,0.,1.),o,uLow);
 float dist=max(max(c.x-e.y,e.y-c.y),max(-ox,ox-60.));
 float in_=smoothstep(.5,-.5,dist)*smoothstep(.02,.12,o);
 vec2 g=vec2(160.+sd*44.+uGaze.x*13.,153.-uGaze.y*6.);vec2 v=e-g;
 float r=length(v/vec2(21.,14.));
 vec3 col=vec3(.03,.19,.28);
 col=mix(col,vec3(.31,.80,.91),smoothstep(1.,.45,r));col=mix(col,vec3(.79,.97,1.),smoothstep(.45,.10,r));
 float f=length(v/vec2(3.1*uPupil,6.6));col+=vec3(.55,.62,.6)*smoothstep(1.,.3,f);
 float edge=smoothstep(1.3,.0,abs(dist))*smoothstep(.0,.2,o+.15);
 col=col*in_*(.75+.45*uGlow)+vec3(.30,.66,.76)*edge*.55;
 col+=vec3(.1,.5,.62)*exp(-max(dist,0.)*.22)*(1.-in_)*.34*min(o,1.)*uGlow;
 return vec4(col,in_);}
void main(){
 vec2 uv=(gl_FragCoord.xy-.5*uRes)/uRes.y*uFrame.x;uv.y+=uFrame.y;
 vec3 ro=vec3(uv*.93,4.),rd=normalize(vec3(uv*.035,-1.));
 vec3 o=uRot*ro,d=uRot*rd;float t=2.4,h=1.,mn=1.,tm=2.4;
 for(int i=0;i<80;i++){h=head(o+d*t);if(h<mn){mn=h;tm=t;}if(h<.0012||t>6.)break;t+=h*.9;}
 float px=1.45*uFrame.x/uRes.y;
 if(mn>px){gl_FragColor=vec4(0);return;}t=tm;
 vec3 p=o+d*t;vec2 k=vec2(1,-1)*.0035;
 vec3 n=normalize(k.xyy*head(p+k.xyy)+k.yyx*head(p+k.yyx)+k.yxy*head(p+k.yxy)+k.xxx*head(p+k.xxx));
 vec3 w=n*uRot; // back to the viewer's space
 float ndv=clamp(w.z,0.,1.);
 float ao=clamp(head(p+n*.12)/.12,0.,1.);ao*=.5+.5*clamp(head(p+n*.28)/.28,0.,1.);
 float isH=step(helm(p),face(p));
 float cav=mix(.25,1.,smoothstep(.35,.95,ao));
 float rim=pow(1.-ndv,mix(3.6,3.,isH))*cav;float side=.22+.9*smoothstep(-.5,1.,dot(w.xy,normalize(vec2(-.75,.66))));
 float back=smoothstep(.2,1.,dot(w.xy,normalize(vec2(.8,-.5))))*.5;
 float key=pow(clamp(dot(w,normalize(vec3(-.58,.66,.48))),0.,1.),1.7);
 float fill=clamp(dot(w,normalize(vec3(.75,.05,.5))),0.,1.);
 vec3 hv=normalize(vec3(-.45,.55,1.2));float sp=pow(clamp(dot(w,hv),0.,1.),38.);
 vec3 q=vec3(abs(p.x),p.yz);float el=length((q-vec3(.262,EY-.01,.66))*vec3(1.,1.35,1.));
 float spill=exp(-el*el*16.)*.5*(uOpen.x+uOpen.y)*uGlow;
 float mouthL=exp(-pow(length((q-vec3(0,-.475,.64))*vec3(1.,3.6,1.)),2.)*60.)*uMouth;
 float lum=(key*(.40+.25*(1.-isH))+fill*.14+.03+.10*ndv*(1.-isH))*ao+rim*(side+back)*.95+spill*.38*ao+mouthL*.5;
 float fade=smoothstep(-1.42,-.86,p.y);vec3 col;
 vec3 ice=vec3(.54,.87,.94);
 {
  vec3 base=mix(vec3(.135,.255,.295),vec3(.034,.060,.076),isH);
  col=vec3(.006,.013,.018)+base*(key*1.25+fill*.34+.10+.16*ndv*(1.-isH))*ao;
  col+=ice*rim*(side+back)*.62+vec3(.45,.68,.75)*sp*mix(.07,.16,isH)*ao;
  col+=vec3(.05,.42,.55)*spill*.50*ao*(1.-isH*.6)+vec3(.2,.75,.88)*mouthL*.16;
  float gp=gap(p);col+=isH*ice*(smoothstep(.016,.004,abs(gp-.016))*.55+exp(-max(gp,0.)*26.)*.05)*step(0.,p.z)*(.55+.45*uGlow)*smoothstep(-.86,-.62,p.y);
  col+=isH*ice*smoothstep(.011,.004,abs(p.x))*step(.40,p.y)*step(-.2,p.z)*.30;
  if(isH>.5){vec2 m=vec2(atan(p.x,p.z+.3)*.9,p.y)*17.;for(int i=0;i<2;i++){vec2 g=floor(m);float s=hash(g+float(i)*9.);vec2 c=fract(m)-.5-(vec2(hash(g+3.),hash(g+7.))-.5)*.7;
   float z=mix(.05,.13,pow(s,8.));col+=mix(vec3(.55,.85,1.),vec3(1.,.95,.9),hash(g+5.))*step(.62,s)*smoothstep(z,z*.2,length(c))*(.25+.9*pow(s,10.))*(.8+.2*sin(uTime*(.4+s)+s*50.));m=m*1.7+4.3;}}
 }
 vec4 e=eyes(p);col=mix(col,vec3(0),e.a)+e.rgb;
 float a=smoothstep(px,px*.15,mn)*fade;
 col=1.-exp(-col*1.55);
 gl_FragColor=vec4(col*a,a);}
`;
