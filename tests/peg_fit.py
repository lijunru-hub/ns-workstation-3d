"""回读正式板挂件的 STL，验证实际夹口、装入与防直拔。运行 python tests/peg_fit.py。

单位 mm，板面 Z=0，板背 Z=-5。横竖理线夹夹口 5.1，其余 5.2。
在正式直孔整板和旧扩口板分别选一组整孔核实，再与等孔距的理想直壁对照。
短钩下销和理线夹的全板遍历另见 interfaces、clip_fit。
刚体数字校验不包含打印误差、受力变形或摩擦。
"""
import json

import manifold3d as m
import numpy as np

from skadis import MODELS, mounted, original_board, solid


THICK, SLOT_W, SLOT_H = 5.0, 5.32, 15.32
CLIPS = {"cliph", "clipv"}
CLIP_MOUTH, MOUTH, NECK_W, NECK_H = 5.1, 5.2, 4.8, 3.2
APPROACH, LIFT, PULL = 9.0, 7.2, 0.4
EPS = 2e-5  # STL 单精度，约 200 mm 处两端相减的误差可达到 0.000015 mm
REQUIRED = set("bin shelf hook paper phone glasses reel comb bits mail bridge novosns "
               "shorthook cliph clipv".split())


def expected(key):
    """独立于清单，按型号给出夹口、居中单面间隙及背舌厚度。"""
    mouth = CLIP_MOUTH if key in CLIPS else MOUTH
    return mouth, (mouth - THICK)/2, 2.0 if key in CLIPS else 3.0


def straight(points):
    """由两个内接 256 边形的凸包生成直孔，外框涵盖全部挂件背面。"""
    t = np.linspace(0, 2*np.pi, 256, endpoint=False)
    circle = SLOT_W/2 * np.column_stack((np.cos(t), np.sin(t)))
    d = (SLOT_H - SLOT_W)/2
    slot = m.CrossSection.hull_points(np.vstack((circle+(0, d), circle-(0, d))))
    face = m.CrossSection.square((480, 480), center=True)
    for center in points:
        face -= slot.translate(center)
    assert face.num_contour() == len(points)+1
    return face.extrude(THICK).translate((0, 0, -THICK))


def hits(obj, x, y):
    """射线从背向前，合并三角形共边的重复命中。"""
    return np.unique([round(h.position[2], 6)
                      for h in obj.ray_cast((x, y, -12), (x, y, 10))])


def dimensions(key, obj, points):
    necks = obj.slice(-THICK/2).to_polygons()
    assert len(necks) == len(points), (key, len(necks), points)
    for (x, y), loop in zip(sorted(points), sorted(necks, key=lambda p: tuple(p.min(0)))):
        assert np.allclose(np.ptp(loop, axis=0), [NECK_W, NECK_H], atol=EPS, rtol=0), key
        center = (loop.min(0)+loop.max(0))/2
        assert np.allclose(center, [x, y-2-NECK_H/2], atol=EPS, rtol=0), (key, center)
    if key == "shorthook":
        assert points == [(0, 0), (0, -40)]
        pin = obj.trim_by_plane((0, -1, 0), 20)
        assert abs(pin.bounding_box()[2] + 4.6) < EPS
    mouth, gap, toe = expected(key)
    rear = -THICK-obj.bounding_box()[2]
    assert abs(rear-(toe+gap)) < EPS and rear+gap < 6.5
    mouths = []
    for x, y in points:
        if key == "shorthook" and y < 0:
            continue  # 下销不包住板背
        for offset in (-1.1, 0, 1.1):
            # 横夹背舌正前方为线槽，平止挡位于线槽下唇，须分开取样。
            zs = hits(obj, x+offset, y-11.35)
            outer, inner = zs[:2]
            stop = hits(obj, x+offset, y-12.8)[0] if key == "cliph" else zs[2]
            assert np.allclose([inner-outer, inner, stop], [toe, -THICK-gap, gap],
                               rtol=0, atol=EPS), (key, x, zs, stop)
            mouths.append(stop-inner)
    assert np.allclose(mouths, mouth, rtol=0, atol=EPS)
    return mouths, rear


def fit(key, obj, panel, hooks):
    assert obj.bounding_box()[2] + APPROACH > panel.bounding_box()[5]
    _, gap, _ = expected(key)
    step = round(gap, 4)  # 理线夹 0.05，其他件 0.10，半步不超过单面间隙的一半
    path = [(0, LIFT, z) for z in np.linspace(APPROACH, 0, int(np.ceil(APPROACH/step))+1)]
    path += [(0, y, 0) for y in np.linspace(LIFT, 0, int(np.ceil(LIFT/step))+1)[1:]]
    # 直线平移段内任意时刻距最近采样点最多半步。下界为正可排除漏检的相交。
    gaps = [panel.min_gap(obj.translate(p), 0.5) for p in path]
    lower = min(gaps) - step/2
    assert lower > EPS and abs(min(gaps)-gap) < EPS, (key, min(gaps), path[int(np.argmin(gaps))])
    assert abs((panel ^ obj).volume()) < EPS
    for side in (-1, 1):
        # 按名义余量分别压至板面、拉至板背，微退以避开 STL 共面误差。
        pose = obj.translate((0, 0, side*(gap-2*EPS)))
        assert EPS < panel.min_gap(pose, 0.5) < 4*EPS, (key, side)
        assert abs((panel ^ pose).volume()) < EPS, (key, side, (panel ^ pose).volume())
    for hook in hooks:
        assert (panel ^ hook.translate((0, 0, PULL))).volume() > 0.01, key
    if key == "shorthook":
        pin = obj.trim_by_plane((0, -1, 0), 20)
        for angle in (-1, 1):
            assert (panel ^ pin.rotate((0, 0, angle))).volume() > 0.01
    return min(gaps), lower


def check():
    manifest = json.loads((MODELS/"manifest.json").read_text(encoding="utf8"))
    keys = [k for k, data in manifest.items() if data.get("pegs")]
    assert REQUIRED <= set(keys)
    board = solid(mounted("board", manifest))
    original = solid(original_board())
    readings, bounds = {}, {}
    for key in keys:
        data = manifest[key]
        mouth, gap, _ = expected(key)
        assert data["throat"] == mouth, key
        xs = data["pegs"]
        points = list(zip(xs, data.get("pegY", [0]*len(xs)), strict=True))
        mesh = mounted(key, manifest)
        assert mesh.body_count == 1
        obj = solid(mesh)
        mouths, rear = dimensions(key, obj, points)
        # 逐个分离伸到板背外的舌头，防止一只扣挡住其它失效的扣。
        hooks = obj.trim_by_plane((0, 0, -1), THICK).decompose()
        assert len(hooks) == len(mouths)//3, key
        row = 100 if xs[0] % 40 == 0 else 80
        assert all(abs(x) <= 100 and (x+row-y) % 40 == 20 for x, y in points)
        new = fit(key, obj, board.translate((0, row, 0)), hooks)
        old = fit(key, obj, original.translate((0, row, 0)), hooks)
        ideal = fit(key, obj, straight(points), hooks)
        bounds.setdefault(mouth, []).extend([new[1], old[1], ideal[1]])
        readings.setdefault(mouth, []).extend(mouths)
        print(f"{key:10} {len(hooks)} 扣，夹口 {mouth:.1f}，最小采样间隙 "
              f"整板 {new[0]:.4f} / 旧板 {old[0]:.4f} / 理想直孔 {ideal[0]:.4f}，"
              f"居中伸出板背 {rear:.2f}，压至板面 {rear+gap:.2f}", flush=True)
    for mouth, values in readings.items():
        lower = np.floor((min(bounds[mouth])-EPS)*1e4)/1e4
        print(f"{len(values)//3} 扣，{len(values)} 条截线夹口 "
              f"{min(values):.4f}–{max(values):.4f}，直推和下放间隙下界 {lower:.4f}。")
    print(f"{len(keys)} 款就位、贴板、逐扣直拔 {PULL:g} 受阻通过。")


if __name__ == "__main__":
    check()
