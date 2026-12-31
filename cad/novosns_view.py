"""python cad/novosns_view.py 生成双色装板效果。单位 mm，安装轴 X 右、Y 上、Z 向前。

原板 240 × 240 × 5，孔 5.32 × 15.32，选距顶 100 的一行。铭牌 118 × 36 × 3.6，
无通孔，凹字至浅窝最薄 2.2，含扣深 11.8，前 0.8 换色。模型尺寸以两个 CAD 模块为准。
"""
from math import pi, sin, sqrt
from pathlib import Path

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy.ndimage import gaussian_filter

import novosns
import rail


WIDTH, HEIGHT, SS = 1800, 960, 2
FRAME, FOCUS, ROW = 140., 345., 100.
EYE = np.array([-.36, .32, 1.])
TEAL, IVORY, BOARD = (20, 121, 125), (255, 247, 217), (227, 222, 210)
TEXELS, RANGE, SPILL_RES = 20, 116, 5
OUTPUT = Path(__file__).resolve().parents[1] / 'preview' / 'novosns-mounted.png'


@njit
def project(tris, h, w):
    """分别从镜头和板面法向生成深度缓冲，记录可见三角形编号。"""
    depth = np.full((h, w), -1e4, np.float32)
    face = np.full((h, w), -1, np.int32)
    for i in range(len(tris)):
        a, b, c = tris[i]
        u, v = b-a, c-a
        d = u[0]*v[1] - v[0]*u[1]
        if d >= -1e-10:
            continue
        for j in range(max(0, int(min(a[1], b[1], c[1]))), min(h, int(max(a[1], b[1], c[1]))+1)):
            for k in range(max(0, int(min(a[0], b[0], c[0]))), min(w, int(max(a[0], b[0], c[0]))+1)):
                x, y = k-a[0], j-a[1]
                s, t = (x*v[1]-y*v[0])/d, (y*u[0]-x*u[1])/d
                if s >= -1e-8 and t >= -1e-8 and s+t <= 1.00000001:
                    z = a[2]+s*u[2]+t*v[2]
                    if z > depth[j, k]:
                        depth[j, k], face[j, k] = z, i
    return depth, face


@njit
def light(x, y, z, normal, heights, offsets):
    """沿各方位扫描遮挡仰角，积分天空光与左上柔光箱。"""
    nx, ny, nz = normal
    x, y, z = x+.058*nx, y+.058*ny, z+.035*nz
    sky, key = 0., 0.
    for ux, uy, w in offsets:
        slope = 0.
        r = .07
        while r < 14:
            i = int((RANGE+x+r*ux)*TEXELS+.5)
            j = int((RANGE-y-r*uy)*TEXELS+.5)
            if 0 <= i < heights.shape[1] and 0 <= j < heights.shape[0]:
                slope = max(slope, (heights[j, i]-z)/r)
            r *= 1.33
        visible = 1/(1+slope*slope)
        dot = nx*ux + ny*uy
        sky += max(0., nz + 1.3*dot*sqrt(visible))*visible
        key += max(0., nz + 1.2*dot)*w/(1+(slope*1.21)**4)
    return sky/len(offsets), key


@njit(parallel=True)
def shade(depth, ids, normals, first_board, cut, cam, heights, offsets, grain, spill):
    h, w = ids.shape
    out = np.empty((h, w, 3), np.uint8)
    for j in prange(h):
        for i in range(w):
            idx = ids[j, i]
            board = idx >= first_board or idx < 0
            # 用倒数深度还原透视视线与真实模型的交点。
            q, r = (i-w/2)*FRAME/(w*FOCUS), (j-h/2)*FRAME/(w*FOCUS)
            dist = (1/depth[j, i] if idx >= 0 else
                    (FOCUS*cam[2, 2]+rail.BACK)/(cam[2, 2]-cam[0, 2]*q-cam[1, 2]*r))
            q, r = q*dist, r*dist
            x, y, z = cam[0]*q + cam[1]*r + cam[2]*(FOCUS-dist)
            noise = grain[j, i]
            if idx < 0:
                # 穿过原板的视线落到后方隔断上，柔光只从整孔漏入。
                value = 68+94*spill[int((RANGE-y)*SPILL_RES), int((RANGE+x)*SPILL_RES)]+noise
                out[j, i] = (value+4, value+2, value-3)
                continue
            normal = normals[idx]
            nx, ny, nz = normal
            sky, key = light(x, y, z, normal, heights, offsets)
            face = not board and z > cut+.001
            mat = BOARD if board else TEAL if face else IVORY
            diffuse = sqrt(.14+.32*sky+.54*key)
            # 柔光箱反射、哑光颗粒与 0.2 mm 层纹。
            spec = .39*nz + .64*ny - .66*nx
            glint = (41 if face else 15)*max(0., spec)**6*key
            falloff = 1-.0012*x+.0014*y-.000009*(x*x+y*y)
            if not board and not face:
                diffuse = .19+.83*diffuse
            if abs(nz) < .99:
                diffuse *= 1+.028*sin(10*pi*z)
            for channel in range(3):
                color = (mat[channel]*diffuse + glint)*falloff+noise
                out[j, i, channel] = max(0, min(255, color))
    return out


def render():
    badge = novosns.build()['novosns']
    board = rail._board().apply_translation([0, ROW, 0])
    tris = np.concatenate([badge.triangles, board.triangles])
    normals = np.concatenate([badge.face_normals, board.face_normals])
    span = 2*RANGE*TEXELS
    heights, _ = project(tris*[TEXELS, -TEXELS, 1]+[span/2, span/2, 0], span, span)
    # 降采样后估算隔断上的漫反射光斑，避免高分辨率大核卷积。
    step = TEXELS//SPILL_RES
    spill = gaussian_filter((heights[::step, ::step] < -rail.PLATE).astype('f4'), 4*SPILL_RES)
    z = EYE/np.linalg.norm(EYE)
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    cam = np.stack([x, np.cross(x, z), z])
    w, h = SS*WIDTH, SS*HEIGHT
    uv = tris@cam.T
    uv[:, :, 2] = 1/(FOCUS-uv[:, :, 2])
    uv[:, :, :2] *= uv[:, :, 2:]*(FOCUS*w/FRAME)
    depth, ids = project(uv+[w/2, h/2, 0], h, w)
    a = np.arange(32)*pi/16
    weights = np.exp(6*(.8*np.sin(a)-.6*np.cos(a)-1))
    offsets = np.column_stack([np.cos(a), np.sin(a), weights/weights.sum()])
    grain = np.random.default_rng(42).normal(0, 3.5, (h, w)).astype('f4')
    cut = badge.bounds[1, 2]-novosns.ENGRAVE
    rgb = shade(depth, ids, normals, len(badge.faces), cut, cam, heights, offsets, grain, spill)
    # 景深只作用于焦平面后面的原板及隔断，保留字标和牌体边缘。
    backdrop = (ids >= len(badge.faces)) | (ids < 0)
    soft = gaussian_filter(rgb, (SS*1.35, SS*1.35, 0))
    rgb[backdrop] = soft[backdrop]
    OUTPUT.parent.mkdir(exist_ok=True)
    Image.fromarray(rgb).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).save(OUTPUT)


if __name__ == '__main__':
    render()
