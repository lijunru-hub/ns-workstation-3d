"""运行 python tests/skadis.py，回读直孔整板 STL、3MF，比对旧板和简化的 SKÅDIS 参考孔。

尺寸为 mm，安装态 X 向右、Y 向上、Z 向人，正面 Z=0。参考孔采用社区
常用建模尺寸，直壁和双面倒圆仅用于对比，不代表宜家公差或实物试装。
https://github.com/AlonRR/skadis-air/blob/main/docs/skadis-standard.md
"""
import json
from pathlib import Path

import cadquery as cq
import manifold3d as m
import numpy as np
import trimesh

MODELS = Path(__file__).resolve().parents[1] / "models"
PANEL, THICK, PITCH = 240, 5, 40
STANDOFF = 6.5                  # 背柱从板背伸出的距离
THROAT = (5.3197, 15.3197)       # 原板最窄孔宽、高
SLOT_W, SLOT_H = 5.32, 15.32     # 正式整板的全厚直孔，半圆端 R2.66
DEPTHS = (0.0001, 2.03374, 2.5, 4.9999)  # 两面、旧板最窄处及中层
SLOT_TOL = 0.0001                # 板幅内 STL 单精度坐标的尺寸误差
WIDTH, HEIGHT = 5, 15            # 对照孔两端为半圆，R2.5
SIDE, RIMS = 160, (0, 1)         # 对照片边长、正反孔口圆角半径
LIFT, APPROACH = 7.2, 9.25       # 抬高后水平推入，再竖直下放
OFFSET = {"hook": 0, "shorthook": 0, "bin": PITCH/2}  # 横移到相应的孔组
EPS = 1e-5


def solid(mesh):
    obj = m.Manifold(m.Mesh(mesh.vertices.astype("f4"), mesh.faces.astype("u4")))
    assert obj.status() == m.Error.NoError and obj.volume() > 0
    return obj


def mounted(key, manifest):
    mesh = trimesh.load_mesh(MODELS / f"{key}.stl", process=False)
    mesh.merge_vertices()
    return mount(mesh, key, manifest)


def mount(mesh, key, manifest):
    data = manifest[key]
    mesh.vertices = (mesh.vertices - data["delta"]) @ data["rot"]
    assert mesh.is_volume and np.allclose(mesh.bounds, data["bounds"], atol=0.001), key
    return mesh


def original_board():
    """原始 STL 的第一轴向下，第二轴向右，第三轴向人。"""
    mesh = trimesh.load_mesh(MODELS.parent / "old_stl" / "3000.stl", process=False)
    mesh.merge_vertices()
    mesh.apply_transform([[0, 1, 0, -PANEL/2], [-1, 0, 0, 0],
                          [0, 0, 1, 0], [0, 0, 0, 1]])
    assert mesh.is_volume
    return mesh


def slot_centers():
    step = PITCH // 2
    return {(x-PANEL//2, -y) for y in range(step, PANEL, step)
            for x in range(0, PANEL+1, step) if (x+y) % PITCH == step}


def check_slot(points, center, half):
    """轮廓顶点和线段中点都应落在长圆上，防止用矩形或低分段折线凑外接尺寸。"""
    r, h = SLOT_W/2, SLOT_H/2
    local = points - center
    if half:
        # 外轮廓的其余部分不属于这个半孔，将右侧也转到局部 +X。
        local[:, 0] *= -np.sign(center[0])
        near = (local[:, 0] <= r+SLOT_TOL) & (np.abs(local[:, 1]) <= h+SLOT_TOL)
        assert np.count_nonzero(near & ~np.roll(near, 1)) == 1, center  # 整段半孔必须连续
    else:
        near = np.ones(len(points), dtype=bool)
    outline = local[near]
    assert len(outline) and np.allclose([outline.min(0), outline.max(0)],
                                        [[0 if half else -r, -h], [r, h]],
                                        atol=SLOT_TOL, rtol=0), center
    # 只取相邻的有效端点，不能跨过板外部把半孔闭合。
    mids = ((local + np.roll(local, -1, axis=0))/2)[near & np.roll(near, -1)]
    x, y = np.vstack((outline, mids)).T
    radius = np.hypot(x, np.maximum(np.abs(y)-(h-r), 0))
    # 64 边形弦中点的最大内缩量约 0.0032 mm。
    assert radius.min() >= r*np.cos(np.pi/64)-SLOT_TOL and radius.max() <= r+SLOT_TOL, center


def check_sections(board, depths):
    centers = slot_centers()
    expected = {p for p in centers if abs(p[0]) < PANEL/2}
    halves = centers - expected
    assert len(expected) == 60 and len(halves) == 12
    for depth in depths:
        shapes = board.slice(-depth).to_polygons()
        holes = [p for p in shapes if np.ptp(p[:, 0]) < PITCH and np.ptp(p[:, 1]) > HEIGHT/2]
        assert len(holes) == len(expected), depth
        actual = set()
        for p in holes:
            center = tuple(np.rint((p.min(0)+p.max(0))/2).astype(int))
            check_slot(p, center, False)
            actual.add(center)
        assert actual == expected, depth
        edge = max(shapes, key=lambda p: np.ptp(p[:, 0]))
        for center in halves:
            check_slot(edge, center, True)
        if depth in DEPTHS:
            sizes = np.array([np.ptp(p, axis=0) for p in holes])
            print(f"  距正面 {depth:g}，整孔宽 {sizes[:, 0].min():.4f}–{sizes[:, 0].max():.4f}，"
                  f"高 {sizes[:, 1].min():.4f}–{sizes[:, 1].max():.4f}，两侧各 6 半孔通过")


def check_board(mesh, label="STL"):
    # 取面积最大的两个平行板面量厚度，排除背柱和轨道钩。
    flat = np.abs(mesh.face_normals[:, 2]) > 0.99999
    zs, index = np.unique(mesh.triangles_center[flat, 2].round(4), return_inverse=True)
    area = np.bincount(index, weights=mesh.area_faces[flat])
    back, front = np.sort(zs[area.argsort()[-2:]])
    assert np.allclose([back, front], [-THICK, 0]) and np.allclose(mesh.extents[:2], PANEL)
    # 下角背柱的末端决定板背到隔断的距离。上方挂轨钩伸得更远。
    x, y, depth = mesh.vertices.T
    step = PITCH // 2
    reach = back - depth[(np.abs(x) > PANEL/2-step) & (y < step-PANEL)].min()
    assert np.isclose(reach, STANDOFF)
    # 对所有孔壁三角面直接检查倾斜量，防止只在采样深度满足尺寸。
    u, v, w = mesh.triangles_center.T
    walls = (back < w) & (w < front)
    for cx, cy in slot_centers():
        local = walls & (np.abs(u-cx) < SLOT_W/2+SLOT_TOL) & (np.abs(v-cy) < SLOT_H/2+SLOT_TOL)
        assert local.any() and np.max(np.abs(mesh.face_normals[local, 2])) < EPS, (cx, cy)
    # 直壁可能只有正反两层顶点，主动取截面，并检查所有新增的内部转折深度。
    depths = sorted(set(DEPTHS) | set(-depth[(back < depth) & (depth < front)]))
    print(f"{label} {PANEL} × {PANEL}，板厚 {front-back:g}，背柱伸出 {reach:g}，"
          f"60 整孔、12 半孔，同排同列 {PITCH}，邻排错开 {step}，检查 {len(depths)} 个截面")
    check_sections(solid(mesh), depths)


def check_original():
    mesh = original_board()
    old = solid(mesh)
    sizes = []
    for z in np.unique(mesh.vertices[:, 2]):
        if -THICK < z < 0:
            holes = [p for p in old.slice(z).to_polygons()
                     if np.ptp(p[:, 0]) < PITCH and np.ptp(p[:, 1]) > HEIGHT/2]
            assert len(holes) == 60, z
            sizes.append([np.ptp(p, 0) for p in holes])
    assert np.allclose(np.min(sizes, axis=0), THROAT, atol=0.001)
    print(f"旧板对照，60 整孔最窄处 {THROAT[0]} × {THROAT[1]}")


def reference(rim):
    # 仅开涉及的三个孔。单钩用原点，短钩再用下孔，收纳盒用原点与右孔。
    panel = cq.Workplane("XY", origin=(0, -PITCH/2, 0)).rect(SIDE, SIDE).extrude(-THICK)
    holes = (cq.Workplane("XY", origin=(0, 0, 0.1)).pushPoints([(0, 0), (0, -PITCH), (PITCH, 0)])
             .slot2D(HEIGHT, WIDTH, angle=90).extrude(-THICK-0.2))
    panel = panel.cut(holes)
    if rim:
        panel = panel.edges("%CIRCLE").fillet(rim)
    vertices, faces = panel.val().tessellate(0.005, 0.08)
    return solid(trimesh.Trimesh([v.toTuple() for v in vertices], faces))


def compare(panel, key, obj, rim):
    assert obj.bounding_box()[2] + APPROACH > 0, key
    path = [(0, LIFT, z) for z in np.linspace(APPROACH, 0, 21)]
    path += [(0, y, 0) for y in np.linspace(LIFT, 0, 19)[1:]]
    gaps, hits = [], []
    for delta in path:
        part = obj.translate(delta)
        gap = panel.min_gap(part, 1.0)
        gaps.append(gap)
        hits.append((panel ^ part).volume() if gap <= EPS else 0)
    print(f"  {key:10} {len(path)} 点最小间隙 {min(gaps):.3f} mm，最大交叠 {max(hits):.4f} mm³，"
          f"就位间隙 {gaps[-1]:.3f} mm，交叠 {hits[-1]:.4f} mm³")
    # 5.2 版收纳盒为根部挖浅窝。较窄的 5 × 15 参考孔也只允许正间隙。
    assert max(hits) < EPS and 0 < min(gaps) < 0.2, key


def main():
    from verify import read_3mf

    manifest = json.loads((MODELS / "manifest.json").read_text(encoding="utf8"))
    check_original()
    stl = mounted("board", manifest)
    check_board(stl)
    file, = (MODELS / "color").glob("board_*.3mf")
    color = "#" + file.stem.split("_")[-1].lower()
    colored = mount(read_3mf(file.read_bytes(), color), "board", manifest)
    assert np.array_equal(stl.triangles, colored.triangles), "3MF 与 STL 表面不一致"
    check_board(colored, "3MF")
    parts = {k: solid(mounted(k, manifest)).translate((x, 0, 0)) for k, x in OFFSET.items()}
    print(f"简化对照孔 {WIDTH} × {HEIGHT}，板厚 {THICK}，先抬高 {LIFT} 推入再下放。仅为数字采样。")
    for rim in RIMS:
        panel = reference(rim)
        print(f"双面孔口 R{rim}" if rim else "直壁孔")
        for key, part in parts.items():
            compare(panel, key, part, rim)


if __name__ == "__main__":
    main()
