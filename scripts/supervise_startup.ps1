param([Parameter(Mandatory)][ValidateSet('desktop','worker')][string]$Component)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
$arguments = if ($Component -eq 'desktop') { '-m main --background' } else { '-m cloud_client.windows_device' }

while ($true) {
    $child = Start-Process -FilePath $pythonw -ArgumentList $arguments -WorkingDirectory $root `
        -WindowStyle Hidden -Wait -PassThru
    if ($child.ExitCode -eq 0) { exit 0 }
    Start-Sleep -Seconds 10
}
