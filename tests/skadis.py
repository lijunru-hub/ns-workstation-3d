"""运行 python tests/skadis.py，回读 STL，比对原板和简化的 SKÅDIS 参考孔。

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
    data = manifest[key]
    mesh = trimesh.load_mesh(MODELS / f"{key}.stl", process=False)
    mesh.merge_vertices()
    mesh.vertices = (mesh.vertices - data["delta"]) @ data["rot"]
    assert mesh.is_volume and np.allclose(mesh.bounds, data["bounds"], atol=0.001), key
    return mesh


def check_board(mesh):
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
    # 遍历板内各网格顶点深度的截面，排除外轮廓和小装饰孔，逐孔核对喉口。
    board = solid(mesh)
    expected = {(x-PANEL//2, -y) for y in range(step, PANEL, step)
                for x in range(step, PANEL, step) if (x+y) % PITCH == step}
    sections = {}
    for z in np.unique(mesh.vertices[:, 2]):
        if not back < z < front:
            continue
        holes = [p for p in board.slice(z).to_polygons()
                 if np.ptp(p[:, 0]) < PITCH and np.ptp(p[:, 1]) > HEIGHT/2]
        assert len(holes) == len(expected), z
        sections[z] = holes
    z = min(sections, key=lambda d: min(np.ptp(p[:, 0]) for p in sections[d]))
    sizes = np.array([np.ptp(p, 0) for p in sections[z]])
    centers = [(p.min(0)+p.max(0))/2 for p in sections[z]]
    assert {tuple(c.round(3)) for c in centers} == expected
    assert np.allclose(sizes, THROAT, atol=0.001)
    narrowest = np.min([np.ptp(p, 0) for row in sections.values() for p in row], axis=0)
    assert np.allclose(sizes, narrowest, atol=0.001)
    width, height = sizes.mean(0)
    # 两侧半孔属于外轮廓。取各凹口中直边的两个端点，核对其中点。
    edge = max(board.slice(z).to_polygons(), key=lambda p: np.ptp(p[:, 0]))
    rows = np.arange(step, PANEL, PITCH)
    for sign in (-1, 1):
        ends = edge[np.isclose(edge[:, 0], sign*(PANEL-width)/2), 1]
        assert np.allclose(np.sort(-ends).reshape(-1, 2).mean(1), rows)
    print(f"原板 {PANEL} × {PANEL}，板厚 {front-back:g}，背柱伸出 {reach:g}，"
          f"整孔 {len(centers)} 个，半孔 {2*len(rows)} 个，同排同列 {PITCH}，邻排错开 {step}")
    print(f"整孔喉口 {width:.4f} × {height:.4f}，距正面 {-z:.4f}")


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
    # 直壁参考孔下，原单钩余量偏小，收纳盒两扣的根部会干涉。
    if not rim and key == "bin":
        assert hits[-1] > EPS, key
    else:
        assert max(hits) < EPS and 0 < min(gaps) < 0.2, key


def main():
    manifest = json.loads((MODELS / "manifest.json").read_text(encoding="utf8"))
    check_board(mounted("board", manifest))
    parts = {k: solid(mounted(k, manifest)).translate((x, 0, 0)) for k, x in OFFSET.items()}
    print(f"简化对照孔 {WIDTH} × {HEIGHT}，板厚 {THICK}，先抬高 {LIFT} 推入再下放。仅为数字采样。")
    for rim in RIMS:
        panel = reference(rim)
        print(f"双面孔口 R{rim}" if rim else "直壁孔")
        for key, part in parts.items():
            compare(panel, key, part, rim)


if __name__ == "__main__":
    main()
