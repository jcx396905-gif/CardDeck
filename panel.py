"""USB panel transport. Only a physical OK event for a freshly validated one-shot request may invoke a button."""
from usage import Feed,short
from screens import page,encode,font,ring_packet
import time,re,zlib,secrets
from pathlib import Path
ONCE={'允许一次','本次允许','批准一次','仅允许一次','Allow once','Approve once','Allow this time','Allow for this turn','是，继续','Yes, proceed'}
NO={'拒绝','拒绝请求','不允许','不批准','否，取消','Deny','Reject','Decline','No, cancel','Don’t allow',"Don't allow"}
def approval(st):
    if not st.review or not st.hwnd or not st.active or len(st.once)!=1 or st.stop or st.waiting:return None
    button=st.once[0]
    if button.Name not in ONCE or not button.IsEnabled or button.IsOffscreen:return None
    node=button
    for _ in range(6):
        node=node.GetParentControl()
        if not node or node.ControlTypeName in ('DocumentControl','WindowControl'):break
        pending=[node];choices=[];lines=[];n=0
        while pending and n<60:
            c=pending.pop();n+=1
            if c.IsOffscreen:continue
            if c.ControlTypeName in ('ButtonControl','RadioButtonControl'):
                choices.append(c.Name)
                if c.ControlTypeName=='RadioButtonControl':return None
            elif c.ControlTypeName=='TextControl':
                if c.Name.strip():lines.append(c.Name.strip())
            elif c.ControlTypeName in ('CheckBoxControl','EditControl','HyperlinkControl'):return None
            else:pending.extend(reversed(c.GetChildren()))
        if pending:break
        if len(choices)>5:break
        if not (set(choices)&NO and lines):continue
        if sum(c in ONCE for c in choices)!=1:return None
        prompt=' '.join(' '.join(lines).split())
        if not re.search('是否允许|批准|允许|请求|运行|approval|allow|permission|run |approve',prompt,re.I):return None
        if short(prompt)=='内容已隐藏' or len(prompt)>80 or any(x in prompt for x in ('…','...')):return None
        if re.search('运行此命令|run this command',prompt,re.I) and len(lines)<2:return None
        if font(14,False).getlength(prompt)>2*405:return None
        return (st.hwnd,st.active,tuple(button.GetRuntimeId()),button.Name,tuple(choices),prompt)
    return None

class Panels:
    def __init__(self,link):
        self.link=link;self.feed=Feed();self.theme=None;self.tab=1;self.state={}
        self.sent={};self.frames={};self.job=None;self.last_poll=-10;self.active=None
        self.fingerprint=None;self.tag=None;self.used=None;self.acked=None;self.allowed_at=0
        self.signature=None;self.mapping=();self.confirmed=set()
    def clear(self):
        self.sent.clear();self.frames.clear();self.job=None;self.acked=None;self.signature=None
        self.link.write(b'Z\n')
    def incoming(self,line):
        now=time.monotonic()
        m=re.fullmatch(rb'RINGS ([01]) ([0-5]) 1',line)
        if m:
            theme,self.tab=map(int,m.groups())
            if self.theme!=theme:
                self.theme=theme;self.clear();self.last_poll=-10
                print('Dashboard linked:', 'AB'[theme],flush=True)
        m=re.fullmatch(rb'ACK ([1-6]) ([0-9a-f]{1,8})',line)
        if m:
            k=int(m[1]);tag=int(m[2],16)
            if self.frames.get(k,(None,))[0]==tag:
                self.sent[k]=(tag,now)
                if k<=5 and k not in self.confirmed:
                    self.confirmed.add(k)
                    print('Panel ACK:',k,flush=True)
                if k==6:self.acked=tag;self.allowed_at=now+.45
    def review(self,st):
        fp=approval(st) if st.review else None
        if not st.review:self.used=None
        if fp==self.used:fp=None
        if fp!=self.fingerprint:
            self.link.write(b'CLEAR\n');self.acked=None;self.frames.pop(6,None);self.sent.pop(6,None)
            self.fingerprint=fp;self.tag=secrets.randbelow(0xfffffffe)+1 if fp else None
            if fp:self.job=None
        if fp and self.theme is not None and 6 not in self.frames:
            self.frames[6]=(self.tag,encode(page({'request':fp[-1]},self.theme,6)))
    def consent(self,cmd,st,invoke):
        m=re.fullmatch(rb'OK ([0-9a-f]{1,8})',cmd)
        if not (m and self.tag and int(m[1],16)==self.tag==self.acked and self.fingerprint and
                time.monotonic()>=self.allowed_at and st.review and approval(st)==self.fingerprint):return False
        self.used=self.fingerprint;self.acked=None
        self.link.write(b'CLEAR\n')
        return invoke(st,st.once[0],ONCE)
    def refresh(self,st,mode):
        now=time.monotonic()
        if now-self.last_poll<2 and self.active==st.active and self.state.get('mode')==mode:return
        self.last_poll=now;self.active=st.active
        try:v=self.feed.poll(st.raw,bool(st.hwnd))
        except Exception as e:
            print('usage:',type(e).__name__,flush=True);v={}
        v.update(mode=mode,state={'I':'就绪','R':'录音中','W':'进行中','S':'转写中','L':'本地','A':'待审批','E':'未聚焦'}.get(mode,'Codex'))
        mapping=tuple(t[0] for t in v.get('tasks',[]))
        if self.state.get('active')!=v.get('active') or mapping!=self.mapping:
            if self.theme is not None:self.clear()
            self.mapping=mapping
        self.state=v
        if self.theme is None:return
        sig=repr(v)
        if sig!=self.signature:
            for k in range(1,6):
                data=ring_packet(v,self.theme) if k==1 else encode(page(v,self.theme,k))
                self.frames[k]=(zlib.crc32(data) or 1,data)
            self.signature=sig
    def switch(self,st,k,invoke,control=lambda e:e):
        tasks=self.state.get('tasks',[])
        if not st.hwnd or st.review or st.stop or st.waiting or not 1<=k<=len(tasks):return False
        if self.theme is not None and self.tab==3 and self.sent.get(3,(None,))[0]!=self.frames.get(3,(0,))[0]:return False
        ident,title,unique=tasks[k-1]
        if not unique:return False
        choices=st.buttons.get(title,[])
        for element in choices:
            button=control(element)
            if button.Name==title and button.IsEnabled and invoke(st,button):return True
        return False
    def pump(self):
        if self.theme is None:return
        now=time.monotonic()
        if not self.job:
            for k in [6,self.tab,3,1,2,4,5]:
                if k not in self.frames:continue
                tag,data=self.frames[k]
                old,stamp=self.sent.get(k,(0,0))
                if old==tag and (k!=6 or self.acked==tag):continue
                if old==-tag and now-stamp<1:continue
                self.job=(k,tag,data,0);break
        if not self.job:return
        k,tag,data,i=self.job
        if k==6 and tag!=self.tag:self.job=None;return
        block=data[i:i+1024];end=i+len(block)==len(data)
        self.link.write(f'U {k} {self.theme} {tag:x} {i} {int(end)} '.encode()+block.hex().encode()+b'\n')
        if end:self.sent[k]=(-tag,now);self.job=None
        else:self.job=(k,tag,data,i+len(block))

