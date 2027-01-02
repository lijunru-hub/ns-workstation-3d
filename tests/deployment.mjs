// 直接对比线上入口与本地文件，验证 WebGL、定制与单件下载。无参数时模拟 Nginx 的 CSP。
import {readFileSync} from 'node:fs'
import {createServer} from 'node:http'
import {chromium} from 'playwright-core'
import {unzipSync} from 'fflate'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const files={'/':'index.html','/studio/':'焕新工位.html','/paper/':'抽纸盒定制.html'}
const digest=x=>createHash('sha256').update(x).digest('hex')
async function checkBadge(page,button,face,accent='#FFF2D8'){
  const pending=page.waitForEvent('download')
  await page.click(button)
  const file=await pending
  assert.equal(file.suggestedFilename(),'novosns_'+face.slice(1).toLowerCase()+'.3mf')
  const zip=unzipSync(readFileSync(await file.path()))
  const read=name=>new TextDecoder().decode(zip[name])
  const xml=read('3D/3dmodel.model')
  assert.match(xml,/<metadata name="Application">BambuStudio-/)
  for(const color of [face,accent])assert(xml.includes(`displaycolor="${color}FF"`))
  assert.equal(xml.match(/<component\s/g)?.length,2)
  assert.deepEqual(JSON.parse(read('Metadata/project_settings.config')).filament_colour,[face,accent])
  const parts=read('Metadata/model_settings.config').match(/<part\s[^>]*>.*?<\/part>/gs)
  assert.equal(parts.length,2)
  parts.forEach((part,i)=>assert(part.includes(`key="extruder" value="${i+1}"`)))
  if(face==='#268E94')assert.deepEqual(zip,unzipSync(readFileSync('models/color/novosns_268e94.3mf')))
}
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
    // 大页可能超出 Chrome 调试缓存。独立读取完整响应，保留浏览器原生 gzip 加载路径。
    const source=await page.request.get(base+uri,{timeout:45000})
    assert.equal(source.status(),200)
    const htmlSha256=digest(await source.body())
    await source.dispose()
    const r=await page.goto(base+uri,{timeout:45000})
    assert.equal(r.status(),200)
    assert.equal(htmlSha256,digest(readFileSync(file)),file)
    await page.waitForSelector('#list button[data-type=paper]')
    if(uri==='/'){
      assert.equal((await page.textContent('#nprint')).trim(),'0')
      await page.click('[data-type=novosns]')
      const pending=page.waitForEvent('download')
      await page.click('#badgeStl')
      const stl=await pending
      assert.equal(stl.suggestedFilename(),'novosns.stl')
      assert.equal(digest(readFileSync(await stl.path())),digest(readFileSync('models/novosns.stl')))
      await checkBadge(page,'#badge3mf','#268E94')
      assert.equal(await page.textContent('#nprint'),'0')
      await page.click('#ok')
      assert.equal(await page.textContent('#nprint'),'2')
      await checkBadge(page,'#saveBadge','#268E94')
      await page.click('[data-color="#eab640"]')
      await checkBadge(page,'#saveBadge','#EAB640')
      const plain=page.waitForEvent('download')
      await page.click('#saveBadgeStl')
      assert.equal(digest(readFileSync(await (await plain).path())),digest(readFileSync('models/novosns.stl')))
      await page.fill('#custom','#fff2d8')
      await checkBadge(page,'#saveBadge','#FFF2D8','#268E94')
      await page.click('#loaded')
      await page.click('#loaded')
      await page.click('#export')
      assert.match(await page.innerText('#printRows'),/双色 3MF/)
      await page.click('#cancel')
      await page.click('#clear')
      await page.click('#ok')
      // 从模型库按名称查找，确保用户能从板挂分类找到入口。
      await page.click('[data-group=peg]')
      await page.click('#search')
      await page.fill('#query','双孔')
      const card=page.locator('#list [data-type=shorthook]')
      assert(await card.isVisible())
      assert.match(await card.innerText(),/双孔短挂钩/)
      await card.click()
      const direct=page.waitForEvent('download')
      await page.click('#shortHookStl')
      const hook=await direct
      assert.equal(hook.suggestedFilename(),'shorthook.stl')
      assert.equal(digest(readFileSync(await hook.path())),digest(readFileSync('models/shorthook.stl')))
      assert.equal(await page.textContent('#nprint'),'0')
      await page.click('#ok')
      assert.equal(await page.textContent('#nprint'),'2')
      assert.match(await page.textContent('#inspector'),/距顶 \d+ \/ \d+ mm/)
      assert.equal(await page.locator('#cross').count(),0)
      await page.click('[data-type=shorthook]')
      assert.equal(await page.textContent('#nprint'),'3')
      await page.click('[data-color="#63b28e"]')
      const shortColor=page.waitForEvent('download')
      await page.click('#saveShortHook')
      const output=await shortColor
      assert.equal(output.suggestedFilename(),'shorthook_63b28e.3mf')
      const model=unzipSync(readFileSync(await output.path()))['3D/3dmodel.model']
      assert.match(new TextDecoder().decode(model),/displaycolor="#63B28EFF"/)
      await page.click('[data-group=wire]')
      await page.fill('#query','理线夹')
      for(const [type,name,axis] of [['cliph','横向理线夹','H'],['clipv','竖向理线夹','V']]){
        await page.click('#clear')
        await page.click('#ok')
        const tile=page.locator(`#list [data-type=${type}]`)
        assert((await tile.innerText()).includes(name))
        await tile.click()
        const download=page.waitForEvent('download')
        await page.click(`#clip${axis}Stl`)
        const stl=await download
        assert.equal(stl.suggestedFilename(),type+'.stl')
        assert.equal(digest(readFileSync(await stl.path())),digest(readFileSync('models/'+type+'.stl')))
        assert.equal(await page.textContent('#nprint'),'0')
        await page.click('#ok')
        assert.equal(await page.textContent('#nprint'),'2')
        assert((await page.textContent('#inspector')).includes('5.1 mm 夹口居中时伸出板后 2.05 mm，贴板时最深 2.1 mm，建议留足 3 mm。'))
        assert.match(await page.textContent('#inspector .size'),/14\.55/)
        assert.equal(await page.locator('#cross').count(),0)
        await page.click('[data-color="#769de8"]')
        const colored=page.waitForEvent('download')
        await page.click('#saveClip'+axis)
        const file=await colored
        assert.equal(file.suggestedFilename(),type+'_769de8.3mf')
        const xml=unzipSync(readFileSync(await file.path()))['3D/3dmodel.model']
        assert.match(new TextDecoder().decode(xml),/displaycolor="#769DE8FF"/)
      }
    }
    if(uri==='/studio/')assert.equal(await page.textContent('#nprint'),'27')
    if(uri==='/paper/'){
      assert.equal(await page.textContent('#pcResult'),'162 × 99 × 85.2 mm')
      const pending=page.waitForEvent('download')
      await page.click('#getStl')
      const output=await pending
      assert.equal(digest(readFileSync(await output.path())),digest(readFileSync('samples/paper_150x90x65.stl')))
    }
    console.log(uri,r.status(),r.headers()['content-encoding']||'identity',htmlSha256.slice(0,12))
  }
  await page.setViewportSize({width:390,height:844})
  await page.goto(base+'/#fit')
  for(const [button,ext] of [['#fitStl','stl'],['#fitProject','3mf']]){
    const wait=page.waitForEvent('download')
    await page.click(button)
    const file=await wait,name='board_straight.'+ext
    assert.equal(file.suggestedFilename(),name)
    assert.equal(digest(readFileSync(await file.path())),digest(readFileSync('samples/straight-two/'+name)))
    assert.equal(await page.textContent('#nprint'),'0')
  }
  await page.click('#ok')
  await page.goto(base+'/#clips')
  await page.reload()
  await page.waitForSelector('#library.open [data-type=clipv]')
  assert.deepEqual(await page.locator('#list .tile').evaluateAll(nodes=>nodes.map(n=>n.dataset.type)),['cliph','clipv'])
  await page.click('#list [data-type=clipv]')
  assert(await page.locator('#clipVStl').isVisible())
  assert.deepEqual(errors,[])
  console.log('入口、文件完整性、源码隔离、浏览器渲染与 STL、3MF 单件下载通过')
}finally{
  if(browser)await browser.close()
  if(server)server.close()
}
