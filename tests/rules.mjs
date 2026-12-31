import assert from 'node:assert/strict'
import {fresh,slots,dim,catalog,item,autoPlace,validated,problem,example,railSnap,deskSnap,pegSnap,pose,joins,printable,clone,supports,placedState} from '../src/rules.js'
import {assembly} from '../src/assembly.js'

assert.deepEqual(fresh().desk,{width:1600,depth:600,side:1600,wing:510,rail:440,height:740})
assert.equal(slots('hook').length,55)
for(const type of ['cliph','clipv']){
  const clip=catalog[type]
  assert.deepEqual(clip.pegs,[0])
  assert.equal(slots(type).length,60)
  assert.equal(slots(type,240).length,0)
  assert.equal(slots(type,-240).length,0)
  // 板面 Z=0、板厚 5 mm。按前后各 0.05 mm 的居中安装态回读。
  assert.equal(clip.throat,5.1)
  assert.equal(clip.bounds[0][2],-7.05)
}
for(const type of ['hook','bin','shelf','novosns','cliph','clipv']){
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
// 上孔为定位基准，下孔必须在同一列，距上孔 40 mm。末两排仅能作为下孔。
assert.deepEqual(catalog.shorthook.pegs,[0,0])
assert.deepEqual(catalog.shorthook.pegY,[0,-40])
assert.equal(catalog.shorthook.color,'#ed8b36')
assert.equal(slots('shorthook').length,49)
for(const wall of ['main','side']){
  const board=item('board',{wall,u:560}), blank=placedState(fresh(),board)
  for(const {hx,hy} of slots('shorthook')){
    const hook=pegSnap(blank,item('shorthook'),board,hx,hy)
    assert.deepEqual(supports(blank,hook),[hy,hy-40].map(y=>({board:board.id,hx,hy:y})))
    assert(Math.abs(hx)<=100&&hy>=-180&&hy<=-20)
    assert.equal((hx+120)%40,hy%40===0?20:0)
  }
  const hook=item('shorthook',{parent:board.id,hx:-20,hy:-40})
  const mounted=placedState(blank,hook)
  assert.deepEqual(validated(clone(mounted)),mounted)
  for(const hy of [-40,-80]){
    const conflict=item('hook',{parent:board.id,hx:-20,hy})
    assert.throws(()=>validated(placedState(mounted,conflict)),/孔位重叠/)
    assert.throws(()=>validated(placedState(placedState(blank,conflict),hook)),/孔位重叠/)
  }
  assert.throws(()=>validated(placedState(blank,{...hook,hy:-200})),/完整/)
  const drawing=assembly(mounted)
  assert.match(drawing,/下 40 \/ 80\s+[AB]1\s+100</)
  const markers=[...drawing.matchAll(/<circle cx="([^"]+)" cy="([^"]+)"/g)]
  assert.equal(markers.length,2)
  assert.equal(markers[0][1],markers[1][1])
  assert(Math.abs((markers[1][2]-markers[0][2])-40*1152/blank.desk[wall==='main'?'width':'side'])<1e-6)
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
