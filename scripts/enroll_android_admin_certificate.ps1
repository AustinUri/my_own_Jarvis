param(
    [Parameter(Mandatory)][string]$SshIdentity,
    [string]$Oracle = 'ubuntu@uri-jarvis.duckdns.org',
    [switch]$RepairPackage
)
$ErrorActionPreference = 'Stop'
if ($Oracle -notmatch '^[a-z][a-z0-9_-]*@[a-z0-9.-]+$') { throw 'Invalid Oracle SSH destination.' }
if (-not (Test-Path -LiteralPath $SshIdentity -PathType Leaf)) { throw 'Existing SSH identity not found.' }
$openssl = (Get-Command openssl.exe -ErrorAction Stop).Source
$adb = Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
if ((& $adb get-state) -ne 'device') { throw 'Connect the authorized Samsung before enrollment.' }
$destination = '/sdcard/Download/JARVIS-Admin-Samsung.p12'

$sshFlags = @('-i', $SshIdentity, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes')
$work = Join-Path $env:LOCALAPPDATA ('Jarvis\admin-enroll-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
$key = Join-Path $work 'client.key'
$csr = Join-Path $work 'client.csr'
$certificate = Join-Path $work 'client.pem'
$chain = Join-Path $work 'client-ca.pem'
$package = Join-Path $work 'JARVIS-Admin-Samsung.p12'

if ($RepairPackage) {
    $original = Join-Path $work 'existing.p12'
    $repaired = '/sdcard/Download/JARVIS-Admin-Samsung-Chain.p12'
    & $adb shell test -e $repaired
    if ($LASTEXITCODE -eq 0) { throw 'The repaired package is already in Samsung Downloads.' }
    $secret = Read-Host 'Enter the original certificate transfer password' -AsSecureString
    if (-not $secret.Length) { throw 'The transfer password is required.' }
    $secretPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        $env:JARVIS_ENROLL_PACKAGE_PASS = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPtr)
        & $adb pull $destination $original
        if ($LASTEXITCODE) { throw 'The original encrypted device package is unavailable.' }
        & scp -q @sshFlags "${Oracle}:/etc/caddy/jarvis-admin-trust/ca.pem" $chain
        if ($LASTEXITCODE) { throw 'The client issuer certificate could not be retrieved.' }
        & $openssl pkcs12 -in $original -nocerts -noenc -out $key -passin env:JARVIS_ENROLL_PACKAGE_PASS
        if ($LASTEXITCODE) { throw 'Could not unlock the existing certificate package.' }
        & $openssl pkcs12 -in $original -clcerts -nokeys -out $certificate -passin env:JARVIS_ENROLL_PACKAGE_PASS
        if ($LASTEXITCODE) { throw 'Could not read the existing public client certificate.' }
        & $openssl verify -purpose sslclient -CAfile $chain $certificate
        if ($LASTEXITCODE) { throw 'The existing client certificate does not match the Oracle issuer.' }
        & $openssl pkcs12 -export -inkey $key -in $certificate -certfile $chain -name 'JARVIS Samsung Admin' -out $package -passout env:JARVIS_ENROLL_PACKAGE_PASS
        if ($LASTEXITCODE) { throw 'Could not bundle the client certificate chain.' }
        & $adb push $package $repaired
        if ($LASTEXITCODE) { throw 'Could not transfer the repaired encrypted package.' }
        Write-Host 'Import JARVIS-Admin-Samsung-Chain.p12 from Samsung Downloads with the same transfer password.'
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPtr)
        Remove-Item Env:JARVIS_ENROLL_PACKAGE_PASS -ErrorAction SilentlyContinue
        foreach ($file in @($original, $key, $certificate, $chain, $package)) {
            if (Test-Path -LiteralPath $file -PathType Leaf) { Remove-Item -LiteralPath $file }
        }
    }
    return
}

& $adb shell test -e $destination
if ($LASTEXITCODE -eq 0) { throw 'The handset already has an enrollment package. Use it or supply -RepairPackage.' }
$remote = ((& ssh @sshFlags $Oracle 'mktemp -d /home/ubuntu/jarvis-cert.XXXXXX') | Select-Object -Last 1).Trim()
if ($LASTEXITCODE -or $remote -notmatch '^/home/ubuntu/jarvis-cert\.[A-Za-z0-9]+$') {
    throw 'Could not prepare a private Oracle signing directory.'
}

& $openssl req -new -newkey rsa:2048 -nodes -sha256 -keyout $key -out $csr -subj '/CN=JARVIS Samsung Admin'
if ($LASTEXITCODE) { throw 'Client key and signing request generation failed.' }
& scp -q @sshFlags $csr "${Oracle}:$remote/client.csr"
if ($LASTEXITCODE) { throw 'Could not send the public signing request to Oracle.' }
$sign = @'
set -eu
umask 077
private=/opt/jarvis/admin-transport-private
trust=/etc/caddy/jarvis-admin-trust
leaf="$trust/clients/uri-s25.pem"
csr='__WORK__/client.csr'
test "$(wc -c < "$csr")" -le 4096
test ! -e "$leaf"
python3 - <<'PY'
import json
from pathlib import Path
assert 'uri-s25' in json.loads(Path('/opt/jarvis/data/paired_devices.json').read_text())
PY
openssl req -in "$csr" -noout -verify
openssl x509 -req -in "$csr" -CA "$trust/ca.pem" -CAkey "$private/ca.key" \
  -set_serial "0x$(openssl rand -hex 16)" -days 90 -sha256 -extfile "$private/client.ext" \
  -out "$leaf"
chmod 0644 "$leaf"
if ! systemctl reload caddy; then
  mv "$leaf" "$private/uri-s25-rejected.pem"
  exit 1
fi
'@
$sign.Replace('__WORK__', $remote) | & ssh @sshFlags $Oracle 'tr -d "\r" | sudo -n bash'
if ($LASTEXITCODE) { throw 'Oracle did not authorize the new leaf certificate.' }
& scp -q @sshFlags "${Oracle}:/etc/caddy/jarvis-admin-trust/clients/uri-s25.pem" $certificate
if ($LASTEXITCODE) { throw "Could not retrieve the signed certificate. Resume from $work." }
& scp -q @sshFlags "${Oracle}:/etc/caddy/jarvis-admin-trust/ca.pem" $chain
if ($LASTEXITCODE) { throw "Could not retrieve the device certificate chain. Resume from $work." }
& $openssl verify -purpose sslclient -CAfile $chain $certificate
if ($LASTEXITCODE) { throw 'The signed certificate does not validate for client TLS.' }

Write-Host 'Choose a unique temporary transfer passphrase. You will enter it once in Android.'
& $openssl pkcs12 -export -inkey $key -in $certificate -certfile $chain -name 'JARVIS Samsung Admin' -out $package
if ($LASTEXITCODE) { throw "Encrypted export did not complete. The local enrollment files are at $work." }
$null = & $openssl pkcs12 -in $package -noout -passin pass: 2>$null
if ($LASTEXITCODE -eq 0) {
    Remove-Item -LiteralPath $package
    throw "An empty transfer passphrase is unsafe. Export again from $work with a nonempty passphrase."
}
& $adb push $package $destination
if ($LASTEXITCODE) { throw "Transfer failed. Retry with the encrypted package at $package." }
Remove-Item -LiteralPath $key,$csr,$certificate,$chain,$package
Write-Host 'On Samsung, open Settings, then Security and privacy, More security settings, and Install from device storage.'
Write-Host 'Select VPN and app user certificate, choose JARVIS-Admin-Samsung.p12 in Downloads, and enter the transfer passphrase.'
Write-Host 'Check the certificate name, then use JARVIS Admin Center and sign in with your Owner passphrase and authenticator.'
