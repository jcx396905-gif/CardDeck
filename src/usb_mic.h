#pragma once
#include <USB.h>
#include <USBCDC.h>
#include "esp32-hal-tinyusb.h"
#include "device/usbd_pvt.h"
#include <atomic>

// USB Audio 1.0 microphone + Arduino CDC. EP3/4/5 are reserved for CDC.
// Host SET_INTERFACE(1) is the only way to start the PDM capture task.
USBCDC port;
namespace micusb {
constexpr uint8_t ep=0x81;
constexpr int length=99;
uint8_t streamItf;
uint16_t descriptor(uint8_t *dst,uint8_t *itf){
  uint8_t ac=*itf,as=ac+1;
  uint8_t name=tinyusb_add_string_descriptor("CardDeck Mic");
  const uint8_t bytes[]={
    8,11,ac,2,1,1,0,name,           // IAD
    9,4,ac,0,0,1,1,0,name,         // AudioControl
    9,36,1,0,1,30,0,1,as,
    12,36,2,1,1,2,0,1,0,0,0,name,  // mono microphone
    9,36,3,2,1,1,0,1,0,            // USB streaming output
    9,4,as,0,0,1,2,0,0,            // idle
    9,4,as,1,1,1,2,0,0,            // streaming
    7,36,1,2,1,1,0,
    11,36,2,1,1,2,16,1,0x80,0x3e,0, // Type I PCM, 16 kHz
    9,5,ep,5,34,0,1,0,0,           // asynchronous ISO IN, up to 17 samples/ms
    7,37,1,0,0,0,0
  };
  static_assert(sizeof(bytes)==length,"UAC length");
  memcpy(dst,bytes,length);*itf+=2;return length;
}

std::atomic<bool> streaming(false),fault(false);
std::atomic<int> volume(0);
uint8_t alt=0;
tusb_desc_endpoint_t const *endpoint;
alignas(4) int16_t tx[18],fifo[2048];
std::atomic<uint32_t> wr(0),rd(0);
bool primed=false;
void reset(uint8_t){
  streaming=false;alt=0;primed=false;endpoint=nullptr;
}
uint16_t open(uint8_t,const tusb_desc_interface_t *itf,uint16_t size){
  if(size<length-8 || itf->bInterfaceClass!=1 || itf->bInterfaceSubClass!=1)return 0;
  streamItf=itf->bInterfaceNumber+1;
  endpoint=(tusb_desc_endpoint_t const*)((const uint8_t*)itf+length-8-16);
  return length-8;
}
bool send(uint8_t rh){
  uint32_t r=rd.load(),available=wr.load()-r;
  if(available>=480)primed=true;
  int count=16;
  if(primed && available>=16){
    count=available>800?17:available<320?15:16;
    for(int i=0;i<count;i++)tx[i]=fifo[(r+i)&2047];
    rd.store(r+count);
  }else{
    primed=false;memset(tx,0,sizeof(tx));
  }
  return usbd_edpt_xfer(rh,ep,(uint8_t*)tx,count*2);
}
bool control(uint8_t rh,uint8_t stage,tusb_control_request_t const *req){
  if(stage!=CONTROL_STAGE_SETUP)return true;
  if(req->bmRequestType_bit.type!=TUSB_REQ_TYPE_STANDARD ||
     req->bmRequestType_bit.recipient!=TUSB_REQ_RCPT_INTERFACE)return false;
  static uint8_t zero=0;
  bool isStream=req->wIndex==streamItf;
  if(req->bRequest==TUSB_REQ_GET_INTERFACE)return tud_control_xfer(rh,req,isStream?&alt:&zero,1);
  if(req->bRequest!=TUSB_REQ_SET_INTERFACE || req->wValue>(isStream?1:0))return false;
  if(isStream && req->wValue!=alt){
    if(alt){streaming=false;alt=0;usbd_edpt_close(rh,ep);}
    else{
      if(!endpoint || !usbd_edpt_open(rh,endpoint))return false;
      rd.store(wr.load());primed=false;
      alt=1;streaming=true;
      if(!send(rh)){streaming=false;alt=0;usbd_edpt_close(rh,ep);return false;}
    }
  }
  return tud_control_status(rh,req);
}
bool done(uint8_t rh,uint8_t address,xfer_result_t,uint32_t){
  return address==ep && (!alt || send(rh));
}
void capture(void*){
  static int16_t buf[2][160];
  auto &mic=M5Cardputer.Mic;
  for(;;){
    if(!streaming || tud_suspended()){vTaskDelay(10);continue;}
    bool ok=mic.begin() && mic.record(buf[0],160,16000) && mic.record(buf[1],160,16000);
    int i=0;
    while(ok && streaming && !tud_suspended()){
      if(mic.isRecording()>=2){vTaskDelay(1);continue;}
      uint32_t w=wr.load();
      if(w-rd.load()<=2048-160){
        int peak=0;
        for(int j=0;j<160;j++){
          int v=buf[i][j];peak=std::max(peak,abs(v));fifo[(w+j)&2047]=v;
        }
        volume=std::max(peak,volume.load()*9/10);
        wr.store(w+160);
      }
      ok=mic.record(buf[i],160,16000);i^=1;
    }
    fault=!ok;mic.end();volume=0;
    vTaskDelay(ok?1:250);
  }
}
void begin(){
  port.setRxBufferSize(12288);port.begin(115200);port.enableReboot(false);port.setTxTimeoutMs(10);
  USB.PID(0x0002);
  USB.productName("CardDeck Mic");USB.manufacturerName("CardDeck");
  char serial[24];snprintf(serial,sizeof(serial),"CDK%012llX",ESP.getEfuseMac());
  USB.serialNumber(serial);
  tinyusb_enable_interface(USB_INTERFACE_CUSTOM,length,descriptor);
  if(!USB.begin() || xTaskCreatePinnedToCore(capture,"pdm",4096,nullptr,4,nullptr,1)!=pdPASS)fault=true;
}
}
extern "C" usbd_class_driver_t const* usbd_app_driver_get_cb(uint8_t *count){
  static usbd_class_driver_t const driver={
#if CFG_TUSB_DEBUG >= CFG_TUD_LOG_LEVEL
    "Mic",
#endif
    [](){micusb::reset(0);},micusb::reset,micusb::open,micusb::control,micusb::done,nullptr
  };
  *count=1;return &driver;
}
