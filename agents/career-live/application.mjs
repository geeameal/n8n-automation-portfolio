// Browser-local application preparation. No network, no external dependencies, no send operation.
const enc=new TextEncoder(), bytes=s=>typeof s==='string'?enc.encode(s):s;
const concat=parts=>{const a=new Uint8Array(parts.reduce((n,p)=>n+p.length,0));let off=0;for(const p of parts){a.set(p,off);off+=p.length}return a};
const xml=t=>String(t).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const normalize=t=>String(t).toLowerCase().replace(/[^a-z0-9+#]+/g,' ').trim();
const has=(t,s)=>(' '+normalize(t)+' ').includes(' '+normalize(s)+' ');
const line=(v,n)=>{if(typeof v!=='string'||v.length>n||/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(v))throw Error('Invalid or oversized text');return v.trim()};
const arr=(v,n=30,max=500)=>{if(!Array.isArray(v)||v.length>n)throw Error('Too many entries');return [...new Set(v.map(x=>line(x,max)).filter(Boolean))]};
export const fields=['experience','education','credentials','projects','facts'];
export function validateCandidate(candidate){
 if(!candidate||typeof candidate!=='object'||Array.isArray(candidate))throw Error('Invalid master CV record');
 const c={name:line(candidate.name,120),contact:line(candidate.contact||'',250),skills:arr(candidate.skills,80,120),headline:line(candidate.headline||'',160),summary:line(candidate.summary||'',800)};
 if(!c.name||!c.skills.length)throw Error('Name and verified skills are required');
 for(const k of fields)c[k]=arr(candidate[k]||[]);
 if(!fields.some(k=>c[k].length))throw Error('Provide verified evidence or experience');
 return c;
}
export function importMasterRecord(value){
 const data=typeof value==='string'?JSON.parse(value):value;
 if(!data||typeof data!=='object'||Array.isArray(data))throw Error('Invalid master CV file');
 if(data.synthetic===true||data.candidate?.synthetic===true)throw Error('Synthetic examples cannot be imported as your master CV');
 return validateCandidate(data.candidate||data);
}
const roleParts=entry=>{
 const parts=entry.split(';').map(x=>x.trim());
 return parts.length>1&&(/ [—–] /.test(parts[0]))&&parts.every(Boolean)?parts:null;
};
export function focusCandidate(candidate,requirements){
 const c=validateCandidate(candidate),req=arr(requirements||[],80,180);
 const matched=c.skills.filter(s=>req.some(r=>normalize(r)===normalize(s)));
 const gaps=req.filter(r=>!c.skills.some(s=>normalize(r)===normalize(s)));
 const relevance=x=>matched.filter(k=>has(x,k)).length,order=a=>[...a].sort((a,b)=>relevance(b)-relevance(a));
 const experience=c.experience.map(entry=>{const parts=roleParts(entry);return parts?[parts[0],...order(parts.slice(1))].join('; '):entry});
 const evidence=order([...c.projects,...c.facts,...c.experience.flatMap(e=>roleParts(e)?.slice(1)||[e])]).filter(x=>relevance(x)>0);
 // Reorder verified content only; role dates and original master record remain unchanged.
 return {candidate:{...c,skills:[...matched,...c.skills.filter(s=>!matched.includes(s))],experience,projects:order(c.projects),facts:order(c.facts)},matched,gaps,evidence};
}
export function prepare(candidate,notice,{synthetic=false,confirmed=false}={}){
 if(!confirmed)throw Error('Confirm candidate facts and selected opportunity');
 const c=validateCandidate(candidate);
 const j={title:line(notice.title,180),company:line(notice.company,180),url:line(notice.url||'',500),deadline:line(notice.deadline||'',10),
  requirements:arr(notice.requirements||[],80,180),attachments:arr(notice.attachments||[],40,180),recipient:line(notice.recipient||'',254)};
 if([j.title,j.company,j.recipient].some(x=>/[\r\n]/.test(x)))throw Error('Position, employer and recipient must be single-line values');
 if(!j.title||!j.company)throw Error('Enter role and employer');
 if(!synthetic){let u;try{u=new URL(j.url)}catch{throw Error('Original HTTPS listing required')}if(u.protocol!=='https:'||u.username||u.password)throw Error('Original HTTPS listing required')}
 if(j.deadline){const d=new Date(j.deadline+'T00:00:00Z');if(!/^\d{4}-\d{2}-\d{2}$/.test(j.deadline)||!Number.isFinite(d.getTime())||d.toISOString().slice(0,10)!==j.deadline)throw Error('Invalid supplied deadline');const today=new Date(),local=today.getFullYear()+'-'+String(today.getMonth()+1).padStart(2,'0')+'-'+String(today.getDate()).padStart(2,'0');if(j.deadline<local)throw Error('Supplied deadline has elapsed')}
 if(j.recipient&&!/^[^\s@<>;,]+@[^\s@<>;,]+\.[^\s@<>;,]+$/.test(j.recipient))throw Error('Enter one verified email or leave blank');
 if(synthetic)j.recipient='';
 const {candidate:focused,matched,gaps,evidence}=focusCandidate(c,j.requirements);
 const section=(title,items)=>items.length?[[title,'heading'],...items.map(x=>[x,'item'])]:[];
 const experienceSection=entries=>{
  if(!entries.length)return [];
  const result=[['Professional experience','heading']];
  for(const entry of entries){
   const parts=roleParts(entry);
   if(parts)result.push([parts[0],'role'],...parts.slice(1).map(x=>[x,'bullet']));
   else result.push([entry,'item']);
  }
  return result;
 };
 const cv=[[c.name,'title'],...(c.headline?[[c.headline,'headline']]:[]),...(c.contact?[[c.contact,'contact']]:[])];
 if(c.summary)cv.push(['Professional summary','heading'],[c.summary,'summary']);
 cv.push(...experienceSection(focused.experience),...section('Technical skills',[focused.skills.join(', ')]));
 for(const [k,label] of [['education','Education'],['credentials','Professional credentials'],['projects','Selected projects'],['facts','Additional experience']])cv.push(...section(label,focused[k]));
 // Only convert confirmed action-led facts into first-person sentences, without adding claims.
 const toSentence=(fact,also=false)=>{
   const t=fact.trim().replace(/[.!?]+$/,'');
   const verb=/^(?:Developed|Created|Built|Designed|Prepared|Produced|Managed|Led|Coordinated|Conducted|Implemented|Automated|Analyzed|Analysed|Mapped|Maintained|Supported|Delivered|Reviewed|Processed|Collected|Evaluated|Configured|Integrated|Monitored|Tested|Documented|Generated|Performed|Organized|Organised|Trained|Assisted)\b/i;
   if(/^I\s+/i.test(t))return (also?'I also '+t.slice(2):t)+'.';
   if(verb.test(t))return (also?'I also ':'I ')+t[0].toLowerCase()+t.slice(1)+'.';
   return null;
 };
 const first=evidence.find(x=>toSentence(x)),second=evidence.find(x=>x!==first&&toSentence(x,true));
 const skillList=matched.length>2?matched.slice(0,-1).join(', ')+', and '+matched.at(-1):matched.join(' and ');
 const opening='I am applying for the '+j.title+' position at '+j.company+'.'+(skillList?' My skills in '+skillList+' align with the requirements of the role.':'');
 const letter=[[c.name,'title'],...(c.contact?[[c.contact,'contact']]:[]),['Application for '+j.title,'subject'],['Dear Hiring Manager,','salutation'],[opening,'body']];
 if(first)letter.push(['For example, '+toSentence(first)+(second?' '+toSentence(second,true):''),'body']);
 else if(skillList)letter.push(['I would welcome the opportunity to put these skills to work and learn more about the needs of your team.','body']);
 letter.push(['Thank you for considering my application. I would be glad to discuss how my background could support your team.','body'],['Sincerely,\n'+c.name,'signature']);
 if(synthetic){cv.unshift(['SYNTHETIC EXAMPLE — NOT FOR SUBMISSION','notice']);letter.unshift(['SYNTHETIC EXAMPLE — NOT FOR SUBMISSION','notice'])}
 const checklist=['DRAFT PACKAGE — REVIEW BEFORE SUBMISSION','Position: '+j.title+' — '+j.company,'Original posting: '+(j.url||'Synthetic fixture'),'Deadline: '+(j.deadline||'Not stated; verify'),'Matched keywords: '+(matched.join(', ')||'None'),'Unverified requirements: '+(gaps.join(', ')||'None detected; verify all requirements'),'Confirm work hours/timezone, compensation, location, rights and actual availability. Remote does not mean flexible.','Verify source and recipient. Do not pay application fees.','Required attachments (not attached or verified by this tool):',...j.attachments.map(a=>'[ ] '+a),'[ ] Review CV and letter facts and chronology','[ ] Select actual credentials separately','[ ] Confirm recipient/portal, submit manually','[ ] Record submission only after it occurs'];
 const email=(synthetic?'SYNTHETIC EXAMPLE — NOT FOR SUBMISSION\n':'')+'TO: '+(j.recipient||'[Verify recipient or use original portal]')+'\nSUBJECT: Application — '+j.title+'\n\nDear Hiring Team,\n\nI would like to apply for the '+j.title+' position at '+j.company+'. Please find my application materials for your review.\n\nThank you for your consideration.\n\nRegards,\n'+c.name+'\n\n[DRAFT: Verify files and recipient before sending.]';
 return {synthetic,notice:j,matched,gaps,evidence,cv,letter,checklist,email};
}
// Standard ZIP with valid DOS dates. Reuse compressed entries from a genuine
// Word template; generate the new document.xml as a valid raw DEFLATE stream.
function crc32(a){let c=0xffffffff;for(const v of a){c^=v;for(let k=0;k<8;k++)c=(c>>>1)^((c&1)?0xedb88320:0)}return (c^0xffffffff)>>>0}
function hdr(n,fields){const b=new Uint8Array(n),dv=new DataView(b.buffer);for(const [p,v,w] of fields)w===4?dv.setUint32(p,v,true):dv.setUint16(p,v,true);return b}
function rawDeflate(b){const parts=[];if(!b.length)return Uint8Array.of(1,0,0,255,255);for(let off=0;off<b.length;){const len=Math.min(65535,b.length-off),last=off+len===b.length;parts.push(hdr(5,[[0,last?1:0,2],[1,len,2],[3,65535-len,2]]),b.subarray(off,off+len));off+=len}return concat(parts)}
function stored(value,compress=false){const b=bytes(value);return {data:compress?rawDeflate(b):b,method:compress?8:0,size:b.length,crc:crc32(b)}}
function writeZip(entries){
 const local=[],central=[];let offset=0;
 for(const [name,entry] of Object.entries(entries)){const f=bytes(name),b=entry.data,crc=entry.crc,m=entry.method,size=entry.size;
  const h=hdr(30,[[0,0x04034b50,4],[4,20,2],[6,0x800,2],[8,m,2],[12,0x21,2],[14,crc,4],[18,b.length,4],[22,size,4],[26,f.length,2]]);
  local.push(h,f,b);
  central.push(hdr(46,[[0,0x02014b50,4],[4,20,2],[6,20,2],[8,0x800,2],[10,m,2],[14,0x21,2],[16,crc,4],[20,b.length,4],[24,size,4],[28,f.length,2],[42,offset,4]]),f);offset+=h.length+f.length+b.length}
 const cen=concat(central),n=Object.keys(entries).length;
 return concat([...local,cen,hdr(22,[[0,0x06054b50,4],[8,n,2],[10,n,2],[12,cen.length,4],[16,offset,4]])])
}
export function zip(entries){return writeZip(Object.fromEntries(Object.entries(entries).map(([n,v])=>[n,stored(v)])))}
function templateEntries(template){
 if(template?.version!==3)throw Error('Word template unavailable. Refresh the desk.');
 const a=Uint8Array.from(atob(template.archive),c=>c.charCodeAt(0)),dv=new DataView(a.buffer),u16=p=>dv.getUint16(p,true),u32=p=>dv.getUint32(p,true);
 const end=a.length-22;if(u32(end)!==0x06054b50||u16(end+20)!==0)throw Error('Invalid bundled Word template');
 const count=u16(end+10),decoder=new TextDecoder(),entries={};let pos=u32(end+16);
 for(let i=0;i<count;i++){if(u32(pos)!==0x02014b50)throw Error('Invalid template directory');
  const method=u16(pos+10),crc=u32(pos+16),length=u32(pos+20),size=u32(pos+24),n=u16(pos+28),extra=u16(pos+30),comment=u16(pos+32),offset=u32(pos+42);
  if(![0,8].includes(method)||u32(offset)!==0x04034b50)throw Error('Invalid template entry');
  const name=decoder.decode(a.subarray(pos+46,pos+46+n)),dataStart=offset+30+u16(offset+26)+u16(offset+28);
  entries[name]={method,crc,size,data:a.slice(dataStart,dataStart+length)};pos+=46+n+extra+comment
 }return entries
}
export function docx(paras,template){
 const entries=templateEntries(template);
 const body=paras.map(([t,k])=>'<w:p><w:pPr><w:pStyle w:val="'+xml(template.style_ids[k]||template.style_ids.body)+'"/></w:pPr><w:r>'+(template.run_properties[k]||template.run_properties.body)+String(t).split(/\r?\n/).map(part=>'<w:t xml:space="preserve">'+xml(part)+'</w:t>').join('<w:br/>')+'</w:r></w:p>').join('');
 entries['word/document.xml']=stored(template.prefix+body+template.suffix,true);return writeZip(entries)
}
export function printable(paras){
 const tag={headline:'p',summary:'p',role:'p',bullet:'p',title:'h1',heading:'h2',subject:'h2',notice:'p',contact:'p',item:'p',body:'p',salutation:'p',signature:'p'};
 return '<!doctype html><html lang="en"><meta charset="utf-8"><title>Application document</title><style>@page{size:A4;margin:20mm}body{font:11pt Arial,sans-serif;max-width:170mm;margin:auto;color:#222}h1{font-size:22pt;color:#182d43;margin:0 0 3pt}h2{font-size:12pt;color:#182d43;margin:9pt 0 3pt;break-after:avoid}p{margin:0 0 8pt;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.12}.contact{font-size:10pt;color:#404b56}.notice{color:#9c382a;font-weight:bold;font-size:9pt}.subject{font-size:12pt;margin:8pt 0 12pt}.item{font-size:10.5pt;margin-bottom:4pt}.headline{font-size:12pt;font-weight:bold;color:#404b56;margin-bottom:3pt}.summary{margin-bottom:6pt}.role{font-weight:bold;margin:4pt 0 3pt;break-after:avoid}.bullet{padding-left:12pt;text-indent:-10pt;margin-bottom:3pt}.bullet::before{content:"•  "}.signature{margin-top:6pt}</style>'+paras.map(([t,k])=>'<'+tag[k]+' class="'+k+'">'+xml(t)+'</'+tag[k]+'>').join('')+'</html>'
}
// Byte strings with WinAnsi standard font. Unicode fallback is printable HTML and DOCX.
const win1252='€\u0081‚ƒ„…†‡ˆ‰Š‹Œ\u008dŽ\u008f\u0090‘’“”•–—˜™š›œ\u009džŸ';
function win(t){let out='';for(const c of t){const n=c.codePointAt(0);if(n<128||(n>=160&&n<=255))out+=c;else {const i=win1252.indexOf(c);if(i<0||/[\x80-\x9f]/.test(c))throw Error('Unsupported PDF character');out+=String.fromCharCode(i+128)}}return out}
const styleMetrics={headline:[12,true,0,3],summary:[11,false,0,6],role:[11,true,4,3],bullet:[10.5,false,0,3],title:[22,true,0,3],heading:[12,true,10,4],contact:[10,false,0,8],item:[10.5,false,0,4],subject:[12,true,8,12],notice:[9,true,0,8],salutation:[11,false,0,10],signature:[11,false,6,0],body:[11,false,0,8]};
function wrap(t,max){const result=[];for(const raw of String(t).split(/\r?\n/)){let current='';for(const word of raw.split(/\s+/)){if(!word)continue;if(current&&(current.length+1+word.length<=max)){current+=' '+word;continue}if(current){result.push(current);current=''}let remaining=word;while(remaining.length>max){result.push(remaining.slice(0,max));remaining=remaining.slice(max)}current=remaining}result.push(current)}return result}
export function pdf(paras){let lines=[],pages=[],y=777;
 for(const [t,k] of paras){const [n,bold,before,after]=styleMetrics[k]||styleMetrics.body,font=bold?'F2':'F1',limit=Math.floor(480/(n*0.72));const wrapped=wrap(t,limit);
  if(y-before-n*(wrapped.length+((k==='heading'||k==='title'||k==='role')?2:0))<62&&!['body','item','bullet','summary'].includes(k)&&lines.length){pages.push(lines);lines=[];y=777}y-=before;
  for(const [i,line] of wrapped.entries()){if(y<62){pages.push(lines);lines=[];y=777}const escaped=win(k==='bullet'?(i===0?'• ':'   ')+line:line).replaceAll('\\','\\\\').replaceAll('(','\\(').replaceAll(')','\\)');lines.push('BT /'+font+' '+n+' Tf 57 '+y+' Td ('+escaped+') Tj ET');y-=n*1.18}y-=after}if(lines.length)pages.push(lines);
 const obj=['<< /Type /Catalog /Pages 2 0 R >>','','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'],ids=[];
 for(const page of pages){const id=obj.length+1,str=page.join('\n');ids.push(id);obj.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents '+(id+1)+' 0 R >>','<< /Length '+str.length+' >>\nstream\n'+str+'\nendstream')}
 obj[1]='<< /Type /Pages /Count '+ids.length+' /Kids ['+ids.map(n=>n+' 0 R').join(' ')+'] >>';
 let result='%PDF-1.4\n%\xe2\xe3\xcf\xd3\n',offsets=[0];obj.forEach((o,i)=>{offsets.push(result.length);result+=(i+1)+' 0 obj\n'+o+'\nendobj\n'});const xref=result.length;result+='xref\n0 '+offsets.length+'\n0000000000 65535 f \n'+offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size '+offsets.length+' /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF\n';return Uint8Array.from(result,c=>c.charCodeAt(0))
}
export function packageFiles(result,template){
 const f={},warnings=[];
 for(const [stem,html,key] of [['tailored-cv','cv-print','cv'],['cover-letter','letter-print','letter']]){f[stem+'.docx']=docx(result[key],template);f[html+'.html']=printable(result[key]);try{f[stem+'.pdf']=pdf(result[key])}catch{warnings.push(stem+': PDF unavailable for unsupported script. Print/export the Unicode-preserving HTML or DOCX instead.')}}
 f['application-email.txt']=result.email;f['review-checklist.txt']=[...result.checklist,...warnings].join('\n');
 return {files:f,warnings,archive:zip(f)}
}
