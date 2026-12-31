// 即时参数化建模。所有尺寸单位 mm，关键尺寸与挂点规则在 paper.js。
// 打印坐标 X 向右、Y 朝板、Z 向上。根部四角、上缘和所有孔边共用顶点，
// 各平面与等截面圆弧直接缝合成一个壳，盒体按纸包重建，挂钩不做缩放。
import {ShapeUtils,Vector2} from 'three'
import patch from './pegPatch.json' with {type:'json'}
import {casing,paperSpec} from './paper.js'

const N=16,quarter=Math.PI/2
const ventWidth=10,ventStep=20,ventTop=25,ventBase=11,fingerWidth=18
const arc=(x,y,r,a,b,n=N)=>Array.from({length:n+1},(_,i)=>{
  const t=(a+(b-a)*i/n)*quarter
  return [x+r*Math.cos(t),y+r*Math.sin(t)]
})
function oval(x,y,w,h){
  const r=Math.min(w,h)/2,dx=w/2-r,dy=h/2-r
  return dx?[...arc(x+dx,y,r,-1,1,2*N),...arc(x-dx,y,r,1,3,2*N)]:
    [...arc(x,y+dy,r,0,2,2*N),...arc(x,y-dy,r,2,4,2*N)]
}
export function paperMesh(pack){
  const {pegs,delta:[half,,anchor],size:[w,,h]}=paperSpec(pack)
  const {wall,floor,radius:R,fillet,bevel,edge}=casing
  const d=pack[2]+edge*2,X=half-R
  const positions=[],indices=[],lookup=new Map()
  function vertex(x,y,z){
    const p=[x+half,y,z].map(v=>Math.fround(Math.round(v*1e6)/1e6))
    const key=p.join('|')
    if(!lookup.has(key)){lookup.set(key,positions.length/3);positions.push(...p)}
    return lookup.get(key)
  }
  function quad(a,b,c,d,rev=false){
    if(rev)indices.push(a,c,b,a,d,c)
    else indices.push(a,b,c,a,c,d)
  }
  // 将任意带孔平面三角化，控制外法线。轮廓不含重复的闭合点。
  function flat(rim,holes,map,rev=false){
    const vec=points=>points.map(([x,y])=>new Vector2(x,y))
    const pts=[rim,...holes].flat(),ids=pts.map(map)
    const faces=ShapeUtils.triangulateShape(vec(rim),holes.map(vec))
    for(const [i,j,k] of faces){
      const [x,y]=pts[i],[u,v]=pts[j],[a,b]=pts[k]
      const area=(u-x)*(b-y)-(a-x)*(v-y)
      if(Math.abs(area)<1e-10)continue
      if((area>0)===rev)indices.push(ids[i],ids[k],ids[j])
      else indices.push(ids[i],ids[j],ids[k])
    }
  }
  const xy=z=>([x,y])=>vertex(x,y,z)
  const xz=y=>([x,z])=>vertex(x,y,z)
  const loft=(points,left,right,rev=false,open=false)=>{
    for(let i=0;i<points.length-Number(open);i++){
      const a=points[i],b=points[(i+1)%points.length]
      quad(left(a),left(b),right(b),right(a),rev)
    }
  }
  const ring=t=>[
    ...arc(X,R,R-t,-1,0),...arc(X,d-R,R-t,0,1),
    ...arc(-X,d-R,R-t,1,2),...arc(-X,R,R-t,2,3)
  ]
  const sides=(t,z)=>ring(t).map(xy(z))
  const front=4*(N+1)-1,back=2*(N+1)-1
  function band(a,b,rev=false,skip=[]){
    for(let i=0;i<a.length;i++)if(!skip.includes(i)){
      const j=(i+1)%a.length
      quad(a[i],a[j],b[j],b[i],rev)
    }
  }
  // 两个底部抬升口，短边间距和外缘均留实料。外沿 45° 倒角，内侧 R1.2。
  const fingers=[-1,1].map(s=>oval(s*w/4,d/2,Math.min(w*.33,64),Math.min(fingerWidth,d-24)))
  flat(ring(bevel),fingers,xy(0),true)
  flat(ring(wall+fillet),fingers,xy(floor))
  for(const hole of fingers)loft(hole,xy(0),xy(floor),true)
  band(sides(bevel,0),sides(0,bevel))
  let inner=sides(wall+fillet,floor)
  for(let i=1;i<=N;i++){
    const t=quarter*i/N
    const next=sides(wall+fillet*(1-Math.sin(t)),floor+fillet*(1-Math.cos(t)))
    band(inner,next,true)
    inner=next
  }
  const top=sides(0,h),lip=sides(wall,h)
  band(sides(0,bevel),top,false,[front,back])
  band(inner,lip,true,[front,back])
  band(top,lip,false,[front])
  // 正面 U 形取纸口，左右肩部与底弧按纸包宽度和高度重算。
  const a=w*.35, b=h*.25, r=Math.min(28,a*.59,h*.25), s=Math.min(11,w*.058)
  const cut=[...arc(-a-s,h-s,s,1,0),...arc(-a+r,b+r,r,2,3),
    ...arc(a-r,b+r,r,3,4),...arc(a+s,h-s,s,2,1)]
  const face=z=>[[-X,z],[X,z],[X,h],...cut.slice().reverse(),[-X,h]]
  flat(face(bevel),[],xz(0))
  flat(face(floor+fillet),[],xz(wall),true)
  loft([[-X,h],...cut,[X,h]],xz(0),xz(wall),false,true)
  // 背部通风孔仅占下半部分，留出挂钩整排上梁。孔长与纸包竖高联动。
  const rect=(x1,x2,z1,z2)=>[[x1,z1],[x2,z1],[x2,z2],[x1,z2]]
  const count=1+Math.floor((2*X-ventWidth-10)/ventStep)
  const vents=Array.from({length:count},(_,i)=>oval((i-(count-1)/2)*ventStep,
    (h-ventTop+ventBase)/2,ventWidth,h-ventTop-ventBase))
  // 每个扣根的浅槽口 9.5 × 7.9。最窄的六扣盒，最外扣中心距外圆弧起点仅 5。
  const roots=pegs.map(x=>rect(x-4.875,x+4.875,anchor-8,anchor+1))
  // 在整排根部外留矩形分区。逐段铺面，防止共线的孔边被三角化器合并。
  const strip=rect(pegs[0]-4.95,pegs.at(-1)+4.95,anchor-9,anchor+2)
  flat(rect(-X,X,bevel,h),[strip,...vents],xz(d),true)
  const low=roots.flatMap(t=>[t[0],t[1]])
  const high=roots.flatMap(t=>[t[3],t[2]])
  const [A,B,C,D]=strip.map(xz(d)),lo=low.map(xz(d)),hi=high.map(xz(d))
  for(let i=0;i<lo.length-1;i++){
    indices.push(A,lo[i],lo[i+1],D,hi[i+1],hi[i])
    if(i%2)quad(lo[i],lo[i+1],hi[i+1],hi[i],true)
  }
  indices.push(A,lo.at(-1),B,D,C,hi.at(-1))
  quad(A,lo[0],hi[0],D,true)
  quad(lo.at(-1),B,C,hi.at(-1),true)
  flat(rect(-X,X,floor+fillet,h),vents,xz(d-wall))
  for(const hole of vents)loft(hole,xz(d-wall),xz(d))
  // 每个窗口单独接入 cad/peg_patch.py 提取的扣根浅槽边界，槽内顶点保留负 Y。
  for(const [i,pin] of pegs.entries()){
    const rim=patch.rim.map(j=>[patch.v[j][0]+pin,patch.v[j][2]+anchor])
    flat(roots[i],[rim],xz(d),true)
    const ids=patch.v.map(([x,y,z])=>vertex(x+pin,d+y,z+anchor))
    for(const [a,b,c] of patch.f)indices.push(ids[a],ids[b],ids[c])
  }
  return {positions,indices}
}
