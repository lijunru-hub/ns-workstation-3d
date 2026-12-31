// 单位 mm。原包平放量长、宽、高，挂起时把抽纸口转到正面，故宽是竖向，高是前后厚度。
// 板厚 5，扣颈 4.8 × 3.2，夹口 5.2，居中前后各留 0.10，横向孔距 40。
// 盒体侧壁 2.8、底厚 3.2、外圆角 7、底内圆角 1.2、外底倒角 0.8。
import patch from './pegPatch.json' with {type:'json'}
export const casing={wall:2.8,floor:3.2,radius:7,fillet:1.2,bevel:.8,edge:6,extra:9,top:10,
  gap:patch.gap,toe:patch.reach-patch.gap,pitch:40}
export const packFields=[['长',85,222],['宽',55,190],['高',25,125]]
export const examplePack=[150,90,65]
export function paperSpec(pack){
  if(!Array.isArray(pack)||pack.length!==3)throw Error('请填写抽纸包的长、宽、高')
  for(let i=0;i<3;i++){
    const [key,min,max]=packFields[i]
    if(!Number.isInteger(pack[i])||pack[i]<min||pack[i]>max)throw Error('纸包的'+key+'需在 '+min+'–'+max+' mm 之间，精确到 1 mm')
  }
  const [l,w,h]=pack,{edge,extra,gap,top,toe,pitch}=casing
  const width=l+2*edge,height=w+extra,depth=h+2*edge
  // 以整孔行距和横距确定挂点，避开外壳转角。整排对称分布，跨缝中心不设钩。
  const pegs=(l<100?[-1,1]:l<136?[-2,2]:l<212?[-3,-1,1,3]:[-5,-3,-1,1,3,5]).map(x=>x*pitch/2)
  return {pegs,throat:5+2*gap,rot:[[1,0,0],[0,0,-1],[0,1,0]],delta:[width/2,depth+gap,height-top],
    bounds:[[-width/2,top-height,-toe],[width/2,top,depth+gap]],size:[width,depth+patch.reach,height],
    notes:`适配纸包 ${pack.join(' × ')} mm。底面贴床，${pegs.length} 个背扣下局部支撑，抽纸口朝前，从上方补入。硬扣夹口 ${(5+2*gap).toFixed(1)} mm，贴板时背舌伸出 ${(patch.reach-5).toFixed(1)} mm，板后另留活动余量。`,
    desc:`纸包 ${pack.join(' × ')} mm · ${pegs.length} 钩。顶部放入，正面抽取。`}
}
