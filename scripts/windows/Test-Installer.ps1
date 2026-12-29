# Syntax/contract checks only. This script never runs installers, tasks or backups.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$files = @((Join-Path $root 'Install.ps1'),(Join-Path $root 'Manage.ps1')) + @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.ps1' | Select-Object -ExpandProperty FullName)
foreach ($file in $files) {
    $tokens = $null
    $errors = $null
    $null = [System.Management.Automation.Language.Parser]::ParseFile($file,[ref]$tokens,[ref]$errors)
    if ($errors.Count) { throw ("PowerShell parser errors in ${file}: " + ($errors | Out-String)) }
    Write-Host "Parsed: $file"
}
$m = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'versions.json') -Raw | ConvertFrom-Json
if ($m.nodeVersion -notmatch '^24\.\d+\.\d+$' -or $m.nodeWindowsX64ZipSha256 -notmatch '^[a-f0-9]{64}$' -or $m.n8nVersion -notmatch '^2\.\d+\.\d+$' -or $m.n8nIntegrity -notmatch '^sha512-[A-Za-z0-9+/=]+$') { throw 'Invalid version pins.' }
$run = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Run.ps1') -Raw
if ($run -notmatch [regex]::Escape("$" + "env:N8N_LISTEN_ADDRESS = '127.0.0.1'") -or $run -notmatch 'N8N_USER_FOLDER' -or $run -notmatch 'N8N_SECURE_COOKIE') { throw 'Missing private server settings.' }
$common = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Common.ps1') -Raw
if ($common -notmatch 'LogonType ServiceAccount' -or $common -notmatch 'RunLevel Limited' -or $common -notmatch 'AtStartup') { throw 'Missing limited service-account task configuration.' }
Write-Host 'Installer syntax and static contract checks passed (no Windows deployment).'
