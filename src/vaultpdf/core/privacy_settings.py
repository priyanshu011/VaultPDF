"""Strict zero-trace local preferences storage (theme & palette only)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path

ALLOWED_THEMES: tuple[str, ...] = ("system", "light", "dark")
ALLOWED_PALETTES: tuple[str, ...] = ("indigo", "teal", "violet", "coral")


@dataclass
class AppPreferences:
    """UI appearance preferences—never stores file paths, history, or secrets."""

    theme_mode: str = "system"
    palette: str = "indigo"

    def normalized(self) -> AppPreferences:
        """Return a sanitized copy falling back to safe defaults on unknown values."""
        theme = self.theme_mode if self.theme_mode in ALLOWED_THEMES else "system"
        palette = self.palette if self.palette in ALLOWED_PALETTES else "indigo"
        return AppPreferences(theme_mode=theme, palette=palette)


def default_preferences_path() -> Path:
    """Return the local AppData path used solely for appearance preferences."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return base / "VaultPDF" / "preferences.json"


def load_preferences(path: Path | None = None) -> AppPreferences:
    """Load validated appearance preferences, returning defaults if missing or invalid."""
    target = path or default_preferences_path()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError):
        return AppPreferences()

    if not isinstance(raw, dict):
        return AppPreferences()

    return AppPreferences(
        theme_mode=str(raw.get("theme_mode", "system")),
        palette=str(raw.get("palette", "indigo")),
    ).normalized()


def save_preferences(prefs: AppPreferences, path: Path | None = None) -> Path:
    """Persist only theme_mode and palette—explicitly dropping any other fields."""
    target = path or default_preferences_path()
    clean = prefs.normalized()
    payload = {
        "theme_mode": clean.theme_mode,
        "palette": clean.palette,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target
