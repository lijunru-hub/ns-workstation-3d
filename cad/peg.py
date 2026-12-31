"""与 3000.stl 相配的收纳筒、低沿托盘、J 形挂钩。全部尺寸单位 mm。

建模轴为 X 向右、Y 指入隔断、Z 向上。输出安装轴为 X 向右、Y 向上、
Z 向使用者，原点为两挂孔中点或单挂孔中心。打印方向由 ROT 指定。
"""
from math import sqrt

import cadquery as cq
import trimesh


# 旧板最窄孔 5.3197 × 15.3197，深 5。颈宽 4.8，横向单边余量约 0.26。
BOARD_T = 5.0
THROAT = 5.2           # 实测选定的纯硬扣净距，止挡面至背舌内侧
GAP = (THROAT - BOARD_T) / 2   # 居中前后各 0.10，横向余量独立计算
PEG_W = 4.8
NECK_TOP = -2.0
NECK_H = 3.2
TOE_H = 12.4           # 背扣下端至孔中心的距离
TOE_T = 3.0
RAISE = 7.2            # 安装前抬高量，穿入时整只背扣在 ±5.2 内
ROOT_R = 1.05
# 宽背板在扣根处让位，最薄的 2.8 壁仍余 2.2。止挡面保持原位。
RELIEF = 0.60
POCKET_W, POCKET_H, POCKET_R = 9.5, 7.9, 1.7  # 浅窝口尺寸，45° 坡，坡底 R1.05
EDGE_R = 0.25          # 背舌内侧两条凸棱去锐，避开长圆孔下端
PITCH = 40.0

# 外宽、外深（不含背扣）、总高、前沿相对后沿的落差、平面角半径
BIN = (76.0, 64.0, 86.0, 15.0, 10.0)
SHELF = (144.0, 68.0, 34.0, 21.0, 9.0)
WALL = 2.8
FLOOR = 3.2
BACK_TOP = 10.0
INSIDE_R = 3.2
LIP_R = 0.9
BASE_CHAMFER = 0.8
VENT_W, VENT_H, VENT_STEP = 5.0, 31.0, 11.0
# 单钩为等厚 4.8 的侧印件，向前伸出 36，竖高 44，开口净宽 24。
HOOK_D, HOOK_H, HOOK_TOP = 36.0, 44.0, 12.0
HOOK_ARM, HOOK_END, HOOK_R = 6.0, 19.0, 5.0
ANGULAR_TOL = 0.17      # 圆柱每圈约 74 段，圆角再由线性容差控制

PEGS = {
    "bin": [-PITCH / 2, PITCH / 2],
    "shelf": [-PITCH, PITCH],
    "hook": [0],
}
_UPRIGHT = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
ROT = {"bin": _UPRIGHT, "shelf": _UPRIGHT,
       "hook": [[0, 0, -1], [0, 1, 0], [1, 0, 0]]}
NOTES = {
    "bin": "筒底朝下，仅两只背扣下方加局部支撑，清净夹口后试挂。",
    "shelf": "托盘底朝下，仅两只背扣下方加局部支撑，清净夹口后试挂。",
    "hook": "平放在宽侧面，免支撑。适合轻量线材或钥匙。",
}


def _peg(x, ease=True):
    """连续圆弧包住 90° 折弯。向止挡面内延伸 1 mm，越过浅窝底 0.4 mm。"""
    assert THROAT > BOARD_T and ROOT_R >= 1 and NECK_H - 2*EDGE_R >= 1.6
    assert not ease or (0 < RELIEF <= 0.9 and WALL - RELIEF >= 1.6)
    inner = BOARD_T + GAP
    outer = inner + TOE_T
    top = NECK_TOP
    low = top - NECK_H
    r = ROOT_R
    a = 1.8
    k = sqrt(0.5)
    peg = (cq.Workplane("YZ", origin=(x - PEG_W/2, 0, 0))
            .moveTo(-GAP - 1, top)
            .lineTo(outer - a, top)
            .threePointArc((outer - a + a*k, top - a + a*k), (outer, top - a))
            .lineTo(outer, -TOE_H + 0.8)
            .lineTo(outer - 0.8, -TOE_H)
            .lineTo(inner + 0.8, -TOE_H)
            .lineTo(inner, -TOE_H + 0.8)
            .lineTo(inner, low - r)
            .threePointArc((inner - r + r*k, low - r + r*k), (inner - r, low))
            .lineTo(-GAP - 1, low)
            .close().extrude(PEG_W))
    if ease:
        peg = peg.edges("|Y").filter(lambda e: abs(e.Center().z-low) < 1e-5).fillet(EDGE_R)
    return peg


def _relief(x):
    """用扩口刀具从背板内向外切，超出原面 0.2。窝底留平面接承力圆角。"""
    plane = cq.Plane((x, -GAP-RELIEF, NECK_TOP-NECK_H/2),
                     xDir=(1, 0, 0), normal=(0, 1, 0))
    return (cq.Workplane(plane).rect(POCKET_W-2*POCKET_R, POCKET_H-2*POCKET_R)
            .offset2D(POCKET_R-RELIEF).extrude(RELIEF+0.2, taper=-45)
            .edges("<Y").fillet(ROOT_R))


def _mount(body, name, offsets=None):
    """宽背板用浅窝容纳四周圆角。等宽 J 钩只有上下两条根边。"""
    broad = name != "hook"
    seat = -GAP - (RELIEF if broad else 0)
    for x in PEGS[name] if offsets is None else offsets:
        if broad:
            body = body.cut(_relief(x))
        body = body.union(_peg(x, broad))
    low = NECK_TOP - NECK_H

    def root(edge):
        bb = edge.BoundingBox()
        return (abs(bb.ymin - seat) < 1e-5 and abs(bb.ymax - seat) < 1e-5
                and bb.zmin >= low - 1e-5 and bb.zmax <= NECK_TOP + 1e-5)

    return body.edges().filter(root).fillet(ROOT_R)


def _lower_lip(width, depth, drop, radius):
    """一对相切圆弧使侧边平滑降低，保留高背，正面取物不刮手。"""
    left = -GAP - depth + radius + 3
    right = -GAP - radius - 4
    start = BACK_TOP - drop
    r = ((right - left)**2 + drop**2) / (4 * drop)
    q = (right - left) * 0.25
    dz = r - sqrt(r*r - q*q)
    return (cq.Workplane("YZ", origin=(-width/2 - 1, 0, 0))
            .moveTo(-depth - GAP - 1, start).lineTo(left, start)
            .threePointArc((left + q, start + dz), (left + 2*q, start + drop/2))
            .threePointArc((right - q, BACK_TOP - dz), (right, BACK_TOP))
            .lineTo(1, BACK_TOP).lineTo(1, BACK_TOP + 3)
            .lineTo(-depth - GAP - 1, BACK_TOP + 3)
            .close().extrude(width + 2))


def _container(name, dims):
    width, depth, height, drop, radius = dims
    bottom = BACK_TOP - height
    center = -GAP - depth / 2
    outside = (cq.Workplane("XY", origin=(0, center, bottom))
               .rect(width, depth).extrude(height + 1)
               .edges("|Z").fillet(radius)
               .edges("<Z").chamfer(BASE_CHAMFER))
    inside = (cq.Workplane("XY", origin=(0, center, bottom + FLOOR))
              .rect(width - 2*WALL, depth - 2*WALL).extrude(height + 2)
              .edges("|Z").fillet(radius - WALL)
              .edges("<Z").fillet(INSIDE_R))
    body = outside.cut(inside).cut(_lower_lip(width, depth, drop, radius))
    # 从前沿的一对直边起沿切线自动绕行，打磨口沿的内外侧。
    body = body.edges().filter(
        lambda e: abs(e.Center().z - (BACK_TOP - drop)) < 1e-5
        and e.geomType() == "LINE" and e.Length() > width/2
    ).fillet(LIP_R)
    if name == "bin":
        # 三个长圆观察窗呼应原板槽形，顶部仅跨 5 mm。
        mid = (bottom + FLOOR + BACK_TOP - drop) / 2
        for index in (-1, 0, 1):
            vent = (cq.Workplane("XZ", origin=(index*VENT_STEP, -GAP-depth+WALL+1, mid))
                    .slot2D(VENT_H - 8*abs(index), VENT_W, angle=90)
                    .extrude(WALL + 2))
            body = body.cut(vent)
    return _mount(body, name)


def _hook():
    """侧印的 J 形挂钩，弯折处内外同心，避免承重截面突然变薄。"""
    base = HOOK_TOP - HOOK_H
    left = -GAP - HOOK_D
    right = -GAP
    arm = HOOK_ARM
    r = HOOK_R
    a = r + arm
    k = sqrt(0.5)
    y = base + a
    end = base + HOOK_END
    body = (cq.Workplane("YZ", origin=(-PEG_W/2, 0, 0))
            .moveTo(right, HOOK_TOP - 1)
            .lineTo(right, y)
            .threePointArc((right - a + k*a, y - k*a), (right - a, base))
            .lineTo(left + a, base)
            .threePointArc((left + a - k*a, y - k*a), (left, y))
            .lineTo(left, end - arm/2)
            .threePointArc((left + arm/2, end), (left + arm, end - arm/2))
            .lineTo(left + arm, y)
            .threePointArc((left + a - k*r, y - k*r), (left + a, y - r))
            .lineTo(right - a, y - r)
            .threePointArc((right - a + k*r, y - k*r), (right - arm, y))
            .lineTo(right - arm, HOOK_TOP - arm + 1)
            .threePointArc((right - 1 - k*(arm-1), HOOK_TOP - (1-k)*(arm-1)),
                           (right - 1, HOOK_TOP))
            .threePointArc((right - 1 + k, HOOK_TOP - 1 + k), (right, HOOK_TOP - 1))
            .close().extrude(PEG_W))
    return _mount(body, "hook").faces(">X or <X").edges().chamfer(EDGE_R)


def _mesh(part, angular_tol=ANGULAR_TOL):
    solid = part.val()
    assert solid.isValid() and len(solid.Solids()) == 1
    vertices, faces = solid.tessellate(0.025, angular_tol)
    mesh = trimesh.Trimesh([(v.x, v.z, -v.y) for v in vertices], faces)
    assert mesh.is_volume and mesh.body_count == 1
    return mesh


def build():
    """返回安装态三角网格，坐标单位 mm。"""
    return {"bin": _mesh(_container("bin", BIN)),
            "shelf": _mesh(_container("shelf", SHELF)),
            "hook": _mesh(_hook())}


def check_fit():
    """python cad/peg.py 检查安装路径采样点及防脱几何，不预测材料变形或承重。"""
    from pathlib import Path
    import manifold3d as m
    import numpy as np

    def solid(mesh):
        result = m.Manifold(m.Mesh(mesh.vertices.astype("f4"), mesh.faces.astype("u4")))
        assert result.status() == m.Error.NoError
        return result

    old = trimesh.load(Path(__file__).resolve().parents[1] / "old_stl" / "3000.stl")
    # 取原板距顶 100 的一排孔为挂接行，横向中心为 0，该排含 x = 0 的孔。
    old.apply_transform([[0, 1, 0, -120], [-1, 0, 0, 100],
                         [0, 0, 1, 0], [0, 0, 0, 1]])
    board = solid(old)
    path = [(0, RAISE, z) for z in np.linspace(BOARD_T + GAP + TOE_T + 1, 0, 21)]
    path += [(0, y, 0) for y in np.linspace(RAISE, 0, 19)[1:]]
    for name, mesh in build().items():
        part = solid(mesh).translate((-PEGS[name][0] % PITCH, 0, 0))
        overlap = max((board ^ part.translate(p)).volume() for p in path)
        gap = board.min_gap(part, 1.0)
        pull = (board ^ part.translate((0, 0, GAP + 0.15))).volume()
        print(f"{name}  采样 {len(path)} 点  最大交叠 {overlap:.5f} mm³  "
              f"标称最小间隙 {gap:.3f} mm  直拔干涉 {pull:.3f} mm³")
        assert overlap < 1e-5 and abs(gap - GAP) < 1e-5 and pull > 0.01


if __name__ == "__main__":
    check_fit()
