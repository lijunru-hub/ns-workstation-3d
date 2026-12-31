"""从固定纸盒 STL 提取一只带根部退让槽的硬扣，供网页原尺寸复用。单位 mm。
扣颈 4.8 × 3.2，板厚 5，夹口 5.2，居中余量各 0.1，舌厚 3，盒壁 2.8。
局部原点为挂点在盒背的投影，Y 正向伸向板后，负向进入盒背退让槽。
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import trimesh
import living
import peg

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "paper.stl"
OUTPUT = ROOT / "src" / "pegPatch.json"
MIN_WALL = 1.6


def extract(mesh, info):
    assert info["rot"] == peg.ROT["bin"] and np.isclose(info["delta"][1], living.PAPER_D + peg.GAP)
    anchor = np.array(info["delta"]) + [min(x for x in info["pegs"] if x > 0), -peg.GAP, 0]
    x, y, z = (mesh.vertices - anchor).T
    # 窗口包含根部浅槽及背舌，不含平背、内壁、顶缘及下方通风口。
    local = (abs(x) < 5) & (z > -peg.TOE_H - 1) & (z < 2)
    target = local & (abs(y) > 1e-5) & (y > -living.PAPER_WALL + 0.1)
    patch = mesh.submesh([target[mesh.faces].any(axis=1)], append=True)
    v = (patch.vertices - anchor).round(4)
    reach = float(v[:, 1].max())
    assert np.isclose(reach, peg.BOARD_T + 2*peg.GAP + peg.TOE_T)
    assert MIN_WALL <= living.PAPER_WALL + v[:, 1].min() < living.PAPER_WALL
    assert len(np.unique(v, axis=0)) == len(v)
    # 只沿单次出现的有向边走一整圈。网页按该环逐点接回盒背，保留每一段圆弧。
    _, index, count = np.unique(patch.edges_sorted, axis=0, return_index=True, return_counts=True)
    assert count.max() == 2 and patch.is_winding_consistent
    edges = patch.edges[index[count == 1]].tolist()
    nxt = dict(edges)
    assert len(nxt) == len(edges)
    rim = [min(nxt)]
    while nxt:
        rim.append(nxt.pop(rim[-1]))
    closing = rim.pop()
    assert closing == rim[0] and (v[rim, 1] == 0).all()
    assert abs(v[rim, 0]).max() < 4.875 and -8 < v[rim, 2].min() < v[rim, 2].max() < 1
    return dict(gap=round(peg.GAP, 4), reach=reach, rim=rim, v=v.tolist(), f=patch.faces.tolist())


if __name__ == "__main__":
    info = json.loads((MODEL.parent/"manifest.json").read_text(encoding="utf8"))["paper"]
    assert hashlib.sha256(MODEL.read_bytes()).hexdigest() == info["sha256"]
    data = extract(trimesh.load_mesh(MODEL), info)
    OUTPUT.write_text(json.dumps(data, separators=(',', ':')), encoding="utf8")
