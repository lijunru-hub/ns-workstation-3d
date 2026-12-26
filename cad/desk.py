"""桌面件，单位 mm。建模时 Z 向上，返回安装态时 Y 向上、Z 朝用户。

统一以底面包围盒中心为原点。以下三件均为一体件，无螺孔或装配件。
"""
from math import sqrt

import cadquery as cq
import numpy as np
import trimesh

# 开发板架 132 × 113 × 46，19 为放入防静电袋后的净空，非板边夹持槽。
RACK_W, RACK_H = 132.0, 46.0
BAYS, BAY_DEPTH, RIB = 5, 19.0, 3.0
RACK_D = BAYS * BAY_DEPTH + (BAYS + 1) * RIB
RACK_FLOOR, END_H = 3.2, 14.0
RACK_R, RACK_ROOT = 6.0, 2.0
GRIP_WIDTH, GRIP_DROP, GRIP_R = 64.0, 25.0, 5.0
END_INSET, BLADE_CHAMFER = 11.0, 0.55

# 分区盘 192 × 110 × 23。大格净尺寸 118 × 104，两小格均约 65 × 50.5。
TRAY_W, TRAY_D, TRAY_H = 192.0, 110.0, 23.0
TRAY_WALL, TRAY_FLOOR, LARGE_BAY = 3.0, 3.0, 118.0
TRAY_R, TRAY_ROOT = 13.0, 5.0

# 竖放架 150 × 116 × 68。默认按闭合最大厚度 20 的电脑设计，留单边 0.25。
# 计入保护壳、脚垫等突出物。加贴毛毡时调整 FELT，每面各加一层厚度。
STAND_W, STAND_D, STAND_H = 150.0, 116.0, 68.0
LAPTOP_T, CLEARANCE, FELT = 20.0, 0.25, 0.0
SLOT = LAPTOP_T + 2 * (CLEARANCE + FELT)
STAND_BASE, STAND_WALL = 5.0, 5.6
ROOT, BRACE_R, FOOT_R = 1.6, 22.0, 12.0
ARCH_W, ARCH_DROP, ARCH_R, JAW_R = 76.0, 31.0, 8.0, 1.8

# 公用制造参数。外轮廓底边做 45° 倒角，减轻首层外扩。
BOTTOM_CHAMFER, LIP_R = 0.7, 1.0
CHORD_TOL, ANGULAR_TOL = 0.035, 0.18
TO_PRINT = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
ROT = {key: TO_PRINT for key in ("rack", "tray", "stand")}
NOTES = {
    "rack": f"平底朝下，免支撑。{BAYS} 格净深 {BAY_DEPTH:g} mm，开发板断电装防静电袋后再分放。",
    "tray": "平底朝下，分格朝上，免支撑。建议 0.2 mm 层高、15% 填充。",
    "stand": f"平底朝下，免支撑。净槽 {SLOT:g} mm，按闭合厚 {LAPTOP_T:g} mm 设计，建议 5 圈壁、30% 填充。",
}


def _body(w, d, h, r):
    return (cq.Workplane("XY").box(w, d, h, centered=(True, True, False))
            .edges("|Z").fillet(r).edges("<Z").chamfer(BOTTOM_CHAMFER))


def _pocket(x, y, w, d, floor, h, side_r, floor_r):
    # 刀具体比顶面高 1 mm，底部圆角同时加强隔墙根部，便于扫出小件。
    return (cq.Workplane("XY", origin=(x, y, floor))
            .box(w, d, h - floor + 1, centered=(True, True, False))
            .edges("|Z").fillet(side_r).edges("<Z").fillet(floor_r))


def _scallop(part, w, drop, h, d, rim):
    # 在 XZ 面作圆弧，贯通 Y。切完再对两端倒圆，避免取物口出现尖角。
    assert 0 < drop < w/2, "凹口深度必须小于半宽，以避免产生悬垂"
    a = w / 2
    radius = (a * a + drop * drop) / (2 * drop)
    cut = (cq.Workplane("XZ", origin=(0, d / 2 + 1, 0))
           .center(0, h + radius - drop).circle(radius).extrude(d + 2))
    return part.cut(cut).edges("|Y and >Z").fillet(rim)


def _tray():
    part = _body(TRAY_W, TRAY_D, TRAY_H, TRAY_R)
    t = TRAY_WALL
    small_w = TRAY_W - LARGE_BAY - 3 * t
    small_d = (TRAY_D - 3 * t) / 2
    wells = [(-TRAY_W/2 + t + LARGE_BAY/2, 0, LARGE_BAY, TRAY_D - 2*t)]
    for sign in (-1, 1):
        wells.append((TRAY_W/2 - t - small_w/2, sign * (small_d+t)/2,
                      small_w, small_d))
    for x, y, w, d in wells:
        part = part.cut(_pocket(x, y, w, d, TRAY_FLOOR, TRAY_H, TRAY_R - t, TRAY_ROOT))
    return part.faces(">Z").edges().fillet(LIP_R)


def _rack():
    part = _body(RACK_W, RACK_D, RACK_H, RACK_R)
    for i in range(BAYS):
        y = (i - (BAYS - 1) / 2) * (BAY_DEPTH + RIB)
        part = part.cut(_pocket(0, y, RACK_W - 2 * RIB, BAY_DEPTH, RACK_FLOOR,
                                RACK_H, RACK_R - RIB, RACK_ROOT))
    # 两端留低沿限位，分隔片高处收窄。刀具体在槽端圆角内侧，
    # 侧壁与隔片根部以 R3 衔接，分隔片顶部向中央下凹。
    for sign in (-1, 1):
        cutter = (cq.Workplane("XY", origin=(sign * RACK_W / 2, 0, END_H))
                  .box(2 * END_INSET, RACK_D + 2, RACK_H, centered=(True, True, False))
                  .edges("|Y and <Z").fillet(3))
        part = part.cut(cutter)
    part = _scallop(part, GRIP_WIDTH, GRIP_DROP, RACK_H, RACK_D, GRIP_R)
    return part.edges("|X and >Z").chamfer(BLADE_CHAMFER)


def _stand():
    # 沿宽度拉伸截面。外侧大圆弧是一体式加强筋，内侧双弧形成略高的托底，
    # 使方角机壳不与内侧根部 R1.6 发生干涉。开槽朝上，无悬空横梁。
    g, t, b, h = SLOT/2, STAND_WALL, STAND_BASE, STAND_H
    r, R, end = ROOT, BRACE_R, STAND_D/2
    assert g > 3*r and g+t+R < end - FOOT_R, "请根据电脑厚度调整底座尺寸"
    q = 1 / sqrt(2)
    path = (cq.Workplane("YZ", origin=(-STAND_W/2, 0, 0))
            .moveTo(-end, 0).lineTo(-end, b).lineTo(-g-t-R, b)
            .threePointArc((-g-t-R+R*q, b+R-R*q), (-g-t, b+R))
            .lineTo(-g-t, h).lineTo(-g, h).lineTo(-g, b+r)
            .threePointArc((-g+r, b), (-g+2*r, b+r))
            .threePointArc((-g+3*r-r*q, b+r+r*q), (-g+3*r, b+2*r))
            .lineTo(g-3*r, b+2*r)
            .threePointArc((g-3*r+r*q, b+r+r*q), (g-2*r, b+r))
            .threePointArc((g-r, b), (g, b+r))
            .lineTo(g, h).lineTo(g+t, h).lineTo(g+t, b+R)
            .threePointArc((g+t+R-R*q, b+R-R*q), (g+t+R, b))
            .lineTo(end, b).lineTo(end, 0).close().extrude(STAND_W))
    # 将脚端收圆，避免桌面磕碰。中部下凹便于抓取，也缩短大面积立壁。
    part = (path.edges("|Z and (>Y or <Y)").fillet(FOOT_R)
            .edges("<Z").chamfer(BOTTOM_CHAMFER))
    part = _scallop(part, ARCH_W, ARCH_DROP, STAND_H, STAND_D, ARCH_R)
    return part.edges("|X and >Z").fillet(JAW_R)


def _web_mesh(work):
    shape = work.val()
    if not shape.isValid() or len(shape.Solids()) != 1:
        raise ValueError("桌面件几何无效或含分离实体")
    points, triangles = shape.tessellate(CHORD_TOL, ANGULAR_TOL)
    vertices = np.array([p.toTuple() for p in points]) @ np.array(TO_PRINT)
    vertices[np.abs(vertices) < 1e-9] = 0
    mesh = trimesh.Trimesh(vertices, triangles, process=True, validate=True)
    if not mesh.is_volume or mesh.body_count != 1:
        raise ValueError("桌面件网格未封闭或有分离部分")
    return mesh


def build() -> dict[str, trimesh.Trimesh]:
    return {name: _web_mesh(make()) for name, make in (
        ("rack", _rack), ("tray", _tray), ("stand", _stand))}
