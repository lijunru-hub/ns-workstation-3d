// 可选全量测试。前后面由 L、W 确定，底面由 L、H 确定，其余为沿轮廓放样的直壁和原挂钩。
// 逐毫米检查两套二维输入，不重复检查第三轴上的等截面变化。
import {Worker,workerData,isMainThread} from 'node:worker_threads'
import {paperMesh} from '../src/paperMesh.js'
import {availableParallelism} from 'node:os'
import assert from 'node:assert/strict'
if(isMainThread){
  const n=Math.min(6,availableParallelism())
  await Promise.all(Array.from({length:n},(_,i)=>new Promise((resolve,reject)=>{
    const w=new Worker(new URL(import.meta.url),{workerData:{i,n}})
    w.once('error',reject)
    w.once('exit',s=>s===0?resolve():reject(Error('参数验证失败')))
  })))
  console.log('完成 18,768 组正面尺寸和 13,938 组底面尺寸的几何扫描。')
}else{
  // 六个带浅槽的背扣合计约 1.9 万顶点。以 15 位编码一个顶点，留最高位表示方向。
  const n=1<<15
  const half=new Int32Array(1<<18),mask=half.length-1
  function verify(pack){
    const {positions:v,indices:f}=paperMesh(pack)
    assert(v.length<n*3)
    half.fill(0)
    for(let i=0;i<f.length;i+=3){
      const a=f[i]*3,b=f[i+1]*3,c=f[i+2]*3
      const x=v[b]-v[a],y=v[b+1]-v[a+1],z=v[b+2]-v[a+2]
      const u=v[c]-v[a],t=v[c+1]-v[a+1],w=v[c+2]-v[a+2]
      if(Math.abs(y*w-z*t)+Math.abs(z*u-x*w)+Math.abs(x*t-y*u)<1e-7)throw Error('退化三角形 '+pack)
      for(let j=0;j<3;j++){
        const k=f[i+j],l=f[i+(j+1)%3]
        const key=1+Math.min(k,l)*n+Math.max(k,l)
        let h=(Math.imul(key,2654435761)>>>14)&mask
        while(half[h]&&Math.abs(half[h])!==key&&half[h]!==key+n*n)h=(h+1)&mask
        if(half[h]===0)half[h]=k<l?key:-key
        else if(half[h]===(k<l?-key:key))half[h]=key+n*n
        else throw Error('共边次数或方向错误 '+pack)
      }
    }
    for(let i=0;i<half.length;i++)if(half[i]&&half[i]<n*n)throw Error('未封闭 '+pack)
  }
  for(let l=85+workerData.i;l<=222;l+=workerData.n){
    for(let w=55;w<=190;w++)verify([l,w,65])
    for(let h=25;h<=125;h++)verify([l,90,h])
  }
}
