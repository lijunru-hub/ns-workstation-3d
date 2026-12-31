"""单件双面直孔试装板，单位 mm。外形 72 × 44 × 5 mm，正面 Z=0。
贯通长圆孔 5.32 × 15.32，中心 X=±20、Y=0，两面直壁、外角 R3。
以 Bambu H2D 单色 PETG Basic 预设生成可编辑项目，无机器控制指令。
用法 python pack_board.py，或 --profile 参考.3mf --stl board_straight.stl。
"""
from pathlib import Path
import json, argparse, struct
from zipfile import ZipFile, ZIP_DEFLATED

from board import HOME as ROOT, NAME as STEM, W, H as D, T as H

NAME = "双面直孔试装板"
X, Y = 175, 160
COLOR = '#279297'
XML = '<?xml version="1.0" encoding="UTF-8"?>'
HEADER = XML + '<model unit="millimeter" xml:lang="zh-CN" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">'
CONTENT = XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="application/octet-stream"/></Types>'
RELS = XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'


def profile(path):
    with ZipFile(path) as src:
        p=json.loads(src.read('Metadata/project_settings.config'))
    assert p['printer_settings_id']=='Bambu Lab H2D 0.4 nozzle'
    assert p['filament_settings_id']==['Bambu PETG Basic @BBL H2D 0.4 nozzle']
    p={k:v for k,v in p.items() if 'gcode' not in k}
    p.update(filament_colour=[COLOR],enable_support='0',enable_prime_tower='0',
             enable_tower_interface_features='0',flush_into_support='0',flush_into_infill='0',
             flush_into_objects='0',flush_volumes_matrix=['0','0'],flush_volumes_vector=['140']*4,
             layer_height='0.2',initial_layer_print_height='0.2',wall_loops='4',
             sparse_infill_density='15%',sparse_infill_pattern='gyroid',
             brim_type='no_brim',print_sequence='by layer',default_filament_profile=p['filament_settings_id'])
    return p


def mesh(path):
    """精确读取二进制 STL 的 float32 顶点并按原面序共享索引。"""
    data=path.read_bytes()
    count=struct.unpack_from('<I',data,80)[0]
    assert len(data)==84+50*count
    points,faces={},[]
    for xyz in struct.iter_unpack('<12x9f2x',memoryview(data)[84:]):
        a,b,c=[points.setdefault(xyz[j:j+3],len(points)) for j in (0,3,6)]
        faces.append(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>')
    verts=''.join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x,y,z in points)
    x,y,z=zip(*points)
    depth=max(y)-min(y)
    assert abs(max(x)-min(x)-W)<0.001 and abs(depth-D)<0.001 and min(z)==0 and max(z)==H
    return ('<mesh><vertices>'+verts+'</vertices><triangles>'+''.join(faces)+'</triangles></mesh>',
            (min(x)+max(x))/2,(min(y)+max(y))/2)


def tags(**values):
    return ''.join(f'<metadata key="{k}" value="{v}"/>' for k,v in values.items())


def pack(stl,template):
    p=profile(template)
    body,dx,dy=mesh(stl)
    assert abs(dx)<1e-4 and abs(dy)<1e-4
    m=[HEADER,f'<metadata name="Application">BambuStudio-{p["version"]}</metadata>',
       f'<metadata name="BambuStudio:3mfVersion">1</metadata><metadata name="Title">{NAME}</metadata>',
       f'<resources><basematerials id="3"><base name="PETG Basic" displaycolor="{COLOR}FF"/></basematerials>',
       f'<object id="1" name="{NAME}" type="model" pid="3" pindex="0">{body}</object>',
       f'<object id="2" name="{NAME}" type="model"><components><component objectid="1"/></components></object>',
       f'</resources><build><item objectid="2" transform="1 0 0 0 1 0 0 0 1 {X} {Y} 0"/></build></model>']
    props=tags(name=NAME,extruder=1)
    cfg=[XML,'<config>',f'<object id="2">{props}<part id="1" subtype="normal_part">{props}</part></object>',
         '<plate>',tags(plater_id=1,locked='false'),'<model_instance>',
         tags(object_id=2,instance_id=0,identify_id=1),'</model_instance></plate></config>']
    out=ROOT/(STEM+'.3mf')
    with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=5) as z:
        z.writestr('[Content_Types].xml',CONTENT)
        z.writestr('_rels/.rels',RELS)
        z.writestr('3D/3dmodel.model',''.join(m))
        z.writestr('Metadata/model_settings.config',''.join(cfg))
        z.writestr('Metadata/project_settings.config',json.dumps(p,ensure_ascii=False))
    print(out,out.stat().st_size)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    # 仅沿用上次 PETG 预设。模型、装配层级和项目文件均由本版 STL 重新生成。
    preset=ROOT.parent/'r1-two'/'board_R1.3mf'
    a.add_argument('--profile',type=Path,default=preset if preset.exists() else ROOT/(STEM+'.3mf'))
    a.add_argument('--stl',type=Path,default=ROOT/(STEM+'.stl'))
    args=a.parse_args()
    pack(args.stl,args.profile)
