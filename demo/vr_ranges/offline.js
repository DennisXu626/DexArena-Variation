async function requestFrame(preview=false){
 const view=pitch>30?offlineBundle.views.find(v=>v.id==='top'):offlineBundle.views.filter(v=>v.id!=='top').reduce((a,b)=>Math.abs(a.yaw-yaw)<=Math.abs(b.yaw-yaw)?a:b);
 const opened=family==='table'?0:(door>=37.5?75:0);
 const key=[family,preset,view.id,opened,$('#guides').checked?1:0].join('/');
 const jpeg=offlineBundle.images[key];
 if(!jpeg){$('#status').textContent='缺少离线画面';return}
 $('#scene').src='data:image/webp;base64,'+jpeg;
 $('#offline-view').value=view.id;
 if(!preview){yaw=view.yaw;pitch=view.pitch}
 last={family,preset};$('#loading').classList.add('hidden');
 $('#status').textContent='离线就绪 · '+view.label;
 $('#caseid').textContent=family.toUpperCase()+' / '+preset+' / seed 7';
 $('#details').textContent=JSON.stringify({task:spec().env,preset,seed:7,source:spec().source,measured_world_cm:offlineBundle.measurements[family][preset],view:view.label},null,2);
}
// BOOT
const offlineBundle=JSON.parse(document.getElementById('offline-data').textContent);
data=offlineBundle.data;
$('#families').innerHTML=Object.entries(data.families).map(([k,f])=>`<button data-key="${k}">${f.title}</button>`).join('');
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>changeFamily(b.dataset.key));
$('#offline-view').onchange=e=>{const view=offlineBundle.views.find(v=>v.id===e.target.value);yaw=view.yaw;pitch=view.pitch;requestFrame()};
$('#door').oninput=e=>{door=Number(e.target.value);$('#doorvalue').textContent=door+'°';requestFrame()};
$('#door').onchange=$('#door').oninput;
changeFamily('package');
