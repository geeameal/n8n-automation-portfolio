# Non-elevated bootstrap. The installed manager is deliberately not readable
# by a normal user; elevate first, then verify and execute its protected path.
$ErrorActionPreference = 'Stop'
try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $admin = (New-Object Security.Principal.WindowsPrincipal($identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $admin) {
        $shell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
        $arg = '-NoLogo -NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"'
        $p = Start-Process -FilePath $shell -ArgumentList $arg -Verb RunAs -Wait -PassThru
        exit $p.ExitCode
    }
    $manager = Join-Path $env:ProgramFiles 'n8nPortfolio\runtime\Manage.ps1'
    if (-not (Test-Path -LiteralPath $manager -PathType Leaf)) { throw 'Install n8n first by double-clicking Install.cmd from the extracted ZIP.' }
    & $manager
    exit $LASTEXITCODE
} catch {
    Write-Host "Manager not available: $_" -ForegroundColor Red
    Read-Host 'Press Enter to close' | Out-Null
    exit 1
}
