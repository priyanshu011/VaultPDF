"""Verification tests for the self-contained GitHub Pages web app."""

from pathlib import Path
import re

WEB_DIR = Path(__file__).resolve().parents[1] / "web"


def test_required_web_assets_exist_and_non_empty() -> None:
    required = [
        WEB_DIR / "index.html",
        WEB_DIR / "styles.css",
        WEB_DIR / "app.js",
        WEB_DIR / "favicon.png",
        WEB_DIR / "vendor" / "pdf-lib.min.js",
        WEB_DIR / "vendor" / "pdf.min.js",
        WEB_DIR / "vendor" / "pdf.worker.min.js",
    ]
    for path in required:
        assert path.is_file(), f"Missing web asset: {path}"
        assert path.stat().st_size > 100, f"Web asset unexpectedly empty: {path}"


def test_index_has_no_external_cdn_scripts_or_styles() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    # Strict offline client-side guarantee: no external script/stylesheet URLs
    assert not re.search(r'<script[^>]+src=["\']https?://', html, re.IGNORECASE)
    assert not re.search(r'<link[^>]+rel=["\']stylesheet["\'][^>]+href=["\']https?://', html, re.IGNORECASE)
    assert "Content-Security-Policy" in html
    assert "connect-src 'self' https://abacus.jasoncameron.dev;" in html
    assert 'src="vendor/pdf-lib.min.js"' in html
    assert 'src="vendor/pdf.min.js"' in html
    assert 'src="app.js"' in html


def test_app_js_wires_local_pdf_worker_and_anonymous_counter_only() -> None:
    js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    assert 'workerSrc = "vendor/pdf.worker.min.js"' in js
    assert "XMLHttpRequest" not in js
    assert "navigator.sendBeacon" not in js
    # Only one fetch call, strictly GET to the anonymous counter endpoint
    fetch_calls = re.findall(r"\bfetch\(", js)
    assert len(fetch_calls) == 1
    assert 'const COUNTER_BASE = "https://abacus.jasoncameron.dev"' in js
    assert 'method: "GET"' in js
