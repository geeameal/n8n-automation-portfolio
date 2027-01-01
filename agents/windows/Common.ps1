$ErrorActionPreference = 'Stop'
$Desk = Join-Path $env:LOCALAPPDATA 'PersonalAgentDesk'
$Pointer = Join-Path $Desk 'runtime.json'
function Assert-LocalPath([string]$Path) {
    if ($Path -match '[^ -~]' -or $Path -match '[%!"^&|<>\r\n]' -or $Path -notmatch '^[A-Za-z]:\\') {
        throw "Use a local absolute Windows path without CMD metacharacters: $Path"
    }
}
function Get-DeskConfig {
    if (-not (Test-Path -LiteralPath $Pointer)) { throw 'Run Install-Agents.cmd first.' }
    Get-Content -LiteralPath $Pointer -Raw | ConvertFrom-Json
}
function Get-Workspace([string]$Name) { Join-Path $Desk "workspaces\$Name" }
function Get-Settings([string]$Root) {
    Get-Content -LiteralPath (Join-Path $Root 'settings.json') -Raw | ConvertFrom-Json
}
function Get-Endpoint([string]$Root) {
    $s = Get-Settings $Root
    "http://127.0.0.1:$($s.port)"
}
function Test-Agent([string]$Root) {
    try {
        $r = Invoke-RestMethod -Uri "$(Get-Endpoint $Root)/api/session" -TimeoutSec 2
        return ($r.workspace -eq (Get-Settings $Root).workspace)
    } catch { return $false }
}
function Test-WorkspaceStopped([string]$Root, $Config) {
    if (Test-Agent $Root) { return $false }
    Push-Location $Config.runtime
    try {
        & $Config.qgis -m personal_agents.server check-stopped --root $Root | Out-Null
        return ($LASTEXITCODE -eq 0)
    } finally { Pop-Location }
}
function Write-Launcher([string]$Root, $Config) {
    $run = Join-Path $Root 'Run-Agent.cmd'
    foreach ($p in @($Root, $Config.runtime, $Config.qgis, $run)) { Assert-LocalPath $p }
    $lines = @(
        '@echo off',
        'setlocal',
        'set "QT_QPA_PLATFORM=offscreen"',
        ('cd /d "' + $Config.runtime + '"'),
        ('call "' + $Config.qgis + '" -m personal_agents.server serve --root "' + $Root + '" >> "' + (Join-Path $Root 'server.log') + '" 2>&1')
    )
    Set-Content -LiteralPath $run -Value $lines -Encoding ASCII
}
function Start-Agent([string]$Root) {
    if (Test-Agent $Root) { Write-Host 'Already running.'; return }
    $run = Join-Path $Root 'Run-Agent.cmd'
    if (-not (Test-Path -LiteralPath $run)) { throw 'Launcher missing. Run Install-Agents.cmd.' }
    if (-not (Test-WorkspaceStopped $Root (Get-DeskConfig))) {throw 'Coordinator still running or shutting down. Wait before starting.'}
    Start-Process -FilePath $env:ComSpec -ArgumentList ('/d /c ""' + $run + '""') -WindowStyle Hidden
    for ($i=0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 750
        if (Test-Agent $Root) { Write-Host "Running: $(Get-Endpoint $Root)"; return }
    }
    throw "Dashboard did not become ready. See $Root\server.log; no unrelated processes were stopped."
}
function Stop-Agent([string]$Root) {
    if (-not (Test-Agent $Root)) { Write-Host 'Not responding / already stopped.'; return }
    New-Item -ItemType File -Path (Join-Path $Root 'stop.request') -Force | Out-Null
    for ($i=0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        if (-not (Test-Agent $Root) -and -not (Test-Path -LiteralPath (Join-Path $Root 'stop.request'))) { Write-Host 'Stopped.'; return }
    }
    Write-Host 'Shutdown requested. An active task may still be finishing; wait before updating or backing up.'
}
function Show-Access([string]$Root) {
    Write-Host 'Private login key (do not share or upload):'
    (Get-Content -LiteralPath (Join-Path $Root 'access.json') -Raw | ConvertFrom-Json).login_key
}
