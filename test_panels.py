"""Offline, synthetic UIA controls. Never invoke any real UI element."""
from types import SimpleNamespace as S
from panel import Panels,approval
from screens import page,encode
from usage import limits
from io import BytesIO
import time
text=S(ControlTypeName='TextControl',Name='是否允许读取项目目录？',IsOffscreen=False)
parent=S(ControlTypeName='GroupControl',IsOffscreen=False,GetChildren=lambda:[text,yes,no])
def button(s):
    return S(ControlTypeName='ButtonControl',Name=s,IsEnabled=True,IsOffscreen=False,
             GetParentControl=lambda:parent,GetRuntimeId=lambda:(1,2))
yes,no=button('允许一次'),button('拒绝')
st=S(hwnd=1,active=(2,),once=[yes],review=True,stop=None,waiting=False,buttons={})
calls=[]
def invoke(st,button,*_):
    calls.append(button.Name)
    return True
for theme in range(2):
    stream=BytesIO()
    p=Panels(stream)
    p.incoming(f'RINGS {theme} 1 1'.encode())
    p.review(st)
    assert p.tag and not calls
    ok=f'OK {p.tag:x}'.encode()
    assert not p.consent(ok,st,invoke)
    while not p.sent.get(6):p.pump()
    p.incoming(f'ACK 6 {p.tag:x}'.encode())
    assert not p.consent(ok,st,invoke)
    p.allowed_at=0
    assert not p.consent(b'OK 0',st,invoke)
    text.Name='是否允许修改目录？'
    assert not p.consent(ok,st,invoke)
    text.Name='是否允许读取项目目录？'
    st.active=(3,)
    assert not p.consent(ok,st,invoke)
    st.active=(2,)
    st.hwnd=0
    assert not p.consent(ok,st,invoke)
    st.hwnd=1
    yes.Name='始终允许'
    assert not approval(st)
    yes.Name='允许一次'
    assert p.consent(ok,st,invoke)
    assert not p.consent(ok,st,invoke)
    p.review(st)
    assert p.tag is None and calls==['允许一次']
    calls.clear()
    st.review=False
    tasks=[(i,f'任务 {i}',True) for i in range(1,6)]
    st.buttons={t:[button(t)] for i,t,u in tasks}
    p.state={'tasks':tasks,'active':2}
    p.tab=3
    assert not p.switch(st,1,invoke)
    p.frames[3]=(123,encode(page(p.state,theme,3)))
    p.incoming(b'ACK 3 7b')
    for i in range(1,6):assert p.switch(st,i,invoke)
    assert calls==[t[1] for t in tasks]
    assert not p.switch(st,6,invoke)
    calls.clear()
    st.review=True
    assert not p.switch(st,1,invoke)
    assert not calls
    sizes=[len(encode(page(p.state,theme,j))) for j in range(1,7)]
    print('AB'[theme], 'PASS mock OK once, reject stale/wrong tag, wrong request, thread change, missing focus, persistent grants and repeats; switch 1-5; RLE bytes',sizes)
assert limits({'primary':{'window_minutes':300,'used_percent':34,'resets_at':19}},20)=={}
print('PASS expired quota hidden; no real UI action')
