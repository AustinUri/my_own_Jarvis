param([switch]$StartNow, [switch]$RestartWorker)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
$supervisor = Join-Path $PSScriptRoot 'supervise_startup.ps1'
$powershell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if (-not (Test-Path -LiteralPath $pythonw -PathType Leaf)) {
    throw 'Missing .venv. Run scripts/setup_windows.ps1 first.'
}

$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 10 `
    -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

$components = @(
    @{ Name = 'JarvisV28AwayMode'; Component = 'desktop'; Description = 'JARVIS background desktop and Control Center' }
    @{ Name = 'JARVIS V30 Cloud Client'; Component = 'worker'; Description = 'JARVIS Windows Device Bus worker' }
)
foreach ($component in $components) {
    $arguments = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "' +
        $supervisor + '" -Component ' + $component.Component
    $action = New-ScheduledTaskAction -Execute $powershell -Argument $arguments -WorkingDirectory $root
    Register-ScheduledTask -TaskName $component.Name -Action $action -Trigger $trigger `
        -Settings $settings -Principal $principal -Description $component.Description -Force | Out-Null
    if ($RestartWorker -and $component.Name -eq 'JARVIS V30 Cloud Client' -and
        (Get-ScheduledTask -TaskName $component.Name).State -eq 'Running') {
        Stop-ScheduledTask -TaskName $component.Name
    }
    if ($StartNow -and (Get-ScheduledTask -TaskName $component.Name).State -ne 'Running') {
        Start-ScheduledTask -TaskName $component.Name
    }
    Write-Host "Registered $($component.Name) for Windows sign-in."
}
