# Optional OliveTin pilot (Windows x64)

**Decision:** retain Personal Agent Desk as the sole primary UI and validated tool registry. OliveTin is an optional local operations panel, not a second coordinator, not a replacement for QGIS or the existing forms. This avoids rebuilding the dashboard or widening the authenticated Agent Desk API.

## Start
1. Extract this branch ZIP and open `agents/windows/Start-OliveTinPilot.cmd` as a **normal Windows user**. No admin, Docker, scheduled task or automatic startup.
2. It downloads the official OliveTin 3000.24.3 x64 ZIP (SHA256 pinned to the [release asset](https://github.com/OliveTin/OliveTin/releases/tag/3000.24.3)), checks the cached archive every launch, extracts to a fresh isolated run directory and syntax-checks the generated config.
3. Open http://127.0.0.1:1337. Click **Check personal automation services** to check personal Agent Desk (8787), n8n (5678) and Ollama (11434), without invoking AI or revealing task data.
4. Ctrl+C in the terminal closes the panel; if the terminal was interrupted, a stale run directory may remain. It has no workspace database. Do not delete the main Agent Desk folder.

The initial panel is read-only and loopback-only. It does not expose office services, arbitrary script parameters or task data. A health response indicates availability, not correctness or completion. Do not publish any OliveTin port to the LAN, Internet, Tailscale Funnel, or even Tailscale Serve during this preview. Continue using the existing private Agent Desk / Tailscale setup for your phone.

## Optional authenticated wake action
Only if you actually want a separate wake button for the already-approved personal queue, configure a unique OliveTin owner password (different from Agent Desk). With the read-only panel running, open another **local** Windows PowerShell and paste:

```powershell
$secure = Read-Host 'New OliveTin owner password' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $result = Invoke-RestMethod -Uri 'http://127.0.0.1:1337/api/PasswordHash' -Method Post -ContentType 'application/json' -Body (@{password=$plain} | ConvertTo-Json) -TimeoutSec 10 -MaximumRedirection 0
    $match = [regex]::Match(($result | ConvertTo-Json -Compress -Depth 6),'\$argon2id\$v=19\$m=\d+,t=\d+,p=\d+\$[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+')
    if (-not $match.Success) { throw 'Hash not found; consult official OliveTin local-users docs.' }
    $file = Join-Path $env:LOCALAPPDATA 'PersonalAgentDesk\OliveTinPilot\password-hash.txt'
    [IO.File]::WriteAllText($file,$match.Value)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    Remove-Variable plain,secure -ErrorAction SilentlyContinue
}
```

Stop and restart the pilot. Log in as `owner` at http://127.0.0.1:1337/login. Before using real work, verify logged-out users cannot see or execute the wake action. If login/permissions do not work, stop the pilot immediately. Delete only `password-hash.txt` to return to the read-only preview on next start.

**Wake approved personal queue** uses the existing personal workspace's local scheduler token from access.json, directly against the fixed loopback `/api/tick` endpoint. The token is never placed into the OliveTin YAML, command arguments or output. The button cannot submit tasks, alter parameters, access office task data, or bypass input confirmation. It only asks the existing coordinator to process eligible work; acceptance is not task completion. Continue creating, confirming and reviewing all jobs in Agent Desk.

## Acceptance before further integration
- Verify all four OliveTin listeners (1337–1340) are loopback-only with `Get-NetTCPConnection -State Listen`.
- In read-only mode verify the only action is health, then stop Agent Desk and confirm the health action reports failure; restart through the original manager.
- For optional authenticated mode test logged-out execution denial, wrong password, correct login, then wake an already-approved synthetic job and inspect the existing dashboard.
- Stop the pilot; confirm Agent Desk and n8n remain running independently.
- Keep pilot logs and password-hash.txt private. No live credentials, datasets, files or logs belong in Git.

This is additive; rerunning the original Agent Desk installer is not required. Use the current reviewed branch ZIP for future pilot code changes; update the pinned OliveTin release and digest together only after reviewing upstream release notes and revalidating. The pilot writes only to its own per-user folder. Windows deployment, release binary configuration, GUI, auth and scheduler integration remain untested on the laptop; no automatic updates or remote access are enabled.

Upstream: [OliveTin](https://github.com/OliveTin/OliveTin), [Windows install](https://docs.olivetin.app/install/windows.html), [configuration](https://docs.olivetin.app/config.html), [local users](https://docs.olivetin.app/security/local.html), [exec vs shell](https://docs.olivetin.app/action_execution/shellvsexec.html). OliveTin retains its own license.
