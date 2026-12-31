// Browser-local application preparation. No network, no external dependencies, no send operation.
const enc=new TextEncoder(), bytes=s=>typeof s==='string'?enc.encode(s):s;
const concat=parts=>{const a=new Uint8Array(parts.reduce((n,p)=>n+p.length,0));let off=0;for(const p of parts){a.set(p,off);off+=p.length}return a};
const xml=t=>String(t).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const normalize=t=>String(t).toLowerCase().replace(/[^a-z0-9+#]+/g,' ').trim();
const has=(t,s)=>(' '+normalize(t)+' ').includes(' '+normalize(s)+' ');
const line=(v,n)=>{if(typeof v!=='string'||v.length>n||/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(v))throw Error('Invalid or oversized text');return v.trim()};
const arr=(v,n=30,max=500)=>{if(!Array.isArray(v)||v.length>n)throw Error('Too many entries');return [...new Set(v.map(x=>line(x,max)).filter(Boolean))]};
export const fields=['experience','education','credentials','projects','facts'];
export function prepare(candidate,notice,{synthetic=false,confirmed=false}={}){
 if(!confirmed)throw Error('Confirm candidate facts and selected opportunity');
 const c={name:line(candidate.name,120),contact:line(candidate.contact||'',250),skills:arr(candidate.skills,80,120)};
 if(!c.name||!c.skills.length)throw Error('Name and verified skills are required');
 for(const k of fields)c[k]=arr(candidate[k]||[]);
 if(!fields.some(k=>c[k].length))throw Error('Provide verified evidence or experience');
 const j={title:line(notice.title,180),company:line(notice.company,180),url:line(notice.url||'',500),deadline:line(notice.deadline||'',10),
  requirements:arr(notice.requirements||[],80,180),attachments:arr(notice.attachments||[],40,180),recipient:line(notice.recipient||'',254)};
 if([j.title,j.company,j.recipient].some(x=>/[\r\n]/.test(x)))throw Error('Position, employer and recipient must be single-line values');
 if(!j.title||!j.company)throw Error('Enter role and employer');
 if(!synthetic){let u;try{u=new URL(j.url)}catch{throw Error('Original HTTPS listing required')}if(u.protocol!=='https:'||u.username||u.password)throw Error('Original HTTPS listing required')}
 if(j.deadline){const d=new Date(j.deadline+'T00:00:00Z');if(!/^\d{4}-\d{2}-\d{2}$/.test(j.deadline)||!Number.isFinite(d.getTime())||d.toISOString().slice(0,10)!==j.deadline)throw Error('Invalid supplied deadline');const today=new Date(),local=today.getFullYear()+'-'+String(today.getMonth()+1).padStart(2,'0')+'-'+String(today.getDate()).padStart(2,'0');if(j.deadline<local)throw Error('Supplied deadline has elapsed')}
 if(j.recipient&&!/^[^\s@<>;,]+@[^\s@<>;,]+\.[^\s@<>;,]+$/.test(j.recipient))throw Error('Enter one verified email or leave blank');
 if(synthetic)j.recipient='';
 const matched=c.skills.filter(s=>j.requirements.some(r=>normalize(r)===normalize(s))),gaps=j.requirements.filter(r=>!c.skills.some(s=>normalize(r)===normalize(s)));
 const relevance=x=>matched.filter(k=>has(x,k)).length,order=a=>[...a].sort((a,b)=>relevance(b)-relevance(a));
 const section=(title,items)=>items.length?[[title,'heading'],...items.map(x=>[x,'body'])]:[];
 const cv=[[c.name,'title'],...(c.contact?[[c.contact,'body']]:[]),...section('Skills',[[...matched,...c.skills.filter(s=>!matched.includes(s))].join(', ')])];
 for(const [k,label] of [['experience','Experience'],['education','Education'],['credentials','Professional credentials'],['projects','Selected projects'],['facts','Additional evidence']])cv.push(...section(label,order(c[k])));
 const evidence=order([...c.experience,...c.projects,...c.facts]).filter(x=>relevance(x)>0).slice(0,3);
 const letter=[[c.name,'title'],['Application for '+j.title,'heading'],['Dear Hiring Team at '+j.company+',','body'],['I am writing to express my interest in the '+j.title+' position.','body'],...(matched.length?[['My verified skills relevant to the stated keywords include '+matched.join(', ')+'.','body']]:[]),...section('Relevant evidence',evidence),['Thank you for considering my application. I welcome the opportunity to discuss my experience and the role requirements.','body'],['Regards, '+c.name,'body']];
 if(synthetic){cv.unshift(['SYNTHETIC EXAMPLE — NOT FOR SUBMISSION','heading']);letter.unshift(['SYNTHETIC EXAMPLE — NOT FOR SUBMISSION','heading'])}
 const checklist=['DRAFT PACKAGE — REVIEW BEFORE SUBMISSION','Position: '+j.title+' — '+j.company,'Original posting: '+(j.url||'Synthetic fixture'),'Deadline: '+(j.deadline||'Not stated; verify'),'Matched keywords: '+(matched.join(', ')||'None'),'Unverified requirements: '+(gaps.join(', ')||'None detected; verify all requirements'),'Confirm work hours/timezone, compensation, location, rights and actual availability. Remote does not mean flexible.','Verify source and recipient. Do not pay application fees.','Required attachments (not attached or verified by this tool):',...j.attachments.map(a=>'[ ] '+a),'[ ] Review CV and letter facts and chronology','[ ] Select actual credentials separately','[ ] Confirm recipient/portal, submit manually','[ ] Record submission only after it occurs'];
 const email=(synthetic?'SYNTHETIC EXAMPLE — NOT FOR SUBMISSION\n':'')+'TO: '+(j.recipient||'[Verify recipient or use original portal]')+'\nSUBJECT: Application — '+j.title+'\n\nDear Hiring Team,\n\nI would like to apply for the '+j.title+' position at '+j.company+'. Please find my application materials for your review.\n\nThank you for your consideration.\n\nRegards,\n'+c.name+'\n\n[DRAFT: Verify files and recipient before sending.]';
 return {synthetic,notice:j,matched,gaps,cv,letter,checklist,email};
}
// Uncompressed ZIP: standard CRC-32, UTF-8 filenames and little-endian headers.
function crc32(a){let c=0xffffffff;for(const v of a){c^=v;for(let k=0;k<8;k++)c=(c>>>1)^((c&1)?0xedb88320:0)}return (c^0xffffffff)>>>0}
function hdr(n,fields){const b=new Uint8Array(n),dv=new DataView(b.buffer);for(const [p,v,w] of fields)w===4?dv.setUint32(p,v,true):dv.setUint16(p,v,true);return b}
export function zip(entries){
 const local=[],central=[];let offset=0;
 for(const [name,value] of Object.entries(entries)){const f=bytes(name),b=bytes(value),crc=crc32(b);
  const h=hdr(30,[[0,0x04034b50,4],[4,20,2],[6,0x800,2],[14,crc,4],[18,b.length,4],[22,b.length,4],[26,f.length,2]]);
  local.push(h,f,b);
  central.push(hdr(46,[[0,0x02014b50,4],[4,20,2],[6,20,2],[8,0x800,2],[16,crc,4],[20,b.length,4],[24,b.length,4],[28,f.length,2],[42,offset,4]]),f);offset+=h.length+f.length+b.length}
 const cen=concat(central),n=Object.keys(entries).length;
 return concat([...local,cen,hdr(22,[[0,0x06054b50,4],[8,n,2],[10,n,2],[12,cen.length,4],[16,offset,4]])])
}
export function docx(paras){
 const doc='<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+paras.map(([t,k])=>'<w:p><w:pPr><w:spacing w:after="100"/></w:pPr><w:r><w:rPr>'+(k==='body'?'':'<w:b/>')+'<w:sz w:val="'+(k==='title'?34:k==='heading'?24:22)+'"/></w:rPr><w:t xml:space="preserve">'+xml(t)+'</w:t></w:r></w:p>').join('')+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="900" w:right="1000" w:bottom="900" w:left="1000"/></w:sectPr></w:body></w:document>';
 return zip({'[Content_Types].xml':'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>','_rels/.rels':'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>','word/document.xml':doc})
}
export function printable(paras){const tag={title:'h1',heading:'h2',body:'p'};return '<!doctype html><html lang="en"><meta charset="utf-8"><title>Application document</title><style>@page{size:A4;margin:18mm}body{font:11pt Arial,sans-serif;max-width:174mm;margin:auto;color:#202d38}h1{font-size:20pt;margin:0 0 8pt}h2{font-size:13pt;margin:12pt 0 4pt;break-after:avoid}p{margin:0 0 6pt;white-space:pre-wrap;overflow-wrap:anywhere}</style>'+paras.map(([t,k])=>'<'+tag[k]+'>'+xml(t)+'</'+tag[k]+'>').join('')+'</html>'}
// Byte strings with WinAnsi standard font. Unicode fallback is printable HTML and DOCX.
const win1252='€\u0081‚ƒ„…†‡ˆ‰Š‹Œ\u008dŽ\u008f\u0090‘’“”•–—˜™š›œ\u009džŸ';
function win(t){let out='';for(const c of t){const n=c.codePointAt(0);if(n<128||(n>=160&&n<=255))out+=c;else {const i=win1252.indexOf(c);if(i<0||/[\x80-\x9f]/.test(c))throw Error('Unsupported PDF character');out+=String.fromCharCode(i+128)}}return out}
function wrap(t,max){const result=[];for(const word of t.split(/\s+/)){let remaining=word;if(result.length&&result.at(-1).length+1+word.length<=max){result[result.length-1]+=' '+word;continue}while(remaining.length>max){result.push(remaining.slice(0,max));remaining=remaining.slice(max)}if(remaining)result.push(remaining)}return result.length?result:['']}
export function pdf(paras){let lines=[],pages=[],y=785;
 for(const [t,k] of paras){const n=k==='title'?18:k==='heading'?13:11, font=k==='body'?'F1':'F2';for(const line of wrap(t,k==='title'?27:k==='heading'?37:46)){if(y<55){pages.push(lines);lines=[];y=785}const escaped=win(line).replaceAll('\\','\\\\').replaceAll('(','\\(').replaceAll(')','\\)');lines.push('BT /'+font+' '+n+' Tf 48 '+y+' Td ('+escaped+') Tj ET');y-=n+5}y-=5}if(lines.length)pages.push(lines);
 const obj=['<< /Type /Catalog /Pages 2 0 R >>','','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'],ids=[];
 for(const page of pages){const id=obj.length+1,str=page.join('\n');ids.push(id);obj.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents '+(id+1)+' 0 R >>','<< /Length '+str.length+' >>\nstream\n'+str+'\nendstream')}
 obj[1]='<< /Type /Pages /Count '+ids.length+' /Kids ['+ids.map(n=>n+' 0 R').join(' ')+'] >>';
 let result='%PDF-1.4\n%\xe2\xe3\xcf\xd3\n',offsets=[0];obj.forEach((o,i)=>{offsets.push(result.length);result+=(i+1)+' 0 obj\n'+o+'\nendobj\n'});const xref=result.length;result+='xref\n0 '+offsets.length+'\n0000000000 65535 f \n'+offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size '+offsets.length+' /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF\n';return Uint8Array.from(result,c=>c.charCodeAt(0))
}
export function packageFiles(result){
 const f={},warnings=[];
 for(const [stem,html,key] of [['tailored-cv','cv-print','cv'],['cover-letter','letter-print','letter']]){f[stem+'.docx']=docx(result[key]);f[html+'.html']=printable(result[key]);try{f[stem+'.pdf']=pdf(result[key])}catch{warnings.push(stem+': PDF unavailable for unsupported script. Print/export the Unicode-preserving HTML or DOCX instead.')}}
 f['application-email.txt']=result.email;f['review-checklist.txt']=[...result.checklist,...warnings].join('\n');
 return {files:f,warnings,archive:zip(f)}
}
