'use strict';
(()=>{
const $=id=>document.getElementById(id),ar=document.documentElement.lang==='ar';
const t=(a,b)=>ar?b:a, reduced=matchMedia('(prefers-reduced-motion: reduce)');
const cv=$('c'),g=cv.getContext('2d'),tau=2*Math.PI;
const events=t(['Valid','Bad signature','Duplicate','Out of order'],['صحيح','توقيع خاطئ','مكرّر','خارج الترتيب']);
const actions=t(['Accept','Reject','Dedupe','Inquiry'],['قبول','رفض','تجاهل','استعلام']);
const colors=['#6beaff','#ff8295','#ff995e','#b9aeff'];
const symbols=['✓','×','↻','?'];
let w,h,frame,last,playing=false,paused=false,visible=false,s,fx=[];
const lane=i=>w*(i+.5)/3;
function status(text){$('live').textContent=text}
function refresh(){
 for(const [id,val] of Object.entries({sc:s.score,cb:'×'+s.combo,wv:s.wave,hp:s.hp}))$(id).textContent=val;
 for(let i=0;i<3;i++){
  const btn=$('sw'+(i+1)),target=i+s.sw[i];
  btn.disabled=!playing||paused;
  btn.dataset.route=target;
  btn.querySelector('span').textContent=actions[target];
  btn.setAttribute('aria-label',t('Lane ','المسار ')+(i+1)+' · '+actions[target]+' → '+actions[i+1-s.sw[i]])
 }
 $('pause').disabled=!playing;
 $('pause').textContent=paused?t('Resume','تابع'):t('Pause','توقّف مؤقتًا');
 $('start').textContent=playing?t('Restart','أعد الجولة'):s.over?t('Play again','العب مجددًا'):t('Start','ابدأ');
 $('overlay').hidden=!(paused||s.over);
 $('overlay').textContent=paused?t('Paused','توقفت الجولة'):s.over?
 t('Shift over','انتهت الجولة')+'  ·  '+s.score+'\n'+s.hits+' / '+s.totalRouted+'   ·   '+s.over.acc+'%   ·   '+s.over.grade:'';
}
function reset(){
 s={score:0,combo:1,wave:1,hp:3,t:0,hits:0,miss:0,totalRouted:0,spawn:0,list:[],sw:[0,0,0]};
 fx=[];paused=false;last=0;
}
function start(){
 reset();playing=true;refresh();status(t('Shift started','بدأت الجولة'));sync()
}
function pause(){
 if(!playing)return;
 paused=!paused;refresh();sync()
}
function act(i){
 if(!playing||paused||![0,1,2].includes(i))return;
 s.sw[i]=1-s.sw[i];refresh();
 status(t('Lane ','المسار ')+(i+1)+' · '+actions[i+s.sw[i]]);
 if(!reduced.matches)fx.push({i,age:0,col:colors[i+s.sw[i]],text:''})
}
function spawn(){
 const type=Math.floor(Math.random()*4);
 const track=type===0?0:type===3?2:type-Math.floor(Math.random()*2);
 // Leave enough vertical room to read successive arrivals on the same switch.
 let y=-50;
 for(const p of s.list)if(p.track===track)y=Math.min(y,p.y-155);
 s.list.push({type,track,y,v:70+12*s.wave});
 status(t('Lane ','المسار ')+(track+1)+' · '+events[type])
}
function land({type,track}){
 const correct=type===track+s.sw[track];
 s.totalRouted++;
 if(correct){
  s.hits++;
  s.combo=Math.min(10,1+Math.floor(s.hits/3));
  s.score+=10*s.combo;
  if(s.wave<12&&s.hits>=s.wave*4)s.wave++;
  status(events[type]+' · '+actions[type]+'  +'+10*s.combo)
 }else{
  s.miss++;s.combo=1;s.hp--;
  status(events[type]+' · '+t('Expected ','المطلوب ')+actions[type]);
  if(!s.hp){
   playing=false;
   const acc=Math.round(s.hits*100/s.totalRouted);
   s.over={acc,grade:acc>=95?'A+':acc>=85?'A':acc>=70?'B':acc>=55?'C':'D',total:s.totalRouted,correct:s.hits};
  }
 }
 if(!reduced.matches)fx.push({i:track,age:0,col:correct?colors[type]:colors[1],text:correct?'+'+10*s.combo:'−1'});
 refresh();if(s.over)status($('overlay').textContent)
}
function advance(dt){
 s.t+=dt;s.spawn-=dt;
 if(s.spawn<=0){spawn();s.spawn=Math.max(.35,1.5-.09*s.wave)}
 if(s.wave>4&&Math.random()<dt*s.wave*.12)spawn();
 for(let i=s.list.length-1;i>=0&&playing;i--){
  const p=s.list[i];
  p.y+=p.v*dt;p.v+=dt*8;
  for(let j=0;j<i;j++)if(s.list[j].track===p.track)p.y=Math.min(p.y,s.list[j].y-155);
  if(p.y>430){s.list.splice(i,1);land(p)}
 }
 fx=fx.filter(f=>(f.age+=dt)<.63)
}
function line(x,y,a,b,col,width=1){
 g.beginPath();g.moveTo(x,y);g.lineTo(a,b);g.strokeStyle=col;g.lineWidth=width;g.stroke()
}
function prism(x,y,r,col,angle){
 g.save();g.translate(x,y);g.rotate(angle);
 for(let i=0;i<16;i++){
  const tip=r*(i%2?.71:1);
  for(const side of [-1,1]){
   g.beginPath();g.moveTo(0,-tip);g.lineTo(side*r*.22,-r*.53);g.lineTo(0,-r*.34);g.closePath();
   g.fillStyle=side===1?col:col+'70';g.fill()
  }
  g.rotate(tau/16)
 }
 g.restore()
}
function drawEvent({track,y,type}){
 const x=lane(track),cy=(y+50)/480*(h-72)+5,col=colors[type];
 const r=Math.min(w/14,h/10,39),size=Math.min(16,w/28);
 const trail=g.createLinearGradient(0,cy-110,0,cy);
 trail.addColorStop(0,col+'00');trail.addColorStop(1,col+'60');
 for(const dx of [-.47,0,.47])line(x+r*dx,cy-110,x+r*dx,cy,trail,dx?1:3);
 const halo=g.createRadialGradient(x,cy,0,x,cy,r*1.65);
 halo.addColorStop(0,col+'60');halo.addColorStop(1,col+'00');
 g.fillStyle=halo;g.fillRect(x-r*2,cy-r*2,r*4,r*4);
 prism(x,cy,r,col,reduced.matches?0:s.t*.33);
 g.fillStyle='#091b32';g.beginPath();g.arc(x,cy,r*.51,0,tau);g.fill();
 g.textAlign='center';g.textBaseline='middle';g.fillStyle=col;
 g.font='bold '+Math.round(r*.74)+'px Arial';g.fillText(symbols[type],x,cy+1);
 g.font='600 '+size+'px '+(ar?'Alexandria':'Segoe UI');
 const text=events[type],tw=g.measureText(text).width;
 g.fillStyle='#08192f';g.fillRect(x-tw/2-5,cy+r-3,tw+10,size+9);
 g.fillStyle='#f6faff';g.fillText(text,x,cy+r+size*.62,w/3-10)
}
function draw(){
 if(!w||!h)return;
 g.clearRect(0,0,w,h);
 for(let i=0;i<3;i++){
  const x=lane(i),col=colors[i+s.sw[i]],a=w/6;
  const light=g.createRadialGradient(x,h,0,x,h,a*1.6);
  light.addColorStop(0,col+'32');light.addColorStop(1,col+'00');
  g.fillStyle=light;g.fillRect(x-a,0,a*2,h);
  for(let k=-3;k<=3;k++)line(x+k*a*.22,0,x+k*a*.22,h,'#84bdff0c');
  for(let j=-1;j<h/30+1;j++){
   const y=j*30+(reduced.matches?0:s.t*19%30);
   for(const d of [-1,1]){
    line(x+d*.69*a,y,x+d*.69*a,y+3,'#8dcaff65',1.5);
    line(x,y+6,x+d*7,y,col+'47')
   }
  }
  if(i)line(x-a,0,x-a,h,'#294465');
  line(x-a+5,h-2,x+a-5,h-2,col,2);
  for(const d of [-1,1])for(let k=0;k<4;k++){
   const dx=d*(a*.66+k*5);
   line(x+dx,h-6,x+dx+d*10,h-19,col+'8a',2)
  }
 }
 const pieces=playing||s.over?s.list:[{track:0,type:0,y:175},{track:1,type:1,y:49},{track:2,type:3,y:268},{track:1,type:2,y:329}];
 for(const item of pieces)drawEvent(item);
 for(const f of fx){
  const x=lane(f.i),u=f.age/.63;
  g.globalAlpha=1-u;g.fillStyle=f.col;
  for(let j=0;j<25;j++){
   const a=j*Math.PI/24,dist=(45+j%6*19)*u;
   g.fillRect(x+Math.cos(a)*dist,h-Math.sin(a)*dist*1.5,3,3)
  }
  g.font='bold 23px Consolas';g.textAlign='center';g.fillText(f.text,x,h-30-u*85);g.globalAlpha=1
 }
}
function loop(now){
 const dt=last?Math.min(.05,(now-last)/1000):0;
 last=now;advance(dt);draw();
 if(playing)frame=requestAnimationFrame(loop)
}
function sync(){
 cancelAnimationFrame(frame);last=0;
 if(!visible||document.hidden)return;
 draw();if(playing&&!paused)frame=requestAnimationFrame(loop)
}
function size(){
 w=cv.clientWidth;h=cv.clientHeight;
 const scale=Math.min(2,devicePixelRatio);
 cv.width=w*scale;cv.height=h*scale;g.setTransform(scale,0,0,scale,0,0);sync()
}
reset();refresh();
events.forEach((name,i)=>{
 const item=document.createElement('span');item.dataset.route=i;
 item.textContent=name+t(' → ',' ← ')+actions[i];$('guide').append(item)
});
for(let i=0;i<3;i++)$('sw'+(i+1)).onclick=()=>act(i);
$('start').onclick=start;$('pause').onclick=pause;
cv.onclick=e=>act(Math.floor(3*(e.clientX-cv.getBoundingClientRect().left)/w));
document.addEventListener('keydown',e=>{
 if(e.ctrlKey||e.metaKey||e.altKey||e.repeat)return;
 if(e.key==='Enter'&&!playing&&!e.target.closest('button,a'))start();
 else if(/^[123]$/.test(e.key))act(Number(e.key)-1);
 else if(e.key.toLowerCase()==='p')pause();
 else return;
 e.preventDefault()
});
new IntersectionObserver(([e])=>{visible=e.isIntersecting;sync()}).observe(cv);
new ResizeObserver(size).observe(cv);
document.addEventListener('visibilitychange',sync);
document.fonts.ready.then(size);reduced.addEventListener('change',sync);
window.__LW={start,act,state:()=>s};
})();
