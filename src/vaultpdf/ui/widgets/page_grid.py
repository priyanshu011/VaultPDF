"""Central Material 3 Visual Page Organizer with async RAM-only thumbnails and drag-and-drop."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import (
    QMimeData,
    QObject,
    QPoint,
    QRect,
    QRunnable,
    Qt,
    QThreadPool,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDrag,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QImage,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...core.models import PageItem, SourceDocument
from ...core.pdf_engine import is_supported_file, render_page_rgba
from ..icons import make_icon
from ..theme import DOC_ACCENTS, M3Tokens, resolve_tokens
from .m3_controls import M3Button, M3IconButton

MIME_PAGE_UID = "application/x-vaultpdf-page-uid"
MAX_RAM_THUMBS = 400


class _ThumbSignals(QObject):
    rendered = Signal(object, bytes, int, int)


class _ThumbnailRunnable(QRunnable):
    """Background worker rendering a single page into RGBA bytes strictly in RAM."""

    def __init__(
        self,
        key: tuple[str, int, int, int],
        source: SourceDocument,
        page_index: int,
        rotation_deg: int,
        max_px: int,
        signals: _ThumbSignals,
    ) -> None:
        super().__init__()
        self.key = key
        self.source = source
        self.page_index = page_index
        self.rotation_deg = rotation_deg
        self.max_px = max_px
        self.signals = signals

    def run(self) -> None:
        try:
            rgba, w, h = render_page_rgba(
                self.source,
                self.page_index,
                self.rotation_deg,
                self.max_px,
            )
            self.signals.rendered.emit(self.key, rgba, w, h)
        except Exception:
            self.signals.rendered.emit(self.key, b"", 0, 0)


class _Dot(QWidget):
    def __init__(self, hex_color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(hex_color)
        self.setFixedSize(9, 9)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setBrush(self._color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(0, 0, 9, 9)
        p.end()


class PageCardWidget(QFrame):
    """Material 3 thumbnail card representing one page in the merge order."""

    clicked = Signal(str)
    rotateRequested = Signal(str, int)
    previewRequested = Signal(str)
    removeRequested = Signal(str)

    def __init__(
        self,
        item: PageItem,
        source: SourceDocument,
        display_index: int,
        card_width: int,
        tokens: M3Tokens,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PageCard")
        self.item = item
        self.source = source
        self._tokens = tokens
        self._drag_start: QPoint | None = None
        self._card_width = card_width
        self._selected = False

        thumb_h = max(145, round(card_width * 1.15))
        card_h = thumb_h + 78
        self.setFixedSize(card_width, card_h)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        # Header row: color dot + doc name/page + sequence badge
        top = QHBoxLayout()
        top.setSpacing(6)
        accent = DOC_ACCENTS[source.accent_index % len(DOC_ACCENTS)]
        top.addWidget(_Dot(accent, self))

        title_lbl = QLabel(self)
        title_lbl.setStyleSheet("font-size: 11px; font-weight: 600; background: transparent;")
        short_doc = title_lbl.fontMetrics().elidedText(
            source.display_name, Qt.TextElideMode.ElideMiddle, max(54, card_width - 95)
        )
        title_lbl.setText(f"{short_doc} • p.{item.source_page_index + 1}")
        title_lbl.setToolTip(f"Output #{display_index + 1} — {source.display_name} (Page {item.source_page_index + 1})")
        top.addWidget(title_lbl, 1)

        if item.rotation_deg != 0:
            rot_lbl = QLabel(f"{item.rotation_deg}°", self)
            rot_lbl.setObjectName("TonalBadge")
            top.addWidget(rot_lbl)
        else:
            seq_lbl = QLabel(f"#{display_index + 1}", self)
            seq_lbl.setObjectName("BodyMuted")
            top.addWidget(seq_lbl)

        root.addLayout(top)

        # Preview image box
        self._thumb_frame = QFrame(self)
        self._thumb_frame.setFixedHeight(thumb_h)
        self._thumb_lbl = QLabel("Rendering...", self._thumb_frame)
        self._thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb_lbl.setStyleSheet("font-size: 11px; background: transparent;")
        tf_layout = QVBoxLayout(self._thumb_frame)
        tf_layout.setContentsMargins(6, 6, 6, 6)
        tf_layout.addWidget(self._thumb_lbl)
        root.addWidget(self._thumb_frame)

        # Action row
        actions = QHBoxLayout()
        actions.setSpacing(2)
        self._rot_l_btn = M3IconButton(size=26, parent=self)
        self._rot_l_btn.setToolTip("Rotate counter-clockwise (Shift+R)")
        self._rot_l_btn.clicked.connect(lambda: self.rotateRequested.emit(self.item.uid, -90))
        actions.addWidget(self._rot_l_btn)

        self._rot_r_btn = M3IconButton(size=26, parent=self)
        self._rot_r_btn.setToolTip("Rotate clockwise (R)")
        self._rot_r_btn.clicked.connect(lambda: self.rotateRequested.emit(self.item.uid, 90))
        actions.addWidget(self._rot_r_btn)

        actions.addStretch(1)

        self._prev_btn = M3IconButton(size=26, parent=self)
        self._prev_btn.setToolTip("Full-size preview (Space)")
        self._prev_btn.clicked.connect(lambda: self.previewRequested.emit(self.item.uid))
        actions.addWidget(self._prev_btn)

        self._del_btn = M3IconButton(size=26, parent=self)
        self._del_btn.setToolTip("Remove page (Delete)")
        self._del_btn.clicked.connect(lambda: self.removeRequested.emit(self.item.uid))
        actions.addWidget(self._del_btn)
        root.addLayout(actions)

        self.set_tokens(tokens)

    def set_selected(self, selected: bool) -> None:
        if self._selected == selected:
            return
        self._selected = selected
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def set_pixmap(self, pixmap: QPixmap) -> None:
        if pixmap.isNull():
            self._thumb_lbl.setText("Preview unavailable")
            return
        box_w = max(40, self._card_width - 34)
        box_h = max(40, self._thumb_frame.height() - 12)
        scaled = pixmap.scaled(
            box_w,
            box_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._thumb_lbl.setText("")
        self._thumb_lbl.setPixmap(scaled)

    def set_tokens(self, tokens: M3Tokens) -> None:
        self._tokens = tokens
        self._thumb_frame.setStyleSheet(
            f"background-color: {tokens.surface_container_lowest}; border-radius: 10px;"
        )
        self._rot_l_btn.set_tokens(tokens)
        self._rot_l_btn.setIcon(make_icon("rotate_left", tokens.on_surface_variant, 15))
        self._rot_r_btn.set_tokens(tokens)
        self._rot_r_btn.setIcon(make_icon("rotate_right", tokens.on_surface_variant, 15))
        self._prev_btn.set_tokens(tokens)
        self._prev_btn.setIcon(make_icon("preview", tokens.primary, 15))
        self._del_btn.set_tokens(tokens)
        self._del_btn.setIcon(make_icon("close", tokens.error, 15))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.pos()
            self.clicked.emit(self.item.uid)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.previewRequested.emit(self.item.uid)
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if (
            self._drag_start is not None
            and (event.buttons() & Qt.MouseButton.LeftButton)
            and (event.pos() - self._drag_start).manhattanLength() >= QApplication.startDragDistance()
        ):
            self._start_drag()
            self._drag_start = None
        super().mouseMoveEvent(event)

    def _start_drag(self) -> None:
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(MIME_PAGE_UID, self.item.uid.encode("utf-8"))
        drag.setMimeData(mime)

        snap = self.grab()
        ghost = QPixmap(snap.size())
        ghost.fill(Qt.GlobalColor.transparent)
        painter = QPainter(ghost)
        painter.setOpacity(0.85)
        painter.drawPixmap(0, 0, snap)
        painter.end()
        drag.setPixmap(ghost)
        drag.setHotSpot(QPoint(snap.width() // 2, snap.height() // 2))
        drag.exec(Qt.DropAction.MoveAction)


class _GridBody(QWidget):
    """Scroll viewport container supporting visual drop-line painting for card reordering."""

    filesDropped = Signal(list)
    pageMoved = Signal(str, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setStyleSheet("background: transparent;")
        self._cards: list[PageCardWidget] = []
        self._drop_indicator_rect: QRect | None = None
        self._accent_color = QColor("#4355B9")
        self._cols = 1

    def set_cards(self, cards: list[PageCardWidget], cols: int) -> None:
        self._cards = cards
        self._cols = max(1, cols)

    def set_accent_color(self, hex_color: str) -> None:
        self._accent_color = QColor(hex_color)
        self.update()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasFormat(MIME_PAGE_UID):
            event.acceptProposedAction()
            return
        if _extract_supported_paths(mime):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasFormat(MIME_PAGE_UID):
            idx = self._compute_drop_index(event.position().toPoint())
            self._drop_indicator_rect = self._indicator_for_index(idx)
            self.update()
            event.acceptProposedAction()
            return
        if _extract_supported_paths(mime):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self._drop_indicator_rect = None
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self._drop_indicator_rect = None
        self.update()
        mime = event.mimeData()
        if mime.hasFormat(MIME_PAGE_UID):
            uid = bytes(mime.data(MIME_PAGE_UID)).decode("utf-8")
            target_idx = self._compute_drop_index(event.position().toPoint())
            self.pageMoved.emit(uid, target_idx)
            event.acceptProposedAction()
            return

        paths = _extract_supported_paths(mime)
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()
            return
        event.ignore()

    def _compute_drop_index(self, pos: QPoint) -> int:
        if not self._cards:
            return 0
        for idx, card in enumerate(self._cards):
            g = card.geometry()
            if pos.y() < g.top():
                return idx
            if g.top() <= pos.y() <= g.bottom():
                if pos.x() <= g.center().x():
                    return idx
                if idx + 1 < len(self._cards):
                    next_g = self._cards[idx + 1].geometry()
                    if next_g.top() == g.top() and pos.x() < next_g.center().x():
                        return idx + 1
                else:
                    return idx + 1
                if (idx + 1) % self._cols == 0:
                    return idx + 1
        return len(self._cards)

    def _indicator_for_index(self, idx: int) -> QRect | None:
        if not self._cards:
            return None
        if idx <= 0:
            g = self._cards[0].geometry()
            return QRect(max(2, g.left() - 8), g.top() + 8, 4, g.height() - 16)
        if idx >= len(self._cards):
            g = self._cards[-1].geometry()
            return QRect(g.right() + 4, g.top() + 8, 4, g.height() - 16)
        g = self._cards[idx].geometry()
        return QRect(max(2, g.left() - 8), g.top() + 8, 4, g.height() - 16)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self._drop_indicator_rect is not None:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setBrush(self._accent_color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(self._drop_indicator_rect, 2, 2)
            p.end()


class _DropzoneHero(QFrame):
    """Empty-state Material 3 drag-and-drop canvas."""

    filesDropped = Signal(list)
    addClicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DropzoneHero")
        self.setAcceptDrops(True)
        self._tokens = resolve_tokens("light", "indigo")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.setSpacing(14)

        self._emblem = QLabel(self)
        self._emblem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._emblem.setFixedSize(72, 72)
        outer.addWidget(self._emblem, 0, Qt.AlignmentFlag.AlignCenter)

        title = QLabel("Drop PDFs or Images Here", self)
        title.setObjectName("TitleLarge")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(title)

        sub = QLabel(
            "100% local processing in RAM — your documents never touch the internet.\n"
            "Supports PDFs (including password-protected), PNG, JPG, WebP, and TIFF.",
            self,
        )
        sub.setObjectName("BodyMuted")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        outer.addWidget(sub)

        self._add_btn = M3Button("Add PDFs or Images", variant="filled", parent=self)
        self._add_btn.setMinimumHeight(44)
        self._add_btn.clicked.connect(self.addClicked.emit)
        outer.addWidget(self._add_btn, 0, Qt.AlignmentFlag.AlignCenter)

        pills = QHBoxLayout()
        pills.setSpacing(8)
        pills.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for text in ("Zero Uploads", "Zero Temp Cache", "AES-256 & Metadata Scrub"):
            badge = QLabel(text, self)
            badge.setObjectName("PrivacyBadge")
            pills.addWidget(badge)
        outer.addLayout(pills)

        self.set_tokens(self._tokens)

    def set_tokens(self, tokens: M3Tokens) -> None:
        self._tokens = tokens
        self._add_btn.set_tokens(tokens)
        self._add_btn.setIcon(make_icon("add", tokens.on_primary, 18))
        self._emblem.setStyleSheet(
            f"background-color: {tokens.primary_container}; border-radius: 22px;"
        )
        self._emblem.setPixmap(make_icon("shield", tokens.on_primary_container, 36).pixmap(36, 36))

    def _set_drag_active(self, active: bool) -> None:
        self.setProperty("dragActive", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if _extract_supported_paths(event.mimeData()):
            self._set_drag_active(True)
            event.acceptProposedAction()
            return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self._set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self._set_drag_active(False)
        paths = _extract_supported_paths(event.mimeData())
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()
            return
        event.ignore()


class PageGridCanvas(QWidget):
    """Central organizer canvas switching between empty dropzone and visual page grid."""

    addFilesRequested = Signal()
    filesDropped = Signal(list)
    pageMoved = Signal(str, int)
    pageRotated = Signal(str, int)
    pageRemoved = Signal(str)
    pagePreviewRequested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._tokens = resolve_tokens("light", "indigo")
        self._sources: dict[str, SourceDocument] = {}
        self._pages: list[PageItem] = []
        self._cards: dict[str, PageCardWidget] = {}
        self._ordered_cards: list[PageCardWidget] = []
        self._selected_uid: str | None = None
        self._card_width = 192

        self._thumb_cache: OrderedDict[tuple[str, int, int, int], QPixmap] = OrderedDict()
        self._inflight: set[tuple[str, int, int, int]] = set()
        self._thumb_signals = _ThumbSignals()
        self._thumb_signals.rendered.connect(self._on_thumbnail_rendered)
        self._pool = QThreadPool.globalInstance()

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        # Toolbar strip above grid
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        title = QLabel("Visual Page Organizer", self)
        title.setObjectName("TitleMedium")
        toolbar.addWidget(title)

        self._count_chip = QLabel("0 pages", self)
        self._count_chip.setObjectName("TonalBadge")
        toolbar.addWidget(self._count_chip)

        tip = QLabel("Drag cards to reorder • Double-click to preview", self)
        tip.setObjectName("BodyMuted")
        toolbar.addWidget(tip)
        toolbar.addStretch(1)

        zoom_lbl = QLabel("Zoom", self)
        zoom_lbl.setObjectName("BodyMuted")
        toolbar.addWidget(zoom_lbl)

        self._zoom_slider = QSlider(Qt.Orientation.Horizontal, self)
        self._zoom_slider.setRange(154, 260)
        self._zoom_slider.setValue(self._card_width)
        self._zoom_slider.setFixedWidth(115)
        self._zoom_slider.setToolTip("Adjust page thumbnail card size")
        self._zoom_slider.valueChanged.connect(self._on_zoom_changed)
        toolbar.addWidget(self._zoom_slider)
        root.addLayout(toolbar)

        self._stack = QStackedWidget(self)
        root.addWidget(self._stack, 1)

        # Page 0: Empty hero dropzone
        self._hero = _DropzoneHero(self)
        self._hero.addClicked.connect(self.addFilesRequested.emit)
        self._hero.filesDropped.connect(self.filesDropped.emit)
        self._stack.addWidget(self._hero)

        # Page 1: Scrollable grid
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._body = _GridBody(self._scroll)
        self._body.filesDropped.connect(self.filesDropped.emit)
        self._body.pageMoved.connect(self.pageMoved.emit)

        self._grid_layout = QGridLayout(self._body)
        self._grid_layout.setContentsMargins(6, 6, 6, 48)
        self._grid_layout.setSpacing(14)
        self._grid_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        self._scroll.setWidget(self._body)
        self._stack.addWidget(self._scroll)
        self._stack.setCurrentIndex(0)

    def clear_cache(self) -> None:
        """Evict all in-memory rendered thumbnails."""
        self._thumb_cache.clear()
        self._inflight.clear()

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self._hero.set_tokens(tokens)
        self._body.set_accent_color(tokens.primary)
        for card in self._ordered_cards:
            card.set_tokens(tokens)

    def set_data(
        self,
        sources: dict[str, SourceDocument],
        pages: list[PageItem],
    ) -> None:
        """Rebuild the organizer grid from current sources and ordered PageItems."""
        self._sources = sources
        self._pages = list(pages)

        p_noun = "page" if len(pages) == 1 else "pages"
        self._count_chip.setText(f"{len(pages)} {p_noun}")

        if not pages:
            self._clear_cards()
            self._selected_uid = None
            self._stack.setCurrentIndex(0)
            return

        self._stack.setCurrentIndex(1)
        if self._selected_uid not in {p.uid for p in pages}:
            self._selected_uid = pages[0].uid

        self._rebuild_grid()

    def _clear_cards(self) -> None:
        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._cards.clear()
        self._ordered_cards.clear()

    def _rebuild_grid(self) -> None:
        self._clear_cards()
        cols = self._column_count()
        render_px = max(240, round(self._card_width * 1.45))

        for idx, item in enumerate(self._pages):
            src = self._sources.get(item.source_id)
            if src is None:
                continue
            card = PageCardWidget(
                item=item,
                source=src,
                display_index=idx,
                card_width=self._card_width,
                tokens=self._tokens,
                parent=self._body,
            )
            card.set_selected(item.uid == self._selected_uid)
            card.clicked.connect(self._on_card_clicked)
            card.rotateRequested.connect(self.pageRotated.emit)
            card.previewRequested.connect(self.pagePreviewRequested.emit)
            card.removeRequested.connect(self.pageRemoved.emit)

            row, col = divmod(idx, cols)
            self._grid_layout.addWidget(card, row, col)
            self._cards[item.uid] = card
            self._ordered_cards.append(card)
            self._request_thumbnail(card, src, item, render_px)

        self._body.set_cards(self._ordered_cards, cols)

    def _column_count(self) -> int:
        viewport_w = max(self._scroll.viewport().width(), self.width() - 44)
        step = self._card_width + 14
        return max(1, (viewport_w + 14) // step)

    def _request_thumbnail(
        self,
        card: PageCardWidget,
        src: SourceDocument,
        item: PageItem,
        max_px: int,
    ) -> None:
        key = (src.id, item.source_page_index, item.rotation_deg, max_px)
        cached = self._thumb_cache.get(key)
        if cached is not None:
            self._thumb_cache.move_to_end(key)
            card.set_pixmap(cached)
            return

        if key in self._inflight:
            return
        self._inflight.add(key)
        worker = _ThumbnailRunnable(
            key=key,
            source=src,
            page_index=item.source_page_index,
            rotation_deg=item.rotation_deg,
            max_px=max_px,
            signals=self._thumb_signals,
        )
        self._pool.start(worker)

    def _on_thumbnail_rendered(
        self,
        key: tuple[str, int, int, int],
        rgba: bytes,
        width: int,
        height: int,
    ) -> None:
        self._inflight.discard(key)
        if not rgba or width <= 0 or height <= 0:
            return

        img = QImage(rgba, width, height, width * 4, QImage.Format.Format_RGBA8888).copy()
        pm = QPixmap.fromImage(img)
        self._thumb_cache[key] = pm
        self._thumb_cache.move_to_end(key)
        while len(self._thumb_cache) > MAX_RAM_THUMBS:
            self._thumb_cache.popitem(last=False)

        src_id, page_idx, rot_deg, _px = key
        for card in self._ordered_cards:
            if (
                card.item.source_id == src_id
                and card.item.source_page_index == page_idx
                and card.item.rotation_deg == rot_deg
            ):
                card.set_pixmap(pm)

    def _on_card_clicked(self, uid: str) -> None:
        self._selected_uid = uid
        for card_uid, card in self._cards.items():
            card.set_selected(card_uid == uid)
        self.setFocus()

    def _on_zoom_changed(self, value: int) -> None:
        self._card_width = value
        if self._pages:
            self._rebuild_grid()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._pages and self._ordered_cards:
            new_cols = self._column_count()
            if new_cols != self._body._cols:
                self._rebuild_grid()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if not self._selected_uid:
            super().keyPressEvent(event)
            return

        key = event.key()
        mods = event.modifiers()
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.pageRemoved.emit(self._selected_uid)
            return
        if key == Qt.Key.Key_R:
            delta = -90 if (mods & Qt.KeyboardModifier.ShiftModifier) else 90
            self.pageRotated.emit(self._selected_uid, delta)
            return
        if key in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self.pagePreviewRequested.emit(self._selected_uid)
            return
        super().keyPressEvent(event)


def _extract_supported_paths(mime: QMimeData) -> list[Path]:
    if not mime.hasUrls():
        return []
    result: list[Path] = []
    for url in mime.urls():
        if url.isLocalFile():
            p = Path(url.toLocalFile())
            if p.is_file() and is_supported_file(p):
                result.append(p)
    return result
