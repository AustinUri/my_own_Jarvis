$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$revision = '6868817518876de8fd170c6a8354daca273b6191'
$expected = '508b3bf5e457f70c961ff340a4d14d02f9b0395e69cdce75ee0f9389f4ceec37'
$output = Join-Path $root 'var\harness2-pinned.zip'
if (Test-Path -LiteralPath $output) {
    if ((Get-FileHash -LiteralPath $output).Hash -ine $expected) { throw 'Existing Harness² archive failed verification.' }
    Write-Host "Harness² $revision already verified."
    exit 0
}
& py.exe -3.12 --version
if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 before enabling the Windows learning worker.' }
$staging = Join-Path $env:TEMP ('jarvis-harness2-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $staging | Out-Null
& git -C $staging init --quiet
if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the upstream staging folder.' }
& git -C $staging fetch --quiet --depth 1 https://github.com/google-research/harness2.git $revision
if ($LASTEXITCODE -ne 0 -or (git -C $staging rev-parse FETCH_HEAD) -ne $revision) {
    throw 'The pinned upstream revision could not be verified.'
}
$archive = Join-Path $staging 'harness2-pinned.zip'
& git -C $staging archive --format=zip --output=$archive $revision harness2 LICENSE
if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $archive).Hash -ine $expected) {
    throw 'Harness² archive failed SHA-256 verification.'
}
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $output) | Out-Null
Move-Item -LiteralPath $archive -Destination $output
Write-Host "Installed verified Harness² $revision at $output"
