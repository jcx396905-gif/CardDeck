"""Exercise the exact USB parser and send path against synthetic controls, never the desktop."""
from types import SimpleNamespace as Obj
from unittest.mock import patch
import sys
import bridge as b

calls=[]
class Control:
    def __init__(self,name,root):
        self.Name=name; self.root=root
        self.IsEnabled=True; self.IsOffscreen=False
    def GetParentControl(self):
        return Obj(ClassName='ComposerLayoutBody',GetRuntimeId=lambda:[self.root])
    def GetInvokePattern(self):
        return Obj(Invoke=lambda waitTime:calls.append(self.Name))

def make():
    return b.State(hwnd=3,active=(7,),edit=Control('editor',9),send=[Control('发送消息',9)])

def run():
    origin=(3,(7,))
    for what in ('disabled','hidden','wrong','ambiguous','review','waiting','stop','working','different','otherRoot','missing'):
        st=make()
        if what=='disabled':st.send[0].IsEnabled=False
        elif what=='hidden':st.send[0].IsOffscreen=True
        elif what=='wrong':st.send[0].Name='允许一次'
        elif what=='ambiguous':st.send.append(Control('Send',9))
        elif what=='different':st.active=(8,)
        elif what=='otherRoot':st.send[0].root=11
        elif what=='missing':st.send=[]
        else:setattr(st,what,True)
        assert not b.send_draft(st,origin),what
    with patch.object(b,'focused',return_value=False):
        assert not b.send_draft(make(),origin)
    assert not calls
    print('PASS: empty/disabled, hidden, ambiguous, approval, recording, transcription, working, changed thread, wrong composer, wrong foreground all blocked')
    class Finished(Exception):pass
    class Link:
        def __init__(self):
            self.cmds=iter((b'CARDDECK/RINGS',b'KEY SEND',b'KEY SEND',b'KEY SENDjunk'))
        def readline(self,n):
            try:return next(self.cmds)
            except StopIteration:raise Finished
        def write(self,data):pass
    sd=Obj(_terminate=lambda:None,_initialize=lambda:None)
    panels=Obj(incoming=lambda _:None,review=lambda _:None,pump=lambda:None,theme=None)
    with patch.dict(sys.modules,{'sounddevice':sd}),patch.object(b,'input_device',return_value=(1,True)),patch.object(b,'snapshot',side_effect=make),patch.object(b,'Panels',return_value=panels):
        try:b.run(Link(),False)
        except Finished:pass
    assert calls==['发送消息'],calls
    print('PASS: mock USB KEY SEND, repeated and malformed event -> 1 simulated composer invocation; no real messages')
with patch.object(b,'focused',return_value=True):
    run()
