import * as T from 'three'
import {loadProps} from './details.js'
import {catalog,item} from './rules.js'
import {model,clean,V} from './furniture.js'
// 缩略图从同一份几何离线渲染，不加载网络图片。
const r=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true})
r.setSize(420,300)
r.shadowMap.enabled=true
r.shadowMap.type=T.PCFSoftShadowMap
const scene=new T.Scene(),camera=new T.OrthographicCamera(-140,140,100,-100,1,3500)
scene.add(new T.HemisphereLight(0xffffff,0xd9e1f1,1.63))
const light=new T.DirectionalLight(0xfff8f3,2.32)
light.position.set(-148,510,183)
light.castShadow=true
light.shadow.mapSize.set(1024,1024)
Object.assign(light.shadow.camera,{left:-165,right:165,top:165,bottom:-165,near:20,far:1100})
light.shadow.normalBias=.32
scene.add(light)
const rim=new T.DirectionalLight(0xe3ebff,1.34)
rim.position.set(90,150,-180);scene.add(rim)
const ground=new T.Mesh(new T.PlaneGeometry(1300,1300),new T.ShadowMaterial({opacity:.05}))
ground.receiveShadow=true;ground.rotation.x=-Math.PI/2;scene.add(ground)
const output={}
const views={
  novosns:[.34,.38,1.6],hook:[1.2,.52,.55],shorthook:[1.2,.52,.55],
  board:[.58,.36,1.35],loop:[1.2,.78,.84],
  // 顺着走线方向看进线槽，露出开口与薄背扣。
  cliph:[1.35,.52,.76],clipv:[.6,1.55,.9]
}
for(const key of Object.keys(catalog)){
  const g=model(item(key)),wrap=new T.Group()
  if(['paper','phone','glasses','reel','bits','mail'].includes(key))loadProps(g,item(key))
  const bounds=new T.Box3().setFromObject(g)
  g.position.sub(bounds.getCenter(V()))
  wrap.add(g);scene.add(wrap)
  const view=views[key]??[.78,.82,1.25]
  camera.position.copy(V(...view).normalize().multiplyScalar(1050));camera.lookAt(0,0,0)
  camera.updateMatrixWorld()
  const screen=new T.Box3()
  wrap.updateMatrixWorld()
  wrap.traverse(m=>{
    if(m.isMesh){
      const pts=m.geometry.attributes.position
      const mat=camera.matrixWorldInverse.clone().multiply(m.matrixWorld)
      for(let i=0;i<pts.count;i++)screen.expandByPoint(V().fromBufferAttribute(pts,i).applyMatrix4(mat))
    }
  })
  const size=screen.getSize(V()),center=screen.getCenter(V())
  const scale=Math.min(246/size.x,162/size.y)
  wrap.scale.setScalar(scale)
  wrap.position.copy(V(-center.x*scale,-center.y*scale+1,0).applyQuaternion(camera.quaternion))
  ground.position.y=wrap.position.y-bounds.getSize(V()).y/2*scale-.35
  r.render(scene,camera)
  output[key]=r.domElement.toDataURL('image/webp',.94)
  clean(wrap)
}
window.images=output
