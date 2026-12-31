"""离线检查网页生成的定制抽纸巢。例：python tests/fit_custom.py tests/out/custom

可传多个目录或 paper_150x90x65.stl 文件。自动核验同目录同名加 _RRGGBB 的
3MF，--require-color 要求每个样本都有彩色版本。仅读，不补洞或翻转法线。
"""
import argparse
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
import manifold3d as m
import numpy as np
import trimesh

from spans import EPS, PANEL, PULL, STEP, path, rail, solid
from peg_fit import dimensions, straight
from verify import check, read_3mf

# 命名尺寸 L × W × H 分别为水平长度、正面高度、向前厚度，单位 mm。
LIMITS = ((85, 222), (55, 190), (25, 125))
PAD, EXTRA_UP, TOP = 12, 9, 10
BASE, WALL, GAP = 3.2, 2.8, 0.10
THROAT, TOE = 5.2, 3.0
REACH = THROAT + TOE - GAP
ROT = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
LENGTH = r"(\d+)"
NAME = re.compile(r"paper_" + "x".join([LENGTH]*3) + r"\.stl", re.I)


def expected_hooks(length):
    if length < 100:
        return [-20, 20]
    if length < 136:
        return [-40, 40]
    if length < 212:
        return [-60, -20, 20, 60]
    return [-100, -60, -20, 20, 60, 100]


def model(file, dims, require_color):
    length, height, depth = dims
    mesh = trimesh.load_mesh(file, process=False)
    mesh.merge_vertices()     # STL 按面存点，仅合并重复顶点
    check(len(mesh.faces) and np.isfinite(mesh.vertices).all(), "空网格或非有限坐标")
    check(mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0
          and mesh.body_count == 1 and min(mesh.area_faces) > 1e-11,
          f"网格不闭合、反向、分离或退化，当前有向体积 {mesh.volume:.4f}")
    size = [length + PAD, depth + PAD + GAP + REACH, height + EXTRA_UP]
    check(np.allclose(mesh.bounds, [[0]*3, size], atol=0.001, rtol=0),
          f"实测打印范围 {mesh.bounds.tolist()}，预期从原点到 {size}")
    floor = np.abs(mesh.triangles[:, :, 2]).max(axis=1) < 1.e-5
    area = mesh.area_faces[floor].sum()
    check(abs(mesh.bounds[0, 2]) < 1e-6 and area > 1 and
          np.all(mesh.face_normals[floor, 2] < -0.9999), "首层未贴床或底面朝向异常")
    colors = []
    for candidate in sorted(file.parent.glob(file.stem+"_*.3mf")):
        color = candidate.stem[len(file.stem)+1:].lower()
        check(re.fullmatch("[0-9a-f]{6}", color), f"无法解析颜色 {candidate.name}")
        painted = read_3mf(candidate.read_bytes(), "#"+color)
        check(np.array_equal(painted.triangles, mesh.triangles),
              f"{candidate.name} 彩色 3MF 和 STL 三角形不一致")
        colors.append("#"+color)
    check(colors or not require_color, "没有配对的彩色 3MF")
    # 打印坐标还原至挂孔组中点，X 右、Y 上、Z 向人。
    delta = [size[0]/2, depth+PAD+GAP, height+EXTRA_UP-TOP]
    vertices = (mesh.vertices - delta) @ ROT
    obj = m.Manifold(m.Mesh(vertices.astype("f4"), mesh.faces.astype("u4")))
    check(obj.status() == m.Error.NoError and len(obj.decompose()) == 1 and
          np.isclose(obj.volume(), mesh.volume, rtol=2e-5), "几何内核拒绝网格或变换后体积不符")
    return obj, area, colors


def fit_box(obj, dims):
    length, height, depth = dims
    floor = TOP - (height + EXTRA_UP) + BASE
    z = GAP + PAD/2
    y = floor + height/2
    # 纸包沿竖直方向顶装，伸长后的长方体覆盖从上方至完全放入的全部位置。
    # 仅在底面让开 1 微米，以免 float32 接触面误判。
    swept = m.Manifold.cube((length, height*2+EXTRA_UP, depth))
    swept = swept.translate((-length/2, floor+0.001, z))
    overlap = (obj ^ swept).volume()
    check(abs(overlap) < EPS, f"纸包装入有干涉 {overlap:.5f} mm³")
    box = m.Manifold.cube((length, height, depth)).translate((-length/2, floor, z))
    check(obj.min_gap(box, 1) < 0.001 and
          (obj ^ box.translate((0, -0.1, 0))).volume() > 1, "纸包底部承托不正确")
    # 正面中心应能向外抽纸，侧壁须包住纸包。
    exit_path = m.Manifold.cube((12, 8, PAD+1)).translate((-6, y-4, z+depth-1))
    check(abs((obj ^ exit_path).volume()) < EPS, "正面中心的抽纸路径被遮挡")
    for side in (-1, 1):
        sample = m.Manifold.cube((WALL-0.02, 2, 2), center=True).translate(
            (side*(length+PAD-WALL)/2, y, z+depth/2))
        check(np.isclose((obj ^ sample).volume(), sample.volume()), "侧壁厚度或位置异常")


def fit_board(obj, dims, fixtures):
    board, left, right, link = fixtures
    xs = expected_hooks(dims[0])
    # 单板中线和拼缝相差 120，即三个横向孔距。±40 用距顶 60 或 20 的奇数行；
    # 其余用距顶 40 的偶数行。避开半孔且保证整件落在板幅内。
    row = 40
    if xs[0] == -40:
        row = 60 if dims[1]-1+60 <= PANEL else 20
    check(row+dims[1]-1 <= PANEL and all(0 < abs(x) < PANEL/2 and
          (abs(x)+row) % 40 == 20 for x in xs), "没有可用的完整挂孔")
    # 与固定款共用实际截面、射线测试，逐扣检查颈部尺寸、相对挂点位置、夹口和舌厚。
    dimensions("paper", obj, [(x, 0) for x in xs])
    # 同一排整孔再用匹配跨度的全厚直孔核验。夹口居中，板前 0.09 以外全程无干涉。
    flat = straight([(x, -row) for x in xs])
    cutoff = GAP-0.01
    hooks = obj.trim_by_plane((0, 0, -1), -cutoff)
    check(hooks.status() == m.Error.NoError, "无法截取挂耳")
    steps = path(row)
    minimum = cutoff
    for shift in steps:
        moved = hooks.translate(shift)
        gap = min(fixed.min_gap(moved, 0.5) for fixed in (*fixtures, flat))
        # 每个中间位置距最近采样点不超过半步。
        check(gap > STEP/2 + EPS, f"安装路径在 {shift} 附近余量不足，间隙 {gap:.4f}")
        minimum = min(minimum, gap)
    seated = hooks.translate(steps[-1])
    # 退让槽位于截面之前。贴板和拉紧两种极限位置用完整盒体检查，微退以容纳 float32 误差。
    near = [obj.translate((0, -row, sign*(GAP-4*EPS))) for sign in (-1, 1)]
    for label, fixed in zip(("单板", "左板", "右板", "直孔"), (board, left, right, flat)):
        gap = fixed.min_gap(seated, 1)
        check(abs(gap-GAP) < 0.001 and abs((fixed ^ seated).volume()) < EPS,
              f"{label} 夹口干涉或间隙异常 {gap:.5f}")
        for pose in near:
            check(EPS < fixed.min_gap(pose, 0.5) < 8*EPS and abs((fixed ^ pose).volume()) < EPS,
                  f"{label} 贴板或拉紧时干涉")
    # 每个背扣单独核对，不能由同侧其它背扣代替缺失的止挡。
    pins = sorted(seated.decompose(), key=lambda p: p.bounding_box()[0])
    check(len(pins) == len(xs), "背扣有缺失或多余结构")
    for x, pin in zip(xs, pins):
        pulled = pin.translate((0, 0, PULL))
        for fixed in (board, left if x < 0 else right, flat):
            check((fixed ^ pulled).volume() > 0.01, f"X={x} 的背扣缺少防脱止挡")
    check(abs((link ^ seated).volume()) < EPS, "与背柱连片干涉")
    return f"{len(xs)} 钩，距顶 {row}，原板/跨缝/直孔各 {len(steps)} 点，间隙下界 {minimum-STEP/2:.3f} mm"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("samples", nargs="*", type=Path,
                     default=[Path(__file__).resolve().parent/"out"/"custom"])
    cli.add_argument("--require-color", action="store_true")
    args = cli.parse_args()
    files = set()
    for src in args.samples:
        found = list(src.glob("paper_*.stl")) if src.is_dir() else [src]
        check(found and all(f.is_file() for f in found), f"{src} 未找到抽纸巢 STL")
        files.update(found)
    frame = rail.build()
    board = solid(frame["board"], rail.ROT["board"])
    link = solid(frame["join"], rail.ROT["join"]).translate((0, -230, 0))
    fixtures = board, board.translate((-120, 0, 0)), board.translate((120, 0, 0)), link
    failed, count3mf = [], 0
    for file in sorted(files):
        try:
            match = NAME.fullmatch(file.name)
            check(match, f"文件名应为 paper_LxWxH.stl，实际 {file.name}")
            dims = tuple(map(float, match.groups()))
            check(all(lo <= n <= hi for n, (lo, hi) in zip(dims, LIMITS)), f"超出尺寸范围 {dims}")
            obj, area, colors = model(file, dims, args.require_color)
            fit_box(obj, dims)
            result = fit_board(obj, dims, fixtures)
            count3mf += len(colors)
            print(f"{file.name}  首层 {area:.1f} mm²，{result}  {' '.join(colors)}", flush=True)
        except Exception as exc:
            failed.append(file.name)
            print(f"失败 {file.name}  {type(exc).__name__} {exc}", file=sys.stderr, flush=True)
    check(not failed, f"未通过的样本 {failed}")
    print(f"通过 {len(files)} 种抽纸巢，{count3mf} 个彩色 3MF。")


if __name__ == "__main__":
    main()
