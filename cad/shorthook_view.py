"""生成双孔短挂钩装板图及等比例中心剖面。单位 mm，模型尺寸见 shorthook.py。

上孔距板顶 100，下孔距顶 140。剖面切过两孔中心，保留原板双面扩口。
"""
import numpy as np
from numba import njit
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from build import PRE, font
from novosns_view import project
import rail
import shorthook as hook

ROW, FRAME, SS = 100, 70, 2
W, H, LEFT = 1500, 800, 750
EYE = (-1.38, 0.5, 1)
ORANGE, BOARD = (242, 135, 49), (219, 224, 222)


def camera(direction, scale, w, h):
    """正交相机，输出像素坐标及视线深度。"""
    z = direction / np.linalg.norm(direction)
    x = np.cross([0., 1., 0.], z)
    x /= np.linalg.norm(x)
    return np.stack((x * scale, np.cross(x, z) * scale, z)), np.array([w/2, h/2, 0])


@njit
def illuminate(result, depth, ids, normals, shadow, light, transform, delta):
    for j in range(depth.shape[0]):
        for i in range(depth.shape[1]):
            f = ids[j, i]
            if f < 0:
                continue
            ndl = normals[f] @ light
            if ndl <= 0:
                continue
            t = transform
            d = depth[j, i]
            x = round(t[0, 0]*i + t[0, 1]*j + t[0, 2]*d + delta[0])
            y = round(t[1, 0]*i + t[1, 1]*j + t[1, 2]*d + delta[1])
            z = t[2, 0]*i + t[2, 1]*j + t[2, 2]*d + delta[2]
            if 0 <= x < shadow.shape[1] and 0 <= y < shadow.shape[0] and shadow[y, x] < z + 0.12:
                result[j, i] += ndl


def mounted(part, board):
    """用同一组网格从相机和面光源投影，沿板面保留真实遮挡。"""
    w, h = LEFT*SS, H*SS
    tris = np.concatenate([part.triangles, board.triangles]) - [0, -22, 10]
    normals = np.ascontiguousarray(np.concatenate([part.face_normals, board.face_normals]))
    cam, offset = camera(EYE, w/FRAME, w, h)
    depth, ids = project(tris@cam.T + offset, h, w)
    direct = np.zeros_like(depth)
    samples, size = 32, w*2
    for a in range(samples):
        radius, phi = 0.65*np.sqrt((a+0.5)/samples), a*2.4
        lamp, center = camera([-0.58+radius*np.cos(phi), 0.85+radius*np.sin(phi), 1], w/FRAME, size, size)
        shadow, _ = project(tris@lamp.T + center, size, size)
        transform = lamp@np.linalg.inv(cam)
        illuminate(direct, depth, ids, normals, shadow, lamp[2], transform, center-transform@offset)
    n = normals[ids]
    diffuse = np.sqrt(0.205 + 0.16*n[:, :, 2] + 0.07*n[:, :, 1] + 0.83*direct/samples)
    gloss = 40*np.maximum(0, n@np.array([-.61, .45, .65]))**14
    diffuse[ids < len(part.faces)] *= 1.10
    base = np.where((ids < len(part.faces))[:, :, None], ORANGE, BOARD)
    rgb = base * diffuse[:, :, None] + gloss[:, :, None]
    rgb[ids < 0] = [82, 92, 94]
    rgb += np.random.default_rng(40).normal(0, 3.0, (h, w, 1))
    background = (ids >= len(part.faces)) | (ids < 0)
    rgb[background] = gaussian_filter(rgb, (SS*0.95, SS*0.95, 0))[background]
    return Image.fromarray(rgb.clip(0, 255).astype('uint8'))


def render():
    part = hook.build()['shorthook']
    board = rail._board().apply_translation([0, ROW, 0])
    paper, ink, muted = '#fafbf9', '#163847', '#476875'
    sheet = Image.new('RGB', (W*SS, H*SS), paper)
    sheet.paste(mounted(part, board))
    draw = ImageDraw.Draw(sheet)
    def point(x, y):
        return round(SS*x), round(SS*y)
    def line(p, color=muted, width=1.5):
        draw.line([point(*a) for a in p], fill=color, width=round(width*SS))
    def text(x, y, value, size=24, color=ink, anchor='mm'):
        draw.text(point(x, y), value, fill=color, anchor=anchor, font=font(size*SS))
    def dot(x, y, r=3):
        draw.ellipse([point(x-r, y-r), point(x+r, y+r)], fill=ink)

    text(805, 61, '双孔短挂钩', 37, anchor='lm')
    text(1445, 66, '安装剖面   /   mm', 22, muted, 'rm')
    line([(805, 105), (1445, 105)], '#cbd6d7')
    # 同一比例绘制两件的中心剖切轮廓。坐标 u 朝向使用者，v 向下。
    u = lambda z: 1040 + 9*z
    v = lambda y: 227 + 9*y
    for mesh, color in [(board, '#9ab4bd'), (part, ORANGE)]:
        section = mesh.section([1, 0, 0], [0, 0, 0])
        for contour in section.discrete:
            if contour[:, 1].max() < -53 or contour[:, 1].min() > 11:
                continue
            # 剖面上下边界均落在两排孔之间的平直板材上。
            draw.polygon([point(u(z), min(700, max(123, v(-y)))) for _, y, z in contour], fill=color)
    for y in [v(0), v(hook.PITCH)]:
        line([(850, y), (u(-2.5), y)])
        dot(u(-2.5), y)
    line([(865, v(0)), (865, v(hook.PITCH))])
    draw.rectangle([point(836, 386), point(890, 428)], fill=paper)
    text(865, 407, f'{hook.PITCH:g}', 26)
    x1, x2 = u(hook.GAP + hook.SPINE), u(hook.GAP + hook.SPINE + hook.OPENING)
    line([(x1, 295), (x2, 295)])
    for x in [x1, x2]:
        line([(x, 284), (x, v(hook.SEAT-3.5))])
        dot(x, 295)
    text((x1+x2)/2, 269, f'净开口 {hook.OPENING:g}', 23)
    for x, y, a, b, c, label in [
        (u(-6.7), v(9), 970, v(9), 888, '上背扣'),
        (u(8.6), v(29), 1208, 532, 1410, f'根部圆角 R{hook.BRACE_R:g}'),
        (u(-1.7), v(43.5), 1165, 669, 1360, '下定位销'),
    ]:
        dot(x, y, 4)
        line([(x, y), (a, b), (c, b)], ink)
        text((a+c)/2, b-22, label)
    line([(805, 716), (1445, 716)], '#cbd6d7')
    text(805, 756, '同列两孔对齐，抬高 7.2 mm 推入，再向下落座。', 24, anchor='lm')
    sheet.resize((W, H), Image.Resampling.LANCZOS).save(PRE/'shorthook-mounted.png')


if __name__ == '__main__':
    render()
