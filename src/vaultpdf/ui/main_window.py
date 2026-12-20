"""Primary Material 3 application window coordinating files, grid, undo/redo, and merge."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from ..core.models import ExportOptions, MergeResult, PageItem, SourceDocument
from ..core.page_ranges import PageRangeError, parse_page_range
from ..core.pdf_engine import (
    EncryptedPdfError,
    WrongPasswordError,
    inspect_source,
    is_supported_file,
    merge_pages,
)
from ..core.privacy_settings import (
    AppPreferences,
    load_preferences,
    save_preferences,
)
from .dialogs import PagePreviewDialog, PrivacyInfoDialog, UnlockPdfDialog
from .icons import make_icon
from .theme import M3Tokens, PALETTE_SWATCHES, build_stylesheet, resolve_tokens
from .widgets.export_sheet import ExportSheet
from .widgets.m3_controls import M3Button, M3IconButton, M3SegmentedControl, M3Snackbar
from .widgets.page_grid import PageGridCanvas
from .widgets.source_rail import SourceRail

MAX_UNDO_STEPS = 40


class _MergeSignals(QObject):
    progress = Signal(int, int)
    finished = Signal(object)
    failed = Signal(str)


class _MergeRunnable(QRunnable):
    """Executes merge_pages off the GUI thread."""

    def __init__(
        self,
        sources: dict[str, SourceDocument],
        pages: list[PageItem],
        options: ExportOptions,
        cancel_event: threading.Event,
        signals: _MergeSignals,
    ) -> None:
        super().__init__()
        self.sources = sources
        self.pages = pages
        self.options = options
        self.cancel_event = cancel_event
        self.signals = signals

    def run(self) -> None:
        try:
            result = merge_pages(
                sources=self.sources,
                pages=self.pages,
                options=self.options,
                progress_cb=lambda cur, tot: self.signals.progress.emit(cur, tot),
                cancel_event=self.cancel_event,
            )
            self.signals.finished.emit(result)
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class MainWindow(QMainWindow):
    """VaultPDF standalone Material 3 desktop application window."""

    def __init__(self, prefs_path: Path | None = None) -> None:
        super().__init__()
        self.setWindowTitle("VaultPDF — Offline Material 3 PDF Merger")
        self.resize(1320, 820)
        self.setMinimumSize(1020, 660)
        self.setAcceptDrops(True)

        self._prefs_path = prefs_path
        self._prefs: AppPreferences = load_preferences(prefs_path)
        self._tokens: M3Tokens = resolve_tokens(self._prefs.theme_mode, self._prefs.palette)

        self._sources_order: list[str] = []
        self._sources: dict[str, SourceDocument] = {}
        self._pages: list[PageItem] = []
        self._accent_cursor = 0

        self._undo_stack: list[tuple[list[str], dict[str, SourceDocument], list[PageItem]]] = []
        self._redo_stack: list[tuple[list[str], dict[str, SourceDocument], list[PageItem]]] = []

        self._merge_cancel = threading.Event()
        self._merge_signals = _MergeSignals()
        self._merge_signals.progress.connect(self._on_merge_progress)
        self._merge_signals.finished.connect(self._on_merge_finished)
        self._merge_signals.failed.connect(self._on_merge_failed)

        self._build_ui()
        self._bind_shortcuts()
        self._apply_theme()

        app = QGuiApplication.instance()
        if app is not None:
            app.styleHints().colorSchemeChanged.connect(self._on_system_scheme_changed)

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Top Material 3 App Bar
        top_bar = QWidget(central)
        top_bar.setObjectName("TopAppBar")
        top_bar.setFixedHeight(64)
        bar = QHBoxLayout(top_bar)
        bar.setContentsMargins(18, 8, 18, 8)
        bar.setSpacing(10)

        self._logo_lbl = QLabel(top_bar)
        self._logo_lbl.setFixedSize(36, 36)
        self._logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bar.addWidget(self._logo_lbl)

        title_lbl = QLabel("VaultPDF", top_bar)
        title_lbl.setObjectName("TitleLarge")
        bar.addWidget(title_lbl)

        offline_pill = QLabel("100% Offline • Zero Trace", top_bar)
        offline_pill.setObjectName("PrivacyBadge")
        bar.addWidget(offline_pill)

        bar.addSpacing(8)

        self._undo_btn = M3IconButton(size=36, parent=top_bar)
        self._undo_btn.setToolTip("Undo (Ctrl+Z)")
        self._undo_btn.clicked.connect(self.undo)
        bar.addWidget(self._undo_btn)

        self._redo_btn = M3IconButton(size=36, parent=top_bar)
        self._redo_btn.setToolTip("Redo (Ctrl+Y)")
        self._redo_btn.clicked.connect(self.redo)
        bar.addWidget(self._redo_btn)

        self._add_btn = M3Button("Add Files", variant="tonal", parent=top_bar)
        self._add_btn.setToolTip("Add PDFs or Images (Ctrl+O)")
        self._add_btn.clicked.connect(self.open_file_picker)
        bar.addWidget(self._add_btn)

        self._clear_btn = M3Button("Clear", variant="text", parent=top_bar)
        self._clear_btn.setToolTip("Clear current documents and pages from memory")
        self._clear_btn.clicked.connect(self.clear_session)
        bar.addWidget(self._clear_btn)

        bar.addStretch(1)

        self._palette_btn = M3Button("Palette", variant="outlined", parent=top_bar)
        self._palette_btn.setToolTip("Switch Material 3 accent palette")
        self._palette_btn.clicked.connect(self._open_palette_menu)
        bar.addWidget(self._palette_btn)

        self._theme_seg = M3SegmentedControl(
            [("system", "Auto"), ("light", "Light"), ("dark", "Dark")],
            selected=self._prefs.theme_mode,
            parent=top_bar,
        )
        self._theme_seg.selectionChanged.connect(self._on_theme_mode_changed)
        bar.addWidget(self._theme_seg)

        self._privacy_btn = M3IconButton(variant="tonal", size=36, parent=top_bar)
        self._privacy_btn.setToolTip("Privacy & Offline Architecture Details")
        self._privacy_btn.clicked.connect(self._show_privacy_dialog)
        bar.addWidget(self._privacy_btn)

        outer.addWidget(top_bar)

        # Three-pane body
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self._rail = SourceRail(central)
        self._rail.addFilesRequested.connect(self.open_file_picker)
        self._rail.moveSourceUp.connect(lambda sid: self.move_source(sid, -1))
        self._rail.moveSourceDown.connect(lambda sid: self.move_source(sid, 1))
        self._rail.removeSource.connect(self.remove_source)
        self._rail.pageRangeApplied.connect(self.apply_page_range)
        body.addWidget(self._rail)

        self._grid = PageGridCanvas(central)
        self._grid.addFilesRequested.connect(self.open_file_picker)
        self._grid.filesDropped.connect(self.add_paths)
        self._grid.pageMoved.connect(self.move_page)
        self._grid.pageRotated.connect(self.rotate_page)
        self._grid.pageRemoved.connect(self.remove_page)
        self._grid.pagePreviewRequested.connect(self.preview_page)
        body.addWidget(self._grid, 1)

        self._export = ExportSheet(central)
        self._export.mergeRequested.connect(self._on_merge_requested)
        body.addWidget(self._export)

        outer.addLayout(body, 1)

        self._snackbar = M3Snackbar(self._grid)
        self._sync_views()

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence.StandardKey.Open, self, activated=self.open_file_picker)
        QShortcut(QKeySequence.StandardKey.Save, self, activated=self._on_merge_requested)
        QShortcut(QKeySequence.StandardKey.Undo, self, activated=self.undo)
        QShortcut(QKeySequence.StandardKey.Redo, self, activated=self.redo)

    def _on_system_scheme_changed(self, _scheme) -> None:
        if self._prefs.theme_mode == "system":
            self._apply_theme()

    def _on_theme_mode_changed(self, mode: str) -> None:
        self._prefs = AppPreferences(theme_mode=mode, palette=self._prefs.palette).normalized()
        save_preferences(self._prefs, self._prefs_path)
        self._apply_theme()

    def _open_palette_menu(self) -> None:
        menu = QMenu(self)
        for name, swatch_hex in PALETTE_SWATCHES.items():
            pm = QPixmap(14, 14)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setBrush(QColor(swatch_hex))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(1, 1, 12, 12)
            p.end()

            label = name.capitalize()
            if name == self._prefs.palette:
                label = f"{label}  (Active)"
            act = QAction(QIcon(pm), label, menu)
            act.triggered.connect(lambda _checked=False, n=name: self._set_palette(n))
            menu.addAction(act)

        pos = self._palette_btn.mapToGlobal(self._palette_btn.rect().bottomLeft())
        menu.exec(pos)

    def _set_palette(self, palette_name: str) -> None:
        self._prefs = AppPreferences(
            theme_mode=self._prefs.theme_mode,
            palette=palette_name,
        ).normalized()
        save_preferences(self._prefs, self._prefs_path)
        self._apply_theme()

    def _apply_theme(self) -> None:
        self._tokens = resolve_tokens(self._prefs.theme_mode, self._prefs.palette)
        t = self._tokens
        self.setStyleSheet(build_stylesheet(t))

        self._logo_lbl.setStyleSheet(
            f"background-color: {t.primary_container}; border-radius: 10px;"
        )
        self._logo_lbl.setPixmap(make_icon("shield", t.on_primary_container, 20).pixmap(20, 20))

        self._undo_btn.set_tokens(t)
        self._undo_btn.setIcon(make_icon("undo", t.on_surface_variant, 18))
        self._redo_btn.set_tokens(t)
        self._redo_btn.setIcon(make_icon("redo", t.on_surface_variant, 18))

        self._add_btn.set_tokens(t)
        self._add_btn.setIcon(make_icon("add", t.on_secondary_container, 18))
        self._clear_btn.set_tokens(t)
        self._palette_btn.set_tokens(t)
        self._palette_btn.setIcon(make_icon("palette", t.primary, 16))
        self._palette_btn.setIconSize(QSize(16, 16))

        self._theme_seg.set_tokens(t)
        self._privacy_btn.set_tokens(t)
        self._privacy_btn.setIcon(make_icon("shield", t.on_secondary_container, 18))

        self._rail.set_tokens(t)
        self._grid.set_tokens(t)
        self._export.set_tokens(t)
        self._snackbar.set_tokens(t)

    def _show_privacy_dialog(self) -> None:
        dlg = PrivacyInfoDialog(self._tokens, self)
        dlg.exec()

    # --- File Input & Drag-and-Drop ---

    def open_file_picker(self) -> None:
        """Open native multi-file dialog for selecting local PDFs and images."""
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select PDFs or Images",
            "",
            "PDF & Images (*.pdf *.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp);;PDF Files (*.pdf);;Images (*.png *.jpg *.jpeg *.webp *.tif *.tiff *.bmp)",
        )
        if files:
            self.add_paths([Path(f) for f in files])

    def add_paths(self, paths: list[Path]) -> int:
        """Inspect and append local files into the merge queue, prompting for locked PDFs."""
        loaded_docs: list[SourceDocument] = []
        skipped_msgs: list[str] = []

        for raw_path in paths:
            path = Path(raw_path)
            if not path.is_file() or not is_supported_file(path):
                skipped_msgs.append(f"Unsupported: {path.name}")
                continue

            doc = self._inspect_with_unlock_prompt(path, accent_index=self._accent_cursor)
            if doc is not None:
                loaded_docs.append(doc)
                self._accent_cursor += 1

        if loaded_docs:
            self._push_undo()
            for doc in loaded_docs:
                self._sources_order.append(doc.id)
                self._sources[doc.id] = doc
                for p_idx in range(doc.total_pages):
                    w_pt, h_pt = doc.page_size_pt(p_idx)
                    self._pages.append(
                        PageItem.create(
                            source_id=doc.id,
                            source_page_index=p_idx,
                            width_pt=w_pt,
                            height_pt=h_pt,
                        )
                    )
            self._sync_views()

        if skipped_msgs:
            self._snackbar.show_message(" • ".join(skipped_msgs[:3]))
        elif loaded_docs:
            noun = "file" if len(loaded_docs) == 1 else "files"
            self._snackbar.show_message(f"Added {len(loaded_docs)} {noun} locally in RAM.")
        return len(loaded_docs)

    def _inspect_with_unlock_prompt(
        self,
        path: Path,
        accent_index: int,
    ) -> SourceDocument | None:
        password: str | None = None
        error_msg: str | None = None

        while True:
            try:
                return inspect_source(path, password=password, accent_index=accent_index)
            except EncryptedPdfError:
                password = UnlockPdfDialog.prompt_password(path.name, self._tokens, None, self)
                if password is None:
                    return None
            except WrongPasswordError:
                error_msg = "Incorrect password. Please try again or skip this file."
                password = UnlockPdfDialog.prompt_password(
                    path.name, self._tokens, error_msg, self
                )
                if password is None:
                    return None
            except Exception as exc:
                self._snackbar.show_message(f"Could not read {path.name}: {exc}")
                return None

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and is_supported_file(Path(url.toLocalFile())):
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            paths = [
                Path(u.toLocalFile())
                for u in event.mimeData().urls()
                if u.isLocalFile() and is_supported_file(Path(u.toLocalFile()))
            ]
            if paths:
                self.add_paths(paths)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    # --- State Mutations & Undo/Redo ---

    def _snapshot(self) -> tuple[list[str], dict[str, SourceDocument], list[PageItem]]:
        docs_copy = {
            sid: SourceDocument(
                id=d.id,
                path=d.path,
                display_name=d.display_name,
                kind=d.kind,
                total_pages=d.total_pages,
                is_encrypted=d.is_encrypted,
                password=d.password,
                page_range_expr=d.page_range_expr,
                page_sizes_pt=list(d.page_sizes_pt),
                accent_index=d.accent_index,
                size_bytes=d.size_bytes,
            )
            for sid, d in self._sources.items()
        }
        pages_copy = [
            PageItem(
                uid=p.uid,
                source_id=p.source_id,
                source_page_index=p.source_page_index,
                rotation_deg=p.rotation_deg,
                width_pt=p.width_pt,
                height_pt=p.height_pt,
            )
            for p in self._pages
        ]
        return (list(self._sources_order), docs_copy, pages_copy)

    def _restore_snapshot(
        self,
        snap: tuple[list[str], dict[str, SourceDocument], list[PageItem]],
    ) -> None:
        order, docs, pages = snap
        self._sources_order = list(order)
        self._sources = docs
        self._pages = pages
        self._sync_views()

    def _push_undo(self) -> None:
        self._undo_stack.append(self._snapshot())
        if len(self._undo_stack) > MAX_UNDO_STEPS:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def undo(self) -> None:
        """Undo the last document or page organizer edit."""
        if not self._undo_stack:
            return
        self._redo_stack.append(self._snapshot())
        self._restore_snapshot(self._undo_stack.pop())

    def redo(self) -> None:
        """Redo the last undone organizer edit."""
        if not self._redo_stack:
            return
        self._undo_stack.append(self._snapshot())
        self._restore_snapshot(self._redo_stack.pop())

    def move_source(self, source_id: str, direction: int) -> None:
        """Reorder a source document up (-1) or down (+1) and group its pages accordingly."""
        if source_id not in self._sources_order:
            return
        idx = self._sources_order.index(source_id)
        new_idx = idx + direction
        if not (0 <= new_idx < len(self._sources_order)):
            return

        self._push_undo()
        self._sources_order[idx], self._sources_order[new_idx] = (
            self._sources_order[new_idx],
            self._sources_order[idx],
        )

        grouped: dict[str, list[PageItem]] = {sid: [] for sid in self._sources_order}
        for page in self._pages:
            if page.source_id in grouped:
                grouped[page.source_id].append(page)
        self._pages = [p for sid in self._sources_order for p in grouped[sid]]
        self._sync_views()

    def remove_source(self, source_id: str) -> None:
        """Remove a source document and all of its pages from the active queue."""
        if source_id not in self._sources:
            return
        self._push_undo()
        self._sources_order = [sid for sid in self._sources_order if sid != source_id]
        self._sources.pop(source_id, None)
        self._pages = [p for p in self._pages if p.source_id != source_id]
        self._sync_views()

    def apply_page_range(self, source_id: str, expr: str) -> None:
        """Replace a source document's pages inside the grid using a range expression."""
        doc = self._sources.get(source_id)
        if doc is None:
            return
        try:
            indices = parse_page_range(expr, doc.total_pages)
        except PageRangeError as exc:
            self._snackbar.show_message(str(exc))
            return

        self._push_undo()
        doc.page_range_expr = expr.strip() or "all"

        new_pages_for_doc = [
            PageItem.create(
                source_id=doc.id,
                source_page_index=p_idx,
                width_pt=doc.page_size_pt(p_idx)[0],
                height_pt=doc.page_size_pt(p_idx)[1],
            )
            for p_idx in indices
        ]

        insert_at = next(
            (i for i, p in enumerate(self._pages) if p.source_id == source_id),
            len(self._pages),
        )
        remaining = [p for p in self._pages if p.source_id != source_id]
        insert_at = min(insert_at, len(remaining))
        self._pages = remaining[:insert_at] + new_pages_for_doc + remaining[insert_at:]
        self._sync_views()

    def move_page(self, uid: str, target_index: int) -> None:
        """Move an individual page card to target_index in the organizer."""
        src_idx = next((i for i, p in enumerate(self._pages) if p.uid == uid), -1)
        if src_idx < 0:
            return

        dest = target_index
        if dest > src_idx:
            dest -= 1
        dest = max(0, min(dest, len(self._pages) - 1))
        if dest == src_idx:
            return

        self._push_undo()
        item = self._pages.pop(src_idx)
        self._pages.insert(dest, item)
        self._sync_views()

    def rotate_page(self, uid: str, delta_deg: int) -> None:
        """Rotate a single page card clockwise (+90) or counter-clockwise (-90)."""
        idx = next((i for i, p in enumerate(self._pages) if p.uid == uid), -1)
        if idx < 0:
            return
        self._push_undo()
        self._pages[idx] = self._pages[idx].rotated(delta_deg)
        self._sync_views()

    def remove_page(self, uid: str) -> None:
        """Remove a single page from the organizer; drops empty source if no pages remain."""
        idx = next((i for i, p in enumerate(self._pages) if p.uid == uid), -1)
        if idx < 0:
            return
        self._push_undo()
        removed = self._pages.pop(idx)
        still_used = any(p.source_id == removed.source_id for p in self._pages)
        if not still_used:
            self._sources_order = [sid for sid in self._sources_order if sid != removed.source_id]
            self._sources.pop(removed.source_id, None)
        self._sync_views()

    def preview_page(self, uid: str) -> None:
        """Open high-resolution lightbox preview starting at the selected page."""
        idx = next((i for i, p in enumerate(self._pages) if p.uid == uid), -1)
        if idx < 0:
            return
        dlg = PagePreviewDialog(
            pages=list(self._pages),
            sources=self._sources,
            start_index=idx,
            tokens=self._tokens,
            parent=self,
        )
        dlg.rotateRequested.connect(self.rotate_page)
        dlg.exec()

    def clear_session(self) -> None:
        """Wipe all loaded sources, pages, passwords, and RAM thumbnails."""
        if not self._sources and not self._pages:
            return
        self._push_undo()
        self._sources_order.clear()
        self._sources.clear()
        self._pages.clear()
        self._grid.clear_cache()
        self._sync_views()
        self._snackbar.show_message("Session cleared from memory.")

    def _sync_views(self) -> None:
        ordered_docs = [self._sources[sid] for sid in self._sources_order if sid in self._sources]
        active_counts: dict[str, int] = {}
        for p in self._pages:
            active_counts[p.source_id] = active_counts.get(p.source_id, 0) + 1

        self._rail.set_documents(ordered_docs, active_counts)
        self._grid.set_data(self._sources, self._pages)
        self._export.set_summary(len(self._pages), len(ordered_docs))

        self._undo_btn.setEnabled(bool(self._undo_stack))
        self._redo_btn.setEnabled(bool(self._redo_stack))
        self._clear_btn.setEnabled(bool(ordered_docs) or bool(self._pages))

    # --- Merging & Export ---

    def _on_merge_requested(self) -> None:
        if not self._pages:
            return

        if self._export.output_password is None and self._export._encrypt_sw.isChecked():
            self._export._on_merge_clicked()
            return

        out_path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Save Merged PDF",
            "merged_vaultpdf.pdf",
            "PDF Document (*.pdf)",
        )
        if not out_path_str:
            return

        output_path = Path(out_path_str)
        if output_path.suffix.lower() != ".pdf":
            output_path = output_path.with_suffix(".pdf")

        options = ExportOptions(
            output_path=output_path,
            strip_metadata=self._export.strip_metadata,
            output_password=self._export.output_password,
            create_bookmarks=self._export.create_bookmarks,
            image_fit=self._export.image_fit,
        )
        self.start_merge(options)

    def start_merge(self, options: ExportOptions) -> None:
        """Launch the background in-memory merge worker."""
        self._merge_cancel.clear()
        self._export.set_merging(True, 0, len(self._pages))

        snap_order, snap_docs, snap_pages = self._snapshot()
        _ = snap_order
        worker = _MergeRunnable(
            sources=snap_docs,
            pages=snap_pages,
            options=options,
            cancel_event=self._merge_cancel,
            signals=self._merge_signals,
        )
        QThreadPool.globalInstance().start(worker)

    def _on_merge_progress(self, current: int, total: int) -> None:
        self._export.set_merging(True, current, total)

    def _on_merge_finished(self, result: MergeResult) -> None:
        self._export.set_merging(False)
        kb = max(1, round(result.output_size_bytes / 1024))
        flags: list[str] = []
        if result.metadata_stripped:
            flags.append("metadata scrubbed")
        if result.encrypted:
            flags.append("AES-256 encrypted")
        suffix = f" ({', '.join(flags)})" if flags else ""
        msg = f"Saved {result.total_pages} page(s) • {kb} KB{suffix}"
        self._snackbar.show_message(
            msg,
            actions=[
                ("Open PDF", lambda p=result.output_path: _open_file(p)),
                ("Show in Folder", lambda p=result.output_path: _reveal_in_explorer(p)),
            ],
            duration_ms=9000,
        )

    def _on_merge_failed(self, error_text: str) -> None:
        self._export.set_merging(False)
        QMessageBox.critical(self, "Merge Failed", error_text)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._snackbar.isVisible():
            self._snackbar._reposition()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._merge_cancel.set()
        self._grid.clear_cache()
        self._sources_order.clear()
        self._sources.clear()
        self._pages.clear()
        self._undo_stack.clear()
        self._redo_stack.clear()
        super().closeEvent(event)


def _open_file(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))  # noqa: S606


def _reveal_in_explorer(path: Path) -> None:
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", str(path)])  # noqa: S603, S607
