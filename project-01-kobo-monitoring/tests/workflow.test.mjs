import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runWorkflow } from '../src/run-demo.mjs';
const fixture = () => JSON.parse(readFileSync(new URL('../data/synthetic-batch.json',import.meta.url)));
const target = (id='DEMO-01', sales=100, net=20) => ({enterprise_id:id,period:'2026-11',sales_target_php:sales,net_income_target_php:net});
const submission = (id='DEMO-01', overrides={}) => ({_id:1,enterprise_id:id,period:'2026-11',sales_php:100,operating_cost_php:80,reported_net_income_php:20,...overrides});
const batch = (targets, submissions) => ({currency:'PHP',targets,submissions});
const row = (res,id) => res.dashboard_rows.find(r=>r.enterprise_id===id);
test('synthetic fixture: expected totals and coverage',()=>{
  const r = runWorkflow();
  assert.equal(r.summary.input_submissions,9);
  assert.equal(r.summary.accepted_submissions,5);
  assert.equal(r.summary.rejected_submissions,4);
  assert.equal(r.summary.expected_enterprise_periods,8);
  assert.equal(r.summary.missing_enterprise_periods,1);
  assert.equal(r.summary.rejected_enterprise_periods,2);
  assert.equal(r.summary.coverage_pct,62.5);
  assert.equal(r.summary.actual_sales_php,526000);
  assert.equal(r.summary.actual_net_income_php,78000);
  assert.equal(r.summary.matched_sales_target_php,450000);
  assert.equal(r.summary.matched_net_income_target_php,105000);
  assert.equal(r.summary.all_planned_sales_php,660000);
  assert.equal(r.summary.all_planned_net_income_php,142000);
  assert.equal(r.summary.matched_sales_attainment_pct,116.89);
  assert.equal(r.summary.matched_net_attainment_pct,74.29);
});
test('healthy accepted row has no warnings',()=>assert.deepEqual(row(runWorkflow(),'DEMO-01').review_flags,[]));
test('low sales, low income, negative income and high sales flags',()=>{
  const r = runWorkflow();
  assert.deepEqual(row(r,'DEMO-02').review_flags,['LOW_SALES_ATTAINMENT','LOW_NET_ATTAINMENT']);
  assert.ok(row(r,'DEMO-03').review_flags.includes('NET_LOSS'));
  assert.ok(row(r,'DEMO-08').review_flags.includes('HIGH_SALES_OUTLIER'));
});
test('mismatched net and duplicate period are rejected, unknown target is audited',()=>{
  const r = runWorkflow();
  assert.equal(row(r,'DEMO-04').sales_actual_php,null);
  assert.ok(row(r,'DEMO-04').review_flags.includes('NET_INCOME_MISMATCH'));
  assert.ok(row(r,'DEMO-06').review_flags.includes('DUPLICATE_ENTERPRISE_PERIOD'));
  assert.ok(r.rejected_submissions.some(s=>s.flags.includes('NO_MATCHING_TARGET')));
});
test('missing is not confused with zero; zero target is N/A',()=>{
  const r=runWorkflow();
  assert.equal(row(r,'DEMO-05').data_status,'MISSING');
  assert.equal(row(r,'DEMO-05').sales_actual_php,null);
  assert.equal(row(r,'DEMO-07').sales_attainment_pct,null);
  assert.equal(row(r,'DEMO-07').net_income_actual_php,0);
});
test('duplicate source IDs are quarantined even for different enterprises',()=>{
  const r = runWorkflow(batch([target(),target('DEMO-02')],[submission(),submission('DEMO-02')]));
  assert.equal(r.summary.accepted_submissions,0);
  assert.ok(r.rejected_submissions.every(s=>s.flags.includes('DUPLICATE_SUBMISSION_ID')));
});
test('blank, negative sales, malformed period and unsafe amounts rejected',()=>{
  for(const overrides of [{sales_php:''},{sales_php:-1},{period:'2026-13'},{sales_php:'1e3'},{sales_php:true},{sales_php:1e13},{operating_cost_php:null}]){
    assert.equal(runWorkflow(batch([target()],[submission('DEMO-01',overrides)])).summary.accepted_submissions,0);
  }
});
test('Kobo-style decimal strings are normalized to integer centavos',()=>{
  const r=runWorkflow(batch([target()],[submission('DEMO-01',{sales_php:'0.30',operating_cost_php:'0.10',reported_net_income_php:'0.20'})]));
  assert.equal(r.summary.accepted_submissions,1);
  assert.equal(r.summary.actual_net_income_php,0.2);
});
test('exact threshold boundaries do not trigger low or high flags',()=>{
  let r=runWorkflow(batch([target()],[submission('DEMO-01',{sales_php:80,operating_cost_php:64,reported_net_income_php:16})]));
  assert.deepEqual(r.dashboard_rows[0].review_flags,[]);
  r=runWorkflow(batch([target()],[submission('DEMO-01',{sales_php:150,operating_cost_php:130,reported_net_income_php:20})]));
  assert.deepEqual(r.dashboard_rows[0].review_flags,[]);
});
test('empty submissions retain planned targets and produce null matched percentages',()=>{
  const r=runWorkflow(batch([target()],[]));
  assert.equal(r.summary.coverage_pct,0);
  assert.equal(r.summary.matched_sales_attainment_pct,null);
  assert.equal(r.summary.missing_enterprise_periods,1);
});
test('invalid target configuration fails loudly',()=>{
  assert.throws(()=>runWorkflow(batch([target(),target()],[])),/Duplicate or invalid target/);
  assert.throws(()=>runWorkflow(batch([target('DEMO-01',-5)],[])),/Duplicate or invalid target/);
});
test('dashboard CSV, exception list and draft report are generated',()=>{
  const r=runWorkflow();
  assert.equal(r.dashboard_csv.trimEnd().split('\n').length,9);
  assert.match(r.dashboard_csv,/sales_attainment_pct/);
  assert.match(r.draft_report_markdown,/Human review required/);
  assert.match(r.draft_report_markdown,/116.89%/);
  assert.match(r.draft_report_markdown,/NO_MATCHING_TARGET/);
});
test('runtime uses the committed generated JSON, which contains the original fixture',()=>{
  assert.deepEqual(runWorkflow(fixture()),runWorkflow());
});
