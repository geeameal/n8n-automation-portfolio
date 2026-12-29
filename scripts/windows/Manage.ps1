$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
if (-not (Test-Administrator)) {
    try { exit (Invoke-Elevated $PSCommandPath) } catch { Write-Host "Administrator approval is required: $_"; exit 1 }
}
$lock = $null
try {
    $lock = Enter-ManagerLock
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    do {
        Write-Host ''
        Write-Host '=== n8n Automation Portfolio ===' -ForegroundColor Cyan
        Write-Host '1 Start       2 Stop       3 Restart'
        Write-Host '4 Status      5 Logs       6 Backup'
        Write-Host '7 Restore     8 Updates    9 Automatic startup'
        Write-Host 'D Import/run demo instructions    O Open n8n    Q Quit'
        $choice = (Read-Host 'Choose').Trim().ToUpperInvariant()
        try {
            switch ($choice) {
                '1' { Start-N8n }
                '2' { if ((Read-Host 'Stop after checking that no workflow is running? [y/N]') -ieq 'y') { Stop-N8n; Release-StopMarker } }
                '3' { if ((Read-Host 'Restart after checking that no workflow is running? [y/N]') -ieq 'y') { Stop-N8n; Start-N8n } }
                '4' {
                    $task = Get-Task
                    Write-Host "Version: $(Get-ActiveVersion); Node: $(& $Node --version)"
                    Write-Host "Task: $($task.State); Boot startup: $(Test-AutoStart); Health: $(Test-Healthy)"
                    Write-Host "URL: $Url; Data: $Data"
                    Get-PortListeners | Format-Table LocalAddress,LocalPort,OwningProcess
                    if ($task) { Get-ScheduledTaskInfo -TaskName $TaskName | Format-List LastRunTime,LastTaskResult,NextRunTime }
                }
                '5' {
                    foreach ($file in @('launcher-error.log','stderr.log','stdout.log')) {
                        $p = Join-Path $Logs $file
                        if (Test-Path -LiteralPath $p) { Write-Host "--- $file (last 40 lines) ---"; Get-Content -LiteralPath $p -Tail 40 }
                    }
                    Write-Host "Logs may contain sensitive data. Keep them private. Location: $Logs"
                }
                '6' {
                    if ((Read-Host 'Backup pauses n8n; finish any running jobs first. Continue? [y/N]') -ieq 'y') {
                        $was = Test-Running
                        Stop-N8n
                        try { $null = New-Backup } finally { if ($was) { Start-N8n } else { Release-StopMarker } }
                    }
                }
                '7' {
                    $list = @(Get-Backups)
                    if ($list.Count -eq 0) { Write-Host 'No completed backup found.'; break }
                    for ($i=0;$i -lt $list.Count;$i++) { Write-Host "$($i+1). $($list[$i].Name)" }
                    $n=0
                    if (-not [int]::TryParse((Read-Host 'Backup number (0 cancels)'),[ref]$n) -or $n -lt 1 -or $n -gt $list.Count) { break }
                    if ((Read-Host 'Restore replaces current live data after saving a safety backup. Type RESTORE to continue') -cne 'RESTORE') { break }
                    $was = Test-Running
                    Stop-N8n
                    $null = New-Backup
                    Restore-Backup $list[$n-1].FullName
                    if ($was) { Start-N8n } else { Release-StopMarker }
                }
                '8' { Update-N8n }
                '9' {
                    $enabled = Test-AutoStart
                    Write-Host "Automatic boot startup currently: $enabled"
                    if ((Read-Host 'Change boot setting (brief stop required)? [y/N]') -ieq 'y') {
                        $was = Test-Running
                        Stop-N8n
                        Register-N8nTask (-not $enabled)
                        if ($was) { Start-N8n } else { Release-StopMarker }
                        Write-Host "Automatic boot startup: $(Test-AutoStart)"
                    }
                }
                'D' {
                    Start-N8n
                    $demo = Join-Path $Runtime 'enterprise-monitoring-demo.json'
                    # Copy only the public synthetic workflow to a location that
                    # the interactive user can select in the browser.
                    $dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) ('n8n-enterprise-demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.json')
                    Copy-Item -LiteralPath $demo -Destination $dest
                    Write-Host "Demo JSON copied to: $dest"
                    Write-Host 'Create/sign in to owner account > New workflow > menu (...) > Import from file/Import JSON > choose that file > Execute workflow.'
                    Write-Host 'Expected: 9 received, 5 accepted, 4 rejected, 62.5% coverage; sales PHP 526,000; net PHP 78,000.'
                    Start-Process explorer.exe $Url
                }
                'O' { Start-Process explorer.exe $Url }
                'Q' { }
                default { Write-Host 'Choose an option shown in the menu.' }
            }
        } catch { Write-Host "Operation not completed: $_" -ForegroundColor Red }
    } while ($choice -ne 'Q')
} catch {
    Write-Host "Manager error: $_" -ForegroundColor Red
    Read-Host 'Press Enter to close' | Out-Null
    exit 1
} finally { if ($lock) { $lock.ReleaseMutex(); $lock.Dispose() } }
