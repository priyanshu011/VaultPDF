"""Integration tests for offline PDF & image inspection, rendering, and merging."""

from pathlib import Path

from PIL import Image
from pypdf import PasswordType, PdfReader, PdfWriter
import pytest

from vaultpdf.core.models import ExportOptions, ImagePageFit, PageItem
from vaultpdf.core.pdf_engine import (
    EncryptedPdfError,
    UnsupportedFileError,
    WrongPasswordError,
    inspect_source,
    merge_pages,
    render_page_rgba,
)


def _create_pdf(
    path: Path,
    page_sizes: list[tuple[float, float]],
    metadata: dict[str, str] | None = None,
    password: str | None = None,
) -> Path:
    writer = PdfWriter()
    for w, h in page_sizes:
        writer.add_blank_page(width=w, height=h)
    if metadata:
        writer.add_metadata(metadata)
    if password:
        writer.encrypt(password, algorithm="AES-256")
    with path.open("wb") as fh:
        writer.write(fh)
    return path


def _create_image(path: Path, size: tuple[int, int], mode: str = "RGBA") -> Path:
    color = (40, 120, 210, 180) if mode == "RGBA" else (40, 120, 210)
    img = Image.new(mode, size, color)
    img.save(path)
    return path


def test_inspect_and_unlock_encrypted_pdf(tmp_path: Path) -> None:
    enc_pdf = _create_pdf(tmp_path / "locked.pdf", [(300, 400), (350, 450)], password="vault123")

    with pytest.raises(EncryptedPdfError):
        inspect_source(enc_pdf)

    with pytest.raises(WrongPasswordError):
        inspect_source(enc_pdf, password="wrong")

    doc = inspect_source(enc_pdf, password="vault123")
    assert doc.is_encrypted is True
    assert doc.is_locked is False
    assert doc.total_pages == 2
    assert doc.page_sizes_pt == [(300.0, 400.0), (350.0, 450.0)]


def test_inspect_rejects_unsupported_extension(tmp_path: Path) -> None:
    txt = tmp_path / "notes.txt"
    txt.write_text("private", encoding="utf-8")
    with pytest.raises(UnsupportedFileError):
        inspect_source(txt)


def test_render_thumbnails_in_ram(tmp_path: Path) -> None:
    pdf_path = _create_pdf(tmp_path / "sample.pdf", [(400, 600)])
    png_path = _create_image(tmp_path / "photo.png", (320, 180), mode="RGBA")

    pdf_doc = inspect_source(pdf_path)
    rgba, w, h = render_page_rgba(pdf_doc, 0, rotation_deg=90, max_px=240)
    assert w > h
    assert len(rgba) == w * h * 4

    img_doc = inspect_source(png_path)
    img_rgba, iw, ih = render_page_rgba(img_doc, 0, rotation_deg=0, max_px=200)
    assert iw == 200
    assert len(img_rgba) == iw * ih * 4


def test_merge_order_rotation_metadata_scrub_encryption_and_bookmarks(tmp_path: Path) -> None:
    pdf_a = _create_pdf(
        tmp_path / "a.pdf",
        [(200, 300), (400, 500)],
        metadata={
            "/Author": "Priyanshu Secret",
            "/Title": "Confidential Tax",
            "/Creator": "Word 365",
        },
    )
    pdf_b = _create_pdf(tmp_path / "b.pdf", [(320, 480)], password="openme")
    png_c = _create_image(tmp_path / "c.png", (800, 400), mode="RGBA")

    doc_a = inspect_source(pdf_a)
    doc_b = inspect_source(pdf_b, password="openme")
    doc_c = inspect_source(png_c)
    sources = {doc_a.id: doc_a, doc_b.id: doc_b, doc_c.id: doc_c}

    pages = [
        PageItem.create(doc_b.id, 0, *doc_b.page_size_pt(0)),
        PageItem.create(doc_a.id, 1, *doc_a.page_size_pt(1), rotation_deg=90),
        PageItem.create(doc_c.id, 0, *doc_c.page_size_pt(0)),
        PageItem.create(doc_a.id, 0, *doc_a.page_size_pt(0)),
    ]

    out_pdf = tmp_path / "merged_secure.pdf"
    result = merge_pages(
        sources=sources,
        pages=pages,
        options=ExportOptions(
            output_path=out_pdf,
            strip_metadata=True,
            output_password="out_secret",
            create_bookmarks=True,
            image_fit=ImagePageFit.FIT_A4,
        ),
    )

    assert result.total_pages == 4
    assert result.metadata_stripped is True
    assert result.encrypted is True
    assert result.bookmarks_added == 4
    assert out_pdf.is_file()

    reader = PdfReader(str(out_pdf))
    assert reader.is_encrypted is True
    assert reader.decrypt("wrong_pw") == PasswordType.NOT_DECRYPTED
    assert reader.decrypt("out_secret") != PasswordType.NOT_DECRYPTED

    assert len(reader.pages) == 4
    # Page 0: from doc_b (320x480)
    assert float(reader.pages[0].mediabox.width) == pytest.approx(320.0, abs=1.0)
    # Page 1: from doc_a page 1 rotated 90 deg
    assert int(reader.pages[1].rotation or 0) % 360 == 90
    # Page 2: landscape PNG fitted to landscape A4 (841.89 x 595.28)
    assert float(reader.pages[2].mediabox.width) == pytest.approx(841.89, abs=1.5)
    assert float(reader.pages[2].mediabox.height) == pytest.approx(595.28, abs=1.5)
    # Metadata scrubbed
    meta = dict(reader.metadata or {})
    assert "/Author" not in meta
    assert "/Title" not in meta
    assert "/Creator" not in meta
    assert "/Metadata" not in reader.trailer["/Root"]
    # Outlines created
    assert len(reader.outline) == 4


def test_merge_safe_overwrite_same_input_path(tmp_path: Path) -> None:
    pdf_a = _create_pdf(tmp_path / "inplace.pdf", [(250, 350)])
    pdf_b = _create_pdf(tmp_path / "extra.pdf", [(300, 400)])

    doc_a = inspect_source(pdf_a)
    doc_b = inspect_source(pdf_b)
    sources = {doc_a.id: doc_a, doc_b.id: doc_b}
    pages = [
        PageItem.create(doc_a.id, 0, *doc_a.page_size_pt(0)),
        PageItem.create(doc_b.id, 0, *doc_b.page_size_pt(0)),
    ]

    result = merge_pages(
        sources=sources,
        pages=pages,
        options=ExportOptions(output_path=pdf_a, strip_metadata=True, create_bookmarks=False),
    )
    assert result.total_pages == 2
    reader = PdfReader(str(pdf_a))
    assert len(reader.pages) == 2
