"""双孔短挂钩，单位 mm。以原板上孔中心为原点，X 向右、Y 向上、Z 朝人。

参照 MakerWorld 576482 的上钩下销布置，按 3000.stl 的喉口独立绘制。
安装宽 4.8、高 43.2、含背扣深 38.5；侧放打印，Z 高 4.8，无通孔。
"""
import peg
import rail

# 适配原板 5.32 × 15.32 竖长孔，板厚 5，前后各让 0.25，颈部单侧让 0.26。
WIDTH = peg.PEG_W                   # 4.8，整件等宽，首层与钩臂受力方向平行
PITCH = peg.PITCH                   # 同列孔心距 40
GAP, PLATE = peg.GAP, peg.BOARD_T
TOP, NECK = -peg.NECK_TOP, peg.NECK_H  # 背扣顶距上孔心向下 2，颈高 3.2
TOE_END, TOE_T = peg.TOE_H, peg.TOE_T  # 12.4、3，抬高 7.2 后推入
PIN_DEPTH = 4.6                     # 下销从板面伸入，穿过最窄处，止于板内
ROOT_R = peg.ROOT_R                 # 背扣和下销内角 R1.05
SPINE, OPENING, LIP = 4.4, 20.0, 5.6  # 背脊厚、钩内净开口、上翘挡头厚
SEAT, RISE = 18.5, 8.5             # 钩臂托面距上孔心、挡头高度
ARM, HAUNCH = 6.0, 11.0            # 钩臂从前端向根部加厚
SADDLE_R, BRACE_R = 3.5, 8.0       # 托面与背脊、底斜撑与背脊的相切过渡
EDGE = 0.22                        # 两侧 45° 去锐边，底面收边避免象脚

PEGS = {"shorthook": [0, 0]}
PEG_Y = {"shorthook": [0, -PITCH]}
ROT = {"shorthook": peg.ROT["hook"]}
NOTES = {"shorthook": "宽侧面贴床，免支撑。建议 PETG、4 圈壁、100% 填充。同列两整孔距 40 mm，上钩下销一起抬高 7.2 mm，推入后下放。"}


def profile():
    """侧截面用 (离板前伸量, 距上孔向下距离) 标点，三元组末项为相切圆角半径。"""
    inner = -(PLATE + GAP)
    rear = inner - TOE_T
    back = GAP + SPINE
    lip = back + OPENING
    front = lip + LIP
    low = TOP + NECK
    end = PITCH + low
    tip = SEAT - RISE
    assert min(WIDTH, NECK, SPINE, LIP, ARM, TOE_T) - 2 * EDGE >= 1.6
    assert min(ROOT_R, SADDLE_R, BRACE_R) >= 1 and 0.2 <= GAP <= 0.3
    # 单条封闭轮廓贯穿全宽，两销之间的直背脊在背扣受拉时抵住板面。
    points = [
        (GAP, SEAT), (GAP, low, ROOT_R), (inner, low, ROOT_R),
        (inner, TOE_END, 0.8), (rear, TOE_END, 0.8), (rear, TOP, 1.8),
        (back, TOP, 2.0), (back, SEAT, SADDLE_R), (lip, SEAT, 2.3),
        (lip, tip, LIP * 0.47), (front, tip, LIP * 0.47),
        (front, SEAT + ARM - (HAUNCH - ARM) * LIP / OPENING, 7.0),
        (back, SEAT + HAUNCH, BRACE_R), (back, end, 1.8),
        (-PIN_DEPTH, end, 0.8), (-PIN_DEPTH, PITCH + TOP, 0.8),
        (GAP, PITCH + TOP, ROOT_R),
    ]
    body = rail._rounded(rail._side(-WIDTH / 2), points).extrude(WIDTH)
    return body.faces(">X or <X").edges().chamfer(EDGE)


def build():
    return {"shorthook": rail._mesh(profile())}
