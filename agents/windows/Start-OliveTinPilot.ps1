[CmdletBinding()]
param([ValidateSet('Launch','Health','WakePersonal')][string]$Mode='Launch')
$ErrorActionPreference='Stop'
$desk=Join-Path $env:LOCALAPPDATA 'PersonalAgentDesk'
$pilot=Join-Path $desk 'OliveTinPilot'
$personal=Join-Path $desk 'workspaces\personal'
$hashFile=Join-Path $pilot 'password-hash.txt'
$version='3000.24.3'
$digest='6c23c5bc25aa0147dbfafe63ab4317248d2d3171b761ee50c07b4eff6019959f'
$base='http://127.0.0.1:8787'

# Fixed loopback routes only, no redirects/proxy, arbitrary commands or URLs.
function Request-Local([string]$Uri,[string]$Token='') {
    Add-Type -AssemblyName System.Net.Http
    $h=New-Object System.Net.Http.HttpClientHandler
    $h.UseProxy=$false
    $h.AllowAutoRedirect=$false
    $c=New-Object System.Net.Http.HttpClient($h)
    $c.Timeout=[TimeSpan]::FromSeconds(5)
    $response=$null
    $body=$null
    try {
        if ($Token) {
            $c.DefaultRequestHeaders.Authorization=New-Object System.Net.Http.Headers.AuthenticationHeaderValue('Bearer',$Token)
            $body=New-Object System.Net.Http.StringContent('{}',[Text.Encoding]::UTF8,'application/json')
            $response=$c.PostAsync($Uri,$body).GetAwaiter().GetResult()
        } else {
            $response=$c.GetAsync($Uri).GetAwaiter().GetResult()
        }
        if (-not $response.IsSuccessStatusCode) {throw 'Local endpoint did not return success.'}
        return $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    } finally {
        if ($response) {$response.Dispose()}
        if ($body) {$body.Dispose()}
        $c.Dispose()
    }
}
function Test-Agent {
    try {
        $session=Request-Local "$base/api/session" | ConvertFrom-Json
        return ($session.workspace -eq 'personal' -and $session.authenticated -eq $false)
    } catch {return $false}
}
function Test-Health([string]$Uri) {
    try {$null=Request-Local $Uri;return $true} catch {return $false}
}
if ($Mode -eq 'Health') {
    $agent=Test-Agent
    $n8n=Test-Health 'http://127.0.0.1:5678/healthz'
    $ollama=Test-Health 'http://127.0.0.1:11434/api/version'
    Write-Output ("Personal Agent Desk: " + $(if ($agent) {'available'} else {'not responding'}))
    Write-Output ("n8n: " + $(if ($n8n) {'available'} else {'not responding'}))
    Write-Output ("Ollama (optional): " + $(if ($ollama) {'available'} else {'not responding'}))
    if (-not $agent) {exit 1}
    exit 0
}
if ($Mode -eq 'WakePersonal') {
    try {
        if (-not (Test-Path -LiteralPath $hashFile -PathType Leaf)) {throw 'Pilot login is not configured.'}
        if (-not (Test-Agent)) {throw 'Personal Agent Desk is unavailable.'}
        $settings=Get-Content -LiteralPath (Join-Path $personal 'settings.json') -Raw | ConvertFrom-Json
        if ($settings.workspace -ne 'personal' -or [int]$settings.port -ne 8787) {throw 'Workspace mismatch.'}
        $token=(Get-Content -LiteralPath (Join-Path $personal 'access.json') -Raw | ConvertFrom-Json).integration_token
        if ($token -isnot [string] -or -not $token) {throw 'Missing scheduler credential.'}
        $result=Request-Local "$base/api/tick" $token | ConvertFrom-Json
        if ($result.accepted -ne $true) {throw 'Scheduler refused wake.'}
        Write-Output 'Queue wake accepted. Check Agent Desk for task status; this is not completion.'
        exit 0
    } catch {
        # Never print the exception, token, response body, or private paths.
        Write-Output 'Queue wake failed. Verify that the personal workspace is running and inspect it locally.'
        exit 1
    }
}

# Portable, non-elevated, separate from the existing Agent Desk installer.
$run=$null
$oldPort=$env:PORT
try {
    if ([Environment]::Is64BitOperatingSystem -eq $false -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {throw 'Use 64-bit Windows PowerShell on x64 Windows.'}
    New-Item -ItemType Directory -Path $pilot -Force | Out-Null
    $zip=Join-Path $pilot "OliveTin-$version-windows-amd64.zip"
    if (-not (Test-Path -LiteralPath $zip -PathType Leaf)) {
        $part="$zip.$PID.part"
        try {
            [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/OliveTin/OliveTin/releases/download/$version/OliveTin-windows-amd64.zip" -OutFile $part
            if ((Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ine $digest) {throw 'OliveTin archive checksum failed.'}
            Move-Item -LiteralPath $part -Destination $zip
        } finally {if (Test-Path -LiteralPath $part) {Remove-Item -LiteralPath $part -Force}}
    }
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ine $digest) {throw 'Cached archive checksum failed; delete that ZIP and retry.'}
    # Keep the preview isolated and refuse an occupied port, including backend ports.
    foreach ($port in 1337,1338,1339,1340) {
        $listener=New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback,$port)
        try {$listener.Start()} catch {throw "Port $port is occupied. Stop the conflicting service manually."} finally {$listener.Stop()}
    }
    $run=Join-Path $pilot ('run-'+[Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $run | Out-Null
    Expand-Archive -LiteralPath $zip -DestinationPath $run
    $executables=@(Get-ChildItem -LiteralPath $run -Recurse -File -Filter 'OliveTin.exe')
    if ($executables.Count -ne 1) {throw 'Expected exactly one OliveTin.exe in the verified archive.'}
    $exe=$executables[0].FullName
    $shell=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    # Copy the reviewed launcher into this isolated run so action paths are fixed.
    $actionScript=Join-Path $run 'Agent-Action.ps1'
    Copy-Item -LiteralPath $PSCommandPath -Destination $actionScript
    $prefix=@($shell,'-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',$actionScript,'-Mode')
    $actions=@(@{title='Check personal automation services';id='health';exec=@($prefix+@('Health'));onclick='execution-dialog';timeout=30})
    $config=@{
        listenAddressSingleHTTPFrontend='127.0.0.1:1337'
        listenAddressRestActions='127.0.0.1:1338'
        listenAddressGrpcActions='127.0.0.1:1339'
        listenAddressWebUI='127.0.0.1:1340'
        serviceLogs=@{directory=(Join-Path $pilot 'logs')}
        logLevel='INFO'
        authRequireGuestsToLogin=$false
        defaultPolicy=@{showDiagnostics=$false;showLogList=$false}
        defaultPermissions=@{view=$true;exec=$true;logs=$true;kill=$false}
        actions=$actions
    }
    if (Test-Path -LiteralPath $hashFile -PathType Leaf) {
        $hash=(Get-Content -LiteralPath $hashFile -Raw).Trim()
        if ($hash -notmatch '^\$argon2id\$v=19\$m=\d+,t=\d+,p=\d+\$[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+$') {throw 'Invalid password-hash.txt; configure a valid Argon2id hash.'}
        $config.authRequireGuestsToLogin=$true
        $config.authLocalUsers=@{enabled=$true;users=@(@{username='owner';usergroup='pilot-owner';password=$hash})}
        $config.defaultPermissions=@{view=$false;exec=$false;logs=$false;kill=$false}
        $config.accessControlLists=@(@{name='pilot-owner-only';matchUsergroups=@('pilot-owner');addToEveryAction=$true;permissions=@{view=$true;exec=$true;logs=$true;kill=$false}})
        $config.actions=@($actions+@(@{title='Wake approved personal queue';id='wake-personal';exec=@($prefix+@('WakePersonal'));onclick='execution-dialog';timeout=15;maxRate=@(@{limit=3;duration='1m'})}))
    } else {
        Write-Host 'Read-only preview. Configure the local owner password hash before adding queue wake.'
    }
    # JSON is valid YAML; this avoids unsafe interpolation into a shell command.
    [IO.File]::WriteAllText((Join-Path $run 'config.yaml'),($config | ConvertTo-Json -Depth 12),(New-Object Text.UTF8Encoding($false)))
    Remove-Item Env:PORT -ErrorAction SilentlyContinue
    Push-Location (Split-Path -Parent $exe)
    try {
        & $exe -configdir $run -syntaxcheck
        if ($LASTEXITCODE -ne 0) {throw 'OliveTin configuration check failed. No server started.'}
        Write-Host 'Open http://127.0.0.1:1337 in your local browser. Ctrl+C stops the pilot.'
        & $exe -configdir $run
        if ($LASTEXITCODE -ne 0) {throw 'OliveTin exited with an error.'}
    } finally {Pop-Location}
} catch {
    Write-Host "Pilot not started or stopped: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    if ($null -eq $oldPort) {Remove-Item Env:PORT -ErrorAction SilentlyContinue} else {$env:PORT=$oldPort}
    if ($run -and (Test-Path -LiteralPath $run)) {Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction SilentlyContinue}
}
