"""VaultPDF desktop application entry point."""

from __future__ import annotations

import ctypes
from pathlib import Path
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow


def _set_windows_app_id() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VaultPDF.OfflineMerger.1")
        except Exception:
            pass


def _resolve_icon_path() -> Path | None:
    candidates = [
        Path(__file__).resolve().parents[2] / "assets" / "vaultpdf.ico",
        Path(getattr(sys, "_MEIPASS", "")) / "assets" / "vaultpdf.ico",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    """Initialize Qt, load Material 3 window, and process any files passed on CLI."""
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("VaultPDF")
    app.setOrganizationName("VaultPDF")

    icon_path = _resolve_icon_path()
    if icon_path is not None:
        app.setWindowIcon(QIcon(str(icon_path)))

    win = MainWindow()
    win.show()

    initial_files = [Path(arg) for arg in sys.argv[1:] if Path(arg).is_file()]
    if initial_files:
        win.add_paths(initial_files)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
