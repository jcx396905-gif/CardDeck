from pathlib import Path
from screens import page,ring_packet,encode
from datetime import datetime
from PIL import Image
import numpy as np,subprocess,json,base64
def b64(b):return base64.b64encode(b).decode()
s=dict(state='进行中',name='专注计时器',active=2,tasks=list(enumerate(['日历组件','专注计时器','音频采集','封面设计','数据导出'],1)),
    summary='完成开始、暂停和重置功能。切回应用后，倒计时会自动校准。',
    files=[('Timer.swift','edit'),('ClockView.swift','edit'),('Preview.mov','link')],request='是否允许读取项目目录？',
    total=1468200,inp=1402900,out=65300,cache=1034020,last=88320,window=256000,
    limits={300:(78,datetime(2027,1,7,14,30).timestamp()),10080:(62,datetime(2027,1,11,8,0).timestamp())})
frames=[[b64(ring_packet(s,b))]+[b64(encode(page(s,b,k))) for k in range(2,7)] for b in range(2)]
Path('sample.json').write_text(json.dumps(frames))
subprocess.run(['node','export.cjs'],check=True)
chapters=json.loads(Path('chapters.json').read_text('utf8'))
ends=np.cumsum([c[0] for c in chapters])
count=(int(ends[-1])+1)//2
proof=Image.new('RGB',(1008,282*len(ends)+12),'#dfe1e5')
for b,key in enumerate('AB'):
    raw=np.memmap('theme%d.rgb'%b,mode='r',dtype='<u2',shape=(count,135,240))
    def rgb(f):
        pix=np.stack(((f>>11)*255//31,((f>>5)&63)*255//63,(f&31)*255//31),axis=2).astype('uint8')
        return Image.fromarray(pix)
    for j,n in enumerate(ends):
        proof.paste(rgb(raw[(n-6)//2]).resize((480,270),Image.Resampling.LANCZOS),(16+b*496,12+j*282))
    # A settled cover lets the comparison remain readable in reduced-motion clients.
    seq=[int(ends[0]//2-1)]+list(range(count))
    anim=[];times=[];prev=None
    for i in seq:
        f=raw[i]
        if prev is not None and np.array_equal(f,prev):times[-1]+=40;continue
        anim.append(rgb(f).quantize(128,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE))
        times.append(40 if prev is not None else 640)
        prev=f
    target='media/theme-'+key+'.gif'
    anim[0].save(target,save_all=True,append_images=anim[1:],duration=times,loop=0,disposal=1,optimize=True)
    with Image.open(target) as im:
        for i in range(im.n_frames):im.seek(i);im.load()
        assert im.n_frames>250 and im.size==(240,135)
        print(key,im.n_frames,'frames',sum(times),'ms',Path(target).stat().st_size,'bytes')
proof.save('media/all-states.png')
proof.crop((0,0,1008,858)).save('contact.png')
if Path('viewer.template').exists():
    html=Path('viewer.template').read_text('utf8').replace('@@SCRIPT@@',Path('timeline.js').read_text('utf8')).replace('@@BIN@@',b64(Path('demo.wasm').read_bytes())).replace('@@PACK@@',json.dumps(frames))
    Path('CardDeck-Showcase.html').write_text(html,'utf8')
