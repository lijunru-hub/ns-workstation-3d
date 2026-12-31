"""Novosns 双扣装饰铭牌，单位 mm。只生成一件，不带板体和其它配件。

外形 118 × 36，面板厚 3.6，凹字深 0.8，字底至浅窝最薄 2.2，含扣总深 11.8。
无通孔。适配 5 厚原板，同排整孔 5.32 × 15.32，双扣中心距 80。
扣颈 4.8 × 3.2，夹口 5.2，居中前后各 0.10，根部 R1.05，截面由 peg 模块定义。
安装轴 X 右、Y 上、Z 朝人。正面贴床，打印第 5 层可换色（各层 0.2）。
"""
import cadquery as cq
import manifold3d as md
import numpy as np
import trimesh
from shapely import LineString, Point, affinity, union_all

if __package__:
    from . import peg
else:
    import peg


WIDTH, HEIGHT, THICK = 118.0, 36.0, 3.6
END_R, BEVEL, BACK_BEVEL = 8.5, 0.8, 0.5
ENGRAVE, EXTRA = 0.8, 0.15
HOOK_PITCH = 2 * peg.PITCH
EMBLEM_R, ARC_W, MARK_W = 12.9, 1.65, 3.25
NODE_D = 3.65
WORD_W, WORD_RIGHT, STROKE = 73.8, 7.3, 2.55
SEG = 32                         # 单个四分之一圆的细分
PEGS = {"novosns": [-HOOK_PITCH/2, HOOK_PITCH/2]}
ROT = {"novosns": [[-1, 0, 0], [0, 1, 0], [0, 0, -1]]}
NOTES = {"novosns": "字面贴床，仅在背扣下加支撑。双色 3MF 用 Bambu Studio 打开为项目，耗材 1 印牌面，耗材 2 印凹字、图标底面和背扣。双扣孔距 80 mm。"}


def _stroke(points, width=STROKE):
    return LineString(points).buffer(width/2, quad_segs=SEG, join_style="round")


def _arc(r, start, end, x=0, y=0):
    t = np.radians(np.linspace(start, end, 1+int(np.ceil(SEG*abs(end-start)/90))))
    return np.column_stack((x+r*np.cos(t), y+r*np.sin(t)))


def _curve(a, b, c, d):
    t = np.linspace(0, 1, SEG+1)[:, None]
    return (1-t)**3*a + 3*t*(1-t)**2*b + 3*t*t*(1-t)*c + t**3*d


def _emblem():
    # 两条错开的圆弧以节点收尾。中央折线略向前倾，与右侧字标首字母呼应。
    sweep = _arc(EMBLEM_R, 47, 196)
    path = _stroke(sweep, ARC_W).union(Point(sweep[0]).buffer(NODE_D/2, quad_segs=SEG))
    monogram = _stroke([(-6.1,-5.1), (-3.8,5.1), (3.8,-5.1), (6.1,5.1)], MARK_W)
    return union_all([path, affinity.rotate(path, 180, origin=(0,0)), monogram])


def _word():
    # 自绘中心线，不依赖宿主字体。圆形略低于基线，以平衡视觉高度。
    cap = _stroke([(0,0), (0,12.9), (9.5,0), (9.5,12.9)])
    o = Point(0,4.55).buffer(4.65+STROKE/2, quad_segs=SEG).difference(
        Point(0,4.55).buffer(4.65-STROKE/2, quad_segs=SEG))
    v = _stroke([(0,9.1), (4.2,0), (8.4,9.1)])
    n = _stroke([(0,0), (0,9.1)]).union(
        _stroke([*_arc(4.12, 180, 0, 4.12, 5.08), (8.24,0)]))
    s = _stroke(np.vstack([
        _curve((7.45,8.35), (5.28,9.86), (0.55,9.43), (0.55,7.03)),
        _curve((0.55,7.03), (0.55,3.63), (7.97,5.78), (7.97,2.32))[1:],
        _curve((7.97,2.32), (7.97,-0.43), (2.67,-0.88), (0,1.07))[1:]
    ]), STROKE*0.94)
    letters, cursor = [], 0
    for glyph, gap in zip([cap, o, v, o, s, n, s], [2.0, 0.96, 0.96, 1.7, 1.95, 1.85, 0]):
        x0, _, x1, _ = glyph.bounds
        letters.append(affinity.translate(glyph, cursor-x0, 0))
        cursor += x1-x0+gap
    word = affinity.scale(union_all(letters), xfact=WORD_W/cursor, origin=(0,0))
    return affinity.translate(word, WIDTH/2-WORD_RIGHT-WORD_W, -5.72)


def _blank():
    # 左端为半圆，右端小圆角。建模轴与 peg._mount 一致，XZ 平面沿 -Y 拉伸。
    a, b, r = WIDTH/2, HEIGHT/2, END_R
    body = (cq.Workplane("XZ", origin=(0,-peg.GAP,0)).moveTo(-a+b,-b)
            .lineTo(a-r,-b).radiusArc((a,-b+r), -r)
            .lineTo(a,b-r).radiusArc((a-r,b), -r).lineTo(-a+b,b)
            .threePointArc((-a,0),(-a+b,-b)).close().extrude(THICK)
            .faces("<Y").edges().chamfer(BEVEL)
            .faces(">Y").edges().chamfer(BACK_BEVEL))
    return peg._mesh(peg._mount(body, "novosns", PEGS["novosns"]), angular_tol=0.079)


def preview_colors(printed):
    """工程图按字深展示双色。STL 保持单实体，3MF 在 src/badge.js 按相同高度分件。"""
    first = printed.triangles[:, :, 2].min(axis=1) < ENGRAVE-1e-5
    return np.where(first[:, None], [29,139,145], [255,246,217])


def build():
    assert THICK-ENGRAVE-peg.RELIEF >= 1.6 and ENGRAVE >= 0.8
    assert WIDTH-HEIGHT/2-WORD_RIGHT-WORD_W > EMBLEM_R+NODE_D/2+0.8
    blank = _blank()
    part = md.Manifold(md.Mesh(blank.vertices.astype("f4"), blank.faces.astype("u4")))
    mark = affinity.translate(_emblem(), (HEIGHT-WIDTH)/2, 0)
    contours = union_all([mark, _word()]).simplify(0.003, preserve_topology=True)
    # 偶奇填充保留 o 的内岛，刀具在牌面外多穿出 0.15，凹槽顶仅跨一笔宽。
    rings = [np.array(ring.coords)[:-1] for p in contours.geoms
             for ring in (p.exterior, *p.interiors)]
    cutter = md.CrossSection.even_odd(rings).extrude(ENGRAVE+EXTRA)
    cut = part - cutter.translate((0, 0, peg.GAP+THICK-ENGRAVE))
    assert cut.status() == md.Error.NoError
    assert abs(blank.volume-cut.volume()-contours.area*ENGRAVE) < 0.01
    raw = cut.to_mesh()
    mesh = trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts, process=False)
    return {"novosns": mesh}
