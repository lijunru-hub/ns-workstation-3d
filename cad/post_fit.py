"""圆背柱试片与装配预览。单位 mm。先运行本文件目检，再加 --export。

试片 40 × 18，底厚 2.4，角 R3。柱心距 20，Ø8 × 6.5，R1 根与 Ø3 圆通孔从整板取样。
正式连接片 34 × 14 × 3.2，每孔 8 条轴向筋，基孔 Ø8.50，筋顶内切 Ø7.92。
"""
import argparse
from pathlib import Path

import numpy as np
import shapely as sh
import trimesh as tm
from PIL import Image, ImageDraw

import rail
from build import OUT, PRE, font, verify, view

W, H, BASE, CORNER = 40., 18., 2.4, 3.
SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "round-post"


def coupon():
    # 复制实际整板 STL 的下角柱及贯通孔，只缩短板体一侧的通孔。
    t = tm.load_mesh(OUT/'board.stl', process=False).triangles
    faces = []
    for side in (-1, 1):
        cx = rail.POST_INSET if side < 0 else rail.BOARD_WIDTH-rail.POST_INSET
        xy = [cx, rail.BOARD_WIDTH-rail.POST_INSET]
        radius = np.linalg.norm(t[:, :, :2]-xy, axis=2)
        src = t[(radius.max(1) < 5.1) & (t[:, :, 2].max(1) > rail.PLATE)].copy()
        # 将两块相邻板的下角投影到同一条接缝两侧。
        src[:, :, :2] += np.array([W/2 + side*rail.POST_PITCH/2, H/2]) - xy
        src[:, :, 2] = np.maximum(0, src[:, :, 2] - rail.PLATE + BASE)
        faces.extend(src)

    edge = sh.orient_polygons(sh.box(CORNER, CORNER, W-CORNER, H-CORNER).buffer(CORNER, quad_segs=24))
    bottom = np.column_stack((edge.exterior.coords, np.zeros(len(edge.exterior.coords))))
    top = bottom + [0, 0, BASE]
    for a, b, c, d in zip(bottom, bottom[1:], top[1:], top):
        faces.extend(([a, b, c], [a, c, d]))
    borders = rail._boundary(faces)
    for z in (0, BASE):
        lines = borders[(borders[:, :, 2] == z).all(1), :, :2]
        plate = max(sh.polygonize(sh.linestrings(lines)).geoms, key=lambda p: p.area)
        assert len(plate.interiors) == 2
        triangles = sh.orient_polygons(sh.constrained_delaunay_triangles(plate), exterior_cw=z == 0)
        xy = sh.get_coordinates(triangles)
        faces.extend(np.column_stack((xy, np.full(len(xy), z))).reshape(-1, 4, 3)[:, :3])
    vertices = np.array(faces).reshape(-1, 3)
    part = tm.Trimesh(vertices, np.arange(len(vertices)).reshape(-1, 3))
    verify(part, 'post_pair')
    assert part.euler_number == -2 and np.allclose(part.extents, [W, H, BASE+rail.STANDOFF])
    return part


def render(part):
    link = tm.load_mesh(OUT/'join.stl')
    # 连片翻面，大开口向下贴近柱根，保持与整板装配相同的轴向留隙。
    link.vertices = (link.vertices-link.bounds.mean(0))*[1, -1, -1] + [
        W/2, H/2, BASE+rail.LINK_BACK_GAP+rail.LINK_T/2]
    seated = tm.util.concatenate([part, link])
    colors = np.repeat([[62, 143, 184], [246, 167, 74]], [len(part.faces), len(link.faces)], axis=0)
    page = Image.new('RGB', (1500, 830), '#f8fafc')
    draw = ImageDraw.Draw(page)
    def label(x, y, s, size=23, color='#183952'):
        draw.text((x, y), s, font=font(size), fill=color, anchor='lm')
    label(38, 50, '圆背柱与防滑连接片', 34)
    label(1000, 50, '双柱试片    /    孔距 20 mm    ·    比例 100%', 21)
    draw.line((38, 88, 1462, 88), fill='#afc6d4', width=2)
    eye = (.46, -.96, .85)
    page.paste(view(part, eye, (0, 0, 1), w=735, h=350), (10, 100))
    page.paste(view(seated, eye, (0, 0, 1), w=735, h=350, face_colors=colors), (750, 100))
    label(38, 478, f'01    双柱等轴测    /    Ø{rail.POST_D:g} × {rail.STANDOFF:g} mm，柱心 Ø{rail.POST_BORE_D:g} 圆通孔')
    label(778, 478, '02    装配示意    /    大孔口朝向板背，两孔同步压入')
    for i, (obj, direction, bed, title) in enumerate([
        (part, (0, -1, 0), False, '试片正视    /    底厚 2.4 mm'),
        (part, (0, 0, -1), True, '试片仰视    /    深蓝为首层'),
        (link, (0, 0, -1), False, '连接片贴板面    /    每孔 8 条筋')
    ]):
        page.paste(view(obj, direction, (0, 1, 0) if i else (0, 0, 1), bed, 485, 216), (8+500*i, 526))
        label(38+500*i, 777, title, 21)
    page.save(PRE/'post-fit.png')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--export', action='store_true')
    part = coupon()
    if cli.parse_args().export:
        assert (PRE/'post-fit.png').exists()
        SAMPLE.mkdir(exist_ok=True)
        path = SAMPLE/'post_pair.stl'
        part.export(path)
        check = tm.load_mesh(path)
        verify(check, 'post_pair.stl')
        assert check.bounds[0, 2] == 0 and np.isclose(check.volume, part.volume)
        print(path, check.extents, check.volume)
    else:
        render(part)
