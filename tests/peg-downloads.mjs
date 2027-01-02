// node tests/peg-downloads.mjs [站点URL]。省略 URL 时用本机临时 HTTP 服务。
// 夹口为板前止挡到背舌内侧净距。13 款 5.2 mm，横竖夹 5.1 mm。
// 板厚 5，标准舌厚 3，理线夹舌厚 2，扣颈 4.8 × 3.2，下放 7.2。
// 整板 240 × 240 × 5，含背钩 17.5。5.32 × 15.32 直孔，40 孔距、错开 20。
// 背柱 Ø8 × 6.5，柱心 Ø3 圆通孔，连片孔距 20，每孔 8 条纵筋，筋顶内切 Ø7.92，单位 mm。
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
import { unzipSync, strFromU8 } from 'fflate'

const root=fileURLToPath(new URL('../',import.meta.url))
const url=process.argv[2]||'--local'
mkdirSync(join(root,'tests','out'),{recursive:true})
const read = (...path) => readFileSync(join(root,...path))
const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const manifest = JSON.parse(read('models','manifest.json'))
const oldBoard='e53b746798f22640c653b19cc5fa6793eaa136f8d69b7ad1c6a39892ef02a8f5'
const side=240,pitch=40,step=pitch/2,width=5.32,height=15.32
const depths=[.0001,2.03374,2.5,4.9999]
const pages = {'/':'index.html', '/studio/':'焕新工位.html'}
const out = mkdtempSync(join(root,'tests','out','live-peg-'))
const report = {root,out,pages:{}}
const save = () => writeFileSync(join(out,'results.json'), JSON.stringify(report,null,2))
console.log('下载验收 直孔整板 + 13×5.2 + 2×5.1',out)

// 固定布局仅含型号、位置和默认色。使用网页已有的导入和打印包按钮获取文件。
// 不调用待测目录的 export.js，也不把本地 STL 注入页面。
const positions = {
  bin:[1,20,-60],shelf:[2,20,-120],hook:[2,40,-60],paper:[3,-20,-20],
  phone:[1,0,-160],glasses:[1,-60,-100],reel:[2,-40,-60],comb:[1,-120,-60,2],
  bits:[1,0,-20],mail:[4,0,-60],bridge:[2,80,-160,1],novosns:[1,-120,-220,2],
  shorthook:[1,80,-60],cliph:[1,-80,-20],clipv:[1,80,-20]
}
const accessories=Object.keys(positions),keys=['board','join',...accessories]
const layout = {version:1,title:'背扣验收',
  desk:{width:1600,side:1600,depth:700,wing:600,height:740,rail:400},
  items:[550,790,1030,1337.5].map((u,i)=>({id:'b'+(i+1),type:'board',u,wall:'side',color:'#6488dc',tint:false,r:0}))
}
const boardCount=layout.items.length
const colorFiles=readdirSync(join(root,'models','color'))
const colored={}
for(const key of keys){
  const colors=colorFiles.filter(f=>f.startsWith(key+'_') && /_[0-9a-f]{6}\.3mf$/i.test(f))
  assert.equal(colors.length,1,key+' 默认色不唯一')
  colored[key]=colors[0]
  if(key==='board'||key==='join')continue // 连片由前三块相邻板自动生成
  const [parent,hx,hy,peer]=positions[key]
  layout.items.push({id:'p_'+key,type:key,parent:'b'+parent,hx,hy,...(peer?{peer:'b'+peer}:{}),
    color:'#'+colors[0].slice(-10,-4),tint:false,r:0})
}
const fixture=join(out,'layout.json')
writeFileSync(fixture,JSON.stringify(layout,null,2))

// 循环置换坐标轴，沿指定方向求与所有三角面的交点，合并落在共享边上的重复值。
function intersections(v,axis,x,y){
  const u=(axis+1)%3,w=(axis+2)%3,points=[]
  for(let i=0;i<v.length;i+=9){
    const ax=v[i+u],ay=v[i+w],bx=v[i+3+u]-ax,by=v[i+3+w]-ay,cx=v[i+6+u]-ax,cy=v[i+6+w]-ay
    const det=bx*cy-cx*by
    if(Math.abs(det)<1e-12)continue
    const s=((x-ax)*cy-(y-ay)*cx)/det,t=(bx*(y-ay)-by*(x-ax))/det
    if(s>=-1e-8 && t>=-1e-8 && s+t<=1+1e-8)points.push(v[i+axis]*(1-s-t)+s*v[i+3+axis]+t*v[i+6+axis])
  }
  return points.sort((a,b)=>a-b).filter((p,i,a)=>!i||p-a[i-1]>1e-5)
}

// 打印坐标。每层沿每排和每列穿过孔心，整孔量宽高，半孔量单侧深度及开口高度。
function boardSections(v){
  // 偏离柱心 2 mm，避开中心小孔。旧八边柱在轴线处同样宽 8，须查偏心弦长。
  for(const y of [10,230]){
    const cuts=intersections(v,0,y+2,8)
    for(const x of [10,230])for(const side of [-1,1]){
      assert(cuts.some(p=>Math.abs(p-x-side*Math.sqrt(12))<.004),'下载的整板不是 Ø8 圆背柱')
    }
    // 穿过板面、柱根、柱身和柱端，分别核对直径和偏心弦长，拒绝旧六边孔。
    for(const z of [.0001,5,8,11.4999])for(const dy of [0,.75]){
      const section=intersections(v,0,y+dy,z)
      const half=Math.sqrt(1.5**2-dy**2)
      for(const x of [10,230]){
        const inner=section.filter(p=>Math.abs(p-x)<2)
        assert(inner.length===2 && Math.abs(inner[0]-x+half)<.002 && Math.abs(inner[1]-x-half)<.002,
          `柱心圆孔异常 (${x},${y}) Z=${z}，截线偏移 ${dy}`)
      }
    }
  }
  const range=a=>[Math.min(...a),Math.max(...a)].map(n=>+n.toFixed(6))
  return depths.map(z=>{
    const columns=new Map(),widths=[],halves=[],heights=[]
    for(let x=0;x<=side;x+=step){
      // 半孔取紧邻侧边的截线，避免射线落在板侧面。去掉两端外轮廓交点。
      const inside=Math.min(side-.0001,Math.max(.0001,x))
      columns.set(x,intersections(v,1,z,inside).slice(1,-1))
    }
    for(let y=step;y<side;y+=step){
      const row=intersections(v,0,y,z)
      if(y%pitch){row.unshift(0);row.push(side)} // 用板边补齐半孔的外端
      else{row.shift();row.pop()}
      for(let x=(y+step)%pitch;x<=side;x+=pitch){
        const [l,r]=row.splice(0,2),[t,b]=columns.get(x).splice(0,2)
        const limit=[Math.max(0,x-width/2),Math.min(side,x+width/2),y-height/2,y+height/2]
        assert([l,r,t,b].every((n,i)=>Math.abs(n-limit[i])<.0001),
          `board 孔心 (${x},${y}) Z=${z}，X=[${l},${r}] Y=[${t},${b}]`)
        const spans=x===0||x===side?halves:widths
        spans.push(r-l)
        heights.push(b-t)
      }
      assert.equal(row.length,0,'整板横截线有额外交点')
    }
    for(const col of columns.values())assert.equal(col.length,0,'整板纵截线有额外交点')
    assert.equal(widths.length,60)
    assert.equal(halves.length,12)
    return {z,full:widths.length,half:halves.length,width:range(widths),halfWidth:range(halves),height:range(heights)}
  })
}

// 还原打印坐标至安装态。取穿过舌面与止挡面的射线，在每个扣沿宽度量三次。
function measure(key,bytes,info){
  const n=bytes.readUInt32LE(80),d=info.delta,r=info.rot
  assert.equal(n,info.faces,key+' STL 面数')
  assert.equal(bytes.length,84+n*50,key+' STL 字节数')
  const v=new Float64Array(n*9)
  for(let i=0;i<n;i++)for(let j=0;j<3;j++){
    const p=96+i*50+j*12
    if(key==='board'){
      for(let k=0;k<3;k++)v[i*9+j*3+k]=bytes.readFloatLE(p+4*k)
      continue
    }
    const a=bytes.readFloatLE(p)-d[0],b=bytes.readFloatLE(p+4)-d[1],c=bytes.readFloatLE(p+8)-d[2]
    for(let k=0;k<3;k++)v[i*9+j*3+k]=a*r[0][k]+b*r[1][k]+c*r[2][k]
  }
  if(key==='board')return {sections:boardSections(v)}
  if(key==='join'){
    const cuts=intersections(v,0,0,(info.bounds[0][2]+info.bounds[1][2])/2)
    assert.equal(cuts.length,6)
    const ribs=[cuts[2]-cuts[1],cuts[4]-cuts[3]]
    assert(ribs.every(d=>Math.abs(d-7.92)<.005),'连接片缺少预定高度的防滑筋')
    return {ribs}
  }
  const hits=(x,y)=>intersections(v,2,x,y)
  const clip=key==='cliph'||key==='clipv'
  const goal=clip?5.1:5.2
  assert.equal(info.throat,goal,key+' 清单夹口')
  const readings=[]
  for(const [i,x] of info.pegs.entries()){
    const y=info.pegY?.[i]??0
    if(key==='shorthook'&&y<0)continue
    for(const dx of [-1.1,0,1.1]){
      const [outer,inner,front]=hits(x+dx,y-11.35)
      // 横夹中部为线槽，贴板面在下唇。
      const stop=key==='cliph'?hits(x+dx,y-12.8)[0]:front
      const mouth=stop-inner
      assert(Math.abs(mouth-goal)<0.0001,key+' 夹口实测 '+mouth+'，目标 '+goal)
      assert(Math.abs(inner-outer-(clip?2:3))<0.0001,key+' 背舌厚度')
      readings.push(+mouth.toFixed(6))
    }
  }
  assert(readings.length>0,key+' 未测到夹口')
  return {goal,readings}
}

// STL 与 3MF 均按 float32 顶点比对。单色保留面序，双色铭牌消去两件交界的成对反向封口面。
function compareMesh(key,stl,xml,multi){
  const count=stl.readUInt32LE(80)
  const board=key==='board'?new Float64Array(count*9):null
  const read=(i,j)=>{
    const p=96+50*i+12*j
    return [stl.readFloatLE(p),stl.readFloatLE(p+4),stl.readFloatLE(p+8)]
  }
  const cyclic=([a,b,c])=>[a+'|'+b+'|'+c,b+'|'+c+'|'+a,c+'|'+a+'|'+b].sort()[0]
  const faces=new Set()
  let triangles=0,caps=0,objects=0
  for(const [,mesh] of xml.matchAll(/<mesh>(.*?)<\/mesh>/gs)){
    objects++
    const vv=Array.from(mesh.matchAll(/<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"\/>/g),
      m=>[Math.fround(+m[1]),Math.fround(+m[2]),Math.fround(+m[3])])
    for(const m of mesh.matchAll(/<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"\/>/g)){
      const tri=[vv[+m[1]],vv[+m[2]],vv[+m[3]]]
      if(!multi){
        for(let j=0;j<3;j++){
          const [a,b,c]=read(triangles,j),[x,y,z]=tri[j]
          assert(a===x&&b===y&&c===z,key+' 3MF 与 STL 几何不符，面 '+triangles)
          if(board)board.set(tri[j],triangles*9+j*3)
        }
      }else if(faces.delete(cyclic([tri[2],tri[1],tri[0]]))){
        assert(tri.every(v=>Math.abs(v[2]-.8)<1e-5),'铭牌封口面高度错误')
        caps++
      }else faces.add(cyclic(tri))
      triangles++
    }
  }
  assert.equal(objects,multi?2:1)
  assert.equal(triangles-2*caps,count,key+' 外表面数')
  if(multi){
    assert(caps>0)
    for(let i=0;i<count;i++)assert(faces.delete(cyclic([read(i,0),read(i,1),read(i,2)])),'铭牌分件几何改变')
    assert.equal(faces.size,0)
  }
  return {triangles,caps,external:count,...(board?{sections:boardSections(board)}:{})}
}

function checkColor(key,bytes,filename,stl){
  // ZIP 时间戳可不同。逐成员比 SHA-256，包括实际三角网格、材料、耗材绑定及 build 变换。
  const expected=unzipSync(read('models','color',filename))
  const got=unzipSync(bytes)
  assert.deepEqual(Object.keys(got).sort(),Object.keys(expected).sort(),key+' 3MF 文件结构')
  for(const name in expected)assert.equal(digest(got[name]),digest(expected[name]),key+' 3MF '+name)
  const xml=strFromU8(got['3D/3dmodel.model'])
  assert.equal(xml.match(/<item\s/g)?.length,1,key+' 3MF 成品数量')
  assert(xml.includes('unit="millimeter"') && xml.includes('<triangle '),key+' 3MF 单位或网格异常')
  const colors=[...xml.matchAll(/displaycolor="(#[0-9A-F]{6})FF"/gi)].map(m=>m[1])
  assert.equal(colors[0],'#'+filename.slice(-10,-4).toUpperCase())
  if(key==='novosns'){
    assert.equal(xml.match(/<component\s/g)?.length,2)
    assert.equal(colors.length,2)
    assert.deepEqual(JSON.parse(strFromU8(got['Metadata/project_settings.config'])).filament_colour,colors)
    const parts=strFromU8(got['Metadata/model_settings.config']).match(/<part\s[^>]*>.*?<\/part>/gs)
    assert.equal(parts?.length,2)
    parts.forEach((p,i)=>assert(p.includes('key="extruder" value="'+(i+1)+'"')))
  }else assert.equal(colors.length,1)
  const geometry=compareMesh(key,stl,xml,colors.length===2)
  return {colors,geometry,modelSha256:digest(got['3D/3dmodel.model']),fileSha256:digest(bytes)}
}

async function download(page,folder,entry,color){
  const label=color?'3mf':'stl'
  await page.click('#export')
  await page.locator('#previewColors').setChecked(color)
  const [d]=await Promise.all([page.waitForEvent('download',{timeout:90000}),page.click('#ok',{timeout:90000})])
  const path=join(folder,label+'.zip')
  await d.saveAs(path)
  const archive=readFileSync(path),files=unzipSync(archive)
  entry[label+'ZipSha256']=digest(archive)
  const actual=JSON.parse(strFromU8(files['layout.json']))
  assert.equal(!!actual.usePreviewColors,color)
  assert.deepEqual(actual.items.map(o=>o.type).sort(),layout.items.map(o=>o.type).sort())
  const csv=strFromU8(files['manifest.csv']).split(/\r?\n/)
  const target=join(folder,'models',...(color?['color']:[]))
  mkdirSync(target,{recursive:true})
  for(const key of keys){
    const filename=color?colored[key]:key+'.stl',file='models/'+filename,info=manifest[key]
    assert(files[file],file+' 不在实际下载的 ZIP 中')
    const bytes=Buffer.from(files[file])
    writeFileSync(join(target,filename),bytes)
    const row=csv.find(line=>line.startsWith('"'+key+'",'))
    assert(row?.includes('"'+file+'"')&&row.includes('"'+info.size.join(' × ')+'"')&&row.includes(info.notes),
      key+' 清单型号、尺寸或打印说明与基准不符')
    if(key==='board')assert.equal(row.split('","')[2],String(boardCount),'整板数量')
    if(key==='join')assert.equal(row.split('","')[2],'2','两道板缝各需一片')
    if(color){
      const model=entry.models[key]
      model.mf=checkColor(key,bytes,filename,readFileSync(join(folder,'models',key+'.stl')))
      if(key==='board')assert.deepEqual(model.mf.geometry.sections,model.sections)
    }else{
      const sha256=digest(bytes)
      if(key==='board')assert.notEqual(sha256,oldBoard,'仍为双面扩口旧板')
      assert.equal(sha256,info.sha256,key+' STL 与清单不符')
      assert.equal(sha256,digest(read('models',filename)),key+' STL 与基准不符')
      entry.models[key]={sha256,...measure(key,bytes,info)}
    }
  }
  console.log(entry.path,label,'整板 60 整孔 + 12 半孔，2 件背柱连接片，15 款配件',entry[label+'ZipSha256'].slice(0,16))
  save()
}

// 通过网页控件放置、放大一块空板，便于检查实际 WebGL 渲染的孔口。
async function inspectBoard(page,folder){
  await page.click('#clear')
  await page.click('#ok')
  await page.click('#list [data-type=board]')
  await page.click('#wallView')
  for(let i=0;i<7;i++)await page.click('#zoomIn')
  await page.waitForSelector('#toast',{state:'hidden'})
  await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
  await page.screenshot({path:join(folder,'board-detail.png')})
}

let server,browser
try{
  let base=url.replace(/\/$/,'')
  if(url==='--local'){
    server=createServer((req,res)=>{
      if(!Object.hasOwn(pages,req.url)){res.writeHead(404);res.end();return}
      res.setHeader('Content-Type','text/html; charset=utf-8')
      res.end(read(pages[req.url]))
    })
    await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve))
    base='http://127.0.0.1:'+server.address().port
  }
  assert(/^https?:\/\//.test(base))
  report.base=base
  browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']})
  for(const [route,file] of Object.entries(pages)){
    const folder=join(out,route==='/'?'root':'studio')
    mkdirSync(folder)
    const page=await browser.newPage({viewport:{width:1440,height:940},acceptDownloads:true})
    const entry=report.pages[route]={path:route,models:{},errors:[]}
    page.on('pageerror',e=>entry.errors.push(e.message))
    page.setDefaultTimeout(25000)
    // 独立读取大页摘要，避免 Chrome 调试缓存淘汰响应。下载仍由实际网页生成。
    const source=await page.request.get(base+route,{timeout:60000})
    assert.equal(source.status(),200)
    entry.htmlSha256=digest(await source.body())
    await source.dispose()
    const response=await page.goto(base+route,{timeout:60000})
    assert.equal(response.status(),200)
    assert.equal(entry.htmlSha256,digest(read(file)),file+' 与指定发布文件不同')
    await page.waitForSelector('#list button[data-type=paper]')
    await page.setInputFiles('#file',fixture)
    await page.waitForFunction(()=>document.querySelector('#nprint').textContent==='21')
    await download(page,folder,entry,false)
    await download(page,folder,entry,true)
    await inspectBoard(page,folder)
    const lines=accessories.flatMap(k=>entry.models[k].readings)
    assert.equal(lines.length,90)
    assert.deepEqual(entry.errors,[])
    writeFileSync(join(folder,'models','manifest.json'),JSON.stringify(Object.fromEntries(keys.map(k=>[k,manifest[k]])),null,2))
    console.log(route,'90 条夹口截线',Math.min(...lines).toFixed(4),'-',Math.max(...lines).toFixed(4),
      'mm；铭牌耗材',entry.models.novosns.mf.colors.join(' / '))
    await page.close()
  }
  report.passed=true
}catch(e){
  report.passed=false
  report.error=e.message
  throw e
}finally{
  save()
  if(browser)await browser.close()
  if(server)server.close()
}
