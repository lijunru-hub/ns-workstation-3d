"""用网页实际生成的打印网格检查等轴测、正视和首层仰视，网格尺寸单位 mm。"""
from pathlib import Path
import json
import numpy as np
import trimesh
from build import PRE,ROOT,card,verify,TITLES,Image

pages=[]
for file in sorted((ROOT/'tests/out/param').glob('*.json'),key=lambda f:int(f.stem.split('x')[0])):
    info=json.loads(file.read_text())
    p=trimesh.Trimesh(np.array(info['p']).reshape(-1,3),np.array(info['f']).reshape(-1,3))
    verify(p,file.stem)
    assert np.allclose(p.extents,info['size']) and p.bounds[0,2]==0
    m=p.copy()
    m.vertices=(p.vertices-info['delta'])@np.array(info['rot'])
    key='paper_'+file.stem
    TITLES[key]=f"定制抽纸盒 · {len(info['pegs'])} 钩"
    pages.append(card(key,m,p))
sheet=Image.new('RGB',(1180,367*len(pages)),'white')
for i,img in enumerate(pages):
    sheet.paste(img,(0,367*i))
sheet.save(PRE/'paper-sizes.png')
