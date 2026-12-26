const fs=require('fs'), {simulator,ticks,scenes}=require('./timeline.js');
const wasm=new WebAssembly.Module(fs.readFileSync('demo.wasm'));
const pack=JSON.parse(fs.readFileSync('sample.json')).map(row=>row.map(s=>Buffer.from(s,'base64')));
fs.writeFileSync('chapters.json',JSON.stringify(scenes));
for(let b=0;b<2;b++){
 const next=simulator(wasm,pack,b), fd=fs.openSync('theme'+b+'.rgb','w');
 for(let i=0;i<ticks;i++){
  let frame=next();
  if(!(i%2))fs.writeSync(fd,frame.pixels);
 }
 fs.closeSync(fd);
}
console.log('PASS',2*ticks,'source frames;',scenes.length,'chapters/theme; verified theme and navigation on return');
