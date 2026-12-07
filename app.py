import io, json, zipfile, re, threading, base64
from pathlib import Path
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw
import shapely as sh
from shapely.geometry import Polygon, box, MultiPoint
from lxml import etree as ET
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

ROOT=Path(__file__).parent
APP=FastAPI(title='Kartlık Studio'); APP.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
LOCK=threading.Lock()
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'; Q=lambda x:f'{{{NS}}}{x}'
with zipfile.ZipFile(ROOT/'template.3mf') as z: TEMPLATE={n:z.read(n) for n in z.namelist()}
# Preserve the base and object IDs, but discard the previous artwork meshes BEFORE
# parsing XML. Parsing the old 15 MB artwork into a tree was consuming hundreds
# of MB and then every export was building a second copy of that tree.
ART='3D/Objects/object_1.model'
def strip_old_artwork(data):
    pattern=rb'(<object\b[^>]*\bid="([2-5])"[^>]*>\s*)<mesh>.*?</mesh>'
    out,count=re.subn(pattern,lambda m:m.group(1)+b'<mesh/>',data,flags=re.S)
    if count!=4: raise RuntimeError('Kartlık şablonundaki dört renk parçası bulunamadı.')
    return out
TEMPLATE[ART]=strip_old_artwork(TEMPLATE[ART])
base=ET.fromstring(TEMPLATE[ART]); body=base.find(Q('resources')).find(Q('object'))
CARD=MultiPoint([(float(v.get('x')),float(v.get('z'))) for v in body.iter(Q('vertex'))]).convex_hull
del base,body

def polygons(g):
    if g.geom_type=='Polygon':
        if g.area>1e-9: yield g
    elif hasattr(g,'geoms'):
        for x in g.geoms: yield from polygons(x)

def color_regions(labels):
    h,w=labels.shape; sx=60/w; sz=90/h
    # Merge equal horizontal spans vertically to limit geometry size.
    pending={}; rects=[[] for _ in range(4)]
    for r,row in enumerate(labels):
        changes=np.r_[0,np.flatnonzero(row[1:]!=row[:-1])+1,w]
        spans={(int(row[a]),int(a),int(b)) for a,b in zip(changes[:-1],changes[1:]) if row[a]!=0}
        for key,start in list(pending.items()):
            if key not in spans:
                c,a,b=key; rects[c].append((30-b*sx,45-r*sz,30-a*sx,45-start*sz)); del pending[key]
        for key in spans: pending.setdefault(key,r)
    for (c,a,b),start in pending.items(): rects[c].append((30-b*sx,-45,30-a*sx,45-start*sz))
    if sum(map(len,rects))>65000: raise ValueError('Görsel çok karmaşık. Detay seviyesini düşür veya renk yumuşatmayı artır.')
    regions=[None]*4
    for c in range(1,4):
        b=np.asarray(rects[c]); regions[c]=sh.union_all(sh.box(b[:,0],b[:,1],b[:,2],b[:,3]),grid_size=1e-7).intersection(CARD) if len(b) else Polygon()
    regions[0]=CARD.difference(sh.union_all(regions[1:]))
    # Keep shared pixel boundaries exact; constrained triangulation preserves every edge.
    return regions

def mesh_for(region):
    vertices=[]; faces=[]
    for p in polygons(region):
        if not p.is_valid: raise ValueError('Geçersiz renk sınırı.')
        p=sh.orient_polygons(p,exterior_cw=False)
        index={}; local=[]; top=[]; edge=Counter(); direct={}
        def get(x,z):
            key=(round(x,7),round(z,7))
            if key not in index: index[key]=len(local);local.append(key)
            return index[key]
        for t in sh.constrained_delaunay_triangles(p).geoms:
            coords=list(t.exterior.coords)[:3]; a,b,c=[get(*v) for v in coords]
            ax,az=local[a]; bx,bz=local[b]; cx,cz=local[c]
            cross=(bx-ax)*(cz-az)-(bz-az)*(cx-ax)
            if abs(cross)<1e-13: continue
            if cross<0: b,c=c,b
            top.append((a,b,c))
            for i,j in [(a,b),(b,c),(c,a)]:
                k=tuple(sorted((i,j)));edge[k]+=1;direct[k]=(i,j)
        if not top: continue
        # Split point-touching triangle fans so each extruded shell is manifold.
        incident={}
        for ti,tri in enumerate(top):
            for vi in tri: incident.setdefault(vi,[]).append(ti)
        remap={}
        for vi, tids in incident.items():
            remaining=set(tids); around={}
            for ti in tids:
                for j in top[ti]:
                    if j!=vi: around.setdefault(j,[]).append(ti)
            first=True
            while remaining:
                seed=remaining.pop(); group=[seed]; stack=[seed]
                while stack:
                    ti=stack.pop()
                    for j in top[ti]:
                        if j==vi:continue
                        for other in around[j]:
                            if other in remaining:remaining.remove(other);stack.append(other);group.append(other)
                target=vi if first else len(local)
                if not first:local.append(local[vi])
                first=False
                for ti in group:remap[(ti,vi)]=target
        top=[tuple(remap[(ti,v)] for v in tri) for ti,tri in enumerate(top)]
        edge=Counter();direct={}
        for a,b,c in top:
            for i,j in [(a,b),(b,c),(c,a)]:
                k=tuple(sorted((i,j)));edge[k]+=1;direct[k]=(i,j)
        off=len(vertices); n=len(local)
        vertices.extend((x,.1,z) for x,z in local);vertices.extend((x,.5,z) for x,z in local)
        for a,b,c in top:
            faces.append((off+a,off+b,off+c));faces.append((off+n+a,off+n+c,off+n+b))
        for k,count in edge.items():
            if count==1:
                a,b=direct[k];faces.extend(((off+a,off+n+a,off+n+b),(off+a,off+n+b,off+b)))
        # Check each separate solid (including diagonal-touch islands) by indexed edges.
    if faces:
        f=np.asarray(faces); edges=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1)
        if not np.all(np.unique(edges,axis=0,return_counts=True)[1]==2):raise ValueError('Renk ağı kapalı değil. Daha düşük detayla tekrar dene.')
        v=np.asarray(vertices); volume=np.einsum('ij,ij->i',v[f[:,0]],np.cross(v[f[:,1]],v[f[:,2]])).sum()/6
        if volume<0:faces=[(a,c,b) for a,b,c in faces];volume=-volume
        if abs(volume-region.area*.4)>max(.015,region.area*.0001): raise ValueError('Geometri hacmi uyuşmuyor.')
    return vertices,faces

def xml(root):return ET.tostring(root,encoding='UTF-8',xml_declaration=True)
def png(im):
    b=io.BytesIO(); im.save(b,format='PNG');return b.getvalue()
def make_export(raw,palette,name):
    im=Image.open(io.BytesIO(raw)); im.load(); im=im.convert('RGB'); w,h=im.size
    if not (120<=w<=480 and h==w*3//2):raise ValueError('Ön izleme boyutu geçersiz.')
    rgb=np.asarray(im).astype(np.int32); cols=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in palette],dtype=np.int32)
    labels=np.zeros((h,w),dtype=np.uint8); best=np.full((h,w),2**31-1,dtype=np.int32)
    for i,col in enumerate(cols):
        d=np.sum((rgb-col)**2,axis=2,dtype=np.int32); mask=d<best; labels[mask]=i;best[mask]=d[mask]
    del rgb,best,d,mask
    # Keep the body slot, but do not emit unused artwork filaments.
    used=[0]+[i for i in range(1,len(palette)) if np.any(labels==i)]
    remap=np.zeros(4,dtype=np.uint8)
    for new,old in enumerate(used):remap[old]=new
    labels=remap[labels]
    palette=[palette[i] for i in used]
    regions=color_regions(labels)
    if abs(sum(g.area for g in regions)-CARD.area)>.01:raise ValueError('Renk alanları kartı kaplamıyor.')
    objs=ET.fromstring(TEMPLATE['3D/Objects/object_1.model']); res=objs.find(Q('resources'))
    main=ET.fromstring(TEMPLATE['3D/3dmodel.model']); comps=main.find(Q('resources')).find(Q('object')).find(Q('components'))
    config=ET.fromstring(TEMPLATE['Metadata/model_settings.config']); obj=config.find("object[@id='7']"); total=188; chunks={}
    for i,g in enumerate(regions,2):
        target=res.find(f"{Q('object')}[@id='{i}']"); part=obj.find(f"part[@id='{i}']"); comp=comps.find(f"{Q('component')}[@objectid='{i}']")
        verts,faces=mesh_for(g)
        if not faces:res.remove(target);obj.remove(part);comps.remove(comp);continue
        # Serialize mesh directly, avoiding one heavyweight XML node per triangle.
        mesh=target.find(Q('mesh'));mesh.clear(); mesh.set('replace_id',str(i))
        buf=io.BytesIO();buf.write(b'<mesh><vertices>')
        for x,y,z in verts:buf.write(f'<vertex x="{x:.7f}" y="{y:.7f}" z="{z:.7f}"/>'.encode())
        buf.write(b'</vertices><triangles>')
        for a,b,c in faces:buf.write(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>'.encode())
        buf.write(b'</triangles></mesh>');chunks[i]=buf.getvalue();del buf
        part.find("metadata[@key='name']").set('value',f'Renk {i-1}');part.find('mesh_stat').set('face_count',str(len(faces)));total+=len(faces)
    obj.find('metadata[@face_count]').set('face_count',str(total));obj.find("metadata[@key='name']").set('value',name+' - alt yuzey')
    main.find(f"{Q('metadata')}[@name='Title']").text=name
    settings=json.loads(TEMPLATE['Metadata/project_settings.config'])
    old_count=len(settings.get('filament_colour',[]))
    for key,value in list(settings.items()):
        if (key.startswith('filament_') or key in ('default_filament_profile','extruder_colour')) and isinstance(value,list) and old_count>=len(palette) and len(value)==old_count:
            settings[key]=value[:len(palette)]
    settings['filament_colour']=palette
    settings['filament_multi_colour']=palette
    preview_cols=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in palette],dtype=np.uint8)
    im=Image.fromarray(preview_cols[labels],mode='RGB')
    # Show both parts in package thumbnails, not the old illustration.
    thumb=Image.new('RGB',(512,512),'#eeeeee'); draw=ImageDraw.Draw(thumb); front=im.resize((120,180),Image.Resampling.LANCZOS); mask=Image.new('L',front.size,0);ImageDraw.Draw(mask).rounded_rectangle((0,0,119,179),radius=8,fill=255)
    thumb.paste(front,(123,166),mask);draw.rounded_rectangle((270,166,390,346),radius=8,fill=palette[0],outline='#888888');draw.ellipse((313,330,347,362),fill='#eeeeee')
    art=xml(objs)
    for i,chunk in chunks.items():
        marker=f'<mesh replace_id="{i}"/>'.encode()
        if art.count(marker)!=1:raise ValueError('Renk parçası paketlenemedi.')
        art=art.replace(marker,chunk,1)
    del chunks
    replacements={'3D/Objects/object_1.model':art,'3D/3dmodel.model':xml(main),'Metadata/model_settings.config':xml(config),'Metadata/project_settings.config':json.dumps(settings).encode()}
    for k,v in TEMPLATE.items():
        if k.endswith('.png'):
            size=Image.open(io.BytesIO(v)).size; replacements[k]=png(thumb.resize(size,Image.Resampling.LANCZOS))
    dest=io.BytesIO()
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for k,v in TEMPLATE.items():z.writestr(k,replacements.get(k,v))
    return dest.getvalue()

@APP.get('/')
def home():return FileResponse(ROOT/'static/index.html')
@APP.get('/health')
def health():return {'ok':True}
@APP.post('/api/export')
async def export(request:Request):
    if int(request.headers.get('content-length','0'))>4_000_000:raise HTTPException(413,'Görsel çok büyük.')
    try:
        data=await request.json(); colors=data['colors']; name=re.sub(r'[^\w -]','',str(data.get('name','Kartlik')))[:60].strip() or 'Kartlik'
        if not isinstance(colors,list) or not 1<=len(colors)<=4 or any(not isinstance(c,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in colors) or len(set(c.lower() for c in colors))!=len(colors):raise ValueError('1–4 farklı renk seç.')
        colors=[c.lower() for c in colors]
        raw=base64.b64decode(data['image'].split(',',1)[1],validate=True)
        if len(raw)>2_000_000:raise ValueError('Görsel çok büyük.')
    except Exception as e:raise HTTPException(400,str(e))
    if not LOCK.acquire(blocking=False):raise HTTPException(503,'Başka bir dışa aktarma sürüyor. Tekrar dene.')
    try: result=await run_in_threadpool(make_export,raw,colors,name)
    except Exception as e:raise HTTPException(422,str(e))
    finally: LOCK.release()
    return Response(result,media_type='model/3mf',headers={'Content-Disposition':'attachment; filename="kartlik.3mf"','Cache-Control':'no-store'})
