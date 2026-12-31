// Novosns 双扣铭牌，单位 mm。STL 为 118 × 36 × 11.8，面板厚 3.6，字深 0.8，
// 槽底至浅窝最薄 2.2，无通孔，背扣距 80。字面贴床。这里只按已有边分色，不改外形。
import {ShapeUtils,Vector2} from 'three'

export const BADGE_DEPTH=0.8
const eps=1e-5, ivory='#FFF2D8'
export const badgeAccent=color=>color.toUpperCase()===ivory?'#268E94':ivory
export const isBadgeFace=minZ=>minZ<BADGE_DEPTH-eps

// 共用的分色面须以相反绕向各封一次。原字槽底保留在背件，槽内不填料。
export function badgeMeshes({positions:v,indices:f}){
  const front=[],back=[],next=new Map()
  const z=i=>v[3*i+2],onCut=i=>Math.abs(z(i)-BADGE_DEPTH)<eps
  for(let i=0;i<f.length;i+=3){
    const a=f[i],b=f[i+1],c=f[i+2]
    if(!isBadgeFace(Math.min(z(a),z(b),z(c)))){
      back.push(a,b,c)
      continue
    }
    if(Math.max(z(a),z(b),z(c))>BADGE_DEPTH+eps)throw Error('铭牌三角面跨过分色高度')
    front.push(a,b,c)
    for(const [u,w] of [[a,b],[b,c],[c,a]])if(onCut(u)&&onCut(w)){
      if(next.has(u))throw Error('铭牌分色边有分叉')
      next.set(u,w)
    }
  }
  // 沿牌面侧壁的有向边走环，顺时针是外边界或字母 o 内岛，逆时针是凹字。
  const outer=[],holes=[]
  while(next.size){
    const start=next.keys().next().value,ring=[]
    let i=start
    do{
      if(!next.has(i))throw Error('铭牌分色边未闭合')
      ring.push(Object.assign(new Vector2(v[3*i],v[3*i+1]),{id:i}))
      const end=next.get(i)
      next.delete(i)
      i=end
    }while(i!==start)
    if(ShapeUtils.isClockWise(ring))outer.push(ring)
    else holes.push(ring)
  }
  if(!outer.length||!holes.length)throw Error('找不到铭牌字槽轮廓')
  outer.sort((a,b)=>ShapeUtils.area(a)-ShapeUtils.area(b))
  for(const rim of outer){
    const cuts=rim===outer[0]?holes:[],points=[rim,...cuts].flat()
    for(const [a,b,c] of ShapeUtils.triangulateShape(rim,cuts)){
      front.push(points[a].id,points[b].id,points[c].id)
      back.push(points[a].id,points[c].id,points[b].id)
    }
  }
  // 只写入各自实际使用的顶点，保留 STL 原精度和共同的打印坐标系。
  return [front,back].map(faces=>{
    const positions=[],ids=new Map()
    const indices=faces.map(i=>{
      if(!ids.has(i)){
        ids.set(i,positions.length/3)
        positions.push(v[3*i],v[3*i+1],z(i))
      }
      return ids.get(i)
    })
    return {positions,indices}
  })
}
