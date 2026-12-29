# PowerShell 5.1 compatible; sourced only from an administrator-protected folder
# for management operations. The service account reads, but cannot edit, runtime.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$script:Root = Join-Path $env:ProgramFiles 'n8nPortfolio'
$script:Runtime = Join-Path $Root 'runtime'
$script:Data = Join-Path $Root 'data'
$script:Logs = Join-Path $Root 'logs'
$script:Backups = Join-Path $Root 'backups'
$script:Packages = Join-Path $Root 'packages'
$script:Active = Join-Path $Root 'active.json'
$script:StopFlag = Join-Path $Root 'stop.request'
$script:TaskName = 'n8nPortfolio-LocalService'
$script:Url = 'http://localhost:5678'
$script:HealthUrl = 'http://127.0.0.1:5678/healthz'
$script:NodeDir = Join-Path $Root 'node'
$script:Node = Join-Path $NodeDir 'node.exe'
$script:Npm = Join-Path $NodeDir 'node_modules\npm\bin\npm-cli.js'
$script:Manifest = Join-Path $Runtime 'versions.json'
$script:Shell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    return (New-Object Security.Principal.WindowsPrincipal($identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Invoke-Elevated([string]$ScriptPath) {
    $args = '-NoLogo -NoProfile -ExecutionPolicy Bypass -File "' + $ScriptPath + '"'
    $p = Start-Process -FilePath $Shell -ArgumentList $args -Verb RunAs -Wait -PassThru
    return $p.ExitCode
}
function Enter-ManagerLock {
    $mutex = New-Object System.Threading.Mutex($false,'Global\n8nPortfolio-Management')
    try { $owned = $mutex.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $owned = $true }
    if (-not $owned) { $mutex.Dispose(); throw 'Another installation or management session is already open.' }
    return $mutex
}
function Get-VersionManifest { Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json }
function Get-ActiveVersion {
    if (-not (Test-Path -LiteralPath $Active)) { return $null }
    $v = (Get-Content -LiteralPath $Active -Raw | ConvertFrom-Json).version
    if ($v -notmatch '^2\.\d+\.\d+$') { throw 'Invalid active version metadata.' }
    return $v
}
function Set-ActiveVersion([string]$Version) {
    if ($Version -notmatch '^2\.\d+\.\d+$') { throw 'Only exact n8n 2.x versions are supported.' }
    $tmp = Join-Path $Root 'active.json.new'
    @{version=$Version} | ConvertTo-Json | Set-Content -LiteralPath $tmp -Encoding ASCII
    if (Test-Path -LiteralPath $Active) { [IO.File]::Replace($tmp,$Active,$null) }
    else { Move-Item -LiteralPath $tmp -Destination $Active }
}
function Get-PackageDir([string]$Version) {
    if ($Version -notmatch '^2\.\d+\.\d+$') { throw 'Invalid n8n package version.' }
    Join-Path $Packages $Version
}
function Get-Cli([string]$Version) { Join-Path (Get-PackageDir $Version) 'node_modules\n8n\bin\n8n' }
function Get-Task { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }
function Test-Running { $task = Get-Task; return [bool]($task -and $task.State -in @('Running','Queued')) }
function Get-ManagedNodes {
    # Only the private Node executable belonging to this installation.
    @(Get-CimInstance Win32_Process -Filter "Name='node.exe'" | Where-Object { $_.ExecutablePath -eq $Node })
}
function Get-PortListeners { @(Get-NetTCPConnection -LocalPort 5678 -State Listen -ErrorAction SilentlyContinue) }
function Test-Healthy {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri $HealthUrl -TimeoutSec 3
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}
function Wait-Healthy([int]$Seconds = 240) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        if ((Test-Running) -and (Test-Healthy)) {
            $nodes = @(Get-ManagedNodes | Select-Object -ExpandProperty ProcessId)
            $listeners = @(Get-PortListeners)
            if ($listeners.Count -gt 0 -and @($listeners | Where-Object { $_.LocalAddress -ne '127.0.0.1' -or $_.OwningProcess -notin $nodes }).Count -eq 0) { return }
            throw 'Port 5678 is not exclusively owned by the managed loopback listener. Stop and inspect.'
        }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)
    throw "n8n did not become healthy. Inspect logs at $Logs. Do not expose the port."
}
function Assert-Stopped {
    if ((Test-Running) -or @(Get-ManagedNodes).Count -gt 0) { throw 'Managed Node processes are still active. Wait or investigate; no data was copied.' }
    if (@(Get-PortListeners).Count -gt 0) { throw 'Port 5678 is occupied by another process. This manager will not terminate it.' }
}
function Start-N8n {
    if (Test-Running) { Wait-Healthy; Write-Host "Already running: $Url"; return }
    Assert-Stopped
    if (Test-Path -LiteralPath $StopFlag) { Remove-Item -LiteralPath $StopFlag -Force }
    Enable-ScheduledTask -TaskName $TaskName | Out-Null
    Start-ScheduledTask -TaskName $TaskName
    Wait-Healthy
    Write-Host "n8n ready at $Url" -ForegroundColor Green
}
function Stop-N8n {
    # Hold a stop marker through every cold operation, so even an unexpected
    # boot-task launch refuses to initialize the database.
    New-Item -ItemType File -Path $StopFlag -Force | Out-Null
    if ((Test-Running) -or @(Get-ManagedNodes).Count -gt 0) {
        Write-Host 'Requesting normal shutdown; running workflows may be interrupted. Please wait...'
        $deadline = (Get-Date).AddSeconds(120)
        do {
            if (-not (Test-Running) -and @(Get-ManagedNodes).Count -eq 0) { break }
            Start-Sleep -Seconds 2
        } while ((Get-Date) -lt $deadline)
    }
    Assert-Stopped
    Write-Host 'Stopped (no managed Node process or listener).'
}
function Release-StopMarker {
    Assert-Stopped
    if (Test-Path -LiteralPath $StopFlag) { Remove-Item -LiteralPath $StopFlag -Force }
}
function Test-AutoStart {
    $task = Get-Task
    return [bool]($task -and @($task.Triggers | Where-Object { $_.CimClass.CimClassName -eq 'MSFT_TaskBootTrigger' -and $_.Enabled }).Count -gt 0)
}
function Register-N8nTask([bool]$AtBoot) {
    Assert-Stopped
    $run = Join-Path $Runtime 'Run.ps1'
    $arg = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $run + '"'
    $action = New-ScheduledTaskAction -Execute $Shell -Argument $arg -WorkingDirectory $Runtime
    $principal = New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\LOCAL SERVICE' -LogonType ServiceAccount -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    $params = @{TaskName=$TaskName;Action=$action;Principal=$principal;Settings=$settings;Description='n8n private native Windows installation (loopback only)';Force=$true}
    if ($AtBoot) { $params.Trigger = New-ScheduledTaskTrigger -AtStartup }
    Register-ScheduledTask @params | Out-Null
}
function Set-PrivateAcl([string]$Path,[ValidateSet('Read','Modify','None')][string]$Service) {
    $acl = New-Object Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true,$false)
    $inherit = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    $prop = [Security.AccessControl.PropagationFlags]::None
    $allow = [Security.AccessControl.AccessControlType]::Allow
    foreach ($sid in 'S-1-5-18','S-1-5-32-544') {
        $identity = New-Object Security.Principal.SecurityIdentifier($sid)
        $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($identity,'FullControl',$inherit,$prop,$allow)))
    }
    $acl.SetOwner((New-Object Security.Principal.SecurityIdentifier('S-1-5-32-544')))
    if ($Service -ne 'None') {
        $sid = New-Object Security.Principal.SecurityIdentifier('S-1-5-19')
        $rights = if ($Service -eq 'Read') { 'ReadAndExecute' } else { 'Modify' }
        $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($sid,$rights,$inherit,$prop,$allow)))
    }
    Set-Acl -LiteralPath $Path -AclObject $acl
}
function New-PrivateDirectory([string]$Path,[string]$Service) {
    if (-not (Test-Path -LiteralPath $Path)) { New-Item -ItemType Directory -Path $Path | Out-Null }
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unsafe directory: $Path" }
    Set-PrivateAcl $Path $Service
}
function Invoke-Checked([string]$Exe,[string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed with exit code $LASTEXITCODE." }
}
function Install-Node {
    $m = Get-VersionManifest
    if (Test-Path -LiteralPath $Node) {
        if ((Get-Item -LiteralPath $NodeDir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unsafe Node directory.' }
        $actual = & $Node --version
        if ($LASTEXITCODE -ne 0 -or $actual -ne ('v' + $m.nodeVersion) -or -not (Test-Path -LiteralPath $Npm)) { throw 'Private Node runtime differs from the verified pin. Do not overwrite it while preserving an existing installation. Contact the maintainer.' }
        if ((& $Node -p 'process.arch') -ne 'x64') { throw 'Private Node runtime is not x64.' }
        Write-Host "Using existing private Node $actual"
        return
    }
    if (Test-Path -LiteralPath $NodeDir) { throw 'Incomplete private Node directory; inspect it before retrying.' }
    $name = "node-v$($m.nodeVersion)-win-x64"
    $stage = Join-Path $Root ('node-stage-' + [guid]::NewGuid().ToString('N'))
    New-PrivateDirectory $stage 'None'
    try {
        $zip = Join-Path $stage "$name.zip"
        Write-Host "Downloading official Node.js LTS $($m.nodeVersion) (x64)..."
        Invoke-WebRequest -UseBasicParsing -Uri "https://nodejs.org/dist/v$($m.nodeVersion)/$name.zip" -OutFile $zip
        if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ine $m.nodeWindowsX64ZipSha256) { throw 'Node ZIP SHA256 mismatch; refusing installation.' }
        Expand-Archive -LiteralPath $zip -DestinationPath $stage
        $candidate = Join-Path $stage $name
        $candidateNode = Join-Path $candidate 'node.exe'
        if ((& $candidateNode --version) -ne ('v' + $m.nodeVersion) -or (& $candidateNode -p 'process.arch') -ne 'x64') { throw 'Unexpected Node runtime.' }
        Move-Item -LiteralPath $candidate -Destination $NodeDir
        Set-PrivateAcl $NodeDir 'Read'
        # Move within the same volume can retain inherited ACLs from staging.
        # Reset descendants to inherit the now-protected runtime root.
        Invoke-Checked "$env:SystemRoot\System32\icacls.exe" @((Join-Path $NodeDir '*'),'/reset','/T','/Q')
    } finally { if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force } }
}
function Get-N8nMetadata([string]$Version) {
    if ($Version -ne 'latest' -and $Version -notmatch '^2\.\d+\.\d+$') { throw 'Only exact n8n 2.x releases can be selected.' }
    $m = Invoke-RestMethod -Uri "https://registry.npmjs.org/n8n/$Version" -TimeoutSec 45
    if ($m.name -ne 'n8n' -or $m.version -notmatch '^2\.\d+\.\d+$' -or ($Version -ne 'latest' -and $m.version -ne $Version)) { throw 'Registry did not return an eligible native 2.x release.' }
    if ($m.dist.integrity -notmatch '^sha512-[A-Za-z0-9+/=]+$' -or $m.dist.tarball -ne "https://registry.npmjs.org/n8n/-/n8n-$($m.version).tgz") { throw 'Unexpected official npm package metadata.' }
    # npm bundles semver; use its exact engine range rather than guessing.
    $semver = Join-Path $NodeDir 'node_modules\npm\node_modules\semver'
    & $Node -e "process.exit(require(process.argv[1]).satisfies(process.version,process.argv[2])?0:1)" $semver ([string]$m.engines.node)
    if ($LASTEXITCODE -ne 0) { throw "n8n $($m.version) does not support the installed Node version." }
    return $m
}
function Assert-InstalledPackage([string]$Version,[string]$Integrity = '') {
    $dir = Get-PackageDir $Version
    if ((Get-Item -LiteralPath $dir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unsafe package directory.' }
    $pkg = Get-Content -LiteralPath (Join-Path $dir 'node_modules\n8n\package.json') -Raw | ConvertFrom-Json
    $lock = Get-Content -LiteralPath (Join-Path $dir 'package-lock.json') -Raw | ConvertFrom-Json
    $entry = $lock.packages.'node_modules/n8n'
    if ($pkg.version -ne $Version -or $entry.version -ne $Version -or $entry.integrity -notmatch '^sha512-' -or ($Integrity -and $entry.integrity -cne $Integrity) -or -not (Test-Path -LiteralPath (Get-Cli $Version))) { throw "Installed n8n $Version failed package/lock verification." }
}
function Install-Package([string]$Version,[string]$Integrity) {
    $dir = Get-PackageDir $Version
    if (Test-Path -LiteralPath $dir) { Assert-InstalledPackage $Version $Integrity; Write-Host "Using installed n8n $Version"; return }
    $meta = Get-N8nMetadata $Version
    if ($meta.dist.integrity -cne $Integrity) { throw 'Pinned npm integrity does not match the official registry.' }
    $stage = Join-Path $Packages ('stage-' + [guid]::NewGuid().ToString('N'))
    New-PrivateDirectory $stage 'None'
    try {
        Write-Host "Installing n8n $Version from the official npm registry. This may take several minutes..."
        '{"name":"n8n-portfolio-runtime","version":"1.0.0","private":true}' | Set-Content -LiteralPath (Join-Path $stage 'package.json') -Encoding ASCII
        $oldPath = $env:PATH
        $env:PATH = "$NodeDir;$oldPath"
        try {
            Invoke-Checked $Node @($Npm,'install','--prefix',$stage,'--registry','https://registry.npmjs.org/','--save-exact','--no-audit','--no-fund',"n8n@$Version")
        } finally { $env:PATH = $oldPath }
        $p = Get-Content -LiteralPath (Join-Path $stage 'node_modules\n8n\package.json') -Raw | ConvertFrom-Json
        $l = Get-Content -LiteralPath (Join-Path $stage 'package-lock.json') -Raw | ConvertFrom-Json
        if ($p.version -ne $Version -or $l.packages.'node_modules/n8n'.integrity -cne $Integrity) { throw 'Installed package integrity/version mismatch.' }
        Move-Item -LiteralPath $stage -Destination $dir
        Set-PrivateAcl $dir 'Read'
        Invoke-Checked "$env:SystemRoot\System32\icacls.exe" @((Join-Path $dir '*'),'/reset','/T','/Q')
        Assert-InstalledPackage $Version $Integrity
    } finally { if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force } }
}
function Assert-NoReparsePoints([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) { throw "Missing directory: $Path" }
    # Walk one level at a time so directory links are rejected before descent.
    $stack = New-Object 'System.Collections.Generic.Stack[string]'
    $stack.Push($Path)
    while ($stack.Count -gt 0) {
        $dir = $stack.Pop()
        $item = Get-Item -LiteralPath $dir -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse point rejected: $dir" }
        foreach ($f in Get-ChildItem -LiteralPath $dir -Force) {
            if ($f.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse point rejected: $($f.FullName)" }
            if ($f.PSIsContainer) { $stack.Push($f.FullName) }
        }
    }
}
function Copy-ColdData([string]$Source,[string]$Destination) {
    Assert-Stopped
    Assert-NoReparsePoints $Source
    & "$env:SystemRoot\System32\robocopy.exe" $Source $Destination /E /COPY:DAT /DCOPY:DAT /XJ /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Host
    if ($LASTEXITCODE -gt 7) { throw "Backup copy failed (robocopy $LASTEXITCODE)." }
    Assert-NoReparsePoints $Destination
}
function Assert-DataSnapshot([string]$Dir) {
    foreach ($file in @('.n8n\database.sqlite','.n8n\config')) {
        $p = Join-Path $Dir $file
        if (-not (Test-Path -LiteralPath $p -PathType Leaf) -or (Get-Item -LiteralPath $p).Length -eq 0) { throw "Snapshot missing $file; start and initialize n8n first." }
    }
}
function New-Backup {
    Assert-Stopped
    Assert-DataSnapshot $Data
    $id = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8)
    $dir = Join-Path $Backups $id
    New-PrivateDirectory $dir 'None'
    try {
        $dest = Join-Path $dir 'data'
        Copy-ColdData $Data $dest
        Assert-DataSnapshot $dest
        @{schema=1;version=(Get-ActiveVersion);node_version=(& $Node --version);created=(Get-Date).ToUniversalTime().ToString('o')} |
            ConvertTo-Json | Set-Content -LiteralPath (Join-Path $dir 'snapshot.json') -Encoding ASCII
        Write-Host "Backup saved: $dir" -ForegroundColor Green
        return $dir
    } catch {
        Write-Host "Incomplete backup retained for inspection at $dir. It will not be offered for restore."
        throw
    }
}
function Get-Backups {
    @(Get-ChildItem -LiteralPath $Backups -Directory | Where-Object {
        $_.Name -match '^\d{8}-\d{6}-[0-9a-f]{8}$' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'snapshot.json'))
    } | Sort-Object Name -Descending)
}
function Restore-Backup([string]$BackupDir) {
    Assert-Stopped
    Assert-NoReparsePoints $BackupDir
    $snapshot = Get-Content -LiteralPath (Join-Path $BackupDir 'snapshot.json') -Raw | ConvertFrom-Json
    if ($snapshot.schema -ne 1 -or $snapshot.node_version -ne (& $Node --version)) { throw 'Backup format or Node version differs from this installation.' }
    Assert-InstalledPackage $snapshot.version
    $source = Join-Path $BackupDir 'data'
    Assert-DataSnapshot $source
    $oldVersion = Get-ActiveVersion
    $stage = Join-Path $Root ('restore-' + [guid]::NewGuid().ToString('N'))
    $old = Join-Path $Root ('before-restore-' + [guid]::NewGuid().ToString('N'))
    New-PrivateDirectory $stage 'None'
    $movedOld = $false
    $movedNew = $false
    try {
        Copy-ColdData $source $stage
        Assert-DataSnapshot $stage
        Move-Item -LiteralPath $Data -Destination $old
        $movedOld = $true
        Move-Item -LiteralPath $stage -Destination $Data
        $movedNew = $true
        Set-PrivateAcl $Data 'Modify'
        Invoke-Checked "$env:SystemRoot\System32\icacls.exe" @((Join-Path $Data '*'),'/reset','/T','/Q')
        Set-ActiveVersion $snapshot.version
    } catch {
        if ($movedNew) { Move-Item -LiteralPath $Data -Destination ($stage + '-failed') }
        if ($movedOld) { Move-Item -LiteralPath $old -Destination $Data }
        if ($oldVersion) { Set-ActiveVersion $oldVersion }
        throw
    }
    # Retain the previous data, admin-only, in case migration/recovery needs it.
    Set-PrivateAcl $old 'None'
    Invoke-Checked "$env:SystemRoot\System32\icacls.exe" @((Join-Path $old '*'),'/reset','/T','/Q')
    Write-Host "Restored n8n $($snapshot.version). Previous data retained privately at $old."
}
function Update-N8n {
    $current = Get-ActiveVersion
    $meta = Get-N8nMetadata 'latest'
    Write-Host "Installed: $current; official npm latest 2.x: $($meta.version)"
    if ([version]$meta.version -le [version]$current) { Write-Host 'No newer eligible native release.'; return }
    Write-Host 'An update can migrate the database. A cold backup is required. Older package files are retained.'
    if ((Read-Host "Install exact n8n $($meta.version) from npm? [y/N]") -ine 'y') { return }
    # Stage first, without touching the running package or live database.
    Install-Package $meta.version $meta.dist.integrity
    $wasRunning = Test-Running
    Stop-N8n
    try { $snapshot = New-Backup } catch { if ($wasRunning) { Start-N8n } else { Release-StopMarker }; throw }
    try {
        Set-ActiveVersion $meta.version
        Start-N8n
        if (-not $wasRunning) { Stop-N8n; Release-StopMarker }
        Write-Host "Updated to $($meta.version). Backup retained: $snapshot"
    } catch {
        Write-Warning 'New version did not pass health verification. Attempting cold rollback; no databases will be copied while a process is active.'
        try {
            Stop-N8n
            Restore-Backup $snapshot
            if ($wasRunning) { Start-N8n } else { Release-StopMarker }
        } catch {
            Write-Warning "Automatic rollback could not complete safely. Keep n8n stopped and inspect $snapshot and $Logs."
            throw
        }
        throw
    }
}
