'use strict';
// One angular sector per byte. The eight inlaid facets encode its bits, MSB first.
function drawBloom(canvas,received,computed){
 const box=canvas.getBoundingClientRect(),dpr=Math.min(2.25,Math.max(1.5,devicePixelRatio));
 const w=box.width,h=box.height,r=Math.min(w*.435,h*.478),x=w/2,y=h/2;
 canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
 const g=canvas.getContext('2d'),step=Math.PI/32;
 g.scale(dpr,dpr);g.translate(x,y);
 const pt=(a,l)=>[r*l*Math.sin(a*step),-r*l*Math.cos(a*step)];
 function line(points,col,width=1,fill=false){
   g.beginPath();for(const [a,b] of points)g.lineTo(a,b);
   if(fill){g.closePath();g.fillStyle=col;g.fill()}
   else{g.strokeStyle=col;g.lineWidth=width;g.stroke()}
 }
 function ring(size,c,weight=1,dash=[]){
  g.setLineDash(dash);g.beginPath();g.arc(0,0,r*size,0,Math.PI*2);g.lineWidth=weight;g.strokeStyle=c;g.stroke();g.setLineDash([])
 }
 function glow(a,b,s,c){
  const gr=g.createRadialGradient(a,b,0,a,b,s);gr.addColorStop(0,c);gr.addColorStop(1,c.slice(0,7)+'00');g.fillStyle=gr;g.fillRect(a-s,b-s,s*2,s*2)
 }
 function diamond(a,b,s,c){line([[a-s,b],[a,b-s],[a+s,b],[a,b+s]],c,1,true)}
 const bad=received!==computed;
 const inner=bad?['#ff3e63','#ff8a83','#ffdfdc','#911636']:['#ff591d','#ff9b42','#ffe8a3','#98301c'];
 const outer=['#009fef','#4be4ff','#ccffff','#104d9c'];
 const bytes=hex=>hex.match(/../g).map(n=>parseInt(n,16));
 const a=bytes(received),b=bytes(computed);
 glow(0,0,r*1.04,'#1376d775');
 for(const s of [.4,.56,.72,.86,.97])ring(s,'#4babe742',.75);
 ring(.945,'#64d4fd99',.85,[1,4]);ring(.374,inner[1]+'a0',.8,[1.5,3.5]);
 for(let i=0;i<256;i++){
   const v=a[i%64],u=i/4,even=i%4===0;
   line([pt(u,.93),pt(u,.93+(i%16===0?.056:even?.024:.009))],even?'#8cdcfb99':'#56a7d470',.9);
   if(even)line([pt(u,.38),pt(u,.91)],'#96eff528',.8);
   const dist=.72+((v*31+i*97)%29)*.011;
   diamond(...pt(u,dist),.5+(v%11)/12,'#65dfffad')
 }
 // The interlaced outlines connect every fourth sector to its neighbours.
 for(let i=0;i<64;i+=4){
   const apex=.842+a[i]/255*.133;
   for(const sign of [-1,1]){
    const p=[pt(i,apex),pt(i+3.7*sign,.535),pt(i+8*sign,.428)];
    line(p,'#00dfff22',4);line(p,'#65dfff66',.8);
    line([pt(i+2,.70),pt(i+2+sign*4,.427),pt(i+2+sign*7,.48)],inner[0]+'96',1)
   }
 }
 function layer(vals,pal,start,end,phase){
  const [deep,mid,bright,shade]=pal;
  for(let i=0;i<64;i++){
    const val=vals[i],k=i+phase;
    const ampl=[1,.63,.81,.63][i%4],tip=start+(end-start)*(ampl*.75+val/255*.25);
    const base=pt(k,start),top=pt(k,tip),waist=start+(tip-start)*.56;
    const left=pt(k-.85,waist),right=pt(k+.85,waist);
    let grad=g.createLinearGradient(...base,...top);
    grad.addColorStop(0,shade+'5a');grad.addColorStop(.48,deep+'c7');grad.addColorStop(.9,mid);grad.addColorStop(1,bright);
    line([base,left,top,right],grad,1,true);
    line([base,right,top],shade+'b8',1,true);
    line([left,top,pt(k,waist)],bright+'55',1,true);
    line([left,top,right],mid,.8);
    line([base,top],bright+'a6',.7);
    for(let j=0;j<8;j++){
      const on=val&(128>>j),l=start+(tip-start)*(.09+j*.101);
      const wide=.14+.3*Math.sin(j/7*Math.PI);
      line([pt(k-wide,l),pt(k,l+.014),pt(k+wide,l),pt(k,l-.014)],on?bright:shade+'bc',1,true)
    }
    line([pt(k-.28,tip-.053),top,pt(k+.28,tip-.053)],bright,1);
    glow(...top,r*.047,mid+'70');
    diamond(...top,r*(i%4===0?.009:.005),bright);
    if(i%4===0){
      line([top,pt(k,tip+.055)],mid,1);
      diamond(...pt(k,tip+.055),r*.012,mid);
      glow(...pt(k,tip+.055),r*.055,mid+'7a')
    }
  }
 }
 layer(a,outer,.49,.954,0);layer(b,inner,.374,.704,0);
 for(let i=0;i<64;i++){
  const edge=.365+b[i]/255*.022;
  line([pt(i,.355),pt(i,edge)],inner[2],1.45);
  if(i%4===0)glow(...pt(i,.415),r*.085,inner[0]+'49')
 }
 ring(.348,inner[0]+'88',1.4);ring(.333,inner[1]+'6a',.7);
 const mobile=w<505;
 for(let i=0;i<2;i++){
   const m=i?1:-1,anchor=pt(i?24:56,i?.58:.795);
   const height=(mobile?.325:.295)*h*m;
   const near=[m*(w*.30),height],far=[m*(w*(mobile?.45:.49)),height];
   line([anchor,near,far],i?inner[1]+'c0':'#6adfffaf',.95);
   diamond(...anchor,3.5,i?inner[2]:outer[2])
 }
}
