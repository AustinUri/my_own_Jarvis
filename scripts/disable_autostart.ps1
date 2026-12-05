$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'disable_away_mode.ps1')
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
& '.\.venv\Scripts\python.exe' -c "from pathlib import Path; from core.config import AppConfig; p=Path('config.json'); c=AppConfig.load(p); c.start_with_windows=False; c.save(p)"
exit $LASTEXITCODE
