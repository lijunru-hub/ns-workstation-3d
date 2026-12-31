"""双孔试装板，毫米。运行 python board.py 查看参数，python render.py 预览，
目检后 python board.py --export 生成 STL 与 STEP。建模依赖 CadQuery 2.8、numpy 和 trimesh。

板 72 × 44 × 5，四个外角 R3；竖向长圆孔 5.32 × 15.32，孔距 40。
孔口两面无圆角、无倒角，全厚 5 mm 直壁。孔边到板外缘最薄处为 13.34。
背扣颈宽 4.8，横向每侧名义间隙 0.26。正面在 Z=0，背面在 Z=5。
"""
import argparse
import io
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh as tm

# 可调尺寸（mm）。长圆孔高度含两个半圆，沿 Y 轴。外圆角仅修饰四个外角。
W, H, T = 72., 44., 5.
PITCH, SLOT_W, SLOT_H = 40., 5.32, 15.32
CORNER, NECK = 3., 4.8
THROUGH, LIN_TOL, ANG_TOL = .2, .005, .065
HOME = Path(__file__).resolve().parent
NAME = "board_straight"
CENTERS = [(-PITCH/2, 0.), (PITCH/2, 0.)]


def solid():
    # 前后净间隙由试片本身决定，这里保留原板的板厚和孔喉，不加打印补偿。
    assert .2 <= (SLOT_W - NECK) / 2 <= .3
    assert SLOT_H > SLOT_W > 0 and 0 < CORNER < min(W,H)/2
    edge = min((W-PITCH-SLOT_W)/2, (H-SLOT_H)/2)
    assert min(edge, PITCH-SLOT_W, T) >= 1.6
    blank = (cq.Workplane("XY").rect(W, H).extrude(T)
             .edges("|Z").fillet(CORNER))
    holes = (cq.Workplane("XY", origin=(0,0,-THROUGH)).pushPoints(CENTERS)
             .slot2D(SLOT_H, SLOT_W, angle=90).extrude(T+2*THROUGH))
    plate = blank.cut(holes)
    # 只做贯通差集。上下半圆是 XY 平面内的槽端，孔口与板面垂直相交。
    for face in ("<Z", ">Z"):
        assert len(plate.faces(face).val().innerWires()) == len(CENTERS)
    assert plate.val().isValid() and plate.solids().size() == 1
    return plate.val()


def triangulate(part):
    verts, faces = part.tessellate(LIN_TOL, ANG_TOL)
    xyz = np.array([p.toTuple() for p in verts])
    for z in (0, T):
        xyz[abs(xyz[:, 2]-z) < 1.e-7, 2] = z
    return tm.Trimesh(xyz, faces)


def verify(mesh):
    assert mesh.is_volume and mesh.is_watertight and mesh.is_winding_consistent
    assert mesh.body_count == 1 and len(mesh.split(only_watertight=False)) == 1
    assert mesh.euler_number == -2 and mesh.area_faces.min() > 1.e-11
    assert np.isfinite(mesh.vertices).all()
    assert np.allclose(mesh.bounds, [[-W/2,-H/2,0],[W/2,H/2,T]], atol=1.e-6)
    # 法向只能竖直或水平。检查两面孔环及层间横切，排除局部倒角和内台阶。
    nz = abs(mesh.face_normals[:,2])
    assert np.all((nz < 1e-6) | (abs(nz-1) < 1e-6))
    assert np.all(np.isin(mesh.vertices[:,2], [0, T]))
    for z in np.linspace(0, T, 26):
        if z == 0 or z == T:
            flat = np.max(abs(mesh.triangles[:,:,2]-z),axis=1) < 1.e-6
            loops = mesh.submesh([flat], append=True).outline().discrete
        else:
            loops = mesh.section(plane_origin=[0,0,z],plane_normal=[0,0,1]).discrete
        assert len(loops) == 3, (z,len(loops))
        holes = sorted((p[:,:2] for p in loops if np.ptp(p[:,0]) < W*.9),
                       key=lambda p:p[:,0].min())
        assert len(holes) == 2
        for p,c in zip(holes, CENTERS):
            assert np.allclose((p.min(0)+p.max(0))/2, c, atol=.002)
            assert np.allclose(np.ptp(p,axis=0), [SLOT_W,SLOT_H],atol=.004)
            # 检查孔两条直边及两端半圆的每个截面采样点。
            dy = np.maximum(0.,abs(p[:,1])-(SLOT_H-SLOT_W)/2)
            assert np.max(abs(np.hypot(p[:,0]-c[0],dy)-SLOT_W/2)) < .003
    contact = mesh.area_faces[mesh.triangles[:,:,2].max(1)==0].sum()
    expected = W*H-(4-np.pi)*CORNER**2-2*(SLOT_W*(SLOT_H-SLOT_W)+np.pi*SLOT_W**2/4)
    assert abs(contact-expected)<.05
    return contact


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export",action="store_true")
    part = solid()
    mesh = triangulate(part)
    print("尺寸",mesh.extents,"底面积",round(verify(mesh),3),
          "网格体积",round(mesh.volume,3),"实体体积",round(part.Volume(),3),
          "三角面",len(mesh.faces))
    if parser.parse_args().export:
        data = mesh.export(file_type="stl")
        reread = tm.load_mesh(io.BytesIO(data),file_type="stl")
        verify(reread)
        assert np.isclose(reread.volume,part.Volume(),rtol=2.e-5)
        assert len(reread.faces) == len(mesh.faces)
        (HOME / (NAME+".stl")).write_bytes(data)
        step = str(HOME / (NAME+".step"))
        cq.exporters.export(part, step)
        back = cq.importers.importStep(step)
        assert back.val().isValid() and back.solids().size() == 1
        assert np.isclose(back.val().Volume(),part.Volume(),rtol=1.e-7)
        print("STL 和 STEP 已回读通过")
