// Exercise the exported scripts with a minimal DOM, without a browser or network.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const filename=process.argv[2];
if(!filename)throw Error('Usage: node check_offline.cjs exported.html');
const html=fs.readFileSync(filename,'utf8');
const payload=html.match(/<script id="offline-data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
assert(!script.includes('fetch('));
assert(!/<script[^>]+src=/.test(html));
assert(!/<link[^>]+href=/.test(html));
assert(html.includes('id="offline-view"'));
const nodes=new Map();
function node(id){
 if(!nodes.has(id))nodes.set(id,{id,value:'0',textContent:'',innerHTML:'',checked:true,hidden:false,classList:{add(){},remove(){},toggle(){}},setPointerCapture(){},insertAdjacentHTML(position,text){this.innerHTML+=text}});
 return nodes.get(id);
}
node('offline-data').textContent=payload;
const buttons=['package','table','juice'].map(key=>({...node('nav-'+key),dataset:{key}}));
const context=vm.createContext({document:{querySelector:s=>node(s.slice(1)),getElementById:node,querySelectorAll:()=>buttons},console,setTimeout:()=>0,clearTimeout(){},verify:assert});
vm.runInContext(script,context);
vm.runInContext(`
 let checks=0;
 for(const fam of Object.keys(data.families)){
   changeFamily(fam);
   for(const p of spec().presets){
     selectPreset(p.id);
     for(const view of offlineBundle.views){
       for(const opened of (fam==='table'?[0]:[0,75])){
         for(const lines of [false,true]){
           yaw=view.yaw;pitch=view.pitch;door=opened;$('#guides').checked=lines;
           requestFrame();
           verify($('#scene').src.startsWith('data:image/webp;base64,'));
           verify($('#scene').src.slice(23)===offlineBundle.images[[fam,p.id,view.id,opened,lines?1:0].join('/')]);
           verify($('#offline-view').value===view.id);
           verify($('#status').textContent.startsWith('离线就绪'));
           checks++;
         }
       }
     }
   }
 }
 verify(checks===1044);console.log('PASS: '+checks+' offline states, layout/range updates, view selections, no external resource dependencies');
`,context);
