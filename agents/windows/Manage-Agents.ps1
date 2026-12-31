. "$PSScriptRoot\Common.ps1"
try {
    $cfg = Get-DeskConfig
    $name = Read-Host 'Workspace: personal or office [personal]'
    if (-not $name) {$name='personal'}
    if ($name -notin @('personal','office')) {throw 'Choose personal or office.'}
    $root = Get-Workspace $name
    if (-not (Test-Path -LiteralPath (Join-Path $root 'settings.json'))) {throw 'Workspace not installed. Run Install-Agents.cmd.'}
    do {
        Write-Host "`nPersonal Agent Desk ($name) - runtime $($cfg.version)"
        Write-Host '1 Start  2 Stop  3 Restart  4 Status  5 Logs  6 Open dashboard  7 Show login key'
        Write-Host '8 Cold backup  9 Updates  A Enable sign-in startup  B Disable sign-in startup  Q Exit'
        $key = Read-Host 'Select'
        try {
            switch ($key) {
                '1' {Start-Agent $root}
                '2' {Stop-Agent $root}
                '3' {Stop-Agent $root; if (-not (Test-WorkspaceStopped $root $cfg)) {throw 'Wait for shutdown.'}; Start-Agent $root}
                '4' {Write-Host "Responding: $(Test-Agent $root) | $(Get-Endpoint $root) | $root"}
                '5' {if (Test-Path -LiteralPath (Join-Path $root 'server.log')) {Get-Content -LiteralPath (Join-Path $root 'server.log') -Tail 60}}
                '6' {Start-Process (Get-Endpoint $root)}
                '7' {Show-Access $root}
                '8' {
                    if (-not (Test-WorkspaceStopped $root $cfg)) {throw 'Stop dashboard before backup.'}
                    if ((Read-Host 'Backup contains private inputs, outputs and access keys. Copy only to private local backups? [y/N]') -ne 'y') {break}
                    $dest = Join-Path $Desk "backups\$name-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
                    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
                    Copy-Item -LiteralPath $root -Destination $dest -Recurse
                    Write-Host "Private backup: $dest (external catalog folders are not copied)."
                }
                '9' {Write-Host 'Stop both workspaces; download the reviewed new source ZIP; extract and rerun Install-Agents.cmd. Older versions and workspaces are preserved.'; Start-Process 'https://github.com/geeameal/n8n-automation-portfolio/tree/feature/personal-ai-agents'}
                'A' {
                    if ((Read-Host 'Authorize startup as your current user at Windows sign-in? No password saved [y/N]') -ne 'y') {break}
                    $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
                    $run = Join-Path $root 'Run-Agent.cmd'
                    $action = New-ScheduledTaskAction -Execute $env:ComSpec -Argument ('/d /c ""'+$run+'""')
                    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
                    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
                    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
                    Register-ScheduledTask -TaskName "PersonalAgentDesk-$name" -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
                    Write-Host 'Startup registered for this Windows user at sign-in, not before sign-in.'
                }
                'B' {Unregister-ScheduledTask -TaskName "PersonalAgentDesk-$name" -Confirm:$false -ErrorAction SilentlyContinue}
                'Q' {}
                default {Write-Host 'Unknown choice.'}
            }
        } catch {Write-Host $_.Exception.Message -ForegroundColor Red}
    } while ($key -ne 'Q')
} catch {Write-Host $_.Exception.Message -ForegroundColor Red; exit 1}
