"""Headless PySide6 smoke test verifying Material 3 window workflow end-to-end."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication
import pytest

from vaultpdf.core.models import ExportOptions
from vaultpdf.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _make_sample_pdf(path: Path, count: int) -> Path:
    writer = PdfWriter()
    for i in range(count):
        writer.add_blank_page(width=300 + i * 20, height=400)
    with path.open("wb") as fh:
        writer.write(fh)
    return path


def _make_sample_img(path: Path) -> Path:
    Image.new("RGB", (200, 300), (20, 140, 120)).save(path)
    return path


def test_mainwindow_add_filter_rotate_undo_and_merge(qt_app, tmp_path: Path) -> None:
    pdf1 = _make_sample_pdf(tmp_path / "first.pdf", 3)
    pdf2 = _make_sample_pdf(tmp_path / "second.pdf", 2)
    img1 = _make_sample_img(tmp_path / "scan.jpg")

    win = MainWindow(prefs_path=tmp_path / "prefs.json")
    added = win.add_paths([pdf1, pdf2, img1])
    assert added == 3
    assert len(win._sources) == 3
    assert len(win._pages) == 6

    # Filter first PDF down to page 2 only, then verify Undo / Redo
    first_id = win._sources_order[0]
    win.apply_page_range(first_id, "2")
    assert len(win._pages) == 4

    win.undo()
    assert len(win._pages) == 6

    win.redo()
    assert len(win._pages) == 4

    # Rotate and reorder
    first_uid = win._pages[0].uid
    win.rotate_page(first_uid, 90)
    assert win._pages[0].rotation_deg == 90
    win.move_page(first_uid, 3)
    assert win._pages[2].uid == first_uid

    # Merge via background worker and wait for Qt signals
    out_file = tmp_path / "ui_merged.pdf"
    win.start_merge(
        ExportOptions(
            output_path=out_file,
            strip_metadata=True,
            output_password="ui_pw",
            create_bookmarks=True,
        )
    )
    assert QThreadPool.globalInstance().waitForDone(10000)
    qt_app.processEvents()

    assert out_file.is_file()
    reader = PdfReader(str(out_file))
    assert reader.is_encrypted
    assert reader.decrypt("ui_pw") != 0
    assert len(reader.pages) == 4

    win.close()
    assert len(win._sources) == 0
    assert len(win._pages) == 0
