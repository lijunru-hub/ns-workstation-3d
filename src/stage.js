import * as T from 'three'
import {furniture,model,V,shade,clean} from './furniture.js'
import {loadProps,cablePreview} from './details.js'
import {supports,spec,pose,kind,joins,dim,clamp,byId,isDesk,railSnap,pegSnap,deskSnap} from './rules.js'

export function stage(canvas){
  const r=new T.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:true})
  r.setPixelRatio(Math.min(Math.max(devicePixelRatio,1.4),2))
  r.shadowMap.enabled=true
  r.shadowMap.type=T.PCFSoftShadowMap
  const scene=new T.Scene(), cam=new T.OrthographicCamera(-1,1,1,-1,1,20000)
  const ray=new T.Raycaster()
  const key=new T.DirectionalLight(0xfff9ef,1.55)
  key.castShadow=true;key.shadow.mapSize.set(2048,2048)
  Object.assign(key.shadow.camera,{near:100,far:8200})
  key.shadow.bias=-.00018;key.shadow.normalBias=1
  const fill=new T.DirectionalLight(0xe1ebff,.54)
  fill.position.set(1,.8,-.34)
  scene.add(new T.HemisphereLight(0xffffff,0xdce3f0,1.92),key,key.target,fill)
  const grid=new T.Mesh(new T.PlaneGeometry(25000,25000),new T.ShaderMaterial({
    transparent:true,depthWrite:false,side:T.DoubleSide,
    vertexShader:'varying vec3 p;void main(){vec4 v=modelMatrix*vec4(position,1.);p=v.xyz;gl_Position=projectionMatrix*viewMatrix*v;}',
    fragmentShader:`varying vec3 p;
    void main(){
      vec2 xy=p.xz/100.;
      vec2 line=abs(fract(xy-.5)-.5)/max(fwidth(xy),vec2(.001));
      float g=1.-smoothstep(.08,1.2,min(line.x,line.y));
      float fade=1.-smoothstep(850.,3300.,length(p.xz-vec2(850.)));
      gl_FragColor=vec4(.51,.59,.71,.128*g*fade);
    }`}))
  grid.rotation.x=-Math.PI/2;scene.add(grid)
  let harness,cableSig,wallSide
  let state,desk,keyDesk,highlight,guide,request=0,w=1,h=1
  let yaw=.681,elevation=.48,extent=2400,mode='all',center=V(800,-140,800)
  const placed=new Map()
  const axis=document.querySelector('#axis')
  const snaplines=document.querySelector('#snaplines')
  function render(){
    request=0
    cam.left=-extent/2;cam.right=extent/2;cam.top=extent*h/w/2;cam.bottom=-cam.top
    cam.position.copy(V(Math.sin(yaw)*Math.cos(elevation),Math.sin(elevation),Math.cos(yaw)*Math.cos(elevation)).multiplyScalar(7800).add(center))
    cam.lookAt(center);cam.updateProjectionMatrix();cam.updateMatrixWorld()
    // 收纳墙视角隐藏遮挡的摆件，保留每一件真实模型的原位。
    for(const [id,g] of placed){
      const o=byId(state,id)
      g.visible=mode!=='wall'||!o||(!isDesk(o)&&(o.wall||byId(state,o.parent)?.wall)===wallSide)
    }
    if(harness)harness.visible=mode!=='wall'
    r.render(scene,cam)
    const v=[V(1,0,0),V(0,1,0),V(0,0,1)].map(v=>v.applyQuaternion(cam.quaternion.clone().invert()))
    axis.innerHTML=v.map(({x,y},i)=>`<path d="M36 36 l${x*25} ${-y*25}" stroke="${['#d9716f','#409f79','#5183e3'][i]}" stroke-width="1.8"/><text x="${36+x*32}" y="${39-y*32}" fill="${['#cb5452','#308c62','#3668c9'][i]}">${'XYZ'[i]}</text>`).join('')+'<circle cx="36" cy="36" r="3" fill="#92a0b3"/>'
    if(guide)drawGuide(guide)
    if(highlight){
      const [u]=project(highlight.box.getCenter(V()))
      document.getElementById('inspector').classList.toggle('left',u>w*.64)
    }
  }
  function invalidate(){if(!request)request=requestAnimationFrame(render)}
  const project=p=>{const v=p.clone().project(cam);return [(v.x+1)*w/2,(1-v.y)*h/2]}
  function drawGuide(g){
    let paths=''
    const line=(a,b,c='#3678fd')=>{
      const [x,y]=project(a),[u,v]=project(b)
      paths+=`<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" stroke-width="3" stroke-linecap="round" opacity=".77"/>`
    }
    const {width,side,rail}=state.desk
    if(kind(g)==='rail'){
      line(V(30,rail,0),V(width-22,rail,0))
      line(V(0,rail,30),V(0,rail,side-22))
    }else if(kind(g)==='peg'){
      for(const o of state.items.filter(a=>a.type==='board')){
        const [x,y,z,a]=pose(state,o)
        const corner=(u,t)=>V(u,t,0).applyAxisAngle(V(0,1,0),a).add(V(x,y,z))
        for(const t of [0,-240])line(corner(-120,t),corner(120,t))
        for(const u of [-120,120])line(corner(u,-240),corner(u,0))
      }
    }
    const fit=state.items.find(o=>o.id===g.id&&o===guide)
    if(fit&&kind(fit)==='peg'){
      for(const pin of supports(state,fit)){
        const b=byId(state,pin.board)
        const [x,y,z,a]=pose(state,b)
        const [u,v]=project(V(pin.hx,pin.hy,0).applyAxisAngle(V(0,1,0),a).add(V(x,y,z)))
        paths+=`<circle cx="${u}" cy="${v}" r="5.5" fill="#0da980" stroke="white" stroke-width="2"/>`
      }
    }
    snaplines.innerHTML=paths
  }
  function resize(){
    w=canvas.clientWidth;h=canvas.clientHeight
    if(!w||!h)return
    r.setSize(w,h,false)
    if(mode&&state)view(mode)
    else invalidate()
  }
  function view(name,wall){
    if(name==='wall'){
      const panels=state.items.filter(o=>o.type==='board')
      const side=panels.filter(o=>o.wall==='side').length
      wallSide=wall||((mode==='wall'&&wallSide)|| (side>=panels.length-side?'side':'main'))
      const selected=panels.filter(o=>o.wall===wallSide)
      if(!selected.length)return view(wallSide)
      mode='wall'
      const a=Math.min(...selected.map(o=>o.u)),b=Math.max(...selected.map(o=>o.u))
      if(wallSide==='side')center.set(50,state.desk.rail-151,(a+b)/2)
      else center.set((a+b)/2,state.desk.rail-151,50)
      yaw=wallSide==='side'?Math.PI/2-.22:.22
      elevation=.215
      extent=Math.max(450*w/h,(b-a+255)*1.17)
      invalidate();return
    }
    if(name==='route'){
      mode=name;center.set(800,192,121);yaw=.19;elevation=.365
      extent=Math.max(1670,810*w/h);invalidate();return
    }
    mode=name
    const {width:a,side:b,height:H,rail:R,wing:l,depth:d}=state.desk
    const target=V(a/2,(R-H)/2,b/2)
    const views={all:[.687,.487],top:[0,Math.PI/2-.0001],main:[.054,.235],side:[Math.PI/2-.056,.235]}
    ;[yaw,elevation]=views[name]
    if(name==='main'||name==='side'){
      const isSide=name==='side'
      center.set(isSide?l*.37:a/2,R*.45,isSide?b/2:d*.37)
      extent=Math.max((isSide?b:a)*1.17,(R+330)*w/h*1.25)
    }else{
      const right=V(Math.cos(yaw),0,-Math.sin(yaw))
      const up=V(-Math.sin(yaw)*Math.sin(elevation),Math.cos(elevation),-Math.cos(yaw)*Math.sin(elevation))
      const corners=[]
      for(const [x,z,y] of [[0,0,R],[a,0,R],[0,b,R],[a,d,0],[l,b,0],[l,b,-H],[a,d,-H],[0,0,-H],[a,0,-H],[0,b,-H]])
        corners.push(V(x,y,z).sub(target))
      const span=u=>{
        const all=corners.map(c=>c.dot(u));return [Math.min(...all),Math.max(...all)]
      }
      const [x1,x2]=span(right),[y1,y2]=span(up)
      const available=Math.max(.57,1-((h>540?200:132)/h))
      extent=Math.max((x2-x1)/.847,(y2-y1)*w/h/available)
      center.copy(target).addScaledVector(right,(x1+x2)/2).addScaledVector(up,(y1+y2)/2-extent*.012)
    }
    invalidate()
  }
  function set(s,selected,ghost=null){
    const signature=JSON.stringify(s.desk)
    state=s
    if(signature!==keyDesk){
      if(desk)clean(desk)
      desk=furniture(scene,s.desk);keyDesk=signature;grid.position.y=-s.desk.height+.02
      const a=s.desk.width/2,b=s.desk.side/2
      key.position.set(a+700,3500,b+1850)
      key.target.position.set(a,-120,b)
      const limit=Math.max(a,b)*1.9
      Object.assign(key.shadow.camera,{left:-limit,right:limit,bottom:-limit,top:limit})
      key.shadow.camera.updateProjectionMatrix()
    }
    const active=new Set()
    for(const o of [...s.items,...joins(s)]){
      active.add(o.id)
      const sig=[o.type,o.color,o.tint,o.portrait,s.bare,o.pack].join('|')
      let g=placed.get(o.id)
      if(!g||g.userData.sig!==sig){
        if(g)clean(g)
        g=model(o,!s.bare)
        if(!s.bare)loadProps(g,o)
        g.userData={id:o.id,sig}
        if(isDesk(o)){
          const [a,,b]=dim(o)
          shade(g,0,.35,0,a*1.11,b*1.12,.25)
        }
        scene.add(g);placed.set(o.id,g)
      }
      const [x,y,z,a]=pose(s,o)
      g.position.set(x,y,z);g.rotation.y=a
    }
    for(const [id,g] of placed)if(!active.has(id)){clean(g);placed.delete(id)}
    const cables=s.bare?'bare':JSON.stringify([s.desk,s.items.filter(o=>['duct','dock','comb','board'].includes(o.type))])
    if(cables!==cableSig){
      cableSig=cables
      if(harness)clean(harness)
      harness=s.bare?null:cablePreview(scene,s)
    }
    if(highlight){clean(highlight);highlight=null}
    const obj=byId(s,selected)
    if(obj){
      const [x,y,z,a]=pose(s,obj)
      const [l,b,f]=spec(obj).bounds[0]
      const [sx,sy,sz]=dim(obj)
      const off=V(isDesk(obj)?0:l+sx/2,b+sy/2,isDesk(obj)?0:f+sz/2).applyAxisAngle(V(0,1,0),a)
      const box=new T.Box3().setFromCenterAndSize(V(x,y,z).add(off),V(sx+8,sy+8,sz+8).applyAxisAngle(V(0,1,0),a).toArray().reduce((v,x,i)=>v.setComponent(i,Math.abs(x)),V()))
      highlight=new T.Box3Helper(box,0x2669ff)
      highlight.material.depthTest=false;highlight.material.transparent=true
      highlight.renderOrder=10;scene.add(highlight)
    }
    guide=ghost&&obj||ghost
    if(!ghost)snaplines.innerHTML=''
    invalidate()
  }
  function focus(o){
    if(!o)return
    const [x,y,z,a]=pose(state,o),[u,v,d]=dim(o)
    const [l,b,f]=spec(o).bounds[0]
    mode=null
    center.copy(V(x,y,z)).add(V(isDesk(o)?0:l+u/2,b+v/2,isDesk(o)?0:f+d/2).applyAxisAngle(V(0,1,0),a))
    extent=Math.max(158,u*2.16,v*1.68*w/h,d*2.1)
    yaw=isDesk(o)?a+.55:a+.32;elevation=isDesk(o)?.61:.26
    center.addScaledVector(V(Math.cos(yaw),0,-Math.sin(yaw)),extent*(w>720?.105:0))
    invalidate()
  }
  function local(e){
    const b=canvas.getBoundingClientRect()
    return [e.clientX-b.left,e.clientY-b.top]
  }
  function aim(e){
    const [x,y]=local(e)
    ray.setFromCamera({x:x/w*2-1,y:1-y/h*2},cam)
    return ray
  }
  function pick(e){
    const hits=aim(e).intersectObjects([...placed.values()],true)
    for(const p of hits){
      let g=p.object
      while(g&&!g.userData.id)g=g.parent
      if(g&&!g.visible)continue
      if(g&&byId(state,g.userData.id))return byId(state,g.userData.id)
    }
    // 远景下单个孔可能只有几像素，命中板面范围也允许抓住整板。
    for(const p of state.items.filter(o=>o.type==='board'&&placed.get(o.id)?.visible)){
      const side=p.wall==='side',hit=point(e,side?'x':'z',11.5)
      if(hit&&Math.abs((side?hit.z:hit.x)-p.u)<=120&&hit.y<=state.desk.rail&&hit.y>=state.desk.rail-240)return p
    }
    return null
  }
  function point(e,axis,value=0){
    const n=axis==='x'?V(1,0,0):axis==='y'?V(0,1,0):V(0,0,1)
    return aim(e).ray.intersectPlane(new T.Plane(n,-value),V())
  }
  function offset(e,o){
    if(isDesk(o)){
      const p=point(e,'y')
      return p?{x:o.x-p.x,z:o.z-p.z}:{}
    }
    if(kind(o)==='rail'){
      const side=o.wall==='side'
      const p=point(e,side?'x':'z',11.5)
      return p?{u:o.u-(side?p.z:p.x),wall:o.wall}:{}
    }
    const parent=byId(state,o.parent),side=parent.wall==='side'
    const p=point(e,side?'x':'z',11.5)
    return p?{hx:o.hx-(side?parent.u-p.z:p.x-parent.u),hy:o.hy-p.y+state.desk.rail}:{}
  }
  function drop(s,o,e,delta={}){
    const [x,y]=local(e),{width,side,rail,wing,depth}=s.desk
    if(x<0||y<0||x>w||y>h)return null
    if(isDesk(o)){
      const p=point(e,'y')
      if(!p)return null
      const u=p.x+(delta.x||0),v=p.z+(delta.z||0),pad=Math.max(45,extent/w*22)
      if(u< -pad||v< -pad||u>width+pad||v>side+pad||u>wing+pad&&v>depth+pad)return null
      return deskSnap(s,o,u,v)
    }
    if(kind(o)==='peg'){
      const list=[]
      for(const p of s.items.filter(a=>a.type==='board'&&(mode!=='wall'||a.wall===wallSide))){
        const side=p.wall==='side'
        const hit=point(e,side?'x':'z',11.5)
        if(!hit)continue
        const u=(side?p.u-hit.z:hit.x-p.u)+(delta.hx||0)
        const v=hit.y-rail+(delta.hy||0)
        if(Math.abs(u)>150||v>26||v< -260)continue
        const snap=pegSnap(s,o,p,u,v)
        if(snap)list.push([snap,Math.hypot(snap.hx-u,snap.hy-v)])
      }
      return list.sort((a,b)=>a[1]-b[1])[0]?.[0]||null
    }
    // 优先用垂直面上的射线定位，接近俯视时改用轨道线段投影。
    const choices=['main','side'].map(wall=>{
      const left=wall==='side',len=left?side:width
      const [a,b]=project(V(0,rail,0)),[c,d]=project(left?V(0,rail,len):V(len,rail,0))
      const t=clamp(((x-a)*(c-a)+(y-b)*(d-b))/Math.max(1,(c-a)**2+(d-b)**2),0,1)
      const hit=point(e,left?'x':'z',11.5)
      const pos=hit?(left?hit.z:hit.x):-1
      const valid=pos>=0&&pos<=len&&elevation<1.35
      const u=(valid?pos:t*len)+(delta.wall===wall?delta.u:0)||0
      const distance=Math.hypot(x-a-t*(c-a),y-b-t*(d-b))
      return {wall,u,score:distance+(valid?0:30)}
    }).sort((a,b)=>a.score-b.score)
    return railSnap(s,o,choices[0].wall,choices[0].u)
  }
  function pan(dx,dy){
    mode=null
    center.add(V(-dx*extent/w,dy*extent/w,0).applyQuaternion(cam.quaternion))
    invalidate()
  }
  function rotate(dx,dy){
    mode=null;yaw-=dx*.006;elevation=clamp(elevation+dy*.006,-.45,Math.PI/2-.0001);invalidate()
  }
  function zoom(scale,e){
    mode=null
    const prev=extent
    extent=clamp(extent/scale,60,9000)
    if(e){
      const [x,y]=local(e)
      center.add(V((x-w/2)/w,(h/2-y)/w,0).applyQuaternion(cam.quaternion).multiplyScalar(prev-extent))
    }
    invalidate()
  }
  new ResizeObserver(resize).observe(canvas)
  resize()
  return {set,view,pick,offset,drop,pan,rotate,zoom,focus,get mode(){return mode},toggleGrid(){grid.visible=!grid.visible;invalidate();return grid.visible}}
}
