"""双面直孔试板与相邻 fit-four 文件夹内四件旧 STL 的数字装配，单位 mm。

板 72 × 44 × 5、外角 R3，孔 5.32 × 15.32，孔心距 40，两面直壁。
试件 54 × 18，双颈宽 4.8，背舌厚 2，夹口 5.3、5.2、5.1、5.5。
回读两侧的真实网格，不推算打印偏差、摩擦、回弹力或使用手感。
"""
import sys
from pathlib import Path

import manifold3d as m
import numpy as np
from board import W as WIDTH, H as HEIGHT, T as THICK, SLOT_W, SLOT_H, PITCH, NAME

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'fit-four'
sys.path.insert(0, str(OLD))
import fit_check as old

SLOT = np.array([SLOT_W, SLOT_H])
PAIRS = [(0, 0, 0)]
EPS = 1e-5
BIAS = 0.18  # 弹片款额外复核一个向使用者平移的路径，背舌与板背留 0.07


def read_board():
    # 打印时正面贴床。绕 Y 轴翻转 180° 到装配坐标，正面 Z=0，背面 Z=-5。
    board = old.read_stl(HERE/(NAME+'.stl'), [[-1, 0, 0, 0], [0, 1, 0, 0],
                                              [0, 0, -1, 0], [0, 0, 0, 1]])
    bounds = [-WIDTH/2, -HEIGHT/2, -THICK, WIDTH/2, HEIGHT/2, 0]
    assert np.allclose(board.bounding_box(), bounds, rtol=0, atol=EPS)
    for depth in (THICK-.001, THICK/2, .001):
        loops = board.slice(-depth).to_polygons()
        holes = [p for p in loops if np.ptp(p[:, 0]) < PITCH/2]
        assert len(holes) == 2 and len(loops) == 3, depth
        for sign, p in zip((-1, 1), sorted(holes, key=lambda h: h[:, 0].min())):
            center = (p.min(0)+p.max(0))/2
            assert np.allclose(center, [sign*PITCH/2, 0], atol=0.01), center
            assert np.allclose(np.ptp(p, 0), SLOT, atol=0.003), (depth, np.ptp(p, 0))
    return board


def root_sweep(board, root, target, level=0):
    # 直孔边靠近扣根。整段凸包可能填平凹圆角，必要时只沿板厚细分扣根后
    # 再取端点凸包。两段均为纯平移，因此包络涵盖连续全程，不靠离散采样。
    top = root.translate((0, old.LIFT, 0))
    start = top.translate((0, 0, old.APPROACH))
    bounds = np.array([board.min_gap(m.Manifold.batch_hull([top, pose]), 0.5)
                       for pose in (start, root)])
    if min(bounds) >= target:
        return bounds
    assert level < 8, ('扣根包络未通过', bounds, root.bounding_box())
    box = root.bounding_box()
    pieces = root.split_by_plane(old.Z_AXIS, (box[2]+box[5])/2)
    assert all(not p.is_empty() and p.status() == m.Error.NoError for p in pieces)
    return np.min([root_sweep(board, p, target, level+1) for p in pieces], axis=0)


def travel(board, hook, gap, offset):
    # 背舌和颈部的连续包络。另用原网格实测扣根前后干涉，避免凸包给出假阳性。
    push, drop = old.sweep_envelopes(hook, gap)
    shift = (0, 0, offset)
    rear = [min(board.min_gap(v.translate(shift), 0.5) for v in stage[:-1]) for stage in (push, drop)]
    target = gap-offset-old.RESERVE
    assert min(rear) >= target, ('背舌或颈部', rear)
    if not offset:
        return rear
    root = hook.trim_by_plane(old.Z_AXIS, -1.15).translate(shift)
    root_bounds = root_sweep(board, root, 0.01)
    # 被剔除的正面止挡、面壁和刻字始终在 Z >= gap-CUT，板的最高点为 0。
    return np.minimum(np.minimum(rear, root_bounds), gap+offset-old.CUT)


def root_depth(board, solid, lift, shift):
    # 只取板前端的交叠。沿板法向测量最深处，不把它当作实物装配需要的弹性变形。
    root = solid.trim_by_plane(old.Z_AXIS, -1.15).translate((0,lift,shift))
    hit = board ^ root
    assert hit.status() == m.Error.NoError
    if hit.volume() < EPS:
        return 0.
    zmin,zmax=hit.bounding_box()[2::3]
    assert -1.15 < zmin < 0 and abs(zmax)<EPS
    return -zmin


def check_case(board, name, mouth):
    gap = (mouth-THICK)/2
    spring = name.startswith('spring')
    part = old.read_stl(OLD/(name+'.stl'), [[1, 0, 0, 0], [0, 0, -1, old.TOP],
                                           [0, 1, 0, 0], [0, 0, 0, 1]])
    # 每扣取三条截线，核对实际夹口、板厚与直拔时的相交长度。
    widths, overlap = old.mouth_and_pull(board, part, PAIRS, gap)
    near = part.trim_by_plane((0, 0, -1), -gap+old.CUT)
    rear, depths, volumes, contact, biased = [], [], [], [], []
    for side in (-1, 1):
        # 只有弹片款排除中央柔性区。硬扣按中心左右平分，整个刚体均纳入。
        plane = (side, 0, 0)
        mask = old.MASK_X if spring else 0
        hook = near.trim_by_plane(plane, mask)
        rear.append(travel(board, hook, gap, 0))
        # 用实际网格另查下放终点和前拉。仅裁去 Z>1 的面板，该部分不会碰板。
        solid = part.trim_by_plane(plane, mask).trim_by_plane((0, 0, -1), -1)
        # 三档硬扣即使贴住板背仍受阻，整段路径不能报告为通过。
        # 对比直推终点、下放途中及终点，再查背舌刚好贴住板背的极限位置。
        samples = [root_depth(board, solid, lift, 0) for lift in (old.LIFT,old.LIFT/2,0)]
        assert min(samples)>0
        depths.append(samples+[root_depth(board,solid,0,gap)])
        touch = solid.translate((0, 0, gap))
        if spring:
            assert abs((board ^ touch).volume()) < EPS
            biased.append(travel(board, hook, gap, BIAS))
        else:
            assert depths[-1][-1]>0 and (board ^ touch).volume()>EPS
        volumes.append((board ^ solid.translate((0, 0, old.PULL))).volume())
        assert volumes[-1] > 0.01, (name, side)
        # 在板背和后舌内表面各向实体内微移 0.000001，求平面可接触投影。
        # 这是假定刚体平行且向外移动 gap 后的面积，不代表受力后的真实接触。
        area = (board.slice(-THICK+1e-6) ^ solid.slice(-THICK-gap-1e-6)).area()
        assert area > 0
        contact.append(area)
    push, drop = np.floor((np.minimum.reduce(rear)-EPS)*1e4)/1e4
    top, mid, end, limit = np.max(depths,axis=0)
    print(f'{name} 左右夹口 {widths[0]:.3f}/{widths[1]:.3f}，仅颈部与背舌的推入、下放间隙'
          f'下界 {push:.4f}/{drop:.4f}。居中推入终点、下放中点、下放终点的扣根轴向干涉'
          f' {top:.4f}/{mid:.4f}/{end:.4f}，背舌贴板时仍有 {limit:.4f}。'
          f'名义贴背投影每扣约 {min(contact):.2f} mm²，假设已就位，直拔 {old.PULL:g} 两侧均受阻，'
          f'每扣干涉体积至少 {min(volumes):.3f} mm³，截线干涉长度最小 {overlap:.3f}。',
          flush=True)
    if spring:
        old.tips(board, part, PAIRS)
        print(f'仅弹片款，向人侧偏 {BIAS:.2f} 后，刚体部分连续直推和下放间隙均 ≥ 0.01。'
              f'两条弹片中心接触带全程有实心板面。按法向位移估算，'
              f'此路径下放压入 {old.PROTRUSION-BIAS:.2f}，背舌触板后预压 {old.PROTRUSION-gap:.2f}。'
              '弹片未纳入刚性间隙，需实测装拆及抗晃效果。')


if __name__ == '__main__':
    panel = read_board()
    print('双面直孔试板与旧试件。以下单位 mm，干涉按刚体计算，不代表实物手感。')
    for case in old.CASES:
        check_case(panel, *case)
