import {unzipSync} from 'fflate'
import {chromium} from 'playwright-core'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {mkdirSync,readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const dir='tests/out/'
mkdirSync(dir,{recursive:true})
const b=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']})
const p=await b.newPage({viewport:{width:1440,height:900}})
p.setDefaultTimeout(5500)
const errors=[]
p.on('pageerror',e=>{errors.push(e.message);console.log(e.message,e.stack?.slice(0,250))})
const click=s=>p.locator(s).first().click()
const save=async(s,name)=>{
  const pending=p.waitForEvent('download');await click(s)
  const d=await pending
  const filename=dir+(name||d.suggestedFilename())
  await d.saveAs(filename)
  return filename
}
const get=async()=>JSON.parse(readFileSync(await save('#save','pc-items.json')))
const shot=async name=>{await p.waitForTimeout(350);await p.screenshot({path:name+'.png'})}
const pack=async(a,b,c)=>{for(const [i,n] of [a,b,c].entries())await p.fill('#pack'+i,String(n))}
try{
  await p.goto(pathToFileURL(resolve('抽纸盒定制.html')).href)
  await shot('preview/paper-editor')
  assert.equal(await p.textContent('#pcResult'),'162 × 99 × 85.2 mm')
  assert.match(await p.textContent('#hookData'),/4 个挂钩/)
  await click('[data-pv=back]');await shot('preview/paper-back')
  for(const selector of ['#getStl','#get3mf']){
    const file=await save(selector)
    const a=readFileSync(file),ref=readFileSync(file.replace(dir,'samples/'))
    if(file.endsWith('3mf'))assert.deepEqual(unzipSync(a),unzipSync(ref))
    else assert(a.equals(ref))
  }
  await click('[data-scale="1"]')
  assert.equal(await p.inputValue('#pack0'),'150')
  await p.fill('#pack2','')
  assert(await p.isDisabled('#ok')&&await p.isDisabled('#get3mf'))
  await pack(223,90,65)
  assert(await p.isDisabled('#getStl'))
  await pack(100,90,65)
  assert.match(await p.textContent('#hookData'),/2 个挂钩孔距 80/)
  await click('#ok')
  let state=await get(),o=state.items.find(a=>a.type==='paper')
  assert.equal(state.items.length,2)
  assert.deepEqual(o.pack,[100,90,65])
  assert.equal(Math.abs(o.hy)%40,20)
  await click('#editPack')
  await pack(21.2,7,6.5)
  await click('[data-tone="#266a6b"]')
  assert.match(await p.textContent('#hookData'),/6 个挂钩/)
  await click('#ok')
  state=await get()
  o=state.items.find(a=>a.type==='paper')
  assert.deepEqual(o.pack,[212,70,65])
  assert.equal(Math.abs(o.hy)%40,0)
  assert.equal(o.color,'#266a6b')
  assert((await save('#savePaper')).endsWith('paper_212x70x65_266a6b.3mf'))
  await click('#copy')
  state=await get()
  assert.equal(state.items.filter(a=>a.pack?.[0]===212).length,2)
  await click('#editPack')
  await click('[data-example="0"]')
  await click('#ok')
  await click('#export')
  assert((await p.textContent('#printRows')).includes('150×90×65'))
  await save('#ok','pc-export.zip')
  const json=await save('#save','pc.json')
  await click('#undo');await click('#redo')
  assert.deepEqual((await get()).items,JSON.parse(readFileSync(json)).items)
  await p.goto('about:blank');await p.goto(pathToFileURL(resolve('index.html')).href)
  await p.setInputFiles('#file',json)
  await p.waitForFunction(()=>document.querySelector('#nprint').textContent==='3')
  assert.deepEqual((await get()).items,JSON.parse(readFileSync(json)).items)
  await click('#clear');await click('#ok')
  await click('[data-type=board]');await click('[data-type=board]')
  await click('[data-type=paper]');await click('#ok')
  assert((await get()).items.find(o=>o.type==='paper').peer)
  await click('#editPack');await pack(12,9,5.5);await click('#ok')
  o=(await get()).items.find(a=>a.type==='paper')
  assert(o.peer&&o.pack[0]===120)
  await click('#originalPaper')
  assert(!(await get()).items.find(o=>o.type==='paper').pack)
  await p.setViewportSize({width:390,height:844})
  await click('#editPack')
  await shot('preview/paper-mobile')
  assert(await p.evaluate(()=>document.querySelector('#content').scrollWidth<=document.querySelector('#content').clientWidth+1))
  await click('#ok')
  assert.deepEqual(errors,[])
  console.log('浏览器定制、单双板换孔、2/4/6 钩、厘米毫米、单件下载、颜色、撤销、旧款恢复、配置、打印包和移动端通过')
}catch(e){
  await shot(dir+'pc-error')
  throw e
}finally{await b.close()}
