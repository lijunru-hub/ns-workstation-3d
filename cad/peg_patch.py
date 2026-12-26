"""从验证过的旧纸盒中取一个带 R1.05 根部的独立表面片。单位 mm。
钩颈 4.8 × 3.2，背板厚 5，夹口 5.5，接触矩形宽 6.9 高 5.3。
以原挂点为 X、Z 零点，盒背为 Y 零点。用于网页同步重建，不改变洞洞板。
"""
from pathlib import Path
import json
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT/"models"/"paper.stl"
ANCHOR = (119, 84, 112)
m=trimesh.load_mesh(MODEL)
x,y,z=(m.vertices-ANCHOR).T
target=(y>0)&(abs(x)<5)
patch=m.submesh([target[m.faces].any(axis=1)], append=True)
v=(patch.vertices-ANCHOR).round(4)
assert v[:,1].min()==0 and v[:,1].max()==8.5
boundary=v[v[:,1]==0]
assert sorted(map(tuple,boundary))==[(x,0,z) for x in (-3.45,3.45) for z in (-6.25,-.95)]
assert len(np.unique(v,axis=0))==len(v)
(ROOT/'src'/'pegPatch.json').write_text(json.dumps({'v':v.tolist(),'f':patch.faces.tolist()},separators=(',',':')),encoding='utf8')
