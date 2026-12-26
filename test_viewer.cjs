const vm=require('vm'),fs=require('fs'),assert=require('assert');
const src=fs.readFileSync('CardDeck-Showcase.html','utf8').split('<script>')[1].split('</script>')[0];
const nodes={},node=()=>({append(){},classList:{toggle(){}},getContext:()=>({createImageData:()=>({data:new Uint8ClampedArray(129600)}),putImageData(){}})});
const document={querySelector:s=>nodes[s]??=node(),querySelectorAll:()=>[node(),node()],createElement:node};
vm.runInNewContext(src+`
assert(chapter===0&&buttons.length===32);
play(false);jump(10);assert(chapter===10);jump(31);assert(chapter===31);
jump(1);assert(chapter===1);play(true);tick(stamp+80);assert(playing);
`,{document,atob,performance,requestAnimationFrame(){},assert});
console.log("PASS: embedded WASM, 2 screens, 32 chapters, seek/back/play in mock DOM");
