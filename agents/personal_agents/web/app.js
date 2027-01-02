'use strict';
const $=id=>document.getElementById(id);
let csrf=null, catalog=[],tasks=[],draft=null,careerDraft=null,careerReportId=null,careerReport=null,careerApplications=[],manualJobs=[],refreshing=false;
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
      if(t.tool==='career_search')actions.append(btn('Confirm career inputs',()=>openCareerDraft(t)));
      if(t.tool==='application_prepare')actions.append(btn('Confirm preparation inputs',()=>openApplicationDraft(t)));
      if(t.tool==='reminder')actions.append(btn('Schedule reminder',()=>{const v=prompt('Reminder time (YYYY-MM-DDTHH:MM in your local time)');if(!v)return;const at=new Date(v);if(isNaN(at))throw Error('Invalid date');return api('/api/tasks/'+t.id+'/submit',{params:{message:t.title},due:at.toISOString(),priority:t.priority}).then(refresh)}));
      if(t.tool==='todo')actions.append(btn('Mark complete',()=>api('/api/tasks/'+t.id+'/complete',{}).then(refresh)));
    }
    if(t.status==='completed'&&t.tool==='application_prepare')actions.append(btn('Review application package',()=>showApplication(t.id)));
    if(t.status==='completed'&&t.tool==='career_search')actions.append(btn('Review shortlist',()=>showCareerResults(t.id)));
    if(t.tool==='career_search'&&t.repeat_seconds&&['queued','running'].includes(t.status))actions.append(btn('Stop future searches',async()=>{if(confirm('Stop recurring search? An active run may finish.')){await api('/api/tasks/'+t.id+'/stop-repeat',{});await refresh()}}));
    if(t.status==='failed')actions.append(btn('Retry / reconfirm',()=>api('/api/tasks/'+t.id+'/retry',{}).then(refresh)));
    actions.append(btn('Progress log',async()=>{$('detailTitle').textContent=t.title;const logs=await api('/api/tasks/'+t.id+'/logs');$('logText').textContent=logs.map(l=>new Date(l.at).toLocaleString()+'  '+l.message).join('\n');$('details').showModal()}));
    for(const f of t.outputs||[]){const a=node('a',f);a.href='/api/files/'+t.id+'/'+encodeURIComponent(f);a.download=f;actions.append(a)}
    card.append(actions);host.append(card);
  }
  if(!host.children.length)host.append(node('p','No matching tasks yet.'));
}
async function refresh(){
  if(refreshing)return;refreshing=true;
  try{const [ts,ds,events,apps]=await Promise.all([api('/api/tasks'),api('/api/catalog'),api('/api/events'),api('/api/career/applications')]);tasks=ts;if(JSON.stringify(careerApplications)!==JSON.stringify(apps)||!$('careerApplications').children.length){careerApplications=apps;showCareerApplications()}
    if(JSON.stringify(catalog)!==JSON.stringify(ds)){catalog=ds;showCatalog()}else if(!$('catalog').children.length)showCatalog();
    showTasks();$('events').replaceChildren(...events.map(e=>node('div',new Date(e.at).toLocaleString()+' · '+e.message,'event')));if(!events.length)$('events').append(node('p','Completion, failure and reminder notices appear here.'));
  }finally{refreshing=false}
}
async function enter(){const s=await api('/api/session');$('workspace').textContent=s.workspace;if(!s.authenticated)return;csrf=s.csrf;$('login').classList.add('hidden');$('desk').classList.remove('hidden');$('logout').classList.remove('hidden');loadApplicationCandidate();await refresh()}
$('loginForm').onsubmit=e=>{e.preventDefault();api('/api/login',{key:$('key').value}).then(()=>{$('key').value='';return enter()}).catch(err=>$('loginError').textContent=err.message)};
$('logout').onclick=()=>api('/api/logout',{}).then(()=>location.reload());
$('refresh').onclick=()=>action(refresh);$('filter').onchange=showTasks;
$('commandForm').onsubmit=e=>{e.preventDefault();action(async()=>{const r=await api('/api/command',{command:$('command').value});$('command').value='';await refresh();const t=tasks.find(t=>t.id===r.id);if(t?.tool==='technical_description'){draft=t.id;$('draftLabel').textContent='Awaiting inputs for: '+t.title;TD.scrollIntoView({behavior:'smooth'})}else if(t?.tool==='career_search')openCareerDraft(t);else if(t?.tool==='application_prepare')openApplicationDraft(t);say('Draft created. Confirm missing inputs in the task list.')})};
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
const list=(v,separator=',')=>v.split(separator).map(x=>x.trim()).filter(Boolean);
const stages=['shortlisted','draft_reviewed','applied_manually','interview','offer','rejected','withdrawn'];
const stageLabel=s=>s.replaceAll('_',' ');
function openCareerDraft(t){careerDraft=t.id;$('careerDraftLabel').textContent='Awaiting confirmation: '+t.title;$('careerPanel').scrollIntoView({behavior:'smooth'})}
function careerMode(){
 const m=$('careerMode').value;$('careerProfile').classList.toggle('hidden',m==='demo');$('careerManual').classList.toggle('hidden',m!=='manual');$('careerBoards').classList.toggle('hidden',m!=='boards');$('careerJobSpy').classList.toggle('hidden',m!=='jobspy')
}
$('careerMode').onchange=careerMode;
for(let i=0;i<6;i++){
 const row=node('div',undefined,'three');const lab=(title,control)=>{const l=node('label',title);l.append(control);return l};
 const source=node('select');source.id='boardProvider'+i;source.add(new Option('Greenhouse','greenhouse'));source.add(new Option('Lever','lever'));
 const slug=node('input');slug.id='boardSlug'+i;slug.placeholder='Employer board ID';
 const company=node('input');company.id='boardCompany'+i;company.placeholder='Employer name';
 row.append(lab('Provider',source),lab('Board ID',slug),lab('Employer',company));$('careerBoardRows').append(row)
}
$('careerPresets').onclick=()=>action(async()=>{const x=await api('/api/career/sources');for(let i=0;i<6;i++){const b=x.boards[i];$('boardProvider'+i).value=b.provider;$('boardSlug'+i).value=b.slug;$('boardCompany'+i).value=b.company}say('Recommended boards filled. Review and authorize before running.')});
function currentManual(){return {title:$('careerJobTitle').value,company:$('careerCompany').value,location:$('careerLocation').value,deadline:$('careerClosing').value,url:$('careerURL').value,skills:list($('careerJobSkills').value),description:$('careerDescription').value}}
function clearManual(){for(const id of ['careerJobTitle','careerCompany','careerLocation','careerClosing','careerURL','careerJobSkills','careerDescription'])$(id).value=''}
$('careerAddJob').onclick=()=>action(()=>{const j=currentManual();if(!j.title||!j.company||!j.url)throw Error('Enter title, employer and source URL');if(manualJobs.length>=29)throw Error('Maximum 30 listings');manualJobs.push(j);clearManual();$('careerJobCount').textContent=manualJobs.length+' additional listing(s): '+manualJobs.map(j=>j.title).join(', ')});
$('careerNew').onclick=()=>{careerDraft=null;manualJobs=[];$('careerJobCount').textContent='0 additional listings';$('careerForm').reset();careerMode();$('careerDraftLabel').textContent='Create a career search or confirm a secretary draft.'};
$('careerForm').onsubmit=e=>{e.preventDefault();action(async()=>{
 const mode=$('careerMode').value;const p={mode,sponsorship:$('careerSponsor').value,confirmed:$('careerConfirm').checked};
 if(mode!=='demo')p.profile={name:$('careerName').value,skills:list($('careerSkills').value),facts:list($('careerFacts').value,'\n'),roles:list($('careerRoles').value),regions:list($('careerRegions').value)};
 if(mode==='manual'){const j=currentManual();p.jobs=[...manualJobs];if(j.title||j.company||j.url)p.jobs.push(j)}
 if(mode==='boards'){p.authorize_boards=$('careerAuthorize').checked;p.boards=[];for(let i=0;i<6;i++){const slug=$('boardSlug'+i).value,company=$('boardCompany'+i).value;if(slug||company)p.boards.push({provider:$('boardProvider'+i).value,slug,company})}}
 if(mode==='jobspy'){p.authorize_jobspy=$('spyAuthorize').checked;p.query={site:$('spySite').value,country:$('spyCountry').value,term:$('spyTerm').value,location:$('spyLocation').value,hours:Number($('spyHours').value),limit:Number($('spyLimit').value),job_type:$('spyType').value,remote:$('spyRemote').checked}}
 const body={params:p,priority:Number($('careerPriority').value),due:date('careerDue'),repeat_seconds:mode==='boards'?Number($('careerRepeat').value):mode==='jobspy'?Number($('spyRepeat').value):0};
 if(careerDraft)await api('/api/tasks/'+careerDraft+'/submit',body);else await api('/api/tasks',{...body,tool:'career_search',title:'Career opportunity search'});
 careerDraft=null;$('careerConfirm').checked=false;$('careerDraftLabel').textContent='Career search queued.';say('Career search scheduled. Review the resulting shortlist in Tasks & outputs.');await refresh()
})};
function showCareerApplications(){
 const host=$('careerApplications');host.replaceChildren();
 for(const a of careerApplications){
   const j=a.job;const card=node('article',undefined,'task');const line=node('div',undefined,'taskline');const title=node('div');title.append(node('h3',j.title),node('div',j.company+' · '+j.location+(a.synthetic?' · Synthetic':'') ,'meta'));line.append(title,node('span',stageLabel(a.status),'status'));card.append(line);
   card.append(node('div','Deadline: '+(j.deadline||'not stated')+' | Updated: '+new Date(a.updated).toLocaleString(),'meta'));
   if(a.notes)card.append(node('p',a.notes));
   const stage=node('select');for(const s of stages)stage.add(new Option(stageLabel(s),s));stage.value=a.status;
   const notes=node('input');notes.placeholder='Optional private notes';notes.value=a.notes;const edit=node('div',undefined,'two');edit.append(stage,notes);card.append(edit);
   const actions=node('div',undefined,'actions');
   actions.append(btn('Save manual stage',async()=>{if(!confirm('Confirm this is your actual manual stage (or a synthetic test). Nothing will be submitted.'))return;await api('/api/career/track',{task_id:a.task_id,job_id:a.id,status:stage.value,notes:notes.value,confirmed:true});await refresh()}));
   const when=node('input');when.type='datetime-local';when.setAttribute('aria-label','Follow-up reminder date and time');card.append(when);
   actions.append(btn('Schedule reminder',async()=>{if(!when.value)throw Error('Select reminder date and time');await api('/api/career/remind',{application_id:a.id,due:new Date(when.value).toISOString(),confirmed:true});await refresh();say('Follow-up reminder scheduled.')}));
   if(a.reminders.length)card.append(node('p',a.reminders.length+' scheduled reminder(s)','meta'));
   if(a.history.length)card.append(node('p','History: '+a.history.map(h=>stageLabel(h.status)+' ('+new Date(h.at).toLocaleDateString()+')').join(' · '),'meta'));
   card.append(actions);host.append(card)
 }
 if(!host.children.length)host.append(node('p','No tracked applications yet. Shortlist a result first.'))
}
async function showCareerResults(id){
 careerReportId=id;careerReport=await api('/api/career/results/'+id);const r=careerReport;
 $('careerResults').classList.remove('hidden');$('careerSummary').textContent=(r.mode==='demo'?'SYNTHETIC — not real vacancies. ':'')+r.counts.unique+' unique listings · '+r.counts.shortlist+' reviewable matches. '+(r.counts.new_matches===undefined?'':r.counts.new_matches+' new. ')+r.scoring+' · Sources: '+r.sources.map(s=>s.source+' ('+s.status+')'+(s.note?' — '+s.note:'')).join(', ');
 const host=$('careerJobs');host.replaceChildren();
 for(const j of r.jobs){
   const card=node('article',undefined,'task');const line=node('div',undefined,'taskline');const title=node('div');title.append(node('h3',j.title),node('div',j.company+' · '+j.location,'meta'));line.append(title,node('span',j.score+'/100','status'));card.append(line);
   card.append(node('p','Sponsorship: '+stageLabel(j.sponsorship.status)+' | Deadline: '+(j.deadline||'not stated')),node('div',j.sponsorship.evidence||'No explicit sponsorship evidence.','meta'),node('div','Skills matched: '+(j.matched.join(', ')||'none')+' | review gaps: '+(j.missing.join(', ')||'none listed')+' ('+j.skill_basis+')','meta'),node('div',j.reason,'meta'));
   if(j.discovery){const d=j.discovery,s=d.salary||{};const wage=s.currency&&s.interval&&(s.min_amount!=null||s.max_amount!=null)?' · Pay: '+s.currency+' '+(s.min_amount??'?')+'–'+(s.max_amount??'?')+' / '+s.interval+(s.basis?' ('+s.basis+')':''):'';card.append(node('p','Posted: '+(d.posted||'not stated')+' · Remote flag: '+(d.remote===true?'yes':d.remote===false?'no':'not stated')+(d.employment_type?' · '+d.employment_type:'')+wage,'meta'))}
   if(j.risk_flags?.length)card.append(node('p',j.risk_flags.join(' · '),'error'));
   const actions=node('div',undefined,'actions');
   if(j.url){const a=node('a','Original posting');a.href=j.url;a.target='_blank';a.rel='noopener noreferrer';actions.append(a)}
   if(j.draft){
      actions.append(btn('Prepare separate application package',()=>openPreparation(j)),btn('Read application draft',()=>{$('detailTitle').textContent='Draft — '+j.title;$('logText').textContent=j.draft.cover_letter+'\n\nCV focus: '+j.draft.cv_focus.join(', ')+'\n\n'+j.draft.review_checklist.join('\n');$('details').showModal()}));
      actions.append(btn('Shortlist / track',async()=>{if(careerApplications.some(a=>a.id===j.id)){ $('careerTracker').scrollIntoView({behavior:'smooth'});return };await api('/api/career/track',{task_id:id,job_id:j.id,status:'shortlisted',confirmed:true});await refresh();say('Application tracked. Nothing was submitted.')}));
   }
   card.append(actions);host.append(card)
 }
 $('careerResults').scrollIntoView({behavior:'smooth'})
}
careerMode();
enter().catch(e=>$('loginError').textContent=e.message);setInterval(()=>{if(csrf)refresh().catch(()=>{})},5000);

let applicationDraft=null,applicationReport=null,applicationTask=null;
const appFields={experience:'appExperience',education:'appEducation',credentials:'appCredentials',projects:'appProjects',facts:'appFacts'};
function appCandidate(){return {name:$('appName').value,contact:$('appContact').value,headline:$('appHeadline').value,summary:$('appProfessionalSummary').value,skills:list($('appSkills').value),...Object.fromEntries(Object.entries(appFields).map(([k,id])=>[k,list($(id).value,'\n')]))}}
function fillAppCandidate(c){$('appName').value=c.name||'';$('appContact').value=c.contact||'';$('appHeadline').value=c.headline||'';$('appProfessionalSummary').value=c.summary||'';$('appSkills').value=(c.skills||[]).join(', ');for(const [k,id] of Object.entries(appFields))$(id).value=(c[k]||[]).join('\n')}
function appKey(){return 'agent-application-candidate:'+ $('workspace').textContent}
$('appProfile').onclick=()=>{const c=appCandidate();fillAppCandidate({...c,name:$('careerName').value,skills:list($('careerSkills').value),facts:list($('careerFacts').value,'\n')})};
function checkAppCandidate(c){if(!c||typeof c!=='object'||!c.name||!Array.isArray(c.skills)||!c.skills.length)throw Error('A master CV must include name and verified skills.');for(const k of ['name','contact','headline','summary'])if(c[k]!=null&&(typeof c[k]!=='string'||c[k].length>({name:120,contact:250,headline:160,summary:800}[k])))throw Error('Invalid candidate field: '+k);for(const k of ['skills',...Object.keys(appFields)])if(c[k]!=null&&(!Array.isArray(c[k])||c[k].length>(k==='skills'?80:30)||c[k].some(x=>typeof x!=='string'||x.length>(k==='skills'?120:500))))throw Error('Invalid candidate field: '+k);if(!Object.keys(appFields).some(k=>c[k]?.length))throw Error('Add at least one verified experience or evidence item.');return {name:c.name,contact:c.contact||'',headline:c.headline||'',summary:c.summary||'',skills:c.skills,...Object.fromEntries(Object.keys(appFields).map(k=>[k,c[k]||[]]))}}
$('appImport').onchange=async()=>{const i=$('appImport'),f=i.files?.[0];if(!f)return;try{if(f.size>200000)throw Error('Master CV JSON is too large.');const d=JSON.parse(await f.text());if(d.synthetic===true||d.candidate?.synthetic===true)throw Error('Synthetic examples cannot be saved.');fillAppCandidate(checkAppCandidate(d.candidate||d));$('appMasterConfirm').checked=false;$('appMasterStatus').textContent='Imported — verify and save this private record.';say('Master CV imported. Confirm before saving.')}catch(e){say('Import failed: '+e.message)}finally{i.value=''}};
$('appSave').onclick=()=>action(()=>{if(!$('appMasterConfirm').checked)throw Error('Confirm verified master CV before saving.');const c=checkAppCandidate(appCandidate());localStorage.setItem(appKey(),JSON.stringify(c));$('appMasterStatus').textContent='Saved master CV: '+c.name;say('Verified master CV saved locally in this workspace.')});
function loadApplicationCandidate(){try{const c=JSON.parse(localStorage.getItem(appKey())||'null');if(c){const validated=checkAppCandidate(c);fillAppCandidate(validated);$('appMasterStatus').textContent='Saved master CV: '+validated.name;return validated}}catch{}fillAppCandidate({});$('appMasterConfirm').checked=false;$('appMasterStatus').textContent='No saved master CV for this workspace.';return null}
$('appRestore').onclick=()=>{if(!loadApplicationCandidate())say('Import or save a master CV first.')};
function openApplicationDraft(t){loadApplicationCandidate();applicationDraft=t.id;$('applicationLabel').textContent='Confirm preparation inputs: '+t.title;$('applicationPanel').scrollIntoView({behavior:'smooth'})}
function openPreparation(j){if(j.source==='synthetic'){$('applicationPanel').scrollIntoView({behavior:'smooth'});say('Use Queue synthetic example for fictional job data.');return}applicationDraft=null;const candidate=loadApplicationCandidate();$('appTitle').value=j.title;$('appCompany').value=j.company;$('appUrl').value=j.url;$('appDeadline').value=j.deadline||'';$('appRequirements').value=j.skills.join('\n');$('appRecipient').value='';$('appAttachments').value='';$('appConfirm').checked=false;$('applicationPanel').scrollIntoView({behavior:'smooth'});if(candidate)say('Master CV and vacancy filled automatically. Review and queue the tailored draft.');else say('Save your master CV once for future applications.')}
async function queueApplication(params){const b={params,priority:2};if(applicationDraft)await api('/api/tasks/'+applicationDraft+'/submit',b);else await api('/api/tasks',{...b,tool:'application_prepare',title:params.mode==='synthetic'?'Synthetic preparation example':'Prepare application package'});applicationDraft=null;$('applicationLabel').textContent='Preparation queued. Review package in Tasks & outputs.';say('Preparation queued. No application sent.');await refresh()}
$('applicationDemo').onclick=()=>action(()=>queueApplication({mode:'synthetic',confirmed:true}));
$('applicationForm').onsubmit=e=>{e.preventDefault();action(()=>queueApplication({mode:'manual',confirmed:$('appConfirm').checked,candidate:appCandidate(),notice:{title:$('appTitle').value,company:$('appCompany').value,url:$('appUrl').value,deadline:$('appDeadline').value,recipient:$('appRecipient').value,requirements:list($('appRequirements').value,'\n'),attachments:list($('appAttachments').value,'\n')}}))};
async function showApplication(id){applicationTask=id;applicationReport=await api('/api/application/results/'+id);const r=applicationReport,rev=r.review;
$('applicationReview').classList.remove('hidden');$('appReviewMeta').textContent=(r.synthetic?'SYNTHETIC — ':'')+r.notice.title+' · '+r.notice.company+' · Package '+r.digest.slice(0,12)+(rev?.submitted?' · Manual submission recorded':rev?.digest===r.digest?' · Approved':' · Draft');
$('appReviewText').textContent=['CV',...r.cv.map(x=>x[0]),'','COVER LETTER',...r.letter.map(x=>x[0]),'','EMAIL',r.email,'','CHECKLIST',...r.checklist,...r.warnings].join('\n');
$('appReviewDownloads').replaceChildren();const t=tasks.find(t=>t.id===id);for(const f of t?.outputs||[]){const a=node('a',f);a.href='/api/files/'+id+'/'+encodeURIComponent(f);a.download=f;$('appReviewDownloads').append(a)}
$('appApproval').checked=false;$('appSubmission').classList.toggle('hidden',r.synthetic||rev?.digest!==r.digest||!!rev?.submitted);$('appApprove').disabled=!!rev?.submitted;$('applicationReview').scrollIntoView({behavior:'smooth'})}
$('appApprove').onclick=()=>action(async()=>{if(!applicationReport||!$('appApproval').checked)throw Error('Review and confirm the exact package first.');await api('/api/application/approve',{task_id:applicationTask,digest:applicationReport.digest,confirmed:true});await showApplication(applicationTask);say('Draft version approved; nothing submitted.')});
$('appRecord').onclick=()=>action(async()=>{if(!applicationReport||!$('appNote').value.trim())throw Error('Enter actual submission reference.');if(!confirm('Confirm that you personally submitted this application? Nothing is sent.'))return;await api('/api/application/record-submission',{task_id:applicationTask,digest:applicationReport.digest,confirmed:true,note:$('appNote').value});await showApplication(applicationTask);say('Manual submission recorded.')});
