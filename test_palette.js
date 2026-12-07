const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const ctx=vm.createContext({});vm.runInContext(fs.readFileSync(__dirname+'/palette.js','utf8'),ctx);
const palette=(w,h,fn)=>{let a=new Uint8ClampedArray(w*h*4);for(let y=0;y<h;y++)for(let x=0;x<w;x++)a.set([...fn(x,y),255],(y*w+x)*4);return Array.from(ctx.detectPalette(a,w,h)).sort()};
const black=[0,0,0], white=[255,255,255], pink=[225,0,120], yellow=[255,220,0], gray=[127,127,127];
const tests=[
['one',()=>black,['#000000']],
['black/white with gray antialias edge',(x)=>x<49?black:x===49?gray:white,['#000000','#ffffff']],
['three with pink/black edge shade',(x)=>x<30?black:x===30?[110,0,60]:x<65?pink:white,['#000000','#e10078','#ffffff']],
['four real colors',(x)=>x<25?black:x<50?pink:x<75?white:yellow,['#000000','#e10078','#ffdc00','#ffffff']],
['isolated noise',(x,y)=>x===10&&y===10?yellow:x<50?black:white,['#000000','#ffffff']]];
for(const [name,fn,expected] of tests){assert.deepEqual(palette(100,100,fn),expected.sort());console.log('PASS',name)}
