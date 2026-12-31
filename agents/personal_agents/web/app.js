'use strict';
const $=id=>document.getElementById(id);
let csrf=null, catalog=[],tasks=[],draft=null,refreshing=false;
const TD=$('tdForm');
function node(tag,value,cls){const e=document.createElement(tag);if(value!==undefined)e.textContent=value;if(cls)e.className=cls;return e}
function btn(label,fn){const b=node('button',label,'secondary');b.type='button';b.onclick=()=>action(fn);return b}
async function api(path,body){
  const opt=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf||''},body:JSON.stringify(body)};
  const r=await fetch(path,opt);const data=await r.json();if(!r.ok)throw Error(data.error||'Request failed');return data;
}
function say(s,error=false){$('notice').textContent=s;$('notice').className='notice'+(error?' error':'')}
async function action(fn){try{await fn()}catch(e){say(e.message,true)}}
function date(id){let v=$(id).value;return v?new Date(v).toISOString():null}
function statusLabel(s){return s.replace('_',' ')}
function fillSelect(name,kind,optional=false){
  const el=TD.elements[name],old=el.value;el.replaceChildren(new Option(optional?'None / enter manually':'Select confirmed dataset',''));
  for(const d of catalog.filter(d=>d.geometry.startsWith(kind)&&d.crs_valid&&(kind==='Raster'||d.feature_count===1)))el.add(new Option(d.name+' · '+d.crs,d.id));
  if([...el.options].some(o=>o.value===old))el.value=old;
}
function showCatalog(){
  const host=$('catalog');host.replaceChildren();
  if(!catalog.length)host.append(node('p','No catalog entries. Refresh the host-approved catalog.'));
  for(const d of catalog){const card=node('div',undefined,'dataset');card.append(node('b',d.name),node('div',d.geometry+' · '+(d.crs||'CRS unknown'),'meta'),node('div',d.type==='vector'?d.feature_count+' feature(s)':'Raster imagery'),node('div','Extent: '+d.extent.map(x=>Number(x).toFixed(3)).join(', '),'meta'),node('div',d.path,'meta'));host.append(card)}
  fillSelect('polygon_id','Polygon');fillSelect('centerline_id','LineString');fillSelect('tie_id','Point',true);fillSelect('imagery_id','Raster',true);toggleTie();
}
function toggleTie(){$('manualTie').classList.toggle('hidden',!!TD.elements.tie_id.value)}
TD.elements.tie_id.onchange=toggleTie;
function showTasks(){
  $('stats').replaceChildren();for(const s of ['queued','running','awaiting_input','completed','failed']){let d=node('div',undefined,'stat');d.append(node('b',tasks.filter(t=>t.status===s).length),node('span',statusLabel(s)));$('stats').append(d)}
  const host=$('tasks');host.replaceChildren();const filter=$('filter').value;
  for(const t of tasks.filter(t=>!filter||t.status===filter)){
    const card=node('article',undefined,'task'),line=node('div',undefined,'taskline'),left=node('div');
    left.append(node('h3',t.title),node('div',t.tool.replaceAll('_',' ')+' · Priority '+['','High','Normal','Low'][t.priority],'meta'));
    line.append(left,node('span',statusLabel(t.status),'status '+t.status));card.append(line);
    const due=t.due?new Date(t.due).toLocaleString():'—',deadline=t.deadline?new Date(t.deadline).toLocaleString():'—';
    card.append(node('div','Scheduled: '+due+'  |  Deadline: '+deadline+(t.repeat_seconds?' · Recurring':''),'meta'));
    if(t.deadline&&new Date(t.deadline)<new Date()&&!['completed','failed'].includes(t.status))card.append(node('span','Deadline overdue','error'));
    if(t.error)card.append(node('p',t.error,'error'));
    const actions=node('div',undefined,'actions');
    if(t.status==='awaiting_input'){
      if(t.tool==='technical_description')actions.append(btn('Confirm inputs',()=>{draft=t.id;$('draftLabel').textContent='Awaiting inputs for: '+t.title;TD.scrollIntoView({behavior:'smooth'});}));
      if(t.tool==='reminder')actions.append(btn('Schedule reminder',()=>{const v=prompt('Reminder time (YYYY-MM-DDTHH:MM in your local time)');if(!v)return;const at=new Date(v);if(isNaN(at))throw Error('Invalid date');return api('/api/tasks/'+t.id+'/submit',{params:{message:t.title},due:at.toISOString(),priority:t.priority}).then(refresh)}));
      if(t.tool==='todo')actions.append(btn('Mark complete',()=>api('/api/tasks/'+t.id+'/complete',{}).then(refresh)));
    }
    if(t.status==='failed')actions.append(btn('Retry / reconfirm',()=>api('/api/tasks/'+t.id+'/retry',{}).then(refresh)));
    actions.append(btn('Progress log',async()=>{$('detailTitle').textContent=t.title;const logs=await api('/api/tasks/'+t.id+'/logs');$('logText').textContent=logs.map(l=>new Date(l.at).toLocaleString()+'  '+l.message).join('\n');$('details').showModal()}));
    for(const f of t.outputs||[]){const a=node('a',f);a.href='/api/files/'+t.id+'/'+encodeURIComponent(f);a.download=f;actions.append(a)}
    card.append(actions);host.append(card);
  }
  if(!host.children.length)host.append(node('p','No matching tasks yet.'));
}
async function refresh(){
  if(refreshing)return;refreshing=true;
  try{const [ts,ds,events]=await Promise.all([api('/api/tasks'),api('/api/catalog'),api('/api/events')]);tasks=ts;
    if(JSON.stringify(catalog)!==JSON.stringify(ds)){catalog=ds;showCatalog()}else if(!$('catalog').children.length)showCatalog();
    showTasks();$('events').replaceChildren(...events.map(e=>node('div',new Date(e.at).toLocaleString()+' · '+e.message,'event')));if(!events.length)$('events').append(node('p','Completion, failure and reminder notices appear here.'));
  }finally{refreshing=false}
}
async function enter(){const s=await api('/api/session');$('workspace').textContent=s.workspace;if(!s.authenticated)return;csrf=s.csrf;$('login').classList.add('hidden');$('desk').classList.remove('hidden');$('logout').classList.remove('hidden');await refresh()}
$('loginForm').onsubmit=e=>{e.preventDefault();api('/api/login',{key:$('key').value}).then(()=>{$('key').value='';return enter()}).catch(err=>$('loginError').textContent=err.message)};
$('logout').onclick=()=>api('/api/logout',{}).then(()=>location.reload());
$('refresh').onclick=()=>action(refresh);$('filter').onchange=showTasks;
$('commandForm').onsubmit=e=>{e.preventDefault();action(async()=>{const r=await api('/api/command',{command:$('command').value});$('command').value='';await refresh();const t=tasks.find(t=>t.id===r.id);if(t?.tool==='technical_description'){draft=t.id;$('draftLabel').textContent='Awaiting inputs for: '+t.title;TD.scrollIntoView({behavior:'smooth'})}say('Draft created. Confirm missing inputs in the task list.')})};
$('quickForm').onsubmit=e=>{e.preventDefault();action(async()=>{const tool=$('quickTool').value,message=$('quickMessage').value;const repeat=Number($('quickRepeat').value);if(tool==='todo'&&repeat)throw Error('Recurring reminders only');await api('/api/tasks',{tool,title:message,params:{message},priority:Number($('quickPriority').value),due:date('quickDue'),deadline:date('quickDeadline'),repeat_seconds:repeat});$('quickMessage').value='';say('Task saved');await refresh()})};
$('scan').onclick=()=>action(async()=>{await api('/api/catalog/scan',{});say('Catalog scan queued. Refresh when it completes.');await refresh()});
$('clearDraft').onclick=()=>{draft=null;TD.reset();$('draftLabel').textContent='Create a new technical task, or select an awaiting-input task below.';showCatalog()};
$('fillDemo').onclick=()=>action(async()=>{
  const get=n=>catalog.find(d=>d.path.replaceAll('\\','/').includes('/synthetic-inputs/')&&d.path.replaceAll('\\','/').endsWith('/'+n));
  const p=get('formation.geojson'),c=get('centerline.geojson'),t=get('tie.geojson');if(!p||!c||!t)throw Error('Refresh catalog for the bundled synthetic inputs first.');
  const vals={project_name:'Synthetic FMR',location:'Synthetic test site',polygon_id:p.id,centerline_id:c.id,tie_id:t.id,tie_reference:'Synthetic control — NOT BLLM',project_crs:'EPSG:32651',starting_corner:1,prepared_by:'Synthetic demonstration',page_size:'A4'};
  for(const [k,v] of Object.entries(vals))TD.elements[k].value=v;TD.elements.confirmed.checked=false;toggleTie();say('Synthetic inputs filled. Review and confirm before queuing.');
});
TD.onsubmit=e=>{e.preventDefault();action(async()=>{
 const p={};for(const [k,v] of new FormData(TD))p[k]=v;
 for(const k of ['confirmed','imagery_authorized'])p[k]=TD.elements[k].checked;
 p.starting_corner=Number(p.starting_corner);if(!p.tie_id){if(!p.tie_x||!p.tie_y)throw Error('Verified tie coordinates required');p.tie_x=Number(p.tie_x);p.tie_y=Number(p.tie_y)}
 const body={params:p,priority:Number($('tdPriority').value),deadline:date('tdDeadline')};
 if(draft)await api('/api/tasks/'+draft+'/submit',body);else await api('/api/tasks',{...body,tool:'technical_description',title:p.project_name});
 draft=null;$('draftLabel').textContent='Create a new technical task, or select an awaiting-input task below.';TD.elements.confirmed.checked=false;say('Technical description queued. Review the task progress.');await refresh()
})};
$('closeDetail').onclick=()=>$('details').close();
enter().catch(e=>$('loginError').textContent=e.message);setInterval(()=>{if(csrf)refresh().catch(()=>{})},5000);
