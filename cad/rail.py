"""滑槽系列，长度均为 mm。build() 只返回安装态网格，由项目统一预览和导出。

安装态 X 向右，Y 向上，Z 指向使用者。滑轨件原点与原板上缘中点对齐，
连片原点是两柱轴线中点在板正面的投影。尺寸在下方统一设置。
"""
from math import acos, sin, tan
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh

# 原板 240 × 240 × 5，含背钩厚 17.5，安装孔和圆角完整使用原始网格。
BOARD_FILE = Path(__file__).resolve().parents[1] / "old_stl" / "3000.stl"
BOARD_WIDTH = 240.0
PLATE = 5.0
STANDOFF = 6.5                       # 原板支脚从背面伸出
BACK = PLATE + STANDOFF              # 挡板平面在 Z = -11.5
HOOK_WIDTH = 35.0
HOOK_REACH = 17.5
HOOK_ROOT_R = 1.25
HOOK_CAP = 0.4                       # 旧钩槽最薄 1.2，新件外顶面抬高 0.4 至 1.6
# 原件实测，依次为 Z 和距顶部的下行距离。保留槽内接触面及钩内圆弧折线，
# 接入新背板的承力内角 R1.25，圆角距轨道接触面尚有 5.25 mm。
# 若滑槽上方另有压边，先确认原钩上方额外留有 0.4 mm 空间。
HOOK_PROFILE = [
    (-PLATE, 7, HOOK_ROOT_R), (-BACK, 7), (-BACK, 2),
    (-12.1608, 1.4327), (-13, 1.2), (-13.8392, 1.4327),
    (-14.5, 2), (-14.5, 3.6), (-HOOK_REACH, 3.6), (-HOOK_REACH, -HOOK_CAP)
]

# 下角背柱连片。轮廓 34 × 14，双圆孔 Ø8.5，最薄边 2.75，孔沿倒角 0.25。
POST_D = 8.0
POST_PITCH = 20.0
CLEARANCE = 0.25
LINK_W = 14.0
LINK_T = 3.2
LINK_BEVEL = 0.25

# 理线器 35 × 58.4 × 49.5。三道竖向开放理线槽，颈宽 8，配 Ø7.5 以内的线；
# 圆座 Ø8.6，中心距 10.6，圆座间最薄 2.0，入口导角后最薄 1.8。
CABLE_H, CABLE_FRONT = 58.0, 32.0
CENTER_PITCH = 10.6
SEAT_D, SEAT_Z = 8.6, 12.0
ENTRY = 8.0
FLARE = 0.4
RAMP_START = 10.0
RAMP_RUN = 35.0                       # 前伸 32 / 下行 35，小于 45°

# 耳机及绕线架 35 × 84.4 × 90.5，约 60 深的弧形托面，挡唇厚 9，
# 三角穿带孔后侧立壁 5.5。两种轨道件都用全宽背撑落在 Z = -11.5。
LOOP_H, LOOP_FRONT = 84.0, 73.0
SADDLE = 62.0
SADDLE_R = 182.0
LIP_T, LIP_TOP = 9.0, 29.0
MESH_LINEAR, MESH_ANGLE = 0.02, 0.075

# 每行是一个打印轴在安装坐标中的分量，都是刚体旋转，不镜像。
ROT = {
    "board": [[1, 0, 0], [0, -1, 0], [0, 0, -1]],
    "join":  [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
    "cable": [[1, 0, 0], [0, 0, 1], [0, -1, 0]],
    "loop":  [[0, 0, 1], [0, -1, 0], [1, 0, 0]],
}
NOTES = {
    "board": "原板正面朝下，背钩向上，建议在三段钩唇下局部支撑并确认热床净宽至少 240 mm。",
    "join": "大平面贴床，孔轴竖直，免支撑。先套入两块板下方相邻的背柱，再一起上轨。",
    "cable": "挂钩顶面朝下，免支撑，建议加 6 mm 外防翘边。钩顶加厚 0.4 mm，先确认上方净空。",
    "loop": "左侧面平放，免支撑，建议 5 圈外壁。钩顶加厚 0.4 mm，先确认上方净空。",
}


def _rounded(plane, corners, *, closed=True):
    """创建含指定相切圆角的轮廓，末端要续画时保留开口。每点为 (横坐标, 纵坐标[, R])。"""
    pts = [np.asarray(p[:2], dtype=float) for p in corners]
    outline = cq.Workplane(plane).moveTo(*pts[0])
    for i in range(1, len(pts)):
        p = pts[i]
        if len(corners[i]) == 2:
            outline = outline.lineTo(*p)
            continue
        r = corners[i][2]
        a, b = pts[i - 1] - p, pts[(i + 1) % len(pts)] - p
        a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
        half = acos(np.clip(a @ b, -1, 1)) / 2
        trim = r / tan(half)
        middle = p + (a + b) / np.linalg.norm(a + b) * r * (1 / sin(half) - 1)
        outline = outline.lineTo(*(p + trim * a)).threePointArc(tuple(middle), tuple(p + trim * b))
    return outline.close() if closed else outline


def _side(start_x):
    # 侧视图采用 (Z, -Y)，沿 +X 拉伸，便于直接照实测数据输入背钩。
    return cq.Plane(origin=(start_x, 0, 0), xDir=(0, 0, 1), normal=(1, 0, 0))


def _rail(front, height):
    # 支脚末端与板上四根背柱等深。过渡斜面在理线器的打印方向上恰为 45°。
    foot = [(-BACK, height), (-BACK, height - 6),
            (-PLATE, height - 6 - STANDOFF, 2)]
    return _rounded(_side(-HOOK_WIDTH / 2), front + foot + HOOK_PROFILE).extrude(HOOK_WIDTH)


def _board():
    mesh = trimesh.load_mesh(BOARD_FILE, process=False)
    mesh.merge_vertices()
    # 原件的 x 是下行距离，y 是从左往右的距离，z 已是负的背向深度。
    mesh.apply_transform([[0, 1, 0, -BOARD_WIDTH / 2], [-1, 0, 0, 0],
                          [0, 0, 1, 0], [0, 0, 0, 1]])
    return mesh


def _link():
    bottom = -PLATE - CLEARANCE - LINK_T
    blank = (cq.Workplane("XY", origin=(0, 0, bottom))
             .slot2D(POST_PITCH + LINK_W, LINK_W).extrude(LINK_T))
    bores = (cq.Workplane("XY", origin=(0, 0, bottom - 0.1))
             .pushPoints([(-POST_PITCH / 2, 0), (POST_PITCH / 2, 0)])
             .circle(POST_D / 2 + CLEARANCE).extrude(LINK_T + 0.2))
    return blank.cut(bores).faces(">Z or <Z").edges().chamfer(LINK_BEVEL)


def _cable():
    body = _rail([(0, -HOOK_CAP), (0, RAMP_START, 4),
                  (CABLE_FRONT, RAMP_START + RAMP_RUN, 5),
                  (CABLE_FRONT, CABLE_H, 3)], CABLE_H)
    # 从前面插入线身，末端圆座便于停放 HDMI 等线材，不用把插头穿过孔。
    r, a, f = SEAT_D / 2, ENTRY / 2, CABLE_FRONT
    assert CENTER_PITCH - max(SEAT_D, ENTRY + 2 * FLARE) >= 1.6
    for x in (-CENTER_PITCH, 0, CENTER_PITCH):
        slot = (cq.Workplane("XZ", origin=(x, 0.1, 0))
                .moveTo(-r, SEAT_Z)
                .threePointArc((0, SEAT_Z - r), (r, SEAT_Z))
                .lineTo(a, f - 5)
                .lineTo(a, f - 2)
                .lineTo(a + FLARE, f)
                .lineTo(a + FLARE, f + 0.1)
                .lineTo(-a - FLARE, f + 0.1)
                .lineTo(-a - FLARE, f)
                .lineTo(-a, f - 2)
                .lineTo(-a, f - 5)
                .close().extrude(CABLE_H + 0.2))
        body = body.cut(slot)
    return body


def _loop():
    body = _rail([(0, -HOOK_CAP), (0, 48, 4), (SADDLE / 2, 44, SADDLE_R),
                  (SADDLE, 48, 4), (LOOP_FRONT - LIP_T, LIP_TOP, 3.5),
                  (LOOP_FRONT, LIP_TOP, 3.5), (LOOP_FRONT, 57, 7),
                  (53, 60, 15), (0, LOOP_H, 8)], LOOP_H)
    # 穿带孔贯穿两侧，保留底部斜撑。首点放在直线段，三个角均为相切圆弧。
    hole = _rounded(_side(-HOOK_WIDTH / 2 - 0.1),
                    [(18, 54), (47, 54, 3), (0.5, 75, 4), (0.5, 54, 3)])
    return body.cut(hole.extrude(HOOK_WIDTH + 0.2))


def _mesh(part):
    shape = part.val()
    if not shape.isValid() or len(shape.Solids()) != 1:
        raise ValueError("滑轨件实体无效或有分离实体")
    vertices, faces = shape.tessellate(MESH_LINEAR, MESH_ANGLE)
    mesh = trimesh.Trimesh([p.toTuple() for p in vertices], faces)
    if not mesh.is_volume or mesh.body_count != 1:
        raise ValueError("滑轨件网格未封闭或有分离实体")
    return mesh


def build() -> dict[str, trimesh.Trimesh]:
    return {"board": _board(), "join": _mesh(_link()),
            "cable": _mesh(_cable()), "loop": _mesh(_loop())}
