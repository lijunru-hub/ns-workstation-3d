"""工作台扩展件。几何单位 mm，安装态 X 向右、Y 向上、Z 朝使用者。

建模态用 X 向右、Y 朝隔板、Z 向上。三个挂件原点均为同排挂孔的中点，
桌面线座原点为底面中心。挂件共用 peg.py 的钩颈、夹口和背扣曲线。
"""
from math import cos, radians, sin, sqrt, tan

import cadquery as cq

if __package__:
    from . import peg
else:
    import peg


# 线尾停靠座 138 × 30 × 22。5 槽从上方斜放线身，不用穿接头。
# 可用线径依次为 4、4、5、6、7，单边留 0.25。接头最窄处应大于对应槽口。
DOCK_W, DOCK_D, DOCK_H = 138.0, 30.0, 22.0
WIRES = (4.0, 4.0, 5.0, 6.0, 7.0)
WIRE_GAP, CHANNEL_PITCH = 0.25, 24.0
CHANNEL_SLOPE, TURN_R, SEAT_Z, BEND_Z = 39.0, 6.0, 7.0, 8.9
DOCK_R, ENTRY_R = 7.0, 1.6

# 工具架外形 152 × 42 × 28，孔架板厚 10.5、后立壁 5。
# 三个通孔分别容纳不同直径的工具杆，两端各有一道适合镊子的长孔。
BITS_W, BITS_D, BITS_H = 152.0, 42.0, 28.0
BITS_FLOOR, BITS_BACK, BITS_ROOT = 10.5, 5.0, 3.5
BORES, BORE_PITCH, BORE_FROM_BACK = (8.0, 10.0, 12.0), 29.0, 25.0
TWEEZER_L, TWEEZER_W = 16.0, 6.5

# 便笺袋 178 × 42 × 116。上宽下窄，底部外深 24、前口低于背部 28。
# A6 横放，正面留弧形取纸口。倾斜面保持约 11.6°，从底部向上直接打印。
MAIL_W, MAIL_D, MAIL_H = 178.0, 42.0, 116.0
MAIL_BASE_D, MAIL_DROP, MAIL_WALL, MAIL_FLOOR = 24.0, 28.0, 2.8, 3.2
MAIL_R, MAIL_ROOT, MAIL_CUT_W, MAIL_CUT_H = 8.0, 2.6, 92.0, 30.0

# 跨板陈列架 224 × 86 × 48。后壁与侧壁 3.2、底板 4，前沿总高 14。
# 四钩跨在拼缝两边，各板承接两钩。底板双列鱼骨形透气窗，后壁竖窗。
BRIDGE_W, BRIDGE_D, BRIDGE_H = 224.0, 86.0, 48.0
BRIDGE_WALL, BRIDGE_FLOOR, BRIDGE_DROP = 3.2, 4.0, 34.0
BRIDGE_BACK_R, BRIDGE_FRONT_R, BRIDGE_ROOT = 7.0, 14.0, 3.2
VENT_COUNT, VENT_W, VENT_PITCH, VENT_ANGLE = 7, 5.8, 12.5, 12.0
VENT_MIN, VENT_MAX, BACK_SLOT_W = 30.0, 54.0, 6.0

GAP = peg.GAP
TOP = peg.BACK_TOP
PITCH = peg.PITCH
CHAMFER = 0.7
# 斜袋及圆孔使用不等距倒角。首层朝外的横向扩展比上移距离小，避免塌边。
BEVEL_X, BEVEL_Z = 0.56, 0.9
PEGS = {
    "bits": [-PITCH, PITCH],
    "mail": [-PITCH, PITCH],
    "bridge": [i * PITCH / 2 for i in (-5, -3, 3, 5)],
}
ROT = {name: [[1, 0, 0], [0, 0, -1], [0, 1, 0]] for name in ("dock", *PEGS)}
NOTES = {
    "dock": "平底朝下，免支撑，底面可贴双面胶。线槽适配线径 4 / 4 / 5 / 6 / 7 mm，线头须宽于槽。",
    "bits": "工具孔朝上，仅两只背扣下方局部支撑。中间通孔 Ø8 / 10 / 12，端孔 16 × 6.5 mm。",
    "mail": "袋口朝上，仅背扣下局部支撑，窄底建议加 5 mm 防翘边。适合 A6 横放。",
    "bridge": "大平底朝下，仅四只背扣下局部支撑。先调齐相邻板再挂，建议 5 圈壁，只放轻物。",
}


def _mounted(body, name):
    """背扣轮廓直接复用原挂件，按实测接触面选取根部相交棱倒 R1.05。"""
    for x in PEGS[name]:
        body = body.union(peg._peg(x))

    def at_root(edge):
        b = edge.BoundingBox()
        return (abs(b.ymin + GAP) < 1e-5 and abs(b.ymax + GAP) < 1e-5
                and b.zmin >= peg.NECK_TOP - peg.NECK_H - 1e-5
                and b.zmax <= peg.NECK_TOP + 1e-5)

    return body.edges().filter(at_root).fillet(peg.ROOT_R)


def _wire_channel(x, diameter):
    # 以中心线为基准作等宽圆弧转弯。线身压入后落入偏置的 U 形底座，
    # 自重或垂直轻拉不会使线身沿直槽滑出，不依赖薄弹片的挠曲。
    half = diameter / 2 + WIRE_GAP
    a, r = radians(CHANNEL_SLOPE), TURN_R
    assert 0 < CHANNEL_SLOPE <= 45 and r - half >= 1.0 and SEAT_Z - half >= 1.6

    def bend(sign, theta):
        radius = r - sign * half
        return r - radius * cos(theta), BEND_Z + radius * sin(theta)

    def upper(sign):
        x1, z1 = bend(sign, a)
        return x1 + tan(a) * (DOCK_H + 1 - z1), DOCK_H + 1

    return (cq.Workplane("XZ", origin=(x, DOCK_D/2 + 1, 0))
            .moveTo(-half, SEAT_Z)
            .threePointArc((0, SEAT_Z - half), (half, SEAT_Z))
            .lineTo(half, BEND_Z)
            .threePointArc(bend(1, a/2), bend(1, a))
            .lineTo(*upper(1)).lineTo(*upper(-1)).lineTo(*bend(-1, a))
            .threePointArc(bend(-1, a/2), (-half, BEND_Z))
            .close().extrude(DOCK_D + 2))


def _dock():
    body = (cq.Workplane("XY").rect(DOCK_W, DOCK_D).extrude(DOCK_H)
            .edges("|Z").fillet(DOCK_R).edges("<Z").chamfer(CHAMFER))
    for i, diameter in enumerate(WIRES):
        center = (i - (len(WIRES) - 1)/2) * CHANNEL_PITCH - 4.5
        body = body.cut(_wire_channel(center, diameter))
    return body.edges("|Y and >Z").fillet(ENTRY_R)


def _outline(w, d, z0, h, r_back, r_front, inset=0):
    return (cq.Workplane("XY", origin=(0, -GAP - d/2, z0))
            .rect(w - 2*inset, d - 2*inset).extrude(h)
            .edges("|Z and >Y").fillet(r_back - inset)
            .edges("|Z and <Y").fillet(r_front - inset))


def _bits():
    z0 = TOP - BITS_H
    part = (_outline(BITS_W, BITS_D, z0, BITS_H, 3, 10)
            .edges("<Z").chamfer(BEVEL_Z, BEVEL_X))
    # 刀具体穿透两侧，在后壁和孔板交接处留足内圆角。
    reach = BITS_D - BITS_BACK + 1
    step = (cq.Workplane("XY", origin=(0, -GAP-BITS_BACK-reach/2, z0+BITS_FLOOR))
            .rect(BITS_W+2, reach).extrude(BITS_H)
            .edges("|X and >Y and <Z").fillet(BITS_ROOT))
    part = part.cut(step).edges("|X and >Z").fillet(1.4)
    for index in range(-2, 3):
        x = index * BORE_PITCH
        tool = cq.Workplane("XY", origin=(x, -GAP-BORE_FROM_BACK, z0-1))
        if abs(index) == 2:
            tool = tool.slot2D(TWEEZER_L, TWEEZER_W, angle=90)
        else:
            tool = tool.circle(BORES[index+1]/2)
        part = part.cut(tool.extrude(BITS_FLOOR + 2))

    def bore(edge):
        b = edge.BoundingBox()
        return (b.zlen < 1e-5 and b.xmin > -BITS_W/2+5 and b.xmax < BITS_W/2-5
                and b.ymin > -GAP-BITS_D+5 and b.ymax < -GAP-BITS_BACK-5)

    return _mounted(part.edges().filter(bore).chamfer(BEVEL_X, BEVEL_Z), "bits")


def _mail():
    z0, front = TOP - MAIL_H, TOP - MAIL_DROP
    slope = (MAIL_D - MAIL_BASE_D) / (MAIL_H - MAIL_DROP)
    assert 0 < slope <= 1

    def envelope(inner):
        # 前面按斜率补偿法线厚度，内外表面保持平行。
        t = MAIL_WALL if inner else 0
        start = z0 + (MAIL_FLOOR if inner else 0)
        rear_top = TOP + 2 if inner else TOP
        front_top = TOP + 2 if inner else front

        def y(z):
            return -GAP - MAIL_BASE_D - slope*(z-z0) + t * sqrt(1 + slope*slope)

        shape = (cq.Workplane("YZ", origin=(-MAIL_W/2+t, 0, 0))
                 .moveTo(-GAP-t, start).lineTo(y(start), start)
                 .lineTo(y(front_top), front_top).lineTo(-GAP-t, rear_top)
                 .close().extrude(MAIL_W-2*t))
        return shape.edges().filter(lambda e: e.BoundingBox().zlen > MAIL_H/2).fillet(MAIL_R-t)

    body = envelope(False).edges("<Z").chamfer(BEVEL_X, BEVEL_Z)
    body = body.cut(envelope(True).edges("<Z").fillet(MAIL_ROOT))
    # 从前壁向中间开弧形缺口，刀具截止在袋内，保留完整后壁。
    r = ((MAIL_CUT_W/2)**2 + MAIL_CUT_H**2) / (2*MAIL_CUT_H)
    notch = (cq.Workplane("XZ", origin=(0, -GAP-MAIL_BASE_D/2, front+r-MAIL_CUT_H))
             .circle(r).extrude(MAIL_D+2))
    body = body.cut(notch)
    # 缺口圆柱与倾斜上沿相交为一小段椭圆，过渡到两侧平直段。
    body = body.edges().filter(
        lambda e: e.geomType() == "ELLIPSE" and abs(e.Center().z - front) < 2
        and abs(abs(e.Center().x) - MAIL_CUT_W/2) < 3).fillet(5)
    return _mounted(body, "mail")


def _bridge():
    w, d, h = BRIDGE_W, BRIDGE_D, BRIDGE_H
    bottom = TOP - h
    outside = (_outline(w, d, bottom, h+1, BRIDGE_BACK_R, BRIDGE_FRONT_R)
               .edges("<Z").chamfer(CHAMFER))
    cavity = (_outline(w, d, bottom+BRIDGE_FLOOR, h+2,
                       BRIDGE_BACK_R, BRIDGE_FRONT_R, BRIDGE_WALL)
              .edges("<Z").fillet(BRIDGE_ROOT))
    # 两侧用连续相切弧线从高背落到前沿。保留一圈连续的承力边框。
    body = outside.cut(cavity).cut(peg._lower_lip(w, d, BRIDGE_DROP, BRIDGE_FRONT_R))
    body = body.edges().filter(
        lambda e: e.geomType() == "LINE" and e.Length() > w/2
        and abs(e.Center().z - (TOP-BRIDGE_DROP)) < 1e-5).fillet(1.0)
    for sign in (-1, 1):
        for i in range(VENT_COUNT):
            length = VENT_MIN + (VENT_MAX-VENT_MIN) * sin((i+1)*radians(180)/(VENT_COUNT+1))
            x = sign*(14 + i*VENT_PITCH)
            vent = (cq.Workplane("XY", origin=(x, -GAP-d/2, bottom-1))
                    .slot2D(length, VENT_W, angle=90+sign*VENT_ANGLE)
                    .extrude(BRIDGE_FLOOR+2))
            body = body.cut(vent)
        for x, length in ((20, 30), (40, 23), (80, 23)):
            window = (cq.Workplane("XZ", origin=(sign*x, 1, bottom+h/2))
                      .slot2D(length, BACK_SLOT_W, angle=90).extrude(BRIDGE_WALL+2))
            body = body.cut(window)
    return _mounted(body, "bridge")


def build():
    result = {key: peg._mesh(make()) for key, make in (
        ("dock", _dock), ("bits", _bits), ("mail", _mail), ("bridge", _bridge))}
    result["dock"].vertices[abs(result["dock"].vertices) < 1e-9] = 0
    return result
