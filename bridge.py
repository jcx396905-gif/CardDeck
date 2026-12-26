"""CardDeck / Windows. Native dictation first. No global hotkeys, no auto-send."""
from __future__ import annotations
import argparse, ctypes as C, re, time
from pathlib import Path
from functools import lru_cache
from dataclasses import dataclass, field
import serial
from comtypes import COMError
from panel import Panels,ONCE
from serial.tools import list_ports
import uiautomation as ui
from uiautomation.uiautomation import _AutomationClient
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent
def has_model():
    return all((ROOT/'model'/n).is_file() for n in ('model.int8.onnx','tokens.txt'))
START={'听写','开始听写','Dictate','Start dictation'}
STOP={'停止听写','结束听写','Stop dictation','Stop dictating'}
WAIT={'正在完成听写','正在启动听写；点击可取消','Finishing dictation'}
SEND=frozenset({'发送','发送消息','发送提示','发送提示词','发送提示语','发送请求','Send','Send message','Send prompt','Send Message','Send Prompt'})
APPROVE={'批准','允许一次','批准一次','批准访问请求','是，继续','是，继续执行','Allow once','Approve','Approve once','Yes, proceed'}
ATTENTION={'需要你操作','此任务需要你处理','等待批准','需要权限','等待审批','Awaiting approval','Needs your attention'}
def clean(title):
    if re.search(r'密码|口令|token|secret|api[_ -]?key|password|https?://|\d+\.\d+\.\d+\.\d+',title,re.I):
        return '私密会话'
    return ' '.join(title.split())[:70] or 'Codex'

@lru_cache(32)
def bitmap(title,hint):
    im=Image.new('L',(216,44))
    d=ImageDraw.Draw(im)
    for text,y,size,f in ([(title,12,19,'msyhbd.ttc'),(hint,35,13,'msyh.ttc')] if hint else [(title,21,23,'msyhbd.ttc')]):
        font=ImageFont.truetype('C:/Windows/Fonts/'+f,size)
        text=text[:70]
        if font.getlength(text)>215:
            while text and font.getlength(text+'…')>215:text=text[:-1]
            text+='…'
        d.text((0 if hint else 108,y),text,font=font,anchor='lm' if hint else 'mm',fill=255)
    a=im.tobytes()
    return bytes((a[i]&192)|((a[i+1]&192)>>2)|((a[i+2]&192)>>4)|(a[i+3]>>6)
                 for i in range(0,len(a),4))

def screen(mode,title,hint,slot,count):
    payload=bitmap(clean(title),hint).hex()
    return f'D {mode} {slot} {count} {time.strftime("%H:%M")} {payload}\n'.encode()

def app_window():
    w=ui.GetForegroundControl()
    if w and w.ClassName=='Chrome_WidgetWin_1':
        k=C.windll.kernel32
        k.OpenProcess.restype=C.c_void_p
        h=C.c_void_p(k.OpenProcess(0x1000,0,w.ProcessId))
        if h:
            try:
                path=C.create_unicode_buffer(2048)
                size=C.c_uint(len(path))
                if k.QueryFullProcessImageNameW(h,0,path,C.byref(size)) and Path(path.value).name.lower() in ('chatgpt.exe','codex.exe'):
                    return w
            finally:k.CloseHandle(h)
    return None

def cached(w):
    u=_AutomationClient.instance().IUIAutomation
    r=u.CreateCacheRequest()
    for p in (30005,30012,30102,30003,30022,30010):r.AddProperty(p)
    cond=u.CreatePropertyCondition(30003,50000)
    for typ in (50004,50017,50020,50013): # edit, status, text, radio
        cond=u.CreateOrCondition(cond,u.CreatePropertyCondition(30003,typ))
    es=w.Element.FindAllBuildCache(4,cond,r)
    for i in range(es.Length):yield es.GetElement(i)

def composer(c):
    for _ in range(5):
        c=c.GetParentControl()
        if not c:return False
        if 'ComposerLayoutBody' in c.ClassName:return True
    return False

def siblings(btn):
    parent=btn
    for _ in range(5):
        parent=parent.GetParentControl()
        if not parent:return []
        if parent.ControlTypeName=='ListControl':break
    else:return []
    rows=[]
    for row in parent.GetChildren():
        if row.ControlTypeName!='ListItemControl':continue
        b=row.GetFirstChildControl()
        if b and b.ControlTypeName=='GroupControl':b=b.GetFirstChildControl()
        if b and b.ControlTypeName=='ButtonControl' and 'height-token-row' in b.ClassName and b.GetPropertyValue(30031):
            rows.append(b)
    return rows

@dataclass
class State:
    hwnd:int=0
    name:str='Codex'
    active:tuple=()
    rows:list=field(default_factory=list)
    slot:int=0
    edit:object=None
    start:object=None
    stop:object=None
    waiting:bool=False
    review:bool=False
    working:bool=False
    raw:str=''
    buttons:dict=field(default_factory=dict)
    once:list=field(default_factory=list)
    send:list=field(default_factory=list)

def snapshot():
    w=app_window()
    if not w:return State()
    st=State(w.NativeWindowHandle)
    current=None
    for e in cached(w):
        name=e.CachedName or ''
        role=e.CachedControlType
        if role==50000 and 'height-token-row' in e.CachedClassName:
            if name and e.CachedIsEnabled:
                st.buttons.setdefault(name,[]).append(e)
            if 'current=page' in str(e.GetCachedPropertyValue(30102)):
                current=ui.Control.CreateControlFromElement(e)
            continue
        if e.CachedIsOffscreen:continue
        if role==50000 and name in ONCE and e.CachedIsEnabled:
            st.once.append(ui.Control.CreateControlFromElement(e))
        if (role in (50000,50013) and name in APPROVE|ONCE) or (role in (50017,50020) and name in ATTENTION):
            st.review=True
        if role==50004 or (role==50000 and name in START|STOP|WAIT|SEND|{'停止','Stop'}):
            c=ui.Control.CreateControlFromElement(e)
            if not composer(c):continue
            if role==50004:st.edit=c
            elif name in SEND and e.CachedIsEnabled:st.send.append(c)
            elif name in STOP and e.CachedIsEnabled:st.stop=c
            elif name in START and e.CachedIsEnabled:st.start=c
            elif name in WAIT:st.waiting=True
            elif name in {'停止','Stop'}:st.working=True
    if current:
        st.active=tuple(current.GetRuntimeId())
        st.name=clean(current.Name)
        st.raw=current.Name
        rows=siblings(current)
        here=next((i for i,b in enumerate(rows) if tuple(b.GetRuntimeId())==st.active),-1)
        if here>=0:
            base=(here//10)*10
            st.rows=rows[base:base+10]
            st.slot=here-base+1
    return st

def row_control(element):
    return ui.Control.CreateControlFromElement(element)

def focused(st):
    return bool(st.hwnd and C.windll.user32.GetForegroundWindow()==st.hwnd)

def invoke(st,b,allowed=None):
    if not focused(st) or not b or not b.IsEnabled:return False
    if allowed is not None:
        if b.Name not in allowed:return False
        if allowed is ONCE:
            if b.IsOffscreen or not st.review or len(st.once)!=1 or b is not st.once[0]:return False
        elif b.IsOffscreen or not composer(b):return False
    elif 'height-token-row' not in b.ClassName or b.GetParentControl().ControlTypeName not in ('GroupControl','ListItemControl'):
        return False
    if not focused(st):return False
    b.GetInvokePattern().Invoke(waitTime=0)
    return True

def send_draft(st,origin):
    # No global Enter fallback: only the active Codex composer may receive this gesture.
    if not st.active or (st.hwnd,st.active)!=origin or not focused(st):return False
    if st.stop or st.waiting or st.working or st.review or len(st.send)!=1:return False
    if not st.edit or not st.edit.IsEnabled or st.edit.IsOffscreen:return False
    btn=st.send[0]
    if btn.Name not in SEND or btn.IsOffscreen or not btn.IsEnabled:return False
    def root(c):
        for _ in range(5):
            c=c.GetParentControl()
            if not c:break
            if 'ComposerLayoutBody' in c.ClassName:return tuple(c.GetRuntimeId())
        return ()
    composer_id=root(st.edit)
    if not composer_id or composer_id!=root(btn):return False
    return invoke(st,btn,SEND)

def input_device():
    import sounddevice as sd
    devices=sd.query_devices()
    idx=sd.default.device[0]
    def match(d):return d['max_input_channels']>0 and 'carddeck' in d['name'].lower()
    found=[d['index'] for d in devices if match(d)]
    if not found:return None,False
    return (idx if idx in found else found[0]),idx in found

@lru_cache(1)
def recognizer():
    import sherpa_onnx
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(ROOT/'model/model.int8.onnx'),tokens=str(ROOT/'model/tokens.txt'),
        num_threads=4,language='auto',use_itn=True)

def transcribe(data):
    import numpy as np
    audio=np.frombuffer(data,dtype='<i2').astype('float32')/32768
    if len(audio)<4000 or np.max(np.abs(audio))<0.003:return ''
    asr=recognizer()
    stream=asr.create_stream()
    stream.accept_waveform(16000,audio)
    asr.decode_stream(stream)
    return ' '.join(re.sub(r'<\|[^>]+\|>','',stream.result.text).split())

class Capture:
    def __init__(self,st,dev):
        import sounddevice as sd
        self.origin=(st.hwnd,st.active)
        self.chunks=[]
        self.started=time.monotonic()
        def cb(data,frames,stamp,status):
            if time.monotonic()-self.started>60:raise sd.CallbackStop
            self.chunks.append(bytes(data))
        self.stream=sd.RawInputStream(samplerate=16000,device=dev,channels=1,dtype='int16',callback=cb)
        self.stream.start()
    def close(self):
        self.stream.close()
        return b''.join(self.chunks)

def draft(origin,text):
    if not text or not origin[1]:return False
    st=snapshot()
    if (st.hwnd,st.active)!=origin or not st.edit or st.review or not focused(st):return False
    st.edit.SetFocus()
    time.sleep(.08)
    if not st.edit.HasKeyboardFocus or not focused(st):return False
    for c in text:
        if not focused(st) or not st.edit.HasKeyboardFocus:return False
        if c.isprintable() and ui.SendUnicodeChar(c)!=2:return False
    return True

def choose(s,key,default,local=False):
    if not s.hwnd:return 'focus'
    if key!='V':
        if s.stop or s.waiting:return 'busy'
        return 'switch' if 1<=int(key)<=len(s.rows) else 'empty'
    if s.stop:return 'stop'
    if s.review or s.waiting:return 'busy'
    if s.start and default and not local:return 'native'
    if s.edit and s.active:return 'offline'
    return 'editor'

def run(link,local):
    import sounddevice as sd
    sd._terminate();sd._initialize() # refresh PortAudio inventory on USB reconnect
    dev,default=input_device()
    print('USB microphone:',dev is not None,'Windows default:',default,flush=True)
    cap=None
    last=b''
    last_sent=last_scan=message_until=last_key=last_submit=0
    st=State()
    panels=Panels(link)
    try:
        while True:
            now=time.monotonic()
            command=link.readline(64).strip()
            panels.incoming(command)
            key=command[4:].decode() if re.fullmatch(rb'KEY (V|SEND|[1-9]|10)',command) else ''
            origin=(st.hwnd,st.active)
            if key and now-last_key<.23:key=''
            if now-last_scan>.75 or key or command.startswith(b'OK '):
                last_scan=now
                try:
                    st=snapshot()
                    panels.review(st)
                except COMError:
                    st=State()
                    panels.review(st)
                    key=''
            if command.startswith(b'OK ') and not cap:
                if panels.consent(command,st,invoke):last_scan=0
                continue
            if key=='SEND':
                if not cap and now-last_submit>.7:
                    last_submit=last_key=now
                    try:
                        if send_draft(st,origin):
                            last_scan=message_until=0
                    except COMError:
                        last_scan=0  # stale controls: never retry a send
                key=''
            if cap and ((st.hwnd,st.active)!=cap.origin or st.review):
                cap.close();cap=None
                message='已取消';message_until=now+2
            if cap and (key=='V' or not cap.stream.active):
                link.write(screen('S','转写中','',st.slot,len(st.rows)))
                c,cap=cap,None
                text=transcribe(c.close())
                message='已填入' if draft(c.origin,text) else '未写入'
                message_until=time.monotonic()+2
                last_key=time.monotonic();last_scan=0
            elif key and not cap:
                last_key=now
                if key=='V' and not st.stop:
                    sd._terminate();sd._initialize()
                    dev,default=input_device()
                action=('switch' if key!='V' and st.hwnd and panels.theme is not None else choose(st,key,default,local))
                message={'focus':'切到 Codex','busy':'请稍候',
                         'empty':'空位','editor':'无输入框'}.get(action,'')
                if action=='switch':
                    ok=panels.switch(st,int(key),invoke,row_control) if panels.theme is not None else invoke(st,st.rows[int(key)-1])
                    if not ok:message='请展开侧栏'
                if action in ('native','stop'):
                    if not invoke(st,st.stop if action=='stop' else st.start,STOP if action=='stop' else START):
                        message='听写不可用'
                if action=='offline':
                    dev,_=input_device()
                    if dev is None:message='麦克风未连'
                    elif not has_model():message='缺少本地模型'
                    else:cap=Capture(st,dev)
                message_until=now+1.8 if message else 0
                last_scan=0
            mode,hint='I','听写'
            if not st.hwnd:mode,hint='E','切到 Codex'
            elif cap or st.stop:mode,hint='R','录音中'
            elif st.review:mode,hint='A','待确认'
            elif st.waiting:mode,hint='S','转写中'
            elif dev is None:mode,hint='E','麦克风未连'
            elif st.working:mode,hint='W','进行中'
            elif not default or local or not st.start:mode,hint='L','本地听写'
            if now<message_until:mode,hint='E',message
            if panels.theme is not None:
                panels.refresh(st,mode)
                frame=screen(mode,hint,'',panels.state.get('slot',0),len(panels.state.get('tasks',[])))
            else:frame=screen(mode,hint,'',st.slot,len(st.rows))
            if frame!=last or now-last_sent>2:
                link.write(frame);last_sent=now;last=frame
            panels.pump()
    finally:
        if cap:cap.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    p.add_argument('--local',action='store_true')
    p.add_argument('--port')
    args=p.parse_args()
    if args.check:
        for i in range(3):
            s=snapshot()
            print(dict(front=bool(s.hwnd),slot=s.slot,count=len(s.rows),editor=bool(s.edit),
                       dictate=bool(s.start),recording=bool(s.stop),review=s.review,working=s.working,send_buttons=len(s.send)))
            if s.edit:break
            time.sleep(.7)
        print('CardDeck input / default:',input_device())
        print('ESP USB:',[(d.device,d.pid) for d in list_ports.comports() if d.vid==0x303a])
        return
    print('Waiting for CardDeck. Keep Codex in front. Ctrl+C to quit.',flush=True)
    while True:
        ports=[d.device for d in list_ports.comports() if (d.vid,d.pid)==(0x303a,2)
               and (not args.port or d.device==args.port)]
        if len(ports)==1:
            try:
                with serial.Serial(ports[0],115200,timeout=.021,write_timeout=1) as link:
                    start=time.monotonic()
                    while time.monotonic()-start<3:
                        if link.readline(64).strip()==b'CARDDECK/RINGS':
                            print('Linked',ports[0],flush=True)
                            run(link,args.local)
                            break
            except Exception as error:
                print('Reconnecting:',type(error).__name__,flush=True)
        time.sleep(1)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:pass
