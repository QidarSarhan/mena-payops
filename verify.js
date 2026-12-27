'use strict';
const $=id=>document.getElementById(id),ar=document.documentElement.lang==='ar',t=(en,arabic)=>ar?arabic:en;
const motion=matchMedia('(prefers-reduced-motion: reduce)'),utf8=new TextEncoder();
function parts(obj){
 return demo.fields.map(path=>{
   let value=obj;
   for(const key of path.split('.')){
     if(value==null||!Object.hasOwn(value,key))throw Error(path);
     value=value[key]
   }
   return value==null?'':String(value)
 })
}
async function digest(obj){
 const key=await crypto.subtle.importKey('raw',utf8.encode(demo.secret),{name:'HMAC',hash:'SHA-512'},false,['sign']);
 const signature=await crypto.subtle.sign('HMAC',key,utf8.encode(parts(obj).join('')));
 return Array.from(new Uint8Array(signature),v=>v.toString(16).padStart(2,'0')).join('')
}
let paused=motion.matches,visible=false,active=0,clock=0,prev=0,frame,hex='',changed=false,values=[],deliveries=0,version=0;
const updates=new Set(),canvas=$('bloom');
function render(){if(hex)drawBloom(canvas,demo.received,hex)}
new ResizeObserver(render).observe(canvas);
function select(index,animate){
 active=index;
 $('number').textContent=String(index+1).padStart(2,'0')+' / 20';
 $('path').textContent=demo.fields[index];
 $('value').textContent=values[index];
 const target=$('joined').children[index];
 for(const el of $('joined').children)el.classList.toggle('lit',el===target);
 if(!animate||!target||!target.getClientRects().length)return;
 const start=$('value').getBoundingClientRect(),end=target.getClientRects()[0];
 const token=target.cloneNode(true);
 token.className='traveller';token.setAttribute('aria-hidden','true');
 $('catch').append(token);
 const origin=$('catch').getBoundingClientRect();
 const dx=Math.min(start.left-origin.left,origin.width-token.offsetWidth),dy=start.top-origin.top;
 const stop=Math.min(end.left-origin.left,origin.width-token.offsetWidth);
 token.animate([{transform:'translate('+dx+'px,'+dy+'px)',opacity:0},{opacity:1,offset:.28},{transform:'translate('+stop+'px,'+(end.top-origin.top)+'px)',opacity:0}],{duration:430,easing:'ease-in-out'}).finished.then(()=>token.remove())
}
function tick(now){
 if(!values.length){frame=requestAnimationFrame(tick);return}
 if(!prev)prev=now;
 clock+=Math.min(80,now-prev);prev=now;
 if(clock>1050){clock=0;select((active+1)%20,true)}
 frame=requestAnimationFrame(tick)
}
function sync(){
 cancelAnimationFrame(frame);prev=0;
 const run=visible&&!document.hidden&&!paused;
 if(run)frame=requestAnimationFrame(tick);
 $('pause').classList.toggle('still',paused);
 $('pause').setAttribute('aria-label',paused?t('Play animation','شغّل الحركة'):t('Pause animation','أوقف الحركة'));
 if(!run)document.querySelectorAll('.traveller').forEach(el=>el.remove());
 if(paused||document.hidden)stopSweep()
}
function stopSweep(){
 document.querySelectorAll('.sweep').forEach(el=>el.remove());
 canvas.getAnimations().forEach(a=>a.cancel())
}
new IntersectionObserver(([entry])=>{if(!entry.isIntersecting)stopSweep()}).observe(canvas);
new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;sync()}).observe(document.querySelector('.flow'));
document.addEventListener('visibilitychange',sync);
motion.addEventListener('change',()=>{paused=motion.matches;sync()});
$('pause').onclick=()=>{paused=!paused;sync()};
function badge(text){$('ledger-title').textContent=text}
async function send(modified){
 const seq=++version,obj={...demo.body,amount_cents:demo.body.amount_cents+Number(modified)};
 const computed=await digest(obj);
 if(seq!==version)return;
 hex=computed;changed=modified;
 const ok=hex===demo.received;
 if(!paused&&!document.hidden&&canvas.getBoundingClientRect().bottom>0){
   stopSweep();
   const sweep=document.createElement('div');
   sweep.className='sweep';probe.parentNode.append(sweep);
   sweep.animate([{opacity:0,transform:'rotate(0deg)'},{opacity:1,offset:.12},{opacity:.88,offset:.8},{opacity:0,transform:'rotate(360deg)'}],{duration:seq===1?1500:750}).finished.then(()=>sweep.remove());
 }
 const bytes=hex.match(/../g),original=demo.received.match(/../g);
 const matched=bytes.filter((v,i)=>v===original[i]).length;
 const key=obj.id+'|'+(obj.success&&!obj.pending?'paid':'pending');
 if(ok){
   deliveries++;
   const duplicate=updates.has(key);
   if(!duplicate)updates.add(key);
   badge(duplicate?t('Duplicate ignored','تجاهلنا التكرار'):t('1 ledger update','تحديث واحد للسجل'))
 }else {
   const i=bytes.findIndex((b,i)=>b!==original[i]);
   const location=t('Byte ','بايت ')+(i+1);
   const delta=document.createElement('bdi');
   delta.dir='ltr';delta.textContent=original[i]+' ≠ '+bytes[i];
   $('ledger-title').replaceChildren(location+' · ',delta);
 };
 $('entry').textContent=t('Transaction '+obj.id+' · paid · '+deliveries+(deliveries===1?' valid delivery · ':' valid deliveries · ')+updates.size+' update','العملية '+obj.id+' · مدفوعة · مرات الاستلام الصحيحة '+deliveries+' · عدد التحديثات '+updates.size);
 $('amount').textContent='amount_cents = '+obj.amount_cents;
 $('change').lastElementChild.textContent=modified?t('Restore amount','أعِد المبلغ'):t('Change amount','غيّر المبلغ');
 $('delta').textContent=modified?'−1':'+1';
 $('resend').lastChild.textContent=t('Send again','أعد الإرسال');
 $('catch').classList.toggle('bad',!ok);
 $('symbol').setAttribute('d',ok?'M7 21 16 30 33 11':'M9 9 31 31M31 9 9 31');
 $('verdict').textContent=ok?t('Verified','مطابق'):t('Rejected','مرفوض');
 $('count').textContent=ok?t(matched+' match','تطابق '+matched+' بايت'):t((64-matched)+' differ','اختلاف '+(64-matched)+' بايت');
 $('rx').textContent=demo.received.slice(0,8)+'…';
 $('calc').textContent=hex.slice(0,8)+'…';
 $('original').textContent=demo.received;
 $('result').replaceChildren(...bytes.map((v,i)=>{const el=document.createElement(original[i]===v?'span':'mark');el.textContent=v;return el}));
 $('reason').textContent=ok?t('All 128 hex digits match.','جميع الخانات الـ١٢٨ متطابقة.'):t('Rejected before any update. The first byte was '+original[0]+', but the computed byte is '+bytes[0]+'.','رُفض الإشعار قبل التحديث. البايت الأول الوارد '+original[0]+' والمحسوب '+bytes[0]+'.');
 values=parts(obj);
 $('joined').replaceChildren();$('fields').replaceChildren();
 values.forEach((v,i)=>{
   const chunk=document.createElement('span');chunk.textContent=v;chunk.title=demo.fields[i];if(!i)chunk.className='first';
   $('joined').append(chunk);
   const li=document.createElement('li'),val=document.createElement('span');val.textContent=v;
   li.append(String(i+1).padStart(2,'0')+'  '+demo.fields[i],val);$('fields').append(li)
 });
 clock=0;select(0,false);render();showByte(0,false);
 if(seq>1&&!paused&&!document.hidden&&canvas.getBoundingClientRect().bottom>0)canvas.animate([{opacity:.5,transform:'scale(.97)'},{opacity:1,transform:'scale(1)'}],{duration:320})
}
$('change').onclick=()=>send(!changed);
$('resend').onclick=()=>send(changed);
send(false).catch(()=>{badge(t('Use HTTPS or localhost for Web Crypto','افتح الصفحة عبر HTTPS أو localhost'));$('change').disabled=$('resend').disabled=true});
const menu=$('menu');
function closeMenu(){menu.setAttribute('aria-expanded','false');$('nav').classList.remove('open')}
menu.onclick=()=>menu.setAttribute('aria-expanded',String($('nav').classList.toggle('open')));
$('nav').onclick=closeMenu;
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('nav').classList.contains('open')){closeMenu();menu.focus()}});
for(const tab of $('choices').children)tab.onclick=()=>{
 for(const item of $('choices').children){
  item.setAttribute('aria-pressed',String(item===tab));
  $(item.getAttribute('aria-controls')).hidden=item!==tab
 }
};
function locationTab(){const m=location.hash.match(/^#(?:tab|pane)-(\d)$/);if(m){$('tab-'+m[1]).click();$(location.hash.slice(1)).scrollIntoView()}}
locationTab();addEventListener('hashchange',locationTab);
for(const button of document.querySelectorAll('.copy')){
 const icon=button.innerHTML;
 button.onclick=async()=>{
   const node=button.previousElementSibling;
   try{await navigator.clipboard.writeText(node.textContent)}
   catch{
     const range=document.createRange();range.selectNodeContents(node);getSelection().removeAllRanges();getSelection().addRange(range);
     if(!document.execCommand('copy'))return
   }
   button.textContent='✓';button.setAttribute('aria-label',t('Copied','تم النسخ'));
   setTimeout(()=>{button.innerHTML=icon;button.setAttribute('aria-label',t('Copy','نسخ'))},1500)
 }
}

// Each spoke indexes the same position in both byte arrays.
const probe=$('probe');
let cursor=0;
function showByte(i,show=true){
 if(!hex)return;
 cursor=i;
 const a=demo.received.slice(2*i,2*i+2),b=hex.slice(2*i,2*i+2);
 probe.setAttribute('aria-valuenow',i+1);
 probe.setAttribute('aria-valuetext',t('Byte ','بايت ')+(i+1)+' · '+a+(a===b?' = ':' ≠ ')+b);
 probe.style.setProperty('--angle',(i*360/64)+'deg');
 probe.classList.toggle('reading',show);
 $('pair').textContent='#'+String(i+1).padStart(2,'0')+'  '+a+(a===b?' = ':' ≠ ')+b;
}
function point(event){
 const box=probe.getBoundingClientRect(),x=event.clientX-box.left-box.width/2,y=event.clientY-box.top-box.height/2;
 if(Math.hypot(x,y)<box.width*.17){showByte(cursor,false);return}
 showByte((Math.round(Math.atan2(x,-y)*32/Math.PI)+64)%64)
}
probe.onpointermove=point;
probe.onpointerdown=point;
probe.onpointerleave=e=>{if(e.pointerType==='mouse')showByte(cursor,false)};
probe.onfocus=()=>showByte(cursor);
probe.onblur=()=>showByte(cursor,false);
probe.onkeydown=e=>{
 const keys={Home:0,End:63,ArrowUp:cursor+1,ArrowRight:cursor+1,ArrowDown:cursor-1,ArrowLeft:cursor-1,Escape:cursor};
 if(!Object.hasOwn(keys,e.key))return;
 e.preventDefault();showByte(Math.min(63,Math.max(0,keys[e.key])),e.key!=='Escape')
};
