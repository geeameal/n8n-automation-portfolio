# n8n Automation Portfolio

**Jay Amiel Ajoc | Electronics Engineer & GIS Officer**

Practical self-hosted automation inspired by real work in GIS, development-project monitoring, field verification, and business operations. The public demonstrations use synthetic data, never confidential employer records or live credentials.

## Personal AI Agent System (feature preview)

The [Personal Agent Desk](agents/) adds a private mobile-friendly secretary, an approved PyQGIS technical description tool, a Career Discovery Agent for evidence-based opportunity screening, and a separate Application Preparation Agent for verified draft packages and manual application tracking. It is independent from the existing enterprise-monitoring demonstration below.

- **Install:** extract the [feature branch ZIP](https://github.com/geeameal/n8n-automation-portfolio/archive/refs/heads/feature/personal-ai-agents.zip), install QGIS if needed, double-click `Install-Agents.cmd`, and select the personal or office workspace. Existing `Install.cmd` also offers agent setup separately after n8n installation.
- **Manage:** double-click `Manage.cmd` and choose **A** for the Agent Desk, or use the installed per-user manager. The old n8n menu remains available.
- **Demo:** open the authenticated local dashboard, scan its synthetic catalog, fill the technical form and confirm the source data. No employer data or AI API is required.
- **Career Agent:** private phone-ready live desk with six curated employer feeds, manual Facebook/portal notice intake, evidence-based matching, application drafts and tracking; original synthetic demo retained. [Career Agent guide](agents/CAREER.md). The private laptop can read explicitly approved public employer job-board APIs, repeat daily/weekly searches, or process manually supplied postings. Nothing is submitted automatically.
- **Application Preparation Agent:** creates reviewable CV/letter DOCX and PDF drafts, an email, attachment checklist and ZIP using only verified candidate facts. Explicit review before recording manual submission. [Preparation guide](agents/APPLICATION.md).
- **Validation:** tested using real QGIS on Linux, synthetic geometry, and Career Agent HTTP coordination with a private scheduler tick. Windows deployment, actual live provider connectivity, private-site browser QA, n8n scheduling and Tailscale still need acceptance testing. Do not use this preview as a certified survey.

See [architecture, setup, security, outputs and test checklist](agents/README.md).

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

## One-click Windows setup (recommended)

**Native Windows installer preview — not yet tested on the Lenovo or a live Windows deployment.** No Docker, Git, or manual terminal commands are required for installation.

1. On GitHub, select **Code → Download ZIP** ([download main ZIP](https://github.com/geeameal/n8n-automation-portfolio/archive/refs/heads/main.zip)).
2. Right-click the ZIP, choose **Extract All**, then open the extracted folder (do not run from inside the ZIP).
3. Double-click **Install.cmd**. Review and approve the Windows UAC administrator prompt. The installer uses a verified, private Node.js 24.24.0 LTS runtime and n8n 2.50.20 from the official npm registry. First installation needs internet, several minutes and at least 8 GiB free disk space.
4. When asked about automatic boot startup, choose **Y** only if you authorize it; otherwise press Enter. The task runs under Windows Local Service, without storing Windows sign-in credentials.
5. When the browser opens at http://localhost:5678, create the local owner account with a strong unique password. Do this before any remote access.
6. Double-click **Manage.cmd** in the extracted folder, approve UAC, and select **D**. It copies our synthetic workflow JSON to Documents and shows how to import it. In n8n choose a new workflow → menu (…) → Import JSON/Import from file → select the demo file → Execute workflow.
7. Open the last node, **Build Dashboard and Report**, and verify 9 received, 5 accepted, 4 rejected, **62.5% coverage**, PHP 526,000 accepted sales, PHP 78,000 accepted net income.

For future operations use **Manage.cmd**: Start, Stop, Restart, Status, Logs, Backup, Restore, Updates, Automatic startup and Demo. User data and credentials remain outside the extracted repo under the protected installation folder. You can download a new ZIP and rerun Install.cmd without reinstalling a verified existing package or resetting the data.

See [Windows installation and safe remote access](scripts/LOCAL_SETUP.md) and the [physical laptop validation checklist](scripts/windows/VALIDATION.md).

The native installer uses the final npm-distributed 2.x line; n8n 3.x and later are available through Docker. The [Docker Compose option](#docker-option-for-future-servers) remains available, and is the preferred future path once native 2.x is no longer appropriate. Both cannot occupy port 5678 simultaneously.

## Docker option for future servers

Use the existing [compose.yaml](compose.yaml) and [Docker instructions](scripts/LOCAL_SETUP.md#option-b-docker-compose-for-future-servers). Keep it loopback-only and persistent. Docker and Windows native use separate databases; migration must be planned, never point both at one SQLite database.

## Automated checks

GitHub Actions runs the synthetic workflow's 13 logic tests, verifies the generated JSON, and performs PowerShell parsing and mock-launcher tests on a Windows hosted runner. These tests are **not** a real installer execution, Task Scheduler deployment, backup/restore exercise, or proof of reboot recovery. Record laptop test evidence separately.

## Principles

- Prefer rule-based logic for calculations and validation; use AI only when it genuinely helps drafting.
- Keep credentials in n8n's credential store; never publish API keys, database volumes, logs or real exports.
- Require human review for flags, financial reports and decisions.
- Measure savings against a comparable manual process rather than promising unverified productivity gains.

Repository code is MIT-licensed. n8n and any third-party components retain their own licenses.
