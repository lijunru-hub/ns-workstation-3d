"""横、竖理线夹装板图和横夹中心实剖面。单位 mm，安装轴见 clips.py。

原板 240 × 240 × 5，孔 5.32 × 15.32。画面用中间三排整孔，板后按最小净空
3 布置隔断。两夹壁厚 2，单线最大 Ø4.5，图示 Ø4；夹口 5.1，薄舌厚 2，居中伸出 2.05。
"""
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from build import PRE, font
from novosns_view import project
from shorthook_view import camera, illuminate
import clips
import peg
import rail


ROW, PITCH, DIAMETER = 100, peg.PITCH, 4.0
W, H, LEFT, SS = 1820, 980, 980, 2
EYE, FRAME = (-0.52, 0.42, 1), 76.
BOARD, IVORY, GRAPHITE = (213, 199, 178), (251, 248, 231), (47, 56, 62)


def cable(centers, tangents):
    """沿平面直线和相切四分之一圆扫掠线身，截面始终垂直于线轴。"""
    steps = 96
    angles = np.arange(steps)*2*np.pi/steps
    n = np.column_stack([-np.sin(tangents), np.cos(tangents), np.zeros(len(centers))])
    circles = n[:, None, :]*np.cos(angles)[None, :, None]
    circles[:, :, 2] = np.sin(angles)
    vertices = np.array(centers)[:, None, :] + circles*DIAMETER/2
    a = np.arange(steps*(len(centers)-1))
    b = a + 1 - ((a+1) % steps == 0)*steps
    faces = np.vstack([np.column_stack([a, b, a+steps]),
                       np.column_stack([b, b+steps, a+steps])])
    return trimesh.Trimesh(vertices.reshape(-1, 3), faces, process=False)


def scene(parts, board):
    """同排横走线，相邻两排错开半个孔距。深色线转向后与竖线并行。"""
    x, y, z = PITCH/2+clips.V_AXIS, -clips.H_AXIS, clips.DEPTH
    bend, start = 10., 2.5
    theta = np.linspace(0., np.pi/2, 65)
    path = [(-100., y, z)] + [(start+bend*np.sin(a), y+bend*(np.cos(a)-1), z)
                             for a in theta] + [(start+bend, -100., z)]
    black = cable(path, np.r_[0., -theta, -np.pi/2])
    white = cable([(x, -100., z), (x, 100., z)], [np.pi/2, np.pi/2])
    horizontal = [parts['cliph'].copy().apply_translation([u, 0, 0]) for u in (-PITCH, 0)]
    vertical = [parts['clipv'].copy().apply_translation([PITCH/2, v, 0])
                for v in (-PITCH/2, PITCH/2)]
    objects = [*horizontal, *vertical, black, white, board]
    mats = [IVORY, IVORY, GRAPHITE, GRAPHITE, (37, 41, 49), IVORY, BOARD]
    tris = np.concatenate([m.triangles for m in objects]) - [-5, -9, 2]
    normals = np.ascontiguousarray(np.concatenate([m.face_normals for m in objects]))
    colors = np.repeat(mats, [len(m.faces) for m in objects], axis=0).astype('f4')
    w, h = LEFT*SS, H*SS
    cam, offset = camera(EYE, w/FRAME, w, h)
    depth, ids = project(tris@cam.T+offset, h, w)
    direct = np.zeros_like(depth)
    samples, size = 36, round(w*1.55)
    for a in range(samples):
        radius, phi = .63*np.sqrt((a+.5)/samples), a*2.4
        eye = [-.64+radius*np.cos(phi), .95+radius*np.sin(phi), 1.]
        lamp, center = camera(eye, w/FRAME, size, size)
        shadow, _ = project(tris@lamp.T+center, size, size)
        transform = lamp@np.linalg.inv(cam)
        illuminate(direct, depth, ids, normals, shadow, lamp[2], transform, center-transform@offset)
    # 柔光高光、细颗粒及轻微景深。夹子和线身保持清晰。
    n = normals.astype('f4')[ids]
    direct /= samples
    diffuse = np.sqrt(np.maximum(.07, .19+.16*n[:, :, 2]+.08*n[:, :, 1]+.90*direct))
    half = cam[2] + np.array([-.50, .68, .54])
    gloss = 48*np.maximum(0, n@(half/np.linalg.norm(half)).astype('f4'))**16*direct
    backdrop = (ids >= len(tris)-len(board.faces)) | (ids < 0)
    diffuse[~backdrop] *= 1.055
    rgb = colors[ids]*diffuse[:, :, None]+gloss[:, :, None]
    rgb[ids < 0] = (76, 70, 63)
    rgb[backdrop] = gaussian_filter(rgb, (SS*.68, SS*.68, 0))[backdrop]
    noise = np.random.default_rng(16).standard_normal((h, w), dtype='f4')
    rgb += (noise*np.where(backdrop, 4., 2.))[:, :, None]
    return Image.fromarray(rgb.clip(0, 255).astype('uint8'))


def render():
    parts = clips.build()
    board = rail._board().apply_translation([0, ROW, 0])
    paper, ink, muted, rule = '#fbfbf8', '#183947', '#526a73', '#c6d2d2'
    accent, light = '#067970', '#c6eee5'
    sheet = Image.new('RGB', (W*SS, H*SS), paper)
    sheet.paste(scene(parts, board))
    draw = ImageDraw.Draw(sheet)

    def pt(x, y):
        return round(x*SS), round(y*SS)

    def line(points, color=muted, width=1.5):
        draw.line([pt(*p) for p in points], fill=color, width=round(width*SS))

    def text(x, y, value, size=24, color=ink, anchor='mm'):
        draw.text(pt(x, y), value, fill=color, anchor=anchor, font=font(size*SS))

    def dot(x, y, color=ink, r=3.5):
        draw.ellipse([pt(x-r, y-r), pt(x+r, y+r)], fill=color)

    left, right = LEFT+58, W-58
    text(left, 72, '洞洞板理线夹', 44, anchor='lm')
    text(right, 76, '横向夹中心剖面   /   mm', 23, muted, 'rm')
    line([(left, 129), (right, 129)], rule)

    # 所有界线、标注及示意线缆都与剖面共用一个比例；最左侧的隔断按净空定位。
    u = lambda z: 1420+21.5*z
    v = lambda y: 392-21.5*y
    top, low = 164, 721
    back = u(-clips.PLATE)
    wall = u(-clips.PLATE-clips.SPACE)
    rear = u(parts['cliph'].bounds[0, 2])
    extension = -parts['cliph'].bounds[0, 2]-clips.PLATE
    rest = clips.SPACE-extension
    draw.rectangle([pt(wall-28, top), pt(wall, low)], fill='#d4d9d5')
    for t in range(top+28, low, 12):
        line([(wall-28, t), (wall, t-28)], '#aab6b4', 1.)
    draw.rectangle([pt(wall, v(-clips.TOP)), pt(rear, low)], fill=light)
    line([(wall, top), (wall, low)], muted, 2)
    for mesh, color in [(board, '#c8b79e'), (parts['cliph'], '#16877d')]:
        section = mesh.section([1, 0, 0], [0, 0, 0])
        for contour in section.discrete:
            if v(contour[:, 1].min()) < top or v(contour[:, 1].max()) > low:
                continue
            draw.polygon([pt(u(z), np.clip(v(y), top, low)) for _, y, z in contour], fill=color)
    x, y, r = u(clips.DEPTH), v(-clips.H_AXIS), DIAMETER*21.5/2
    draw.ellipse([pt(x-r, y-r), pt(x+r, y+r)], fill=GRAPHITE)
    text(wall-50, 196, '隔断', 23, muted, 'rm')
    text(u(-clips.PLATE/2), 196, '孔板', 23)
    for a in [wall, back, u(0)]:
        line([(a, 227), (a, 300)], muted)
        dot(a, 279)
    line([(left, 279), (u(0), 279)], ink)
    text(left, 250, f'板后净空 {clips.SPACE:g}', 25, anchor='lm')
    text(u(-clips.PLATE/2), 250, f'{clips.PLATE:g}', 25)
    line([(1650, 213), (1650, 213+peg.RAISE*21.5)], accent, 3.)
    end = 213+peg.RAISE*21.5
    line([(1639, end-14), (1650, end), (1661, end-14)], accent, 3.)
    text(1650, 179, f'下放 {peg.RAISE:g}', 25, accent)
    line([(x, y), (1618, 508), (right, 508)], ink)
    dot(x, y, paper)
    text(right, 478, f'线径 {DIAMETER:.1f}', 25, anchor='rm')
    for a in [wall, rear, back]:
        line([(a, low-26), (a, 773)])
        dot(a, 754)
    line([(left, 754), (back+316, 754)], ink)
    text(left, 725, f'余量 {rest:.2f}', 26, accent, 'lm')
    text(back+316, 725, f'背扣伸出 {extension:g}', 26, ink, 'rm')
    line([(left, 812), (right, 812)], rule)
    text(left, 862, f'横夹、竖夹各走一根线，外径不超过 {clips.WIRE:g} mm。', 26, anchor='lm')
    text(left, 917, '先从夹背放入线身，再对准整孔，推入后下放。', 26, muted, 'lm')
    sheet.resize((W, H), Image.Resampling.LANCZOS).save(PRE/'clips-mounted.png')


if __name__ == '__main__':
    render()
