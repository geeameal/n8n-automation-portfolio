// Deterministic browser-only screening; personal profile never goes to feed API.
export const SKILLS=["GIS","QGIS","PyQGIS","ArcGIS","Python","Google Earth Engine","JavaScript","SQL","PostGIS","KoboToolbox","Looker Studio","WebGIS","n8n","API","automation","data analysis","remote sensing","spatial analysis","project monitoring","environmental safeguards","electronics","robotics","IoT","AutoCAD","civil engineering","surveying","Excel","Power BI","AWS","Docker","Kubernetes","financial analysis","project management","FastAPI","Leaflet","geospatial","environmental science","monitoring and evaluation","M&E","data visualization","GIS development","web development"];
export const stages=["shortlisted","draft_reviewed","applied_manually","interview","offer","rejected","withdrawn"];
export const norm=s=>String(s??"").toLowerCase().replace(/[^a-z0-9+#]+/g," ").trim();
const esc=s=>s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
export function contains(hay,needle){const n=norm(needle);return !!n&&new RegExp("(^|[^a-z0-9+#])"+esc(n)+"($|[^a-z0-9+#])","i").test(norm(hay))}
export const detectSkills=s=>SKILLS.filter(k=>contains(s,k));
export function safeLink(v){try{const u=new URL(String(v));return u.protocol==="https:"&&!u.username&&!u.password&&!/\s/.test(v)?u.href:""}catch{return ""}}
export function canonical(v){const link=safeLink(v);if(!link)return "";const u=new URL(link);u.hash="";for(const k of [...u.searchParams.keys()])if(/^utm_|^gh_src$|^fbclid$/i.test(k))u.searchParams.delete(k);return u.href}
const NEG=/(?:\b(?:no|without)\s+(?:work\s+)?(?:visa\s+)?sponsor(?:ship|ing)?\b|(?:visa\s+)?sponsorship\s+(?:is\s+)?(?:not\s+(?:available|offered|provided|supported)|unavailable)|(?:cannot|can't|will not|do not|does not|unable to)\s+(?:provide\s+|offer\s+)?(?:visa\s+)?sponsor(?:ship)?|(?:must\s+have|requires?)\s+(?:unrestricted|existing|full)\s+(?:Australian\s+)?(?:work(?:ing)?\s+rights|work authorization))/i;
const POS=/(?:\b(?:visa|employer|work visa)\s+sponsorship\s+(?:is\s+)?(?:available|offered|provided|supported)\b|\b(?:we|employer)\s+(?:can|will)\s+(?:offer\s+|provide\s+)?(?:visa\s+)?sponsor(?:ship)?\b|\boffers?\s+(?:employer|visa)\s+sponsorship\b)/i;
const MENTION=/\b(?:sponsorship|sponsor(?:ed|ing)?|work rights|work authorization|work visa)\b/i;
export function sponsorship(s){s=String(s??"");const n=s.match(NEG),p=s.match(POS),m=s.match(MENTION);let status="not_stated",match=null;if(n&&p){status="conflicting";match=n}else if(n){status="restrictive";match=n}else if(p){match=p;const around=s.slice(Math.max(0,p.index-65),p.index+p[0].length+65);status=/\b(?:may|might|subject to|if|only if|case.by.case|not|cannot|unconfirmed|eligible|eligibility)\b/i.test(around)?"conditional":"explicit"}else if(m){status="conditional";match=m}return {status,evidence:match?s.slice(Math.max(0,match.index-65),match.index+match[0].length+85).trim():""}}
export function flags(s,source){const f=[];if(source==="facebook")f.push("Facebook lead — verify on official employer site");if(source==="manual"||source==="snapshot")f.push("Lead only — verify original source");if(/\b(?:processing fee|registration fee|placement fee|pay upfront|advance payment|deposit required|training fee)\b/i.test(s))f.push("Payment request — verify independently");if(/\b(?:guaranteed (?:job|visa|placement)|guaranteed sponsorship)\b/i.test(s))f.push("Guaranteed job or visa claim");if(/\b(?:password|one.time password|otp|bank account details|credit card details)\b/i.test(s))f.push("Sensitive information mentioned");return f}
export const day=()=>{const parts=Object.fromEntries(new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Manila",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date()).map(p=>[p.type,p.value]));return parts.year+"-"+parts.month+"-"+parts.day};
export function makeJob(raw,source="manual"){
 const url=safeLink(raw.url);if(!url&&!["synthetic"].includes(source))throw Error("Enter a valid HTTPS posting link");
 const title=String(raw.title||"").trim().slice(0,180),company=String(raw.company||"").trim().slice(0,180);
 if(!title||!company)throw Error("Job title and employer are required");
 if(url&&/^(?:www\.|m\.)?(?:facebook\.com|fb\.com|fb\.watch)$/i.test(new URL(url).hostname)&&source==="manual")source="facebook";
 const description=String(raw.description||"").slice(0,18000),supplied=Array.isArray(raw.skills)&&raw.skills.length>0;
 let deadline=String(raw.deadline||"");if(deadline&&!/^\d{4}-\d{2}-\d{2}$/.test(deadline))throw Error("Invalid closing date");
 const id=source==="synthetic"?"synthetic:"+company+"|"+title:canonical(url);
 return {id,title,company,location:String(raw.location||"Not stated").slice(0,180),url,description,skills:supplied?[...new Set(raw.skills.map(s=>String(s).trim()).filter(Boolean))]:detectSkills(title+" "+description),skill_basis:raw.skill_basis||(supplied?"supplied keywords; verify requirements":"detected keywords; not verified requirements"),deadline,source,updated:raw.updated||"",checked:raw.checked||""}
}
function round(n){return n%1===.5?Math.floor(n)%2===0?Math.floor(n):Math.ceil(n):Math.round(n)}
export function screen(p,jobs,preference="prefer",today=day()){
 const seen=new Set(),ranks={explicit:0,conditional:1,not_stated:2,conflicting:3,restrictive:4};
 const results=[];
 for(const j of jobs){if(seen.has(j.id))continue;seen.add(j.id);const verified=new Set(p.skills.map(norm)),matched=j.skills.filter(s=>verified.has(norm(s))),missing=j.skills.filter(s=>!verified.has(norm(s))),role=p.roles.some(s=>contains(j.title,s)),region=p.regions.some(s=>contains(j.location,s));
 const score=round(j.skills.length?70*matched.length/j.skills.length:0)+20*Number(role)+10*Number(region),sponsor=sponsorship(j.description),closed=!!(j.deadline&&j.deadline<today),eligible=!closed&&(preference!=="explicit_only"||sponsor.status==="explicit")&&(matched.length>0||role);
 results.push({...j,matched,missing,role,region,score,sponsor,closed,eligible,flags:flags(j.description,j.source),reason:closed?"Deadline elapsed":preference==="explicit_only"&&sponsor.status!=="explicit"?"Sponsorship wording not explicit":!matched.length&&!role?"No role/skill overlap":"Review official requirements"})}
 return results.sort((a,b)=>Number(b.eligible)-Number(a.eligible)||(preference==="prefer"?ranks[a.sponsor.status]-ranks[b.sponsor.status]:0)||b.score-a.score||a.company.localeCompare(b.company)||a.title.localeCompare(b.title));
}
export function draft(p,j){if(!p.confirmed)throw Error("Review and confirm candidate facts before drafting");
 const exact=j.matched.map(s=>p.skills.find(k=>norm(k)===norm(s))).filter(Boolean);
 const evidence=p.facts.filter(f=>exact.some(s=>contains(f,s)));
 const facts=evidence.length?evidence:p.facts;
 return {text:["DRAFT — REVIEW BEFORE SUBMISSION","", "Dear Hiring Team at "+j.company+",","","I would like to apply for the "+j.title+" role.","My verified skills relevant to the vacancy include "+(exact.join(", ")||"[insert relevant substantiated skills]")+".","",...(facts.length?["Examples from my professional profile:",...facts.map(x=>"- "+x),""]:[]),"I would welcome the opportunity to discuss how my experience could support your team.","Thank you for considering my application.","","Regards,",p.name].join("\n"),focus:exact,gaps:j.missing,questions:["Confirm the posting is still open and the employer is legitimate.","Verify education, licensing, years of experience and location/work rights requirements.",j.sponsor.status==="explicit"?"Confirm the stated sponsorship applies to this vacancy and your circumstances.":"Ask whether this position considers employer-sponsored applicants, if relevant.","Review verified evidence, tailor CV, and submit manually through the official channel."]}}
