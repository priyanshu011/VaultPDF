"""Right Material 3 Export, Privacy & Security side sheet."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from ...core.models import ImagePageFit
from ..icons import make_icon
from ..theme import M3Tokens, resolve_tokens
from .m3_controls import M3Button, M3IconButton, M3Switch


class ExportSheet(QWidget):
    """Right panel exposing metadata scrub, AES-256 encryption, bookmarks, and merge CTA."""

    mergeRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ExportSheet")
        self.setFixedWidth(316)
        self._tokens = resolve_tokens("light", "indigo")
        self._page_count = 0
        self._doc_count = 0
        self._is_merging = False

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(14)

        heading = QLabel("Privacy & Export", self)
        heading.setObjectName("TitleMedium")
        root.addWidget(heading)

        # Card 1: Privacy & Output Security
        sec_card = QFrame(self)
        sec_card.setObjectName("M3Card")
        sec_layout = QVBoxLayout(sec_card)
        sec_layout.setContentsMargins(14, 14, 14, 14)
        sec_layout.setSpacing(14)

        self._strip_meta_sw = M3Switch(checked=True, parent=sec_card)
        sec_layout.addLayout(
            self._build_toggle_row(
                title="Strip Hidden Metadata",
                subtitle="Clears Author, Creator, dates & XMP",
                switch=self._strip_meta_sw,
                parent=sec_card,
            )
        )

        self._bookmarks_sw = M3Switch(checked=True, parent=sec_card)
        sec_layout.addLayout(
            self._build_toggle_row(
                title="Auto-Bookmarks",
                subtitle="Creates outline entry per source file",
                switch=self._bookmarks_sw,
                parent=sec_card,
            )
        )

        self._encrypt_sw = M3Switch(checked=False, parent=sec_card)
        self._encrypt_sw.toggled.connect(self._on_encrypt_toggled)
        sec_layout.addLayout(
            self._build_toggle_row(
                title="Encrypt Output (AES-256)",
                subtitle="Require password to open merged PDF",
                switch=self._encrypt_sw,
                parent=sec_card,
            )
        )

        # Collapsible password fields
        self._pw_box = QWidget(sec_card)
        self._pw_box.setVisible(False)
        self._pw_box.setStyleSheet("background: transparent;")
        pw_layout = QVBoxLayout(self._pw_box)
        pw_layout.setContentsMargins(0, 2, 0, 0)
        pw_layout.setSpacing(8)

        pw_row = QHBoxLayout()
        pw_row.setSpacing(6)
        self._pw_edit = QLineEdit(self._pw_box)
        self._pw_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw_edit.setPlaceholderText("Output password")
        self._pw_edit.textChanged.connect(self._validate_passwords)
        pw_row.addWidget(self._pw_edit, 1)

        self._eye_btn = M3IconButton(size=32, parent=self._pw_box)
        self._eye_btn.setCheckable(True)
        self._eye_btn.setToolTip("Show / Hide password")
        self._eye_btn.toggled.connect(self._toggle_password_visibility)
        pw_row.addWidget(self._eye_btn)
        pw_layout.addLayout(pw_row)

        self._pw_confirm = QLineEdit(self._pw_box)
        self._pw_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw_confirm.setPlaceholderText("Confirm password")
        self._pw_confirm.textChanged.connect(self._validate_passwords)
        pw_layout.addWidget(self._pw_confirm)

        self._pw_err = QLabel("", self._pw_box)
        self._pw_err.setObjectName("ErrorText")
        self._pw_err.setWordWrap(True)
        self._pw_err.setVisible(False)
        pw_layout.addWidget(self._pw_err)

        sec_layout.addWidget(self._pw_box)
        root.addWidget(sec_card)

        # Card 2: Image Page Fit
        layout_card = QFrame(self)
        layout_card.setObjectName("M3Card")
        layout_v = QVBoxLayout(layout_card)
        layout_v.setContentsMargins(14, 12, 14, 14)
        layout_v.setSpacing(8)

        fit_title = QLabel("Image Page Sizing", layout_card)
        fit_title.setStyleSheet("font-weight: 600; font-size: 13px; background: transparent;")
        layout_v.addWidget(fit_title)

        fit_sub = QLabel(
            "Controls how PNG, JPG, WebP, or TIFF pages size relative to PDFs.",
            layout_card,
        )
        fit_sub.setObjectName("BodyMuted")
        fit_sub.setWordWrap(True)
        layout_v.addWidget(fit_sub)

        self._fit_combo = QComboBox(layout_card)
        self._fit_combo.addItem("Fit to A4", ImagePageFit.FIT_A4)
        self._fit_combo.addItem("Fit to US Letter", ImagePageFit.FIT_LETTER)
        self._fit_combo.addItem("Match First PDF", ImagePageFit.MATCH_FIRST_PDF)
        self._fit_combo.addItem("Original Image DPI", ImagePageFit.ORIGINAL_DPI)
        layout_v.addWidget(self._fit_combo)
        root.addWidget(layout_card)

        root.addStretch(1)

        # Summary & CTA card
        cta_card = QFrame(self)
        cta_card.setObjectName("M3ElevatedCard")
        cta_layout = QVBoxLayout(cta_card)
        cta_layout.setContentsMargins(14, 14, 14, 14)
        cta_layout.setSpacing(10)

        self._summary_lbl = QLabel("0 pages from 0 files", cta_card)
        self._summary_lbl.setStyleSheet("font-weight: 600; font-size: 14px; background: transparent;")
        cta_layout.addWidget(self._summary_lbl)

        trace_lbl = QLabel("Strictly offline in RAM • Zero temp files", cta_card)
        trace_lbl.setObjectName("BodyMuted")
        cta_layout.addWidget(trace_lbl)

        self._progress = QProgressBar(cta_card)
        self._progress.setVisible(False)
        cta_layout.addWidget(self._progress)

        self._merge_btn = M3Button("Merge & Save PDF", variant="filled", parent=cta_card)
        self._merge_btn.setMinimumHeight(46)
        self._merge_btn.setToolTip("Merge pages and save output PDF (Ctrl+S)")
        self._merge_btn.clicked.connect(self._on_merge_clicked)
        cta_layout.addWidget(self._merge_btn)

        root.addWidget(cta_card)
        self._refresh_cta_state()
        self.set_tokens(self._tokens)

    def _build_toggle_row(
        self,
        title: str,
        subtitle: str,
        switch: M3Switch,
        parent: QWidget,
    ) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)

        col = QVBoxLayout()
        col.setSpacing(2)
        t_lbl = QLabel(title, parent)
        t_lbl.setStyleSheet("font-weight: 600; font-size: 13px; background: transparent;")
        s_lbl = QLabel(subtitle, parent)
        s_lbl.setObjectName("BodyMuted")
        s_lbl.setWordWrap(True)
        col.addWidget(t_lbl)
        col.addWidget(s_lbl)
        row.addLayout(col, 1)
        row.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _on_encrypt_toggled(self, checked: bool) -> None:
        self._pw_box.setVisible(checked)
        if not checked:
            self._pw_edit.clear()
            self._pw_confirm.clear()
            self._pw_err.setVisible(False)
        self._validate_passwords()

    def _toggle_password_visibility(self, visible: bool) -> None:
        mode = QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        self._pw_edit.setEchoMode(mode)
        self._pw_confirm.setEchoMode(mode)

    def _validate_passwords(self) -> bool:
        if not self._encrypt_sw.isChecked():
            self._pw_err.setVisible(False)
            self._refresh_cta_state()
            return True

        pw = self._pw_edit.text()
        confirm = self._pw_confirm.text()
        msg = ""
        if not pw:
            msg = "Enter a password for AES-256 encryption."
        elif pw != confirm:
            msg = "Passwords do not match."

        self._pw_err.setText(msg)
        self._pw_err.setVisible(bool(msg) and (bool(pw) or bool(confirm)))
        self._refresh_cta_state()
        return not msg

    def _on_merge_clicked(self) -> None:
        if self._encrypt_sw.isChecked() and not self._validate_passwords():
            self._pw_err.setText("Enter matching passwords before merging.")
            self._pw_err.setVisible(True)
            self._pw_edit.setFocus()
            return
        self.mergeRequested.emit()

    def set_summary(self, page_count: int, doc_count: int) -> None:
        """Update active page and document counters."""
        self._page_count = page_count
        self._doc_count = doc_count
        p_noun = "page" if page_count == 1 else "pages"
        d_noun = "file" if doc_count == 1 else "files"
        self._summary_lbl.setText(f"{page_count} {p_noun} from {doc_count} {d_noun}")
        self._refresh_cta_state()

    def set_merging(self, merging: bool, current: int = 0, total: int = 0) -> None:
        """Toggle progress state during background merge."""
        self._is_merging = merging
        self._progress.setVisible(merging)
        if merging and total > 0:
            self._progress.setMaximum(total)
            self._progress.setValue(current)
            self._merge_btn.setText(f"Merging {current}/{total}...")
        else:
            self._merge_btn.setText("Merge & Save PDF")
        self._refresh_cta_state()

    def _refresh_cta_state(self) -> None:
        pw_ok = True
        if self._encrypt_sw.isChecked():
            pw = self._pw_edit.text()
            pw_ok = bool(pw) and pw == self._pw_confirm.text()
        self._merge_btn.setEnabled(self._page_count > 0 and not self._is_merging and pw_ok)

    @property
    def strip_metadata(self) -> bool:
        return self._strip_meta_sw.isChecked()

    @strip_metadata.setter
    def strip_metadata(self, value: bool) -> None:
        self._strip_meta_sw.setChecked(value)

    @property
    def create_bookmarks(self) -> bool:
        return self._bookmarks_sw.isChecked()

    @create_bookmarks.setter
    def create_bookmarks(self, value: bool) -> None:
        self._bookmarks_sw.setChecked(value)

    @property
    def output_password(self) -> str | None:
        if not self._encrypt_sw.isChecked():
            return None
        pw = self._pw_edit.text()
        return pw if pw else None

    @property
    def image_fit(self) -> ImagePageFit:
        data = self._fit_combo.currentData()
        return data if isinstance(data, ImagePageFit) else ImagePageFit.FIT_A4

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self._strip_meta_sw.set_tokens(tokens)
        self._bookmarks_sw.set_tokens(tokens)
        self._encrypt_sw.set_tokens(tokens)
        self._merge_btn.set_tokens(tokens)
        self._merge_btn.setIcon(make_icon("merge", tokens.on_primary, 18))
        self._eye_btn.set_tokens(tokens)
        self._eye_btn.setIcon(make_icon("eye", tokens.on_surface_variant, 18))
