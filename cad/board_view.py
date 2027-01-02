"""240 × 240 × 5 mm 整板，挂孔 5.32 × 15.32 mm，背钩总深 17.5 mm。
从建模网格与原件取同一水平剖面，比较两侧孔口。打印坐标 X 向右，Y 向下。
"""
import numpy as np
import shapely as sh
import trimesh
from PIL import Image, ImageDraw

import rail
from build import PRE, font, view

X, Y, FRAME = 120., 100., 9.   # 中心整孔与剖面半宽
W, H, SS = 1560, 890, 2
INK, MUTED, TEAL, BG = '#153750', '#486275', '#087669', '#f8fafc'


def section(mesh):
    # 保留原网格的实际交点。截窗仅剪短两侧板材，不裁切孔壁。
    cut = mesh.section([0, 1, 0], [0, Y, 0])
    window = sh.box(X - FRAME, -1, X + FRAME, rail.PLATE + 1)
    pieces = [sh.Polygon(p[:, [0, 2]]).intersection(window) for p in cut.discrete]
    return sorted([p for p in pieces if not p.is_empty], key=lambda p: p.centroid.x)


def render():
    old = trimesh.load_mesh(rail.BOARD_FILE)
    old.vertices = old.vertices[:, [1, 0, 2]] * [1, 1, -1]
    new = rail._board()
    new.vertices = new.vertices @ rail.ROT['board'] + [rail.BOARD_WIDTH / 2, 0, 0]
    page = Image.new('RGB', (W*SS, H*SS), BG)
    draw = ImageDraw.Draw(page)

    def pt(x, y):
        return round(x*SS), round(y*SS)

    def text(x, y, msg, size=24, color=INK, anchor='lm'):
        draw.text(pt(x, y), msg, font=font(size*SS), fill=color, anchor=anchor)

    def line(x, y, u, v, color, w=1):
        draw.line([pt(x, y), pt(u, v)], fill=color, width=w*SS)

    text(56, 59, '洞洞板   /   挂孔水平剖面', 40)
    text(W-56, 63, '打印坐标   X 120  ·  Y 100      /      mm', 23, MUTED, 'rm')
    line(56, 106, W-56, 106, '#c6d6de')
    for center, mesh, title, color, accent in (
            (407, old, '旧板   /   双面扩口', '#bbcad4', MUTED),
            (1153, new, '新版   /   双面直孔', '#8fd3c7', TEAL)):
        text(center, 160, title, 30, accent, 'mm')
        left, right = section(mesh)
        scale, base = 37, 462
        u = lambda x: center+(x-X)*scale
        v = lambda depth: base-depth*scale
        for piece in (left, right):
            draw.polygon([pt(u(x), v(z)) for x, z in piece.exterior.coords],
                         fill=color, outline=accent, width=2*SS)
        for depth, offset, face in [(rail.PLATE, -41, '背面'), (0, 42, '正面')]:
            probe = sh.LineString([(X-FRAME, depth), (X+FRAME, depth)])
            a, b = probe.intersection(left).bounds[2], probe.intersection(right).bounds[0]
            if mesh is new:
                assert abs(b-a-rail.SLOT_W) < 1e-5
            y = v(depth)+offset
            line(u(a), v(depth), u(a), y, accent)
            line(u(b), v(depth), u(b), y, accent)
            line(u(a), y, u(b), y, accent, 2)
            for x in (u(a), u(b)):
                draw.ellipse([pt(x-4, y-4), pt(x+4, y+4)], fill=accent)
            text(center, y-6, f'{face}   {b-a:.2f}', 23, accent, 'mb')
        text(center, v(2.5), '全厚直壁' if mesh is new else '旧孔喉部', 22, accent, 'mm')
        text(center, v(2.5)+31, f'{right.bounds[0]-left.bounds[2]:.2f}', 24, accent, 'mm')
    line(56, 546, W-56, 546, '#c6d6de')
    page.paste(view(new, (.45, -.86, .85), (0, -1, 0), w=488*SS, h=310*SS), pt(40, 555))
    text(575, 620, f'新版背面   /   四根 Ø{rail.POST_D:g} mm 圆背柱，柱心 Ø{rail.POST_BORE_D:g} mm 圆通孔', 28)
    text(575, 688, '板厚 5     ·     长圆孔 5.32 × 15.32     ·     上下半圆 R2.66', 25, TEAL)
    text(575, 750, '60 个整孔可选挂点。左右各 6 个半孔，拼缝处不可挂。', 24, MUTED)
    text(575, 808, '正面贴床，背钩向上。仅在三段钩唇下加支撑。', 24, MUTED)
    page.resize((W, H), Image.Resampling.LANCZOS).save(PRE/'board-section.png')


if __name__ == '__main__':
    render()
