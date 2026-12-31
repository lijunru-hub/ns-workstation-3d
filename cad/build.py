"""以 mm 建模。各零件几何参数、壁厚和接口见 rail、peg、desk 模块开头。
先 python cad/build.py 生成预览，目检通过再运行 python cad/build.py --export。
"""
import sys, json, hashlib, argparse
from pathlib import Path
import numpy as np
import trimesh as tm
from PIL import Image, ImageFont, ImageDraw
from numba import njit

ROOT = Path(__file__).resolve().parent.parent
PRE = ROOT / 'preview'
OUT = ROOT / 'models'
TITLES = dict(board='洞洞板',join='背柱连接片',cable='HDMI 理线夹',loop='耳机挂架',
              bin='挂式收纳盒',shelf='悬挂托盘',hook='单孔挂钩',rack='开发板分类架',tray='分格收纳盘',stand='笔记本立架',
              paper='壁挂抽纸盒',phone='手机充电座',glasses='眼镜架',duct='拼接走线槽',comb='六路分线梳',
              reel='余线绕线器',dock='线头停靠座',bits='精密工具架',mail='便签信件袋',bridge='宽幅陈列架',
              novosns='Novosns 铭牌',shorthook='双孔短挂钩',
              cliph='横向理线夹',clipv='竖向理线夹')
# 仅作工程投影，使用正交相机和深度缓冲。打印态的底面用深蓝标出接触区域。
@njit
def raster(pix, depth, triangles, colors):
    for i in range(len(triangles)):
        a,b,c=triangles[i]
        ux,uy=b[0]-a[0],b[1]-a[1]
        vx,vy=c[0]-a[0],c[1]-a[1]
        det=ux*vy-uy*vx
        if det>=-1e-9: continue
        for y in range(max(0,int(min(a[1],b[1],c[1]))),min(depth.shape[0],int(max(a[1],b[1],c[1]))+1)):
            for x in range(max(0,int(min(a[0],b[0],c[0]))),min(depth.shape[1],int(max(a[0],b[0],c[0]))+1)):
                dx,dy=x-a[0],y-a[1]
                s=(dx*vy-dy*vx)/det
                t=(dy*ux-dx*uy)/det
                if s>=-1e-8 and t>=-1e-8 and s+t<=1.00000001:
                    z=a[2]+s*(b[2]-a[2])+t*(c[2]-a[2])
                    if z>depth[y,x]:
                        depth[y,x]=z
                        pix[y,x]=colors[i]

def view(m,eye,up=(0,1,0),bottom=False,w=388,h=280,face_colors=None):
    def unit(v): return v/np.linalg.norm(v)
    z=unit(np.array(eye,dtype=float))
    x=unit(np.cross(up,z))
    y=np.cross(z,x)
    cam=np.array([x,-y,z])
    q=m.vertices@cam.T
    ratio=0.89*min(w/max(1,np.ptp(q[:,0])),h/max(1,np.ptp(q[:,1])))
    q=(q-(q.min(0)+q.max(0))*0.5)*ratio*3+[1.5*w,1.5*h,0]
    n=m.face_normals@cam.T
    shade=np.clip(.45+.40*n[:,2]-.23*n[:,0]-.30*n[:,1],.24,1.16)
    base=[83,151,215] if face_colors is None else face_colors
    colors=(shade[:,None]*base+[5,6,8]).clip(0,255).astype('uint8')
    if bottom:
        colors=(colors*.90+[15,20,25]).clip(0,255).astype('uint8')
        colors[np.max(m.triangles[:,:,2],axis=1)<1e-5]=[36,83,148]
    pix=np.full((h*3,w*3,3),[248,250,252],np.uint8)
    raster(pix,np.full((h*3,w*3),-1e9),np.asarray(q[m.faces]),colors)
    return Image.fromarray(pix).resize((w,h),Image.Resampling.LANCZOS)

def font(size):
    for f in ('/mnt/c/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/msyh.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'):
        if Path(f).exists(): return ImageFont.truetype(f,size)
    return ImageFont.load_default(size=size)

def card(k,m,p,face_colors=None):
    im=Image.new('RGB',(1180,367),'white')
    d=ImageDraw.Draw(im)
    dim=' × '.join(f'{s:g}' for s in np.round(p.extents,2))
    d.text((15,7),TITLES[k]+'   /   '+k,fill='#1d3757',font=font(21))
    d.text((620,9),'打印包围盒   '+dim+'  mm',fill='#45617c',font=font(18))
    for j,(img,txt) in enumerate([(view(m,(1,1,1),face_colors=face_colors),'安装态 · 等轴测'),
                                  (view(m,(0,0,1),face_colors=face_colors),'安装态 · 正视' + ('（换色示意）' if face_colors is not None else '')),
                                  (view(p,(0,0,-1),(0,1,0),True),'打印态 · 仰视（深蓝为首层）')]):
        im.paste(img,(4+394*j,44))
        d.text((16+394*j,331),txt,fill='#45617c',font=font(17))
    im.save(PRE/f'{k}.png')
    return im

def verify(m,k):
    assert m.is_volume and m.is_watertight and m.is_winding_consistent, k
    assert (m.area_faces>1.e-11).all() and m.body_count==1, k
    assert len(m.split(only_watertight=False))==1,k
    assert np.isfinite(m.vertices).all(),k

def run():
    ap=argparse.ArgumentParser()
    ap.add_argument('--export',action='store_true')
    ap.add_argument('--modules',nargs='+',default=['rail','peg','desk','living','routing','studio','novosns','shorthook','clips'])
    a=ap.parse_args()
    OUT.mkdir(exist_ok=True)
    PRE.mkdir(exist_ok=True)
    data,images,files={},{},{}
    for name in a.modules:
        mod=__import__(name)
        for k,m in mod.build().items():
            rot=np.array(mod.ROT[k],float)
            assert np.allclose(rot@rot.T,np.eye(3)) and np.isclose(np.linalg.det(rot),1)
            verify(m,k)
            p=m.copy()
            p.vertices=m.vertices@rot.T
            delta=-p.bounds[0]
            p.apply_translation(delta)
            contact=p.area_faces[np.max(p.triangles[:,:,2],axis=1)<1e-5].sum()
            assert contact>1 and abs(p.bounds[0,2])<1e-6,k
            print(k, 'bounds',m.bounds.round(3).tolist(),'V',round(p.volume,2),'contact',round(contact,2),'triangles',len(p.faces),flush=True)
            data[k]=dict(name=TITLES[k],rot=rot.tolist(),delta=delta.tolist(),bounds=m.bounds.round(4).tolist(),
                         size=p.extents.round(3).tolist(),volume=round(p.volume,3),area0=round(contact,2),
                         faces=len(p.faces),notes=mod.NOTES[k],pegs=getattr(mod,'PEGS',{}).get(k,[]))
            if data[k]['pegs']:
                import peg
                throat = getattr(mod, 'THROAT', peg.THROAT)
                data[k]['throat'] = throat
                data[k]['notes'] += f"硬扣夹口 {throat:g} mm。"
                if k not in ('cliph', 'clipv'):
                    reach = -m.bounds[0, 2] - peg.BOARD_T + peg.GAP
                    data[k]['notes'] += f"贴板时背舌伸出 {reach:g} mm，板后另留活动余量。"
            if k in getattr(mod, 'PEG_Y', {}):
                offsets = mod.PEG_Y[k]
                assert len(offsets) == len(data[k]['pegs'])
                data[k]['pegY'] = offsets
            if not a.export:
                colors=mod.preview_colors(p) if hasattr(mod, 'preview_colors') else None
                images[k]=card(k,m,p,colors)
            else:
                assert (PRE/f'{k}.png').exists(), '先生成预览，核对后再导出'
                raw=p.export(file_type='stl')
                import io
                check=tm.load_mesh(io.BytesIO(raw),file_type='stl')
                verify(check,k)
                assert np.isclose(check.volume,m.volume,rtol=1e-5) and check.bounds[0,2]==0
                assert len(check.faces)==len(p.faces)
                files[k]=raw
                data[k]['sha256']=hashlib.sha256(raw).hexdigest()
    if a.export:
        assert data.keys()==TITLES.keys()
        for k,raw in files.items(): (OUT/(k+'.stl')).write_bytes(raw)
        (OUT/'manifest.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    else:
        page=Image.new('RGB',(1180,367*len(images)),'white')
        for i,img in enumerate(images.values()): page.paste(img,(0,i*367))
        page.save(PRE/('all.png' if len(images)==len(TITLES) else '_'.join(a.modules)+'.png'))

if __name__=='__main__': run()
