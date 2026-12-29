# Local n8n Community Edition setup

No paid n8n Cloud or AI API is required for the synthetic demo. Use only authorized devices and data.

## Option A: one-click native Windows installer (recommended for the test laptop)

### Before installation

- Windows 11 x64, administrative permission, internet access, and at least 8 GiB free on the Windows drive. The Lenovo IdeaPad 3 (i7-1255U, 16 GB RAM, approximately 79 GB free) is a reasonable target; actual resource/download usage and compatibility are unmeasured. No Docker/WSL, GPU or Ollama is required.
- Use an office-owned or managed laptop **only with the organization's authorization**. Keep it physically secure, connected to power, and configured by authorized IT staff for the necessary uptime. The installer does not change power settings, firewall rules, sign-in settings, or remote desktop policies.
- Do not run on a metered phone hotspot unless you are willing to download Node and many npm dependencies. The installer will not automatically download any AI model.
- Native n8n 2.50.20 is pinned against the official npm registry's version, Node engine requirement and SHA-512 package integrity. Node.js 24.24.0 LTS x64 ZIP is downloaded from nodejs.org and checked against its pinned published SHA-256. npm validates downloaded dependency integrity and writes a package-lock. These are supply-chain checks, **not** a security audit or an end-to-end compatibility test. npm lifecycle scripts may execute during the administrator-approved dependency installation.
- Existing user/global Node or n8n installations are not modified. The installer deliberately uses an isolated private runtime so Local Service has a known, accessible dependency path independent of the Windows user's PATH. No duplicate download if the verified private Node/package is already present. A port conflict is refused, not killed.

### Install and use

1. Download the repository as a ZIP, extract all files into a normal folder, and double-click **Install.cmd**.
2. Approve UAC. PowerShell's execution policy override applies only to the launched process; the installer does not change the machine's policy. Review the console for prerequisites/downloads.
3. Opt in to the boot task only when appropriate (Y). Default is no boot trigger. After the first install, change it through Manager option 9.
4. The installer starts the scheduled task and checks /healthz and the exact loopback listener. Success opens http://localhost:5678. Create the owner account and keep the password private. If you see a setup error, use Manage.cmd → Logs, or rerun Install.cmd after resolving it.
5. Double-click **Manage.cmd** for daily operation. You may keep the extracted folder or use the installed manager at `%ProgramFiles%\n8nPortfolio\Manage.cmd`. Management requires administrative authorization. A second concurrent management session is refused.
6. Choose **D** to copy the synthetic JSON to Documents and print import instructions. In n8n create a workflow, import via its editor menu, run it, and verify the last node. If an alternate administrator account was used for UAC, use the original extracted `project-01-kobo-monitoring/workflow.json` instead.

### Persistent files and permissions

The installer uses `%ProgramFiles%\n8nPortfolio`, not the extracted ZIP. Its top-level and runtime directories are readable/executable by Local Service but writable only by Administrators and SYSTEM; the data and logs directories grant Local Service Modify. Regular users can list the installation root and read the two bootstrap manager files, not the protected service scripts or data. Backup directories are admin-only. This deliberately keeps writable workflow data separate from executables and the task action.

| Location | Purpose |
|---|---|
| node/ | Private Node.js runtime |
| packages/ | Exact installed n8n versions; older versions retained for rollback |
| runtime/ | Installed launcher, manager and public synthetic demo |
| data/.n8n/ | SQLite database, n8n configuration (including generated credential encryption key), workflow data |
| logs/ | stdout/stderr and launcher failures; current and previous logs |
| backups/ | Cold private snapshots with version metadata |
| active.json | Selected exact native n8n version |
| stop.request | Fail-closed marker during shutdown and cold operations; cleared by Start or completed Stop/backup |

Never publish the data, logs, backups, credential key or any actual employer records. Protect the Windows administrative account, use BitLocker/device encryption if available and backed-up recovery keys, and store separate encrypted off-device backups when actually operating the server. The manager creates local backups only; they are not encrypted by the installer and do not protect against loss of the laptop. The default n8n execution-retention settings are seven days / 1,000 executions. Monitor disk space; logs/backups and retained packages are not automatically deleted.

### Manage services

| Menu | Behavior |
|---|---|
| Start / Stop / Restart | Starts the installed task or requests normal n8n shutdown through a marker. Check no workflows are running before stopping. If the process will not exit, it refuses a cold copy rather than force-killing it. |
| Status / Logs | Shows task, listener, health and versions; prints recent log lines. Keep logs private. |
| Backup | Stops the managed process, copies the entire data directory including SQLite WAL files/configuration, writes version metadata, then resumes if previously running. |
| Restore | Selects a completed local backup, asks for explicit RESTORE confirmation, creates a safety backup first, restores its associated installed n8n version, and retains the prior data privately. Review disk use. |
| Updates | Queries official npm latest 2.x, checks exact engine/integrity, requests confirmation before installing newer versions, stages package separately, cold-backs up live data, switches version and health-checks. Attempts cold rollback on failure. Never automatically jumps to 3.x or changes the Node major. |
| Automatic startup | Re-registers the same task with or without an AtStartup trigger after stopping. Local Service has no stored Windows password. |

Backup/restore and migrations require real-device testing. A backup cannot be taken when the managed node is still running or port 5678 is occupied; stop fail-closed and investigate. If an interruption leaves a stop marker or inconsistent version, inspect the logs and selected version before using Start or restoring. If recovery fails, do not delete data folders. A future newer Node runtime pin requires an explicit migration plan; the installer refuses to overwrite a mismatched private Node runtime.

### Secure remote access (Tailscale and Chrome Remote Desktop)

Default n8n listens only on IPv4 loopback (127.0.0.1:5678), including when the laptop is connected to Tailscale. There is **no public firewall or router port opening**. The initial owner account is created on the laptop before any remote proxy.

- Easiest and recommended initially: use the already tested Chrome Remote Desktop session to open **http://localhost:5678** inside the laptop. Tailscale does not make a loopback-only endpoint reachable directly at the laptop's tailnet IP.
- For direct access from your phone's browser, an administrator may **optionally** configure Tailscale Serve HTTPS after owner setup and after reviewing the tailnet's access policy (restrict access to authorized users/devices, enable device approval as appropriate). This is separate from one-click installation. Do not use Funnel or port forwarding. Do not share a tailnet with untrusted users. Tailnet HTTPS cert issuance may require MagicDNS and HTTPS certificates. Use a spare port and inspect existing Serve routes first (e.g., if LocalAI-Server also uses Serve).
- Advanced Tailscale commands, only on the authorized server and only after verifying the port is unused in Serve:

```powershell
tailscale serve status
tailscale serve --bg --https=8443 http://127.0.0.1:5678
tailscale serve status
# To disable only this HTTPS port when finished:
tailscale serve --https=8443 off
```

Use the exact HTTPS tailnet URL printed by Serve, with n8n's own authentication still required. No Funnel. The beta native setup has not yet been tested with a reverse proxy. For private editor/webhook URL generation or WebSocket issues, verify n8n's proxy settings (N8N_EDITOR_BASE_URL, WEBHOOK_URL, N8N_PROXY_HOPS) for the specific tailnet URL before enabling integrations; the installer intentionally does not guess them. Do not expose webhooks publicly. If proxy access fails, disable that Serve route and use Chrome Remote Desktop instead.

- Reboot recovery is not yet verified. Enable boot startup only with explicit permission, reboot once while physically present, do not sign into Windows, and test remote connectivity separately. Chrome Remote Desktop/Tailscale startup, network reachability and power/sleep behavior are separate from n8n startup. See [validation checklist](windows/VALIDATION.md).

Official references: [n8n npm installation](https://docs.n8n.io/hosting/installation/npm/), [n8n official npm metadata](https://registry.npmjs.org/n8n/latest), [Node.js 24.24.0 release and SHA256](https://nodejs.org/en/blog/release/v24.24.0), [Windows task logon types](https://learn.microsoft.com/en-us/windows/win32/taskschd/principal-logontype), [n8n deployment variables](https://docs.n8n.io/hosting/configuration/environment-variables/deployment/), [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve).

## Option B: Docker Compose for future servers

Use Docker Desktop on Windows 11, with WSL 2 enabled. Install from [Docker](https://docs.docker.com/desktop/setup/install/windows-install/) and start Docker Desktop. On a Linux server use Docker Engine with the Compose plugin instead.

Download the repo as a ZIP from GitHub and extract it, or run the following in PowerShell if Git is installed:

```powershell
git clone https://github.com/geeameal/n8n-automation-portfolio.git
cd n8n-automation-portfolio
docker version
docker compose version
docker compose up -d
docker compose logs --tail=50 n8n
Start-Process "http://localhost:5678"
```

Run the Docker commands from the extracted repository folder if using ZIP. The Compose file pins n8n 3.7.6 (stable in the official Docker docs when authored); confirm the image pulls and workflow runs. The owner account is created on the first visit. Do not store the password in this repository. Import Project 01 workflow.json, run it, and confirm the expected results.

Stop the container when finished:

```powershell
docker compose stop
```

Resume:

```powershell
docker compose up -d
```

The named volume persists database/settings between starts. Do not run `docker compose down -v` unless deliberately deleting your n8n data. Back up the data volume securely before future upgrades or migrations.

Check the running version:

```powershell
docker compose exec n8n n8n --version
```

## Future Raspberry Pi 4 deployment

Use a 64-bit Raspberry Pi OS or another supported 64-bit Linux distribution. Verify ARM64 image availability and resource usage, then consider running the same Compose configuration. With 2 GB RAM, start with small scheduled, serial workflows; avoid running a large Ollama model or QGIS on the Pi simultaneously. Keep a persistent SSD or reliable backup, limit execution retention, and monitor memory. The laptop can remain the separate GIS/AI worker. This hardware has not yet been tested for this project.

For access beyond localhost or always-on services, set up authentication, TLS, firewall restrictions, backups and update management first. Do not publish port 5678 directly to the internet.
