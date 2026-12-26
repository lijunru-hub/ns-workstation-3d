import {build} from 'esbuild'
import {readFileSync,writeFileSync} from 'node:fs'
import {zlibSync} from 'fflate'
import {chromium} from 'playwright-core'
import {catalog} from './src/rules.js'
const archive={}
for(const [key,value] of Object.entries(catalog))if(value.kind!=='prop')archive[key]=Buffer.from(zlibSync(readFileSync('models/'+key+'.stl'))).toString('base64')
const r=await build({entryPoints:['src/thumbs.js'],format:'iife',bundle:true,write:false,define:{__STLS__:JSON.stringify(archive)}})
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']})
try{
const page=await browser.newPage()
page.on('pageerror',e=>console.log(e.message))
await page.addScriptTag({content:r.outputFiles[0].text})
const images=await page.evaluate(()=>window.images)
if(!images||Object.keys(images).length!==Object.keys(catalog).length)throw Error('缩略图缺失')
writeFileSync('src/thumbs.json',JSON.stringify(images))
}finally{await browser.close()}
