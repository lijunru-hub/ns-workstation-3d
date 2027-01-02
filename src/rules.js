import manifest from '../models/manifest.json' with {type:'json'}
import {paperSpec} from './paper.js'
// 桌面为 Y=0，X 沿主桌，Z 沿左翼。u 从内转角起量，板内坐标从上边中点量。
export const defaults={width:1600,side:1600,depth:600,wing:510,height:740,rail:440}
export const fields=[
  ['width','主桌长度',1100,2600],['depth','主桌深度',480,950],
  ['side','侧桌总长',1100,2600],['wing','侧桌深度',420,900],
  ['rail','滑槽离桌',270,700],['height','桌面高度',610,950]
]
const clipGuide='单孔，适合一根外径 ≤ 4.5 mm 的线。先从夹背放入线身，再从板正面推入整孔，下放 7.2 mm。5.1 mm 夹口居中时伸出板后 2.05 mm，贴板时最深 2.1 mm，建议留足 3 mm。'
const definitions={
 board:['rail','#6488dc','双面直孔 5.32 × 15.32 mm，边缘半孔不可挂。四根 Ø8 mm 圆背柱，柱心为 Ø3 mm 圆通孔。整板需 240 × 240 mm 可用打印面积。两块靠齐后自动配背柱连接片。'],
 cable:['rail','#edab41','让多条 HDMI 线沿隔断分开走，接头从开口一侧放入。'],
 loop:['rail','#7193ac','挂耳机或盘绕好的长线，给转角的笔记本留出空间。'],
 join:['join','#8996aa','每道板缝自动附 1 件。带纵向防滑筋，大孔口朝板背。先套入相邻两块板的下背柱，再一起挂上滑槽。'],
 paper:['peg','#e58a59','原版适用 180 × 112 × 74 mm 纸包。可按实测尺寸定制盒身和挂钩。'],
 bridge:['peg','#688b90','四钩托架，连续两板间可居中跨缝，展示轻小物品。'],
 phone:['peg','#7197ca','底部穿线的斜靠支架。使用前确认手机含壳厚度。'],
 glasses:['peg','#d4a268','折叠眼镜后，鼻梁放在中央，镜腿收在后侧。'],
 bits:['peg','#73a797','圆孔和长孔分放小螺丝刀与镊子，尖端朝下放置。'],
 mail:['peg','#c38170','斜开口收纳便签、工卡和横放的 A6 卡片。'],
 duct:['rail','#7898ae','沿轨道首尾相接，线身从上方放入。每段 180 mm，可分段绕开轨道上的挂件。'],
 cliph:['peg','#f4f1e8',clipGuide],
 clipv:['peg','#374253',clipGuide],
 comb:['peg','#df865c','六路停放线头。开口从左到右为 4、4、5、5、7、8 mm，插头留在上方。'],
 reel:['peg','#5c9e98','直径 60 mm 的绕线芯，收纳充电线或耳机线余量。两端自然引出。'],
 dock:['desk','#7283a3','桌边停放五个线头，适配不同粗细。建议用可移除双面胶固定底面。'],
 bin:['peg','#69ac93','双孔安装，竖放笔、镊子和短转接线。'],
 shelf:['peg','#df9177','双孔安装，放转接头、便签和常用小件。'],
 hook:['peg','#e5ac51','单孔安装，用于短线、工牌等轻小物件。'],
 shorthook:['peg','#ed8b36','前伸 30 mm，净开口 20 mm。上钩和下定位销对准同列相距 40 mm 的两个整孔，抬高 7.2 mm 插入后下放。'],
 novosns:['peg','#268e94','双扣孔距 80 mm，同排隔一孔安装。双色 3MF 请在 Bambu Studio 中打开为项目。关闭演示物可预览单色。'],
 rack:['desk','#769bca','小板断电后装入防静电袋，再分格竖放。'],
 tray:['desk','#8abda9','分开放螺丝、存储卡和常用零件。'],
 stand:['desk','#8695b6','适用 20 mm 厚的闭合电脑，薄机需加垫或改槽宽。']
}
export const catalog={}
for(const [key,[kind,color,desc]] of Object.entries(definitions)) catalog[key]={...manifest[key],kind,color,desc}
const props={
 screen27:['27″ 显示器',610,465,204,'#394251'],
 screen24:['24″ 显示器',544,438,192,'#485364'],
 laptop:['笔记本电脑',330,222,258,'#a3adb9'],
 plant:['小绿植',183,259,183,'#f4efe6'],
 files:['文件架',256,220,310,'#798aa8'],
 keys:['键盘',360,23,139,'#414751'],
 mouse:['鼠标',69,39,112,'#626877'],
 cup:['随行杯',112,242,100,'#e8ae45'],
 tissue:['桌面抽纸盒',180,115,112,'#9cc0d5'],
 power:['插线板',278,36,60,'#efefea']
}
for(const [key,[name,w,h,d,color]] of Object.entries(props)) catalog[key]={name,kind:'prop',color,bounds:[[-w/2,0,-d/2],[w/2,h,d/2]],desc:'办公摆件仅用于预览和保存布局，不计入打印清单。'}
export const types={rail:'滑槽安装',peg:'洞洞板配件',desk:'桌面收纳',prop:'办公摆件',join:'自动配件'}
// 没有 pack 的旧布局始终使用原 STL。定制尺寸仅属于对应实例，不能改写公共目录。
export function spec(o){
  const base=catalog[o.type]
  return o.type==='paper'&&o.pack!==undefined?{...base,...paperSpec(o.pack)}:base
}
export const kind=o=>catalog[o.type].kind
export const isDesk=o=>['prop','desk'].includes(kind(o))
export const byId=(s,id)=>s.items.find(o=>o.id===id)
export const clone=s=>JSON.parse(JSON.stringify(s))
export const fresh=()=>({version:1,desk:{...defaults},items:[]})
let serial=0
export function item(type,opts={}){
  return {id:'i'+Date.now().toString(36)+(++serial).toString(36),type,color:catalog[type].color,tint:false,r:0,...opts}
}
function dimensions(o,[a,b]){
  const [w,h,d]=b.map((n,i)=>n-a[i])
  if(o.portrait)return [h-96,w+96,d]
  return [w,h,d]
}
export const dim=o=>dimensions(o,spec(o).bounds)
export const railLength=(s,wall)=>wall==='side'?s.desk.side:s.desk.width
export function pose(s,o){
  if(isDesk(o)) return [o.x,0,o.z,o.r*Math.PI/2]
  const parent=kind(o)==='peg'?byId(s,o.parent):o
  const dx=o.hx||0, y=s.desk.rail+(o.hy||0)
  return parent.wall==='side'?[11.5,y,parent.u-dx,Math.PI/2]:[parent.u+dx,y,11.5,0]
}
export function box(s,o){
  const {bounds,throat}=spec(o),[x,y,z,a]=pose(s,o),[w,h,d]=dimensions(o,bounds)
  let [l,b,f]=bounds[0]
  if(isDesk(o)){
    const [u,v]=o.r%2?[d/2,w/2]:[w/2,d/2]
    return [x-u,0,z-v,x+u,h,z+v]
  }
  if(kind(o)==='peg')f=(throat-5)/2 // 止挡距板面，按各款夹口和 5 mm 板厚计算
  const t=bounds[1][2]
  return a?[x+f,y+b,z-l-w,x+t,y+b+h,z-l]:[x+l,y+b,z+f,x+l+w,y+b+h,z+t]
}
const overlap=(a,b)=>[0,1,2].every(i=>a[i+3]>b[i]+.01 && b[i+3]>a[i]+.01)
export const within=(a,b,c)=>a>=b&&a<=c
export const clamp=(n,l,h)=>Math.max(l,Math.min(n,h))
// 同列的上钩与下定位销不能跨缝。旧型号各钩同高，pegY 缺省为 0。
export function canSpan(o){
  const {pegs}=spec(o)
  return pegs.some(x=>x!==pegs[0])
}
// 所有挂钩以板顶为高度基准。相邻板偏移 ±240，半孔 (±120) 永远不进入候选表。
const slotCache=new Map()
export function slots(type,shift=0){
  const o=typeof type==='string'?{type}:type
  const {pegs,pegY,bounds:[a,b]}=spec(o)
  const key=o.type+'/'+shift+(o.pack===undefined?'':'/'+o.pack.join('x'))
  if(slotCache.has(key))return slotCache.get(key)
  const out=[]
  const limit=shift?120:100
  for(let j=1;j<=11;j++)for(let i=-limit;i<=limit;i+=20){
    if(-20*j+a[1]<-240||-20*j+b[1]>0)continue
    if(i+a[0]<Math.min(0,shift)-120||i+b[0]>Math.max(0,shift)+120)continue
    let here=0,across=0
    for(let n=0;n<pegs.length;n++){
      const x=i+pegs[n], row=j-(pegY?.[n]??0)/20
      if(!Number.isInteger(row)||row<1||row>11||(x+(row%2?0:20))%40!==0)continue
      if(Math.abs(x)<=100)here++
      else if(shift&&Math.abs(x-shift)<=100)across++
    }
    if(here&&here+across===pegs.length&&(!shift||across))out.push({hx:i,hy:-20*j})
  }
  if(slotCache.size>=256)slotCache.delete(slotCache.keys().next().value)
  slotCache.set(key,out)
  return out
}
const sign=p=>p.wall==='side'?-1:1
export function neighbor(s,p,offset){
  return s.items.find(q=>q.type==='board'&&q.wall===p.wall&&Math.abs((q.u-p.u)*sign(p)-offset)<.001)
}
export function mountedOn(o,id){return o.parent===id||o.peer===id}
export function joinedGroup(s,id){
  const ids=new Set([id]),links=s.items.filter(o=>o.peer)
  for(const k of ids)for(const o of links)if(mountedOn(o,k)){ids.add(o.parent);ids.add(o.peer)}
  return ids
}
// 保持同一面上的相对排列。主桌换到左翼时，沿轨道的坐标方向反转。
export function placedState(s,o){
  const prev=byId(s,o.id)
  if(!prev)return {...s,items:[...s.items,o]}
  const ids=o.type==='board'?joinedGroup(s,o.id):null
  return {...s,items:s.items.map(p=>{
    if(p.id===o.id)return o
    if(ids?.has(p.id))return {...p,wall:o.wall,u:o.u+(p.u-prev.u)*sign(prev)*sign(o)}
    return p
  })}
}
export function supports(s,o){
  if(kind(o)!=='peg')return []
  const base=byId(s,o.parent),other=byId(s,o.peer)
  if(!base)return []
  const shift=other?(other.u-base.u)*sign(base):0
  const {pegs,pegY}=spec(o)
  return pegs.map((pin,n)=>{
    const x=o.hx+pin
    return {board:Math.abs(x)>100?o.peer:o.parent,hx:Math.abs(x)>100?x-shift:x,hy:o.hy+(pegY?.[n]??0)}
  })
}
export function joins(s){
  const b=s.items.filter(o=>o.type==='board')
  return b.flatMap(p=>b.filter(q=>p.wall===q.wall&&Math.abs(q.u-p.u-240)<.01)
    .map(q=>({id:'J_'+p.id+'_'+q.id,type:'join',wall:p.wall,u:p.u+120,hy:-230,color:s.joinColor||catalog.join.color,tint:!!s.joinColor})))
}
export const printable=s=>s.items.filter(o=>kind(o)!=='prop').concat(joins(s))
export function problem(s){
  const {width,depth,side,wing}=s.desk, boxes=[], occupied=new Map()
  for(const [k,label,lo,hi] of fields)if(!Number.isFinite(s.desk[k])||!within(s.desk[k],lo,hi))return label+'需在 '+lo+'–'+hi+' mm 之间'
  if(side-depth<240||width-wing<240)return '转角两边需各留出至少 240 mm'
  for(const o of s.items){
    const k=kind(o),title=catalog[o.type].name
    if(k==='peg'){
      const base=byId(s,o.parent)
      if(base?.type!=='board')return '请先在滑槽上添加洞洞板'
      let offset=0
      if(o.peer!==undefined){
        const other=byId(s,o.peer)
        if(other?.type!=='board'||base.wall!==other.wall||Math.abs(Math.abs(other.u-base.u)-240)>.0001)return '跨板件需要同侧紧贴的两块板'
        offset=240*Math.sign(other.u-base.u)*sign(base)
      }
      if(!slots(o,offset).some(a=>a.hx===o.hx&&a.hy===o.hy))return title+'需要完整且匹配的孔位'
      // 板内结构未计入碰撞框，逐孔检查也能阻止下定位销和另一件共用同一孔。
      for(const pin of supports(s,o)){
        const hole=pin.board+'/'+pin.hx+'/'+pin.hy
        if(occupied.has(hole))return title+'与'+occupied.get(hole)+'的孔位重叠'
        occupied.set(hole,title)
      }
    }else if(k==='rail'){
      if(!['side','main'].includes(o.wall)||!Number.isFinite(o.u)||!within(o.u,26+dim(o)[0]/2,railLength(s,o.wall)-20-dim(o)[0]/2))return title+'超出滑槽'
    }else if(!isDesk(o)||!Number.isFinite(o.x)||!Number.isFinite(o.z))return '无效的桌面位置'
    const a=box(s,o)
    if(isDesk(o)&&(a[0]<1||a[2]<1||a[3]>width||a[5]>side||a[3]>wing&&a[5]>depth))return title+'超出桌面'
    for(const [p,b] of boxes){
      if(overlap(a,b))return title+'与'+catalog[p.type].name+'重叠'
    }
    boxes.push([o,a])
  }
  return ''
}
// 移动板时，其挂件沿板内坐标同步变换。只把通过完整检查的位置提交给场景。
export function tryAt(s,o,opts){
  const next={...o,...opts}
  if(next.peer===undefined)delete next.peer
  return problem(placedState(s,next))?null:next
}
export function railSnap(s,o,wall,u,search=false){
  const w=dim(o)[0],prev=byId(s,o.id),ids=o.type==='board'?joinedGroup(s,o.id):new Set([o.id])
  const offsets=[0]
  if(prev&&ids.size>1)for(const id of ids)offsets.push((byId(s,id).u-prev.u)*sign(prev)*sign({wall}))
  const left=w/2-Math.min(...offsets),right=w/2+Math.max(...offsets)
  const lo=26+left, hi=railLength(s,wall)-20-right
  if(hi<lo)return null
  const center=clamp(Math.round(u),lo,hi)
  const ends=s.items.filter(p=>!ids.has(p.id)&&p.wall===wall&&kind(p)==='rail').flatMap(p=>
    [p.u-dim(p)[0]/2-right,p.u+dim(p)[0]/2+left]).sort((a,b)=>Math.abs(a-center)-Math.abs(b-center))
  const magnet=o.type==='board'?25:o.type==='duct'?18:6
  const values=[...ends.filter(n=>Math.abs(n-center)<=magnet),center,...ends.filter(n=>search||Math.abs(n-center)<w*.58)]
  if(search)values.push(lo,hi)
  for(const v of new Set(values)){
    const res=tryAt(s,o,{wall,u:v})
    if(res)return res
  }
  return null
}
export function pegSnap(s,o,p,hx,hy,auto=false,mode=s.singleOnly?'single':'both'){
  if(!p)return null
  const dist=a=>Math.hypot(a.hx-hx,a.hy-hy)
  const options=[]
  if(mode!=='cross')for(const a of slots(o))options.push({...a,peer:undefined})
  if(mode!=='single'&&canSpan(o)){
    for(const shift of [-240,240]){
      const peer=neighbor(s,p,shift)
      if(peer)for(const a of slots(o,shift))options.push({...a,peer:peer.id})
    }
  }
  for(const slot of options.sort((a,b)=>dist(a)-dist(b))){
    if(!auto&&dist(slot)>58)break
    const res=tryAt(s,o,{parent:p.id,...slot})
    if(res)return res
  }
  return null
}
// 调整已有纸盒只在原板或原板对上找位。跨过板缝时允许交换主次板，
// 先将两边的候选孔换算到同一正视坐标系，再按离原挂点的距离试放。
export function resizePaper(s,o,pack){
  if(o?.type!=='paper'||byId(s,o.id)?.type!=='paper')return null
  const base=byId(s,o.parent),other=byId(s,o.peer)
  if(base?.type!=='board'||(o.peer!==undefined&&other?.type!=='board'))return null
  const next={...o}
  if(pack===undefined)delete next.pack
  else{
    paperSpec(pack)
    next.pack=pack.slice()
  }
  const shift=other?240*Math.sign(other.u-base.u)*sign(base):0
  const options=[]
  function add(parent,peer,offset,origin){
    for(const {hx,hy} of slots(next,offset)){
      options.push({pos:{parent,peer,hx,hy},distance:Math.hypot(hx+origin-o.hx,hy-o.hy)})
    }
  }
  add(o.parent,o.peer,shift,0)
  if(other)add(o.peer,o.parent,-shift,shift)
  for(const {pos} of options.sort((a,b)=>a.distance-b.distance)){
    const placed=tryAt(s,next,pos)
    if(placed)return placed
  }
  return null
}
export function swapMount(s,o){
  const boards=s.items.filter(p=>p.type==='board').sort((p,q)=>Number(mountedOn(o,q.id))-Number(mountedOn(o,p.id)))
  for(const p of boards){
    const desired=p.id===o.parent?Math.sign(o.hx)||1:1
    const signX=neighbor(s,p,desired*240)?desired:-desired
    const result=pegSnap(s,o,p,o.peer?0:signX*120,o.hy,true,o.peer?'single':'cross')
    if(result)return result
  }
}
export function deskSnap(s,o,x,z){
  const {width,depth,side,wing}=s.desk
  const [w,,d]=dim(o), [a,b]=o.r%2?[d/2,w/2]:[w/2,d/2]
  const candidates=[[width,depth],[wing,side]].filter(([u,v])=>u>=2*a+1&&v>=2*b+1)
     .map(([u,v])=>({x:clamp(Math.round(x),a+1,u-a),z:clamp(Math.round(z),b+1,v-b)}))
  const dist=p=>Math.hypot(p.x-x,p.z-z)
  const p=candidates.sort((a,b)=>dist(a)-dist(b))[0]
  return p?tryAt(s,o,p):null
}
export function autoPlace(s,o,selected){
  if(kind(o)==='rail'){
    const p=byId(s,selected),wall=p?.wall||'side'
    for(const face of [wall,wall==='side'?'main':'side']){
      const start=face===p?.wall?p.u+dim(p)[0]/2+dim(o)[0]/2:railLength(s,face)*.5
      const res=railSnap(s,o,face,start,true)
      if(res)return res
    }
  }else if(kind(o)==='peg'){
    const boards=s.items.filter(i=>i.type==='board').sort((a,b)=>Number(b.id===selected)-Number(a.id===selected))
    if(!s.singleOnly&&['paper','bridge'].includes(o.type))for(const p of boards){
      const res=pegSnap(s,o,p,neighbor(s,p,240)?120:-120,-40,true,'cross')
      if(res)return res
    }
    for(const p of boards){
      const res=pegSnap(s,o,p,0,-80,true)
      if(res)return res
    }
  }else{
    const {width,depth,side,wing}=s.desk
    const points=[]
    for(let z=40;z<side;z+=55)for(let x=40;x<(z<depth?width:wing);x+=55)
       points.push([x,z,Math.hypot(x-width*.61,z-depth*(o.type.startsWith('screen')?.26:.56))])
    for(const [x,z] of points.sort((a,b)=>a[2]-b[2])){
      const res=deskSnap(s,o,x,z)
      if(res)return res
    }
  }
}
export function validated(raw){
  if(raw?.version!==1||!raw.desk||!Array.isArray(raw.items)||raw.items.length>500)throw Error('配置版本或格式不正确')
  const ids=new Set(), s=fresh()
  if(raw.bare===true)s.bare=true
  if(raw.singleOnly===true)s.singleOnly=true
  if(raw.usePreviewColors===true)s.usePreviewColors=true
  if(raw.joinColor!==undefined){
    if(typeof raw.joinColor!=='string'||!/^#[0-9a-f]{6}$/i.test(raw.joinColor))throw Error('连接片颜色无效')
    s.joinColor=raw.joinColor
  }
  for(const [k] of fields)s.desk[k]=raw.desk[k]
  for(const a of raw.items){
    if(!a||typeof a.type!=='string'||!Object.hasOwn(catalog,a.type)||a.type==='join'||typeof a.id!=='string'||!/^[a-zA-Z0-9_-]{1,64}$/.test(a.id)||ids.has(a.id)
      ||typeof a.color!=='string'||!/^#[0-9a-f]{6}$/i.test(a.color)||typeof a.tint!=='boolean'||![0,1,2,3].includes(a.r))throw Error('配置含未知模型、重复编号或错误属性')
    const o={id:a.id,type:a.type,color:a.color,tint:a.tint||a.color!==catalog[a.type].color,r:a.r}
    if(a.pack!==undefined){
      if(a.type!=='paper')throw Error('只有壁挂抽纸盒可以指定纸包尺寸')
      paperSpec(a.pack)
      o.pack=a.pack.slice()
    }
    for(const k of isDesk(o)?['x','z']:kind(o)==='rail'?['u','wall']:['parent','hx','hy'])o[k]=a[k]
    if(kind(o)==='peg'&&a.peer!==undefined)o.peer=a.peer
    if(typeof a.portrait==='boolean'&&a.type.startsWith('screen'))o.portrait=a.portrait
    ids.add(a.id)
    s.items.push(o)
  }
  const err=problem(s)
  if(err)throw Error(err)
  return s
}
export function example(){
  const s=fresh(), add=(t,opt)=>{const o=item(t,opt);s.items.push(o);return o}
  const first=add('board',{wall:'side',u:550,color:'#efb449',tint:true})
  const second=add('board',{wall:'side',u:790,color:'#f3f2ec',tint:true})
  add('board',{wall:'side',u:1030})
  add('bin',{parent:first.id,hx:20,hy:-60})
  add('shelf',{parent:second.id,hx:20,hy:-120})
  add('hook',{parent:second.id,hx:40,hy:-60})
  add('loop',{wall:'side',u:1200})
  add('cable',{wall:'main',u:413})
  add('screen27',{x:775,z:155})
  add('screen24',{x:1295,z:170,portrait:true})
  add('keys',{x:870,z:464});add('mouse',{x:1150,z:486})
  add('laptop',{x:322,z:435})
  add('rack',{x:155,z:825,r:1})
  add('plant',{x:130,z:1110})
  add('tray',{x:1465,z:440,r:1})
  add('files',{x:224,z:1410,r:1})
  add('cup',{x:426,z:985})
  return validated(s)
}
