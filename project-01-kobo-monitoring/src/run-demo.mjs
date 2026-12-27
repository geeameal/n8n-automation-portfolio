import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { performance } from 'node:perf_hooks';
import { pathToFileURL } from 'node:url';
const root = new URL('../', import.meta.url);
const workflow = JSON.parse(readFileSync(new URL('workflow.json',root),'utf8'));
export function runWorkflow(batch) {
  let items = [{json:{}}];
  for (const n of workflow.nodes.filter(n=>n.type === 'n8n-nodes-base.code')) {
    if (batch !== undefined && n.name === 'Synthetic Kobo Batch') {
      items = [{json:batch}];
    } else {
      const input = {first:()=>items[0],all:()=>items};
      items = new Function('$input',n.parameters.jsCode)(input);
    }
  }
  return items[0].json;
}
if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const t0 = performance.now();
  const result = runWorkflow();
  const elapsed = performance.now() - t0;
  const output = new URL('output/',root);
  mkdirSync(output,{recursive:true});
  writeFileSync(new URL('result.json',output),JSON.stringify(result,null,2)+'\n');
  writeFileSync(new URL('dashboard.csv',output),result.dashboard_csv);
  writeFileSync(new URL('draft-report.md',output),result.draft_report_markdown);
  writeFileSync(new URL('benchmark.json',output),JSON.stringify({scope:'Local execution of embedded Code node JavaScript only; not n8n runtime or human review',input_submissions:result.summary.input_submissions,elapsed_ms:Math.round(elapsed*100)/100},null,2)+'\n');
  console.log(result.summary);
  console.log('Outputs: project-01-kobo-monitoring/output/ (local dry run; no n8n server needed)');
}
