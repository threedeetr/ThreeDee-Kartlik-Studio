#!/usr/bin/env python3
"""Apply the targeted variable-palette fix to the existing Kartlik Studio repository."""
from pathlib import Path
import sys, shutil, ast
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
backend=root/'app.py'; frontend=root/'static/index.html'
source=Path(__file__).with_name('palette.js').read_text(encoding='utf-8')
a=backend.read_text(encoding='utf-8'); h=frontend.read_text(encoding='utf-8')
def edit(s,old,new):
    if s.count(old)!=1: raise SystemExit('Expected exactly one source match: '+old[:100]+'; no files changed.')
    return s.replace(old,new,1)
a=edit(a,'    del rgb,best,d,mask\n    regions=color_regions(labels)', '''    del rgb,best,d,mask
    # Keep body slot, remove unused artwork slots before geometry creation.
    used=[0]+[i for i in range(1,len(palette)) if np.any(labels==i)]
    remap=np.zeros(4,dtype=np.uint8)
    for new,old in enumerate(used):remap[old]=new
    labels=remap[labels]
    palette=[palette[i] for i in used]
    regions=color_regions(labels)''')
a=edit(a,"    settings=json.loads(TEMPLATE['Metadata/project_settings.config']);settings['filament_colour']=palette;settings['filament_multi_colour']=palette",'''    settings=json.loads(TEMPLATE['Metadata/project_settings.config'])
    old_count=len(settings.get('filament_colour',[]))
    for key,value in list(settings.items()):
        if (key.startswith('filament_') or key in ('default_filament_profile','extruder_colour')) and isinstance(value,list) and old_count>=len(palette) and len(value)==old_count:
            settings[key]=value[:len(palette)]
    settings['filament_colour']=palette
    settings['filament_multi_colour']=palette
    preview_cols=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in palette],dtype=np.uint8)
    im=Image.fromarray(preview_cols[labels],mode='RGB')''')
a=edit(a,"        if len(colors)!=4 or any(not re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in colors) or len(set(c.lower() for c in colors))!=4:raise ValueError('Dört farklı renk seç.')",'''        if not isinstance(colors,list) or not 1<=len(colors)<=4 or any(not isinstance(c,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in colors) or len(set(c.lower() for c in colors))!=len(colors):raise ValueError('1–4 farklı renk seç.')
        colors=[c.lower() for c in colors]''')
h=edit(h,'60 × 90 mm · 4 filament','60 × 90 mm · 1–4 filament')
h=edit(h,'<div class="palette" id="palette"></div><p class="desc">1. renk gövde ve arka parça rengidir. Görsel en yakın dört renge ayrılır.</p>','<div class="palette" id="palette"></div><div class="actions" style="margin-top:8px"><button id="addColor" type="button">＋ Renk ekle</button></div><p class="desc" id="paletteInfo">1. renk gövde ve arka parça rengidir. En fazla dört renk. Renk kaldırılırsa alanı kalan renklere atanır.</p>')
start=h.index("$('palette').innerHTML=defaultColors.map")
end=h.index(', rgb=h=>',start)
h=h[:start]+'''let activeColors=defaultColors.slice();
function showPalette(){
  $('palette').innerHTML=activeColors.map((v,i)=>`<div class="swatch"><input type="color" id="color${i}" value="${v}" aria-label="Filament ${i+1}"><span>${i+1}${i===0?' · Gövde':''}</span>${i?`<button type="button" id="remove${i}" aria-label="Renk ${i+1} kaldır" style="padding:3px 8px;margin-top:4px">−</button>`:''}</div>`).join('');
  activeColors.forEach((_,i)=>{
    $('color'+i).oninput=()=>{activeColors[i]=$('color'+i).value;schedule()};
    if(i)$('remove'+i).onclick=()=>{activeColors.splice(i,1);showPalette();schedule()};
  });
  $('addColor').disabled=activeColors.length>=4;
  $('paletteInfo').textContent=activeColors.length+' renk seçili. 1. renk gövde ve arka parça rengidir. Renk kaldırılırsa alanı kalan renklere atanır.';
}
$('addColor').onclick=()=>{if(activeColors.length<4){activeColors.push([...defaultColors,'#ff0000','#00ff00','#0000ff'].find(x=>!activeColors.includes(x)));showPalette();schedule()}};
showPalette();const colors=()=>activeColors.slice()'''+h[end:]
h=edit(h,'sc.drawImage(img,-dw/2,-dh/2,dw,dh);','sc.imageSmoothingEnabled=false;sc.drawImage(img,-dw/2,-dh/2,dw,dh);')
h=edit(h,'for(let t=0;t<4;t++){let z=p[t]','for(let t=0;t<p.length;t++){let z=p[t]')
start=h.index('function autoPalette(){'); end=h.index('\nfunction load(',start)
h=h[:start]+source+'''\nfunction autoPalette(){
  if(!img)return;const t=document.createElement('canvas');
  const factor=Math.min(1,360/Math.max(img.naturalWidth,img.naturalHeight));
  t.width=Math.max(1,Math.round(img.naturalWidth*factor));t.height=Math.max(1,Math.round(img.naturalHeight*factor));
  const g=t.getContext('2d',{willReadFrequently:true});g.imageSmoothingEnabled=false;g.drawImage(img,0,0,t.width,t.height);
  activeColors=detectPalette(g.getImageData(0,0,t.width,t.height).data,t.width,t.height);showPalette();schedule();
}'''+h[end:]
h=edit(h,"defaultColors.forEach((_,i)=>$('color'+i).oninput=schedule);",'')
h=edit(h,"defaultColors.forEach((v,i)=>$('color'+i).value=v);schedule()","activeColors=defaultColors.slice();if(img)autoPalette();else showPalette();schedule()")
h=edit(h,"if(new Set(cols).size!==4){status('Dört farklı renk seç.','error');return}","if(cols.length<1||cols.length>4||new Set(cols).size!==cols.length){status('1–4 farklı renk seç.','error');return}")
h=edit(h,"load('/static/sample.png','Örnek tasarım',false);render();","load('/static/sample.png','Örnek tasarım');render();")
ast.parse(a)
# Write only after every source match and Python syntax check succeeds.
for p,content in [(backend,a),(frontend,h)]:
    shutil.copy2(p,p.with_suffix(p.suffix+'.palette-backup'))
    p.write_text(content,encoding='utf-8')
print('Updated app.py and static/index.html; originals saved as .palette-backup files.')
