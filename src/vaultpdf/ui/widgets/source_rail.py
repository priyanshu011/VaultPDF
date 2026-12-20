"""Left Material 3 Source Document Queue panel with inline page-range filtering."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.models import SourceDocument, SourceKind
from ...core.page_ranges import PageRangeError, format_page_summary, parse_page_range
from ..icons import make_icon
from ..theme import DOC_ACCENTS, M3Tokens, resolve_tokens
from .m3_controls import M3Button, M3IconButton


def _format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


class _AccentDot(QWidget):
    """Small circular document color badge."""

    def __init__(self, hex_color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(hex_color)
        self.setFixedSize(10, 10)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(self._color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, 10, 10)
        painter.end()


class SourceFileCard(QFrame):
    """Material 3 card representing one source document in the merge queue."""

    moveUpRequested = Signal(str)
    moveDownRequested = Signal(str)
    removeRequested = Signal(str)
    pageRangeApplied = Signal(str, str)

    def __init__(
        self,
        doc: SourceDocument,
        active_page_count: int,
        can_move_up: bool,
        can_move_down: bool,
        tokens: M3Tokens,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("M3Card")
        self._doc = doc
        self._tokens = tokens

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)

        # Row 1: Dot + filename + kind chip
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        accent_hex = DOC_ACCENTS[doc.accent_index % len(DOC_ACCENTS)]
        top_row.addWidget(_AccentDot(accent_hex, self))

        name_lbl = QLabel(doc.display_name, self)
        name_lbl.setToolTip(f"{doc.path}\n{doc.total_pages} page(s) • {_format_bytes(doc.size_bytes)}")
        name_lbl.setStyleSheet("font-weight: 600; font-size: 13px; background: transparent;")
        name_lbl.setMinimumWidth(80)
        fm = name_lbl.fontMetrics()
        name_lbl.setText(fm.elidedText(doc.display_name, Qt.TextElideMode.ElideMiddle, 155))
        top_row.addWidget(name_lbl, 1)

        kind_text = "PDF" if doc.kind == SourceKind.PDF else "IMG"
        if doc.is_encrypted and not doc.is_locked:
            kind_text = "PDF 🔓"
        kind_chip = QLabel(kind_text, self)
        kind_chip.setObjectName("TonalBadge")
        top_row.addWidget(kind_chip)
        root.addLayout(top_row)

        # Row 2: page count summary + reorder / remove controls
        mid_row = QHBoxLayout()
        mid_row.setSpacing(4)
        summary = f"{format_page_summary(active_page_count, doc.total_pages)} • {_format_bytes(doc.size_bytes)}"
        summary_lbl = QLabel(summary, self)
        summary_lbl.setObjectName("BodyMuted")
        mid_row.addWidget(summary_lbl, 1)

        self._up_btn = M3IconButton(size=28, parent=self)
        self._up_btn.setToolTip("Move document up")
        self._up_btn.setEnabled(can_move_up)
        self._up_btn.clicked.connect(lambda: self.moveUpRequested.emit(doc.id))
        mid_row.addWidget(self._up_btn)

        self._down_btn = M3IconButton(size=28, parent=self)
        self._down_btn.setToolTip("Move document down")
        self._down_btn.setEnabled(can_move_down)
        self._down_btn.clicked.connect(lambda: self.moveDownRequested.emit(doc.id))
        mid_row.addWidget(self._down_btn)

        self._del_btn = M3IconButton(size=28, parent=self)
        self._del_btn.setToolTip("Remove document")
        self._del_btn.clicked.connect(lambda: self.removeRequested.emit(doc.id))
        mid_row.addWidget(self._del_btn)
        root.addLayout(mid_row)

        # Row 3: Page range input + Apply
        if doc.total_pages > 1 or doc.page_range_expr.strip().lower() != "all":
            range_row = QHBoxLayout()
            range_row.setSpacing(6)
            self._range_edit = QLineEdit(doc.page_range_expr, self)
            self._range_edit.setPlaceholderText("e.g. 1-3, 5 or all")
            self._range_edit.setToolTip("Filter pages (e.g. 1-3, 5 or all)")
            self._range_edit.returnPressed.connect(self._on_apply_range)
            range_row.addWidget(self._range_edit, 1)

            self._apply_btn = M3Button("Apply", variant="tonal", parent=self)
            self._apply_btn.setMinimumHeight(30)
            self._apply_btn.setFixedHeight(30)
            self._apply_btn.clicked.connect(self._on_apply_range)
            range_row.addWidget(self._apply_btn)
            root.addLayout(range_row)

            self._err_lbl = QLabel("", self)
            self._err_lbl.setObjectName("ErrorText")
            self._err_lbl.setWordWrap(True)
            self._err_lbl.setVisible(False)
            root.addWidget(self._err_lbl)
        else:
            self._range_edit = None
            self._apply_btn = None
            self._err_lbl = None

        self.set_tokens(tokens)

    def _on_apply_range(self) -> None:
        if self._range_edit is None or self._err_lbl is None:
            return
        expr = self._range_edit.text().strip() or "all"
        try:
            parse_page_range(expr, self._doc.total_pages)
        except PageRangeError as exc:
            self._range_edit.setProperty("invalid", True)
            self._range_edit.style().unpolish(self._range_edit)
            self._range_edit.style().polish(self._range_edit)
            self._err_lbl.setText(str(exc))
            self._err_lbl.setVisible(True)
            return

        self._range_edit.setProperty("invalid", False)
        self._range_edit.style().unpolish(self._range_edit)
        self._range_edit.style().polish(self._range_edit)
        self._err_lbl.setVisible(False)
        self.pageRangeApplied.emit(self._doc.id, expr)

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Refresh icon colors on theme/palette change."""
        self._tokens = tokens
        self._up_btn.set_tokens(tokens)
        self._up_btn.setIcon(make_icon("up", tokens.on_surface_variant, 16))
        self._down_btn.set_tokens(tokens)
        self._down_btn.setIcon(make_icon("down", tokens.on_surface_variant, 16))
        self._del_btn.set_tokens(tokens)
        self._del_btn.setIcon(make_icon("close", tokens.error, 16))
        if self._apply_btn is not None:
            self._apply_btn.set_tokens(tokens)


class SourceRail(QWidget):
    """Left sidebar listing loaded PDF and image documents."""

    addFilesRequested = Signal()
    moveSourceUp = Signal(str)
    moveSourceDown = Signal(str)
    removeSource = Signal(str)
    pageRangeApplied = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SideRail")
        self.setMinimumWidth(272)
        self.setMaximumWidth(315)
        self._tokens = resolve_tokens("light", "indigo")
        self._cards: list[SourceFileCard] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 16, 14, 14)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("Documents", self)
        title.setObjectName("TitleMedium")
        header.addWidget(title)

        self._count_badge = QLabel("0", self)
        self._count_badge.setObjectName("TonalBadge")
        header.addWidget(self._count_badge)
        header.addStretch(1)

        self._add_btn = M3IconButton(variant="tonal", size=34, parent=self)
        self._add_btn.setToolTip("Add PDFs or Images (Ctrl+O)")
        self._add_btn.clicked.connect(self.addFilesRequested.emit)
        header.addWidget(self._add_btn)
        root.addLayout(header)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._container = QWidget(self._scroll)
        self._container.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(0, 0, 2, 0)
        self._list_layout.setSpacing(10)

        self._empty_lbl = QLabel(
            "Added PDFs and images appear here.\n\nFilter page ranges or reorder whole documents anytime.",
            self._container,
        )
        self._empty_lbl.setObjectName("BodyMuted")
        self._empty_lbl.setWordWrap(True)
        self._empty_lbl.setContentsMargins(4, 12, 4, 12)
        self._list_layout.addWidget(self._empty_lbl)
        self._list_layout.addStretch(1)

        self._scroll.setWidget(self._container)
        root.addWidget(self._scroll, 1)

        self.set_tokens(self._tokens)

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self._add_btn.set_tokens(tokens)
        self._add_btn.setIcon(make_icon("add", tokens.on_secondary_container, 18))
        for card in self._cards:
            card.set_tokens(tokens)

    def set_documents(
        self,
        docs: list[SourceDocument],
        active_counts: dict[str, int],
    ) -> None:
        """Rebuild the source document queue list."""
        for card in self._cards:
            self._list_layout.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

        self._count_badge.setText(str(len(docs)))
        self._empty_lbl.setVisible(len(docs) == 0)

        for idx, doc in enumerate(docs):
            card = SourceFileCard(
                doc=doc,
                active_page_count=active_counts.get(doc.id, 0),
                can_move_up=idx > 0,
                can_move_down=idx < len(docs) - 1,
                tokens=self._tokens,
                parent=self._container,
            )
            card.moveUpRequested.connect(self.moveSourceUp.emit)
            card.moveDownRequested.connect(self.moveSourceDown.emit)
            card.removeRequested.connect(self.removeSource.emit)
            card.pageRangeApplied.connect(self.pageRangeApplied.emit)
            self._list_layout.insertWidget(idx, card)
            self._cards.append(card)
