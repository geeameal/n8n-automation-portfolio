# n8n Automation Portfolio

**Jay Amiel Ajoc | Electronics Engineer & GIS Officer**

Practical self-hosted automation inspired by real work in GIS, development-project monitoring, field verification, and business operations. The public demonstrations use synthetic data, never confidential employer records or live credentials.

## Projects

| Project | Demonstration | Status |
|---|---|---|
| [01 – Enterprise Monitoring](project-01-kobo-monitoring/) | Kobo-shaped submissions, data quality, sales and net-income target comparisons, exceptions, CSV and draft report | v0.1 synthetic prototype; 13 logic tests passed locally |
| 02 – AGT Billing Evidence | Python photo classification, missing-evidence checks and draft verification | Planned |
| 03 – GIS Map Production | KMZ intake, PyQGIS processing, statistics, maps and notices | Planned |
| 04 – SculptSure | Client inquiries, scope, quotation drafts and project tracking | Planned |
| 05 – Local AI | Ollama-assisted drafting, without sending sensitive data to paid APIs | Planned |

## Try Project 01 without n8n

Install Node.js 24 LTS (or use an existing supported Node version), download or clone this repository, and run these commands from its root:

```sh
node project-01-kobo-monitoring/src/build-workflow.mjs --check
node --test project-01-kobo-monitoring/tests/workflow.test.mjs
node project-01-kobo-monitoring/src/run-demo.mjs
```

The dry-run harness executes the JavaScript embedded in the actual workflow JSON. Find generated files in `project-01-kobo-monitoring/output/` (ignored by Git). This checks calculations and outputs, not the full n8n application runtime.

## Run n8n locally

See [installation](scripts/LOCAL_SETUP.md). The default setup uses Docker Compose, a persistent named volume, and a loopback-only port. The lighter Windows npm option runs the final 2.x line, rather than the newer Docker-distributed 3.x release.

Once n8n is running:

1. Visit http://localhost:5678 and create the local owner account.
2. Create a workflow and use the workflow menu to import [workflow.json](project-01-kobo-monitoring/workflow.json).
3. Execute the workflow. Open the final node and inspect the summary, dashboard rows, CSV, and draft report.
4. Confirm the outputs against the [case study](project-01-kobo-monitoring/README.md). Export a workflow JSON from the editor after successful execution and record the installed n8n version.

## Principles

- Prefer rule-based logic for calculations and validation; use AI only when it genuinely helps drafting.
- Keep credentials in n8n's credential store; never publish API keys, database volumes, logs or real exports.
- Require human review for flags, financial reports and decisions.
- Measure savings against a comparable manual process rather than promising unverified productivity gains.

Repository code is MIT-licensed. n8n and any third-party components retain their own licenses.
