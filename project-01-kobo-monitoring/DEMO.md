# Portfolio demonstration and time measurement

## Demonstration script (60–90 seconds)

1. **Problem (10s):** “My monitoring work requires validating enterprise returns, comparing performance to business-plan targets and identifying submissions that need follow-up.”
2. **Workflow (15s):** Show the n8n canvas after the full runtime has been verified. Explain the five nodes and emphasize the fictional test data.
3. **Execute (15s):** Run the workflow, open the validation node, identify duplicate enterprise reports and a net-income mismatch.
4. **Results (20s):** Show 62.5% coverage, PHP 526,000 accepted sales, 116.89% of matched sales targets, and 74.29% of matched net-income targets. Explain why incomplete reporting must not be mistaken for full-period performance.
5. **Outputs (15s):** Show the dashboard CSV, draft report and tests. Explain that the first version does not connect to real Kobo or publish to Looker Studio yet.

Only use this script after verifying the live n8n run. For the remote prototype, demonstrate the CLI and clearly call it a dry run.

## Before/after benchmark protocol

Use the same synthetic records, target table, validation criteria, and expected output for both methods.

1. Choose a realistic fixed batch size (e.g. 50 enterprise-periods) and generate a larger synthetic dataset.
2. Start a stopwatch before importing/reading the data. Manually validate, match targets, calculate the summary, and prepare the report. Stop after output review.
3. Repeat with n8n: include import, trigger, execution time, exception review, and report verification. Do not count only CPU execution time.
4. Repeat at least three times; record the median for each method, along with batch size, n8n version, machine, review time and any errors. Show workflow setup time separately.
5. Calculate minutes saved = median manual duration − median automated duration. Saving percentage = minutes saved / median manual duration × 100 (only if manual duration > 0).

| Run | Batch size | Manual min | Automated min incl. review | Verified equivalent? |
|---|---:|---:|---:|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

The local run-demo harness writes benchmark.json. Its elapsed time is for JS execution only and is **not** proof of end-to-end human time savings.

## Portfolio evidence checklist

- [ ] Live n8n import and execution verified; capture version.
- [ ] Screenshot of workflow canvas (synthetic data).
- [ ] Test output or CI run link.
- [ ] Dashboard-ready CSV and draft report.
- [ ] Manual vs. automated measurement with stated assumptions.
- [ ] 60–90 second video with no real names, tokens or employer data.
- [ ] GitHub README updated with only verified claims.
