"""回读直孔整板和横竖夹 STL。单位 mm，夹口 5.1，板厚 5，背后按 3 净空，实心线径取上限 4.5。"""
import json
import numpy as np
import trimesh

from interfaces import root, peg, solid, mounted, STEP, APPROACH, PULL, EPS
from peg_fit import CLIP_MOUTH, THICK
import clips

BOARD_GAP = (CLIP_MOUTH - THICK)/2  # 仅理线夹居中前后各 0.05
MIN_BOUND = BOARD_GAP / 2
WIRE_GAP = 0.2  # 线与槽的单侧间隙要求保持不变，独立于夹板口


def sweep(corners):
    """保留转折点，每段均匀采样，最大步长 0.09。"""
    points = [corners[0]]
    for start, end in zip(corners, corners[1:]):
        count = int(np.ceil(np.linalg.norm(np.subtract(end, start)) / STEP))
        points.extend(np.linspace(start, end, count + 1)[1:])
    return points


def cable_path(key, part):
    # 128 边形外切真实圆，不能靠低面数把线变细。长度跨过夹子的两个端面。
    n = 128
    cable = trimesh.creation.cylinder(radius=clips.WIRE/2/np.cos(np.pi/n), height=32, sections=n)
    if key == 'cliph':
        cable.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2, (0, 1, 0)))
        path = [(0, -20, -peg.BOARD_T/2), (0, -clips.H_AXIS, -peg.BOARD_T/2),
                (0, -clips.H_AXIS, clips.DEPTH)]
    else:
        cable.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2, (1, 0, 0)))
        path = [(clips.V_AXIS, -7, -12), (clips.V_AXIS, -7, clips.DEPTH)]
    wire = solid(cable)
    assert abs((part ^ wire.translate(path[0])).volume()) < EPS
    gap = min(part.min_gap(wire.translate(pos), 0.5) for pos in sweep(path))
    # 推入和下放时线随夹子移动。连同最粗线身也始终在板面之前。
    assert wire.translate(path[-1]).bounding_box()[2] > WIRE_GAP
    assert gap - STEP/2 > WIRE_GAP + EPS, (key, gap)
    return gap


def check_motion(board, part, path, holes):
    """相邻样本之间离最近端点最多半步。余量不足的区间再等分为四段，步长缩至 0.0225。"""
    nearest, bound, extra = 0.5, 0.5, 0
    # 同一姿态在各孔位复用，先按 0.09 mm 步长覆盖整段。
    gaps = np.array([[board.min_gap(pose.translate(pos), 0.5) for pos in holes]
                     for pose in (part.translate(delta) for delta in path)])
    nearest = gaps.min()
    for i, (start, end) in enumerate(zip(path, path[1:])):
        length = np.linalg.norm(np.subtract(end, start))
        for pos, gap in zip(holes, np.minimum(gaps[i], gaps[i+1])):
            if gap - length/2 <= MIN_BOUND + EPS:
                for delta in np.linspace(start, end, 5)[1:-1]:
                    gap = min(gap, board.min_gap(part.translate(delta).translate(pos), 0.5))
                    extra += 1
                nearest = min(nearest, gap)
                bound = min(bound, gap - length/8)
            else:
                bound = min(bound, gap - length/2)
    return nearest, bound, extra


def check():
    manifest = json.loads((root/'models'/'manifest.json').read_text(encoding='utf8'))
    board = solid(mounted('board', manifest))
    holes = [(x, -y, 0) for x in range(-100, 101, 20) for y in range(20, 221, 20)
             if (x+y) % 40 == 20]
    path = sweep([(0, peg.RAISE, APPROACH), (0, peg.RAISE, 0), (0, 0, 0)])
    assert len(holes) == 60 and len(path) == 181
    assert abs(clips.GAP - BOARD_GAP) < EPS and abs(peg.BOARD_T - THICK) < EPS
    for key in ('cliph', 'clipv'):
        assert manifest[key]['throat'] == CLIP_MOUTH
        part = solid(mounted(key, manifest))
        wire_gap = cable_path(key, part)
        # 正面开始、与板垂直推入，再平移下落。各段 Z 极值必在端点处。
        zmin = part.bounding_box()[2]
        assert zmin + APPROACH > BOARD_GAP
        rear = -peg.BOARD_T - zmin - min(p[2] for p in path)
        assert abs(rear - 2.05) < EPS and clips.SPACE - rear >= 0.95-EPS
        assert clips.SPACE - rear - BOARD_GAP >= 0.9-EPS  # 压至板面时多走了 0.05
        gap, bound, extra = check_motion(board, part, path, holes)
        assert abs(gap - BOARD_GAP) < EPS and bound > MIN_BOUND + EPS, (key, gap, bound)
        for pos in holes:
            seated = part.translate(pos)
            assert abs((board ^ seated).volume()) < EPS
            assert (board ^ seated.translate((0, 0, PULL))).volume() > 0.01
        print(f'{key} | {len(holes)} 孔 × {len(path)} 点，加密 {extra} 点，'
              f'板间隙 {gap:.4f}，下界 {bound:.4f}，'
              f'线间隙 {wire_gap:.4f}，下界 {wire_gap-STEP/2:.4f}，'
              f'板后伸出 {rear:.2f}，余 {clips.SPACE-rear:.2f}，直拔有阻挡。', flush=True)


if __name__ == '__main__':
    check()
