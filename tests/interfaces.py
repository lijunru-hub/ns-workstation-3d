"""在旧板真实几何上验证背柱定位和全套板挂件的装配路径。单位为 mm。"""
import json
import sys
from pathlib import Path
import numpy as np
import trimesh
import manifold3d as m
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'cad'))
import peg, rail
from skadis import mounted

# 短钩上孔定位，板上 40 mm 同列孔距，抬高 7.2 mm 后从前方推入。
STEP, APPROACH, PULL = 0.09, 9.0, 0.4
# 5.2 纯硬扣夹住 5 厚板，居中时前后各 0.10。半步 0.045，保守下界须过 0.05。
BOARD_GAP, MIN_BOUND, EPS = 0.10, 0.05, 1e-5

def solid(mesh):
    part=m.Manifold(m.Mesh(mesh.vertices.astype('f4'),mesh.faces.astype('u4')))
    assert part.status()==m.Error.NoError
    return part


def check_short_hook():
    manifest = json.loads((root/'models'/'manifest.json').read_text(encoding='utf8'))
    ref = manifest['shorthook']
    assert ref['pegs'] == [0, 0] and ref['pegY'] == [0, -peg.PITCH]
    board = solid(mounted('board', manifest))
    hook = solid(mounted('shorthook', manifest))
    assert hook.bounding_box()[2] > -min(APPROACH, rail.BACK)
    # 只截取下半部，检查绕上孔左右偏转时确实由下销限位。
    pin = hook.trim_by_plane((0, -1, 0), peg.PITCH / 2)
    assert pin.bounding_box()[2] < -2.1
    def steps(length):
        return np.linspace(length, 0, int(np.ceil(length / STEP)) + 1)
    path = [(0, peg.RAISE, z) for z in steps(APPROACH)]
    path += [(0, y, 0) for y in steps(peg.RAISE)[1:]]
    holes = {(x, -y) for x in range(-100, 101, 20) for y in range(20, 221, 20)
             if (x+y) % 40 == 20}
    pairs = [(x, y, 0) for x, y in holes if (x, y-peg.PITCH) in holes]
    assert len(pairs) == 49
    closest = min(board.min_gap(hook.translate(delta).translate(pos), 0.5)
                  for delta in path for pos in pairs)
    # 整段刚体平移的任意时刻距最近样本至多半步。
    assert abs(closest - BOARD_GAP) < EPS and closest - STEP/2 > MIN_BOUND + EPS, closest
    for pos in pairs:
        seated = hook.translate(pos)
        assert abs((board ^ seated).volume()) < EPS
        assert (board ^ seated.translate((0, 0, PULL))).volume() > 0.01
        for angle in (-1, 1):
            assert (board ^ pin.rotate((0, 0, angle)).translate(pos)).volume() > 0.01
    print(f'双孔短挂钩 {len(pairs)} 对孔 × {len(path)} 点，最小采样间隙 {closest:.3f} mm，'
          f'全程保守下界 {closest - STEP/2:.3f} mm，上扣防直拔及下销左右限位通过。')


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
    check_short_hook()

if __name__=='__main__': check()
