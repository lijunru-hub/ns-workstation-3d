"""回读直孔整板，验证非挂孔区、背柱连片和短钩的装配路径。单位为 mm。"""
import json
import sys
from pathlib import Path
import numpy as np
import manifold3d as m
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'cad'))
import peg, rail
from skadis import THICK, mounted, original_board, slot_centers, solid

# 短钩上孔定位，板上 40 mm 同列孔距，抬高 7.2 mm 后从前方推入。
STEP, APPROACH, PULL = 0.09, 9.0, 0.4
# 5.2 纯硬扣夹住 5 厚板，居中时前后各 0.10。半步 0.045，保守下界须过 0.05。
BOARD_GAP, MIN_BOUND, EPS = 0.10, 0.05, 1e-5

# 旧板最宽的背面扩口宽 13.2，上下半圆圆心相距 10，包络半径补偿多边形弦差。
OLD_RADIUS, HALF_STRAIGHT = 6.6, 5


def check_unchanged(mesh):
    old = original_board()
    assert mesh.body_count == 1 and np.allclose(mesh.bounds, old.bounds, atol=EPS, rtol=0)

    def fixtures(part):
        # 轨道钩、四根背柱和贯穿板厚的小孔。面序及各三角形的首顶点可变化。
        t = part.triangles
        return {tuple(sorted(map(tuple, tri))) for tri in t[t[:, :, 2].min(axis=1) < -THICK]}

    assert fixtures(mesh) == fixtures(old), "背钩、背柱或柱孔几何改变"
    # 正反两面允许重新划分三角形。将新旧实体双向做差，再剔除旧孔口最大包络；
    # 剩余体积必须为零，包括四角旧半孔以外的轮廓与两侧边。
    disk = m.CrossSection.circle(OLD_RADIUS/np.cos(np.pi/128)+EPS, 128)
    slot = m.CrossSection.batch_hull([disk.translate((0, y)) for y in (-HALF_STRAIGHT, HALF_STRAIGHT)])
    mask = m.CrossSection.batch_boolean([slot.translate(p) for p in slot_centers()], m.OpType.Add)
    mask = mask.extrude(THICK).translate((0, 0, -THICK))
    before, after = solid(old), solid(mesh)
    for change in (after-before, before-after):
        outside = change-mask
        assert outside.status() == m.Error.NoError and abs(outside.volume()) < EPS, outside.volume()
    print("挂孔外几何与旧件一致，背钩、背柱、柱孔逐面通过。")


def check_short_hook(board, manifest):
    ref = manifest['shorthook']
    assert ref['pegs'] == [0, 0] and ref['pegY'] == [0, -peg.PITCH]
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
    manifest = json.loads((root/'models'/'manifest.json').read_text(encoding='utf8'))
    mesh = mounted('board', manifest)
    check_unchanged(mesh)
    board = solid(mesh)
    link = solid(mounted('join', manifest)).translate((120, -230, 0))
    for x in (0, 240):
        p = board.translate((x, 0, 0))
        assert abs((p ^ link).volume()) < EPS
        gap = link.min_gap(p, 1)
        print('柱与连片最小间隙',gap)
        assert .2 < gap < .3
    peg.check_fit()  # 保留三款挂件与旧板的对照
    check_short_hook(board, manifest)

if __name__=='__main__': check()
