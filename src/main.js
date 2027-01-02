import {paperDialog} from './paperDialog.js'
import {assembly} from './assembly.js'
import {layout} from './layouts.js'
import {Sparkles,Cable,Eye,EyeOff,Layers,Link2,Unlink,Pencil,Undo2,Redo2,FolderOpen,Save,Download,Search,X,Box,Monitor,LayoutTemplate,CircleHelp,Boxes,SlidersHorizontal,Plus,Minus,Scan,Grid2x2,Trash2,MousePointer2,Mouse,Hand,Magnet,ChevronDown,Focus,Copy,RotateCw,Palette,Check,ArrowRightLeft,FlipHorizontal2} from 'lucide'
import thumbs from './thumbs.json'
import fitStl from '../samples/straight-two/board_straight.stl'
import fitProject from '../samples/straight-two/board_straight.3mf'
import {catalog,spec,resizePaper,kind,isDesk,dim,types,byId,clone,fresh,item,joins,printable,validated,example,autoPlace,problem,fields,clamp,railSnap,mountedOn,swapMount,placedState,joinedGroup,canSpan,supports} from './rules.js'
import {stage} from './stage.js'
import {download,printPackage,groups,partFile} from './export.js'

const $=id=>document.getElementById(id)
const icons={Sparkles,Cable,Eye,EyeOff,Layers,Link2,Unlink,Pencil,Undo2,Redo2,FolderOpen,Save,Download,Search,X,Box,Monitor,LayoutTemplate,CircleHelp,Boxes,SlidersHorizontal,Plus,Minus,Scan,Grid2x2,Trash2,MousePointer2,Mouse,Hand,Magnet,ChevronDown,Focus,Copy,RotateCw,Palette,Check,ArrowRightLeft,FlipHorizontal2}
const icon=name=>`<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name].map(([tag,attrs])=>'<'+tag+' '+Object.entries(attrs).map(([k,v])=>k+'="'+v+'"').join(' ')+'/>').join('')}</svg>`
for(const el of document.querySelectorAll('[data-i]'))el.innerHTML=icon(el.dataset.i)
for(const b of document.querySelectorAll('button[title]'))b.setAttribute('aria-label',b.title)
const canvas=$('scene'),panel=$('inspector'),modal=$('modal')
let state=fresh(),selected=null,tab='print',filter='all',back=[],forward=[],drag=null,timer,confirmAction,viewer
function toast(message,ms=2500){
  clearTimeout(timer)
  $('toast').textContent=message;$('toast').hidden=!message
  timer=setTimeout(()=>$('toast').hidden=true,ms)
}
try{viewer=stage(canvas)}
catch(e){toast('无法启动 WebGL 2，请在启用硬件加速的 Chrome 或 Edge 中打开。',1e7);throw e}
function promptBox(title,html,action,ok='确定'){
  modal.querySelector('h2').textContent=title
  $('content').innerHTML=html+'<div class="error" role="alert" id="error"></div>'
  $('ok').textContent=ok;$('cancel').hidden=!action;confirmAction=action
  modal.showModal()
}
$('cancel').onclick=$('close').onclick=()=>modal.close()
modal.onclick=e=>{if(e.target===modal)modal.close()}
$('form').onsubmit=e=>{
  e.preventDefault()
  try{if(confirmAction?.()!==false)modal.close()}
  catch(e){$('error').textContent=e.message}
}
function refreshTabs(){
  const note=$('viewnote')
  note.hidden=!['wall','route'].includes(viewer.mode)
  note.textContent=viewer.mode==='wall'?'收纳墙近景 · 暂时隐藏桌面物品':'滑槽藏线  →  余线绕盘  →  分线梳  →  桌边取线'
  document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===viewer.mode))
}
function look(name){
  if(name==='wall'&&!state.items.some(o=>o.type==='board')){inspire('studio','wall');return}
  const picked=byId(state,selected)
  viewer.view(name,picked?.wall||byId(state,picked?.parent)?.wall)
  refreshTabs()
}
function render(){
  if(!byId(state,selected))selected=null
  if(viewer.mode==='wall'&&!state.items.some(o=>o.type==='board'))viewer.view('all')
  viewer.set(state,selected)
  $('loaded').classList.toggle('on',!state.bare)
  $('loaded').innerHTML=icon(state.bare?'EyeOff':'Eye')
  if($('allowSpan'))$('allowSpan').checked=!state.singleOnly
  $('undo').disabled=!back.length;$('redo').disabled=!forward.length
  $('clear').disabled=!state.items.length
  const n=printable(state).length
  $('nprint').textContent=n;$('nprint').hidden=!n
  $('title').textContent=state.title||'我的工位'
  $('wallView').title=state.items.some(o=>o.type==='board')?'聚焦洞洞板并隐藏前方的摆件':'查看收纳墙示例'
  info();refreshTabs()
}
function commit(next,id=null){
  const err=problem(next)
  if(err){toast(err);return false}
  back.push(state);if(back.length>80)back.shift();forward=[]
  const linked=joins(next).length-joins(state).length
  state=next;selected=id;render()
  if(byId(state,id)?.peer)toast('已跨板安装 · 两侧挂钩分别落在完整孔内')
  else if(linked>0)toast('相邻洞洞板已拼接，清单增加 '+linked+' 个背柱连接片')
  return true
}
function history(from,to){
  if(!from.length)return
  const d=JSON.stringify(state.desk)
  to.push(state);state=from.pop();selected=null
  render()
  if(JSON.stringify(state.desk)!==d)look('all')
}
$('undo').onclick=()=>history(back,forward)
$('redo').onclick=()=>history(forward,back)
function update(o,props){
  const result={...o,...props}
  return commit(placedState(state,result),o.id)
}
function remove(o){
  const count=state.items.filter(a=>mountedOn(a,o.id)).length
  const perform=()=>commit({...state,items:state.items.filter(a=>a.id!==o.id&&!mountedOn(a,o.id))})
  if(count)promptBox('移除洞洞板','将一并移除与这块板连接的 '+count+' 个配件，含跨板配件。另一块板会保留。',perform,'移除')
  else perform()
}
function select(o){selected=o?.id||null;render()}
function focus(o){viewer.focus(o);refreshTabs()}
const directDownload={
  novosns:{label:'铭牌',button:'badgeStl',save:'saveBadge'},
  cliph:{label:'横向理线夹',button:'clipHStl',save:'saveClipH'},
  clipv:{label:'竖向理线夹',button:'clipVStl',save:'saveClipV'},
  shorthook:{label:'挂钩',button:'shortHookStl',save:'saveShortHook'}
}
function add(type,copy){
  const o=item(type,copy?{color:copy.color,tint:copy.tint,r:copy.r,portrait:copy.portrait,...(copy.pack?{pack:copy.pack.slice()}:{})}:{}),placed=autoPlace(state,o,selected)
  if(placed){
    $('library').classList.remove('open')
    commit({...state,items:[...state.items,placed]},o.id)
    if(viewer.mode==='wall'&&kind(o)==='peg')look('wall')
    else if(viewer.mode!=='all')look('all')
  }else if(kind(o)==='peg'&&!state.items.some(p=>p.type==='board')){
    if(type==='paper'||type==='bridge'||directDownload[type])offerBoard(o)
    else toast('请先把洞洞板放到任一侧滑槽上')
  }
  else toast('没有找到合适空位，请腾出空间或手动拖入')
}
function savePart(o,usePreviewColors){
  const part=partFile(o,usePreviewColors)
  download(part.filename,part.bytes)
}
function badgeDownloads(o,bar,projectId,stlId){
  bar.innerHTML=`<button type="button" id="${projectId}">${icon('Download')}双色 3MF</button>
    <button type="button" id="${stlId}">${icon('Download')}单色 STL</button>`
  $(projectId).onclick=()=>savePart(o,true)
  $(stlId).onclick=()=>savePart({...o,tint:false},false)
}
// 试板只用于核对夹口，单独下载，不改变工位、整板或打印清单。
function fitSample(){
  promptBox('双面直孔试板',`<p>72 × 44 × 5 mm · 两面无倒角</p>
    <p>两个 5.32 × 15.32 mm 长圆孔，中心距 40 mm。单孔理线夹用 5.1 mm 夹口，其余板挂件用 5.2 mm。试板不带挂轨。</p>
    <p>平放免支撑。3MF 使用 H2D、0.4 mm 喷嘴、PETG 和 0.2 mm 层高。切片前请核对机型和床温。</p>
    <div class="toolrow"><button type="button" id="fitStl">${icon('Download')}试板 STL</button>
    <button type="button" id="fitProject">${icon('Download')}试板 3MF</button></div>`,null,'关闭')
  $('fitStl').onclick=()=>download('board_straight.stl',fitStl)
  $('fitProject').onclick=()=>download('board_straight.3mf',fitProject)
}
function offerBoard(o,replaceId){
  const direct=directDownload[o.type],c=catalog[o.type]
  const badge=o.type==='novosns'
  const single=direct?`<img src="${thumbs[o.type]}" alt="${c.name}" style="width:210px;display:block;margin:auto"><p>${c.notes}</p>
    ${badge?'<div class="toolrow" id="badgeFiles"></div>':`<button type="button" id="${direct.button}">${icon('Download')}只下载${direct.label} STL</button>`}`:''
  promptBox(direct?c.name:'搭配洞洞板',single+`<p>工位上还没有洞洞板。可一起添加原板和${c.name}，之后能继续拖动。</p>`,()=>{
    const base={...state,items:state.items.filter(p=>p.id!==replaceId)}
    const b=autoPlace(base,item('board'))
    if(!b)throw Error('滑槽没有足够的空间')
    const tmp=placedState(base,b),p=autoPlace(tmp,o,b.id)
    if(!p)throw Error('这块板前有物品遮挡')
    commit(placedState(tmp,p),p.id);look('wall');$('library').classList.remove('open')
  },'一起添加')
  if(badge)badgeDownloads(o,$('badgeFiles'),'badge3mf',direct.button)
  else if(direct)$(direct.button).onclick=()=>savePart(o,false)
}
function mountTissue(o){
  const base={...state,items:state.items.filter(p=>p.id!==o.id)}
  const paper=item('paper'),match=autoPlace(base,paper)
  if(match){commit(placedState(base,match),match.id);look('wall')}
  else if(!base.items.some(p=>p.type==='board'))offerBoard(paper,o.id)
  else toast('请为抽纸盒留出至少 198 × 122 mm 的挂板空间')
}
function configurePaper(o){
  paperDialog(state,o,promptBox,(next,paper)=>{
    if(!commit(next,paper.id))return
    $('library').classList.remove('open')
    look('wall')
    toast('已按 '+paper.pack.join(' × ')+' mm 生成挂架 · '+spec(paper).pegs.length+' 个挂钩')
  })
}
const collections=[
 ['安装基础',['board','join']],
 ['板挂收纳',['paper','bridge','phone','glasses','bin','bits','mail','shelf','hook','shorthook','novosns']],
 ['理线系统',['cliph','clipv','duct','comb','reel','dock','cable','loop']],
 ['桌面收纳',['rack','tray','stand']]
]
function list(){
  const q=$('query').value.toLowerCase().trim()
  $('filters').hidden=tab==='prop'
  const categories=tab==='prop'?[[types.prop,Object.keys(catalog).filter(k=>catalog[k].kind==='prop')]]:collections
  $('list').innerHTML=tab==='prop'?'<p>摆件仅作布局预览。将桌面抽纸盒拖到板上会同时添加可打印的挂架。</p>':''
  let found=0
  for(const [title,models] of categories){
    const keys=models.filter(k=>{
      const m=catalog[k]
      return (tab==='prop'||filter==='all'||(filter==='wire'?title==='理线系统':m.kind===filter||filter==='rail'&&k==='join'))&&(m.name+k+m.desc).toLowerCase().includes(q)
    })
    if(!keys.length)continue
    found+=keys.length
    const div=document.createElement('section')
    div.innerHTML=`<div class="category"><button class="sectionhead" aria-expanded="true">${title}<small>${keys.length}</small>${icon('ChevronDown')}</button>${title==='板挂收纳'?'<label class="spanToggle" title="关闭后新增或拖动的配件只能落在单板上，已有跨板件保留"><input type="checkbox" id="allowSpan" '+(state.singleOnly?'':'checked')+'>允许跨板</label>':''}</div>
    <div class="tiles">${keys.map(t=>`<button data-type="${t}" title="${catalog[t].desc}" class="tile ${t}"><img src="${thumbs[t]}" draggable="false" alt=""><span>${catalog[t].name}</span>${t==='join'?'<em>自动</em>':'<span class="plus">'+icon('Plus')+'</span>'}${t==='paper'?'<small class="tweak">定制尺寸</small>':''}${title==='理线系统'?'<small>'+({rail:'滑槽',peg:'板挂',desk:'桌面'})[catalog[t].kind]+'</small>':''}</button>`).join('')}</div>`
    const header=div.querySelector('.sectionhead'),tiles=div.lastElementChild
    header.onclick=()=>{tiles.hidden=header.classList.toggle('closed');header.setAttribute('aria-expanded',!tiles.hidden)}
    $('list').append(div)
  }
  if(!found)$('list').innerHTML+='<p>此分类中没有匹配的模型。</p>'
  $('list').scrollTop=0
}
$('list').onchange=e=>{
  if(e.target.id==='allowSpan'){
    const next=clone(state)
    if(e.target.checked)delete next.singleOnly
    else next.singleOnly=true
    commit(next,selected);toast(state.singleOnly?'新放置的配件只吸附到单板':'横向多钩配件可吸附到拼缝两侧')
  }
}
$('filters').onclick=e=>{
  if(!e.target.dataset.group)return
  filter=e.target.dataset.group
  for(const b of $('filters').children)b.classList.toggle('active',b.dataset.group===filter)
  list()
}
$('list').addEventListener('click',e=>{
  const t=e.target.closest('[data-type]')?.dataset.type
  if(!t||e.detail!==0&&blockClick)return
  if(t==='join'){
    promptBox('背柱连接片',`<img src="${thumbs.join}" style="width:150px;display:block;margin:auto"><p>连片 ${catalog.join.size.join(' × ')} mm。${catalog.join.notes}</p><p>将同侧两块洞洞板靠齐，每道板缝自动配 1 件。已配 ${joins(state).length} 件。</p><div class="row">连接片颜色<input aria-label="连接片颜色" type="color" id="joinShade" value="${state.joinColor||catalog.join.color}"><button id="joinReset" type="button">恢复默认</button></div>`,()=>{
      const next=clone(state)
      if($('joinShade').dataset.tinted==='1')next.joinColor=$('joinShade').value
      else delete next.joinColor
      if(next.joinColor!==state.joinColor)commit(next,selected)
    },'完成')
    const shade=$('joinShade')
    shade.dataset.tinted=state.joinColor?'1':'0'
    shade.oninput=()=>shade.dataset.tinted='1'
    $('joinReset').onclick=()=>{shade.value=catalog.join.color;shade.dataset.tinted='0'}
  }else if(t==='paper')configurePaper()
  else add(t)
})
$('categories').onclick=e=>{
  const button=e.target.closest('button')
  if(!button)return
  tab=button.dataset.tab
  document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',b===button))
  $('query').value='';list()
}
$('search').onclick=()=>{
  const q=$('query')
  q.hidden=!q.hidden;if(q.hidden){q.value='';list()}else q.focus()
}
$('query').oninput=list
$('hideLibrary').onclick=()=>$('library').classList.remove('open')
$('showLibrary').onclick=()=>$('library').classList.toggle('open')

const palette=['#f4f1e8','#374253','#769de8','#63b28e','#eab640','#e58b69']
function info(){
  const o=byId(state,selected)
  panel.hidden=!o
  if(!o)return
  const c=spec(o),k=c.kind,desk=isDesk(o),screen=o.type.startsWith('screen')
  const saveId=o.type==='paper'?'savePaper':directDownload[o.type]?.save
  const badge=o.type==='novosns'
  const colorLabel=badge?'牌面颜色':k==='prop'?'摆件颜色':o.tint?'指定颜色 · 3MF':state.usePreviewColors?'预览色 · 3MF':'默认颜色 · STL'
  const location=c.pegY?'距板左 '+(120+o.hx)+' mm · 距顶 '+supports(state,o).map(p=>-p.hy).join(' / ')+' mm':
    k==='peg'?(o.peer?'跨板 · '+c.pegs.length+' 钩 · ':'单板 · ')+o.hx+' / '+(-o.hy)+' mm':k==='rail'?(o.wall==='side'?'侧桌':'主桌')+'滑槽 · 距转角 '+o.u+' mm':'桌面 · '+o.x+' / '+o.z+' mm'
  panel.innerHTML=`<div class="row"><h3>${c.name}</h3><button class="icon" title="取消选择" id="deselect">${icon('X')}</button></div>
  <div class="size">${dim(o).map(v=>+v.toFixed(2)).join(' × ')} mm</div>
  <p>${location}<br>${c.desc}${k==='peg'&&o.type!=='cliph'&&o.type!=='clipv'?' 硬扣夹口 '+c.throat.toFixed(1)+' mm。':''}</p>
  ${o.type==='board'?'<button id="fitSample">'+icon('Download')+'双面直孔试板</button>':''}
  ${o.type==='paper'?`<button id="editPack">${icon('SlidersHorizontal')}按纸包尺寸定制</button>`:''}
  <div class="row"><small>${colorLabel}</small><button id="resetColor" class="textbtn">恢复默认</button></div>
  <div class="swatches">${palette.map(p=>`<button style="--c:${p}" class="${o.tint&&o.color===p?'active':''}" data-color="${p}" title="${p}"></button>`).join('')}<label class="${o.tint&&!palette.includes(o.color)?'active':''}" title="自定义颜色" style="${o.tint&&!palette.includes(o.color)?'background:'+o.color:''}">${icon('Palette')}<input type="color" id="custom" aria-label="自定义颜色" value="${o.color}"></label></div>
  <div class="toolrow">
  <button id="focus">${icon('Focus')}聚焦</button><button id="copy">${icon('Copy')}复制</button>
  <button id="del">${icon('Trash2')}删除</button>
  ${badge?'<div class="toolrow" id="badgeChoices" style="flex-basis:100%"></div>':''}
  ${saveId&&!badge?`<button id="${saveId}" data-save-part>${icon('Download')}下载 ${o.tint||state.usePreviewColors?'3MF':'STL'}</button>`:''}
  ${o.pack?'<button id="originalPaper">恢复原版</button>':''}
  ${o.type==='tissue'?'<button id="hang">'+icon('Layers')+'改为壁挂抽纸盒</button>':''}
  ${k==='peg'&&canSpan(o)?'<button id="cross">'+icon(o.peer?'Unlink':'Link2')+(o.peer?'移回单板':'跨板安装')+'</button>':''}
  ${o.type==='board'&&joinedGroup(state,o.id).size>1?'<small class="muted">跨板配件连接的板会一起移动</small>':''}
  ${desk?'<button id="rotate">'+icon('RotateCw')+'旋转 90°</button>':''}
  ${screen?'<button id="portrait">'+icon('FlipHorizontal2')+(o.portrait?'切换横屏':'切换竖屏')+'</button>':''}
  ${k==='rail'?'<button id="swap">'+icon('ArrowRightLeft')+'移至'+(o.wall==='side'?'主桌':'侧桌')+'滑槽</button>':''}
  </div>`
  if(o.type==='board')$('fitSample').onclick=fitSample
  $('deselect').onclick=()=>select(null)
  $('resetColor').onclick=()=>update(o,{color:c.color,tint:false})
  panel.querySelectorAll('[data-color]').forEach(el=>el.onclick=()=>update(o,{color:el.dataset.color,tint:true}))
  $('custom').onchange=e=>update(o,{color:e.target.value,tint:true})
  $('focus').onclick=()=>focus(o);$('copy').onclick=()=>add(o.type,o)
  $('del').onclick=()=>remove(o)
  const single=panel.querySelector('[data-save-part]')
  if(single)single.onclick=()=>savePart(o,state.usePreviewColors)
  if(badge)badgeDownloads(o,$('badgeChoices'),saveId,'saveBadgeStl')
  if($('editPack')){
    $('editPack').onclick=()=>configurePaper(o)
    if($('originalPaper'))$('originalPaper').onclick=()=>{
      const original=resizePaper(state,o,undefined)
      if(original)commit(placedState(state,original),o.id)
      else toast('原版挂架需要更大的安装空间，请移开相邻物品')
    }
  }
  if($('hang'))$('hang').onclick=()=>mountTissue(o)
  if($('cross'))$('cross').onclick=()=>{
    if(!o.peer&&state.singleOnly){toast('请先开启模型库中的「允许跨板」');return}
    const next=swapMount(state,o)
    if(next){commit(placedState(state,next),o.id);look('wall')}
    else toast(o.peer?'单板没有足够空位':'请把两块板靠齐，并为挂钩留出完整孔位')
  }
  if(desk)$('rotate').onclick=()=>update(o,{r:(o.r+1)%4})
  if(screen)$('portrait').onclick=()=>update(o,{portrait:!o.portrait})
  if(k==='rail')$('swap').onclick=()=>{
    const next=railSnap(state,o,o.wall==='side'?'main':'side',o.u,true)
    if(next){update(o,next);look('all')}else toast('另一侧没有空位')
  }
}
let blockClick=false
function startDrag(e,o,fromList){
  drag={o,fromList,x:e.clientX,y:e.clientY,delta:fromList?{}:viewer.offset(e,o),moving:false,pointer:e.pointerId}
}
$('list').addEventListener('pointerdown',e=>{
  blockClick=false
  const t=e.target.closest('[data-type]')?.dataset.type
  if(!t||e.button!==0||t==='join')return
  startDrag(e,item(t),true)
})
canvas.oncontextmenu=e=>e.preventDefault()
canvas.addEventListener('wheel',e=>{
  e.preventDefault();viewer.zoom(Math.exp(-clamp(e.deltaY,-150,150)*.0019),e);refreshTabs()
},{passive:false})
let pinch=null
const fingers=new Map()
canvas.onpointerdown=e=>{
  $('library').classList.remove('open')
  canvas.setPointerCapture(e.pointerId)
  if(e.pointerType==='touch'){
    fingers.set(e.pointerId,[e.clientX,e.clientY])
    if(fingers.size===2){finish(true);pinch=pinchData();return}
  }
  const o=e.button===0&&!e.shiftKey?viewer.pick(e):null
  if(o)startDrag(e,o,false)
  else drag={x:e.clientX,y:e.clientY,pointer:e.pointerId,mode:e.button===0&&!e.shiftKey?'rotate':'pan'}
}
function pinchData(){
  const [[x,y],[u,v]]=[...fingers.values()]
  return {x:(x+u)/2,y:(y+v)/2,d:Math.hypot(x-u,y-v)}
}
const hint=o=>kind(o)==='peg'?'吸附到洞洞板孔位':kind(o)==='rail'?'吸附到滑槽':'吸附到桌面'
function frame(o){return placedState(state,o)}
window.addEventListener('pointermove',e=>{
  if(fingers.has(e.pointerId))fingers.set(e.pointerId,[e.clientX,e.clientY])
  if(pinch&&fingers.size>=2){
    const a=pinchData();viewer.zoom(a.d/Math.max(1,pinch.d));viewer.pan(a.x-pinch.x,a.y-pinch.y);pinch=a;refreshTabs();return
  }
  if(!drag||drag.pointer!==e.pointerId)return
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y
  if(!drag.moving&&Math.hypot(dx,dy)<5)return
  drag.moving=true
  if(drag.mode){
    canvas.style.cursor='grabbing';viewer[drag.mode](dx,dy);drag.x=e.clientX;drag.y=e.clientY;refreshTabs();return
  }
  blockClick=true;canvas.style.cursor='grabbing';panel.hidden=true
  if(drag.fromList&&e.pointerType==='touch')$('library').classList.remove('open')
  const o=drag.o
  drag.next=null
  if(o.type==='tissue'){
    const base={...state,items:state.items.filter(p=>p.id!==o.id)}
    drag.next=viewer.drop(base,{...item('paper'),id:o.id},e,{})
  }
  if(!drag.next)drag.next=viewer.drop(state,o,e,drag.delta)
  viewer.set(drag.next?frame(drag.next):state,drag.next?.id,o)
  const tag=$('dragtag'),b=canvas.getBoundingClientRect()
  tag.hidden=false;tag.style.left=clamp(e.clientX-b.left+14,8,b.width-172)+'px';tag.style.top=clamp(e.clientY-b.top+16,10,b.height-50)+'px'
  tag.textContent=drag.next?(drag.next.type!==o.type?'改为可打印壁挂抽纸盒':drag.next.peer?'跨板 · '+spec(drag.next).pegs.length+' 钩已对齐':hint(o)):'移到可用位置'
  tag.style.background=drag.next?'#2563eb':'#606b7a'
})
function finish(cancel=false){
  if(!drag)return
  const d=drag;drag=null;canvas.style.cursor='';$('dragtag').hidden=true
  if(cancel){render();return}
  if(d.mode){if(!d.moving&&d.mode==='rotate')select(null);return}
  if(!d.moving){if(!d.fromList)select(d.o);return}
  if(d.next)commit(frame(d.next),d.next.id)
  else{
    render()
    toast(kind(d.o)==='peg'?'请拖到洞洞板的空闲孔位':kind(d.o)==='rail'?'滑槽空间不足，试试另一段':'请留在桌面内，并避开已有物品')
  }
}
window.addEventListener('pointerup',e=>{
  fingers.delete(e.pointerId);if(fingers.size<2)pinch=null
  if(drag?.pointer===e.pointerId)finish()
})
window.addEventListener('pointercancel',e=>{fingers.delete(e.pointerId);pinch=null;finish(true)})
window.addEventListener('blur',()=>{fingers.clear();pinch=null;finish(true)})
canvas.ondblclick=e=>{const o=viewer.pick(e);if(o){select(o);focus(o)}else look('all')}
$('views').onclick=e=>{const b=e.target.closest('button');if(b)look(b.dataset.view)}
$('fit').onclick=()=>look('all')
$('zoomIn').onclick=()=>{viewer.zoom(1.3);refreshTabs()}
$('zoomOut').onclick=()=>{viewer.zoom(1/1.3);refreshTabs()}
$('loaded').onclick=()=>{
  const next=clone(state)
  if(next.bare)delete next.bare
  else next.bare=true
  commit(next,selected);toast(next.bare?'已隐藏演示物，只看模型':'显示装入效果 · 演示物不计入清单')
}
$('grid').onclick=()=>$('grid').classList.toggle('on',viewer.toggleGrid())
$('clear').onclick=()=>promptBox('清空工位','将移除所有模型，保留工位尺寸。可撤销。',()=>commit({...state,items:[]}),'清空')
$('rename').onclick=()=>{
  promptBox('方案名称','<input id="name" maxlength="32" required>',()=>commit({...state,title:$('name').value.trim()||'我的工位'},selected),'保存')
  $('name').value=$('title').textContent;$('name').select()
}
$('dimensions').onclick=()=>{
  promptBox('工位尺寸',`<p>单位为毫米。默认尺寸可用实测值校准。侧桌总长从内转角量到左端，滑槽高度从桌面量到洞洞板顶边。</p>
  <div id="fields">${fields.map(([k,label,min,max])=>`<label>${label}<input type="number" id="d_${k}" min="${min}" max="${max}" required value="${state.desk[k]}"></label>`).join('')}</div><p>尺寸调整不缩放打印件。若现有摆放超出范围，请先移动对应物品。</p>`,()=>{
    const next=clone(state)
    for(const [k] of fields)next.desk[k]=+$('d_'+k).value
    const err=problem(next);if(err)throw Error(err)
    commit(next);look('all')
  },'应用尺寸')
}
$('help').onclick=()=>{promptBox('操作说明',`<h3>添加与移动</h3><p>点击模型自动找空位，或按住卡片拖入工位。先放洞洞板，再将配件拖到板上。板和配件一起移动，两块板靠齐会自动增加背柱连接片。右侧面板可调色、旋转和删除。</p>
<h3>定制纸盒</h3><p>点击模型库里的壁挂抽纸盒，按整包实测值填写长、宽、高。勾选颜色后可单独下载 3MF，也可直接下载 STL。拖动卡片放置原版，选中挂架后可随时定制。</p>
<h3>跨板与理线</h3><p>把横向多钩件拖到两块贴齐板的中缝，或选中配件后点「跨板安装」。双孔短挂钩用同一块板上的上下两孔。移动一块板时，跨板件连接的各板一起移动。关闭「允许跨板」可限制新摆放。右栏眼睛切换装入效果。线槽支持连排，分线梳与桌上停靠座同向对齐会显示示意线。</p>
<h3>查看细节</h3><p>拖动空白处旋转，滚轮缩放，右键拖动平移。双击物品聚焦，双击空白处恢复全景。触屏可双指缩放。按 Delete 删除选中物，Ctrl Z 撤销。</p>
<h3>带走方案</h3><p>保存配置下载 JSON 文件，导入后可以继续编辑。打印包按型号和颜色合并，默认色导出 STL，指定色导出 3MF。摆件只进入配置。ZIP 中的 assembly.svg 标出安装位置和挂钩孔位。</p><button type="button" id="legacy">载入上一版双屏示例</button>`,null,'知道了')
  $('legacy').onclick=()=>{modal.close();$('example').click()}
}
function inspire(key,view=key==='cables'?'route':'all'){
  const show=()=>{
    commit(layout(key))
    look(view);$('library').classList.remove('open')
    if(key==='cables'){document.querySelector('[data-tab="print"]').click();document.querySelector('[data-group="wire"]').click()}else{document.querySelector('[data-tab="print"]').click();document.querySelector('[data-group="all"]').click()}
    toast(key==='cables'?'线槽连排 540 mm · 五路线头停靠':'已布置收纳墙 · 双击配件查看细节',1750)
  }
  if(state.items.length||JSON.stringify(state.desk)!==JSON.stringify(fresh().desk))
    promptBox('载入'+(key==='cables'?'理线方案':'双屏收纳工位'),'使用默认尺寸替换当前布局。可撤销回到现在的方案。',show,'载入')
  else show()
}
$('studio').onclick=()=>inspire('studio')
$('cables').onclick=()=>inspire('cables')
$('example').onclick=()=>{
  function load(){commit(example());look('all');$('library').classList.remove('open')}
  if(state.items.length||JSON.stringify(state.desk)!==JSON.stringify(fresh().desk))
    promptBox('载入示例布局','将切换到默认尺寸的双屏布局，可撤销回到当前方案。',load,'载入')
  else load()
}
const name=()=>($('title').textContent.replace(/[\\/:*?"<>|]/g,'_').trim()||'我的工位')
$('save').onclick=()=>download(name()+'.json',JSON.stringify(state,null,2),'application/json')
$('open').onclick=()=>$('file').click()
$('file').onchange=async e=>{
  const file=e.target.files[0];e.target.value=''
  if(!file)return
  try{
    if(file.size>2e6)throw Error('配置文件超过 2 MB')
    const data=JSON.parse((await file.text()).replace(/^\ufeff/,''))
    const next=validated(data)
    if(typeof data.title==='string')next.title=data.title.slice(0,32)
    commit(next);look('all');toast('已导入 '+state.items.length+' 个物品')
  }catch(err){toast('未更改当前方案。'+(err instanceof SyntaxError?'请选择有效的 JSON 配置':err.message),4200)}
}
$('export').onclick=()=>{
  const rows=groups(state),count=printable(state).length
  if(!count){toast('请先添加打印模型，办公摆件不计入清单');return}
  const format=rows=>rows.map(({type,color,accent,count,pack})=>{
    const swatch=accent?`linear-gradient(120deg,${color} 50%,${accent} 50%)`:color==='默认'?catalog[type].color:color
    const label=color==='默认'?'STL':color+(accent?' · 双色 3MF':' · 3MF')
    return `<div class="row"><span><i class="dot" style="--c:${swatch}"></i>${catalog[type].name}${pack?' '+pack.join('×'):''}</span><small>${label}　 × ${count}</small></div>`
  }).join('')
  promptBox('打印清单 · '+count+' 件',`<p>相同型号、尺寸和颜色合并为一个文件，按数量打印。办公摆件已排除。</p><label class="option"><input id="previewColors" type="checkbox" ${state.usePreviewColors?'checked':''}>保留全部预览色，统一导出为 3MF</label><details id="diagram"><summary>查看安装定位图</summary><div>${assembly(state)}</div><button type="button" id="saveMap">${icon('Download')}单独保存 SVG</button></details><div id="printRows">${format(rows)}</div><p>ZIP 内含模型、安装定位图、CSV 清单、打印说明和配置。3MF 保存材料显示色，请在切片时核对耗材。${rows.some(a=>a.type==='board')?'洞洞板需要至少 240 × 240 mm 的有效打印面积。':''}</p>`,()=>{
    if($('previewColors').checked!==!!state.usePreviewColors){
      const next=clone(state)
      if($('previewColors').checked)next.usePreviewColors=true
      else delete next.usePreviewColors
      commit(next,selected)
    }
    download(name()+'-打印包.zip',printPackage(state),'application/zip')
    toast('已生成 '+count+' 件模型的打印包')
  },'下载 ZIP')
  $('saveMap').onclick=()=>download(name()+'-安装定位图.svg',assembly(state),'image/svg+xml')
  $('previewColors').onchange=e=>$('printRows').innerHTML=format(groups({...state,usePreviewColors:e.target.checked}))
}
document.addEventListener('keydown',e=>{
  if(modal.open||e.target.tagName==='INPUT')return
  const key=e.key.toLowerCase()
  if(e.ctrlKey||e.metaKey){
    if(['s','z','y','o'].includes(key)){
      e.preventDefault();$(({s:'save',z:e.shiftKey?'redo':'undo',y:'redo',o:'open'})[key]).click()
    }
  }else if(key==='escape'){finish(true);select(null);$('library').classList.remove('open')}
  else if(['delete','backspace'].includes(key)&&selected){e.preventDefault();remove(byId(state,selected))}
})
list();render();look('all')
const entry=location.hash.slice(1)||document.body.dataset.preview
if(entry==='paper')configurePaper()
if(entry==='fit')fitSample()
if(entry==='clips'){
  // 独立分享入口只筛选模型，不自动放置或下载。
  $('query').value='理线夹'
  $('query').hidden=false
  $('filters').querySelector('[data-group=peg]').click()
  $('library').classList.add('open')
}
if(['wall','studio','cables'].includes(entry)){
  inspire(entry==='wall'?'studio':entry,entry==='wall'?'wall':entry==='cables'?'route':'all')
  toast('')
}
