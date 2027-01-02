import {catalog,kind,byId,railLength,joins,supports,validated} from './rules.js'

// 打印包里的独立矢量图。只输出本地型号名称、生成的编号、数值和校验后的色块。
export function assembly(raw){
  const s=validated(raw), links=joins(s)
  const W=1260,L=54,R=W-L,ink='#183342',muted='#526b78',green='#126962',orange='#b34e23'
  const fmt=n=>String(+n.toFixed(3))
  let svg='', y=0
  const rect=(x,y,w,h,r,c,style='')=>svg+=`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}" ${style}/>`
  const txt=(x,y,str,size=16,c=ink,weight=400,a='start')=>svg+=`<text x="${x}" y="${y}" font-size="${size}" fill="${c}" font-weight="${weight}" text-anchor="${a}">${str}</text>`
  const line=(a,b,c,d,col='#cddcde',w=1)=>svg+=`<path d="M${a} ${b}L${c} ${d}" stroke="${col}" stroke-width="${w}"/>`
  const dot=(x,y,r,c)=>svg+=`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" stroke="white" stroke-width="0.7"/>`
  const badge=(x,y,code,c)=>{
    rect(x-20,y-12,40,23,6,c)
    txt(x,y+5,code,14,'#fff',700,'middle')
  }
  // 每列宽 560，按行阅读。型号色块与图中标注使用不同编码，白色件仍有轮廓。
  function table(rows){
    rows.forEach(({o,code,col,info},i)=>{
      const x=L+(i%2)*590, b=y+Math.floor(i/2)*35
      line(x,b+17,x+562,b+17,'#dce6e7')
      badge(x+20,b,code,col)
      rect(x+51,b-7,14,14,4,o.color,'stroke="#95a8ae"')
      txt(x+76,b+6,o.pack?'纸盒 '+o.pack.join('×'):catalog[o.type].name,o.pack?13:16,ink,600)
      txt(x+210,b+6,info,16,muted)
    })
    y+=Math.ceil(rows.length/2)*35
  }
  const d=s.desk
  rect(L,36,8,41,4,green)
  txt(L+24,70,'工位安装定位图',34,ink,700)
  txt(R,55,`主桌 ${fmt(d.width)} × ${fmt(d.depth)}     /     左翼 ${fmt(d.side)} × ${fmt(d.wing)}`,18,ink,600,'end')
  txt(R,80,`桌高 ${fmt(d.height)}     ·     滑槽离桌 ${fmt(d.rail)}     ·     尺寸单位 mm`,16,muted,400,'end')
  rect(L,101,R-L,75,10,'#eff5f4')
  txt(L+20,130,'正对隔板读图。滑槽以两桌内角为 0，按各件中心定位。洞洞板 240 × 240，同排、同列孔距 40，相邻排高差 20、横向错开 20。',17,ink,600)
  txt(L+20,158,'圆点为实际挂孔，同号同时插入。孔位表从板顶向下量行高，从各板左边向右量孔心。橙色代表跨板，绿色短片装在背面。',16,muted)
  y=212
  let pinIndex=0, jointIndex=0
  for(const [wall,prefix,title] of [['main','A','主桌'],['side','B','左翼']]){
    const side=wall==='side', len=railLength(s,wall), k=(R-L)/len
    const center=o=>side?R-o.u*k:L+o.u*k
    const rails=s.items.filter(o=>kind(o)==='rail'&&o.wall===wall).sort((a,b)=>center(a)-center(b))
    const boards=new Map(), rows=[], levels=[]
    const pegs=s.items.filter(o=>kind(o)==='peg'&&byId(s,o.parent).wall===wall)
      .sort((a,b)=>b.hy-a.hy||center(byId(s,a.parent))+a.hx*k-center(byId(s,b.parent))-b.hx*k)
    const joints=links.filter(o=>o.wall===wall).sort((a,b)=>center(a)-center(b))
    txt(L,y,prefix+'   /   '+title+'滑槽',23,ink,700)
    txt(R,y,side?'外端  ←  从右侧内角起量':'从左侧内角起量  →  外端',16,muted,600,'end')
    // 先分层安排窄件标号，避免多个 35 mm 的直挂件相互遮挡。
    const labels=rails.map((o,i)=>{
      const code=prefix+(i+1), x=center(o)
      let n=0
      while(x-levels[n]<45)n++
      levels[n]=x
      rows.push({o,code,col:ink,info:'距内角  '+fmt(o.u)})
      if(o.type==='board') boards.set(o.id,{x,code})
      return {o,code,x,n}
    })
    y+=28+levels.length*27
    const base=y
    rect(L,base-5,R-L,10,4,'#c8d6db')
    for(const {o,code,x,n} of labels){
      const [a,b]=catalog[o.type].bounds, top=base-24-n*27
      line(x,top+10,x,base,ink,1.2)
      badge(x,top,code,ink)
      rect(x+a[0]*k,base,(b[0]-a[0])*k,-a[1]*k,4,o.type==='board'?'#f3f7f7':'#d5e6ed','stroke="#6f8a96"')
      if(o.type!=='board')continue
      for(let row=1;row<=11;row++)
        for(let dx=row%2?-80:-100;dx<=100;dx+=40)
          rect(x+(dx-3)*k,base+(row*20-8)*k,6*k,16*k,3*k,'#a1b6bd')
    }
    if(!rails.length)txt(W/2,base+33,'此面未配置挂件',16,muted,400,'middle')
    for(const o of joints){
      const x=center(o), b=base+230*k, code='J'+(++jointIndex)
      rect(x-17*k,b-7*k,34*k,14*k,7*k,green)
      for(const z of [-10,10])dot(x+z*k,b,3*k,'#fff')
      line(x,b+7*k,x,base+240*k+12,green)
      txt(x,base+240*k+27,code,15,green,700,'middle')
      rows.push({o,code,col:green,info:'板缝距内角  '+fmt(o.u)+'   ·   下侧背柱'})
    }
    for(const o of pegs){
      const code=String(++pinIndex), col=o.peer?orange:green
      const points=supports(s,o), groups=new Map()
      const coords=points.map(p=>{
        const board=boards.get(p.board)
        if(!groups.has(board.code))groups.set(board.code,new Set())
        groups.get(board.code).add(fmt(p.hx+120))
        return [board.x+p.hx*k,base-p.hy*k]
      })
      line(...coords[0],...coords.at(-1),col,2.5)
      const r=Math.min(10,12*k), f=Math.min(12,r*(code.length>2?.9:1.32))
      for(const [x,b] of coords){
        dot(x,b,r,col)
        txt(x,b+f*.34,code,f,'#fff',700,'middle')
      }
      const heights=[...new Set(points.map(p=>fmt(-p.hy)))]
      const info=[...groups].map(([board,v])=>board+'  '+[...v].join(' / ')).join('    +    ')
      rows.push({o,code,col,info:'下 '+heights.join(' / ')+'     '+info})
    }
    const height=boards.size?240:Math.max(42,...rails.map(o=>-catalog[o.type].bounds[0][1]))
    y=base+Math.max(44,height*k)+(joints.length?43:17)
    line(L,y,R,y)
    for(let u=0;u<=len;u+=50){
      const x=center({u})
      line(x,y,x,y+(u%200?5:9),'#829ba5')
      if(u%200===0&&len-u>=120) txt(x,y+27,u,14,muted,500,'middle')
    }
    txt(center({u:len}),y+27,fmt(len),14,muted,500,'middle')
    y+=58
    table(rows)
    y+=27
  }
  const desk=s.items.filter(o=>kind(o)==='desk')
  if(desk.length){
    txt(L,y,'C   /   桌面件',23,ink,700)
    txt(R,y,'中心坐标从内角起量，X 沿主桌，Z 沿左翼。旋转按俯视逆时针计。',16,muted,500,'end')
    y+=34
    table(desk.map((o,i)=>({o,code:'C'+(i+1),col:ink,info:`X  ${fmt(o.x)}      Z  ${fmt(o.z)}       旋转 ${90*o.r}°`})))
  }
  line(L,y+8,R,y+8,ink,1.5)
  txt(L,y+39,'连接片大孔口朝板背，压入下侧圆柱后整体上轨。挂件抬高 7.2，背扣穿过完整孔后下放。跨板件拆装前先托住两块板。',16,ink,600)
  txt(R,y+39,'按标注量取',15,muted,500,'end')
  const H=Math.ceil(y+70)
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" font-family="Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif"><title>工位安装定位图</title><rect width="100%" height="100%" fill="white"/>${svg}</svg>`
}
