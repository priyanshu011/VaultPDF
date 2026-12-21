# Security Policy

VaultPDF is built to keep personal documents private and free of supply-chain or malware threats.

## Supported Versions

Only the latest release on `main` receives security updates.

## Verifying Your Windows Download

Every GitHub Release includes:
- `VaultPDF-windows-x64.zip`
- `VaultPDF-windows-x64.zip.sha256` (SHA-256 integrity checksum)
- **GitHub Artifact Attestation** (Sigstore/SLSA cryptographic build provenance generated directly by GitHub Actions)

### Verify SHA-256 Checksum (PowerShell)

```powershell
$expected = (Get-Content .\VaultPDF-windows-x64.zip.sha256).Split(" ")[0].Trim()
$actual   = (Get-FileHash .\VaultPDF-windows-x64.zip -Algorithm SHA256).Hash
if ($expected -ieq $actual) { "MATCH - Verified intact" } else { "MISMATCH - DO NOT RUN" }
```

### Verify Build Provenance (GitHub CLI)

```powershell
gh attestation verify .\VaultPDF-windows-x64.zip --repo priyanshu011/VaultPDF
```

## Built-In Repository Protections

- **Code Ownership**: All changes require review from `@priyanshu011` via `.github/CODEOWNERS`.
- **Automated Security CI**: Every push and pull request runs `Bandit` (Python SAST), `pip-audit` (dependency CVE scanning), Subresource Integrity (SRI) verification, and forbidden-network/execution static checks.
- **Browser Hardening**: The GitHub Pages web app ships self-hosted libraries with `SHA-384` Subresource Integrity (`integrity="sha384-..."`), `referrer="no-referrer"`, and strict Content Security Policy (`object-src 'none'`, `base-uri 'none'`, `form-action 'none'`).
- **Least-Privilege Actions**: Workflows default to `contents: read` with write scopes isolated strictly to the release and Pages deployment jobs.
- **Dependabot**: Automated weekly checks keep Python packages and GitHub Actions patched.

## Reporting a Vulnerability

Please report security concerns privately using GitHub Security Advisories at:
https://github.com/priyanshu011/VaultPDF/security/advisories/new

Do **not** open a public issue with exploit details.
