// 先运行 tests/paper-mesh.mjs 及 cad/custom_views.py，核对三个方向，再生成打印样本。
import {build} from 'esbuild'
import {mkdirSync,readFileSync,writeFileSync,readdirSync,existsSync,copyFileSync} from 'node:fs'
const r=await build({entryPoints:['src/export.js'],format:'esm',bundle:true,write:false,define:{__STLS__:'{}'}})
const {partFile}=await import('data:text/javascript;base64,'+Buffer.from(r.outputFiles[0].contents).toString('base64'))
mkdirSync('tests/out/custom',{recursive:true})
for(const file of readdirSync('tests/out/param').filter(s=>s.endsWith('.json'))){
  const key=file.slice(0,-5),pack=key.split('x').map(Number)
  if(!existsSync('preview/paper_'+key+'.png'))throw Error('请先渲染 '+key)
  for(const tint of [false,true]){
    const {filename,bytes}=partFile({type:'paper',pack,color:'#e58a59',tint})
    writeFileSync('tests/out/custom/'+filename,bytes)
    if(key==='150x90x65')copyFileSync('tests/out/custom/'+filename,'samples/'+filename)
  }
}
