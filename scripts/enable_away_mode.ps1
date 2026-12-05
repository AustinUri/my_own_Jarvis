param([switch]$StartNow, [switch]$RestartWorker, [switch]$DesktopOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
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
    @{ Name = 'JarvisV28AwayMode'; Component = 'desktop'; Description = 'JARVIS desktop and Control Center' }
    @{ Name = 'JARVIS V30 Cloud Client'; Component = 'worker'; Description = 'JARVIS Windows Device Bus worker' }
)
foreach ($component in $components) {
    if ($DesktopOnly -and $component.Component -ne 'desktop') { continue }
    if ($DesktopOnly) {
        $existing = Get-ScheduledTask -TaskName $component.Name -ErrorAction SilentlyContinue
        if ($existing -and $existing.Actions.WorkingDirectory -ne $root) {
            throw 'The desktop startup task belongs to another JARVIS checkout.'
        }
    }
    $arguments = '-m core.windows_startup ' + $component.Component
    $action = New-ScheduledTaskAction -Execute $pythonw -Argument $arguments -WorkingDirectory $root
    Register-ScheduledTask -TaskName $component.Name -Action $action -Trigger $trigger `
        -Settings $settings -Principal $principal -Description $component.Description -Force | Out-Null
    if ($component.Component -eq 'desktop') {
        $runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
        $legacy = Get-ItemPropertyValue -LiteralPath $runKey -Name 'JarvisLocalAssistant' -ErrorAction SilentlyContinue
        if ($legacy -and $legacy.IndexOf('"' + (Join-Path $root 'main.py') + '"',
                [StringComparison]::OrdinalIgnoreCase) -ge 0) {
            Remove-ItemProperty -LiteralPath $runKey -Name 'JarvisLocalAssistant'
        }
    }
    if ($RestartWorker -and $component.Name -eq 'JARVIS V30 Cloud Client' -and
        (Get-ScheduledTask -TaskName $component.Name).State -eq 'Running') {
        Stop-ScheduledTask -TaskName $component.Name
    }
    if ($StartNow -and (Get-ScheduledTask -TaskName $component.Name).State -ne 'Running') {
        Start-ScheduledTask -TaskName $component.Name
    }
    Write-Host "Registered $($component.Name) for Windows sign-in."
}
