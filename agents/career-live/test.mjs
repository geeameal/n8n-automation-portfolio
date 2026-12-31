import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,copyFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import {makeJob,screen,sponsorship,draft,day} from './core.mjs';
const here=fileURLToPath(new URL('.',import.meta.url));
const temp=mkdtempSync(join(tmpdir(),'career-live-'));
execFileSync('python',[join(here,'build.py'),'--output',temp]);
copyFileSync(join(temp,'server/index.js'),join(temp,'worker.mjs'));
const {handler}=await import(pathToFileURL(join(temp,'worker.mjs')));
rmSync(temp,{recursive:true,force:true});
const fixture=JSON.parse(readFileSync(join(here,'../personal_agents/career-fixture.json')));
const p={...fixture.profile,confirmed:true};
const req=(q,method='GET')=>new Request('https://desk.example.invalid'+q,{method});
test('independent scoring and conservative sponsorship',()=>{
 const rows=screen(p,fixture.jobs.map(j=>makeJob(j,'synthetic')),'prefer','2026-12-31');
 assert.equal(rows.find(j=>j.title==='GIS Analyst').score,100);
 assert.equal(rows.find(j=>j.title==='Geospatial Specialist').score,82);
 for(const [s,expected] of [['Visa sponsorship is available.','explicit'],['Visa sponsorship is not available.','restrictive'],['No visa sponsorship is available.','conflicting'],['Visa sponsorship may be considered.','conditional'],['Nothing stated.','not_stated']])assert.equal(sponsorship(s).status,expected);
 assert.match(day(),/^\d{4}-\d{2}-\d{2}$/);
});
test('manual Facebook lead, duplicate tracking URL, risk and draft gate',()=>{
 const j=makeJob({title:'GIS Analyst',company:'Synthetic',location:'Australia',url:'https://www.facebook.com/posts/123?fbclid=test',description:'QGIS and Python. Guaranteed visa, registration fee, OTP.'});
 const other=makeJob({...j,url:'https://www.facebook.com/posts/123'});
 assert.equal(j.source,'facebook');assert.equal(j.id,other.id);
 const r=screen(p,[j,other])[0];assert.equal(r.flags.length,4);
 assert.throws(()=>draft({...p,confirmed:false},r),/confirm/);
 assert.match(draft(p,r).text,/DRAFT/);
 assert.throws(()=>makeJob({...j,url:'http://example.invalid'}));
});
test('worker fixed public GET, partial success and source status',async()=>{
 let calls=[];
 const fetcher=async(url,opts)=>{
   calls.push([url,opts.method]);
   if(url.includes('planetlabs'))return new Response('',{status:502});
   return Response.json({jobs:[{title:'GIS Analyst',location:{name:'Australia'},absolute_url:'https://example.invalid/job',content:'<p>QGIS &amp; GIS.</p><script>do not execute</script>'}]});
 };
 const r=await handler(req('/api/jobs?boards=woolpert,planetlabs'),fetcher),data=await r.json();
 assert.equal(r.status,200);assert.equal(data.jobs.length,1);assert.equal(data.sources[1].status,'failed');
 assert.match(data.jobs[0].description,/QGIS & GIS/);assert.doesNotMatch(data.jobs[0].description,/execute/);
 assert.equal(data.jobs[0].deadline,'');
 assert.deepEqual(calls,[['https://boards-api.greenhouse.io/v1/boards/woolpert/jobs?content=true','GET'],['https://boards-api.greenhouse.io/v1/boards/planetlabs/jobs?content=true','GET']]);
});
test('worker rejects unauthorized IDs and writes, truthful all-failed response',async()=>{
 let called=0;const fetcher=async()=>{called++;throw Error('Offline')};
 assert.equal((await handler(req('/api/jobs?boards=evil'),fetcher)).status,400);
 assert.equal((await handler(req('/api/jobs?boards=woolpert','POST'),fetcher)).status,405);
 assert.equal(called,0);
 const r=await handler(req('/api/jobs?boards=woolpert'),fetcher);
 assert.equal(r.status,503);assert.equal((await r.json()).jobs.length,0);
 const home=await handler(req('/'));assert.equal(home.status,200);assert.match(await home.text(),/Career Agent/);
});

test('application package: only verified skills, document container and Unicode fallback', async()=>{
 const {prepare,packageFiles}=await import('./application.mjs');
 const c={name:'Demo Example',contact:'demo@example.invalid',skills:['GIS','Python'],experience:['Produced GIS maps'],education:['Example university'],projects:['Python synthetic script']};
 const j={title:'GIS Analyst',company:'Synthetic',requirements:['GIS','Python','ArcGIS'],attachments:['Proof of qualification'],url:'https://example.invalid/job'};
 assert.throws(()=>prepare(c,j),/Confirm/);
 const template=JSON.parse(readFileSync(new URL("../personal_agents/docx-template.json",import.meta.url),"utf8"));
 const r=prepare(c,j,{confirmed:true,synthetic:true}),pkg=packageFiles(r,template);
 assert.deepEqual(r.matched,['GIS','Python']);assert.deepEqual(r.gaps,['ArcGIS']);
 assert.doesNotMatch(r.cv.map(x=>x[0]).join(' '),/ArcGIS/);
 const letter=r.letter.map(x=>x[0]).join(' ');
 assert.match(letter,/Dear Hiring Manager,/);assert.match(letter,/I (?:also )?produced GIS maps/);
 assert.doesNotMatch(letter,/Relevant evidence|stated keywords|ArcGIS/);
 for (const [name,expected] of [['tailored-cv.docx','Professional experience'],['cover-letter.docx','Dear Hiring Manager,']]) {
  execFileSync('python',['-c',`import io,sys,zipfile,xml.etree.ElementTree as ET
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
 assert z.testzip() is None
 assert {'[Content_Types].xml','_rels/.rels','word/document.xml','word/styles.xml','word/settings.xml','word/_rels/document.xml.rels','word/theme/theme1.xml'} <= set(z.namelist())
 doc=ET.fromstring(z.read('word/document.xml'))
 ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
 words=' '.join(x.text or '' for x in doc.findall('.//w:t',ns))
 assert 'Demo Example' in words and sys.argv[1] in words and '__APPLICATION_BODY__' not in words
 assert len(words)>150 and len(doc.findall('.//w:pStyle',ns))>1
 assert all(r.find('w:rPr/w:i',ns).get('{'+ns['w']+'}val') == '0' for r in doc.findall('.//w:r',ns))
`,expected],{input:Buffer.from(pkg.files[name])});
 }
 assert.ok(r.email.startsWith('SYNTHETIC'));assert.ok(pkg.files['tailored-cv.pdf'] instanceof Uint8Array);
 assert.equal(new DataView(pkg.archive.buffer).getUint32(0,true),0x04034b50);
 const u=packageFiles(prepare({...c,name:'Demo 中文 & <Test>'},j,{confirmed:true}),template);
 assert.equal(u.warnings.length,2);assert.match(u.files['cv-print.html'],/中文 &amp; &lt;Test&gt;/);
 assert.ok(u.files['tailored-cv.docx']);assert.equal(u.files['tailored-cv.pdf'],undefined);
 assert.throws(()=>prepare(c,{...j,recipient:'abc@example.invalid\ncc:bad'},{confirmed:true}));
});

test('full CV uses verified summary, structured employment and legacy plain entries',async()=>{
 const {prepare,packageFiles}=await import('./application.mjs');
 const f=JSON.parse(readFileSync(new URL('../personal_agents/application-fixture.json',import.meta.url),'utf8'));
 const template=JSON.parse(readFileSync(new URL('../personal_agents/docx-template.json',import.meta.url),'utf8'));
 const r=prepare(f.candidate,f.notice,{confirmed:true,synthetic:true});
 assert.ok(r.cv.some(([t,k])=>k==='headline'&&t===f.candidate.headline));
 assert.ok(r.cv.some(([t,k])=>k==='summary'&&t===f.candidate.summary));
 assert.equal(r.cv.filter(x=>x[1]==='role').length,2);
 assert.equal(r.cv.filter(x=>x[1]==='bullet').length,5);
 for(const e of f.candidate.experience)for(const part of e.split(';'))assert.ok(r.cv.some(x=>x[0]===part.trim()));
 const pkg=packageFiles(r,template);
 assert.match(pkg.files['cv-print.html'],/class="bullet"/);
 assert.ok(pkg.files['tailored-cv.pdf']);
 const old=prepare({...f.candidate,headline:undefined,summary:undefined,experience:['A verified fact; more context']},f.notice,{confirmed:true,synthetic:true});
 assert.ok(old.cv.some(([t,k])=>t==='A verified fact; more context'&&k==='item'));
 assert.ok(!old.cv.some(([t,k])=>k==='summary'||k==='headline'));
});
