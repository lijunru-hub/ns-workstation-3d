"""板挂日用品，单位 mm。原点在挂孔组中央，跨缝安装使用左右两侧的完整孔。

局部建模轴 X 向右、Y 指入隔断、Z 向上。复用 peg 的背扣和安装坐标变换。
软包从上方放入，将出纸口朝前；手机底部居中让出充电口；眼镜折起挂鼻梁。
"""
from math import radians, sqrt, tan
import cadquery as cq
import trimesh

if __package__:
    from . import peg
else:
    import peg

# 纸巾巢，兼容 180 宽 × 112 高 × 74 厚抽纸盒及 180 × 105 × 70 软包。
PAPER_W, PAPER_D, PAPER_H = 198.0, 84.0, 122.0
PAPER_TOP, PAPER_R = 10.0, 9.0
PAPER_WALL, PAPER_BASE = 2.8, 3.2
OPEN_W, OPEN_BOTTOM = 144.0, -80.0
OPEN_R, SHOULDER_R = 28.0, 11.0
VENT_W, VENT_H, VENT_STEP = 12.0, 76.0, 20.0
# 手机背靠面后倾 10°，底边中点在装配坐标 (0,−72,36)。
PHONE_W, PHONE_D, PHONE_H = 94.0, 55.0, 84.0
PHONE_TOP, PHONE_WALL, PHONE_BASE = 8.0, 4.0, 4.0
PHONE_TILT, PHONE_BACK, PHONE_STOP = 10.0, 36.0, 19.0
CHARGE_W, CHARGE_BACK = 24.0, 35.0
# 眼镜折起后鼻梁落在居中的 12 宽圆鞍，两侧镜片不落在平台上。
GLASS_W, GLASS_D, GLASS_H = 74.0, 45.0, 42.0
GLASS_TOP, GLASS_BACK = 8.0, 4.0
SADDLE_W, SADDLE_R = 12.0, 3.0
EDGE_R, INSIDE_R, FOOT = 1.0, 1.2, 0.8
GAP, PITCH = peg.GAP, peg.PITCH
K = sqrt(0.5)
PEGS = {"paper": [i*PITCH/2 for i in (-3, -1, 1, 3)],
        "phone": [-PITCH/2, PITCH/2], "glasses": [-PITCH/2, PITCH/2]}
ROT = {k: peg.ROT["bin"] for k in PEGS}
NOTES = {
    "paper": "底面朝下，四个背扣下局部支撑。软包自顶装入，抽纸口朝前。",
    "phone": "底面朝下，两背扣下局部支撑。预留中部 24 mm 充电口。",
    "glasses": "底面朝下，两背扣下局部支撑。收好镜腿，以鼻梁挂在中央圆鞍上。",
}


def _attach(body, name):
    """与 peg 同一副挂耳。入口抬高 7.2，下降后背扣挡住板背。"""
    for x in PEGS[name]:
        body = body.union(peg._peg(x))

    def root(e):
        b = e.BoundingBox()
        return (abs(b.ymin + GAP) < 1e-5 and abs(b.ymax + GAP) < 1e-5
                and b.zmin >= peg.NECK_TOP - peg.NECK_H - 1e-5
                and b.zmax <= peg.NECK_TOP + 1e-5)
    return body.edges().filter(root).fillet(peg.ROOT_R)


def _paper():
    w, d, h, r = PAPER_W, PAPER_D, PAPER_H, PAPER_R
    top, low = PAPER_TOP, PAPER_TOP - h
    wall = PAPER_WALL
    cy = -GAP - d/2
    outer = (cq.Workplane("XY", origin=(0, cy, low))
             .rect(w, d).extrude(h).edges("|Z").fillet(r)
             .edges("<Z").chamfer(FOOT))
    hollow = (cq.Workplane("XY", origin=(0, cy, low + PAPER_BASE))
              .rect(w - 2*wall, d - 2*wall).extrude(h)
              .edges("|Z").fillet(r - wall).edges("<Z").fillet(INSIDE_R))
    # 两侧 R28 下弧连到 R11 肩口，U 形取纸口一直通向上方，无封顶桥接。
    b, a, f, s = OPEN_BOTTOM, OPEN_W/2, OPEN_R, SHOULDER_R
    window = (cq.Workplane("XZ", origin=(0, -GAP-d+wall+1, 0))
              .moveTo(-a-s, top+1).lineTo(-a-s, top)
              .threePointArc((-a-s+s*K, top-s+s*K), (-a, top-s))
              .lineTo(-a, b+f)
              .threePointArc((-a+f-f*K, b+f-f*K), (-a+f, b))
              .lineTo(a-f, b)
              .threePointArc((a-f+f*K, b+f-f*K), (a, b+f))
              .lineTo(a, top-s)
              .threePointArc((a+s-s*K, top-s+s*K), (a+s, top))
              .lineTo(a+s, top+1).close().extrude(wall+2))
    body = outer.cut(hollow).cut(window)
    body = body.edges().filter(lambda e: abs(e.Center().z - b) < 1e-5
                               and e.Length() > a).fillet(EDGE_R)
    # 背面减重，避开根部上梁，底部另留抬升纸包的指孔。
    vents = (cq.Workplane("XZ", origin=(0, 1, (top + low)/2 - 6))
             .pushPoints([(x*VENT_STEP, 0) for x in range(-4, 5)])
             .slot2D(VENT_H, VENT_W, angle=90).extrude(wall+2))
    finger = (cq.Workplane("XY", origin=(0, cy, low-1))
              .pushPoints([(-w/4, 0), (w/4, 0)]).slot2D(63, 21).extrude(PAPER_BASE+2))
    return _attach(body.cut(vents).cut(finger), "paper")


def _phone():
    w, d, h, t = PHONE_W, PHONE_D, PHONE_H, PHONE_WALL
    top, low = PHONE_TOP, PHONE_TOP - h
    tilt = tan(radians(PHONE_TILT))
    rest = low + PHONE_BASE
    back_top = PHONE_BACK - (top - rest)*tilt
    stop = low + PHONE_STOP
    # 前唇圆顶与斜置手机的底面相对，底板随倾角升高，立向打印无需托满斜面。
    profile = (cq.Workplane("YZ", origin=(-w/2, 0, 0))
               .moveTo(-GAP, top).lineTo(-GAP, low).lineTo(-d, low)
               .lineTo(-d, stop-t/2)
               .threePointArc((-d+t/2, stop), (-d+t, stop-t/2))
               .lineTo(-d+t, rest+(d-t-PHONE_BACK)*tilt)
               .lineTo(-PHONE_BACK, rest).lineTo(-back_top, top)
               .close().extrude(w))
    # 背面掏空，保留等厚斜板与两侧加强肋。开口朝上，避免封闭腔体。
    void = (cq.Workplane("YZ", origin=(-w/2+t, 0, 0))
            .moveTo(-GAP-t, rest).lineTo(-PHONE_BACK+t+0.2, rest)
            .lineTo(-back_top+t+0.2+2*tilt, top+2).lineTo(-GAP-t, top+2)
            .close().extrude(w-2*t)
            .edges().fillet(INSIDE_R))
    profile = profile.edges("|X").filter(
        lambda e: rest-0.05 <= e.Center().z <= rest+(d-PHONE_BACK)*tilt+0.05
    ).fillet(INSIDE_R)
    slot = (cq.Workplane("XY", origin=(0, -(CHARGE_BACK+d+3)/2, low-1))
            .rect(CHARGE_W, d+3-CHARGE_BACK).extrude(h+2)
            .edges("|Z").fillet(4))
    body = profile.cut(void).cut(slot)
    body = body.edges("|Z").filter(lambda e: e.Length() > 10 and
                                   abs(e.Center().y + d) < 1e-5).fillet(1.6)
    body = body.edges("<Z").chamfer(FOOT)
    return _attach(body, "phone")


def _glasses():
    w, d, h = GLASS_W, GLASS_D, GLASS_H
    top, low = GLASS_TOP, GLASS_TOP - h
    # 宽背板保持两端的抗扭力臂，中间的细鞍低于背板上缘，避让镜片。
    back = (cq.Workplane("XY", origin=(0, -GAP-GLASS_BACK/2, low))
            .rect(w, GLASS_BACK).extrude(h)
            .edges("|Y and >Z").fillet(8))
    r = SADDLE_R
    tongue = (cq.Workplane("YZ", origin=(-SADDLE_W/2,0,0))
              .moveTo(-GAP-GLASS_BACK+1, low).lineTo(-d, low)
              .lineTo(-d, 1-r)
              .threePointArc((-d+r, 1), (-d+2*r, 1-r))
              .lineTo(-d+2*r, -5)
              .threePointArc((-d+3*r-r*K, -5-r*K), (-d+3*r, -5-r))
              .lineTo(-GAP-GLASS_BACK+1, -5-r)
              .close().extrude(SADDLE_W))
    body = back.union(tongue)
    body = body.edges().filter(lambda e: abs(e.Center().y + GAP + GLASS_BACK) < 1e-5
                               and abs(e.Center().x) <= SADDLE_W/2+0.01
                               and low < e.Center().z < 0).fillet(2.8)
    body = body.edges("|Z").filter(lambda e: e.Center().y < -d+1).fillet(1.65)
    slots = (cq.Workplane("XZ", origin=(0, 1, low+12))
             .pushPoints([(-PITCH/2,0), (PITCH/2,0)])
             .slot2D(14, 6, angle=90).extrude(GLASS_BACK+2))
    body = body.cut(slots).edges("<Z").chamfer(FOOT)
    return _attach(body, "glasses")


def _mesh(shape):
    """球形过渡的极点可能生成重合顶点。合并后只移除零面积三角形。"""
    solid = shape.val()
    assert solid.isValid() and len(solid.Solids()) == 1
    vertices, faces = solid.tessellate(0.025, peg.ANGULAR_TOL)
    mesh = trimesh.Trimesh([(v.x, v.z, -v.y) for v in vertices], faces)
    mesh.update_faces(mesh.area_faces > 1.e-12)
    mesh.remove_unreferenced_vertices()
    assert mesh.is_volume and mesh.body_count == 1
    return mesh


def build():
    return {"paper": _mesh(_paper()), "phone": _mesh(_phone()),
            "glasses": _mesh(_glasses())}


def check_fit():
    """python cad/living.py 验证原板、跨缝、纸巾盒、手机占位和打印精度。"""
    from pathlib import Path
    import manifold3d as m
    import numpy as np

    def solid(mesh):
        result = m.Manifold(m.Mesh(mesh.vertices.astype("f4"), mesh.faces.astype("u4")))
        assert result.status() == m.Error.NoError
        return result

    # 原板距顶 80 的一排整孔为 ±20、±60、±100；拼缝处也以此排为基准。
    raw = trimesh.load(Path(__file__).resolve().parents[1] / "old_stl" / "3000.stl")
    raw.apply_transform([[0, 1, 0, -120], [-1, 0, 0, 80],
                         [0, 0, 1, 0], [0, 0, 0, 1]])
    board = solid(raw)
    path = [(0, peg.RAISE, z) for z in np.linspace(9, 0, 21)]
    path += [(0, y, 0) for y in np.linspace(peg.RAISE, 0, 19)[1:]]
    parts = {}
    for key, mesh in build().items():
        xyz = mesh.vertices @ np.array(ROT[key]).T
        xyz -= xyz.min(axis=0)
        out = trimesh.Trimesh(xyz.astype("f4"), mesh.faces)
        assert out.is_volume and out.body_count == 1 and len(out.faces) == len(mesh.faces)
        assert np.isclose(out.volume, mesh.volume, rtol=1e-5)
        obj = parts[key] = solid(mesh)
        # 对另外两块紧邻板单独比较，不对共面的旧板边界做布尔合并。
        for x in (0, -120, 120):
            b = board.translate((x, 0, 0))
            overlap = max((b ^ obj.translate(p)).volume() for p in path)
            gap = b.min_gap(obj, 1.0)
            hold = (b ^ obj.translate((0, 0, GAP + 0.15))).volume()
            assert overlap < 1e-5 and 0.2 <= gap <= 0.3 and hold > 0.01
            print(f"{key}  板偏置 {x:+}  最小间隙 {gap:.3f} mm  交叠 {overlap:.6f} mm³")
    for size in [(180, 112, 74), (180, 105, 70)]:
        center_y = PAPER_TOP - PAPER_H + PAPER_BASE + size[1]/2
        box = m.Manifold.cube(size, center=True).translate((0, center_y, GAP+PAPER_D/2))
        # 1 微米上移量消除底面浮点相切误差。
        assert max((parts["paper"] ^ box.translate((0, y, 0))).volume()
                   for y in np.linspace(PAPER_H, .001, 40)) < 1e-5
    phone = cq.Workplane("XY").box(78, 11, 154).edges().fillet(1.5)
    proxy = (solid(_mesh(phone)).translate((0, 77, 5.5)).rotate((-PHONE_TILT, 0, 0))
             .translate((0, PHONE_TOP-PHONE_H+PHONE_BASE, PHONE_BACK)))
    assert (parts["phone"] ^ proxy).volume() < 1e-5
    print("两种纸巾包与手机占位通过。")


if __name__ == "__main__":
    check_fit()
