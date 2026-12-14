# Code signing

The app is not signed yet. Windows then shows "Windows protected your PC" (SmartScreen) the first
time the setup file runs, and some antivirus tools block unsigned programs. A signature from a
trusted certificate fixes the first and helps with the second. This page explains what to buy,
how the build signs the files, and what remains to do. **No certificate has been bought or
created by the project.** That is the owner's decision and cost.

## What gets signed

`scripts/build.ps1` signs two files, and only when a certificate is configured:

| File | When |
|---|---|
| `dist\Trussiology\Trussiology.exe` | right after PyInstaller, before the zip is made |
| `dist\Trussiology-setup.exe` | last, because it carries the zip (and so the signed exe) |

The signing step is `scripts/sign.ps1`. Without a certificate it prints
`Not signed (no certificate configured)` and the build goes on as before.

## Certificate options

| Option | What it is | Notes |
|---|---|---|
| **OV (organization validation)** | A code-signing certificate issued by a certificate authority (CA) after it checks the company or person. | Usually on a hardware token or in the Windows store. Cheapest of the CA options. SmartScreen trust builds up as the file is downloaded. |
| **EV (extended validation)** | The same kind of certificate with a stricter check, and a hardware token. | More expensive. Its SmartScreen advantage has changed over time, so check the CA's and Microsoft's current guidance before you pay for it. |
| **Azure Trusted Signing** | A Microsoft cloud service. The private key never leaves Azure; signing uses a client library. | Needs an Azure subscription and identity verification. Not covered by the thumbprint hook below (see "Not covered yet"). |

Ask the CA or Microsoft which option fits a free app with one developer, since the rules change.

## Steps with a certificate

1. **Buy the certificate** (owner). Install it as the CA instructs. For a token, the token software
   puts the certificate in the Windows store.
2. **Find its thumbprint** (a 40-character hex string):
   ```powershell
   Get-ChildItem Cert:\CurrentUser\My | Format-List Subject, Thumbprint
   ```
3. **Get signtool.exe.** It comes with the Windows SDK (Windows Kits\10\bin\<version>\x64). Either
   put its folder on PATH or set `TRUSSIOLOGY_SIGNTOOL` to its full path.
4. **Set the variables for the build** (this session only; to keep them, use your profile or the
   system settings):
   ```powershell
   $env:TRUSSIOLOGY_SIGN_THUMBPRINT = "PUT-THE-THUMBPRINT-HERE"
   $env:TRUSSIOLOGY_TIMESTAMP_URL = "http://timestamp.digicert.com"   # optional
   $env:TRUSSIOLOGY_SIGNTOOL = "C:\Program Files (x86)\Windows Kits\10\bin\10.0.22621.0\x64\signtool.exe"  # optional
   ```
5. **Build:**
   ```powershell
   .\scripts\build.ps1 -Python "C:\path\to\python312\python.exe"
   ```
   The script prints `Signed ...` for each file. A failing `signtool` stops the build.
6. **Check** the signatures:
   ```powershell
   Get-AuthenticodeSignature .\dist\Trussiology\Trussiology.exe, .\dist\Trussiology-setup.exe | Format-List Path, Status, SignerCertificate
   ```
   `Status` must read `Valid`. Also check the file's Properties → Digital Signatures tab.

Under the hood, `sign.ps1` runs:

```
signtool sign /sha1 <thumbprint> /fd sha256 /tr <timestamp url> /td sha256 <file>
signtool verify /pa /q <file>
```

## Why timestamp

The timestamp (RFC 3161, `/tr` with `/td sha256`) is a signed record of when the file was signed.
With it, the signature stays valid after the certificate expires, because the file was signed
while the certificate was still valid. Without it, every copy stops verifying at expiry. The
default server is DigiCert's public one; any RFC 3161 server works, set with
`TRUSSIOLOGY_TIMESTAMP_URL`.

## Not covered yet

- **Azure Trusted Signing** and other cloud or dlib-based signing: signtool needs `/dlib` and
  `/dmdf` options, which the thumbprint hook does not pass. To use it, either extend
  `scripts/sign.ps1` with the extra arguments, or sign the two files by hand after the build and
  then build the setup file again (the zip must be made from the signed exe).
- **The installer's own uninstaller** (`uninstall.ps1`) and the scripts inside the zip are not
  signed. They are PowerShell files, so the same approach would apply if needed.
- **Testing a signature on a clean PC.** Do this before handing the file out: a signed exe still
  shows SmartScreen for a while on a new certificate, which is normal.
- **Key storage.** Keep the token or the Azure identity out of the repository and out of
  `build.ps1`. The script reads only the thumbprint, never a key or a password.

## Tests

`tests/test_trust.py` checks that `sign.ps1` does nothing without a certificate, and that it stops
with an error when a certificate is set but signtool is missing. It does not sign anything.
