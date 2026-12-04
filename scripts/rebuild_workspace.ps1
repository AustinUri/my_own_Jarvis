$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root 'workspace_ui/dist'
foreach ($name in @('index.html', 'workspace.css', 'workspace.js', 'private-conversation.html', 'private-conversation.js')) {
    if (-not (Test-Path -LiteralPath (Join-Path $dist $name) -PathType Leaf)) {
        throw "The tracked Windows workspace bundle is incomplete: $name"
    }
}
$node = Get-Command node -ErrorAction SilentlyContinue
if ($node) {
    foreach ($file in Get-ChildItem -LiteralPath $dist -File -Filter '*.js') {
        & $node.Source --check $file.FullName
        if ($LASTEXITCODE -ne 0) { throw "Workspace syntax check failed: $($file.Name)" }
    }
} else {
    Write-Host 'Node.js is unavailable; checked bundle files only.'
}
Write-Host 'The tracked Windows workspace bundle is present. JARVIS serves it directly.'
