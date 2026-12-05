$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$task = Get-ScheduledTask -TaskName 'JarvisV28AwayMode' -ErrorAction SilentlyContinue
if ($task -and $task.Actions.WorkingDirectory -eq $root) {
    $task | Disable-ScheduledTask | Out-Null
}
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$main = Join-Path $root 'main.py'
$legacy = Get-ItemPropertyValue -LiteralPath $runKey -Name 'JarvisLocalAssistant' -ErrorAction SilentlyContinue
if ($legacy -and $legacy.IndexOf('"' + $main + '"', [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    Remove-ItemProperty -LiteralPath $runKey -Name 'JarvisLocalAssistant'
}
Write-Host "JARVIS desktop automatic startup disabled. The Device Bus task is separate." -ForegroundColor Cyan
