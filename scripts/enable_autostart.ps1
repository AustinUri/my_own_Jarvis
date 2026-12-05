$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'enable_away_mode.ps1') -DesktopOnly
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
& '.\.venv\Scripts\python.exe' -c "from pathlib import Path; from core.config import AppConfig; p=Path('config.json'); c=AppConfig.load(p); c.start_with_windows=True; c.save(p)"
exit $LASTEXITCODE
