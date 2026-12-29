'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const runner = path.join(__dirname,'runner.cjs');
const pause = ms => new Promise(r=>setTimeout(r,ms));
async function fixture(t) {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(),'n8n portfolio '));
  t.after(()=>fs.rm(dir,{recursive:true,force:true}));
  const cli = path.join(dir,'mock-cli.cjs'), stop = path.join(dir,'stop.request');
  const ready = path.join(dir,'ready'), done = path.join(dir,'done');
  await fs.writeFile(cli, `const fs=require('node:fs');
    if(process.argv[2]!=='start') process.exit(5);
    process.on('SIGTERM',()=>{fs.writeFileSync(${JSON.stringify(done)},'graceful');process.exit(0)});
    fs.writeFileSync(${JSON.stringify(ready)},'ready');
    setInterval(()=>{},100);
  `);
  return {cli,stop,ready,done};
}
async function waitFile(file) {
  for(let i=0;i<80;i++){
    try{await fs.access(file);return;}catch{}
    await pause(100);
  }
  throw new Error('Timed out waiting for mock CLI');
}
test('runner passes start arguments and requests normal shutdown through a marker', {timeout:12000},async t=>{
  const f=await fixture(t);
  const child=spawn(process.execPath,[runner,f.cli,f.stop],{stdio:'ignore'});
  t.after(()=>{if(child.exitCode===null)child.kill()});
  const exit=once(child,'exit');
  await waitFile(f.ready);
  await fs.writeFile(f.stop,'');
  assert.deepEqual(await exit,[0,null]);
  assert.equal(await fs.readFile(f.done,'utf8'),'graceful');
});
test('existing stop marker prevents CLI startup', {timeout:10000},async t=>{
  const f=await fixture(t);
  await fs.writeFile(f.stop,'');
  const child=spawn(process.execPath,[runner,f.cli,f.stop],{stdio:'ignore'});
  t.after(()=>{if(child.exitCode===null)child.kill()});
  assert.deepEqual(await once(child,'exit'),[0,null]);
  await assert.rejects(fs.access(f.ready));
});
test('version manifest fixes official runtime and exact npm version',()=>{
  const v=require('./versions.json');
  assert.match(v.nodeVersion,/^24\.\d+\.\d+$/);
  assert.match(v.nodeWindowsX64ZipSha256,/^[a-f0-9]{64}$/);
  assert.match(v.n8nVersion,/^2\.\d+\.\d+$/);
  assert.match(v.n8nIntegrity,/^sha512-[A-Za-z0-9+/=]+$/);
});
