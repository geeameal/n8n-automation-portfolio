import { readFileSync, writeFileSync } from 'node:fs';
import { validateBatch, analyzeBatch, renderOutput } from './nodes.mjs';
const fixture = JSON.parse(readFileSync(new URL('../data/synthetic-batch.json', import.meta.url)));
const code = (fn) => fn.toString() + '\nreturn [{ json: ' + fn.name + '($input.first().json) }];';
const nodes = [
  {parameters:{},id:'91b5e000-0000-4000-8000-000000000001',name:'Manual Trigger',type:'n8n-nodes-base.manualTrigger',typeVersion:1,position:[0,0]},
  ...[
    ['Synthetic Kobo Batch', 'return [{ json: ' + JSON.stringify(fixture,null,2) + ' }];'],
    ['Validate and Match Targets', code(validateBatch)],
    ['Analyze Performance', code(analyzeBatch)],
    ['Build Dashboard and Report', code(renderOutput)]
  ].map(([name,jsCode], i)=>({parameters:{mode:'runOnceForAllItems',jsCode},id:'91b5e000-0000-4000-8000-00000000000'+(i+2),name,type:'n8n-nodes-base.code',typeVersion:2,position:[(i+1)*280,0]}))
];
const connections = Object.fromEntries(nodes.slice(0,-1).map((n,i)=>[n.name,{main:[[{node:nodes[i+1].name,type:'main',index:0}]]}]));
const workflow = {name:'Project 01 - Enterprise Monitoring (Synthetic)',nodes,connections,active:false,settings:{executionOrder:'v1',timezone:'Asia/Manila'},pinData:{}};
const expected = JSON.stringify(workflow,null,2)+'\n';
const path = new URL('../workflow.json',import.meta.url);
if (process.argv.includes('--check')) {
  if(readFileSync(path,'utf8') !== expected) throw new Error('Workflow is stale. Run node project-01-kobo-monitoring/src/build-workflow.mjs');
  console.log('Workflow matches source and fixture.');
} else {
  writeFileSync(path,expected);
  console.log('Generated workflow.json');
}
