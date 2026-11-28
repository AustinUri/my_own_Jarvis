$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $repo 'var/phone-speech-deps'
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$artifacts = @(
    @{ Name = 'whisper.aar'; Sha = '745c5be8877fb9483ebe4306ad39a8a526549ea8a684d2bc515e80fc917e4fa7'; Url = 'https://repo.maven.apache.org/maven2/dev/ffmpegkit-maintained/whisper-android/1.0.0/whisper-android-1.0.0.aar' },
    @{ Name = 'ggml-small-q5_1.bin'; Sha = 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb'; Url = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin' },
    @{ Name = 'espeak-1.52.0-signed.apk'; Sha = '741b46abf84d843f9b0cce80136f60ffee9b9fe591601b9701aa2a9ff99c9ddf'; Url = 'https://github.com/espeak-ng/espeak-ng/releases/download/1.52.0/espeak-1.52.0-signed.apk' }
)
foreach ($item in $artifacts) {
    $path = Join-Path $dir $item.Name
    if (-not (Test-Path -LiteralPath $path)) {
        $temporary = "$path.$([guid]::NewGuid()).part"
        & curl.exe --fail --location --silent --show-error --output $temporary $item.Url
        if ($LASTEXITCODE -ne 0) { throw "Download failed for $($item.Name)" }
        if ((Get-FileHash -LiteralPath $temporary).Hash -ne $item.Sha) { throw "Invalid checksum for $($item.Name)" }
        Move-Item -LiteralPath $temporary -Destination $path
    }
    if ((Get-FileHash -LiteralPath $path).Hash -ne $item.Sha) { throw "Invalid checksum for $($item.Name)" }
    Write-Output "Verified $($item.Name)"
}
