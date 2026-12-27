"""独立验收打印文件，所有尺寸为 mm。无参数检查 models，传入 ZIP 则核对导出包。

    python tests/verify.py
    python tests/verify.py path/to/打印包.zip

仅在内存中读取 ZIP。用 lib3mf 严格解析模型及材料，用 trimesh 重新计算实体数据。
"""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import trimesh

MODELS = Path(__file__).resolve().parents[1] / "models"
HEADER = "型号,名称,数量,颜色,文件,尺寸(mm),打印提示".split(",")
PARTS = set("board join cable loop shelf bin hook tray rack stand paper phone glasses duct comb reel dock bits mail bridge novosns shorthook cliph clipv".split())
PROPS = set("screen27 screen24 laptop plant files keys mouse cup tissue power".split())
PACK_LIMITS = ((85, 222), (55, 190), (25, 125))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read_3mf(raw, color):
    import lib3mf

    wrapper = lib3mf.get_wrapper()
    model = wrapper.CreateModel()
    reader = model.QueryReader("3mf")
    reader.SetStrictModeActive(True)
    reader.ReadFromBuffer(raw)
    if reader.GetWarningCount():
        raise ValueError(reader.GetWarning(0))
    check(model.GetUnit() == lib3mf.ModelUnit.MilliMeter, "3MF 应以毫米计")
    builds = model.GetBuildItems()
    check(builds.Count() == model.GetObjects().Count() == 1 and builds.MoveNext(),
          "每份 3MF 应有一个对象和一件实例，打印数量由清单指定")
    build = builds.GetCurrent()
    part = model.GetMeshObjectByID(build.GetObjectResourceID())
    check(part.IsValid() and part.IsManifoldAndOriented(), "3MF 网格非闭合流形或法线异常")

    group_id, prop_id, assigned = part.GetObjectLevelProperty()
    check(assigned, "对象没有材料引用")
    group = model.GetBaseMaterialGroupByID(group_id)
    check(group.GetCount() == model.GetBaseMaterialGroups().Count() == 1, "应仅有一种基本材料")
    c = group.GetDisplayColor(prop_id)
    actual = f"#{c.Red:02x}{c.Green:02x}{c.Blue:02x}"
    check(actual == color and c.Alpha == 255, f"材料 displaycolor {actual} 与 {color} 不符或不透明度错误")
    props = part.GetAllTriangleProperties()
    check(len(props) == part.GetTriangleCount() and all(
        p.ResourceID == group_id and p.PropertyIDs[:] == [prop_id] * 3 for p in props
    ), "某些三角形引用了不同的颜色")

    vertices = np.array([p.Coordinates[:] for p in part.GetVertices()])
    faces = [p.Indices[:] for p in part.GetTriangleIndices()]
    if build.HasObjectTransform():
        matrix = np.array(build.GetObjectTransform().Fields)
        vertices = vertices @ matrix[:3] + matrix[3]
    return trimesh.Trimesh(vertices, faces, process=False)


def print_size(ref, pack):
    if pack is None:
        return ref["size"]
    # 纸包平放时的长、宽、高，转换到盒底贴床时的宽、深（含挂扣）、立高。
    length, width, height = pack
    return [length + 12, height + 20.5, width + 9]


def geometry(name, raw, ref, color=None, pack=None):
    if color:
        mesh = read_3mf(raw, color)
        if pack is None:
            # 固定款逐面与磁盘原型对比。定制款由浏览器建模，同尺寸各颜色在下方互校。
            original = MODELS / (Path(name).stem.rsplit("_", 1)[0] + ".stl")
            baseline = trimesh.load_mesh(original, process=False)
            check(np.array_equal(mesh.triangles, baseline.triangles), f"{name} 着色前后几何发生变化")
    else:
        if pack is None:
            check(hashlib.sha256(raw).hexdigest() == ref["sha256"], f"{name} 与原始 STL 内容不一致")
        mesh = trimesh.load_mesh(io.BytesIO(raw), file_type="stl", process=False)
        mesh.merge_vertices()  # STL 的每个面单独存点，只合并共用点，不修补网格。
    check(np.isfinite(mesh.vertices).all() and len(mesh.faces) > 0, f"{name} 空网格或坐标异常")
    check(mesh.is_volume and mesh.body_count == 1 and min(mesh.area_faces) > 1e-11,
          f"{name} 含退化面、开口、反向面或多个独立实体")
    check(np.allclose(mesh.bounds, [[0, 0, 0], print_size(ref, pack)], atol=0.001, rtol=0),
          f"{name} 打印包围盒不符，实际为 {mesh.bounds.tolist()}")
    at_zero = np.max(np.abs(mesh.triangles[:, :, 2]), axis=1) < 1e-5
    area = mesh.area_faces[at_zero].sum()
    check(abs(mesh.bounds[0, 2]) < 1e-6 and area > 1, f"{name} 首层贴合异常")
    if pack is None:
        check(len(mesh.faces) == ref["faces"], f"{name} 三角形数异常")
        check(np.isclose(mesh.volume, ref["volume"], atol=0.002, rtol=2e-5), f"{name} 体积不符")
        check(np.isclose(area, ref["area0"], rtol=1e-4, atol=0.02), f"{name} 首层面积异常")
    else:
        check(np.all(mesh.face_normals[at_zero, 2] < -0.9999), f"{name} 底面朝向错误")
    print(f"  {name}   {len(mesh.faces)} 面   {mesh.volume:.2f} mm³   首层 {area:.2f} mm²")
    if pack is not None:
        # 跨格式比较时忽略正负零差异，只保存摘要，避免为每个尺寸缓存整套三角面。
        triangles = mesh.triangles.astype("<f4")
        triangles[triangles == 0] = 0
        return hashlib.sha256(triangles.tobytes()).digest()


def quantities(layout):
    check(layout["version"] == 1 and isinstance(layout["items"], list), "配置版本或格式不匹配")
    counts = Counter()
    boards = []
    props = 0
    for item in layout["items"]:
        key = item["type"]
        pack = None
        if "pack" in item:
            dims = item["pack"]
            check(key == "paper" and isinstance(dims, list) and len(dims) == 3
                  and all(type(n) is int and lo <= n <= hi for n, (lo, hi) in zip(dims, PACK_LIMITS)),
                  f"{key} 的定制纸包尺寸无效 {dims}")
            pack = tuple(dims)
        if key in PROPS:
            props += 1
            continue
        check(key in PARTS and key != "join", f"未知类型或手动加入的连接片 {key}")
        check(isinstance(item["tint"], bool) and re.fullmatch(r"#[\da-fA-F]{6}", item["color"]),
              f"{key} 颜色标记错误")
        color = item["color"].lower() if item["tint"] or layout.get("usePreviewColors") else None
        counts[key, pack, color] += 1
        if key == "board":
            boards.append(item)
    # 每对相邻板只算一次，三板相连会有两件。相同坐标的另一面没有连接关系。
    for a, b in combinations(boards, 2):
        if a["wall"] == b["wall"] and abs(abs(a["u"] - b["u"]) - 240) < 0.01:
            tint = layout.get("joinColor") or ("#8996aa" if layout.get("usePreviewColors") else None)
            counts["join", None, tint.lower() if tint else None] += 1
    return counts, props


def model_path(key, pack, color):
    stem = key if pack is None else key + "_" + "x".join(map(str, pack))
    return "models/" + stem + (f"_{color[1:]}.3mf" if color else ".stl")


def verify_package(path, manifest):
    with ZipFile(path) as package:
        files = [m.filename for m in package.infolist() if not m.is_dir()]
        check(len(set(files)) == len(files), "ZIP 有重复文件名")
        check(package.testzip() is None, "ZIP 校验失败")
        counts, props = quantities(json.loads(package.read("layout.json")))
        csv_text = package.read("manifest.csv").decode("utf-8-sig")
        rows = csv.DictReader(io.StringIO(csv_text, newline=""))
        check(rows.fieldnames == HEADER, f"清单表头不匹配 {rows.fieldnames}")
        expected = {"layout.json", "manifest.csv", "README.txt", "assembly.svg"}
        import xml.etree.ElementTree as ET
        sheet = ET.fromstring(package.read("assembly.svg"))
        check(sheet.tag.endswith("svg"), "安装图无效")
        # 从配置独立推导完整文件名，再核对每行清单，避免同色的固定款和定制款混计。
        parts = {model_path(*part): part for part in counts}
        seen, shapes = {}, {}
        for row in rows:
            name = row["文件"]
            check(name in parts, f"清单含未配置的模型或文件名不符 {name}")
            part = parts[name]
            key, pack, color = part
            check(part not in seen, f"清单重复 {name}")
            seen[part] = int(row["数量"])
            ref = manifest[key]
            check(row["型号"] == key and row["颜色"].lower() == (color or "默认")
                  and row["名称"] == ref["name"] and row["打印提示"].strip(),
                  f"{name} 型号、颜色、名称或提示不正确")
            size = [float(x) for x in row["尺寸(mm)"].split("×")]
            check(len(size) == 3 and np.allclose(size, print_size(ref, pack), atol=0.051, rtol=0),
                  f"{name} 清单中的尺寸不符")
            expected.add(name)
            digest = geometry(name, package.read(name), ref, color, pack)
            if pack is not None:
                check(shapes.setdefault(pack, digest) == digest, f"{name} 与同尺寸其它版本的几何不一致")
        check(seen == counts, f"清单数量 {seen} 不等于布局数量 {dict(counts)}")
        check(set(files) == expected, f"ZIP 缺少或多出文件 {set(files) ^ expected}")
        print(f"{path.name} 通过。共 {sum(counts.values())} 件，含 {sum(n for (k, _, _), n in counts.items() if k == 'join')} 个连接片，"
              f"{len(counts)} 种型号、尺寸及颜色组合，已排除 {props} 个摆件。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", type=Path, nargs="*")
    args = parser.parse_args()
    manifest = json.loads((MODELS / "manifest.json").read_text(encoding="utf-8"))
    check(set(manifest) == PARTS, "本机模型目录的清单缺失型号或含未知型号")
    if args.packages:
        for path in args.packages:
            verify_package(path, manifest)
    else:
        check({p.stem for p in MODELS.glob("*.stl")} == PARTS, "本机 STL 文件与清单不匹配")
        for key, ref in manifest.items():
            geometry(key, (MODELS / f"{key}.stl").read_bytes(), ref)
        print(f"本机 {len(manifest)} 个 STL 全部通过。")


if __name__ == "__main__":
    main()
