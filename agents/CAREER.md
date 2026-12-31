# Career Agent — feature preview

The third agent is designed for GIS, engineering, development-project and automation opportunities, locally and internationally. The matching engine is deterministic Python, requires no QGIS, Ollama or paid API, and uses the existing secretary queue, authentication, scheduling and private workspace. The existing Windows installer copies the new worker automatically when rerun from the updated feature branch ZIP, with previous runtimes and data preserved. Laptop deployment remains unverified.

## Test immediately without the laptop

The browser demo is deliberately separate from the local production server. It replays **actual generated Python reports** using the bundled fictional profile and seven fictional listings. No live vacancies or private candidate records enter the hosted preview. Browser filters, drafts, download and the simulated tracker work client-side; tracker state is stored locally in the browser, not synchronized to the laptop. Follow-up dates in this preview do **not** send notifications. It is not a hosted version of the production Python service.

To build the preview locally with the same source:

```sh
python agents/career-demo/build_demo.py --output /tmp/career-demo --as-of 2026-12-31
```

Open the resulting index.html via a local static server, or open it directly in a browser. The script writes HTML, stylesheet, JS and the generated test results. These outputs are synthetic; never publish a real candidate report.

## Use on the local Agent Desk

1. Launch Personal Agent Desk and select your **personal** workspace. Do not copy office records to your personal data folder.
2. Type “Find GIS, engineering and automation jobs in Australia” into the secretary. It routes to a career_search draft. Alternatively use the Career Agent form directly. No Ollama needed.
3. Choose a mode:
   - **Synthetic test:** bundled Demo Candidate, fictional employers and dates relative to the run. No network.
   - **Manual listings:** enter verified candidate name, skills, evidence (one substantiated fact per line), target role words and locations. Enter the official HTTPS job source link, job title, company, location, actual required skills, exact listing wording and deadline only if known. Add up to 30 listings. Manual records are not fetched automatically; verify they remain open on their source.
   - **Approved boards:** provide the explicit provider (Greenhouse or Lever), employer display name and board/site ID (not a URL), up to three. These IDs are chosen by the user, not guessed from chat or supplied by the LLM. Confirm read-only retrieval and candidate facts. Each job board is limited to the first 150 postings; oversized responses fail clearly; partial source failures and truncation are reported. This is intentionally not a comprehensive job-search aggregator.
4. Select sponsorship preference: prefer explicit wording, explicit-only, or all statuses. Confirm profile and source selection. Optionally choose a future run time. Submit the task.
5. Review the completed task's shortlist and files. Click the original official posting and verify closing date, role requirements, work rights and actual sponsorship terms.
6. Select **Shortlist / track** and manually update stage (draft reviewed, applied manually, interview, offer, rejected, withdrawn). Confirm before saving each stage. Stages represent your reported actions, not automatically performed ones. Select a future follow-up time to create a secretary reminder. No email, submission, or external writing happens. When configured, the existing notification service sends only generic task status.
7. The applicant tracker persists in per-workspace SQLite with additive migration, stage history and deduplicated reminders. Existing tasks and GIS outputs remain. Read-only job search can run on a chosen future date via the existing n8n tick or embedded scheduler. Recurring job-search jobs are not enabled yet (recurring secretary reminders remain supported).

## Inputs, evidence and scoring

- Skills must be candidate-confirmed, with optional supporting evidence. Match exact normalized skills against job requirements/keywords, not subjective AI inference. A job title match contributes 20 points, preferred location phrase contributes 10, and skill coverage contributes up to 70. Missing skill keywords are displayed for review, not assumed absent from a CV. No match probability or visa eligibility result is implied.
- For a manual listing, the user supplies required skills; for boards, the worker extracts a bounded skill vocabulary from title and listing text and labels it **detected keywords; not verified requirements**. It does not silently infer professional certifications or years of experience. The role/location match is literal phrase matching, not geographic or semantic matching.
- Sponsorship status is separate from score: explicit, conditional, not stated, restrictive, or conflicting. A visible wording excerpt and source link accompany it. Explicit-only mode excludes all other statuses and dates already elapsed. Prefer mode ranks explicit evidence before other statuses but leaves relevant non-explicit listings reviewable. This is a conservative wording heuristic, not legal or employer sponsorship verification.
- A supplied date is treated as a calendar date; no time or timezone is inferred and no deadline is invented if absent. Follow-up reminders require explicit date/time confirmation. Feed adapters do not infer closing dates from prose.
- Candidate facts never leave the workspace. The worker reads only the fixed public job-board API addresses derived from validated IDs; no redirects, no arbitrary URL fetch, no POST to providers, no application automation or credentials. Public listing descriptions cannot execute anything. ATS links must be HTTPS with no credentials; the user opens them manually. Public API references: [Greenhouse Job Board](https://docs.greenhouse.io/job-board), [Lever postings](https://github.com/lever/postings-api).
- Draft letter text names the chosen position and employer, lists matched candidate skills and user-supplied evidence. It does not invent qualifications, registration, salary, visa status or achievements. Candidate still needs to edit it. The CV output is a relevance/evidence brief, not a complete formatted CV.
- Candidate data stays in the local private task database and output files. Use real profiles only on the trusted installed personal workspace, not a demo site, repository, or unapproved model. Optional Ollama continues to classify the command title only; avoid placing sensitive details in commands. Read-only feeds receive no candidate profile.

### Outputs

- career-results.json — normalized listings, source status/errors, evidence, rank components, match gaps and drafts.
- career-shortlist.csv — score and sponsorship evidence status, deadline and source link, with spreadsheet-formula safety.
- application-briefs.md — review checklist, evidence, CV focus and draft cover letters.

Artifacts download only for completed jobs. Application tracking and reminders require the local authenticated session/CSRF and explicit confirmation. Synthetic tracker records are marked separately and cannot be silently repurposed as real records. Duplicate real listings sharing the exact HTTPS source URL deduplicate; different posting URLs may still describe the same role and need review.

## Validation

- Independently calculated 100/100 and 82/100 examples; seven unique synthetic postings, five reviewable in prefer mode, one explicit-only.
- Tests for closure-date exclusion, conservative positive/negative/conflicting sponsorship wording, candidate facts only, duplicate links, CSV formula handling, source failure without invented vacancies, approved-board ID validation.
- Mocked Greenhouse and Lever public API response fixtures, with asserted read-only fixed URLs. Actual live provider connectivity and listing content have not been exercised on the laptop. No real application has been submitted.
- Real authenticated coordinator HTTP test (no QGIS required): chat routing, draft confirmation, external scheduler tick, output download, CSRF and permission enforcement, application stage history, reminder creation and persistence.
- Core and existing QGIS/Kobo regressions run separately. Static preview uses precomputed Python results and is not a live production backend. Mobile/browser QA depends on the user reviewing the preview.

Production acceptance: use one approved employer board and manually verify sample postings against their official site, test error handling and update, confirm privacy, review generated CV/letter evidence, test scheduled search and follow-up, and only then consider expanding to other source adapters or recurring searches.
