"""单孔理线夹，尺寸 mm。孔心为原点，X 向右、Y 向上、Z 朝使用者。

安装包围盒（宽×高×含扣深）横款 4.8×11.8×14.55，竖款 11.8×10.4×14.55。
背扣始终竖直。线槽开向板面，先放线再落座，无需掰开打印层或穿过插头。
"""
from math import sqrt
import cadquery as cq

if __package__:
    from . import peg, rail
else:
    import peg
    import rail


# 原板最窄孔 5.3197 × 15.3197，厚 5。扣宽 4.8，横向余量每侧约 0.26。
WIDTH, PLATE = peg.PEG_W, peg.BOARD_T
THROAT = 5.1                      # 仅这两款单孔理线夹收紧，其他板挂件沿用 peg.THROAT
GAP = (THROAT - PLATE) / 2        # 板厚 5，居中前后各 0.05。线槽尺寸独立
TOP, NECK, END = -peg.NECK_TOP, peg.NECK_H, peg.TOE_H  # 距孔心向下 2、颈高 3.2、底端 12.4
ROOT = peg.ROOT_R                  # 夹板内角 R1.05，沿用原板已验证的下放路径
TOE, SPACE = 2.0, 3.0             # 薄舌厚度、板后可用净深。居中伸出 2.05，贴板最深 2.10
WIRE, PLAY = 4.5, 0.25            # 单根线的最大外径、线身两侧各留余量
WALL, DEPTH = 2.0, 3.0            # 环壁厚度、线心离板面距离
EDGE, TIP = 0.18, 0.8             # 首层 45° 防象脚倒角、末端外圆角
SEAT = WIRE / 2 + PLAY            # 直通开口 5，半圆座 R2.5
H_AXIS = TOP + WIDTH + SEAT       # 横线轴 (X, -9.3, 3)
V_AXIS = WIDTH / 2 + SEAT         # 竖线轴 (4.9, Y, 3)
INNER = -(PLATE + GAP)
REAR = INNER - TOE

PEGS = {"cliph": [0], "clipv": [0]}
ROT = {"cliph": peg.ROT["hook"], "clipv": rail.ROT["cable"]}
_GUIDE = (f"免支撑。建议 PETG、4 圈壁、100% 直线填充。单线外径 ≤ {WIRE:g} mm。"
          f"从夹背放线，背扣对准竖长整孔推入，下放 {peg.RAISE:g} mm。"
          f"居中伸出板后 {TOE + GAP:g} mm，贴板时最深 {TOE + 2*GAP:g} mm，建议留足 {SPACE:g} mm。")
NOTES = {"cliph": "宽侧面贴床。" + _GUIDE, "clipv": "扣顶和线槽端面一起贴床。" + _GUIDE}


def _hoop(path):
    """两款共用朝板开口的圆弧。局部坐标为 (离板深度, 从基座向线心的距离)。

    从线槽内侧绕自由端走到外侧。靠背扣的一端加宽到 4.8，圆弧间保持相切。
    """
    a, d, r, t = WIDTH + SEAT, DEPTH, SEAT, WALL
    k, R = sqrt(0.5), r + t
    b, u = a + r, GAP + TIP
    return (path.lineTo(d, WIDTH)
            .threePointArc((d+r, a), (d, b))
            .lineTo(u, b)
            .threePointArc((u-TIP*k, b+TIP*(1-k)), (GAP, b+TIP))
            .lineTo(GAP, b+t-TIP)
            .threePointArc((u-TIP*k, b+t-TIP*(1-k)), (u, b+t))
            .lineTo(d, b+t)
            .threePointArc((d+R*k, a+R*k), (d+R, a))
            .lineTo(d+R, R)
            .threePointArc((d+R*k, R-R*k), (d, 0)))


def horizontal():
    """侧放，轮廓一次拉伸。线身先从薄舌下端进夹板缝，再推向圆座。"""
    plane = cq.Plane((-WIDTH/2, -TOP, 0), xDir=(0, 0, 1), normal=(1, 0, 0))
    end, lip = END - TOP, WIDTH - NECK - ROOT
    assert lip > EDGE
    outline = rail._rounded(plane, [
        (0, 0), (REAR, 0, 1.4), (REAR, end, TIP), (INNER, end, TIP),
        (INNER, NECK, ROOT), (GAP, NECK, ROOT), (GAP, WIDTH, lip*0.65),
        (DEPTH/2, WIDTH),
    ], closed=False)
    body = _hoop(outline).close().extrude(WIDTH)
    return body.faces(">X or <X").edges().chamfer(EDGE)


def vertical():
    """以扣顶为首层，朝下长出两条腿。让开中间的板厚，避免打印横桥。

    槽在扣颈右侧，线身可从背面平移进入。板缝刀具沿 X 两端穿出。
    """
    plane = cq.Plane((-WIDTH/2, -TOP, 0), xDir=(0, 0, 1), normal=(0, 1, 0))
    outline = rail._rounded(plane, [
        (0, 0), (REAR, 0, TIP), (REAR, WIDTH, TIP), (0, WIDTH),
    ], closed=False)
    blank = _hoop(outline).close().extrude(TOP-END)
    low = TOP + NECK
    slot = rail._rounded(rail._side(-WIDTH/2 - 0.2), [
        (INNER, END+1), (INNER, low, ROOT), (GAP, low, ROOT), (GAP, END+1),
    ]).extrude(WIDTH+0.4)
    # 槽底两侧凸棱沿相切圆弧收边，背舌完全抵住板背时也避开圆孔末端。
    body = blank.cut(slot).edges("|Z").filter(
        lambda e: abs(e.Center().y+low) < 1e-5).fillet(peg.EDGE_R)
    return body.faces(">Y or <Y").edges().chamfer(EDGE)


def build():
    assert min(WALL, TOE, NECK) - 2*EDGE >= 1.6 and ROOT >= 1
    assert 0.2 <= PLAY <= 0.3 and GAP > 0
    assert DEPTH - WIRE/2 >= GAP and min(WALL, TOE) > 2*TIP
    assert SPACE - TOE - 2*GAP >= 0.2 and PLATE+2*GAP >= WIRE+2*PLAY
    return {"cliph": rail._mesh(horizontal()), "clipv": rail._mesh(vertical())}
