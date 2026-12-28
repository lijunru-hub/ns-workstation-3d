import {fresh,validated,item} from './rules.js'
// 两个独立可编辑示例。每次只添加真实物件，线材、纸包、手机等随附演示由场景绘制。
const chalk='#f6f1e5',teal='#245c60',orange='#ed8452',yellow='#f2b756',ink='#344457',sage='#8ebcab'
export function layout(style){
  const s=fresh()
  const add=(type,values,color)=>{
    const made=item(type,{...values,...(color?{color,tint:true}:{})})
    s.items.push(made)
    return made
  }
  const rail=(type,wall,u,color)=>add(type,{wall,u},color)
  const hang=(type,p,hx,hy,color,q)=>add(type,{parent:p.id,hx,hy,...(q?{peer:q.id}:{})},color)
  const desk=(type,x,z,r=0,color)=>add(type,{x,z,r},color)
  if(style==='cables'){
    // 让取线区留在显示器外，分线梳与停靠座在同一列。
    const left=rail('board','main',505,teal),right=rail('board','main',745,chalk)
    hang('reel',left,0,-100,yellow)
    hang('comb',left,120,-180,orange,right)
    hang('phone',right,40,-120,teal)
    for(let i=0;i<3;i++)rail('duct','main',1030+180*i,i===1?sage:teal)
    desk('dock',629.5,331,0,ink)
    desk('laptop',1100,333)
    desk('plant',237,137)
    desk('mouse',1365,414)
    desk('tray',333,420,1,sage)
  }else{
    const [a,b,c,d,e]=[teal,chalk,chalk,'#db8762',teal].map((color,i)=>rail('board','side',1340-i*240,color))
    hang('phone',a,-60,-100,yellow)
    hang('paper',a,120,-40,orange,b)
    hang('comb',a,120,-180,teal,b)
    hang('bin',b,60,-100,teal)
    hang('bits',c,0,-100,ink)
    hang('glasses',c,0,-200,orange)
    hang('reel',d,-40,-100,chalk)
    hang('bridge',d,120,-160,chalk,e)
    hang('hook',e,60,-80,yellow)
    rail('loop','side',1500,orange)
    for(let i=0;i<3;i++)rail('duct','main',365+i*180,teal)
    rail('board','main',1410,chalk)
    hang('mail',s.items.at(-1),0,-60,sage)
    desk('screen27',744,155)
    add('screen24',{x:1251,z:170,portrait:true})
    desk('laptop',275,424)
    desk('keys',862,462)
    desk('mouse',1128,486)
    desk('plant',1466,372)
    desk('dock',294,1220,1,teal)
    desk('rack',199,914,1,teal)
    desk('cup',412,873)
    desk('tray',1414,530,0,orange)
    desk('files',210,1438,1,ink)
  }
  const out=validated(s)
  out.title=style==='cables'?'理线工作站':'双屏收纳工位'
  return out
}
