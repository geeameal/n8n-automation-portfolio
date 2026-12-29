[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts\windows\Common.ps1')
if (-not (Test-Administrator)) {
    try { exit (Invoke-Elevated $PSCommandPath) } catch { Write-Host "Administrator approval is required: $_"; exit 1 }
}
$lock = $null
$rc = 0
try {
    $lock = Enter-ManagerLock
    if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw '64-bit x64 Windows is required. Use the 64-bit Windows shell.' }
    if (-not (Get-Command Register-ScheduledTask -ErrorAction SilentlyContinue)) { throw 'Windows Task Scheduler PowerShell commands are required.' }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $drive = (Get-Item -LiteralPath $env:ProgramFiles).PSDrive
    if (($drive.Free / 1GB) -lt 8) { throw 'At least 8 GiB free on the Windows drive is required for downloads, staging and backups.' }
    $marker = Join-Path $Root 'installation.marker'
    $fresh = -not (Test-Path -LiteralPath $Root)
    if (-not $fresh -and -not (Test-Path -LiteralPath $marker -PathType Leaf)) { throw "Unexpected existing directory $Root. Inspect it rather than overwriting." }
    if ($fresh -and (Get-Task)) { throw 'A task with the installer name already exists. Inspect it rather than replacing an unknown task.' }
    if ($fresh) {
        New-PrivateDirectory $Root 'Read'
        'n8nPortfolio native Windows installer' | Set-Content -LiteralPath $marker -Encoding ASCII
    } else {
        $r = Get-Item -LiteralPath $Root -Force
        if ($r.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Installation root is a reparse point.' }
    }
    foreach ($d in @($Runtime,$Packages)) { New-PrivateDirectory $d 'Read' }
    foreach ($d in @($Data,$Logs)) { New-PrivateDirectory $d 'Modify' }
    New-PrivateDirectory $Backups 'None'
    $boot = Test-AutoStart
    Stop-N8n
    # A rerun preserves the active n8n version and the entire data folder.
    Copy-Item -Path (Join-Path $PSScriptRoot 'scripts\windows\*') -Destination $Runtime -Force
    foreach ($launcher in @('Manage.cmd','Manage.ps1')) {
        $destination = Join-Path $Root $launcher
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $launcher) -Destination $destination -Force
        # Only the two bootstrap files are readable/executable by regular users.
        Invoke-Checked "$env:SystemRoot\System32\icacls.exe" @($destination,'/grant:r','*S-1-5-11:(RX)','/Q')
    }
    # Root itself (not descendants) can be listed to find the public launchers.
    Invoke-Checked "$env:SystemRoot\System32\icacls.exe" @($Root,'/grant:r','*S-1-5-11:(RX)','/Q')
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'project-01-kobo-monitoring\workflow.json') -Destination (Join-Path $Runtime 'enterprise-monitoring-demo.json') -Force
    Install-Node
    $m = Get-VersionManifest
    $version = Get-ActiveVersion
    if ($version) { Assert-InstalledPackage $version }
    else {
        Install-Package $m.n8nVersion $m.n8nIntegrity
        Set-ActiveVersion $m.n8nVersion
    }
    if (-not (Get-Task)) {
        Write-Host 'Optional: start n8n automatically at Windows boot, before sign-in, under limited Local Service.'
        $boot = (Read-Host 'Enable automatic startup? [y/N]') -ieq 'y'
    }
    Register-N8nTask $boot
    Start-N8n
    Write-Host 'Create your local n8n owner account before enabling ANY remote proxy.'
    Write-Host "Manager: $Root\Manage.cmd"
    Write-Host 'Use Manage.cmd > Demo for synthetic workflow import instructions.'
    # Install.cmd opens the browser from its original interactive session.
} catch {
    Write-Host "Installation not completed: $_" -ForegroundColor Red
    Write-Host "Inspect $Logs. Existing data has not been removed."
    $rc = 1
} finally {
    if ($lock) { $lock.ReleaseMutex(); $lock.Dispose() }
}
if ($rc -ne 0) { Read-Host 'Press Enter to close' | Out-Null }
exit $rc
