param([Parameter(Mandatory)][ValidateSet('desktop','worker')][string]$Component)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
# Compatibility action for tasks created before the Python supervisor.
$process = Start-Process -FilePath $pythonw -ArgumentList ('-m core.windows_startup ' + $Component) `
    -WorkingDirectory $root -WindowStyle Hidden -Wait -PassThru
exit $process.ExitCode
