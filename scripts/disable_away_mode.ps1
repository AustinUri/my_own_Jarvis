$ErrorActionPreference = 'SilentlyContinue'
$taskName = 'JarvisV28AwayMode'
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
Write-Host "JARVIS desktop automatic startup disabled. The Device Bus task is separate." -ForegroundColor Cyan
