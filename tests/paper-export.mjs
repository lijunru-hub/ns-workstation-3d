// node tests/paper-export.mjs。只在内存里读写，避免改动已有网页和参考模型。
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {unzipSync,strFromU8,zlibSync} from 'fflate'
import {catalog,fresh,item,spec,validated} from '../src/rules.js'

const sources=new Map()
globalThis.__STLS__={}
for(const [type,data] of Object.entries(catalog)){
  if(data.kind==='prop')continue
  const bytes=readFileSync(new URL('../models/'+type+'.stl',import.meta.url))
  sources.set(type,bytes)
  globalThis.__STLS__[type]=Buffer.from(zlibSync(bytes)).toString('base64')
}
const {mesh,partFile,groups,printPackage}=await import('../src/export.js')
delete globalThis.__STLS__

// 固定款必须原样输出，尤其是没有 pack 字段的旧纸盒。
for(const [type,bytes] of sources){
  const file=partFile(item(type))
  assert.equal(file.filename,type+'.stl')
  assert(bytes.equals(file.bytes))
}
assert.throws(()=>partFile(item('tissue')))
assert.equal(partFile(item('hook'),true).filename,'hook_'+catalog.hook.color.slice(1)+'.3mf')

const A=[150,90,65], B=[151,90,65], orange={tint:true,color:'#ff702A'}
const box=(pack,extra={})=>item('paper',{...(pack?{pack}:{}),...extra})
const legacy=mesh('paper'),first=mesh('paper',A)
assert.notEqual(first,legacy)
assert.equal(mesh('paper',[...A]),first)
for(const bad of [[150,90,'65'],[150,90],[-1,20,30],[150.2,90,65],[223,190,125]]){
  assert.throws(()=>mesh('paper',bad))
  assert.throws(()=>partFile(box(bad)))
}

// 逐面核对打印态 STL 坐标、单位法线、正体积、首层和封闭边，不能靠切片器修复。
function checkSTL(bytes,o){
  const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength)
  const n=view.getUint32(80,true), {positions:v,indices:f}=mesh(o.type,o.pack)
  assert.equal(bytes.length,84+50*n)
  assert.equal(n*3,f.length)
  const lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x)
  const edges=new Map(),vertices=v.length/3
  let volume=0,area=0
  for(let i=0;i<n;i++){
    const at=84+i*50
    const read=k=>view.getFloat32(at+k*4,true)
    const p=[]
    for(let j=0;j<3;j++){
      const a=f[3*i+j],b=f[3*i+(j+1)%3]
      const edge=Math.min(a,b)*vertices+Math.max(a,b)
      const count=edges.get(edge)||0
      assert(count===0||count===(a<b?-1:1),'共用边方向或面数错误')
      edges.set(edge,count?2:a<b?1:-1)
      for(let k=0;k<3;k++){
        const x=read(3+j*3+k)
        assert(Number.isFinite(x)&&x===v[3*a+k])
        p.push(x)
        lo[k]=Math.min(lo[k],x);hi[k]=Math.max(hi[k],x)
      }
    }
    const [x,y,z,b,c,d,e,g,h]=p
    const nx=(c-y)*(h-z)-(d-z)*(g-y),ny=(d-z)*(e-x)-(b-x)*(h-z),nz=(b-x)*(g-y)-(c-y)*(e-x)
    const len=Math.hypot(nx,ny,nz)
    assert(len>0&&[nx,ny,nz].every((val,k)=>Math.abs(read(k)-val/len)<1e-6))
    assert.equal(view.getUint16(at+48,true),0)
    volume+=(x*nx+y*ny+z*nz)/6
    if(z===0&&d===0&&h===0)area+=len/2
  }
  assert(volume>0&&area>1&&edges.size*2===f.length)
  assert(lo.every(x=>Math.abs(x)<1e-5))
  assert(hi.every((x,k)=>Math.abs(x-spec(o).size[k])<1e-4))
}

// 同款 STL 与 3MF 应保留相同的顶点和三角面顺序，使用标准对象级材料色。
function check3MF(bytes,o){
  const zip=unzipSync(bytes),xml=strFromU8(zip['3D/3dmodel.model'])
  assert(zip['[Content_Types].xml']&&zip['_rels/.rels'])
  assert(xml.includes('unit="millimeter"')&&xml.includes('pid="1" pindex="0"'))
  assert(xml.includes('displaycolor="'+o.color.toUpperCase()+'FF"'))
  const {positions,indices}=mesh(o.type,o.pack)
  for(const [re,values] of [[/<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"/g,positions],
    [/<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"/g,indices]]){
    let i=0
    for(const match of xml.matchAll(re))for(let k=1;k<=3;k++)assert(+match[k]===values[i++])
    assert.equal(i,values.length)
  }
}

for(const pack of [A,[85,55,25],[99,90,40],[100,90,40],[135,88,55],[136,88,55],[211,110,75],[212,110,75],[222,190,125]]){
  const o=box(pack),stl=partFile(o),mf=partFile(o,true)
  const stem='paper_'+pack.join('x')
  assert.equal(stl.filename,stem+'.stl')
  assert.equal(mf.filename,stem+'_'+o.color.slice(1).toLowerCase()+'.3mf')
  checkSTL(stl.bytes,o)
  check3MF(mf.bytes,o)
}
assert.equal(mesh('paper'),legacy)
assert.notEqual(mesh('paper',A),first,'长期编辑时应淘汰旧尺寸网格')

const raw=fresh()
for(const [i,o] of [box(A),box([...A]),box(A,orange),box(B,orange),box(),box(A,{tint:true,color:'#112233'})].entries()){
  const b=item('board',{wall:'main',u:160+i*240})
  raw.items.push(b,{...o,parent:b.id,hx:0,hy:-40})
}
raw.items.push(item('tissue',{x:1000,z:raw.desk.depth-150}))
const s=validated(raw), rows=groups(s), papers=rows.filter(r=>r.type==='paper')
assert.equal(rows.length,7)
assert.equal(rows.find(r=>r.type==='join').count,5)
assert.deepEqual(papers.map(r=>[r.filename,r.pack,r.count]),[
  ['models/paper_150x90x65.stl',A,2],['models/paper_150x90x65_ff702a.3mf',A,1],
  ['models/paper_151x90x65_ff702a.3mf',B,1],['models/paper.stl',undefined,1],
  ['models/paper_150x90x65_112233.3mf',A,1]
])
const zip=unzipSync(printPackage(s)),csv=strFromU8(zip['manifest.csv']).split('\r\n')
assert.deepEqual(validated(JSON.parse(strFromU8(zip['layout.json']))),s)
assert.deepEqual(Object.keys(zip).filter(f=>f.startsWith('models/')).sort(),rows.map(r=>r.filename).sort())
assert.equal(csv.length,rows.length+1)
for(const p of papers){
  const row=csv.find(r=>r.includes('"'+p.filename+'"')),meta=spec(p)
  assert(row.includes(meta.size.join(' × '))&&row.includes(meta.notes))
  const o=box(p.pack,p.color==='默认'?{}:{tint:true,color:p.color})
  const file=partFile(o)
  assert.equal('models/'+file.filename,p.filename)
  if(p.color==='默认')assert(Buffer.from(file.bytes).equals(zip[p.filename]))
  else check3MF(zip[p.filename],o)
}
assert(groups({...s,usePreviewColors:true}).every(r=>r.filename.endsWith('.3mf')))
console.log('固定款和定制抽纸盒导出通过，覆盖 9 种纸包、2/4/6 钩、STL 法线、3MF 同形同色、分组与配置回读。')
