import {SOURCES,LEADS,FIXTURE} from "/data.mjs";
import {safeLink,canonical,makeJob,screen,draft,detectSkills,stages,day} from "/core.mjs";
const $=id=>document.getElementById(id);
const el=(tag,value,cls)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=value;if(cls)n.className=cls;return n};
const button=(label,fn,cls="secondary")=>{const n=el("button",label,cls);n.type="button";n.onclick=()=>{try{fn()}catch(e){toast(e.message)}};return n};
const link=(label,url)=>{const a=el("a",label,"anchor secondary");a.href=safeLink(url);a.rel="noopener noreferrer";a.target="_blank";return a};
const chip=(value,cls="")=>el("span",value,"chip "+cls);
const list=(value,sep=",")=>[...new Set(String(value||"").split(sep).map(x=>x.trim()).filter(Boolean))];
const read=(key,fallback)=>{try{return JSON.parse(localStorage.getItem(key)||"null")??fallback}catch{return fallback}};
const write=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value));return true}catch{return false}};
const KEY="career-agent-v2:",example={...FIXTURE.profile,confirmed:false};
let profile=read(KEY+"profile",example),tracker=read(KEY+"tracker",{}),imports=read(KEY+"imports",[]),seen=new Set(read(KEY+"seen",[]));
let jobs=[],mode="none",newIds=new Set(),sourceInfo=[],selected=null,limit=40,lastRun="",timer=null;
function toast(msg){$("toast").textContent=msg;clearTimeout(timer);timer=setTimeout(()=>$("toast").textContent="",4500)}
function tab(id){for(const p of document.querySelectorAll(".page"))p.classList.toggle("hidden",p.id!==id);for(const n of document.querySelectorAll("nav button"))n.classList.toggle("active",n.dataset.tab===id);window.scrollTo({top:0,behavior:"smooth"});if(id==="tracker")renderTracker();if(id==="intake")renderImports()}
for(const n of document.querySelectorAll("nav button"))n.onclick=()=>tab(n.dataset.tab);
$("editProfile").onclick=()=>tab("profile");
function profileUI(){
 $("name").value=profile.confirmed?profile.name:"";$("skills").value=profile.skills.join(", ");$("roles").value=profile.roles.join(", ");$("regions").value=profile.regions.join(", ");$("facts").value=profile.confirmed?profile.facts.join("\n"):"";$("confirmProfile").checked=!!profile.confirmed;
 $("profileNotice").className="notice"+(profile.confirmed?"":" warn");$("profileNotice").textContent=profile.confirmed?"Using your confirmed browser-local profile: "+profile.name+".":"Using sample GIS and automation skills. Confirm your own profile to prepare personal drafts.";
}
$("starter").onclick=()=>{const p=FIXTURE.profile;$("skills").value=p.skills.join(", ");$("roles").value=p.roles.join(", ");$("regions").value=p.regions.join(", ");$("facts").value="";$("confirmProfile").checked=false;toast("Starter skills filled; edit and verify them.")};
$("profileForm").onsubmit=e=>{e.preventDefault();const p={name:$("name").value.trim(),skills:list($("skills").value),roles:list($("roles").value),regions:list($("regions").value),facts:list($("facts").value,"\n"),confirmed:$("confirmProfile").checked};if(!p.name||!p.skills.length||!p.roles.length||!p.regions.length||!p.confirmed){toast("Enter and confirm your profile.");return}if(p.skills.length>80||p.roles.length>30||p.regions.length>20||p.facts.length>30||p.facts.some(x=>x.length>700)){toast("Profile is too long; shorten the fields.");return}profile=p;toast(write(KEY+"profile",p)?"Saved privately in this browser.":"Saved in current session only; browser storage unavailable.");profileUI();render();tab("search")};
$("clearProfile").onclick=()=>{if(confirm("Clear saved profile from this browser?")){profile={...example};try{localStorage.removeItem(KEY+"profile")}catch{}profileUI();render();toast("Saved candidate profile cleared.")}};
for(const b of SOURCES.boards){const label=el("label",undefined,"check board"),check=el("input");check.type="checkbox";check.value=b.slug;check.checked=true;const text=el("span",b.company);text.append(el("small",b.focus));label.append(check,text);$("boardChoices").append(label)}
$("selectAll").onclick=()=>{const inputs=[...$("boardChoices").querySelectorAll("input")],all=inputs.every(x=>x.checked);for(const x of inputs)x.checked=!all};
function dateLabel(v){return v?String(v).slice(0,10):"Not stated"}
function timestamp(){return new Date().toLocaleString("en-PH",{timeZone:"Asia/Manila"})}
function sourceName(j){return {live:"Live employer feed",snapshot:"Research lead",manual:"Imported notice",facebook:"Facebook lead",synthetic:"Synthetic"}[j.source]||j.source}
function setData(value,kind,info=[],checked=""){
 jobs=value;mode=kind;sourceInfo=info;lastRun=checked||timestamp();newIds=new Set();
 if(kind==="live"){for(const j of jobs)if(!seen.has(j.id))newIds.add(j.id);const merged=[...seen,...jobs.map(j=>j.id)];seen=new Set(merged.slice(-5000));write(KEY+"seen",[...seen])}
 limit=40;render()
}
$("run").onclick=async()=>{
 const ids=[...$("boardChoices").querySelectorAll("input:checked")].map(x=>x.value);if(!ids.length){toast("Select at least one employer board.");return}
 const b=$("run");b.disabled=true;b.textContent="Reading live employer feeds…";$("sourceStatus").textContent="Waiting for selected public APIs. No candidate information is sent.";
 try{const response=await fetch("/api/jobs?boards="+encodeURIComponent(ids.join(",")),{headers:{"Accept":"application/json"}});const data=await response.json();if(!Array.isArray(data.jobs))throw Error(data.error||"Unexpected source response");const normalized=[];for(const v of data.jobs){try{normalized.push(makeJob(v,"live"))}catch{}}
 setData(normalized,"live",data.sources||[],data.checked?new Date(data.checked).toLocaleString("en-PH",{timeZone:"Asia/Manila"}):timestamp());toast(response.ok?normalized.length+" listings retrieved.":"Every selected feed failed. Use the separate research leads or try again.");}
 catch(e){setData([],"live",[{status:"failed",company:"Live search",error:String(e.message).slice(0,160)}]);toast("Live feed request failed. No live results invented.")}
 finally{b.disabled=false;b.textContent="Search live job boards";$("resultsPanel").scrollIntoView({behavior:"smooth",block:"start"})}
};
$("research").onclick=()=>{setData(LEADS.jobs.map(v=>makeJob({...v,checked:LEADS.checked,skill_basis:"research keywords; verify actual requirements"},"snapshot")),"snapshot",[],LEADS.checked);toast("Research leads only — confirm availability with each employer.");$("resultsPanel").scrollIntoView({behavior:"smooth"})};
$("demo").onclick=()=>{const today=new Date();setData(FIXTURE.jobs.map(x=>{const d=new Date(today);if(typeof x.days_until_deadline==="number")d.setDate(d.getDate()+x.days_until_deadline);return makeJob({...x,deadline:typeof x.days_until_deadline==="number"?d.toISOString().slice(0,10):""},"synthetic")}),"synthetic");toast("Synthetic example — no real vacancies.")};
const filters=["keyword","region","sponsor","minScore","onlyMatch","onlyNew"];
for(const id of filters){$(id).addEventListener(id==="keyword"||id==="minScore"?"input":"change",()=>{limit=40;render()})}
$("more").onclick=()=>{limit+=40;render()};
function allRanked(){return screen(mode==="synthetic"?{...FIXTURE.profile,confirmed:false}:profile,mode==="none"?imports:jobs,$("sponsor").value,day())}
function filtered(r){const kw=list($("keyword").value);return r.filter(j=>(!$("onlyMatch").checked||j.eligible)&&(!$("onlyNew").checked||newIds.has(j.id))&&(!kw.length||kw.some(k=>(j.title+" "+j.company+" "+j.skills.join(" ")+" "+j.description).toLowerCase().includes(k.toLowerCase())))&&(!$("region").value||j.location.toLowerCase().includes($("region").value.toLowerCase()))&&j.score>=Number($("minScore").value))}
function render(){
 const r=allRanked(),f=filtered(r);$("scoreLabel").textContent=$("minScore").value;$("countListings").textContent=r.length;$("countMatches").textContent=r.filter(j=>j.eligible).length;$("countNew").textContent=r.filter(j=>j.eligible&&newIds.has(j.id)).length;
 $("resultsMeta").textContent=mode==="none"?"Select employer feeds to start.":(mode==="live"?"Live board retrieval":mode==="snapshot"?"Research leads — not live vacancies":mode==="synthetic"?"Synthetic example": "Imported leads")+" · "+lastRun+" · "+f.length+" shown (before page limit)";
 $("exportResults").disabled=!f.length;$("sourceStatus").replaceChildren();
 if(sourceInfo.length){const details=el("details",undefined,"sourceStatus");details.open=sourceInfo.some(s=>s.status==="failed");details.append(el("summary",sourceInfo.filter(s=>s.status==="ok").length+" of "+sourceInfo.length+" source(s) read successfully"));const ul=el("ul");for(const s of sourceInfo)ul.append(el("li",s.company+": "+(s.status==="ok"?s.processed+" listings"+(s.truncated?" · "+s.truncated+" truncated":""):s.error||"Failed")));details.append(ul);$("sourceStatus").append(details)}
 if(mode==="snapshot")$("sourceStatus").append(el("p",LEADS.note,"notice warn"));
 const host=$("jobs");host.replaceChildren();
 for(const j of f.slice(0,limit)){
  const card=el("article",undefined,"job"),head=el("div",undefined,"jobhead"),title=el("div");title.append(el("h3",j.title),el("p",j.company+" · "+j.location,"meta"));head.append(title,el("span",j.score+"/100","score"));card.append(head);
  const badges=el("div",undefined,"chips");badges.append(chip(sourceName(j),j.source==="live"?"live":""),chip("Sponsorship: "+j.sponsor.status.replaceAll("_"," "),j.sponsor.status),chip("Closing: "+dateLabel(j.deadline)));if(newIds.has(j.id))badges.append(chip("New","new"));if(j.closed)badges.append(chip("Expired supplied date","risk"));if(!j.eligible)badges.append(chip(j.reason));card.append(badges);
  card.append(el("p","Matched: "+(j.matched.join(", ")||"none")+" · Gaps: "+(j.missing.join(", ")||"none listed"),"meta"));card.append(el("p",j.skill_basis,"fine"));
  if(j.updated)card.append(el("p","Listing updated: "+dateLabel(j.updated)+" (not closing date)","fine"));
  if(j.sponsor.evidence)card.append(el("div",j.sponsor.evidence,"evidence"));
  if(j.flags.length)card.append(el("p",j.flags.join(" · "),"notice warn"));
  const a=el("div",undefined,"actions");if(j.url)a.append(link("Original posting",j.url));a.append(button(tracker[j.id]?"View tracked job":"Shortlist",()=>{if(!tracker[j.id])saveTrack(j);tab("tracker")}));if(!j.closed&&j.source!=="synthetic")a.append(button("Prepare application",()=>openDraft(j),"primary"));if(j.source==="synthetic")a.append(button("Preview sample draft",()=>openDraft(j),"primary"));card.append(a);host.append(card)
 }
 if(!f.length)host.append(el("div",mode==="none"?"Start a live job search or import a notice.":"No matches for these filters. Clear filters or check source status.","empty"));
 $("more").classList.toggle("hidden",limit>=f.length);$("trackBadge").textContent=Object.keys(tracker).length
}
function persistTracker(){if(!write(KEY+"tracker",tracker))toast("Browser storage unavailable; tracker is session-only.");$("trackBadge").textContent=Object.keys(tracker).length}
function saveTrack(j){if(!tracker[j.id]){tracker[j.id]={job:j,stage:"shortlisted",notes:"",followup:"",history:[{stage:"shortlisted",date:new Date().toISOString()}]};persistTracker();toast("Shortlisted locally. No application sent.")}}
function download(filename,content,type="text/plain;charset=utf-8"){const u=URL.createObjectURL(new Blob([content],{type})),a=el("a");a.href=u;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000)}
function csv(rows){const q=v=>{let s=String(v??"");if(/^[\s]*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};return rows.map(r=>r.map(q).join(",")).join("\r\n")}
$("exportResults").onclick=()=>download("career-shortlist.csv",csv([["Title","Employer","Location","Match","Sponsorship","Closing","Source","Link"],...filtered(allRanked()).map(j=>[j.title,j.company,j.location,j.score,j.sponsor.status,j.deadline,j.source,j.url])]),"text/csv;charset=utf-8");
$("extract").onclick=()=>{const words=detectSkills($("jobTitle").value+" "+$("jobText").value);$("jobSkills").value=words.join(", ");toast(words.length+" skill keywords suggested. Confirm requirements manually.")};
$("manualForm").onsubmit=e=>{e.preventDefault();try{const j=makeJob({title:$("jobTitle").value,company:$("jobEmployer").value,location:$("jobLocation").value,deadline:$("jobClosing").value,url:$("jobUrl").value,description:$("jobText").value,skills:list($("jobSkills").value)},"manual");if(!$("confirmNotice").checked)throw Error("Confirm the imported fields.");imports=imports.filter(x=>x.id!==j.id);imports.unshift(j);imports=imports.slice(0,100);write(KEY+"imports",imports);$("manualForm").reset();setData(imports,"import");renderImports();tab("search");toast("Lead added and screened. Verify official source before applying.")}catch(e){toast(e.message)}};
function renderImports(){const host=$("imports");host.replaceChildren();for(const j of imports){const card=el("div",undefined,"source-row");card.append(el("strong",j.title),el("p",j.company+" · "+sourceName(j)),button("Remove",()=>{imports=imports.filter(x=>x.id!==j.id);if(mode==="import")jobs=imports;write(KEY+"imports",imports);renderImports();render()}));host.append(card)}if(!imports.length)host.append(el("p","No imported notices yet.","fine"))}
function openDraft(j){
 const p=j.source==="synthetic"?{...FIXTURE.profile,confirmed:true}:profile;
 if(!p.confirmed){toast("Confirm your profile first.");tab("profile");return}
 const d=draft(p,j);selected=j;$("draftTitle").textContent=j.title;$("draftMeta").textContent=j.company+" · "+sourceName(j);$("draftText").value=d.text;$("draftFocus").textContent=d.focus.join(", ")||"Add verified relevant skills.";$("draftGaps").textContent=d.gaps.join(", ")||"No unverified keywords identified; review the actual job requirements.";$("draftQuestions").replaceChildren(...d.questions.map(x=>el("li",x)));$("draftDialog").showModal()
}
$("closeDraft").onclick=()=>$("draftDialog").close();
$("downloadDraft").onclick=()=>{if(selected)download("application-draft.txt",$("draftText").value)};
$("draftShortlist").onclick=()=>{if(selected){saveTrack(selected);$("draftDialog").close();tab("tracker")}};
function icsEscape(s){return String(s).replace(/\\/g,"\\\\").replace(/\r?\n/g,"\\n").replace(/,/g,"\\,").replace(/;/g,"\\;")}
function reminderFile(t){if(!t.followup)throw Error("Set a follow-up date and time first.");const dt=new Date(t.followup);if(!Number.isFinite(dt.getTime()))throw Error("Invalid date");const stamp=d=>d.toISOString().replace(/[-:]/g,"").replace(/\.\d{3}/,"");const end=new Date(dt.getTime()+15*60000);download("career-followup.ics",["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Personal Agent Desk//Career//EN","BEGIN:VEVENT","UID:"+Date.now()+"@career-agent.local","DTSTAMP:"+stamp(new Date()),"DTSTART:"+stamp(dt),"DTEND:"+stamp(end),"SUMMARY:"+icsEscape("Follow up: "+t.job.title+" — "+t.job.company),"DESCRIPTION:"+icsEscape("Review your application. "+t.job.url),"BEGIN:VALARM","TRIGGER:-PT15M","ACTION:DISPLAY","DESCRIPTION:Career follow-up","END:VALARM","END:VEVENT","END:VCALENDAR"].join("\r\n"),"text/calendar;charset=utf-8");toast("Calendar file downloaded. Open/import it to activate the reminder.")}
function renderTracker(){
 const entries=Object.values(tracker),counts=[["Tracked",entries.length],["Applied / interview",entries.filter(t=>["applied_manually","interview"].includes(t.stage)).length],["Offers",entries.filter(t=>t.stage==="offer").length]];
 $("trackerStats").replaceChildren(...counts.map(([name,n])=>{const c=el("div",undefined,"stat");c.append(el("span",name),el("b",n));return c}));const host=$("trackingList");host.replaceChildren();
 for(const t of entries){const j=t.job,card=el("article",undefined,"tracking-row"),head=el("div",undefined,"sectionhead"),l=el("div");l.append(el("h3",j.title),el("p",j.company+" · "+sourceName(j),"meta"));head.append(l,chip(t.stage.replaceAll("_"," ")));card.append(head);
  const row=el("div",undefined,"two"),a=el("label","Manual application stage"),stage=el("select");for(const s of stages)stage.add(new Option(s.replaceAll("_"," "),s));stage.value=t.stage;a.append(stage);const b=el("label","Follow-up date & time"),due=el("input");due.type="datetime-local";due.value=t.followup||"";b.append(due);row.append(a,b);card.append(row);const note=el("label","Private notes"),input=el("textarea");input.rows=2;input.value=t.notes;note.append(input);card.append(note);
  const actions=el("div",undefined,"actions");actions.append(button("Save changes",()=>{if(t.stage!==stage.value){if(!confirm("Record this stage manually? Nothing is submitted."))return;t.history.push({stage:stage.value,date:new Date().toISOString()});t.stage=stage.value}t.notes=input.value.slice(0,1500);t.followup=due.value;persistTracker();renderTracker();toast("Saved on this device.")},"primary"),button("Calendar reminder",()=>{t.followup=due.value;persistTracker();reminderFile(t)}),button("Remove",()=>{if(confirm("Remove this tracked opportunity?")){delete tracker[j.id];persistTracker();renderTracker();render()}}));if(j.url)actions.append(link("Original posting",j.url));card.append(actions);card.append(el("p","History: "+t.history.map(h=>h.stage.replaceAll("_"," ")+" · "+dateLabel(h.date)).join(" → "),"fine"));if(t.followup&&new Date(t.followup)<new Date())card.append(el("p","Follow-up due or overdue.","notice warn"));host.append(card)
 }
 if(!entries.length)host.append(el("p","Shortlist a listing from the search results to begin tracking.","empty"));$("trackBadge").textContent=entries.length
}
$("exportTracker").onclick=()=>download("career-applications.csv",csv([["Job","Employer","Source","Stage","Closing date","Follow-up","Notes","Link"],...Object.values(tracker).map(t=>[t.job.title,t.job.company,t.job.source,t.stage,t.job.deadline,t.followup,t.notes,t.job.url])]),"text/csv;charset=utf-8");
for(const b of SOURCES.boards){const x=el("div",undefined,"source-row");x.append(link(b.company,b.url),el("p",b.focus+" · public "+b.provider+" feed"));$("sourceDirectory").append(x)}
for(const b of SOURCES.portals){const x=el("div",undefined,"source-row");x.append(link(b.name,b.url),el("p",b.focus+" · manual discovery"));$("portalDirectory").append(x)}
profileUI();render();renderImports();
