"""运行 python tests/spans.py。回读直孔整板和连片，检验跨缝安装和两个纸巾包的顶装路径。

毫米，X 右、Y 上、Z 向人。两板顶边均在 Y=0，中央接缝为 X=0。
依据各模块的挂扣坐标自动添加新款，不读取网页摆件或修改输出文件。
"""
import json
from pathlib import Path
import sys

import manifold3d as m
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cad"))
import living, novosns, peg, routing, studio
from skadis import MODELS, mounted, solid as mesh_solid

PANEL = 240.0
PULL = 0.4               # 直接外拉，验证背扣确实能挡住左右两块板
STEP = 0.10              # 5.2 夹口相对 5 厚板居中，半步 0.05 小于前后各 0.10 间隙
EPS = 1e-5
BOXES = [(180, 112, 74), (180, 105, 70)]     # 宽 × 高 × 厚
REQUIRED = {"bin", "shelf", "paper", "phone", "glasses", "reel", "comb",
            "bits", "mail", "bridge", "novosns"}


def solid(mesh, rot):
    # 先按打印朝向贴床并转换成 STL 的 float32 精度，再变换回安装坐标。
    rot = np.asarray(rot, dtype=float)
    xyz = mesh.vertices @ rot.T
    lower = xyz.min(axis=0)
    mounted = ((xyz-lower).astype("f4") + lower) @ rot
    obj = m.Manifold(m.Mesh(mounted.astype("f4"), mesh.faces.astype("u4")))
    assert obj.status() == m.Error.NoError and np.isclose(obj.volume(), mesh.volume, rtol=1e-5)
    return obj


def fixtures():
    """从打印文件复原安装姿态，单板与跨缝布局共用这一套实体。"""
    manifest = json.loads((MODELS / "manifest.json").read_text(encoding="utf8"))
    board = mesh_solid(mounted("board", manifest))
    link = mesh_solid(mounted("join", manifest)).translate((0, -230, 0))
    return board, board.translate((-PANEL/2, 0, 0)), board.translate((PANEL/2, 0, 0)), link


def hook_row(xs):
    # 板边的半孔永远不用。距顶 80 的整孔是 ±20、±60、±100；
    # 距顶 100 的整孔则是 ±40、±80、±120。
    assert len(xs) in (2, 4) and len(set(xs)) == len(xs)
    assert min(xs) < 0 < max(xs) and all(0 < abs(x) < PANEL for x in xs)
    for row in (80, 100):
        if all((abs(x) + row) % peg.PITCH == peg.PITCH / 2 for x in xs):
            return row
    raise AssertionError(f"挂扣不在同排整孔内 {xs}")


def path(row):
    def descend(length):
        return np.linspace(length, 0, int(np.ceil(length/STEP)) + 1)
    # 前伸 9 mm 时背扣已在板外。抬起后插入，再保持贴板竖直落下。
    assert 9 > peg.BOARD_T + peg.GAP + peg.TOE_T
    return ([(0, peg.RAISE-row, z) for z in descend(9)] +
            [(0, y-row, 0) for y in descend(peg.RAISE)[1:]])


def check_span(key, xs, obj, panels, link):
    row = hook_row(xs)
    steps = path(row)
    gaps = []
    for delta in steps:
        part = obj.translate(delta)
        # 两块板单独检查，避免将相接的板当成一个共面布尔体。
        gaps.append(min(fixed.min_gap(part, 0.5) for fixed in (*panels, link)))
    # 每条路径均为刚性平移，两采样点之间的最近距离变化不大于移动量。
    # 任意时刻距最近采样点至多半步，故余量扣除半步后仍为正。
    assert min(gaps) > STEP/2 + EPS, (key, min(gaps))
    seated = obj.translate(steps[-1])
    for board in panels:
        assert abs((board ^ seated).volume()) < EPS
        assert abs(board.min_gap(seated, 1) - 0.10) < EPS
        assert (board ^ seated.translate((0, 0, PULL))).volume() > 0.01
    assert abs((link ^ seated).volume()) < EPS
    print(f"{key:8}  {len(xs)} 扣  距顶 {row:3}  路径 {len(steps)} 点"
          f"  最小采样间隙 {min(gaps):.3f} mm  双侧防脱通过", flush=True)


def check_paper(obj):
    # 长方体直线下落的扫掠体就是加高的长方体，涵盖整个装入过程。
    floor = living.PAPER_TOP - living.PAPER_H + living.PAPER_BASE
    front = peg.GAP + living.PAPER_D/2
    for w, h, d in BOXES:
        assert floor + h <= living.PAPER_TOP
        start = (-w/2, floor, front-d/2)
        swept = m.Manifold.cube((w, h+living.PAPER_H, d)).translate(start)
        box = m.Manifold.cube((w, h, d)).translate(start)
        # 对齐实体底面时以带符号交叠体积判断，允许 float32 相切误差。
        assert abs((obj ^ swept.translate((0, 0.001, 0))).volume()) < EPS
        assert obj.min_gap(box, 1) < 0.001
        assert (obj ^ box.translate((0, -0.1, 0))).volume() > 1
        print(f"纸巾 {w} × {h} × {d}  顶装扫掠通过，底部有承托")


def check():
    board, left, right, link = fixtures()
    found = set()
    for module in (peg, living, routing, studio, novosns):
        meshes = module.build()
        for key, xs in module.PEGS.items():
            if len(xs) == 1:
                continue
            assert key not in found
            obj = solid(meshes[key], module.ROT[key])
            check_span(key, xs, obj, (left, right), link)
            if key == "novosns":
                # 单板距顶 100 的同排两个整孔，和装板效果图位置一致。
                steps = path(100)
                gap = min(board.min_gap(obj.translate(delta), 0.5) for delta in steps)
                assert gap > STEP/2 + EPS
                seated = obj.translate(steps[-1])
                assert abs((board ^ seated).volume()) < EPS
                assert abs(board.min_gap(seated, 1) - 0.10) < EPS
                assert (board ^ seated.translate((0, 0, PULL))).volume() > 0.01
                print(f"铭牌单板  路径 {len(steps)} 点  最小采样间隙 {gap:.3f} mm  防脱通过")
            if key == "paper":
                check_paper(obj)
            found.add(key)
    assert REQUIRED <= found, REQUIRED-found
    print(f"{len(found)} 款跨缝挂件、{len(BOXES)} 种纸巾包检查通过。")


if __name__ == "__main__":
    check()
