# Per-user install. Existing n8n service, QGIS and user workspaces are not modified.
. "$PSScriptRoot\Common.ps1"
try {
    $Source = Split-Path -Parent $PSScriptRoot
    Assert-LocalPath $Desk
    Write-Host 'Personal Agent Desk - Windows preview (QGIS required)'
    New-Item -ItemType Directory -Force -Path $Desk | Out-Null
    foreach ($name in @('personal','office')) {
        $root = Get-Workspace $name
        if (Test-Path -LiteralPath (Join-Path $root 'settings.json')) {
            if (-not (Test-WorkspaceStopped $root (Get-DeskConfig))) {
                throw "Stop the $name dashboard and wait for active work to finish before updating."
            }
        }
    }
    $candidates = @()
    if (Test-Path -LiteralPath $Pointer) {
        $old = Get-DeskConfig
        if (Test-Path -LiteralPath $old.qgis) { $candidates += $old.qgis }
    }
    $dirs = @(Get-ChildItem -LiteralPath $env:ProgramFiles -Directory -Filter 'QGIS*' -ErrorAction SilentlyContinue)
    foreach ($dir in $dirs) {
        $candidates += @(Get-ChildItem -Path (Join-Path $dir.FullName 'bin\python-qgis*.bat') -File -ErrorAction SilentlyContinue | ForEach-Object FullName)
    }
    $candidates += @(Get-ChildItem -Path 'C:\OSGeo4W\bin\python-qgis*.bat' -File -ErrorAction SilentlyContinue | ForEach-Object FullName)
    $candidates = @($candidates | Select-Object -Unique)
    for ($i=0; $i -lt $candidates.Count; $i++) { Write-Host "$($i+1). $($candidates[$i])" }
    $choice = Read-Host 'Select QGIS Python launcher number, or enter its full .bat path (install QGIS first if unavailable)'
    if ($choice -match '^\d+$' -and [int]$choice -ge 1 -and [int]$choice -le $candidates.Count) { $qgis = $candidates[[int]$choice-1] }
    else { $qgis = $choice.Trim('"') }
    Assert-LocalPath $qgis
    if (-not (Test-Path -LiteralPath $qgis -PathType Leaf) -or [IO.Path]::GetFileName($qgis) -notmatch '^python-qgis.*\.bat$') { throw 'No valid QGIS launcher selected. Install QGIS from qgis.org and retry.' }
    $env:QT_QPA_PLATFORM='offscreen'
    & $qgis -c "from qgis.core import Qgis; print(Qgis.QGIS_VERSION)"
    if ($LASTEXITCODE -ne 0) { throw 'QGIS Python failed its import check.' }
    # Content-addressed code snapshot; old code and every workspace remain intact.
    $files = @(Get-ChildItem -Path "$Source\personal_agents","$Source\examples","$Source\n8n","$Source\windows" -Recurse -File | Where-Object { $_.FullName -notmatch '\\__pycache__\\|\.pyc$' } | Sort-Object FullName)
    $manifest = ($files | ForEach-Object { $_.FullName.Substring($Source.Length) + ':' + (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }) -join "`n"
    $sha = [Security.Cryptography.SHA256]::Create()
    $hash = ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($manifest))).Replace('-','')).Substring(0,16)
    $runtime = Join-Path $Desk "versions\$hash"
    if (-not (Test-Path -LiteralPath $runtime)) {
        $stage = "$runtime.stage-$PID"
        New-Item -ItemType Directory -Force -Path $stage | Out-Null
        foreach ($file in $files) {
            $target = Join-Path $stage $file.FullName.Substring($Source.Length+1)
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item -LiteralPath $file.FullName -Destination $target
        }
        Move-Item -LiteralPath $stage -Destination $runtime
    }
    $cfg = @{runtime=$runtime; qgis=$qgis; version=$hash}
    $name = Read-Host 'Workspace: personal or office [personal]'
    if (-not $name) {$name='personal'} 
    if ($name -notin @('personal','office')) {throw 'Choose personal or office.'}
    $root = Get-Workspace $name
    if (-not (Test-Path -LiteralPath (Join-Path $root 'settings.json'))) {
        $argsList = @('-m','personal_agents.server','init','--root',$root,'--workspace',$name,'--demo')
        Write-Host 'Authorize only folders belonging to this workspace, not an entire mixed-use drive.'
        while ($true) {
            $folder = Read-Host 'Authorized dataset folder (blank = finish, synthetic demo included)'
            if (-not $folder) {break}
            $folder=$folder.Trim('"'); Assert-LocalPath $folder
            if (-not (Test-Path -LiteralPath $folder -PathType Container)) {throw "Folder not found: $folder"}
            $argsList += @('--catalog-root',$folder)
        }
        if ((Read-Host 'Use n8n as scheduler? Import and configure workflow first; otherwise choose N [y/N]') -eq 'y') {$argsList += '--external-scheduler'}
        Push-Location $runtime
        try { & $qgis @argsList; if ($LASTEXITCODE -ne 0) {throw 'Workspace initialization failed.'} } finally {Pop-Location}
    } else { Write-Host 'Existing workspace preserved (settings and credentials unchanged).' }
    foreach ($w in @('personal','office')) {
        $r=Get-Workspace $w
        if (Test-Path -LiteralPath (Join-Path $r 'settings.json')) {Write-Launcher $r $cfg}
    }
    # Install manager only after the runtime and workspace are ready.
    foreach ($f in @('Manage-Agents.cmd','Manage-Agents.ps1','Common.ps1')) {Copy-Item -LiteralPath (Join-Path "$runtime\windows" $f) -Destination $Desk -Force}
    $cfg | ConvertTo-Json | Set-Content -LiteralPath "$Pointer.new" -Encoding ASCII
    Move-Item -LiteralPath "$Pointer.new" -Destination $Pointer -Force
    Start-Agent $root
    Show-Access $root
    Start-Process (Get-Endpoint $root)
    Write-Host "Future management: $Desk\Manage-Agents.cmd"
} catch {Write-Host $_.Exception.Message -ForegroundColor Red; exit 1}
