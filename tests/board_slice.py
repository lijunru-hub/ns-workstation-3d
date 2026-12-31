"""正式洞洞板的刀路回归。运行 python tests/board_slice.py [prusa-slicer 路径]。

打印态单位 mm。板面 240 × 240 × 5，整孔 5.32 × 15.32，邻排错开 20。
背钩总高 17.5，三段各宽 35，钩唇下表面 Z=14.5，Y 从 2 至 3.6。
沿用 tests/slice.py 的工艺，仅作离线几何检查，临时刀路不可用于开印。
"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
import shapely as sh

MODELS = Path(__file__).resolve().parents[1] / 'models'
SIDE, THICK, HEIGHT, STEP = 240, 5, 17.5, 20
SLOT_W, SLOT_H = 5.32, 15.32
BED, LAYER, NOZZLE = 256, 0.2, 0.4
OFFSET = (BED - SIDE) / 2
HOOK_X, HOOK_W, ROOT_D = [42.5, 120, 197.5], 35, 7
LIP_Y, LIP_Z = 2.8, 14.5
TOL = 0.12  # 路径离散及线宽估算的容许偏差，不代表实物精度。

# 轴线端点是两个半圆的圆心。按相同规则加入左右边缘的半孔。
CENTERS = np.array([(x, y) for y in range(STEP, SIDE, STEP)
                    for x in range(0, SIDE + 1, STEP) if (x + y) % (2 * STEP) == STEP])
FULL = (CENTERS[:, 0] > 0) & (CENTERS[:, 0] < SIDE)
AXES = sh.linestrings(CENTERS[:, None, :] + np.array([[0, -1], [0, 1]]) * (SLOT_H - SLOT_W) / 2)
SLOTS = sh.STRtree(AXES)
# 每段钩唇避开两端 1.5，沿宽度每隔 1 检查支撑界面及其正上方的唇底刀路。
LIPS = sh.STRtree(sh.points([(x + d, LIP_Y) for x in HOOK_X for d in range(-16, 17)]))


def layers(code):
    """PrusaSlicer 默认绝对坐标和绝对挤出量。换层后线宽和类型会沿用上一段。"""
    header, *chunks = code.split(';LAYER_CHANGE')
    assert 'M82' in header and 'G90' in header and not re.search(r'^(M83|G91|G[23])\b', code, re.M)
    x = y = e = width = 0.
    kind = ''
    for chunk in chunks:
        z = float(re.search(r'^;Z:([.\d]+)', chunk, re.M)[1])
        paths, kinds = [], []
        for line in chunk.splitlines():
            if line.startswith(';TYPE:'):
                kind = line[6:]
            elif line.startswith(';WIDTH:'):
                width = float(line[7:])
            elif line.startswith('G92 E'):
                e = float(line[5:].split()[0])
            elif line.startswith(('G0 ', 'G1 ')):
                data = {k: float(v) for k, v in re.findall(r' ([XYE])([-.\d]+)', line.split(';')[0])}
                u, v, w = data.get('X', x), data.get('Y', y), data.get('E', e)
                if w > e and (x, y) != (u, v) and kind not in ('Custom', 'Skirt/Brim'):
                    assert kind and width > 0
                    paths.append((x - OFFSET, y - OFFSET, u - OFFSET, v - OFFSET, width))
                    kinds.append(kind)
                x, y, e = u, v, w
        assert paths, ('空层', z)
        yield z, np.array(paths), np.array(kinds)


def clearances(z, paths, lines, in_plate):
    # 按每条挤出线的半线宽向内扣除，整条轴线均需留空，含圆端、半孔及支撑。
    radius = paths[:, 4] / 2
    a, b = SLOTS.query(lines, predicate='dwithin', distance=SLOT_W / 2 + TOL + radius)
    free = np.full(len(CENTERS), np.inf)
    np.minimum.at(free, b, sh.distance(lines[a], AXES[b]) - radius[a])
    assert free.min() >= SLOT_W / 2 - TOL, ('刀路侵入孔内', z, CENTERS[free.argmin()], free.min())
    if not in_plate:
        return
    # 再量孔心横截线的左右壁，防止扩口、偏心、漏打或边缘缺失。
    widths = []
    x, y, u, v, _ = paths.T
    for row in range(STEP, SIDE, STEP):
        hit = (y > row) != (v > row)
        cross = x[hit] + (u[hit] - x[hit]) * (row - y[hit]) / (v[hit] - y[hit])
        for cx in CENTERS[CENTERS[:, 1] == row, 0]:
            sides = []
            for sign in (-1, 1):
                if not 0 <= cx + sign <= SIDE:
                    continue
                dx = (cross - cx) * sign
                gap = (dx - radius[hit])[dx > 0].min()
                assert abs(gap - SLOT_W / 2) <= TOL, ('孔壁异常', z, cx, row, sign, gap)
                sides.append(gap)
            if len(sides) == 2:
                widths.append(sum(sides))
    assert len(widths) == FULL.sum() == 60 and (~FULL).sum() == 12
    return widths


def check(code):
    plate, model, support = {}, [], []
    underside = np.full(len(LIPS), np.inf)
    interface = np.zeros(len(LIPS))
    for index, (z, paths, kinds) in enumerate(layers(code), 1):
        lines = sh.linestrings(paths[:, :4].reshape(-1, 2, 2))
        body = ~np.char.startswith(kinds, 'Support')
        if body.any():
            model.append(z)
        if not body.all():
            support.append(z)
            # 支撑网格可向钩根外扩，整条线段都必须落在同一段钩附近。
            xy = paths[~body, :4].reshape(-1, 2, 2)
            dx = np.abs(xy[:, :, 0, None] - HOOK_X).max(axis=1).min(axis=1)
            assert np.all(dx <= HOOK_W / 2 + 4) and np.all(np.abs(xy[:, :, 1] - ROOT_D / 2) <= ROOT_D / 2 + 4)
        if index == 1:
            assert z == LAYER and {'Solid infill', 'External perimeter'} <= set(kinds)
            # 首层挤出外包络必须覆盖整板。
            xy = paths[body, :4].reshape(-1, 2, 2)
            half = paths[body, 4, None, None] / 2
            assert np.allclose((xy - half).min((0, 1)), 0, atol=TOL)
            assert np.allclose((xy + half).max((0, 1)), SIDE, atol=TOL)
        in_plate = body.any() and z <= THICK
        widths = clearances(z, paths, lines, in_plate)
        if in_plate:
            plate[z] = widths
        if LIP_Z - 1 <= z <= LIP_Z + 1:
            for mask, heights, op in [(kinds == 'Support material interface', interface, np.maximum),
                                      (body, underside, np.minimum)]:
                if mask.any():
                    _, j = LIPS.query(lines[mask], predicate='dwithin', distance=paths[mask, 4] / 2 + 0.05)
                    op.at(heights, j, z)
    # 支撑的层高与模型可能不同，按 Z 分开统计，避免把支撑层算作板厚。
    assert np.allclose(model, np.arange(1, len(model) + 1) * LAYER)
    assert abs(model[-1] - HEIGHT) <= LAYER / 2 + 1e-5 and len(plate) == round(THICK / LAYER)
    # 根据相邻刀路的高度判断有无邻近支撑，实际桥接线厚度和料丝下垂另计。
    gap = underside - LAYER - interface
    assert np.all((gap > 0) & (gap <= 2 * LAYER + 1e-5)), ('唇底支撑间距', gap.reshape(3, -1))
    print(f'{len(model)} 个模型层，含支撑共 {index} 个 Z 高度，支撑 Z={min(support):g}–{max(support):g}')
    print(f'首层 {SIDE} × {SIDE}，板体 {len(plate)} 层 × 72 孔位畅通，整孔中心线估算净宽 '
          f'{np.min(list(plate.values())):.3f}–{np.max(list(plate.values())):.3f} mm')
    print(f'三段钩唇下各 {len(LIPS)//3} 点，支撑界面最高 Z={interface.max():g}，'
          f'钩唇最早刀路 Z={underside.min():g}')
    return model, plate


if __name__ == '__main__':
    exe = sys.argv[1] if len(sys.argv) > 1 else 'prusa-slicer'
    (project,) = (MODELS / 'color').glob('board_*.3mf')
    with tempfile.TemporaryDirectory() as work:
        target = Path(work) / 'board.gcode'
        results = []
        for src in (MODELS / 'board.stl', project):
            print(src.name, flush=True)
            cmd = [exe, '--export-gcode', '--center', f'{BED/2:g},{BED/2:g}',
                   '--bed-shape', f'0x0,{BED}x0,{BED}x{BED},0x{BED}', '--nozzle-diameter', str(NOZZLE),
                   '--layer-height', str(LAYER), '--first-layer-height', str(LAYER), '--perimeters', '4',
                   '--fill-density', '20%', '--brim-width', '0', '--support-material',
                   '--support-material-threshold', '36', '--output', str(target), str(src)]
            proc = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            assert not proc.returncode and not re.search(r'warning|error', proc.stdout, re.I), proc.stdout
            results.append(check(target.read_text()))
            target.unlink()
        assert results[0][0] == results[1][0]
        assert np.allclose(list(results[0][1].values()), list(results[1][1].values()), atol=0.01)
