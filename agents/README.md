# Personal Agent Desk — initial feature preview

Private local automation for Jay Amiel Ajoc's portfolio. Four agents are now implemented: **Master Secretary**, **Technical Description Generator**, **Career Discovery Agent**, and **Application Preparation Agent**. No employer data or live secrets are included. This is an engineering-support prototype, not a certified survey product.

## Architecture

```mermaid
flowchart TD
    U[Phone / tablet / desktop] --> D[Authenticated private dashboard]
    D --> S[Master Secretary]
    S --> R[Approved tool registry + parameter validation]
    S -. Optional local command classification .-> O[Ollama]
    R --> Q[(Per-workspace SQLite tasks + catalog + logs)]
    N[n8n schedule / manual trigger] -->|Private authenticated tick| Q
    Q --> W[Fixed PyQGIS worker]
    Q --> J[Career screening worker]
    J --> P[Approved public boards / manual listings / synthetic fixture]
    J --> D
    Q --> AP[Application preparation worker]
    AP --> AD[Draft DOCX, PDF, email, checklist, ZIP]
    AD --> D
    D --> RV[Human review and manual submission record]
    C[Authorized local folders] --> W
    W --> A[CSV, PDFs, QGZ, GPKG, validation, ZIP]
    A --> D
    Q -. Opt-in generic status only .-> E[Telegram / SMTP]
```

The coordinator starts one worker at a time per workspace, checks due tasks and deadlines, and prioritizes high/normal/low. A chat command creates an **awaiting input** draft, not an executable command. The deterministic router works without AI; optional local Ollama can classify a command into a known draft type only. It cannot select coordinates, read files, or execute shell commands. The registry accepts only validated typed parameters and fixed tool IDs. n8n can drive the queue using the included workflow; an embedded scheduler is the default offline fallback. Task states, progress logs, recurring reminders, manual to-dos, and notices persist locally. Interrupted running jobs are marked failed, not silently replayed. Retry requires explicit reconfirmation for technical, career and preparation jobs. The Career Agent keeps its profile, source evidence, application stages and reminders in the same private workspace. See [Career Agent](CAREER.md) for its data contract and live and synthetic phone-ready desks, recurring public-board search and manual Facebook notice intake. See [Application Preparation](APPLICATION.md) for independent, verified CV/letter packages and a versioned approval gate; no application is sent.

## Optional operations panel

[OliveTin pilot](OLIVETIN.md): an isolated Windows-only local health panel, with optional authenticated wake of the existing personal queue. The original Agent Desk remains the primary interface. Not part of the default installer.

## Windows setup — not yet deployed on the Lenovo

1. Download the [feature branch ZIP](https://github.com/geeameal/n8n-automation-portfolio/archive/refs/heads/feature/personal-ai-agents.zip), right-click **Extract All**.
2. Install [QGIS](https://qgis.org/download/) if it isn't already installed. The tested runtime is QGIS 3.40.6 on Linux; prefer a supported QGIS LTR on Windows and verify PyQGIS import during setup. No bundled QGIS or paid API. Python is QGIS's own environment.
3. Double-click **Install-Agents.cmd** (agent-only, no admin required). Or double-click the existing **Install.cmd** for normal native n8n installation, then opt into the separate agent setup. Choose one detected QGIS Python batch launcher, or supply the full path. The installer runs an actual PyQGIS import probe. Use normal local ASCII paths without CMD metacharacters in this preview.
4. Choose `personal` or `office`. For first use, press Enter at the authorized-folder prompt to use only the synthetic input folder. Add authorized, separate folders for future projects; choose N for n8n scheduling until configured. An existing workspace's settings are never replaced.
5. Open the dashboard automatically at http://127.0.0.1:8787 (personal) or http://127.0.0.1:8788 (office). Paste the generated private login key shown on the setup console. Do not share it.
6. For later use double-click **Manage.cmd**, then choose A, or open `%LOCALAPPDATA%\PersonalAgentDesk\Manage-Agents.cmd`. Start, stop, restart, status, logs, open dashboard, show key, cold backup, update, or authorize startup at Windows sign-in. Choose the workspace every time.

Existing n8n (port 5678) and Docker instructions remain unchanged. The current n8n native auto-boot option is separate from Agent Desk: the optional **Agent Desk** scheduled task uses your current Windows user and starts **at sign-in**, never before sign-in; no Windows password is stored. No task or port is added automatically without consent. The actual Windows startup, QGIS worker, browser rendering, and remote connection must be validated on the Lenovo. If QGIS is stopped or unavailable, the selector fails clearly.

### State, updates and backups

```text
%LOCALAPPDATA%\PersonalAgentDesk\
  versions\<code-hash>\                 immutable code snapshots
  runtime.json                         selected runtime + QGIS launcher
  workspaces\personal\                 personal settings, access key, data
  workspaces\office\                   office settings, different key and port
  backups\                             optional cold private copies
```

Each workspace has settings.json, access.json, tasks.sqlite3, jobs, synthetic-inputs, outputs and optional notifications.json. Files never go into the repository. In a fresh setup, overlapping personal/office catalog roots and workspace state folders are rejected. Do not put office/unapproved data in the personal catalog; workspace isolation is organizational and application-level, not protection from someone logged in as the same Windows user. Use separate Windows accounts if stronger OS-level isolation is needed.

Stop both dashboards and wait for active jobs to finish before updates. Download the reviewed branch ZIP, extract, rerun Install-Agents.cmd; the installer stages a content-hashed version, retains previous runtimes, updates launchers and keeps DB/settings/keys/generated files. There is no automatic download/upgrade or destructive migration in this preview. Backup from the manager only while stopped; private backups include secrets and outputs, not externally referenced catalog datasets. For recovery or rollback stop both dashboards, save current copies, and use the appropriate previous runtime/backup with human review. Do not mix production databases between versions. Existing native n8n backup/restore and updater are unaffected. No agent restore automation is claimed.

## First demo (no Ollama or n8n required)

1. Sign into the local dashboard. Under **Dataset catalog**, click **Scan approved folders** (or Refresh catalog). Wait for the scan to complete.
2. Type **Generate the technical description and map layout for Synthetic FMR** in the command field. You should see an awaiting-input task and the technical form.
3. Choose **Fill synthetic demo**, review the formation, centerline, tie point, project CRS, starting corner and prepared-by fields, and check the input confirmation. Select A4 or A3, submit.
4. Watch the status and **Progress log**. Download the completed outputs, especially `project-bundle.zip`. Unzip it locally and open the QGZ in QGIS to edit the layouts and layers.
5. Test a reminder via the direct form with a future time, then test a recurring reminder. Review notices and logs.

The synthetic rectangle is exactly 100 m × 10 m, road length 100 m, and distance from control to Point 1 sqrt(200) = 14.1421356237 m. Grid tie bearing N 45° E, area 1,000 m², perimeter 220 m, effective width 10 m, coordinate closure 0 m. EPSG:32651 is used **only for this test**, not chosen automatically for real projects. The synthetic point is not a surveyed BLLM.

## Technical tool contract

- Inputs: one valid simple 2D polygon exterior (no holes or multipart), one valid single 2D centerline, one confirmed point dataset or manual verified X/Y and its source CRS, confirmed control reference, project name/location/prepared by, appropriate projected metre CRS (EPSG or ESRI authority), starting exterior vertex index (one-based), A4/A3 landscape, detail/context map extent preference and output folder slug. Export individual features from multi-feature files in QGIS if necessary. No silent geometry repair, simplification or coordinate guessing.
- Catalog: recursively indexes at most 500 supported local files (`.geojson`, `.json`, `.shp`, vector `.gpkg`, local `.tif/.tiff`); shows geometry, feature count, source CRS and extent in source units. Select specific IDs, not fuzzy matches. Read-only scan, no internet imagery. Save and close edits before scanning; changed inputs are rejected at execution and after generation. Fingerprints use SHA256 for files up to 64 MiB, size/mtime for larger files; not a forensic audit trail. Source data and authorized local imagery remain in their original folders.
- CRS: validates source CRS, projected metric target and area of use where available, disables ballpark/fallback transforms, checks valid transformed geometry, preserves vertex count/order and rotates the ring from the confirmed starting corner. No nationwide default. Confirm control, datum and QGIS datum-grid availability independently. Coordinate-derived grid bearings (not geodetic or true bearings) are calculated clockwise from grid north, quadrant DMS for display. No automatic survey-grade datum/convergence or ground-distance corrections; no geodetic bearings are generated.
- Calculations: translated shoelace area, Euclidean distances, fsum closure, perimeter and centerline length; QGIS independently checks area and lengths. Effective width = footprint area / centerline length, not an observed cross-section width. Final boundary segment explicitly closes to Point 1. Zero or duplicate boundary vertices are rejected. Closure here is geometric/numerical, not proof of an independently observed closed survey traverse. Warnings (e.g. unusual width, distant control, road outside polygon) require review.
- Outputs are generated into a unique job directory beneath the workspace (never overwrite). CSV includes full numeric precision with display-only DMS rounding; PDF rounds for reading. All corners are numbered in data/tables; dense map labels may be suppressed by QGIS collision avoidance—review the editable sheet layouts, scale and labels. Tables paginate at 24 rows A4 or 40 A3 plus tie row; 592 corners produce 25 A4 or 15 A3 sheets, not exactly the five custom sheets in the prior reference. Map sheets have detail and route overview, grid north, grid, scale, legend, CRS, control, prepared-by and separate blank licensed GE verification. No claim of licensed verification.
- Files: technical-description.csv, technical-description.pdf, map-sheets.pdf, technical-description.qgz, layers.gpkg, validation.json, project-bundle.zip. The QGZ references the bundled GPKG using relative paths. If authorized imagery was selected, QGZ also references that original local raster (not copied into the ZIP). No imagery basemap is fetched or included by default.
- Failure: validation error or incomplete outputs marks failed and leaves local diagnostic files; only completed-job approved files are downloadable. Review task logs and retry; old job folders remain.

## n8n coordination (optional, native host)

1. In n8n localhost, create a workflow and import [scheduler.json](n8n/scheduler.json).
2. Create an **HTTP Header Auth** credential: Name = Authorization; Value = Bearer followed by a space and the workspace integration_token from the private access.json file. Never commit the token; keep it separate from the login key.
3. The workflow posts an empty JSON object to http://127.0.0.1:8787/api/tick. For office, clone the workflow and set port 8788 and its distinct credential. Execute manual test; inspect accepted response, publish/activate schedule (every minute). The endpoint is limited to waking approved queued work; no remote command parameter. No dashboard data accessible via integration token.
4. For an existing workspace, stop Agent Desk, edit that workspace's local settings.json and set external_scheduler to true; restart. The other setup path is to choose Y at new install. If n8n is unavailable, set it false and restart to use the embedded scheduler. Native n8n and Agent Desk can share loopback; a Dockerized n8n container cannot reach Windows host loopback directly without additional approved networking (not implemented).
5. n8n workflow import and live firing must be tested on the laptop; endpoint authentication was tested here. See [n8n Schedule Trigger docs](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.scheduletrigger/).

## Private remote access and notifications

Loopback only by default; generated login key required, cookie HttpOnly / SameSite=Strict, CSRF protection, host allowlist and login throttling. Local HTTP is only for loopback. Do not expose ports to LAN/Internet directly, enable port forwarding, or use Tailscale Funnel. As a local single-user prototype, this is not a hardened multi-tenant platform.

When physically testing the laptop, authorize Tailscale Serve HTTPS for your personal tailnet; review ACL/grants and permit only your intended devices. Stop Agent Desk, set `allowed_tailnet_host` in the local settings.json to the exact HTTPS host including non-default port, e.g. `my-laptop.example.ts.net:8444`. Restart Agent Desk. On the host, after confirming policy and HTTPS certificates, example:

```powershell
tailscale serve --bg --https=8444 http://127.0.0.1:8787
tailscale serve status
```

Use the exact private HTTPS URL Tailscale prints on your phone/tablet signed into your authorized tailnet. Check dashboard login and output downloads over mobile data. Use a distinct port (e.g. 8445) for office only if remote office access is explicitly authorized. Never enable public Funnel. Disable this route when unnecessary with `tailscale serve --https=8444 off`. See [official Serve CLI](https://tailscale.com/docs/reference/tailscale-cli/serve). Live proxy host/cookie handling not yet tested.

Ollama is disabled by default. To opt in, set `ollama_model` in the local settings.json to an already-installed local model, restart. Only command title is sent to localhost:11434 for categorization; forms always work offline. Avoid confidential text in commands if using models; leave disabled for office unless explicitly authorized. Timeout falls back to deterministic classification.

Notifications off by default. To enable, save a local-only notifications.json (use real values only in the private workspace, never in repo or screenshots):
```json
{
  "telegram": {"enabled": false, "bot_token": "YOUR_PRIVATE_TOKEN", "chat_id": "YOUR_AUTHORIZED_CHAT_ID"},
  "email": {"enabled": false, "host": "smtp.example.invalid", "port": 465, "username": "YOUR_USER", "password": "YOUR_PRIVATE_APP_PASSWORD", "from": "sender@example.invalid", "to": "recipient@example.invalid"}
}
```
Explicitly enable only the chosen channel after verifying recipient and provider. SMTP SSL and Telegram HTTPS send generic task ID/status, not maps, locations, private filenames or title. Notification failure is logged without exposing secrets; it does not turn a successfully generated report into a failed job. Live messages have not been sent in testing.

## Tests and acceptance

From the agents directory:
```sh
python -m unittest discover -s tests -v
node --check personal_agents/web/app.js
```
Run with an actual installed QGIS Python (Linux example):
```sh
QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest discover -s tests -v
```

CI checks core geometry, queue and registry, JS syntax, and parses Windows PowerShell without making deployment changes. PyQGIS-specific tests skip if unavailable. Local development verified actual QGIS 3.40.6, offscreen Linux: authenticated HTTP, CSRF, scan, confirmed command draft, real subprocess, valid PDF/QGZ/GPKG/CSV and download, invalid CRS failure, hole/outside-folder rejection, independent rectangle and quadrant math, 592-vertex arithmetic, and multipage exports. Do not confuse Linux QGIS tests or Windows parser checks with live deployment.

Laptop acceptance before any merge/release:
- [ ] Extract ZIP, double-click Installer, verify QGIS launcher and correct workspace port; no n8n data changed.
- [ ] Scan synthetic catalog and create first report; unzip/open QGZ in Windows QGIS, check both print layouts and all corner labels, confirm grid not geodetic.
- [ ] Test missing/ambiguous data, bad CRS, missing/changed source, unauthorized folder, and manual tie point.
- [ ] Test reminder scheduling, n8n import/activation/manual tick, interrupted job recovery and clean stop/start.
- [ ] Verify local-only binding, authentication and separate office/personal credentials; no cross-workspace dataset overlap.
- [ ] Confirm opt-in sign-in task, reboot recovery, backup and versioned reinstall; test full machine reboot and remote access separately.
- [ ] Check phone/tablet over mobile data using Tailscale Serve; no Funnel/public access. Configure and test optional notifications only upon approval.
- [ ] Use licensed Geodetic Engineer review before any real-world survey output. No actual employer records in tests.

The prior San Roque FMR script/data were not supplied to this branch; the implementation is based on the described workflow and a synthetic geometry. It is not a pixel-matched recreation of the original five sheets. Future tools can add an explicit registry entry, schema, approved worker and test suite, without expanding the current scope.
