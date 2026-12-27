// Pure, dependency-free functions. The workflow generator embeds these exact functions
// in n8n Code nodes, so tests exercise the shipped workflow logic.
export function validateBatch(batch) {
  const isId = v => typeof v === 'string' && /^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/.test(v);
  const isPeriod = v => typeof v === 'string' && /^\d{4}-(0[1-9]|1[0-2])$/.test(v);
  const key = (id, period) => id + '|' + period;
  const amount = (v, signed = false) => {
    if (!(typeof v === 'string' || typeof v === 'number')) return null;
    const s = String(v).trim();
    if (!/^-?\d+(\.\d{1,2})?$/.test(s)) return null;
    const n = Number(s);
    const cents = Math.round(n * 100);
    // This bound avoids unsafe integer totals for normal monitoring batches.
    return Number.isSafeInteger(cents) && Math.abs(cents) <= 1e12 && (signed || cents >= 0) ? cents : null;
  };
  const submissionId = v => (typeof v === 'number' && Number.isSafeInteger(v) && v >= 0) ? String(v) : isId(v) ? v : null;
  if (batch?.currency !== 'PHP' || !Array.isArray(batch.targets) || !Array.isArray(batch.submissions)) {
    throw new Error('Expected a PHP batch with targets and submissions arrays');
  }
  const targets = new Map();
  for (const t of batch.targets) {
    if (!isId(t?.enterprise_id) || !isPeriod(t?.period)) throw new Error('Invalid enterprise/period in target configuration');
    const k = key(t.enterprise_id, t.period);
    const sales = amount(t.sales_target_php);
    const net = amount(t.net_income_target_php);
    if (targets.has(k) || sales === null || net === null) throw new Error('Duplicate or invalid target configuration: ' + k);
    targets.set(k, {enterprise_id:t.enterprise_id, period:t.period, sales_target_cents:sales, net_target_cents:net});
  }
  const ids = new Map();
  const keys = new Map();
  const increment = (map, k) => map.set(k, (map.get(k) ?? 0) + 1);
  for (const s of batch.submissions) {
    const id = submissionId(s?._id);
    if (id !== null) increment(ids, id);
    if (isId(s?.enterprise_id) && isPeriod(s?.period)) increment(keys, key(s.enterprise_id, s.period));
  }
  const accepted = [];
  const rejected = [];
  for (let i = 0; i < batch.submissions.length; i++) {
    const s = batch.submissions[i];
    const flags = [];
    const id = submissionId(s?._id);
    const enterprise = isId(s?.enterprise_id) ? s.enterprise_id : null;
    const period = isPeriod(s?.period) ? s.period : null;
    const k = enterprise && period ? key(enterprise, period) : null;
    const sales = amount(s?.sales_php);
    const costs = amount(s?.operating_cost_php);
    const reported = amount(s?.reported_net_income_php, true);
    if (id === null) flags.push('INVALID_SUBMISSION_ID');
    else if (ids.get(id) > 1) flags.push('DUPLICATE_SUBMISSION_ID');
    if (!enterprise || !period) flags.push('INVALID_ENTERPRISE_OR_PERIOD');
    else if (!targets.has(k)) flags.push('NO_MATCHING_TARGET');
    if (k && keys.get(k) > 1) flags.push('DUPLICATE_ENTERPRISE_PERIOD');
    if (sales === null) flags.push('INVALID_SALES');
    if (costs === null) flags.push('INVALID_OPERATING_COST');
    if (reported === null) flags.push('INVALID_REPORTED_NET');
    if (sales !== null && costs !== null && reported !== null && sales - costs !== reported) flags.push('NET_INCOME_MISMATCH');
    const identity = {source_row:i + 1, submission_id:id, enterprise_id:enterprise, period};
    if (flags.length) rejected.push({...identity, flags});
    else accepted.push({...identity, sales_cents:sales, costs_cents:costs, net_cents:sales - costs});
  }
  return {currency:'PHP', input_count:batch.submissions.length, targets:[...targets.values()], accepted, rejected};
}

export function analyzeBatch(batch) {
  const key = (id, period) => id + '|' + period;
  const php = n => n / 100;
  const pct = (actual, target) => target === 0 ? null : Math.round(actual / target * 10000) / 100;
  const accepted = new Map(batch.accepted.map(s => [key(s.enterprise_id, s.period), s]));
  const rejected = new Map();
  for (const s of batch.rejected) {
    const k = key(s.enterprise_id, s.period);
    if (!rejected.has(k)) rejected.set(k, []);
    rejected.get(k).push(...s.flags);
  }
  const rows = [];
  let actualSales = 0, actualNet = 0, matchedSales = 0, matchedNet = 0, allSales = 0, allNet = 0;
  for (const t of batch.targets) {
    const k = key(t.enterprise_id, t.period);
    const s = accepted.get(k);
    allSales += t.sales_target_cents;
    allNet += t.net_target_cents;
    const row = {
      enterprise_id:t.enterprise_id, period:t.period,
      data_status:s ? 'ACCEPTED' : rejected.has(k) ? 'REJECTED' : 'MISSING',
      submission_id:s?.submission_id ?? null,
      sales_target_php:php(t.sales_target_cents), net_income_target_php:php(t.net_target_cents),
      sales_actual_php:null, operating_cost_php:null, net_income_actual_php:null,
      sales_variance_php:null, net_income_variance_php:null,
      sales_attainment_pct:null, net_income_attainment_pct:null,
      review_flags: []
    };
    if (!s) row.review_flags = rejected.has(k) ? [...new Set(rejected.get(k))] : ['MISSING_SUBMISSION'];
    else {
      actualSales += s.sales_cents;
      actualNet += s.net_cents;
      matchedSales += t.sales_target_cents;
      matchedNet += t.net_target_cents;
      Object.assign(row, {
        sales_actual_php:php(s.sales_cents), operating_cost_php:php(s.costs_cents),
        net_income_actual_php:php(s.net_cents),
        sales_variance_php:php(s.sales_cents - t.sales_target_cents),
        net_income_variance_php:php(s.net_cents - t.net_target_cents),
        sales_attainment_pct:pct(s.sales_cents, t.sales_target_cents),
        net_income_attainment_pct:pct(s.net_cents, t.net_target_cents)
      });
      if (t.sales_target_cents === 0) row.review_flags.push('ZERO_SALES_TARGET');
      else {
        if (s.sales_cents * 100 < t.sales_target_cents * 80) row.review_flags.push('LOW_SALES_ATTAINMENT');
        if (s.sales_cents * 100 > t.sales_target_cents * 150) row.review_flags.push('HIGH_SALES_OUTLIER');
      }
      if (t.net_target_cents === 0) row.review_flags.push('ZERO_NET_TARGET');
      else if (s.net_cents * 100 < t.net_target_cents * 80) row.review_flags.push('LOW_NET_ATTAINMENT');
      if (s.net_cents < 0) row.review_flags.push('NET_LOSS');
    }
    rows.push(row);
  }
  if (![actualSales,actualNet,matchedSales,matchedNet,allSales,allNet].every(Number.isSafeInteger)) throw new Error('Batch totals exceed safe integer range');
  const summary = {
    currency:batch.currency, input_submissions:batch.input_count,
    expected_enterprise_periods:rows.length, accepted_submissions:batch.accepted.length,
    rejected_submissions:batch.rejected.length,
    missing_enterprise_periods:rows.filter(r => r.data_status === 'MISSING').length,
    rejected_enterprise_periods:rows.filter(r => r.data_status === 'REJECTED').length,
    coverage_pct:pct(batch.accepted.length, rows.length),
    accepted_rows_with_review_flags:rows.filter(r => r.data_status === 'ACCEPTED' && r.review_flags.length).length,
    actual_sales_php:php(actualSales), actual_net_income_php:php(actualNet),
    matched_sales_target_php:php(matchedSales), matched_net_income_target_php:php(matchedNet),
    all_planned_sales_php:php(allSales), all_planned_net_income_php:php(allNet),
    matched_sales_attainment_pct:pct(actualSales,matchedSales), matched_net_attainment_pct:pct(actualNet,matchedNet)
  };
  return {summary, dashboard_rows:rows, rejected_submissions:batch.rejected};
}

export function renderOutput(result) {
  const s = result.summary;
  const columns = ['enterprise_id','period','data_status','submission_id','sales_target_php','net_income_target_php','sales_actual_php','operating_cost_php','net_income_actual_php','sales_variance_php','net_income_variance_php','sales_attainment_pct','net_income_attainment_pct','review_flags'];
  const cell = v => '"' + (Array.isArray(v) ? v.join('; ') : String(v ?? '')).replace(/"/g, '""') + '"';
  const csv = [columns.join(','), ...result.dashboard_rows.map(r => columns.map(c => cell(r[c])).join(','))].join('\n') + '\n';
  const money = v => v === null ? 'N/A' : 'PHP ' + v.toFixed(2);
  const percent = v => v === null ? 'N/A' : v.toFixed(2) + '%';
  const report = [
    '# Draft enterprise monitoring report (synthetic demonstration)',
    '', 'Human review required. No official financial or employer data is used.',
    '', '## Reporting coverage',
    '- Expected enterprise-periods: ' + s.expected_enterprise_periods,
    '- Accepted: ' + s.accepted_submissions + '; rejected submissions: ' + s.rejected_submissions + '; missing enterprise-periods: ' + s.missing_enterprise_periods,
    '- Coverage: ' + percent(s.coverage_pct),
    '', '## Performance (accepted records only)',
    '- Sales: ' + money(s.actual_sales_php) + ' / matched target ' + money(s.matched_sales_target_php) + ' (' + percent(s.matched_sales_attainment_pct) + ')',
    '- Net income: ' + money(s.actual_net_income_php) + ' / matched target ' + money(s.matched_net_income_target_php) + ' (' + percent(s.matched_net_attainment_pct) + ')',
    '- Full planned targets: ' + money(s.all_planned_sales_php) + ' sales; ' + money(s.all_planned_net_income_php) + ' net income.',
    '', 'Missing and rejected submissions are excluded from matched attainment, not assumed to have zero sales.',
    '', '## Exceptions requiring review',
    ...result.dashboard_rows.filter(r => r.review_flags.length).map(r => '- ' + r.enterprise_id + ' (' + r.period + ', ' + r.data_status + '): ' + r.review_flags.join(', ')),
    ...result.rejected_submissions.map(r => '- Source row ' + r.source_row + ' [' + (r.submission_id ?? 'unknown ID') + ']: ' + r.flags.join(', ')),
    '', 'Review all exceptions before releasing a report. Flags are demo thresholds, not evidence of wrongdoing.', ''
  ].join('\n');
  return {...result, dashboard_csv:csv, draft_report_markdown:report};
}
