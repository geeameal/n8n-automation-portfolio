$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
try {
    if (Test-Path -LiteralPath $StopFlag) { Write-Output 'Stop marker exists; not starting.'; exit 0 }
    $version = Get-ActiveVersion
    Assert-InstalledPackage $version
    # Do not inherit unrelated machine-wide n8n configuration or encryption keys.
    Get-ChildItem Env: | Where-Object { $_.Name -match '^(N8N_|DB_|EXECUTIONS_|QUEUE_)' -or $_.Name -in @('WEBHOOK_URL','NODE_OPTIONS','NODE_PATH') } |
        ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) -ErrorAction SilentlyContinue }
    $env:N8N_USER_FOLDER = $Data
    $env:DB_TYPE = 'sqlite'
    $env:N8N_HOST = 'localhost'
    $env:N8N_LISTEN_ADDRESS = '127.0.0.1'
    $env:N8N_PORT = '5678'
    $env:N8N_PROTOCOL = 'http'
    $env:N8N_SECURE_COOKIE = 'true'
    $env:N8N_BLOCK_ENV_ACCESS_IN_NODE = 'true'
    $env:N8N_COMMUNITY_PACKAGES_ENABLED = 'false'
    $env:N8N_DIAGNOSTICS_ENABLED = 'false'
    $env:N8N_RUNNERS_ENABLED = 'true'
    $env:N8N_RUNNERS_BROKER_LISTEN_ADDRESS = '127.0.0.1'
    # Windows ACLs protect the real database and credential key.
    $env:N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS = 'false'
    $env:GENERIC_TIMEZONE = 'Asia/Manila'
    $env:TZ = 'Asia/Manila'
    $env:EXECUTIONS_DATA_PRUNE = 'true'
    $env:EXECUTIONS_DATA_MAX_AGE = '168'
    $env:EXECUTIONS_DATA_PRUNE_MAX_COUNT = '1000'
    $env:PATH = "$NodeDir;$env:PATH"
    $runner = Join-Path $Runtime 'runner.cjs'
    $cli = Get-Cli $version
    $out = Join-Path $Logs 'stdout.log'
    $err = Join-Path $Logs 'stderr.log'
    foreach ($log in @($out,$err)) {
        if (Test-Path -LiteralPath $log) { Move-Item -LiteralPath $log -Destination ($log + '.previous') -Force }
    }
    $args = '"' + $runner + '" "' + $cli + '" "' + $StopFlag + '"'
    $p = Start-Process -FilePath $Node -ArgumentList $args -WorkingDirectory $Runtime -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
    $p.WaitForExit()
    exit $p.ExitCode
} catch {
    $_ | Out-String | Add-Content -LiteralPath (Join-Path $Logs 'launcher-error.log')
    exit 1
}
