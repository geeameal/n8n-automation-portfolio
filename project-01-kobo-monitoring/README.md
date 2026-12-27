# Project 01 – Enterprise Monitoring Automation

**Version:** v0.1 (synthetic proof of concept)

## Problem and audience

A monitoring officer receives periodic enterprise submissions, checks completeness and consistency, joins them with business-plan targets, calculates performance and flags exceptions. Doing this repeatedly by hand creates opportunities for errors, missed submissions and delayed reporting.

This demonstration models monthly monitoring of fictional enterprises using a Kobo-style JSON batch and a separately defined table of business-plan targets. No real forms, organizations, clients, personal information or credentials are included.

## Architecture

```mermaid
flowchart LR
  A[Manual Trigger] --> B[Synthetic Kobo Batch]
  B --> C[Validate and Match Targets]
  C --> D[Analyze Performance]
  D --> E[Build Dashboard and Report]
  E --> F[Dashboard-ready CSV]
  E --> G[Exception audit + draft Markdown report]
```

For v0.1 the CSV and Markdown are returned as text within the final n8n node; the local demo writes them to files. Live dashboard synchronization, scheduled API retrieval and actual notifications are later milestones.

| Stage | Responsibility |
|---|---|
| Synthetic Kobo Batch | Loads 9 invented submissions and 8 monthly targets; no external accounts |
| Validate and Match Targets | Validates IDs, reporting period, monetary fields, duplicate IDs/business keys and arithmetic; records excluded rows |
| Analyze Performance | Joins each target with its accepted submission if present, calculates variances and attainment, flags review conditions |
| Build Dashboard and Report | Produces flat rows, CSV text, a summary, rejected-row audit and human-readable draft |

## Input contract and assumptions

The batch contains a `currency` (PHP), a `targets` array and a `submissions` array. See [synthetic-batch.json](data/synthetic-batch.json).

- Target fields: enterprise_id, period (YYYY-MM), sales_target_php, net_income_target_php. Target amounts must be nonnegative.
- Submission fields: _id, enterprise_id, period, sales_php, operating_cost_php, reported_net_income_php. Numeric strings and numbers with up to two decimal places are accepted. Amounts in centavos are used internally to prevent typical floating-point comparison mistakes. Amounts exceeding PHP 10 billion per field are rejected.
- **Net income** is defined here as sales less operating cost. Actual accounting policies may include taxes, financing costs, grants or adjustments; map those explicitly before production use.
- **One** submission per enterprise and month. Duplicate source IDs or enterprise-period keys are quarantined, not auto-resolved. Revisions need a deliberate policy before live polling.
- The actual figures and attainment use accepted submissions only. Missing or rejected inputs are represented by null actuals, not zeros. For missing/rejected rows, target amounts remain visible.
- A zero target yields a null attainment percentage, not infinity or an assumed success.
- Demo thresholds: actual sales or net income below 80% of positive target; sales above 150%; any net loss; zero targets are flagged for review. These are illustrative, not official monitoring policy.

## Verified sample results

| Metric | Synthetic result |
|---|---:|
| Submissions received | 9 |
| Expected enterprise-periods | 8 |
| Accepted submissions | 5 |
| Rejected submissions | 4 |
| Rejected enterprise-periods | 2 |
| Missing enterprise-periods | 1 |
| Reporting coverage | 62.50% |
| Accepted sales | PHP 526,000 |
| Matched sales target | PHP 450,000 |
| Sales attainment (matched) | 116.89% |
| Accepted net income | PHP 78,000 |
| Matched net-income target | PHP 105,000 |
| Net income attainment (matched) | 74.29% |
| Full planned sales | PHP 660,000 |
| Full planned net income | PHP 142,000 |

Aggregate attainment is calculated from sums of matched actuals and matched targets, not an average of enterprise percentages. Coverage must be read alongside the performance results: 5 of 8 expected enterprise-periods have accepted data.

The examples directory includes [dashboard.csv](examples/dashboard.csv) and [draft-report.md](examples/draft-report.md).

## Test and reproduce

From the repository root:

```sh
node project-01-kobo-monitoring/src/build-workflow.mjs --check
node --test project-01-kobo-monitoring/tests/workflow.test.mjs
node project-01-kobo-monitoring/src/run-demo.mjs
```

The 13 tests check the **actual embedded Code node JavaScript** in workflow.json. They cover known totals, flags, duplicate IDs/keys, unknown targets, malformed data, decimal strings, exact thresholds, empty input, zero targets, invalid target configuration and output formats.

The workflow file is generated from src/nodes.mjs and the synthetic fixture. Modify those sources, then regenerate it:

```sh
node project-01-kobo-monitoring/src/build-workflow.mjs
node --test project-01-kobo-monitoring/tests/workflow.test.mjs
```

## How to run inside n8n

1. Start a self-hosted n8n instance using [local setup](../scripts/LOCAL_SETUP.md).
2. Open a new workflow, choose Import JSON (or Import from File in older n8n versions), and select workflow.json.
3. Click Execute workflow/Test workflow. No credentials are required.
4. Inspect the output of **Validate and Match Targets**: 5 accepted, 4 rejected.
5. Inspect **Build Dashboard and Report**: summary, dashboard_rows, rejected_submissions, dashboard_csv and draft_report_markdown.
6. Compare the values with this README. Export JSON through the workflow menu. Save the tested version and a screenshot of the editor using this synthetic data only.

**Verification boundary:** tested with Node.js in a dry-run harness, not yet imported or executed in a live n8n runtime. On-site smoke testing is required before claiming end-to-end n8n compatibility.

## Live integration roadmap

- Replace the fixture node with a Schedule Trigger + HTTP Request to the authorized KoboToolbox API and a mapping node. Fetch all pages of the data endpoint before processing; store a scoped token in n8n credentials. For API documentation, see [KoboToolbox API](https://support.kobotoolbox.org/api.html).
- Add a separately maintained targets table (CSV or Google Sheets), with explicit field mapping to the contract.
- Reconcile revised submissions and add idempotent upserts keyed by enterprise_id + period so reruns do not append duplicates.
- Publish the dashboard table to a dedicated Google Sheet or other authorized data source; Looker Studio reads that source. Keep exceptions separate.
- Add controlled notifications and a human-approved reporting step. Test failures, pagination, retries and permissions.
- If desired, use local Ollama to draft prose only; the model must not change calculated values or suppress exceptions.

## Measuring actual time saved

See [measurement and demo guide](DEMO.md). No human time-saving claim has been measured yet. The dry-run benchmark records machine-side processing only.
