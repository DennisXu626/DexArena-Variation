let data,family='package',preset='reference',yaw=0,pitch=0,door=0,busy=false,pending=false,last=null,activePointer=null;
const $=s=>document.querySelector(s);
function spec(){return data.families[family]}
function chosen(){return spec().presets.find(p=>p.id===preset)}
function svgRange(key,r,layout){
 const p=r.polygon,x0=p[0][0],x1=p[2][0],y0=p[0][1],y1=p[2][1];
 const W=280,H=145,pad=24,scale=Math.min((W-2*pad)/(x1-x0),(H-2*pad)/(y1-y0));
 const left=(W-(x1-x0)*scale)/2,top=(H-(y1-y0)*scale)/2;
 const X=x=>left+(x-x0)*scale,Y=y=>H-top-(y-y0)*scale;
 let markers='';const objects=key==='debris'?['debris_1','debris_2','debris_3']:[key];
 for(const obj of objects){const xy=layout[obj];if(xy)markers+=`<circle cx="${X(xy[0])}" cy="${Y(xy[1])}" r="4" fill="#fafcff" stroke="${r.color}" stroke-width="2"/>`}
 return `<div class="range"><h3><i class="swatch" style="background:${r.color}"></i>${r.label}</h3><div class="frame">${r.frame==='world'?'世界坐标 · 机器人在左侧，朝 +X →':'随'+(r.frame==='box'?'纸箱':'冰箱')+'移动的局部坐标'}</div><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${r.label}范围图"><rect x="${X(x0)}" y="${Y(y1)}" width="${(x1-x0)*scale}" height="${(y1-y0)*scale}" fill="${r.color}22" stroke="${r.color}" stroke-width="1.5"/>${p.map((v,i)=>`<text x="${X(v[0])+(i===0||i===3?-5:5)}" y="${Y(v[1])+(i<2?13:-5)}" text-anchor="${i===0||i===3?'end':'start'}" fill="#aab9c9" font-size="9">C${i+1}</text>`).join('')}${markers}</svg><p>X [${x0}, ${x1}]　Y [${y0}, ${y1}] cm</p>${objects.filter(k=>layout[k]).map(k=>`<p>● ${objects.length>1?k.replace('debris_','碎屑 '):'当前'} (${layout[k].map(v=>Number(v.toFixed(2))).join(', ')})</p>`).join('')}</div>`;
}
function drawRanges(){const f=spec(),layout=chosen().layout;$('#ranges').innerHTML=Object.entries(f.regions).map(([k,r])=>svgRange(k,r,layout)).join('');if(f.extra_regions){const r=f.extra_regions.pan_dump;$('#ranges').insertAdjacentHTML('beforeend',svgRange('pan',r,layout)+'<p class="frame">碎屑中心间距 ≥ 3.5 cm</p>')}}
function changeFamily(key){family=key;preset='reference';yaw=0;pitch=0;door=0;$('#door').value=0;$('#doorvalue').textContent='0°';document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.key===key));const f=spec();$('#title').textContent=f.title;$('#english').textContent=f.english+' / LONG';$('#steps').innerHTML=f.steps.map((s,i)=>`<span>${String(i+1).padStart(2,'0')} ${s}</span>`).join('');$('#presets').innerHTML=f.presets.map(p=>`<option value="${p.id}">${p.label}</option>`).join('');$('#doorlabel').hidden=family==='table';drawRanges();requestFrame()}
function selectPreset(id){preset=id;$('#presets').value=id;drawRanges();requestFrame()}
async function requestFrame(preview=false){
 if(busy){pending=true;return}busy=true;pending=false;
 const token=family+'|'+preset;$('#status').textContent='更新画面…';$('#status').classList.remove('error');
 if(!last||last.family!==family){$('#loading').classList.remove('hidden');$('#loading').textContent='正在载入完整 Long 场景…'}
 try{const response=await fetch('/api/frame',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({family,preset,yaw,pitch,door,guides:$('#guides').checked,preview})});const result=await response.json();if(!response.ok)throw Error(result.error||'请求失败');if(token===family+'|'+preset){$('#scene').src='data:image/jpeg;base64,'+result.jpeg;last=result;$('#loading').classList.add('hidden');$('#status').textContent='场景已就绪';$('#caseid').textContent=family.toUpperCase()+' / '+preset+' / seed 7';$('#details').textContent=JSON.stringify({task:spec().env,preset,seed:7,source:spec().source,measured_world_cm:result.measured},null,2)}}catch(e){$('#status').textContent=e.message;$('#status').classList.add('error');$('#loading').textContent=e.message}finally{busy=false;if(pending)requestFrame(false)}
}
$('#presets').onchange=e=>selectPreset(e.target.value);
$('#prev').onclick=()=>{const a=spec().presets,i=a.findIndex(p=>p.id===preset);selectPreset(a[(i-1+a.length)%a.length].id)};
$('#next').onclick=()=>{const a=spec().presets,i=a.findIndex(p=>p.id===preset);selectPreset(a[(i+1)%a.length].id)};
$('#restore').onclick=()=>requestFrame();$('#guides').onchange=()=>requestFrame();
$('#home').onclick=()=>{yaw=0;pitch=0;requestFrame()};$('#top').onclick=()=>{yaw=0;pitch=55;requestFrame()};
$('#door').oninput=e=>{$('#doorvalue').textContent=e.target.value+'°'};$('#door').onchange=e=>{door=Number(e.target.value);requestFrame()};
$('#viewport').onpointerdown=e=>{activePointer={x:e.clientX,y:e.clientY,yaw,pitch};e.currentTarget.setPointerCapture(e.pointerId)};
let timer;$('#viewport').onpointermove=e=>{if(!activePointer)return;yaw=activePointer.yaw+(e.clientX-activePointer.x)*.28;pitch=Math.max(-30,Math.min(60,activePointer.pitch+(e.clientY-activePointer.y)*.22));clearTimeout(timer);timer=setTimeout(()=>requestFrame(true),45)};
$('#viewport').onpointerup=()=>{activePointer=null;clearTimeout(timer);requestFrame()};$('#viewport').onpointercancel=()=>{activePointer=null};
fetch('/api/data').then(r=>r.json()).then(d=>{data=d;$('#families').innerHTML=Object.entries(d.families).map(([k,f])=>`<button data-key="${k}">${f.title}</button>`).join('');document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>changeFamily(b.dataset.key));changeFamily('package')}).catch(e=>{$('#loading').textContent=e.message});
