"""回读直孔整板，验证非挂孔区、背柱连片和短钩的装配路径。单位为 mm。"""
import json
import sys
from pathlib import Path
import numpy as np
import manifold3d as m
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'cad'))
import peg, rail
from skadis import THICK, mounted, original_board, slot_centers, solid

# 短钩上孔定位，板上 40 mm 同列孔距，抬高 7.2 mm 后从前方推入。
STEP, APPROACH, PULL = 0.09, 9.0, 0.4
# 5.2 纯硬扣夹住 5 厚板，居中时前后各 0.10。半步 0.045，保守下界须过 0.05。
BOARD_GAP, MIN_BOUND, EPS = 0.10, 0.05, 1e-5

# 四柱 Ø8 × 6.5、根部 R1、端面 0.30 × 45°，柱心 Ø3 圆孔贯通板身和背柱全长 11.5。
POST_R, POST_H, ROOT_R, TIP_BEVEL = 4., 6.5, 1., .30
CORE_R, CORE_N = 1.5, 96
POSTS = [(x, y) for x in (-110, 110) for y in (-10, -230)]
# 连片 34 × 14 × 3.2，孔距 20，距板背 0.25。基孔 Ø8.50，8 条轴向筋顶局部压量 0.04。
# 贴板面口半径 4.80、背面 4.25，两端 45° 导入，孔边最薄 7 - 0.25 - 4.80 = 1.95。
LINK_T, POST_PITCH, AXIAL_GAP = 3.2, 20, .25
BORE_R, RIB_R, MOUTH_R = 4.25, 3.96, 4.80
RADIAL_TOL = .004  # 包含圆周离散弦差和 STL 单精度误差

# 旧板最宽的背面扩口宽 13.2，上下半圆圆心相距 10，包络半径补偿多边形弦差。
OLD_RADIUS, HALF_STRAIGHT = 6.6, 5


def check_unchanged(mesh):
    old = original_board()
    assert mesh.body_count == 1 and np.allclose(mesh.bounds, old.bounds, atol=EPS, rtol=0)

    def fixtures(part):
        # 排除四根背柱及柱孔，三处背钩仍逐面核对。
        t = part.triangles
        t = t[t[:, :, 2].min(axis=1) < -THICK]
        dist = np.hypot(abs(t[:, :, 0])-110, abs(t[:, :, 1]+120)-110)
        fixed = dist.min(axis=1) > 6
        return {tuple(sorted(map(tuple, tri))) for tri in t[fixed]}

    assert fixtures(mesh) == fixtures(old), "背钩几何改变"
    # 双向差集只放开旧挂孔包络、柱外圈和 Ø3 柱孔。柱孔周围的板身仍要相同。
    disk = m.CrossSection.circle(OLD_RADIUS/np.cos(np.pi/128)+EPS, 128)
    slot = m.CrossSection.batch_hull([disk.translate((0, y)) for y in (-HALF_STRAIGHT, HALF_STRAIGHT)])
    mask = m.CrossSection.batch_boolean([slot.translate(p) for p in slot_centers()], m.OpType.Add)
    mask = mask.extrude(THICK).translate((0, 0, -THICK))
    ring = m.CrossSection.circle((POST_R+ROOT_R)/np.cos(np.pi/128)+EPS, 128) - m.CrossSection.circle(2, 64)
    posts = m.CrossSection.batch_boolean([ring.translate(p) for p in POSTS], m.OpType.Add)
    posts = posts.extrude(POST_H).translate((0, 0, -THICK-POST_H))
    core = m.CrossSection.circle((CORE_R+.0001)/np.cos(np.pi/CORE_N), CORE_N)
    cores = m.CrossSection.batch_boolean([core.translate(p) for p in POSTS], m.OpType.Add)
    cores = cores.extrude(THICK+POST_H).translate((0, 0, -THICK-POST_H))
    before, after = solid(old), solid(mesh)
    for change in (after-before, before-after):
        outside = change-mask-posts-cores
        assert outside.status() == m.Error.NoError and abs(outside.volume()) < EPS, outside.volume()
    print("三处背钩逐面通过，挂孔、柱身及柱心孔以外的几何与旧件一致。")


def check_post_bores(mesh):
    # 安装态，Z=0 是板正面。逐圈核对直径与等分角，逐面排除封底、台阶和斜壁。
    z = mesh.vertices[:, 2]
    length = THICK + POST_H
    for center in POSTS:
        xy = mesh.vertices[:, :2] - center
        radius = np.linalg.norm(xy, axis=1)
        inner = radius < 2
        assert np.allclose(radius[inner], CORE_R, atol=.0001, rtol=0), center
        for h in (0, -length):
            x, y = xy[inner & (abs(z-h) < EPS)].T
            angles = np.sort(np.arctan2(y, x))
            assert len(angles) == CORE_N, (center, h, len(angles))
            steps = np.diff(np.r_[angles, angles[0]+2*np.pi])
            assert np.allclose(steps, 2*np.pi/CORE_N, atol=.00002, rtol=0), center
        walls = inner[mesh.faces].all(axis=1)
        assert walls.any() and abs(mesh.face_normals[walls, 2]).max() < EPS, center
        area = 2*CORE_N*CORE_R*np.sin(np.pi/CORE_N)*length
        assert np.isclose(mesh.area_faces[walls].sum(), area, rtol=.00001), center
    print(f"四条柱心圆孔 Ø{2*CORE_R:.2f}，{CORE_N} 段，贯通板身及背柱 {length:g} mm。")


def check_posts(mesh):
    # 按实物坐标独立验每一圈的半径与角步长，同时检查 R1 过渡及 45° 柱端。
    depth = -mesh.vertices[:, 2] - THICK
    for center in POSTS:
        xy = mesh.vertices[:, :2] - center
        radius = np.linalg.norm(xy, axis=1)
        outer = (depth >= 0) & (radius > 3) & (radius < 5.1)
        d, r = depth[outer], radius[outer]
        fillet = ROOT_R - np.sqrt(ROOT_R**2 - np.maximum(ROOT_R-d, 0)**2)
        bevel = np.maximum(d - (POST_H-TIP_BEVEL), 0)
        assert np.allclose(r, POST_R+fillet-bevel, atol=.0001, rtol=0), center
        assert np.isclose(d.max(), POST_H) and np.any((d > .05) & (d < .95))
        for h in (0, ROOT_R, POST_H-TIP_BEVEL, POST_H):
            x, y = xy[outer & (abs(depth-h) < EPS)].T
            angles = np.sort(np.arctan2(y, x))
            assert len(angles) >= 128 and np.diff(np.r_[angles, angles[0]+2*np.pi]).max() < .05, (center, h)
    print("四柱 Ø8 × 6.5，柱身每周至少 128 段、柱根 R1、柱端 0.30 × 45° 通过。")


def check_link(board, mesh):
    lo, hi = mesh.bounds[:, 2]
    assert abs(hi + THICK + AXIAL_GAP) < EPS and abs(hi - lo - LINK_T) < EPS
    assert np.allclose(mesh.extents[:2], [34, 14])
    assert mesh.body_count == 1 and mesh.euler_number == -2
    link = solid(mesh).translate((120, -230, 0))
    roots = board.trim_by_plane((0, 0, 1), -THICK-ROOT_R)
    angles = np.arange(256) * np.pi / 128
    rays = np.column_stack((np.cos(angles), np.sin(angles), np.zeros_like(angles)))
    for shift, x in ((0, -POST_PITCH/2), (240, POST_PITCH/2)):
        panel = board.translate((shift, 0, 0))
        center = np.array([120+x, -230, 0])

        def radii(z):
            # 从孔心向外取第一次命中。凸包或外接圆会漏掉防滑筋。
            origin = center + [0, 0, z]
            return np.array([np.linalg.norm(link.ray_cast(origin, end)[0].position - origin)
                             for end in origin + 5.5*rays])

        bore = radii((lo+hi)/2)
        assert np.allclose(bore[::32], RIB_R, atol=RADIAL_TOL, rtol=0), x
        assert np.allclose(bore[16::32], BORE_R, atol=RADIAL_TOL, rtol=0), x
        assert RIB_R-RADIAL_TOL <= bore.min() < bore.max() <= BORE_R+RADIAL_TOL
        for z in (lo+.001, lo+.15, lo+.35, hi-.9, hi-.7, hi-.4, hi-.001):
            expected = np.maximum(bore, max(BORE_R-(z-lo), MOUTH_R-(hi-z)))
            assert np.allclose(radii(z), expected, atol=RADIAL_TOL, rtol=0), (x, z)

        # 刚体交叠仅允许出现在八条筋顶。每个接触区均须在等径柱身上并离开柱根。
        gap = roots.translate((shift, 0, 0)).min_gap(link, 1)
        assert gap > .025, (x, gap)
        contacts = (panel ^ link).decompose()
        assert len(contacts) == 8, (x, len(contacts))
        for contact in contacts:
            dx, dy, z = (contact.to_mesh().vert_properties[:, :3] - center).T
            r = np.hypot(dx, dy)
            assert RIB_R-RADIAL_TOL <= r.min() < r.max() <= POST_R+RADIAL_TOL
            assert z.min() >= lo+BORE_R-POST_R-RADIAL_TOL and z.max() <= hi-MOUTH_R+POST_R+RADIAL_TOL
        print(f'连接片 X={x:g}，基孔 Ø{2*BORE_R:.2f}，8 条筋顶单边压量 '
              f'{POST_R-bore.min():.4f} mm，柱根最小间隙 {gap:.4f} mm。')


def check_short_hook(board, manifest):
    ref = manifest['shorthook']
    assert ref['pegs'] == [0, 0] and ref['pegY'] == [0, -peg.PITCH]
    hook = solid(mounted('shorthook', manifest))
    assert hook.bounding_box()[2] > -min(APPROACH, rail.BACK)
    # 只截取下半部，检查绕上孔左右偏转时确实由下销限位。
    pin = hook.trim_by_plane((0, -1, 0), peg.PITCH / 2)
    assert pin.bounding_box()[2] < -2.1
    def steps(length):
        return np.linspace(length, 0, int(np.ceil(length / STEP)) + 1)
    path = [(0, peg.RAISE, z) for z in steps(APPROACH)]
    path += [(0, y, 0) for y in steps(peg.RAISE)[1:]]
    holes = {(x, -y) for x in range(-100, 101, 20) for y in range(20, 221, 20)
             if (x+y) % 40 == 20}
    pairs = [(x, y, 0) for x, y in holes if (x, y-peg.PITCH) in holes]
    assert len(pairs) == 49
    closest = min(board.min_gap(hook.translate(delta).translate(pos), 0.5)
                  for delta in path for pos in pairs)
    # 整段刚体平移的任意时刻距最近样本至多半步。
    assert abs(closest - BOARD_GAP) < EPS and closest - STEP/2 > MIN_BOUND + EPS, closest
    for pos in pairs:
        seated = hook.translate(pos)
        assert abs((board ^ seated).volume()) < EPS
        assert (board ^ seated.translate((0, 0, PULL))).volume() > 0.01
        for angle in (-1, 1):
            assert (board ^ pin.rotate((0, 0, angle)).translate(pos)).volume() > 0.01
    print(f'双孔短挂钩 {len(pairs)} 对孔 × {len(path)} 点，最小采样间隙 {closest:.3f} mm，'
          f'全程保守下界 {closest - STEP/2:.3f} mm，上扣防直拔及下销左右限位通过。')


def check():
    manifest = json.loads((root/'models'/'manifest.json').read_text(encoding='utf8'))
    mesh = mounted('board', manifest)
    check_unchanged(mesh)
    check_posts(mesh)
    check_post_bores(mesh)
    board = solid(mesh)
    check_link(board, mounted('join', manifest))
    peg.check_fit()  # 保留三款挂件与旧板的对照
    check_short_hook(board, manifest)

if __name__=='__main__': check()
