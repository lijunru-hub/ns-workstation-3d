// 使用状态的可视化。所有内容按毫米生成，完全独立于可打印网格和清单。
import * as T from 'three'
import {V,group,put,block,ball,cyl,display} from './furniture.js'
import {casing} from './paper.js'
import {pose} from './rules.js'
const ink='#243347',white='#faf8ed',metal='#aabcc8',orange='#f5a150'
const lineColors=['#216776','#e77b47','#4f6788','#357c75','#394456']
function wire(g,color,points,r=2,n=52){
  const curve=new T.CatmullRomCurve3(points.map(a=>V(...a)))
  return put(g,new T.TubeGeometry(curve,n,r,9,false),color,0,0,0)
}
function paper(g,pack){
  const [l,w,h]=pack||[180,112,74]
  const y=pack?casing.top-w/2-casing.extra+casing.floor:-52.8
  const z=pack?casing.gap+casing.edge+h/2:42.25
  const front=z+h/2,center=pack?y:-50
  block(g,'#f8ecd4',0,y,z,l,w,h,6)
  block(g,'#d0bc9c',0,center,front+.03,l*.61,12,1,1)
  ball(g,'#997d64',0,center,front+.5,l*.29,5,.6)
  // 抽出的薄纸有前后弯曲和不规则褶皱。
  const plane=new T.PlaneGeometry(1,1,50,28),p=plane.attributes.position
  for(let i=0;i<p.count;i++){
    const u=p.getX(i),v=p.getY(i)+.5
    p.setXYZ(i,(u*(79+30*v)+7*v*v)*l/180,center-1+(v*(54+6*Math.sin(u*13))+Math.sin(u*16)*1.9)*Math.min(w/110,1.2),
      front-.25+31*(1-Math.exp(-v*4))+v*(4*Math.sin(u*21)+2.3*Math.sin(u*45)))
  }
  plane.computeVertexNormals()
  put(g,plane,new T.MeshStandardMaterial({color:'#ffffff',side:T.DoubleSide,roughness:.95}),0,0,0)
}
function reel(g){
  const points=[[-47,-73,28],[-36,-52,27],[-32,-16,26]]
  for(let i=0;i<=144;i++){
    const a=Math.PI-i*Math.PI/16
    points.push([32.4*Math.cos(a),32.4*Math.sin(a),26+i*15.6/144])
  }
  points.push([33,-22,42],[44,-57,41],[43,-82,41])
  wire(g,ink,points,1.55,330)
  block(g,ink,43,-87,41,9,14,6,2);block(g,metal,43,-96,41,7,6,3,1)
  block(g,ink,-47,-77,28,10,14,6,2);block(g,metal,-47,-88,28,8,9,3,1)
}
function littlePlant(g,x,y,z){
  const pot=group(g,x,y,z)
  cyl(pot,'#f2c267',0,13,0,18,26,14);cyl(pot,'#624539',0,26,0,16,1)
  for(let i=0;i<13;i++){
    const t=group(pot,0,27+i*.45,0)
    t.rotation.y=i*2.399
    const leaf=ball(t,['#388566','#59ac7c','#88bd77'][i%3],9,5,0,13,4,6)
    leaf.rotation.z=.27+i*.074
  }
}
function clock(g){
  const p=group(g,-11,-5,45)
  block(p,ink,0,-26,0,36,6,20,2)
  for(const [z,r,h,c] of [[0,29,18,'#d1804a'],[9,26,2,white]]){
    cyl(p,c,0,0,z,r,h).rotation.x=Math.PI/2
  }
  for(let i=0;i<12;i++){
    const a=i*Math.PI/6
    block(p,ink,Math.sin(a)*21,Math.cos(a)*21,10.5,1.4,4,1).rotation.z=-a
  }
  for(const [a,h] of [[.91,13],[-.94,18]])block(p,ink,-Math.sin(a)*h/2,Math.cos(a)*h/2,11.5,2.1,h,1.7).rotation.z=a
  ball(p,orange,0,0,13,2.8,2.8,1)
}
function glasses(g){
  for(const d of [-1,1]){
    const f=put(g,new T.TorusGeometry(22,1.65,12,60),ink,d*33,-16,31)
    f.scale.x=1.19
    const glass=put(g,new T.CircleGeometry(21,48),new T.MeshStandardMaterial({color:'#7198b2',transparent:true,opacity:.2}),d*33,-16,31)
    glass.scale.x=1.19
    wire(g,ink,[[d*58,-10,31],[d*62,-7,28],[d*55,-2,19],[d*19,-4,18],[0,-4,18]],1.45)
  }
  wire(g,ink,[[-9,-9,31],[0,-6.5,31],[9,-9,31]],1.45)
}
export function loadProps(g,o){
  const t=o.type
  // 与 cad/clips.py 的圆座同轴。每段等于一个孔距，相邻同向夹的线段首尾相接。
  if(t==='cliph')cyl(g,ink,0,-9.3,3,2,40).rotation.z=Math.PI/2
  if(t==='clipv')cyl(g,white,4.9,0,3,2,40)
  if(t==='paper')paper(g,o.pack)
  if(t==='phone'){
    const device=group(g,0,-72,36)
    device.rotation.x=-Math.PI/18
    block(device,ink,0,77,5.5,78,154,11,5)
    display(device,0,77,11.1,72,146,true)
    block(device,'#152032',0,144,11.2,20,5,1,1)
    block(device,white,0,9,11.3,22,1.3,.6)
    wire(g,white,[[0,-72,42],[0,-96,45],[5,-128,47],[26,-151,42],[58,-158,30]],1.9)
    block(g,white,64,-158,30,15,7,9,2)
    block(g,metal,75,-158,30,8,5,7,1)
    block(g,white,0,-78,43,12,11,6,2)
  }
  if(t==='glasses')glasses(g)
  if(t==='bridge'){
    clock(g);littlePlant(g,62,-34,45)
    for(let i=0;i<3;i++)block(g,[ink,'#8bc4bb',orange][i],-71,-4+i*3,33,10,60+i*6,43,1.8).position.x+=i*11-10
  }
  if(t==='bits')for(let i=-1;i<=1;i++){
    const x=i*29
    cyl(g,metal,x,-34,25,2.9,65)
    cyl(g,ink,x,20,25,8,54)
    cyl(g,[orange,'#74c9c3','#dd8166'][i+1],x,20,25,8.4,38)
    cyl(g,ink,x,49,25,9,4)
  }
  if(t==='bin')for(let i=0;i<7;i++){
    const p=group(g,(i%4)*13-21,-68,17+Math.floor(i/4)*22)
    p.rotation.z=.09*Math.sin(i*4)
    const h=112+(i%3)*11
    cyl(p,[orange,'#4a9a95',ink,white][i%4],0,h/2,0,5,h)
    cyl(p,metal,0,h-5,0,5.2,5)
    cyl(p,ink,0,h+1,0,3.8,6)
  }
  if(t==='mail')for(let i=0;i<4;i++){
    const card=group(g,0,-44-i*5,11+i*4)
    block(card,[orange,ink,'#8fcab0',white][i],0,0,0,149,111,2,.8)
    for(let n=0;n<3;n++)block(card,'#a1b4ae',0,34-n*7,1.1,75-n*14,2,.2)
  }
  if(t==='reel')reel(g)
  if(t==='rack')for(let i=0;i<4;i++){
    const pcb=group(g,0,39,-44+i*22)
    block(pcb,['#257466','#326d94','#418b63','#275750'][i],0,0,0,94+i*7,71,1.6,.8)
    block(pcb,ink,-12,12,2,22,23,3)
    block(pcb,metal,22,28,3.8,15,13,7,1)
    for(let j=0;j<12;j++)block(pcb,'#cfac68',j*4-31,32,1.5,2.3,2.3,1)
  }
}

function tip(g,x,y,z,col,front=false){
  const a=group(g,x,y,z)
  if(front)a.rotation.x=Math.PI/2
  block(a,col,0,9,0,12,18,8,2)
  block(a,metal,0,22,0,9,9,4,1)
  block(a,ink,0,26.7,0,6,.35,1.8)
}
// 以分线梳坐标生成线束。只有桌面线座与分线梳同向、在前方而且基本对正时才做连线。
export function cablePreview(scene,s){
  const root=group(scene)
  const docks=new Set(s.items.filter(o=>o.type==='dock'))
  for(const o of s.items){
    if(!['comb','duct'].includes(o.type))continue
    const [x,y,z,a]=pose(s,o)
    const g=group(root,x,y,z);g.rotation.y=a
    if(o.type==='duct'){
      const face=o.wall,dir=face==='side'?-1:1
      const ends=[-1,1].filter(t=>!s.items.some(b=>b.type==='duct'&&b.wall===face&&Math.abs(b.u-o.u-t*dir*180)<.01))
      for(let i=0;i<3;i++){
        const d=8+i*9
        const line=[[-90,-36,d],[0,-36,d],[90,-36,d]]
        for(const end of ends){
          const clearance=end*dir<0?o.u:(face==='side'?s.desk.side:s.desk.width)-o.u
          if(clearance<165||s.items.some(b=>b.wall===face&&b.id!==o.id&&end*dir*(b.u-o.u)>0&&Math.abs(b.u-o.u)<255))continue
          const a=end*(127+i*7),depth=100+i*16
          const tail=[[end*113,-40,d],[a,-69,d],[a,-125,d],[a,-y+75,d],[a,-y+25,d+12],[a,-y+8,d+43],[a,-y+7,depth]]
          if(end===1)line.push(...tail)
          else line.unshift(...tail.reverse())
          block(g,ink,a,-y+7,depth+8,12,9,19,1.6)
          block(g,metal,a,-y+7,depth+21,11,5,7,.7)
        }
        wire(g,[ink,'#ed9a49','#439699'][i],line,2.9)
      }
      continue
    }
    const right=a!==0
    const ahead=p=>right?p.x-x:p.z-z,offset=p=>right?z-p.z:p.x-x
    const dest=[...docks].filter(p=>p.r===(right?1:0)&&ahead(p)>125&&ahead(p)<640&&Math.abs(offset(p))<100).sort((a,b)=>ahead(a)-ahead(b))[0]
    if(dest)docks.delete(dest)
    for(const [i,k] of [0,1,2,4,5].entries()){
      const col=lineColors[i],u=-50+20*k,d=18
      tip(g,u,-9,d,col)
      const points=[[u,-9,d],[u,-37,d]]
      if(dest){
        const dx=offset(dest)+24*(i-2)-4.5,end=ahead(dest),Y=-y+7
        const bend=Math.min(52,(end-50)/2)
        points.push([u,Y+bend+14,d],[u,Y+bend*.4,d+bend*.16],[u,Y+4,d+bend*.55],[u,Y,d+bend+6],
          [dx,Y,end-37],[dx,Y,end+22])
        tip(g,dx,Y,end+21,col,true)
      }else{
        const low=Math.min(y-12,112+i*14)
        points.push([u, -low*.7,d+5],[u+4,-low,d+11])
      }
      wire(g,col,points,[1.7,1.7,2,2.5,2.8][i])
    }
  }
  for(const p of docks){
    const g=group(root,p.x,0,p.z);g.rotation.y=p.r*Math.PI/2
    for(let i=0;i<5;i++){
      const x=24*(i-2)-4.5
      wire(g,lineColors[i],[[x-4,5,-54],[x,7,-25],[x,7,22]],1.9,12)
      tip(g,x,7,21,lineColors[i],true)
    }
  }
  return root
}
