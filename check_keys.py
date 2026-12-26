"""Build the parser and keyboard handler under test with in-memory I/O only."""
from pathlib import Path
import os,sys,subprocess as sp,tempfile
src=Path(sys.argv[1]).absolute()
s=src.read_text(encoding='utf8')
ab='#include "face.h"' in s
stub=r'''
#include <cstdint>
#include <cstdio>
#include <vector>
#include <cstring>
#include <cassert>
#include "keys.h"
struct Pt{int x,y;};
std::vector<Pt> keys;
struct Hardware{struct Keys{std::vector<Pt>& keyList(){return keys;}} Keyboard;} M5Cardputer;
struct Port{
 int n=0,last=-1;
 int read(){return -1;}
 int available(){return 0;}
 void println(const char* s){assert(!strcmp(s,"KEY V")||!strcmp(s,"KEY SEND"));last=!strcmp(s,"KEY SEND")?99:0;n++;}
 int oks=0,acks=0;
 void printf(const char*,int,unsigned){acks++;}
 void printf(const char* s,int v){if(s[0]=='O'){oks++;return;}last=v;n++;}
}port;
struct Preferences{
 int writes=0,theme=-1;
 int putUChar(const char* name,int k){assert(!strcmp("theme",name));theme=k;writes++;return 1;}
};
'''
if ab:stub+=s[s.index('#include "face.h"'):s.index('void paint(')]
else:stub+=s[s.index('constexpr int W'):s.index('void label(')]
stub+=r'''
unsigned t=60;
void press(int x,int y){
  keys.clear();keyboard(t);keyboard(t+20);keys.push_back({x,y});
  keyboard(t+30);keyboard(t+55);keyboard(t+110);keyboard(t+150);t+=180;
}
void holdUp(){
  keys.clear();keyboard(t);keyboard(t+20);keys.push_back({11,2});
  keyboard(t+30);keyboard(t+55);keyboard(t+570);keyboard(t+630);t+=670;
}
int main(){
  online=true;mode='I';
  press(12,3);
  #ifdef PANEL_TEST
  assert(port.n==0&&face::panel::target==2);
  press(10,3);
  assert(face::panel::target==1);
  press(11,3);
  #ifdef RING_TEST
  assert(face::panel::target==1 && face::panel::orbit::step==1);
  puts("Right: tokens; Left: rings; Down: 7-day focus, same page");
  #else
  assert(face::panel::target==0);
  puts("Right: quota; Left: tokens; Down: home");
  #endif
  #else
  assert(port.n==0);
  puts("Right: no usage panel; Left: no usage panel");
  #endif
  holdUp();press(12,3);press(11,3);
  printf("hold up, right, down: forwarded=%d ",port.n);
'''
if ab:
    stub+=r'''
  canSave=true; saveTheme(t+400);
  assert(!face::ui.menu && port.n==0 && store.writes==1 && store.theme==1);
  face::Controller reboot; reboot.init(store.theme);assert(reboot.saved==1);
  puts("theme=B; mock reboot=B");
  holdUp();press(10,3);press(2,1);press(2,0);press(11,2); // cancel
  assert(!face::ui.menu&&face::ui.saved==1&&port.n==0);
  online=false;
  holdUp();press(10,3);press(11,3);saveTheme(t+500);
  assert(port.n==0&&store.writes==2&&store.theme==0);
  online=true;mode='R';holdUp();assert(!face::ui.menu);mode='I';
  int voice=0;
  for(int y=0;y<4;y++)for(int x=0;x<14;x++){
    if(face::arrow(x,y))continue;
    linked=t;int n=port.n;press(x,y);assert(port.n==n+1);
    if(x==13&&y==2)puts(port.last==99?"Enter -> KEY SEND":"Enter -> KEY V");
    if(!port.last)voice++;
    else if(port.last==99)assert(x==13&&y==2);
    else assert(y==0&&port.last==x);
  }
  #ifdef SEND_TEST
  assert(voice==41&&port.n==52);
  #else
  assert(voice==42&&port.n==52);
  #endif
  printf("PASS: %d voice keys, 10 slots, 4 arrows, no held repeat\n",voice);
  face::ui.init(0);
  #ifdef PANEL_TEST
  static uint8_t pool[7*face::panel::CAP];
  face::panel::init(pool);
  while(fgets(line,sizeof(line),stdin)){
    pos=strcspn(line,"\r\n");line[pos]=0;packet(t);
  }
  assert(port.acks==6);
  for(int j=1;j<=6;j++)assert(face::panel::tags[j]==unsigned(j));
  #ifdef RING_TEST
  assert(face::panel::orbit::step==1);
  press(11,2);keys.clear();keyboard(t);keyboard(t+20);t+=40;
  assert(!face::ui.menu&&face::panel::orbit::step==0);
  for(int j=0;j<12;j++)press(11,3);
  for(int j=0;j<70;j++,t+=20)face::draw(t,'I',2,5,"09:41",0,0);
  assert(face::panel::orbit::wheel.x==0 && face::panel::orbit::fill[2].x==.5f);
  puts("PASS: short up reversed; 12 quick detents wrapped and settled; context=50%");
  #endif
  mode='A';linked=t;
  press(13,2);assert(port.oks==0);
  for(int j=0;j<60;j++,t+=20)face::draw(t,'A',2,5,"09:41",0,0);
  linked=t;
  press(3,2);assert(port.oks==0);
  press(13,2);press(13,2);assert(port.oks==1&&port.n==52);
  puts("PASS: 6 panel ACKs; premature OK / other key / OK / repeated OK -> 0 / 0 / 1 / 0 events");
  mode='I';
  for(char m: {'R','S','W','I'}){
    mode=m;audio=m=='I';linked=t;
    press(13,2);assert(port.last!=99||port.n==52);
  }
  audio=false;mode='I';linked=t-3100;
  press(13,2);
  #ifdef SEND_TEST
  assert(port.n==52);
  puts("PASS: no send in recording, transcription, working, USB audio, stale connection or approval");
  #endif
  #endif
  face::ui.key(face::UP,t);face::ui.key(face::RIGHT,t);
  float maxX=0;int reversal=0;
  for(int i=0;i<45;i++){
    face::draw(t+20*i,'I',2,5,"09:41",0,0);
    if(face::ui.choice.x>maxX)maxX=face::ui.choice.x;
    if(maxX>1.01f&&face::ui.choice.x<maxX-.01f)reversal++;
  }
  assert(maxX>1.01f&&maxX<1.15f&&reversal&&face::ui.choice.x==1);
  printf("spring overshoot=%.1f%%, settled=%.2f\n",(maxX-1)*100,face::ui.choice.x);
'''
else:stub+='assert(port.n==3 && port.last==0);puts("voice; no theme settings");'
stub+='return 0;}\n'
gcc=Path.home()/'.platformio/packages/toolchain-gccmingw32/bin/g++.exe'
env=os.environ.copy();env['PATH']=str(gcc.parent)+os.pathsep+env['PATH']
with tempfile.TemporaryDirectory(dir='.') as tmp:
    exe=str(Path(tmp)/'test.exe')
    if 'panelPacket' in s:
        stub='#define PANEL_TEST\n'+stub
    rings='crownHeld' in s
    if rings:stub='#define RING_TEST\n'+stub
    if 'KEY SEND' in s:stub='#define SEND_TEST\n'+stub
    headers='src'
    sp.run([str(gcc),'-std=c++11','-I'+headers,'-O2','-x','c++','-','-o',exe],input=stub.encode(),env=env,check=True)
    from screens import page,encode,ring_packet
    packets=bytearray()
    for j in range(1,7):
        v={'request':'是否允许读取项目目录？','total':12345,'last':500,'window':1000}
        raw=ring_packet(v,0) if rings and j==1 else encode(page(v,0,j))
        for i in range(0,len(raw),1024):
            packets.extend(f'U {j} 0 {j:x} {i} {int(i+1024>=len(raw))} {raw[i:i+1024].hex()}\n'.encode())
    sp.run([exe],env=env,input=bytes(packets),check=True,timeout=8)
