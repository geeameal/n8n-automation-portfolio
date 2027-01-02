# Optional JobSpy source — personal Windows Agent Desk

JobSpy adds broad job-board discovery to the existing scheduler, skill matching, sponsorship wording, shortlist, notifications and application preparation. It is **optional**; manual listings and official employer feeds still work without it. It does not submit applications. Prefer official employer APIs and only enable a source whose terms authorize your intended automated access.

## Update and test

1. Download/extract the reviewed `feature/jobspy-career` branch ZIP. Stop both Agent Desk workspaces and wait for active jobs. Rerun the existing `Install-Agents.cmd` to stage the new code snapshot. Existing profile, queue, outputs, settings, and credentials are preserved by the existing installer. Do not replace QGIS or the n8n install.
2. Double-click `agents/windows/Install-JobSpy.cmd` from the extracted folder. Standalone Python 3.11 x64 is preferred; no admin needed. It creates a separate, versioned venv in `%LOCALAPPDATA%\PersonalAgentDesk\jobspy-venvs\1.5.1`, installs the pinned `python-jobspy==1.5.1` from PyPI and checks its version/import. No changes to QGIS Python, n8n, or Ollama. This can require internet and substantial disk space for dependencies; skip it if unnecessary.
3. Open the updated personal Agent Desk. In Career Agent, select **JobSpy — optional job-board discovery**, fill your verified profile, and choose a single allowed source: SEEK/JobStreet, Indeed, or LinkedIn public listings. Review source authorization, enter a public role keyword and country/location, and choose posting age, employment type and remote preference. Start with once and 10–15 results.
4. Confirm your selected source permits this search, then queue it. Open the task's results and verify availability, salary, work arrangement, closing date and sponsorship on the original employer site. Some boards ignore filters or omit descriptions; even a successful search is not evidence a job is still open.
5. After validating a source, optional daily/weekly recurrence uses the existing coordinator. A blocked, timed-out, missing-install or failed run pauses recurrence. Do not work around a block; disable the affected source, consult its terms or use the official feed/manual intake. No proxy, credentials, CAPTCHA solving or separate description scraping is configured. Upstream behavior may change.

Example separate searches (not automatic defaults):
- SEEK/JobStreet, Philippines, GIS Analyst, South Cotabato or blank, full-time.
- SEEK, Australia, Geospatial Specialist, blank (country-wide), full-time. Choose sponsorship preference in Agent Desk.
- Indeed, Philippines, Python Automation, blank location, contract or part-time, request remote.

Only public query fields are passed to the isolated worker; no candidate name, CV, achievements, task ID or private files are included. The package uses its own upstream network code. A provider may log the public search and network address. Never include private information in the search phrase. The worker is limited to one explicitly selected board, 10/15/20 requested postings, a 120-second subprocess timeout, and no desk retries on source failure. Some websites impose stricter limits or prohibit automated access; do not use those sources without permission.

Listing dates are **posting dates**, never closing dates. Pay is displayed only when the source supplies currency, frequency and amounts; estimates are marked by the source's salary basis if provided. Remote and employment type are provider-reported, not verified. Matching is local/deterministic; descriptive keywords are not guaranteed requirements. The original link and third-party lead warning remain visible. Exact repeated URLs deduplicate in the existing database; different URLs for the same role may still duplicate.

Use the existing manual review → application preparation workflow. No job applications are sent or accounts accessed. The existing static browser demo and live Greenhouse Worker are unchanged: JobSpy requires the local Windows backend.

## Validation and updates
```sh
cd agents
python -m unittest discover -s tests -v
node --check personal_agents/web/app.js
```
Tests use mocked JobSpy responses, not actual listings, and exercise authorization, search limits, result screening, provider error handling, and recurrence. The Windows installer and live source availability must be checked on the actual laptop. The pinned upstream package and this adapter must be updated together; existing venvs are retained. This preview does not introduce automatic upstream updates. Upstream [JobSpy repository](https://github.com/speedyapply/JobSpy), [PyPI release](https://pypi.org/project/python-jobspy/1.5.1/). Third-party dependencies retain their own licenses.
