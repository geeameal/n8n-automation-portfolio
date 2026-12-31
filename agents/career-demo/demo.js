'use strict';
const $=id=>document.getElementById(id),data=window.CAREER_DATA;
const elem=(tag,value,cls)=>{const e=document.createElement(tag);if(value!==undefined)e.textContent=value;if(cls)e.className=cls;return e};
const fmt=s=>s.replaceAll('_',' '),stages=['shortlisted','draft_reviewed','applied_manually','interview','offer','rejected','withdrawn'];
let report=data.prefer,currentJobs=[],selected=null,tracked={};
try{tracked=JSON.parse(localStorage.getItem('career-agent-synthetic-tracker-v1')||'{}')||{}}catch{}
function persist(){try{localStorage.setItem('career-agent-synthetic-tracker-v1',JSON.stringify(tracked))}catch{}}
function button(label,fn,cls='secondary'){const b=elem('button',label,cls);b.type='button';b.onclick=fn;return b}
function chip(value,cls=''){return elem('span',value,'chip '+cls)}
function download(name,content,type){const objectURL=URL.createObjectURL(new Blob([content],{type})),a=elem('a');a.href=objectURL;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(objectURL),1000)}
function stat(v,label){const e=elem('div',undefined,'stat');e.append(elem('b',v),elem('span',label));return e}
$('candidate').textContent=data.profile.name;
for(const s of data.profile.skills)$('skills').append(elem('span',s,'tag'));
for(const s of data.profile.regions)$('regions').append(elem('span',s,'tag'));
for(const s of data.profile.facts)$('facts').append(elem('li',s));
function render(){
 const region=$('region').value,min=Number($('minimum').value),excluded=$('includeExcluded').checked;
 currentJobs=report.jobs.filter(j=>(excluded||j.eligible_for_shortlist)&&(!region||j.location.includes(region))&&j.score>=min);
 $('stats').replaceChildren(stat(report.counts.unique,'Synthetic listings'),stat(report.counts.shortlist,'Reviewable matches'),stat(Object.keys(tracked).length,'Tracked'));
 $('summary').textContent=currentJobs.length+' result(s) shown · Python test run '+report.as_of;
 const host=$('jobs');host.replaceChildren();
 for(const j of currentJobs){
    const card=elem('article',undefined,'job'),head=elem('div',undefined,'jobhead'),title=elem('div');title.append(elem('h3',j.title),elem('div',j.company+' · '+j.location,'muted'));head.append(title,elem('div',j.score+'/100','score'));card.append(head);
    const info=elem('div',undefined,'details');info.append(chip('Sponsorship: '+fmt(j.sponsorship.status),j.sponsorship.status),chip(j.deadline?'Deadline '+j.deadline:'Deadline unstated'));if(!j.eligible_for_shortlist)info.append(chip('Excluded','restrictive'));card.append(info);
    card.append(elem('p','Matched: '+(j.matched.join(', ')||'none')+' · Gaps: '+(j.missing.join(', ')||'none listed'),'matches'),elem('div',j.sponsorship.evidence||'No explicit sponsorship wording found.','evidence'));
    if(!j.eligible_for_shortlist)card.append(elem('p',j.reason,'muted'));
    if(j.draft){const actions=elem('div',undefined,'actions');actions.append(button('Review draft',()=>openDraft(j),'primary'),button(tracked[j.id]?'Tracked':'Shortlist',()=>{if(!tracked[j.id])tracked[j.id]={stage:'shortlisted',reminder:'',history:['shortlisted']};persist();render();$('tracking').scrollIntoView({behavior:'smooth'})}));card.append(actions)}
    host.append(card);
 }
 if(!host.children.length)host.append(elem('p','No results for this filter. Lower the score or change the sponsorship preference.','empty'));
 renderTracker()
}
function openDraft(j){
 selected=j;$('draftTitle').textContent='Draft · '+j.title;$('letter').textContent=j.draft.cover_letter;$('focus').textContent='Matched skills: '+(j.draft.cv_focus.join(', ')||'none')+'. Review gaps: '+(j.draft.gaps.join(', ')||'none listed')+'.';$('checklist').replaceChildren(...j.draft.review_checklist.map(v=>elem('li',v)));$('dialog').showModal()
}
function renderTracker(){
 const host=$('tracker');host.replaceChildren();for(const [id,record] of Object.entries(tracked)){
   const job=data.any.jobs.find(j=>j.id===id);if(!job)continue;const e=elem('article',undefined,'trackerrow');e.append(elem('h3',job.title),elem('div',job.company+' · Synthetic','muted'));
   const meta=elem('div',undefined,'trackmeta'),sl=elem('label','Simulated stage'),stage=elem('select');for(const s of stages)stage.add(new Option(fmt(s),s));stage.value=record.stage;stage.onchange=()=>{record.stage=stage.value;record.history.push(stage.value);persist();renderTracker()};sl.append(stage);
   const rl=elem('label','Follow-up date (demo only)'),rem=elem('input');rem.type='date';rem.value=record.reminder;rem.onchange=()=>{record.reminder=rem.value;persist()};rl.append(rem);meta.append(sl,rl);e.append(meta,elem('p','History: '+record.history.map(fmt).join(' · '),'fine'),button('Remove from tracker',()=>{delete tracked[id];persist();render()}));host.append(e);
 }
 if(!host.children.length)host.append(elem('p','Shortlist a job to practice tracking stages and a follow-up date.','empty'))
}
$('run').onclick=()=>{report=data[$('preference').value];render();$('resultsPanel').scrollIntoView({behavior:'smooth'})};
$('includeExcluded').onchange=render;$('region').onchange=render;$('minimum').oninput=()=>{$('minValue').textContent=$('minimum').value;render()};
$('close').onclick=()=>$('dialog').close();
$('downloadLetter').onclick=()=>{if(selected)download('synthetic-application-draft.txt','SYNTHETIC — NOT FOR SUBMISSION\n\n'+selected.draft.cover_letter,'text/plain;charset=utf-8')};
$('download').onclick=()=>{const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"';const rows=[['title','employer','location','match score','sponsorship','deadline','synthetic'],...currentJobs.map(j=>[j.title,j.company,j.location,j.score,j.sponsorship.status,j.deadline,true])];download('synthetic-career-shortlist.csv',rows.map(r=>r.map(quote).join(',')).join('\n'),'text/csv;charset=utf-8')};
$('reset').onclick=()=>{if(confirm('Reset this synthetic tracker on this device?')){tracked={};persist();render()}};
render();
