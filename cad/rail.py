"""滑槽系列，长度均为 mm。build() 只返回安装态网格，由项目统一预览和导出。

安装态 X 向右，Y 向上，Z 指向使用者。滑轨件原点与原板上缘中点对齐，
连片原点是两柱轴线中点在板正面的投影。尺寸在下方统一设置。
"""
from math import acos, cos, pi, sin, tan
from pathlib import Path

import cadquery as cq
import numpy as np
import shapely
import trimesh

# 原件限定板体 240 × 240 × 5，含背钩深 17.5，四角 R10。重建挂孔、背柱及柱心孔。
# 竖向长圆孔 5.32 × 15.32，含两端半圆，穿满 5 mm，双面无倒角。
# 60 个整孔、左右各 6 个半孔。扣颈宽 4.8，横向每侧 0.26。
BOARD_FILE = Path(__file__).resolve().parents[1] / "old_stl" / "3000.stl"
BOARD_WIDTH = 240.0
PLATE = 5.0
CORNER = 10.0
PITCH, SLOT_W, SLOT_H = 40., 5.32, 15.32
NECK, QUARTER_SEGMENTS = 4.8, 24     # 每个四分之一圆的线段数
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

# 四角圆柱 Ø8 × 6.5，柱心距邻边各 10。柱心 Ø3 圆孔从正面贯通到柱端，全长 11.5。
# 柱根 R1，端部 0.30 × 45° 导入，端面最薄壁 2.2。外圆 128 段，内孔 96 段。
POST_D, POST_INSET = 8.0, 10.0
POST_BORE_D, POST_BORE_SEGMENTS = 3.0, 96
POST_ROOT_R, POST_LEAD, POST_SEGMENTS = 1.0, 0.30, 128
POST_CENTERS = [(x, y) for x in (POST_INSET, BOARD_WIDTH - POST_INSET)
                for y in (POST_INSET, BOARD_WIDTH - POST_INSET)]

# 下角连片 34 × 14 × 3.2。双圆孔 Ø8.50，硬壁单侧余 0.25，贴板侧让开柱根，
# 最大口 Ø9.60，外缘倒角 0.25，最薄壁 1.95。每孔 8 条轴向可压筋，根部 R1，
# 筋冠 R0.4，高 0.29，筋顶内切 Ø7.92。仅筋顶局部压入 0.04，须试印校准。
POST_PITCH = 20.0
LINK_CLEARANCE = 0.25
RIB_COUNT, RIB_BITE = 8, 0.04
RIB_CROWN, RIB_ROOT = 0.4, 1.0
ROOT_RELIEF = 0.55
LINK_BACK_GAP = 0.25                 # 连片与板背的轴向距离，独立于孔壁余量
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
    "board": f"双面直孔 5.32 × 15.32 mm，四根 Ø{POST_D:g} mm 圆背柱，柱心 Ø{POST_BORE_D:g} mm 圆通孔。边缘半孔不可挂。正面贴床，背钩向上，三段钩唇下加局部支撑。有效打印面积至少 240 × 240 mm。",
    "join": f"适配 Ø{POST_D:g} mm 圆背柱，孔距 {POST_PITCH:g} mm，每孔 {RIB_COUNT} 条纵向防滑筋。大平面贴床，免支撑。大孔口朝板背，先压入两块板下方相邻的背柱，再一起上轨。",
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


def _boundary(triangles):
    """找出尚未封口的边，方向沿已保留的三角面。"""
    soup = np.asarray(triangles).reshape(-1, 3)
    mesh = trimesh.Trimesh(soup, np.arange(len(soup)).reshape(-1, 3))
    single = trimesh.grouping.group_rows(mesh.edges_sorted, require_count=1)
    return mesh.vertices[mesh.edges[single]]


def _slot_walls():
    """打印坐标。用同一条半槽曲线生成整孔和边缘开口，法向朝孔内。"""
    radius, offset = SLOT_W / 2, (SLOT_H - SLOT_W) / 2
    assert .2 <= radius - NECK / 2 <= .3 and offset > 0
    assert min(PLATE, PITCH / 2 - SLOT_H / 2 - CORNER) >= 1.6
    angle = np.linspace(0, np.pi / 2, QUARTER_SEGMENTS + 1)
    arc = np.column_stack((radius * np.sin(angle), -offset - radius * np.cos(angle)))
    half = np.vstack((arc, arc[::-1] * [1, -1]))
    whole = np.vstack((half, half[-2::-1] * [-1, 1]))  # 两半共用顶点，末点回到起点
    for row, y in enumerate(np.arange(PITCH / 2, BOARD_WIDTH, PITCH / 2)):
        for x in np.arange(row % 2 * PITCH / 2, BOARD_WIDTH + 1, PITCH):
            if x == 0:
                path = half[::-1]
            elif x == BOARD_WIDTH:
                path = half * [-1, 1]
            else:
                path = whole[::-1]
            xy = path + [x, y]
            front = np.column_stack((xy, np.zeros(len(xy))))
            back = front + [0, 0, PLATE]
            for a, b, c, d in zip(front, front[1:], back[1:], back):
                yield [a, b, c]
                yield [a, c, d]


def _post_shell(center):
    """同轴生成柱外壁、端面和贯穿整板的圆孔内壁。"""
    r, f = POST_D / 2, POST_ROOT_R
    assert min(POST_SEGMENTS, POST_BORE_SEGMENTS) >= 64 and f >= 1
    assert POST_BORE_D > 0 and r - POST_LEAD - POST_BORE_D/2 >= 1.6
    assert f < STANDOFF - POST_LEAD
    angle = np.arange(POST_SEGMENTS) * (2 * pi / POST_SEGMENTS)
    unit = np.column_stack((np.cos(angle), np.sin(angle)))
    profile = [(r + f * (1 - sin(a)), PLATE + f * (1 - cos(a)))
               for a in np.linspace(0, pi/2, 13)]
    profile += [(r, BACK - POST_LEAD), (r - POST_LEAD, BACK)]
    prev = None
    for radius, z in profile:
        ring = np.column_stack((center + unit * radius, np.full(POST_SEGMENTS, z)))
        if prev is not None:
            for a, b, c, d in zip(prev, np.roll(prev, -1, axis=0),
                                  np.roll(ring, -1, axis=0), ring):
                yield [a, b, c]
                yield [a, c, d]
        prev = ring
    # 孔壁由同一圈点贯穿 Z=0 至柱端，内表面法向朝孔心。端面封环复用上沿顶点。
    angles = np.arange(POST_BORE_SEGMENTS) * (2 * pi / POST_BORE_SEGMENTS)
    bore = center + POST_BORE_D/2 * np.column_stack((np.cos(angles), np.sin(angles)))
    front = np.column_stack((bore, np.zeros(POST_BORE_SEGMENTS)))
    end = front + [0, 0, BACK]
    for a, b, c, d in zip(front, np.roll(front, -1, axis=0), np.roll(end, -1, axis=0), end):
        yield [a, c, b]
        yield [a, d, c]
    cap = shapely.Polygon(ring[:, :2], [bore])
    tris = shapely.orient_polygons(shapely.constrained_delaunay_triangles(cap))
    for tri in tris.geoms:
        yield [[x, y, BACK] for x, y in list(tri.exterior.coords)[:3]]


def _board():
    # 在打印坐标下操作。旧件两面都已扩口，不能直接切小孔。
    # 保留背钩、上下边和四角的原始三角面，完整剔除旧柱及旧孔壁。
    original = trimesh.load_mesh(BOARD_FILE, process=False)
    t = original.triangles[:, :, [1, 0, 2]] * [1, 1, -1]
    x, y, z = np.moveaxis(t, 2, 0)
    dx, dy = np.minimum(x, BOARD_WIDTH - x), np.minimum(y, BOARD_WIDTH - y)
    corner = ((dx <= CORNER) & (dy <= CORNER)).all(axis=1)
    rim = (dy == 0).all(axis=1) | corner
    post = (np.hypot(dx - POST_INSET, dy - POST_INSET) < 5).all(axis=1)
    faces = list(t[~post & ((z.max(axis=1) > PLATE) | (rim & (np.ptp(z, axis=1) > 0)))])
    for center in POST_CENTERS:
        faces.extend(_post_shell(center))

    # 四个最外侧旧扩口都削到了外圆角。仅将截断处接回侧边切点。
    for a, b in _boundary(faces):
        if a[2] != b[2] and a[0] != b[0]:
            side = 0 if a[0] < BOARD_WIDTH / 2 else BOARD_WIDTH
            end = CORNER if a[1] < BOARD_WIDTH / 2 else BOARD_WIDTH - CORNER
            depth = 0 if a[2] + b[2] < PLATE else PLATE
            faces.append([b, a, [side, end, depth]])
    faces.extend(_slot_walls())

    # 每侧 6 个半孔之间及两端共 7 段直边。保留圆角切点处原件的分段。
    edges = _boundary(faces)
    for side in (0, BOARD_WIDTH):
        rows = edges[(edges[:, :, 0] == side).all(axis=1), :, 1:]
        y, z = rows.reshape(-1, 2).T
        ys = np.unique(y)
        assert len(ys) == 14
        for lo, hi in ys.reshape(-1, 2):
            border = [(lo, h) for h in np.unique(z[y == lo])[::-1]]
            border += [(hi, h) for h in np.unique(z[y == hi])]
            for tri in shapely.constrained_delaunay_triangles(shapely.Polygon(border)).geoms:
                yz = shapely.orient_polygons(tri, exterior_cw=side == 0).exterior.coords
                faces.append([[side, s, h] for s, h in yz[:3]])

    # 按实有边界补正背平面。受约束三角剖分保留每条公共边，无重叠盖面。
    edges = _boundary(faces)
    for depth in (0, PLATE):
        lines = edges[(edges[:, :, 2] == depth).all(axis=1), :, :2]
        surface = max(shapely.polygonize(shapely.linestrings(lines)).geoms, key=lambda p: p.area)
        assert surface.is_valid and len(surface.interiors) == 64  # 60 整孔 + 四柱
        caps = shapely.constrained_delaunay_triangles(surface)
        xy = shapely.get_coordinates(shapely.orient_polygons(caps, exterior_cw=depth == 0))
        faces.extend(np.column_stack((xy, np.full(len(xy), depth))).reshape(-1, 4, 3)[:, :3])
    vertices = np.asarray(faces).reshape(-1, 3)
    mesh = trimesh.Trimesh(vertices, np.arange(len(vertices)).reshape(-1, 3))
    assert mesh.is_volume and mesh.body_count == 1 and mesh.euler_number == 2 - 2 * 64
    # 从正面贴床的打印姿态转回安装态，上缘中点为原点。
    mesh.vertices = (mesh.vertices - [BOARD_WIDTH / 2, 0, 0]) @ ROT["board"]
    return mesh


def _ribbed_bore(x, bottom):
    """按相切圆弧画孔的负形，整条筋与孔壁连续，避免拼接小实体。"""
    r = POST_D / 2 + LINK_CLEARANCE
    tip = POST_D / 2 - RIB_BITE
    # 筋冠圆心在凸起背后，筋根圆心在孔内。两圆外切，筋根与基孔内切。
    a, b = tip + RIB_CROWN, r - RIB_ROOT
    pitch = 2 * pi / RIB_COUNT
    alpha = acos((a*a + b*b - (RIB_CROWN + RIB_ROOT)**2) / (2*a*b))
    beta = acos((a*a + (RIB_CROWN + RIB_ROOT)**2 - b*b) / (2*a*(RIB_CROWN + RIB_ROOT)))
    assert 0 < alpha < pitch/2 and RIB_ROOT >= 1
    def point(radius, angle):
        return np.array([radius * cos(angle), radius * sin(angle)])

    path = cq.Workplane('XY', origin=(x, 0, bottom - .1)).moveTo(*point(r, -alpha))
    for k in range(RIB_COUNT):
        theta = k * pitch
        crown = point(a, theta)
        left, right = [point(b, theta + s*alpha) for s in (-1, 1)]
        middle = (beta - alpha)/2
        path = (path.threePointArc(tuple(left + point(RIB_ROOT, theta + middle)),
                                   tuple(crown - point(RIB_CROWN, theta + beta)))
                .threePointArc(tuple(point(tip, theta)), tuple(crown - point(RIB_CROWN, theta - beta)))
                .threePointArc(tuple(right + point(RIB_ROOT, theta - middle)), tuple(point(r, theta + alpha)))
                .threePointArc(tuple(point(r, theta + pitch/2)), tuple(point(r, theta + pitch - alpha))))
    tool = path.close().extrude(LINK_T + .2)
    # 两端 45° 导入。朝板背的大口让开 R1 柱根；朝外的小口只削低筋顶。
    for z, direction, mouth in ((bottom, 1, r), (bottom + LINK_T, -1, r + ROOT_RELIEF)):
        cone = cq.Solid.makeCone(mouth + .1, tip - .1, mouth - tip + .2,
                                 (x, 0, z - direction*.1), (0, 0, direction))
        tool = tool.union(cone)
    return tool


def _link():
    mouth = POST_D / 2 + LINK_CLEARANCE + ROOT_RELIEF
    assert .2 <= LINK_CLEARANCE <= .3 and .2 <= LINK_BACK_GAP <= .3
    assert min(LINK_W/2 - mouth - LINK_BEVEL, POST_PITCH - 2*mouth, LINK_T) >= 1.6
    assert 2*(LINK_CLEARANCE + RIB_BITE) + ROOT_RELIEF < LINK_T
    bottom = -PLATE - LINK_BACK_GAP - LINK_T
    blank = (cq.Workplane("XY", origin=(0, 0, bottom))
             .slot2D(POST_PITCH + LINK_W, LINK_W).extrude(LINK_T)
             .faces(">Z or <Z").edges().chamfer(LINK_BEVEL))
    bore = _ribbed_bore(-POST_PITCH / 2, bottom)
    return blank.cut(bore).cut(bore.translate((POST_PITCH, 0, 0)))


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
