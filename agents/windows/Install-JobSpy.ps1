# Optional separate environment. Never installs packages into QGIS Python or Agent Desk.
$ErrorActionPreference='Stop'
try {
    $version='1.5.1'
    $root=Join-Path $env:LOCALAPPDATA "PersonalAgentDesk\jobspy-venvs\$version"
    $venv=Join-Path $root 'Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venv -PathType Leaf)) {
        if (Test-Path -LiteralPath $root) {throw 'Incomplete JobSpy environment; inspect/remove only this versioned folder and rerun.'}
        $launcher=Get-Command py.exe -ErrorAction SilentlyContinue
        if ($launcher) {
            $exe=$launcher.Source
            $prefix=@('-3.11')
            $has311=$false
            try { & $exe @prefix -c "import sys; assert sys.version_info >= (3,10)" 2>$null; $has311=($LASTEXITCODE -eq 0) } catch {}
            if (-not $has311) {$prefix=@('-3')}
        } else {
            $launcher=Get-Command python.exe -ErrorAction SilentlyContinue
            if (-not $launcher) {throw 'Install standalone Python 3.11 x64 from python.org first (not QGIS Python).'}
            $exe=$launcher.Source
            $prefix=@()
        }
        & $exe @prefix -c "import sys,struct; assert sys.version_info >= (3,10) and struct.calcsize('P')==8; assert not any(x in sys.executable.lower() for x in ('qgis','osgeo')); print(sys.version)"
        if ($LASTEXITCODE -ne 0) {throw 'Standalone 64-bit Python 3.10+ is required; prefer Python 3.11.'}
        New-Item -ItemType Directory -Path (Split-Path -Parent $root) -Force | Out-Null
        & $exe @prefix -m venv $root
        if ($LASTEXITCODE -ne 0) {throw 'Could not create optional isolated Python environment.'}
    }
    $probe="import importlib.metadata; assert importlib.metadata.version('python-jobspy') == '$version'; import jobspy"
    $ready=$false
    try { & $venv -I -c $probe 2>$null; $ready=($LASTEXITCODE -eq 0) } catch {}
    if (-not $ready) {
        & $venv -m pip --isolated install --disable-pip-version-check --no-input --index-url https://pypi.org/simple "python-jobspy==$version"
        if ($LASTEXITCODE -ne 0) {throw 'JobSpy installation failed. Existing Agent Desk and QGIS were not modified.'}
        & $venv -I -c $probe
        if ($LASTEXITCODE -ne 0) {throw 'JobSpy import or version verification failed.'}
    }
    Write-Host "JobSpy $version is ready in its separate environment. Open the updated Agent Desk and choose JobSpy."
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
