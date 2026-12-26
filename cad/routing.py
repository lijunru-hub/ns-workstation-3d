"""走线槽、绕线盘和分线梳。长度单位 mm，安装态 X 向右、Y 向上、Z 朝人。

轨道件原点沿用 rail 的旧板上缘，板挂件原点为两孔中心的中点。
每一件为独立单体，线材与插头仅在网页示意，无需另印。
"""
from math import cos, radians, sin

import cadquery as cq
import trimesh

if __package__:
    from . import peg, rail
else:
    import peg
    import rail


# 侧印直通走线槽 180 × 44.4 × 55.5（含钩），槽底、前壁均厚 4。
# 两端没有端墙，Z=0..34 为内腔，回勾后上口约 28，内底在 Y=-40。
DUCT_LENGTH = 180.0
DUCT_DEPTH = 34.0
DUCT_BOTTOM = 40.0
DUCT_WALL = 4.0
DUCT_CORNER = 6.0
DUCT_LIP = 6.0
WINDOW_W, WINDOW_H = 26.0, 5.5
WINDOW_PITCH, WINDOW_COUNT = 34.0, 5
WINDOW_Y = -35.0

# 绕线盘外径 98，中心通孔 Ø48，芯筒 Ø60、壁厚 6，盘高 49，含扣总深 57.25。
# 有效绕线区 Z=24..44。后挡盘从 Ø60 以小于 45° 的斜面扩大到 Ø98。
# 前沿四个圆弧缺口便于拨线；左右两个径向槽可将细线头引向前面。
REEL_R, CORE_R, BORE_R = 49.0, 30.0, 24.0
REEL_FRONT, FLANGE_T = 49.0, 5.0
CORE_START, REAR_FLANGE = 24.0, 4.25
SCALLOP_CENTER, SCALLOP_R = 65.0, 32.5
SCALLOP_ROUND = 7.0
TAIL_START, TAIL_W = 38.0, (3.5, 4.5)
REEL_ROOT = 1.5

# 六路分线梳 128 × 29 × 48.25（含扣），底板厚 11，后壁厚 5。
# 线身由前端装入，接头停在 Y=-9 平台，前端抬升 4.2 防止滑出。
COMB_WIDTH, COMB_D = 128.0, 40.0
COMB_TOP, COMB_BOTTOM, COMB_DECK = 9.0, -20.0, -9.0
COMB_BACK, COMB_STOP = 5.0, 4.2
COMB_SLOT_Z, COMB_TIP_R = 15.0, 1.2
SLOTS = ((-50, 4), (-30, 4), (-10, 5), (10, 5), (30, 7), (50, 8))
MESH_LINEAR, MESH_ANGLE = 0.02, 0.1572  # 圆柱每圈至少 80 段

# 双扣间距 80。板厚 5、夹口 5.5、颈宽 4.8，直接复用旧板挂扣及其 R1.05 根部。
PEGS = {"reel": [-peg.PITCH, peg.PITCH], "comb": [-peg.PITCH, peg.PITCH]}
ROT = {
    "duct": rail.ROT["loop"],
    "reel": rail.ROT["board"],
    "comb": peg.ROT["shelf"],
}
NOTES = {
    "duct": "从开放端侧立打印，建议加 8 mm 外防翘边。两端可连排，钩顶需多留 0.4 mm 净空。",
    "reel": "四瓣挡盘朝下，仅背扣下方加局部支撑。小线从左右缺口引出，绕线时请留松量。",
    "comb": "梳底平放，仅背扣下方加局部支撑。先从前面放入线身，接头落在挡唇后。",
}


def _duct():
    """沿 X 拉伸完整槽形及原钩截面，前壁的短桥观察窗也可穿扎带。"""
    d, b, t, r = DUCT_DEPTH, DUCT_BOTTOM, DUCT_WALL, DUCT_CORNER
    section = [
        (0, -rail.HOOK_CAP), (0, b, r), (d, b, r),
        (d, 20, 3), (d - DUCT_LIP, 14, 2), (d - DUCT_LIP + 2, 11, 1.2),
        (d + t, 18, 4), (d + t, b + t, r + t),
        (-rail.BACK, b + t), (-rail.BACK, b + t - 6),
        (-rail.PLATE, b + t - 6 - rail.STANDOFF, 2),
    ] + rail.HOOK_PROFILE
    body = rail._rounded(rail._side(-DUCT_LENGTH / 2), section).extrude(DUCT_LENGTH)
    centers = [((i - (WINDOW_COUNT - 1) / 2) * WINDOW_PITCH, WINDOW_Y)
               for i in range(WINDOW_COUNT)]
    windows = (cq.Workplane("XY", origin=(0, 0, d - r - 0.1))
               .pushPoints(centers).slot2D(WINDOW_W, WINDOW_H)
               .extrude(t + r + 0.2))
    return body.cut(windows)


def _mount(body, name):
    """在挂扣建模坐标下合并两扣，完成后再回到安装坐标。"""
    # 共享 80 mm 双扣基准，复用生成挂钩和识别根部凹边的全部逻辑。
    assert PEGS[name] == peg.PEGS["shelf"]
    axis = ((0, 0, 0), (1, 0, 0))
    return peg._mount(body.rotate(*axis, 90), "shelf").rotate(*axis, -90)


def _reel():
    """绕芯与后挡圈一次旋转成形，面朝下时以斜面逐层扩展后挡圈。"""
    a, b, r = BORE_R, CORE_R, REEL_R
    lip = REEL_FRONT - FLANGE_T
    assert CORE_START - REAR_FLANGE >= r - b
    section = [
        (a, 10), (a, REEL_FRONT - 2.5), (a + 2.5, REEL_FRONT),
        (r, REEL_FRONT), (r, lip), (b, lip, REEL_ROOT),
        (b, CORE_START, REEL_ROOT), (r, REAR_FLANGE, 1.6),
        (r, peg.GAP, 1.2), (a + 2.5, peg.GAP), (a, peg.GAP + 2.5),
    ]
    body = rail._rounded("XZ", section).revolve(360, (0, 0), (0, 1))
    scallops = [(SCALLOP_CENTER * cos(radians(i)), SCALLOP_CENTER * sin(radians(i)))
                for i in range(45, 360, 90)]
    cutter = (cq.Workplane("XY", origin=(0, 0, lip - 0.1))
              .pushPoints(scallops).circle(SCALLOP_R).extrude(FLANGE_T + 0.2))
    body = body.cut(cutter)
    body = body.edges("|Z").filter(
        lambda e: e.Center().z > lip and abs(e.Center().y) > 1).fillet(SCALLOP_ROUND)
    for angle, w in zip((0, 180), TAIL_W):
        # 浅槽仅穿前挡圈。两端采用半圆消除锐边，沿半径滑入线头。
        end = r + w
        slit = (cq.Workplane("XY", origin=((TAIL_START + end) / 2, 0, lip - 0.1))
                .slot2D(end - TAIL_START + w, w).extrude(FLANGE_T + 0.2)
                .rotate((0, 0, 0), (0, 0, 1), angle))
        body = body.cut(slit)
    body = body.edges("|Z").filter(
        lambda e: e.Center().z > lip and abs(e.Center().x) > r - 0.5).fillet(1.8)
    body = body.faces(">Z").edges().filter(
        lambda e: e.Length() < 100).chamfer(0.6)
    return _mount(body, "reel")


def _comb():
    """每道前端敞开，尾端为与槽宽相同的半圆。挡唇与平台用圆弧过渡。"""
    top, down = -COMB_TOP, -COMB_BOTTOM
    deck, stop = -COMB_DECK, -COMB_DECK - COMB_STOP
    back = peg.GAP + COMB_BACK
    profile = [(peg.GAP, top), (back, top, 1.8), (back, deck, 3.0),
               (COMB_D - 10, deck, 2.2), (COMB_D - 5, stop, 2.2),
               (COMB_D, stop, 1.5), (COMB_D, down), (peg.GAP, down)]
    body = rail._rounded(rail._side(-COMB_WIDTH / 2), profile).extrude(COMB_WIDTH)
    for x, width in SLOTS:
        r = width / 2
        slot = (cq.Workplane("XZ", origin=(x, COMB_TOP + 0.1, 0))
                .moveTo(-r, COMB_SLOT_Z)
                .threePointArc((0, COMB_SLOT_Z - r), (r, COMB_SLOT_Z))
                .lineTo(r, COMB_D + 0.1).lineTo(-r, COMB_D + 0.1)
                .close().extrude(COMB_TOP - COMB_BOTTOM + 0.2))
        body = body.cut(slot)
    body = body.edges("|Y").filter(
        lambda e: e.Center().z > COMB_D - 0.01).fillet(COMB_TIP_R)
    body = body.faces("<Y").edges().chamfer(0.45)
    return _mount(body, "comb")


def _mesh(part):
    shape = part.val()
    assert shape.isValid() and len(shape.Solids()) == 1
    vertices, faces = shape.tessellate(MESH_LINEAR, MESH_ANGLE)
    mesh = trimesh.Trimesh([v.toTuple() for v in vertices], faces)
    assert mesh.is_volume and mesh.body_count == 1 and mesh.area_faces.min() > 1e-10
    return mesh


def build():
    """返回安装态封闭网格，交由项目统一打印旋转与预览。"""
    return {"duct": _mesh(_duct()), "reel": _mesh(_reel()),
            "comb": _mesh(_comb())}
