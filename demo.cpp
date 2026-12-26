#include "src/face.h"
using namespace face;
static unsigned char pool[7*panel::CAP];
extern "C" {
void init(int b){ui.init(b);panel::init(pool);panel::theme=b;}
unsigned char *buffer(){return panel::staging;}
int loadPage(int page,int n){
  using namespace panel;
  if(n<=0||n>CAP||page<1||page>6||!valid(n,page))return 0;
  auto tmp=data[page];data[page]=staging;staging=tmp;
  length[page]=n;tags[page]=page;
  theme=ui.saved;
  if(page==1)orbit::readGoals(data[1]);
  return 1;
}
int press(int k,unsigned t){
  if(ui.menu || k==99)return ui.key(k==99?int(UP):k,t);
  panel::navigate(k);return 0;
}
int saved(){return ui.saved;}
int menu(){return ui.menu;}
int tab(){return panel::target;}
int focus(){return panel::orbit::wrap(panel::orbit::step);}
unsigned short* render(unsigned t,int m,int slot,int sec,int peak,int actionable){
  panel::tags[6]=actionable?6:0;
  draw(t,char(m),slot,5,"09:41",sec,peak*.001f);
  return fb;
}
}
