#pragma once
// Included in namespace face. Pages are run-length encoded 4-bit color indices.
// Decode directly to the existing framebuffer; do not allocate a second framebuffer.
namespace panel {
constexpr int CAP=10240;
static uint8_t* data[7]={};
static uint8_t* staging=nullptr;
static int length[7]={};
static uint32_t tags[7]={};
static int theme=-1,target=1,prior=1,direction=1,visible=1;
static uint32_t last=0,shownAt=0;
static Spring motion;
static bool ready=false;
#include "orbit.h"
static const Color pal[2][16]={{0x0,0x18c3,0x31a7,0x528b,0x7bd0,0x9cd4,0xc639,0xffff,0x6776,0x45ff,0xfda7,0xfb0b,0xa4bf,0x1247,0x11a8,0x3148},{0xffff,0xf79e,0xe73d,0xc65a,0x9cf5,0x634f,0x424a,0x1082,0x3df,0x52f,0xd340,0xe9e7,0x72bb,0xdf5f,0xdfbd,0xef3f}};
void init(uint8_t* memory){
  if(!memory)return;
  staging=memory;
  for(int i=1;i<=6;i++)data[i]=memory+CAP*i;
  ready=true;motion.snap(1);
  orbit::size.snap(1);
}
void clear(){
  for(int i=1;i<=6;i++){length[i]=0;tags[i]=0;}
  shownAt=0;
  orbit::reset();
}
void navigate(int code){
  if(code==LEFT)target=(target+5)%6;
  if(code==RIGHT)target=(target+1)%6;
  if(code==UP||code==DOWN){
    if(target==1)orbit::turn(code==UP?-1:1);
    target=1;
  }
}
void render(int p,uint32_t t,char state,int slot,int total,const char* clock,int seconds,float volume,const uint8_t* error){
  if(!p||!ready||theme!=ui.saved||!length[p]){
    home(t,state,slot,total,clock,seconds,volume,error);return;
  }
  auto &colors=pal[theme];int at=0;
  if(p==1){
    background(colors[0]);
    orbit::atlas(data[1],length[1],theme,colors,clock);
    return;
  }
  for(int i=0;i<length[p];i++){
    int byte=data[p][i],n=1+(byte>>4);
    if(n==16)n+=data[p][++i];
    int y=at/240,x=at-240*y;
    while(n>0){
      int a=n<240-x?n:240-x;
      span(x,y,a,colors[byte&15]);x=0;y++;at+=a;n-=a;
    }
  }
}
bool valid(int count,int page){
  int area=0;
  for(int i=page==1?6:0;i<count;i++){
    int n=1+(staging[i]>>4);
    if(n==16){if(++i>=count)return false;n+=staging[i];}
    area+=n;
    if(area>32400)return false;
  }
  return area==32400;
}
void show(uint32_t t,char state,int slot,int total,const char* clock,int seconds,float volume,const uint8_t* error){
  int wanted=state=='A'?(tags[6]?6:0):(state=='X'||state=='R'||state=='F'||state=='D'||state=='S'?0:target);
  if(wanted!=visible){
    prior=motion.x>.45f?visible:prior;
    direction=(wanted>prior?1:-1);
    if(wanted==0&&prior==5)direction=1;
    if(wanted==5&&prior==0)direction=-1;
    visible=wanted;
    motion.snap(prior==visible?1:0);
  }
  float dt=last?clamp((t-last)*.001f,0,.055f):.02f;
  orbit::update(dt,wanted);
  motion.advance(1,dt,22,.67f);
  last=t;
  int top=yOffset;
  int shift=roundI(240*clamp(motion.x));
  if(shift<240){
    xOffset=-direction*shift;
    render(prior,t,state,slot,total,clock,seconds,volume,error);yOffset=top;
  }
  xOffset=direction*(240-shift);
  render(visible,t,state,slot,total,clock,seconds,volume,error);
  xOffset=0;yOffset=top;
  if(ready&&theme==ui.saved&&state!='A'&&state!='R')orbit::paint(top);
  if(visible==6&&shift==240&&!ui.menu&&ui.slide.x==0){if(!shownAt)shownAt=t;}else shownAt=0;
}
}
