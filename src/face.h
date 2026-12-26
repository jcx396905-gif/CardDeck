#pragma once
#include <stdint.h>
#include "art.h"

// Shared 240 x 135 software renderer: ESP32, WebAssembly preview and host tests.
namespace face {
using Color=uint16_t;
using art::Glyph;
constexpr Color black=0, white=0xffff, blue=0x03ff, red=0xfa27, gold=0xfd62, grey=0x6b6e;
alignas(4) static Color fb[240*135];
static int yOffset,xOffset;
inline int roundI(float n){return int(n+(n>=0?.5f:-.5f));}
inline float absF(float n){return n<0?-n:n;}
inline float clamp(float a,float lo=0,float hi=1){return a<lo?lo:a>hi?hi:a;}
inline float wave(float x){ // cycle in turns
  x-=int(x); if(x<0)x+=1; x=x*2-1;
  float q=4*x*(1-absF(x));return q*(.775f+.225f*absF(q));
}
inline Color mix(Color a,Color b,int alpha){
  if(alpha>=254)return b;
  unsigned t=(alpha+4)>>3;
  return ((((a&0xf81f)*(32-t)+(b&0xf81f)*t)>>5)&0xf81f)|
         ((((a&0x07e0)*(32-t)+(b&0x07e0)*t)>>5)&0x07e0);
}
inline void dot(int x,int y,Color c,int alpha=255){
  y+=yOffset;x+=xOffset;
  if(unsigned(x)>=240||unsigned(y)>=135||alpha<=0)return;
  auto &d=fb[y*240+x];d=alpha>=254?c:mix(d,c,alpha);
}
inline void span(int x,int y,int w,Color c){
  y+=yOffset;x+=xOffset;
  if(unsigned(y)>=135)return;
  if(x<0){w+=x;x=0;}
  if(w>240-x)w=240-x;
  if(w<=0)return;
  Color* ptr=fb+240*y+x;
  for(int i=0;i<w;i++)ptr[i]=c;
}
inline void box(int x,int y,int w,int h,int r,Color c){
  if(r>w/2)r=w/2;if(r>h/2)r=h/2;
  for(int j=0;j<h;j++){
    int edge=j<h-1-j?j:h-1-j;
    if(edge>=r){span(x,y+j,w,c);continue;}
    float d=r-edge-.5f;
    float inset=r-__builtin_sqrtf(float(r*r)-d*d);
    int k=int(inset);
    span(x+k+1,y+j,w-2*k-2,c);
    int a=int((k+1-inset)*255);
    dot(x+k,y+j,c,a);dot(x+w-1-k,y+j,c,a);
  }
}
inline void disc(int x,int y,int r,Color c){box(x-r,y-r,2*r,2*r,r,c);}
inline void background(Color c){
  for(int j=0;j<135;j++)span(0,j,240,c);
}
// Bilinear alpha sampling keeps glyph edges stable as controls spring to size.
void glyph(const Glyph &g,int x,int y,Color c,float scale=1,int opacity=255){
  int w=roundI(g.w*scale),h=roundI(g.h*scale);
  if(w<1||h<1||opacity<1)return;
  int stepX=(g.w<<8)/w,stepY=(g.h<<8)/h;
  x-=w/2;y-=h/2;
  for(int j=0;j<h;j++){
    if(unsigned(y+j+yOffset)>=135)continue;
    int v=j*stepY+stepY/2-128;
    if(v<0)v=0;
    int iy=v>>8,fy=v&255;
    const uint8_t* row=g.a+iy*g.w;
    const uint8_t* row2=row+(iy==g.h-1?0:g.w);
    for(int i=0;i<w;i++){
      int u=i*stepX+stepX/2-128;if(u<0)u=0;
      int ix=u>>8,fx=u&255,k=ix==g.w-1?ix:ix+1;
      int a=row[ix]*(256-fx)+row[k]*fx;
      int b=row2[ix]*(256-fx)+row2[k]*fx;
      int cov=(a*(256-fy)+b*fy)>>16;
      if(cov)dot(x+i,y+j,c,(cov*(opacity+1))>>8);
    }
  }
}
struct Spring{
  float x=0,v=0;
  void snap(float to){x=to;v=0;}
  void advance(float to,float dt,float k=25,float damping=.66f){
    while(dt>0){
      float h=dt>.006f?.006f:dt;
      v+=((to-x)*k*k-2*damping*k*v)*h;
      x+=v*h;dt-=h;
    }
    if(absF(x-to)<.0006f&&absF(v)<.008f)snap(to);
  }
};
enum Key {UP=11,DOWN,LEFT,RIGHT};
inline int arrow(int x,int y){
  return y==2&&x==11?UP:y==3?(x==10?LEFT:x==11?DOWN:x==12?RIGHT:0):0;
}
struct Controller{
  bool menu=false;
  int saved=0,selected=0;
  uint32_t touched=0;
  Spring slide,choice,tap,appear,page,tick;
  uint32_t prev=0,slotAt=0;
  char prior=0;
  int lastSlot=0,lastSec=-1;
  float bands[9]={};
  void init(int which){
    saved=selected=which==1;choice.snap(saved);appear.snap(1);
  }
  void close(){menu=false;selected=saved;}
  // Return true only on a real commit. Repeated presses never queue animations.
  bool key(int code,uint32_t now){
    touched=now;
    if(!menu){
      if(code==UP){menu=true;selected=saved;choice.snap(saved);}
      return false;
    }
    if(code==UP){close();return false;}
    if(code==DOWN){
      bool changed=saved!=selected;
      saved=selected;close();appear.snap(.72f);
      return changed;
    }
    if(code==LEFT||code==RIGHT){
      selected=code==RIGHT;
      tap.snap(1);
    }
    return false;
  }
  void update(uint32_t t,char state,int slot,int seconds){
    float dt=prev?clamp((t-prev)*.001f,0,.055f):.02f;prev=t;
    if(menu&&(t-touched>=15000||state=='R'||state=='F'||state=='A'))close();
    slide.advance(menu?1:0,dt,22,.63f);
    choice.advance(selected,dt,25,.62f);
    tap.advance(0,dt,27,.56f);
    if(prior!=state){appear.snap(.57f);prior=state;}
    appear.advance(1,dt,24,.55f);
    if(slot!=lastSlot){
      if(lastSlot&&slot)slotAt=t;
      else page.snap(slot);
      lastSlot=slot;
    }
    page.advance(slot,dt,25,.62f);
    if(seconds!=lastSec){tick.snap(1);lastSec=seconds;}
    tick.advance(0,dt,30,.72f);
  }
};
static Controller ui;
void digits(const char* s,int x,int y,Color c,float scale,bool center=false,bool bounce=false){
  int width=0;
  for(int i=0;s[i];i++)width+=roundI((s[i]==':'?11:24)*scale);
  if(center)x-=width/2;
  for(int i=0;s[i];i++){
    int k=s[i]==':'?10:s[i]=='-'?11:s[i]-'0';
    int adv=roundI((k==10?11:24)*scale);
    if(unsigned(k)<12)glyph(art::digits[k],x+adv/2,y+(!s[i+1]&&bounce?roundI(4*ui.tick.x):0),c,scale);
    x+=adv;
  }
}
void number(char* s,int h,int m,bool shortH){
  if(!shortH||h>=10)*s++='0'+h/10%10;
  *s++='0'+h%10;*s++=':';*s++='0'+m/10%10;*s++='0'+m%10;*s=0;
}
const Glyph& caption(char state){
  switch(state){
    case 'R':return art::rec;case 'A':return art::review;case 'W':return art::work;
    case 'L':return art::local;case 'S':return art::wait;case 'X':return art::offline;
    case 'E':return art::err;case 'F':return art::fault;case 'D':return art::disk;
    default:return art::idle;
  }
}
void equalizer(int cx,int cy,int n,Color color,float gain,float scale,uint32_t t){
  float phase=(t%10000)*.001f;
  for(int i=0;i<n;i++){
    float q=absF(wave(i*.189f+phase*1.3f)*wave(phase*.7f-i*.043f));
    float f=1-absF(float(i-n/2))/(n*.62f);
    float goal=gain*(.1f+.9f*q)*f;
    ui.bands[i]+=(goal-ui.bands[i])*(goal>ui.bands[i]?.6f:.23f);
    int h=roundI((2+ui.bands[i]*(n==9?21:15))*scale);
    int x=cx+roundI((i-n/2)*(n==9?6:5)*scale);
    box(x-2,cy-h,n==9?4:3,h*2+1,2,color);
  }
}
void icon(int x,int y,char state,Color c,float scale,float volume,uint32_t now,bool light){
  if(state=='R'){equalizer(x,y,light?7:9,c,volume,scale,now);return;}
  if(state=='S'||state=='W'){
    for(int j=0;j<3;j++)disc(x+j*10-10,y+roundI(4*wave((now%1000)*.001f-j*.16f)),3,c);
    return;
  }
  bool warn=state=='E'||state=='D'||state=='F';
  auto& g=state=='A'?art::bell:state=='X'?art::usb:warn?art::warn:art::mic;
  glyph(g,x,y,c,scale*(light?.79f:.98f));
}
namespace panel { namespace orbit { void swatch(int,int,int,float); } }
void settings(){
  background(0x1082);
  // Keep the background edge-to-edge while the content overshoots and settles.
  yOffset-=roundI(90*clamp(ui.slide.x-1));
  glyph(art::title,120,16,white);
  // A single spring drives the selection ring and both card lifts.
  int centers[]={64,176};
  float f=ui.choice.x;
  int rx=64+roundI(f*112);
  int bump=roundI(2*ui.tap.x);
  box(rx-53-bump,32-bump,106+2*bump,64+2*bump,13,0x253f);
  box(rx-50-bump,35-bump,100+2*bump,58+2*bump,11,0x1082);
  for(int i=0;i<2;i++){
    float weight=i?f:1-f;
    int x=centers[i],y=64+roundI((1-weight)*3);
    int w=roundI(43+4*weight),h=roundI(24+2*weight);
    box(x-w,y-h,w*2,h*2,9,i?white:black);
    panel::orbit::swatch(x,y,i,weight);
    glyph(i?art::light:art::dark,x,106,mix(0x8410,white,int(255*clamp(weight))));
    if(i==ui.saved)glyph(art::tick,x+14,106,0x459f,.25f);
  }
  for(int i=0;i<2;i++){
    int x=64+i*112;
    glyph(i?art::save:art::cancel,x+7,123,0xce59);
    for(int j=0;j<=4;j++){
      int yy=123+(i?2-j:j-2);
      dot(x-14-j,yy,0xce59);dot(x-14+j,yy,0xce59);
      dot(x-14-j,yy+1,0xce59);dot(x-14+j,yy+1,0xce59);
    }
  }
}
// Compact bridge supplies a 216x44 centered bitmap for actionable errors.
void hint(const uint8_t *bits,int x,int y,Color c){
  for(int j=0;j<44;j++)for(int i=0;i<216;i++){
    int p=j*216+i,a=(bits[p>>2]>>(6-2*(p&3)))&3;
    if(a)dot(x+i,y+j,c,a*85);
  }
}
void home(uint32_t now,char state,int slot,int total,const char *clock,int seconds,float volume,const uint8_t *error){
  bool rec=state=='R',light=ui.saved,offline=state=='X';
  bool warning=state=='A'||state=='E'||state=='F'||state=='D';
  Color ac=rec?red:warning?(light?0xec00:gold):offline?0x8410:light?blue:white;
  float z=ui.appear.x;
  int rise=roundI(13*(1-z));
  char buf[6];number(buf,seconds/60,seconds%60,false);
  bool showSlot=slot>0&&ui.slotAt&&now-ui.slotAt<850&&!rec&&!warning;
  background(light?white:black);
  yOffset+=roundI(90*clamp(-ui.slide.x));
  const Glyph& word=caption(state);
  if(!light){
    icon(120,44+rise,state,ac,z,volume,now,false);
    if(rec)digits(buf,120,85,white,.52f,true,true);
    else if(state=='E'&&error)hint(error,12,62,white);
    else glyph(word,120,85+rise,white);
    for(int i=1;i<=total;i++)disc(120+10*i-5*(total+1),115,2,0x4a69);
    if(slot&&total)disc(120+roundI(10*ui.page.x)-5*(total+1),115,3,ac);
  }else{
    int r=roundI(30*z);
    disc(191,66,r,ac);
    icon(191,66,state,white,z,volume,now,true);
    const char* value=rec?buf:clock;
    if(!rec&&value[0]=='0')value++;
    digits(value,16,56+rise,0x10a2,1,false,rec);
    if(state=='E'&&error)hint(error,12,81,grey);
    else if(showSlot){
      glyph(art::slot,34,96,grey,.86f);
      char n[2]={char('0'+slot%10),0};digits(n,56,96,blue,.45f);
    }else glyph(word,19+roundI(word.w*.43f),96+rise,grey,.86f);
  }
}
#include "dashboard.h"
inline void draw(uint32_t t,char mode,int slot,int total,const char* clock,int seconds,float volume,const uint8_t* error=nullptr){
  ui.update(t,mode,slot,seconds);
  int d=roundI(135*clamp(ui.slide.x));
  if(d<135){yOffset=-d;panel::show(t,mode,slot,total,clock,seconds,volume,error);}
  if(d>0){yOffset=135-d;settings();}
  yOffset=0;
}
}

