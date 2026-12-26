import * as T from 'three'
import {V,model,clean} from './furniture.js'
import {loadProps} from './details.js'
import {examplePack,packFields,paperSpec} from './paper.js'
import {catalog,byId,resizePaper,item,autoPlace,placedState} from './rules.js'
import {partFile,download} from './export.js'

const $=key=>document.getElementById(key)
const preset=[examplePack,[180,112,74]]
const colors=['#e58a59','#266a6b','#8ab8a8','#436dce','#f2ba56','#474e60']
const drawing=`<svg viewBox="0 0 300 105" role="img" aria-label="纸包平放，抽口朝上，长边为长，短边为宽，桌面到顶面为高">
  <g stroke="#82a4dc" stroke-linejoin="round" stroke-width="1.4">
    <path d="M57 33 116 10 241 26 184 51Z" fill="#eef5ff"/>
    <path d="M57 33 184 51 184 83 57 64Z" fill="#dceaff"/>
    <path d="M184 51 241 26 241 58 184 83Z" fill="#bbd4fa"/>
    <ellipse cx="146" cy="30" rx="37" ry="5" transform="rotate(8 146 30)" fill="#fff"/>
    <path d="M50 32h-10m5 0v32m-5 0h10m6 6-1 9m0-5 126 19m0-5v9m9-9 4 7m-2-4 57-25m-2-4 4 8" stroke="#5677aa" fill="none"/>
  </g>
  <g font-size="12" text-anchor="middle" font-weight="600" fill="#315991" transform="translate(0 -2)">
    <text x="26" y="54">高</text><text x="114" y="102">长</text><text x="231" y="97">宽</text>
  </g></svg>`

// 独立预览复用实际打印网格，只在参数变化或用户拖动时绘制。
function preview(el){
  const r=new T.WebGLRenderer({canvas:el,antialias:true,alpha:true,preserveDrawingBuffer:true})
  r.setPixelRatio(Math.min(devicePixelRatio*1.25,2))
  const scene=new T.Scene(),cam=new T.OrthographicCamera(-1,1,1,-1,1,3000)
  const light=new T.DirectionalLight(0xfffafa,2.15),fill=new T.DirectionalLight(0xdce9ff,.83)
  light.position.set(370,540,360);fill.position.set(-480,250,-220)
  light.castShadow=true;light.shadow.mapSize.set(1024,1024)
  Object.assign(light.shadow.camera,{left:-240,right:240,top:240,bottom:-240,near:100,far:1500})
  light.shadow.camera.updateProjectionMatrix()
  light.shadow.bias=-.00012;light.shadow.normalBias=.18
  r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap
  const plane=new T.Mesh(new T.PlaneGeometry(1500,1500),new T.ShadowMaterial({opacity:.105}))
  plane.rotation.x=-Math.PI/2;plane.receiveShadow=true
  scene.add(plane,new T.HemisphereLight(0xffffff,0xe5e8f3,1.72),light,fill)
  let o,part,az=.52,alt=.39,mode='load',pointer,span=200,height,dead=false
  function paint(){
    if(!part||dead)return
    const w=el.clientWidth,h=el.clientHeight
    if(!w||!h)return
    r.setSize(w,h,false)
    cam.right=Math.max(span/2,height*w/(2*h));cam.left=-cam.right
    cam.top=cam.right*h/w;cam.bottom=-cam.top
    cam.position.copy(V(Math.sin(az)*Math.cos(alt),Math.sin(alt),Math.cos(az)*Math.cos(alt)).multiplyScalar(850))
    cam.lookAt(0,0,0);cam.updateProjectionMatrix()
    light.position.set(520*Math.sin(az+.81),510,520*Math.cos(az+.81))
    fill.position.set(450*Math.sin(az-1.6),160,450*Math.cos(az-1.6))
    r.render(scene,cam)
  }
  const watch=new ResizeObserver(paint)
  watch.observe(el)
  function set(obj){
    o=obj
    if(part)clean(part)
    part=model(o)
    if(mode==='load')loadProps(part,o)
    const {bounds:[a,b],size:[w,d,h]}=paperSpec(o.pack)
    part.position.set(0,-(a[1]+b[1])/2,-(a[2]+b[2])/2)
    plane.position.y=-h/2-.2
    scene.add(part)
    span=Math.max(w*1.37+d*.47,d*1.55,h*1.38)
    height=Math.max(h*1.32+Math.hypot(w,d)*.43,w*.94,d*1.2)
    paint()
  }
  el.onpointerdown=e=>{pointer=[e.clientX,e.clientY];el.setPointerCapture(e.pointerId)}
  el.onpointermove=e=>{
    if(!pointer)return
    az-=(e.clientX-pointer[0])*.013
    alt=Math.min(1.5,Math.max(-1.42,alt+(e.clientY-pointer[1])*.012))
    plane.visible=alt>0
    pointer=[e.clientX,e.clientY];paint()
  }
  el.onlostpointercapture=el.onpointerup=el.onpointercancel=()=>pointer=null
  return {set,view(key){
    mode=key;az=key==='back'?Math.PI-.68:.52;alt=key==='back'?.21:.39
    plane.visible=true
    if(o)set(o)
  },dispose(){
    dead=true;watch.disconnect()
    if(part)clean(part)
    clean(plane);light.shadow.dispose();r.dispose();r.forceContextLoss()
  }}
}
export function paperDialog(state,current,openBox,apply){
  const start=current?.pack||examplePack
  let scale=10,shade=current?.color||catalog.paper.color,tinted=current?.tint||false
  const candidate=current||item('paper')
  let draft=null,plan=null
  const hasBoard=state.items.some(v=>v.type==='board')
  function propose(){
    if(current){
      const o=resizePaper(state,draft,draft.pack)
      if(o)return {o,next:placedState(state,o)}
    }else{
      let temp=state
      if(!hasBoard){
        const board=autoPlace(state,item('board'))
        if(!board)return
        temp=placedState(state,board)
      }
      const o=autoPlace(temp,draft)
      if(o)return {o,next:placedState(temp,o)}
    }
  }
  openBox('定制壁挂抽纸盒',`<div id="paperSettings">
    <div class="pcStage">
      <div id="pcViews" class="seg"><button type="button" class="active" data-pv="load">装入效果</button><button type="button" data-pv="empty">空盒</button><button type="button" data-pv="back">背面挂钩</button></div>
      <canvas id="pcCanvas" aria-label="可旋转的定制模型"></canvas>
      <span class="pcHint">拖动旋转查看</span>
      <div class="pcStats" aria-live="polite"><div><b id="pcResult"></b><small>成品宽 × 高 × 含钩深度</small></div><div id="hookData"></div></div>
    </div>
    <div class="pcControls">
      <div class="row"><b>实测纸包尺寸</b><div class="seg" id="units"><button class="active" type="button" data-scale="10">厘米</button><button type="button" data-scale="1">毫米</button></div></div>
      <div class="pcDrawing">${drawing}</div>
      <div class="pcGuide">抽纸口朝上平放。量整包外缘，留量自动添加。</div>
      <div id="packInputs">${packFields.map(([label],i)=>`<label>${label}<span></span><input type="number" inputmode="decimal" id="pack${i}" required autocomplete="off"></label>`).join('')}</div>
      <div id="heightHint"></div>
      <div class="presets">${preset.map((p,i)=>`<button type="button" data-example="${i}"></button>`).join('')}</div>
      <div class="row pcTone"><b>盒身颜色</b><div class="swatches">${colors.map(c=>`<button type="button" data-tone="${c}" style="--c:${c}" title="${c}"></button>`).join('')}<label title="自定义色"><input type="color" id="pcColor" aria-label="自定义盒身颜色"></label></div></div>
      <div id="pcPlace"></div>
    </div>
    </div>`,()=>{
      if(!draft||!plan)return false
      apply(plan.next,plan.o)
    },current?'应用尺寸':'添加到工位')
  const modal=$('modal'),buttons=$('dlgBtns'),filebar=document.createElement('div')
  filebar.id='paperFiles'
  filebar.innerHTML='<button type="button" id="getStl">下载 STL</button><button type="button" id="get3mf">彩色 3MF</button>'
  buttons.prepend(filebar)
  $('close').blur()
  const view=preview($('pcCanvas')),inputs=packFields.map((_,i)=>$('pack'+i))
  const choice=sel=>modal.querySelectorAll(sel)
  modal.addEventListener('close',()=>{
    view.dispose();filebar.remove();$('ok').disabled=false
  },{once:true})
  const read=()=>inputs.map(el=>Math.round(el.valueAsNumber*scale*1e6)/1e6)
  function units(pack){
    const unit=scale===1?'mm':'cm'
    inputs.forEach((el,i)=>{
      const [,min,max]=packFields[i]
      el.min=min/scale;el.max=max/scale;el.step=1/scale
      el.value=Number.isFinite(pack[i])?pack[i]/scale:''
      el.parentElement.querySelector('span').textContent=unit
    })
    choice('[data-scale]').forEach(el=>el.classList.toggle('active',+el.dataset.scale===scale))
    choice('[data-example]').forEach(el=>el.textContent=preset[el.dataset.example].map(v=>v/scale).join(' × ')+' '+unit)
  }
  function rebuild(){
    const pack=read(),hint=$('heightHint')
    const validInput=inputs.every(el=>el.value!==''&&Number.isFinite(el.valueAsNumber))
    draft=plan=null
    $('error').textContent=''
    $('pcColor').value=shade
    choice('[data-tone]').forEach(el=>el.classList.toggle('active',el.dataset.tone===shade.toLowerCase()))
    hint.textContent=!current?.pack&&pack[2]===65?'高度 '+(65/scale)+(scale===1?' mm':' cm')+' 为示例，请按实测值修改。':'尺寸精确到 1 mm，纸包厚度对应挂起后的前后深度。'
    try{
      if(!validInput)throw Error('请补全三个尺寸。')
      for(const [i,[label,lo,hi]] of packFields.entries()){
        if(pack[i]<lo||pack[i]>hi)throw Error('纸包的'+label+'需在 '+lo/scale+'–'+hi/scale+(scale===1?' mm':' cm')+' 之间。')
      }
      const {pegs,size:[w,d,h]}=paperSpec(pack)
      draft={...candidate,pack,color:shade,tint:tinted}
      view.set(draft)
      $('pcResult').textContent=[w,h,d].join(' × ')+' mm'
      $('hookData').innerHTML=`<b>${pegs.length} 个挂钩</b><small>孔距 ${pegs[1]-pegs[0]} mm</small>`
      plan=propose()
      const note=$('pcPlace')
      note.classList.toggle('busy',!plan)
      if(plan){
        const {o}=plan
        const side=byId(plan.next,o.parent).wall==='side'?'侧桌':'主桌'
        note.textContent=(hasBoard?(o.peer?'跨板安装':'单板安装'):'将一并添加洞洞板')+' · '+side+' · 距板顶 '+(-o.hy)+' mm'
      }else note.textContent='当前孔位空间不足。可以单独下载，或腾出位置后再添加。'
    }catch(e){
      draft=null
      $('pcPlace').textContent='';$('error').textContent=e.message
      $('pcResult').textContent='请检查输入';$('hookData').textContent=''
    }
    $('pcCanvas').style.opacity=draft?'1':'.25'
    $('ok').disabled=!plan
    $('getStl').disabled=$('get3mf').disabled=!draft
  }
  function save(tint){
    if(!draft)return
    const out=partFile({...draft,tint})
    download(out.filename,out.bytes)
  }
  $('getStl').onclick=()=>save(false)
  $('get3mf').onclick=()=>save(true)
  choice('[data-pv]').forEach(btn=>btn.onclick=()=>{
    choice('[data-pv]').forEach(v=>v.classList.toggle('active',v===btn))
    view.view(btn.dataset.pv)
  })
  choice('[data-tone]').forEach(btn=>btn.onclick=()=>{shade=btn.dataset.tone;tinted=true;rebuild()})
  $('pcColor').oninput=e=>{shade=e.target.value;tinted=true;rebuild()}
  choice('[data-scale]').forEach(btn=>btn.onclick=()=>{
    const now=read();scale=+btn.dataset.scale;units(now);rebuild()
  })
  choice('[data-example]').forEach(btn=>btn.onclick=()=>{units(preset[btn.dataset.example]);rebuild()})
  for(const input of inputs)input.oninput=rebuild
  units(start);rebuild()
}
