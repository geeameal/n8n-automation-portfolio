# Application Preparation Agent — draft and review only

The Career Discovery Agent identifies and ranks opportunities. The independent preparation tool takes a user-reviewed vacancy plus a candidate's verified facts. The Master Secretary routes commands such as “Prepare a CV and cover letter for this application” to an awaiting-input preparation task. No Ollama, paid API, QGIS geoprocessing, CV inference, external document uploads, or arbitrary shell commands are used for preparation.

## Test from a phone

In the private Career Agent desk, open **Prepare application → Try synthetic example**. It generates a clearly fictional CV, letter, email and checklist in the browser. The source code does not include a real applicant's records. Download the draft ZIP or individual editable files, review the package and approve that version. Synthetic packages cannot be recorded as actually submitted.

For real applications, confirm the candidate profile and enter the vacancy or use **Prepare application** from a Career result. Add an optional verified headline and professional summary; enter employment history in reverse chronological order, one role per line, using `Role — organization (dates); verified accomplishment; verified accomplishment` for bold role headings and native Word achievement bullets. Older plain-text entries are retained. Add education, credentials/training without identification numbers, projects and evidence as separate verified facts. The candidate record can be saved locally in the browser; no browser-local data is synchronized to the laptop or uploaded to the Worker. The page never reads local drives. Imported links and source requirements must be reviewed by the user. Candidate skills are reordered by exact keyword match; substantive history is retained, not fabricated.

## Installed local Desk

Run the existing one-click installer with this branch version when back at the laptop. Use the personal workspace. Choose the new Application Preparation panel or send a command to the Master Secretary. A user-confirmed form creates a fixed registry `application_prepare` task; it can receive selected job details from Career search results or direct entry. Queue execution works via the existing n8n tick or embedded scheduler. Candidate records may be saved on the trusted browser, and confirmed snapshots persist in the local task DB. No records are committed to Git.

A completed task provides a private ZIP, individual documents, preview and checklist. Review output and explicitly approve the exact package SHA-256. The approval and manual submission reference are stored locally in SQLite. On the phone desk approval and manual submission records are browser-local; they do not sync with the local backend. Neither submits or transmits anything. An application is considered submitted only after manually sending or completing the actual portal and recording the reference. For a returned career listing, the phone desk updates the local application tracker when you approve/record. The installed desk keeps preparation review and Career tracking separate; update the actual Career stage manually.

## Package contents

- Tailored CV and natural, evidence-led cover letter in editable DOCX using a complete Word template with named paragraph styles. Direct phone downloads use a v3 filename; ZIP entries keep their original names. The PDF is convenient for phone preview.
- PDF versions using standard WinAnsi fonts where all text is encodable. Unsupported scripts produce an explicit warning and preserve all original text in editable DOCX and printable HTML; print/export those to PDF instead.
- UTF-8 printable HTML versions, useful for printing or custom formatting.
- Draft application email (recipient only if manually verified; otherwise a review placeholder).
- Requirement, gap and attachment checklist. Required documents are named but **not attached**, altered, uploaded, or verified. Select original authorized documents manually after opening the verified portal/email.
- Local ZIP includes the preview JSON; hosted ZIP contains only generated documents and checklist. Version hash identifies exact ZIP bytes.

No government-form PDS generation, file scanning or automated access to certificates, portal autofill, sending email, declarations, signing, guaranteed submission, or visa eligibility decision is implemented. No password or license number is required. A generated CV is a draft; check chronology, facts, actual eligibility, workload, salary and formatting before use. Candidate data and generated outputs are not encrypted by this application. Use only a trusted private browser/workspace; exported files may contain personal information. Browser storage is not a backup; on device change save files yourself.

## Tests

```sh
cd agents
python -m unittest discover -s tests -v
cd ..
node --test agents/career-live/test.mjs
```

Synthetic tests verify validation, no inferred skills, nonempty document text and complete editable OOXML package integrity, natural cover-letter phrasing, PDF generation, Unicode fallback, file allowlist, task routing and version approval/manual recording. During development, both browser and installed Python DOCX generators were opened with python-docx and independently rendered in LibreOffice; CV and letter each produced one visible page with the synthetic fixture. The owner confirmed Android opened v2 with visible content. Version 3 improves the mobile font styling and uses a fuller shared fictional résumé fixture; Android acceptance of v3 is pending. Full Windows and real recruitment portal integration require later acceptance. The cloud daily job notification uses the separate scheduled Career Match task, not an unattended process in the hosted browser desk.
