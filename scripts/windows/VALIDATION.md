# Windows deployment acceptance checklist

**Status: NOT VERIFIED on the Lenovo IdeaPad 3.** Automated tests run the workflow JavaScript and simulate the launcher; PowerShell parser checks do not install n8n or exercise Windows Task Scheduler. Do not claim successful Windows deployment until these checks have been observed. Use only synthetic data.

| Check | Expected result | Lenovo result |
|---|---|---|
| ZIP extracted, Install.cmd double-clicked | UAC and readable prerequisite/version/download progress; no manual terminal commands | Pending |
| First install | Node 24.24.0, n8n 2.50.20, health endpoint, loopback-only 127.0.0.1 listener | Pending |
| Owner account | Account creation succeeds; logout/login works | Pending |
| Demo import and execute | Input 9; accepted 5; rejected 4; coverage 62.5%; sales 526,000; net 78,000 | Pending |
| Stop and Start | No managed Node/listener while stopped; same owner and saved workflow after restart | Pending |
| Rerun Installer | No duplicate n8n data or task; existing version and owner remain | Pending |
| Backup | Completed cold snapshot containing config/key and SQLite database | Pending |
| Restore | Use a synthetic workflow rename or dummy credential; restore earlier backup, confirm prior state and key remain usable | Pending |
| Updates | Registry check works; no upgrades if already latest. Test real migration/rollback only with separate synthetic instance and known compatible newer 2.x release | Pending |
| Automatic startup toggled off | Manual startup works, no automatic boot trigger | Pending |
| Automatic startup toggled on | Task runs as limited Local Service without stored Windows password | Pending |
| Reboot **before user sign-in** | While physically present, reboot; verify n8n availability without signing into Windows, using existing authorized private remote session or a preconfigured restricted Tailscale Serve route | Pending |
| Remote mobile-data test | Tailscale/CRD reachable, own n8n owner login required, no Funnel/public port forward | Pending |
| Resource usage | Record before/after disk free, idle/run RAM, actual download size and startup time | Pending |

Perform backups/restore only with synthetic data until these tests pass. Never intentionally break an employer-owned device. If graceful shutdown times out, do not force a backup; inspect logs and use a controlled maintenance/reboot window. If a private demo works but a real account/API is not yet authorized, do not connect it.
