# Optional code signing of one release file (called by build.ps1). Does nothing unless a
# certificate is configured; see docs/code-signing.md. The certificate is not part of the repo.
#   $env:TRUSSIOLOGY_SIGN_THUMBPRINT  thumbprint of a certificate in the Windows store (required)
#   $env:TRUSSIOLOGY_TIMESTAMP_URL    RFC 3161 timestamp server (optional)
#   $env:TRUSSIOLOGY_SIGNTOOL         path to signtool.exe (optional; else found on PATH)
param([Parameter(Mandatory)][string]$File)
$ErrorActionPreference = "Stop"

if (-not $env:TRUSSIOLOGY_SIGN_THUMBPRINT) {
    Write-Host "Not signed (no certificate configured): $File"
    exit 0
}
if (-not (Test-Path $File)) { throw "Cannot sign, file not found: $File" }

$tool = if ($env:TRUSSIOLOGY_SIGNTOOL) { $env:TRUSSIOLOGY_SIGNTOOL } else { "signtool.exe" }
$stamp = if ($env:TRUSSIOLOGY_TIMESTAMP_URL) { $env:TRUSSIOLOGY_TIMESTAMP_URL } else { "http://timestamp.digicert.com" }

& $tool sign /sha1 $env:TRUSSIOLOGY_SIGN_THUMBPRINT /fd sha256 /tr $stamp /td sha256 $File
if ($LASTEXITCODE) { throw "signtool sign failed: $File" }
& $tool verify /pa /q $File
if ($LASTEXITCODE) { throw "signature check failed: $File" }
Write-Host "Signed $File"
