"""从成品 STL 取剖面。单位 mm。72 × 44 × 5 双孔板，孔距 40，孔宽 5.32。
挂式收纳盒后壁 2.8，扣颈 4.8 × 3.2，夹口 5.2，扣根 R1.05，浅窝深 0.6。
运行 python cad/peg_view.py。使用装配坐标，正面 Z=0，背面 Z=-5。
"""
import json
import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, box

from build import ROOT, PRE, font, view
from peg import NECK_TOP, NECK_H, PITCH, PEG_W, THROAT, GAP, RELIEF, ROOT_R


BOARD = ROOT / "samples/straight-two/board_straight.stl"
INK, MUTED, PLATE, PART = "#142f43", "#445f71", "#a4bfd2", "#007e79"
PAPER, LINE = "#f5f9fb", "#c0d1db"
S = 3


def mounted(key):
    meta = json.loads((ROOT/"models/manifest.json").read_text(encoding="utf8"))[key]
    mesh = tm.load_mesh(ROOT/f"models/{key}.stl")
    mesh.vertices = (mesh.vertices-meta["delta"]) @ meta["rot"]
    return mesh


def diagram():
    plate = tm.load_mesh(BOARD)
    plate.vertices *= [-1, 1, -1]
    part = mounted("bin")
    w, h = 1420, 810
    canvas = Image.new("RGB", (w*S, h*S), PAPER)
    d = ImageDraw.Draw(canvas)

    def line(points, color=INK):
        d.line([(round(x*S), round(y*S)) for x, y in points], color, 2*S)

    def label(x, y, phrase, size=23, color=INK, anchor="lm"):
        d.text((x*S, y*S), phrase, font=font(size*S), fill=color, anchor=anchor)

    def section(origin, normal, axes, bounds, x0, y0, scale):
        # 在同一切平面复原轮廓，奇偶填充保留盒内空腔和通孔。
        regions = []
        for mesh, color in ((plate, PLATE), (part, PART)):
            shape = Polygon()
            for path in mesh.section(normal, origin).discrete:
                assert np.allclose(path[0], path[-1])
                shape ^= Polygon((path-origin)[:, axes])
            clipped = shape & box(*bounds)
            regions.append(clipped)
            for poly in getattr(clipped, "geoms", [clipped]):
                for ring in [poly.exterior, *poly.interiors]:
                    pts = [(round(S*(x0+scale*u)), round(S*(y0-scale*v))) for u,v in ring.coords]
                    d.polygon(pts, fill=color if ring == poly.exterior else PAPER)
        assert abs(regions[0].distance(regions[1])-GAP) < 1.e-5

    def measure(x1, x2, y, text, color=INK):
        line([(x1, y), (x2, y)], color)
        for x in (x1, x2):
            line([(x, y-8), (x, y+8)], color)
        label((x1+x2)/2, y-22, text, 22, color, "mm")

    label(50, 55, f"{THROAT:g} mm 纯硬扣   /   双面直孔", 38)
    for x, c, title in [(846, PART, "挂式收纳盒"), (1087, PLATE, "直孔小板")]:
        d.rectangle((x*S, 43*S, (x+25)*S, 68*S), c)
        label(x+38, 55, title)
    label(1370, 55, "mm", 22, MUTED, "rm")
    line([(50, 102), (1370, 102)], LINE)
    line([(704, 141), (704, 745)], LINE)
    label(50, 150, "侧剖   /   经过右孔中心", 27)
    label(747, 150, "横剖   /   经过扣颈中线", 27)
    section((PITCH/2, 0, 0), (1, 0, 0), [2, 1], (-9, -14, 4, 1), 450, 245, 31)
    measure(450-31*(5+GAP), 450+31*GAP, 545, f"夹口  {THROAT:g}")
    label(372, 609, "板厚  5", 22, INK, "mm")
    label(244, 542, "背舌", 21, "white", "mm")
    label(499, 542, "止挡", 21, "white", "mm")
    section((PITCH/2, NECK_TOP-NECK_H/2, 0), (0, 1, 0), [0, 2],
            (-7.2, -9, 7.2, 4), 1060, 362, 39)
    measure(1060-39*PEG_W/2, 1060+39*PEG_W/2, 463, f"颈宽  {PEG_W:g}", "white")
    label(1060, 294, f"根部 R{ROOT_R:g}    浅窝深 {RELIEF:g}", 21, "white", "mm")
    measure(1060-39*2.66, 1060+39*2.66, 546, "孔宽  5.32", "white")
    label(50, 747, f"居中时，止挡与背舌距板面各 {GAP:.2f} mm。", 23, MUTED)
    label(747, 747, "扣颈左右各余 0.26 mm，圆角收进盒壁。", 23, MUTED)
    canvas.resize((w, h), Image.Resampling.LANCZOS).save(PRE/"peg-fit.png")


if __name__ == "__main__":
    diagram()
    view(mounted("novosns"), (0.58, 0.44, -1), w=1080, h=480).save(PRE/"novosns-back.png")
    groups = {"clips": ("cliph", "clipv"),
              "peg_desk": ("bin", "shelf", "hook", "rack", "tray", "stand"),
              "living_routing": ("paper", "phone", "glasses", "duct", "reel", "comb")}
    for title, keys in groups.items():
        sheet = Image.new("RGB", (1180, 367*len(keys)), "white")
        for i, key in enumerate(keys):
            sheet.paste(Image.open(PRE/f"{key}.png"), (0, 367*i))
        sheet.save(PRE/f"{title}.png")
