"""CardDeck 240 x 135 indexed panels. No screenshot capture."""
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from itertools import groupby
from datetime import datetime
import time,math
from usage import short
PALETTES=[
['000000','1b1b1f','35353c','53535a','797981','9999a3','c4c4cb','ffffff','62edb5','42bcff','ffb539','ff615e','a694ff','164839','113445','302941'],
['ffffff','f1f3f6','e0e4ea','c6cbd2','989fa9','626b79','434955','101217','007aff','00a579','d06a00','e83d3d','7056dc','ddebff','d9f5ed','ebe6ff']]
@lru_cache(None)
def font(sz,bold):
    for file in (('HarmonyOS_Sans_SC_Bold.ttf','msyhbd.ttc','simhei.ttf') if bold else ('HarmonyOS_Sans_SC_Regular.ttf','msyh.ttc','simhei.ttf')):
        try:return ImageFont.truetype(file,2*sz)
        except OSError:pass
    raise OSError('Install Microsoft YaHei or HarmonyOS Sans SC for Chinese display')
def compact(v):
    if v is None:return '–'
    for n,k in [(1e12,'T'),(1e9,'B'),(1e6,'M'),(1e3,'K')]:
        if v>=n:return ('%.2f'%(v/n)).rstrip('0').rstrip('.')+k
    return str(v)
def pct(v):return '–' if v is None else f'{v:.0f}%'
def encode(im):
    out=bytearray()
    for col,g in groupby(im.tobytes()):
        n=len(list(g));assert col<16
        while n>0:
            size=min(n,271)
            out.append((min(15,size-1)<<4)|col)
            if size>=16:out.append(size-16)
            n-=size
    if len(out)>10240:raise ValueError('panel too large')
    return bytes(out)
class Canvas:
    def __init__(self,b):
        self.b=b
        self.colors=['#'+c for c in PALETTES[b]]
        self.im=Image.new('RGB',(480,270),self.colors[0])
        self.d=ImageDraw.Draw(self.im)
    def box(self,x,y,w,h,r,c):
        if w<=0:return
        self.d.rounded_rectangle((x*2,y*2,(x+w)*2-1,(y+h)*2-1),r*2,fill=self.colors[c])
    def text(self,x,y,t,sz=13,c=7,bold=False,anchor='lm',width=224):
        f=font(sz,bold);s=str(t)
        if f.getlength(s)>width*2:
            s=s[:48]
            while s and f.getlength(s+'…')>width*2:s=s[:-1]
            s+='…'
        self.d.text((x*2,y*2),s,font=f,anchor=anchor,fill=self.colors[c])
    def bar(self,x,y,w,h,p,c):
        self.box(x,y,w,h,h/2,2)
        if p is not None and p>0:self.box(x,y,max(2,int(w*min(p,100)/100)),h,h/2,c)
    def ring(self,x,y,r,p,c):
        rect=((x-r)*2,(y-r)*2,(x+r)*2,(y+r)*2)
        self.d.ellipse(rect,outline=self.colors[2],width=11)
        if p:self.d.arc(rect,-90,-90+3.6*min(p,100),fill=self.colors[c],width=11)
        self.text(x,y,pct(p),15,7,True,'mm')
    def wrap(self,t,y,n=3,width=216,sz=14):
        f=font(sz,False)
        for row in range(n):
            if not t:break
            i=1
            while i<len(t) and f.getlength(t[:i+1])<=width*2:i+=1
            self.text(12,y+row*19,t if row==n-1 else t[:i],sz,6,width=width)
            t=t[i:].lstrip()
    def image(self):
        pal=Image.new('P',(1,1))
        pal.putpalette(bytes.fromhex(''.join(PALETTES[self.b])))
        return self.im.resize((240,135),Image.Resampling.LANCZOS).quantize(palette=pal,dither=Image.Dither.NONE)

def ring_packet(s,b):
    import struct
    limits=s.get('limits',{})
    raw=[];goals=[]
    for i,mins in enumerate([300,10080,None]):
        c=Canvas(b)
        accents=(['ff3e58','adf800','00dbff'],['da1645','368400','0082ce'])[b]
        c.colors=c.colors[:8]+['#'+a for a in accents]
        if mins:
            p,end=limits.get(mins,(None,None))
            hint=datetime.fromtimestamp(end).strftime('%H:%M' if i==0 else '%m/%d %H:%M')+' 重置' if end else '暂无记录'
        else:
            used=s.get('last');w=s.get('window')
            p=100*used/w if used is not None and w else None
            hint=compact(used)+' / '+compact(w) if p is not None else '暂无记录'
        goals.append(65535 if p is None else min(1000,max(0,round(p*10))))
        c.text(0,14,['5 小时已用','7 天已用','上下文估算'][i],14,8+i,True,width=106)
        val='–' if p is None else str(round(p))
        fs=38 if len(val)<3 else 34
        c.text(-1,49,val,fs,7,True,width=78)
        if p is not None:c.text(round(font(fs,True).getlength(val)/2)+1,54,'%',21,8+i,True,width=30)
        c.text(0,83,hint,11 if i==1 else 12,6,width=106)
        def crop(w,h):
            pal=Image.new('P',(1,1))
            pal.putpalette(bytes.fromhex(''.join(PALETTES[b][:8]+accents)))
            return c.im.crop((0,0,w*2,h*2)).resize((w,h),Image.Resampling.LANCZOS).quantize(palette=pal,dither=Image.Dither.NONE).tobytes()
        raw.append(crop(108,96))
    c=Canvas(b)
    c.text(0,8,s.get('state','Codex'),11,5,True,width=76)
    raw.append(crop(81,16))
    image=Image.frombytes('P',(240,135),b''.join(raw))
    data=struct.pack('>3H',*goals)+encode(image)
    if len(data)>10240:raise ValueError('atlas overflow')
    return data

def page(s,b,k):
    c=Canvas(b);T=c.text;B=c.box
    if k==6:
        T(12,14,'待审批',14,10,True)
        T(228,14,'仅本次',12,5,False,'rm')
        c.wrap(s.get('request','请在电脑上确认'),40,3)
        B(10,95,220,32,15,8)
        T(120,111,'OK   同意一次',15,0,True,'mm')
        return c.image()
    T(32,15,['','会话 Token','会话 Token','最近任务','对话摘要','产出文件'][k],13,7,True)
    if k!=3:
        label=s.get('state','Codex')
        T(228,14,label,12,8,True,'rm',104)
    else:T(228,14,'数字键切换',11,5,False,'rm')
    if k in (1,2):
        p=s.get('last');w=s.get('window')
        ctx=100*p/w if w and p is not None else None
        T(9,49,compact(s.get('total')),32,7,True,width=147)
        if not b:
            c.ring(191,53,28,ctx,9)
            T(191,93,'上下文估算',11,5,False,'mm')
            T(12,80,'最近请求  '+compact(p),12,5)
            B(12,101,216,1,2,2)
            T(12,117,'输入 '+compact(s.get('inp')),13,8,True)
            T(228,117,'输出 '+compact(s.get('out')),13,9,True,'rm')
        else:
            T(229,42,'输入 '+compact(s.get('inp')),11,5,True,'rm',84)
            T(229,60,'输出 '+compact(s.get('out')),11,5,True,'rm',84)
            c.bar(12,83,216,8,ctx,8)
            T(12,111,'上下文估算 '+pct(ctx),12,7,True)
            T(228,111,compact(p)+' / '+compact(w),12,5,False,'rm')
    elif k==3:
        tasks=s.get('tasks',[])
        for j in range(5):
            row=tasks[j] if j<len(tasks) else None
            active=row and row[0]==s.get('active')
            y=35+21*j
            if active:B(6,y-10,228,20,7,13)
            if b:B(11,y-8,16,16,5,8 if active else 2)
            T(19,y,j+1,12,0 if b and active else 8 if active else 5,True,'mm')
            T(35,y,short(row[1]) if row else '–',13,8 if active else 7,bool(active),width=190)
    elif k==4:
        T(11,40,s.get('name','–'),16,7,True,width=218)
        B(12,56,28,3,1,8)
        c.wrap(s.get('summary') or '暂无摘要',74,3,215,13)
    elif k==5:
        files=s.get('files',[])[:4]
        if not files:T(120,75,'暂无文件',15,5,False,'mm')
        for i,(name,kind) in enumerate(files):
            y=39+i*25
            B(10,y-9,36,18,6,13 if kind=='edit' else 14)
            T(28,y,'改动' if kind=='edit' else '交付',11,8 if kind=='edit' else 9,True,'mm')
            T(53,y,name,13,7,width=173)
    return c.image()

