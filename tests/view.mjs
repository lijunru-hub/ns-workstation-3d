import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']})
try{
const page=await browser.newPage({viewport:{width:1440,height:900}})
page.on('pageerror',e=>console.log(e.message,e.stack?.slice(0,200)))
page.on('console',e=>{if(['warning','error'].includes(e.type()))console.log(e.text().slice(0,300))})
await page.goto(pathToFileURL(resolve('index.html')).href)
async function snap(name){
await page.waitForTimeout(650)
await page.screenshot({path:'preview/'+name+'.png'})
}
await snap('workspace')
await page.click('#help');await page.click('#legacy',{timeout:4000})
await page.waitForTimeout(2600)
await snap('example')
await page.setViewportSize({width:1280,height:720})
await page.getByText('洞洞板',{exact:true}).first().click({timeout:3000})
await snap('inspect')
await page.setViewportSize({width:390,height:810})
await page.click('#deselect',{timeout:3000})
await page.waitForTimeout(2600)
await snap('mobile')
}finally{await browser.close()}
