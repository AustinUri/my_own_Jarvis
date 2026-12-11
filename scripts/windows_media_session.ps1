param(
    [ValidateSet('List', 'Play', 'Pause', 'Next', 'Previous')]
    [string]$Action = 'List',
    [ValidateLength(1, 256)]
    [string]$SourceId,
    [long]$ExpiresAt = 0
)

$ErrorActionPreference = 'Stop'
if ($Action -ne 'List' -and [string]::IsNullOrWhiteSpace($SourceId)) {
    throw 'Select a media session source first.'
}

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$managerType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
    $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1

function Wait-Operation($operation, [type]$type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
    if (!$task.Wait(2000)) { throw 'Windows did not confirm the media operation.' }
    $task.GetAwaiter().GetResult()
}

$manager = Wait-Operation ($managerType::RequestAsync()) $managerType
$sessions = @($manager.GetSessions() | Where-Object { $_.SourceAppUserModelId })
if ($Action -eq 'List') {
    $catalog = @($sessions | ForEach-Object {
        $playback = $_.GetPlaybackInfo()
        [pscustomobject]@{
            source_id = $_.SourceAppUserModelId
            playback = [string]$playback.PlaybackStatus
            play = $playback.Controls.IsPlayEnabled
            pause = $playback.Controls.IsPauseEnabled
            next = $playback.Controls.IsNextEnabled
            previous = $playback.Controls.IsPreviousEnabled
        }
    })
    ConvertTo-Json -Compress -InputObject $catalog
    return
}

$matches = @($sessions | Where-Object { $_.SourceAppUserModelId -ceq $SourceId })
if ($matches.Count -ne 1) {
    throw 'Windows must expose exactly one session for this source. Refresh the session list.'
}
$session = $matches[0]
$capabilities = $session.GetPlaybackInfo().Controls
if ($ExpiresAt -gt 0 -and [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() -ge $ExpiresAt) {
    throw 'The media action expired.'
}
$operation = switch ($Action) {
    'Play' { if ($capabilities.IsPlayEnabled) { $session.TryPlayAsync() } }
    'Pause' { if ($capabilities.IsPauseEnabled) { $session.TryPauseAsync() } }
    'Next' { if ($capabilities.IsNextEnabled) { $session.TrySkipNextAsync() } }
    'Previous' { if ($capabilities.IsPreviousEnabled) { $session.TrySkipPreviousAsync() } }
}
if ($null -eq $operation) { throw 'The selected player does not expose this control.' }
$ok = Wait-Operation $operation ([bool])
[pscustomobject]@{
    acknowledged = $ok
    source_id = $session.SourceAppUserModelId
    playback = [string]$session.GetPlaybackInfo().PlaybackStatus
} | ConvertTo-Json -Compress
if (!$ok) { exit 2 }
