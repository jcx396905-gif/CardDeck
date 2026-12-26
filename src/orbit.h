#pragma once
// In face::panel. Three independent readings, one continuous crown position.
// Animation lives on the board. The host only sends new targets and text.
namespace orbit {
static Spring fill[3],wheel,size,anchor,pop;
static int step=0;
static float goal[3]={-1,-1,-1};
static bool fresh=false;
static const Color start[2][3]={{0xf909,0x87c0,0x07f8},{0xe0c9,0x4d60,0x05df}};
static const Color finish[2][3]={{0xf956,0xdfe0,0x04ff},{0xf81a,0x9e80,0x029e}};
static const Color accent[2][3]={{0xf9eb,0xafc0,0x06ff},{0xd84a,0x3420,0x0419}};
inline int wrap(int q){return (q%3+3)%3;}
inline float relative(float x){
  while(x>1.5f)x-=3;
  while(x< -1.5f)x+=3;
  return x;
}
void turn(int d){
  step+=d;
  if(absF(step-wheel.x)>1.75f)wheel.x=step-1.75f*d;
  pop.snap(1);
}
void readGoals(const uint8_t* in){
  for(int i=0;i<3;i++){
    unsigned n=(in[i*2]<<8)|in[i*2+1];
    goal[i]=n>1000?-1.f:n*.001f;
    if(goal[i]<0)fill[i].snap(0);
  }
  fresh=true;
}
void reset(){
  fresh=false;
  for(int i=0;i<3;i++){fill[i].snap(0);goal[i]=-1;}
}
void update(float dt,int page){
  wheel.advance(step,dt,22,.71f);
  if(wheel.x==step){step=wrap(step);wheel.snap(step);}
  pop.advance(0,dt,25,.62f);
  for(int i=0;i<3;i++)fill[i].advance(clamp(goal[i]),dt,9+i*1.5f,.92f);
  size.advance(page==1?1.f:0.f,dt,19,.76f);
  anchor.advance(page>=1&&page<=5&&fresh?1.f:0.f,dt,21,.9f);
}
// Clockwise turns from twelve o'clock. Max error < 0.1 display pixel at r=52.
inline float angle(float x,float y){
  float a=absF(x),b=absF(y);
  float z=a>b?b/a:a/b;
  float t=(.125f+(.03893f+.01055f*z)*(1-z))*z;
  if(a>b)t=.25f-t;
  if(y>0)t=.5f-t;
  return x<0?1-t:t;
}
void drawAt(int cx,int cy,float scale,int b,float opacity=1,bool sample=false){
  if(opacity<=.001f||scale<.08f)return;
  int rad=roundI(56*scale)+1;
  float width[3],r[3],ex[3],ey[3],amount[3],focus[3];
  Color tracks[3];
  for(int i=0;i<3;i++){
    float v=clamp(1-absF(relative(i-wheel.x)));
    focus[i]=v;
    r[i]=(48.5f-13.5f*i)*scale;
    width[i]=(5.25f+v*(.9f+.7f*pop.x))*scale;
    amount[i]=sample?.79f-.19f*i:clamp(fill[i].x);
    ex[i]=-wave(amount[i])*r[i];ey[i]=wave(amount[i]+.25f)*r[i];
    tracks[i]=mix(b?white:black,accent[b][i],goal[i]<0?25:int((b?43:49)+v*17));
  }
  float inv=1/(13.5f*scale);
  for(int y=-rad;y<rad;y++){
    float dy=y+.5f;
    for(int x=-rad;x<rad;x++){
      float dx=x+.5f,dd=dx*dx+dy*dy;
      if(dd>rad*rad||dd<196*scale*scale)continue;
      float dist=__builtin_sqrtf(dd);
      int i=roundI((r[0]-dist)*inv);
      if(unsigned(i)>2)continue;
      float w=width[i]+.5f,cov=clamp(w-absF(dist-r[i]));
      if(!cov)continue;
      Color c=tracks[i];
      if(amount[i]>.00001f){
        float a=angle(dx,dy),u=a/amount[i],lit=1;
        if(a>amount[i]){
          float x2=dx-ex[i],y2=dy-ey[i],y0=dy+r[i];
          float ds=dx*dx+y0*y0,de=x2*x2+y2*y2;
          u=ds<de?0:1;
          lit=clamp(w-__builtin_sqrtf(ds<de?ds:de));
        }
        if(lit>0){
          Color ink=mix(start[b][i],finish[b][i],int(255*clamp(u)));
          c=mix(c,ink,int(lit*(202+53*focus[i])));
        }
      }
      dot(cx+x,cy+y,c,int(255*cov*opacity));
    }
  }
}
void swatch(int x,int y,int b,float w){
  drawAt(x,y,.335f+.047f*w,b,1,true);
}
void paint(int top){
  if(!fresh)return;
  float f=clamp(size.x);
  float z=(.202f+.798f*size.x)*(1-.04f*pop.x);
  drawAt(roundI(16+45*f),roundI(15+52*f)+top-yOffset,z,ui.saved,clamp(anchor.x));
}
// Atlas: three 108x96 text tiles plus an 81x16 status label = 240x135.
void atlas(const uint8_t* src,int count,int b,const Color* colors,const char* clock){
  int at=0;
  for(int i=6;i<count;i++){
    int byte=src[i],n=1+(byte>>4);
    if(n==16)n+=src[++i];
    if(!(byte&15)){at+=n;continue;}
    while(n>0){
      bool header=at>=31104;
      int local=header?at-31104:at%10368;
      int width=header?81:108;
      int x=local%width,y=local/width;
      int len=n<width-x?n:width-x;
      if(header)span(124+x,9+y,len,colors[byte&15]);
      else{
        float delta=relative(at/10368-wheel.x);
        int yy=29+y+roundI(96*delta);
        if(yy>=29&&yy<125){
          float alpha=clamp(1-absF(delta)*1.06f);
          int idx=byte&15;
          Color ink=idx>=8&&idx<=10?accent[b][idx-8]:colors[idx];
          span(124+x+roundI(9*absF(delta)),yy,len,mix(colors[0],ink,int(255*alpha)));
        }
      }
      n-=len;at+=len;
    }
  }
  digits(clock,210,17,colors[7],.354f,true);
  for(int i=0;i<3;i++){
    float a=clamp(1-absF(relative(i-wheel.x)));
    int h=4+roundI(8*a);
    box(232,70+17*(i-1)-h/2,4,h,2,mix(colors[2],accent[b][i],int(255*a)));
  }
}
}
