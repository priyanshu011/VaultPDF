"""Security invariant tests: SRI integrity, CSP hardening, and offline desktop guarantees."""

import ast
import base64
import hashlib
from pathlib import Path
import re

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"
SRC_DIR = ROOT_DIR / "src" / "vaultpdf"


def _sha384_sri(path: Path) -> str:
    digest = hashlib.sha384(path.read_bytes()).digest()
    return f"sha384-{base64.b64encode(digest).decode('ascii')}"


def test_web_subresource_integrity_hashes_match_files() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    expected_refs = [
        "styles.css",
        "vendor/pdf-lib.min.js",
        "vendor/pdf.min.js",
        "app.js",
    ]
    for rel in expected_refs:
        pattern = rf'(?:href|src)="{re.escape(rel)}"[^>]*integrity="(sha384-[^"]+)"'
        match = re.search(pattern, html)
        assert match is not None, f"Missing SHA-384 integrity attribute for {rel}"
        actual_hash = match.group(1)
        assert actual_hash == _sha384_sri(WEB_DIR / rel), f"SRI hash mismatch for {rel}"


def test_web_csp_is_hardened() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert "object-src 'none'" in html
    assert "base-uri 'none'" in html
    assert "form-action 'none'" in html
    assert "unsafe-eval" not in html
    assert 'name="referrer" content="no-referrer"' in html


def test_desktop_source_has_no_network_or_dynamic_exec_calls() -> None:
    forbidden_modules = {
        "socket",
        "urllib",
        "requests",
        "httpx",
        "aiohttp",
        "http",
        "ftplib",
        "smtplib",
        "pickle",
        "marshal",
    }
    forbidden_builtins = {"eval", "exec", "__import__"}

    py_files = list(SRC_DIR.rglob("*.py"))
    assert py_files, "Expected Python source files under src/vaultpdf"

    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in forbidden_modules, f"Forbidden import '{alias.name}' in {py_file}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in forbidden_modules, f"Forbidden import '{node.module}' in {py_file}"
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in forbidden_builtins, (
                    f"Forbidden call '{node.func.id}()' in {py_file}"
                )
