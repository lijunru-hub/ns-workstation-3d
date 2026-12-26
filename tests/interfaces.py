"""在旧板真实几何上验证背柱定位和全套板挂件的装配路径。单位为 mm。"""
import sys
from pathlib import Path
import numpy as np
import trimesh
import manifold3d as m
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'cad'))
import peg, rail

def solid(mesh):
    part=m.Manifold(m.Mesh(mesh.vertices.astype('f4'),mesh.faces.astype('u4')))
    assert part.status()==m.Error.NoError
    return part

def check():
    original=trimesh.load_mesh(root/'old_stl'/'3000.stl',process=False)
    board=trimesh.load_mesh(root/'models'/'board.stl',process=False)
    # 原始坐标到打印坐标仅旋转，不重构长孔或背钩。
    assert np.allclose(board.triangles, original.triangles[:,:,[1,0,2]]*[1,1,-1],rtol=0,atol=1e-5)
    parts=rail.build()
    link=solid(parts['join']).translate((120,-230,0))
    for x in (0,240):
        p=solid(parts['board']).translate((x,0,0))
        assert abs((p^link).volume())<1e-5
        gap=link.min_gap(p,1)
        print('柱与连片最小间隙',gap)
        assert .2<gap<.3
    peg.check_fit()

if __name__=='__main__': check()
