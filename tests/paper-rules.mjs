// node tests/paper-rules.mjs。按旧板整孔坐标核对定制抽纸盒的吸附、碰撞与配置往返。
import assert from 'node:assert/strict'
import {
  autoPlace,box,catalog,clone,dim,fresh,item,pegSnap,placedState,pose,problem,
  railSnap,resizePaper,slots,spec,supports,swapMount,validated
} from '../src/rules.js'

function boards(wall='main'){
  const s=fresh()
  const a=item('board',{wall,u:600}),b=item('board',{wall,u:wall==='side'?360:840})
  s.items.push(a,b)
  return {s,a,b}
}
const small=[85,55,25],large=[222,190,125]
const legacy=item('paper')
assert.equal(spec(legacy),catalog.paper)
// 两侧各 0.1 mm，浮点相减后按清单的 4 位小数精度比较。
const dimensions=o=>dim(o).map(n=>+n.toFixed(4))
assert.deepEqual(dimensions(legacy),[198,122,92.2])
assert.equal(slots(legacy),slots('paper'))
assert.equal(slots('hook',240).length,0)

// 逐毫米跨过挂钩分档。各档的最矮、最高及中间尺寸均要能在一块板或任一相邻板缝安装。
for(let l=85;l<=222;l++)for(const [w,h] of [[55,25],[112,74],[190,125]]){
  const o=item('paper',{pack:[l,w,h]})
  const pins=l<100?[-20,20]:l<136?[-40,40]:l<212?[-60,-20,20,60]:[-100,-60,-20,20,60,100]
  assert.deepEqual(spec(o).pegs,pins)
  assert.deepEqual(dimensions(o),[l+12,w+9,h+20.2])
  assert.deepEqual(spec(o).size,[l+12,h+20.2,w+9])
  assert.equal(spec(o).name,catalog.paper.name)
  for(const shift of [-240,0,240]){
    const options=slots(o,shift)
    assert(options.length>0)
    for(const {hx,hy} of options){
      assert(hy+10<=0&&hy+1-w>=-240)
      assert(hx-l/2-6>=Math.min(0,shift)-120&&hx+l/2+6<=Math.max(0,shift)+120)
      const occupied=new Set()
      for(const pin of pins){
        const x=hx+pin
        const offset=Math.abs(x)<=100?0:shift
        const fromLeft=x-offset+120
        assert(fromLeft>=20&&fromLeft<=220)
        assert.equal(fromLeft%40,(-hy/20)%2?0:20)
        occupied.add(offset)
      }
      assert.deepEqual(occupied,new Set([0,shift]))
    }
  }
}
assert.deepEqual(slots(item('paper',{pack:large})),[{hx:0,hy:-40}])
assert.deepEqual(slots(legacy),slots('paper'))
assert.equal(spec(legacy),catalog.paper)

for(const wall of ['main','side']){
  const {s,a,b}=boards(wall)
  const old=pegSnap(s,legacy,a,120,-40,false,'cross')
  s.items.push(old)
  assert.deepEqual(validated(clone(s)),s)
  const before=clone(s)
  for(const pack of [small,[105,95,65],[150,90,65],large]){
    const changed=resizePaper(s,old,pack)
    assert(changed&&changed.parent===a.id&&changed.peer===b.id)
    assert.equal(changed.hx,120)
    assert.equal(Math.abs(changed.hy-old.hy),pack[0]===105?20:0)
    assert.notEqual(changed.pack,pack)
    const placed=placedState(s,changed),pins=supports(placed,changed)
    assert.deepEqual(new Set(pins.map(p=>p.board)),new Set([a.id,b.id]))
    assert.deepEqual(pins.map(p=>p.hx+(p.board===a.id?-120:120)),spec(changed).pegs)
    assert.deepEqual(validated(clone(placed)),placed)
    const restored=resizePaper(placed,changed,undefined)
    assert(restored.peer&&!Object.hasOwn(restored,'pack'))
    assert.equal(spec(restored),catalog.paper)
    assert(!problem(placedState(placed,restored)))
    const moved=railSnap(placed,a,wall==='main'?'side':'main',850)
    const movedState=placedState(placed,moved)
    assert.deepEqual(supports(movedState,changed),pins)
    assert(!problem(movedState))
    assert(!swapMount(placed,changed).peer)
    assert.deepEqual(s,before)
  }
  const empty={...s,items:[a,b]}
  const custom=item('paper',{pack:large})
  assert(autoPlace(empty,custom,b.id).peer)
  const one=autoPlace({...empty,singleOnly:true},custom,a.id)
  assert(one&&!one.peer&&one.parent===a.id)
  const [x,y,z]=pose(empty,one)
  const expected=wall==='main'?[x-117,y-189,z+.1,x+117,y+10,z+137.1]:
    [x+.1,y-189,z-117,x+137.1,y+10,z+117]
  assert.deepEqual(box(empty,one),expected)
}

// 单板扩容后原孔被挂钩挡住，选择最近可用孔。没有余位时保持原配置，不迁往空邻板。
{
  const {s,a}=boards()
  const paper=item('paper',{pack:small,parent:a.id,hx:0,hy:-40})
  s.items.push(paper,item('hook',{parent:a.id,hx:-60,hy:-40}))
  assert(!problem(s))
  const changed=resizePaper(s,paper,[136,55,25])
  assert(changed&&!changed.peer&&changed.parent===a.id)
  assert.equal(Math.hypot(changed.hx,changed.hy+40),Math.hypot(20,20))
  assert(!problem(placedState(s,changed)))
  assert.equal(resizePaper(s,paper,large),null)
  assert.deepEqual(paper.pack,small)
}
// 厚度变化不改钩距，仍应触发与前方显示器的碰撞。
{
  const {s,a}=boards()
  const paper=item('paper',{pack:small,parent:a.id,hx:0,hy:-40})
  s.items.push(paper,item('screen24',{x:600,z:206}))
  assert(!problem(s))
  assert.equal(resizePaper(s,paper,[85,55,125]),null)
  assert.throws(()=>validated(placedState(s,{...paper,pack:[85,55,125]})),/重叠/)
  assert.throws(()=>validated(placedState(s,{...a,pack:small})))
  for(const pack of [null,'85,55,25',[],[85,55],[85,55,25,26],['85',55,25],
    [84,55,25],[223,55,25],[85,54,25],[85,191,25],[85,55,24],[85,55,126],[85,55.5,25]]){
    assert.throws(()=>validated(placedState(s,{...paper,pack})))
  }
}
console.log('抽纸盒测试通过，覆盖 414 组尺寸、旧版兼容、单双板切换、两面轨道、原位调整及占位冲突。')
