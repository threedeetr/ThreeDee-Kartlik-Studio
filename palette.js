// Find actual flat colors, not interpolated edge shades. Pure function for tests.
function detectPalette(a,w,h){
  const dist=(x,y)=>(x[0]-y[0])**2+(x[1]-y[1])**2+(x[2]-y[2])**2;
  const near=26**2, merge=44**2, bins=new Map();
  let total=0;
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const i=(y*w+x)*4;if(a[i+3]<200)continue;
    const p=[a[i],a[i+1],a[i+2]];total++;
    const ns=[];if(x>0)ns.push(i-4);if(x+1<w)ns.push(i+4);if(y>0)ns.push(i-w*4);if(y+1<h)ns.push(i+w*4);
    const flat=ns.filter(j=>a[j+3]>=200&&dist(p,[a[j],a[j+1],a[j+2]])<=near).length>=Math.min(3,ns.length);
    const key=p.map(v=>v>>4).join(',');let b=bins.get(key);if(!b){b={n:0,flat:0,sum:[0,0,0],border:0};bins.set(key,b)}
    b.n++;if(flat)b.flat++;for(let j=0;j<3;j++)b.sum[j]+=p[j];if(x===0||x===w-1||y===0||y===h-1)b.border++;
  }
  if(!total)return ['#ffffff'];
  const candidates=[...bins.values()].map(b=>({...b,p:b.sum.map(v=>v/b.n)})).sort((a,b)=>(b.flat*4+b.n)-(a.flat*4+a.n));
  const groups=[];
  for(const b of candidates){let g=groups.find(g=>dist(g.p,b.p)<merge);if(!g){g={p:b.p,n:0,flat:0,border:0};groups.push(g)}g.n+=b.n;g.flat+=b.flat;g.border+=b.border;}
  // Require support from interior pixels; a rare shade on a boundary is not a filament.
  const minFlat=Math.max(3,Math.ceil(total*.0015)),minCount=Math.max(5,Math.ceil(total*.0025));
  const eligible=groups.filter(g=>g.flat>=minFlat&&g.n>=minCount).sort((a,b)=>b.flat-a.flat||b.n-a.n).slice(0,4);
  if(!eligible.length)eligible.push(groups[0]);
  // Preserve the previous convention of a light body color by default.
  eligible.sort((a,b)=>b.p.reduce((s,x)=>s+x,0)-a.p.reduce((s,x)=>s+x,0));
  const toHex=p=>'#'+p.map(v=>Math.round(v).toString(16).padStart(2,'0')).join('');
  return [...new Set(eligible.map(g=>toHex(g.p)))];
}
