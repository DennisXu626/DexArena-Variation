"use strict";
const el = id => document.getElementById(id);
const pic = el("frame");
const legend = document.querySelector(".legend");
const cabinetLegend = legend.innerHTML;
const scope = document.createElement("p");
scope.id = "scope";
legend.after(scope);
el("scene").onchange = e => switchScene(e.target.value);
el("case").onchange = e => request("case", {case:e.target.value});
function showScene(s) {
  const cabinet = s.scene === "cabinet", cases = s.cases || [];
  el("scene").value = s.scene;
  document.querySelector("h1").textContent = el("scene").selectedOptions[0].textContent + " · 初始化演示";
  el("door").closest("label").hidden = !cabinet;
  el("case-field").hidden = !cases.length;
  if (cases.length) {
    el("case").replaceChildren(...cases.map(([id,name]) => new Option(id + " · " + name,id)));
    el("case").value = s.case;
  }
  el("reset").textContent = cases.length ? "换一个通过样点" : "重新随机摆放";
  if (cabinet) legend.innerHTML = cabinetLegend;
  else {
    legend.replaceChildren(document.createTextNode(cases.length ? "实测点支持的范围" : "核心采样范围"));
    for (const [label,color] of Object.entries(s.colors)) {
      const span=document.createElement("span"), swatch=document.createElement("i");
      swatch.style.background=color; span.append(swatch,label); legend.append(span);
    }
  }
  scope.textContent = cabinet ? "" : cases.length
    ? "PR #58 · 每次重放当前阶段的一条人工通过记录。色区是所测位置的包络。"
    : "PR #43 · 同事已遥操审核矩形核心区。当前修订未附逐点人工记录。";
  if (!cabinet) {
    const names={box:"纸箱",plate:"盘子",apple:"苹果",laptop:"笔记本",keyboard:"键盘",mouse:"鼠标"};
    const poses=Object.entries(s.measured).map(([key,[x,y,yaw]]) =>
      names[key]+" ("+(100*x).toFixed(1)+", "+(100*y).toFixed(1)+") cm / "+yaw.toFixed(0)+"°");
    scope.textContent+="　世界 XY / 朝向："+poses.join("　");
  }
}
const cached = new Map();
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
let current="cabinet", shown, desiredView={yaw:0,pitch:0}, desiredDoor=0, drag, ended=false;
let busy=true, pending=null, inFlight=0, tick=0, settle=0, serial=Date.now()*1000, foreground=0;
let sceneFields="", lastHint="", warmTimer;
const applied = new Map();

function status(message, error=false) {
  if(message!==lastHint || error) {
    lastHint=message;
    el("status").textContent=message;
    el("status").setAttribute("role",error?"alert":"status");
  }
}
function controls(){
  for(const id of ["reset","case","door","yaw","home"]) el(id).disabled=ended||busy||!shown;
  el("scene").disabled=ended||busy;
  el("quit").disabled=ended;
}
async function readFrame(response){
  if(response.status===204)return null;
  if(!response.ok)throw Error((await response.json()).error||response.status);
  let state,src;
  if(response.headers.get("Content-Type")?.includes("application/x-dex-frame")){
    const raw=await response.arrayBuffer();
    const end=4+new DataView(raw).getUint32(0);
    state=JSON.parse(new TextDecoder().decode(new Uint8Array(raw,4,end-4)));
    src=URL.createObjectURL(new Blob([raw.slice(end)],{type:"image/jpeg"}));
  } else {
    const v=await response.json();state=v.state;src="data:image/jpeg;base64,"+v.jpeg;
  }
  const im=new Image();im.src=src;
  try { await im.decode(); } catch(error){release(src);throw error;}
  return {state,src};
}
function release(src){if(src?.startsWith("blob:"))URL.revokeObjectURL(src);}
function display(entry, sync) {
  const s=entry.state;
  shown=s;pic.src=entry.src;
  const key=[s.scene,s.seed,s.case,JSON.stringify(s.measured)].join("|");
  if(key!==sceneFields){showScene(s);sceneFields=key;}
  if(sync){
    desiredView={yaw:s.yaw,pitch:s.pitch}; desiredDoor=s.angle;
    el("door").max=Math.round(s.max_angle);el("door").value=Math.round(s.angle);
    el("angle").value=Math.round(s.angle)+"°";el("yaw").value=s.yaw;
  }
  el("seed").textContent="种子 "+s.seed;
  el("selected").textContent=s.selected?"已选中："+s.selected:"";
  status("拖动转视角，单击物体可查看后方。空格重新摆放。"+(s.scene==="cabinet"?" O / C 开关门。":""));
}
function remember(stage,item,seq,sync=false){
  if(!item)return;
  if(seq<(applied.get(stage)??-1)){release(item.src);return;}
  applied.set(stage,seq);
  const old=cached.get(stage);
  cached.set(stage,item);
  if(current===stage && !ended)display(item,sync);
  if(old)release(old.src);
}
async function send(payload){
  const response=await fetch("/api/action",{method:"POST",
    headers:{"Content-Type":"application/json","Accept":"application/x-dex-frame"},
    body:JSON.stringify(payload)});
  return readFrame(response);
}
function pose(){return {...desiredView,...(current==="cabinet"?{degrees:desiredDoor}:{})};}
function flush(){
  cancelAnimationFrame(tick);tick=0;
  if(!pending||inFlight>=3||busy||ended)return;
  const item=pending;pending=null;inFlight++;
  send(item).then(frame=>remember(item.target,frame,item.seq)).catch(error=>{
    if(current===item.target && !ended && item.seq===serial)status("画面未更新："+error.message,true);
  }).finally(()=>{inFlight--;schedule();});
}
function schedule(){
  if(pending && !busy && !tick && inFlight<3)tick=requestAnimationFrame(flush);
}
function motion(preview=true){
  if(busy||ended||!shown)return;
  clearTimeout(settle);
  pending={action:"motion",...pose(),preview,seq:++serial,target:current};
  schedule();
  settle=preview?setTimeout(()=>{settle=0;motion(false);},115):0;
}
function finishGesture(){
  if(settle){clearTimeout(settle);settle=0;motion(false);}
}
async function switchScene(stage){
  if(ended||!el("scene").querySelector('option[value="'+stage+'"]'))return;
  // Commit the latest pose of the outgoing scene, even on a fast menu change.
  if(shown && (settle||pending)){clearTimeout(settle);settle=0;pending=null;
    const target=current,seq=++serial;
    send({action:"motion",...pose(),preview:false,seq,target}).then(v=>remember(target,v,seq)).catch(()=>{});
  }
  const epoch=++foreground;
  current=stage;drag=null;
  const hit=cached.get(stage);
  if(hit){busy=false;display(hit,true);controls();return;}
  shown=null;busy=true;controls();status("正在准备场景…");
  const seq=++serial;
  try{
    const v=await send({action:"scene",scene:stage,seq});
    remember(stage,v,seq,true);
  }catch(error){if(foreground===epoch)status("场景加载失败："+error.message,true);}
  finally{if(foreground===epoch){busy=false;controls();}}
}
async function request(action,args={}){
  if(ended)return;
  if(action==="scene")return switchScene(args.scene);
  if(action==="door"){desiredDoor=args.degrees;motion();return;}
  if(action==="view"){view(args.yaw,args.pitch);return;}
  if(action==="frame")return switchScene(current);
  if(busy && action!=="close")return;
  const target=current;
  if(action==="close"){
    ended=true;clearTimeout(warmTimer);clearTimeout(settle);pending=null;controls();
    try{const r=await fetch("/api/close",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});
        if(!r.ok)throw Error(r.status);status("会话已结束，可以关闭此页。");}
    catch(error){status("结束会话失败："+error.message,true);}
    return;
  }
  clearTimeout(settle);settle=0;pending=null;
  busy=true;controls();if(action==="reset")status("正在重新摆放物体…");
  const seq=++serial;
  try{remember(target,await send({action,...args,target,seq}),seq,true);}
  catch(error){status("操作失败："+error.message,true);}
  finally{busy=false;controls();}
}
async function warmMenu(){
  if(ended)return;
  try{
    const res=await fetch("/api/warm");if(!res.ok)return;
    const {ready,failed}=await res.json();
    for(const stage of ready){
      if(cached.has(stage)||stage===current)continue;
      const response=await fetch("/api/cached/"+stage,{headers:{Accept:"application/x-dex-frame"}});
      const frame=await readFrame(response);
      if(cached.has(stage)||stage===current){if(frame)release(frame.src);}
      else remember(stage,frame,0);
    }
    const waiting=Object.keys(failed);
    el("warm").textContent=waiting.length?"预加载失败："+waiting.join("、"):
      ready.length<7?"预加载 "+ready.length+"/7":"";
    if(ready.length+waiting.length<7)warmTimer=setTimeout(warmMenu,1000);
  }catch(error){el("warm").textContent="预加载状态暂不可用";}
}
function door(){desiredDoor=Number(el("door").value);el("angle").value=desiredDoor+"°";motion();}
function view(yaw,pitch){
  if(desiredView.yaw===yaw && desiredView.pitch===pitch)return;
  desiredView={yaw,pitch};el("yaw").value=yaw;motion();
}
el("door").oninput = door;
el("door").onchange=el("yaw").onchange=finishGesture;
el("yaw").oninput = e => view(Number(e.target.value), desiredView?.pitch || 0);
el("reset").onclick = () => request("reset");
el("home").onclick = () => view(0, 0);
el("quit").onclick = () => request("close");
pic.onpointerdown = e => {
  if (!shown || ended || drag || e.button !== 0 || el("reset").disabled) return;
  drag = {id:e.pointerId, x:e.clientX, y:e.clientY, view:desiredView, moved:false};
  if (e.isTrusted) pic.setPointerCapture(e.pointerId);
};
function move(e) {
  if (!drag || drag.id !== e.pointerId) return;
  const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
  if (Math.hypot(dx,dy)>3) drag.moved=true;
  if (drag.moved) {
    view(clamp(Math.round(drag.view.yaw+dx*.28),-180,180),
         clamp(Math.round(drag.view.pitch+dy*.16),-25,40));
  }
}
pic.onpointermove=move;
pic.onpointerup=e=>{
  if (!drag || drag.id !== e.pointerId) return;
  move(e);
  if (!drag.moved) {
    const rect=pic.getBoundingClientRect();
    request("pick",{frame:shown.frame,x:clamp((e.clientX-rect.left)/rect.width,0,1),
                    y:clamp((e.clientY-rect.top)/rect.height,0,1)});
  }
  else finishGesture();
  drag=null;
};
pic.onpointercancel=()=>{if(drag?.moved)finishGesture();drag=null};
pic.oncontextmenu=e=>e.preventDefault();
document.onkeydown=e=>{
  if (e.repeat || ended || !shown || el("reset").disabled || ["INPUT","SELECT","BUTTON"].includes(e.target.tagName)) return;
  if (e.code==="Space") {e.preventDefault();request("reset")}
  if (shown.scene==="cabinet" && (e.code==="KeyO" || e.code==="KeyC")) {
    el("door").value = e.code==="KeyO" ? Math.round(shown.max_angle) : 0;
    door();
  }
};
request("frame");
void warmMenu();
