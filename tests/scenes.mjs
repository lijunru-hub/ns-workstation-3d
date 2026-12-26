import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import {writeFileSync} from 'node:fs'
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']})
try{
const page=await browser.newPage({viewport:{width:1520,height:940}})
page.on('pageerror',e=>console.log(e.message,e.stack?.slice(0,250)))
page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,200))})
for(const k of ['studio','wall','cables','workspace']){
  await page.goto('about:blank')
  await page.goto(k==='studio' ? pathToFileURL(resolve('焕新工位.html')).href : pathToFileURL(resolve('index.html')).href+'#'+k)
  if(k==='studio' && await page.locator('#title').textContent()!=='双屏收纳工位') throw Error('独立示例入口载入失败')
  await page.evaluate(()=>document.activeElement?.blur());await page.waitForTimeout(800)
  if(k==='cables'){await page.click('[data-group="wire"]');await page.mouse.move(8,42)}
  await page.screenshot({path:'preview/'+k+'.png'})
  if(k==='studio'||k==='cables'){
    const wait=page.waitForEvent('download',{timeout:4000})
    await page.click('#save');await (await wait).saveAs('samples/'+k+'.json')
    await page.click('#export')
    const exp=page.waitForEvent('download',{timeout:8000})
    await page.click('#ok');await (await exp).saveAs('samples/'+k+'.zip')
  }
}
}finally{await browser.close()}
