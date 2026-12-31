import * as T from 'three'
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js'
import {mesh} from './export.js'
import {catalog,dim,spec} from './rules.js'
import {badgeAccent,isBadgeFace} from './badge.js'

export const V=(x,y,z)=>new T.Vector3(x,y,z)
const cache=new Map(), materials=new Map()
export function group(parent,x=0,y=0,z=0){
  const g=new T.Group()
  parent?.add(g);g.position.set(x,y,z)
  return g
}
function material(c){
  if(Array.isArray(c))return c.map(material)
  if(c.isMaterial)return c
  if(!materials.has(c))materials.set(c,new T.MeshStandardMaterial({color:c,roughness:.88}))
  return materials.get(c)
}
export function put(g,geom,c,x,y,z){
  const m=new T.Mesh(geom,material(c))
  g.add(m);m.position.set(x,y,z);m.castShadow=m.receiveShadow=true
  return m
}
export function block(g,c,x,y,z,w,h,d,r=0){
  if(!r)return put(g,new T.BoxGeometry(w,h,d),c,x,y,z)
  // 从单位立方体沿法向扩展圆角。避免长条桌板的非均匀缩放改变平面法向。
  const geo=new RoundedBoxGeometry(1,1,1,3,.1)
  const {position:p,normal:n,uv}=geo.attributes
  const dims=[w,h,d],rad=Math.min(r,w/2,h/2,d/2)
  for(let i=0;i<p.count;i++){
    for(let j=0;j<3;j++)p.setComponent(i,j,Math.sign(p.getComponent(i,j))*(dims[j]/2-rad)+n.getComponent(i,j)*rad)
    const face=Math.floor(i/(p.count/6))
    if(face===2||face===3)uv.setXY(i,p.getX(i)/w+.5,p.getZ(i)/d+.5)
    else uv.setXY(i,face<2?p.getZ(i)/d+.5:p.getX(i)/w+.5,p.getY(i)/h+.5)
  }
  return put(g,geo,c,x,y,z)
}
export function cyl(g,c,x,y,z,r,h,b=r){
  return put(g,new T.CylinderGeometry(r,b,h,48),c,x,y,z)
}
export function ball(g,c,x,y,z,w,h,d){
  const m=put(g,new T.SphereGeometry(1,24,16),c,x,y,z)
  m.scale.set(w,h,d)
  return m
}
function noise(seed=251){
  return ()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
}
export function texture(key,w,h,draw){
  if(!cache.has(key)){
    const canvas=document.createElement('canvas')
    canvas.width=w;canvas.height=h
    draw(canvas.getContext('2d'),w,h)
    const t=new T.CanvasTexture(canvas)
    t.colorSpace=T.SRGBColorSpace;t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=8
    cache.set(key,t)
  }
  return cache.get(key)
}
// 细木纹沿主桌和侧桌各自的长边铺设。织物叠加两向纱线与微小色差。
function finish(wood){
  const key=wood?'oak':'cloth'
  return texture(key,1024,512,(c,w,h)=>{
    const pix=c.createImageData(w,h),rnd=noise()
    const layers=Float32Array.from({length:h},()=>rnd()*2-1)
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const i=(x+y*w)*4
      let v=(rnd()-.5)*(wood?10:14)
      if(wood){
        const u=y+2.8*Math.sin(x*.008+1.4*Math.sin(y*.025))+2.1*Math.sin(y*.073+x*.011)
        v+=4*layers[Math.floor(u+h)%h]+3*Math.sin(.39*u)+2.6*Math.sin(.105*u)
        v-=Math.pow(Math.abs(Math.sin(u*.085+.25*Math.cos(u*.15))),28)*6
        v+=1.5*Math.sin(y*3.14)
      }else v+=((x%2)+(y%2)-1)*6
      const base=wood?[226,193,151]:[244,244,244]
      for(let j=0;j<3;j++)pix.data[i+j]=base[j]+v
      pix.data[i+3]=255
    }
    c.putImageData(pix,0,0)
  })
}
export function shade(g,x,y,z,w,d,opacity=.22,wall=false){
  const map=texture('ao',256,256,(c,w,h)=>{
    c.filter='blur(20px)';c.fillStyle='#182535';c.fillRect(48,48,w-96,h-96)
  })
  const m=put(g,new T.PlaneGeometry(w*1.52,d*1.52),new T.MeshBasicMaterial({map,transparent:true,opacity,depthWrite:false}),x,y,z)
  m.castShadow=m.receiveShadow=false
  if(!wall)m.rotation.x=-Math.PI/2
  m.raycast=()=>{}
  return m
}
function seam(g,x,y,z,w,h,opacity,angle=0){
  const map=texture('edge',8,96,(c,w,h)=>{
    const f=c.createLinearGradient(0,0,0,h)
    f.addColorStop(0,'rgba(52,41,29,.9)');f.addColorStop(.3,'rgba(52,41,29,.26)');f.addColorStop(1,'rgba(52,41,29,0)')
    c.fillStyle=f;c.fillRect(0,0,w,h)
  })
  const m=put(g,new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map,transparent:true,opacity,depthWrite:false}),x,y,z)
  m.rotation.z=angle;m.castShadow=m.receiveShadow=false
  return m
}
export function furniture(scene,d){
  const g=group(scene),{width:W,side:S,depth:D,wing:L,height:H,rail:R}=d
  const pale='#f4f5f4',edge='#d3d8da',dark='#596371',metal='#e2e6e9'
  const wood=new T.MeshStandardMaterial({map:finish(true),roughness:.68})
  const cloth=c=>new T.MeshStandardMaterial({map:finish(false),color:c,roughness:.98})
  // 桌面两段拼合，转角的内侧保留倒圆边和线槽盖。
  const t=29
  block(g,wood,W/2,-t/2,D/2,W,t,D,3.5)
  const returnTop=group(g,L/2,-t/2,(D+S)/2)
  returnTop.rotation.y=Math.PI/2
  block(returnTop,wood,0,0,0,S-D-1,t,L,3.5)
  block(g,'#b4916d',L/2,-4,D,L-12,2,6)
  function panel(span,side){
    const p=group(g)
    if(side){p.position.z=span;p.rotation.y=Math.PI/2}
    const center=span/2,split=R*.35
    block(p,edge,center,(R-350)/2,-17,span,R+316,30,2)
    block(p,cloth('#a0c0a4'),center,(split-16)/2,-7,span-24,split+16,14,2)
    block(p,cloth('#c8c5c0'),center,(R+split-16)/2,-7,span-24,R-split-16,14,2)
    block(p,metal,center,split,-4,span,8,12,1.2)
    const end=side?9:span-9
    block(p,metal,end,(R-335)/2,-15,19,R+335,36,2.5)
    // 槽口留负空间，背柱止于面料平面。钩接触面距顶边 2 mm。
    block(p,'#535f69',center,R-5,-19.3,span,24,26)
    block(p,metal,center,R-9,-1.4,span,14,2.8,.75)
    block(p,metal,center,R+12,-16,span,12,31,2)
    block(p,'#939fa9',center,R+18,-15,span-14,1,4)
    block(p,'#fcfcfc',center,R+6,-1.9,span,1.4,3,.5)
    block(p,'#9ba6ac',center,R-17,-2,span,2,4)
    seam(p,center,R-33,.4,span-23,35,.105)
    seam(p,center,14,.4,span-23,28,.19,Math.PI)
    const shadow=seam(p,center,.48,20,span-22,39,.27)
    shadow.rotation.x=-Math.PI/2
    return p
  }
  panel(W,false);panel(S,true)
  block(g,'#cdd3d8',-8,(R-324)/2,-8,39,R+352,39,3.5)
  // 转角的嵌入走线盖和两端黑色刷口
  const hatch=group(g,125,.8,D*.51)
  const hw=Math.min(395,D*.63)
  block(hatch,'#6c7579',0,.3,0,116,1.9,hw,1)
  block(hatch,'#dde0e0',0,1,0,111,2,hw-5,1)
  block(hatch,'#52585b',0,2,0,91,1,hw-13)
  block(hatch,'#c6cdd0',0,2.8,0,98,2,hw-46,.9)
  block(hatch,'#f7f7f5',-40,4,0,1.7,.8,hw-50)
  for(const dir of [-1,1])block(hatch,'#454b53',4,3,dir*(hw/2-15),72,1,12)
  // 侧挡板、桌下横梁、调平垫脚
  block(g,'#c8cfd2',W/2,-56,D*.39,W-80,46,52,3)
  block(g,'#c0c9cc',L*.41,-51,(D+S)/2,58,41,S-D-69,3)
  const right=W-47
  block(g,pale,right,-(H+t-22)/2,D/2,30,H-t-22,D-65,4)
  block(g,'#dee2e5',47,-(H+t-22)/2,85,35,H-t-22,125,4)
  for(const z of [68,D-68])cyl(g,dark,right,-H+11,z,14,22)
  cyl(g,dark,47,-H+11,70,14,22)
  block(g,'#dfe3e5',(W+L)/2,-191,48,W-L-90,278,22,4)
  // 视频左侧白色双抽屉，面向座位。把手做成嵌入式深槽。
  const cabinet=group(g,L-38,0,S-245)
  cabinet.rotation.y=Math.PI/2
  const cw=408,cd=L-72,ch=H-67
  block(cabinet,'#e5e9ec',0,-t-ch/2,-cd/2,cw,ch,cd,4)
  block(cabinet,'#80878c',0,-t-ch/2,-7,cw-11,ch-8,16,2)
  for(const i of [0,1]){
    const top=-t-4-i*(ch-8)/2, dh=(ch-8)/2-4
    block(cabinet,pale,0,top-dh/2,8,cw-10,dh,18,3)
    block(cabinet,'#596065',0,top-31,17,124,23,4,2)
    block(cabinet,'#323a42',0,top-33,19,114,13,2,1)
    block(cabinet,'#9ca4ac',0,top-23,20,122,4,5,1)
    if(!i)cyl(cabinet,'#889198',cw/2-35,top-30,18,8,5).rotation.x=Math.PI/2
  }
  block(cabinet,'#abb3b7',0,-H+19,-cd/2,cw-32,38,cd-29,3)
  seam(cabinet,0,-t-19,18,cw-11,40,.22)
  shade(g,W*.53,-H+.05,D*.51,W*1.28,D*1.4,.095)
  shade(g,L*.5,-H+.08,S*.65,L*1.46,S*.98,.098)
  shade(g,right-15,-H+.14,D*.53,215,D*1.13,.17)
  shade(g,L*.5,-H+.2,S-244,L*1.25,523,.24)
  shade(g,L*.51,-H+.3,S-239,L-35,388,.25)
  shade(g,50,-H+.5,75,119,230,.26)
  const floor=put(g,new T.PlaneGeometry(10000,10000),new T.ShadowMaterial({opacity:.035}),W/2,-H,S/2)
  floor.rotation.x=-Math.PI/2;floor.castShadow=false
  return g
}
function printed(o){
  const {type,pack}=o
  if(!pack&&cache.has(type))return cache.get(type)
  const {positions,indices}=mesh(type,pack),{rot:r,delta:t}=spec(o)
  const v=new Float32Array(positions.length)
  for(let i=0;i<v.length;i+=3)for(let j=0;j<3;j++)
    v[i+j]=r[0][j]*(positions[i]-t[0])+r[1][j]*(positions[i+1]-t[1])+r[2][j]*(positions[i+2]-t[2])
  const geom=new T.BufferGeometry()
  geom.setAttribute('position',new T.BufferAttribute(v,3))
  if(type==='novosns'){
    // 在原始打印坐标按 3MF 的分界分组。不同颜色的铭牌共用这份几何。
    const face=[],body=[]
    for(let i=0;i<indices.length;i+=3){
      const a=indices[i],b=indices[i+1],c=indices[i+2]
      const low=Math.min(positions[3*a+2],positions[3*b+2],positions[3*c+2])
      const group=isBadgeFace(low)?face:body
      group.push(a,b,c)
    }
    geom.setIndex(face.concat(body))
    geom.addGroup(0,face.length,0)
    geom.addGroup(face.length,body.length,1)
  }else geom.setIndex(indices)
  const flat=geom.toNonIndexed()
  flat.computeVertexNormals()
  if(!pack){flat.userData.shared=true;cache.set(type,flat)}
  return flat
}
export function model(o,loaded=true){
  const g=group(),type=o.type,c=o.color,[w,h,d]=dim(o)
  const black='#2b333a',silver='#c2ccd3',glass='#233241',paper='#fffaf1'
  if(catalog[type].kind!=='prop'){
    put(g,printed(o),type==='novosns'&&loaded?[c,badgeAccent(c)]:c,0,0,0)
  }else if(type.startsWith('screen')){
    const post=h-(h-96)*.5
    block(g,c,0,7,0,237,14,d,6)
    block(g,c,0,post/2,-55,47,post,40,7)
    block(g,c,0,post,-15,w,h-96,47,8)
    block(g,glass,0,post+4,9,w-15,h-118,3,1)
    if(loaded)display(g,0,post+4,10.6,w-17,h-120,o.portrait)
    block(g,'#abbac2',0,post-(h-96)/2+7,10,28,3,2)
  }else if(type==='laptop'){
    block(g,c,0,7,4,330,14,246,6)
    block(g,'#515865',0,14,-21,295,2,119,1)
    block(g,'#8d969d',0,14.1,73,112,1,57)
    const screen=group(g,0,115,-108);screen.rotation.x=-.137
    block(screen,c,0,0,0,330,214,8,4)
    block(screen,glass,0,0,4,317,200,2,1)
    if(loaded)display(screen,0,0,5.2,315,198,false,true)
    if(loaded)for(let i=0;i<5;i++)for(let j=0;j<14;j++)block(g,'#222c39',j*20.2-131,15.4,i*22-65,18.6,1,19)
  }else if(type==='plant'){
    cyl(g,c,0,48,0,63,96,48);cyl(g,c,0,87,0,65,14,65);cyl(g,'#634934',0,96,0,56,3)
    cyl(g,'#64754b',0,153,0,5,124)
    const rand=noise(399)
    for(let i=0;i<21;i++){
      const f=group(g,0,128+i*4,0);f.rotation.y=2.4*i
      const m=ball(f,['#5f914b','#41764a','#80a952','#3e764c'][i%4],34,12,0,52,9,19+rand()*6)
      m.rotation.z=.12+rand()*.66
    }
  }else if(type==='files'){
    for(let j=0;j<3;j++){
      block(g,c,0,6+j*74,0,w,11,d,4)
      block(g,paper,0,21+j*74,-9,w-34,23,d-46,2)
      block(g,['#b7bccc','#cca46f','#7591b4'][j],0,33+j*74,-9,w-32,3,d-44)
    }
    for(const x of [-1,1])block(g,c,x*123,110,-18,10,220,263,4)
    block(g,c,0,110,-150,w,220,9,3)
  }else if(type==='keys'){
    block(g,c,0,8,0,w,16,d,7)
    for(let i=0;i<5;i++)for(let j=0;j<15;j++){
      if(i===4&&j>3&&j<10)continue
      const space=i===4&&j===3
      block(g,loaded?(space||j===0&&i===0||j===13&&i===2?'#ec8460':i===0||j===0||j>12?'#71aaa8':'#e9e9df'):space?silver:'#68717b',(j-7+(space?3:0))*23,18,(i-2)*25,space?158:20,10,21,2)
    }
  }else if(type==='mouse'){
    ball(g,c,0,18,0,34,18,55);block(g,black,0,35,-22,6,6,19,2)
  }else if(type==='cup'){
    cyl(g,c,0,108,0,46,216,38);cyl(g,'#476790',0,223,0,49,19)
    cyl(g,'#e78c5c',0,235,0,12,14)
  }else if(type==='tissue'){
    block(g,c,0,37,0,180,74,112,12)
    block(g,'#586979',0,74,0,118,3,25,1)
    block(g,paper,0,93,0,93,41,7,3).rotation.z=.05
  }else{
    block(g,c,0,16,0,w,32,60,9)
    for(let i=-2;i<=2;i++)for(let j=-1;j<=1;j++)block(g,black,i*50+j*9,32,j===0?-6:6,4,2,9,.8)
  }
  return g
}
// 屏幕上的山景用矢量曲线分层绘制，不依赖外部壁纸。
export function display(g,x,y,z,w,h,vertical=false,warm=false){
  const map=texture('ridge'+vertical+warm,vertical?576:1024,vertical?1024:576,(c,W,H)=>{
    const sky=c.createLinearGradient(0,0,0,H)
    sky.addColorStop(0,warm?'#8175a7':'#4daeb5')
    sky.addColorStop(.59,warm?'#ffae75':'#ffe6b4')
    c.fillStyle=sky;c.fillRect(0,0,W,H)
    c.fillStyle='#fff5c9';c.beginPath();c.arc(W*(vertical?.38:.69),H*.33,Math.min(W,H)*.117,0,Math.PI*2);c.fill()
    const colors=warm?['#d5735c','#a05865','#594876','#323555','#17263d']:['#85c3b7','#54a5a1','#2a7981','#1d526b','#132e4d']
    colors.forEach((col,i)=>{
      c.fillStyle=col;c.beginPath();c.moveTo(0,H)
      for(let x=0;x<=W;x+=2){
        const f=x/W
        c.lineTo(x,H*(.46+i*.114+.092*Math.sin(f*6+i*1.9)+.035*Math.sin(f*13-i*.6)+.007*Math.cos(f*44+i*3)))
      }
      c.lineTo(W,H);c.fill()
    })
    c.strokeStyle='#305362';c.lineWidth=2
    for(let j=0;j<4;j++){
      const x=.23*W+j*24,y=H*.26-9*Math.sin(j*2)
      c.beginPath();c.moveTo(x-7,y-4);c.quadraticCurveTo(x-3,y-5,x,y);c.quadraticCurveTo(x+3,y-5,x+7,y-4);c.stroke()
    }
  })
  const face=put(g,new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map}),x,y,z)
  face.castShadow=false
}
export function clean(g){
  g.removeFromParent()
  const shared=new Set(materials.values())
  g.traverse(m=>{
    if(m.geometry&&!m.geometry.userData.shared)m.geometry.dispose()
    if(m.material)for(const mat of Array.isArray(m.material)?m.material:[m.material])
      if(!shared.has(mat))mat.dispose()
  })
}
