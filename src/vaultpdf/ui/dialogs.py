"""Material 3 dialogs: encrypted PDF unlock, high-DPI page preview lightbox, and privacy info."""

from __future__ import annotations

import importlib.metadata
import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.models import PageItem, SourceDocument
from ..core.pdf_engine import render_page_rgba
from ..core.privacy_settings import default_preferences_path
from .icons import make_icon
from .theme import M3Tokens
from .widgets.m3_controls import M3Button, M3IconButton


class UnlockPdfDialog(QDialog):
    """Modal Material 3 prompt to unlock a password-protected PDF strictly in RAM."""

    def __init__(
        self,
        filename: str,
        tokens: M3Tokens,
        error_message: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Unlock Protected PDF")
        self.setModal(True)
        self.setMinimumWidth(420)
        self._tokens = tokens

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(12)
        badge = QLabel(self)
        badge.setFixedSize(42, 42)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            f"background-color: {tokens.primary_container}; border-radius: 12px;"
        )
        badge.setPixmap(make_icon("lock", tokens.on_primary_container, 22).pixmap(22, 22))
        head.addWidget(badge)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Password Required", self)
        title.setObjectName("TitleMedium")
        sub = QLabel(f"Enter the password to unlock '{filename}' in memory.", self)
        sub.setObjectName("BodyMuted")
        sub.setWordWrap(True)
        title_col.addWidget(title)
        title_col.addWidget(sub)
        head.addLayout(title_col, 1)
        root.addLayout(head)

        pw_row = QHBoxLayout()
        pw_row.setSpacing(6)
        self._pw_edit = QLineEdit(self)
        self._pw_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw_edit.setPlaceholderText("PDF password")
        self._pw_edit.returnPressed.connect(self.accept)
        pw_row.addWidget(self._pw_edit, 1)

        self._eye_btn = M3IconButton(size=34, parent=self)
        self._eye_btn.setCheckable(True)
        self._eye_btn.set_tokens(tokens)
        self._eye_btn.setIcon(make_icon("eye", tokens.on_surface_variant, 18))
        self._eye_btn.toggled.connect(self._toggle_eye)
        pw_row.addWidget(self._eye_btn)
        root.addLayout(pw_row)

        self._err_lbl = QLabel(error_message or "", self)
        self._err_lbl.setObjectName("ErrorText")
        self._err_lbl.setWordWrap(True)
        self._err_lbl.setVisible(bool(error_message))
        root.addWidget(self._err_lbl)

        note = QLabel(
            "Your password is kept strictly in RAM for this session and is never saved to disk.",
            self,
        )
        note.setObjectName("BodyMuted")
        note.setWordWrap(True)
        root.addWidget(note)

        btns = QHBoxLayout()
        btns.addStretch(1)
        skip_btn = M3Button("Skip File", variant="outlined", parent=self)
        skip_btn.set_tokens(tokens)
        skip_btn.clicked.connect(self.reject)
        btns.addWidget(skip_btn)

        unlock_btn = M3Button("Unlock", variant="filled", parent=self)
        unlock_btn.set_tokens(tokens)
        unlock_btn.setDefault(True)
        unlock_btn.clicked.connect(self.accept)
        btns.addWidget(unlock_btn)
        root.addLayout(btns)

        self._pw_edit.setFocus()

    def _toggle_eye(self, checked: bool) -> None:
        self._pw_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )

    @property
    def password(self) -> str:
        return self._pw_edit.text()

    @staticmethod
    def prompt_password(
        filename: str,
        tokens: M3Tokens,
        error_message: str | None = None,
        parent: QWidget | None = None,
    ) -> str | None:
        """Show modal dialog and return password or None if user skips."""
        dlg = UnlockPdfDialog(filename, tokens, error_message, parent)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.password
        return None


class PagePreviewDialog(QDialog):
    """High-resolution zoomable in-memory lightbox for inspecting any page."""

    rotateRequested = Signal(str, int)

    def __init__(
        self,
        pages: list[PageItem],
        sources: dict[str, SourceDocument],
        start_index: int,
        tokens: M3Tokens,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Page Preview")
        self.resize(880, 740)
        self._pages = pages
        self._sources = sources
        self._idx = max(0, min(start_index, len(pages) - 1))
        self._tokens = tokens
        self._zoom = 1.0
        self._current_pm: QPixmap | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(12)

        # Toolbar
        bar = QHBoxLayout()
        bar.setSpacing(8)

        self._title_lbl = QLabel("", self)
        self._title_lbl.setObjectName("TitleMedium")
        bar.addWidget(self._title_lbl, 1)

        self._rot_l_btn = M3IconButton(variant="tonal", size=34, parent=self)
        self._rot_l_btn.setToolTip("Rotate counter-clockwise")
        self._rot_l_btn.set_tokens(tokens)
        self._rot_l_btn.setIcon(make_icon("rotate_left", tokens.on_secondary_container, 18))
        self._rot_l_btn.clicked.connect(lambda: self._rotate_current(-90))
        bar.addWidget(self._rot_l_btn)

        self._rot_r_btn = M3IconButton(variant="tonal", size=34, parent=self)
        self._rot_r_btn.setToolTip("Rotate clockwise")
        self._rot_r_btn.set_tokens(tokens)
        self._rot_r_btn.setIcon(make_icon("rotate_right", tokens.on_secondary_container, 18))
        self._rot_r_btn.clicked.connect(lambda: self._rotate_current(90))
        bar.addWidget(self._rot_r_btn)

        zoom_out = M3Button("-", variant="outlined", parent=self)
        zoom_out.set_tokens(tokens)
        zoom_out.setFixedWidth(40)
        zoom_out.clicked.connect(lambda: self._set_zoom(self._zoom * 0.8))
        bar.addWidget(zoom_out)

        fit_btn = M3Button("Fit", variant="tonal", parent=self)
        fit_btn.set_tokens(tokens)
        fit_btn.clicked.connect(lambda: self._set_zoom(1.0))
        bar.addWidget(fit_btn)

        zoom_in = M3Button("+", variant="outlined", parent=self)
        zoom_in.set_tokens(tokens)
        zoom_in.setFixedWidth(40)
        zoom_in.clicked.connect(lambda: self._set_zoom(self._zoom * 1.25))
        bar.addWidget(zoom_in)

        self._prev_btn = M3IconButton(variant="tonal", size=34, parent=self)
        self._prev_btn.set_tokens(tokens)
        self._prev_btn.setIcon(make_icon("left", tokens.on_secondary_container, 18))
        self._prev_btn.clicked.connect(lambda: self._step(-1))
        bar.addWidget(self._prev_btn)

        self._next_btn = M3IconButton(variant="tonal", size=34, parent=self)
        self._next_btn.set_tokens(tokens)
        self._next_btn.setIcon(make_icon("right", tokens.on_secondary_container, 18))
        self._next_btn.clicked.connect(lambda: self._step(1))
        bar.addWidget(self._next_btn)

        close_btn = M3Button("Close", variant="filled", parent=self)
        close_btn.set_tokens(tokens)
        close_btn.clicked.connect(self.accept)
        bar.addWidget(close_btn)
        root.addLayout(bar)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet(
            f"background-color: {tokens.surface_container_low}; border-radius: 16px;"
        )
        self._img_lbl = QLabel(self._scroll)
        self._img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_lbl.setContentsMargins(16, 16, 16, 16)
        self._scroll.setWidget(self._img_lbl)
        root.addWidget(self._scroll, 1)

        self._render_current()

    def _step(self, delta: int) -> None:
        nxt = self._idx + delta
        if 0 <= nxt < len(self._pages):
            self._idx = nxt
            self._zoom = 1.0
            self._render_current()

    def _rotate_current(self, delta_deg: int) -> None:
        item = self._pages[self._idx]
        self._pages[self._idx] = item.rotated(delta_deg)
        self.rotateRequested.emit(item.uid, delta_deg)
        self._render_current()

    def _set_zoom(self, zoom: float) -> None:
        self._zoom = max(0.35, min(3.0, zoom))
        self._update_pixmap_scale()

    def _render_current(self) -> None:
        item = self._pages[self._idx]
        src = self._sources[item.source_id]
        rot_text = f" • {item.rotation_deg}°" if item.rotation_deg else ""
        self._title_lbl.setText(
            f"#{self._idx + 1} of {len(self._pages)} — {src.display_name} (Source p.{item.source_page_index + 1}){rot_text}"
        )
        self._prev_btn.setEnabled(self._idx > 0)
        self._next_btn.setEnabled(self._idx < len(self._pages) - 1)

        rgba, w, h = render_page_rgba(src, item.source_page_index, item.rotation_deg, max_px=1500)
        img = QImage(rgba, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        self._current_pm = QPixmap.fromImage(img)
        self._update_pixmap_scale()

    def _update_pixmap_scale(self) -> None:
        if self._current_pm is None or self._current_pm.isNull():
            return
        vp = self._scroll.viewport().size()
        base_w = max(320, vp.width() - 40)
        base_h = max(320, vp.height() - 40)
        target_w = round(base_w * self._zoom)
        target_h = round(base_h * self._zoom)
        scaled = self._current_pm.scaled(
            target_w,
            target_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._img_lbl.setPixmap(scaled)


class PrivacyInfoDialog(QDialog):
    """Transparent overview of VaultPDF's offline architecture and zero-trace disk behavior."""

    def __init__(self, tokens: M3Tokens, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("VaultPDF Privacy Guarantee")
        self.setMinimumWidth(500)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(12)
        badge = QLabel(self)
        badge.setFixedSize(44, 44)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            f"background-color: {tokens.primary_container}; border-radius: 14px;"
        )
        badge.setPixmap(make_icon("shield", tokens.on_primary_container, 24).pixmap(24, 24))
        head.addWidget(badge)

        col = QVBoxLayout()
        col.setSpacing(2)
        title = QLabel("100% Local & Zero-Trace Architecture", self)
        title.setObjectName("TitleMedium")
        sub = QLabel("Designed so personal documents never leave your Windows device.", self)
        sub.setObjectName("BodyMuted")
        col.addWidget(title)
        col.addWidget(sub)
        head.addLayout(col, 1)
        root.addLayout(head)

        card = QFrame(self)
        card.setObjectName("M3Card")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(16, 14, 16, 14)
        c_layout.setSpacing(8)
        bullets = [
            "• Pure Native Qt Desktop App: zero local web server, zero browser engine, and zero outbound network requests.",
            "• Strict In-Memory Processing: page thumbnails, encrypted PDF unlocks, image conversions, and merging run solely in RAM.",
            "• Zero-Trace Disk Behavior: no recent-file history, no thumbnail cache, and no passwords are saved to disk.",
            "• Metadata Scrub & AES-256: optional removal of /Info + XMP streams and strong AES-256 encryption on output PDFs.",
        ]
        for line in bullets:
            lbl = QLabel(line, card)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("background: transparent; font-size: 13px;")
            c_layout.addWidget(lbl)
        root.addWidget(card)

        pref_path = default_preferences_path()
        try:
            pref_text = pref_path.read_text(encoding="utf-8").strip() if pref_path.exists() else "(not created yet)"
            if pref_path.exists():
                pref_text = json.dumps(json.loads(pref_text))
        except OSError:
            pref_text = "(unreadable)"

        libs = ", ".join(
            f"{pkg} {_pkg_ver(pkg)}"
            for pkg in ("PySide6", "pypdf", "pypdfium2", "Pillow")
        )
        details = QLabel(
            f"Preferences file (theme & palette only): {pref_path}\n"
            f"Current contents: {pref_text}\n"
            f"Local libraries: {libs}",
            self,
        )
        details.setObjectName("BodyMuted")
        details.setWordWrap(True)
        root.addWidget(details)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        ok_btn = M3Button("Got it", variant="filled", parent=self)
        ok_btn.set_tokens(tokens)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        root.addLayout(btn_row)


def _pkg_ver(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "installed"
