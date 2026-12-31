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
