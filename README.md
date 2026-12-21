# VaultPDF — Offline Material 3 PDF Merger

[![CI & Build](https://github.com/priyanshu011/VaultPDF/actions/workflows/ci-build.yml/badge.svg)](https://github.com/priyanshu011/VaultPDF/actions/workflows/ci-build.yml)
[![Security Scan](https://github.com/priyanshu011/VaultPDF/actions/workflows/security.yml/badge.svg)](https://github.com/priyanshu011/VaultPDF/actions/workflows/security.yml)
[![Try Online](https://img.shields.io/badge/Try%20Online-GitHub%20Pages-6750A4?logo=githubpages&logoColor=white)](https://priyanshu011.github.io/VaultPDF/)
[![Download Windows Build](https://img.shields.io/badge/Download-Windows%20Build%20(Artifact)-4355B9?logo=windows&logoColor=white)](https://github.com/priyanshu011/VaultPDF/actions/workflows/ci-build.yml?query=branch%3Amain+is%3Asuccess)
[![Downloads](https://img.shields.io/github/downloads/priyanshu011/VaultPDF/total?label=Downloads&color=4355B9&logo=github)](https://github.com/priyanshu011/VaultPDF/releases)
[![Web Visits](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fabacus.jasoncameron.dev%2Fget%2Fpriyanshu011-vaultpdf%2Fvisits&query=%24.value&label=Web%20Visits&color=6750A4)](https://priyanshu011.github.io/VaultPDF/)
[![PDFs Merged](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fabacus.jasoncameron.dev%2Fget%2Fpriyanshu011-vaultpdf%2Fmerges&query=%24.value&label=PDFs%20Merged&color=006A66)](https://priyanshu011.github.io/VaultPDF/)
[![Latest Release](https://img.shields.io/github/v/release/priyanshu011/VaultPDF?label=Release&color=006A66)](https://github.com/priyanshu011/VaultPDF/releases/latest)
[![Offline First](https://img.shields.io/badge/Privacy-100%25%20Offline-006A66)](#privacy-guarantees)

**VaultPDF** is a 100% offline, privacy-first Material 3 PDF & image merger—available both as a **zero-upload browser app** and as a **standalone Windows desktop app**.

## Use Online (No Install)

- **Live Web App**: Open **[https://priyanshu011.github.io/VaultPDF/](https://priyanshu011.github.io/VaultPDF/)**
- Runs 100% in your browser RAM with self-hosted `pdf-lib` and `pdf.js` (zero file uploads, works even offline after loading; sends only anonymous `+1` visit/merge counter pings with no cookies or document data).
- Supports drag-and-drop PDFs/images (`PNG`, `JPG`, `WebP`), visual reordering, page-range filtering, rotation, preview lightbox, metadata scrubbing, and Material 3 themes. *(For AES-256 encrypted input/output PDFs and auto-bookmarks, use the Windows Desktop App below.)*

## Download Prebuilt Windows App

- **From CI Artifacts**: Click the **Download Windows Build (Artifact)** badge above, open the latest green run on `main`, and download **`VaultPDF-windows-x64`** under *Artifacts*.
- **From Releases**: Pushing a version tag (e.g. `v1.0.0`) automatically publishes `VaultPDF-windows-x64.zip` to [Releases](https://github.com/priyanshu011/VaultPDF/releases).

## Privacy Guarantees

- **100% Offline & Pure Native**: Built with `PySide6`, `pypdf`, `pypdfium2`, and `Pillow`—no web server, no browser engine, and zero network calls.
- **Zero-Trace Storage**: Never saves recent file paths, filenames, passwords, or thumbnail caches to disk. Only your UI theme mode and color palette preference are saved at `%LOCALAPPDATA%\VaultPDF\preferences.json`.
- **In-Memory Processing**: Page thumbnails, encrypted PDF unlocks, image-to-PDF conversions, metadata sanitization, and merging all happen in RAM before writing directly to your chosen output PDF.

## Features

- **Visual Page Organizer**: Drag-and-drop PDFs (`*.pdf`) and images (`PNG`, `JPG`, `WebP`, `TIFF`), reorder whole documents or individual pages, rotate (`90°` left/right), delete pages, and undo/redo edits (`Ctrl+Z` / `Ctrl+Y`).
- **Per-File Page Ranges**: Filter pages cleanly with expressions such as `all`, `1-3, 5`, or reversed ranges like `4-2`.
- **Encrypted Input Support**: Prompts in memory to unlock password-protected PDFs before merging.
- **Full Output Security**:
  - Toggleable hidden metadata stripping (`/Info` dictionary and XMP metadata stream)
  - Optional `AES-256` password encryption on the merged output PDF
  - Optional automatic PDF outline bookmarks per source file
  - Configurable image page sizing (`Fit to A4`, `Fit to US Letter`, `Match First PDF`, `Original DPI`)
- **Material 3 Design System**: System-synced Light/Dark/System themes with 4 switchable tonal palettes (`Indigo`, `Teal`, `Violet`, `Coral`).

## Keyboard Shortcuts

- `Ctrl+O`: Add PDFs or images
- `Ctrl+S`: Merge & Save PDF
- `Ctrl+Z` / `Ctrl+Y`: Undo / Redo organizer changes
- `R` / `Shift+R`: Rotate selected page clockwise / counter-clockwise
- `Delete`: Remove selected page
- `Space` / `Enter`: Open full-size page preview

## Launching & Testing

```powershell
# Launch silently via the local virtual environment
.\launch_vaultpdf.pyw

# Or run directly via Python module
.\.venv\Scripts\python.exe -m vaultpdf

# Run automated tests
.\.venv\Scripts\python.exe -m pytest -v

# Optional: build standalone Windows executable into dist\VaultPDF\
.\scripts\build_exe.ps1
```
