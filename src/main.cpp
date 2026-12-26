#include <M5Cardputer.h>
#include "usb_mic.h"
#include "keys.h"

#include <Preferences.h>
#include "face.h"

Preferences store;
bool canSave=false;
uint32_t diskError=0;
int pending=-1;
uint32_t commitAt=0;
constexpr int W=216,H=44,N=W*H/4;
uint8_t pixels[N],tmp[N];
char line[N*2+64],mode='X',clockText[6]="--:--";
int pos=0,slot=0,total=0;
float level=0;
bool online=false,audio=false;
uint32_t linked=0,changed=0,voiceAt=0,lastKey=0;
int hexDigit(char c){
  if(c>='0' && c<='9')return c-'0';
  return c>='a' && c<='f'?c-'a'+10:-1;
}
void panelPacket(uint32_t t){
  using namespace face::panel;
  static int at=0,page=0;
  static unsigned tag=0;
  int p,b,start,end,off=0;unsigned id;
  if(!ready||sscanf(line,"U %d %d %x %d %d %n",&p,&b,&id,&start,&end,&off)!=5
     ||p<1||p>6||!id||b!=face::ui.saved||start<0||start>=CAP||
     off<=0||off>=pos||((pos-off)&1)||start+(pos-off)/2>CAP)return;
  if(start==0){at=0;page=p;tag=id;}
  if(at!=start||page!=p||tag!=id)return;
  for(int i=off;i<pos;i+=2){
    int a=hexDigit(line[i]),v=hexDigit(line[i+1]);
    if(a<0||v<0){at=-1;return;}
    staging[at++]=(a<<4)|v;
  }
  if(end&&valid(at,p)){
    if(theme!=b){clear();theme=b;}
    auto old=data[p];data[p]=staging;staging=old;
    length[p]=at;tags[p]=id;at=0;
    if(p==1)orbit::readGoals(data[p]);
    if(p==6)shownAt=0;
    port.printf("ACK %d %x\n",p,id);
  }
}
void packet(uint32_t t){
  if(line[0]=='U'){panelPacket(t);return;}
  if(!strcmp(line,"Z")){face::panel::clear();return;}
  if(!strcmp(line,"CLEAR")){face::panel::length[6]=0;face::panel::tags[6]=0;face::panel::shownAt=0;return;}
  if(!strcmp(line,"PING")){linked=t;return;}
  char m,tm[6]={};
  int s,k,off=0;
  if(sscanf(line,"D %c %d %d %5[0-9:] %n",&m,&s,&k,tm,&off)!=4 ||
     !strchr("IRLAWSE",m) || s<0 || k>10 || s>k || pos-off!=2*N)return;
  for(int i=0;i<N;++i){
    int a=hexDigit(line[off+2*i]),b=hexDigit(line[off+2*i+1]);
    if(a<0||b<0)return;
    tmp[i]=(a<<4)|b;
  }
  if(m!=mode || s!=slot || memcmp(tmp,pixels,N))changed=t;
  if(m=='R' && mode!='R' && !audio)voiceAt=t;
  memcpy(pixels,tmp,N);memcpy(clockText,tm,6);
  mode=m;slot=s;total=k;online=true;linked=t;
}
void receive(uint32_t t){
  while(port.available()){
    int c=port.read();
    if(c=='\n'){
      line[pos]=0;packet(t);pos=0;
    }else if(c!='\r' && pos<int(sizeof(line))-1)line[pos++]=char(c);
  }
  if(online && t-linked>4300){
    online=false;mode='X';slot=total=0;
    face::panel::clear();

  }
}
void keyboard(uint32_t t){
  static int prev=-1,stable=-3;
  static bool crownHeld=false;
  static uint32_t edge=0;
  static bool ready=false;
  auto &keys=M5Cardputer.Keyboard.keyList();
  int k=keys.empty()?-1:-2;
  if(keys.size()==1){
    auto p=keys[0];int dir=face::arrow(p.x,p.y);
    k=dir?dir:mapKey(p.x,p.y);
  }
  bool blocked=audio||mode=='R'||mode=='A'||mode=='S';
  if(blocked||k==-2)crownHeld=false;
  if(k!=prev){prev=k;edge=t;return;}
  if(crownHeld&&k==face::UP&&t-edge>=520){
    crownHeld=false;
    face::ui.key(face::UP,t);return;
  }
  if(t-edge<18 || stable==k)return;
  stable=k;
  if(k==-1){
    if(crownHeld)face::panel::navigate(face::UP);
    crownHeld=false;ready=true;return;
  }
  if(k!=face::UP)crownHeld=false;
  bool fire=ready && k>=0;
  ready=false;
  if(!fire)return;
  if(k>=face::UP){
    if(blocked)return;
    if(!face::ui.menu){
      if(k==face::UP)crownHeld=true;
      else face::panel::navigate(k);
      return;
    }
    if(face::ui.key(k,t)){pending=face::ui.saved;commitAt=t;}
    return;
  }
  if(face::ui.menu || !online)return;
  if(mode=='A'){
    using namespace face::panel;
    if(!audio&&keys[0].x==13&&keys[0].y==2&&visible==6&&tags[6]&&shownAt&&t-shownAt>=550&&t-linked<3000){
      port.printf("OK %x\n",unsigned(tags[6]));shownAt=0;tags[6]=0;length[6]=0;
    }
    return;
  }
  lastKey=t;
  // Enter belongs to the current request above OR the composer, never both.
  if(keys[0].x==13&&keys[0].y==2){
    if(!audio && mode!='R' && mode!='S' && mode!='W' && t-linked<3000)
      port.println("KEY SEND");
    return;
  }
  if(!k)port.println("KEY V");
  else port.printf("KEY %d\n",k);
}
void saveTheme(uint32_t t){
  if(pending<0||t-commitAt<360||audio||mode=='R')return;
  if(!canSave||store.putUChar("theme",pending)!=1)diskError=t;
  else diskError=0;
  pending=-1;
}
void paint(uint32_t t){
  bool live=micusb::streaming && !tud_suspended();
  if(live && !audio && mode!='R')voiceAt=t;
  audio=live;
  level=fminf(1,micusb::volume.load()/9500.f);
  char state=micusb::fault?'F':audio?'R':diskError&&t-diskError<2500?'D':mode;
  face::draw(t,state,slot,total,online?clockText:"--:--",(t-voiceAt)/1000,level,pixels);
  M5Cardputer.Display.pushImage(0,0,240,135,face::fb);
}
void setup(){
  auto cfg=M5.config();
  cfg.fallback_board=m5::board_t::board_M5Cardputer;cfg.serial_baudrate=0;cfg.internal_spk=false;
  M5Cardputer.begin(cfg,true);
  micusb::begin();
  // K132: M5GFX already applies the ST7789V2 mounting offset (one quarter turn).
  M5Cardputer.Display.setRotation(0);
  M5Cardputer.Display.setBrightness(130);
  M5Cardputer.Display.setSwapBytes(true);
  canSave=store.begin("deck-ui",false);
  face::ui.init(canSave?store.getUChar("theme",0):0);
  face::panel::init((uint8_t*)malloc(7*face::panel::CAP));
}
void loop(){
  static uint32_t frame=0,hello=0;
  uint32_t t=millis();
  receive(t);
  M5Cardputer.update();keyboard(t);
  if(port && t-hello>=900){
    hello=t;port.println("CARDDECK/RINGS");
    port.printf("RINGS %d %d %d\n",face::ui.saved,face::panel::target,int(face::panel::ready));
    if(!online)port.printf("DISPLAY %dx%d ROT=%d\n", M5Cardputer.Display.width(),
                           M5Cardputer.Display.height(), M5Cardputer.Display.getRotation());
  }
  bool moving=online || face::ui.menu || face::ui.slide.x!=0 || micusb::streaming || audio || face::ui.appear.x!=1;
  if(t-frame>=(moving?20:80)){frame=t;paint(t);}
  saveTheme(t);
  delay(1);
}

