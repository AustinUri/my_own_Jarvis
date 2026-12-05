$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonw -PathType Leaf)) {
    throw 'Missing .venv. Run scripts/setup_windows.ps1 first.'
}
Start-Process -FilePath $pythonw -ArgumentList '-m main --background' -WorkingDirectory $root -WindowStyle Hidden
Write-Host 'JARVIS background launch requested. Check the tray or the desktop startup log.'
