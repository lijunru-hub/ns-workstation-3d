// 直接对比线上入口与本地文件，验证 WebGL、定制与单件下载。无参数时模拟 Nginx 的 CSP。
import {readFileSync} from 'node:fs'
import {createServer} from 'node:http'
import {chromium} from 'playwright-core'
import {unzipSync} from 'fflate'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const files={'/':'index.html','/studio/':'焕新工位.html','/paper/':'抽纸盒定制.html'}
const digest=x=>createHash('sha256').update(x).digest('hex')
let base=process.argv[2]?.replace(/\/$/,'')
let server,browser
try {
  if(!base){
    const csp=readFileSync('nginx.conf','utf8').match(/Content-Security-Policy "([^"]+)"/)[1]
    server=createServer((req,res)=>{
      if(req.url==='/healthz')return res.end('ok\n')
      if(req.url==='/favicon.ico'){res.statusCode=204;return res.end()}
      if(!Object.hasOwn(files,req.url)){res.statusCode=404;return res.end()}
      res.setHeader('Content-Type','text/html; charset=utf-8')
      res.setHeader('Content-Security-Policy',csp)
      res.end(readFileSync(files[req.url]))
    })
    await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
    base='http://127.0.0.1:'+server.address().port
  }
  browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']})
  const page=await browser.newPage({viewport:{width:1360,height:860}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message.slice(0,130)))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,130))})
  page.setDefaultTimeout(15000)
  const health=await page.request.get(base+'/healthz')
  assert.equal(health.status(),200)
  assert.equal((await health.text()).trim(),'ok')
  for(const uri of ['/.git/config','/src/main.js','/video/','/old_stl/3000.stl','/README.md','/.env']){
    assert([403,404].includes((await page.request.get(base+uri)).status()),uri)
  }
  for(const [uri,file] of Object.entries(files)){
    const r=await page.goto(base+uri,{timeout:45000})
    assert.equal(r.status(),200)
    assert.equal(digest(await r.body()),digest(readFileSync(file)),file)
    await page.waitForSelector('#list button[data-type=paper]')
    if(uri==='/'){
      assert.equal((await page.textContent('#nprint')).trim(),'0')
      await page.click('[data-type=novosns]')
      const pending=page.waitForEvent('download')
      await page.click('#badgeStl')
      const stl=await pending
      assert.equal(stl.suggestedFilename(),'novosns.stl')
      assert.equal(digest(readFileSync(await stl.path())),digest(readFileSync('models/novosns.stl')))
      assert.equal(await page.textContent('#nprint'),'0')
      await page.click('#ok')
      assert.equal(await page.textContent('#nprint'),'2')
      await page.click('[data-color="#eab640"]')
      const tinted=page.waitForEvent('download')
      await page.click('#saveBadge')
      const color=await tinted
      assert.equal(color.suggestedFilename(),'novosns_eab640.3mf')
      const xml=unzipSync(readFileSync(await color.path()))['3D/3dmodel.model']
      assert.match(new TextDecoder().decode(xml),/displaycolor="#EAB640FF"/)
    }
    if(uri==='/studio/')assert.equal(await page.textContent('#nprint'),'27')
    if(uri==='/paper/'){
      assert.equal(await page.textContent('#pcResult'),'162 × 99 × 85.5 mm')
      const pending=page.waitForEvent('download')
      await page.click('#getStl')
      const output=await pending
      assert.equal(digest(readFileSync(await output.path())),digest(readFileSync('samples/paper_150x90x65.stl')))
    }
    console.log(uri,r.status(),r.headers()['content-encoding']||'identity',digest(await r.body()).slice(0,12))
  }
  assert.deepEqual(errors,[])
  console.log('入口、文件完整性、源码隔离、浏览器渲染与 STL、3MF 单件下载通过')
}finally{
  if(browser)await browser.close()
  if(server)server.close()
}
