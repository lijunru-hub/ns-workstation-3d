"""工程预览，mm。版式和轮廓从 board.py 的实体投影，调用本仓库 cad/build.py 的渲染工具。
试板 72×44×5，孔 5.32×15.32，中心距 40。两面孔口均无倒角、无圆角。
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageFont, ImageDraw
import board as b

BASE=next(d for d in b.HOME.parents if (d/'cad/build.py').is_file())
sys.path.insert(0,str(BASE/'cad'))
from build import view,font

ink,teal,sub,stroke = "#123247","#007F7A","#456276","#C8D9E0"
bg="#F8FAFC"
paper=Image.new("RGB",(1632,1040),bg)
d=ImageDraw.Draw(paper)

def label(x,y,text,sz=25,color=ink,bold=False,at="lt"):
    face = next((path for path in (Path(home)/"msyhbd.ttc" for home in
                 ["/mnt/c/Windows/Fonts","C:/Windows/Fonts"]) if path.exists()),None)
    f=ImageFont.truetype(str(face),sz) if bold and face else font(sz)
    d.text((x,y),text,font=f,fill=color,anchor=at)

def line(a,c,color=stroke,width=2):
    d.line([a,c],color,width)

def dim(x0,x1,y,txt,top=None):
    for x in [x0,x1]:
        line((x,y-9),(x,y+9),teal)
        if top is not None:
            line((x,y+10),(x,top),"#86B9BD")
    line((x0,y),(x1,y),teal)
    label((x0+x1)/2,y-10,txt,22,teal,True,"mb")

def draw():
    m=b.triangulate(b.solid())
    b.verify(m)
    rgb=np.array([31,160,168])
    label(55,34,"双面直孔   /   试装小样",42,ink,True)
    label(1577,49,f"{b.W:g} × {b.H:g} × {b.T:g} mm     ·     孔距 {b.PITCH:g} mm",28,sub,False,"rt")
    line((54,108),(1578,108))
    paper.paste(view(m,(1,-1,1),(0,0,1),w=790,h=444,face_colors=rgb),(21,184))
    label(58,144,"等轴测",28,ink,True)
    label(207,150,f"正面贴床，背面朝上    ·    外角 R{b.CORNER:g}",22,sub)
    # 右侧放大到穿过左孔的横截面，轮廓来自传给切片器的同一网格。
    cx,cy,sc=1220,438,39.
    x0,c0=b.CENTERS[0]
    paths=m.section(plane_origin=(0,0,0),plane_normal=(0,1,0)).discrete
    for pts in paths:
        p=pts[(np.abs(pts[:,0]-x0)<b.SLOT_W/2+.01)]
        if not len(p): continue
        side=np.sign(np.mean(p[:,0]-x0))
        a=np.abs(p[:,0]-x0)
        # 侧壁在同一高度可能有多个采样点。统一按从正面到板背排序。
        edge=sorted([(cy-z*sc,cx+side*r*sc) for r,z in zip(a,p[:,2])],reverse=True)
        far=cx+side*278
        d.polygon([(far,cy)]+[(x,y) for y,x in edge]+[(far,cy-b.T*sc)],fill="#218F99")
    label(861,144,"孔口横剖",28,ink,True)
    label(1050,150,"沿孔中心放大",22,sub)
    dim(cx-b.SLOT_W/2*sc,cx+b.SLOT_W/2*sc,cy-b.T*sc-19,f"{b.SLOT_W:g} mm")
    dim(cx-b.SLOT_W/2*sc,cx+b.SLOT_W/2*sc,cy+52,f"{b.SLOT_W:g} mm")
    label(1029,281,"背面",23,"white",True,"mm")
    label(1411,399,"正面贴床",22,"white",True,"mm")
    line((1519,cy-b.T*sc),(1519,cy),teal)
    for y in (cy-b.T*sc,cy): line((1511,y),(1527,y),teal)
    label(1530,cy-b.T*sc/2,f"{b.T:g} mm",21,teal,True,"lm")
    label(cx,559,f"全厚直壁，无倒角   ·   配 {b.NECK:g} mm 扣颈，每侧间隙 {(b.SLOT_W-b.NECK)/2:g} mm",23,sub,False,"mt")
    line((54,640),(1578,640))
    for x,title,eye,btm,note in [
        (55,"正视图",(0,0,-1),False,f"长圆通孔  {b.SLOT_W:g} × {b.SLOT_H:g} mm"),
        (859,"仰视图",(0,0,-1),True,"深蓝部分贴床，Z = 0")]:
        im=view(m,eye,w=500,h=330,bottom=btm,face_colors=rgb)
        paper.paste(im,(x+205,676))
        label(x,729,title,28,ink,True)
        label(x,795,note.split("，")[0].split("  ")[0],22,sub)
        label(x,840,note.split("，")[-1].split("  ")[-1],21,teal,True)
    line((815,677),(815,999))
    paper.save(b.HOME/'preview.png')

if __name__ == "__main__":
    draw()
