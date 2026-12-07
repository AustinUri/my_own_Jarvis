param(
    [string]$PythonCommand = "python",
    [switch]$RegisterAutostart
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "== JARVIS v29.2 Windows setup ==" -ForegroundColor Cyan
& $PythonCommand --version

if (-not (Test-Path ".venv")) {
    Write-Host "Creating .venv..."
    & $PythonCommand -m venv .venv
}

$py = Join-Path (Get-Location) ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Virtual environment Python was not created at $py" }

Write-Host "Upgrading pip..."
& $py -m pip install --upgrade pip
Write-Host "Installing JARVIS dependencies..."
& $py -m pip install -r requirements.txt
Write-Host "Syntax-checking Python project..."
& $py -m compileall -q .

if (-not (Test-Path ".\workspace_ui\dist\index.html")) { throw "workspace_ui\dist is missing." }

& (Join-Path $PSScriptRoot 'install_jarvis_shortcuts.ps1')

if ($RegisterAutostart) {
    & (Join-Path $PSScriptRoot 'enable_autostart.ps1')
    if ($LASTEXITCODE -ne 0) { throw 'JARVIS startup registration failed.' }
} else {
    Write-Host "[SAFE TEST MODE] Existing Windows autostart entry was left unchanged." -ForegroundColor Yellow
    Write-Host "To enable sign-in startup, run: .\scripts\enable_autostart.ps1"
}

Write-Host ""
Write-Host "JARVIS v29.2 environment is ready." -ForegroundColor Green
Write-Host "You normally only need to run: .\scripts\run_jarvis.ps1"
