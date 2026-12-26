// 20ms source frames, synthesized workload, no connection to an actual device.
const scenes=[
 [70,'用量环 · 5 小时'],[60,'7 天额度','I',12],[65,'上下文估算','I',12],
 [68,'Token 明细','I',14],[72,'最近任务','I',14],[78,'对话摘要','I',14],
 [72,'产出文件','I',14],[62,'听写主页','I',14],[46,'切换会话','I',0,4],
 [46,'本地听写','L'],[132,'录音与音量','R'],[62,'转写','S'],[62,'工作中','W'],
 [53,'回到主页','I'],[75,'待审批 · 仅本次','A',0,2,true],[48,'需电脑确认','A'],
 [54,'外观设置','I',99],[44,'切换预选','I',100],[43,'取消预选','I',11],
 [42,'重新打开','I',99],[46,'另一种外观','I',100],[56,'保存外观','I',12],
 [28,'设置','I',99],[30,'切回','I',100],[47,'保存返回','I',12],
 [46,'未聚焦','E'],[48,'麦克风异常','F'],[48,'保存失败','D'],[50,'未连接','X'],
 [62,'重连用量环','I',14],[55,'向上回拨','I',11],[54,'5 小时','I',11]
];
const ticks=scenes.reduce((n,s)=>n+s[0],0);
function simulator(binary,packets,b){
 const w=new WebAssembly.Instance(binary).exports;
 w.init(b);
 function upload(){
   packets[w.saved()].forEach((buf,k)=>{
     new Uint8Array(w.memory.buffer,w.buffer(),buf.length).set(buf);
     if(!w.loadPage(k+1,buf.length))throw Error('RLE validation failed');
   });
 }
 upload();
 let k=0,offset=0,t=0;
 return function next(){
  const [frames,label,state='I',key,slot=2,approve=false]=scenes[k];
  const now=1+20*t;
  if(offset===0&&key){
    if(w.press(key===100?(w.saved()?13:14):key,now))upload();
  }
  let peak=state==='R'?Math.max(0,550+305*Math.cos(t*.36)+100*Math.sin(t*.64)):0;
  const pos=w.render(now,state.charCodeAt(0),slot,Math.floor(offset/50),peak,approve?1:0);
  const result={pixels:new Uint16Array(w.memory.buffer,pos,32400),k,label,t,offset};
  offset++;t++;
  if(offset===frames){k++;offset=0;}
  if(t===ticks&&(w.saved()!==b||w.focus()!==0||w.tab()!==1||w.menu()))throw Error('incomplete loop');
  return result;
 };
}
if(typeof module!=='undefined')module.exports={scenes,ticks,simulator};
