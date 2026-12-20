"""Unit tests verifying strict zero-trace appearance preferences storage."""

import json
from pathlib import Path

from vaultpdf.core.privacy_settings import (
    AppPreferences,
    load_preferences,
    save_preferences,
)


def test_missing_preferences_returns_defaults(tmp_path: Path) -> None:
    prefs = load_preferences(tmp_path / "missing.json")
    assert prefs == AppPreferences(theme_mode="system", palette="indigo")


def test_roundtrip_and_strict_allowlist(tmp_path: Path) -> None:
    pref_file = tmp_path / "VaultPDF" / "preferences.json"
    saved = save_preferences(AppPreferences(theme_mode="dark", palette="teal"), pref_file)
    assert saved == pref_file

    raw = json.loads(pref_file.read_text(encoding="utf-8"))
    assert set(raw.keys()) == {"theme_mode", "palette"}
    assert raw == {"theme_mode": "dark", "palette": "teal"}

    loaded = load_preferences(pref_file)
    assert loaded == AppPreferences(theme_mode="dark", palette="teal")


def test_corrupt_or_tampered_preferences_sanitized(tmp_path: Path) -> None:
    pref_file = tmp_path / "preferences.json"
    pref_file.write_text(
        json.dumps(
            {
                "theme_mode": "invalid_theme",
                "palette": "unknown_palette",
                "recent_files": ["/secret/tax.pdf"],
                "passwords": ["hunter2"],
            }
        ),
        encoding="utf-8",
    )

    loaded = load_preferences(pref_file)
    assert loaded == AppPreferences(theme_mode="system", palette="indigo")

    save_preferences(loaded, pref_file)
    raw = json.loads(pref_file.read_text(encoding="utf-8"))
    assert "recent_files" not in raw
    assert "passwords" not in raw
