import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {fresh,item,slots,problem,validated,printable,byId,catalog,placedState,railSnap,pegSnap,joinedGroup,swapMount,supports,autoPlace,joins,canSpan} from '../src/rules.js'
import {layout} from '../src/layouts.js'
const pieces=Object.keys(catalog).filter(k=>catalog[k].kind==='peg'&&canSpan({type:k}))
assert.equal(pieces.length,11)
assert(!canSpan(item('shorthook')))
assert.deepEqual(catalog.novosns.pegs,[-40,40])
for(const wall of ['main','side'])for(const dir of [-1,1]){
  const a=item('board',{wall,u:740}),b=item('board',{wall,u:740+dir*(wall==='side'?-240:240)})
  const s={...fresh(),items:[a,b]}
  for(const type of pieces){
    const o=item(type)
    const snap=pegSnap(s,o,a,dir*120,-100)
    assert(snap?.peer===b.id,type)
    const p=placedState(s,snap)
    assert.equal(problem(p),'')
    const pins=supports(p,snap)
    assert.equal(new Set(pins.map(i=>i.board)).size,2)
    for(const pin of pins){
      assert(Math.abs(pin.hx)<=100)
      assert.equal((pin.hx+120+((pin.hy%40===0)?20:0))%40,0)
    }
    assert.equal(joins(p).length,1)
    assert.equal(printable(p).length,4)
    assert.deepEqual(validated(p),p)
    const solo=swapMount(p,snap)
    assert(solo&&!solo.peer)
    const back=swapMount(placedState(p,solo),solo)
    assert(back?.peer)
    const shifted=railSnap(p,b,wall==='main'?'side':'main',700,true)
    const next=placedState(p,shifted)
    assert.equal(problem(next),'')
    assert.deepEqual(supports(next,snap),pins)
    assert.equal(joinedGroup(next,a.id).size,2)
    assert.throws(()=>validated({...p,items:[a,{...b,u:b.u+dir*3},snap]}))
    assert.throws(()=>validated({...p,items:[a,snap]}))
    assert.throws(()=>validated({...p,items:[a,b,{...snap,peer:a.id}]}))
    assert(!pegSnap({...s,singleOnly:true},o,a,dir*120,-100)?.peer)
  }
  assert(!pegSnap(s,item('hook'),a,dir*120,-100)?.peer)
  const short=pegSnap(s,item('shorthook'),a,dir*120,-100)
  assert(short&&!short.peer)
  assert.equal(slots('shorthook',dir*240).length,0)
  assert(!swapMount(placedState(s,short),short))
  assert.throws(()=>validated(placedState(s,{...short,peer:b.id})),/完整/)
}
for(const [k,n] of [['studio',27],['cables',11]]){
  const s=layout(k)
  assert.equal(printable(s).length,n)
  assert.equal(problem(s),'')
  assert.equal(printable(validated(JSON.parse(JSON.stringify(s)))).length,n)
}
const classic=JSON.parse(readFileSync('samples/dual-screen.json'))
assert.equal(printable(validated(classic)).length,12)
console.log(pieces.length+' 款 × 4 个安装方向，跨缝孔位、整体换轨、拆板拒绝、单板开关与旧配置验证通过。')
