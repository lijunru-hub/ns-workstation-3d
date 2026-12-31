"""核验 72 × 44 × 5 mm 双面直孔板，孔中心 X ±20，Y=0，直孔 5.32 × 15.32。
逐面校对原 STL，核对 G-code 每层两孔挤出净空，输出三层局部路径。
用法 python verify.py /mnt/d/sort_space/"Bambu Studio"/bambu-studio.exe
也可传入由该项目本地切片得到的 .gcode.3mf 文件。
"""
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from math import pi, hypot, ceil, atan2, cos, sin
from pathlib import Path
import io, re, json, struct, sys, subprocess, tempfile, shutil
from PIL import Image, ImageDraw
import numpy as np
import shapely

from board import HOME, NAME, PITCH, SLOT_W, SLOT_H, W, H, T
from pack_board import X, Y, COLOR
sys.path.insert(0,str(HOME.parents[1]/'tests'))
from badge_slice import machine_profile, MACHINE
sys.path.insert(0,str(HOME.parents[1]/'cad'))
from build import font

LAYER_HEIGHT=.2
LAYERS=round(T/LAYER_HEIGHT)
PROJECT=HOME/(NAME+'.3mf')
with ZipFile(PROJECT) as z:
    assert len(z.namelist())==5 and not z.testzip()
    p=json.loads(z.read('Metadata/project_settings.config'))
    assert all('gcode' not in k for k in p)
    assert p['filament_colour']==[COLOR] and p['filament_type']==['PETG']
    assert p['printer_settings_id']==MACHINE
    assert p['wall_loops']=='4' and p['sparse_infill_pattern']=='gyroid' and p['sparse_infill_density']=='15%'
    assert p['enable_support']=='0' and p['xy_hole_compensation']=='0'
    settings=ET.fromstring(z.read('Metadata/model_settings.config'))
    root=ET.fromstring(z.read('3D/3dmodel.model'))
    for e in root.iter():e.tag=e.tag.rsplit('}',1)[-1]
    assert len(root.findall('build/item'))==1 and len(root.findall('resources/object'))==2
    assert len(settings.findall('object'))==1 and len(settings.findall('plate'))==1
    xfm=[float(x) for x in root.find('build/item').get('transform').split()]
    assert xfm==[1,0,0,0,1,0,0,0,1,X,Y,0]
    mesh=root.find('resources/object/mesh')
    vs=[tuple(float(u.get(k)) for k in ['x','y','z']) for u in mesh.find('vertices')]
    data=(HOME/(NAME+'.stl')).read_bytes()
    assert len(mesh.find('triangles'))==struct.unpack_from('<I',data,80)[0]
    for j,f in enumerate(mesh.find('triangles')):
        xyz=vs[int(f.get('v1'))]+vs[int(f.get('v2'))]+vs[int(f.get('v3'))]
        assert struct.pack('<9f',*xyz)==data[96+50*j:132+50*j]
    print(len(mesh.find('triangles')), '面原样，无旋转，无机器指令。')
def slice_code(source):
    if source.name.endswith('.gcode.3mf'):
        return source
    # 只在临时目录展开机型指令，切片结果仅用于验证，工程不绑定设备和料槽。
    profile = machine_profile(source.parent/'resources/profiles/BBL/machine', MACHINE)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        shutil.copyfile(PROJECT, Path(tmp)/'board.3mf')
        (Path(tmp)/'machine.json').write_text(json.dumps(profile), encoding='utf-8')
        subprocess.run([source, '--load-settings', 'machine.json', '--nozzle-volume-type', 'Standard,Standard',
                        '--slice', '0', '--export-3mf', 'plate.gcode.3mf', 'board.3mf'],
                       cwd=tmp, check=True, timeout=180)
        return (Path(tmp)/'plate.gcode.3mf').read_bytes()

src=slice_code(Path(sys.argv[1]).resolve(strict=True))
with ZipFile(io.BytesIO(src) if isinstance(src,bytes) else src) as z:
    s=json.loads(z.read('Metadata/project_settings.config'))
    for k in ['wall_loops','layer_height','initial_layer_print_height','sparse_infill_pattern',
              'sparse_infill_density','enable_support','enable_prime_tower','filament_settings_id',
              'filament_colour','filament_type','printer_settings_id','curr_bed_type',
              'xy_hole_compensation','elefant_foot_compensation']:
        assert s[k]==p[k],(k,s[k],p[k])
    results=ET.fromstring(z.read('Metadata/slice_info.config'))
    plate=results.find('plate')
    assert len(results.findall('plate'))==1
    meta={p.get('key'):p.get('value') for p in plate.findall('metadata')}
    assert meta['outside']=='false' and meta['support_used']=='false'
    assert len(plate.findall('object'))==1 and plate.find('object').get('skipped')=='false'
    assert len(plate.findall('filament'))==1 and plate.find('filament').get('color')==COLOR
    print('警告',[w.attrib for w in plate.findall('warning')])
    a=z.read('Metadata/plate_1.gcode').decode()
print(a.split('; HEADER_BLOCK_END')[0])
header,*layers=a.split('; CHANGE_LAYER')
assert len(layers)==LAYERS
assert '; FEATURE: Support' not in a and '; FEATURE: Prime tower' not in a
print('刀路类型',sorted(set(re.findall(r'^; FEATURE: (.*)$',a,re.M))))
for index,section in enumerate([header,*layers]):
    commands=re.findall(r'^T\d{2,}.*$',section,re.M)
    if commands:
        print('头部' if index==0 else f'第 {index} 层及其后',commands)
tool=re.findall(r'^T([0-9])\s*$',header,re.M)[-1]
x,y=0.,0.
wid=.42
feature=''
def arc(cmd,data,x,y,nx,ny):
    u,v=x+data['I'],y+data['J']
    r=hypot(x-u,y-v)
    t0=atan2(y-v,x-u)
    t1=atan2(ny-v,nx-u)
    if cmd=='G2' and t1>t0:t1-=2*pi
    if cmd=='G3' and t1<t0:t1+=2*pi
    m=ceil(abs(t1-t0)*r/.1)+1
    return [(u+r*cos(t0+(t1-t0)*j/m),v+r*sin(t0+(t1-t0)*j/m)) for j in range(1,m)]+[(nx,ny)]
views=[]
spans=[]
for i,layer in enumerate(layers,1):
    assert abs(float(re.search(r'; Z_HEIGHT: ([.\d]+)',layer).group(1))-LAYER_HEIGHT*i)<1.e-4
    segments=[]
    for line in layer.splitlines():
        if re.fullmatch('T[0-9]',line):tool=line[1]
        if line.startswith('; FEATURE: '):feature=line[11:].strip()
        if line.startswith('; LINE_WIDTH: '):wid=float(line.split()[-1])
        if not re.match(r'^G[123] ',line):continue
        data={k:float(v) for k,v in re.findall(r' ([XYEIJ])([-.\d]+)',line)}
        nx,ny=data.get('X',x),data.get('Y',y)
        if data.get('E',0)>0 and ('X' in data or 'Y' in data) and feature!='Custom':
            assert tool=='0'
            points=arc(line[:2],data,x,y,nx,ny) if 'I' in data else [(nx,ny)]
            for a,b in points:
                segments.append((x-X,y-Y,a-X,b-Y,wid,feature))
                x,y=a,b
        x,y=nx,ny
    assert segments
    xs,ys,*_=zip(*segments)
    assert max(map(abs,xs))<W/2+.1 and max(map(abs,ys))<H/2+.1
    holes=[]
    # 所有挤出段距长圆孔中心线的最小距离，扣除半线宽，可检出边缘或两端的跨孔路径。
    arr=np.array([s[:5] for s in segments])
    paths=shapely.linestrings(arr[:,:4].reshape((-1,2,2)))
    for center in (-PITCH/2,PITCH/2):
        h=(SLOT_H-SLOT_W)/2
        axis=shapely.LineString([(center,-h),(center,h)])
        free=np.min(shapely.distance(paths,axis)-arr[:,4]/2)
        assert free>SLOT_W/2-.12,(i,center,free)
        xx=[(x+(p-x)*(-y)/(q-y)-center,w) for x,y,p,q,w,f in segments if (y<=0<q or q<=0<y)]
        lo,w1=max((X,w) for X,w in xx if X<0)
        hi,w2=min((X,w) for X,w in xx if X>0)
        assert abs(hi+lo)<.15
        span=hi-lo-(w1+w2)/2
        expected=SLOT_W+(2*float(p['elefant_foot_compensation']) if i==1 else 0)
        assert abs(span-expected)<.15,(i,center,span)
        holes.append(round(span,3))
    spans.append(holes)
    if i in (1,2,LAYERS//2,LAYERS):print('层',i,'孔中线净空估计',holes,'挤出段',len(segments))
    if i in (1,LAYERS//2,LAYERS):views.append((i,segments))
print(f'{LAYERS} 层全有挤出，两孔均贯通。第 2 层至末层中线净空范围',
      np.min(spans[1:]),np.max(spans[1:]))
im=Image.new('RGB',(1616,660),'#f9fbfc')
d=ImageDraw.Draw(im)
face=font(23)
for n,(i,segments) in enumerate(views):
    tmp=Image.new('RGB',(1536,1536),'#f0f4f7')
    di=ImageDraw.Draw(tmp)
    for x,y,u,v,w,k in segments:
        if abs(x+PITCH/2)>15 and abs(u+PITCH/2)>15:continue
        color={'Outer wall':'#126666','Inner wall':'#39a69a','Sparse infill':'#cf7c35'}.get(k,'#98acbd')
        di.line((768+(x+PITCH/2)*64,768-y*64,768+(u+PITCH/2)*64,768-v*64),fill=color,width=max(1,round(64*w*.81)))
    im.paste(tmp.resize((512,512),Image.Resampling.LANCZOS),(24+528*n,95))
    label=['正面贴床','孔壁','背面'][n]
    d.text((24+528*n,42),f'第 {i} 层    {label}',fill='#123554',font=face)
im.save(HOME/'bambu_paths.png')
