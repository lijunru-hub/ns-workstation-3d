import {build} from 'esbuild'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {zlibSync,unzipSync} from 'fflate'
import {item,catalog,example,autoPlace,validated} from '../src/rules.js'
const archive={}
for(const [key,value] of Object.entries(catalog))if(value.kind!=='prop')archive[key]=Buffer.from(zlibSync(readFileSync('models/'+key+'.stl'))).toString('base64')
const r=await build({entryPoints:['src/export.js'],format:'esm',bundle:true,write:false,define:{__STLS__:JSON.stringify(archive)}})
const {printPackage}=await import('data:text/javascript;base64,'+Buffer.from(r.outputFiles[0].contents).toString('base64'))
const s=example()
for(const t of ['stand','hook','loop','cable','board','board','board','board','paper','phone','glasses','mail','bits','bridge','reel','comb','dock','duct','novosns','shorthook','cliph','clipv']){
 const a=autoPlace(s,item(t))
 if(!a)throw Error("未能放置 "+t)
 s.items.push(a)
}
for(const o of s.items)if(!['join','prop'].includes(catalog[o.type].kind)){o.tint=true;o.color=o.type==='board'?'#E88740':o.color}
console.log(s.items.map(o=>o.type))
const full=validated(s)
writeFileSync('tests/sample.zip',printPackage(full))
for(const o of full.items)o.color=catalog[o.type].color
full.usePreviewColors=true
const zip=printPackage(full)
mkdirSync('models/color',{recursive:true})
writeFileSync('tests/all-color.zip',zip)
for(const [file,bytes] of Object.entries(unzipSync(zip)))if(file.endsWith('.3mf'))writeFileSync('models/color/'+file.slice(7),bytes)
