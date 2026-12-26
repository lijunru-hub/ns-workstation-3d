import {paperMesh} from '../src/paperMesh.js'
import {paperSpec} from '../src/paper.js'
import assert from 'node:assert/strict'
import {writeFileSync,mkdirSync} from 'node:fs'

const cases=[[85,55,25],[100,80,55],[150,90,65],[222,190,125],[212,90,65],[99,100,60],[135,80,55],[136,55,50],[211,120,75]]
mkdirSync('tests/out/param',{recursive:true})
function verify(pack,save){
  const {positions:p,indices:f}=paperMesh(pack),edges=new Map()
  for(let i=0;i<f.length;i++){
    const a=f[i],b=f[i%3===2?i-2:i+1],k=Math.min(a,b)*1e5+Math.max(a,b)
    const count=edges.get(k)
    if(count===undefined)edges.set(k,a<b?1:-1)
    else {assert.equal(count,a<b?-1:1,pack+' 共边朝向');edges.set(k,0)}
    if(i%3===0){
      const c=f[i+2]
      const v=d=>[0,1,2].map(x=>p[3*d+x]-p[3*a+x])
      const [x,y,z]=v(b),[u,t,w]=v(c)
      assert(Math.hypot(y*w-z*t,z*u-x*w,x*t-y*u)>1e-7,pack+' 退化三角形')
    }
  }
  const bad=[...edges.entries()].filter(([k,v])=>v)
  if(bad.length)console.error(pack,bad.length,bad.slice(0,3).map(([k,v])=>[v,...[Math.floor(k/1e5),k%1e5].map(i=>p.slice(i*3,i*3+3))]))
  assert.equal(bad.length,0,'孔边未封闭 '+pack)
  if(save)writeFileSync('tests/out/param/'+pack.join('x')+'.json',JSON.stringify({p,f,...paperSpec(pack)}))
}
for(const pack of cases)verify(pack,true)
for(let i=0;i<138;i++)verify([85+i,55+(i*43)%136,25+(i*53)%101])
console.log('纸盒 147 组参数的网格封闭、共边和三角形面积通过。')
