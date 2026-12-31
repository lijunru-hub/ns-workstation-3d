import { build } from 'esbuild'
import { readFileSync, writeFileSync } from 'node:fs'
import { zlibSync } from 'fflate'
const read = path => readFileSync(path,'utf8')
const raw = JSON.parse(read('models/manifest.json'))
const archive = {}
for (const key of Object.keys(raw)) {
  const stl = readFileSync('models/'+key+'.stl')
  archive[key] = Buffer.from(zlibSync(stl,{level:9})).toString('base64')
}
const out = await build({entryPoints:['src/main.js'],bundle:true,loader:{'.stl':'binary','.3mf':'binary'},write:false,minify:true,target:'es2021',format:'iife',legalComments:'inline',define:{__STLS__:JSON.stringify(archive)}})
const html = read('src/shell.html').replace('/*stylesheet*/',()=>read('src/style.css')+'\n'+read('src/paper.css')).replace('/*bundle*/',()=>out.outputFiles[0].text.replace(/<\/script/gi,'<\\/script'))
const licenses=['three','fflate','lucide'].map(k=>k+'\n'+read('node_modules/'+k+'/LICENSE')).join('\n').replaceAll('--','—')
const standalone=html+'\n<!--\n'+licenses+'\n-->'
writeFileSync('index.html',standalone)
writeFileSync('焕新工位.html',standalone.replace('<body>','<body data-preview="studio">'))
writeFileSync('抽纸盒定制.html',standalone.replace('<body>','<body data-preview="paper">').replace('桌面工坊 · 工位设计器','桌面工坊 · 抽纸盒定制'))
console.log('Offline page',html.length,'characters')
