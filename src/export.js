import {strToU8 as utf, unzlibSync,zipSync} from 'fflate'
import {assembly} from './assembly.js'
import {catalog,printable,spec} from './rules.js'
import {paperSpec} from './paper.js'
import {paperMesh} from './paperMesh.js'
import {badgeAccent,badgeMeshes} from './badge.js'
import badgeProfile from './badgeH2D.json' with {type:'json'}

// 固定款保留原始二进制 STL。定制纸盒按纸包的长、宽、高（整数 mm）共同索引。
const packed=__STLS__, fixed=new Map(), custom=new Map(), cacheLimit=6
function modelId(type,pack){
  if(type!=='paper'||pack===undefined)return type
  paperSpec(pack) // 在查缓存前验证，避免错误的字符串尺寸命中已有网格。
  return type+'_'+pack.join('x')
}

// STL 每个面重复写入三个 float32 顶点，法线也必须由量化后的实际三角形计算。
function binarySTL(id,v,f){
  const bytes=new Uint8Array(84+50*(f.length/3)), view=new DataView(bytes.buffer)
  bytes.set(utf('Desk Studio / '+id+' / mm'))
  view.setUint32(80,f.length/3,true)
  let at=84
  const put=n=>{view.setFloat32(at,n,true);at+=4}
  for(let i=0;i<f.length;i+=3){
    const a=3*f[i],b=3*f[i+1],c=3*f[i+2]
    const ux=v[b]-v[a],uy=v[b+1]-v[a+1],uz=v[b+2]-v[a+2]
    const vx=v[c]-v[a],vy=v[c+1]-v[a+1],vz=v[c+2]-v[a+2]
    const x=uy*vz-uz*vy,y=uz*vx-ux*vz,z=ux*vy-uy*vx
    const length=Math.hypot(x,y,z)
    if(!Number.isFinite(length)||!length)throw Error('纸盒存在无效三角面，请检查尺寸')
    put(x/length);put(y/length);put(z/length)
    for(let j=0;j<3;j++){
      const p=3*f[i+j]
      put(v[p]);put(v[p+1]);put(v[p+2])
    }
    at+=2 // 属性字节数为 0
  }
  return bytes
}

export function mesh(type,pack){
  const id=modelId(type,pack)
  if(id!==type){
    let part=custom.get(id)
    if(part)custom.delete(id)
    else{
      const raw=paperMesh(pack), positions=raw.positions.map(Math.fround), indices=raw.indices
      // 预览及 3MF 直接使用共享顶点，只有请求无色文件时才分配 STL。
      let bytes
      part={positions,indices,get bytes(){return bytes??=binarySTL(id,positions,indices)}}
    }
    custom.set(id,part)
    if(custom.size>cacheLimit)custom.delete(custom.keys().next().value)
    return part
  }
  if(fixed.has(type))return fixed.get(type)
  if(!Object.hasOwn(packed,type))throw Error('没有可打印的模型文件')
  const bytes=unzlibSync(Uint8Array.from(atob(packed[type]),c=>c.charCodeAt(0)))
  const data=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength)
  const n=data.getUint32(80,true),positions=[],indices=[],seen=new Map()
  for(let i=0;i<n;i++)for(let j=0;j<3;j++){
    const offset=96+50*i+12*j
    const p=[0,4,8].map(k=>data.getFloat32(offset+k,true))
    const key=p.join(',')
    if(!seen.has(key)){seen.set(key,positions.length/3);positions.push(...p)}
    indices.push(seen.get(key))
  }
  const part={bytes,positions,indices}
  fixed.set(type,part)
  return part
}

function variant(o,usePreviewColors){
  const {type}=o
  if(!Object.hasOwn(catalog,type)||catalog[type].kind==='prop')throw Error('请选择可打印的模型')
  const pack=type==='paper'?o.pack:undefined, id=modelId(type,pack)
  const tint=o.tint||usePreviewColors, color=o.color??catalog[type].color
  if(tint&&!/^#[0-9a-f]{6}$/i.test(color))throw Error('无效的模型颜色')
  const filename=id+(tint?'_'+color.slice(1).toLowerCase()+'.3mf':'.stl')
  const accent=tint&&type==='novosns'?badgeAccent(color):undefined
  return {type,pack:pack?.slice(),filename,color:tint?color.toUpperCase():'默认',accent}
}

export function groups(state){
  const map=new Map()
  for(const o of printable(state)){
    const part=variant(o,state.usePreviewColors),filename='models/'+part.filename
    if(!map.has(filename))map.set(filename,{...part,filename,count:0})
    map.get(filename).count++
  }
  return [...map.values()]
}
const xml='<?xml version="1.0" encoding="UTF-8"?>'
function meshXML({positions:v,indices:f}){
  // 共享顶点按 STL 的浮点原值索引，避免四舍五入合并短边。
  const parts=['<mesh><vertices>']
  for(let i=0;i<v.length;i+=3)parts.push(`<vertex x="${v[i]}" y="${v[i+1]}" z="${v[i+2]}"/>`)
  parts.push('</vertices><triangles>')
  for(let i=0;i<f.length;i+=3)parts.push(`<triangle v1="${f[i]}" v2="${f[i+1]}" v3="${f[i+2]}"/>`)
  parts.push('</triangles></mesh>')
  return parts.join('')
}
const core='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
const escapeXML=s=>s.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const metadata=(k,v)=>`<metadata key="${k}" value="${v}"/>`
const partTitle=({type,pack})=>escapeXML(spec({type,pack}).name+(pack?' '+pack.join(' × ')+' mm':''))

// 118 × 36 mm 铭牌，字面贴床。两个闭合零件共享打印坐标，只让父物体居中。
function badgeProject(group){
  const {type,color,accent}=group,title=partTitle(group)
  const [w,h]=spec(group).size
  const [bedW,bedH]=badgeProfile.printable_area[2].split('x').map(Number)
  const colors=[color,accent],names=['牌面','凹字、图标与背扣']
  const parts=badgeMeshes(mesh(type)).map((geometry,i)=>({geometry,id:i+1,name:names[i]}))
  const resources=parts.map(({geometry,id,name})=>
    `<object id="${id}" name="${name}" type="model" pid="4" pindex="${id-1}">${meshXML(geometry)}</object>`).join('')
  const components=parts.map(({id})=>`<component objectid="${id}"/>`).join('')
  // 1、2 为工程耗材编号。实际供料槽位在打印前核对。
  const volumes=parts.map(({id,name})=>
    `<part id="${id}" subtype="normal_part">${metadata('name',name)}${metadata('extruder',id)}</part>`).join('')
  const model=`<model unit="millimeter" xml:lang="zh-CN" xmlns="${core}" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">
<metadata name="Application">BambuStudio-${badgeProfile.version}</metadata>
<metadata name="BambuStudio:3mfVersion">1</metadata><metadata name="Title">${title}</metadata><resources>
<basematerials id="4">${colors.map(c=>`<base name="${c}" displaycolor="${c}FF"/>`).join('')}</basematerials>
${resources}
<object id="3" name="${title}" type="model"><components>${components}</components></object>
</resources><build><item objectid="3" transform="1 0 0 0 1 0 0 0 1 ${(bedW-w)/2} ${(bedH-h)/2} 0"/></build></model>`
  const config=`<config>
<object id="3">${metadata('name',title)}${metadata('extruder',1)}
${volumes}
</object><plate>${metadata('plater_id',1)}${metadata('locked','false')}
<model_instance>${metadata('object_id',3)}${metadata('instance_id',0)}${metadata('identify_id',1)}</model_instance>
</plate></config>`
  return modelZip(model,{
    'Metadata/model_settings.config':utf(xml+config),
    'Metadata/project_settings.config':utf(JSON.stringify({...badgeProfile,filament_colour:colors}))
  })
}

function colorModel(group){
  const {type,pack,color,accent}=group
  if(accent)return badgeProject(group)
  return modelZip(`<model unit="millimeter" xml:lang="zh-CN" xmlns="${core}"><metadata name="Title">${partTitle(group)}</metadata><resources>
  <basematerials id="1"><base name="${color}" displaycolor="${color}FF"/></basematerials>
  <object id="2" name="${modelId(type,pack)}" type="model" pid="1" pindex="0">${meshXML(mesh(type,pack))}</object></resources><build><item objectid="2"/></build></model>`)
}

function modelZip(model,settings){
  return zipSync({
    '[Content_Types].xml':utf(xml+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'+(settings?'<Default Extension="config" ContentType="application/octet-stream"/>':'')+'</Types>'),
    '_rels/.rels':utf(xml+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'),
    '3D/3dmodel.model':utf(xml+model),...settings
  })
}
function partBytes(part){
  return part.color==='默认'?mesh(part.type,part.pack).bytes:colorModel(part)
}
export function partFile(o,usePreviewColors=false){
  const part=variant(o,usePreviewColors)
  return {filename:part.filename,bytes:partBytes(part)}
}
export function printPackage(s){
  const files={'layout.json':utf(JSON.stringify(s,null,2)),'assembly.svg':utf(assembly(s))}
  const rows=[['型号','名称','数量','颜色','文件','尺寸(mm)','打印提示']]
  for(const part of groups(s)){
    const {type,filename,color,count}=part
    const {name,size,notes}=spec(part)
    files[filename]=partBytes(part)
    rows.push([type,name,count,part.accent?color+' + '+part.accent:color,filename,size.join(' × '),notes])
  }
  files['manifest.csv']=utf('\ufeff'+rows.map(row=>row.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n'))
  files['README.txt']=utf('按 manifest.csv 的数量打印，打开 assembly.svg 查看挂钩孔位和安装顺序。相同型号、尺寸和颜色共用一个文件。办公摆件只记录在 layout.json。\r\n'+
    '定制抽纸盒文件名中的三个数是纸包长、宽、高，清单中列出的尺寸是打印件外形尺寸，均以 mm 计。\r\n'+
    '打印方向已设好，单位 mm。0.4 mm 喷嘴、0.2 mm 层高、4 圈壁、20% 填充起步，挂件优先 PETG，桌面件可用 PLA。具体支撑看清单。\r\n'+
    (s.items.some(o=>o.type==='cliph'||o.type==='clipv')?'横向和竖向理线夹用 PETG、100% 直线填充，免支撑。板后建议留足 3 mm。先从夹背放入一根外径不超过 4.5 mm 的线，再从正面安装。\r\n':'')+
    (s.items.some(o=>o.type==='shorthook')?'双孔短挂钩用 100% 直线填充，侧放免支撑。上背扣与下定位销一起插入同列相距 40 mm 的两个整孔。\r\n':'')+
    'STL 无色。3MF 包含材料显示色，切片时请核实实际耗材和颜色映射。\r\n'+
    (s.items.some(o=>o.type==='novosns')?'铭牌双色 3MF 请在 Bambu Studio 中打开为项目。耗材 1 打印牌面，耗材 2 打印凹字、图标底面和背扣。字面朝下，翻看底面可见配色。\r\n':'')+
    '洞洞板 240 × 240 × 5 mm，双面直孔。正面贴床，三段背钩钩唇下加支撑。仅用整孔，避开拼缝。先试打单钩和连接片，核实挂轨上方 0.4 mm 余量。板挂件先抬高 7.2 mm，插入后下放。')
  return zipSync(files,{level:5})
}
export function download(name,data,type='application/octet-stream'){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([data],{type}));a.download=name
  document.body.append(a);a.click();a.remove()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
