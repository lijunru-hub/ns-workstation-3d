import assert from 'node:assert/strict'
import {fresh,slots,dim,catalog,item,autoPlace,validated,problem,example,railSnap,deskSnap,pegSnap,pose,joins,printable,clone} from '../src/rules.js'

assert.equal(slots('hook').length,55)
for(const type of ['hook','bin','shelf','novosns']){
  const {pegs}=catalog[type]
  for(const {hx,hy} of slots(type)){
    const j=-hy/20
    assert(j>=1&&j<=11)
    for(const pin of pegs){
      const fromLeft=hx+pin+120
      assert(fromLeft>=20&&fromLeft<=220)
      assert.equal(fromLeft%40,j%2?0:20)
    }
  }
}
const s=fresh()
assert(!autoPlace(s,item('bin')))
const b=railSnap(s,item('board'),'side',540)
s.items.push(b)
const b2=railSnap(s,item('board'),'side',786)
assert.equal(b2.u,780)
s.items.push(b2)
assert.equal(joins(s).length,1)
const b3=railSnap(s,item('board'),'main',540)
s.items.push(b3)
assert.equal(joins(s).length,1)
const bin=pegSnap(s,item('bin'),b,11,-64)
s.items.push(bin)
assert.equal(problem(s),'')
assert.deepEqual(pose(s,bin),[11.5,s.desk.rail+bin.hy,540-bin.hx,Math.PI/2])
assert(!pegSnap(s,item('bin'),b,bin.hx,bin.hy))
const moved=railSnap(s,b,'main',1200)
assert(moved)
s.items[0]=moved
assert.equal(joins(s).length,0)
assert.deepEqual(pose(s,bin),[1200+bin.hx,s.desk.rail+bin.hy,11.5,0])
const prop=deskSnap(s,item('screen24',{portrait:true}),1250,240)
s.items.push(prop)
assert(!deskSnap(s,item('rack'),1250,240))
assert.equal(printable(s).length,4)
assert.deepEqual(validated(JSON.parse(JSON.stringify(s))),s)
for(const bad of [null,{},'bad',{...s,version:2},{...s,items:[...s.items,b]},{...s,items:[bin]},{...s,desk:{width:1}},
   {...s,items:[{...b,color:'n/a'}]},{...s,items:[{...prop,r:5}]},{...s,items:[{...prop,x:900,z:900}]}])assert.throws(()=>validated(bad))
const e=example()
assert.equal(joins(e).length,2)
assert.equal(printable(e).length,12)
assert.deepEqual(validated(clone(e)),e)
for(const type of Object.keys(catalog).filter(t=>t!=='join')){
  const t=fresh()
  if(catalog[type].kind==='peg')t.items.push(b)
  const o=autoPlace(t,item(type))
  assert(o,type);t.items.push(o)
  assert(!problem(t));assert(dim(o).every(v=>v>0))
}
console.log('孔阵、两面滑槽、拼接、占用、导入与全部模型定位测试通过。')
